"""Shared compact controls for the workspace."""
from PySide6.QtCore import Qt, QSize, QPointF, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor, QPolygonF
from PySide6.QtWidgets import QToolButton, QMenu


def menu_button(parent, title, entries, tooltip=None):
    button = QToolButton(parent)
    button.setText(title)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    menu = QMenu(button)
    for entry in entries:
        if entry is None:
            menu.addSeparator(); continue
        text, callback = entry
        action = menu.addAction(text)
        action.triggered.connect(lambda checked=False, fn=callback: fn())
    button.setMenu(menu)
    if tooltip: button.setToolTip(tooltip)
    return button


def tool_icon(name):
    pix=QPixmap(28,28); pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor('#dce3eb'),1.8,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
    def line(x,y,a,b): p.drawLine(QPointF(x,y),QPointF(a,b))
    def poly(points): p.drawPolygon(QPolygonF([QPointF(*pt) for pt in points]))
    if name=='Pencil':
        poly([(5,23),(7,16),(19,4),(24,9),(12,21)]); line(16,7,21,12)
    elif name=='Eraser':
        poly([(4,17),(16,5),(24,13),(12,25)]); line(9,12,17,20); line(12,25,25,25)
    elif name=='Fill':
        poly([(4,13),(14,3),(24,13),(14,23)]); line(7,13,21,13); line(14,3,14,13); p.drawEllipse(QRectF(22,18,4,6))
    elif name=='Eyedropper':
        poly([(4,24),(7,17),(18,6),(23,11),(12,22)]); line(15,5,24,14)
    elif name=='Line': line(5,23,23,5)
    elif name=='Rectangle': p.drawRect(QRectF(5,6,18,16))
    elif name=='Ellipse': p.drawEllipse(QRectF(5,6,18,16))
    p.end(); return QIcon(pix)


def apply_theme(app):
    from PySide6.QtGui import QPalette
    pal=QPalette()
    for role, color in {'Window':'#252a32','WindowText':'#e4e9ef','Base':'#1b2027','AlternateBase':'#272e38','Text':'#e4e9ef','Button':'#303844','ButtonText':'#e4e9ef','Highlight':'#39668b','HighlightedText':'#ffffff','ToolTipBase':'#303844','ToolTipText':'#e4e9ef','PlaceholderText':'#a0aab8'}.items():
        pal.setColor(getattr(QPalette.ColorRole,role),QColor(color))
    pal.setColor(QPalette.ColorGroup.Disabled,QPalette.ColorRole.Text,QColor('#828b98'))
    pal.setColor(QPalette.ColorGroup.Disabled,QPalette.ColorRole.ButtonText,QColor('#828b98'))
    app.setPalette(pal)
    app.setStyleSheet('''
    QWidget { font-size: 12px; }
    QMenuBar { background: #252a32; padding: 3px; }
    QMenuBar::item:selected, QMenu::item:selected { background: #39668b; }
    QMenu { background: #29313b; border: 1px solid #485463; padding: 4px; }
    QMenu::item { padding: 7px 24px 7px 12px; }
    QPushButton, QToolButton { background: #303844; border: 1px solid #46515e; border-radius: 4px; padding: 5px 9px; }
    QPushButton:hover, QToolButton:hover { background: #414e5e; }
    QPushButton:checked, QToolButton:checked { background: #39668b; border-color: #76afd9; }
    QPushButton:disabled, QToolButton:disabled { color: #828b98; background: #292f38; }
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox { background: #1b2027; border: 1px solid #46515e; border-radius: 4px; padding: 4px 6px; }
    QListWidget { background: #1b2027; border: 1px solid #39434f; border-radius: 4px; outline: 0; }
    QListWidget::item { padding: 5px; }
    QListWidget::item:selected { background: #39668b; }
    QTabWidget::pane { border: 1px solid #39434f; }
    QTabBar::tab { background: #252a32; padding: 8px 12px; border-bottom: 2px solid transparent; }
    QTabBar::tab:selected { background: #303844; border-bottom-color: #76afd9; }
    QSplitter::handle { background: #414b58; }
    QDockWidget::title { background: #303844; padding: 7px; }
    QLabel[muted="true"] { color: #aeb9c7; }
    QScrollArea { border: 0; }
    ''')
