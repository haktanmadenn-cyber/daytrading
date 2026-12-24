import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
from a_unsur import unsurlar
yukle()
for ti,t in enumerate(('BULL','BEAR')):
    R=[];IX=[]
    for si,s in enumerate(sy):
        d=V[(s,ti)]; pre=d['P'][:,:8].sum(1); n=d['N'].sum(1); ok=np.flatnonzero(n>=60)
        if len(ok)<30: continue
        u=ok[np.argsort(-pre[ok],kind='stable')[:30]]
        for j in u: R.append((si,d['P'][j,8:].sum(),pre[j],d['ek'][j,4],d['N'][j,8:].sum(),d['W'][j,8:].sum(),d['B'][j,8:].sum())); IX.append(d['ix'][j])
    X=np.array(R); IX=np.array(IX); hi=np.quantile(X[X[:,1]>0,1],.5); g=np.where(X[:,1]>=hi,2,np.where(X[:,1]>0,1,0)); print('=====',t,len(X),'karda',(X[:,1]>0).sum(),'esik',round(hi))
    for ad_,m in (('hepsi',np.ones(len(X),bool)),('SNDK haric',X[:,0]!=sy.index('SNDK'))):
        for k in (2,1,0):
            x=X[(g==k)&m]; print('  ',ad_,['zarar','az kar','yuksek'][k],len(x),'gecmis medyan',round(np.median(x[:,2])),'kontrat medyan',round(np.median(x[:,3])),'ort',round(x[:,3].mean()),'kazanan gun %',round(100*x[:,5].sum()/x[:,4].sum()),'100 gunde buyuk gun',round(100*x[:,6].sum()/x[:,4].sum(),1),'2026',round(x[:,1].mean()))
    U=unsurlar(IX); 
    for u,(c,ad_) in U.items():
        print('  ',u,'yuksek:',{a:f"{100*(c[g==2]==i).mean():.0f}" for i,a in enumerate(ad_) if (c==i).sum()>=10},'| zarar:',{a:f"{100*(c[g==0]==i).mean():.0f}" for i,a in enumerate(ad_) if (c==i).sum()>=10})
