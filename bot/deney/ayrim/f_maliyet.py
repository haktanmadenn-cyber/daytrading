import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
import pandas as pd
from scipy.stats import spearmanr
from b_secilen import KQ,KA,GG,sec
yukle(); D=pd.read_pickle('/tmp/ay/hisse_ceyrek.pkl')
pr={}
for s in sy:
    d=V[(s,0)]; n=d['N'].sum(1); f=(d['ix']%NF)==0; pr[s]=float((d['ek'][f,4]*n[f]).sum()/n[f].sum())
fiy={}
for s in sy:
    dj=json.load(open(f'/home/claude/daytrading/docs/uzun/gunluk/{s}.json')); g=pd.DataFrame(dj['gun'],columns=dj['kolon']).set_index('tarih').astype(float); g=g[(g.index>='2024-02-01')&(g.index<='2026-12-10')]; fiy[s]=(((g.h-g.l)/g.o*100).mean(), g.c.mean())
D['prim']=D.s.map(pr); D['mal']=4.1/D.prim*100
T=D[D.ti==0].groupby('s').agg(m=('m','mean'),prim=('prim','first'),mal=('mal','first'),oyn=('oynaklik','mean')); T['bear']=D[D.ti==1].groupby('s').m.mean(); T['arti_ceyrek']=D[D.ti==0].groupby('s').m.apply(lambda x:f"{(x>0).sum()}/{len(x)}")
print(T.sort_values('prim').round(1).to_string())
for k in ('prim','oyn'): print(k,'hisse ortalamasi ile r: bull',round(spearmanr(T[k],T.m)[0],2),'bear',round(spearmanr(T[k],T.bear)[0],2))
# maliyet eklenince (brut): hisseler arasi fark kaliyor mu
T['brut']=T.m+T.mal; T['brut_b']=T.bear+T.mal; print('brut ile r: prim',round(spearmanr(T.prim,T.brut)[0],2),round(spearmanr(T.prim,T.brut_b)[0],2),'oynaklik',round(spearmanr(T.oyn,T.brut)[0],2),round(spearmanr(T.oyn,T.brut_b)[0],2)); print(T[['m','mal','brut','bear','brut_b']].round(1).mean().to_dict())
# kural sinavi: onceki yariyilin oynakligina gore uc grup -> sonraki yariyil
print('--- onceki 2 ceyregin ortalama gunluk araligina gore 3 grup (hisse), sonraki 2 ceyrek')
for ti,t in enumerate(('BULL','BEAR')):
    x=D[D.ti==ti]; O=x.pivot(index='s',columns='q',values='oynaklik'); M=x.pivot(index='s',columns='q',values='m')
    for ki,q in enumerate([2]+KQ):
        a=O[[c for c in O.columns if q-2<=c<q]].mean(1).dropna(); b=M[[c for c in M.columns if q<=c<q+2]].mean(1).reindex(a.index); r=a.rank(method='first'); g=np.ceil(r/len(a)*3).astype(int)
        print('  ',t,['24 ortasi']+KA if ki==0 else KA[ki-1],'butun ayarlar islem basi:',b.groupby(g).mean().round(1).tolist(),'esikler %',a.groupby(g).max().round(1).tolist())
    for ki in range(4):
        X=sec(ti,ki,ea=60 if ti==0 else 30,ileri=2); q=KQ[ki]; a=O[[c for c in O.columns if q-2<=c<q]].mean(1).dropna(); r=a.rank(method='first'); g=np.ceil(r/len(a)*3).astype(int); gi=np.array([g.get(sy[int(i)],0) for i in X[:,0]])
        print('  ',t,KA[ki],'secilen 30lar: karda %',[round(100*(X[gi==k,5]>0).mean()) for k in (1,2,3)],'ort $',[round(X[gi==k,5].mean()) for k in (1,2,3)])
