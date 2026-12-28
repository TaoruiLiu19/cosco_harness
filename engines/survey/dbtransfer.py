"""
兼容数据库(.db) 导入 / 导出

用途：把当前项目导出为通用表结构的 .db 文件，各表字段与下方定义一一对应；
产出的 .db 可供同类客户端直接打开；也能读取同表结构的 .db 回写本系统。

零第三方依赖，仅用标准库 sqlite3。
"""
import sqlite3
import os

from models import (Project, Bridge, HighObstacle,
                    RoadObstacle, OtherObstacle)


# 兼容库各表字段（保持通用表结构，便于跨客户端读写）
_PROJ = ["id", "project_name", "cargo_params", "vehicle_config", "surveyor",
         "survey_date", "start_point", "end_point", "distance", "remarks",
         "logistics_summary", "route_map_path", "created_at", "updated_at"]
_BRIDGE = ["id", "name", "km_value", "km_numeric", "road_number", "span",
           "width", "rail_height", "beam_thickness", "bridge_type",
           "passage_measure", "modification_type", "suggestions",
           "photo_paths", "created_at", "updated_at"]
_HIGH = ["id", "name", "km_value", "km_numeric", "road_number", "min_height",
         "passage_measure", "description", "photo_paths", "created_at", "updated_at"]
_ROAD = ["id", "name", "km_value", "km_numeric", "road_number", "road_standard",
         "road_data", "passage_measure", "description", "photo_paths",
         "created_at", "updated_at"]
_OTHER = ["id", "name", "km_value", "km_numeric", "road_number",
          "road_height_difference", "modification_type", "description",
          "photo_paths", "created_at", "updated_at"]
_OBSGEN = ["id", "obstacle_type", "name", "km_value", "km_numeric",
           "road_number", "min_height", "modification_type", "description",
           "photo_paths", "created_at", "updated_at"]

_DDL = {
    "projects": "(id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT, cargo_params TEXT, "
                "vehicle_config TEXT, surveyor TEXT, survey_date TEXT, start_point TEXT, "
                "end_point TEXT, distance TEXT, remarks TEXT, logistics_summary TEXT, "
                "route_map_path TEXT, created_at TEXT, updated_at TEXT)",
    "bridges": "(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, km_value TEXT, km_numeric REAL, "
               "road_number TEXT, span TEXT, width TEXT, rail_height TEXT, beam_thickness TEXT, "
               "bridge_type TEXT, passage_measure TEXT, modification_type TEXT, suggestions TEXT, "
               "photo_paths TEXT, created_at TEXT, updated_at TEXT)",
    "obstacles": "(id INTEGER PRIMARY KEY AUTOINCREMENT, obstacle_type TEXT, name TEXT, "
                 "km_value TEXT, km_numeric REAL, road_number TEXT, min_height TEXT, "
                 "modification_type TEXT, description TEXT, photo_paths TEXT, "
                 "created_at TEXT, updated_at TEXT)",
    "high_obstacles": "(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, km_value TEXT, "
                      "km_numeric REAL, road_number TEXT, min_height TEXT, passage_measure TEXT, "
                      "description TEXT, photo_paths TEXT, created_at TEXT, updated_at TEXT)",
    "road_obstacles": "(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, km_value TEXT, "
                      "km_numeric REAL, road_number TEXT, road_standard TEXT, road_data TEXT, "
                      "passage_measure TEXT, description TEXT, photo_paths TEXT, "
                      "created_at TEXT, updated_at TEXT)",
    "other_obstacles": "(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, km_value TEXT, "
                       "km_numeric REAL, road_number TEXT, road_height_difference TEXT, "
                       "modification_type TEXT, description TEXT, photo_paths TEXT, "
                       "created_at TEXT, updated_at TEXT)",
    "detail_notes": "(id INTEGER PRIMARY KEY AUTOINCREMENT, km_value TEXT, km_numeric REAL, "
                    "road_number TEXT, note TEXT, photo_paths TEXT, created_at TEXT, updated_at TEXT)",
}
_TABLES = ["projects", "bridges", "high_obstacles", "road_obstacles",
           "other_obstacles", "obstacles", "detail_notes"]


def _check_src(src_path):
    """确认是 sqlite 数据库且含 projects 表，否则抛 ValueError"""
    if not os.path.isfile(src_path):
        raise ValueError("不是有效的数据库文件")
    con = sqlite3.connect(src_path)
    try:
        cur = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")
        tabs = {r[0] for r in cur.fetchall()}
        if "projects" not in tabs:
            raise ValueError("数据库结构不兼容：缺少 projects 表")
        return tabs
    finally:
        con.close()


def export_to_compatible(db, dest_path):
    """把当前数据库导出为兼容库(.db)文件。
    db: 本系统的 DatabaseManager（读其底层 conn）。
    """
    src = db.conn
    con = sqlite3.connect(dest_path)
    try:
        cur = con.cursor()
        for t in _TABLES:
            cur.execute("CREATE TABLE " + t + _DDL[t])

        # projects
        cur.execute("INSERT INTO projects (" + ",".join(_PROJ) + ") VALUES (" +
                    ",".join("?" * len(_PROJ)) + ")",
                    _pick_row(src.execute("SELECT id, project_name, cargo_params, vehicle_config, "
                                          "surveyor, survey_date, start_point, end_point, distance, "
                                          "remarks, logistics_summary, route_map_path, created_at, "
                                          "updated_at FROM projects LIMIT 1")))

        cur = _copy_table(con, src, "bridges", _BRIDGE,
                          src_cols=("id", "name", "km_value", "km_numeric", "road_number",
                                    "span", "width", "rail_height", "beam_thickness",
                                    "bridge_type", "passage_measure", "modification_type",
                                    "suggestions", "photo_paths", "created_at", "updated_at"))
        cur = _copy_table(con, src, "high_obstacles", _HIGH)
        cur = _copy_table(con, src, "road_obstacles", _ROAD)

        # other_obstacles：本系统 obstacle_data/passage_measure -> 兼容库 road_height_difference/modification_type
        src_cols = ("id", "name", "km_value", "km_numeric", "road_number",
                    "obstacle_data", "passage_measure", "description",
                    "photo_paths", "created_at", "updated_at")
        dst_cols = ("id", "name", "km_value", "km_numeric", "road_number",
                    "road_height_difference", "modification_type", "description",
                    "photo_paths", "created_at", "updated_at")
        cur = _copy_table(con, src, "other_obstacles", dst_cols, src_cols=src_cols)

        cur = _copy_table(con, src, "detail_notes", ("id", "km_value", "km_numeric",
                                                     "road_number", "note", "photo_paths",
                                                     "created_at", "updated_at"))

        con.commit()
    finally:
        con.close()


def _pick_row(cursor):
    row = cursor.fetchone()
    return tuple(row) if row else (None,) * 0


def _copy_table(dst_con, src_con, table, dst_cols, src_cols=None):
    """把源表的指定列复制到目标表。
    源表缺失的列以 NULL 补位（避免整表白场/静默丢数据）；源表本身不存在则跳过该表；
    复制出错直接抛出，不静默吞掉。"""
    src_cols = list(src_cols or dst_cols)
    dst_cols = list(dst_cols)
    has = [r[0] for r in src_con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))]
    if not has:
        return dst_con.cursor()
    have_cols = {r[1] for r in src_con.execute("PRAGMA table_info(" + table + ")")}
    sel = [c if c in have_cols else "NULL AS %s" % c for c in src_cols]
    src_sql = "SELECT " + ",".join(sel) + " FROM " + table
    dst_sql = ("INSERT INTO " + table + " (" + ",".join(dst_cols) + ") VALUES (" +
               ",".join("?" * len(dst_cols)) + ")")
    cur = dst_con.cursor()
    for row in src_con.execute(src_sql):
        cur.execute(dst_sql, tuple(row))
    return cur


def import_from_compatible(db, src_path):
    """读取兼容库(.db)，覆盖写入本系统数据库。
    返回导入统计 dict。
    """
    tabs = _check_src(src_path)
    con = sqlite3.connect(src_path)
    con.row_factory = sqlite3.Row
    # 原子导入：先清空后写入全部放在一个批次里，任一环节失败则整体回滚，保留原有数据
    db.begin_batch()
    _committed = False
    try:
        db.clear_all_data()
        now = _now()

        # 项目
        if "projects" in tabs:
            row = _first(con, "projects")
            if row:
                db.insert_project(Project(
                    project_name=_s(row["project_name"]),
                    cargo_params=_s(row["cargo_params"]),
                    vehicle_config=_s(row["vehicle_config"]),
                    surveyor=_s(row["surveyor"]),
                    survey_date=_s(row["survey_date"]),
                    start_point=_s(row["start_point"]),
                    end_point=_s(row["end_point"]),
                    distance=_s(row["distance"]),
                    remarks=_s(row["remarks"]),
                    logistics_summary=_s(row["logistics_summary"]),
                    route_map_path=_s(row["route_map_path"]),
                    created_at=_s(row["created_at"]) or now,
                    updated_at=_s(row["updated_at"]) or now))

        counts = {"bridge": 0, "high": 0, "road": 0, "other": 0}
        if "bridges" in tabs:
            for r in con.execute("SELECT * FROM bridges"):
                db.insert_bridge(Bridge(
                    name=_s(r["name"]), km_value=_s(r["km_value"]),
                    km_numeric=_f(_g(r, "km_numeric")),
                    road_number=_s(r["road_number"]), span=_s(_g(r, "span")),
                    width=_s(_g(r, "width")),
                    rail_height=_s(_g(r, "rail_height")),
                    beam_thickness=_s(_g(r, "beam_thickness")),
                    bridge_type=_s(_g(r, "bridge_type")),
                    passage_measure=_s(_g(r, "passage_measure")),
                    modification_type=_s(_g(r, "modification_type")),
                    suggestions=_s(_g(r, "suggestions")),
                    photo_paths=_s(r["photo_paths"]),
                    created_at=_s(r["created_at"]) or now,
                    updated_at=_s(r["updated_at"]) or now))
                counts["bridge"] += 1
        if "high_obstacles" in tabs:
            for r in con.execute("SELECT * FROM high_obstacles"):
                db.insert_high_obstacle(HighObstacle(
                    name=_s(r["name"]), km_value=_s(r["km_value"]),
                    km_numeric=_f(_g(r, "km_numeric")),
                    road_number=_s(r["road_number"]),
                    min_height=_s(r["min_height"]),
                    passage_measure=_s(_g(r, "passage_measure")),
                    description=_s(r["description"]),
                    photo_paths=_s(r["photo_paths"]),
                    created_at=_s(r["created_at"]) or now,
                    updated_at=_s(r["updated_at"]) or now))
                counts["high"] += 1
        if "road_obstacles" in tabs:
            for r in con.execute("SELECT * FROM road_obstacles"):
                db.insert_road_obstacle(RoadObstacle(
                    name=_s(r["name"]), km_value=_s(r["km_value"]),
                    km_numeric=_f(_g(r, "km_numeric")),
                    road_number=_s(r["road_number"]),
                    road_standard=_s(_g(r, "road_standard")),
                    road_data=_s(_g(r, "road_data")),
                    passage_measure=_s(_g(r, "passage_measure")),
                    description=_s(r["description"]),
                    photo_paths=_s(r["photo_paths"]),
                    created_at=_s(r["created_at"]) or now,
                    updated_at=_s(r["updated_at"]) or now))
                counts["road"] += 1
        if "other_obstacles" in tabs:
            for r in con.execute("SELECT * FROM other_obstacles"):
                # 兼容库 road_height_difference/modification_type -> obstacle_data/passage_measure
                db.insert_other_obstacle(OtherObstacle(
                    name=_s(r["name"]), km_value=_s(r["km_value"]),
                    km_numeric=_f(_g(r, "km_numeric")),
                    road_number=_s(r["road_number"]),
                    obstacle_data=_s(_g(r, "road_height_difference") or _g(r, "obstacle_data")),
                    passage_measure=_s(_g(r, "modification_type") or _g(r, "passage_measure")),
                    description=_s(r["description"]),
                    photo_paths=_s(r["photo_paths"]),
                    created_at=_s(r["created_at"]) or now,
                    updated_at=_s(r["updated_at"]) or now))
                counts["other"] += 1
        if "detail_notes" in tabs:
            notes = []
            for r in con.execute("SELECT * FROM detail_notes"):
                notes.append({
                    "km_value": _s(r["km_value"]), "km_numeric": _f(_g(r, "km_numeric")),
                    "road_number": _s(r["road_number"]), "note": _s(r["note"]),
                    "photo_paths": _s(r["photo_paths"]),
                })
            db.replace_detail_notes(notes)
        db.commit_batch()
        _committed = True
        return counts
    finally:
        if not _committed:
            try:
                db.rollback_batch()
            except Exception:
                pass
        con.close()


def _first(con, table):
    for r in con.execute("SELECT * FROM " + table + " LIMIT 1"):
        return r
    return None


def _g(row, key):
    try:
        return row[key]
    except (IndexError, KeyError):
        return None


def _s(v):
    return v if v is not None else ""


def _f(v):
    try:
        return float(v) if v not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def _now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")