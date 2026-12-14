from __future__ import annotations
from PIL import Image, ImageChops
from dataclasses import dataclass, field
from pathlib import Path
import io, json, zipfile
import numpy as np
from .noise import render as render_noise
from .rotation import linked_edge_pixels, compatible_edges

BLEND_MODES = ('Normal', 'Multiply', 'Screen', 'Overlay', 'Add', 'Subtract')


def _blank(width, height):
    return Image.new('RGBA', (width, height), (0, 0, 0, 0))


@dataclass
class Layer:
    name: str
    image: Image.Image
    visible: bool = True
    locked: bool = False
    opacity: int = 255
    blend_mode: str = 'Normal'
    kind: str = 'raster'  # raster, solid, noise
    params: dict = field(default_factory=dict)
    mask: Image.Image | None = None

    def clone(self) -> 'Layer':
        return Layer(
            name=self.name,
            image=self.image.copy(),
            visible=self.visible,
            locked=self.locked,
            opacity=self.opacity,
            blend_mode=self.blend_mode,
            kind=self.kind,
            params=dict(self.params),
            mask=self.mask.copy() if self.mask else None,
        )

    def refresh_from_params(self, width: int, height: int):
        if self.kind == 'solid':
            color = tuple(self.params.get('color', (0, 0, 0, 0)))
            self.image = Image.new('RGBA', (width, height), color)
        elif self.kind == 'noise':
            p = dict(self.params)
            self.image = render_noise(width, height, **p)


class Document:
    def __init__(self, width=32, height=32):
        if not (1 <= width <= 1024 and 1 <= height <= 1024):
            raise ValueError('Invalid dimensions')
        self.width, self.height = width, height
        self.layers = [Layer('Layer 1', _blank(width, height))]
        self.active = 0
        self.undo_stack, self.redo_stack = [], []
        self.before = None
        self.mask_edit = False
        self.rotation_safe = False

    @property
    def image(self):
        return self.layer.mask if self.mask_edit and self.layer.mask is not None else self.layer.image

    @property
    def layer(self):
        return self.layers[self.active]

    def serialize(self):
        layers = []
        for layer in self.layers:
            buf = io.BytesIO()
            layer.image.save(buf, 'PNG')
            mask_bytes = None
            if layer.mask:
                mb = io.BytesIO()
                layer.mask.save(mb, 'PNG')
                mask_bytes = mb.getvalue()
            layers.append({
                'name': layer.name,
                'image': buf.getvalue(),
                'visible': layer.visible,
                'locked': layer.locked,
                'opacity': layer.opacity,
                'blend_mode': layer.blend_mode,
                'kind': layer.kind,
                'params': dict(layer.params),
                'mask': mask_bytes,
            })
        return {'width': self.width, 'height': self.height, 'active': self.active, 'rotation_safe': self.rotation_safe, 'layers': layers}

    @classmethod
    def deserialize(cls, data):
        doc = cls(data['width'], data['height'])
        doc.rotation_safe = bool(data.get('rotation_safe', False)) and doc.width == doc.height
        doc.layers = []
        for ld in data['layers']:
            im = Image.open(io.BytesIO(ld['image'])).convert('RGBA')
            mask = Image.open(io.BytesIO(ld['mask'])).convert('L') if ld.get('mask') else None
            doc.layers.append(Layer(
                name=ld['name'], image=im, visible=ld['visible'], locked=ld.get('locked', False),
                opacity=int(ld.get('opacity', 255)), blend_mode=ld.get('blend_mode', 'Normal'),
                kind=ld.get('kind', 'raster'), params=dict(ld.get('params', {})), mask=mask
            ))
        doc.active = min(max(0, data.get('active', 0)), len(doc.layers)-1)
        return doc

    def save_project(self, path):
        path = Path(path)
        if path.suffix.lower() != '.pte':
            path = path.with_suffix('.pte')
        meta = {
            'width': self.width,
            'height': self.height,
            'active': self.active,
            'rotation_safe': self.rotation_safe,
            'layers': []
        }
        with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for i, layer in enumerate(self.layers):
                img_name = f'layers/layer_{i}.png'
                buf = io.BytesIO()
                layer.image.save(buf, 'PNG')
                zf.writestr(img_name, buf.getvalue())
                mask_name = None
                if layer.mask:
                    mask_name = f'layers/layer_{i}_mask.png'
                    mb = io.BytesIO()
                    layer.mask.save(mb, 'PNG')
                    zf.writestr(mask_name, mb.getvalue())
                meta['layers'].append({
                    'name': layer.name,
                    'image': img_name,
                    'mask': mask_name,
                    'visible': layer.visible,
                    'locked': layer.locked,
                    'opacity': layer.opacity,
                    'blend_mode': layer.blend_mode,
                    'kind': layer.kind,
                    'params': layer.params,
                })
            zf.writestr('project.json', json.dumps(meta, indent=2))
        return path

    @classmethod
    def load_project(cls, path):
        path = Path(path)
        with zipfile.ZipFile(path, 'r') as zf:
            meta = json.loads(zf.read('project.json').decode('utf-8'))
            doc = cls(meta['width'], meta['height'])
            doc.rotation_safe = bool(meta.get('rotation_safe', False)) and doc.width == doc.height
            doc.layers = []
            for layer_meta in meta['layers']:
                im = Image.open(io.BytesIO(zf.read(layer_meta['image']))).convert('RGBA')
                mask = None
                if layer_meta.get('mask'):
                    mask = Image.open(io.BytesIO(zf.read(layer_meta['mask']))).convert('L')
                doc.layers.append(Layer(
                    name=layer_meta['name'], image=im, visible=layer_meta.get('visible', True),
                    locked=layer_meta.get('locked', False), opacity=int(layer_meta.get('opacity', 255)),
                    blend_mode=layer_meta.get('blend_mode', 'Normal'), kind=layer_meta.get('kind', 'raster'),
                    params=dict(layer_meta.get('params', {})), mask=mask,
                ))
            doc.active = min(max(0, meta.get('active', 0)), len(doc.layers)-1)
            return doc

    def snapshot(self):
        return self.serialize()

    def restore(self, snap):
        doc = Document.deserialize(snap)
        self.width, self.height = doc.width, doc.height
        self.layers, self.active = doc.layers, doc.active
        self.rotation_safe = doc.rotation_safe
        self.mask_edit = False

    def begin(self):
        self.before = self.snapshot()

    def end(self):
        if self.before is not None:
            after = self.snapshot()
            changed = (
                self.before['active'] != after['active'] or
                self.before.get('rotation_safe',False) != after.get('rotation_safe',False) or
                len(self.before['layers']) != len(after['layers']) or
                any(
                    b['name'] != a['name'] or b['visible'] != a['visible'] or b['locked'] != a['locked'] or
                    b['opacity'] != a['opacity'] or b['blend_mode'] != a['blend_mode'] or b['kind'] != a['kind'] or
                    b['params'] != a['params'] or b['image'] != a['image'] or b['mask'] != a['mask']
                    for b, a in zip(self.before['layers'], after['layers'])
                )
            )
            if changed:
                self.undo_stack.append(self.before)
                del self.undo_stack[:-64]
                self.redo_stack.clear()
        self.before = None

    def undo(self):
        if self.undo_stack:
            cur = self.snapshot()
            snap = self.undo_stack.pop()
            self.redo_stack.append(cur)
            self.restore(snap)

    def redo(self):
        if self.redo_stack:
            cur = self.snapshot()
            snap = self.redo_stack.pop()
            self.undo_stack.append(cur)
            self.restore(snap)

    def _ensure_editable(self):
        if self.layer.locked:
            raise ValueError('Layer is locked')
        if self.mask_edit and self.layer.mask is not None: return
        if self.layer.kind != 'raster':
            self.rasterize_active()

    def add_layer(self, name=None):
        name = name or f'Layer {len(self.layers)+1}'
        self.mask_edit = False
        idx = self.active + 1
        self.layers.insert(idx, Layer(name, _blank(self.width, self.height)))
        self.active = idx

    def add_solid_layer(self, color, name='Solid color'):
        self.mask_edit = False
        idx = self.active + 1
        layer = Layer(name, Image.new('RGBA', (self.width, self.height), tuple(color)), kind='solid', params={'color': list(color)})
        self.layers.insert(idx, layer)
        self.active = idx

    def add_noise_layer(self, params, name='Noise'):
        self.mask_edit = False
        idx = self.active + 1
        layer = Layer(name, _blank(self.width, self.height), kind='noise', params=dict(params))
        layer.refresh_from_params(self.width, self.height)
        self.layers.insert(idx, layer)
        self.active = idx

    def duplicate_active(self):
        layer = self.layer.clone()
        layer.name = f'{layer.name} Copy'
        self.layers.insert(self.active + 1, layer)
        self.active += 1

    def remove_active(self):
        self.mask_edit = False
        if len(self.layers) == 1:
            self.layers[0] = Layer('Layer 1', _blank(self.width, self.height))
            self.active = 0
            return
        self.layers.pop(self.active)
        self.active = min(self.active, len(self.layers) - 1)

    def move_active(self, delta):
        j = self.active + delta
        if 0 <= j < len(self.layers):
            self.layers[self.active], self.layers[j] = self.layers[j], self.layers[self.active]
            self.active = j

    def merge_down(self):
        self.mask_edit = False
        if self.active <= 0:
            return
        lower = self.layers[self.active - 1]
        upper = self.layers[self.active]
        merged = self._composite_two(self._layer_to_image(lower), self._layer_to_image(upper), upper.blend_mode)
        lower.image = merged
        lower.kind = 'raster'
        lower.params = {}
        lower.opacity = 255
        lower.mask = None
        lower.blend_mode = 'Normal'
        self.layers.pop(self.active)
        self.active -= 1

    def rasterize_active(self):
        layer = self.layer
        layer.image = layer.image.copy()
        layer.kind = 'raster'
        layer.params = {}

    def set_layer_opacity(self, value):
        self.layer.opacity = max(0, min(255, int(value)))

    def set_layer_blend(self, mode):
        self.layer.blend_mode = mode if mode in BLEND_MODES else 'Normal'

    def set_layer_visible(self, visible):
        self.layer.visible = bool(visible)

    def set_layer_locked(self, locked):
        self.layer.locked = bool(locked)

    def rename_active(self, name):
        self.layer.name = name

    def clear_active(self):
        self._ensure_editable()
        self.image.paste(0 if self.mask_edit and self.layer.mask is not None else (0, 0, 0, 0), (0, 0, self.width, self.height))

    def dab(self, x, y, color, size=1, wrap=True):
        self._ensure_editable()
        if self.image.mode == "L" and not isinstance(color,int): color = round(sum(color[:3])/3) if color[3] else 0
        for p in self.footprint(x, y, size, wrap):
            self.image.putpixel(p, color)

    def set_rotation_safe(self, enabled):
        if enabled and self.width != self.height:
            raise ValueError('Quarter-turn matching requires a square texture')
        self.rotation_safe = bool(enabled)

    def linked_pixels(self, x, y):
        return linked_edge_pixels(x,y,self.width) if self.rotation_safe else {(x,y)}

    def line(self, x0, y0, x1, y1, color, size=1, wrap=True):
        self._ensure_editable()
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.dab(x0, y0, color, size, wrap)
            if (x0, y0) == (x1, y1):
                break
            e = 2 * err
            if e >= dy:
                err += dy
                x0 += sx
            if e <= dx:
                err += dx
                y0 += sy

    def footprint(self, x, y, size=1, wrap=True):
        points = {
            (a % self.width, b % self.height) if wrap else (a, b)
            for a in range(x - size // 2, x + size - size // 2)
            for b in range(y - size // 2, y + size - size // 2)
            if wrap or (0 <= a < self.width and 0 <= b < self.height)
        }
        if self.rotation_safe:
            return {p for a,b in points for p in self.linked_pixels(a,b)}
        return points

    def fill(self, x, y, color, wrap=True):
        self._ensure_editable()
        if self.image.mode == "L" and not isinstance(color,int): color = round(sum(color[:3])/3) if color[3] else 0
        target = self.image.getpixel((x, y))
        if target == color:
            return
        queue = [(x, y)]
        edges = set()
        self.image.putpixel((x, y), color)
        while queue:
            a, b = queue.pop()
            if self.rotation_safe and min(a,b,self.width-1-a,self.height-1-b)==0:
                edges.update(self.linked_pixels(a,b))
            for u, v in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
                if wrap:
                    u, v = u % self.width, v % self.height
                if 0 <= u < self.width and 0 <= v < self.height and self.image.getpixel((u, v)) == target:
                    self.image.putpixel((u, v), color)
                    queue.append((u, v))
        for p in edges:
            self.image.putpixel(p,color)

    def shape(self, kind, a, b, color, size=1, wrap=True):
        self._ensure_editable()
        if kind == 'Line':
            self.line(*a, *b, color, size, wrap)
            return
        from PIL import ImageDraw
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        mask = Image.new('1', (x1 - x0 + 1, y1 - y0 + 1))
        draw = ImageDraw.Draw(mask)
        box = (0, 0, mask.width - 1, mask.height - 1)
        if kind == 'Rectangle':
            draw.rectangle(box, outline=1)
        else:
            draw.ellipse(box, outline=1)
        for y in range(mask.height):
            for x in range(mask.width):
                if mask.getpixel((x, y)):
                    self.dab(x + x0, y + y0, color, size, wrap)

    def _layer_to_image(self, layer: Layer) -> Image.Image:
        im = layer.image.copy()
        if layer.opacity < 255:
            r, g, b, a = im.split()
            a = a.point(lambda p: (p * layer.opacity) // 255)
            im = Image.merge('RGBA', (r, g, b, a))
        if layer.mask is not None:
            r, g, b, a = im.split()
            a = ImageChops.multiply(a, layer.mask.convert('L'))
            im = Image.merge('RGBA', (r, g, b, a))
        return im

    def _composite_two(self, base: Image.Image, top: Image.Image, mode='Normal') -> Image.Image:
        if mode == 'Normal':
            return Image.alpha_composite(base, top)
        ba = np.asarray(base, dtype=np.float32) / 255.0
        ta = np.asarray(top, dtype=np.float32) / 255.0
        b_rgb, b_a = ba[..., :3], ba[..., 3:4]
        t_rgb, t_a = ta[..., :3], ta[..., 3:4]
        if mode == 'Multiply':
            blend_rgb = b_rgb * t_rgb
        elif mode == 'Screen':
            blend_rgb = 1 - (1 - b_rgb) * (1 - t_rgb)
        elif mode == 'Overlay':
            blend_rgb = np.where(b_rgb <= 0.5, 2 * b_rgb * t_rgb, 1 - 2 * (1 - b_rgb) * (1 - t_rgb))
        elif mode == 'Add':
            blend_rgb = np.clip(b_rgb + t_rgb, 0, 1)
        elif mode == 'Subtract':
            blend_rgb = np.clip(b_rgb - t_rgb, 0, 1)
        else:
            blend_rgb = t_rgb
        out_a = t_a + b_a * (1 - t_a)
        premul = (1-t_a)*b_a*b_rgb + t_a*(1-b_a)*t_rgb + t_a*b_a*blend_rgb
        comp_rgb = np.divide(premul,out_a,out=np.zeros_like(premul),where=out_a>0)
        out = np.concatenate([comp_rgb, out_a], axis=2)
        return Image.fromarray(np.clip(np.rint(out * 255), 0, 255).astype(np.uint8), 'RGBA')

    def composite(self):
        out = _blank(self.width, self.height)
        for layer in self.layers:
            if layer.visible:
                out = self._composite_two(out, self._layer_to_image(layer), layer.blend_mode)
        return compatible_edges(out) if self.rotation_safe else out

    def export(self, path):
        self.composite().save(path, 'PNG')
