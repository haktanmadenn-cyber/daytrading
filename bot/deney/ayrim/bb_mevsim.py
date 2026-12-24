import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
yukle()
rng=np.random.default_rng(2)
for ti,t in enumerate(('BULL','BEAR')):
    print('=====',t,'ceyreklik: secim penceresi -> sonraki ceyrek (hisse basina en karli 5), 100 $/islem')
    def sinav(pencere,ad,qs=range(4,12),ea=None):
        H=[]
        for q in qs:
            for si,s in enumerate(sy):
                d=V[(s,ti)]; w=pencere(q); p=d['P'][:,w].sum(1); n=d['N'][:,w].sum(1); ok=np.flatnonzero(n>=max(3,(60 if ti==0 else 30)*len(w)*.7/12)); 
                if len(ok)<30: continue
                u=ok[np.argsort(-p[ok],kind='stable')[:5]]; H.append((q,si,d['P'][u,q].mean(),d['P'][ok,q].mean(),p[u].mean()))
        H=np.array(H); x=np.array([H[H[:,0]==q,2].mean() for q in qs]); r=np.array([H[H[:,0]==q,3].mean() for q in qs]); f=H[:,2]-H[:,3]
        print(f"  {ad:34s} secimde {H[:,4].mean():+7.0f} -> sonraki ceyrek {x.mean():+6.0f} | rastgele {r.mean():+6.0f} | arti ceyrek {(x>0).sum()}/{len(x)} | secim rastgeleyi gecti {(x>r).sum()}/{len(x)} | karli hisse-ceyrek %{100*(H[:,2]>0).mean():.0f}")
    sinav(lambda q:[q-1],'bir onceki ceyrek'); sinav(lambda q:[q-4],'gecen yilin ayni ceyregi'); sinav(lambda q:[q-1,q-4],'onceki ceyrek + gecen yil ayni'); sinav(lambda q:[q-2,q-1],'son 2 ceyrek'); sinav(lambda q:[q-4,q-3,q-2,q-1],'son 4 ceyrek'); sinav(lambda q:list(range(0,q)),'bastan beri')
