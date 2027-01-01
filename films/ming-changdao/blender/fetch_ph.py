import json,sys,urllib.request as u,os
from concurrent.futures import ThreadPoolExecutor as T
H={'User-Agent':'asset-fetch/1.0'};g=lambda s:u.urlopen(u.Request(s,headers=H),timeout=90).read()
def one(a):
    d=json.loads(g('https://api.polyhaven.com/files/'+a));o='/home/user/work/ph/'+a;os.makedirs(o,exist_ok=True);r=[]
    for k,s in(('Diffuse','diff'),('Rough','rough'),('Displacement','disp'),('nor_gl','nor_gl')):
        b=g(d[k]['2k']['jpg']['url']);open(f'{o}/{a}_{s}_2k.jpg','wb').write(b);r.append(len(b))
    return a,r
print(list(T(5).map(one,sys.argv[1:])))
