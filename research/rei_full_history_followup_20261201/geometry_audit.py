"""Separate clock vs angular effects on one full packet resolution.
No claim of converged physical parity or full Einstein response.
"""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
ref='packet_4096_S32_B20006';data={}
for c in ['ZERO','PLUS','MINUS','HALF','SAMEH']:
 d=D/('runs' if c in ['ZERO','PLUS'] else 'geometry_runs')/(c+'_'+ref)
 j=read(d/'RECEIPT.json');assert j['exit']==0
 assert sha(d/'RESULT.csv')==j['raw_sha'] and sha(d/'RUN.log')==j['log_sha']
 if c not in ['ZERO','PLUS']:assert sha(d/'CONFIG.cfg')==j['cfg_sha']
 a=np.genfromtxt(d/'RESULT.csv',names=True,delimiter=',')
 assert len(a)==4097 and a['a'][0]==1/21 and a['a'][-1]==.2
 assert np.all(np.diff(a['a'])>0) and np.all(np.diff(a['time_s'])>0)
 assert a['xHII'][0]==2e-4 and a['N'][0]==0 and a['T'][0]==8.098143045064857
 assert np.all((a['xHII']>=0)&(a['xHII']<=1)) and np.all(a['xHeII']+a['xHeIII']<=1+1e-13) and np.all(a['T']>0)
 assert np.all(abs(a['Nres'])<1e-8*np.maximum(a['sourceN'],1)) and np.all(abs(a['Ures'])<1e-8*np.maximum(a['sourceU'],1))
 assert np.max(a['max_feature_rel'])<=1e-6+5e-12
 data[c]=a
z=data['ZERO'];p=data['PLUS'];m=data['MINUS'];h=data['HALF'];s=data['SAMEH'];assert all(np.array_equal(a['a'],z['a']) for a in data.values())
assert np.array_equal(p['time_s'],m['time_s']) and np.array_equal(s['time_s'],z['time_s'])
trans=(z['xHII']>=.01)&(z['xHII']<=.95)
r={}
for k in ['xHII','xe','T','N','U','sourceN','boundaryN','time_s']:
 R=p[k]-z[k];Rm=m[k]-z[k];Rh=h[k]-z[k];Rs=s[k]-z[k]
 eo=(R+Rm)/2;odd=(R-Rm)/2
 def mx(x,mask):return float(np.max(abs(x[mask])))
 o=np.ones(len(R),dtype=bool)
 r[k]=dict(max_plus=mx(R,o),max_minus=mx(Rm,o),max_sameh=mx(Rs,o),max_half=mx(Rh,o),max_even=mx(eo,o),max_odd=mx(odd,o),max_half_quarter_diff=mx(Rh-.25*R,o),
 transition_plus=mx(R,trans),transition_sameh=mx(Rs,trans),transition_odd=mx(odd,trans),transition_half_quarter_diff=mx(Rh-.25*R,trans),endpoint_plus=float(R[-1]),endpoint_sameh=float(Rs[-1]))
out=dict(scope='common a grid, source and finite packet controller, same-H counterfactual not an Einstein solution. Finite compression and threshold error confound small late responses.',rows=r,raw_sha={c:read(D/('runs' if c in ['ZERO','PLUS'] else 'geometry_runs')/(c+'_'+ref)/'RECEIPT.json')['raw_sha'] for c in data},transition_mask='0.01<=ZERO xHII<=0.95',transition_count=int(trans.sum()))
(D/'GEOMETRY_RESULT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(r,indent=2));print('GEOMETRY PASS')
