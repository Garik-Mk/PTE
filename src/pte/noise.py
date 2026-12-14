"""Periodic noise sampled on a torus; no duplicated border pixels."""
import numpy as np
from PIL import Image

ALGORITHMS = ('White', 'Value', 'Perlin', 'FBM', 'Worley', 'Voronoi', 'Ridge', 'Cracks', 'Grains', 'Minerals')

def field(width, height, algorithm='FBM', seed=42, scale=4, octaves=4, persistence=.5):
    rng=np.random.default_rng(seed)
    x,y=np.meshgrid(np.arange(width)/width, np.arange(height)/height)
    def sample(n, kind):
        u,v=x*n,y*n; i,j=np.floor(u).astype(int),np.floor(v).astype(int); a,b=u-i,v-j
        if kind in ('Worley','Voronoi','Cracks'):
            points=rng.random((n,n,2)); colors=rng.random((n,n)); best=np.full(x.shape,np.inf); out=np.zeros(x.shape); second=np.full(x.shape,np.inf)
            for dy in range(-2,3):
                for dx in range(-2,3):
                    ix,iy=(i+dx)%n,(j+dy)%n; p=points[iy,ix]; dist=(dx+p[...,0]-a)**2+(dy+p[...,1]-b)**2; better=dist<best; out=np.where(better,colors[iy,ix],out); second=np.where(better,best,np.minimum(second,dist)); best=np.minimum(best,dist)
            if kind=='Cracks': return np.clip(1-(np.sqrt(second)-np.sqrt(best))*5,0,1)
            return np.clip(np.sqrt(best),0,1) if kind=='Worley' else out
        grid=rng.random((n,n)); angles=grid*2*np.pi
        s=a*a*a*(a*(a*6-15)+10); t=b*b*b*(b*(b*6-15)+10)
        def corner(dx,dy):
            g=grid[(j+dy)%n,(i+dx)%n]
            if kind=='Value': return g
            angle=angles[(j+dy)%n,(i+dx)%n]; return np.cos(angle)*(a-dx)+np.sin(angle)*(b-dy)
        result=(corner(0,0)*(1-s)+corner(1,0)*s)*(1-t)+(corner(0,1)*(1-s)+corner(1,1)*s)*t
        return result if kind=='Value' else np.clip(.5+result*.7,0,1)
    if algorithm=='Grains': return np.clip((rng.random((height,width))-.65)*3,0,1)
    if algorithm=='Minerals': return np.clip((1-sample(scale,'Worley')-.65)*4,0,1)
    if algorithm=='White': return rng.random((height,width))
    if algorithm in ('FBM','Ridge'):
        out=np.zeros(x.shape); total=0
        for k in range(octaves):
            weight=persistence**k; val=sample(scale*2**k,'Perlin'); out+=weight*(1-np.abs(2*val-1) if algorithm=='Ridge' else val); total+=weight
        return out/total
    return sample(scale,algorithm)

def render(width,height,algorithm='FBM',seed=42,scale=4,octaves=4,persistence=.5,contrast=1.,low=(30,20,15,255),high=(220,160,100,255),levels=0):
    f=np.clip((field(width,height,algorithm,seed,scale,octaves,persistence)-.5)*contrast+.5,0,1)
    if levels>=2: f=np.round(f*(levels-1))/(levels-1)
    a,b=np.asarray(low,dtype=float),np.asarray(high,dtype=float)
    return Image.fromarray(np.rint(a+(b-a)*f[...,None]).astype(np.uint8),'RGBA')
