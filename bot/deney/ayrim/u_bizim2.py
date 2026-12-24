import json,numpy as np,pandas as pd
D=pd.read_pickle('/tmp/ay/bizim.pkl'); BB={str(b['no']):b for b in json.load(open('/home/claude/daytrading/docs/veri/bullbear.json'))}
A=D[D.kl=='gercek'].copy(); A['taraf']=A.no.map(lambda n:BB[n]['taraf']); A=A[(A.taraf=='bull')|(A.rejim==1)]
A['ucuz']=A.kont<100; A['y']=A.tarih.str[:4]
T=A.groupby('no').agg(sym=('sym','first'),taraf=('taraf','first'),n=('r','size'),top=('r','sum'),ucuz_pay=('ucuz','mean'),kont=('kont','median'))
T['ucuz_ort']=A[A.ucuz].groupby('no').r.mean(); T['diger_ort']=A[~A.ucuz].groupby('no').r.mean(); T['ucuzsuz_top']=A[~A.ucuz].groupby('no').r.sum(); T['ucuz_top']=A[A.ucuz].groupby('no').r.sum()
T.index=T.index.astype(int); print(T.sort_index().round(2).to_string())
print('hepsi: ucuz islemlerin ort',round(A[A.ucuz].r.mean(),1),'n',A.ucuz.sum(),'diger',round(A[~A.ucuz].r.mean(),1),'n',(~A.ucuz).sum())
print(A.groupby(['taraf','sym','ucuz']).r.agg(['size','mean']).unstack().round(1).to_string())
print(A.groupby(['taraf','y','ucuz']).r.mean().unstack().round(1).to_string())
print('strateji sayisi: ucuzlar atilinca toplami artan',(T.ucuzsuz_top>T.top).sum(),'/',(T.ucuz_pay>0).sum())
# gun hucresi
g=A.groupby(['sym','tarih','ucuz']).r.mean().unstack(); print('hisse-gun: ucuz',g[True].dropna().size,round(g[True].mean(),1),'diger',g[False].dropna().size,round(g[False].mean(),1))
for lo,hi in ((5,50),(50,100),(100,200),(200,400),(400,800),(800,1e9)):
    x=A[(A.kont>=lo)&(A.kont<hi)]; print(lo,hi,len(x),x.groupby(['sym','tarih']).ngroups,round(x.r.mean(),1),'kazanma',round(100*(x.net>0).mean()), '1 kontrat gercek $',round(x.net.mean(),1))
print('vade',A.groupby(A.vade.clip(0,4)).r.agg(['size','mean']).round(1).to_string())
