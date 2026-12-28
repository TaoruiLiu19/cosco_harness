"""Exercise the included Qt forms without allowing native save prompts to write source projects."""
import os,sys,tempfile
from pathlib import Path
workspace=Path(__file__).resolve().parents[1]
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
target=workspace/'build'
os.environ["COSCO_DATA"]=str(target)
os.environ["MPLCONFIGDIR"]=str(target/"verify/plot-cache")
sys.path.insert(0,str(root/'src'))
from bend_panel import Panel,QApplication
from PyQt5.QtWidgets import QMessageBox
from app.panels.road_obstacle_dialog import RoadObstacleDialog
from app.panels.trajectory_dialog import TrajectoryDialog
from app.panels.sweep_playback import SweepPlaybackDialog
from app.panels.widgets import Sweep3DDialog
from app.model.project import save_model,load_model
from app.rendering.report_assembler import assemble_and_save
app=QApplication([])
def fail(*args):raise AssertionError(str(args[-1]))
QMessageBox.warning=QMessageBox.critical=fail
w=Panel()
w.timer.stop()
w.resize(1536,830)
def grab(name,widget=w):
    widget.grab()
    if widget is w and not w.cur_result:w.show_guide()
    widget.grab().save(str(target/('bend-'+name+'.png')))
assert not w.cur_result and all(not e.text() for e in w.edits.values())
grab("empty")
w.cmb_road.setCurrentText("直角弯道")
w.cmb_turn_direction.setCurrentText("左转")
assert 'W_lturn' not in w._inactive_fields()
grab("left")
for i in (1,2):
    w.input_tabs.setCurrentIndex(i);grab("tab"+str(i))
w.input_tabs.setCurrentIndex(0)
models=sorted(Path(r"E:\HAILPVS\repo").rglob("*.model"))
with tempfile.TemporaryDirectory() as folder:
    for path in models:
        w.unpack_model_data(load_model(path))
        snapshot=w._form_snapshot()
        dest=Path(folder)/'copy.model'
        save_model(w.pack_model_data(),dest)
        w.unpack_model_data(load_model(dest))
        assert snapshot==w._form_snapshot(),path.name
        assert not w.cur_result
        if os.getenv("COSCO_ALL_ROADS") or path.name.startswith(("示例5_","示例10_","示例15_","示例18_","示例19_","示例21_","示例24_")):
            w.run_calc()
            assert w.cur_result and w._orig_pixmap and w.process_sections.count()
            print(path.name,w.cur_result.verdict,flush=True)
            if path.name.startswith('示例5_'):
                grab("results")
                for dialog in (TrajectoryDialog,SweepPlaybackDialog,Sweep3DDialog):
                    d=dialog(w.cur_result,w)
                    grab(dialog.__name__,d)
                    d.deleteLater()
                assemble_and_save(w.cur_result,str(Path(folder)/"report.docx"))
                assert (Path(folder)/"report.docx").stat().st_size>1000
                w.edits['c_width'].setText('5.5')
                assert w.cur_result is None and not w.btn_export.isEnabled()
            if path.name.startswith('示例21_'):
                d=RoadObstacleDialog(w.road_obstacles,w)
                grab("obstacles",d)
                d.accept()
                assert len(d.obstacles)==len(w.road_obstacles)
print(len(models),'road projects read, saved and re-opened')
