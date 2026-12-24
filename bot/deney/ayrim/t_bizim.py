import json,glob,os,numpy as np,pandas as pd
FIY={"COIN":360,"MSTR":335,"AMD":420,"GOOGL":147,"GLD":60,"AVGO":225,"MU":720,"NVDA":109,"TQQQ":75,"TSM":805}
R=[]
for kl in ('gercek','gercek_yildiz'):
    for f in sorted(glob.glob(f'/home/claude/daytrading/docs/uzun/{kl}/*.json')):
        d=json.load(open(f)); k=d['kolon']; var={}
        for s in d['stratejiler']:
            for n in s['nolar']: var.setdefault(str(n),{})[s['varyant']]=s
        for n,v in var.items():
            s=v.get('duz') or v['ham']; T=pd.DataFrame(s['islem'],columns=k); T['tarih']=[d['gunler'][i] for i in T.gun]; T['rejim']=[d['rejim'][i] for i in T.gun]; T['gec']=[d['gecerli'][i] for i in T.gun]; T['vade']=[(pd.Timestamp(d['vade'][i])-pd.Timestamp(d['gunler'][i])).days if d['vade'][i] not in ('None',None) else -1 for i in T.gun]
            T['sym']=d['sym']; T['no']=n; T['kl']=kl; R.append(T)
D=pd.concat(R,ignore_index=True); D=D[(D.gec==1)&(D.p0>=.05)&(D.tarih<='2026-12-10')]; D['net']=(np.maximum(D.p1-.02,0)-(D.p0+.02))*100-.1; D['r']=100*D.net/(D.p0*100); D['kont']=D.p0*100; D.to_pickle('/tmp/ay/bizim.pkl')
print(len(D),D.no.nunique(),sorted(D.no.unique())[:80])
bb=json.load(open('/home/claude/daytrading/docs/veri/bullbear.json')); BB={str(b['no']):b for b in bb}; print(list(BB)[:5],{k:(v if not isinstance(v,(list,dict)) else '...') for k,v in bb[0].items()})
