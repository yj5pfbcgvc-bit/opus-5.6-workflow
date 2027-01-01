import bpy,numpy as np,human
from human import part,shape,armature
from tex import fbm
G='/home/user/work/gen/';X='/home/user/work/x/'
def img(p,data=True):
    i=bpy.data.images.load(p,check_existing=True)
    if data:i.colorspace_settings.name='Non-Color'
    return i
def M(name,c1,c2=None,rough=(.55,.85),metal=0.,tex=None,ts=.2,mc=(.45,.43,.40),mr=.38,bump=.4,grime=.5,wet=.0,sss=0.,ns=6.,uv='cyl',pic=None,clear=0.,dist=.004,scan=None,sat=1.,val=1.,fab=None,hem=0.):
    """layered PBR material: noise colour variation, mud towards the feet, optional tile mask (R=metal,G=height,B=wear)"""
    key=repr((c1,c2,rough,metal,tex,ts,mc,mr,bump,grime,wet,sss,ns,uv,pic,clear,dist,scan,sat,val,fab,hem));m=bpy.data.materials.get(name)
    if m:
        if m.get('key')!=key:print('WARNING material',name,'already exists with other settings')
        return m
    m=bpy.data.materials.new(name);m.use_nodes=True;m['key']=key;t=m.node_tree;n=t.nodes;L=t.links.new;b=n['Principled BSDF']
    c2=c2 or tuple(x*.45 for x in c1)
    A=n.new('ShaderNodeAttribute');A.attribute_name='rest'
    co=A.outputs['Vector'] if uv!='obj' else None
    if uv=='obj':
        tc=n.new('ShaderNodeTexCoord');co=tc.outputs['Object']
    N=n.new('ShaderNodeTexNoise');N.inputs['Scale'].default_value=ns;N.inputs['Detail'].default_value=7;N.inputs['Roughness'].default_value=.65;L(co,N.inputs['Vector'])
    r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.36;r.color_ramp.elements[1].position=.66
    r.color_ramp.elements[0].color=(*c2,1);r.color_ramp.elements[1].color=(*c1,1);L(N.outputs['Fac'],r.inputs[0]);col=r.outputs[0]
    mr_=n.new('ShaderNodeMapRange');mr_.inputs[1].default_value=.35;mr_.inputs[2].default_value=.65;mr_.inputs[3].default_value=rough[0];mr_.inputs[4].default_value=rough[1];L(N.outputs['Fac'],mr_.inputs[0]);ro=mr_.outputs[0]
    h=N.outputs['Fac'];met=None
    def mixc(f,a,bc):
        x=n.new('ShaderNodeMix');x.data_type='RGBA';L(f,x.inputs[0]);L(a,x.inputs[6])
        if isinstance(bc,tuple):x.inputs[7].default_value=(*bc,1)
        else:L(bc,x.inputs[7])
        return x.outputs[2]
    def mixf(f,a,v):
        x=n.new('ShaderNodeMix');L(f,x.inputs[0]);L(a,x.inputs[2]);x.inputs[3].default_value=v;return x.outputs[0]
    if tex or pic:
        U=n.new('ShaderNodeUVMap');U.uv_map='cyl' if uv=='cyl' else 'UVMap'
        mp=n.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=(1/ts,1/ts,1);L(U.outputs[0],mp.inputs[0])
        src=mp.outputs[0]
        if uv=='obj':L(tc.outputs['Object'],mp.inputs[0])
    if pic:
        I=n.new('ShaderNodeTexImage');I.image=img(pic,False);L(src,I.inputs[0])
        if uv=='obj':I.projection='BOX';I.projection_blend=.25
        x=n.new('ShaderNodeMix');x.data_type='RGBA';x.blend_type='MULTIPLY';x.inputs[0].default_value=1;L(col,x.inputs[6]);L(I.outputs[0],x.inputs[7]);col=x.outputs[2];h=I.outputs[0]
    if scan:   # Poly Haven scan: colour, roughness and height, box projected
        mp=n.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=(1/ts,)*3;L(tc.outputs['Object'],mp.inputs[0]);sm={}
        for k_ in('diff','rough','disp'):
            I=n.new('ShaderNodeTexImage');I.image=img(f'/home/user/work/ph/{scan}/{scan}_{k_}_2k.jpg',k_!='diff');I.projection='BOX';I.projection_blend=.25;L(mp.outputs[0],I.inputs[0]);sm[k_]=I.outputs[0]
        if sat!=1 or val!=1:hs=n.new('ShaderNodeHueSaturation');hs.inputs['Saturation'].default_value=sat;hs.inputs['Value'].default_value=val;L(sm['diff'],hs.inputs['Color']);sm['diff']=hs.outputs[0]
        x=n.new('ShaderNodeMix');x.data_type='RGBA';x.blend_type='MULTIPLY';x.inputs[0].default_value=1;L(sm['diff'],x.inputs[6]);L(col,x.inputs[7]);col=x.outputs[2]
        a_=n.new('ShaderNodeMath');a_.operation='MULTIPLY';L(sm['rough'],a_.inputs[0]);L(ro,a_.inputs[1]);ro=a_.outputs[0];h=sm['disp']
    fh=None
    if fab:   # fine scan (linen, hessian, leather) laid over the garment in rest space: thread relief and uneven dye
        mp=n.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=(1/fab[1],)*3;L(A.outputs['Vector'],mp.inputs[0])
        I=n.new('ShaderNodeTexImage');I.image=img(f'/home/user/work/ph/{fab[0]}/{fab[0]}_disp_2k.jpg');I.projection='BOX';I.projection_blend=.3;L(mp.outputs[0],I.inputs[0]);fh=I.outputs[0]
        f_=n.new('ShaderNodeMapRange');f_.inputs[1].default_value=fab[2];f_.inputs[2].default_value=fab[3];f_.inputs[3].default_value=.45;f_.inputs[4].default_value=1.25;L(fh,f_.inputs[0])
        x=n.new('ShaderNodeMix');x.data_type='RGBA';x.blend_type='MULTIPLY';x.inputs[0].default_value=1;L(col,x.inputs[6]);L(f_.outputs[0],x.inputs[7]);col=x.outputs[2]
        N3=n.new('ShaderNodeTexNoise');N3.inputs['Scale'].default_value=4.5;N3.inputs['Detail'].default_value=9;N3.inputs['Roughness'].default_value=.7;L(A.outputs['Vector'],N3.inputs['Vector'])
        w_=n.new('ShaderNodeMapRange');w_.inputs[1].default_value=.52;w_.inputs[2].default_value=.68;w_.inputs[4].default_value=.30;L(N3.outputs['Fac'],w_.inputs[0]);col=mixc(w_.outputs[0],col,tuple(.55*x+.07 for x in c1))   # worn, faded dye
        v_=n.new('ShaderNodeMapRange');v_.inputs[1].default_value=.50;v_.inputs[2].default_value=.40;v_.inputs[4].default_value=.62;L(N3.outputs['Fac'],v_.inputs[0]);col=mixc(v_.outputs[0],col,tuple(.28*x for x in c1));ro=mixf(v_.outputs[0],ro,.34)   # soaked by rain
    if tex:
        I=n.new('ShaderNodeTexImage');I.image=img(G+tex);L(src,I.inputs[0])
        if uv=='obj':I.projection='BOX';I.projection_blend=.25
        S=n.new('ShaderNodeSeparateColor');L(I.outputs[0],S.inputs[0]);h=S.outputs[1]
        if tex in('studs.png','lames.png'):
            met=S.outputs[0];col=mixc(met,col,mc);ro=mixf(met,ro,mr)
            
        else:
            x=n.new('ShaderNodeMix');x.data_type='RGBA';x.blend_type='MULTIPLY';x.inputs[0].default_value=.75;L(col,x.inputs[6]);L(S.outputs[1],x.inputs[7]);col=x.outputs[2]
    if hem:   # mud thrown up from the road, by height on the garment and not by world height
        g=n.new('ShaderNodeSeparateXYZ');L(A.outputs['Vector'],g.inputs[0]);a=n.new('ShaderNodeMapRange');a.inputs[1].default_value=.36;a.inputs[2].default_value=.62;a.inputs[3].default_value=.24;a.inputs[4].default_value=-.125;L(g.outputs[2],a.inputs[0])
        N4=n.new('ShaderNodeTexNoise');N4.inputs['Scale'].default_value=26;N4.inputs['Detail'].default_value=6;N4.inputs['Roughness'].default_value=.62;L(A.outputs['Vector'],N4.inputs['Vector'])
        q=n.new('ShaderNodeMath');q.operation='ADD';L(a.outputs[0],q.inputs[0]);L(N4.outputs['Fac'],q.inputs[1]);z_=n.new('ShaderNodeMapRange');z_.inputs[1].default_value=.55;z_.inputs[2].default_value=.64;z_.inputs[4].default_value=hem;L(q.outputs[0],z_.inputs[0]);on=n.new('ShaderNodeMath');on.operation='GREATER_THAN';on.inputs[1].default_value=.001;L(g.outputs[2],on.inputs[0]);on2=n.new('ShaderNodeMath');on2.operation='MULTIPLY';L(z_.outputs[0],on2.inputs[0]);L(on.outputs[0],on2.inputs[1]);z_=on2   # not on parts modelled round their own origin
        col=mixc(z_.outputs[0],col,(.026,.018,.012));ro=mixf(z_.outputs[0],ro,.30)
    if grime:
        g=n.new('ShaderNodeSeparateXYZ');geo=n.new('ShaderNodeNewGeometry');L(geo.outputs['Position'],g.inputs[0])
        a=n.new('ShaderNodeMapRange');a.inputs[1].default_value=.05;a.inputs[2].default_value=1.1;a.inputs[3].default_value=grime*1.5;a.inputs[4].default_value=grime*.25;L(g.outputs[2],a.inputs[0])
        k=n.new('ShaderNodeMath');k.operation='MULTIPLY';L(a.outputs[0],k.inputs[0])
        N2=n.new('ShaderNodeTexNoise');N2.inputs['Scale'].default_value=ns*2.3;N2.inputs['Detail'].default_value=8;L(co,N2.inputs['Vector'])
        q=n.new('ShaderNodeMapRange');q.inputs[1].default_value=.42;q.inputs[2].default_value=.62;L(N2.outputs['Fac'],q.inputs[0]);L(q.outputs[0],k.inputs[1])
        col=mixc(k.outputs[0],col,(.045,.032,.022))
    L(col,b.inputs['Base Color']);L(ro,b.inputs['Roughness'])
    if met:L(met,b.inputs['Metallic'])
    else:b.inputs['Metallic'].default_value=metal
    bp=n.new('ShaderNodeBump');bp.inputs['Strength'].default_value=bump;bp.inputs['Distance'].default_value=dist;L(h,bp.inputs['Height']);L(bp.outputs[0],b.inputs['Normal'])
    if fh:b2=n.new('ShaderNodeBump');b2.inputs['Strength'].default_value=.9;b2.inputs['Distance'].default_value=fab[4];L(fh,b2.inputs['Height']);L(bp.outputs[0],b2.inputs['Normal']);L(b2.outputs[0],b.inputs['Normal'])
    if wet:b.inputs['Coat Weight'].default_value=wet;b.inputs['Coat Roughness'].default_value=.12
    if sss:b.inputs['Subsurface Weight'].default_value=sss;b.inputs['Subsurface Radius'].default_value=(1,.3,.15);b.inputs['Subsurface Scale'].default_value=.008
    return m
def folds(o,amp=.008,sc=7.,seed=0,stretch=.35):
    from mathutils import noise,Vector
    for v in o.data.vertices:
        p=v.co;k=noise.fractal(Vector((p.x*sc+seed,p.y*sc,p.z*sc*stretch)),.9,2.,4);v.co=p+v.normal*amp*k
    return o
def cyl(o,a=None,b=None,R=None):
    """cylindrical uv in metres round the axis a->b"""
    me=o.data;V=np.empty(len(me.vertices)*3);me.vertices.foreach_get('co',V);V=V.reshape(-1,3)
    a=np.array([0,0,0.]) if a is None else np.array(a);b=np.array([0,0,1.]) if b is None else np.array(b)
    z=(b-a)/np.linalg.norm(b-a);x=np.cross([0,1,0],z);x=x/np.linalg.norm(x);y=np.cross(z,x);d=V-a
    v=d@z;px,py=d@x,d@y;R=R or np.hypot(px,py).mean();an=np.arctan2(px,-py)
    uv=me.uv_layers.new(name='cyl');out=np.empty((len(me.loops),2))
    for p in me.polygons:
        I=list(p.loop_indices);A=an[[me.loops[i].vertex_index for i in I]].copy();A=A[0]+(A-A[0]+np.pi)%(2*np.pi)-np.pi
        out[I,0]=A*R;out[I,1]=v[[me.loops[i].vertex_index for i in I]]
    uv.data.foreach_set('uv',out.ravel());return o
def mesh(name,V,F,mat=None,smooth=True,rest=True):
    me=bpy.data.meshes.new(name);me.from_pydata([tuple(map(float,v)) for v in V],[],[tuple(map(int,f)) for f in F]);me.update()
    if smooth:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    if rest:
        r=me.attributes.new('rest','FLOAT_VECTOR','POINT');r.data.foreach_set('vector',np.array(V,np.float32).ravel())
    o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o)
    if mat:me.materials.append(mat)
    return o
def loft(rings,close=True,cap=True):
    V=[p for r in rings for p in r];n=len(rings[0]);F=[]
    for i in range(len(rings)-1):
        for j in range(n if close else n-1):
            k=(j+1)%n;F.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    if cap and close:F.append(tuple(range(n))[::-1]);F.append(tuple((len(rings)-1)*n+j for j in range(n)))
    return V,F
def lathe(name,prof,mat,n=40,a0=0,a1=2*np.pi,sx=1.,sy=1.,mod=None):
    full=abs(a1-a0-2*np.pi)<1e-6;A=np.linspace(a0,a1,n,endpoint=not full)
    R=[[(r*np.sin(a)*sx*(1 if mod is None else mod(a,z)),-r*np.cos(a)*sy*(1 if mod is None else mod(a,z)),z) for a in A] for r,z in prof]
    V,F=loft(R,full,False);o=mesh(name,V,F,mat);return cyl(o)
def bone_parent(o,arm,bone,H=None):
    """rigid attachment through a single vertex group, so it survives FBX"""
    if o.modifiers:
        pass
    g=o.vertex_groups.new(name=bone);g.add(list(range(len(o.data.vertices))),1,'REPLACE');o.parent=arm
    m=o.modifiers.new('arm','ARMATURE');m.object=arm;return o
def shift(o,d,s=1.):
    from mathutils import Matrix
    o.data.transform(Matrix.Translation(d)@Matrix.Scale(s,4));return o
# ---------------------------------------------------------------- weapons
def steel(name='steel',r=(.24,.36)): return M(name,(.56,.56,.57),(.50,.50,.51),rough=r,metal=1.,bump=0.,grime=0,ns=9,dist=.0003)
def sabre(name,L=1.0,handle=.36,curve=.055,width=.034,two=True,tassel=None):
    """Ming long sabre / waist sabre. origin = front hand, +z tip, +y edge"""
    n=44;R=[]
    z0=.075
    for i in range(n+1):
        t=i/n;z=z0+L*t;w=width*(1-.18*t);th=.0042*(1-.45*t);tip=max(0,(t-.93)/.07)
        yb=-curve*(t**1.8)-.0  # blade sweeps back (away from edge)
        e=w*(1-tip**1.7*.97);s=yb-w*.5+ w*.62*tip**2*0
        r=[(0,s+e,z),(th*.55,s+e*.72,z),(th,s+e*.42,z),(th*.55,s+e*.26,z),(th*.95,s+e*.12,z),(0,s,z),(-th*.95,s+e*.12,z),(-th*.55,s+e*.26,z),(-th,s+e*.42,z),(-th*.55,s+e*.72,z)]
        R.append(r)
    V,F=loft(R);b=mesh(name+'_blade',V,F,steel());
    for p in b.data.polygons:p.use_smooth=False
    b.modifiers.new('e','EDGE_SPLIT').split_angle=.3;b.data.polygons.foreach_set('use_smooth',[True]*len(b.data.polygons))
    brass=M('brass',(.50,.33,.13),(.20,.13,.05),rough=(.3,.55),metal=1.,bump=.3,ns=40,grime=.3)
    iron=M('iron',(.12,.115,.11),(.05,.045,.04),rough=(.35,.6),metal=1.,bump=.35,ns=35,grime=.3)
    cord=M('cord',(.10,.045,.035),(.035,.018,.015),tex='cord.png',ts=.045,rough=(.6,.9),bump=.9,dist=.003,ns=20)
    g=lathe(name+'_guard',[(.001,.052),(.034,.052),(.040,.056),(.041,.060),(.036,.062),(.001,.062)],iron,32,mod=lambda a,z:1+.05*np.cos(4*a))
    c=lathe(name+'_habaki',[(.006,.060),(.0205,.062),(.0195,.092),(.006,.094)],brass,20,sx=.45,sy=1.0);shift(c,(0,-.0015,0))
    h=lathe(name+'_grip',[(.015,.052),(.0165,.04),(.0148,-.08),(.0152,-handle*.6),(.0175,-handle+.052)],cord,24,sx=.82,sy=1.12)
    p=lathe(name+'_pommel',[(.0178,-handle+.056),(.0195,-handle+.05),(.021,-handle+.03),(.016,-handle+.014),(.001,-handle+.01)],brass,24,sx=.85,sy=1.12)
    o=[b,g,c,h,p]
    if tassel:
        o.append(tuft(name+'_tassel',(0,0,-handle+.012),.16,tassel,down=(0,-.3,-1)))
    return join(name,o)
def tuft(name,p,L,mat,n=70,down=(0,0,-1),spread=.035,seed=1):
    r=np.random.default_rng(seed);V=[];F=[];d=np.array(down,float);d/=np.linalg.norm(d);a=np.cross(d,[1,.2,.1]);a/=np.linalg.norm(a);b=np.cross(d,a)
    for i in range(n):
        an=r.uniform(0,6.28);k=r.uniform(.2,1);o=a*np.cos(an)+b*np.sin(an);t=np.cross(o,d)*.0022;l=L*r.uniform(.75,1.05);s=len(V)
        for u in(0,.3,.65,1):
            c=np.array(p)+d*l*u+o*(spread*k*np.sin(min(u*2.2,1.6))+.003)+r.normal(0,.002,3);V+=[c-t*(1.1-u),c+t*(1.1-u)]
        F+=[(s+2*j,s+2*j+1,s+2*j+3,s+2*j+2) for j in range(3)]
    return mesh(name,V,F,mat)
def join(name,obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        bpy.context.view_layer.objects.active=o;o.select_set(True)
        for m in list(o.modifiers):
            if m.type!='ARMATURE':bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.context.view_layer.objects.active=obs[0];bpy.ops.object.join();o=bpy.context.object;o.name=name;return o
def spear(name,L=2.6,front=1.55):
    """origin = front hand; the head ends at z=front"""
    wd=M('shaft',(.16,.075,.04),(.06,.03,.02),rough=(.35,.6),bump=.3,ns=25,grime=.3,wet=.2)
    s=lathe(name+'_shaft',[(.001,front-L),(.017,front-L),(.016,0),(.0135,front-.28)],wd,16)
    R=[]
    for t in np.linspace(0,1,16):
        w=.024*np.sin(np.pi*min(1,(t*.75+.25)))**.8*(1-t**6)+.0008 if t<1 else .0004;th=.006*(1-t)+.0008
        z=front-.21+.21*t;R.append([(w,0,z),(0,th,z),(-w,0,z),(0,-th,z)])
    V,F=loft(R);h=mesh(name+'_head',V,F,steel(),smooth=False)
    k=lathe(name+'_socket',[(.0145,front-.30),(.015,front-.24),(.010,front-.205)],steel(),16)
    red=M('redhair',(.35,.02,.015),(.12,.008,.006),rough=(.6,.8),bump=0,grime=.2)
    t=tuft(name+'_ying',(0,0,front-.27),.17,red,130,spread=.05)
    return join(name,[s,h,k,t])
def shield(name):
    m=M('rattan',(.30,.19,.09),(.12,.07,.035),tex='rattan.png',ts=.84,rough=(.5,.8),bump=1.,dist=.008,uv='UVMap',ns=8)
    N=48;V=[];F=[];R=[]
    for r in np.linspace(.004,.42,22):R.append([(-r*np.sin(a),.10-.10*(r/.42)**2+.05*np.exp(-(r/.07)**2),r*np.cos(a)) for a in np.linspace(0,2*np.pi,N,endpoint=False)])
    V,F=loft(R,True,False);o=mesh(name,V,F,m);uv=o.data.uv_layers.new(name='UVMap')
    for l in o.data.loops:
        v=V[l.vertex_index];uv.data[l.index].uv=(v[0]+.42,v[2]+.42)
    s=o.modifiers.new('s','SOLIDIFY');s.thickness=.014;return o
# ---------------------------------------------------------------- soldier
# scan, size in metres, dark and light level of the height map, relief in metres
FAB={'linen':('rough_linen',.27,.24,.64,.0014),'hessian':('hessian_230',.27,.22,.80,.0018),'leather':('brown_leather',.40,.30,.75,.0010)}
def skin_detail(m):
    """finger creases, nails and dirt"""
    t=m.node_tree;n=t.nodes;L=t.links.new;b=n['Principled BSDF'];A=next(x for x in n if x.type=='ATTRIBUTE')
    def tex(f):
        I=n.new('ShaderNodeTexImage');I.image=img(human.D+'textures/'+f);U=n.new('ShaderNodeUVMap');U.uv_map='UVMap';L(U.outputs[0],I.inputs[0]);return I
    V=n.new('ShaderNodeTexVoronoi');V.feature='DISTANCE_TO_EDGE';V.inputs['Scale'].default_value=420;L(A.outputs['Vector'],V.inputs['Vector'])
    W=n.new('ShaderNodeTexNoise');W.inputs['Scale'].default_value=130;W.inputs['Detail'].default_value=5;L(A.outputs['Vector'],W.inputs['Vector'])
    a=n.new('ShaderNodeMath');a.operation='MULTIPLY_ADD';L(V.outputs['Distance'],a.inputs[0]);a.inputs[1].default_value=1.3;L(W.outputs['Fac'],a.inputs[2])
    bp=n.new('ShaderNodeBump');bp.inputs['Strength'].default_value=.30;bp.inputs['Distance'].default_value=.0011;L(a.outputs[0],bp.inputs['Height'])
    old=b.inputs['Normal'].links[0].from_node;L(old.outputs[0],bp.inputs['Normal']);L(bp.outputs[0],b.inputs['Normal'])
    c=b.inputs['Base Color'].links[0].from_socket
    d=n.new('ShaderNodeMapRange');d.inputs[1].default_value=.38;d.inputs[2].default_value=.60;d.inputs[3].default_value=.34;d.inputs[4].default_value=0;L(W.outputs['Fac'],d.inputs[0])
    x=n.new('ShaderNodeMix');x.data_type='RGBA';L(d.outputs[0],x.inputs[0]);L(c,x.inputs[6]);x.inputs[7].default_value=(.085,.045,.028,1)
    N=tex('mpfb_fingernails.jpg');y=n.new('ShaderNodeMix');y.data_type='RGBA';L(N.outputs[0],y.inputs[0]);L(x.outputs[2],y.inputs[6]);y.inputs[7].default_value=(.42,.27,.20,1);
    # baked anatomy (handmap.py): tendons, veins, knuckle folds, nail dirt; neutral outside the hands
    import json as js_;cr=js_.load(open(G+'hand_crop.json'));U=n.new('ShaderNodeUVMap');U.uv_map='UVMap';mp=n.new('ShaderNodeMapping');mp.vector_type='TEXTURE';mp.inputs['Location'].default_value=(cr[0],cr[1],0);mp.inputs['Scale'].default_value=(cr[2],cr[2],1);L(U.outputs[0],mp.inputs[0])
    hh,hm=[n.new('ShaderNodeTexImage') for _ in(0,1)];hh.image=img(G+'hand_h.png');hm.image=img(G+'hand_m.png')
    for I in(hh,hm):I.extension='EXTEND';L(mp.outputs[0],I.inputs[0])
    S=n.new('ShaderNodeSeparateColor');L(hm.outputs[0],S.inputs[0]);cc=y.outputs[2]
    for o_,bc,k_ in((S.outputs[0],(.45,.12,.08),.75),(S.outputs[2],(.19,.16,.15),.50),(S.outputs[1],(.060,.036,.023),.95)):
        q=n.new('ShaderNodeMath');q.operation='MULTIPLY';q.inputs[1].default_value=k_;L(o_,q.inputs[0]);x=n.new('ShaderNodeMix');x.data_type='RGBA';L(q.outputs[0],x.inputs[0]);L(cc,x.inputs[6]);x.inputs[7].default_value=(*bc,1);cc=x.outputs[2]
    L(cc,b.inputs['Base Color'])
    b3=n.new('ShaderNodeBump');b3.inputs['Strength'].default_value=1;b3.inputs['Distance'].default_value=.0075;L(hh.outputs[0],b3.inputs['Height']);L(old.outputs[0],b3.inputs['Normal']);L(b3.outputs[0],bp.inputs['Normal'])
    # rain: wet patches and drops, dry skin between them
    R_=n.new('ShaderNodeTexNoise');R_.inputs['Scale'].default_value=38;R_.inputs['Detail'].default_value=5;L(A.outputs['Vector'],R_.inputs['Vector']);w=n.new('ShaderNodeMapRange');w.inputs[1].default_value=.47;w.inputs[2].default_value=.56;L(R_.outputs['Fac'],w.inputs[0])
    dr=n.new('ShaderNodeTexVoronoi');dr.inputs['Scale'].default_value=150;L(A.outputs['Vector'],dr.inputs['Vector']);dm=n.new('ShaderNodeMapRange');dm.inputs[1].default_value=.30;dm.inputs[2].default_value=.16;L(dr.outputs['Distance'],dm.inputs[0])
    mx=n.new('ShaderNodeMath');mx.operation='MAXIMUM';L(w.outputs[0],mx.inputs[0]);L(dm.outputs[0],mx.inputs[1])
    rr=n.new('ShaderNodeMix');L(mx.outputs[0],rr.inputs[0]);rr.inputs[2].default_value=.62;rr.inputs[3].default_value=.24;L(rr.outputs[0],b.inputs['Roughness']);cw=n.new('ShaderNodeMath');cw.operation='MULTIPLY';cw.inputs[1].default_value=.85;L(mx.outputs[0],cw.inputs[0]);L(cw.outputs[0],b.inputs['Coat Weight'])
def wear(m):
    """rust blooms and long scratches on the arm guard plates"""
    if m.get('worn'):return
    m['worn']=1;t=m.node_tree;n=t.nodes;L=t.links.new;b=n['Principled BSDF'];A=next(x for x in n if x.type=='ATTRIBUTE')
    def mix(sock,f,v):
        c=sock=='Base Color';x=n.new('ShaderNodeMix');i=b.inputs[sock]
        if c:x.data_type='RGBA'
        a,bb=(x.inputs[6],x.inputs[7]) if c else (x.inputs[2],x.inputs[3])
        if i.links:L(i.links[0].from_socket,a)
        else:a.default_value=i.default_value
        bb.default_value=v;L(f,x.inputs[0]);L(x.outputs[2] if c else x.outputs[0],i)
    N=n.new('ShaderNodeTexNoise');N.inputs['Scale'].default_value=24;N.inputs['Detail'].default_value=10;N.inputs['Roughness'].default_value=.72;L(A.outputs['Vector'],N.inputs['Vector'])
    r=n.new('ShaderNodeMapRange');r.inputs[1].default_value=.53;r.inputs[2].default_value=.63;r.inputs[4].default_value=.85;L(N.outputs['Fac'],r.inputs[0])
    mix('Base Color',r.outputs[0],(.105,.042,.018,1));mix('Roughness',r.outputs[0],.88);mix('Metallic',r.outputs[0],.1)
    f=None
    for rot,sc in(((.5,.3,.9),(420,9,420)),((1.3,.2,.1),(9,360,360))):
        mp=n.new('ShaderNodeMapping');mp.inputs['Rotation'].default_value=rot;mp.inputs['Scale'].default_value=sc;L(A.outputs['Vector'],mp.inputs[0]);S=n.new('ShaderNodeTexNoise');S.inputs['Scale'].default_value=1;S.inputs['Detail'].default_value=2;L(mp.outputs[0],S.inputs['Vector'])
        q=n.new('ShaderNodeMapRange');q.inputs[1].default_value=.70;q.inputs[2].default_value=.76;q.inputs[4].default_value=.8;L(S.outputs['Fac'],q.inputs[0])
        mix('Base Color',q.outputs[0],(.46,.45,.43,1));mix('Roughness',q.outputs[0],.30);mix('Metallic',q.outputs[0],1.)
def soldier(name,coat=(.17,.025,.018),helmet='li',face=True,maxw=0.,old=0.,only_arms=False,stud=(.50,.38,.18)):
    P=shape(old=old,maxw=maxw);A=armature(name,P);B=human;O=[]
    J=human.joints(P);W={}
    def wt(*bs):
        w=np.zeros(len(P))
        for b in bs:
            for v,x in B.WTS[b]:w[v]+=x
        return w
    lo=wt('lowerarm_l','lowerarm_r');up=wt('upperarm_l','upperarm_r');fing=[b for b in B.WTS if b[:4] in('hand','inde','midd','ring','pink','thum')];ha=wt(*fing)
    hd=wt('head','neck_01');legs=wt('calf_l','calf_r','foot_l','foot_r','ball_l','ball_r');z=P[:,2]
    c='%s_'%name;ck='%02x%02x%02x'%tuple(int(x*255) for x in coat)
    first=bpy.data.materials.get('skin') is None
    skin=M('skin',(.50,.30,.20),(.38,.205,.13),rough=(.38,.6),bump=.15,ns=22,sss=.12,grime=.25,dist=.0008,wet=.15)
    if first:skin_detail(skin)
    cloth=M('under'+ck,tuple(.35*x+.02 for x in coat),tex='weave.png',ts=.12,rough=(.7,.95),bump=.6,dist=.006,wet=.08,fab=FAB['linen'])
    trou=M('trousers',(.055,.05,.048),(.025,.022,.02),tex='weave.png',ts=.15,rough=(.7,.95),bump=.6,dist=.006,fab=FAB['hessian'],hem=.9)
    lea=M('leather',(.055,.032,.02),(.02,.012,.008),rough=(.35,.6),bump=.5,ns=28,dist=.002,wet=.2,fab=FAB['leather'],hem=.7)
    coatm=M('brig'+ck,coat,tex='studs.png',ts=.19,mc=stud,mr=.36,rough=(.75,.95),bump=.8,dist=.006,wet=.04,fab=FAB['linen'],hem=.82,grime=.20)
    lame=M('lames',(.03,.02,.015),tex='lames.png',ts=.17,mc=(.30,.29,.28),mr=.34,rough=(.6,.8),bump=1.,dist=.008,wet=.15)
    fc=np.array([0,P[:,1][hd>.9].min(),0]);eyez=J['head'][0][2]
    BTI=sorted({v for f,g_ in zip(B.BASE[2],B.BASE[4]) if g_=='helper-tights' for v in f})
    # hands
    O.append(part(c+'hands',P,['body'],A,0,keep=(ha+lo)>.5 if not only_arms else (ha+lo)>.5,mat=skin,sub=1 if not only_arms else 2))
    # sleeves + arm guards
    s=part(c+'sleeve',P,['helper-tights'],A,.013,keep=(lo+up)>.55,mat=cloth,smooth=3,sub=2);cyl(s,(0,0,0),(1,0,-.8),.06);folds(s,.006,16.,5,1.);O.append(s)
    for q in 'lr':
        a,b=J['lowerarm_'+q][0],J['hand_'+q][0];ax=(b-a)/np.linalg.norm(b-a);t=(P-a)@ax/np.linalg.norm(b-a)
        w=wt('lowerarm_'+q)
        # laminated arm guard: nine overlapping plates, two straps
        L=np.linalg.norm(b-a);ht=[i for i,g_ in zip(BTI,[0]*len(BTI)) if w[i]>.3];Q=P[ht];tq=(Q-a)@ax/L
        xa=np.cross(ax,[0,-1,0]);xa/=np.linalg.norm(xa);ya=np.cross(ax,xa);rad=lambda tt:np.median(np.linalg.norm((Q-a-np.outer(tq*L,ax)),axis=1)[np.argsort(abs(tq-tt))[:26]])
        gs=np.linspace(.26,.99,10);rr=np.array([rad(x) for x in gs]);rr=np.convolve(np.r_[rr[0],rr,rr[-1]],[.25,.5,.25],'valid');R_=[];nA=40
        ang=np.linspace(0,2*np.pi,nA,endpoint=False)
        vp=lambda tt,r_,k:a+ax*tt*L+(xa*np.cos(k)*1.06+ya*np.sin(k)*.94)*r_
        for i in range(9):
            r0,r1=np.interp([gs[i],gs[i+1]],gs,rr)+.0115;e0,e1=gs[i],gs[i+1]
            for tt,r_ in((e0,r0-.0025),(e0+.0035,r0+.0020),(e1-.0125,r1+.0052),(e1-.0055,r1+.0058),(e1-.0040,r1-.0025)):R_.append([vp(tt,r_,k) for k in ang])
        V,F=loft(R_,True,False)
        pl=M('plate',(.20,.195,.185),(.085,.072,.060),rough=(.34,.62),metal=1.,bump=.6,ns=38,grime=.45,dist=.0012);wear(pl);lip=M('plate_lip',(.42,.41,.39),(.22,.20,.18),rough=(.34,.52),metal=1.,bump=.3,ns=60,grime=.25,dist=.0006);gap=M('plate_gap',(.012,.010,.008),(.006,.005,.004),rough=(.85,.95),bump=0,grime=0)
        g=mesh(c+'guard_'+q,V,F,pl);g.data.materials.append(lip);g.data.materials.append(gap)
        g.data.polygons.foreach_set('material_index',[{0:2,1:0,2:1,3:2,4:2}[(n_//nA)%5] for n_ in range(len(F))])
        sh_=g.data.attributes.new('sharp_edge','BOOLEAN','EDGE');sh_.data.foreach_set('value',[e.vertices[0]//nA==e.vertices[1]//nA for e in g.data.edges])
        Vr=[];Fr=[]
        for i in range(9):
            tt=gs[i]*.45+gs[i+1]*.55;r_=np.interp(tt,gs,rr)+.0115+.0038
            for k in np.linspace(0,2*np.pi,7,endpoint=False)+.25:
                o_=vp(tt,r_,k);nn=vp(tt,r_+1,k)-o_;nn/=np.linalg.norm(nn);tx=ax;ty=np.cross(nn,tx);rg=[[o_+nn*h_+(tx*np.cos(w_)+ty*np.sin(w_))*p_ for w_ in np.linspace(0,2*np.pi,8,endpoint=False)] for p_,h_ in((.0030,0),(.0027,.0014),(.0014,.0024))];v_,f_=loft(rg);n0=len(Vr);Vr+=v_;Fr+=[tuple(x+n0 for x in y) for y in f_]
        rv=mesh(c+'rivet_'+q,Vr,Fr,lip);bone_parent(rv,A,'lowerarm_'+q);O.append(rv)
        bone_parent(g,A,'lowerarm_'+q);O.append(g)
        for tt in(.40,.82):
            r_=np.interp(tt,gs,rr)+.0185;st=[[a+ax*(tt*L+d_)+(xa*np.cos(k)*1.06+ya*np.sin(k)*.94)*(r_+h_) for k in ang] for d_,h_ in((-.008,-.003),(-.0075,.001),(.0075,.001),(.008,-.003))];V,F=loft(st,True,False);g=mesh(c+'strap%d_'%(tt*100)+q,V,F,lea);bone_parent(g,A,'lowerarm_'+q);O.append(g)
    if only_arms:return A,O,P
    if face or helmet:
        O.append(part(c+'head',P,['body'],A,0,keep=(hd>.5),mat=skin,sub=1))
        for q in 'lr':
            e=[v for f,g in zip(B.BASE[2],B.BASE[4]) if g==f'helper-{q}-eye' for v in f];ce=P[sorted(set(e))].mean(0);fr=P[sorted(set(e))][:,1].min()
            em=bpy.data.materials.get('eye') or bpy.data.materials.new('eye');em.use_nodes=True;pb=em.node_tree.nodes['Principled BSDF'];pb.inputs['Base Color'].default_value=(.42,.38,.35,1);pb.inputs['Roughness'].default_value=.08
            ir=bpy.data.materials.get('iris') or bpy.data.materials.new('iris');ir.use_nodes=True;pb=ir.node_tree.nodes['Principled BSDF'];pb.inputs['Base Color'].default_value=(.012,.007,.004,1);pb.inputs['Roughness'].default_value=.05
            eo=part(c+'eye_'+q,P,[f'helper-{q}-eye'],A,0,mat=em,sub=1);eo.data.materials.append(ir)
            for p in eo.data.polygons:
                k=np.mean([np.linalg.norm(np.array(eo.data.vertices[i].co)[[0,2]]-ce[[0,2]]) for i in p.vertices]);y=np.mean([eo.data.vertices[i].co.y for i in p.vertices])
                if k<.0072 and y<ce[1]:p.material_index=1
            O.append(eo)
        # cloth mask over nose and mouth
        nose=P[(hd>.9)][:,2];hb=P[(hd>.9)];fz=np.array(J['head'][0]);eyel=np.mean([P[v,2] for f,g in zip(B.BASE[2],B.BASE[4]) if g=='helper-l-eye' for v in f])
        ms=part(c+'mask',P,['body'],A,.007,keep=(hd>.6)&(z<eyel-.017)&(z>eyel-.27)&(P[:,1]<J['neck_01'][0][1]+.05),mat=cloth,smooth=4,sub=2,thick=.003);cyl(ms);folds(ms,.0035,26.,2,1.);O.append(ms)
    O.append(part(c+'trousers',P,['helper-tights'],A,.014,keep=(z<1.0)&(ha+lo+up<.2),mat=trou,smooth=3));cyl(O[-1],R=.15)
    O.append(part(c+'boots',P,['helper-tights'],A,.018,keep=(z<.42)&(legs>.5),mat=lea,smooth=2));cyl(O[-1])
    t=part(c+'coat',P,['helper-tights'],A,.034,keep=(z>.86)&(lo<.35),mat=coatm,smooth=7,sub=2,thick=.006);cyl(t,R=.17);folds(t,.007,9.,3,1.);O.append(t)
    # open at front and back: each half rides its own trailing bone
    for q,sg in(('l',1),('r',-1)):
        k=part(c+'skirt_'+q,P,['helper-skirt'],A,lambda p:.045+.05*np.clip((1.0-p[:,2])/.6,0,1)+.006*(sg>0),keep=(z>.36)&(z<1.0)&(P[:,0]*sg>-.02),mat=coatm,smooth=3,sub=2,thick=.006)
        cyl(k,R=.2);folds(k,.020,9.,sg);k.vertex_groups.clear();gp=k.vertex_groups.new(name='pelvis');gq=k.vertex_groups.new(name='skirt_'+q)
        for v in k.data.vertices:
            u=float(np.clip((.98-v.co.z)/.24,0,1));u=u*u*(3-2*u);gp.add([v.index],1-u,'REPLACE');gq.add([v.index],u,'REPLACE')
        O.append(k)
    for q,sg in(('l',1),('r',-1)):
        a,b=J['upperarm_'+q][0],J['lowerarm_'+q][0];ax=(b-a)/np.linalg.norm(b-a);tt=(P-a)@ax/np.linalg.norm(b-a)
        g=part(c+'pauldron_'+q,P,['helper-tights'],A,.058,keep=(wt('upperarm_'+q)+wt('clavicle_'+q)>.35)&(tt>-.30)&(tt<.66)&((P-a)[:,2]*.7+(P-a)[:,0]*sg*.7>-.035),mat=lame,smooth=5,sub=2,thick=.007);cyl(g,a,b,.08);O.append(g)
    b=part(c+'belt',P,['helper-tights'],A,.047,keep=(z>.955)&(z<1.06)&(lo+up<.1),mat=lea,smooth=7,sub=2,thick=.007);cyl(b);O.append(b)
    # helmet, sized on the skull
    hv=P[sorted({v for f,g in zip(B.BASE[2],B.BASE[4]) if g=='body' for v in f})];hv=hv[hv[:,2]>1.55];ce=(hv.min(0)+hv.max(0))/2;top=hv[:,2].max();r=max(np.ptp(hv[:,0]),np.ptp(hv[:,1]))/2+.012;sx=.90;zb=top-.078
    iron=M('helm',(.17,.165,.16),(.07,.062,.055),rough=(.28,.5),metal=1.,bump=.35,ns=18,grime=.35,dist=.002,wet=.15);brass=M('brass',(.50,.33,.13),(.20,.13,.05),rough=(.3,.55),metal=1.,bump=.3,ns=40,grime=.3)
    dome=[(r*np.cos(a),.0+.135*np.sin(a)**.92) for a in np.linspace(0,np.pi/2*.97,14)];ribs=lambda a,z:1+.012*np.abs(np.cos(4*a))
    H=[]
    if helmet=='li':H.append(lathe(c+'helm',[(r+.105,-.045),(r+.10,-.040),(r+.05,-.012),(r+.004,.004)]+dome+[(.012,.137),(.008,.165),(.001,.175)],iron,48,sx=sx,mod=ribs))
    else:
        H.append(lathe(c+'helm',[(r+.006,-.03),(r+.006,0)]+[(x,zz*1.35) for x,zz in dome]+[(.014,.185),(.010,.25),(.001,.26)],iron,48,sx=sx,mod=ribs))
        H.append(lathe(c+'band',[(r+.008,-.03),(r+.012,-.028),(r+.012,.0),(r+.008,.004)],brass,48,sx=sx))
        n_=17;V=[];vm=M('visor',(.16,.16,.17),(.07,.07,.075),rough=(.55,.8),metal=1.,bump=.4,grime=.3)
        for i in range(n_):
            t=(i/(n_-1)-.5)*1.5;w_=.024*(1-(abs(t)/.75)**2.5)+.002;cs=np.array([np.sin(t),-np.cos(t)]);V+=[(cs[0]*r*.99,cs[1]*r*.99,-.006),(cs[0]*(r+w_),cs[1]*(r+w_),-.016)]
        H.append(mesh(c+'visor',V,[(2*i,2*i+2,2*i+3,2*i+1) for i in range(n_-1)],vm,False));H[-1].modifiers.new('s','SOLIDIFY').thickness=.003
    red=M('redhair',(.35,.02,.015),(.12,.008,.006),rough=(.6,.8),bump=0,grime=.2)
    H.append(tuft(c+'plume',(0,0,.17 if helmet=='li' else .25),.13,red,90,down=(0,.55,-.6),spread=.03))
    av=lathe(c+'aventail',[(r+.012,-.02),(r+.02,-.08),(r+.045,-.155),(r+.085,-.215)],coatm,40,.80,2*np.pi-.80,sx=sx+.03);av.modifiers.new('s','SOLIDIFY').thickness=.007;H.append(av)
    for o in H:shift(o,(ce[0],ce[1],zb));bone_parent(o,A,'head');O.append(o)
    return A,O,P
