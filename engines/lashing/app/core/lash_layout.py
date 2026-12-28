"""绑扎点对侧自动生成。

坐标系跟界面「绑扎数据输入」页一致：原点取挂车平板上表面中心，
x 轴沿车体行进方向的反方向，y 轴向右，z 轴垂直于平板上表面向上，单位 m。

现场布带基本是对称的，人只需要录一侧。这里按中线把一侧的点镜像到另一侧，
补出整圈：货物端绕货物自身的中线镜像（货物装偏时把偏移量当中心），
车端绕车板中线 y = 0 镜像。两端各按各的中线算，货物装偏时两侧带长仍然对等，
不会一边绷紧一边松。

本模块只做坐标换算，不依赖 Qt，也不改动传入的数据。
界面上的入口是预留的：MainWindow.mirror_lash_rows 已经接好，
但开关 ENABLE_MIRROR_LASH 关着，暂时没有按钮，也没有调用点。
"""

# 轴向到坐标下标的映射，只开放 x / y 两个方向
_AXIS_INDEX = {"x": 0, "y": 1}
_AXIS_NAME = {"x": "纵向(x)", "y": "横向(y)"}


def _as_point(value, name):
    """把一组坐标统一成 (x, y, z) 浮点元组。

    绑扎表里的数字是字符串，转不动或个数不对时抛 ValueError，
    由上层决定是跳过这一组还是直接报错。
    """
    try:
        point = tuple(float(v) for v in value)
    except (TypeError, ValueError):
        raise ValueError("%s 不是数字坐标：%r" % (name, value))
    if len(point) != 3:
        raise ValueError("%s 应为三个坐标，实际 %d 个" % (name, len(point)))
    return point


def _flip(vector, index, center):
    """把 vector 的第 index 个坐标绕 center 翻到另一侧。"""
    out = list(vector)
    out[index] = 2.0 * center - out[index]
    return tuple(out)


def _same(a, b, tol):
    """两个坐标是否在容差内重合。"""
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _half_extent(bounds, key, axis):
    """从 bounds 里取该方向的半宽，没给就返回 None。

    bounds 的格式是 {"cargo": (长, 宽, 高), "trailer": (长, 宽)}，
    只用来提示镜像点有没有跑到货物或车板外面，不参与计算。
    """
    if not bounds:
        return None
    size = bounds.get(key)
    if not size:
        return None
    if axis == "x":
        return float(size[0]) / 2.0
    return float(size[1]) / 2.0


def mirror_lash_point(cargo_pt, trailer_pt, axis="y",
                      cargo_center=0.0, trailer_center=0.0):
    """单组绑扎点求对侧，返回 (货物端, 车端) 两个坐标。

    cargo_pt / trailer_pt 为 (x, y, z)；axis 取 "y"（横向）或 "x"（纵向）；
    cargo_center / trailer_center 是两端各自的镜像中线。
    """
    if axis not in _AXIS_INDEX:
        raise ValueError("只支持按 x 或 y 轴镜像，收到 %r" % (axis,))
    index = _AXIS_INDEX[axis]
    cargo = _as_point(cargo_pt, "cargo_pt")
    trailer = _as_point(trailer_pt, "trailer_pt")
    return _flip(cargo, index, cargo_center), _flip(trailer, index, trailer_center)


def mirror_lash_points(points, axis="y", cargo_center=0.0, trailer_center=0.0,
                       tol=1e-6, bounds=None):
    """把一侧的绑扎点镜像到对侧，返回新增的点与补完后的整圈点。

    points  形状同绑定表的行：[{"cargo_pt": (x, y, z), "trailer_pt": (x, y, z)}, ...]
    axis    镜像方向，"y" 横向对侧（默认），"x" 前后对侧
    cargo_center / trailer_center
            两端各自的镜像中线。货物横向装偏时传重心的 y 偏移，
            车端一般保持 0，即绕车板中线对称
    tol     判重和判中线用的容差，单位 m
    bounds  可选，见 _half_extent，仅用于提示超界

    返回字典：
        all       原有点在前、镜像点在后，可直接填回表格
        mirrored  本次新增的点，额外带 source_index 标明由第几组镜像而来
        skipped   没生成的点及原因（格式不对、压在中线上、对侧已存在）
        warnings  镜像点跑到货物或车板外面的提示，不阻断

    已有的对侧点会被认出来并跳过，所以整圈点重复调用也不会翻倍。
    """
    if axis not in _AXIS_INDEX:
        raise ValueError("只支持按 x 或 y 轴镜像，收到 %r" % (axis,))
    index = _AXIS_INDEX[axis]
    cargo_half = _half_extent(bounds, "cargo", axis)
    trailer_half = _half_extent(bounds, "trailer", axis)

    mirrored = []
    skipped = []
    warnings = []
    input_points = []

    # 先把入参整理成浮点坐标，格式不对的记下来跳过
    for idx, item in enumerate(points or [], start=1):
        try:
            cargo = _as_point(item.get("cargo_pt"), "cargo_pt")
            trailer = _as_point(item.get("trailer_pt"), "trailer_pt")
        except (AttributeError, ValueError) as err:
            skipped.append({"index": idx, "reason": str(err)})
            continue
        input_points.append({"cargo_pt": cargo, "trailer_pt": trailer})

    # 判重表：原有点先放进去，镜像出来的也随时补进去，
    # 一侧本来就录了重复坐标时不会生成两遍
    known = [(p["cargo_pt"], p["trailer_pt"]) for p in input_points]

    for idx, point in enumerate(input_points, start=1):
        cargo, trailer = point["cargo_pt"], point["trailer_pt"]

        # 两端都压在中线上，镜像出来还是自己，生成等于把同一根带算两遍
        on_axis = (abs(cargo[index] - cargo_center) <= tol
                   and abs(trailer[index] - trailer_center) <= tol)
        if on_axis:
            skipped.append({"index": idx, "reason": "两端都在镜像中线上，无需镜像"})
            continue

        mirror_cargo = _flip(cargo, index, cargo_center)
        mirror_trailer = _flip(trailer, index, trailer_center)

        if any(_same(mirror_cargo, kc, tol) and _same(mirror_trailer, kt, tol)
               for kc, kt in known):
            skipped.append({"index": idx, "reason": "对侧已有相同坐标的点"})
            continue

        known.append((mirror_cargo, mirror_trailer))
        mirrored.append({
            "cargo_pt": mirror_cargo,
            "trailer_pt": mirror_trailer,
            "source_index": idx,
        })

        # 只提示，不拦：现场偶尔会故意把带拉到结构边缘外
        if cargo_half is not None:
            if abs(mirror_cargo[index] - cargo_center) > cargo_half + tol:
                warnings.append("第 %d 组镜像点超出货物%s范围：%.3f m"
                                % (idx, _AXIS_NAME[axis], abs(mirror_cargo[index] - cargo_center)))
        if trailer_half is not None:
            if abs(mirror_trailer[index] - trailer_center) > trailer_half + tol:
                warnings.append("第 %d 组镜像点超出车板%s范围：%.3f m"
                                % (idx, _AXIS_NAME[axis], abs(mirror_trailer[index] - trailer_center)))

    return {
        "all": input_points + mirrored,
        "mirrored": mirrored,
        "skipped": skipped,
        "warnings": warnings,
    }


if __name__ == "__main__":
    # 手工自测：右侧三组点镜像后应与左侧对称，带长不变
    right_side = [
        {"cargo_pt": (-5.0, 1.4, 3.3), "trailer_pt": (-7.5, 1.6, 0.1)},
        {"cargo_pt": (5.0, 1.4, 3.3), "trailer_pt": (7.5, 1.6, 0.1)},
        {"cargo_pt": (0.0, 1.4, 2.0), "trailer_pt": (0.0, 1.6, 0.1)},
    ]
    out = mirror_lash_points(right_side, cargo_center=0.0, trailer_center=0.0,
                             bounds={"cargo": (12.0, 3.0, 3.5),
                                     "trailer": (18.0, 3.2)})
    for n, p in enumerate(out["all"], start=1):
        print("%d. 货物%s -> 车板%s" % (n, p["cargo_pt"], p["trailer_pt"]))
    print("新增 %d 组，跳过 %d 组" % (len(out["mirrored"]), len(out["skipped"])))
    for w in out["warnings"]:
        print("提示：", w)
