import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
import pandas as pd
from scipy.stats import spearmanr
yukle()
# hisse x ceyrek: tunelin ortalama islem basi getirisi (butun ayarlar) ve hissenin davranisi
def davranis(s):
    dj=json.load(open(f'/home/claude/daytrading/docs/uzun/gunluk/{s}.json')); g=pd.DataFrame(dj['gun'],columns=dj['kolon']).set_index('tarih').astype(float)
    r=np.log(g.c/g.c.shift(1)); atr=((g.h-g.l)/g.c.shift(1)).rolling(20).mean().shift(1)
    f=pd.DataFrame({'govde_araligi':(g.c-g.o).abs()/(g.h-g.l),'govde_atr':(g.c-g.o).abs()/g.o/atr,'aralik_atr':(g.h-g.l)/g.o/atr,'oynaklik':(g.h-g.l)/g.o*100,'getiri':r},index=g.index)
    q=[(int(x[:4])-2024)*4+(int(x[5:7])-1)//3 for x in g.index]; f['q']=q; f=f[(f.q>=0)&(f.index>='2024-02-01')&(f.index<='2026-12-10')]
    a=f.groupby('q').agg(govde_araligi=('govde_araligi','mean'),govde_atr=('govde_atr','mean'),aralik_atr=('aralik_atr','mean'),oynaklik=('oynaklik','mean'),getiri=('getiri','sum'),n=('getiri','size'))
    a['mutlak_getiri']=a.getiri.abs(); a['buyuk_govde']=f[f.govde_atr>=1].groupby('q').size().reindex(a.index).fillna(0)/a.n; return a
R=[]
for si,s in enumerate(sy):
    a=davranis(s)
    for ti in (0,1):
        d=V[(s,ti)]; P=d['P'].sum(0); N=d['N'].sum(0)
        for q in range(12):
            if N[q]<3000 or q not in a.index: continue
            R.append(dict(s=s,ti=ti,q=q,m=P[q]/N[q],**{k:a.loc[q,k] for k in ('govde_araligi','govde_atr','aralik_atr','oynaklik','getiri','mutlak_getiri','buyuk_govde')}))
D=pd.DataFrame(R); D.to_pickle('/tmp/ay/hisse_ceyrek.pkl')
for ti,t in enumerate(('BULL','BEAR')):
    x=D[D.ti==ti]; print('=====',t,len(x),'hisse-ceyrek; tunel ort',round(x.m.mean(),1))
    for k in ('govde_araligi','govde_atr','aralik_atr','oynaklik','getiri','mutlak_getiri','buyuk_govde'):
        c=[spearmanr(g[k],g.m)[0] for _,g in x.groupby('q') if len(g)>=12]; z=x.sort_values(['s','q']); z=z.assign(once=z.groupby('s')[k].shift(1)); v=z.dropna(); e=spearmanr(v.once,v.m)[0]
        print(f"  {k:15s} ayni ceyrekte r={spearmanr(x[k],x.m)[0]:+.2f} (ceyrek ici ort {np.mean(c):+.2f}, arti {sum(np.array(c)>0)}/{len(c)}) | BIR ONCEKI ceyrekten tahmin r={e:+.2f}")
    z=x.sort_values(['s','q']); z=z.assign(once=z.groupby('s').m.shift(1)); v=z.dropna(); print('  tunelin kendi onceki ceyregi -> bu ceyrek r=',round(spearmanr(v.once,v.m)[0],2))
    x=x.assign(d=pd.qcut(x.govde_atr,5,labels=False)); print('  govde/ATR beslik -> islem basi $',x.groupby('d').m.mean().round(1).tolist(), 'esik',x.groupby('d').govde_atr.mean().round(2).tolist())
