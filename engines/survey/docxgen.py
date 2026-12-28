# -*- coding: utf-8 -*-
"""
纯标准库 Word(.docx) 报告生成器 + HTML 预览生成器。

报告排版布局（与打印模板保持一致）：
  标题 16pt 宋体加粗居中 / 一级标题 12pt / 二级标题 14pt /
  9 行概述表(1:3) / 物流总结 / 运输路线图 / 四大统计表 / 按K值排序详细表(1:2:8:3)

用零第三方依赖（zipfile + 手写 OOXML）实现，不依赖办公组件即可直接生成。
"""
import base64
import io
import json
import os
import struct
import zipfile

# 单位换算
DXA_PER_CM = 567          # 1cm = 567 twips
EMU_PER_INCH = 914400
# 图片显示尺寸上限（A4 页面左右边距 2.2cm → 内容宽约 16.5cm）
PAGE_WIDTH_CM = 16.5      # 单张图片最大显示宽度，保证不超页面
IMG_MAX_HEIGHT_CM = 14.0  # 单张图片最大显示高度
W_MAX_EMU = int(PAGE_WIDTH_CM / 2.54 * EMU_PER_INCH)
H_MAX_EMU = int(IMG_MAX_HEIGHT_CM / 2.54 * EMU_PER_INCH)

FONT = "宋体"


def _split_points(text):
    """仅在括号内为 编号(数字/汉字数词/单字母) 时换行，纯文字括号如（aaa）不换行；
    同时兼容句号/分号/换行分隔"""
    import re
    _enum = r'\d+|[一二三四五六七八九十百零]+|[A-Za-z]'
    _sep = (rf'(?=\（(?:{_enum})\）)'   # 全角 （1）（一）（a）
            rf'|(?=\((?:{_enum})\))'   # 半角 (1)(一)(a)
            r'|[。；\n]')
    parts = re.split(_sep, text or "")
    return [p.strip() for p in parts if p.strip()]


def _norm_line(line):
    """统一 (标签, 值, 单位) 三元组，容忍仅 (标签, 值) 的情形"""
    return (line + ("",))[:3] if line else line


def _cm(v):
    return int(round(v * DXA_PER_CM))


def _esc(t):
    if t is None:
        return ""
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"));


def _k(v):
    """给 K 值添加 K 前缀，如 '31' -> 'K31'；若已带 K 前缀则不再重复，避免 'KK31'"""
    if v is None:
        return ""
    s = str(v).strip()
    if not s:
        return ""
    s = s[1:].strip() if s[0] in ("K", "k") else s
    return f"K{s}"


def _parse_paths(photo_paths):
    """photo_paths 可能是 JSON 数组字符串，也可能是单个字符串。返回列表。"""
    if not photo_paths:
        return []
    s = str(photo_paths).strip()
    if not s:
        return []
    if s.startswith("["):
        try:
            v = json.loads(s)
            return [x for x in v if x] if isinstance(v, list) else []
        except Exception:
            # If JSON fails (single quotes like Python repr), try ast.literal_eval
            try:
                import ast
                v = ast.literal_eval(s)
                return [x for x in v if x] if isinstance(v, list) else []
            except Exception:
                return []
    return [s]


# OOXML 片段构造

def _rpr(bold=False, sz=21, szcs=None):
    return (f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
            + ('<w:b/>' if bold else '')
            + f'<w:sz w:val="{sz}"/><w:szCs w:val="{szcs or sz}"/>'
            '<w:color w:val="000000"/></w:rPr>')


def _run(text, bold=False, sz=21, szcs=None):
    return '<w:r>' + _rpr(bold, sz, szcs) + f'<w:t xml:space="preserve">{_esc(text)}</w:t></w:r>'


def _p(text, jc=None, bold=False, sz=21, szcs=None, after=0, runs=None):
    ppr = '<w:pPr>'
    if jc:
        ppr += f'<w:jc w:val="{jc}"/>'
    if after:
        ppr += f'<w:spacing w:after="{after}" w:line="240" w:lineRule="auto"/>'
    ppr += '</w:pPr>'
    body = ppr
    if runs is not None:
        body += runs
    else:
        body += _run(text, bold, sz, szcs)
    return f'<w:p>{body}</w:p>'


def _heading(text, sz):
    return _p(text, bold=True, sz=sz, szcs=sz)


def _cell_p(text, sz, bold=False, jc=None):
    ppr = '<w:pPr>'
    if jc:
        ppr += f'<w:jc w:val="{jc}"/>'
    ppr += '</w:pPr>'
    return f'<w:p>{ppr}{_run(text, bold, sz)}</w:p>'


_BORDER = ('<w:tblBorders>'
           '<w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
           '<w:left w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
           '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
           '<w:right w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
           '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
           '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
           '</w:tblBorders>')
_HDR_SHD = '<w:shd w:val="clear" w:color="auto" w:fill="CAEDFB"/>'  # 表头浅蓝底，与模板一致


class DocxBuilder:
    """累积并生成 docx（含内嵌图片）"""

    def __init__(self):
        self.document_parts = []      # XML 主体片段
        self.media = {}               # rel_id -> (bytes, ext)
        self._media_count = 0
        # 显式声明 A4 页尺寸（twips）与 2.2cm 页边距，避免 Word/WPS/LibreOffice
        # 默认纸张/边距漂移导致导出 PDF 与 Word 视觉不一致
        self._sectpr = (
            '<w:sectPr>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            f'<w:pgMar w:top="{_cm(2.2)}" w:right="{_cm(2.2)}" w:bottom="{_cm(2.2)}" w:left="{_cm(2.2)}" '
            'w:header="708" w:footer="708" w:gutter="0"/>'
            '</w:sectPr>'
        )
        self._image_fail = 0
        self._wm_header = None       # watermark 页眉 XML（None 表示无水印）
        self._wm_rid = None
        self._wm_img_rid = None
        self._wm_img = None          # watermark PNG bytes

    # 页面水印，behindDoc 放在正文后层
    # A4 整页 EMU：210mm/297mm × 36000
    _WM_PAGE_EMU = (7560000, 10692000)

    def set_image_watermark(self, data, page_emu=_WM_PAGE_EMU):
        """用水印 PNG 图片做整页水印，斜向淡蓝半透明样式与 HTML 预览完全一致"""
        cx, cy = page_emu
        self._wm_rid = "rIdHdr1"
        self._wm_img_rid = "rIdHdrImg"
        self._wm_img = data
        ns = ('<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
              'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
              'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
              'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
              'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">')
        drawing = (
            '<w:p><w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
            'relativeHeight="251658240" behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">'
            '<wp:simplePos x="0" y="0"/>'
            '<wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
            '<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            '<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapBehind/>'
            '<wp:docPr id="7" name="Watermark" descr="报告水印"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic><pic:nvPicPr><pic:cNvPr id="7" name="wmtxt"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{self._wm_img_rid}"/>'
            '<a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            '</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r></w:p></w:hdr>')
        self._wm_header = ns + drawing
        self._sectpr = self._sectpr.replace(
            '<w:sectPr>',
            f'<w:sectPr><w:headerReference w:type="default" r:id="{self._wm_rid}"/>')

    # 图片处理
    def _read_image_meta(self, data):
        """返回 (width, height) 像素，失败返回 None"""
        try:
            if data[:8] == b'\x89PNG\r\n\x1a\n' and len(data) >= 24:
                w, h = struct.unpack('>II', data[16:24])
                return w, h
            if data[:6] in (b'GIF87a', b'GIF89a') and len(data) >= 10:
                w, h = struct.unpack('<HH', data[6:10])
                return w, h
            # BMP（BITMAPINFOHEADER 宽高位于数据偏移 18/22，int32 小端）
            if data[:2] == b'BM' and len(data) >= 26:
                w = struct.unpack('<i', data[18:22])[0]
                h = struct.unpack('<i', data[22:26])[0]
                if w and h:
                    return w, abs(h)
            if data[:2] == b'\xff\xd8':
                i = 2
                while i < len(data) - 9:
                    if data[i] != 0xFF:
                        i += 1
                        continue
                    marker = data[i + 1]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                                  0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        h, w = struct.unpack('>HH', data[i + 5:i + 9])
                        return w, h
                    i += 2 + (data[i + 2] << 8 | data[i + 3])
            # webp 简易（V8 lossy/lossless）
            if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
                fmt = data[12:16]
                if fmt == b'VP8 ' and len(data) > 26:
                    w = data[26] | (data[27] << 8)
                    h = data[28] | (data[29] << 8)
                    return w, h
                if fmt == b'VP8L' and len(data) > 25:
                    b0, b1, b2, b3 = data[21], data[22], data[23], data[24]
                    w = 1 + (((b1 & 0x3F) << 8) | b0)
                    h = 1 + (((b3 & 0x0F) << 8) | b2)
                    return w, h
        except Exception:
            pass
        return None

    def _image_ext(self, data):
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return 'png'
        if data[:2] == b'\xff\xd8':
            return 'jpg'
        if data[:6] in (b'GIF87a', b'GIF89a'):
            return 'gif'
        if data[:2] == b'BM':
            return 'bmp'
        if data[:4] == b'RIFF':
            return 'webp'
        return 'png'

    def add_picture(self, data, width_inches, max_height_cm=None):
        """添加图片，返回 <w:r><w:drawing> 片段；若宽高未知则返回 None"""
        meta = self._read_image_meta(data)
        if not meta or meta[0] <= 0 or meta[1] <= 0:
            self._image_fail += 1
            return None
        w, h = meta
        self._media_count += 1
        rid = f"rId_img{self._media_count}"
        self.media[rid] = (data, self._image_ext(data))
        cx = int(width_inches * EMU_PER_INCH)
        cy = int(cx * h / w)
        # 限制显示尺寸：宽度不超页面内容宽；最大高度按 max_height_cm 或默认 14cm，超出则等比缩放
        limit_h = H_MAX_EMU if max_height_cm is None else int(max_height_cm / 2.54 * EMU_PER_INCH)
        scale = 1.0
        if cx > W_MAX_EMU:
            scale = min(scale, W_MAX_EMU / cx)
        if cy > limit_h:
            scale = min(scale, limit_h / cy)
        if scale < 1.0:
            cx = int(cx * scale)
            cy = int(cy * scale)
        ns = ('xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
              'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
              'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
                f'<wp:docPr id="{self._media_count}" name="Picture {self._media_count}"/>'
                f'<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
                f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                f'<pic:pic {ns}><pic:nvPicPr>'
                f'<pic:cNvPr id="{self._media_count}" name="picture{self._media_count}"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
                f'</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    # 内容添加
    def add_paragraph(self, text, jc=None, bold=False, sz=21, szcs=None):
        self.document_parts.append(_p(text, jc, bold, sz, szcs))

    def add_heading(self, text, sz):
        self.document_parts.append(_heading(text, sz))

    def add_subheading(self, text, sz=21):
        self.document_parts.append(_p(text, bold=False, sz=sz, szcs=sz))

    def add_table(self, headers, rows, widths_cm, font_sz=21, header_bold=True, first_col_bold=False):
        widths = [_cm(w) for w in widths_cm]
        grid = ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        parts = ['<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/>' % sum(widths),
                 '<w:jc w:val="center"/>', _BORDER,
                 '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
                 '<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/>'
                 '<w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr>',
                 f'<w:tblGrid>{grid}</w:tblGrid>']
        if headers:
            parts.append('<w:tr>')
            for i, h in enumerate(headers):
                tcpr = f'<w:tcPr><w:tcW w:w="{widths[i]}" w:type="dxa"/>{_HDR_SHD}</w:tcPr>'
                parts.append(f'<w:tc>{tcpr}{_cell_p(h, font_sz, bold=header_bold)}</w:tc>')
            parts.append('</w:tr>')
        for row in rows:
            parts.append('<w:tr>')
            for i in range(len(widths)):
                tcpr = f'<w:tcPr><w:tcW w:w="{widths[i]}" w:type="dxa"/></w:tcPr>'
                txt = row[i] if i < len(row) else ''
                bold = first_col_bold and i == 0
                parts.append(f'<w:tc>{tcpr}{_cell_p(txt, font_sz, bold=bold)}</w:tc>')
            parts.append('</w:tr>')
        parts.append('</w:tbl>')
        self.document_parts.append(''.join(parts))

    def _cell_p_runs(self, runs, sz, jc=None):
        ppr = '<w:pPr>'
        if jc:
            ppr += f'<w:jc w:val="{jc}"/>'
        ppr += '</w:pPr>'
        return f'<w:p>{ppr}{runs}</w:p>'

    def add_mixed_cell(self, content, widths_cm, header=False, photo_run=None,
                       multi_paras=None, img_fail=False):
        """供详细表使用：单格写入若干段落 + 可选图片。返回 XML 片段"""
        w = _cm(widths_cm)
        shd = _HDR_SHD if header else ''
        tcpr = f'<w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd}</w:tcPr>'
        parts = [f'<w:tc>{tcpr}']
        if photo_run is not None:
            ppr = '<w:pPr><w:jc w:val="center"/></w:pPr>'
            parts.append(f'<w:p>{ppr}{photo_run}</w:p>')
            if img_fail:
                parts.append(_cell_p("[图片加载失败]", 21))
            if not photo_run:
                parts.append(_cell_p("", 21))
        else:
            if multi_paras is not None:
                for line in multi_paras:
                    parts.append(_cell_p(line, 21, bold=header))
            else:
                parts.append(_cell_p("", 21))
        parts.append('</w:tc>')
        return ''.join(parts)

    def build(self):
        body = ''.join(self.document_parts) + self._sectpr
        docxml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                  '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                  'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                  'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                  'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                  'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                  f'<w:body>{body}</w:body></w:document>')
        return self._package(docxml)

    def _package(self, docxml):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            content_types = [
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                '<Default Extension="xml" ContentType="application/xml"/>',
            ]
            rels = ['<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>']
            doc_rels = []
            for idx, (rid, (data, ext)) in enumerate(self.media.items(), 1):
                fname = f"image{idx}.{ext}"
                content_types.append(f'<Default Extension="{ext}" ContentType="image/{ext}"/>')
                doc_rels.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{fname}"/>')
                z.writestr(f'word/media/{fname}', data)
            content_types.append('<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>')
            content_types.append('<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>')
            if self._wm_header is not None:
                content_types.append('<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>')
                doc_rels.append(f'<Relationship Id="{self._wm_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>')
                if self._wm_img and not any('image/png' in s for s in content_types):
                    content_types.append('<Default Extension="png" ContentType="image/png"/>')
            content_types.append('</Types>')
            styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                      '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                      '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体"/>'
                      f'<w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>')
            z.writestr('[Content_Types].xml', ''.join(content_types))
            z.writestr('_rels/.rels', ''.join(rels))
            z.writestr('word/_rels/document.xml.rels',
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       + ''.join(doc_rels) + '</Relationships>')
            z.writestr('word/document.xml', docxml)
            z.writestr('word/styles.xml', styles)
            if self._wm_header is not None:
                z.writestr('word/header1.xml', self._wm_header)
                if self._wm_img:
                    z.writestr('word/media/watermark.png', self._wm_img)
                    z.writestr('word/_rels/header1.xml.rels',
                               '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                               f'<Relationship Id="{self._wm_img_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/watermark.png"/></Relationships>')
        return buf.getvalue()


# 表格数据

def _obstacles_dict(bridges, high, road, other):
    """统一四类障碍为可排序、生成所需的结构列表"""
    out = []
    for b in bridges:
        out.append(dict(km_numeric=b.km_numeric or 0, km_value=b.km_value or '',
                        road_number=b.road_number or '', type='bridge', name=b.name or '',
                        photos=_parse_paths(b.photo_paths),
                        description=b.description or '', passage_measure=b.passage_measure or '',
                        lines=[("桥梁名称", b.name, ""),
                               ("跨距", b.span, "m"),
                               ("梁厚度", b.beam_thickness, "m"),
                               ("桥梁类型", b.bridge_type, ""),
                               ("通行措施", b.passage_measure, "")]))
    for h in high:
        out.append(dict(km_numeric=h.km_numeric or 0, km_value=h.km_value or '',
                        road_number=h.road_number or '', type='high_obstacle', name=h.name or '',
                        photos=_parse_paths(h.photo_paths),
                        description=h.description or '', passage_measure=h.passage_measure or '',
                        lines=[("障碍名称", h.name, ""),
                               ("通行措施", h.passage_measure, "")]))
    for r in road:
        out.append(dict(km_numeric=r.km_numeric or 0, km_value=r.km_value or '',
                        road_number=r.road_number or '', type='road_obstacle', name=r.name or '',
                        photos=_parse_paths(r.photo_paths),
                        description=r.description or '', passage_measure=r.passage_measure or '',
                        lines=[("道路名称", r.name), ("公路标准", r.road_standard, ""),
                               ("公路数据", r.road_data, ""), ("通行措施", r.passage_measure, "")]))
    for o in other:
        out.append(dict(km_numeric=o.km_numeric or 0, km_value=o.km_value or '',
                        road_number=o.road_number or '', type='other_obstacle', name=o.name or '',
                        photos=_parse_paths(o.photo_paths),
                        description=o.description or '', passage_measure=o.passage_measure or '',
                        lines=[("障碍名称", o.name), ("障碍数据", o.obstacle_data, ""),
                               ("通行措施", o.passage_measure, "")]))
    out.sort(key=lambda x: x['km_numeric'])
    return out


def _sort_obs(items):
    """按里程数字(K)升序排序，空值排最后"""
    return sorted(items, key=lambda x: (getattr(x, 'km_numeric', None) is None,
                                        getattr(x, 'km_numeric', None) or 0))


def build_docx(project, bridges, high, road, other, file_loader, detail_notes=None, logo=None,
               watermark=False, watermark_bytes=None):
    """生成 docx 字节。file_loader(rel_path) -> bytes | None；logo: 页眉公司图标字节（可选）；
    watermark: 是否加水印；watermark_bytes: 水印 PNG 字节（整页斜向淡蓝图）"""
    bridges, high, road, other = _sort_obs(bridges), _sort_obs(high), _sort_obs(road), _sort_obs(other)
    b = DocxBuilder()
    if watermark and watermark_bytes:
        b.set_image_watermark(watermark_bytes)

    # 页眉公司 LOGO（居中，位于标题上方）
    if logo:
        _logo_pic = b.add_picture(logo, 3.4)
        if _logo_pic:
            b.document_parts.append(f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr>{_logo_pic}</w:p>')

    # 标题（去掉项目名中的"大件运输"后缀，与模板一致）
    _title_name = project.project_name or ""
    if _title_name.endswith("大件运输"):
        _title_name = _title_name[:-len("大件运输")]
    b.add_paragraph(f"{_title_name}道路勘测报告", jc='center', bold=False, sz=30, szcs=30)

    # 一、概述（9行·2列，宽比同模板，标签加粗）
    b.add_heading("一、概述", 28)
    overview = [
        ("项目名称", project.project_name), ("拟通行货物参数", project.cargo_params),
        ("拟配车辆或设备", project.vehicle_config), ("勘测人", project.surveyor),
        ("勘测时间", project.survey_date or ""),
        ("勘测里程（km）", project.distance or ""),
        ("勘测起点", project.start_point), ("勘测终点", project.end_point),
        ("初步结论", project.remarks or ""),
    ]
    b.add_table(None, [[k, v] for k, v in overview], [4.19, 12.09], font_sz=21, first_col_bold=True)

    # 二、物流环境总结（每一点单独一行，按句号/分号/换行拆分）
    b.add_heading("二、物流环境总结", 28)
    for line in _split_points(project.logistics_summary or ""):
        b.add_paragraph(line, sz=21)

    # 三、运输路线图
    b.add_heading("三、运输路线图", 28)
    b.add_paragraph("运输路线图如下：", sz=21)
    route = project.route_map_path or ""
    if route and file_loader(route):
        data = file_loader(route)
        pic = b.add_picture(data, 3.76)
        if pic:
            b.document_parts.append(f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr>{pic}</w:p>')
            _cap_start = (project.start_point or '').split('（')[0].split('(')[0].strip()
            _cap_end = project.end_point or ''
            if _cap_end.endswith('项目工地'):
                _cap_end = '项目现场'
            if _cap_start and _cap_end:
                b.add_paragraph(f"{_cap_start}-{_cap_end}运输路线示意图", jc='center', sz=21)
        else:
            b.document_parts.append(_p(f"[图像路径: {route}]", sz=21))

    # 四、通行障碍记录表
    b.add_heading("四、通行障碍记录表", 28)

    b.add_subheading("1、桥梁统计表")
    _bridge_table(b, bridges)

    b.add_subheading("2、高空障碍统计表")
    _high_table(b, high)

    b.add_subheading("3、道路障碍统计表")
    _road_table(b, road)

    b.add_subheading("4、其他障碍统计表")
    _other_table(b, other)

    # 五、通行障碍详细描述
    b.add_heading("五、通行障碍详细描述", 28)
    if detail_notes:
        _detail_notes_table(b, detail_notes, file_loader)
    else:
        _detail_table(b, _obstacles_dict(bridges, high, road, other), file_loader)

    return b.build()


def _bridge_table(b, bridges):
    if not bridges:
        b.add_paragraph("暂无桥梁数据")
        return
    headers = ['序号', '桥梁名称', '公路里程km', '道路编号', '跨距m', '桥面宽m', '护栏高m', '梁厚度m', '桥梁类型', '通行措施']
    widths = [0.83, 1.9, 2.02, 1.25, 1.74, 1.63, 1.5, 1.5, 1.54, 2.15]
    rows = [[i, x.name or '', _k(x.km_value), x.road_number or '', x.span or '',
             x.width or '', x.rail_height or '', x.beam_thickness or '',
             x.bridge_type or '', x.passage_measure or ''] for i, x in enumerate(bridges, 1)]
    b.add_table(headers, rows, widths)


def _high_table(b, obs):
    if not obs:
        b.add_paragraph("暂无高空障碍数据")
        return
    headers = ['序号', '障碍名称', '公路里程km', '道路编号', '净空高度m', '通行措施']
    widths = [1.24, 2.25, 2.5, 2.25, 2.5, 5.38]
    rows = [[i, x.name or '', _k(x.km_value), x.road_number or '',
             x.min_height or '', x.passage_measure or ''] for i, x in enumerate(obs, 1)]
    b.add_table(headers, rows, widths)


def _road_table(b, obs):
    if not obs:
        b.add_paragraph("暂无道路障碍数据")
        return
    headers = ['序号', '公路标准', '公路里程km', '道路编号', '公路数据', '通行措施']
    widths = [1.24, 2.25, 2.45, 2.15, 3.65, 4.01]
    rows = [[i, x.road_standard or '', _k(x.km_value), x.road_number or '',
             x.road_data or '', x.passage_measure or ''] for i, x in enumerate(obs, 1)]
    b.add_table(headers, rows, widths)


def _other_table(b, obs):
    if not obs:
        b.add_paragraph("暂无其他障碍数据")
        return
    headers = ['序号', '障碍名称', '公路里程km', '道路编号', '障碍数据', '通行措施']
    widths = [1.24, 2.25, 2.54, 2.06, 3.65, 4.14]
    rows = [[i, x.name or '', _k(x.km_value), x.road_number or '',
             x.obstacle_data or '', x.passage_measure or ''] for i, x in enumerate(obs, 1)]
    b.add_table(headers, rows, widths)


def _detail_table(b, items, file_loader):
    if not items:
        b.add_paragraph("暂无通行障碍详细描述数据")
        return
    widths = [1.25, 2.24, 8.76, 4.02]
    grid = "".join('<w:gridCol w:w="%d"/>' % _cm(w) for w in widths)
    parts = ['<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/>' % _cm(16.27),
             '<w:jc w:val="center"/>', _BORDER,
             '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
             '<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/>'
             '<w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr>',
             f'<w:tblGrid>{grid}</w:tblGrid>']
    # 表头
    parts.append('<w:tr>')
    for i, h in enumerate(['序号', '行驶里程/道路编号', '障碍照片', '障碍描述及通行措施']):
        parts.append(b.add_mixed_cell(h, widths[i], header=True,
                                      multi_paras=[h]))
    parts.append('</w:tr>')
    # 数据行
    for idx, item in enumerate(items, 1):
        parts.append('<w:tr>')
        cells = [str(idx), f"{_k(item['km_value'])}/{item['road_number']}"]
        photo_run, fail = None, False
        for rel in item['photos']:
            if file_loader(rel):
                data = file_loader(rel)
                pic = b.add_picture(data, 3.30)
                if pic:
                    photo_run = (photo_run + pic) if photo_run else pic
                else:
                    fail = True
            else:
                fail = True
        parts.append(b.add_mixed_cell(None, widths[0], multi_paras=[cells[0]]))
        parts.append(b.add_mixed_cell(None, widths[1], multi_paras=[cells[1]]))
        parts.append(b.add_mixed_cell(None, widths[2], photo_run=photo_run, img_fail=fail))
        lines = []
        for line in item['lines']:
            ln, val, unit = _norm_line(line)
            if val:
                lines.append(f"{ln}：{val}{unit}")
        parts.append(b.add_mixed_cell(None, widths[3], multi_paras=lines))
        parts.append('</w:tr>')
    parts.append('</w:tbl>')
    b.document_parts.append(''.join(parts))


def _detail_notes_table(b, notes, file_loader):
    """第五节的自由叙述表：完全对应模板的7条手工叙述（序号留空、照片居中、叙述文字左对齐）"""
    if not notes:
        b.add_paragraph("暂无通行障碍详细描述数据")
        return
    widths = [1.25, 2.24, 8.76, 4.02]
    grid = "".join('<w:gridCol w:w="%d"/>' % _cm(w) for w in widths)
    parts = ['<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/>' % _cm(16.27),
             '<w:jc w:val="center"/>', _BORDER,
             '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
             '<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/>'
             '<w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr>',
             f'<w:tblGrid>{grid}</w:tblGrid>']
    parts.append('<w:tr>')
    for i, h in enumerate(['序号', '行驶里程/道路编号', '障碍照片', '障碍描述及通行措施']):
        parts.append(b.add_mixed_cell(h, widths[i], header=True, multi_paras=[h]))
    parts.append('</w:tr>')
    for idx, item in enumerate(notes, 1):
        parts.append('<w:tr>')
        photo_run, fail = None, False
        for rel in _parse_paths(item['photo_paths']):
            if file_loader(rel):
                data = file_loader(rel)
                pic = b.add_picture(data, 3.30)
                if pic:
                    photo_run = (photo_run + pic) if photo_run else pic
                else:
                    fail = True
            else:
                fail = True
        parts.append(b.add_mixed_cell(None, widths[0], multi_paras=[str(idx)]))
        parts.append(b.add_mixed_cell(None, widths[1], multi_paras=[f"{_k(item['km_value'])}/{item['road_number']}"]))
        parts.append(b.add_mixed_cell(None, widths[2], photo_run=photo_run, img_fail=fail))
        parts.append(b.add_mixed_cell(None, widths[3], multi_paras=(str(item['note'] or '')).split('\n')))
        parts.append('</w:tr>')
    parts.append('</w:tbl>')
    b.document_parts.append(''.join(parts))


# HTML 预览，与 Word 同布局

def build_html(project, bridges, high, road, other, url_loader, detail_notes=None, logo_url=None,
               watermark=False, watermark_url=None):
    """url_loader(rel_path) -> 可访问 URL 或 None；logo_url: 公司 LOGO 的 URL/数据URI（可选）；
    watermark: 是否加水印；watermark_url: 水印整页图的 data URI（斜向淡蓝）"""
    bridges, high, road, other = _sort_obs(bridges), _sort_obs(high), _sort_obs(road), _sort_obs(other)
    h = ['<style>',
         'body{font-family:SimSun,"宋体",serif;color:#000;margin:0;padding:0;background:#f5f6f8}',
         '.page{background:#fff;max-width:100%;margin:0 auto;padding:12px 10px;box-shadow:0 2px 14px rgba(0,0,0,.08);position:relative}',
         'img.logo{display:block;margin:0 auto 8px;height:52px;width:auto}',
         'h.title{text-align:center;font-size:15pt;font-weight:700;margin:0 0 12px}',
         'h1{font-size:15px;margin:14px 0 6px}.h2{font-size:14px;font-weight:700;margin:10px 0 4px}',
         'h2{font-size:13px;margin:12px 0 4px}',
         '.tbl-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:6px 0 14px}',
         'table{border-collapse:collapse;width:100%;margin:0}',
         'td,th{border:1px solid #7f8b98;padding:3px 4px;font-size:11px;vertical-align:top;word-break:break-word}',
         'th{font-weight:700;background:#f2f5f9;white-space:nowrap}',
         '.ov td:first-child{width:26%;background:#f7f9fc;font-weight:600;white-space:nowrap}',
         'img.wrap{max-width:100%;height:auto}img.center{display:block;margin:8px auto;max-width:100%;height:auto}',
         'p.txt{font-size:13px;margin:4px 0}',
         '.img-miss{color:#c00;font-size:11px;padding:4px 0}',
         '.wm{position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:9999;pointer-events:none;'
         'background-repeat:no-repeat;background-size:100% 100%;'
         '-webkit-print-color-adjust:exact;print-color-adjust:exact}',
         '</style>']
    if watermark and watermark_url:
        h.append(f'<div class="wm" style="background-image:url(\'{_esc(watermark_url)}\')"></div>')
    h.append('<div class="page">')
    _title_name = project.project_name or ""
    if _title_name.endswith("大件运输"):
        _title_name = _title_name[:-len("大件运输")]
    if logo_url:
        h.append(f'<img class="logo" src="{_esc(logo_url)}" alt="company logo">')
    h.append(f'<h1 class="title">{_esc(_title_name)}道路勘测报告</h1>')

    h.append('<h1>一、概述</h1><div class="tbl-wrap"><table class="ov">')
    for k, v in [("项目名称", project.project_name), ("拟通行货物参数", project.cargo_params),
                 ("拟配车辆或设备", project.vehicle_config), ("勘测人", project.surveyor),
                 ("勘测起点", project.start_point), ("勘测终点", project.end_point),
                 ("里程(km)", project.distance or ""),
                 ("勘测时间", project.survey_date or ""),
                 ("备注", project.remarks or "")]:
        h.append(f'<tr><td>{_esc(k)}</td><td>{_esc(v)}</td></tr>')
    h.append('</table></div>')

    h.append('<h1>二、物流环境总结</h1>')
    for line in _split_points(project.logistics_summary or ""):
        h.append(f'<p class="txt">{_esc(line)}</p>')

    h.append('<h1>三、运输路线图</h1><p class="txt">运输路线图如下：</p>')
    route = project.route_map_path or ""
    if route:
        _rt = url_loader(route, 900)
        if _rt:
            h.append(f'<img class="center" src="{_esc(_rt)}" alt="路线图">')
            _cap_start = (project.start_point or '').split('（')[0].split('(')[0].strip()
            _cap_end = project.end_point or ''
            if _cap_start and _cap_end:
                h.append(f'<p class="txt" style="text-align:center">{_esc(_cap_start)}-{_esc(_cap_end)}运输路线示意图</p>')
        else:
            h.append(f'<p class="txt">[图像路径: {_esc(route)}]</p>')

    h.append('<h1>四、通行障碍记录表</h1>')
    h.append('<h2>1、桥梁统计表</h2>')
    _html_table(h, ['序号', '桥梁名称', '公路里程', '道路编号', '跨距(m)', '桥面宽(m)', '护栏高(m)', '梁厚度(m)', '桥梁类型', '通行措施'],
                [[i, x.name or '', _k(x.km_value), x.road_number or '', x.span or '', x.width or '',
                  x.rail_height or '', x.beam_thickness or '', x.bridge_type or '', x.passage_measure or '']
                 for i, x in enumerate(bridges, 1)])
    if not bridges:
        h.append('<p class="txt">暂无桥梁数据</p>')
    h.append('<h2>2、高空障碍统计表</h2>')
    _html_table(h, ['序号', '障碍名称', '公路里程', '道路编号', '净空高度(m)', '通行措施'],
                [[i, x.name or '', _k(x.km_value), x.road_number or '', x.min_height or '', x.passage_measure or '']
                 for i, x in enumerate(high, 1)])
    if not high:
        h.append('<p class="txt">暂无高空障碍数据</p>')
    h.append('<h2>3、道路障碍统计表</h2>')
    _html_table(h, ['序号', '道路名称', '公路里程', '道路编号', '公路标准', '公路数据', '通行措施'],
                [[i, x.name or '', _k(x.km_value), x.road_number or '',
                  x.road_standard or '', x.road_data or '',
                  x.passage_measure or ''] for i, x in enumerate(road, 1)])
    if not road:
        h.append('<p class="txt">暂无道路障碍数据</p>')
    h.append('<h2>4、其他障碍统计表</h2>')
    _html_table(h, ['序号', '障碍名称', '公路里程', '道路编号', '障碍数据', '通行措施'],
                [[i, x.name or '', _k(x.km_value), x.road_number or '', x.obstacle_data or '', x.passage_measure or '']
                 for i, x in enumerate(other, 1)])
    if not other:
        h.append('<p class="txt">暂无其他障碍数据</p>')

    h.append('<h1>五、通行障碍详细描述</h1>')
    if detail_notes:
        h.append('<div class="tbl-wrap"><table><tr><th style="width:6%">序号</th><th style="width:14%">行驶里程/道路编号</th>'
                 '<th style="width:57%">障碍照片</th><th style="width:23%">障碍描述及通行措施</th></tr>')
        for idx, item in enumerate(detail_notes, 1):
            parts = []
            for p in _parse_paths(item.get('photo_paths')):
                u = url_loader(p, 240)
                if u:
                    parts.append(f'<img class="wrap" src="{_esc(u)}" alt="photo">')
                else:
                    parts.append(f'<p class="img-miss">[图片缺失: {_esc(p)}]</p>')
            pics = ''.join(parts)
            h.append(f'<tr>'
                     f'<td>{idx}</td>'
                     f'<td>{_esc(_k(item.get("km_value")))}/{_esc(item.get("road_number") or "")}</td>'
                     f'<td>{pics}</td>'
                     f'<td>{_esc(item.get("note") or "").replace(chr(10), "<br>")}</td>'
                     f'</tr>')
        h.append('</table></div>')
    else:
        items = _obstacles_dict(bridges, high, road, other)
        if items:
            h.append('<div class="tbl-wrap"><table><tr><th style="width:6%">序号</th><th style="width:13%">行驶里程/道路编号</th><th style="width:50%">障碍照片</th><th style="width:31%">障碍描述及通行措施</th></tr>')
            for idx, item in enumerate(items, 1):
                parts = []
                for p in item['photos']:
                    u = url_loader(p, 240)
                    if u:
                        parts.append(f'<img class="wrap" src="{_esc(u)}" alt="photo">')
                    else:
                        parts.append(f'<p class="img-miss">[图片缺失: {_esc(p)}]</p>')
                pics = ''.join(parts)
                lines = '<br>'.join(
                    _esc(f"{a}：{b}{c}") for a, b, c in (_norm_line(l) for l in item['lines']) if b)
                h.append(f'<tr><td>{idx}</td><td>{_esc(_k(item["km_value"]))}/{_esc(item["road_number"])}</td><td>{pics}</td><td>{lines}</td></tr>')
            h.append('</table></div>')
        else:
            h.append('<p class="txt">暂无通行障碍详细描述数据</p>')

    h.append('</div>')
    return ''.join(h)


def _html_table(h, headers, rows):
    h.append('<div class="tbl-wrap"><table><tr>' + ''.join(f'<th>{_esc(x)}</th>' for x in headers) + '</tr>')
    for r in rows:
        h.append('<tr>' + ''.join(f'<td>{_esc(x)}</td>' for x in r) + '</tr>')
    h.append('</table></div>')