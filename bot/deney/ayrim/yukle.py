import sys; sys.path.insert(0,'/tmp/ay')
from ortak import *
B=json.load(open('/tmp/ayv/bilgi.json')); sy=B['sembol']; tum=B['tum']; duz=B['duz']
V={}
def yukle():
    for s in sy:
        z=np.load(f'/tmp/ayv/c_{s}.npz')
        for ti,a in enumerate('ab'):
            d={'ix':z[a+'ix'],'P':z[a+'P'].astype(np.float32)*.25,'N':z[a+'N'].astype(np.float32),'W':z[a+'W'].astype(np.float32),'B':z[a+'B'].astype(np.float32),'BS':z[a+'BS'].astype(np.float32),'T3':z[a+'T3'].astype(np.float32),'ek':z[a+'ek']}
            if a+'PL' in z.files: d['PL']=z[a+'PL'].astype(np.float32)*.25
            V[(s,ti)]=d
    return V
