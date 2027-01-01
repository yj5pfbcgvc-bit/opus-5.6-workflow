import bpy,numpy as np
from mathutils import Matrix
from assets import *
from tex import fbm
rng=np.random.default_rng(3)
def box(V,F,c,s,R=None):
    k=len(V);c=np.array(c);
    for z in(-1,1):
        for y in(-1,1):
            for x in(-1,1):
                p=np.array([x,y,z])*np.array(s)/2
                V.append(c+(R@p if R is not None else p))
    F+=[(k,k+2,k+3,k+1),(k+4,k+5,k+7,k+6),(k,k+1,k+5,k+4),(k+2,k+6,k+7,k+3),(k,k+4,k+6,k+2),(k+1,k+3,k+7,k+5)]
def rock(V,F,c,s,R):
    from scipy.spatial import ConvexHull
    p=rng.normal(size=(15,3));p/=np.linalg.norm(p,axis=1,keepdims=True);p*=rng.uniform(.32,.56,(15,1));p=p*np.array([1,rng.uniform(.6,1),rng.uniform(.45,.8)])*s@R.T;h=ConvexHull(p);k=len(V);V+=[np.array(c)+q for q in p]
    ce=p.mean(0)
    for a,b,d in h.simplices:
        n=np.cross(p[b]-p[a],p[d]-p[a]);F.append((k+a,k+b,k+d) if n@(p[a]-ce)>0 else (k+a,k+d,k+b))
def height(x,y):
    H=height.h;n=H.shape[0];u=((x/16)%1)*n;v=((y/16)%1)*n
    h=H[v.astype(int)%n,u.astype(int)%n]
    return (h-.52)*.34+.035*np.sin(x*3.1+np.sin(y*.5)*.8)*np.exp(-(x/1.8)**2)+.05*np.clip((np.abs(x)-2.6)/2,0,1)
height.h=fbm(1024,9,3,21)
def ground():
    xs=np.concatenate([np.linspace(-30,-6,40,endpoint=False),np.linspace(-6,6,300,endpoint=False),np.linspace(6,30,41)]);ys=np.concatenate([np.linspace(-6,16,520,endpoint=False),np.linspace(16,70,160)])
    X_,Y=np.meshgrid(xs,ys);Z=height(X_,Y);n=len(xs);V=np.stack([X_,Y,Z],-1).reshape(-1,3);i=np.arange(len(V)).reshape(X_.shape)
    F=np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],-1).reshape(-1,4)
    m=M('mud',(.95,.78,.64),(.50,.40,.33),rough=(.35,1.),bump=1.,uv='obj',ns=2.2,scan='brown_mud_02',ts=1.9,grime=0,dist=.05,wet=.35)
    # wet rim: darker and smoother towards the water line
    n=m.node_tree.nodes;L=m.node_tree.links.new;b=n['Principled BSDF'];geo=n.new('ShaderNodeNewGeometry');sp=n.new('ShaderNodeSeparateXYZ');L(geo.outputs['Position'],sp.inputs[0]);mr=n.new('ShaderNodeMapRange');mr.inputs[1].default_value=-.03;mr.inputs[2].default_value=.045;mr.inputs[3].default_value=1;mr.inputs[4].default_value=0;L(sp.outputs[2],mr.inputs[0])
    c=b.inputs['Base Color'].links[0].from_socket;r=b.inputs['Roughness'].links[0].from_socket
    x=n.new('ShaderNodeMix');x.data_type='RGBA';x.blend_type='MULTIPLY';L(mr.outputs[0],x.inputs[0]);L(c,x.inputs[6]);x.inputs[7].default_value=(.30,.27,.25,1);L(x.outputs[2],b.inputs['Base Color'])
    y=n.new('ShaderNodeMix');L(mr.outputs[0],y.inputs[0]);L(r,y.inputs[2]);y.inputs[3].default_value=.16;L(y.outputs[0],b.inputs['Roughness']);b.inputs['Coat Weight'].default_value=.18
    mesh('ground',V,F,m,rest=False)
    w=bpy.data.materials.new('water');w.use_nodes=True;b=w.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(.018,.014,.010,1);b.inputs['Roughness'].default_value=.04;b.inputs['Specular IOR Level'].default_value=.6
    n=w.node_tree.nodes;N=n.new('ShaderNodeTexNoise');N.noise_dimensions='4D';N.inputs['Scale'].default_value=16;N.inputs['Detail'].default_value=3
    tc=n.new('ShaderNodeTexCoord');w.node_tree.links.new(tc.outputs['Object'],N.inputs['Vector'])
    d=N.inputs['W'].driver_add('default_value').driver;d.expression='frame*0.09'
    L=w.node_tree.links.new
    def mth(op,a,b=None,c=None):
        q=n.new('ShaderNodeMath');q.operation=op
        for i,v in enumerate((a,b,c)):
            if v is None:continue
            if isinstance(v,(int,float)):q.inputs[i].default_value=v
            else:L(v,q.inputs[i])
        return q.outputs[0]
    hs=mth('MULTIPLY',N.outputs['Fac'],.5)
    for sc,sh in((5.5,.0),(8.,.37)):  # rain rings
        vo=n.new('ShaderNodeTexVoronoi');vo.voronoi_dimensions='2D';vo.inputs['Scale'].default_value=sc;L(tc.outputs['Object'],vo.inputs['Vector']);sc_=n.new('ShaderNodeSeparateColor');L(vo.outputs['Color'],sc_.inputs[0])
        fr=n.new('ShaderNodeValue');fr.outputs[0].driver_add('default_value').driver.expression=f'frame*0.075+{sh}'
        t=mth('FRACT',mth('ADD',sc_.outputs[0],fr.outputs[0]));dd=mth('SUBTRACT',vo.outputs['Distance'],mth('MULTIPLY',t,.42));g=mth('EXPONENT',mth('MULTIPLY',mth('MULTIPLY',dd,dd),-900.));hs=mth('ADD',hs,mth('MULTIPLY',g,mth('MULTIPLY',mth('SUBTRACT',1.,t),.9)))
    bp=n.new('ShaderNodeBump');bp.inputs['Strength'].default_value=.45;bp.inputs['Distance'].default_value=.008;L(hs,bp.inputs['Height']);w.node_tree.links.new(bp.outputs[0],b.inputs['Normal'])
    mesh('puddles',[(-30,-6,-.028),(30,-6,-.028),(30,70,-.028),(-30,70,-.028)],[(0,1,2,3)],w,False,False)
def roof(name,cx,cy,w,d,z,h,mat,axis='y',hip=0.):
    """tiled pitched roof with upturned eaves; ridge along `axis`"""
    per=.24;nu=int(w/per)*8;nv=26;V=[];F=[]
    for side in(1,-1):
        k=len(V);u=np.linspace(-w/2,w/2,nu+1);t=np.linspace(0,1,nv)
        for tt in t:
            rowstep=(tt*9%1)*.03
            out=side*(d/2)*tt;zz=z+h*(1-tt)**1.35+rowstep*-.6
            for uu in u:
                e=abs(uu)/(w/2);ph=(uu/per)%1;tile=.05*np.sqrt(max(0,1-((ph-.5)/.24)**2)) if abs(ph-.5)<.24 else -.012
                q=(out,uu*(1-hip*(1-tt)));zz2=zz+tile+.22*e**6*tt**2
                V.append((cx+q[0],cy+q[1],zz2) if axis=='y' else (cx+q[1],cy+q[0],zz2))
        n=nu+1
        for i in range(nv-1):
            for j in range(nu):F.append((k+i*n+j,k+i*n+j+1,k+(i+1)*n+j+1,k+(i+1)*n+j))
    o=mesh(name,V,F,mat);bV=[];bF=[]
    # eaves: round end tiles on the crests, pointed drip tiles in the valleys
    eV=[];eF=[]
    for side in(1,-1):
        for c_ in range(int(w/per)+1):
            for ph,dr in((.5,0),(0.,1)):
                uu=-w/2+(c_+ph)*per
                if abs(uu)>w/2:continue
                e=abs(uu)/(w/2);zz=z+.22*e**6-.0048+(.012 if not dr else -.03);ou=side*(d/2+.006)
                pr=[(.056*np.cos(k),.056*np.sin(k)) for k in np.linspace(0,2*np.pi,10,endpoint=False)] if not dr else [(-.062,.02),(-.062,-.012),(-.036,-.036),(0,-.062),(.036,-.036),(.062,-.012),(.062,.02)]
                k=len(eV);m_=len(pr)
                for th in(-.012,.012):
                    for a_,b_ in pr:q=(ou+side*th,uu+a_);eV.append((cx+q[0],cy+q[1],zz+b_) if axis=='y' else (cx+q[1],cy+q[0],zz+b_))
                f0=tuple(range(k,k+m_));f1=tuple(range(k+m_,k+2*m_));eF+=[f0,f1[::-1]]+[(k+j,k+m_+j,k+m_+(j+1)%m_,k+(j+1)%m_) for j in range(m_)]
    mesh(name+'_eave',eV,eF,M('eavetile',(.050,.052,.055),(.020,.022,.023),rough=(.55,.85),uv='obj',ns=9,bump=.5,grime=0,dist=.01),False)
    if axis=='y':box(bV,bF,(cx,cy,z+h+.06),(.22,w*(1-hip)+.1,.26))
    else:box(bV,bF,(cx,cy,z+h+.06),(w*(1-hip)+.1,.22,.26))
    mesh(name+'_ridge',bV,bF,mat,False);return o
def house(i,x,y,w=6.,d=4.4,h=2.7,burnt=False):
    wall=M('plaster',(.72,.72,.74),(.36,.36,.37),rough=(.9,1.),uv='obj',ns=1.7,bump=.9,grime=.95,dist=.03,scan='rough_plaster_broken',ts=2.3)
    wood=M('timber',(.62,.50,.42),(.28,.22,.18),scan='medieval_wood',ts=1.15,uv='obj',rough=(.8,1.),bump=.9,grime=.6,dist=.015,wet=.1)
    tile=M('tile',(.085,.088,.092),(.03,.033,.034),rough=(.35,.75),uv='rest',ns=3.5,bump=.7,grime=0,dist=.01,wet=.35)
    brick=M('brick',(.86,.90,.96),(.46,.49,.54),rough=(.8,1.),uv='obj',ns=1.3,bump=1.,grime=.75,dist=.03,wet=.06,scan='castle_brick_07',ts=2.5,sat=.10,val=.80)   # grey Ming brick out of a red scan
    s=1 if x<0 else -1;fx=x+s*d/2  # face towards the street
    full=i%3==1;hb=h if full else .96   # some houses are brick to the eaves, the rest have a plastered upper wall
    V=[];F=[];box(V,F,(x,y,h/2),(d,w,h));box(V,F,(x,y,h+.16),(d-.04,w-.04,.36));mesh(f'h{i}_w',V,F,brick if full else wall,False)
    st=w/4;door=int(rng.integers(0,4));yd=y-w/2+st*(door+.5)
    V=[];F=[]   # brick base with a dressed stone cap, open at the door
    for a,b in((y-w/2-.06,yd-st*.44),(yd+st*.44,y+w/2+.06)):
        if b-a>.05:box(V,F,(fx+s*.02,(a+b)/2,.48),(.20,b-a,.96))
    for q in(-1,1):box(V,F,(x,y+q*(w/2+.02),.48),(d+.1,.14,.96))
    mesh(f'h{i}_b',V,F,brick,False)
    V=[];F=[]
    for a,b in((y-w/2-.08,yd-st*.44),(yd+st*.44,y+w/2+.08)):
        if b-a>.05:box(V,F,(fx+s*.03,(a+b)/2,.995),(.27,b-a,.075))
    box(V,F,(fx+s*.16,yd,.07),(.42,st*.92,.15))   # door step
    mesh(f'h{i}_s',V,F,M('stone',(.17,.165,.155),(.075,.072,.068),rough=(.6,.9),uv='obj',ns=.9,bump=.9,grime=.4,dist=.05,wet=.2),False)
    V=[];F=[]
    for yy in np.linspace(-w/2,w/2,5):box(V,F,(fx+s*.05,y+yy,h/2),(.2,.2,h))
    box(V,F,(fx+s*.06,y,h-.12),(.13,w,.18));iv=[];iF=[];dv=[];dF=[]
    for k in range(4):
        yc=y-w/2+st*(k+.5)
        if k==door:
            for q in(-.5,.5):   # two leaves of upright planks, nailed battens, iron ring
                for a in(-.33,0,.33):box(V,F,(fx+s*(.085+.008*((a>0)-(a<0))),yc+q*st*.41+a*st*.385,1.13),(.05,st*.125,1.98))
                for zz in(.45,1.75):box(V,F,(fx+s*.125,yc+q*st*.41,zz),(.04,st*.38,.10))
                for zz in(.45,1.75):
                    for a in(-.35,-.02,.31):box(iv,iF,(fx+s*.15,yc+q*st*.41+a*st*.38,zz),(.02,.035,.035))
                rg=[(fx+s*.155,yc+q*.11+.045*np.cos(k),1.12+.055*np.sin(k)) for k in np.linspace(0,2*np.pi,11)]
                for a,b in zip(rg[:-1],rg[1:]):box(iv,iF,(np.array(a)+b)/2,(.014,.026,.026))
            box(V,F,(fx+s*.10,yc,2.17),(.15,st*.9,.12))
        else:
            # upright-bar window: only vertical bars in a heavy frame, dark room behind
            z0,z1=1.14,h-.34;box(dv,dF,(fx+s*.008,yc,(z0+z1)/2),(.02,st*.70,z1-z0))
            for zz in(z0,z1):box(V,F,(fx+s*.07,yc,zz),(.13,st*.78,.09))
            for q in(-.37,.37):box(V,F,(fx+s*.07,yc+q*st,(z0+z1)/2),(.13,.08,z1-z0+.09))
            for a in np.linspace(-.315,.315,10):box(V,F,(fx+s*.07,yc+a*st,(z0+z1)/2),(.045,.045,z1-z0))
    for yy in np.linspace(-w/2,w/2,9):box(V,F,(fx+s*.36,y+yy,h-.08),(.8,.1,.12))
    mesh(f'h{i}_t',V,F,wood,False);mesh(f'h{i}_i',iv,iF,M('doorIron',(.10,.085,.07),(.05,.03,.02),rough=(.5,.8),metal=1.,bump=.3,uv='obj',ns=20,grime=.2),False);mesh(f'h{i}_d',dv,dF,M('darkroom',(.012,.011,.010),(.006,.005,.005),rough=(.9,1.),bump=0,uv='obj',grime=0),False)
    roof(f'h{i}_r',x,y,w+1.,d+2.2,h+.0,1.75,tile)
def logs(name,segs,mat):
    V=[];F=[]
    for a,b,r in segs:
        a=np.array(a,float);b=np.array(b,float);z=b-a;z/=np.linalg.norm(z);x=np.cross(z,[.3,.9,.1]);x/=np.linalg.norm(x);y=np.cross(z,x);R=[]
        for t,k in((0,1),(.3,1.05),(.86,.95),(1,.12)):R.append([a+(b-a)*t+(x*np.cos(q)+y*np.sin(q))*r*k for q in np.linspace(0,2*np.pi,10,endpoint=False)])
        v,f=loft(R);n=len(V);V+=v;F+=[tuple(i+n for i in q) for q in f]
    return mesh(name,V,F,mat)
def card_mat(k):
    p=X+f'plants/plant_{k:02d}.png';m=bpy.data.materials.new(f'plant{k}');m.use_nodes=True;n=m.node_tree.nodes;I=n.new('ShaderNodeTexImage');I.image=img(p,False);b=n['Principled BSDF'];b.inputs['Roughness'].default_value=.6
    hs=n.new('ShaderNodeHueSaturation');hs.inputs['Value'].default_value=.55;hs.inputs['Saturation'].default_value=.8;L=m.node_tree.links.new;L(I.outputs[0],hs.inputs['Color']);L(hs.outputs[0],b.inputs['Base Color']);L(I.outputs[1],b.inputs['Alpha'])
    return m,I.image.size[0]/I.image.size[1]
def cards(name,k,pts):
    m,asp=card_mat(k);V=[];F=[]
    for x,y,h in pts:
        z=float(height(np.array(x),np.array(y)))-.02;a0=rng.uniform(0,3)
        for a in(a0,a0+1.1,a0+2.2):
            d=np.array([np.cos(a),np.sin(a)])*h*asp/2;l=rng.normal(0,.12,2)*h;n=len(V)
            V+=[(x-d[0],y-d[1],z),(x+d[0],y+d[1],z),(x+d[0]+l[0],y+d[1]+l[1],z+h),(x-d[0]+l[0],y-d[1]+l[1],z+h)];F.append((n,n+1,n+2,n+3))
    o=mesh(name,V,F,m,False,False);uv=o.data.uv_layers.new(name='UVMap')
    for p in o.data.polygons:
        for l,q in zip(p.loop_indices,((0,0),(1,0),(1,1),(0,1))):uv.data[l].uv=q
    return o
def banner(name,x,y,H,col,text=None):
    wood=M('shaft',(.16,.075,.04),(.06,.03,.02),rough=(.35,.6),bump=.3,ns=25,grime=.3,wet=.2)
    logs(name+'_pole',[((x,y,-.1),(x+.05,y,H),.035)],wood)
    nx,nz=26,36;w,h=1.05,1.9;V=[];F=[]
    for j in range(nz+1):
        for i in range(nx+1):
            tear=.12*max(0,np.sin(j*1.9)+np.sin(j*.7))*(i==nx);V.append((x+.05+(i/nx)*w-tear,y,H-.15-h*j/nz))
    for j in range(nz):
        for i in range(nx):a=j*(nx+1)+i;F.append((a,a+1,a+nx+2,a+nx+1))
    m=M('ban%02x'%int(col[0]*255),col,rough=(.7,.95),uv='rest',ns=5,bump=.2,grime=.5)
    o=mesh(name,V,F,m);uv=o.data.uv_layers.new(name='UVMap')
    g=o.vertex_groups.new(name='free')
    for i in range(len(V)):g.add([i],((i%(nx+1))/nx)**.8,'REPLACE')
    for sp,wd,ht,xx in((.05,.34,.11,1),(.035,.6,.13,0)):
        wv=o.modifiers.new('w','WAVE');wv.use_normal=True;wv.use_x=True;wv.use_y=bool(1-xx);wv.height=ht;wv.width=wd;wv.narrowness=2.2/wd*.6;wv.speed=sp;wv.time_offset=-400;wv.start_position_x=x-1;wv.start_position_y=y;wv.vertex_group='free';wv.lifetime=0
    return o
def light(name,p,e,c,r=.5,typ='POINT',rot=None,size=3,flick=0.):
    d=bpy.data.lights.new(name,typ);o=bpy.data.objects.new(name,d);bpy.context.scene.collection.objects.link(o);o.location=p;d.energy=e;d.color=c
    if typ=='POINT':d.shadow_soft_size=r
    if typ=='AREA':d.size=size
    if rot:o.rotation_euler=rot
    if flick:
        dr=d.driver_add('energy').driver;dr.expression=f'{e}*(1+{flick}*(sin(frame*.61+{p[0]})*.5+sin(frame*1.37)*.3+sin(frame*2.9)*.2))'
    return o
def build():
    ground()
    for i,(x,y,w,d,h) in enumerate([(-6.6,2.5,6.2,4.6,2.7),(-7.0,10.2,7.,4.8,3.0),(-6.8,18.8,7.4,4.8,2.8),(6.9,1.0,6.4,4.6,2.8),(7.2,9.0,6.8,5,2.9),(6.9,24.,8,4.8,3.),(-7.4,28,7,5,3.)]):house(i,x,y,w,d,h)
    stone=M('stone',(.17,.165,.155),(.075,.072,.068),rough=(.6,.9),uv='obj',ns=.9,bump=.9,grime=.4,dist=.05,wet=.2);tile=bpy.data.materials['tile'];wood=bpy.data.materials['timber']
    # gate tower in the fog
    V=[];F=[];gy=46
    box(V,F,(-14,gy,3.6),(22.6,6,7.2));box(V,F,(14,gy,3.6),(22.6,6,7.2));box(V,F,(0,gy,5.9),(6,6,2.6))
    for x in np.arange(-25,25.1,1.5):box(V,F,(x,gy-2.8,7.65),(.85,.45,1.0))
    mesh('gate',V,F,stone,False)
    V=[];F=[]
    for x in np.linspace(-6.5,6.5,7):
        for y in(-1.6,1.6):box(V,F,(x,gy+y,9.3),(.42,.42,3.8))
    box(V,F,(0,gy,9.2),(12.4,2.6,3.6));mesh('tower',V,F,wood,False)
    roof('tr1',0,gy,17,7.6,10.8,2.2,tile,'x',.25);roof('tr2',0,gy,13.5,5.6,13.6,2.6,tile,'x',.3)
    V=[];F=[];box(V,F,(0,gy,12.9),(10,2.4,2.2));mesh('tower2',V,F,wood,False)
    # chevaux-de-frise
    for i,(x,y,a) in enumerate([(-2.9,7.4,.35),(3.1,13.5,-.3),(-3.2,16.5,.1)]):
        S=[];c,s=np.cos(a),np.sin(a);r=lambda u,v,z:(x+c*u-s*v,y+s*u+c*v,z)
        S.append((r(-1.4,0,.55),r(1.4,0,.55),.075))
        for k,u in enumerate(np.linspace(-1.2,1.2,9)):
            q=1 if k%2 else -1;S.append((r(u,-.75*q,-.05),r(u,.72*q,1.22),.035))
        logs(f'horse{i}',S,wood)
    # charred beams under every fire, embers in the cracks
    ch_=M('char',(.022,.018,.016),(.008,.007,.007),rough=(.55,.9),uv='obj',ns=5,bump=1.,grime=0,dist=.02);n=ch_.node_tree.nodes;L=ch_.node_tree.links.new;b=n['Principled BSDF']
    tc=n.new('ShaderNodeTexCoord');nz=n.new('ShaderNodeTexNoise');nz.inputs['Scale'].default_value=7;nz.inputs['Detail'].default_value=5;L(tc.outputs['Object'],nz.inputs['Vector'])
    mr=n.new('ShaderNodeMapRange');mr.inputs[1].default_value=.56;mr.inputs[2].default_value=.68;mr.inputs[4].default_value=7.;L(nz.outputs['Fac'],mr.inputs[0]);b.inputs['Emission Color'].default_value=(1,.17,.025,1);L(mr.outputs[0],b.inputs['Emission Strength'])
    rf=np.random.default_rng(8)
    for i,(x,y,wd) in enumerate(((-3.45,13.7,1.1),(-3.0,14.3,.8),(3.9,18.3,1.5),(3.1,18.7,.9),(-3.2,32,3.2))):
        z0=float(height(np.array(x),np.array(y)));S=[];k_=wd/1.1
        for q in range(13 if wd<2 else 20):
            a=rf.uniform(-.5,.5)+(np.pi if q%2 else 0);l=rf.uniform(.5,1.05)*min(k_,1.9);c=np.array([x+rf.normal(0,.36*wd),y+rf.normal(0,.2)]);dx,dy=np.cos(a)*l*.5,np.sin(a)*l*.5;zc=z0+rf.uniform(.03,.30)*min(k_,1.8);tl=rf.uniform(-.1,.34)*min(k_,1.8)
            S.append(((c[0]-dx,c[1]-dy,zc),(c[0]+dx,c[1]+dy,zc+tl),rf.uniform(.035,.085)*min(k_,1.7)))
        logs(f'burn{i}',S,ch_)
    # arrows and broken shafts stuck in the mud
    S=[]
    for _ in range(46):
        x=rng.normal(0,2.4);y=rng.uniform(1,24);l=rng.uniform(.45,.75);dx,dy=rng.normal(0,.22,2)
        if abs(x)<.55 and y<8:x+=1.2
        S.append(((x,y,-.05),(x+dx,y+dy-.12,l),.0048))
    logs('arrows',S,M('shaft',(.16,.075,.04),(.06,.03,.02),rough=(.35,.6),bump=.3,ns=25,grime=.3,wet=.2))
    fe=M('feather',(.45,.43,.40),(.2,.19,.18),rough=(.8,.9),grime=.2);V=[];F=[]
    for a,b,r in S:
        a=np.array(a);b=np.array(b);z=(b-a)/np.linalg.norm(b-a)
        for q in range(3):
            o=np.array([np.cos(q*2.1),np.sin(q*2.1),0]);n=len(V);V+=[b-z*.17,b-z*.02,b-z*.03+o*.017,b-z*.14+o*.017];F.append((n,n+1,n+2,n+3))
    mesh('fletch',V,F,fe,False)
    # rubble, planks
    V=[];F=[]
    for _ in range(170):
        x=rng.choice([-1,1])*rng.uniform(1.6,4.6);y=rng.uniform(0,26);s=rng.uniform(.04,.2);q=np.linalg.qr(rng.normal(size=(3,3)))[0];rock(V,F,(x,y,float(height(np.array(x),np.array(y)))+s*.12),s*1.15,q)
    o=mesh('rubble',V,F,stone,False);bv=o.modifiers.new('b','BEVEL');bv.width=.006;bv.segments=1
    V=[];F=[]
    for _ in range(34):
        x=rng.choice([-1,1])*rng.uniform(1.8,4.4);y=rng.uniform(1,22);a=rng.uniform(0,3.1);q=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1.]]);t=rng.normal(0,.1);q=q@np.array([[1,0,0],[0,np.cos(t),-np.sin(t)],[0,np.sin(t),np.cos(t)]]);box(V,F,(x,y,.07),(rng.uniform(.08,.2),rng.uniform(.6,2.2),.035),q)
    mesh('planks',V,F,wood,False)
    # vegetation
    P=lambda n,lo,hi,h0,h1:[(rng.choice([-1,1])*rng.uniform(lo,hi),rng.uniform(-1,34),rng.uniform(h0,h1)) for _ in range(n)]
    cards('grassA',36,P(150,2.2,4.6,.25,.65));cards('grassB',37,P(70,2.3,4.6,.35,.8));cards('bushA',6,P(14,3.4,4.8,.8,1.8));cards('bushB',38,P(16,3.2,4.8,.8,2.1))
    from bpy_extras.io_utils import axis_conversion
    pre=set(bpy.data.objects);bpy.ops.wm.obj_import(filepath=X+'bamboo/Bamboo 01.obj');B=[o for o in bpy.data.objects if o not in pre];b=B[0]
    bpy.context.view_layer.objects.active=b;bpy.ops.object.select_all(action='DESELECT');b.select_set(True);bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    H=b.dimensions.z;print('bamboo',b.dimensions[:])
    m=bpy.data.materials.new('bam');m.use_nodes=True;n=m.node_tree.nodes;I=n.new('ShaderNodeTexImage');I.image=img(X+'bamboo/diffuse.tga',False);p=n['Principled BSDF'];hs=n.new('ShaderNodeHueSaturation');hs.inputs['Value'].default_value=.45;hs.inputs['Saturation'].default_value=.6;L=m.node_tree.links.new;L(I.outputs[0],hs.inputs['Color']);L(hs.outputs[0],p.inputs['Base Color']);L(I.outputs[1],p.inputs['Alpha']);p.inputs['Roughness'].default_value=.75
    b.data.materials.clear();b.data.materials.append(m)
    k=0
    for (x,y,n_) in [(-4.4,6.4,4),(4.4,5.0,4),(-4.5,14.6,5),(4.5,14.8,7),(5.5,17.,6),(-4.6,23.6,5),(4.3,-1.,2)]:
        for _ in range(n_):
            o=bpy.data.objects.new(f'bamboo{k}',b.data);k+=1;bpy.context.scene.collection.objects.link(o);s=rng.uniform(3.2,6.)/H;o.scale=(s,s,s*1.1);o.location=(x+rng.normal(0,.45),y+rng.normal(0,.8),-.05);o.rotation_euler=(rng.normal(0,.05),rng.normal(0,.05),rng.uniform(0,6.28))
    b.location=(0,-60,0)
    # Poly Haven props against the walls
    rp=np.random.default_rng(4)
    def prop(k,at):
        old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=f'/home/user/work/ph/{k}/{k}_1k.gltf');new=[o for o in bpy.data.objects if o not in old]
        for i,(x,y,tilt) in enumerate(at):
            e=bpy.data.objects.new(f'prop_{k}{i}',None);bpy.context.scene.collection.objects.link(e);e.location=(x,y,float(height(np.array(x),np.array(y)))-.01);e.rotation_euler=(np.radians(tilt),0,rp.uniform(0,6.28))
            if tilt:e.location.z+=.25
            for o in new:
                q=o if i==0 else o.copy()
                if i:bpy.context.scene.collection.objects.link(q)
                if o.parent is None or o.parent not in new:q.parent=e
    prop('wicker_basket_01',[(-3.0,4.4,0),(3.35,7.9,0)]);prop('ceramic_vase_02',[(3.3,5.5,0)])
    # plain nailed plank boxes, no handles or clasps
    for i,(x,y,a_,k_) in enumerate(((3.9,7.3,.25,1.),(-3.6,10.4,-.4,.85),(-3.5,5.6,.5,1.1))):
        V=[];F=[];q=np.array([[np.cos(a_),-np.sin(a_),0],[np.sin(a_),np.cos(a_),0],[0,0,1.]]);c0=np.array([x,y,float(height(np.array(x),np.array(y)))-.02]);w,d,h=.50*k_,.80*k_,.44*k_
        B_=lambda c,s:box(V,F,c0+q@np.array(c,float),s,q)
        B_((0,0,h/2),(w-.05,d-.05,h-.04))
        for j in range(3):
            z=h*(j+.5)/3
            for g in(-1,1):B_((g*(w/2-.012),0,z),(.024,d,h/3-.012));B_((0,g*(d/2-.012),z),(w-.05,.024,h/3-.012))
        for j in range(4):B_((w*(j-1.5)/4,0,h+.012),(w/4-.010,d+.03,.024))
        for g in(-1,1):
            for e_ in(-1,1):B_((g*(w/2+.012),e_*d*.36,h/2),(.026,.06,h))
        mesh(f'box{i}',V,F,wood,False)
    banner('banA',-2.6,12.6,4.3,(.30,.02,.015));banner('banB',2.7,20.,5.,(.30,.02,.015));banner('banC',-1.9,30.,5.5,(.02,.02,.024))
    # light: cold overcast dusk + burning houses behind the enemies
    w=bpy.data.worlds.new('w');bpy.context.scene.world=w;w.use_nodes=True;n=w.node_tree.nodes;L=w.node_tree.links.new;e=n.new('ShaderNodeTexEnvironment');e.image=bpy.data.images.load(X+'hdri/forest.exr')
    bg=n['Background'];g=n.new('ShaderNodeTexGradient');tc=n.new('ShaderNodeTexCoord');sp=n.new('ShaderNodeSeparateXYZ');L(tc.outputs['Generated'],sp.inputs[0]);r=n.new('ShaderNodeValToRGB');mm=n.new('ShaderNodeMapRange');mm.inputs[1].default_value=-.2;mm.inputs[2].default_value=1;L(sp.outputs[2],mm.inputs[0]);L(mm.outputs[0],r.inputs[0])
    r.color_ramp.elements[0].color=(.02,.02,.022,1);r.color_ramp.elements[1].color=(.42,.52,.66,1);q=r.color_ramp.elements.new(.18);q.color=(.34,.38,.44,1)
    nz=n.new('ShaderNodeTexNoise');nz.inputs['Scale'].default_value=2.2;nz.inputs['Detail'].default_value=5;L(tc.outputs['Generated'],nz.inputs['Vector']);mx=n.new('ShaderNodeMix');mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=.9;L(r.outputs[0],mx.inputs[6]);c2=n.new('ShaderNodeValToRGB');c2.color_ramp.elements[0].position=.3;c2.color_ramp.elements[0].color=(.35,.35,.36,1);c2.color_ramp.elements[1].position=.7;c2.color_ramp.elements[1].color=(1.6,1.6,1.6,1);L(nz.outputs['Fac'],c2.inputs[0]);L(c2.outputs[0],mx.inputs[7]);L(mx.outputs[2],bg.inputs[0]);bg.inputs[1].default_value=.55
    light('fireL',(-3.5,13.6,2.1),330,(1,.42,.12),1.1,flick=.35);light('fireR',(3.9,18.2,2.3),620,(1,.40,.11),.9,flick=.35);light('fireFar',(-3,33,3),2600,(1,.42,.13),1.5,flick=.25)
    light('fireNearR',(4.0,3.4,2.2),70,(1,.45,.16),.5,flick=.4)
    light('fill',(.5,-3.5,3.2),330,(.70,.80,1),typ='AREA',rot=(1.3,0,0),size=4)
    light('sky',(0,24,16),4200,(.62,.76,1),typ='AREA',rot=(-.75,0,0),size=12).visible_glossy=False
