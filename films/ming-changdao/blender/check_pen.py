import bpy,numpy as np
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath='/home/user/work/film_v4c.blend')
S=bpy.context.scene
for o in S.objects:
    for m in o.modifiers:
        if m.type=='SUBSURF':m.show_viewport=False
print('SHIELD',[o.name for o in S.objects if 'shield' in o.name.lower() and 'Dead' not in o.name][:60])
def tree(o,dg):
    e=o.evaluated_get(dg);m=e.to_mesh();M=o.matrix_world;v=[M@x.co for x in m.vertices];p=[tuple(q.vertices) for q in m.polygons];e.to_mesh_clear();return BVHTree.FromPolygons(v,p),v
def go(fr,A,B):
    for f in fr:
        S.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();out={}
        tb={b.name:tree(b,dg) for b in B}
        for a in A:
            ta,va=tree(a,dg)
            for n,(t,_) in tb.items():
                k=ta.overlap(t)
                if k:
                    P=np.mean([np.array(va[a.data.polygons[i].vertices[0]]) for i,_ in k],0);out[a.name+'|'+n]=(len(k),[round(float(x),2) for x in P])
        print(f,out,flush=True)
g=lambda p:[o for o in S.objects if o.type=='MESH' and o.name.startswith(p)]
pl=g('PlayerSabre')+g('Player_hands')+g('Player_guard_r')+g('Player_sleeve')
C=g('ShieldC_');print('C parts',len(C));sh=[o for o in C if any(k in o.name.lower() for k in('shield_','dome','disc'))]
go(range(258,262),pl,[o for o in S.objects if o.type=='MESH' and 'hield' in o.name and not o.name.startswith(('Dead','ShieldC_'))])
print('ARM');go(range(262,287,2),g('PlayerSabre'),[o for o in C if any(k in o.name for k in('sleeve','guard','hands','pauldron','coat','skirt'))])

print('B');B=g('SabreB_')
go(range(181,193),g('PlayerSabre'),B)
