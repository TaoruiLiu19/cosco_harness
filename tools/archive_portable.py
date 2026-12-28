"""Archive the portable tree only. Verify every CRC before reporting success."""
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(sys.argv[1]).resolve(strict=True)
assert root.name == "中远海运大件运输综合验算系统"
dest = root.with_name(root.name + "-Win64.zip")
files = sorted(p for p in root.rglob("*") if p.is_file())
allowed = {"engines", "src", "runtime", "assets", "licenses", "使用说明.txt",
           root.name+".exe", "Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll",
           "WebView2Loader.dll", "requirements.txt", "rebuild.ps1"}
if {p.name for p in root.iterdir()} != allowed:
    raise ValueError("Unexpected or missing package files")
for f in files:
    if (f.name.lower().startswith("rail-transfer") and f.suffix.lower()==".json") or f.suffix.lower() in {".model",".stab_model"} or f.name.lower() in {"case.json","lessons.json","sample.json"}:
        raise ValueError("Unexpected project data: "+str(f))
    if not f.resolve().is_relative_to(root) or set(f.parts) & {".dsh", ".env", "desktop-test", "dev-profile", "__pycache__", "WebView", "ChatView"}:
        raise ValueError(f)
with ZipFile(dest, "w", ZIP_DEFLATED, compresslevel=1) as z:
    for f in files:
        z.write(f, f.relative_to(root.parent))
print("Archive",len(files),dest.stat().st_size,flush=True)
with ZipFile(dest) as z:
    bad = z.testzip()
    if bad is not None or len(z.namelist()) != len(files):
        raise ValueError(bad)
with dest.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
dest.with_suffix(".zip.sha256").write_text(digest+"  "+dest.name+"\n",encoding="utf-8")
print("All CRCs OK",digest)
