import sys,glob,cv2,numpy as np
fs=sorted(glob.glob(sys.argv[1]+'/*.png'));c=int(sys.argv[3]);w=int(sys.argv[4]);T=[]
for f in fs:
    i=cv2.imread(f);i=cv2.resize(i,(w,i.shape[0]*w//i.shape[1]),interpolation=cv2.INTER_AREA);cv2.putText(i,f[-8:-4],(6,18),0,.5,(255,255,255),1);T.append(i)
while len(T)%c:T.append(T[0]*0)
cv2.imwrite(sys.argv[2],np.vstack([np.hstack(T[k:k+c]) for k in range(0,len(T),c)]))
