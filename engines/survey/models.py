"""
数据模型定义
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List

@dataclass
class Project:
    """项目信息"""
    id: int = 0
    project_name: str = ""
    cargo_params: str = ""
    vehicle_config: str = ""
    surveyor: str = ""
    survey_date: str = ""
    start_point: str = ""
    end_point: str = ""
    distance: str = ""
    remarks: str = ""
    logistics_summary: str = ""
    route_map_path: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

@dataclass
class Bridge:
    """桥梁数据"""
    id: int = 0
    name: str = ""
    km_value: str = ""
    km_numeric: float = 0.0
    road_number: str = ""
    span: str = ""
    width: str = ""
    rail_height: str = ""
    beam_thickness: str = ""
    bridge_type: str = ""
    passage_measure: str = ""  # 通行措施（加固、拆除、修便道、桥上桥）
    modification_type: str = ""
    suggestions: str = ""
    description: str = ""
    photo_paths: str = ""  # JSON格式的列表，最多3张
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

@dataclass
class HighObstacle:
    """高空障碍数据（原限高/涵洞）"""
    id: int = 0
    name: str = ""
    km_value: str = ""
    km_numeric: float = 0.0
    road_number: str = ""
    min_height: str = ""
    passage_measure: str = ""  # 通行措施（加固、拆除、修便道、桥上桥）
    description: str = ""
    photo_paths: str = ""  # JSON格式的列表，最多3张
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

@dataclass
class RoadObstacle:
    """道路障碍数据"""
    id: int = 0
    name: str = ""
    km_value: str = ""
    km_numeric: float = 0.0
    road_number: str = ""
    road_standard: str = ""  # 公路标准（一级、二级、三级、高速、土路）
    road_data: str = ""
    passage_measure: str = ""  # 通行措施（加固、拆除、修便道、桥上桥）
    description: str = ""
    photo_paths: str = ""  # JSON格式的列表，最多3张
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

@dataclass
class OtherObstacle:
    """其他障碍数据"""
    id: int = 0
    name: str = ""
    km_value: str = ""
    km_numeric: float = 0.0
    road_number: str = ""
    obstacle_data: str = ""
    passage_measure: str = ""  # 通行措施（加固、拆除、修便道、桥上桥）
    description: str = ""
    photo_paths: str = ""  # JSON格式的列表，最多3张
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
