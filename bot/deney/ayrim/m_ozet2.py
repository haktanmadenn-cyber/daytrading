import sys; sys.path.insert(0,'/tmp/ay')
from ortak import *
B=json.load(open('/tmp/ayv/bilgi.json')); sy=B['sembol']; tum=B['tum']; GERI=['son 10 gün','son 1 ay','son 2 ay','son 3 ay','son 6 ay','son 1 yıl','baştan beri','benzer piyasa']; IL=B['ileri']
Y={s:np.load(f'/tmp/ayv/y_{s}.npz') for s in sy}; adim=Y['AAPL']['adim']; son=[i for i,d in enumerate(tum) if d<='2026-12-10'][-1]
rng=np.random.default_rng(1)
for ti,t in enumerate('ab'):
    for hi,H,st in ((2,21,20),):
        ad_=[k for k in range(len(adim)) if (adim[k]-adim[0])%st==0 and adim[k]+H-1<=son+1]
        print('=====',['BULL','BEAR'][ti],'sonraki',H,'gun, tekrar',len(ad_),tum[adim[ad_[0]]],tum[adim[ad_[-1]]])
        for li,g in enumerate(GERI):
            a=np.full((len(ad_),23),np.nan); b=a.copy(); ge=a.copy()
            for si,s in enumerate(sy):
                z=Y[s]; sk=z[t+'sk'][0,li,ad_,:5]; so=z[t+'so'][0,li][ad_,:5,hi].astype(float); so[~np.isfinite(sk)]=np.nan; a[:,si]=np.nanmean(so,1); sk[~np.isfinite(sk)]=np.nan; ge[:,si]=np.nanmean(sk,1)
                n=z[t+'ti'][li,ad_]; b[:,si]=np.where(n>0,z[t+'to'][li,ad_,hi]/np.maximum(n,1),np.nan)
            x=np.nanmean(a,1); y=np.nanmean(a-b,1); i=rng.integers(0,len(x),(5000,len(x))); 
            print(f"  {g:14s} secildigi pencerede {np.nanmean(ge):+7.0f} -> sonraki ay {x.mean():+6.1f} [{np.percentile(x[i].mean(1),5):+.0f},{np.percentile(x[i].mean(1),95):+.0f}] karli ay {int((x>0).sum())}/{len(x)} | rastgeleden fark {y.mean():+6.1f} [{np.percentile(y[i].mean(1),5):+.0f},{np.percentile(y[i].mean(1),95):+.0f}]")
