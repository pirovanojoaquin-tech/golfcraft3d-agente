"""Guante de golf (malla propia, sin marcas) en las mismas coordenadas en mm que el soporte: python guante.py guante.stl"""
import numpy as np, trimesh
from skimage import measure
h=1.6
X,Y,Z=np.meshgrid(np.arange(-70,72,h),np.arange(-78,112,h),np.arange(-16,17,h),indexing="ij")
def caps(a,b,ra,rb,ez):
    a=np.array(a,float);b=np.array(b,float);d=b-a;t=np.clip(((X-a[0])*d[0]+(Y-a[1])*d[1])/(d@d),0,1)
    q=np.hypot(X-a[0]-t*d[0],Y-a[1]-t*d[1]);r=ra+(rb-ra)*t
    return np.sqrt(q**2+(Z*ez)**2)-r
def u(a,b,k=5):
    f=np.clip(.5+.5*(b-a)/k,0,1);return b*(1-f)+a*f-k*f*(1-f)
def losa(pts,r,t):  # palma: polígono convexo redondeado, espesor t
    p=np.array(pts,float);d=np.full(X.shape,-1e9)
    for i in range(len(p)):
        a,b=p[i],p[(i+1)%len(p)];n=np.array([b[1]-a[1],a[0]-b[0]]);n/=np.linalg.norm(n)
        d=np.maximum(d,(X-a[0])*n[0]+(Y-a[1])*n[1])
    d-=r;q=np.maximum(d+6,0);w=np.maximum(np.abs(Z)-t+6,0)
    return np.hypot(q,w)+np.minimum(np.maximum(d+6,np.abs(Z)-t+6),0)-6
s=losa([(-38,-40),(18,-40),(12,10),(-42,10)],10,9)
s=u(s,losa([(-34,-70),(12,-70),(14,-36),(-36,-36)],10,9.4),6)
for a,b,r in [((-43.5,0),(-43.3,62),10),((-26,0),(-25,83),10.2),((-6.5,0),(-6.3,91),10.2),((11,0),(11,81),10.2)]:
    s=u(s,caps(a,b,r,r-.6,1.12),3)
s=u(s,caps((24,-34),(43,27),12,10.2,1.15),7)
v,f,_,_=measure.marching_cubes(s,0,spacing=(h,h,h));v+=[-70,-78,-16]
m=trimesh.Trimesh(v,f[:,::-1]);trimesh.smoothing.filter_taubin(m,iterations=12)
if m.volume<0:m.invert()
print(m.bounds,len(m.faces),m.is_watertight)
m=m.simplify_quadric_decimation(face_count=11000) if len(m.faces)>11000 else m
print(len(m.faces));import sys;m.export(sys.argv[1])
