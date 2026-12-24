import pandas as pd,numpy as np
D=pd.read_pickle('/tmp/ay/hisse_ceyrek.pkl')
pr={'UNG':17,'SLV':31.6,'IWM':58.6,'FCX':68.1,'GLD':102.5,'SPY':105.5,'QQQ':123.9,'TQQQ':130.2,'AAPL':176.2,'AMZN':197.7,'PLTR':202.2,'GOOGL':202.4,'MSFT':312.6,'NVDA':316.4,'TSM':348.7,'AMD':365.7,'AVGO':454.2,'TSLA':481,'COIN':531.8,'MU':576.5,'META':596.7,'MSTR':714.6,'SNDK':2795.5}
for ti,t in enumerate(('BULL','BEAR')):
    x=D[D.ti==ti].copy(); O=x.pivot(index='s',columns='q',values='oynaklik'); M=x.pivot(index='s',columns='q',values='m'); R=[]
    for q in range(1,12):
        a=O[[c for c in O.columns if q-2<=c<q]].mean(1).dropna(); a=a[a.index.isin(M.index[M[q].notna()])]; g=np.ceil(a.rank(method='first')/len(a)*3).astype(int); m=M[q].reindex(a.index); R.append([f"{2024+q//4}-Ç{q%4+1}"]+[round(m[g==k].mean(),1) for k in (1,2,3)]+[round(m[(g==3)&(m.index!='SNDK')].mean(),1)])
    R=pd.DataFrame(R,columns=['ceyrek','sakin','orta','oynak','oynak (SNDK haric)']); print('=====',t); print(R.to_string(index=False)); print('oynak>sakin',(R.oynak>R.sakin).sum(),'/',len(R),'SNDK haric',(R['oynak (SNDK haric)']>R.sakin).sum(),'| oynak artida',(R.oynak>0).sum(),'sakin artida',(R.sakin>0).sum()); print(R.iloc[:,1:].mean().round(1).to_dict())
    z=x.assign(p=x.s.map(pr)); z['pg']=pd.cut(z.p,[0,140,330,1e9],labels=['ucuz','orta','pahali']); P=z.groupby(['q','pg']).m.mean().unstack(); print(P.round(1).to_string()); print('pahali>ucuz',(P.pahali>P.ucuz).sum(),'/',len(P))
