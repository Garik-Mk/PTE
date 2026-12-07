from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog,QFormLayout,QComboBox,QSpinBox,QDoubleSpinBox,QPushButton,QColorDialog,QDialogButtonBox,QCheckBox)
from PIL import Image
from .noise import ALGORITHMS,render

class NoiseDialog(QDialog):
    def __init__(self,win):
        super().__init__(win)
        self.win=win; self.doc=win.doc; self.setWindowTitle('Seamless noise')
        form=QFormLayout(self)
        self.algorithm=QComboBox(); self.algorithm.addItems(ALGORITHMS); self.algorithm.setCurrentText('FBM'); form.addRow('Algorithm',self.algorithm)
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(120); self.timer.timeout.connect(self.preview)
        self.algorithm.currentTextChanged.connect(self.schedule)
        def spin(name,lo,hi,value,decimal=False):
            w=QDoubleSpinBox() if decimal else QSpinBox(); w.setRange(lo,hi); w.setValue(value)
            if decimal: w.setSingleStep(.1)
            w.valueChanged.connect(self.schedule); form.addRow(name,w); return w
        self.seed=spin('Seed',0,2147483647,42); self.scale=spin('Cells per tile',1,32,4); self.octaves=spin('Octaves',1,5,4); self.persistence=spin('Persistence',0,1,.5,True); self.contrast=spin('Contrast',.1,5,1.5,True); self.levels=spin('Color levels (0/1 = smooth)',0,32,0)
        self.colors=[QColor('#301c20'),QColor(win.color)]; self.buttons=[]
        for i,name in enumerate(('Low color','High color')):
            b=QPushButton(); self.buttons.append(b); b.clicked.connect(lambda checked=False,i=i:self.pick(i)); form.addRow(name,b); self.update_button(i)
        self.overlay=QCheckBox('Preview composite over active layer'); form.addRow(self.overlay); self.overlay.toggled.connect(self.schedule)
        self.as_new_layer=QCheckBox('Create as new procedural layer'); self.as_new_layer.setChecked(True); form.addRow(self.as_new_layer)
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); form.addRow(b); b.accepted.connect(self.accept); b.rejected.connect(self.reject)
        self.preview_backup=None
        self.preview()

    def params(self):
        return dict(
            algorithm=self.algorithm.currentText(), seed=self.seed.value(), scale=self.scale.value(), octaves=self.octaves.value(),
            persistence=self.persistence.value(), contrast=self.contrast.value(), low=self.colors[0].getRgb(), high=self.colors[1].getRgb(), levels=self.levels.value()
        )

    def update_button(self,i):
        c=self.colors[i]; self.buttons[i].setText(f'{c.name()} / A={c.alpha()}'); self.buttons[i].setStyleSheet(f'background: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()});')
    def pick(self,i):
        c=QColorDialog.getColor(self.colors[i],self,'Noise color',QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid(): self.colors[i]=c; self.update_button(i); self.schedule()
    def schedule(self,*args): self.timer.start()

    def preview(self):
        if self.doc.active < len(self.doc.layers):
            layer = self.doc.layer
            if self.preview_backup is None:
                self.preview_backup = layer.clone()
        im=render(self.doc.width,self.doc.height,**self.params())
        if not self.as_new_layer.isChecked() and self.preview_backup is not None:
            if self.overlay.isChecked():
                layer=self.doc.layer
                layer.image=Image.alpha_composite(self.preview_backup.image, im)
                layer.kind='raster'; layer.params={}
            else:
                layer=self.doc.layer
                layer.image=im; layer.kind='raster'; layer.params={}
        self.win.refresh()

    def accept(self):
        self.timer.stop()
        if self.as_new_layer.isChecked():
            self.doc.begin(); self.doc.add_noise_layer(self.params(), f'{self.algorithm.currentText()} Noise'); self.doc.end()
        else:
            self.doc.begin(); self.preview(); self.doc.end()
        self.win.refresh(); super().accept()

    def reject(self):
        self.timer.stop()
        if self.preview_backup is not None and not self.as_new_layer.isChecked():
            self.doc.layers[self.doc.active]=self.preview_backup
        self.win.refresh(); super().reject()
