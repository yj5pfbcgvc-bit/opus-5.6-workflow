"""BVH capture -> inputs for rig.Body.solve. The hands stay on the weapon (IK); body, legs and limp arms come from the capture."""
import numpy as np
from scipy.spatial.transform import Rotation as Ro,Slerp
from rig import T,R4,ap,unit,frame
C=np.array([[1,0,0],[0,0,-1],[0,1,0]],float)   # BVH y up, faces +z  ->  ours z up, faces -y
NAMES={'hips':('root','cog','hips','hip','pelvis','root'),'chest':('thorax','spine_03','spine1','chest2','chest','spine2','spine_02','spine'),'low':('lowerback','spine_00','spine','chest','spine_01','tospine'),'neck':('lowerneck','neck','neck1'),'head':('head',),
 'thigh':('hipjoint','upleg','upperleg','thigh','hip'),'calf':('femur','leg','lowleg','lowerleg','knee','shin','calf'),'foot':('tibia','foot','ankle'),'toe':('foot','ball','toebase','toe','toe0'),'arm':('clavicle','arm','uparm','upperarm','shoulder'),'fore':('humerus','forearm','lowarm','lowerarm','elbow'),'hand':('radius','wrist','hand','hand','wrist')}
def parse(p):
    tok=open(p,errors='ignore').read().split();i=0;J=[];st=[];n=0;end=False
    while tok[i].upper()!='MOTION':
        t=tok[i]
        if t in('ROOT','JOINT'):J.append({'name':tok[i+1].split(':')[-1],'par':st[-1] if st else -1,'ch':[],'end':None});cur=len(J)-1;i+=2;end=False
        elif t=='End':end=True;i+=2
        elif t=='{':st.append(-9 if end else cur);i+=1
        elif t=='}':st.pop();end=False;i+=1
        elif t=='OFFSET':
            v=np.array(tok[i+1:i+4],float)
            if end:J[st[-2]]['end']=v
            else:J[st[-1]]['off']=v
            i+=4
        elif t=='CHANNELS':k=int(tok[i+1]);J[st[-1]]['ch']=[(c,n+a) for a,c in enumerate(tok[i+2:i+2+k])];n+=k;i+=2+k
        else:i+=1
    nf=int(tok[i+2]);dt=float(tok[i+5]);M=np.array(tok[i+6:i+6+nf*n],float).reshape(-1,n);return J,M,dt
def fk(J,M):
    F=len(M);P=np.zeros((F,len(J),3));R=np.zeros((F,len(J),3,3))
    for j,q in enumerate(J):
        o=np.tile(q['off'],(F,1));ro=[(c[0].lower(),M[:,k]) for c,k in q['ch'] if 'rotation' in c.lower()]
        for c,k in q['ch']:
            if 'position' in c.lower():
                a='XYZ'.index(c[0].upper());o[:,a]=M[:,k]
        L=Ro.from_euler(''.join(c for c,_ in ro).upper(),np.stack([v for _,v in ro],1),degrees=True).as_matrix() if ro else np.tile(np.eye(3),(F,1,1))
        if q['par']<0:P[:,j]=o;R[:,j]=L
        else:a=q['par'];P[:,j]=P[:,a]+np.einsum('fij,fj->fi',R[:,a],o);R[:,j]=R[:,a]@L
    return P,R
class Clip:
    """frames a..b of a capture at 24 fps. mirror swaps left and right; yaw turns the clip (deg); the body heading at `ref` (0..1) is turned to face -y"""
    def __init__(s,path,a=0,b=None,mirror=False,yaw=0.,ref=0.,speed=1.,fps=24.,zup=None):
        J,M,dt=parse(path);b=len(M)-1 if b is None else min(b,len(M)-1);lo=[q['name'].lower().replace('_','') for q in J]
        cmu='lfemur' in lo;bath='cog' in lo
        def find(k,side=None):
            N=NAMES[k]
            if side and not cmu:N=[n for n in N if n not in('hipjoint','femur','tibia','clavicle','humerus','radius')]
            if side and bath:N={'thigh':('leg',),'calf':('knee',),'foot':('ankle',),'toe':('ball',),'arm':('arm',),'fore':('elbow',),'hand':('wrist',)}[k]
            if side and not cmu and not bath and k=='toe':N=[n for n in N if n!='foot']
            for n in N:
                n=n.replace('_','')
                for i,x in enumerate(lo):
                    if side is None:
                        if x==n:return i
                    else:
                        sd='left' if side=='l' else 'right'
                        if x in(sd+n,side+n,n+side):return i
            raise KeyError(f'{k} {side}: {[q["name"] for q in J]}')
        P,R=fk(J,M[a:b+1]);zup=any('femur' in x or x=='cog' for x in lo) if zup is None else zup
        if zup:R=R@C.T       # world already z up, rest pose still y up
        else:P=P@C.T;R=C@R@C.T
        ix={k:find(k) for k in('hips','low','chest','neck','head')}
        for k in('thigh','calf','foot','toe','arm','fore','hand'):
            for q in'lr':ix[k+q]=find(k,q)
        s.leg=np.mean([np.linalg.norm(P[0,ix['calf'+q]]-P[0,ix['thigh'+q]])+np.linalg.norm(P[0,ix['foot'+q]]-P[0,ix['calf'+q]]) for q in'lr'])
        # heading from the hip line, so a skewed rest pose cannot turn the body
        k=int(ref*(len(P)-1));h=P[k,ix['thighl']]-P[k,ix['thighr']];th=-np.arctan2(h[1],h[0])+np.radians(yaw);Y=Ro.from_euler('z',th).as_matrix();P=(P-P[k,ix['hips']]*[1,1,0])@Y.T;R=Y@R
        P[...,2]-=np.percentile(np.minimum(P[:,ix['footl'],2],P[:,ix['footr'],2]),10)
        if mirror:
            m=np.diag([-1.,1,1]);P=P@m;R=m@R@m
            for n in('thigh','calf','foot','toe','arm','fore','hand'):ix[n+'l'],ix[n+'r']=ix[n+'r'],ix[n+'l']
        # resample
        t0=np.arange(len(P))*dt;t1=np.arange(0,t0[-1]+1e-9,speed/fps);s.n=len(t1);s.p={};s.r={}
        from scipy.ndimage import gaussian_filter1d
        sm=max(.5/fps*speed/dt*.8,.01)
        for n,i in ix.items():
            x=gaussian_filter1d(P[:,i],sm,axis=0);s.p[n]=np.stack([np.interp(t1,t0,x[:,c]) for c in range(3)],1)
            s.r[n]=Slerp(t0,Ro.from_matrix(R[:,i]))(t1).as_matrix() if len(t0)>1 else R[:,i]
    def contacts(s,leg):
        """per foot bool array: slow and low"""
        k=leg/s.leg;o={}
        for q in'lr':
            x=s.p['foot'+q]*k;v=np.linalg.norm(np.gradient(x,axis=0),axis=1);c=(v<.018)&(x[:,2]<.07);o[q]=c
        return o
    def pose(s,body,i,lock=True):
        """-> dict(root4, pel, spine, head, feet, knee, wrist) in the clip frame; multiply root on the left for placement"""
        b=body;i=float(np.clip(i,0,s.n-1));a=int(i);c=min(a+1,s.n-1);u=i-a
        p=lambda n:s.p[n][a]*(1-u)+s.p[n][c]*u
        def r(n):
            A,B=Ro.from_matrix(s.r[n][a]),Ro.from_matrix(s.r[n][c]);return (Ro.from_rotvec((B*A.inv()).as_rotvec()*u)*A).as_matrix()
        H=b.h;leg=np.linalg.norm(H['calf_l']-H['thigh_l'])+np.linalg.norm(H['foot_l']-H['calf_l']);k=leg/s.leg;s.k=k
        hipm=.5*(p('thighl')+p('thighr'))*k;foot_h=H['foot_l'][2];Gp=r('hips')
        loc=.5*(H['thigh_l']+H['thigh_r'])-H['pelvis'];pel=hipm+[0,0,foot_h]-Gp@loc-H['pelvis']
        Gl,Gc,Gn,Gh=r('low'),r('chest'),r('neck'),r('head')
        half=lambda X,Y_:(Ro.from_rotvec((Ro.from_matrix(Y_)*Ro.from_matrix(X).inv()).as_rotvec()*.5)*Ro.from_matrix(X)).as_matrix()
        Gm=half(Gl,Gc);sp=[Gp.T@Gl,Gl.T@Gm,Gm.T@Gc]
        feet={};knee={};wr={}
        for q in'lr':
            fp=p('foot'+q)*k+[0,0,foot_h]
            if lock:fp=s._lock(q,i,k)+[0,0,foot_h]
            G=frame(p('toe'+q)-p('foot'+q),p('calf'+q)-p('foot'+q))@frame(H['ball_'+q]-H['foot_'+q],H['calf_'+q]-H['foot_'+q]).T;feet[q]=T(fp)@R4(G)@T(-H['foot_'+q])
            m=.5*(p('thigh'+q)+p('foot'+q));v=p('calf'+q)-m;fw=Gp@np.array([0,-1.,0]);d=unit(p('foot'+q)-p('thigh'+q));v=v-d*np.dot(v,d);w=min(np.linalg.norm(v)*k/.04,1);knee[q]=unit(v)*w+fw*(1-w)
            wr[q]=(p('hand'+q)-p('arm'+q))*np.linalg.norm(H['hand_'+q]-H['upperarm_'+q])/max(np.linalg.norm(s.p['hand'+q]-s.p['fore'+q],axis=1).mean()+np.linalg.norm(s.p['fore'+q]-s.p['arm'+q],axis=1).mean(),1e-6)
        return dict(pel=(pel,Gp),spine=sp,head=Gc.T@Gh,feet=feet,knee=knee,wrist=wr)
    def _lock(s,q,i,k):
        """planted feet do not slide: hold the mean position of each contact run, ease 4 frames in and out"""
        if not hasattr(s,'_L') or s._L[0]!=k:
            o={}
            for g in'lr':
                x=s.p['foot'+g]*k;c=s.contacts(k*s.leg)[g];y=x.copy();j=0
                while j<len(c):
                    if c[j]:
                        e=j
                        while e+1<len(c) and c[e+1]:e+=1
                        if e-j>=3:
                            m=x[j:e+1].mean(0)
                            for f in range(max(j-4,0),min(e+5,len(c))):
                                w=1. if j<=f<=e else 1-(j-f if f<j else f-e)/5.;w=w*w*(3-2*w);y[f]=x[f]*(1-w)+m*w
                        j=e+1
                    else:j+=1
                o[g]=y
            s._L=(k,o)
        y=s._L[1][q];a=int(i);c=min(a+1,len(y)-1);return y[a]*(1-(i-a))+y[c]*(i-a)
