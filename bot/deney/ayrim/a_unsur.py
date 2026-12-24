import sys; sys.path.insert(0,'/tmp/ay')
from yukle import *
yukle()
YY=[(0,2),(2,4),(4,6),(6,8),(8,10),(10,12)]; YA=['24-1','24-2','25-1','25-2','26-1','26-2']
RG=lambda x:np.digitize(x,[4,8,15,26])
def unsurlar(ix):
    s=ix//NF; e=E_[s]
    return {'yontem':(e[:,1].astype(int),['Tek','Y1','Y2','Y3']),'mum':(np.searchsorted([30,45,60,90,120,180,240,390],e[:,0]),['30','45','60','90','120','180','240','390']),'filtre':(ix%NF,FIL),
     'giris':(np.searchsorted([55,57.5,60,62.5,65,70],e[:,5]),['55','57.5','60','62.5','65','70']),'cikis':(np.searchsorted([50,52.5,55,57.5,60,62.5,65],e[:,4]),['50','52.5','55','57.5','60','62.5','65']),
     'rsi_giris':(RG(e[:,3]),['2-3','4-7','8-14','15-25','26+']),'rsi_cikis':(RG(e[:,2]),['2-3','4-7','8-14','15-25','26+']),'mesafe':(np.digitize(e[:,5]-e[:,4],[2,6,9,12]),['0','5','7.5','10','12.5+'])}
if __name__=='__main__':
    for ti,t in enumerate(('BULL','BEAR')):
        print('=====',t); D={}
        G=np.full((23,6),np.nan)
        for si,s in enumerate(sy):
            d=V[(s,ti)]; U=unsurlar(d['ix'])
            for h,(a,b) in enumerate(YY):
                P=d['P'][:,a:b].sum(1); N=d['N'][:,a:b].sum(1)
                if N.sum()<2000: continue
                G[si,h]=P.sum()/N.sum()
                for u,(k,ad_) in U.items():
                    p=np.bincount(k,P,len(ad_)); n=np.bincount(k,N,len(ad_)); ok=n>=300
                    D.setdefault(u,np.full((len(ad_),23,6),np.nan))[ok,si,h]=(p[ok]/n[ok])-G[si,h]
        print('genel islem basina $ (100 $ prime):',np.round(np.nanmean(G,0),1),'ort',round(float(np.nanmean(G)),1))
        for u,(k,ad_) in U.items():
            print(u)
            for c,a in enumerate(ad_):
                x=D[u][c]; y=np.nanmean(x,0); hs=np.nanmean(x,1); n=(~np.isnan(hs)).sum()
                if n<8: print(f'   {a:14s} veri az ({n} hisse)'); continue
                print(f"   {a:14s} ort {np.nanmean(x):+5.1f}  yariyil {np.round(y,1)}  arti yariyil {int((y>0).sum())}/6  arti hisse {int((hs>0).sum())}/{n}  t(hisse) {np.nanmean(hs)/(np.nanstd(hs,ddof=1)/np.sqrt(n)):+.1f}")
