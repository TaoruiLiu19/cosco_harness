"""
SQLite数据库管理
"""
import sqlite3
import json
from typing import List, Optional
from models import Project, Bridge, HighObstacle, RoadObstacle, OtherObstacle
from image_utils import extract_km_numeric

class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = None
        self._batch = 0   # >0 时写操作延迟提交，由 begin/commit/rollback_batch 控制（原子导入用）
        self.connect()
        self.init_database()

    def _maybe_commit(self):
        if self._batch <= 0:
            self.conn.commit()

    def begin_batch(self):
        """开始原子批次：期间所有写操作不立即提交"""
        self._batch += 1

    def commit_batch(self):
        """提交原子批次；无挂起批次时直接提交"""
        self._batch -= 1
        if self._batch <= 0:
            self._batch = 0
            self.conn.commit()

    def rollback_batch(self):
        """回滚原子批次，撤销批次内所有未提交写入"""
        self._batch -= 1
        if self._batch <= 0:
            self._batch = 0
            self.conn.rollback()
    
    def connect(self):
        """连接数据库"""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
    
    def close(self):
        """关闭数据库"""
        if self.conn:
            self.conn.close()
    
    def init_database(self):
        """初始化数据库表"""
        cursor = self.conn.cursor()
        
        # 项目表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name TEXT NOT NULL,
                cargo_params TEXT,
                vehicle_config TEXT,
                surveyor TEXT,
                survey_date TEXT,
                start_point TEXT,
                end_point TEXT,
                distance TEXT,
                remarks TEXT,
                logistics_summary TEXT,
                route_map_path TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # 桥梁表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bridges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                km_value TEXT,
                km_numeric REAL,
                road_number TEXT,
                span TEXT,
                width TEXT,
                rail_height TEXT,
                beam_thickness TEXT,
                bridge_type TEXT,
                passage_measure TEXT,
                modification_type TEXT,
                suggestions TEXT,
                description TEXT,
                photo_paths TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # 高空障碍表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS high_obstacles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                km_value TEXT,
                km_numeric REAL,
                road_number TEXT,
                min_height TEXT,
                passage_measure TEXT,
                description TEXT,
                photo_paths TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # 道路障碍表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS road_obstacles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                km_value TEXT,
                km_numeric REAL,
                road_number TEXT,
                road_standard TEXT,
                road_data TEXT,
                passage_measure TEXT,
                description TEXT,
                photo_paths TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # 其他障碍表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS other_obstacles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                km_value TEXT,
                km_numeric REAL,
                road_number TEXT,
                obstacle_data TEXT,
                passage_measure TEXT,
                description TEXT,
                photo_paths TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # 第五节详细叙述表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS detail_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                km_value TEXT,
                km_numeric REAL,
                road_number TEXT,
                note TEXT,
                photo_paths TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)

        self._maybe_commit()
        self._migrate_columns()

    # 早期版本导出的数据库可能缺少新增列（例如桥梁表的 description）。
    # 启动时检测并补足，避免导入新版带图备份包时出现 "no column named ..." 报错。
    _SCHEMA_COLUMNS = {
        "bridges": {"name", "km_value", "km_numeric", "road_number", "span", "width",
                    "rail_height", "beam_thickness", "bridge_type", "passage_measure",
                    "modification_type", "suggestions", "description", "photo_paths",
                    "created_at", "updated_at"},
        "high_obstacles": {"name", "km_value", "km_numeric", "road_number", "min_height",
                           "passage_measure", "description", "photo_paths",
                           "created_at", "updated_at"},
        "road_obstacles": {"name", "km_value", "km_numeric", "road_number", "road_standard",
                           "road_data", "passage_measure", "description", "photo_paths",
                           "created_at", "updated_at"},
        "other_obstacles": {"name", "km_value", "km_numeric", "road_number", "obstacle_data",
                            "passage_measure", "description", "photo_paths",
                            "created_at", "updated_at"},
        "detail_notes": {"km_value", "km_numeric", "road_number", "note", "photo_paths",
                         "created_at", "updated_at"},
    }

    def _migrate_columns(self):
        """为已存在的旧结构表补齐缺失列（新列默认 TEXT，km_numeric 为 REAL）。"""
        cursor = self.conn.cursor()
        for table, cols in self._SCHEMA_COLUMNS.items():
            try:
                have = {r[1] for r in cursor.execute("PRAGMA table_info(%s)" % table)}
            except Exception:
                continue
            for col in cols - have:
                ctype = "REAL" if col == "km_numeric" else "TEXT"
                try:
                    cursor.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, ctype))
                except Exception:
                    pass
        self._maybe_commit()
    
    # 项目操作
    
    def insert_project(self, project: Project) -> int:
        """插入项目"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO projects 
            (project_name, cargo_params, vehicle_config, surveyor, survey_date, 
             start_point, end_point, distance, remarks, logistics_summary, 
             route_map_path, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project.project_name, project.cargo_params, project.vehicle_config,
            project.surveyor, project.survey_date, project.start_point,
            project.end_point, project.distance, project.remarks,
            project.logistics_summary, project.route_map_path,
            project.created_at, project.updated_at
        ))
        self._maybe_commit()
        return cursor.lastrowid
    
    def get_project(self) -> Optional[Project]:
        """获取项目"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM projects LIMIT 1")
        row = cursor.fetchone()
        if row:
            return Project(
                id=row['id'],
                project_name=row['project_name'],
                cargo_params=row['cargo_params'],
                vehicle_config=row['vehicle_config'],
                surveyor=row['surveyor'],
                survey_date=row['survey_date'],
                start_point=row['start_point'],
                end_point=row['end_point'],
                distance=row['distance'],
                remarks=row['remarks'],
                logistics_summary=row['logistics_summary'],
                route_map_path=row['route_map_path'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None
    
    def update_project(self, project: Project):
        """更新项目"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE projects SET
            project_name=?, cargo_params=?, vehicle_config=?, surveyor=?,
            survey_date=?, start_point=?, end_point=?, distance=?,
            remarks=?, logistics_summary=?, route_map_path=?, updated_at=?
            WHERE id=?
        """, (
            project.project_name, project.cargo_params, project.vehicle_config,
            project.surveyor, project.survey_date, project.start_point,
            project.end_point, project.distance, project.remarks,
            project.logistics_summary, project.route_map_path,
            project.updated_at, project.id
        ))
        self._maybe_commit()
    
    # 桥梁操作
    
    def insert_bridge(self, bridge: Bridge) -> int:
        """插入桥梁"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO bridges
            (name, km_value, km_numeric, road_number, span, width, rail_height,
             beam_thickness, bridge_type, passage_measure, modification_type, suggestions,
             description, photo_paths, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            bridge.name, bridge.km_value, bridge.km_numeric, bridge.road_number,
            bridge.span, bridge.width, bridge.rail_height, bridge.beam_thickness,
            bridge.bridge_type, bridge.passage_measure, bridge.modification_type,
            bridge.suggestions, bridge.description, bridge.photo_paths, bridge.created_at, bridge.updated_at
        ))
        self._maybe_commit()
        return cursor.lastrowid
    
    def _sorted_by_km(self, items):
        """重算 km_numeric（导入库该列常为缺失/0），并按其升序排序，保证任意来源数据都按K正确排序"""
        for _o in items:
            _o.km_numeric = extract_km_numeric(_o.km_value)
        items.sort(key=lambda _o: _o.km_numeric)
        return items

    def get_bridges(self) -> List[Bridge]:
        """获取所有桥梁（按K值排序）"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM bridges ORDER BY km_numeric ASC")
        bridges = []
        for row in cursor.fetchall():
            bridges.append(Bridge(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                span=row['span'],
                width=row['width'],
                rail_height=row['rail_height'],
                beam_thickness=row['beam_thickness'],
                bridge_type=row['bridge_type'],
                passage_measure=row['passage_measure'],
                modification_type=row['modification_type'],
                suggestions=row['suggestions'],
                description=row['description'] if 'description' in row.keys() else '',
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            ))
        return self._sorted_by_km(bridges)
    
    def get_bridge(self, bridge_id: int) -> Optional[Bridge]:
        """获取单个桥梁"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM bridges WHERE id=?", (bridge_id,))
        row = cursor.fetchone()
        if row:
            return Bridge(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                span=row['span'],
                width=row['width'],
                rail_height=row['rail_height'],
                beam_thickness=row['beam_thickness'],
                bridge_type=row['bridge_type'],
                passage_measure=row['passage_measure'],
                modification_type=row['modification_type'],
                suggestions=row['suggestions'],
                description=row['description'] if 'description' in row.keys() else '',
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None
    
    def update_bridge(self, bridge: Bridge):
        """更新桥梁"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE bridges SET
            name=?, km_value=?, km_numeric=?, road_number=?, span=?, width=?,
            rail_height=?, beam_thickness=?, bridge_type=?, passage_measure=?,
            modification_type=?, suggestions=?, description=?, photo_paths=?, updated_at=?
            WHERE id=?
        """, (
            bridge.name, bridge.km_value, bridge.km_numeric, bridge.road_number,
            bridge.span, bridge.width, bridge.rail_height, bridge.beam_thickness,
            bridge.bridge_type, bridge.passage_measure, bridge.modification_type,
            bridge.suggestions, bridge.description, bridge.photo_paths, bridge.updated_at, bridge.id
        ))
        self._maybe_commit()
    
    def delete_bridge(self, bridge_id: int):
        """删除桥梁"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM bridges WHERE id=?", (bridge_id,))
        self._maybe_commit()
    
    # 高空障碍操作
    
    def insert_high_obstacle(self, obstacle: HighObstacle) -> int:
        """插入高空障碍"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO high_obstacles
            (name, km_value, km_numeric, road_number, min_height,
             passage_measure, description, photo_paths, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            obstacle.name, obstacle.km_value, obstacle.km_numeric,
            obstacle.road_number, obstacle.min_height, obstacle.passage_measure,
            obstacle.description, obstacle.photo_paths,
            obstacle.created_at, obstacle.updated_at
        ))
        self._maybe_commit()
        return cursor.lastrowid
    
    def get_high_obstacles(self) -> List[HighObstacle]:
        """获取所有高空障碍"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM high_obstacles ORDER BY km_numeric ASC")
        obstacles = []
        for row in cursor.fetchall():
            obstacles.append(HighObstacle(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                min_height=row['min_height'],
                passage_measure=row['passage_measure'],
                description=row['description'],
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            ))
        return self._sorted_by_km(obstacles)
    
    def get_high_obstacle(self, obstacle_id: int) -> Optional[HighObstacle]:
        """获取单个高空障碍"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM high_obstacles WHERE id=?", (obstacle_id,))
        row = cursor.fetchone()
        if row:
            return HighObstacle(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                min_height=row['min_height'],
                passage_measure=row['passage_measure'],
                description=row['description'],
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None
    
    def update_high_obstacle(self, obstacle: HighObstacle):
        """更新高空障碍"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE high_obstacles SET
            name=?, km_value=?, km_numeric=?, road_number=?, min_height=?,
            passage_measure=?, description=?, photo_paths=?, updated_at=?
            WHERE id=?
        """, (
            obstacle.name, obstacle.km_value, obstacle.km_numeric,
            obstacle.road_number, obstacle.min_height, obstacle.passage_measure,
            obstacle.description, obstacle.photo_paths, obstacle.updated_at,
            obstacle.id
        ))
        self._maybe_commit()
    
    def delete_high_obstacle(self, obstacle_id: int):
        """删除高空障碍"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM high_obstacles WHERE id=?", (obstacle_id,))
        self._maybe_commit()
    
    # 道路障碍操作
    
    def insert_road_obstacle(self, obstacle: RoadObstacle) -> int:
        """插入道路障碍"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO road_obstacles
            (name, km_value, km_numeric, road_number, road_standard, road_data,
             passage_measure, description, photo_paths, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            obstacle.name, obstacle.km_value, obstacle.km_numeric,
            obstacle.road_number, obstacle.road_standard, obstacle.road_data,
            obstacle.passage_measure, obstacle.description, obstacle.photo_paths,
            obstacle.created_at, obstacle.updated_at
        ))
        self._maybe_commit()
        return cursor.lastrowid
    
    def get_road_obstacles(self) -> List[RoadObstacle]:
        """获取所有道路障碍"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM road_obstacles ORDER BY km_numeric ASC")
        obstacles = []
        for row in cursor.fetchall():
            obstacles.append(RoadObstacle(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                road_standard=row['road_standard'],
                road_data=row['road_data'],
                passage_measure=row['passage_measure'],
                description=row['description'],
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            ))
        return self._sorted_by_km(obstacles)
    
    def get_road_obstacle(self, obstacle_id: int) -> Optional[RoadObstacle]:
        """获取单个道路障碍"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM road_obstacles WHERE id=?", (obstacle_id,))
        row = cursor.fetchone()
        if row:
            return RoadObstacle(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                road_standard=row['road_standard'],
                road_data=row['road_data'],
                passage_measure=row['passage_measure'],
                description=row['description'],
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None
    
    def update_road_obstacle(self, obstacle: RoadObstacle):
        """更新道路障碍"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE road_obstacles SET
            name=?, km_value=?, km_numeric=?, road_number=?, road_standard=?,
            road_data=?, passage_measure=?, description=?, photo_paths=?,
            updated_at=? WHERE id=?
        """, (
            obstacle.name, obstacle.km_value, obstacle.km_numeric,
            obstacle.road_number, obstacle.road_standard, obstacle.road_data,
            obstacle.passage_measure, obstacle.description, obstacle.photo_paths,
            obstacle.updated_at, obstacle.id
        ))
        self._maybe_commit()
    
    def delete_road_obstacle(self, obstacle_id: int):
        """删除道路障碍"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM road_obstacles WHERE id=?", (obstacle_id,))
        self._maybe_commit()
    
    # 其他障碍操作
    
    def insert_other_obstacle(self, obstacle: OtherObstacle) -> int:
        """插入其他障碍"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO other_obstacles
            (name, km_value, km_numeric, road_number, obstacle_data,
             passage_measure, description, photo_paths, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            obstacle.name, obstacle.km_value, obstacle.km_numeric,
            obstacle.road_number, obstacle.obstacle_data, obstacle.passage_measure,
            obstacle.description, obstacle.photo_paths,
            obstacle.created_at, obstacle.updated_at
        ))
        self._maybe_commit()
        return cursor.lastrowid
    
    def get_other_obstacles(self) -> List[OtherObstacle]:
        """获取所有其他障碍"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM other_obstacles ORDER BY km_numeric ASC")
        obstacles = []
        for row in cursor.fetchall():
            obstacles.append(OtherObstacle(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                obstacle_data=row['obstacle_data'],
                passage_measure=row['passage_measure'],
                description=row['description'],
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            ))
        return self._sorted_by_km(obstacles)
    
    def get_other_obstacle(self, obstacle_id: int) -> Optional[OtherObstacle]:
        """获取单个其他障碍"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM other_obstacles WHERE id=?", (obstacle_id,))
        row = cursor.fetchone()
        if row:
            return OtherObstacle(
                id=row['id'],
                name=row['name'],
                km_value=row['km_value'],
                km_numeric=row['km_numeric'],
                road_number=row['road_number'],
                obstacle_data=row['obstacle_data'],
                passage_measure=row['passage_measure'],
                description=row['description'],
                photo_paths=row['photo_paths'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None
    
    def update_other_obstacle(self, obstacle: OtherObstacle):
        """更新其他障碍"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE other_obstacles SET
            name=?, km_value=?, km_numeric=?, road_number=?, obstacle_data=?,
            passage_measure=?, description=?, photo_paths=?, updated_at=?
            WHERE id=?
        """, (
            obstacle.name, obstacle.km_value, obstacle.km_numeric,
            obstacle.road_number, obstacle.obstacle_data, obstacle.passage_measure,
            obstacle.description, obstacle.photo_paths, obstacle.updated_at,
            obstacle.id
        ))
        self._maybe_commit()
    
    def delete_other_obstacle(self, obstacle_id: int):
        """删除其他障碍"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM other_obstacles WHERE id=?", (obstacle_id,))
        self._maybe_commit()
    
    def get_detail_notes(self) -> list:
        """获取第五节的自由叙述条目（detail_notes 表，可能不存在则返回空）"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT km_value, km_numeric, road_number, note, photo_paths, id FROM detail_notes ORDER BY km_numeric ASC")
            notes = []
            for row in cursor.fetchall():
                notes.append({
                    "id": row['id'], "km_value": row['km_value'],
                    "km_numeric": row['km_numeric'], "road_number": row['road_number'],
                    "note": row['note'] or "", "photo_paths": row['photo_paths'] or "",
                })
            return notes
        except Exception:
            return []
    
    def replace_detail_notes(self, notes):
        """清空并覆盖写入第五节叙述条目 notes: list of dict(km_value,km_numeric,road_number,note,photo_paths)"""
        cursor = self.conn.cursor()
        try:
            cursor.execute("DELETE FROM detail_notes")
        except Exception:
            pass
        ts = __import__('datetime').datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for n in notes:
            cursor.execute(
                "INSERT INTO detail_notes(km_value,km_numeric,road_number,note,photo_paths,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (n.get("km_value") or "", n.get("km_numeric") or 0,
                 n.get("road_number") or "", n.get("note") or "",
                 n.get("photo_paths") or "", ts, ts))
        self._maybe_commit()

    def clear_all_data(self):
        """清除所有数据"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM projects")
        cursor.execute("DELETE FROM bridges")
        cursor.execute("DELETE FROM high_obstacles")
        cursor.execute("DELETE FROM road_obstacles")
        cursor.execute("DELETE FROM other_obstacles")
        try:
            cursor.execute("DELETE FROM detail_notes")
        except Exception:
            pass
        self._maybe_commit()
