import sys;sys.path.insert(0,'/home/user/work/src')
import bpy,numpy as np,assets as a,env,choreo as ch,json
from rig import *
from mathutils import Matrix
def setm(o,m):o.matrix_world=Matrix(m.tolist())
def clone(n,arm,obs):
    A=arm.copy();A.data=arm.data;A.name=n;A.animation_data_clear();bpy.context.scene.collection.objects.link(A)
    for o in obs:
        c=o.copy();bpy.context.scene.collection.objects.link(c);c.parent=A
        for m in c.modifiers:
            if m.type=='ARMATURE':m.object=A
    return A
def blade_seg(W,kind):return ap(W,np.array([0,0,.1])),ap(W,np.array([0,-.02,1.0 if kind!='spear' else 1.45]))
def closest(p1,q1,p2,q2):
    best=None
    for s in np.linspace(0,1,41):
        for t in np.linspace(0,1,41):
            x=p1+(q1-p1)*s;y=p2+(q2-p2)*t;d=np.linalg.norm(x-y)
            if best is None or d<best[0]:best=(d,x,y,s,t)
    return best
def build(static_only=False):
    bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene;S.render.fps=24;S.frame_start=1;S.frame_end=ch.END
    a.M('timber',(.13,.085,.055),(.04,.026,.018),tex='wood.png',ts=1.2,uv='obj',rough=(.6,.9),bump=.9,grime=.6,dist=.008,wet=.1)
    env.build()
    Fr=range(1,ch.END+1);info={'sparks':[],'blood':[]}
    cu=[ch.cam(f,False) for f in Fr];cs=[ch.cam(f) for f in Fr]
    PW=[cu[i]@ch.SW(f) for i,f in enumerate(Fr)]
    for i,f in enumerate(Fr):  # strain while the blades are locked
        if 135<=f<=162:PW[i]=PW[i]@T(np.array([np.sin(f*2.3),np.sin(f*3.1),np.cos(f*1.9)])*.0035)
    en={'A':ch.A,'B':ch.B,'C':ch.C};kind={'A':'spear','B':'sabre','C':'sabre'};EW={}
    for k,e in en.items():EW[k]=[T(e.pos(f))@e.W(f) for f in Fr]
    for f,k,w in((61.5,'A',5.),(134,'B',0)):
        i=int(round(f))-1;d,x,y,s,t=closest(*blade_seg(PW[i],'s'),*blade_seg(EW[k][i],kind[k]));off=x-y
        print('contact',f,k,'gap %.3f'%d,'blade %.2f enemy %.2f'%(s,t),'at',x.round(2),off.round(3));info['sparks'].append([f,x.tolist()])
        for j,g in enumerate(Fr):
            if k=='A':c=np.exp(-((g-f)/7.)**2)
            else:c=np.clip((g-124)/10,0,1)*np.clip((170-g)/8,0,1);c=c*c*(3-2*c)
            oo=off
            if k=='B' and f<=g<=162:
                _,x2,y2,_,_=closest(*blade_seg(PW[j],'s'),*blade_seg(EW[k][j],kind[k]));oo=x2-y2
            EW[k][j]=T(oo*c)@EW[k][j]
    for f,k,h in ch.HITS:
        i=f-1;p=en[k].pos(f)+[0,0,h];b=blade_seg(PW[i],'s');d,x,y,s,t=closest(*b,p-[0,0,.25],p+[0,0,.25]);print('hit',f,k,'dist to torso axis %.3f'%d,'blade %.2f'%s,'tip',b[1].round(2),'body',p.round(2));info['blood'].append([f,(p*.6+x*.4+np.array([0,-.12,0])).tolist()])
    # player
    red=(.24,.03,.02)
    pa,po,_=a.soldier('Player',coat=red,only_arms=True);pb=Body(pa)
    psw=a.sabre('PlayerSabre');bake_obj(psw,PW)
    ey=np.array([0,-.10,1.60])
    for i,f in enumerate(Fr):
        m=cu[i];yaw=np.arctan2(-m[0,1],m[1,1]);g=np.linalg.inv(m)@PW[i];reach=max(0,g[1,3]-.40)
        R=R4(rot((0,0,1),yaw+np.pi)@eul(-np.degrees(np.arcsin(m[2,1]))*.5,0,0))
        root=T(m[:3,3])@R@T(np.array([0,.09-reach*.8,-.05]))@T(-ey);I=np.eye(4)
        rgt=m[:3,0];up=np.array([0,0,1.]);
        D=pb.solve(root,(np.zeros(3),np.eye(3)),np.eye(3),np.eye(3),{},{'r':pb.hand('r',PW[i],0,.75),'l':pb.hand('l',PW[i],-.20,.75)},{'l':-rgt*.75-up,'r':rgt*.75-up},{'l':root,'r':root},{'l':m[:3,1],'r':m[:3,1]})
        pb.key(D)
    pb.bake(1)
    # enemies
    sold={'A':a.soldier('SpearA',coat=(.045,.055,.085),helmet='li',stud=(.42,.40,.36)),'B':a.soldier('SabreB',coat=(.20,.025,.018),helmet='gao',maxw=.35),'C':a.soldier('ShieldC',coat=(.055,.05,.045),helmet='li',maxw=.15,stud=(.42,.33,.18))}
    wp={'A':a.spear('Spear'),'B':a.sabre('SabreEnemyB',L=.92,handle=.34,curve=.08,width=.04),'C':a.sabre('SabreEnemyC',L=.78,handle=.2,curve=.09,width=.042)};sh=a.shield('Shield')
    for k,e in en.items():
        arm=sold[k][0];b=Body(arm);ft=Feet();SW_=[];SH=[];rel=None
        lie=Pose6((0,*e.lie))(0)
        for i,f in enumerate(Fr):
            root=T(e.pos(f));vel=(e.pos(f+1)-e.pos(f-1))/2;lf=float(e.leg(f)[0]);dr=float(e.drop(f)[0])
            fp=ft(root,vel);feet={}
            sp=np.linalg.norm(vel);bob=np.array([0,0,.03*np.sin(f*.75)*min(sp/.08,1)])
            for q,(p,y,pi) in fp.items():
                r0=b.h['ball_'+q]*[1,1,0];M=T(p)@R4(y@eul(pi,0,{'l':14,'r':-14}[q]))@T(-np.r_[b.h['foot_'+q][:2],0])
                def fk(D,q=q,M=M,lf=lf):
                    t=D['pelvis']@at(b.h['thigh_'+q],eul(-18 if q=='l' else -34,8 if q=='l' else -8,0))@T([0,.05,.10 if q=='l' else .2]);X=blend(M,t,lf);c=ap(X,b.h['foot_'+q])
                    if c[2]<.085:X=T([0,0,(.085-c[2])*lf])@X
                    return X
                feet[q]=fk if lf>0 else M
            W=EW[k][i]
            if dr>0:
                if rel is None:rel=EW[k][i-1].copy();rf=f
                W=blend(rel,lie,ease(np.clip((f-rf)/15.,0,1),'i'))
            SW_.append(W);hs={}
            for q in 'lr':
                if k=='C' and q=='l':
                    Ws=T(e.pos(f))@e.S(f)
                    u=np.clip((f-300)/18.,0,1);Ws=blend(Ws,Pose6((0,*e.slie))(0),ease(u,'i'));SH.append(Ws);G=T(e.pos(f))@e.S(f);G=b.hand('l',G@R4(rot((0,1,0),np.pi/2))@T([0,-.07,0]),0,.9);k2=np.clip((f-300)/8.,0,1)
                else:G=b.hand(q,EW[k][i] if rel is None else rel,0 if q=='r' else e.rear,.6);k2=dr
                def hd(D,q=q,G=G,k2=k2):
                    if k2<=0:return G
                    s=1 if q=='l' else -1
                    t=D['spine_03']@at(b.h['upperarm_'+q],eul(-25,s*-8,0))@T([s*-.02,-.05,.08]);X=blend(G,t,k2);c=ap(X,b.h['hand_'+q])
                    g_=float(lf);zt=max(c[2],.07)*(1-g_)+np.clip(c[2],.07,.13)*g_;X=T([0,0,(zt-c[2])*k2])@X
                    return X
                hs[q]=hd
            fw=np.array([0,-1.,0]);dn=np.array([0,.35,-1.])
            D=b.solve(root,(e.pel(f)+bob,eul(*e.rot(f))),eul(*e.spine(f)),eul(*e.head(f)),{},hs,{'l':np.array([.75,0,0])+dn,'r':np.array([-.75,0,0])+dn},feet,{'l':fw+[.25,0,.0],'r':fw+[-.25,0,0]},curl=1-.55*dr)
            b.key(D)
        b.bake(1);bake_obj(wp[k],SW_)
        if k=='C':bake_obj(sh,SH)
        for w in([wp[k],sh] if k=='C' else [wp[k]]):w['owner']=k
    # the dead and the ones still coming
    def pose_static(n,src,pos,yaw,pel,rt,sp,hd):
        A=clone(n,sold[src][0],sold[src][1]);b=Body(A);root=T(pos)@R4(rot((0,0,1),np.radians(yaw)))
        def fk(D,q):
            X=D['pelvis']@at(b.h['thigh_'+q],eul(-20 if q=='l' else -40,10 if q=='l' else -4,0))@T([0,.05,.12]);c=ap(X,b.h['foot_'+q]);return T([0,0,max(0,.085-c[2])])@X
        def h(D,q):
            s=1 if q=='l' else -1;X=D['spine_03']@at(b.h['upperarm_'+q],eul(-20,s*-15,0));c=ap(X,b.h['hand_'+q]);return T([0,0,np.clip(c[2],.07,.13)-c[2]])@X
        V=np.array
        D=b.solve(root,(V(pel,float),eul(*rt)),eul(*sp),eul(*hd),{},{q:(lambda D,q=q:h(D,q)) for q in 'lr'},{'l':V([1,.3,-.4]),'r':V([-1,.3,-.4])},{q:(lambda D,q=q:fk(D,q)) for q in 'lr'},{'l':V([.2,-1,.6]),'r':V([-.2,-1,.6])},curl=.4)
        b.key(D);b.bake(1)
        # freeze: the fallen never move, so they cost nothing per frame
        bpy.context.scene.frame_set(1);dg=bpy.context.evaluated_depsgraph_get();new=[]
        for o in [o for o in bpy.data.objects if o.parent==A]:
            for m in o.modifiers:
                if m.type=='SUBSURF':m.levels=1
        dg=bpy.context.evaluated_depsgraph_get()
        for o in [o for o in bpy.data.objects if o.parent==A]:
            me=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg);q=bpy.data.objects.new(n+'_'+o.name,me);bpy.context.scene.collection.objects.link(q);q.matrix_world=o.evaluated_get(dg).matrix_world.copy();bpy.data.objects.remove(o)
        bpy.data.objects.remove(A)
    pose_static('Dead1','C',(-1.75,2.9,0),70,(0,0,-.79),(-82,0,0),(-6,8,0),(-10,25,0))
    pose_static('Dead2','A',(1.8,7.2,0),-40,(0,0,-.77),(80,0,0),(8,0,0),(-20,0,30))
    pose_static('Dead3','B',(-1.5,9.8,0),160,(0,0,-.79),(-80,10,0),(0,0,0),(0,30,0))
    # late arrivals, silhouettes only
    for n,src,x,y0,y1,w in(('Far1','A',-1.0,40,15.5,'Spear'),('Far2','B',1.3,42,17.,'SabreEnemyB'),('Far3','A',.2,46,19.,'Spear'),('Far4','C',-2.1,47,20.5,'SabreEnemyC'),('Far5','A',2.2,49,22.,'Spear')):
        A=clone(n,sold[src][0],sold[src][1]);b=Body(A);ft=Feet();pt=Track((230,(x,y0,0)),(352,(x*.8,y1,0),'l'),(372,(x*.8,y1-1.6,0),'l'));L=[]
        wo=bpy.data.objects[w].copy();wo.animation_data_clear();wo.name=n+'_w';bpy.context.scene.collection.objects.link(wo)
        WK=Pose6((0,(-.14,-.34,1.12),(.05 if x>0 else -.05,-.35 if w=='Spear' else -.2,.95),(0,-1,-.3)))
        for i,f in enumerate(Fr):
            root=T(pt(f));vel=(pt(f+1)-pt(f-1))/2;fp=ft(root,vel);feet={q:T(p)@R4(y@eul(pi,0,0))@T(-np.r_[b.h['foot_'+q][:2],0]) for q,(p,y,pi) in fp.items()};W=root@WK(0)@R4(rot((1,0,0),.06*np.sin(f*.4+x)));L.append(W)
            D=b.solve(root,(np.array([0,0,-.08+.03*np.sin(f*.75+x)]),eul(10,0,0)),eul(14,0,3*np.sin(f*.37+x)),eul(-20,0,0),{},{'r':b.hand('r',W,0,.6),'l':b.hand('l',W,-.5 if w=='Spear' else -.16,.6)},{'l':np.array([.7,.3,-1]),'r':np.array([-.7,.3,-1])},feet,{'l':np.array([.2,-1,0]),'r':np.array([-.2,-1,0])});b.key(D)
        b.bake(1);bake_obj(wo,L)
    def window(obs,a,b):
        for o in obs:
            o.animation_data_create()
            if not o.animation_data.action:
                ac=bpy.data.actions.new(o.name+'_vis');o.animation_data.action=ac;fc=curves(o,ac)
            else:
                ac=o.animation_data.action;fc=ac.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves
            for path in('hide_render','hide_viewport'):
                c=fc.new(path);
                for f,val in((1,a>1),(a,False),(b,True)):k=c.keyframe_points.insert(f,float(val));k.interpolation='CONSTANT'
    kids=lambda n:[o for o in bpy.data.objects if o.parent and o.parent.name==n]
    window(kids('ShieldC')+[wp['C'],sh],206,999)
    for n in('Far1','Far2','Far3','Far4','Far5'):
        for o in kids(n):
            for m in o.modifiers:
                if m.type=='SUBSURF':m.render_levels=0
        window(kids(n)+[bpy.data.objects[n+'_w']],238,999)
    c=bpy.data.objects.new('FPCamera',bpy.data.cameras.new('FPCamera'));S.collection.objects.link(c);S.camera=c;c.data.lens=20;c.data.sensor_width=36;c.data.clip_start=.03;c.data.clip_end=200
    q=R4(np.array([[1,0,0],[0,0,-1],[0,1,0]],float));bake_obj(c,[m@q for m in cs])
    c.data.dof.use_dof=True;c.data.dof.aperture_fstop=3.2;fd=ch.Track((1,4.),(50,2.4),(110,2.),(128,1.6),(165,1.5),(200,2.),(230,3.),(262,1.4),(300,2.),(345,4.))
    act=c.data;act.animation_data_create();ac=bpy.data.actions.new('foc');act.animation_data.action=ac;sl=ac.slots.new(id_type='CAMERA',name='c');act.animation_data.action_slot=sl;fc=ac.layers.new('L').strips.new(type='KEYFRAME').channelbag(sl,ensure=True).fcurves;put(fc,'dof.focus_distance',0,[float(fd(f)[0]) for f in Fr])
    info['cam']=[m.tolist() for m in cs];info['lens']=20/36;json.dump(info,open('/home/user/work/gen/info.json','w'))
def settings(w=1280,h=720,spp=24,mb=True):
    S=bpy.context.scene;S.render.engine='CYCLES';c=S.cycles;c.device='CPU';c.samples=spp;c.use_adaptive_sampling=True;c.adaptive_threshold=.05;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_prefilter='FAST'
    c.max_bounces=3;c.diffuse_bounces=1;c.glossy_bounces=2;c.transmission_bounces=2;c.transparent_max_bounces=24;c.caustics_reflective=False;c.caustics_refractive=False;c.sample_clamp_indirect=4
    S.render.resolution_x=w;S.render.resolution_y=h;S.render.use_motion_blur=mb;S.render.motion_blur_shutter=.5;S.render.use_persistent_data=True
    v=S.view_layers[0];v.use_pass_mist=True;S.world.mist_settings.start=0;S.world.mist_settings.depth=60;S.world.mist_settings.falloff='LINEAR'
    S.render.image_settings.media_type='MULTI_LAYER_IMAGE';S.render.image_settings.file_format='OPEN_EXR_MULTILAYER';S.render.image_settings.color_depth='16';S.render.image_settings.exr_codec='DWAA'
