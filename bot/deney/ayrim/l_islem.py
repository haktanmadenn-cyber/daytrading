import sys; sys.path.insert(0,'/tmp/ay')
from ortak import *
import pandas as pd
kl=sys.argv[1] if len(sys.argv)>1 else '/tmp/ayi'
L=[]
for f in sorted(glob.glob(kl+'/i_*.npz')):
    s=os.path.basename(f)[2:-4]; z=np.load(f); P=z['P']; k=[str(x) for x in z['kolon']]; d=pd.DataFrame(P,columns=k); g=d.gun.astype(int).values; gl=z['gunler'].astype(str)
    d['sym']=s; d['tarih']=gl[g]; d['vade']=z['vade'][g]; d['rejim']=z['rejim'][g]; d['tf']=E_[d.s.astype(int).values,0]; d['rc']=E_[d.s.astype(int).values,2]
    dj=json.load(open(f'/home/claude/daytrading/docs/uzun/gunluk/{s}.json')); q=pd.DataFrame(dj['gun'],columns=dj['kolon']).set_index('tarih').astype(float)
    ar=((q.h-q.l)/q.o*100); d['ar63']=ar.rolling(63).mean().shift(1).reindex(gl).values[g]; d['ar5']=ar.rolling(5).mean().shift(1).reindex(gl).values[g]; d['bosluk']=((q.o/q.c.shift(1)-1)*100).reindex(gl).values[g]
    L.append(d[d.p0>=.05])
D=pd.concat(L,ignore_index=True); D['hafta']=pd.to_datetime(D.tarih).dt.dayofweek; D['yy']=D.tarih.str[:4]+np.where(D.tarih.str[5:7].astype(int)<=6,'-1','-2')
D['kont']=D.p0*100; D['net']=(np.maximum(D.p1-.02,0)-(D.p0+.02))*100-.1; D['r']=100*D.net/D.kont; D['brut']=100*(D.p1-D.p0)/D.p0; D['mal']=D.brut-D.r; D['pr']=100*D.p0/D.S0
D.to_pickle('/tmp/ay/islem.pkl'); print(len(D),D.sym.nunique(),'hisse; net',round(D.r.mean(),2),'brut',round(D.brut.mean(),2),'maliyet',round(D.mal.mean(),2))
