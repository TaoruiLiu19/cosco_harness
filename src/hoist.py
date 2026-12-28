"""Pure local calculation and export service. The desktop invokes one request per process."""
import base64, sys, uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engines/hoist'))
from liftcalc.data.importer import build_db
from liftcalc.data.repo import Repo
from liftcalc.drawing.dxf import to_dxf
from liftcalc.drawing.figures import elevation_figure
from liftcalc.drawing.svg import to_svg
from liftcalc.report.content import design_report, performance_citation, transfer_report
from liftcalc.report.render import report_html, write_report
from liftcalc.services.calc import run_case
from liftcalc.services.cases import CaseMeta
FORMATS=("dxf","svg","png","html","docx")
class DesktopApi:
    def __init__(self, repo: Repo):
        self._repo = repo
        self._window = None
        self._lock = RLock()
        self._snapshot = None
        self._transfer_sheets = {}
        self._transfer_report = None

    def models(self):
        return self._repo.workbench_models()

    def calculate(self, case):
        if case.get("kind") == "rail.transfer":
            from liftcalc.crane.transfer import (
                DUAL_LIMIT, RouteTooLong, Transfer, TransferSearchError, chart_rows, plan_transfer,
            )
            from liftcalc.drawing.transfer import sheets

            inputs = Transfer.model_validate(case["transfer"])
            meta = CaseMeta.model_validate(case.get("meta") or {})
            report_id = uuid.uuid4().hex
            try:
                inputs, result = plan_transfer(inputs, self._repo, diagnostics=True)
            except (TransferSearchError, RouteTooLong) as exc:
                result = {"status": "unplanned", "report_id": report_id, "summary": str(exc),
                          "reasons": list(exc.reasons) if isinstance(exc, TransferSearchError) else []}
                report = transfer_report(inputs, result, (), meta.model_dump())
                with self._lock:
                    self._transfer_sheets = {}
                    self._transfer_report = report_id, report
                return result
            drawings = sheets(inputs, result, meta=meta)
            tokens = [uuid.uuid4().hex for _ in drawings]
            previews = [dict(id=token, title=sheet.title, kind=sheet.meta["kind"], svg=to_svg(sheet, margin=0))
                        for token, sheet in zip(tokens, drawings, strict=True)]
            tables = {}
            catalog = {(c.brand, c.model) for c in inputs.cranes}
            documents = {key: self._repo.crane_model(*key).get("source_doc") for key in catalog}
            sources = ["、".join(dict.fromkeys(
                performance_citation(row["source_ref"], documents[c.brand, c.model])
                for row in chart_rows(c, self._repo, tables) if row.get("source_ref")
            )) for c in inputs.cranes]
            report = transfer_report(inputs, result, drawings, meta.model_dump(), sources)
            with self._lock:
                self._transfer_sheets = dict(zip(tokens, drawings, strict=True))
                self._transfer_report = report_id, report
            return {**result, "status": "planned", "report_id": report_id, "poses": inputs.route,
                    "required_clearance": inputs.plan_clearance, "load_limit": DUAL_LIMIT,
                    "stations": [dict(center=c.center, heading=c.heading) for c in inputs.cranes],
                    "configurations": [dict(brand=c.brand, model=c.model, config=c.config, boom=c.boom)
                                       for c in inputs.cranes],
                    "drawings": previews}
        if case.get("kind") != "crane.capability" or case.get("mode", "single") != "single":
            raise ValueError("此工作台仅支持单机")
        if not 0 < float(case.get("limit", .9)) <= 1 or not float(case["payload"]) > 0:
            raise ValueError("吊物质量须为正，负荷率上限须在 (0, 1] 内")
        result = run_case(case, self._repo)
        sheet = elevation_figure(result)
        token = uuid.uuid4().hex
        with self._lock:
            self._snapshot = token, result, sheet
        return {"id": token, "cap": result.aux["capability"], "warnings": result.warnings,
                "load": result.aux.get("load"),
                "svg": to_svg(sheet, margin=0) if sheet else None,
                "scale": sheet.meta["scale_denom"] if sheet else None}

    def _get(self, token):
        with self._lock:
            if token in self._transfer_sheets:
                return None, self._transfer_sheets[token]
            if not self._snapshot or token != self._snapshot[0]:
                raise ValueError("结果已变更，请重新计算")
            return self._snapshot[1:]

    def dxf(self, token):
        _, sheet = self._get(token)
        if not sheet:
            raise ValueError("无可供核图的表档")
        with TemporaryDirectory() as tmp:
            data = to_dxf(sheet, Path(tmp) / "result.dxf").read_bytes()
        return base64.b64encode(data).decode("ascii")

    def _get_report(self, token):
        with self._lock:
            if self._transfer_report and self._transfer_report[0] == token:
                return self._transfer_report[1]
            result, sheet = self._get(token)
        if result is None:
            raise ValueError("请从校核结果打开计算书。")
        return design_report(result, figure=sheet)

    def report(self, token):
        return report_html(self._get_report(token))

    def render(self, token: str, fmt: str) -> tuple[bytes, str]:
        """导出文件的字节内容（原生保存对话框和浏览器下载共用）。"""
        if fmt not in FORMATS:
            raise ValueError("不支持该导出")
        name = f"liftcalc-{token[:8]}.{fmt}"
        if fmt == "html":
            return self.report(token).encode("utf-8"), name
        if fmt == "docx":
            with TemporaryDirectory() as tmp:
                path = write_report(self._get_report(token), Path(tmp) / "result.docx")
                return path.read_bytes(), name
        _, sheet = self._get(token)
        if not sheet:
            raise ValueError("无可导出的图纸。")
        if fmt == "svg":
            return to_svg(sheet, margin=0).encode("utf-8"), name
        if fmt == "dxf":
            with TemporaryDirectory() as tmp:
                path = to_dxf(sheet, Path(tmp) / "result.dxf")
                return path.read_bytes(), name
        from liftcalc.drawing.png import to_png

        with TemporaryDirectory() as tmp:
            path = to_png(sheet, Path(tmp) / "result.png")
            return path.read_bytes(), name


def dispatch(request):
    api=DesktopApi(Repo(ROOT/"engines/hoist/liftcalc/data/published.sqlite"))
    op=request["action"]
    if op=="models":return {"models":api.models()}
    value=api.calculate(request["case"])
    if op=="calculate":return value
    if op!="export":raise ValueError("未知的吊装任务。")
    index=request.get("index")
    if index is None:token=value.get("report_id",value.get("id"))
    else:token=value["drawings"][int(index)]["id"]
    if request["format"]=="cad":
        from io import BytesIO
        import ezdxf
        sys.path.insert(0,str(ROOT/"engines/stability"))
        from app.rendering.cad import preview_dxf
        with TemporaryDirectory() as folder:
            buf=BytesIO()
            file=to_dxf(api._get(token)[1],Path(folder)/"drawing.dxf")
            preview_dxf(ezdxf.readfile(file),buf)
            blob=buf.getvalue()
    else:blob,_=api.render(token,request["format"])
    return {"content":base64.b64encode(blob).decode("ascii")}
