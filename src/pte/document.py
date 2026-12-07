from PIL import Image
from dataclasses import dataclass

@dataclass
class Layer:
    name: str
    image: Image.Image
    visible: bool = True

class Document:
    def __init__(self, width=32, height=32):
        if not (1 <= width <= 1024 and 1 <= height <= 1024):
            raise ValueError('Invalid dimensions')
        self.width, self.height = width, height
        self.layers = [Layer('Layer 1', Image.new('RGBA', (width,height)))]
        self.active = 0
        self.undo_stack, self.redo_stack = [], []
        self.before = None
    @property
    def image(self): return self.layers[self.active].image
    def begin(self): self.before = self.image.copy()
    def end(self):
        if self.before is not None and self.before.tobytes() != self.image.tobytes():
            self.undo_stack.append((self.active, self.before))
            del self.undo_stack[:-64]
            self.redo_stack.clear()
        self.before = None
    def undo(self):
        if self.undo_stack:
            i, im = self.undo_stack.pop(); self.redo_stack.append((i,self.layers[i].image.copy())); self.layers[i].image = im
    def redo(self):
        if self.redo_stack:
            i, im = self.redo_stack.pop(); self.undo_stack.append((i,self.layers[i].image.copy())); self.layers[i].image = im
    def dab(self,x,y,color,size=1,wrap=True):
        for dy in range(-(size//2), size-size//2):
            for dx in range(-(size//2), size-size//2):
                a,b=x+dx,y+dy
                if wrap: a,b=a%self.width,b%self.height
                if 0<=a<self.width and 0<=b<self.height: self.image.putpixel((a,b),color)
    def line(self,x0,y0,x1,y1,color,size=1,wrap=True):
        dx,dy=abs(x1-x0),-abs(y1-y0); sx=1 if x0<x1 else -1; sy=1 if y0<y1 else -1; err=dx+dy
        while True:
            self.dab(x0,y0,color,size,wrap)
            if (x0,y0)==(x1,y1): break
            e=2*err
            if e>=dy: err+=dy; x0+=sx
            if e<=dx: err+=dx; y0+=sy
    def footprint(self,x,y,size=1,wrap=True):
        return {(a%self.width,b%self.height) if wrap else (a,b)
                for a in range(x-size//2,x+size-size//2)
                for b in range(y-size//2,y+size-size//2)
                if wrap or (0<=a<self.width and 0<=b<self.height)}
    def fill(self,x,y,color,wrap=True):
        target=self.image.getpixel((x,y))
        if target==color: return
        queue=[(x,y)]; self.image.putpixel((x,y),color)
        while queue:
            a,b=queue.pop()
            for u,v in ((a-1,b),(a+1,b),(a,b-1),(a,b+1)):
                if wrap: u,v=u%self.width,v%self.height
                if 0<=u<self.width and 0<=v<self.height and self.image.getpixel((u,v))==target:
                    self.image.putpixel((u,v),color); queue.append((u,v))
    def shape(self,kind,a,b,color,size=1,wrap=True):
        if kind=='Line': self.line(*a,*b,color,size,wrap); return
        from PIL import ImageDraw
        x0,x1=sorted((a[0],b[0])); y0,y1=sorted((a[1],b[1]))
        mask=Image.new('1',(x1-x0+1,y1-y0+1)); draw=ImageDraw.Draw(mask)
        box=(0,0,mask.width-1,mask.height-1)
        if kind=='Rectangle': draw.rectangle(box,outline=1)
        else: draw.ellipse(box,outline=1)
        for y in range(mask.height):
            for x in range(mask.width):
                if mask.getpixel((x,y)): self.dab(x+x0,y+y0,color,size,wrap)
    def composite(self):
        out=Image.new('RGBA',(self.width,self.height))
        for layer in self.layers:
            if layer.visible: out=Image.alpha_composite(out,layer.image)
        return out
    def export(self,path): self.composite().save(path,'PNG')
