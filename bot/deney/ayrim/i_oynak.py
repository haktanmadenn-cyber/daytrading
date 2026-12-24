import sys; sys.path.insert(0,'/tmp/ay')
from ortak import *
import pandas as pd
B=json.load(open('/tmp/ayv/bilgi.json')); sy=B['sembol']; tum=B['tum']; GERI=['son 10 gün','son 1 ay','son 2 ay','son 3 ay','son 6 ay','son 1 yıl','baştan beri','benzer piyasa']; IL=B['ileri']
Y={s:np.load(f'/tmp/ayv/y_{s}.npz') for s in sy}; adim=Y['AAPL']['adim']; son=[i for i,d in enumerate(tum) if d<='2026-12-10'][-1]
ar=np.full((23,len(tum)),np.nan)
for si,s in enumerate(sy):
    dj=json.load(open(f'/home/claude/daytrading/docs/uzun/gunluk/{s}.json')); g=pd.DataFrame(dj['gun'],columns=dj['kolon']).set_index('tarih').astype(float)
    ar[si]=((g.h-g.l)/g.o*100).rolling(63).mean().shift(1).reindex(tum).values
def boot(h,B_=4000,seed=1):          # donem kumesi ile guven araligi
    x=np.nanmean(h,1); x=x[~np.isnan(x)]; r=np.random.default_rng(seed); m=x[r.integers(0,len(x),(B_,len(x)))].mean(1); return np.percentile(m,[5,95])
for ti,t in enumerate('ab'):
    for hi,H,st in ((2,21,20),(3,63,65)):
        ad_=[k for k in range(len(adim)) if (adim[k]-adim[0])%st==0 and adim[k]+H-1<=son+1]
        gr=np.zeros((len(ad_),23),int)
        for i,k in enumerate(ad_):
            v=ar[:,adim[k]]; ok=np.isfinite(v)&np.array([Y[s][t+'ti'][6,k]>0 for s in sy]); r=pd.Series(np.where(ok,v,np.nan)).rank(); gr[i]=np.where(ok,np.ceil(r/ok.sum()*3),0)
        print('=====',['BULL','BEAR'][ti],'sonraki',H,'gun, tekrar',len(ad_))
        for li,g in enumerate(GERI):
            o=[]
            for k_ in (1,2,3):
                for N in (5,30):
                    h=np.full((len(ad_),23),np.nan)
                    for si,s in enumerate(sy):
                        z=Y[s]; sk=z[t+'sk'][0,li,ad_,:N]; so=z[t+'so'][0,li][ad_,:N,hi].astype(float); so[~np.isfinite(sk)]=np.nan; h[:,si]=np.nanmean(so,1)
                    h[gr!=k_]=np.nan; o.append((np.nanmean(h),boot(h),np.nanmean(np.where(np.isnan(h),np.nan,h>0))))
            print(f"  {g:14s} en sakin 1/3: {o[0][0]:+6.1f} {o[1][0]:+6.1f} | orta: {o[2][0]:+6.1f} {o[3][0]:+6.1f} | en oynak 1/3: {o[4][0]:+6.1f} {o[5][0]:+6.1f} (%90 aralik {o[5][1][0]:+.0f}..{o[5][1][1]:+.0f}, karli %{100*o[5][2]:.0f})")
        b=[]
        for k_ in (1,2,3):
            h=np.full((len(ad_),23),np.nan)
            for si,s in enumerate(sy): n=Y[s][t+'ti'][6,ad_]; h[:,si]=np.where(n>0,Y[s][t+'to'][6,ad_,hi]/np.maximum(n,1),np.nan)
            h[gr!=k_]=np.nan; b.append((round(float(np.nanmean(h)),1),np.round(boot(h)).tolist()))
        print('   secimsiz (butun uygun ayarlar):',b)
print('--- ilk 5 icin aralik')
for ti,t in enumerate('ab'):
    ad_=[k for k in range(len(adim)) if (adim[k]-adim[0])%20==0 and adim[k]+20<=son+1]
    for li in (5,6):
        h=np.full((len(ad_),23),np.nan)
        for si,s in enumerate(sy):
            z=Y[s]; sk=z[t+'sk'][0,li,ad_,:5]; so=z[t+'so'][0,li][ad_,:5,2].astype(float); so[~np.isfinite(sk)]=np.nan; h[:,si]=np.nanmean(so,1)
        for i,k in enumerate(ad_):
            v=ar[:,adim[k]]; ok=np.isfinite(v)&np.array([Y[s][t+'ti'][6,k]>0 for s in sy]); r=pd.Series(np.where(ok,v,np.nan)).rank(); h[i,np.where(ok,np.ceil(r/ok.sum()*3),0)!=3]=np.nan
        x=np.nanmean(h,1); print(['BULL','BEAR'][ti],GERI[li],'hisse/ay',round(np.isfinite(h).sum(1).mean(),1),'ort',round(np.nanmean(x),1),'aralik',np.round(boot(h)),'arti ay',int((x>0).sum()),'/',len(x))
