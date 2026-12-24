import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
import pandas as pd
from a_unsur import unsurlar
from b_secilen import KQ,KA,sec
yukle()
for K in (30,300):
    T=[]
    for ti in (0,1):
        for ki in range(4):
            x=sec(ti,ki,K=K,ea=60 if ti==0 else 30,ileri=2); ix=x[:,2].astype(int); U=unsurlar(ix); d=pd.DataFrame({'ti':ti,'ki':ki,'s':x[:,0].astype(int),'k':(x[:,5]>0).astype(float),'y':x[:,5]})
            for u,(c,ad_) in U.items(): d[u]=np.array(ad_)[c]
            T.append(d)
    T=pd.concat(T,ignore_index=True); T.to_pickle(f'/tmp/ay/sec{K}.pkl'); e=3 if K==30 else 15; R=[]
    for u in ('yontem','rsi_cikis','rsi_giris','cikis','giris','mesafe','mum','filtre'):
        for a in T[u].unique():
            h=[]
            for (ti,ki,s),g in T.groupby(['ti','ki','s']):
                m=g[u]==a
                if m.sum()>=e and (~m).sum()>=e: h.append((ti,ki,s,g.k[m].mean()-g.k[~m].mean(),g.y[m].mean()-g.y[~m].mean()))
            h=pd.DataFrame(h,columns=['ti','ki','s','d','y'])
            if len(h)<40: continue
            p=h.groupby(['ti','ki']).d.mean(); q=h.groupby('s').d.mean(); R.append((u,a,len(h),100*h.d.mean(),int((p>0).sum()),len(p),int((q>0).sum()),len(q),q.mean()/(q.std()/np.sqrt(len(q))),h.y.mean()))
    R=pd.DataFrame(R,columns=['unsur','deger','hucre','puan','arti_sinav','sinav','arti_hisse','hisse','t','$']); print('=== en karli',K,'(ayni hisse icinde, bull+bear, 4 donem = 8 sinav)'); print(R.sort_values(['unsur','puan']).round(1).to_string(index=False))
