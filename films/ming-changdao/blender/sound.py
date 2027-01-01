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
def add(f,y,g=1.,pan=0.,wet=.25,pitch=1.):
    if pitch!=1:y=np.interp(np.arange(0,len(y)-1,pitch),np.arange(len(y)),y)
    i=int((f-1)/24*SR);
    if i<0:y=y[-i:];i=0
    y=y[:N-i];s=np.stack([y*np.sqrt((1-pan)/2),y*np.sqrt((1+pan)/2)],1)*g*1.3;mix[i:i+len(y)]+=s;send[i:i+len(y)]+=s*wet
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
for f,g in [(8,.20),(32,.22),(44,.16),(56,.3),(112,.18),(124,.3),(134,.32),(212,.2),(236,.24),(248,.24),(259,.34)]+[(306+int(k*9),.12+.022*k) for k in range(7)]+[(367,.75)]:add(f,drum(50+r.uniform(-2,3)),g,r.uniform(-.2,.2),.9)
dr=bp(np.sin(2*np.pi*43*t)+.6*np.sin(2*np.pi*64.6*t+np.sin(t*.7))+.3*np.sin(2*np.pi*86.3*t),30,200);env=np.interp(t*24+1,[1,60,130,165,215,300,360,367,380],[.01,.035,.045,.075,.02,.03,.085,0,0]);mix+=(dr*env)[:,None]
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
for f0,c,g in((58,5,.05),(76,6,.06),(84,10,.10),(93,8,.07),(107,14,.12),(133,9,.10),(150,8,.05),(166,8,.08),(183,10,.10),(206,14,.12),(258,8,.07),(264,9,.10),(304,10,.09),(326,13,.11)):
    for _ in range(c):add(f0+abs(r.normal(0,3.2)),clink(),g*r.uniform(.3,1),r.uniform(-.3,.3),.3)
# swings
sw=lambda i:(lambda y:y/np.abs(y).max())(rd(f'swosh/swosh-{i:02d}.flac'))
for f,i,g,p,pt in((58.5,4,.5,-.1,.8),(56,12,.35,.0,.7),(72,7,.3,.3,.75),(81,20,.75,-.1,.62),(130.5,24,.6,.05,.6),(171,9,.3,.4,.8),(180,30,.8,-.15,.6),(259.5,15,.6,0,.75),(263,33,.3,-.3,.7)):add(f,bp(sw(i),80,7000),g,p,.2,pt)
# weapons
add(61.3,pick('wow/Axe Spear Blade on haft.wav',1),.75,-.05,.4);add(61.4,pick('wow/Dagger Spear Blade on Blade.wav',0),.5,.0,.5);add(64,pick('wow/Axe Spear Haft on Haft.wav',2),.3,-.3,.3)
add(133.8,pick('wow/Sabre Katana Blade on Blade.wav',0,2.),1.05,.05,.55);add(133.8,pick('wow/Sabre Norse Sword Blade on Blade.wav',1,1.6),.6,.1,.5);add(133.8,drum(70,.5,1.),.5,0,.2)
sc=bp(r.normal(0,1,int(1.1*SR)),1500,9000);q=np.arange(len(sc))/SR;res=sum(np.sin(2*np.pi*fr*q*(1+.012*np.sin(q*9))) for fr in(2130,3410,4870));sc=(sc*.5+res*.18*np.abs(bp(r.normal(0,1,len(sc)),None,40))*18)*np.sin(np.pi*np.clip(q/1.1,0,1))**.7*(.55+.45*np.sin(q*47));add(140,sc/np.abs(sc).max(),.11,.1,.5)
add(150,pick('wow/Sabre Katana Hilt on Blade.wav',1),.28,.1,.4);add(165.5,pick('wow/Sabre Katana Blade on Blade.wav',2,1.6),.65,.1,.5);add(165.5,pick('hits/Hits/Hard Hits.wav',0),.4,0,.2)
# body impacts
def thud(f0=75,L=.5):
    n=int(L*SR);q=np.arange(n)/SR;return np.sin(2*np.pi*np.cumsum(f0*(1+np.exp(-q*40)))/SR)*np.exp(-q*13)+.7*bp(r.normal(0,1,n),120,1400)*np.exp(-q*28)
for f,g in((84,.75),(183,.8),(263,.7)):add(f,thud(85),g,0,.15);add(f,bp(pick('hits/Hits/Hits.wav',int(f)%3),100,3500),.35,0,.2);add(f+.3,pick('wow/Mace Sabre Blade.wav',int(f)%2,.5),.16,0,.3)
for f,g,p in((107,.6,-.45),(206,.6,-.35),(303,.35,0),(326,.6,.1)):add(f,thud(60,.7),g,p,.25);add(f,step(1),.35,p,.2,.8)
add(92,pick('wow/Axe Spear Haft on Haft.wav',0),.18,-.5,.4);add(203,pick('wow/Axe Sabre Haft on Hilt.wav',0),.2,-.3,.4);add(287,pick('wow/Axe Sabre Haft on Hilt.wav',1),.2,-.3,.4);add(290,bp(sw(5),300,8000),.16,.1,.3)
# own breathing behind a cloth mask
def breath(L,inn):
    n=int(L*SR);q=np.arange(n)/SR;x=r.normal(0,1,n);y=(bp(x,500,1300)*1.+bp(x,1700,2900)*.5) if inn else (bp(x,280,850)*1.3+bp(x,1100,1900)*.35);return y/np.abs(y).max()*np.sin(np.pi*np.clip(q/L,0,1)**(.55 if inn else .42))
for f,L,i,g in((4,.9,1,.07),(28,.9,0,.08),(50,.35,1,.10),(63,.3,0,.15),(74,.25,1,.11),(84,.4,0,.20),(98,.6,1,.12),(114,.6,0,.13),(127,.3,1,.13),(135,.9,0,.17),(158,.25,1,.13),(166,.4,0,.19),(176,.25,1,.12),(183,.45,0,.21),(200,.75,1,.14),(219,.8,0,.15),(240,.5,1,.11),(254,.3,1,.12),(263,.55,0,.20),(284,.6,1,.13),(300,.9,0,.14),(323,.9,1,.12),(346,1.,0,.12)):add(f,breath(L,i),g,0,.05)
# space
n=int(1.9*SR);q=np.arange(n)/SR;ir=np.stack([bp(r.normal(0,1,n),150,4200)*np.exp(-q*3.4) for _ in(0,1)],1);ir/=np.sqrt((ir**2).sum(0))
mix+=np.stack([fftconvolve(send[:,c],ir[:,c])[:N] for c in(0,1)],1)*.5
end=(367-1)/24;mix*=np.where(t<end,1,np.exp(-(t-end)*1.5))[:,None]*np.clip(t/.5,0,1)[:,None]
mix=np.tanh(mix*1.25)/1.02;mix*=.89/np.abs(mix).max();
subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-c:a','pcm_s16le','/home/user/work/gen/mix.wav'],input=mix.astype(np.float32).tobytes())
