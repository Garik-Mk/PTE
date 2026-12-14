"""Optional quarter-turn compatible boundary, with unchanged tile interiors."""
from functools import lru_cache
from PIL import Image
import random


def linked_edge_pixels(x, y, size):
    """All equivalent edge locations, including reversed edge traversal."""
    n = size - 1
    if min(x, y, n-x, n-y) != 0:
        return {(x, y)}
    return {(x,y), (n-x,y), (x,n-y), (n-x,n-y),
            (y,x), (n-y,x), (y,n-x), (n-y,n-x)}


@lru_cache(maxsize=16)
def edge_groups(size):
    return tuple(tuple(sorted(linked_edge_pixels(x,0,size)))
                 for x in range((size+1)//2))


def compatible_edges(image):
    """Equalize the four edge profiles and their reversals; preserve interior.

    Average in premultiplied RGBA so hidden RGB does not bleed into visible pixels.
    This is an output constraint, not a destructive modification of layers.
    """
    if image.width != image.height:
        raise ValueError('Quarter-turn matching requires a square texture')
    out = image.copy()
    for group in edge_groups(image.width):
        colors = [image.getpixel(p) for p in group]
        total_alpha = sum(c[3] for c in colors)
        if all(c == colors[0] for c in colors):
            continue
        alpha = round(total_alpha/len(colors))
        rgb = [round(sum(c[k]*c[3] for c in colors)/total_alpha) if total_alpha else 0 for k in range(3)]
        for p in group:
            out.putpixel(p, (*rgb,alpha))
    return out


def rotated_tiles(image):
    if image.width != image.height:
        return (image,)
    return (image, image.transpose(Image.Transpose.ROTATE_90),
            image.transpose(Image.Transpose.ROTATE_180), image.transpose(Image.Transpose.ROTATE_270))


def tile_turns(count, seed=42):
    rng = random.Random(seed)
    return [rng.randrange(4) for _ in range(count*count)]
