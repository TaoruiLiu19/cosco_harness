"""
业务逻辑层：封装数据访问、报告生成与数据交换能力，供界面层直接调用。
包含：多项目管理、四类障碍 CRUD、照片上传、统计/清空、
JSON / 兼容.db / 带图zip 备份的导入导出、Word 报告与 HTML 预览。
"""
import os
import json
import uuid
import base64
import shutil
import zipfile
import tempfile
from dataclasses import asdict
from datetime import datetime

from database import DatabaseManager
from models import (Project, Bridge, HighObstacle,
                    RoadObstacle, OtherObstacle)
from docxgen import build_docx, build_html, _parse_paths
from image_utils import ImageCompressor, extract_km_numeric, ensure_watermark_file
import settings
import dbtransfer


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _to_norm_km(v):
    """把里程碑规范化为浮点数，兼容 'K31'、'31'、'31.0' 等写法，用于第五节照片与障碍记录配对"""
    if v is None:
        return None
    s = str(v).strip().lstrip("Kk").strip()
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _auto_description(kind, o):
    """按'最小填入原则'根据已填结构化字段自动拼接第五节详细描述。
    缺项不输出；结果用换行分隔。"""
    def seg(label, val, unit=""):
        s = str(val or "").strip()
        return f"{label}：{s}{unit}" if s else ""
    if kind == "bridge":
        parts = [
            seg("桥梁名称", getattr(o, "name", "")),
            seg("桥梁类型", getattr(o, "bridge_type", "")),
            seg("跨距", getattr(o, "span", ""), "m"),
            seg("桥面宽", getattr(o, "width", ""), "m"),
            seg("护栏高", getattr(o, "rail_height", ""), "m"),
            seg("梁厚", getattr(o, "beam_thickness", ""), "m"),
            seg("改造方式", getattr(o, "passage_measure", "")),
        ]
    elif kind == "high":
        parts = [
            seg("障碍名称", getattr(o, "name", "")),
            seg("净空高度", getattr(o, "min_height", ""), "m"),
            seg("改造方式", getattr(o, "passage_measure", "")),
        ]
    elif kind == "road":
        parts = [
            seg("公路标准", getattr(o, "road_standard", "")),
            seg("公路数据", getattr(o, "road_data", "")),
            seg("通行措施", getattr(o, "passage_measure", "")),
        ]
    else:  # other
        parts = [
            seg("障碍名称", getattr(o, "name", "")),
            seg("障碍数据", getattr(o, "obstacle_data", "")),
            seg("通行措施", getattr(o, "passage_measure", "")),
        ]
    return "\n".join(p for p in parts if p)


class ConfigError(Exception):
    pass


class SurveyController:
    _SUPPORTED = {
        "bridge": ("bridges", Bridge),
        "high": ("high_obstacles", HighObstacle),
        "road": ("road_obstacles", RoadObstacle),
        "other": ("other_obstacles", OtherObstacle),
    }

    def __init__(self):
        self.db = None
        self.db_path = ""
        self.project = None

    # 通用
    def is_open(self):
        return self.db is not None

    def _load(self, rel):
        # 安全约束：只允许读取 DATA_DIR 目录内的图片文件。
        # 防止由导入/篡改的 .db 传入绝对路径或 ../ 穿越实现任意文件读取。
        if not rel:
            return None
        s = str(rel).replace("\\", "/").lstrip("/")
        if s.startswith("."):
            return None
        base = os.path.abspath(settings.DATA_DIR)
        norm = os.path.normpath(os.path.join(base, s))
        if norm != base and not norm.startswith(base + os.sep):
            return None
        if os.path.splitext(norm)[1].lower() not in settings.ALLOW_EXT:
            return None
        try:
            if os.path.isfile(norm):
                with open(norm, "rb") as f:
                    return f.read()
        except Exception:
            pass
        return None

    def _file_loader(self, rel):
        return self._load(rel)

    def _thumbnail(self, data, max_side):
        """把图片等比缩小到最长边 ≤ max_side，减小内联 base64 体积与渲染负载。失败则返回原图。"""
        try:
            from io import BytesIO
            from PIL import Image
            im = Image.open(BytesIO(data))
            im.thumbnail((int(max_side), int(max_side)), Image.LANCZOS)
            b = BytesIO()
            fmt = (im.format or "JPEG").upper()
            if fmt == "JPEG":
                im = im.convert("RGB")
            im.save(b, fmt)
            return b.getvalue()
        except Exception:
            return data

    def _url_loader(self, rel, max_side=240):
        data = self._load(rel)
        if not data:
            return None
        if max_side:
            data = self._thumbnail(data, max_side)
        ext = (os.path.splitext(rel)[1] or "").lstrip(".").lower() or "png"
        mime = {
            "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "gif": "image/gif", "bmp": "image/bmp", "webp": "image/webp",
            "svg": "image/svg+xml", "ico": "image/x-icon",
        }.get(ext, "application/octet-stream")
        return "data:%s;base64,%s" % (mime, base64.b64encode(data).decode())

    # 公司 LOGO
    def _logo_bytes(self):
        if not settings.LOGO:
            return None
        try:
            if os.path.isfile(settings.LOGO_PATH):
                with open(settings.LOGO_PATH, "rb") as f:
                    return f.read()
        except Exception:
            pass
        return None

    def _logo_url(self):
        data = self._logo_bytes()
        if not data:
            return None
        return "data:image/png;base64,%s" % base64.b64encode(data).decode()

    # 报告水印，预览/PDF/Word 共用一张图
    def _watermark_bytes(self):
        p = ensure_watermark_file(settings.WATERMARK_PATH, settings.COMPANY)
        if not p:
            return None
        try:
            with open(p, "rb") as f:
                return f.read()
        except Exception:
            return None

    def _watermark_url(self):
        data = self._watermark_bytes()
        if not data:
            return None
        return "data:image/png;base64,%s" % base64.b64encode(data).decode()

    # 多项目管理，一个项目一个 .db
    def create_project(self, db_path):
        self.close()
        self.db = DatabaseManager(db_path)
        self.db_path = db_path
        self.project = Project()
        self.project.project_name = os.path.splitext(os.path.basename(db_path))[0]
        return db_path

    def open_project(self, db_path):
        self.close()
        self.db = DatabaseManager(db_path)
        self.db_path = db_path
        self.project = self.db.get_project()
        return self.project

    def close(self):
        if self.db:
            try:
                self.db.close()
            except Exception:
                pass
        self.db = None
        self.db_path = ""
        self.project = None

    def save_project(self, proj: Project):
        """INSERT 或 UPDATE 项目基础信息，返回错误提示或 None"""
        if not self.db:
            return "请先新建或打开一个项目"
        proj.updated_at = _now()
        if proj.id == 0 or self.db.get_project() is None:
            proj.created_at = proj.created_at or _now()
            new_id = self.db.insert_project(proj)
            proj.id = new_id
        else:
            old = self.db.get_project()
            proj.id = old.id
            proj.created_at = old.created_at
            self.db.update_project(proj)
        self.project = proj
        return None

    # 照片上传
    def upload_photo(self, src_path: str) -> str:
        """复制图片到上传目录（必要时压缩），返回相对路径 'uploads/<name>'"""
        ext = os.path.splitext(src_path)[1].lower()
        fname = uuid.uuid4().hex[:16] + ext
        dest = os.path.join(settings.UPLOAD_DIR, fname)
        shutil.copyfile(src_path, dest)
        ImageCompressor.compress_image_if_needed(dest)
        return "uploads/" + fname

    # 障碍 CRUD
    def list_obstacles(self, kind):
        table, cls = self._SUPPORTED[kind]
        getter = {
            "bridge": self.db.get_bridges,
            "high": self.db.get_high_obstacles,
            "road": self.db.get_road_obstacles,
            "other": self.db.get_other_obstacles,
        }[kind]
        return getter()

    def _field_map(self, kind):
        return {
            "bridge": ("name", "km_value", "road_number", "span", "width",
                       "rail_height", "beam_thickness", "bridge_type",
                       "passage_measure", "description", "photo_paths"),
            "high": ("name", "km_value", "road_number", "min_height",
                     "passage_measure", "description", "photo_paths"),
            "road": ("name", "km_value", "road_number", "road_standard",
                     "road_data", "passage_measure", "description", "photo_paths"),
            "other": ("name", "km_value", "road_number", "obstacle_data",
                      "passage_measure", "description", "photo_paths"),
        }[kind]

    def insert_obstacle(self, kind, data: dict):
        table, cls = self._SUPPORTED[kind]
        fields = self._field_map(kind)
        obj = cls()
        for k in fields:
            setattr(obj, k, str(data.get(k) or ""))
        obj.km_numeric = extract_km_numeric(obj.km_value)
        obj.created_at = _now()
        obj.updated_at = _now()
        inserter = {
            "bridge": self.db.insert_bridge,
            "high": self.db.insert_high_obstacle,
            "road": self.db.insert_road_obstacle,
            "other": self.db.insert_other_obstacle,
        }[kind]
        return inserter(obj)

    def update_obstacle(self, kind, oid, data: dict):
        table, cls = self._SUPPORTED[kind]
        getter = {
            "bridge": self.db.get_bridge,
            "high": self.db.get_high_obstacle,
            "road": self.db.get_road_obstacle,
            "other": self.db.get_other_obstacle,
        }[kind]
        old = getter(oid)
        if old is None:
            return False
        fields = self._field_map(kind)
        for k in fields:
            if k in data:
                setattr(old, k, str(data[k] or ""))
        old.km_numeric = extract_km_numeric(old.km_value)
        old.updated_at = _now()
        updater = {
            "bridge": self.db.update_bridge,
            "high": self.db.update_high_obstacle,
            "road": self.db.update_road_obstacle,
            "other": self.db.update_other_obstacle,
        }[kind]
        updater(old)
        return True

    def delete_obstacle(self, kind, oid):
        deleter = {
            "bridge": self.db.delete_bridge,
            "high": self.db.delete_high_obstacle,
            "road": self.db.delete_road_obstacle,
            "other": self.db.delete_other_obstacle,
        }[kind]
        deleter(oid)

    # 统计 / 清空
    def stats(self):
        if not self.db:
            return {"bridge": 0, "high": 0, "road": 0, "other": 0}
        return {
            "bridge": len(self.db.get_bridges()),
            "high": len(self.db.get_high_obstacles()),
            "road": len(self.db.get_road_obstacles()),
            "other": len(self.db.get_other_obstacles()),
        }

    def clear_all(self):
        if self.db:
            self.db.clear_all_data()
        self.project = self.db.get_project() if self.db else None

    # 报告
    # 第五节正文取各障碍当前的汇总与补充，修改后立即反映到报告。
    # 只有既没填汇总与补充、又没有现场照片时，
    # 才用旧版导入的 detail_notes 快照兜底。
    def _report_data(self):
        if not self.db:
            return (self.project or Project(), [], [], [], [], [])
        db = self.db
        p = db.get_project() or self.project or Project()
        bridges, high, road, other = (db.get_bridges(), db.get_high_obstacles(),
                                      db.get_road_obstacles(), db.get_other_obstacles())
        _prio = {"bridge": 0, "road": 1, "high": 2, "other": 3}
        merged = ([( "bridge", b) for b in bridges]
                  + [("high", h) for h in high]
                  + [("road", r) for r in road]
                  + [("other", o) for o in other])
        merged.sort(key=lambda x: (_to_norm_km(getattr(x[1], "km_value", "")) or 0, _prio[x[0]]))

        snap = {}
        for n in db.get_detail_notes():
            snap.setdefault((_to_norm_km(n.get("km_value")), (n.get("road_number") or "").strip() or ""), []).append(n)

        notes = []
        added = set()
        for _tag, obs in merged:
            km = getattr(obs, "km_value", "") or ""
            rn = (getattr(obs, "road_number", "") or "").strip() or ""
            key = (_to_norm_km(km), rn)
            desc = str(getattr(obs, "description", "") or "").strip()
            photos = str(getattr(obs, "photo_paths", "") or "")
            if not desc:
                # 未手填汇总与补充：仅当有照片才自动拼接；否则用导出快照文本兜底，再没有就跳过。
                if _parse_paths(photos):
                    desc = _auto_description(_tag, obs)
                else:
                    snaps = snap.get(key)
                    if snaps:
                        for s in snaps:
                            _nkm = (s.get("km_value") or km)
                            _nrn = (s.get("road_number") or "").strip() or rn
                            if not (_nkm, _nrn) in added and (s.get("note") or ""):
                                notes.append({
                                    "km_value": _nkm,
                                    "km_numeric": _to_norm_km(_nkm),
                                    "road_number": _nrn,
                                    "note": s.get("note") or "",
                                    "photo_paths": str(s.get("photo_paths") or "") or photos,
                                })
                                added.add((_nkm, _nrn))
                        continue
                    else:
                        continue
            if desc and (km, rn) not in added:
                notes.append({
                    "km_value": km,
                    "km_numeric": _to_norm_km(km),
                    "road_number": rn,
                    "note": desc,
                    "photo_paths": photos,
                })
                added.add((km, rn))
        return (p, bridges, high, road, other, notes)

    def build_word_bytes(self):
        proj, b, h, r, o, notes = self._report_data()
        return build_docx(proj, b, h, r, o, self._file_loader,
                          detail_notes=notes if notes else None, logo=self._logo_bytes(),
                          watermark=settings.WATERMARK, watermark_bytes=self._watermark_bytes())

    def convert_docx_to_pdf(self, docx_path, pdf_path):
        """把已生成的 docx 转成 PDF，版式与 Word 一致。

        依次试 WPS、MS Word、LibreOffice，都不行就返回失败。
        返回 (ok, err)。
        """
        docx_path = os.path.abspath(docx_path)
        pdf_path = os.path.abspath(pdf_path)
        err = ""
        # 1) WPS COM，版式跟 WPS 里看到的一致
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            wps_last = ""
            for progid in ("KWps.Application", "WPS.Application"):
                try:
                    app = win32com.client.DispatchEx(progid)
                    app.Visible = False
                    try:
                        app.DisplayAlerts = 0
                    except Exception:
                        pass
                    try:
                        doc = app.Documents.Open(os.path.abspath(docx_path), ReadOnly=True)
                        try:
                            # WPS 兼容 Word 对象模型：优先 ExportAsFixedFormat，失败回退 SaveAs(17)
                            try:
                                doc.ExportAsFixedFormat(os.path.abspath(pdf_path), 17)
                            except Exception:
                                doc.SaveAs(os.path.abspath(pdf_path), 17)
                            if os.path.isfile(pdf_path) and os.path.getsize(pdf_path) > 0:
                                return True, ""
                        finally:
                            try:
                                doc.Close(False)
                            except Exception:
                                pass
                    finally:
                        try:
                            app.Quit()
                        except Exception:
                            pass
                except Exception as e:
                    wps_last = str(e)
            err = "WPS 已运行但未生成有效PDF: %s" % wps_last
        except Exception as e:
            err = "WPS COM 不可用: %s" % e
        # 2) MS Word COM
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            try:
                doc = word.Documents.Open(docx_path, ReadOnly=True)
                try:
                    # wdFormatPDF = 17
                    doc.SaveAs(pdf_path, FileFormat=17)
                    if os.path.isfile(pdf_path) and os.path.getsize(pdf_path) > 0:
                        return True, ""
                finally:
                    try:
                        doc.Close(False)
                    except Exception:
                        pass
            finally:
                try:
                    word.Quit()
                except Exception:
                    pass
            err = "Word 已运行但未生成有效PDF"
        except Exception as e:
            err = "Word COM 不可用: %s" % e
        # 3) LibreOffice 回退
        try:
            import shutil
            soffice = shutil.which("soffice")
            if not soffice:
                for cand in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                             r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
                    if os.path.isfile(cand):
                        soffice = cand
                        break
            if soffice:
                from subprocess import run
                outdir = os.path.dirname(pdf_path)
                r = run([soffice, "--headless", "--convert-to", "pdf",
                         "--outdir", outdir, docx_path],
                        capture_output=True, timeout=180)
                base = os.path.splitext(os.path.basename(docx_path))[0] + ".pdf"
                cand = os.path.join(outdir, base)
                if os.path.isfile(cand) and os.path.getsize(cand) > 0:
                    if os.path.abspath(cand) != pdf_path:
                        shutil.move(cand, pdf_path)
                    return True, ""
                err = "LibreOffice 转换失败: " + (r.stderr or r.stdout or "").decode("utf-8", "ignore")
        except Exception as e:
            err = "LibreOffice 转换出错: %s" % e
        return False, err

    def render_html_to_pdf(self, html, pdf_path):
        """无任何办公软件时，用 Qt 内置引擎把“与 Word 相同布局”的 HTML 渲染为 PDF（零外部依赖）。

        docx 使用 A4 + 2.2cm 边距，此处 .page 外框按 A4 宽 210mm、内边距 22mm，
        内容区 166mm(=16.6cm) 与 docx 内容宽度一致，尽量对齐版式。
        """
        import os, sys
        from PySide6.QtCore import QEventLoop, QMarginsF, QUrl
        from PySide6.QtGui import QPageLayout, QPageSize
        from PySide6.QtWebEngineWidgets import QWebEngineView
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(sys.argv)
        print_css = (
            '@page{size:A4;margin:0;}'
            'html,body{margin:0 !important;padding:0 !important;background:#fff !important;}'
            '.page{box-sizing:border-box;width:210mm;padding:22mm;margin:0 auto;'
            'box-shadow:none !important;max-width:none !important;}'
        )
        if '</style>' in html:
            html = html.replace('</style>', '</style>' + print_css, 1)
        else:
            html = '<style>%s</style>%s' % (print_css, html)
        view = QWebEngineView()
        view.resize(794, 1123)
        view.show()
        loaded = [False]
        l0 = QEventLoop()

        def _on_load(ok):
            view.loadFinished.disconnect(_on_load)
            loaded[0] = ok
            l0.quit()

        view.loadFinished.connect(_on_load)
        view.setHtml(html, QUrl("about:blank"))
        l0.exec()
        if not loaded[0]:
            try:
                view.deleteLater()
            except Exception:
                pass
            return False, "HTML 加载失败"
        # 等待完成首帧布局，确保有可打印内容
        for _ in range(20):
            app.processEvents(QEventLoop.AllEvents, 50)
        layout = QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        result = [None]
        l1 = QEventLoop()

        def _on_pdf(data):
            result[0] = data
            l1.quit()

        view.page().printToPdf(_on_pdf, layout)
        l1.exec()
        try:
            view.deleteLater()
        except Exception:
            pass
        data = result[0]
        if data is not None and len(data) > 0:
            try:
                with open(os.path.abspath(pdf_path), "wb") as f:
                    f.write(data.data())
                if os.path.getsize(pdf_path) > 0:
                    return True, ""
            except Exception:
                pass
        return False, "Qt 内置渲染未生成有效PDF"

    def build_report_html(self):
        proj, b, h, r, o, notes = self._report_data()
        return build_html(proj, b, h, r, o, self._url_loader,
                          detail_notes=notes if notes else None, logo_url=self._logo_url(),
                          watermark=settings.WATERMARK, watermark_url=self._watermark_url())

    def build_report_html_preview(self, tmpdir):
        """预览专用：缩略图落盘到临时目录，HTML 用相对文件名引用。

        由调用方把 QWebEngineView.setHtml 的 baseUrl 指到 tmpdir 的 file:// 路径，
        图片以相对文件名 name.jpg 直读本地磁盘，不联网不回环，打包版与源码版一致。
        """
        import hashlib
        from io import BytesIO
        from PIL import Image
        proj, b, h, r, o, notes = self._report_data()
        made = {}

        def loader(rel, max_side=240):
            rel = str(rel or "").replace("\\", "/")
            if not rel:
                return None
            key = (rel, max_side)
            if key in made:
                return made[key]
            data = self._load(rel)
            if not data:
                made[key] = ""
                return ""
            data = self._thumbnail(data, max_side)
            buf = BytesIO()
            Image.open(BytesIO(data)).convert("RGB").save(buf, "JPEG", quality=85)
            name = hashlib.md5(("prv:%s:%s" % (rel, max_side)).encode("utf-8")).hexdigest()[:12] + ".jpg"
            try:
                with open(os.path.join(tmpdir, name), "wb") as f:
                    f.write(buf.getvalue())
            except Exception:
                pass
            made[key] = name
            return name

        return build_html(proj, b, h, r, o, loader,
                          detail_notes=notes if notes else None, logo_url=self._logo_url(),
                          watermark=settings.WATERMARK, watermark_url=self._watermark_url())

    # JSON 备份
    def export_json(self):
        data = {
            "app": "road_survey", "version": 1, "exported_at": _now(),
            "project": self.project2dict(self.project),
            "bridges": [self.obj2dict(x) for x in (self.db.get_bridges() if self.db else [])],
            "high": [self.obj2dict(x) for x in (self.db.get_high_obstacles() if self.db else [])],
            "road": [self.obj2dict(x) for x in (self.db.get_road_obstacles() if self.db else [])],
            "other": [self.obj2dict(x) for x in (self.db.get_other_obstacles() if self.db else [])],
            "notes": self.db.get_detail_notes() if self.db else [],
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    @staticmethod
    def obj2dict(obj):
        if obj is None:
            return None
        return {
            "project_name": obj.project_name, "cargo_params": obj.cargo_params,
            "vehicle_config": obj.vehicle_config, "surveyor": obj.surveyor,
            "survey_date": obj.survey_date, "start_point": obj.start_point,
            "end_point": obj.end_point, "distance": obj.distance,
            "remarks": obj.remarks, "logistics_summary": obj.logistics_summary,
            "route_map_path": obj.route_map_path,
        } if isinstance(obj, Project) else {
            "name": obj.name, "km_value": obj.km_value,
            "km_numeric": obj.km_numeric, "road_number": obj.road_number,
            "photo_paths": obj.photo_paths,
        }

    @staticmethod
    def project2dict(p):
        return asdict(p) if p is not None else None

    def import_json(self, text):
        data = json.loads(text)
        if not isinstance(data, dict) or data.get("app") != "road_survey":
            raise ConfigError("不是本系统的备份文件")
        def mk(cls, d):
            o = cls()
            for k in cls.__dataclass_fields__:
                if k in d:
                    setattr(o, k, d[k])
            o.created_at = o.created_at or _now()
            o.updated_at = o.updated_at or _now()
            return o
        p = data.get("project")
        bridges = data.get("bridges") or []
        high = data.get("high") or []
        road = data.get("road") or []
        other = data.get("other") or []
        notes = data.get("notes") or []
        self.db.begin_batch()
        try:
            self.db.clear_all_data()
            if isinstance(p, dict):
                proj = mk(Project, p)
                self.db.insert_project(proj)
                self.project = self.db.get_project()
            for d in bridges:
                self.db.insert_bridge(mk(Bridge, d))
            for d in high:
                self.db.insert_high_obstacle(mk(HighObstacle, d))
            for d in road:
                self.db.insert_road_obstacle(mk(RoadObstacle, d))
            for d in other:
                self.db.insert_other_obstacle(mk(OtherObstacle, d))
            self.db.replace_detail_notes(notes or [])
            self.db.commit_batch()
        except Exception:
            try:
                self.db.rollback_batch()
            except Exception:
                pass
            raise

    # 兼容 .db 导入 / 导出
    def export_db(self, dest_path):
        dbtransfer.export_to_compatible(self.db, dest_path)

    def import_db_file(self, src_path):
        dbtransfer.import_from_compatible(self.db, src_path)
        self.project = self.db.get_project()

    # 带图 zip 备份导出 / 导入
    def _all_photo_paths(self):
        paths = []
        for x in (self.db.get_bridges() if self.db else []):
            paths += list(x.photo_paths or [])
        for x in (self.db.get_high_obstacles() if self.db else []):
            paths += list(x.photo_paths or [])
        for x in (self.db.get_road_obstacles() if self.db else []):
            paths += list(x.photo_paths or [])
        for x in (self.db.get_other_obstacles() if self.db else []):
            paths += list(x.photo_paths or [])
        if self.project and self.project.route_map_path:
            paths.append(self.project.route_map_path)
        return [p for p in paths if p]

    def export_bundle(self, dest_path):
        tmpdb = os.path.join(settings.DATA_DIR, "_export_tmp.db")
        try:
            self.export_db(tmpdb)
            with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(tmpdb, "data.db")
                for rel in self._all_photo_paths():
                    src = os.path.join(settings.DATA_DIR, rel)
                    if os.path.isfile(src):
                        z.write(src, rel)
        finally:
            if os.path.exists(tmpdb):
                os.remove(tmpdb)

    def import_bundle(self, src_path):
        tmpdir = tempfile.mkdtemp(prefix="rs_import_")
        try:
            with zipfile.ZipFile(src_path) as z:
                for n in z.namelist():
                    base = os.path.basename(n)
                    if (n.startswith("/") or ".." in n or ":" in n or n.startswith(".")):
                        raise ConfigError("备份包含非法文件名: %s" % n)
                z.extractall(tmpdir)
            dbpath = os.path.join(tmpdir, "data.db")
            if not os.path.isfile(dbpath):
                raise ConfigError("备份包缺少 data.db")
            self.import_db_file(dbpath)
            up = os.path.join(tmpdir, "uploads")
            if os.path.isdir(up):
                for fn in os.listdir(up):
                    sfp = os.path.join(up, fn)
                    if os.path.isfile(sfp):
                        shutil.copy(sfp, os.path.join(settings.UPLOAD_DIR, fn))
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    # 最近项目
    @staticmethod
    def load_recent():
        try:
            with open(settings.RECENT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    @staticmethod
    def save_recent(path):
        try:
            rec = SurveyController.load_recent()
            rec = [p for p in rec if p != path][:9]
            rec.insert(0, path)
            with open(settings.RECENT_FILE, "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False)
        except Exception:
            pass