"""Word 验算报告生成。

纯文档构造逻辑，不依赖任何 Qt 控件；密码校验、文件选择与保存由界面层负责。
"""
import datetime
import re

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK

from ..core.standards import PAD_FRICTION


# 报告正文统一用楷体_GB2312
def set_font_kai(run, font_size=12, bold=False):
    run.font.name = "楷体_GB2312"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "楷体_GB2312")
    run.font.size = Pt(font_size)
    # 黑色写死，免得继承到别的颜色
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.font.bold = bold


# 悬挂缩进，直接写 w:ind
def _set_hanging_ind(p, left, hanging, chars):
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        pPr.append(ind)
    ind.set(qn("w:left"), str(left))
    ind.set(qn("w:hanging"), str(hanging))
    ind.set(qn("w:hangingChars"), str(chars))


# 段落标记自身的字体，和正文保持一致
def _set_parmark_rpr(p):
    pPr = p._p.get_or_add_pPr()
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia"):
        rf.set(qn(attr), "楷体_GB2312")
    b = OxmlElement("w:b")
    b.set(qn("w:val"), "0")
    c = OxmlElement("w:color")
    c.set(qn("w:val"), "000000")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "24")
    rpr.append(rf)
    rpr.append(b)
    rpr.append(c)
    rpr.append(sz)
    pPr.append(rpr)


# calc_text 按「一、」和「【…】」切块，标题 14pt / 12pt 加粗，
# 内容行 12pt，块内用换行接在标题后面。
def _render_calc_blocks(doc, calc_text):
    blocks = []  # (kind, title, [content_lines])
    for raw_line in (calc_text or "").splitlines():
        norm = raw_line.replace("\u00a0", " ")
        stripped = norm.strip()
        if not stripped:
            continue
        if re.match(r"^[一二三四五六七八九十]、", stripped):
            blocks.append(("section", norm, []))
        elif stripped.startswith("【"):
            blocks.append(("slide", norm, []))
        else:
            if blocks:
                blocks[-1][2].append(norm)
            else:
                blocks.append(("section", norm, []))
    for kind, title, content in blocks:
        if kind == "section":
            hanging, tsize = 562, 14
        else:
            hanging, tsize = 482, 12
        p = doc.add_paragraph()
        _set_hanging_ind(p, 480, hanging, 200)
        _set_parmark_rpr(p)
        tr = p.add_run(title)
        set_font_kai(tr, tsize, bold=True)
        for line in content:
            br_run = p.add_run()
            set_font_kai(br_run, 12, bold=False)
            br_run.add_break(WD_BREAK.TEXT_WRAPPING)
            cr = p.add_run(line)
            set_font_kai(cr, 12, bold=False)


def build_report(word_data, pad_type, trailer_main, trailer_sub,
                 slope_long, slope_trans, wind_level, wind_info,
                 load_msg, image_path, calc_text,
                 speed_limit="", road_condition="", transport_distance=""):
    """按验算结果构造 Word 报告文档并返回 Document 对象。

    speed_limit / road_condition / transport_distance 为界面直接选取的工况文字，
    分别用于基础输入参数表与运输环境工况参数表。
    """
    doc = Document()

    # 报告大标题
    title = doc.add_heading("", level=0)
    t_run = title.add_run("公路大件运输绑扎验算报告")
    set_font_kai(t_run, 18, bold=True)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 生成时间
    t_p = doc.add_paragraph()
    tr = t_p.add_run(f"报告生成时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    set_font_kai(tr, 12)

    # 一、运输环境工况参数
    h1 = doc.add_heading("", level=1)
    h1_run = h1.add_run("一、运输环境工况参数")
    set_font_kai(h1_run, 14, bold=True)
    road_tbl = doc.add_table(1, 2)
    rh = road_tbl.rows[0].cells
    r1 = rh[0].paragraphs[0].add_run("参数名称")
    set_font_kai(r1, 12, bold=True)
    r2 = rh[1].paragraphs[0].add_run("数值")
    set_font_kai(r2, 12, bold=True)
    road_list = [
        ("道路纵坡", slope_long),
        ("道路横坡", slope_trans),
        ("横风等级", wind_level),
        ("横风风压(N/m²)", wind_info["press"]),
        ("横向风总推力(N)", round(wind_info["force"], 2)),
        ("道路等级", road_condition),
        ("运输距离", transport_distance)
    ]
    for n, v in road_list:
        row = road_tbl.add_row().cells
        rn = row[0].paragraphs[0].add_run(str(n))
        set_font_kai(rn, 12)
        rv = row[1].paragraphs[0].add_run(str(v))
        set_font_kai(rv, 12)

    # 二、基础输入参数
    h2 = doc.add_heading("", level=1)
    h2_run = h2.add_run("二、基础输入参数")
    set_font_kai(h2_run, 14, bold=True)
    tbl = doc.add_table(1, 2)
    hdr = tbl.rows[0].cells
    hdr0 = hdr[0].paragraphs[0].add_run("参数名称")
    set_font_kai(hdr0, 12, bold=True)
    hdr1 = hdr[1].paragraphs[0].add_run("数值")
    set_font_kai(hdr1, 12, bold=True)
    par_list = [
        ("货物重量(t)", word_data["mass_t"]),
        ("货物长度(m)", word_data["cargo_L"]),
        ("货物宽度(m)", word_data["cargo_W"]),
        ("货物高度(m)", word_data["cargo_H"]),
        ("重心高度(m)", word_data["cog_H"]),
        ("重心X偏移(m)", word_data["x_off"]),
        ("重心Y偏移(m)", word_data["y_off"]),
        ("衬垫类型", pad_type),
        ("衬垫摩擦系数", PAD_FRICTION[pad_type]),
        ("单根绑扎索具SWL(t)", word_data["swl_t"]),
        ("挂车类型", trailer_main),
        ("轴线纵列数", trailer_sub),
        ("挂车长度(m)", word_data["trailer_L"]),
        ("挂车宽度(m)", word_data["trailer_W"]),
        ("车板上表面离地高度(m)", word_data["trailer_H"]),
        ("挂车轴数", int(word_data["axis_count"])),
        ("挂车轴距(m)", word_data["axis_spacing"]),
        ("最高行驶速度", speed_limit),
        ("纵向惯性加速度a_x(m/s²)", round(word_data["a_x"], 3)),
        ("横向惯性加速度a_y(m/s²)", round(word_data["a_y"], 3)),
        ("垂向惯性加速度a_z(m/s²)", round(word_data["a_z"], 3))
    ]
    for n, v in par_list:
        row = tbl.add_row().cells
        rn = row[0].paragraphs[0].add_run(str(n))
        set_font_kai(rn, 12)
        rv = row[1].paragraphs[0].add_run(str(v))
        set_font_kai(rv, 12)

    # 三、配载重心校验结果
    h3 = doc.add_heading("", level=1)
    h3_run = h3.add_run("三、配载重心校验结果")
    set_font_kai(h3_run, 14, bold=True)
    p3 = doc.add_paragraph()
    r3 = p3.add_run(load_msg)
    set_font_kai(r3, 12)

    # 四、绑扎布置三视图
    h4 = doc.add_heading("", level=1)
    h4_run = h4.add_run("四、绑扎布置三视图")
    set_font_kai(h4_run, 14, bold=True)
    doc.add_picture(image_path, width=Inches(6.2))

    # 五、完整验算过程
    h5 = doc.add_heading("", level=1)
    h5_run = h5.add_run("五、滑移与倾覆完整细化验算过程及结论")
    set_font_kai(h5_run, 14, bold=True)
    _render_calc_blocks(doc, calc_text)

    return doc
