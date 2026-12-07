import math
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QAction, QKeySequence
from PySide6.QtWidgets import (QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSpinBox,QCheckBox,QComboBox,QColorDialog,QFileDialog,QDialog,QDialogButtonBox,QFormLayout,QMessageBox,QScrollArea,QSplitter)
from .document import Document

def qimage(im):
    return QImage(im.tobytes(),im.width,im.height,im.width*4,QImage.Format.Format_RGBA8888).copy()

def checker(p,r,step=10):
    p.fillRect(r,QColor('#696970'))
    for y in range(0,math.ceil(r.height()),step):
        for x in range(0,math.ceil(r.width()),step):
            if (x//step+y//step)%2==0:
                p.fillRect(QRectF(r.x()+x,r.y()+y,min(step,r.width()-x),min(step,r.height()-y)),QColor('#909097'))

class Canvas(QWidget):
    changed=Signal()
    def __init__(self,window):
        super().__init__(); self.win=window; self.last=None; self.setMouseTracking(True)
    def geometry_info(self):
        d=self.win.doc; z=self.win.zoom.value(); return (max(0,(self.width()-d.width*z)/2),max(0,(self.height()-d.height*z)/2),z)
    def resize_canvas(self):
        d=self.win.doc; z=self.win.zoom.value(); self.setMinimumSize(d.width*z+32,d.height*z+32); self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#202126')); d=self.win.doc; x,y,z=self.geometry_info(); r=QRectF(x,y,d.width*z,d.height*z)
        checker(p,r); p.drawImage(r,qimage(d.composite()))
        if self.win.grid.isChecked() and z>=5:
            p.setPen(QPen(QColor(0,0,0,60),1))
            for i in range(d.width+1): p.drawLine(int(x+i*z),int(y),int(x+i*z),int(y+d.height*z))
            for i in range(d.height+1): p.drawLine(int(x),int(y+i*z),int(x+d.width*z),int(y+i*z))
        p.setPen(QColor('#bcbcc2')); p.drawRect(r)
    def pixel(self,event):
        x,y,z=self.geometry_info(); pos=event.position(); return math.floor((pos.x()-x)/z),math.floor((pos.y()-y)/z)
    def draw(self,a,b):
        d=self.win.doc; c=self.win.color.getRgb() if self.win.tool.currentText()=='Pencil' else (0,0,0,0)
        d.line(*a,*b,c,self.win.brush.value(),self.win.wrap.isChecked()); self.changed.emit()
    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton: return
        a=self.pixel(event); d=self.win.doc
        if not (0<=a[0]<d.width and 0<=a[1]<d.height): return
        d.begin(); self.last=a; self.draw(a,a)
    def mouseMoveEvent(self,event):
        a=self.pixel(event); self.win.statusBar().showMessage(f'Pixel: {a[0]}, {a[1]}')
        if self.last is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.draw(self.last,a); self.last=a
    def mouseReleaseEvent(self,event):
        if self.last is not None:
            self.win.doc.end(); self.last=None; self.changed.emit()

class Preview(QWidget):
    def __init__(self,win): super().__init__(); self.win=win; self.setMinimumSize(180,180)
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#202126')); d=self.win.doc; n=int(self.win.repeat.currentText()); scale=min(self.width()/(d.width*n),self.height()/(d.height*n)); w,h=d.width*scale,d.height*scale; x,y=(self.width()-w*n)/2,(self.height()-h*n)/2
        checker(p,QRectF(x,y,w*n,h*n)); im=qimage(d.composite())
        for j in range(n):
            for i in range(n): p.drawImage(QRectF(x+i*w,y+j*h,w,h),im)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.doc=Document(); self.color=QColor('#ad6244'); self.resize(1100,740); self.setWindowTitle('Procedural Texture Editor — v0.1')
        root=QWidget(); self.setCentralWidget(root); layout=QHBoxLayout(root); split=QSplitter(); layout.addWidget(split)
        left=QWidget(); lv=QVBoxLayout(left); toolbar=QHBoxLayout(); lv.addLayout(toolbar)
        self.tool=QComboBox(); self.tool.addItems(['Pencil','Eraser']); toolbar.addWidget(self.tool)
        self.color_btn=QPushButton('Color'); self.color_btn.clicked.connect(self.pick); toolbar.addWidget(self.color_btn); self.update_color()
        self.brush=QSpinBox(); self.brush.setRange(1,32); toolbar.addWidget(QLabel('Brush')); toolbar.addWidget(self.brush)
        self.zoom=QSpinBox(); self.zoom.setRange(1,40); self.zoom.setValue(16); toolbar.addWidget(QLabel('Zoom')); toolbar.addWidget(self.zoom)
        self.grid=QCheckBox('Grid'); self.grid.setChecked(True); toolbar.addWidget(self.grid); self.wrap=QCheckBox('Wrap X/Y'); self.wrap.setChecked(True); toolbar.addWidget(self.wrap)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); self.canvas=Canvas(self); scroll.setWidget(self.canvas); lv.addWidget(scroll); split.addWidget(left)
        right=QWidget(); rv=QVBoxLayout(right); rv.addWidget(QLabel('TILE PREVIEW')); self.repeat=QComboBox(); self.repeat.addItems(['2','3','5','9']); self.repeat.setCurrentText('3'); rv.addWidget(self.repeat); self.preview=Preview(self); rv.addWidget(self.preview,1); self.info=QLabel(); rv.addWidget(self.info); split.addWidget(right); split.setSizes([760,300])
        self.canvas.changed.connect(self.refresh); self.zoom.valueChanged.connect(self.canvas.resize_canvas); self.grid.toggled.connect(self.canvas.update); self.repeat.currentTextChanged.connect(self.preview.update)
        file=self.menuBar().addMenu('File'); edit=self.menuBar().addMenu('Edit'); self.action(file,'New', 'Ctrl+N',self.new); self.action(file,'Import PNG','Ctrl+O',self.load); self.action(file,'Export PNG','Ctrl+Shift+S',self.save); self.action(edit,'Undo','Ctrl+Z',self.undo); self.action(edit,'Redo','Ctrl+Y',self.redo); self.action(edit,'Clear',None,self.clear)
        self.canvas.resize_canvas(); self.refresh()
    def action(self,menu,name,shortcut,fn):
        a=QAction(name,self); a.triggered.connect(fn); menu.addAction(a)
        if shortcut: a.setShortcut(QKeySequence(shortcut))
    def update_color(self): self.color_btn.setStyleSheet(f'background:{self.color.name()}; color:white; padding:5px;')
    def pick(self):
        c=QColorDialog.getColor(self.color,self)
        if c.isValid(): self.color=c; self.update_color()
    def refresh(self): self.canvas.update(); self.preview.update(); self.info.setText(f'{self.doc.width} × {self.doc.height} px | RGBA')
    def confirm_replace(self):
        return QMessageBox.question(self,'Replace texture','Replace current texture? Export any work you want to keep first.')==QMessageBox.StandardButton.Yes
    def new(self):
        dialog=QDialog(self); dialog.setWindowTitle('New texture'); form=QFormLayout(dialog); w=QSpinBox(); h=QSpinBox()
        for s in (w,h): s.setRange(1,1024); s.setValue(32)
        form.addRow('Width',w); form.addRow('Height',h); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); form.addRow(buttons); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
        if dialog.exec() and self.confirm_replace(): self.doc=Document(w.value(),h.value()); self.canvas.resize_canvas(); self.refresh()
    def load(self):
        from PIL import Image
        path,_=QFileDialog.getOpenFileName(self,'Import PNG','','PNG (*.png)')
        if not path or not self.confirm_replace(): return
        try:
            with Image.open(path) as im:
                d=Document(*im.size); d.layers[0].image=im.convert('RGBA')
            self.doc=d; self.canvas.resize_canvas(); self.refresh()
        except Exception as e: QMessageBox.warning(self,'Import error',str(e))
    def save(self):
        path,_=QFileDialog.getSaveFileName(self,'Export PNG','texture.png','PNG (*.png)')
        if path:
            try: self.doc.export(path if path.lower().endswith('.png') else path+'.png')
            except Exception as e: QMessageBox.warning(self,'Export error',str(e))
    def undo(self): self.doc.undo(); self.refresh()
    def redo(self): self.doc.redo(); self.refresh()
    def clear(self): self.doc.begin(); self.doc.image.paste((0,0,0,0),(0,0,self.doc.width,self.doc.height)); self.doc.end(); self.refresh()
