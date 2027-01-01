import subprocess,cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
O='/home/user/work/out/';W,H=1280,720
F=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/arphic/ukai.ttc',s)
im=Image.new('L',(W,H),0);d=ImageDraw.Draw(im)
def c(t,y,s,sp):
    f=F(s);ws=[d.textlength(k,font=f) for k in t];x=(W-sum(ws)-sp*(len(t)-1))/2
    for k,w in zip(t,ws):d.text((x,y),k,font=f,fill=255 if s>60 else 200);x+=w+sp
c('明末長刀',270,120,34);c('第一人称战斗短片 · 动态预演',440,26,7)
c('动作捕捉：CMU Graphics Lab Motion Capture Database；Touché 剑术数据集，Dehesa 等，巴斯大学，CC BY 4.0，有改动',632,20,1)
c('贴图与部分道具：Poly Haven（CC0）',664,20,1)
T=np.array(im,np.float32)[...,None]/255*np.array([205,214,222],np.float32)
p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','24','-i','-','-i','/home/user/work/gen/mix_v3.wav','-c:v','libx264','-crf','17','-preset','slow','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-movflags','+faststart','-shortest',O+'ming_changdao_v3.mp4'],stdin=subprocess.PIPE)
for f in range(1,433):
    if f<=372:x=cv2.imread(f'{O}png3b/{f:04d}.png')
    else:x=(T*np.clip((f-374)/12,0,1)*np.clip((432-f)/14,0,1)).astype(np.uint8)
    p.stdin.write(x.tobytes())
p.stdin.close();print(p.wait())
