"""Development import of editor components and native rendering libraries only."""
import shutil,sys,re,zipfile,base64,unicodedata
from pathlib import Path
root=Path(__file__).resolve().parents[1]
if (root/'src/stable-ui/adapter.js').exists():
    raise SystemExit('Initial import only. Use node tools/build_stability.cjs to build the customized sources.')
S=Path(r'E:\稳定性系统')
B=Path(r'E:\HAILPVS\repo')
D=root/'engines/bend'
T=root/'engines/stability'
def copy(src,dst,paths):
    for p in paths:
        for f in src.glob(p):
            if not f.is_file():continue
            to=dst/f.relative_to(src)
            to.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,to)
def adapt(p,fun):
    s=p.read_text('utf-8-sig')
    p.write_text(fun(s),encoding='utf8')
copy(S,T,['app/rendering/*.py','backend/export.py','backend/review_archive.py']+['app/'+k+'.py' for k in 'assessment_presentation comparison measurements paths presentation route_table library project_recovery'.split()])
# Start the user library empty. No bundled sample projects or historical fleet.
adapt(T/'app/library.py',lambda s:s.replace('from .vehicle_reference_seed import REFERENCE_TRAILERS, SEED_MARKER, SEED_SOURCE','REFERENCE_TRAILERS, SEED_MARKER, SEED_SOURCE = (), "cosco-blank", "历史参考库"').replace('self._seed_vehicle_references(db)','pass'))
copy(B,D,['app/model/cad_obstacles.py','app/model/front_axle_examples.py','app/rendering/front_axle_review.py','app/rendering/report_assembler.py','app/rendering/trajectory_validation.py','docs/*.md'])
ui=D/'app/panels'
ui.mkdir(exist_ok=True)
for file in (B/'app/ui').glob('*.py'):
    if file.name not in ['login.py','main_window.py']:
        shutil.copyfile(file,ui/file.name)
main=(B/'app/ui/main_window.py').read_text('utf-8-sig')
def cut(a,b):
    global main
    main=main[:main.index(a)]+main[main.index(b,main.index(a)):]
cut('        self.examples_menu =','        m_file.addSeparator()')
cut('        examples_button =','        for label, action')
cut('    def action_example(', '    def action_open(')
main=main.replace('from app.model.examples import EXAMPLE_GROUPS, EXAMPLE_ROOT','').replace('        dialog.example_requested.connect(self.action_example)','        dialog.example_requested.connect(lambda _: self.action_open())')
main=main.replace('        m_file.addAction("退出系统", self.close)','').replace('class MainWindow(', 'class BendPanel(').replace('QSettings("HAILPVS", "HAILPVS")','QSettings(os.path.join(os.environ["COSCO_DATA"],"bend.ini"), QSettings.IniFormat)')
main=main.replace('    EXPORT_PWD,\n','')
# The existing integrated workbench handles its own report save dialog.
main=main[:main.index('    # ================= Word 导出')]+'''    def export_word(self):
        if self._current_for_export() is not None:
            self.review_action("word")
'''
main=main.replace('        self.unpack_model_data({})','        self.unpack_model_data({})\n        for edits in (self.edits,self._arc_edits,self._right_edits):\n            for field in edits.values(): field.clear()')
main=main.replace('        self._model_baseline = self._form_snapshot()\n\n    # ================= 数据','        self.action_new()\n        self._model_baseline = self._form_snapshot()\n\n    # ================= 数据')
main=main.replace('        row.addWidget(settings)','''        row.addWidget(settings)
        for label, key in [("导入方案","document"), ("AI 复核","review")]:
            item=QPushButton(label)
            item.setObjectName("HeaderButton")
            item.clicked.connect(lambda checked=False,k=key:self.review_action(k))
            row.addWidget(item)''')
main=main.replace('        self._methods_dialog.show()','        self._methods_dialog.setWindowModality(Qt.WindowModal)\n        self._methods_dialog.show()')
(ui/'bend.py').write_text(main,encoding='utf8')
# Palette only. Keep semantic danger/warning colors.
for file in ui.glob('*.py'):
    def colors(s):
        for old,new in [('157096','005fae'),('176d5e','0068b5'),('183145','163453'),('edf1f5','f1f5fa'),('d8e2ea','d4e1ef'),('172b48','12365a'),('dce8f9','e8f3ff'),('183b60','005fae')]:
            s=s.replace('#'+old,'#'+new)
        return s
    adapt(file,colors)
v=root/'runtime/venv/Lib/site-packages'
Q=Path(r'E:\HAILPVS\.test-deps')
copy(Q,v,['PyQt5/__init__.py','PyQt5/QtCore.pyd','PyQt5/QtGui.pyd','PyQt5/QtWidgets.pyd','PyQt5/QtPrintSupport.pyd','PyQt5/QtSvg.pyd','PyQt5/Qt5/plugins/platforms/qwindows.dll','PyQt5/Qt5/plugins/platforms/qoffscreen.dll','PyQt5/Qt5/plugins/styles/*.dll','PyQt5/Qt5/plugins/imageformats/*.dll','PyQt5/Qt5/bin/msvcp*.dll','PyQt5/Qt5/bin/vcruntime*.dll','PyQt5-*.dist-info/*','PyQt5_Qt5-*.dist-info/*']+['PyQt5/Qt5/bin/Qt5'+k+'.dll' for k in ['Core','Gui','Widgets','Svg','PrintSupport']])
with zipfile.ZipFile(next((root/'build/qt').glob('pyqt5_sip*cp312*.whl'))) as wheel:
    wheel.extractall(v)
f=root/'src/stable-ui'
copy(S/'frontend',f,['*.ts','tsconfig.json','style.css','docs.js','index.html'])
sys.path.insert(0,str(T))
from config import K1
zeros=','.join(str(i) for i in range(128,0x110000) if unicodedata.decimal(chr(i),None)==0)
def index(s):
    return s.replace('__K1__',str(K1)).replace('__DECIMAL_ZEROS__',zeros).replace('稳行 · ','中远海运 · ').replace('<strong>稳行</strong>','<strong>运输稳定性</strong>').replace('id="open-practice"', 'id="open-practice" hidden disabled').replace('<div class="top-actions">','<div class="top-actions"><button id="import-plan" class="button secondary">导入方案</button><button id="ask-ai" class="button secondary">AI 复核</button>')
adapt(f/'index.html',index)
adapt(f/'app.ts',lambda s:s.replace('loadExamples();',''))
adapt(f/'projectEvents.ts',lambda s:s.replace('attachDocument(api).then(()=>{','Promise.resolve().then(()=>{').replace("if(desktopProjects()){\n  try{sessionStorage", "if(desktopProjects())return;\n if(false){\n  try{sessionStorage"))
def docs(s):
    for path in (S/'docs/images').glob('*.png'):
        s=s.replace('/docs-images/'+path.name,'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode())
    return s
adapt(f/'docs.js',docs)
print("Editors prepared")
