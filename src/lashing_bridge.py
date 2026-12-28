"""Local-only bridge for the lashing check module. One UTF-8 JSON document on stdio."""
import base64
import contextlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engines" / "lashing"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
os.environ.setdefault("MPLBACKEND", "Agg")

import config  # noqa: E402
from app import api as lash_api  # noqa: E402
from app.core.standards import (  # noqa: E402
    PAD_FRICTION,
    ROAD_CONDITION_GAMMA1,
    SPEED_LIMIT_GAMMA3,
    TRAILER_TYPE_GAMMA4,
    TRANSPORT_DISTANCE_GAMMA2,
    WIND_LEVEL_PRESSURE,
)
from app.rendering.three_view import draw_three_view  # noqa: E402

# ---- wording/typography helpers kept identical to the original result pane ----
_FONT_MATH = "'Microsoft YaHei','Times New Roman',serif"
_FONT_NUM = "Consolas,'Courier New',monospace"
_CN_SYMBOLS = [
    (re.compile(r"γ1(?![0-9])"), "γ<sub>1</sub>(道路)"),
    (re.compile(r"γ2(?![0-9])"), "γ<sub>2</sub>(距离)"),
    (re.compile(r"γ3(?![0-9])"), "γ<sub>3</sub>(限速)"),
    (re.compile(r"γ4(?![0-9])"), "γ<sub>4</sub>(车型)"),
]
_SUB_MARK = re.compile(r"_\{([^}]+)\}|_([A-Za-z0-9\u4e00-\u9fff]+)")
_SUP_MARK = re.compile(r"\^\{([^}]+)\}|\^([A-Za-z0-9])")
_ITAL_MARK = re.compile(r"\*([^*]+)\*")


def _esc_html(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _expr_html(s):
    s = _esc_html(s)
    for pat, rep in _CN_SYMBOLS:
        s = pat.sub(rep, s)
    s = _SUB_MARK.sub(lambda m: "<sub>%s</sub>" % (m.group(1) or m.group(2)), s)
    s = _SUP_MARK.sub(lambda m: "<sup>%s</sup>" % (m.group(1) or m.group(2)), s)
    s = _ITAL_MARK.sub(r"<i>\1</i>", s)
    return s


def _judge_desc(s):
    h = _expr_html(s)
    if "不合格" in str(s):
        return '<span style="color:#c53030;font-weight:bold;">%s</span>' % h
    if "合格" in str(s) or "安全" in str(s):
        return '<span style="color:#2f855a;font-weight:bold;">%s</span>' % h
    return h


def _collect_result_paragraphs(all_res, slope_long_val, slope_trans_val, wind_level,
                               pad, mu, road_condition, transport_distance, speed_limit,
                               trailer_main, load_msg):
    wind_info = all_res.get("wind_info", {}) or {}
    gamma_info = all_res.get("gamma_info", {}) or {}
    paras = []

    def add(html, margin=0):
        paras.append((html, margin))

    fm = "font-family:%s;font-size:10pt;color:#2d3748;" % _FONT_MATH
    num = "font-family:%s;color:#1a202c;" % _FONT_NUM
    title = "color:#1a365d;font-weight:bold;font-size:12pt;background-color:#ebf4ff;"

    add('<span style="%s">&nbsp;一、运输环境工况参数&nbsp;</span>' % title)
    alpha_x = math.degrees(math.atan(slope_long_val / 100.0))
    alpha_y = math.degrees(math.atan(slope_trans_val / 100.0))
    add('<span style="%s">道路纵坡：<span style="%s">%s%%</span>'
        '（坡度角 α<sub>x</sub> = arctan(%.3f) = %.3f°）</span>'
        % (fm, num, slope_long_val, slope_long_val / 100.0, alpha_x), 22)
    add('<span style="%s">道路横坡：<span style="%s">%s%%</span>'
        '（坡度角 α<sub>y</sub> = arctan(%.3f) = %.3f°）</span>'
        % (fm, num, slope_trans_val, slope_trans_val / 100.0, alpha_y), 22)
    add('<span style="%s">横风等级：%s（风压 <span style="%s">%s</span> N/m²，'
        'F_w = <span style="%s">%.2f</span> N，方向系数 s_w = %+d，+y 向右）</span>'
        % (fm, _esc_html(wind_level), num, wind_info.get("press", 0), num,
           wind_info.get("force", 0), wind_info.get("dir", 1)), 22)
    add('<span style="%s">衬垫类型：%s（μ = <span style="%s">%s</span>）</span>'
        % (fm, _esc_html(pad), num, mu), 22)
    add('<span style="%s">道路等级：%s（γ<sub>1</sub>(道路) = %s）</span>'
        % (fm, _esc_html(road_condition), gamma_info.get("gamma1")), 22)
    add('<span style="%s">运输距离：%s（γ<sub>2</sub>(距离) = %s）</span>'
        % (fm, _esc_html(transport_distance), gamma_info.get("gamma2")), 22)
    add('<span style="%s">最高行驶速度：%s（γ<sub>3</sub>(限速) = %s）</span>'
        % (fm, _esc_html(speed_limit), gamma_info.get("gamma3")), 22)
    add('<span style="%s">挂车车型：%s（γ<sub>4</sub>(车型) = %s）</span>'
        % (fm, _esc_html(trailer_main), gamma_info.get("gamma4")), 22)
    add('<span style="%s">a<sub>x</sub> = 9 m/s² × γ<sub>1</sub>(道路)·γ<sub>2</sub>(距离)·γ<sub>3</sub>(限速) = '
        '<span style="%s">%.3f</span> m/s²</span>' % (fm, num, gamma_info.get("a_x", 0)), 22)
    add('<span style="%s">a<sub>y</sub> = 4.9 m/s² × γ<sub>2</sub>(距离)·γ<sub>3</sub>(限速) = '
        '<span style="%s">%.3f</span> m/s²</span>' % (fm, num, gamma_info.get("a_y", 0)), 22)
    add('<span style="%s">a<sub>z</sub> = 2.94 m/s² × γ<sub>3</sub>(限速)·γ<sub>4</sub>(车型) = '
        '<span style="%s">%.3f</span> m/s²</span>' % (fm, num, gamma_info.get("a_z", 0)), 22)

    add('<span style="%s">&nbsp;二、配载重心校验&nbsp;</span>' % title)
    for line in (load_msg or "").splitlines():
        if line.strip():
            add('<span style="%s">%s</span>' % (fm, _expr_html(line)), 22)

    add('<span style="%s">&nbsp;三、滑移分项完整验算&nbsp;</span>' % title)
    add('<span style="color:#718096;font-size:9pt;">纵坡 / 横坡 / 横风耦合，惯性力按修正系数动态计算</span>', 22)
    for item in all_res.get("slide_list", []):
        ok = bool(item.get("ok", True))
        mark = ('<span style="color:#2f855a;font-weight:bold;">✓ 合格</span>' if ok
                else '<span style="color:#c53030;font-weight:bold;">✗ 不合格</span>')
        add('<span style="color:#2c5282;font-weight:bold;font-size:10.5pt;">【%s】 %s</span>'
            % (_esc_html(item.get("name", "")), mark), 22)
        for line in item.get("formula", []):
            add('<span style="%s">%s</span>' % (fm, _expr_html(line)), 44)
        if item.get("desc"):
            add('<span style="%s">%s</span>' % (fm, _judge_desc(item["desc"])), 44)

    add('<span style="%s">&nbsp;四、倾覆力矩分项完整验算&nbsp;</span>' % title)
    add('<span style="color:#718096;font-size:9pt;">坡度 + 横风 + 绑扎下压增抗耦合</span>', 22)
    for item in all_res.get("turn_list", []):
        ok = bool(item.get("ok", True))
        mark = ('<span style="color:#2f855a;font-weight:bold;">✓ 合格</span>' if ok
                else '<span style="color:#c53030;font-weight:bold;">✗ 不合格</span>')
        add('<span style="color:#2c5282;font-weight:bold;font-size:10.5pt;">【%s】 %s</span>'
            % (_esc_html(item.get("name", "")), mark), 22)
        for line in item.get("formula", []):
            add('<span style="%s">%s</span>' % (fm, _expr_html(line)), 44)
        if item.get("desc"):
            add('<span style="%s">%s</span>' % (fm, _judge_desc(item["desc"])), 44)

    add('<span style="%s">&nbsp;五、系统综合安全结论&nbsp;</span>' % title)
    if all_res.get("safe"):
        add('<span style="color:#2f855a;font-weight:bold;font-size:11pt;">'
            '✓ 全部滑移、倾覆分项均判定合格 → 绑扎系统【安全】</span>', 22)
    else:
        add('<span style="color:#c53030;font-weight:bold;font-size:11pt;">'
            '✗ 存在滑移或倾覆分项不合格 → 绑扎系统【不安全】</span>', 22)
        add('<span style="color:#2c5282;font-weight:bold;font-size:10.5pt;">整改推荐意见</span>', 22)
        for s in all_res.get("suggest", []):
            add('<span style="%s">· %s</span>' % (fm, _expr_html(s)), 44)
    return paras


def _write_tmp(data, suffix):
    fd, path = tempfile.mkstemp(prefix="cosco_lash_", suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return path


def op_options(_payload):
    return {
        "pads": list(PAD_FRICTION),
        "road_conditions": list(ROAD_CONDITION_GAMMA1),
        "transport_distances": list(TRANSPORT_DISTANCE_GAMMA2),
        "speed_limits": list(SPEED_LIMIT_GAMMA3),
        "wind_levels": list(WIND_LEVEL_PRESSURE),
        "trailer_mains": list(TRAILER_TYPE_GAMMA4),
        "trailer_subs": ["单纵列", "2纵列", "3纵列", "4纵列"],
        "acceptance": config.ACCEPTANCE_NOTE,
        "model_suffix": config.MODEL_SUFFIX,
        "title": config.WINDOW_TITLE,
    }


def _calc(model):
    validator = lash_api._validator(model)
    params = lash_api._params(model)
    load_ok, load_msg = validator.validate_loading()
    all_res = validator.get_all_check_result()
    return validator, params, load_ok, load_msg, all_res


def op_calculate(payload):
    model = payload.get("model") or {}
    validator, params, load_ok, load_msg, all_res = _calc(model)
    tmp = _write_tmp(b"", ".png")
    try:
        draw_three_view(validator, tmp, dpi=150)
        plate = "data:image/png;base64," + base64.b64encode(open(tmp, "rb").read()).decode("ascii")
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    paras = _collect_result_paragraphs(
        all_res, params["slope_long"], params["slope_trans"], params["wind_level"],
        params["pad"], PAD_FRICTION[params["pad"]], params["road_condition"],
        params["transport_distance"], params["speed_limit"], params["trailer_main"], load_msg)
    text = lash_api._plain_calc_text(params, all_res, load_msg)
    return {
        "safe": bool(all_res["safe"]),
        "state": "ok" if all_res["safe"] else "ng",
        "plate": plate,
        "paras": [{"html": h, "margin": m} for h, m in paras],
        "text": text,
        "loading": {"ok": bool(load_ok), "message": load_msg},
    }


def op_export_png(payload):
    model = payload.get("model") or {}
    validator = lash_api._validator(model)
    tmp = _write_tmp(b"", ".png")
    try:
        draw_three_view(validator, tmp, dpi=300)
        return {"content": base64.b64encode(open(tmp, "rb").read()).decode("ascii")}
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def op_export_report(payload):
    model = payload.get("model") or {}
    validator, params, _load_ok, load_msg, all_res = _calc(model)
    text = payload.get("calc_text") or lash_api._plain_calc_text(params, all_res, load_msg)
    work = tempfile.mkdtemp(prefix="cosco_lash_report_")
    try:
        img = os.path.join(work, "three_view.png")
        out = os.path.join(work, "report.docx")
        draw_three_view(validator, img, dpi=200)
        lash_api.export_report(model, out, image_path=img, calc_text=text)
        with open(out, "rb") as f:
            return {"content": base64.b64encode(f.read()).decode("ascii")}
    finally:
        shutil.rmtree(work, ignore_errors=True)


_ACTIONS = {
    "options": op_options,
    "calculate": op_calculate,
    "export_png": op_export_png,
    "export_report": op_export_report,
}


def main():
    try:
        payload = json.load(sys.stdin)
        with contextlib.redirect_stdout(sys.stderr):
            out = _ACTIONS[payload.get("action", "options")](payload)
        data = json.dumps(out, ensure_ascii=False, allow_nan=False, default=str)
    except Exception as exc:  # keep protocol: always one JSON object on stdout
        data = json.dumps({"error": (str(exc) or type(exc).__name__)[:2400]}, ensure_ascii=False)
    print(data)


if __name__ == "__main__":
    main()
