"""Local-only adapters. Input and output are one UTF-8 JSON document on stdio."""
import base64, contextlib, json, os, sys
from pathlib import Path
from io import BytesIO
ROOT=Path(__file__).resolve().parent.parent
ENGINES=ROOT/"engines"
os.environ['MPLBACKEND']='Agg'

def plate(out, draw, media="png"):
    # Never substitute a schematic for a failed native figure.
    try:
        buf=BytesIO()
        draw(buf)
        if buf.tell():
            out["plate"]="data:image/"+media+";base64,"+base64.b64encode(buf.getvalue()).decode()
    except Exception as exc:
        out["notes"].append("原图生成失败："+str(exc)[:150])
    return out

def stable(model,fmt=None):
    sys.path.insert(0,str(ENGINES/"stability"))
    from app.service import calculate_raw,serialize_result
    from app.project_file import decode_project
    params,raw=calculate_raw(decode_project(json.dumps(model).encode()))
    if fmt=="forces":
        from app.rendering.charts import draw_base_forces
        buf=BytesIO()
        draw_base_forces(raw["results"],buf)
        return buf.getvalue()
    if fmt=="dxf":
        from app.rendering.cad import build_support_dxf
        return as_dxf(build_support_dxf(params,raw["results"]))
    data=serialize_result(raw)
    result=data["results"]
    a=result["assessment"]
    rows=[[row["label"],row["display"],row["detail"]] for row in a["rows"]]
    for key,name in [("minimum_angle_deg","最小稳定角"),("ak_deg","允许横坡角"),("actual_deck_tilt_deg","实际车板倾角")]:
        val=result.get(key)
        if isinstance(val,(int,float)):rows.append([name,f"{val:.4f}°",key])
    def render(buf):
        from app.rendering.cad import build_support_dxf,preview_dxf
        preview_dxf(build_support_dxf(params,raw["results"]),buf)
    return plate(dict(engine="稳定性系统",state=a["state"],steps=[step.as_text() for step in raw["steps"]],rows=rows,notes=list(data["warnings"]),advice=result.get("level_advice","")),render)

def bend(model,fmt=None):
    sys.path.insert(0,str(ENGINES/"bend"))
    from inputs import build_bundle
    from app.core.passability import run_scene
    bundle=build_bundle(model)
    r=run_scene(bundle,with_reverse=True)
    if fmt=="dxf":
        from app.rendering.sweep_dxf import build_sweep_dxf
        return as_dxf(build_sweep_dxf(r))
    out=r.metrics
    rows=[]
    for label,key,unit in [("内缘净空","clearance_inner","m"),("外缘净空","clearance_outer","m"),("扫掠宽度","W_swept","m"),("所需转向角","steering_required_deg","°"),("转向限值","steering_limit_deg","°"),("走线半径","R_path","m")]:
        if isinstance(out.get(key),(int,float)):
            rows.append([label,f"{out[key]:.4f} {unit}",key])
    rows.append(["检验方法",out.get("method","见原程序"),out.get("trajectory_note","")])
    def render(buf):
        from app.rendering.sweep_view import draw_sweep_view
        draw_sweep_view(r,buf,dpi=135,style="classic")
    return plate(dict(engine="HAILPVS",state=r.verdict,rows=rows,notes=list(r.verdict_lines),
                advice="按原程序校核范围解读，走线回放为示意。"),render)

def lift(model,fmt=None):
    sys.path.insert(0,str(ENGINES))
    from liftcalc.data.repo import Repo
    from liftcalc.services.calc import run_case
    db=ENGINES/"liftcalc"/"data"/"liftcalc.sqlite"
    if not db.is_file():raise FileNotFoundError("缺少随附的吊装性能数据库，请恢复完整文件夹。")
    if model.get("kind") not in ("crane.select","crane.capability"):raise ValueError("请选择起重机能力反查或查表工况。")
    if model.get("mode")=="dual" and (not model.get("second") or not 0<float(model.get("left_share",0))<1):
        raise ValueError("双机抬吊需要副吊机型和有效的主吊分配比例。")
    result=run_case(model,Repo(db))
    if fmt in ("png","dxf"):
        from liftcalc.drawing.figures import elevation_figure
        from liftcalc.drawing.dxf import to_dxf
        from liftcalc.drawing.png import to_png
        from tempfile import TemporaryDirectory
        sheet=elevation_figure(result)
        if sheet is None:raise ValueError("本次验算没有生成原生立面图。")
        with TemporaryDirectory() as temp:
            path=Path(temp)/("lift."+fmt)
            (to_png if fmt=="png" else to_dxf)(sheet,path)
            return path.read_bytes()
    out=result.model_dump(mode="json")
    verdict={"PASS":"满足","FAIL":"不满足","UNKNOWN":"待核","N/A":"参考值"}
    cap=out.get("aux",{}).get("capability",{})
    rows=[[c["title"],verdict.get(c["verdict"],c["verdict"]),c["substituted"]+"　"+str(c.get("source") or "")] for c in out["checks"]]
    notes=list(out.get("warnings",[]))
    state=verdict.get(out["verdict"],out["verdict"])
    if model.get("mode")=="dual":
        notes.append("双机按原程序作分载能力反查，未校核指定幅度、钩高和双机空间干涉。")
    if cap.get("status"):notes.append(str(cap["status"])+" · "+str(cap.get("explanation","")))
    records=cap.get("records",[])
    if cap.get("mode")=="dual":
        records=[dict(cap[key],config=title,reason="满足" if cap[key]["ok"] else "不满足",radius=cap[key].get("max_radius")) for key,title in [("left","主吊"),("right","副吊")]]
    elif cap:
        for pt in records:
            pt["chosen"]=bool(cap.get("ok") and pt["reason"]=="满足" and (pt["radius"],pt["boom_len"],pt["config"])==(cap["max_radius"],cap["boom_len"],cap.get("config") or ""))
    else:
        aux=out["aux"]
        records=[dict(config=model.get("crane",{}).get("config","自带性能表"),radius=aux.get("used_radius"),boom_len=aux.get("used_boom_len"),rated_load=aux.get("rated_load_t"),source_ref=aux.get("source"),chosen=True)]
    def render(buf):
        from liftcalc.drawing.figures import elevation_figure
        from liftcalc.drawing.svg import to_svg
        sheet=elevation_figure(result)
        if sheet:buf.write(to_svg(sheet).encode())
    return plate(dict(engine="liftcalc "+str(out["engine_version"]),state=state,records=records,rows=rows,notes=notes,advice="请核对原表采用配置及工况限制。"),render,"svg+xml")

def as_dxf(doc):
    from io import StringIO
    buf=StringIO()
    doc.write(buf)
    return buf.getvalue().encode(doc.output_encoding,errors="dxfreplace")

def export_file(request):
    fn={"stable":stable,"bend":bend,"lift":lift}[request["kind"]]
    model=request["model"]
    fmt=request["format"]
    if fmt in ("dxf","png","forces"):
        blob=fn(model,fmt)
        if not isinstance(blob,bytes):raise ValueError("未生成该格式的图纸。")
    elif fmt=="docx":
        from docx import Document
        from docx.shared import Cm,RGBColor
        from docx.oxml.ns import qn
        result=fn(model)
        doc=Document()
        normal=doc.styles["Normal"]
        normal.font.name="Microsoft YaHei"
        normal.element.rPr.rFonts.set(qn("w:eastAsia"),"微软雅黑")
        title=doc.add_paragraph().add_run("中远海运   /   大件运输验算工作台")
        title.font.color.rgb=RGBColor(0,95,174)
        doc.add_heading(request["name"],0)
        doc.add_paragraph(result["engine"]+"    ·    "+result["state"]+"    ·    复核稿")
        if request.get("training"):doc.add_paragraph("本工程含练习参数。")
        doc.add_heading("分项结果",1)
        table=doc.add_table(rows=0,cols=3)
        table.style="Light Shading Accent 1"
        for entry in [["项目","结果","依据与说明"],*result["rows"]]:
            for cell,value in zip(table.add_row().cells,entry):cell.text=str(value)
        for line in [*result["notes"],result.get("advice")]:
            if line:doc.add_paragraph(str(line))
        if result.get("plate"):
            image=fn(model,"png") if fn is lift else base64.b64decode(result["plate"].split(",",1)[1])
            doc.add_heading("验算图纸",1)
            doc.add_picture(BytesIO(image),width=Cm(15))
        if result.get("steps"):
            doc.add_heading("计算过程",1)
            for line in result["steps"]:doc.add_paragraph(line)
        doc.add_heading("输入记录",1)
        for key,value in model.items():
            doc.add_paragraph(str(key)+"    "+json.dumps(value,ensure_ascii=False))
        doc.add_paragraph("供专业人员复核，不能单独作为施工批准。")
        buf=BytesIO()
        doc.save(buf)
        blob=buf.getvalue()
    else:raise ValueError("文件类型不支持")
    return {"content":base64.b64encode(blob).decode()}

def stability_panel(request):
    sys.path.insert(0,str(ROOT/"src"))
    from stability_service import dispatch
    return dispatch(request)

def hoisting(request):
    sys.path.insert(0,str(ROOT/"src"))
    from hoist import dispatch
    return dispatch(request)

def document(path):
    p=Path(path)
    if p.stat().st_size>30*1024*1024:raise ValueError("文档超过 30 MB，请按章节分开导入。")
    lines=[]
    truncated=False
    used=0
    def put(source,text):
        nonlocal used,truncated
        text=" ".join(text.split())
        if not text:return
        line=f"[{source}] {text}"
        if used+len(line)>120000:
            truncated=True
            return
        lines.append(line);used+=len(line)+1
    suffix=p.suffix.lower()
    if suffix in (".docx",".xlsx"):
        from zipfile import ZipFile
        with ZipFile(p) as z:
            if sum(i.file_size for i in z.infolist())>120*1024*1024:raise ValueError("文档解压后过大，请分开导入。")
    if suffix==".docx":
        from docx import Document
        doc=Document(p)
        for i,para in enumerate(doc.paragraphs,1):put(f"段{i}",para.text)
        for i,t in enumerate(doc.tables,1):
            for j,row in enumerate(t.rows,1):put(f"表{i}行{j}"," | ".join(c.text for c in row.cells))
    elif suffix==".xlsx":
        import openpyxl
        book=openpyxl.load_workbook(p,read_only=True,data_only=True,keep_links=False)
        for sheet in book:
            if sheet.sheet_state!="visible":continue
            if (sheet.max_row or 0)>10000 or (sheet.max_column or 0)>100:truncated=True
            for i,row in enumerate(sheet.iter_rows(max_row=min(sheet.max_row or 10000,10000),max_col=min(sheet.max_column or 100,100)),1):
                put(f"{sheet.title}行{i}"," | ".join(f"{c.coordinate} {c.value}" for c in row if c.value is not None))
                if used>=119000:truncated=True;break
        book.close()
    elif suffix==".pdf":
        from pypdf import PdfReader
        doc=PdfReader(p)
        if doc.is_encrypted:raise ValueError("请提供已解密的 PDF。")
        for i,page in enumerate(doc.pages,1):
            if i>180 or used>=119000:truncated=True;break
            for line in (page.extract_text() or "").splitlines():put(f"第{i}页",line)
    else:raise ValueError("支持 DOCX、XLSX 和文本型 PDF。")
    if not lines:raise ValueError("未提取到文字。扫描件请先做 OCR，公式请先在 Excel 中重算并保存。")
    return dict(name=p.name,text="\n".join(lines),truncated=truncated)

if __name__=="__main__":
    try:
        payload=json.load(sys.stdin)
        with contextlib.redirect_stdout(sys.stderr):
            result={"stability":stability_panel,"hoist":hoisting,"stable":stable,"bend":bend,"lift":lift,"document":document,"export":export_file}[sys.argv[1]](payload)
        data=json.dumps(result,ensure_ascii=False,allow_nan=False,default=str)
    except Exception as exc:
        data=json.dumps({"error":(str(exc) or type(exc).__name__)[:2400]},ensure_ascii=False)
    print(data)
