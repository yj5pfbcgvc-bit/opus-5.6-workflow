import sys;sys.path.insert(0,'/home/user/work/src')
import bpy,film,time,os
# render.py outdir w h spp frames...   (a-b:step or single)
out,w,h,spp=sys.argv[1],*map(int,sys.argv[2:5]);L=[]
for a in sys.argv[5:]:
    if '-' in a:
        r,_,s=a.partition(':');x,y=map(int,r.split('-'));L+=range(x,y+1,int(s or 1))
    else:L.append(int(a))
bpy.ops.wm.open_mainfile(filepath='/home/user/work/film_v5l.blend');film.settings(w,h,spp);S=bpy.context.scene;S.render.use_overwrite=True
bpy.app.driver_namespace  # drivers use built-in functions only
os.makedirs(out,exist_ok=True)
for f in L:
    p=f'{out}/{f:04d}.exr'
    if os.path.exists(p):continue
    t=time.time();S.frame_set(f);S.render.filepath=p+'.tmp.exr';bpy.ops.render.render(write_still=True);os.replace(p+'.tmp.exr',p);print('frame',f,'%.1fs'%(time.time()-t),flush=True)
