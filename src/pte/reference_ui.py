from PySide6.QtCore import Qt, QRectF, QSettings
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QDockWidget,QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QComboBox,QLineEdit,QListWidget,QFileDialog,QMessageBox,QGridLayout)
from PIL import Image
from .reference import vanilla_entries, load_vanilla, palette, installed_jars
from .ui import checker, qimage

class ReferenceCanvas(QWidget):
    def __init__(self,dock):
        super().__init__(); self.dock=dock; self.setMinimumSize(160,160); self.setMouseTracking(True)
    def geometry_info(self):
        im=self.dock.image
        if im is None: return QRectF()
        n=int(self.dock.repeat.currentText()); s=min(self.width()/im.width/n,self.height()/im.height/n)
        w,h=im.width*s,im.height*s
        return QRectF((self.width()-w*n)/2,(self.height()-h*n)/2,w*n,h*n)
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#202126')); im=self.dock.image
        if im is None: return
        r=self.geometry_info(); checker(p,r); n=int(self.dock.repeat.currentText()); w,h=r.width()/n,r.height()/n; qi=qimage(im)
        for y in range(n):
            for x in range(n): p.drawImage(QRectF(r.x()+x*w,r.y()+y*h,w,h),qi)
    def sample(self,event):
        im=self.dock.image; r=self.geometry_info(); pos=event.position()
        if im is None or not r.contains(pos): return None
        n=int(self.dock.repeat.currentText()); x=int((pos.x()-r.x())/r.width()*im.width*n)%im.width; y=int((pos.y()-r.y())/r.height()*im.height*n)%im.height
        return im.getpixel((x,y))
    def mouseMoveEvent(self,event):
        c=self.sample(event)
        if c is not None: self.dock.pixel.setText('RGBA: '+str(c))
    def mousePressEvent(self,event):
        c=self.sample(event)
        if c is not None and event.button()==Qt.MouseButton.LeftButton: self.dock.win.set_color(QColor(*c))

class ReferenceDock(QDockWidget):
    def __init__(self,win):
        super().__init__('Reference texture',win); self.win=win; self.image=None; self.jar=None; self.names=[]; self.settings=QSettings('PTE','ProceduralTextureEditor')
        widget=QWidget(); self.setWidget(widget); layout=QVBoxLayout(widget)
        self.source=QComboBox(); self.source.addItems(['Mod textures','Vanilla Minecraft']); layout.addWidget(self.source)
        row=QHBoxLayout(); layout.addLayout(row)
        for title,fn in [('Open PNG…',self.open_png),('Minecraft JAR…',self.choose_jar),('Refresh',self.reload)]:
            b=QPushButton(title); b.clicked.connect(fn); row.addWidget(b)
        self.filter=QLineEdit(); self.filter.setPlaceholderText('Search reference…'); layout.addWidget(self.filter)
        self.list=QListWidget(); self.list.setMaximumHeight(135); layout.addWidget(self.list)
        self.label=QLabel('No reference loaded'); self.label.setWordWrap(True); layout.addWidget(self.label)
        self.repeat=QComboBox(); self.repeat.addItems(['1','2','3','5']); layout.addWidget(self.repeat)
        self.canvas=ReferenceCanvas(self); layout.addWidget(self.canvas,1)
        self.pixel=QLabel('Click any pixel to sample RGBA'); layout.addWidget(self.pixel)
        self.swatches=QGridLayout(); layout.addLayout(self.swatches)
        b=QPushButton('Add reference colors to Custom'); b.clicked.connect(self.add_palette); layout.addWidget(b)
        self.source.currentTextChanged.connect(self.reload); self.filter.textChanged.connect(self.populate); self.list.itemClicked.connect(self.open_selected); self.repeat.currentTextChanged.connect(self.canvas.update)
        last=self.settings.value('reference_jar','')
        if last:
            try: self.set_jar(last)
            except Exception: pass
        self.reload()
    def set_jar(self,path):
        names=vanilla_entries(path)
        if not names: raise ValueError('No vanilla block/item textures found in this JAR')
        self.jar=str(path); self.names=names; self.settings.setValue('reference_jar',self.jar)
    def choose_jar(self):
        jars=installed_jars(); start=self.jar or (str(jars[0]) if jars else '')
        path,_=QFileDialog.getOpenFileName(self,'Select Minecraft client JAR',start,'JAR (*.jar)')
        if path:
            try: self.set_jar(path); self.source.setCurrentIndex(1); self.reload()
            except Exception as e: QMessageBox.warning(self,'Reference error',str(e))
    def reload(self,*args):
        if self.source.currentIndex()==1 and self.jar is None:
            for path in installed_jars():
                try: self.set_jar(path); break
                except Exception: continue
        self.populate()
    def populate(self,*args):
        self.list.clear(); self.lookup={}; query=self.filter.text().lower()
        if self.source.currentIndex()==0:
            for e in self.win.mod_browser.entries:
                if e.path.is_file(): self.lookup[e.namespace+':'+e.name]=e.path
        else: self.lookup={'minecraft:'+n:n for n in self.names}
        self.list.addItems(sorted(n for n in self.lookup if query in n.lower()))
    def open_selected(self,item):
        name=item.text()
        try:
            if self.source.currentIndex()==0: self.open_path(self.lookup[name],name)
            else: self.set_image(load_vanilla(self.jar,self.lookup[name]),name)
        except Exception as e: QMessageBox.warning(self,'Reference error',str(e))
    def open_png(self):
        path,_=QFileDialog.getOpenFileName(self,'Open reference PNG','','PNG (*.png)')
        if path: self.open_path(path,path)
    def open_path(self,path,name):
        try:
            with Image.open(path) as im: self.set_image(im.convert('RGBA'),name)
        except Exception as e: QMessageBox.warning(self,'Reference error',str(e))
    def set_image(self,im,name):
        self.image=im; self.label.setText(f'{name} | {im.width} × {im.height}'); self.canvas.update(); self.show()
        while self.swatches.count():
            w=self.swatches.takeAt(0).widget()
            if w: w.deleteLater()
        for i,c in enumerate(palette(im)):
            b=QPushButton(); b.setFixedSize(25,23); b.setToolTip(str(c)); b.setStyleSheet(f'background:rgba({c[0]},{c[1]},{c[2]},{c[3]});'); b.clicked.connect(lambda checked=False,c=c:self.win.set_color(QColor(*c))); self.swatches.addWidget(b,i//8,i%8)
    def add_palette(self):
        if self.image is None: return
        colors=self.win.palettes['Custom']
        for c in palette(self.image):
            h=QColor(*c).name(QColor.NameFormat.HexArgb)
            if h not in colors: colors.append(h)
        self.win.palette_select.setCurrentText('Custom'); self.win.show_palette()
