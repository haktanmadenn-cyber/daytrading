# BAGIMSIZ KONTROL: ana rakamlar baska yoldan (pandas yok, dogrudan npz)
import sys; sys.path.insert(0,'/tmp/ay')
import numpy as np, json, glob, os
from scipy.stats import spearmanr
sy=json.load(open('/tmp/ayv/bilgi.json'))['sembol']
m={};pr={}
for s in sy:
    z=np.load(f'/tmp/ayv/c_{s}.npz'); P=z['aP'].astype(float)*.25; N=z['aN'].astype(float); m[s]=P.sum()/N.sum(); e=z['aek']; f=(z['aix']%7)==0; n=N.sum(1); pr[s]=(e[f,4]*n[f]).sum()/n[f].sum()
o=sorted(sy,key=lambda s:pr[s]); print([(s,round(pr[s]),round(m[s],1)) for s in o]); print('r',round(spearmanr([pr[s] for s in o],[m[s] for s in o])[0],2))
gr={'ucuz':[s for s in sy if pr[s]<140],'orta':[s for s in sy if 140<=pr[s]<330],'pahali':[s for s in sy if pr[s]>=330]}; print(gr)
for a,L in gr.items():
    for si,sd in (('a','bull'),('b','bear')):
        q=[]
        for s in L:
            z=np.load(f'/tmp/ayv/c_{s}.npz'); P=z[si+'P'].astype(float).sum(0)*.25; N=z[si+'N'].astype(float).sum(0); q.append(np.where(N>=3000,P/np.maximum(N,1),np.nan))
        q=np.nanmean(np.array(q),0); print(a,sd,'ceyrek ort',np.round(q,1),'genel',round(np.nanmean(q),1))
# kontrat fiyati tablosu, npz'den numpy ile
T=[np.load(f) for f in sorted(glob.glob('/tmp/ayi/i_*.npz'))]; k0=np.concatenate([z['P'][:,6] for z in T]).astype(float); k1=np.concatenate([z['P'][:,7] for z in T]).astype(float); ok=k0>=.05; k0,k1=k0[ok],k1[ok]; net=(np.maximum(k1-.02,0)-(k0+.02))*100-.1; r=net/k0
for a,b in ((5,50),(50,100),(100,200),(200,400),(400,1e9)):
    u=(k0*100>=a)&(k0*100<b); print(a,b,int(u.sum()),'net',round(r[u].mean(),1),'kazanma',round(100*(net[u]>0).mean()))
print('hisse',len(T),'islem',len(r),'100 alti',round(r[k0<1].mean(),1),'ustu',round(r[k0>=1].mean(),1),'pay',round((k0<1).mean(),3))
