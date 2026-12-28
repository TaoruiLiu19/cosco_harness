"""对外接口：给别的程序调用本系统的验算、出图与报告生成。

不依赖 PyQt5，可以完全没有界面地跑。两种用法：

    # 1) 进程内调用
    from app.api import calculate
    out = calculate({"mass_t": 383.2, "cargo_L": 10.6, ...})

    # 2) 命令行调用（其它语言用 subprocess 起进程即可）
    cd 项目根目录
    python -m app.api calculate 大件模型.trans_model -o result.json

请求体沿用 .trans_model 的字段，所以界面存下来的模型文件本身就是合法入参。
绑扎点用 lash_table（每行 6 个数：货物 X/Y/Z、挂车 X/Y/Z）或 lash_points
（一组一个 {"cargo_pt": [...], "trailer_pt": [...]}）。

返回值最外层统一是 {"ok", "api_version", "action"}，成功给 result、失败给 error，
进程内直接调 calculate() 之类的函数则不走这层包装，出错抛 ApiError。
"""

import argparse
import json
import os
import sys

from .core.standards import (PAD_FRICTION, ROAD_CONDITION_GAMMA1,
                             SPEED_LIMIT_GAMMA3, TRAILER_SPEC,
                             TRAILER_TYPE_GAMMA4, TRANSPORT_DISTANCE_GAMMA2,
                             WIND_LEVEL_PRESSURE)
from .core.validator import EngineeringValidator
from .model import project

# 接口版本：字段增删时改这里，调用方据此判断兼容性
API_VERSION = "1.0"

# 构造验算器要用的数值字段：键名 → (中文名, 单位)
NUMERIC_FIELDS = {
    "mass_t": ("货物重量", "t"),
    "cargo_L": ("货物长度", "m"),
    "cargo_W": ("货物宽度", "m"),
    "cargo_H": ("货物高度", "m"),
    "cog_H": ("重心高度", "m"),
    "x_off": ("重心X偏移", "m"),
    "y_off": ("重心Y偏移", "m"),
    "swl_t": ("单根绑扎索具SWL", "t"),
    "trailer_L": ("挂车长度", "m"),
    "trailer_W": ("挂车宽度", "m"),
    "trailer_H": ("车板上表面离地高度", "m"),
    "axis_count": ("挂车轴数", "根"),
}

# 尺寸、重量这类必须为正的字段
POSITIVE_FIELDS = ("mass_t", "cargo_L", "cargo_W", "cargo_H",
                   "trailer_L", "trailer_W", "trailer_H", "swl_t")

# 下拉类字段：键名 → (中文名, 可选值)。可选值直接取自规范表，改表即改这里
ENUM_FIELDS = {
    "pad": ("货物衬垫", tuple(PAD_FRICTION)),
    "trailer_main": ("挂车类型", tuple(TRAILER_TYPE_GAMMA4)),
    "trailer_sub": ("轴线纵列数", ("单纵列", "2纵列", "3纵列", "4纵列")),
    "road_condition": ("道路等级", tuple(ROAD_CONDITION_GAMMA1)),
    "transport_distance": ("运输距离", tuple(TRANSPORT_DISTANCE_GAMMA2)),
    "speed_limit": ("最高行驶速度", tuple(SPEED_LIMIT_GAMMA3)),
    "wind_level": ("横风等级", tuple(WIND_LEVEL_PRESSURE)),
}


class ApiError(ValueError):
    """入参有问题。

    field 指明是哪个键出的错，调用方可以据此把错误定位到具体输入项。
    """

    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


def _number(value, key, label, percent=False):
    """把请求里的一个值转成浮点，转不动就抛 ApiError。

    模型文件里的数字都是字符串，坡度还带 % 号，这里一并处理掉。
    """
    if isinstance(value, str):
        text = value.strip()
        if percent and text.endswith("%"):
            text = text[:-1].strip()
        value = text
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ApiError("%s（%s）不是数字：%r" % (label, key, value), key)


def _params(model):
    """校验请求并归一化成构造验算器用的参数表。"""
    if not isinstance(model, dict):
        raise ApiError("请求体应是字典，实际是 %s" % type(model).__name__)

    params = {}
    for key, (label, _unit) in NUMERIC_FIELDS.items():
        if key not in model:
            raise ApiError("缺少字段 %s（%s）" % (key, label), key)
        params[key] = _number(model[key], key, label)

    for key in POSITIVE_FIELDS:
        if params[key] <= 0:
            raise ApiError("%s（%s）必须为正数，当前 %g"
                           % (NUMERIC_FIELDS[key][0], key, params[key]), key)

    axis_count = params["axis_count"]
    if axis_count <= 0 or axis_count != int(axis_count):
        raise ApiError("挂车轴数必须是正整数，当前 %g" % axis_count, "axis_count")
    params["axis_count"] = int(axis_count)

    for key, (label, values) in ENUM_FIELDS.items():
        if key not in model:
            raise ApiError("缺少字段 %s（%s）" % (key, label), key)
        if model[key] not in values:
            raise ApiError("%s（%s）取值无效：%r，可选：%s"
                           % (label, key, model[key], "、".join(values)), key)
        params[key] = model[key]

    for key, label in (("slope_long", "道路纵坡"), ("slope_trans", "道路横坡")):
        if key not in model:
            raise ApiError("缺少字段 %s（%s）" % (key, label), key)
        slope = _number(model[key], key, label, percent=True)
        if not 0 <= slope <= 100:
            raise ApiError("%s应在 0~100%% 之间，当前 %g%%" % (label, slope), key)
        params[key] = int(slope) if float(slope).is_integer() else slope

    # 轴距只影响三视图，缺省时让验算器自己退回规范默认值
    spacing = model.get("axis_spacing")
    params["axis_spacing"] = (None if spacing in (None, "")
                              else _number(spacing, "axis_spacing", "挂车轴距"))
    return params


def _lash_points(model):
    """从 lash_table 或 lash_points 取绑扎点，两种写法都认。"""
    points = []
    rows = model.get("lash_table")
    if rows:
        for index, row in enumerate(rows, start=1):
            values = [_number(v, "lash_table", "第 %d 组绑扎点" % index) for v in row]
            if len(values) != 6:
                raise ApiError("第 %d 组绑扎点应有 6 个坐标，实际 %d 个"
                               % (index, len(values)), "lash_table")
            points.append({"cargo_pt": tuple(values[:3]),
                           "trailer_pt": tuple(values[3:])})
    else:
        for index, item in enumerate(model.get("lash_points") or [], start=1):
            cargo = item.get("cargo_pt") if isinstance(item, dict) else None
            trailer = item.get("trailer_pt") if isinstance(item, dict) else None
            if not cargo or not trailer:
                raise ApiError("第 %d 组绑扎点缺少 cargo_pt / trailer_pt" % index,
                               "lash_points")
            points.append({
                "cargo_pt": tuple(_number(v, "lash_points", "第 %d 组货物坐标" % index)
                                  for v in cargo),
                "trailer_pt": tuple(_number(v, "lash_points", "第 %d 组挂车坐标" % index)
                                    for v in trailer),
            })
    if not points:
        raise ApiError("绑扎点为空，需要 lash_table 或 lash_points", "lash_table")
    for index, point in enumerate(points, start=1):
        if len(point["cargo_pt"]) != 3 or len(point["trailer_pt"]) != 3:
            raise ApiError("第 %d 组绑扎点应为三维坐标" % index, "lash_points")
    return points


def _validator(model):
    """按请求建好验算器，绑扎点一并装进去。"""
    p = _params(model)
    validator = EngineeringValidator(
        (p["cargo_L"], p["cargo_W"], p["cargo_H"]),
        (p["trailer_L"], p["trailer_W"], p["trailer_H"]),
        {"h": p["cog_H"], "x_offset": p["x_off"], "y_offset": p["y_off"]},
        p["mass_t"], p["swl_t"], PAD_FRICTION[p["pad"]], p["trailer_main"],
        p["axis_count"], p["trailer_sub"], p["slope_long"], p["slope_trans"],
        p["wind_level"], p["road_condition"], p["transport_distance"],
        p["speed_limit"], axis_spacing=p["axis_spacing"],
    )
    validator.set_lash_points(_lash_points(model))
    return validator


def _pct(value):
    """坡度回写成界面里的那种写法，3 → "3%"。"""
    return "%g%%" % value


def _plain_calc_text(params, results, loading_msg):
    """按界面结果区的版式拼一份纯文本。

    Word 报告第五部分是照这个文本按「一、」「【…】」分块的，
    所以行首标记和界面保持一致，报告版式就不会变形。
    """
    gamma = results["gamma_info"]
    lines = [
        "一、运输环境工况参数",
        "道路纵坡：%s，道路横坡：%s，横风等级：%s"
        % (_pct(params["slope_long"]), _pct(params["slope_trans"]), params["wind_level"]),
        "道路等级：%s（γ1 = %s）" % (params["road_condition"], gamma["gamma1"]),
        "运输距离：%s（γ2 = %s）" % (params["transport_distance"], gamma["gamma2"]),
        "最高行驶速度：%s（γ3 = %s）" % (params["speed_limit"], gamma["gamma3"]),
        "挂车车型：%s（γ4 = %s）" % (params["trailer_main"], gamma["gamma4"]),
        "a_x = %.3f m/s²，a_y = %.3f m/s²，a_z = %.3f m/s²"
        % (gamma["a_x"], gamma["a_y"], gamma["a_z"]),
        "二、配载重心校验",
    ]
    lines.extend([line for line in (loading_msg or "").splitlines() if line.strip()])

    for title, key in (("三、滑移分项完整验算", "slide_list"),
                       ("四、倾覆力矩分项完整验算", "turn_list")):
        lines.append(title)
        for item in results[key]:
            lines.append("【%s】 %s" % (item["name"],
                                       "✓ 合格" if item["ok"] else "✗ 不合格"))
            lines.extend(item.get("formula") or [])
            if item.get("desc"):
                lines.append(item["desc"])

    lines.append("五、系统综合安全结论")
    if results["safe"]:
        lines.append("✓ 全部滑移、倾覆分项均判定合格 → 绑扎系统【安全】")
    else:
        lines.append("✗ 存在滑移或倾覆分项不合格 → 绑扎系统【不安全】")
        lines.extend(results.get("suggest") or [])
    return "\n".join(lines)


def describe():
    """说明这个接口能做什么、字段怎么填，给对接方看。"""
    return {
        "api_version": API_VERSION,
        "actions": ["describe", "calculate", "render_view", "export_report"],
        "numeric_fields": {key: {"label": label, "unit": unit}
                           for key, (label, unit) in NUMERIC_FIELDS.items()},
        "positive_fields": list(POSITIVE_FIELDS),
        "enum_fields": {key: {"label": label, "values": list(values)}
                        for key, (label, values) in ENUM_FIELDS.items()},
        "slope_fields": {"slope_long": "道路纵坡，可带 % 号",
                         "slope_trans": "道路横坡，可带 % 号"},
        "optional_fields": {
            "axis_spacing": "挂车轴距（m），只影响三视图，缺省取规范默认值 %g"
                            % TRAILER_SPEC["axle_spacing_default"],
            "lash_table": "绑扎点，每行 6 个数：货物 X/Y/Z、挂车 X/Y/Z",
            "lash_points": "绑扎点的另一种写法，一组一个 cargo_pt / trailer_pt",
        },
        "result_fields": {
            "safe": "全部滑移、倾覆分项是否合格",
            "loading": "配载重心校验 {ok, message}",
            "results": "与界面同一份 get_all_check_result()",
        },
        "request_example": {"action": "calculate",
                            "model_path": "大件模型.trans_model"},
    }


def calculate(model):
    """跑一遍配载、滑移、倾覆验算。

    返回 {"safe", "loading", "results"}，其中 results 就是界面结果区用的那份
    get_all_check_result()，字段没有另起一套名字。
    """
    validator = _validator(model)
    loading_ok, loading_msg = validator.validate_loading()
    results = validator.get_all_check_result()
    return {
        "safe": results["safe"],
        "loading": {"ok": loading_ok, "message": loading_msg},
        "results": results,
    }


def render_view(model, save_path="three_view.png", dpi=150):
    """画三视图存成图片，返回图片路径。会用到 Matplotlib，界面不必启动。"""
    from .rendering.three_view import draw_three_view

    validator = _validator(model)
    return draw_three_view(validator, save_path, dpi=dpi)


def export_report(model, save_path, image_path=None, dpi=150, calc_text=None):
    """生成 Word 验算报告，返回报告路径。

    报告要插图，没给 image_path 就在报告旁边画一张同名 png；
    没给 calc_text 就按结果拼一份纯文本，内容与界面结果区同一套。
    """
    from .rendering.report import build_report

    validator = _validator(model)
    params = _params(model)
    results = validator.get_all_check_result()
    loading_ok, loading_msg = validator.validate_loading()

    image = image_path or os.path.splitext(save_path)[0] + ".png"
    if not os.path.exists(image):
        from .rendering.three_view import draw_three_view
        draw_three_view(validator, image, dpi=dpi)

    text = calc_text if calc_text is not None else _plain_calc_text(
        params, results, loading_msg)

    word_data = {key: params[key] for key in NUMERIC_FIELDS}
    word_data["axis_spacing"] = (params["axis_spacing"]
                                 or TRAILER_SPEC["axle_spacing_default"])
    word_data["a_x"] = results["gamma_info"]["a_x"]
    word_data["a_y"] = results["gamma_info"]["a_y"]
    word_data["a_z"] = results["gamma_info"]["a_z"]

    doc = build_report(word_data, params["pad"], params["trailer_main"],
                       params["trailer_sub"], _pct(params["slope_long"]),
                       _pct(params["slope_trans"]), params["wind_level"],
                       results["wind_info"], loading_msg, image, text,
                       speed_limit=params["speed_limit"],
                       road_condition=params["road_condition"],
                       transport_distance=params["transport_distance"])
    doc.save(save_path)
    return save_path


def _model_of(request):
    """取请求里的模型：直接在 body 里给，或者给个模型文件路径。"""
    if isinstance(request.get("model"), dict):
        return request["model"]
    path = request.get("model_path")
    if not path:
        raise ApiError("请求需要有 model（字典）或 model_path（模型文件路径）")
    if not os.path.exists(path):
        raise ApiError("模型文件不存在：%s" % path)
    return project.load_model(path)


def _act_calculate(request):
    return calculate(_model_of(request))


def _act_render_view(request):
    options = request.get("options") or {}
    return {"path": render_view(_model_of(request),
                                request.get("output") or "three_view.png",
                                dpi=int(options.get("dpi") or 150))}


def _act_export_report(request):
    options = request.get("options") or {}
    output = request.get("output") or "验算报告.docx"
    return {"path": export_report(_model_of(request), output,
                                  image_path=options.get("image"),
                                  dpi=int(options.get("dpi") or 150),
                                  calc_text=options.get("calc_text"))}


def _act_describe(request):
    return describe()


_ACTIONS = {
    "describe": _act_describe,
    "calculate": _act_calculate,
    "render_view": _act_render_view,
    "export_report": _act_export_report,
}


def run(request):
    """执行一次请求，结果包成 {"ok", "api_version", "action", result/error}。

    这是给外部程序用的统一入口：不抛异常，错误也走返回值，
    调用方只要看 ok 就够了。
    """
    action = request.get("action") or "calculate"
    handler = _ACTIONS.get(action)
    if handler is None:
        return _failure("unknown_action", "未知 action：%r，可选：%s"
                        % (action, "、".join(_ACTIONS)), action)
    try:
        return {"ok": True, "api_version": API_VERSION, "action": action,
                "result": handler(request)}
    except ApiError as err:
        return _failure("input", str(err), action, getattr(err, "field", None))
    except Exception as err:      # 绘图、写文件这些环节出错都归到这里
        return _failure("runtime", "%s: %s" % (type(err).__name__, err), action)


def _failure(kind, message, action, field=None):
    error = {"type": kind, "message": message}
    if field:
        error["field"] = field
    return {"ok": False, "api_version": API_VERSION, "action": action,
            "error": error}


def main(argv=None, prog=None):
    """命令行入口。JSON 写 stdout，过程信息不混进去，方便管道接。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:          # 老版本 Python 没有 reconfigure
        pass

    parser = argparse.ArgumentParser(
        prog=prog or "python -m app.api",
        description="公路大件运输绑扎验算系统的外部接口")
    parser.add_argument("action", nargs="?", default="describe",
                        choices=list(_ACTIONS), help="要执行的操作")
    parser.add_argument("model", nargs="?",
                        help="模型文件路径；给 - 表示从标准输入读 JSON")
    parser.add_argument("-o", "--output", help="输出文件路径（出图、报告用）")
    parser.add_argument("--image", help="报告里用的三视图，不给就自动画一张")
    parser.add_argument("--dpi", type=int, default=150, help="出图分辨率")
    parser.add_argument("--indent", type=int, default=2,
                        help="输出 JSON 的缩进，0 表示压成一行")
    args = parser.parse_args(argv)

    request = {"action": args.action, "options": {"dpi": args.dpi,
                                                  "image": args.image}}
    if args.model == "-":
        try:
            request["model"] = json.load(sys.stdin)
        except ValueError as err:
            result = _failure("input", "标准输入不是合法 JSON：%s" % err, args.action)
            json.dump(result, sys.stdout, ensure_ascii=False, indent=args.indent or None)
            sys.stdout.write("\n")
            return 2
    elif args.model:
        request["model_path"] = args.model
    if args.output:
        request["output"] = args.output

    result = run(request)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=args.indent or None)
    sys.stdout.write("\n")
    if result["ok"]:
        return 0
    return 2 if result["error"]["type"] in ("input", "unknown_action") else 1


if __name__ == "__main__":
    sys.exit(main())
