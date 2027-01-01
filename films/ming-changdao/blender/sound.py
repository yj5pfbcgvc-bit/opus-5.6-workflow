"""Mix of CC0 recordings (weapons, swings, rain, hits) and a few synthesised layers, placed on the exact frame."""
import numpy as np,subprocess
from scipy.signal import butter,sosfilt,fftconvolve
SR=48000;DUR=372/24+2.5;N=int(SR*DUR);X='/home/user/work/x/snd/';mix=np.zeros((N,2));r=np.random.default_rng(4);send=np.zeros((N,2))
def rd(p):
    b=subprocess.run(['ffmpeg','-v','error','-i',X+p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout;return np.frombuffer(b,np.float32).astype(float)
def bp(x,lo=None,hi=None,o=2):
    if lo:x=sosfilt(butter(o,lo,'hp',fs=SR,output='sos'),x,axis=0)
    if hi:x=sosfilt(butter(o,hi,'lp',fs=SR,output='sos'),x,axis=0)
    return x
def onsets(x,gap=.35,th=.3):
    e=np.sqrt(np.convolve(x*x,np.ones(480)/480,'same'));e/=e.max();o=[];i=0
    while i<len(e):
        if e[i]>th:o.append(max(0,i-300));i+=int(gap*SR)
        else:i+=48
    return o
def pick(p,k=0,L=1.2,th=.35):
    x=rd(p);o=onsets(x,th=th);s=o[k%len(o)];y=x[s:s+int(L*SR)].copy();n=min(len(y),int(.1*SR));y[-n:]*=np.linspace(1,0,n);return y/np.abs(y).max()
metal=np.zeros((N,2))
def add(f,y,g=1.,pan=0.,wet=.25,pitch=1.,bus=None):
    if pitch!=1:y=np.interp(np.arange(0,len(y)-1,pitch),np.arange(len(y)),y)
    i=int((f-1)/24*SR);
    if i<0:y=y[-i:];i=0
    y=y[:N-i];s=np.stack([y*np.sqrt((1-pan)/2),y*np.sqrt((1+pan)/2)],1)*g*1.3;(mix if bus is None else bus)[i:i+len(y)]+=s;send[i:i+len(y)]+=s*wet
t=np.arange(N)/SR
# beds
a=rd('rain/3.ogg')[:N];b=rd('rain/1.ogg')[:N];a/=np.abs(a).max();b/=np.abs(b).max();rms=lambda x:np.sqrt((x**2).mean())
mix+=np.stack([a/rms(a)*.030+b/rms(b)*.012,a[::-1]/rms(a)*.018+b/rms(b)*.024],1)
w=bp(r.normal(0,1,N),60,320);mix+=(w/rms(w)*.016*(1+.6*np.sin(t*.9)*np.sin(t*.37+1)))[:,None]
cr=np.zeros(N)
for i in r.integers(0,N-2000,420):cr[i:i+400]+=r.normal(0,1,400)*np.exp(-np.arange(400)/r.uniform(12,70))*r.uniform(.1,1)**3
cr=bp(cr,500,7000);mix+=np.stack([cr*.10,cr*.16],1)
# drums of war, far away
def drum(f0=58,L=1.6,hard=.5):
    n=int(L*SR);q=np.arange(n)/SR;ph=2*np.pi*np.cumsum(f0*(1+.55*np.exp(-q*28)))/SR;return np.sin(ph)*np.exp(-q*3.6)+.35*np.sin(ph*1.59)*np.exp(-q*7)+hard*bp(r.normal(0,1,n),200,1800)*np.exp(-q*55)
for f,g in [(f_,g_*.5) for f_,g_ in [(8,.20),(32,.22),(44,.16),(56,.3),(112,.18),(124,.3),(212,.2),(236,.24),(248,.24),(259,.34)]+[(306+int(k*9),.12+.022*k) for k in range(7)]+[(367,.55)]]:add(f,drum(50+r.uniform(-2,3)),g,r.uniform(-.2,.2),.9)
dr=bp(np.sin(2*np.pi*43*t)+.6*np.sin(2*np.pi*64.6*t+np.sin(t*.7))+.3*np.sin(2*np.pi*86.3*t),30,200);env=np.interp(t*24+1,[1,60,130,165,215,300,360,367,380],[.01,.035,.045,.075,.02,.03,.085,0,0]);mix+=(dr*env*.5)[:,None]
# footsteps in mud
def step(k):
    n=int(.28*SR);q=np.arange(n)/SR;s=bp(r.normal(0,1,n),90,900)*np.exp(-q*26)+.5*bp(r.normal(0,1,n),900,5200)*np.exp(-((q-.05)/.035)**2)+.9*np.sin(2*np.pi*62*q)*np.exp(-q*30);return s/np.abs(s).max()
for k,f in enumerate([4,14,24,34,43,52,60,70,79,88,133,141,167,176,185,214,224,234,244,253,261,292,300,345]):add(f,step(k),.15,(-1)**k*.15,.15,r.uniform(.85,1.1))
for k,f in enumerate(range(26,62,7)):add(f,step(k),.03+.0026*(f-20),.05,.3)
for k,f in enumerate(range(96,134,6)):add(f,step(k),.03+.0032*(f-90),.25,.3)
for k,f in enumerate(range(220,262,7)):add(f,step(k),.03+.0030*(f-214),.1,.3)
for k in range(60):add(300+r.uniform(0,66),step(k),.018+.0005*k,r.uniform(-.7,.7),.8)
# armour: short ringing clinks with every hard move
def clink():
    n=int(.18*SR);q=np.arange(n)/SR;return sum(np.sin(2*np.pi*fr*q+r.uniform(0,6))*np.exp(-q*r.uniform(25,60)) for fr in r.uniform(1800,6800,5))/5
for f0,c,g in((58,5,.05),(76,6,.06),(84,10,.10),(93,8,.07),(117,14,.12),(133,9,.10),(151,9,.09),(158,7,.07),(172,6,.06),(183,10,.10),(190,7,.07),(197,7,.07),(214,14,.12),(258,8,.07),(264,9,.10),(290,10,.09),(315,13,.11)):
    for _ in range(c):add(f0+abs(r.normal(0,3.2)),clink(),g*r.uniform(.3,1),r.uniform(-.3,.3),.3)
# swings
sw=lambda i:(lambda y:y/np.abs(y).max())(rd(f'swosh/swosh-{i:02d}.flac'))
for f,i,g,p,pt in((58.5,4,.5,-.1,.8),(56,12,.35,.0,.7),(72,7,.3,.3,.75),(81,20,.75,-.1,.62),(130.5,24,.6,.05,.6),(151,24,.4,.1,.8),(172,9,.3,.4,.8),(179.5,7,.45,-.3,.7),(180,30,.75,-.1,.6),(256,15,.62,-.15,.75),(258,12,.28,.15,.7),(262.3,33,.34,-.1,.75)):add(f,bp(sw(i),80,7000),g,p,.2,pt)
# weapons
def crisp(y,g=2.4):return y+g*bp(y,1800,11000)
def m(f,p,k,g,pan=0.,wet=.4,L=1.2):y=crisp(pick(p,k,L));add(f,y/np.abs(y).max(),g,pan,wet,1.,metal)
def ring(frs,L,dec):
    q=np.arange(int(L*SR))/SR;return sum(np.sin(2*np.pi*fr*q+r.uniform(0,6))*np.exp(-q*dec*(.7+.0002*fr))*(1/(1+i*.35)) for i,fr in enumerate(frs))
m(61.3,'wow/Axe Spear Blade on haft.wav',1,1.5,-.05);m(61.4,'wow/Dagger Spear Blade on Blade.wav',0,1.4,0,.45);add(61.4,ring((2310,3870,5230,7010),.9,7),.05,0,.5,1.,metal);m(64,'wow/Axe Spear Haft on Haft.wav',2,.35,-.3)
m(133.8,'wow/Sabre Katana Blade on Blade.wav',0,1.5,.05,.5,2.);m(133.8,'wow/Sabre Norse Sword Blade on Blade.wav',1,.95,.1,.45,1.6);add(133.8,ring((1870,2960,4410,6130,8350),1.5,4.5),.085,.05,.6,1.,metal)
n_=int(.55*SR);q=np.arange(n_)/SR
for f0,g in((137,.20),(140.5,.26),(144,.22)):
    x=bp(r.normal(0,1,n_),2200,11000);res=sum(np.sin(2*np.pi*fr*q*(1+.05*q/.55)) for fr in(2630,4170,6050));y=(x*.6+res*.25*np.abs(bp(r.normal(0,1,n_),None,55))*20)*np.sin(np.pi*q/.55)**.8*(.5+.5*np.sign(np.sin(q*r.uniform(140,190)))*.6);add(f0,y/np.abs(y).max(),g,.1,.4,1.,metal)
m(146,'wow/Sabre Katana Hilt on Blade.wav',1,.45,.1);m(150.5,'wow/Sabre Katana Blade on Blade.wav',2,.95,.1,.5,1.6);add(150.5,pick('hits/Hits/Hard Hits.wav',0),.35,0,.2)
# body impacts
def thud(f0=75,L=.5):
    n=int(L*SR);q=np.arange(n)/SR;return np.sin(2*np.pi*np.cumsum(f0*(1+np.exp(-q*40)))/SR)*np.exp(-q*13)+.7*bp(r.normal(0,1,n),120,1400)*np.exp(-q*28)
for f,g in((84.6,.62),(183.5,.66),(263,.55)):add(f,thud(85),g,0,.15);add(f,bp(pick('hits/Hits/Hits.wav',int(f)%3),100,3500),.35,0,.2);m(f,'wow/Mace Sabre Blade.wav',int(f)%2,.62,0,.3,.5);y=bp(r.normal(0,1,int(.16*SR)),1500,9000)*np.exp(-np.arange(int(.16*SR))/SR*26);add(f+.5,y/np.abs(y).max(),.34,0,.2,1.,metal)
for f,g,p in((110,.32,-.35),(118,.50,-.4),(211,.34,-.3),(216,.50,-.35),(290,.30,0),(315,.48,.15)):add(f,thud(60,.7),g,p,.25);add(f,step(1),.35,p,.2,.8)
add(190,step(0),.25,-.15,.15);add(195,step(1),.25,-.2,.15)
m(101,'wow/Axe Spear Haft on Haft.wav',0,.22,-.5);m(200,'wow/Axe Sabre Haft on Hilt.wav',0,.28,-.3);m(278,'wow/Axe Sabre Haft on Hilt.wav',1,.28,-.3);add(277,bp(sw(5),300,8000),.16,.1,.3)
for f,g in((258.5,.62),(260,.24)):
    add(f,thud(150,.3),g*.7,.15,.2);y=bp(pick('wow/Axe Spear Haft on Haft.wav',int(f)%2,.5),160,1900);add(f,y/np.abs(y).max(),g,.15,.25)
    n=int(.22*SR);q=np.arange(n)/SR;y=bp(r.normal(0,1,n),500,2600)*np.exp(-q*22)*(.55+.45*np.sign(np.sin(q*2*np.pi*85)));add(f+.3,y/np.abs(y).max(),g*.3,.2,.2)
# own breathing behind a cloth mask
def breath(L,inn):
    n=int(L*SR);q=np.arange(n)/SR;x=r.normal(0,1,n);y=(bp(x,500,1300)*1.+bp(x,1700,2900)*.5) if inn else (bp(x,280,850)*1.3+bp(x,1100,1900)*.35);return y/np.abs(y).max()*np.sin(np.pi*np.clip(q/L,0,1)**(.55 if inn else .42))
for f,L,i,g in((4,.9,1,.07),(28,.9,0,.08),(50,.35,1,.10),(63,.3,0,.15),(74,.25,1,.11),(84,.4,0,.20),(98,.6,1,.12),(114,.6,0,.13),(127,.3,1,.13),(135,.9,0,.17),(158,.25,1,.13),(166,.4,0,.19),(176,.25,1,.12),(183,.45,0,.21),(200,.75,1,.14),(219,.8,0,.15),(240,.5,1,.11),(254,.3,1,.12),(263,.55,0,.20),(284,.6,1,.13),(300,.9,0,.14),(323,.9,1,.12),(346,1.,0,.12)):add(f,breath(L,i),g,0,.05)
# space
n=int(1.9*SR);q=np.arange(n)/SR;ir=np.stack([bp(r.normal(0,1,n),150,4200)*np.exp(-q*3.4) for _ in(0,1)],1);ir/=np.sqrt((ir**2).sum(0))
mix+=np.stack([fftconvolve(send[:,c],ir[:,c])[:N] for c in(0,1)],1)*.5
end=(367-1)/24;mix*=np.where(t<end,1,np.exp(-(t-end)*1.5))[:,None]*np.clip(t/.5,0,1)[:,None]
# near silence just before each contact
duck=np.ones(N)
for f,d in((61.3,.35),(84,.30),(133.8,.16),(183,.26),(262.6,.26)):
    i=int((f-1)/24*SR);a_=int(.15*SR);ramp=int(.05*SR);duck[i-a_-ramp:i-a_]*=np.linspace(1,d,ramp);duck[i-a_:i]*=d;duck[i:i+int(.12*SR)]*=np.linspace(d,1,int(.12*SR))
mix=mix*.62*duck[:,None]+metal*1.15
from scipy.ndimage import maximum_filter1d,uniform_filter1d
mix*=10**(-.5/20)/np.percentile(np.abs(mix),99.985)  # only true peaks reach the limiter
pk=maximum_filter1d(np.abs(mix).max(1),int(.004*SR));g=uniform_filter1d(np.minimum(1,.84/np.maximum(pk,1e-9)),int(.004*SR));mix=np.clip(mix*g[:,None],-.88,.88)
subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-c:a','pcm_s16le','/home/user/work/gen/mix_v4.wav'],input=mix.astype(np.float32).tobytes())
