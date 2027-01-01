"""Builds a rigged soldier body from the CC0 MakeHuman base mesh (UE mannequin bone names)."""
import json,gzip,numpy as np,bpy
from mathutils import Matrix,Vector
D='/home/user/work/x/anny/anny/data/mpfb2/'
def load():
    V=[];VT=[];F=[];FT=[];G=[];g=None
    for l in open(D+'3dobjs/base.obj'):
        p=l.split()
        if not p: continue
        if p[0]=='v': V.append([float(x) for x in p[1:4]])
        elif p[0]=='vt': VT.append([float(x) for x in p[1:3]])
        elif p[0]=='g': g=p[1]
        elif p[0]=='f':
            a=[q.split('/') for q in p[1:]]
            F.append([int(q[0])-1 for q in a]);FT.append([int(q[1])-1 for q in a]);G.append(g)
    return np.array(V),np.array(VT),F,FT,np.array(G)
BASE=load()
def target(V,path,w):
    for l in gzip.open(D+'targets/'+path+'.target.gz','rt'):
        p=l.split()
        if len(p)==4 and p[0][0]!='#': V[int(p[0])]+=w*np.array([float(x) for x in p[1:]])
RIG=json.load(open(D+'rigs/standard/rig.game_engine.json'));RIG=RIG.get('bones',RIG)
WTS=json.load(open(D+'rigs/standard/weights.game_engine.json'))['weights']
def shape(old=0.,maxw=0.,muscle=1.):
    V=BASE[0].copy()
    target(V,'macrodetails/asian-male-young',1-old)
    if old: target(V,'macrodetails/asian-male-old',old)
    m='maxmuscle' if muscle>.5 else 'averagemuscle'
    target(V,f'macrodetails/universal-male-young-{m}-averageweight',1-maxw)
    if maxw: target(V,f'macrodetails/universal-male-young-{m}-maxweight',maxw)
    P=np.stack([V[:,0],-V[:,2],V[:,1]],1)*.1
    body=sorted({i for f,g in zip(BASE[2],BASE[4]) if g=='body' for i in f})
    zmin=P[body,2].min(); h=P[body,2].max()-zmin
    s=1.70/h; P=(P-[0,0,zmin])*s
    return P
def joints(P):
    c={}
    for f,g in zip(BASE[2],BASE[4]):
        if g.startswith('joint-'): c.setdefault(g,set()).update(f)
    J={k:P[sorted(v)].mean(0) for k,v in c.items()}
    out={}
    for b,d in RIG.items():
        r=[]
        for e in('head','tail'):
            q=d[e]
            if q.get('strategy')=='CUBE': r.append(J[q['cube_name']])
            elif q.get('strategy')=='MEAN': r.append(P[q['vertex_indices']].mean(0))
            else: r.append(P[q['vertex_index']])
        out[b]=r
    return out
def armature(name,P):
    J=joints(P);a=bpy.data.armatures.new(name);o=bpy.data.objects.new(name,a)
    bpy.context.scene.collection.objects.link(o);bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode='EDIT')
    for b,d in RIG.items():
        e=a.edit_bones.new(b);e.head=J[b][0];e.tail=J[b][1];e.roll=d['roll']
        if b=='Root': e.head=(0,0,0);e.tail=(0,.2,0);e.roll=0
    for b,d in RIG.items():
        if d['parent']: a.edit_bones[b].parent=a.edit_bones[d['parent']]
    for q,sg in(('l',1),('r',-1)):
        e=a.edit_bones.new('skirt_'+q);e.head=J['thigh_'+q][0];e.tail=e.head+Vector((sg*.03,0,-.45));e.parent=a.edit_bones['pelvis']
    bpy.ops.object.mode_set(mode='OBJECT')
    return o
def part(name,P,groups,arm,offset=0.,keep=None,mat=None,sub=1,smooth=0,thick=0,pos=None):
    """copy the faces of base-mesh groups, push them out along the normals, bind to the armature"""
    idx=[i for i,g in enumerate(BASE[4]) if g in groups]
    F=[BASE[2][i] for i in idx];FT=[BASE[3][i] for i in idx]
    if keep is not None:
        k=[all(keep(P[v]) for v in f) if not isinstance(keep,np.ndarray) else all(keep[v] for v in f) for f in F]
        F=[f for f,q in zip(F,k) if q];FT=[f for f,q in zip(FT,k) if q]
    used=sorted({v for f in F for v in f});m={v:i for i,v in enumerate(used)}
    Q=(P if pos is None else pos)[used].copy();f2=[[m[v] for v in f] for f in F]
    A=np.array([f if len(f)==4 else f+[f[-1]] for f in f2])
    def nrm(Q):
        n=np.cross(Q[A[:,2]]-Q[A[:,0]],Q[A[:,3]]-Q[A[:,1]]);N=np.zeros_like(Q)
        for c in range(4): np.add.at(N,A[:,c],n)
        return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
    for _ in range(smooth):
        S=np.zeros_like(Q);C=np.zeros(len(Q))
        for c in range(4):
            np.add.at(S,A[:,c],Q[A[:,(c+1)%4]]+Q[A[:,(c+3)%4]]);np.add.at(C,A[:,c],2)
        Q=.5*Q+.5*S/C[:,None]
    off=offset(P[used]) if callable(offset) else offset
    Q=Q+nrm(Q)*(off[:,None] if np.ndim(off) else off)
    me=bpy.data.meshes.new(name);me.from_pydata(Q.tolist(),[],f2);me.update()
    uv=me.uv_layers.new(name='UVMap');uv.data.foreach_set('uv',np.array([BASE[1][t] for f in FT for t in f]).ravel())
    r=me.attributes.new('rest','FLOAT_VECTOR','POINT');r.data.foreach_set('vector',Q.astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(mat)
    for b,l in WTS.items():
        vg=o.vertex_groups.new(name=b)
        for v,w in l:
            if v in m: vg.add([m[v]],w,'REPLACE')
    if arm:
        o.parent=arm;md=o.modifiers.new('arm','ARMATURE');md.object=arm
    if thick: md=o.modifiers.new('sol','SOLIDIFY');md.thickness=thick;md.offset=-1
    if sub: md=o.modifiers.new('sub','SUBSURF');md.levels=0;md.render_levels=sub
    return o
