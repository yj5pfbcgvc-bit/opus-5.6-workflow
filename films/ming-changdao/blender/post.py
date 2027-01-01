import sys;sys.path.insert(0,'/home/user/work/src')
import bpy
import numpy as np,json,cv2,OpenEXR,os
from tex import fbm
from choreo import IMPACT,END
I=json.load(open('/home/user/work/gen/info.json'));CAM=np.array(I['cam']);LENS=I['lens']
NO=[fbm(512,7,3,s).astype(np.float32) for s in(40,41)];GR=np.random.default_rng(5).normal(0,1,(4,1100,2000)).astype(np.float32)
for i in range(4):GR[i]=cv2.GaussianBlur(GR[i],(0,0),.7)*1.5
FIRES=[((-3.9,14.2,1.4),1.),((4.2,18.5,1.8),1.4),((-3,33,3),2.4)]
def load(p):
    f=OpenEXR.File(p);c={}
    for q in f.parts:
        for k,v in q.channels.items():c[k]=v.pixels
    C=next(v for k,v in c.items() if k.endswith('Combined'));Z=next(v for k,v in c.items() if 'Mist' in k)
    return np.nan_to_num(C[...,:3].astype(np.float32)),np.clip(Z.astype(np.float32),0,1)
def proj(P,f,w,h):
    M=np.linalg.inv(CAM[f-1]);q=P@M[:3,:3].T+M[:3,3];z=np.maximum(q[...,1],1e-3);s=LENS*w
    return np.stack([w/2+q[...,0]/z*s,h/2-q[...,2]/z*s],-1),q[...,1]
def lines(sz,A,B,W,al,th=1):
    """additive anti-aliased segments"""
    L=np.zeros(sz,np.uint8);o=np.zeros(sz,np.float32);k=np.round(al*12).astype(int)
    for lv in np.unique(k):
        if lv<=0:continue
        L[:]=0
        for a,b in zip(A[k==lv],B[k==lv]):cv2.line(L,tuple(int(t) for t in a*16),tuple(int(t) for t in b*16),255,th,cv2.LINE_AA,4)
        o+=L*(lv/12/255.)
    return o
R0=np.random.default_rng(11);ND=5200;DR=np.stack([R0.uniform(-9,9,ND),R0.uniform(0,16,ND),R0.uniform(0,7,ND)],-1);DV=np.stack([R0.normal(-1.3,.25,ND),R0.normal(-.5,.2,ND),R0.normal(-9.2,.6,ND)],-1)
def guided(Z,C,r,eps):
    g=np.log1p(np.maximum(C,0)*4).mean(-1);bx=lambda a:cv2.blur(a,(r,r));m,z=bx(g),bx(Z);a=(bx(g*Z)-m*z)/(bx(g*g)-m*m+eps);b=z-a*m;return np.clip(bx(a)*g+bx(b),0,1)
def comp(C,Z,f,seed=0):
    Zr=cv2.medianBlur(Z,5);rough=cv2.GaussianBlur(np.abs(Zr-Z),(0,0),3*Z.shape[1]/960);q=np.clip(rough/.012,0,1);Z=Zr*(1-q)+guided(Zr,C,int(9*Z.shape[1]/960)|1,2e-4)*q
    h,w=Z.shape;d=Z*60;s=LENS*w;t=f/24
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32);M=CAM[f-1]
    dx=(xx-w/2)/s;dz=-(yy-h/2)/s;ln=np.sqrt(1+dx*dx+dz*dz);D=np.stack([dx,np.ones_like(dx),dz],-1)/ln[...,None]@M[:3,:3].T.astype(np.float32);el=D[...,2];az=np.arctan2(D[...,0],D[...,1])
    # fog with drifting wisps, warm where houses burn
    u=((az*150+t*9)%512).astype(np.float32);v=((-el*210+t*2)%512).astype(np.float32);n=cv2.remap(NO[0],u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP);n2=cv2.remap(NO[1],(u*1.9+t*14)%511,(v*1.7)%511,cv2.INTER_LINEAR)
    k=1-np.exp(-(d/24.)**1.25*(.55+.95*n));k=np.clip(k,0,1)
    fog=np.array([.135,.158,.185],np.float32)*(.72+.5*np.clip(el+.12,0,.6)+.35*n2)[...,None]
    fl=1+.16*np.sin(f*.61)+.1*np.sin(f*1.37)
    for p,a in FIRES:
        q,z=proj(np.array(p,float),f,w,h)
        if z>0:
            r=np.hypot(xx-q[0],(yy-q[1])*1.15)/s;fog+=np.array([1.,.40,.13],np.float32)*(a*fl*.55*(.20*np.exp(-(r/.16)**2)+.13*np.exp(-r/.22)))[...,None]*(.5+n[...,None])
    X=C*(1-k[...,None])+fog*k[...,None]
    # rain
    P=DR+DV*t;c=M[:3,3];P[:,0]=(P[:,0]-c[0]+9)%18-9+c[0];P[:,1]=(P[:,1]-c[1]+1)%16-1+c[1];P[:,2]=P[:,2]%7
    a,za=proj(P,f,w,h);b,zb=proj(P-DV*.020,f,w,h);ok=(za>.35)&(zb>.35)&(a[:,0]>0)&(a[:,0]<w-1)&(a[:,1]>0)&(a[:,1]<h-1);a,b,z=a[ok],b[ok],za[ok]
    vis=z<d[a[:,1].astype(int),a[:,0].astype(int)];a,b,z=a[vis],b[vis],z[vis]
    rn=lines((h,w),a,b,None,np.clip(.75/(z**.55),.1,.8));rn=cv2.GaussianBlur(rn,(0,0),.5*w/1280+.2)
    X+=rn[...,None]*np.array([.115,.128,.145],np.float32)*(1+1.6*X/(X+.3))
    # splashes on the ground
    r=np.random.default_rng(f//2);G=np.stack([r.uniform(-4,4,700)+c[0],r.uniform(.8,11,700)+c[1],np.full(700,.0)],-1);a,z=proj(G,f,w,h);ok=(z>.6)&(a[:,0]>2)&(a[:,0]<w-3)&(a[:,1]>2)&(a[:,1]<h-3);a,z=a[ok],z[ok]
    ok=np.abs(d[a[:,1].astype(int),a[:,0].astype(int)]-z)<.35*z**.5;a,z=a[ok],z[ok];hh=.035*s/z*(1.2 if f%2 else .7);sp=lines((h,w),a,a-np.stack([hh*.3,hh],-1),None,np.full(len(z),.5));X+=sp[...,None]*np.array([.12,.13,.14],np.float32)
    def spray(t0,p,n,vel,spread,life,g,col,sd,th=1,drag=1.,tail=.010):
        nonlocal X
        dt=(f-t0)/24
        if not 0<=dt<life:return
        r=np.random.default_rng(sd);V=r.normal(0,1,(n,3));V/=np.linalg.norm(V,axis=1,keepdims=True);V=V*spread*r.uniform(.25,1.3,(n,1))+vel;lf=r.uniform(.3,1,n)*life
        pos=lambda q:np.array(p)+V*(1-np.exp(-drag*q))/drag+np.array([0,0,-.5*g*q*q])
        a,z=proj(pos(dt+.004),f,w,h);b,z2=proj(pos(max(dt-tail,0)),f,w,h);ok=(z>.15)&(z2>.15)&(dt<lf)&(a[:,0]>0)&(a[:,0]<w-1)&(a[:,1]>0)&(a[:,1]<h-1);a,b,z,l=a[ok],b[ok],z[ok],(1-dt/lf)[ok]
        if len(a)==0:return
        vis=z<d[a[:,1].astype(int),a[:,0].astype(int)]+.25;m=lines((h,w),a[vis],b[vis],None,np.clip(l[vis]*1.2,.1,1),th)
        return m
    for i,(t0,p) in enumerate(I['sparks']):
        t0=int(np.ceil(t0));m=spray(t0,p,170,np.array([.3,-.3,.9]),3.1,.38,9.8,None,60+i,1,3.,.007)
        if m is not None:X+=m[...,None]*np.array([4.5,1.9,.55],np.float32)
        if 0<=f-t0<3:
            q,z=proj(np.array(p),f,w,h);r=np.hypot(xx-q[0],yy-q[1])/s;X+=(np.exp(-(r/.035)**2)*2.2+.16*np.exp(-r/.14))[...,None]*np.array([1.,.72,.42],np.float32)*[1,.45,.12][f-t0]
    for i,(t0,p) in enumerate(I['blood']):
        for tt,nn in((t0,110),(t0+(22 if i==2 else 2),60)):
            m=spray(tt-1,p,nn//2,np.array([-1.5,-.2,1.]),1.3,.6,9.8,None,80+i+tt,2 if w>900 else 1,1.2,.010) if f>tt else None
            if m is not None:m=np.clip(cv2.GaussianBlur(m,(0,0),.7),0,.92);X=X*(1-m[...,None])+m[...,None]*np.array([.030,.0025,.002],np.float32)
    # embers
    r=np.random.default_rng(77);n_=170;E=np.stack([r.uniform(-7,7,n_),r.uniform(3,24,n_),r.uniform(0,6,n_)],-1);E[:,2]=(E[:,2]+t*r.uniform(.3,.9,n_))%6;E[:,0]+=.4*np.sin(t*1.3+E[:,1]*3)-t*.25;E[:,0]=(E[:,0]+7)%14-7
    a,z=proj(E,f,w,h);ok=(z>.8)&(a[:,0]>1)&(a[:,0]<w-2)&(a[:,1]>1)&(a[:,1]<h-2);a,z=a[ok],z[ok];vis=z<d[a[:,1].astype(int),a[:,0].astype(int)];a,z=a[vis],z[vis];m=lines((h,w),a,a+[1.4,-1.1],None,np.clip(2.2/z,.1,.9));X+=m[...,None]*np.array([2.6,.85,.2],np.float32)
    # lens: bloom, distortion, chroma, vignette
    X=np.maximum(X,0);sc=w/1280;br=np.maximum(X-.75,0);X+=.16*cv2.GaussianBlur(br,(0,0),6*sc)+.12*cv2.GaussianBlur(br,(0,0),26*sc)+.045*cv2.GaussianBlur(X,(0,0),40*sc)
    cx,cy=(xx-w/2)/(w/2),(yy-h/2)/(w/2);r2=cx*cx+cy*cy;out=[]
    for ch_,e in enumerate((-.0011,0,.0012)):
        k_=(1+.055*r2)*(1+e*r2)/(1.055);out.append(cv2.remap(X[...,ch_],cx*k_*w/2+w/2,cy*k_*w/2+h/2,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE))
    X=np.stack(out,-1)*(1-.46*np.clip(r2,0,1.2)**1.1)[...,None]
    # grade: cool shadows, held-back colour, filmic curve
    X*=1.5;L=X@np.array([.2126,.7152,.0722],np.float32);X=L[...,None]+(X-L[...,None])*.90;X*=np.array([.97,1.,1.045])
    X=np.maximum(X,0);X=(X*(2.51*X+.03))/(X*(2.43*X+.59)+.14);X=np.clip(X,0,1)**(1/2.2);X=X*.965+np.array([.012,.015,.021])
    g=GR[f%4][(f*37)%200:(f*37)%200+h,(f*91)%600:(f*91)%600+w];X+=g[...,None]*(.020*(1-.6*X))
    a=np.clip((f-1)/14,0,1)*(1 if f<END-5 else 0);return (np.clip(X*a,0,1)*255+.5).astype(np.uint8)
if __name__=='__main__':
    src,dst=sys.argv[1:3];os.makedirs(dst,exist_ok=True)
    fs=sorted(int(x[:4]) for x in os.listdir(src) if x.endswith('.exr') and len(x)==8)
    if len(sys.argv)>3:fs=[f for f in fs if f in set(map(int,sys.argv[3].split(',')))]
    for f in fs:
        if os.path.exists(f'{dst}/{f:04d}.png'):continue
        C,Z=load(f'{src}/{f:04d}.exr')
        if len(sys.argv)>4:
            sz=(1280,720);C=np.maximum(cv2.resize(C,sz,interpolation=cv2.INTER_CUBIC),0);C=np.maximum(C+.35*(C-cv2.GaussianBlur(C,(0,0),1.3)),0);Z=cv2.resize(Z,sz,interpolation=cv2.INTER_LINEAR)
        cv2.imwrite(f'{dst}/{f:04d}.png',comp(C,Z,f)[...,::-1])
