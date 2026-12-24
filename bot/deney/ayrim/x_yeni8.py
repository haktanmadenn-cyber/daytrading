import sys; sys.path.insert(0,'/tmp/ay')
from ortak import *
import pandas as pd
sy=sorted({os.path.basename(x).split('_')[0] for x in glob.glob('/tmp/tamveri/gun/*.npz')}); gn=['2026-12-11','2026-12-14','2026-12-15','2026-12-16','2026-12-17','2026-12-18','2026-12-21','2026-12-22']
L=[]
for s in sy:
    for g in gn:
        z=np.load(f'/tmp/tamveri/gun/{s}_gun_{g}.npz'); R=z['R'][:,0,0]; U=z['U'][:,0,0]; N=z['N'][:,0,0]; m=(N==1)&(R!=0); L.append(pd.DataFrame({'s':s,'g':g,'r':100*R[m],'k':U[m]/R[m]}))
D=pd.concat(L); D=D[D.k>0]; D['kg']=pd.cut(D.k,[0,50,100,200,400,1e9],labels=['5-50','50-100','100-200','200-400','400+'])
print(len(D)); print(D.groupby('kg',observed=True).r.agg(['size','mean']).round(1).to_string()); print(D.groupby(['g','kg'],observed=True).r.mean().unstack().round(0).to_string())
h=D.groupby(['s','g','kg'],observed=True).r.mean().reset_index(); print('hisse-gun esit agirlik',h.groupby('kg',observed=True).r.agg(['size','mean']).round(1).to_string())
print(D.assign(u=D.k<100).groupby(['s','u']).r.mean().unstack().round(0).T.to_string())
