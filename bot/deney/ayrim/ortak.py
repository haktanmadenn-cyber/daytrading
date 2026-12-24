import sys, numpy as np, json, glob, os
sys.path.insert(0,'/home/claude/daytrading/bot')
import tunel_v3 as T
S=[(tf,y,c) for tf in T.TF_LISTESI for (y,c) in T.cfg_listesi()]; NS=len(S); NF=7
FIL=['yok','14:00','dar','14:00+dar','14:00+dar(0-1)','HY','14:00+dar+HY']
YK={'tek':'Tek','m1':'Y1','m2':'Y2','m3':'Y3'}
def oz(s):
    tf,y,c=s
    if y=='tek': return (tf,0,c[0],c[0],55,55)
    if y=='m1': return (tf,1,c[0],c[2],55,55)
    if y=='m2': return (tf,2,c[0],c[0],c[1],c[3])
    a,r,o=T.KARMA_SETLERI[c[3]]; return (tf,3,c[0],c[2],a,o)
E_=np.array([oz(s) for s in S],float)       # tf, yontem, rsi_cikis, rsi_giris, cikis, giris
def ad(i):
    s,f=divmod(int(i),NF); tf,y,c=S[s]; return f"{YK[y]} · {T.cfg_ad(y,c)} · {tf} dk · {FIL[f]}"
