import base64,sys,json,tempfile,os
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/"src"))
from stability_service import dispatch
source=Path(r"E:\稳定性系统\examples")
with tempfile.TemporaryDirectory() as folder:
    os.environ["COSCO_DATA"]=os.environ["MPLCONFIGDIR"]=folder
    def call(path,data=None):
        return dispatch(dict(path="/api/"+path,data=data))
    examples=list(source.glob("*.stab_model"))
    def model(file):return json.loads(file.read_text('utf-8-sig'))
    case=model(next(source.glob("例3-1*.stab_model")))
    for f in examples:
        res=call("calculate-presentation",model(f))
        assert res["results"]["assessment"]["rows"]
    print(len(examples),"assessments",flush=True)
    key=call("library/add",["project","临时版本",case])["value"]
    assert call("library/read",[key])["value"]["model"]
    call("library/remove",[key])
    csv=base64.b64decode(call("route-table-template")["blob"])
    import csv as lib
    n=len(next(lib.reader([csv.decode('utf-8-sig').strip()])))
    csv+=("测试路段,2,1"+","*(n-3)+"\r\n").encode()
    print("Route",len(call("route-table",base64.b64encode(csv).decode())["rows"]),flush=True)
    for kind in ["support_dxf","geometry","forces","report","review_zip"]:
        content=base64.b64decode(call("export/"+kind,case)["blob"])
        print(kind,len(content),flush=True)
        assert len(content)>1000
    file=Path(folder)/'test.zip'
    file.write_bytes(content)
    print(call("verify",str(file))["file_count"],"items replayed",flush=True)