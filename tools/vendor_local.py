"""One-time source snapshot. Not part of application startup or end-user distribution."""
import ast, shutil, pathlib, sys, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
engines=root/'engines'
ds=Path(r'E:\DSH-gsv\studio-qa\native6-app')
st=Path(r'E:\稳定性系统')
bd=Path(r'E:\HAILPVS\repo')
lt=Path(r'E:\吊装\liftcalc\src\liftcalc')
def take(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if not dst.exists() or dst.read_bytes()!=src.read_bytes():
        shutil.copy2(src,dst)
def include(src,dst,*specs):
    for pat in specs:
        files=list(src.glob(pat))
        if not files:raise FileNotFoundError(pat)
        for f in files:
            if f.is_file() and not f.is_symlink() and '__pycache__' not in f.parts:
                take(f,dst/f.relative_to(src))
if 'engines' in sys.argv:
    include(st,engines/'stability','config.py','app/__init__.py','app/service.py','app/project_file.py','app/core/**/*.py','app/rendering/__init__.py','app/rendering/cad.py','app/drawing_catalog.py','app/rendering/charts.py','app/rendering/drawing_data.py')
    include(bd,engines/'bend','app/__init__.py','app/core/**/*.py','app/model/__init__.py','app/model/project.py','app/rendering/__init__.py',*['app/rendering/'+s+'.py' for s in ('sweep_view','sweep_dxf','sweep_3d','plot_geometry','summary','verdict_style')])
    # Filter obsolete GUI authentication data out of the shared configuration.
    cfg=ast.parse((bd/'config.py').read_text(encoding='utf-8-sig'))
    cfg.body=[n for n in cfg.body if isinstance(n,ast.Assign) and not any(getattr(t,'id',None) in {'LOGIN_USERS','EXPORT_PWD','WINDOW_TITLE'} for t in n.targets)]
    (engines/'bend/config.py').write_text('# HAILPVS constants for the calculation engine only.\n'+ast.unparse(cfg)+'\n',encoding='utf-8')
    include(lt,engines/'liftcalc','__init__.py','data/schema.sql','data/pack/**/*.csv','data/pack/*.yaml',*[s+'/**/*.py' for s in ('core','crane','drawing','codecheck','sections','fea','services','data','geometry','lifting')])
    for s in ('stability','bend','liftcalc'):
        print(s,len(list((engines/s).rglob('*.py'))))
if 'runtime' in sys.argv:
    rt=root/'runtime'
    app=rt/'DSH'
    allowed=['DeepSeek Harness.exe','*.dll','*.pak','*.dat','*.bin','version','*.txt','*.html','*.json','locales/*.pak',
             'resources/app.asar','resources/icon.png','resources/tray.ico','resources/app.asar.unpacked/**/*','resources/runtime/**/*']
    include(ds,app,*allowed)
    src=app/'resources/runtime/primary-runtime/dependencies/python'
    env=rt/'venv'
    take(src/'Lib/venv/scripts/nt/python.exe',env/'Scripts/python.exe')
    (env/'pyvenv.cfg').write_text("home = runtime\\DSH\\resources\\runtime\\primary-runtime\\dependencies\\python\ninclude-system-site-packages = false\nversion = 3.12.14\n",encoding='utf-8')
    print("runtime staged")
