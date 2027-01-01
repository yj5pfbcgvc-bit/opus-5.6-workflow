"""Bakes a hand detail map in UV space from anatomy: tendons, veins, knuckle creases, nail dirt.
gen/hand_h.png 16 bit height (1.0 = HM metres), gen/hand_m.png R redness, G ingrained dirt, B vein. Crop given by CROP (u0,v0,size)."""
import sys;sys.path.insert(0,'/home/user/work/src')
import human,numpy as np,cv2,json
from scipy.ndimage import gaussian_filter as gf,map_coordinates as mapc
HM=.004;N=3072
def bake():
    P=human.shape();J=human.joints(P);VT=human.BASE[1];w={}
    FB=[b for b in human.WTS if b[:4] in('hand','inde','midd','ring','pink','thum')]
    W=np.zeros(len(P))
    for b in FB:
        for v,x in human.WTS[b]:W[v]+=x
    T=[(f,t) for f,t,g in zip(human.BASE[2],human.BASE[3],human.BASE[4]) if g=='body' and all(W[v]>.02 for v in f) and max(VT[q][1] for q in t)<.3]
    nr=np.zeros_like(P)
    for f,g in zip(human.BASE[2],human.BASE[4]):
        if g=='body':
            n=np.cross(P[f[2]]-P[f[0]],P[f[-1]]-P[f[1]])
            for v in f:nr[v]+=n
    nr/=np.maximum(np.linalg.norm(nr,axis=1,keepdims=True),1e-12)
    uv=np.array([VT[t] for _,ts in T for t in ts]);lo,hi=uv.min(0),uv.max(0);print('uv',lo.round(3),hi.round(3));S=float((hi-lo).max()*1.02);C=(float(lo[0]),float(lo[1]),S)
    X=np.zeros((N,N,3),np.float32);Nn=np.zeros((N,N,3),np.float32);M=np.zeros((N,N),np.uint8)
    for f,ts in T:
        for a,b,c in((0,1,2),(0,2,3))[:len(f)-2]:
            q=np.array([(VT[ts[i]]-lo)/S*N for i in(a,b,c)]);x0,y0=np.floor(q.min(0)).astype(int)-1;x1,y1=np.ceil(q.max(0)).astype(int)+2;x0=max(x0,0);y0=max(y0,0);x1=min(x1,N);y1=min(y1,N)
            g=np.stack(np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5),-1);e0,e1=q[1]-q[0],q[2]-q[0];d=e0[0]*e1[1]-e0[1]*e1[0]
            if abs(d)<1e-9:continue
            r=g-q[0];s=(r[...,0]*e1[1]-r[...,1]*e1[0])/d;t=(e0[0]*r[...,1]-e0[1]*r[...,0])/d;k=(s>-.03)&(t>-.03)&(s+t<1.03)
            for A,B in((X,P),(Nn,nr)):A[y0:y1,x0:x1][k]=(B[f[a]]*(1-s-t)[...,None]+B[f[b]]*s[...,None]+B[f[c]]*t[...,None])[k]
            M[y0:y1,x0:x1][k]=1
    idx=np.nonzero(M);x=X[idx].astype(float);n=Nn[idx].astype(float);n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9
    px=S*1. # report only
    H=np.zeros(len(x));R=np.zeros(len(x));D=np.zeros(len(x));Ve=np.zeros(len(x));rng=np.random.default_rng(7)
    def n3(p,sc,seed):   # cheap smooth 3d noise from random waves
        r=np.random.default_rng(seed);o=0
        for _ in range(14):k=r.normal(size=3);k*=sc*r.uniform(.5,1.5)/np.linalg.norm(k);o=o+np.sin(p@k+r.uniform(0,6.28))
        return o/2.65
    def seg(a,b):
        d=b-a;t=np.clip((x-a)@d/(d@d),0,1);return np.linalg.norm(x-a-t[:,None]*d,axis=1),t
    for q in 'lr':
        side=(x[:,0]>0)==(P[[v for v,_ in human.WTS['hand_'+q]]][:,0].mean()>0)
        h=J['hand_'+q][0];mc={k:J[k+'_01_'+q][0] for k in('index','middle','ring','pinky')}
        across=mc['pinky']-mc['index'];along=mc['middle']-h;dn=np.cross(across,along);dn/=np.linalg.norm(dn)
        curl=J['middle_03_'+q][1]-J['middle_01_'+q][0]
        if dn@curl>0:dn=-dn      # fingers curl to the palm, the back is the other way
        back=np.clip((n@dn+.15)/.7,0,1)*side;wr=h-along*.25
        for k,c in mc.items():     # extensor tendons, fading over the knuckle
            d,t=seg(wr+(c-mc['middle'])*.25,c);dp=np.linalg.norm((x-(wr+(c-mc['middle'])*.25))-((x-(wr+(c-mc['middle'])*.25))@dn)[:,None]*dn-t[:,None]*((c-(wr+(c-mc['middle'])*.25))-((c-(wr+(c-mc['middle'])*.25))@dn)*dn),axis=1)
            H+=.0006*np.exp(-(dp/.0024)**2)*back*np.sin(np.pi*np.clip(t*.9+.1,0,1))**.6
            kd=np.linalg.norm((x-c)-((x-c)@dn)[:,None]*dn,axis=1);H+=.0012*np.exp(-(kd/.0075)**2)*back;R+=.75*np.exp(-(kd/.010)**2)*back
        ks=[mc[k] for k in('index','middle','ring','pinky')]   # veins: between the knuckles, joining towards the wrist
        def flat(p):return (x-p)-((x-p)@dn)[:,None]*dn
        def vein(pts,wd,am):
            best=np.full(len(x),9.);off=.0016*np.stack([n3(x,420,31+i) for i in range(3)],1)
            for a,b in zip(pts[:-1],pts[1:]):
                f_=flat(a)+off;d_=(b-a)-((b-a)@dn)*dn;t=np.clip(f_@d_/(d_@d_),0,1);best=np.minimum(best,np.linalg.norm(f_-t[:,None]*d_,axis=1))
            return am*np.exp(-(best/wd)**2)*back
        g=[(ks[i]+ks[i+1])/2 for i in range(3)];L=lambda p,t,s=0:p+(wr-p)*t+across*s
        V=np.maximum.reduce([vein([g[0],L(g[0],.35,.03),L(g[0],.62,.10),L(wr,0,.02)],.0012,.9),vein([g[1],L(g[1],.30,-.05),L(g[0],.62,.10)],.0011,.75),vein([g[2],L(g[2],.3,.05),L(g[2],.6,-.06),L(wr,0,.22)],.0012,1.),vein([L(g[1],.30,-.05),L(g[2],.6,-.06)],.0009,.6),vein([ks[3]+across*.12,L(ks[3],.5,.10),L(wr,0,.30)],.0010,.6),vein([ks[0]-across*.18,L(ks[0],.5,-.10),L(wr,0,-.16)],.0010,.7)])
        H+=.00095*V;Ve+=V
        for fi in('index','middle','ring','pinky','thumb'):
            js=[J[f'{fi}_0{i}_{q}'] for i in(1,2,3)];best=np.min([seg(a,b)[0] for a,b in js],0);ot=np.min([np.min([seg(*J[f'{o}_0{i}_{q}'])[0] for i in(1,2,3)],0) for o in('index','middle','ring','pinky','thumb') if o!=fi],0);own=(best<ot)*side
            for i,am in((1,1.),(2,.7)):
                c=js[i][0];ax=js[i][1]-js[i-1][0];ax/=np.linalg.norm(ax);fc=-(js[i][1]-js[i][0])/np.linalg.norm(js[i][1]-js[i][0])+(js[i-1][1]-js[i-1][0])/np.linalg.norm(js[i-1][1]-js[i-1][0]);fc=fc-(fc@ax)*ax;fc/=np.linalg.norm(fc)+1e-9
                if fc@dn<0 and fi!='thumb':fc=-fc
                t=(x-c)@ax;up=n@fc;dors=np.clip((up+.1)/.6,0,1);e=np.exp(-(t/.0050)**2)*own;wv=t+.0006*n3(x,900,50+i)+.0012*(1-up)
                cr=np.clip(np.abs(np.cos(np.pi*wv/.0021))-.0,0,1)**7      # narrow folds every 2 mm
                H+=am*(.0007*np.exp(-(t/.0065)**2)*dors*own-.00085*cr*e*dors);D+=am*1.2*cr*e*dors;R+=.55*am*np.exp(-(t/.007)**2)*dors*own
                pal=np.clip((-up-.1)/.5,0,1);f=np.exp(-((t+.0004*n3(x,700,9))/.0006)**2)*own*pal;H-=.0007*f;D+=.8*f
    # crossing skin lines and pores
    l=sum(np.abs(np.sin((x+.0005*np.stack([n3(x,500,71+i) for i in range(3)],1))@k)) for k in np.array([[1500,900,300],[-700,1500,900],[500,-800,1700]]));H+=.00009*(l-1.9)
    bl=n3(x,90,3);bl2=n3(x,300,4);D+=np.clip(.16+.42*bl+.42*bl2,0,1)*.50;R+=.20*n3(x,110,5)
    im0=cv2.imread(human.D+'textures/mpfb_fingernails.jpg',0).astype(np.float32)/255;s_=im0.shape[0];im0=cv2.resize(im0,(im0.shape[1]*2,s_*2));s_*=2   # dirt under and around the nails
    k5=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(7,7));rim=cv2.GaussianBlur(cv2.dilate(im0,k5)-cv2.erode(im0,k5),(0,0),1.2)
    uvp=np.stack([C[0]+(idx[1]+.5)/N*S,C[1]+(idx[0]+.5)/N*S],1);D=np.maximum(D,1.1*mapc(rim,[(1-uvp[:,1])*s_-.5,uvp[:,0]*im0.shape[1]-.5],order=1,mode='nearest'))
    im=lambda a:(lambda q:(q.__setitem__(idx,a),q)[1])(np.zeros((N,N),np.float32))
    def fill(a,bg):
        q=im(a);m=M.astype(np.float32);s=q.copy();b=gf(q,6);c=gf(m,6);return np.where(M>0,q,np.where(c>1e-3,b/np.maximum(c,1e-3),bg))
    h=fill(np.clip(H/HM+.4,0,1),.4);cv2.imwrite('/home/user/work/gen/hand_h.png',(h[::-1]*65535).astype(np.uint16))
    m=np.stack([fill(np.clip(a,0,1),0) for a in(Ve,D,R)],-1);cv2.imwrite('/home/user/work/gen/hand_m.png',(m[::-1]*255).astype(np.uint8));json.dump(C,open('/home/user/work/gen/hand_crop.json','w'));print('crop',C,'cover',M.mean(),'H mm',(H*1e3).min().round(2),(H*1e3).max().round(2))
if __name__=='__main__':bake()
