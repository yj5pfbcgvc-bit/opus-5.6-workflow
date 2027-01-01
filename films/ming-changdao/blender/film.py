import sys;sys.path.insert(0,'/home/user/work/src')
import bpy,numpy as np,assets as a,env,choreo as ch,json
from rig import *
from mathutils import Matrix,Vector
import os
from mocap import Clip
from scipy.spatial.transform import Rotation as Ro_
TIP=1.05
USE_MOCAP=os.environ.get('MOCAP','1')=='1'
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
    a.M('timber',(.62,.50,.42),(.28,.22,.18),scan='medieval_wood',ts=1.15,uv='obj',rough=(.8,1.),bump=.9,grime=.6,dist=.015,wet=.1)
    env.build()
    Fr=range(1,ch.END+1);info={'sparks':[],'blood':[],'wound':{},'wound_rest':{'A':[.13,-.16,1.43],'B':[.06,-.26,1.36],'C':[.10,-.24,1.36]}}
    cu=[ch.cam(f,False) for f in Fr];cs=[ch.cam(f) for f in Fr]
    PW=[cu[i]@ch.SW(f) for i,f in enumerate(Fr)]
    for i,f in enumerate(Fr):  # strain while the blades are locked
        if 135<=f<=147:PW[i]=PW[i]@T(np.array([np.sin(f*2.3),np.sin(f*3.1),np.cos(f*1.9)])*.0035)
    wpv=json.load(open('/home/user/work/gen/wound_prev.json'))['wound']
    for k,mode,a0,a1,b0,b1,par in ch.LOCK:
        for f in range(a0,b1+1):
            i=f-1;u=min(np.clip((f-a0)/(a1-a0),0,1),np.clip((b1-f)/(b1-b0),0,1));u=u*u*(3-2*u);P=np.array(wpv[k][i])-np.array([0,.075 if mode=='cut' else 0,0]);W=PW[i]
            if mode=='cut':PW[i]=T((P-ap(W,np.array([0,.012,par])))*u)@W
            else:
                dp=float(par(f)[0]);h_=W[:3,3];d_=unit(P-h_);z_=W[:3,2];ax=np.cross(z_,d_);an=np.arcsin(np.clip(np.linalg.norm(ax),0,1));R_=Ro_.from_rotvec(unit(ax)*an*u).as_matrix() if an>1e-5 else np.eye(3)
                W2=W.copy();W2[:3,:3]=R_@W[:3,:3];tgt=P-W2[:3,2]*(TIP-dp);W2[:3,3]=h_*(1-u)+tgt*u;PW[i]=W2
    en={'A':ch.A,'B':ch.B,'C':ch.C};kind={'A':'spear','B':'sabre','C':'sabre'};EW={}
    for k,e in en.items():EW[k]=[T(e.pos(f))@e.W(f) for f in Fr]
    for f,k,w in((61.5,'A',5.),(134,'B',0)):
        i=int(round(f))-1;d,x,y,s,t=closest(*blade_seg(PW[i],'s'),*blade_seg(EW[k][i],kind[k]));off=x-y
        print('contact',f,k,'gap %.3f'%d,'blade %.2f enemy %.2f'%(s,t),'at',x.round(2),off.round(3));info['sparks'].append([f,x.tolist()])
        for j,g in enumerate(Fr):
            if k=='A':c=np.exp(-((g-f)/7.)**2)
            else:c=np.clip((g-124)/10,0,1)*np.clip((155-g)/6,0,1);c=c*c*(3-2*c)
            oo=off
            if k=='B' and f<=g<=149:
                _,x2,y2,_,_=closest(*blade_seg(PW[j],'s'),*blade_seg(EW[k][j],kind[k]));oo=x2-y2
            EW[k][j]=T(oo*c)@EW[k][j]
    for f,k,h in ch.HITS:
        i=f-1;p=en[k].pos(f)+[0,0,h];b=blade_seg(PW[i],'s');d,x,y,s,t=closest(*b,p-[0,0,.2],p+[0,0,.2]);print('hit',f,k,'dist to torso axis %.3f'%d,'blade %.2f'%s,'tip',b[1].round(2),'body',p.round(2));info['blood'].append([f,(p*.6+x*.4+np.array([0,-.12,0])).tolist()])
    # player
    red=(.24,.03,.02)
    pa,po,_=a.soldier('Player',coat=red,only_arms=True);pb=Body(pa)
    psw=a.sabre('PlayerSabre',handle=.50);bake_obj(psw,PW)
    ey=np.array([0,-.10,1.60])
    for i,f in enumerate(Fr):
        m=cu[i];yaw=np.arctan2(-m[0,1],m[1,1]);g=np.linalg.inv(m)@PW[i];reach=max(0,g[1,3]-.40)
        R=R4(rot((0,0,1),yaw+np.pi)@eul(-np.degrees(np.arcsin(m[2,1]))*.5,0,0))
        root=T(m[:3,3])@R@T(np.array([0,.09-reach*.8,-.05]))@T(-ey);I=np.eye(4)
        rgt=m[:3,0];up=np.array([0,0,1.]);
        D=pb.solve(root,(np.zeros(3),np.eye(3)),np.eye(3),np.eye(3),{},{'r':pb.hand('r',PW[i],0,.75),'l':pb.hand('l',PW[i],-.31,.75)},{'l':-rgt*.75-up,'r':rgt*.75-up},{'l':root,'r':root},{'l':m[:3,1],'r':m[:3,1]})
        pb.key(D)
    pb.bake(1)
    # enemies
    sold={'A':a.soldier('SpearA',coat=(.045,.055,.085),helmet='li',stud=(.42,.40,.36)),'B':a.soldier('SabreB',coat=(.20,.025,.018),helmet='gao',maxw=.35),'C':a.soldier('ShieldC',coat=(.055,.05,.045),helmet='li',maxw=.15,stud=(.42,.33,.18))}
    wp={'A':a.spear('Spear'),'B':a.sabre('SabreEnemyB',L=.92,handle=.34,curve=.08,width=.04),'C':a.sabre('SabreEnemyC',L=.78,handle=.2,curve=.09,width=.042)};sh=a.shield('Shield')
    for k,e in en.items():
        arm=sold[k][0];b=Body(arm);ft=Feet();SW_=[];SH=[];rel=None
        lie=Pose6((0,*e.lie))(0);mocs=[(t_,Clip(f"/home/user/work/mc/{t_['clip']}.bvh",yaw=t_['yaw'],mirror=t_.get('mirror',False))) for t_ in (getattr(e,'moc',[]) if USE_MOCAP else [])]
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
            t0,sd,hc,h3,h2,hp,hsft,hkn=e.hit;P_=lambda d,**q:ch.pulse(f,t0+d,**q);kn=float(e.kneel(f)[0]);lm=float(e.limp(f)[0])
            dv=lambda v_,g:tuple(np.array(v_)*g)
            from scipy.spatial.transform import Rotation as Ro
            th=Ro.from_rotvec(Ro.from_matrix(eul(*e.spine(f))).as_rotvec()/3).as_matrix()
            spn=[th@eul(*dv(h2,P_(3))),th@eul(*dv(np.array(h2)*.5+np.array(h3)*.5,P_(2))),th@eul(*dv(h3,P_(1)))]
            clv={sd:eul(*dv(hc,P_(-1,rise=2.5)))}
            pe=e.pel(f)+np.array(hsft)*P_(4)+np.array([0,0,-hkn*P_(6,hold=2.,fall=5.)]);rt=eul(*(e.rot(f)+np.array(hp)*P_(5)))
            if kn>0:
                for q in 'lr':
                    s_=1 if q=='l' else -1
                    def kf(D,q=q,s_=s_,M0=feet[q]):
                        base=M0(D) if callable(M0) else M0
                        pc=ap(D['pelvis'],b.h['pelvis']);K=T([pc[0]+s_*(.15),pc[1]+.34+(.05 if q=='l' else 0),.10])@R4(eul(72,0,s_*10))@T(-b.h['foot_'+q]);lf_=float(e.leg(f)[0])
                        return blend(K,base,lf_) if lf_>0 else blend(base,K,kn)
                    feet[q]=kf
            knv={'l':np.array([0,-1.,0])+[.25,0,.0],'r':np.array([0,-1.,0])+[-.25,0,0]};hdr=eul(*e.head(f));pe=pe+bob;dpel=np.zeros(3);mw=0.;mq=None
            for t_,cl in mocs:
                sm=lambda a,b_:(lambda u:u*u*(3-2*u))(float(np.clip((f-a)/(b_-a),0,1)));w_=sm(*t_['win'])*(1-(sm(*t_['wout']) if t_['wout'] else 0))*t_.get('w',1.)
                if w_<=0:continue
                q_=cl.pose(b,t_['c0']+(f-t_['f0'])*t_['speed']);rb=lambda X,Y:blend(R4(X),R4(Y),w_)[:3,:3]
                ws=w_*t_.get('spw',1.);rs=lambda X,Y:blend(R4(X),R4(Y),ws)[:3,:3];spn=[rs(x,y) for x,y in zip(spn,q_['spine'])];hdr=blend(R4(hdr),R4(q_['head']),ws*t_.get('hdw',1.))[:3,:3] if 'hdw' not in t_ else blend(R4(hdr),R4(blend(np.eye(4),R4(q_['head']),t_['hdw'])[:3,:3]),ws)[:3,:3]
                if t_['part']=='torso':rt=rb(rt,q_['pel'][1]);continue
                hp_=b.h['pelvis'];fa=t_.get('fa',t_['f0']);s0=cl.pose(b,t_['c0']+(fa-t_['f0'])*t_['speed'])['pel'][0]+hp_;an=e.pos(fa);Pm=T([an[0]-s0[0],an[1]-s0[1],0])
                zs=0.
                if 'sink' in t_:
                    a_,b_,am=t_['sink'];u=np.clip((f-a_)/(b_-a_),0,1);zs=-am*u*u+(.022*np.sin(np.pi*np.clip((f-b_)/5.,0,1)))
                pj=ap(Pm,q_['pel'][0]+hp_)+[0,0,zs];old=root[:3,3]+hp_+pe;new=old*(1-w_)+pj*w_
                pe=new-root[:3,3]-hp_;dpel=new-old;rt=rb(rt,q_['pel'][1]);mw=w_;mq=q_
                for q in 'lr':
                    fj=b.h['foot_'+q];M1=Pm@q_['feet'][q]@T(fj);M1[2,3]=max(M1[2,3]+zs,.06)
                    def mf(D,M0=feet[q],M1=M1,fj=fj,w_=w_):
                        X=M0(D) if callable(M0) else M0;return blend(X@T(fj),M1,w_)@T(-fj)
                    feet[q]=mf;knv[q]=knv[q]*(1-w_)+q_['knee'][q]*w_
            if rel is None:EW[k][i]=T(dpel)@EW[k][i]
            W=EW[k][i]
            if dr>0 and rel is None:rel=EW[k][i-1].copy();rf=f
            hs={}
            for q in 'lr':
                if k=='C' and q=='l':
                    Ws=T(e.pos(f))@e.S(f)
                    u=np.clip((f-e.shield_off)/16.,0,1);Ws=blend(Ws,Pose6((0,*e.slie))(0),ease(u,'i'));SH.append(Ws);G=T(e.pos(f))@e.S(f);G=b.hand('l',G@R4(rot((0,1,0),np.pi/2))@T([0,.0,0]),0,.9);k2=np.clip((f-e.shield_off)/7.,0,1)
                else:G=b.hand(q,EW[k][i] if rel is None else rel,0 if q=='r' else e.rear,.6);k2=lm
                def hd(D,q=q,G=G,k2=k2):
                    if k2<=0:return G
                    s=1 if q=='l' else -1
                    Sh=ap(D['clavicle_'+q],b.h['upperarm_'+q]);w_=b.h['hand_'+q];lg=float(e.leg(f)[0]);sw_=.05*np.sin(f*.5+s);t=T(Sh+np.array([s*(.09+.26*lg),-.10+sw_-.12*lg,-.46]))@R4(eul(-12,s*40,0))@T(-w_);
                    if mq is not None:
                        v_=mq['wrist'][q];sg=unit(v_+[0,0,-.12]);a_=np.array([0,0,-1.]);t1=T(Sh+v_)@R4(Ro.align_vectors([sg],[a_])[0].as_matrix()@eul(-12,s*40,0))@T(-w_);t=blend(t@T(w_),t1@T(w_),mw)@T(-w_)
                    X=blend(G,t,ease(k2,'s'));c=ap(X,b.h['hand_'+q])
                    g_=float(lf);zt=max(c[2],.07)*(1-g_)+np.clip(c[2],.07,.13)*g_;X=T([0,0,(zt-c[2])*k2])@X
                    return X
                hs[q]=hd
            fw=np.array([0,-1.,0]);dn=np.array([0,.35,-1.])
            D=b.solve(root,(pe,rt),spn,hdr,clv,hs,{'l':np.array([.75,0,0])+dn,'r':np.array([-.75,0,0])+dn},feet,knv,curl=1-.55*lm)
            if rel is not None:
                # the weapon stays in the dying hand for five frames, then falls
                if f-rf<5:W=D['hand_r']@np.linalg.inv(b.hand('r',rel,0,.6))@rel;loose=W
                else:
                    u=min((f-rf-4)/11.,1);W=blend(loose,lie,u);z0=loose[2,3];W[2,3]=max(lie[2,3],z0-(z0-lie[2,3])*min(u*1.25,1)**2)
            SW_.append(W)
            if k=='B' and 130<=f<=184:
                hc=ap(D['head'],b.h['head']+np.array([0,-.02,.09]));dst=[np.linalg.norm(ap(D['hand_'+q],b.g[q][4])-hc) for q in 'rl'];mn=min(globals().get('HD',(9,0)),(min(dst),f));globals()['HD']=mn
                if f in(134,140,146,150,158):print('hands-head',f,np.round(dst,2))
            if k in info['wound_rest']:info['wound'].setdefault(k,[]).append(ap(D['spine_03'],np.array(info['wound_rest'][k])).tolist())
            b.key(D)
        b.bake(1);bake_obj(wp[k],SW_)
        if k=='C':bake_obj(sh,SH)
        for w in([wp[k],sh] if k=='C' else [wp[k]]):w['owner']=k
    # the cloth of the split skirt is kept outside its own leg
    import bmesh
    for k in en:
        n_=sold[k][0].name;t0=bpy.data.objects[n_+'_trousers']
        for q in 'lr':
            h=t0.copy();h.data=t0.data.copy();h.name=f'{n_}_leg_{q}';bpy.context.scene.collection.objects.link(h);bm=bmesh.new();bm.from_mesh(h.data)
            bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.x*(1 if q=='l' else -1)<.012 or v.co.z>.93],context='VERTS');bm.to_mesh(h.data);bm.free();h.hide_render=True
            o=bpy.data.objects[f'{n_}_skirt_{q}'];m=o.modifiers.new('shr','SHRINKWRAP');m.target=h;m.wrap_method='NEAREST_SURFACEPOINT';m.wrap_mode='OUTSIDE';m.offset=.018;o.modifiers.move(len(o.modifiers)-1,1)
    print('closest hand to head f130-184: %.2f at %d'%HD)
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
    def stain(o,name,build_mask,keys,col=(.045,.0025,.0018),rgh=.24,extra=()):
        for sl in o.material_slots:
            m0=sl.material;k=m0.name+name;m=bpy.data.materials.get(k)
            if not m:
                m=m0.copy();m.name=k;n=m.node_tree.nodes;L=m.node_tree.links.new;b=n['Principled BSDF'];v=n.new('ShaderNodeValue');v.name='amount'
                for f,x in keys:v.outputs[0].default_value=x;v.outputs[0].keyframe_insert('default_value',frame=f)
                mk=build_mask(n,L,v.outputs[0])
                for sock,val in(('Base Color',(*col,1)),('Roughness',rgh),('Metallic',0.),*extra):
                    i=b.inputs[sock];x=n.new('ShaderNodeMix');c=sock=='Base Color'
                    if c:x.data_type='RGBA'
                    L(mk,x.inputs[0]);A_,B_=(x.inputs[6],x.inputs[7]) if c else (x.inputs[2],x.inputs[3])
                    if i.links:L(i.links[0].from_socket,A_)
                    else:A_.default_value=i.default_value
                    B_.default_value=val;L(x.outputs[2] if c else x.outputs[0],i)
            sl.link='OBJECT';sl.material=m
    def nm(n,L,op,a_,b_=None,cl=False):
        q=n.new('ShaderNodeMath');q.operation=op;q.use_clamp=cl
        for i,x in enumerate((a_,b_)):
            if x is None:continue
            if isinstance(x,(int,float)):q.inputs[i].default_value=x
            else:L(x,q.inputs[i])
        return q.outputs[0]
    def wound(p,q_,wid):
        def mk(n,L,amt):
            A_=n.new('ShaderNodeAttribute');A_.attribute_name='rest';p_=Vector(p);d_=(Vector(q_)-p_);ln=d_.length;d_=d_/ln
            sb=n.new('ShaderNodeVectorMath');sb.operation='SUBTRACT';L(A_.outputs['Vector'],sb.inputs[0]);sb.inputs[1].default_value=p_
            dt=n.new('ShaderNodeVectorMath');dt.operation='DOT_PRODUCT';L(sb.outputs[0],dt.inputs[0]);dt.inputs[1].default_value=d_
            t_=nm(n,L,'MINIMUM',nm(n,L,'MAXIMUM',dt.outputs['Value'],0.),ln);sc=n.new('ShaderNodeVectorMath');sc.operation='SCALE';sc.inputs[0].default_value=d_;L(t_,sc.inputs['Scale'])
            ds=n.new('ShaderNodeVectorMath');ds.operation='DISTANCE';L(sb.outputs[0],ds.inputs[0]);L(sc.outputs[0],ds.inputs[1])
            N_=n.new('ShaderNodeTexNoise');N_.inputs['Scale'].default_value=17;N_.inputs['Detail'].default_value=6;L(A_.outputs['Vector'],N_.inputs['Vector'])
            e_=nm(n,L,'ADD',nm(n,L,'SUBTRACT',nm(n,L,'MULTIPLY',amt,wid),ds.outputs['Value']),nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',N_.outputs['Fac'],.5),nm(n,L,'MULTIPLY',amt,wid*1.5)))
            return nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',e_,38.,True),.95)
        return mk
    def drips(runs):   # (x, half width, length): runs starting at the cut, each growing downwards
        def mk(n,L,amt):
            A_=n.new('ShaderNodeAttribute');A_.attribute_name='rest';sp=n.new('ShaderNodeSeparateXYZ');L(A_.outputs['Vector'],sp.inputs[0]);x_,y_,z_=sp.outputs;best=None
            def noise(sc,v=(1,1,1)):
                mp=n.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=v;L(A_.outputs['Vector'],mp.inputs[0]);N_=n.new('ShaderNodeTexNoise');N_.inputs['Scale'].default_value=sc;N_.inputs['Detail'].default_value=5;L(mp.outputs[0],N_.inputs['Vector']);return nm(n,L,'SUBTRACT',N_.outputs['Fac'],.5)
            wob=nm(n,L,'MULTIPLY',noise(9),.10);rag=nm(n,L,'MULTIPLY',noise(70,(1,1,.5)),.035);on=nm(n,L,'GREATER_THAN',amt,.001)
            for cx,hw,ln in runs:
                z1=nm(n,L,'SUBTRACT',1.20,nm(n,L,'MULTIPLY',amt,ln));dx=nm(n,L,'ABSOLUTE',nm(n,L,'ADD',nm(n,L,'SUBTRACT',x_,cx),wob))
                e_=nm(n,L,'ADD',nm(n,L,'SUBTRACT',hw,dx),rag);tail=nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',z_,z1),25.,True);top=nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',1.225,z_),40.,True)
                q=nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',e_,170.,True),tail),top);best=q if best is None else nm(n,L,'MAXIMUM',best,q)
            return nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',best,nm(n,L,'LESS_THAN',y_,-.05)),nm(n,L,'MULTIPLY',on,.93))
        return mk
    def gash(p,q_,wid,rag,sc=55):
        def mk(n,L,amt):
            A_=n.new('ShaderNodeAttribute');A_.attribute_name='rest';p_=Vector(p);d_=(Vector(q_)-p_);ln=d_.length;d_=d_/ln
            N_=n.new('ShaderNodeTexNoise');N_.inputs['Scale'].default_value=sc;N_.inputs['Detail'].default_value=6;N_.inputs['Roughness'].default_value=.7;L(A_.outputs['Vector'],N_.inputs['Vector'])
            sb=n.new('ShaderNodeVectorMath');sb.operation='SUBTRACT';L(A_.outputs['Vector'],sb.inputs[0]);sb.inputs[1].default_value=p_
            dt=n.new('ShaderNodeVectorMath');dt.operation='DOT_PRODUCT';L(sb.outputs[0],dt.inputs[0]);dt.inputs[1].default_value=d_;up=Vector((0,0,1));up=(up-d_*up.dot(d_)).normalized()
            vt=n.new('ShaderNodeVectorMath');vt.operation='DOT_PRODUCT';L(sb.outputs[0],vt.inputs[0]);vt.inputs[1].default_value=up
            sy=n.new('ShaderNodeSeparateXYZ');L(A_.outputs['Vector'],sy.inputs[0]);front=nm(n,L,'LESS_THAN',sy.outputs[1],-.08)
            u=nm(n,L,'DIVIDE',dt.outputs['Value'],ln);tp=nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',u,nm(n,L,'SUBTRACT',1.,u)),4.,True);half=nm(n,L,'MULTIPLY',nm(n,L,'POWER',tp,.5),wid)
            off=nm(n,L,'ABSOLUTE',nm(n,L,'ADD',vt.outputs['Value'],nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',N_.outputs['Fac'],.5),rag*.12)))
            return nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',half,off),600.,True),amt),front)
        return mk
    for k,p_,q_,w_,t_ in(('A',(.19,-.20,1.42),(-.10,-.24,1.16),.10,85),('B',(.19,-.22,1.17),(-.17,-.23,1.24),.16,184),('C',(.10,-.21,1.38),(.07,-.24,1.27),.075,264)):
        for o in sold[k][1]:
            if any(x in o.name for x in('coat','skirt','belt')):stain(o,'_w'+k,wound(p_,q_,w_),((1,0.),(t_,0.),(t_+3,.5),(t_+14,.8),(t_+50,1.)),(.020,.0011,.0009) if k=='B' else (.045,.0025,.0018))
            if k=='B' and any(x in o.name for x in('coat','skirt','belt')):   # runs down over the belt and the lap, where the bent body still shows it
                stain(o,'_d'+k,drips(((.125,.030,.62),(.045,.038,.84),(-.065,.028,.55))),((1,0.),(t_+1,0.),(t_+4,.35),(t_+10,.80),(t_+20,1.)),(.028,.0005,.0004),.22,(('Specular IOR Level',.28),('Coat Weight',0.)))
            if k!='C' and 'coat' in o.name:   # the cut itself: pale torn padding round a dark slit
                if k=='A':   # a short cut by the collar, where the blade lands: a dark slit in soaked cloth
                    a_,b_=(.17,-.20,1.43),(.03,-.24,1.33);ks=((1,0.),(t_,0.),(t_+2,1.));stain(o,'_rA',gash(a_,b_,.011,.75,120),ks,(.070,.006,.0045),.5);stain(o,'_sA',gash(a_,b_,.0055,.34,38),ks,(.006,.001,.001),.5);continue
                stain(o,'_r'+k,gash(p_,q_,.022,.70,120),((1,0.),(t_,0.),(t_+1,1.)),(.36,.15,.11),.8);stain(o,'_s'+k,gash(p_,q_,.010,.34,38),((1,0.),(t_,0.),(t_+1,1.)),(.006,.001,.001),.5)
    def smear(n,L,amt):   # thin runs along the blade and a few drops; the cutting edge stays clean so its glint is unbroken
        tc=n.new('ShaderNodeTexCoord');sp=n.new('ShaderNodeSeparateXYZ');L(tc.outputs['Object'],sp.inputs[0]);x_,y_,z0_=sp.outputs
        t_=nm(n,L,'DIVIDE',nm(n,L,'SUBTRACT',z0_,.075),BL,True);back=nm(n,L,'MULTIPLY',nm(n,L,'POWER',t_,1.8),BC);v_=nm(n,L,'DIVIDE',nm(n,L,'ADD',y_,back),.034)   # -.5 spine, +.5 edge
        cb=n.new('ShaderNodeCombineXYZ');L(nm(n,L,'MULTIPLY',nm(n,L,'SIGN',x_),7.3),cb.inputs[0]);L(nm(n,L,'MULTIPLY',v_,5.5),cb.inputs[1]);L(nm(n,L,'MULTIPLY',z0_,6.5),cb.inputs[2])
        N_=n.new('ShaderNodeTexNoise');N_.inputs['Scale'].default_value=1;N_.inputs['Detail'].default_value=6;N_.inputs['Roughness'].default_value=.62;L(cb.outputs[0],N_.inputs['Vector'])
        far=nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',z0_,.22),1.7,True);thr=nm(n,L,'SUBTRACT',.675,nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',amt,far),.19));run=nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',N_.outputs['Fac'],thr),16.,True)
        vo=n.new('ShaderNodeTexVoronoi');vo.inputs['Scale'].default_value=75;L(tc.outputs['Object'],vo.inputs['Vector']);sc_=n.new('ShaderNodeSeparateColor');L(vo.outputs['Color'],sc_.inputs[0])
        drop=nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',nm(n,L,'MULTIPLY',sc_.outputs[1],.34),vo.outputs['Distance']),14.,True),nm(n,L,'GREATER_THAN',nm(n,L,'MULTIPLY',amt,far),nm(n,L,'ADD',sc_.outputs[0],.42)))
        keep=nm(n,L,'MULTIPLY',nm(n,L,'SUBTRACT',.36,v_),9.,True);return nm(n,L,'MULTIPLY',nm(n,L,'MULTIPLY',nm(n,L,'MAXIMUM',run,drop),keep),.85)
    BL,BC=1.,.055   # length and curve of a.sabre('PlayerSabre')
    stain(psw,'_blood',smear,((1,0.),(84,0.),(86,.80),(182,.72),(185,1.),(262,.90),(266,1.05),(372,.95)),(.20,.0065,.0040),.24,(('Specular IOR Level',.32),))
    # fires must not turn the enemy blades into torches
    for ln in('fireL','fireR','fireFar','fireNearR'):
        lo=bpy.data.objects[ln];cl=bpy.data.collections.new('no_'+ln)
        for o in(wp['A'],wp['B'],wp['C']):cl.objects.link(o)
        for co in cl.collection_objects:co.light_linking.link_state='EXCLUDE'
        lo.light_linking.receiver_collection=cl
        if ln in('fireFar','fireL'):
            # the wet ground gets its own, softer and weaker copy: no blown-out reflection
            g=env.light(ln+'_ground',lo.location[:],lo.data.energy*(.28 if ln=='fireFar' else .55),lo.data.color[:],3.2 if ln=='fireFar' else 1.5);cg=bpy.data.collections.new('only_'+ln)
            for nme in('ground','puddles'):
                o=bpy.data.objects[nme];cg.objects.link(o);cl.objects.link(o)
            for co in cl.collection_objects:co.light_linking.link_state='EXCLUDE'
            g.light_linking.receiver_collection=cg
            if ln=='fireFar':   # the far banner cut a straight edge into the reflection
                cb=bpy.data.collections.new('noblock_'+ln);cb.objects.link(bpy.data.objects['banC'])
                for co in cb.collection_objects:co.light_linking.link_state='EXCLUDE'
                g.light_linking.blocker_collection=cb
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
    c.data.dof.use_dof=True;c.data.dof.aperture_fstop=11.0;fd=ch.Track((1,4.),(50,2.4),(110,2.),(128,1.6),(165,1.5),(200,2.),(230,3.),(262,1.4),(300,2.),(345,4.))
    act=c.data;act.animation_data_create();ac=bpy.data.actions.new('foc');act.animation_data.action=ac;sl=ac.slots.new(id_type='CAMERA',name='c');act.animation_data.action_slot=sl;fc=ac.layers.new('L').strips.new(type='KEYFRAME').channelbag(sl,ensure=True).fcurves;put(fc,'dof.focus_distance',0,[float(fd(f)[0]) for f in Fr])
    info['cam']=[m.tolist() for m in cs];info['lens']=20/36;json.dump(info,open('/home/user/work/gen/info.json','w'))
def settings(w=1280,h=720,spp=24,mb=True):
    S=bpy.context.scene;S.render.engine='CYCLES';c=S.cycles;c.device='CPU';c.samples=spp;c.use_adaptive_sampling=True;c.adaptive_threshold=.05;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_prefilter='ACCURATE'
    c.max_bounces=3;c.diffuse_bounces=1;c.glossy_bounces=2;c.transmission_bounces=2;c.transparent_max_bounces=24;c.caustics_reflective=False;c.caustics_refractive=False;c.sample_clamp_indirect=4
    S.render.resolution_x=w;S.render.resolution_y=h;S.render.use_motion_blur=mb;S.render.motion_blur_shutter=.5;S.render.use_persistent_data=True
    v=S.view_layers[0];v.use_pass_mist=True;S.world.mist_settings.start=0;S.world.mist_settings.depth=60;S.world.mist_settings.falloff='LINEAR'
    S.render.image_settings.media_type='MULTI_LAYER_IMAGE';S.render.image_settings.file_format='OPEN_EXR_MULTILAYER';S.render.image_settings.color_depth='16';S.render.image_settings.exr_codec='DWAA'
