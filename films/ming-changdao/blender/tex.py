"""Tileable PBR masks: R=metal mask, G=height, B=wear"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter as gf
rng=np.random.default_rng(7);N=1024
def fbm(n=N,o=6,b=4,seed=0):
    r=np.random.default_rng(seed);out=0;a=1.
    for i in range(o):
        k=b*2**i
        if k>n//2:break
        g=r.standard_normal((k,k));g=np.pad(g,((0,1),(0,1)),'wrap')
        t=np.arange(n)*k/n;i0=t.astype(int);f=t-i0;f=f*f*(3-2*f)
        A=g[i0][:,i0];B=g[i0][:,i0+1];C=g[i0+1][:,i0];D=g[i0+1][:,i0+1]
        fx=f[None];fy=f[:,None]
        out=out+a*((A*(1-fx)+B*fx)*(1-fy)+(C*(1-fx)+D*fx)*fy);a*=.55
    out-=out.min();return out/out.max()
def save(n,*c): Image.fromarray((np.stack([np.clip(x,0,1) for x in c],-1)*255).astype(np.uint8)).save('/home/user/work/gen/'+n)
y,x=np.mgrid[0:N,0:N]/N
if __name__=='__main__':
    # brigandine: 4x4 stud grid on heavy cloth, faint plate outlines
    u=(x*4)%1-.5;v=(y*4+0.5*(np.floor(x*4)%2))%1-.5
    r=np.hypot(u,v)/.13;dome=np.sqrt(np.clip(1-r*r,0,1));mask=(r<1)*1.
    w=.5+.5*np.sin(x*2*np.pi*170)*np.sin(y*2*np.pi*170);f=fbm(seed=1)
    pl=np.exp(-((np.abs((y*2)%1-.5)-.5)/.02)**2)
    sx=(x*4)%1;seam=np.exp(-((np.abs(sx-.5)-.5)/.016)**2);dash=(np.sin(y*2*np.pi*64)>-.2)*np.exp(-((sx-.055)/.010)**2)
    f3=fbm(seed=31,b=12);worn=np.clip((f3-.58)*5,0,1)
    save('studs.png',gf(mask,.8)*(1-.5*np.clip((fbm(seed=32,b=10)-.55)*6,0,1)),.38+.08*w+.16*f-.16*pl-.22*seam+.10*gf(dash,1)+.42*dome-.08*worn,worn)
    # laminated arm guard / lamellar : overlapping rows
    s=(y*8)%1; row=np.floor(y*8); lace=np.exp(-(((x*10+.5*(row%2))%1-.5)/.06)**2)*np.exp(-((s-.5)/.18)**2)
    h=.25+.5*s; h[s<.05]=.1
    save('lames.png',1-gf(lace,1)*1.,gf(h,1)+.12*gf(lace,1)+.05*fbm(seed=2),fbm(seed=3))
    # scales
    s=(y*10)%1;row=np.floor(y*10);u=(x*8+.5*(row%2))%1-.5
    edge=np.clip((s-.15-1.5*u*u)*8,0,1)
    save('cord.png',0*x,np.maximum(np.abs(np.sin((x+y)*np.pi*4)),np.abs(np.sin((x-y)*np.pi*4)))**.6*.8+.1*w,fbm(seed=4))
    # plain weave with folds
    save('weave.png',0*x,.4+.25*w+.35*fbm(seed=5,b=3),fbm(seed=6))
    # rattan shield, concentric
    th=np.arctan2(y-.5,x-.5);R=np.hypot(x-.5,y-.5)
    q=R*44+th/(2*np.pi);i_=np.floor(q);fr=q-i_-.5;n_=np.maximum(6,np.round(2*np.pi*(i_+.5)*.42));wrap=np.abs(np.sin(n_*th/2+i_*np.pi/2))
    coil=np.sqrt(np.clip(1-(fr/.5)**2,0,1));rib=np.exp(-((np.abs((th/(2*np.pi)*12)%1-.5)-.5)/.035)**2)
    save('rattan.png',0*x,(.15+.62*coil*(.72+.28*wrap**.4)+.16*rib)*(.8+.3*fbm(seed=8)),fbm(seed=8))
    # wood planks & plaster
    g=fbm(seed=9);st=fbm(seed=10,b=2);wood=np.sin((x*22+st*3+g*.6)*2*np.pi)*.5+.5
    grain=np.array(Image.fromarray((fbm(seed=11,b=16)*255).astype(np.uint8)).resize((N,N*12)).crop((0,0,N,N)))/255.
    save('wood.png',wood*.4+.6*grain,.4*wood+.6*grain,fbm(seed=12))
