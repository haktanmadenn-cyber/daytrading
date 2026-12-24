import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
from a_unsur import unsurlar
from b_secilen import KQ,KA,GG,sec
yukle()
def r2(y,G):           # tek yonlu grup aciklama payi (duzeltilmis)
    u,i=np.unique(G,return_inverse=True); n=len(y); k=len(u); m=np.bincount(i,y)/np.bincount(i); sst=((y-y.mean())**2).sum(); sse=((y-m[i])**2).sum(); return 1-(sse/(n-k))/(sst/(n-1))
for ti,t in enumerate(('BULL','BEAR')):
    print('=====',t)
    for ki in range(4):
        x=sec(ti,ki,ea=60 if ti==0 else 30,ileri=2); y=np.clip(x[:,5],-1500,3000); ix=x[:,2].astype(int); U=unsurlar(ix); si=x[:,0].astype(int)
        a=r2(y,si); el={u:r2(y,U[u][0]) for u in U}; hep=r2(y,np.unique(np.stack([U['yontem'][0],U['mum'][0],U['filtre'][0],U['rsi_giris'][0]]),axis=1,return_inverse=True)[1].ravel())
        # hisse icinde unsurun ek katkisi
        m=np.bincount(si,y,23)/np.maximum(np.bincount(si,minlength=23),1); z=y-m[si]; ic={u:r2(z,U[u][0]) for u in U}
        print(KA[ki],'hisse tek basina %',round(100*a),'| unsurlar tek basina',{k:round(100*v) for k,v in el.items()},'| hisse cikinca unsur',{k:round(100*v) for k,v in ic.items()})
