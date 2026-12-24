import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
from a_unsur import unsurlar
KQ=[4,6,8,10]; KA=['24 sonu','25 ortasi','25 sonu','26 ortasi']      # kesimden onceki ceyrek sayisi
GG=[int(sum(x<=k for x in tum)) for k in B['kesim']]
def sec(ti,ki,K=30,ea=60,ileri=2,olcu=None):
    """her hissede kesime kadarki en karli K ayar -> sonraki 'ileri' ceyrek"""
    r=[]
    for si,s in enumerate(sy):
        d=V[(s,ti)]; q=KQ[ki]; pre=d['P'][:,:q].sum(1); n=d['N'][:,:q].sum(1); g=GG[ki] if s!='SNDK' else {4:0,6:75,8:200,10:324}[q]
        ok=np.flatnonzero(n>=max(10,ea*g/716)); 
        if len(ok)<3*K: continue
        u=ok[np.argsort(-pre[ok],kind='stable')[:K]]; b=min(12,q+ileri)
        r.append(np.c_[np.full(len(u),si),u,d['ix'][u],pre[u],n[u],d['P'][u,q:b].sum(1),d['N'][u,q:b].sum(1),d['W'][u,q:b].sum(1),d['B'][u,q:b].sum(1),d['BS'][u,q:b].sum(1)])
    return np.concatenate(r)
if __name__=='__main__':
    for ti,t in enumerate(('BULL','BEAR')):
        for ileri,ia in ((2,'sonraki 6 ay'),(4,'sonraki 12 ay')):
            X=[sec(ti,ki,ea=60 if ti==0 else 30,ileri=ileri) for ki in range(4 if ileri==2 else 3)]
            print('=====',t,ia,'| secilen',[len(x) for x in X],'| karda kalan %',[round(100*(x[:,5]>0).mean()) for x in X],'| ort $',[round(x[:,5].mean()) for x in X],'| gecmis ort',[round(x[:,3].mean()) for x in X])
            U=[unsurlar(x[:,2].astype(int)) for x in X]
            for u in U[0]:
                ad_=U[0][u][1]; print(' ',u)
                for c,a in enumerate(ad_):
                    r=[]
                    for x,uu in zip(X,U):
                        m=uu[u][0]==c; r.append((int(m.sum()),f"%{100*(x[m,5]>0).mean():.0f}" if m.sum()>=20 else '-',round(x[m,5].mean()) if m.sum()>=20 else None))
                    if sum(z[0] for z in r)>=60: print(f"     {a:14s}",'  '.join(f"{z[0]:4d} {z[1]:>4s} {str(z[2]):>5s}" for z in r))
