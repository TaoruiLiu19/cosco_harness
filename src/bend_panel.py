"""Embedded road editor. Only the workbench can supply the host window and message pipe."""
import os, sys, json, threading, ctypes, traceback
from pathlib import Path
from ctypes import wintypes
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engines/bend"))
os.environ["MPLBACKEND"]="QtAgg"
os.environ["QT_API"]="pyqt5"
from PyQt5.QtCore import Qt, QTimer, QObject, pyqtSignal, QCoreApplication
# Qt 5 default prefix loses non-ASCII folder names on Windows.
QCoreApplication.setLibraryPaths([str(ROOT/"runtime/venv/Lib/site-packages/PyQt5/Qt5/plugins")])
from PyQt5.QtGui import QWindow, QIcon, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QApplication, QScrollArea, QFrame, QPushButton
from app.panels.bend import BendPanel
from app.panels.widgets import ClickableImageLabel

def send(**packet):
    sys.stdout.write(json.dumps(packet,ensure_ascii=True,default=str,allow_nan=False)+"\n")
    sys.stdout.flush()

class Panel(BendPanel):
    def __init__(self):
        super().__init__()
        self.previous=None
        self.guide=None
        self.input_tabs.currentChanged.connect(self.show_guide)
        self.img_label.installEventFilter(self)
        for combo in (self.cmb_road,self.cmb_turn_direction,self.cmb_trailer_type,self.cmb_coupling_mode):
            combo.currentIndexChanged.connect(self.show_guide)
        self.show_guide()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.publish)
        self.timer.start(180)

    def eventFilter(self,obj,event):
        from PyQt5.QtCore import QEvent
        if event.type()==QEvent.Resize and obj is self.img_label and self.guide and not self.cur_result:
            self.img_label.setPixmap(self.guide.scaled(event.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        return super().eventFilter(obj,event)

    def action_new(self):
        super().action_new()
        if hasattr(self,"previous"): self.publish("reset")

    def action_open(self):
        previous=(self.current_model_path,self._form_snapshot())
        super().action_open()
        if previous!=(self.current_model_path,self._form_snapshot()):self.publish("reset")

    def _build_road_groups(self, layout):
        super()._build_road_groups(layout)
        self.obstacle_button=QPushButton("路内障碍与 DXF 图层")
        self.obstacle_button.clicked.connect(self.edit_obstacles)
        layout.addWidget(self.obstacle_button)
        self.boundary_button=QPushButton("导入 DXF 路面边界")
        self.boundary_button.clicked.connect(self.edit_boundary)
        layout.addWidget(self.boundary_button)
        self.clear_boundary=QPushButton("清除路面边界")
        self.clear_boundary.clicked.connect(self.remove_boundary)
        layout.addWidget(self.clear_boundary)

    def edit_obstacles(self):
        from app.panels.road_obstacle_dialog import RoadObstacleDialog
        dialog=RoadObstacleDialog(self.road_obstacles,self)
        if dialog.exec_():
            self.road_obstacles=dialog.obstacles
            self.action_clear_result()
        dialog.deleteLater()

    def edit_boundary(self):
        from PyQt5.QtWidgets import QFileDialog,QMessageBox
        from app.model.cad_obstacles import open_cad_obstacles
        from app.panels.cad_obstacle_dialog import CadObstacleImportDialog
        path,_=QFileDialog.getOpenFileName(self,"导入路面边界","","AutoCAD DXF (*.dxf)")
        if not path:return
        try:
            dialog=CadObstacleImportDialog(open_cad_obstacles(path),1,self,road_boundary=True)
            if dialog.exec_() and len(dialog.obstacles)==1:
                self.cad_boundary=dialog.obstacles[0]
                self.action_clear_result()
            dialog.deleteLater()
        except (OSError,ValueError) as exc:
            QMessageBox.warning(self,"导入失败",str(exc))

    def remove_boundary(self):
        self.cad_boundary=None
        self.action_clear_result()

    def show_guide(self,*args):
        if self.cur_result or not hasattr(self,"guide"):return
        from app.panels.guides import preview
        self.img_label.set_preview(placeholder="")
        self.guide=preview(self)
        self.img_label.setPixmap(self.guide.scaled(self.img_label.contentsRect().size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def action_clear_result(self,*args):
        super().action_clear_result()
        self.show_guide()
        if hasattr(self,"clear_boundary"):
            self.obstacle_button.setText("路内障碍与 DXF 图层 · "+str(len(self.road_obstacles))+" 项")
            self.boundary_button.setText("更换 DXF 路面边界" if self.cad_boundary else "导入 DXF 路面边界")
            self.clear_boundary.setVisible(self.cad_boundary is not None)
    def publish(self,action=None):
        data=self._form_snapshot()
        key=(data,id(self.cur_result),self.current_model_path)
        if key==self.previous and not action:return
        self.previous=key
        r=self.cur_result
        result=None
        if r:
            rows=[[label,format(r.metrics[k],".4f")+unit,k] for k,label,unit in [
                ("clearance_inner","内缘净空"," m"),("clearance_outer","外缘净空"," m"),("W_swept","扫掠宽度"," m"),
                ("steering_required_deg","所需转向角","°"),("steering_limit_deg","转向限值","°"),("R_path","走线半径"," m")]
                if isinstance(r.metrics.get(k),(int,float))]
            result=dict(engine="HAILPVS",state=r.verdict,notes=list(r.verdict_lines),rows=rows)
        send(model=data,result=result,name=Path(self.current_model_path).stem,action=action)
    def review_action(self,action):
        self.publish(action)
    def accept(self,message):
        try:
            if "model" in message:
                self.unpack_model_data(message["model"])
                self._set_model_path("")
            if message.get("run"):
                self.run_calc()
            self.publish()
        except Exception as exc:
            send(error=str(exc))

class Pipe(QObject):
    packet=pyqtSignal(dict)
    closed=pyqtSignal()
    def read(self):
        try:
            for line in sys.stdin:
                self.packet.emit(json.loads(line))
        finally:self.closed.emit()

def main():
    app=QApplication(["CoscoWorkbench"])
    app.setWindowIcon(QIcon(str(ROOT/"assets/cosco.ico")))
    native=int(sys.argv[1])
    user32=ctypes.windll.user32
    parent=QWindow.fromWinId(native)
    area=QScrollArea()
    area.setWindowFlags(Qt.FramelessWindowHint|Qt.Widget)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidgetResizable(True)
    panel=Panel()
    area.setWidget(panel)
    area.winId()
    area.windowHandle().setParent(parent)
    def fit():
        rect=wintypes.RECT()
        if not user32.GetClientRect(wintypes.HWND(native),ctypes.byref(rect)):
            app.quit();return
        scale=area.devicePixelRatioF()
        width,height=round(rect.right/scale),round(rect.bottom/scale)
        if width and height and (width!=area.width() or height!=area.height()):
            area.setGeometry(0,0,width,height)
            QTimer.singleShot(50,panel.show_guide)
    monitor=QTimer()
    monitor.timeout.connect(fit);monitor.start(120)
    fit()
    area.show()
    pipe=Pipe()
    pipe.packet.connect(panel.accept)
    pipe.closed.connect(app.quit)
    threading.Thread(target=pipe.read,daemon=True).start()
    QTimer.singleShot(100,panel.show_guide)
    QTimer.singleShot(120,lambda:panel.publish("ready"))
    app.exec_()
if __name__=="__main__":main()
