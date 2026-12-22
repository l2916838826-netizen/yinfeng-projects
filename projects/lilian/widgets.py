"""力练桌面界面组件与本地绘图。"""
from pathlib import Path
from functools import lru_cache
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, QTimer
from PySide6.QtGui import (QFont, QColor, QIcon, QPixmap, QPainter, QPainterPath,
                            QLinearGradient, QRadialGradient, QPen, QDoubleValidator)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLineEdit, QScrollArea, QDialog, QSizePolicy, QApplication, QGraphicsDropShadowEffect)

ASSETS = Path(__file__).parent / 'assets'
GREEN = '#1c422f'
INK = '#182a21'
GRAY = '#67756c'
LIME = '#ddfa70'
LIGHT = '#f4f6f1'
RED = '#ad432e'
CENTER = Qt.AlignmentFlag.AlignCenter
TOP = Qt.AlignmentFlag.AlignTop
LEFT = Qt.AlignmentFlag.AlignLeft
STYLE = """
QWidget {color:#192b21; font-family:"Microsoft YaHei UI","Microsoft YaHei","Segoe UI"; font-size:14px;}
QMainWindow,QDialog,QWidget#paper {background:#f4f6f1;}
QScrollArea {background:transparent;border:none;}
QScrollBar:vertical {background:transparent;width:8px;margin:3px 0;}
QScrollBar::handle:vertical {background:#c8d2c9;min-height:40px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QLineEdit,QDateEdit,QComboBox,QSpinBox,QDoubleSpinBox {border:1px solid #dce3da;background:#f8faf6;
border-radius:9px;min-height:36px;padding:2px 10px;selection-background-color:#25573c;}
QLineEdit:focus,QDateEdit:focus,QComboBox:focus {border:1px solid #658c61;background:white;}
QCheckBox {spacing:9px;padding:5px 0;}
QCheckBox::indicator {width:18px;height:18px;border-radius:6px;border:1px solid #b6c7b7;background:white;}
QCheckBox::indicator:checked {background:#254c35;border:4px solid #cbeb72;width:12px;height:12px;}
QToolTip {background:#183b2a;color:white;padding:6px;border:0px;}
QSlider::groove:horizontal {background:#e5ece0;height:6px;border-radius:3px;}
QSlider::sub-page:horizontal {background:#5b8b5f;border-radius:3px;}
QSlider::handle:horizontal {background:#204731;border:2px solid #daef8a;width:15px;margin:-6px 0;border-radius:9px;}
"""

PATHS = {
 'user':'<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2"/>',
 'back':'<path d="M15 5l-7 7 7 7"/>',
 'go':'<path d="M9 5l7 7-7 7"/>',
 'arrow':'<path d="M4 12h16m-7-7 7 7-7 7"/>',
 'pulse':'<path d="M2 12h5l3-8 4 16 3-8h5"/>',
 'cal':'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-14 5h3m4 0h3"/>',
 'check':'<path d="M4 12l5 5L20 6"/>',
 'clock':'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
 'bar':'<g transform="rotate(-38 12 12)"><path stroke-width="3" d="M5 12h14M5.5 6v12m13-12v12"/><path d="M2 9v6M22 9v6"/></g>',
 'play':'<path d="M6 4v16l14-8z" fill="currentColor"/>',
 'swap':'<path d="M3 7h17l-4-4m5 14H4l4 4"/>',
 'info':'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.4"/>',
 'edit':'<path d="M4 16L16 4a2.83 2.83 0 0 1 4 4L8 20l-5 1zM14 6l4 4"/>',
 'save':'<path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/>',
 'chart':'<path d="M4 20V10m8 10V4m8 16v-7" stroke-width="3"/>',
 'close':'<path d="M5 5l14 14M19 5L5 19"/>',
 'shield':'<path d="M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM8 12l3 3 5-6"/>',
}


@lru_cache(None)
def icon(name, color=GREEN, size=20):
    svg = f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{PATHS[name].replace("currentColor", color)}</svg>'
    pix = QPixmap(size*3, size*3)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(3)
    return QIcon(pix)


def logo(size=44):
    p = QPixmap(3*size, 3*size)
    p.fill(Qt.transparent)
    q = QPainter(p)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(size*3/48, size*3/48)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor('#1a3827'))
    q.drawRoundedRect(QRectF(0,0,48,48),13,13)
    q.translate(24,24)
    q.rotate(-38)
    q.setBrush(QColor(LIME))
    for x,y,w,h in [(-11,-2,22,4),(-14,-11,5.5,22),(8.5,-11,5.5,22),(-18,-6,2.8,12),(15.2,-6,2.8,12)]:
        q.drawRoundedRect(QRectF(x,y,w,h),w/2 if w < 7 else 2,2)
    q.end()
    p.setDevicePixelRatio(3)
    return p


def txt(value, size=14, color=INK, bold=False, wrap=False, align=None):
    l = QLabel(str(value))
    l.setTextFormat(Qt.PlainText)
    l.setStyleSheet(f'background:transparent;color:{color};font-size:{size}px;font-weight:{700 if bold else 400};border:0;')
    l.setWordWrap(wrap)
    if wrap:
        l.setMinimumWidth(45)
        l.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    if align is not None:
        l.setAlignment(align)
    return l


def pixlabel(pix):
    l = QLabel()
    l.setPixmap(pix)
    l.setAlignment(CENTER)
    return l


def symbol(name, size=22, color=GREEN):
    return pixlabel(icon(name, color, size).pixmap(QSize(size,size), 2.0))


def badge(value, bg='#ebf2e5', fg=GREEN):
    l = txt(value)
    l.setStyleSheet(f'font-size:12px;font-weight:600;background:{bg};color:{fg};padding:4px 9px;border-radius:6px;')
    l.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return l


def box(horizontal=False, pad=0, gap=12, bg=None, radius=16, edge=False):
    w = QFrame()
    if bg:
        w.setObjectName('box')
        border = '1px solid #e2e8df' if edge else 'none'
        w.setStyleSheet(f'QFrame#box {{background:{bg};border-radius:{radius}px;border:{border};}}')
    l = QHBoxLayout(w) if horizontal else QVBoxLayout(w)
    l.setContentsMargins(*((pad,)*4 if isinstance(pad, int) else pad))
    l.setSpacing(gap)
    if not horizontal:
        l.setAlignment(TOP)
    return w


def add(parent, *children):
    l = parent.layout()
    for c in children:
        if c is None:
            continue
        if c == '*':
            l.addStretch(1)
        elif isinstance(c, int):
            l.addSpacing(c)
        elif isinstance(c, tuple):
            l.addWidget(*c)
        else:
            l.addWidget(c)
    return parent


def row(*widgets, gap=10, pad=0, bg=None, radius=14, edge=False):
    return add(box(True, pad, gap, bg, radius, edge), *widgets)


def column(*widgets, gap=10, pad=0, bg=None, radius=14, edge=False):
    return add(box(False, pad, gap, bg, radius, edge), *widgets)


def card(*widgets, gap=14, pad=22):
    return column(*widgets, gap=gap, pad=pad, bg='white', radius=18, edge=True)


def rule():
    w = QFrame()
    w.setFixedHeight(1)
    w.setStyleSheet('background:#e8ede6;')
    return w


def clear(w):
    l = w.layout()
    while l.count():
        item = l.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


def button(label, fn=None, kind='soft', sym=None, height=42, tip=''):
    b = QPushButton(label)
    b.setFixedHeight(height)
    b.setCursor(Qt.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
    theme = {
        'soft': ('#edf2e9', GREEN, '#e2ecda'),
        'dark': (GREEN, 'white', '#2f5941'),
        'lime': (LIME, '#193526', '#ebff9c'),
        'quiet': ('transparent', GRAY, '#eaf0e6'),
        'link': ('transparent', GREEN, '#edf3e9'),
        'warn': ('#faece8', RED, '#fbe0d7'),
        'chip': ('#eff3ed', GREEN, '#e6eddf'),
        'glass': ('#284937', '#ffffff', '#395c44'),
        'nav': ('transparent', '#5c6c61', '#f3f6f1'),
        'selected': ('#e9f1e5', GREEN, '#e3eddc'),
    }
    bg, fg, hover = theme[kind]
    r = height//2 if kind == 'chip' else min(11, height//3)
    fs = 13 if height < 39 else 15
    hpad = (10 if kind in ('quiet','link','chip') or height < 39 else 18) if label else 0
    b.setStyleSheet(f'QPushButton{{background:{bg};color:{fg};font-size:{fs}px;font-weight:600;border:none;'
                    f'border-radius:{r}px;padding:0 {hpad}px;}} QPushButton:hover{{background:{hover};}}'
                    'QPushButton:checked{background:#ddf877;color:#193526;} QPushButton:pressed{background:#9bb67d;}'
                    'QPushButton:disabled{background:#edf0eb;color:#98a399;}'
                    'QPushButton:focus{border:1px solid #90ac74;}')
    if sym:
        b.setIcon(icon(sym, fg, 18))
        b.setIconSize(QSize(18,18))
        if label:
            b.setText(' ' + label)
    if not label:
        b.setFixedWidth(height)
    if fn:
        b.clicked.connect(lambda checked=False: fn())
    return b


def field(value='', placeholder='', width=None):
    x = QLineEdit(str(value))
    x.setPlaceholderText(placeholder)
    if width:
        x.setFixedWidth(width)
    return x


def scroll(content):
    sa = QScrollArea()
    sa.setFrameShape(QFrame.NoFrame)
    sa.setWidgetResizable(True)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidget(content)
    sa.viewport().setStyleSheet('background:transparent;')
    return sa


def popup(parent, title, width=560, height=0):
    d = QDialog(parent)
    d.setWindowTitle('力练  ·  ' + title)
    d.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
    screen = parent.screen().availableGeometry()
    d.setFixedWidth(min(width, screen.width()-42))
    if height:
        d.resize(d.width(), min(height, screen.height()-90))
    l = QVBoxLayout(d)
    l.setContentsMargins(22,20,22,20)
    l.setSpacing(16)
    l.addWidget(txt(title, 21, INK, True))
    return d


def confirm(parent, title, detail, yes='确认'):
    d = popup(parent, title, 470)
    add(d, txt(detail, 15, GRAY, wrap=True), 4,
        row('*', button('取消', d.reject), button(yes, d.accept, 'dark')))
    return d.exec() == QDialog.Accepted


def message(parent, value, title='提示'):
    d = popup(parent, title, 460)
    add(d, txt(value, 15, GRAY, wrap=True), row('*',button('知道了', d.accept, 'dark')))
    d.exec()


class Hero(QFrame):
    def __init__(self):
        super().__init__()
        self.photo = QPixmap(str(ASSETS/'hero.jpg'))
        self.setMinimumHeight(310)
        l = QVBoxLayout(self)
        l.setSpacing(8)
        l.setContentsMargins(40,32,26,32)
        l.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

    def paintEvent(self, e):
        q = QPainter(self)
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect, 24,24)
        q.setClipPath(path)
        q.fillRect(rect, QColor('#030a06'))
        w,h = self.width(), self.height()
        pw = min(w*0.64, h*1.80)
        px = w - pw
        q.drawPixmap(QRectF(px,0,pw,h),self.photo,QRectF(0,0,1280,720))
        g = QLinearGradient(0,0,px+pw*0.25,0)
        g.setColorAt(0,QColor('#1c422d'))
        g.setColorAt(px/(px+pw*0.25),QColor('#102e20'))
        g.setColorAt(1,QColor(15,44,30,0))
        q.fillRect(rect,g)
        q.end()

