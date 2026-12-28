"""输出层：标准三视图绘制与 Word 报告生成。"""

from .report import build_report
from .three_view import draw_three_view

__all__ = ["build_report", "draw_three_view"]
