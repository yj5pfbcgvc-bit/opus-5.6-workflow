import sys;sys.path.insert(0,'/home/user/work/src')
import film,bpy,time
t=time.time();film.build();film.settings();bpy.ops.wm.save_as_mainfile(filepath='/home/user/work/film.blend');print('built',time.time()-t)
