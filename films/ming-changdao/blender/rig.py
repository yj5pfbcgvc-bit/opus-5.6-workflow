"""Analytic pose solver. Works on deformation matrices D (posed = D @ rest), bakes to quaternion keys."""
import numpy as np
from mathutils import Matrix
def unit(v): return v/max(np.linalg.norm(v),1e-9)
def T(v): m=np.eye(4);m[:3,3]=v;return m
def R4(r): m=np.eye(4);m[:3,:3]=r;return m
def rot(ax,a):
    x,y,z=unit(np.asarray(ax,float));c,s=np.cos(a),np.sin(a);C=1-c
    return np.array([[c+x*x*C,x*y*C-z*s,x*z*C+y*s],[y*x*C+z*s,c+y*y*C,y*z*C-x*s],[z*x*C-y*s,z*y*C+x*s,c+z*z*C]])
def at(p,r): return T(p)@R4(r)@T(-np.asarray(p))
def ap(M,p): return M[:3,:3]@p+M[:3,3]
def frame(a,b):
    a=unit(a);b=unit(b-a*np.dot(a,b));return np.stack([a,b,np.cross(a,b)],1)
def eul(p,r,y): # degrees: pitch about x, roll about y, yaw about z
    p,r,y=np.radians([p,r,y]);return rot((0,0,1),y)@rot((1,0,0),p)@rot((0,1,0),r)
class Body:
    def __init__(s,arm):
        s.arm=arm;s.B={b.name:np.array(b.matrix_local) for b in arm.data.bones}
        s.h={b.name:np.array(b.head_local) for b in arm.data.bones};s.tl={b.name:np.array(b.tail_local) for b in arm.data.bones}
        s.par={b.name:(b.parent.name if b.parent else None) for b in arm.data.bones}
        s.order=[b.name for b in arm.data.bones]
        o=[];
        def go(n):
            o.append(n);[go(c) for c in s.order if s.par[c]==n]
        go('Root');s.order=o;s.g={}
        for q in 'lr':
            h=s.h['hand_'+q];f=unit(s.h['middle_01_'+q]-h);k=s.h['pinky_01_'+q]-s.h['index_01_'+q];k=unit(k-f*np.dot(k,f))
            n=np.cross(f,k);t=s.tl['middle_03_'+q]-s.h['middle_01_'+q];c=np.sign(np.dot(n,t));n=n*c
            G=.5*(s.h['index_01_'+q]+s.h['pinky_01_'+q])-f*.012+n*.030
            s.g[q]=(f,k,n,c,G)
        s.keys={b:[] for b in s.order}
    def hand(s,q,W,along,phi=0.,flip=1):
        """deformation matrix for a hand gripping weapon W (z=tip, y=edge) at distance `along`"""
        f,k,n,c,G=s.g[q];X,Y,Z=W[:3,0],W[:3,1],W[:3,2]
        side=1 if q=='r' else -1
        F=np.cos(phi)*Y+side*np.sin(phi)*X;K=-Z*flip;Nn=c*np.cross(F,K)
        r=np.stack([F,K,Nn],1)@np.stack([f,k,n],1).T
        return T(W[:3,3]+Z*along)@R4(r)@T(-G)
    def seg(s,a,b,pr,A,B,P): return T(A)@R4(frame(B-A,P)@frame(b-a,pr).T)@T(-a)
    def ik(s,names,rp,A,C,P):
        a,b,c=[s.h[n] for n in names];l1,l2=np.linalg.norm(b-a),np.linalg.norm(c-b)
        d=C-A;L=np.linalg.norm(d);u=unit(d)
        k=max(1.,L/((l1+l2)*.995));l1*=k;l2*=k;L=max(L,abs(l1-l2)*1.05+.02)
        x=(l1*l1-l2*l2+L*L)/(2*L);y=np.sqrt(max(l1*l1-x*x,1e-6));p=unit(P-u*np.dot(P,u))
        E=A+u*x+p*y
        return s.seg(a,b,rp,A,E,p),s.seg(b,c,rp,E,C,p),E
    def solve(s,root,pel,spine,head,clav,hands,poles,feet,knee,curl=1.,fingers=None):
        """root 4x4; pel (offset3, rot3x3); spine/head rot3x3 (total, split over the bones);
        hands {q:D or None}; poles world vecs; feet {q:D}; knee world vecs"""
        D={'Root':root}
        h=s.h
        D['pelvis']=root@T(pel[0])@at(h['pelvis'],pel[1])
        from scipy.spatial.transform import Rotation as Ro
        f=lambda r,k:Ro.from_rotvec(Ro.from_matrix(r).as_rotvec()*k).as_matrix()
        L3=spine if isinstance(spine,(list,tuple)) else [f(spine,1/3)]*3
        D['spine_01']=D['pelvis']@at(h['spine_01'],L3[0]);D['spine_02']=D['spine_01']@at(h['spine_02'],L3[1]);D['spine_03']=D['spine_02']@at(h['spine_03'],L3[2])
        hh=f(head,.5);D['neck_01']=D['spine_03']@at(h['neck_01'],hh);D['head']=D['neck_01']@at(h['head'],hh)
        for q in 'lr':
            S='_'+q
            D['clavicle'+S]=D['spine_03']@at(h['clavicle'+S],clav.get(q,np.eye(3)))
            A=ap(D['clavicle'+S],h['upperarm'+S]);n=['upperarm'+S,'lowerarm'+S,'hand'+S]
            rp=h['lowerarm'+S]-.5*(h['upperarm'+S]+h['hand'+S])
            H=hands[q](D) if callable(hands[q]) else hands[q];C=ap(H,h['hand'+S])
            D[n[0]],D[n[1]],E=s.ik(n,rp,A,C,poles[q])
            ax=unit(C-E);v=unit(np.cross(h['hand'+S]-h['lowerarm'+S],rp))
            a=D[n[1]][:3,:3]@v;b=H[:3,:3]@v;a=a-ax*np.dot(a,ax);b=b-ax*np.dot(b,ax)
            an=np.arctan2(np.dot(ax,np.cross(a,b)),np.dot(a,b))
            D[n[1]]=at(E,rot(ax,an*.6))@D[n[1]];D[n[2]]=H
            f0,k0,n0,c,G=s.g[q];cu=curl if np.isscalar(curl) else curl[q]
            for fi in('index','middle','ring','pinky'):
                p='hand'+S
                for j,an in zip('123',(62,78,48)):
                    b=f'{fi}_0{j}{S}';d=unit(s.tl[b]-h[b]);D[b]=D[p]@at(h[b],rot(np.cross(d,n0),np.radians(an)*cu));p=b
            p='hand'+S
            for j,(an,op) in zip('123',((28,25),(30,0),(35,0))):
                b=f'thumb_0{j}{S}';d=unit(s.tl[b]-h[b]);r=rot(np.cross(d,k0+n0*.6),np.radians(an)*cu)@rot(f0,0)
                D[b]=D[p]@at(h[b],r);p=b
            A=ap(D['pelvis'],h['thigh'+S]);n=['thigh'+S,'calf'+S,'foot'+S];F=feet[q](D) if callable(feet[q]) else feet[q];C=ap(F,h['foot'+S])
            D[n[0]],D[n[1]],_=s.ik(n,np.array([0,-1.,0]),A,C,knee[q]);D[n[2]]=F;D['ball'+S]=F
        from scipy.spatial.transform import Rotation as Ro
        for q in 'lr':
            b='skirt_'+q
            if b in s.B:
                rel=D['pelvis'][:3,:3].T@D['thigh_'+q][:3,:3];g=Ro.from_matrix(rel).as_rotvec()*.96
                pv=s.__dict__.setdefault('sk',{}).get(q);vel=s.__dict__.setdefault('sv',{}).get(q,np.zeros(3))
                if pv is None:pv=g
                vel=vel*.28+(g-pv)*.68;pv=pv+vel;s.sk[q]=pv;s.sv[q]=vel
                D[b]=D['pelvis']@at(h[b],Ro.from_rotvec(pv).as_matrix())
        return D
    def key(s,D):
        P={b:D[b]@s.B[b] for b in s.order}
        for b in s.order:
            p=s.par[b]
            loc=np.linalg.inv(s.B[p])@s.B[b] if p else s.B[b]
            m=np.linalg.inv(loc)@(np.linalg.inv(P[p]) if p else np.eye(4))@P[b]
            q=np.array(Matrix(m.tolist()).to_quaternion())
            if s.keys[b] and np.dot(q,s.keys[b][-1][3:])<0:q=-q
            s.keys[b].append(np.r_[m[:3,3],q])
    def bake(s,f0=1):
        import bpy
        a=s.arm;act=bpy.data.actions.new(a.name+'_act');a.animation_data_create();a.animation_data.action=act
        for b in s.order: a.pose.bones[b].rotation_mode='QUATERNION'
        fc=curves(a,act)
        for b in s.order:
            K=np.array(s.keys[b])
            for dp,ix in(('location',range(3)),('rotation_quaternion',range(3,7))):
                for i,c in enumerate(ix): put(fc,f'pose.bones["{b}"].{dp}',i,K[:,c],f0,b)
def curves(o,act):
    sl=act.slots.new(id_type='OBJECT',name=o.name);o.animation_data.action_slot=sl
    return act.layers.new('L').strips.new(type='KEYFRAME').channelbag(sl,ensure=True).fcurves
def put(fc,path,i,vals,f0=1,group=None):
    c=fc.new(path,index=i);n=len(vals);c.keyframe_points.add(n)
    co=np.empty(2*n);co[::2]=np.arange(n)+f0;co[1::2]=vals;c.keyframe_points.foreach_set('co',co)
    c.keyframe_points.foreach_set('interpolation',[1]*n);c.update()
def bake_obj(o,Ms,f0=1):
    import bpy
    o.animation_data_create();act=bpy.data.actions.new(o.name+'_act');o.animation_data.action=act;o.rotation_mode='QUATERNION';fc=curves(o,act)
    L=np.array([m[:3,3] for m in Ms]);Q=[]
    for m in Ms:
        q=np.array(Matrix(m.tolist()).to_quaternion())
        if Q and np.dot(q,Q[-1])<0:q=-q
        Q.append(q)
    Q=np.array(Q)
    for i in range(3):put(fc,'location',i,L[:,i],f0)
    for i in range(4):put(fc,'rotation_quaternion',i,Q[:,i],f0)
# ---------- key tracks
def ease(t,e):
    if e=='i':return t**2.4
    if e=='o':return 1-(1-t)**2.4
    if e=='l':return t
    return t*t*(3-2*t)
class Track:
    """keys: (frame,value array,ease of the segment that ends here)"""
    def __init__(s,*k): s.k=[(a[0],np.atleast_1d(np.asarray(a[1],float)),a[2] if len(a)>2 else 's') for a in k]
    def __call__(s,f):
        k=s.k
        if f<=k[0][0]:return k[0][1]
        for a,b in zip(k,k[1:]):
            if f<=b[0]:return a[1]+(b[1]-a[1])*ease((f-a[0])/(b[0]-a[0]),b[2])
        return k[-1][1]
class Pose6:
    """weapon keys: (frame, position, tip dir, edge dir, ease)"""
    def __init__(s,*k):
        from scipy.spatial.transform import Rotation as Ro
        s.k=[]
        for a in k:
            Z=unit(np.array(a[2],float));Y=np.array(a[3],float);Y=unit(Y-Z*np.dot(Y,Z));s.k.append((a[0],np.array(a[1],float),Ro.from_matrix(np.stack([np.cross(Y,Z),Y,Z],1)),a[4] if len(a)>4 else 's'))
    def __call__(s,f):
        k=s.k
        if f<=k[0][0]:p,r=k[0][1:3]
        elif f>=k[-1][0]:p,r=k[-1][1:3]
        else:
            for a,b in zip(k,k[1:]):
                if f<=b[0]:
                    t=ease((f-a[0])/(b[0]-a[0]),b[3]);p=a[1]+(b[1]-a[1])*t
                    r=type(a[2]).from_rotvec((b[2]*a[2].inv()).as_rotvec()*t)*a[2];break
        m=np.eye(4);m[:3,:3]=r.as_matrix();m[:3,3]=p;return m
class Feet:
    """procedural foot planting"""
    def __init__(s,st=.17,fwd=.16,dur=8,thr=.2): s.st,s.fwd,s.dur,s.thr=st,fwd,dur,thr;s.p=None
    def __call__(s,root,vel):
        home={}
        for q,sg in(('l',1),('r',-1)):
            o=np.array([sg*s.st,(-s.fwd if q=='l' else s.fwd),0]);home[q]=ap(root,o)+vel*s.dur*1.1;home[q][2]=0
        yaw=root[:3,:3]
        if s.p is None:s.p={q:[ap(root,np.array([sg*s.st,(-s.fwd if q=='l' else s.fwd),0])),yaw,None] for q,sg in(('l',1),('r',-1))}
        for q in 'lr':
            a=s.p[q];b=s.p['r' if q=='l' else 'l']
            if a[2] is None and b[2] is None and np.linalg.norm(home[q]-a[0])>s.thr and np.linalg.norm(home[q]-a[0])>=np.linalg.norm(home['r' if q=='l' else 'l']-b[0])-1e-6:
                a[2]=[0,a[0].copy(),a[1]]
        out={}
        for q in 'lr':
            a=s.p[q];lift=0;pit=0
            if a[2]:
                a[2][0]+=1;t=a[2][0]/s.dur;e=ease(min(t,1),'s');a[0]=a[2][1]+(home[q]-a[2][1])*e;a[1]=yaw
                lift=.11*np.sin(np.pi*min(t,1));pit=30*np.sin(np.pi*min(t,1))*(1-t)
                if t>=1:a[2]=None
            out[q]=(a[0]+[0,0,lift],a[1],pit)
        return out

def blend(A,B,t):
    from scipy.spatial.transform import Rotation as Ro
    if t<=0:return A
    if t>=1:return B
    a,b=Ro.from_matrix(A[:3,:3]),Ro.from_matrix(B[:3,:3]);m=np.eye(4)
    m[:3,:3]=(Ro.from_rotvec((b*a.inv()).as_rotvec()*t)*a).as_matrix();m[:3,3]=A[:3,3]*(1-t)+B[:3,3]*t;return m
