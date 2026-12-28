"""Symbolic input help only. No project dimensions or swept path are synthesized."""
from PyQt5.QtGui import QPainter,QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtCore import Qt

def preview(panel):
    tab=panel.input_tabs.currentIndex()
    flip=panel.cmb_road.currentIndex()==1 and panel.cmb_turn_direction.currentText()=="左转"
    def mark(x,y,s):
        return f'<text x="{x}" y="{y}" fill="#164e80" stroke="none" text-anchor="middle">{s}</text>'
    if tab==0:
        title=panel.cmb_road.currentText()+(" · "+panel.cmb_turn_direction.currentText() if panel.cmb_road.currentIndex()==1 else "")
        if panel.cmb_road.currentIndex()==0:
            shape='<path d="M90 355V305A220 220 0 0 1 310 85H445V175H310A130 130 0 0 0 180 305V355" fill="#e5f2ff"/><path d="M135 355V305A175 175 0 0 1 310 130H445" stroke-dasharray="9,6"/><path d="M310 305L155 150M148 164L155 150L169 147M300 305H320M310 295V315M310 85V175M304 93L310 85L316 93M304 167L310 175L316 167"/>'
            labels=mark(260,182,"道路外半径")+" "+mark(380 if not flip else 140,71,"车道宽度")
        else:
            shape='<path d="M100 347V90H432V184H255Q204 184 204 235V347" fill="#e5f2ff"/><path d="M152 347V206Q152 137 221 137H432" stroke-dasharray="10,5"/><path d="M100 307H204M396 90V184M255 235L219 199M249 235H261M255 229V241"/>'
            labels=mark(152 if not flip else 368,299,"入口宽度")+mark(396 if not flip else 124,79,"出口宽度")+mark(260,260,"内角半径")
        if flip:shape='<g transform="translate(520 0) scale(-1 1)">'+shape+'</g>'
        body=shape+labels
    else:
        full=panel.cmb_coupling_mode.currentText()=="全挂"
        title="横向稳定性" if tab==2 else panel.cmb_coupling_mode.currentText()+" · "+panel.cmb_trailer_type.currentText()
        if tab==2:
            body='<path d="M70 334H450M145 273H375V291H145ZM160 291V334H194V291M326 291V334H360V291M178 273V93H342V273" fill="#e6f2ff"/><path d="M258 66V334M117 192H400" stroke-dasharray="6,5"/><circle cx="258" cy="192" r="9"/><path d="M127 192V334M120 334H134M120 192H134M393 192V273M386 273H400M386 192H400"/>'+mark(94,249,"车货")+mark(94,271,"重心高")+mark(434,223,"货物")+mark(434,245,"重心高")+mark(290,180,"G")
        else:
            body='<path d="M30 302H490M34 268V210L59 170H100V241H138V268ZM157 243H451V261H157ZM182 242V127H430V242Z" fill="#e5f2ff"/><path d="M182 115V98H430V115M157 314V330H451V314M466 127H476V242H466M139 253H157"/>'
            for x in ([62,113,194,389,426] if full else [62,113,353,390,427]):
                body+=f'<circle cx="{x}" cy="282" r="18" fill="#fff"/><circle cx="{x}" cy="282" r="6"/>'
            body+=mark(306,87,"货物长度")+mark(305,355,"挂车长度")+mark(305,180,"货物高度 ↕")+mark(79,145,"牵引车")
    svg='<svg xmlns="http://www.w3.org/2000/svg" width="520" height="420" viewBox="0 0 520 420"><g stroke="#1566a7" stroke-width="2" fill="none" font-family="Microsoft YaHei UI" font-size="17">'+mark(260,32,"填写示意 · "+title)+body+mark(260,400,"仅说明测量位置，扫掠图在检验后生成")+'</g></svg>'
    result=QPixmap(1560,1260)
    result.fill(Qt.white)
    painter=QPainter(result)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return result