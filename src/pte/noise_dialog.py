from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QPixmap, QImage
from PySide6.QtWidgets import (QDialog,QFormLayout,QComboBox,QSpinBox,QDoubleSpinBox,QPushButton,QColorDialog,QDialogButtonBox,QCheckBox,QLabel)
from PIL import Image
from .noise import ALGORITHMS,render

class NoiseDialog(QDialog):
    def __init__(self,win,edit=False):
        super().__init__(win); self.win=win; self.doc=win.doc; self.edit=edit
        self.original=self.doc.snapshot(); self.doc.mask_edit=False
        self.setWindowTitle('Edit procedural layer' if edit else 'Seamless noise')
        form=QFormLayout(self); p=self.doc.layer.params if edit else {}
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(80); self.timer.timeout.connect(self.preview)
        self.algorithm=QComboBox(); self.algorithm.addItems(ALGORITHMS); self.algorithm.setCurrentText(p.get('algorithm','FBM')); form.addRow('Algorithm',self.algorithm); self.algorithm.currentTextChanged.connect(self.schedule)
        def spin(name,key,lo,hi,value,decimal=False):
            w=QDoubleSpinBox() if decimal else QSpinBox(); w.setRange(lo,hi); w.setValue(p.get(key,value))
            if decimal: w.setSingleStep(.1)
            w.valueChanged.connect(self.schedule); form.addRow(name,w); return w
        self.seed=spin('Seed','seed',0,2147483647,42); self.scale=spin('Cells per tile','scale',1,32,4); self.octaves=spin('Octaves','octaves',1,5,4); self.persistence=spin('Persistence','persistence',0,1,.5,True); self.contrast=spin('Contrast','contrast',.1,5,1.5,True); self.levels=spin('Color levels','levels',0,32,0)
        self.colors=[QColor(*p['low']) if 'low' in p else QColor('#301c20'),QColor(*p['high']) if 'high' in p else QColor(win.color)]; self.buttons=[]
        for i,name in enumerate(('Low color','High color')):
            b=QPushButton(); self.buttons.append(b); b.clicked.connect(lambda checked=False,i=i:self.pick(i)); form.addRow(name,b); self.update_button(i)
        self.as_new_layer=QCheckBox('Create as new procedural layer'); self.as_new_layer.setChecked(not edit); self.as_new_layer.setEnabled(not edit); form.addRow(self.as_new_layer); self.as_new_layer.toggled.connect(self.schedule)
        self.overlay=QCheckBox('Composite over active layer (raster)'); self.overlay.setEnabled(not edit); form.addRow(self.overlay); self.overlay.toggled.connect(self.schedule)
        self.thumbnail=QLabel(); self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter); form.addRow('Live result',self.thumbnail)
        self.status=QLabel(''); form.addRow(self.status)
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); form.addRow(b); b.accepted.connect(self.accept); b.rejected.connect(self.reject)
        self.preview()
    def params(self):
        return dict(algorithm=self.algorithm.currentText(),seed=self.seed.value(),scale=self.scale.value(),octaves=self.octaves.value(),persistence=self.persistence.value(),contrast=self.contrast.value(),low=self.colors[0].getRgb(),high=self.colors[1].getRgb(),levels=self.levels.value())
    def update_button(self,i):
        c=self.colors[i]; self.buttons[i].setText(f'{c.name()} / A={c.alpha()}'); self.buttons[i].setStyleSheet(f'background: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()});')
    def pick(self,i):
        c=QColorDialog.getColor(self.colors[i],self,'Noise color',QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid(): self.colors[i]=c; self.update_button(i); self.schedule()
    def schedule(self,*args): self.timer.start()
    def preview(self):
        self.doc.restore(self.original); p=self.params()
        if self.as_new_layer.isChecked(): self.doc.add_noise_layer(p,f'{p["algorithm"]} Noise')
        else:
            layer=self.doc.layer
            if layer.locked: self.status.setText('Layer locked: choose new layer'); self.win.refresh(); return False
            im=render(self.doc.width,self.doc.height,**p)
            if self.overlay.isChecked(): layer.image=Image.alpha_composite(layer.image,im); layer.kind='raster'; layer.params={}
            else: layer.image=im; layer.kind='noise'; layer.params=p
        im=self.doc.composite(); q=QImage(im.tobytes(),im.width,im.height,im.width*4,QImage.Format.Format_RGBA8888).copy()
        self.thumbnail.setPixmap(QPixmap.fromImage(q).scaled(160,160,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation))
        self.status.setText('Live preview'); self.win.refresh(); return True
    def accept(self):
        self.timer.stop()
        if not self.preview(): return
        self.doc.before=self.original; self.doc.end(); self.win.refresh(); super().accept()
    def reject(self):
        self.timer.stop(); self.doc.restore(self.original); self.win.refresh(); super().reject()
