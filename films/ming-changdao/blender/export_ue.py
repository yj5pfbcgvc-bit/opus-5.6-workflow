import sys;sys.path.insert(0,'/home/user/work/src')
import bpy,numpy as np,json,os,shutil,ast
from PIL import Image
O='/home/user/work/ue/SourceAssets/';G='/home/user/work/gen/'
bpy.ops.wm.open_mainfile(filepath='/home/user/work/film_v5m.blend');S=bpy.context.scene;S.frame_set(1)
import addon_utils;addon_utils.enable('io_scene_fbx')
# ---- materials as plain data
def spec(m):
    n=m.node_tree.nodes;p=n.get('Principled BSDF');d={'rough':[p.inputs['Roughness'].default_value]*2,'metal':p.inputs['Metallic'].default_value,'base':list(p.inputs['Base Color'].default_value)[:3],'base2':list(p.inputs['Base Color'].default_value)[:3],'coat':p.inputs['Coat Weight'].default_value}
    for x in ([] if 'key' in m else n):   # materials made by assets.M are read from their key below
        if x.type=='VALTORGB':d['base2'],d['base']=[list(e.color)[:3] for e in x.color_ramp.elements][:2]
        if x.type=='MAP_RANGE' and not x.inputs[3].is_linked and any(l.to_socket.name in('Roughness','A') for l in x.outputs[0].links):d['rough']=[x.inputs[3].default_value,x.inputs[4].default_value]
        if x.type=='TEX_IMAGE' and x.image and not any(k in x.image.name+x.image.filepath for k in('_rough_','_disp_','_nor_','_arm_')):
            f=os.path.basename(bpy.path.abspath(x.image.filepath));f2=f.replace(' ','_');src=bpy.path.abspath(x.image.filepath)
            if f=='diffuse.tga':f2='bamboo_diffuse.tga'
            if not os.path.exists(O+f2):shutil.copy(src,O+f2)
            d['tex']=f2;d['alpha']=bool(x.outputs[1].links);d['mask']=src.startswith(G)
        if x.type=='MAPPING':d['ts']=1/x.inputs['Scale'].default_value[0]
        if x.type=='MIX' and x.data_type=='RGBA' and not x.inputs[7].is_linked and d.get('mask'):d.setdefault('inlay',list(x.inputs[7].default_value)[:3])
    if 'key' in m:   # made by assets.M: read its own arguments instead of guessing from the node tree
        k=dict(zip('c1 c2 rough metal tex ts mc mr bump grime wet sss ns uv pic clear dist scan sat val fab hem'.split(),ast.literal_eval(m['key'])))
        d.update(rough=list(k['rough']),base=list(k['c1']),base2=list(k['c2'] or [x*.45 for x in k['c1']]),metal=k['metal']);f=k['tex'] or (k['scan'] and k['scan']+'_diff_2k.jpg')
        for q in('tex','ts','mask','alpha','inlay'):d.pop(q,None)
        if m.name.startswith('skin'):
            d.update(tex='skin_tint.png',alpha=False,mask=False,ts=1.,rough_tex='skin_rough.png',coat=0.)   # wet patches are in the roughness map
        elif f:
            src=G+f if k['tex'] else f"/home/user/work/ph/{k['scan']}/{f}"
            if k['sat']!=1 or k['val']!=1:   # same grey-down as the hue/saturation node, in linear light
                f=f.replace('_diff_','_grey_diff_');a=(np.asarray(Image.open(src).convert('RGB'))/255.)**2.2;g=a.max(2,keepdims=True);Image.fromarray((np.clip((g+(a-g)*k['sat'])*k['val'],0,1)**(1/2.2)*255).astype(np.uint8)).save(O+f,quality=93)
            elif not os.path.exists(O+f):shutil.copy(src,O+f)
            d.update(tex=f,ts=k['ts'],alpha=False,mask=bool(k['tex']))
            if k['tex'] in('studs.png','lames.png'):d['inlay']=list(k['mc'])
        if k['fab']:d['detail']={'normal':k['fab'][0]+'_detail_n.png','height':k['fab'][0]+'_detail_h.png','tiling':d.get('ts',1.)/k['fab'][1],'strength':.8}   # uv0 is already divided by ts
        elif k['pic'] and not f:raise SystemExit('pic material not handled '+m.name)
    return d
def skin_maps():
    """hand detail (handmap.py) laid out in the full body uv: colour multiplier and normal"""
    n=4096;c=json.load(open(G+'hand_crop.json'));x0,y0,w=[int(round(v*n)) for v in c];M_=np.asarray(Image.open(G+'hand_m.png').convert('RGB').resize((w,w),Image.LANCZOS))/255.;T=np.ones((n,n,3))
    t=np.ones((w,w,3))
    for q,col,a in((0,(.9,.45,.42),.75),(2,(.38,.58,.85),.50),(1,(.11,.11,.11),.95)):z=(M_[...,q]*a)[...,None];t=t*(1-z)+np.array(col)*z*t.max(2,keepdims=True)
    ya=n-y0-w;T[ya:ya+w,x0:x0+w]=t;Image.fromarray((np.clip(T,0,1)**(1/2.2)*255).astype(np.uint8)).save(O+'skin_tint.png')
    import cv2
    h=cv2.resize(cv2.imread(G+'hand_h.png',-1).astype(np.float32)/65535,(w,w),interpolation=cv2.INTER_AREA);gy,gx=np.gradient(h);k=15.;N_=np.dstack([-gx*k,-gy*k,np.ones_like(h)]);N_/=np.linalg.norm(N_,axis=2,keepdims=True)
    F_=np.zeros((n,n,3));F_[...,2]=1;F_[ya:ya+w,x0:x0+w]=N_;Image.fromarray(((F_*.5+.5)*255).astype(np.uint8)).save(O+'skin_tint_n.png')
def skin_rough():
    """roughness of the same skin: dry, rain patches and drops, matt dirt (G channel used)"""
    import cv2
    n=4096;r=np.random.default_rng(5);g=lambda s:(lambda q:(q-q.mean())/q.std())(cv2.resize(cv2.GaussianBlur(r.normal(size=(n//4,n//4)).astype(np.float32),(0,0),s/4),(n,n)))
    wet=np.clip((g(36)*.8+g(12)*.35)*1.6-.1,0,1);dr=np.zeros((n,n),np.float32)
    for x,y,q in zip(r.integers(0,n,26000),r.integers(0,n,26000),r.integers(2,6,26000)):cv2.circle(dr,(int(x),int(y)),int(q),1.,-1,cv2.LINE_AA)
    R=.62-.38*np.maximum(wet,dr);c=json.load(open(G+'hand_crop.json'));x0,y0,w=[int(round(v*n)) for v in c];ya=n-y0-w;dirt=np.asarray(Image.open(G+'hand_m.png').convert('RGB').resize((w,w),Image.LANCZOS))[...,1]/255.
    R[ya:ya+w,x0:x0+w]+=(.78-R[ya:ya+w,x0:x0+w])*dirt*.6;Image.fromarray((np.clip(R,0,1)*255).astype(np.uint8)).convert('RGB').resize((2048,2048),Image.LANCZOS).save(O+'skin_rough.png')
def detail_maps():
    from assets import FAB
    for a,size,lo,hi,_ in FAB.values():   # cloth and leather close-up relief: DirectX normal and a brightness factor (0..1 = x0.45..x1.25)
        P=f'/home/user/work/ph/{a}/{a}_'
        im=np.asarray(Image.open(P+'nor_gl_2k.jpg').convert('RGB').resize((1024,1024),Image.LANCZOS)).copy();im[...,1]=255-im[...,1];Image.fromarray(im).save(O+a+'_detail_n.png')
        h=np.asarray(Image.open(P+'disp_2k.jpg').convert('L').resize((1024,1024),Image.LANCZOS))/255.;Image.fromarray((np.clip((h-lo)/(hi-lo),0,1)*255).astype(np.uint8)).convert('RGB').save(O+a+'_detail_h.png')
for f_ in os.listdir(O):   # this folder holds only what this script writes
    if f_.endswith(('.png','.jpg','.tga')):os.remove(O+f_)
skin_maps();skin_rough();detail_maps()
mats={m.name:spec(m) for m in bpy.data.materials if m.node_tree and m.users}
for k,d in mats.items():
    if d.get('tex') not in('studs.png','lames.png'):d.pop('inlay',None)
def flat(o,dg):
    """modifiers applied (not the armature), one tile-scaled uv channel"""
    for m in o.modifiers:
        if m.type in('ARMATURE','SHRINKWRAP'):m.show_viewport=False
        if m.type=='SUBSURF':m.levels=1
def mesh_from(o):
    dg=bpy.context.evaluated_depsgraph_get();e=o.evaluated_get(dg);return bpy.data.meshes.new_from_object(e,preserve_all_data_layers=True,depsgraph=dg)
def uvfix(me,world=None):
    n=len(me.loops);ms=[s for s in me.materials];out=np.zeros((n,2));src={}
    for k in('cyl','UVMap'):
        if k in me.uv_layers:a=np.empty(n*2,np.float32);me.uv_layers[k].uv.foreach_get('vector',a);src[k]=a.reshape(-1,2)
    co=np.empty(len(me.vertices)*3);me.vertices.foreach_get('co',co);co=co.reshape(-1,3)
    vi=np.empty(n,int);me.loops.foreach_get('vertex_index',vi);P=co[vi]
    N=np.empty(len(me.polygons)*3);me.polygons.foreach_get('normal',N);N=np.abs(N.reshape(-1,3));tot=np.empty(len(me.polygons),int);me.polygons.foreach_get('loop_total',tot);ax=np.repeat(N.argmax(1),tot);mi=np.empty(len(me.polygons),int);me.polygons.foreach_get('material_index',mi);mi=np.repeat(mi,tot)
    box=np.where((ax==0)[:,None],P[:,[1,2]],np.where((ax==1)[:,None],P[:,[0,2]],P[:,[0,1]]))
    for i,m in enumerate(ms):
        d=mats.get(m.name,{}) if m else {};q=mi==i;ts=d.get('ts',1.)
        out[q]=src['UVMap'][q] if d.get('alpha') or m and m.name.startswith('skin') else ((src['cyl'] if 'cyl' in src else src['UVMap'] if m.name=='rattan' else box)[q]/ts)
    while me.uv_layers:me.uv_layers.remove(me.uv_layers[0])
    u=me.uv_layers.new(name='UV0');u.uv.foreach_set('vector',out.astype(np.float32).ravel())
    for a in [a.name for a in me.attributes if a.name=='rest']:me.attributes.remove(me.attributes[a])
def export(name,obs,anim=False):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:o.hide_viewport=False;o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
    bpy.ops.export_scene.fbx(filepath=O+name+'.fbx',use_selection=True,object_types={'ARMATURE','MESH'},mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=anim,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.,use_armature_deform_only=False)
    print(name,round(os.path.getsize(O+name+'.fbx')/1e6,1),'MB',flush=True)
for o in bpy.data.objects:
    if o.type=='MESH':flat(o,None)
arms=[o for o in bpy.data.objects if o.type=='ARMATURE'];weap=[o for o in bpy.data.objects if o.type=='MESH' and not o.parent and o.animation_data and o.animation_data.action and not o.name.startswith('ban')]
env=[o for o in bpy.data.objects if o.type=='MESH' and (not o.parent or o.parent.type=='EMPTY') and o not in weap and o.location.y>-50]
# ---- animation data in Unreal space (cm, left-handed, y flipped)
F=np.diag([1,-1,1.])
def rotator(R):  # columns = axes in UE space
    X,Y,Z=R[:,0],R[:,1],R[:,2];p=np.arctan2(X[2],np.hypot(X[0],X[1]));y=np.arctan2(X[1],X[0]);s=np.array([-np.sin(y),np.cos(y),0]);return [np.arctan2(Z@s,Y@s),p,y]
def track(Ms,cam=False):
    L=[];A=[]
    for M in Ms:
        M=np.array(M);R=F@M[:3,:3]@F
        if cam:f=F@M[:3,1];u=F@M[:3,2];R=np.stack([f,np.cross(u,f),u],1)
        L.append((F@M[:3,3]*100).round(3).tolist());A.append(rotator(R))
    return {'loc':L,'rot_rpy':np.degrees(np.unwrap(np.array(A),axis=0)).round(4).tolist()}
info=json.load(open(G+'info_v5m.json'));out={'fps':24,'frames':372,'materials':mats,'camera':track(info['cam'],True),'focal_length':20,'sensor_width':36,'weapons':{},'characters':[],'visible_from':{},'lights':[],'sparks':info['sparks'],'blood':info['blood']}
W={o.name:[] for o in weap}
for f in range(1,373):
    S.frame_set(f)
    for o in weap:W[o.name].append([list(r) for r in o.matrix_world])
S.frame_set(1)
focus=bpy.data.cameras['FPCamera'];out['focus_cm']=[]
for f in range(1,373,4):S.frame_set(f);out['focus_cm'].append([f,round(focus.dof.focus_distance*100,1)])
S.frame_set(1);from mathutils import Matrix
done={}
for o in weap:
    me=mesh_from(o);uvfix(me);key=o.data.name
    if key not in done:
        q=bpy.data.objects.new('SM_'+key,me);S.collection.objects.link(q);q.matrix_world=Matrix.Identity(4);export('SM_'+key,[q]);done[key]='SM_'+key
    out['weapons'][o.name]={'mesh':done[key],**track(W[o.name])}
    out['visible_from'][o.name]=206 if o.name in('SabreEnemyC','Shield') else 238 if o.name.startswith('Far') else 1
for o in bpy.data.objects:
    if o.type=='LIGHT':out['lights'].append({'size':o.data.size if o.data.type=='AREA' else 0,'rot_rpy':track([(np.array(o.matrix_world)@np.array([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1.]])).tolist()],True)['rot_rpy'][0],'name':o.name,'type':o.data.type,'loc':(F@np.array(o.matrix_world)[:3,3]*100).round(1).tolist(),'color':list(o.data.color),'watts':o.data.energy})
# characters: one skeletal mesh each
for A in arms:
    new=[]
    A.data.pose_position='POSE'
    for o in [o for o in bpy.data.objects if o.parent==A and o.type=='MESH' and '_leg_' not in o.name]:
        vg=[g.name for g in o.vertex_groups];me=mesh_from(o);uvfix(me);q=bpy.data.objects.new(o.name+'_x',me);S.collection.objects.link(q)
        if not q.vertex_groups:
            for g in vg:q.vertex_groups.new(name=g)
        new.append(q)
    bpy.ops.object.select_all(action='DESELECT')
    for q in new:q.select_set(True)
    bpy.context.view_layer.objects.active=new[0];bpy.ops.object.join();q=bpy.context.object;q.name='SK_'+A.name;q.parent=A;q.modifiers.new('arm','ARMATURE').object=A
    export('SK_'+A.name,[A,q],True);out['characters'].append(A.name);out['visible_from'][A.name]=206 if A.name=='ShieldC' else 238 if A.name.startswith('Far') else 1
# environment, merged per material
by={}
for o in env:
    me=mesh_from(o);me.transform(o.matrix_world);uvfix(me);k=(me.materials[0].name if me.materials else 'x') if not o.name.startswith('Dead') else 'fallen';q=bpy.data.objects.new('t',me);S.collection.objects.link(q);by.setdefault(k,[]).append(q)
out['env']=[]
for k,L in by.items():
    bpy.ops.object.select_all(action='DESELECT')
    for q in L:q.select_set(True)
    bpy.context.view_layer.objects.active=L[0]
    if len(L)>1:bpy.ops.object.join()
    q=bpy.context.object;q.name='ENV_'+k;export('ENV_'+k,[q]);out['env'].append('ENV_'+k)
# normal maps from the same heights that drive the bump in Blender (DirectX green)
from PIL import Image
shutil.copy(G+'noise.png',O+'noise.png')
def nmap(src,dst,ch,k):
    im=np.asarray(Image.open(src).convert('RGB'),float)/255;hh=im[...,1] if ch else im.mean(-1)
    dx=(np.roll(hh,-1,1)-np.roll(hh,1,1))*k;dy=(np.roll(hh,-1,0)-np.roll(hh,1,0))*k;n=np.stack([-dx,-dy,np.ones_like(hh)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True);Image.fromarray((n*127.5+127.5).astype(np.uint8)).save(dst)
for d in mats.values():
    t=d.get('tex')
    if t and not d.get('alpha'):
        d['normal']=t.rsplit('.',1)[0]+'_n.png';gl=sorted(__import__('glob').glob('/home/user/work/ph/**/'+t.replace('_grey','').split('_diff_')[0]+'_nor_gl_*.jpg',recursive=True)) if '_diff_' in t else []
        if t=='skin_tint.png':continue
        if gl:im=np.asarray(Image.open(gl[0]).convert('RGB')).copy();im[...,1]=255-im[...,1];Image.fromarray(im).save(O+d['normal'])
        else:nmap(O+t,O+d['normal'],d.get('mask'),6. if d.get('mask') else 3.)
nmap(O+'noise.png',O+'noise_n.png',True,5.)
for d in mats.values():d.setdefault('normal','noise_n.png' if not d.get('alpha') else None)
out['fires']=[[-345,-1370,0],[390,-1830,0],[-320,-3200,0]];out['wound']=info.get('wound',{})
used={v for d in mats.values() for v in(d.get('tex'),d.get('normal'),d.get('rough_tex'),*(d['detail'][q] for q in('normal','height') if d.get('detail')))}|{'noise.png'}
for f_ in os.listdir(O):
    if f_.endswith(('.png','.jpg','.tga')) and f_ not in used:print('unused texture removed',f_);os.remove(O+f_)
bad=[v for v in used if v and not os.path.exists(O+v)];assert not bad,bad
json.dump(out,open(O+'scene.json','w'));print('materials',len(mats),{k:v.get('tex') for k,v in mats.items()})
