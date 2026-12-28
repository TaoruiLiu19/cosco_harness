"""Local equivalents of the stability editor's requests. No HTTP listener."""
import base64, os, sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engines/stability"))

def binary(data,mime):
    return dict(blob=base64.b64encode(data).decode("ascii"),mime=mime)

def dispatch(req):
    if req["path"].startswith("/api/draft/"):
        return drafts(req["path"].split("/")[-1],req["data"])
    from app.assessment_presentation import calculate_with_presentation
    from app.service import calculate,check_beam_input,check_manual_layout,preview_hydraulic_layout
    from app.core.beam import convert_support_coordinates
    from app.measurements import measure
    from app.comparison import compare_models
    from app.route_table import parse_route_table,route_table_template
    route=urlsplit(req["path"])
    path=route.path.removeprefix("/api/")
    data=req.get("data")
    methods={"measure":measure,"calculate":calculate,"calculate-presentation":calculate_with_presentation,
        "layout-preview":preview_hydraulic_layout,"manual-layout-check":check_manual_layout,
        "beam-input-check":check_beam_input,"beam-support-conversion":convert_support_coordinates,"compare":compare_models}
    if path in methods:
        return methods[path](data)
    if path=="route-table":
        return {**parse_route_table(base64.b64decode(data,validate=True)),"max_model_bytes":100000}
    if path=="route-table-template":
        return binary(route_table_template(),"text/csv")
    if path=="read-project":
        import json
        from app.project_file import editor_model,decode_project
        return editor_model(decode_project(json.dumps(data).encode()))
    if path=="verify":
        from backend.review_archive import verify_review_archive
        return verify_review_archive(Path(data))
    if path.startswith("library/"):
        from app.library import Library
        library=Library(Path(os.environ["COSCO_DATA"])/"StabilityLibrary")
        action=path.partition("/")[2]
        method={"list":library.list,"add":library.add,"remove":library.remove,"read":library.read}[action]
        return {"value":method(*data)}
    if path.startswith("export/"):
        from backend.export import render,EXPORT_KINDS,CAD_EXPORT_KINDS
        kind=path.partition("/")[2]
        if kind not in EXPORT_KINDS:raise ValueError("未知导出格式")
        opt=parse_qs(route.query,strict_parsing=True)
        section=opt.get("section",[None])[0]
        content=render(data,kind,circuit=opt.get("circuit",[None])[0],section=int(section) if section else None)
        mime="application/dxf" if kind in CAD_EXPORT_KINDS else "text/csv" if kind.endswith("_csv") else "application/octet-stream" if kind in ("report","review_zip") else "image/png"
        return binary(content,mime)
    raise ValueError("未知的稳定性操作")

def drafts(action,payload):
    """Store editable drafts separately from the portable program and named projects."""
    import sqlite3, json, uuid
    from datetime import datetime,timezone
    from contextlib import closing
    folder=Path(os.environ["COSCO_DATA"])/"StabilityLibrary"
    folder.mkdir(exist_ok=True,parents=True)
    active=payload["id"]
    args=payload["args"]
    with closing(sqlite3.connect(folder/"drafts.sqlite3")) as db,db:
        db.execute("CREATE TABLE IF NOT EXISTS drafts (id TEXT PRIMARY KEY, saved_at TEXT, title TEXT, source_name TEXT, page INTEGER, model TEXT, digest TEXT)")
        if action=="write":
            model,page,source=args[:3]
            db.execute("INSERT OR REPLACE INTO drafts VALUES(?,?,?,?,?,?,?)",(active,datetime.now(timezone.utc).isoformat(),str(model.get("case_name") or "未命名工程"),source,int(page),json.dumps(model,allow_nan=False),uuid.uuid4().hex))
            return {}
        if action=="list":
            return [dict(id=k,saved_at=d,title=t,source_name=s) for k,d,t,s in db.execute("SELECT id,saved_at,title,source_name FROM drafts WHERE id<>? ORDER BY saved_at DESC",(active,))]
        if action in ("clear","discard"):
            db.execute("DELETE FROM drafts WHERE id=?",(active if action=="clear" else args[0],))
            return {}
        if action in ("preview","restore"):
            record=db.execute("SELECT page,source_name,model,digest FROM drafts WHERE id=?",(args[0],)).fetchone()
            if not record or (action=="restore" and record[3]!=args[1]):raise ValueError("草稿已更新，请重新选择。")
            return dict(page=record[0],source_name=record[1],model=json.loads(record[2]),digest=record[3])
        if action=="confirm":
            if db.execute("SELECT 1 FROM drafts WHERE id=? AND digest=?",(args[0],args[1])).fetchone() is None:raise ValueError("原草稿已变化。")
            db.execute("DELETE FROM drafts WHERE id=?",(active,))
            db.execute("UPDATE drafts SET id=? WHERE id=?",(active,args[0]))
            return {}
        raise ValueError("不支持的草稿操作。")
