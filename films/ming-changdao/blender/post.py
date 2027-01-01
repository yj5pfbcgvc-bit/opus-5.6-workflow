import sys;sys.path.insert(0,'/home/user/work/src')
import bpy
import numpy as np,json,cv2,OpenEXR,os
from tex import fbm
from choreo import IMPACT,END
import choreo as ch
from rig import ap
I=json.load(open('/home/user/work/gen/info.json'));CAM=np.array(I['cam']);LENS=I['lens']
NO=[fbm(512,7,3,s).astype(np.float32) for s in(40,41)];GR=np.random.default_rng(5).normal(0,1,(4,1100,2000)).astype(np.float32)
for i in range(4):GR[i]=cv2.GaussianBlur(GR[i],(0,0),.7)*1.5
FOCUS=ch.Track((1,4.),(50,2.4),(110,2.),(128,1.6),(165,1.5),(200,2.),(230,3.),(262,1.4),(300,2.),(345,4.))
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
    k=1-np.exp(-(d/24.)**1.25*(.55+.95*n));k=np.clip(k,0,1);q_=np.clip((d-31)/12,0,1);q_=q_*q_*(3-2*q_);k=1-(1-k)*(1-.62*q_)   # the gate opening melts into the mist
    fog=np.array([.135,.158,.185],np.float32)*(.72+.5*np.clip(el+.12,0,.6)+.35*n2)[...,None]
    fl=1+.16*np.sin(f*.61)+.1*np.sin(f*1.37)
    for p,a in FIRES:
        q,z=proj(np.array(p,float),f,w,h)
        if z>0:
            r=np.hypot(xx-q[0],(yy-q[1])*1.15)/s;fog+=np.array([1.,.40,.13],np.float32)*(a*fl*.55*(.20*np.exp(-(r/.16)**2)+.13*np.exp(-r/.22)))[...,None]*(.5+n[...,None])
    X=C*(1-k[...,None])+fog*k[...,None]
    fd=float(FOCUS(f)[0]);FL=np.zeros((h,w,3),np.float32);FA=np.zeros((h,w),np.float32)
    smp=lambda a,b,n_:cv2.remap(NO[n_],(a%511).astype(np.float32),(b%511).astype(np.float32),cv2.INTER_LINEAR)
    for j,(px,py,wd,ht) in enumerate(((-3.45,13.7,1.1,1.7),(-3.0,14.3,.8,1.1),(3.9,18.3,1.5,2.1),(3.1,18.7,.9,1.3),(-3.2,32,3.2,4.2))):
        q,z=proj(np.array([px,py,(.10,.10,.28,.26,.45)[j]]),f,w,h);z=float(z)
        if z<1:continue
        sc_=s/z;x0,x1=int(max(q[0]-wd*sc_*1.5,0)),int(min(q[0]+wd*sc_*1.5,w));y0,y1=int(max(q[1]-ht*sc_*1.5,0)),int(min(q[1]+.25*sc_,h))
        if x1-x0<4 or y1-y0<4:continue
        U=(xx[y0:y1,x0:x1]-q[0])/(wd*sc_);V=(q[1]-yy[y0:y1,x0:x1])/(ht*sc_);tt=t*1.15+j*3.7
        Uw=U+(smp(U*55+j*90,V*60+tt*170,0)-.5)*(.25+.8*np.clip(V,0,1))+(smp(U*190+j*17,V*170+tt*330,1)-.5)*.22+(smp(U*420+j*29,V*330+tt*470,0)-.5)*.13*np.clip(V*2,0,1)
        top=.25+1.05*smp(Uw*120+j*61+tt*16,0*V+j*40+tt*60,1)**1.5+.55*(smp(Uw*330+j*13,0*V+tt*130,0)-.25)      # tongues of uneven height
        edge=np.clip(1-np.abs(Uw)**2.2*1.1,0,1);tear=smp(Uw*210+j*50,V*120+tt*360,0)
        I_=np.clip((top*edge-np.clip(V,0,2))*4.2,0,1)*np.clip(.22+2.1*(tear-.28)+.5*np.clip(.35-V,0,1),0,1)*np.clip((V+.06-.20*smp(U*260+j*33,0*V+tt*45,0)-.10*(1-Uw*Uw).clip(0,1)*smp(U*90+j*71,0*V+tt*20,1))*4.5+.35,0,1);I_=I_*I_*(3-2*I_)
        vis=cv2.GaussianBlur((d[y0:y1,x0:x1]>z-.3).astype(np.float32),(0,0),1.5*w/1280);I_=I_*vis
        col=np.stack([np.clip(I_*2.2,0,1)*1.9,np.clip(I_*1.5-.12,0,1)**1.25*.98,np.clip(I_*1.3-.5,0,1)**1.5*.42],-1)*np.exp(-z/40)
        FL[y0:y1,x0:x1]+=col;FA[y0:y1,x0:x1]=np.maximum(FA[y0:y1,x0:x1],np.clip(I_*1.3,0,.75)*np.exp(-z/60))
    coc=80*abs(1/(fd*1000)-1/15000)/36*w*.5;L4=np.dstack([FL,FA]);L4=cv2.GaussianBlur(L4,(0,0),.35+coc*.8)
    fa,fb=max(f-1,1),min(f+1,END);mv=(proj(np.array([0,16.,1.]),fb,w,h)[0]-proj(np.array([0,16.,1.]),fa,w,h)[0])/(fb-fa)*.5   # same shutter as the render
    if np.hypot(*mv)>1.2:L4=np.mean([cv2.warpAffine(L4,np.float32([[1,0,mv[0]*k_],[0,1,mv[1]*k_]]),(w,h)) for k_ in np.linspace(-.5,.5,9)],0)
    X=X*(1-L4[...,3:])+L4[...,:3]
    # rain
    P=DR+DV*t;c=M[:3,3];P[:,0]=(P[:,0]-c[0]+9)%18-9+c[0];P[:,1]=(P[:,1]-c[1]+1)%16-1+c[1];P[:,2]=P[:,2]%7
    a,za=proj(P,f,w,h);b,zb=proj(P-DV*.020,f,w,h);ok=(za>.35)&(zb>.35)&(a[:,0]>0)&(a[:,0]<w-1)&(a[:,1]>0)&(a[:,1]<h-1);a,b,z=a[ok],b[ok],za[ok]
    vis=z<d[a[:,1].astype(int),a[:,0].astype(int)];a,b,z=a[vis],b[vis],z[vis]
    rn=lines((h,w),a,b,None,np.clip(.75/(z**.55),.1,.8));rn=cv2.GaussianBlur(rn,(0,0),.5*w/1280+.2)
    X+=rn[...,None]*np.array([.115,.128,.145],np.float32)*(1+1.6*X/(X+.3))
    # splashes on the ground
    r=np.random.default_rng(f//2);G=np.stack([r.uniform(-4,4,700)+c[0],r.uniform(.8,11,700)+c[1],np.full(700,.0)],-1);a,z=proj(G,f,w,h);ok=(z>.6)&(a[:,0]>2)&(a[:,0]<w-3)&(a[:,1]>2)&(a[:,1]<h-3);a,z=a[ok],z[ok]
    ok=np.abs(d[a[:,1].astype(int),a[:,0].astype(int)]-z)<.35*z**.5;a,z=a[ok],z[ok];hh=.035*s/z*(1.2 if f%2 else .7);sp=lines((h,w),a,a-np.stack([hh*.3,hh],-1),None,np.full(len(z),.5));X+=sp[...,None]*np.array([.12,.13,.14],np.float32)
    def cloud(pos_fn,lf,dt,tail,w_px,tol=.25):
        a,z=proj(pos_fn(dt),f,w,h);b,z2=proj(pos_fn(max(dt-tail,0)),f,w,h);ok=(z>.15)&(z2>.15)&(dt<lf)&(a[:,0]>0)&(a[:,0]<w-1)&(a[:,1]>0)&(a[:,1]<h-1)
        a,b,z,l,wp=a[ok],b[ok],z[ok],(1-dt/lf)[ok],w_px[ok]
        if len(a)==0:return None
        vis=z<d[a[:,1].astype(int),a[:,0].astype(int)]+tol;return a[vis],b[vis],z[vis],l[vis],wp[vis]
    # sparks: a fan along the edge that scrapes, half falling and bouncing off the mud
    for i,(t0,p) in enumerate(I['sparks']):
        t0=int(np.ceil(t0));dt=(f-t0)/24+.006;r=np.random.default_rng(60+i);W=ch.cam(t0,False)@ch.SW(t0);ax=W[:3,2];n=80
        if 0<=f-t0<22:
            sg=np.where(r.random(n)<.72,1,-1)*(1 if i else -1);V=ax*(sg*r.gamma(2.2,1.15,n))[:,None]+r.normal(0,.55,(n,3))+np.array([0,-.5,.7]);lf=r.gamma(2.,.11,n).clip(.06,.85)
            def ps(q,V=V,p=np.array(p)):
                e=(1-np.exp(-2.*q))/2.;P_=p+V*e;zz=P_[:,2]-4.9*q*q;P_[:,2]=np.where(zz<.02,.02+np.abs(zz-.02)*.28,zz);return P_
            c=cloud(ps,lf,dt,.009,np.ones(n))
            if c and len(c[0]):
                m=lines((h,w),c[0],c[1],None,np.clip(c[3]**.6*r.uniform(.25,1.2,len(c[3])),.1,1));hot=np.clip(1-dt/.5,0,1);X+=(m+.6*cv2.GaussianBlur(m,(0,0),2.2*w/1280))[...,None]*np.array([4.2,1.1+1.1*hot,.2+.5*hot],np.float32)
        if 0<=f-t0<3:
            q,z=proj(np.array(p),f,w,h);rr=np.hypot(xx-q[0],yy-q[1])/s;X+=(np.exp(-(rr/.028)**2)*2.+.12*np.exp(-rr/.12))[...,None]*np.array([1.,.72,.42],np.float32)*[1,.4,.1][f-t0]
    # blood: thrown off the blade in an arc, drops of every size, a little mist
    for i,(t0,_) in enumerate(I['blood']):
        for tt,nn in(((t0+1,90),(t0+3,70),(t0+5,45)) if i<2 else ((t0+1,40),(t0+3,26),(t0+5,26),(t0+7,22),(t0+9,18),(t0+12,70),(t0+14,40))):
            dt=(f-tt)/24+.004
            if not 0<=f-tt<20:continue
            r=np.random.default_rng(80+i*10+tt);tip=lambda g:ap(ch.cam(g,False)@ch.SW(g),np.array([0,0,.82]));sw=(tip(tt+1)-tip(tt-1))*12;sp_=np.linalg.norm(sw)+1e-6;sw=sw/sp_*min(sp_,3.2)
            p=np.array(I['wound']['ABC'[i]][tt-1]);src=p;k_=r.beta(1.2,2.6,nn)[:,None]
            gentle=i==2 and tt<t0+12;V=sw*k_*(.12 if gentle else .95)+r.normal(0,.13 if gentle else .50,(nn,3))+np.array([0,-.25,.1] if gentle else [0,0,.55]);lf=r.uniform(.3,.8,nn);wd=r.gamma(.7,1.5,nn).clip(.3,7)
            cut=ch.cam(t0,False)[:3,:3]@ch.SW(t0)[:3,2];off_=(cut*r.normal(0,.075,(nn,1))+r.normal(0,.018,(nn,3)))*(.35 if gentle else 1.);ps=lambda q:src+off_+V*(1-np.exp(-1.1*q))/1.1+np.array([0,0,-4.9*q*q])
            c=cloud(ps,lf,dt,.022,wd*(1.5 if i==1 else 1.),.05)
            if not c or not len(c[0]):continue
            A_,B_,z,l,wp=c;B_=A_+(B_-A_)*((wp*7.31%1)**3.5)[:,None];   # mostly round drops, a few fast streaks
            m=np.zeros((h,w),np.float32);px=(wp*.0017*s/z).clip(.5,5.*w/1280)
            for t_ in(1,2,3,5,7):
                lo={1:0,2:1.5,3:2.5,5:4,7:6}[t_];hi={1:1.5,2:2.5,3:4,5:6,7:99}[t_];q=(px>=lo)&(px<hi)
                if q.any():m=np.maximum(m,lines((h,w),A_[q],B_[q],None,np.clip(l[q]*1.5,.15,.95)*np.clip(wp[q]/1.1,.35,1.),t_))
            m=np.clip(cv2.GaussianBlur(m,(0,0),.6),0,.94)
            if f-tt<5:
                g,z=proj(ps(dt)[:30],f,w,h);ms=np.zeros((h,w),np.float32)
                for q in g[z>.2]:
                    if 0<q[0]<w-1 and 0<q[1]<h-1:ms[int(q[1]),int(q[0])]+=1
                ms=cv2.GaussianBlur(ms,(0,0),11*w/1280)*(11*w/1280)**2*.55*(1-(f-tt)/5);m=np.maximum(m,np.clip(ms,0,.30))
            X=X*(1-m[...,None])+m[...,None]*np.array([.027,.0022,.0017],np.float32)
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
            sz=(1280,720);C=np.maximum(cv2.resize(C,sz,interpolation=cv2.INTER_CUBIC),0);C=np.maximum(C+.15*(C-cv2.GaussianBlur(C,(0,0),1.3)),0);Z=cv2.resize(Z,sz,interpolation=cv2.INTER_LINEAR)
        q_=C.shape[1]/1280;nr=.22+.78*cv2.GaussianBlur(np.clip((1.3-Z*60)/.5,0,1).astype(np.float32),(0,0),3*q_)   # bring back detail the denoiser softens, strongest on the hands, arm guard and hilt
        Y=np.maximum(C@np.array([.2126,.7152,.0722],np.float32),1e-5);lo=Y/(1+Y);l2=np.clip(lo+nr*(.75*(lo-cv2.GaussianBlur(lo,(0,0),1.3*q_))+.40*(lo-cv2.GaussianBlur(lo,(0,0),5*q_))*(nr>.3)),.35*lo,np.minimum(1.5*lo,np.maximum(lo,.6)));C=C*(l2/(1-l2)/Y)[...,None]
        cv2.imwrite(f'{dst}/{f:04d}.png',comp(C,Z,f)[...,::-1])
