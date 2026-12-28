"""Local-only bridge for the road survey module. One UTF-8 JSON document on stdio."""
import base64
import contextlib
import json
import os
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engines" / "survey"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

import dbtransfer  # noqa: E402
import image_utils  # noqa: E402
import settings  # noqa: E402
from models import (  # noqa: E402
    Bridge,
    HighObstacle,
    OtherObstacle,
    Project,
    RoadObstacle,
)
from service import ConfigError, SurveyController  # noqa: E402

KINDS = ("bridge", "high", "road", "other")
PROJECT_FIELDS = (
    "project_name", "cargo_params", "vehicle_config", "surveyor", "survey_date",
    "start_point", "end_point", "distance", "remarks", "logistics_summary",
)
READONLY = {"id", "created_at", "updated_at", "km_numeric"}


def _projects_dir():
    os.makedirs(settings.PROJECTS_DIR, exist_ok=True)
    return settings.PROJECTS_DIR


def _project_path(name, must_exist=True):
    base = os.path.basename(str(name or "").strip())
    if not base:
        raise ValueError("缺少项目文件名")
    if not base.lower().endswith(".db"):
        base += ".db"
    if any(ch in base for ch in '<>:"/\\|?*') or base.startswith("."):
        raise ValueError("项目名称包含非法字符")
    path = os.path.abspath(os.path.join(_projects_dir(), base))
    root = os.path.abspath(_projects_dir())
    if not path.startswith(root + os.sep):
        raise ValueError("项目路径无效")
    if must_exist and not os.path.isfile(path):
        raise ValueError("项目文件不存在：" + base)
    return path, base


def _open(name):
    path, base = _project_path(name)
    ctl = SurveyController()
    ctl.open_project(path)
    if ctl.project is None:
        ctl.project = Project()
        ctl.project.project_name = os.path.splitext(base)[0]
        ctl.save_project(ctl.project)
    return ctl, base


def _snapshot(ctl):
    project = asdict(ctl.project) if ctl.project is not None else None
    if project is not None:
        route = project.get("route_map_path") or ""
        project["route_map_url"] = ctl._url_loader(route, 720) if route else None
    groups = {}
    for kind in KINDS:
        items = []
        for rec in ctl.list_obstacles(kind):
            d = asdict(rec)
            rels = image_utils.load_photo_paths(rec.photo_paths)
            d["photos"] = [{"rel": rel, "thumb": ctl._url_loader(rel, 200)} for rel in rels]
            items.append(d)
        items.sort(key=lambda x: (x.get("km_numeric") is None, x.get("km_numeric") or 0))
        groups[kind] = items
    return {
        "file": os.path.basename(ctl.db_path),
        "project": project,
        "obstacles": groups,
        "stats": ctl.stats(),
    }


def _b64(data):
    return base64.b64decode(data.split(",", 1)[-1])


def _temp_upload(filename, data):
    ext = os.path.splitext(str(filename or ""))[1].lower()
    if ext not in settings.ALLOW_EXT:
        raise ValueError("不支持的图片格式：" + (ext or "无扩展名"))
    raw = _b64(data)
    if len(raw) > 40 * 1024 * 1024:
        raise ValueError("图片过大，请压缩后再上传")
    fd, tmp = tempfile.mkstemp(prefix="cosco_survey_", suffix=ext)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    return tmp


def op_options(_payload):
    return {
        "app_title": settings.APP_TITLE,
        "app_version": settings.APP_VERSION,
        "company": settings.COMPANY,
        "max_photos": settings.MAX_PHOTOS,
        "bridge_types": list(settings.BRIDGE_TYPES),
        "road_standards": list(settings.ROAD_STANDARDS),
        "passage_measures": {
            "bridge": list(settings.PASSAGE_MEASURES),
            "high": list(settings.PASSAGE_MEASURES_HIGH),
            "road": list(settings.PASSAGE_MEASURES_ROAD),
            "other": list(settings.PASSAGE_MEASURES_OTHER),
        },
        "logo": bool(settings.LOGO),
        "watermark": bool(settings.WATERMARK),
    }


def op_list(_payload):
    os.makedirs(settings.PROJECTS_DIR, exist_ok=True)
    rows = []
    for fn in os.listdir(settings.PROJECTS_DIR):
        if not fn.lower().endswith(".db"):
            continue
        path = os.path.join(settings.PROJECTS_DIR, fn)
        name = os.path.splitext(fn)[0]
        updated = os.path.getmtime(path)
        try:
            ctl = SurveyController()
            ctl.open_project(path)
            if ctl.project is not None and ctl.project.project_name:
                name = ctl.project.project_name
            if ctl.project is not None and ctl.project.updated_at:
                updated = ctl.project.updated_at
            ctl.close()
        except Exception:
            pass
        rows.append({"file": fn, "project_name": name, "updated_at": updated})
    rows.sort(key=lambda r: str(r["updated_at"]), reverse=True)
    return {"projects": rows}


def op_create(payload):
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("请填写项目名称")
    _, base = _project_path(name, must_exist=False)
    path = os.path.join(_projects_dir(), base)
    if os.path.exists(path) and not payload.get("overwrite"):
        raise ValueError("同名项目已存在：" + base)
    if os.path.exists(path) and payload.get("overwrite"):
        os.remove(path)
    ctl = SurveyController()
    ctl.create_project(path)
    ctl.save_project(ctl.project)
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_open(payload):
    ctl, _ = _open(payload.get("file"))
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_snapshot(payload):
    ctl, _ = _open(payload.get("file"))
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_save_project(payload):
    ctl, _ = _open(payload.get("file"))
    incoming = payload.get("project") or {}
    proj = ctl.project or Project()
    for key in PROJECT_FIELDS:
        if key in incoming:
            setattr(proj, key, str(incoming.get(key) or ""))
    err = ctl.save_project(proj)
    if err:
        raise ValueError(err)
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_obstacle_save(payload):
    ctl, _ = _open(payload.get("file"))
    kind = payload.get("kind")
    if kind not in KINDS:
        raise ValueError("未知障碍类型")
    data = dict(payload.get("data") or {})
    photos = data.get("photo_paths") or []
    if isinstance(photos, str):
        photos = image_utils.load_photo_paths(photos)
    data["photo_paths"] = json.dumps([p for p in photos if p], ensure_ascii=False)
    oid = payload.get("id")
    if oid:
        ctl.update_obstacle(kind, int(oid), data)
    else:
        ctl.insert_obstacle(kind, data)
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_obstacle_delete(payload):
    ctl, _ = _open(payload.get("file"))
    kind = payload.get("kind")
    if kind not in KINDS:
        raise ValueError("未知障碍类型")
    ctl.delete_obstacle(kind, int(payload.get("id")))
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_upload_photo(payload):
    ctl, _ = _open(payload.get("file"))
    tmp = _temp_upload(payload.get("filename"), payload.get("data"))
    try:
        rel = ctl.upload_photo(tmp)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    ctl.close()
    return {"rel": rel, "thumb": ctl._url_loader(rel, 200)}


def op_set_route(payload):
    ctl, _ = _open(payload.get("file"))
    tmp = _temp_upload(payload.get("filename"), payload.get("data"))
    try:
        rel = ctl.upload_photo(tmp)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    proj = ctl.project or Project()
    proj.route_map_path = rel
    err = ctl.save_project(proj)
    if err:
        raise ValueError(err)
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_clear(payload):
    ctl, _ = _open(payload.get("file"))
    ctl.clear_all()
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_config(payload):
    if "logo" in payload:
        settings.set_logo(bool(payload.get("logo")))
    if "watermark" in payload:
        settings.set_watermark(bool(payload.get("watermark")))
    return {"logo": bool(settings.LOGO), "watermark": bool(settings.WATERMARK)}


def _report_name(ctl, suffix):
    name = (ctl.project.project_name if ctl.project and ctl.project.project_name else "报告") or "报告"
    name = "".join(ch for ch in name if ch not in '<>:"/\\|?*').strip() or "报告"
    return name + suffix


def op_report_preview(payload):
    ctl, _ = _open(payload.get("file"))
    html = ctl.build_report_html()
    ctl.close()
    return {"html": html}


def op_export_word(payload):
    ctl, _ = _open(payload.get("file"))
    data = ctl.build_word_bytes()
    name = _report_name(ctl, "_道路勘测报告.docx")
    ctl.close()
    return {"name": name, "content": base64.b64encode(data).decode("ascii")}


def op_export_pdf(payload):
    ctl, _ = _open(payload.get("file"))
    data = ctl.build_word_bytes()
    name = _report_name(ctl, "_道路勘测报告.pdf")
    work = tempfile.mkdtemp(prefix="cosco_survey_pdf_")
    try:
        docx_path = os.path.join(work, "report.docx")
        pdf_path = os.path.join(work, "report.pdf")
        with open(docx_path, "wb") as f:
            f.write(data)
        ok, err = ctl.convert_docx_to_pdf(docx_path, pdf_path)
        if not ok or not os.path.isfile(pdf_path):
            raise RuntimeError("PDF 转换失败：%s" % (err or "未检测到可用的 Word/WPS/LibreOffice"))
        with open(pdf_path, "rb") as f:
            content = base64.b64encode(f.read()).decode("ascii")
    finally:
        import shutil
        shutil.rmtree(work, ignore_errors=True)
        ctl.close()
    return {"name": name, "content": content}


def op_export_json(payload):
    ctl, _ = _open(payload.get("file"))
    text = ctl.export_json()
    ctl.close()
    return {"name": "道路勘测数据备份.json", "text": text}


def op_import_json(payload):
    ctl, _ = _open(payload.get("file"))
    ctl.import_json(payload.get("text") or "")
    snap = _snapshot(ctl)
    ctl.close()
    return snap


def op_export_db(payload):
    ctl, _ = _open(payload.get("file"))
    fd, tmp = tempfile.mkstemp(prefix="cosco_survey_", suffix=".db")
    os.close(fd)
    os.remove(tmp)
    try:
        ctl.export_db(tmp)
        with open(tmp, "rb") as f:
            content = base64.b64encode(f.read()).decode("ascii")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
        ctl.close()
    return {"name": "道路勘测数据.db", "content": content}


def op_export_bundle(payload):
    ctl, _ = _open(payload.get("file"))
    fd, tmp = tempfile.mkstemp(prefix="cosco_survey_", suffix=".zip")
    os.close(fd)
    os.remove(tmp)
    try:
        ctl.export_bundle(tmp)
        with open(tmp, "rb") as f:
            content = base64.b64encode(f.read()).decode("ascii")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
        ctl.close()
    return {"name": "道路勘测带图备份.zip", "content": content}


def op_import_db(payload):
    ctl, _ = _open(payload.get("file"))
    filename = str(payload.get("filename") or "")
    raw = _b64(payload.get("data") or "")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".db", ".zip"):
        raise ValueError("仅支持 .db 或 .zip 备份文件")
    fd, tmp = tempfile.mkstemp(prefix="cosco_survey_import_", suffix=ext)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    try:
        if ext == ".zip":
            ctl.import_bundle(tmp)
        else:
            ctl.import_db_file(tmp)
        snap = _snapshot(ctl)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
        ctl.close()
    return snap


_ACTIONS = {
    "options": op_options,
    "list": op_list,
    "create": op_create,
    "open": op_open,
    "snapshot": op_snapshot,
    "save_project": op_save_project,
    "obstacle_save": op_obstacle_save,
    "obstacle_delete": op_obstacle_delete,
    "upload_photo": op_upload_photo,
    "set_route": op_set_route,
    "clear": op_clear,
    "config": op_config,
    "report_preview": op_report_preview,
    "export_word": op_export_word,
    "export_pdf": op_export_pdf,
    "export_json": op_export_json,
    "import_json": op_import_json,
    "export_db": op_export_db,
    "export_bundle": op_export_bundle,
    "import_db": op_import_db,
}


def main():
    try:
        payload = json.load(sys.stdin)
        with contextlib.redirect_stdout(sys.stderr):
            out = _ACTIONS[payload.get("action", "options")](payload)
        data = json.dumps(out, ensure_ascii=False, allow_nan=False, default=str)
    except ConfigError as exc:
        data = json.dumps({"error": str(exc)[:2400]}, ensure_ascii=False)
    except Exception as exc:
        data = json.dumps({"error": (str(exc) or type(exc).__name__)[:2400]}, ensure_ascii=False)
    print(data)


if __name__ == "__main__":
    main()
