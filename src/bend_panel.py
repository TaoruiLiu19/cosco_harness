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
from PyQt5.QtCore import QSize
from PyQt5.QtGui import QWindow, QIcon, QPixmap, QPainter
from PyQt5.QtWidgets import QToolBar, QToolButton
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QApplication, QScrollArea, QFrame, QPushButton, QWidget, QVBoxLayout, QHBoxLayout, QSizePolicy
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

    def _build_header(self):
        # Keep the original menu actions, including shortcuts, enablement and dialogs.
        # The model name moves into the shared status bar below the Qt surface.
        self.model_label=self._heading("未命名模型", "ModelName")
        self.model_label.hide()
        menu=self.menuBar()
        menu.hide()
        file_menu,tools,settings=[a.menu() for a in menu.actions() if a.menu()]
        strip=QToolBar("弯道通过性工具栏")
        strip.setMovable(False)
        strip.setFloatable(False)
        strip.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        strip.setIconSize(QSize(16,16))
        strip.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        # 注意：QToolBar 自身的 padding 会让 Qt 5 的工具栏布局按更高尺寸算，41px 高时按钮会被压扁。
        # 边距放到外层容器里控制，工具栏只设置按钮与分隔线样式。
        strip.setStyleSheet("""
            QToolBar {background:transparent;border:0;spacing:3px}
            QToolButton {background:transparent;border:1px solid transparent;border-radius:4px;color:#23425e;
                         font:13px "Microsoft YaHei UI";padding:4px 6px}
            QToolButton:hover,QToolButton:pressed{background:#e3effc;color:#004989;border-color:#bad5ee}
            QToolButton:disabled{color:#8a9baa}
            QToolBar::separator {background:#c8d8e7;width:1px;margin:7px 6px}
        """)
        self.toolbar_strip=strip
        def graphic(path):
            icon=QIcon()
            for size in (16,24,32,48):
                svg=QSvgRenderer(('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
                    '<path fill="none" stroke="#0064ad" stroke-width="1.8" stroke-linecap="round" '
                    'stroke-linejoin="round" d="'+path+'"/></svg>').encode())
                img=QPixmap(size,size)
                img.fill(Qt.transparent)
                painter=QPainter(img)
                svg.render(painter)
                painter.end()
                icon.addPixmap(img)
            return icon
        icons={
            "文件":"M3 6h7l2 3h9v12H3z",
            "新建":"M5 2h9l5 5v15H5zM14 2v6h5M9 14h6m-3-3v6",
            "打开":"M3 18V5h7l2 3h9v3M2 20l3-9h17l-3 9z",
            "保存":"M4 3h13l4 4v14H3V3zM8 3v6h8V3M7 21v-8h10v8",
            "另存为":"M4 3h13l4 4v4M3 3v18h7M8 3v6h8V3M13 18l6-6 3 3-6 6-4 1z",
            "导出 Word":"M12 3v12m-5-5 5 5 5-5M3 15v6h18v-6",
            "导入方案":"M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h5",
            "AI 复核":"M10 5Q10 12 2 13q8 1 8 9 1-8 8-9-7-1-8-8M19 2q0 4-4 4 4 0 4 4 0-4 4-4-4 0-4-4",
            "工具":"M9 4a6 6 0 0 0 7 8L6 22l-4-4 10-10M10 3l4 4 4-4",
            "设置":"M3 6h5m4 0h9M3 17h10m4 0h4M8 4h4v4H8zm5 11h4v4h-4z"
        }
        def dropdown(label,source):
            action=strip.addAction(graphic(icons[label]),label)
            action.setMenu(source)
            strip.widgetForAction(action).setPopupMode(QToolButton.InstantPopup)
        actions={a.text():a for a in file_menu.actions()}
        for label in ("新建","打开","保存","另存为"):
            a=actions.get(label+"模型") or actions[label]
            a.setIconText(label)
            a.setIcon(graphic(icons[label]))
            strip.addAction(a)
        strip.addSeparator()
        self.btn_export=strip.addAction(graphic(icons["导出 Word"]),"导出 Word",self.export_word)
        for label,key in (("导入方案","document"),("AI 复核","review")):
            strip.addAction(graphic(icons[label]),label,lambda checked=False,k=key:self.review_action(k))
        strip.addSeparator()
        for label,source in (("文件",file_menu),("工具",tools),("设置",settings)):
            dropdown(label,source)
        return self.model_label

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
        # 不显示填写示意图：未验算时保留空白画布。
        if self.cur_result:return
        self.guide=None
        self.img_label.set_preview(placeholder="")
    def action_clear_result(self,*args):
        super().action_clear_result()
        self.show_guide()
        if hasattr(self,"clear_boundary"):
            self.obstacle_button.setText("路内障碍与 DXF 图层 · "+str(len(self.road_obstacles))+" 项")
            self.boundary_button.setText("更换 DXF 路面边界" if self.cad_boundary else "导入 DXF 路面边界")
            self.clear_boundary.setVisible(self.cad_boundary is not None)
    def publish(self,action=None):
        data=self._form_snapshot()
        dirty=data!=self._model_baseline
        key=(data,id(self.cur_result),self.current_model_path,dirty)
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
        send(model=data,result=result,name=Path(self.current_model_path).stem,action=action,
             fileStatus="未保存" if dirty else ("已保存" if self.current_model_path else ""))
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
    panel=Panel()
    root=QWidget()
    root.setWindowFlags(Qt.FramelessWindowHint|Qt.Widget)
    root.setObjectName("BendRoot")
    root.setStyleSheet("QWidget#BendRoot{background:#eef3f9}")
    column=QVBoxLayout(root)
    column.setContentsMargins(0,0,0,0)
    column.setSpacing(0)
    shell=QFrame()
    shell.setObjectName("BendToolbarShell")
    shell.setFixedHeight(41)
    shell.setStyleSheet("QFrame#BendToolbarShell{background:#f5f8fc;border:0;border-bottom:1px solid #cddbe9}")
    row=QHBoxLayout(shell)
    row.setContentsMargins(10,0,10,0)
    row.setSpacing(0)
    row.addWidget(panel.toolbar_strip)
    column.addWidget(shell)
    area=QScrollArea()
    area.setFrameShape(QFrame.NoFrame)
    area.setWidgetResizable(True)
    area.setWidget(panel)
    column.addWidget(area,1)
    root.winId()
    root.windowHandle().setParent(parent)
    def fit():
        rect=wintypes.RECT()
        if not user32.GetClientRect(wintypes.HWND(native),ctypes.byref(rect)):
            app.quit();return
        scale=root.devicePixelRatioF()
        width,height=round(rect.right/scale),round(rect.bottom/scale)
        if width and height and (width!=root.width() or height!=root.height()):
            root.setGeometry(0,0,width,height)
            QTimer.singleShot(50,panel.show_guide)
    monitor=QTimer()
    monitor.timeout.connect(fit);monitor.start(120)
    fit()
    root.show()
    pipe=Pipe()
    pipe.packet.connect(panel.accept)
    pipe.closed.connect(app.quit)
    threading.Thread(target=pipe.read,daemon=True).start()
    QTimer.singleShot(100,panel.show_guide)
    QTimer.singleShot(120,lambda:panel.publish("ready"))
    app.exec_()
if __name__=="__main__":main()
