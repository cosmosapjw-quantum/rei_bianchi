"""Independent raw AX11 conservation, segment join and same-abundance clocks."""
from pathlib import Path
import numpy as np, json, hashlib, tarfile, io, csv, math, sys
from scipy.interpolate import PchipInterpolator
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ak_endpoint_clock';H=Path.home();S=H/'r118c4al_rei_ax11_run'
T=H/'research_backups/rei_ax11_t1_wave_20261116_v1/exports_v1'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def hs(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_text())
def stats(a):return dict(min=float(np.min(a)),max=float(np.max(a)),maxabs=float(np.max(abs(a))),mean=float(np.mean(a)))
def arrays(raw):
 f=io.BytesIO(raw);keys=f.readline().decode().strip().split(','); cols=['a','time_s','zbar','x_HII','x_HeII','x_HeIII','temperature_K','photon_n_per_H','photon_u_eV_per_H']
 z=np.loadtxt(f,delimiter=',',usecols=[keys.index(x) for x in cols],ndmin=2);assert np.isfinite(z).all()
 return {k:z[:,i] for i,k in enumerate(cols)}
def previous(case,row):
 raw=b''.join((Y/p['name']).read_bytes() for p in row['parts']);assert hs(raw)==row['archive_sha']
 with tarfile.open(fileobj=io.BytesIO(raw)) as t:
  h=t.extractfile('history.csv').read();assert hs(h)==row['manifest']['history.csv']
 return arrays(h)
def t1(case):
 p=T/f'T1_{case}_segment_000.tar.gz';m=load(Path(str(p)+'.manifest.json'));key=f'cases/{case}/segment_000/history.csv'
 with tarfile.open(p) as t:raw=t.extractfile(key).read()
 assert len(raw)==m[key]['bytes'] and hs(raw)==m[key]['sha256']
 return arrays(raw),hs(raw)
def ledger(path):
 counts={};ratios={}
 with path.open() as f:
  for row in csv.DictReader(f):
   k=row['ledger_name'];st=row['status'];counts[st]=counts.get(st,0)+1
   if st=='PASS':
    assert k in ['photon_count','augmented_energy_eV_per_H','J1_eV_per_H']
    x=abs(float(row['residual']))/float(row['tolerance']);assert x<=1;ratios[k]=max(ratios.get(k,0.),x)
   else:assert st=='VALUE' and not row['tolerance']
 assert counts['PASS']==3*65537 and len(ratios)==3
 return dict(counts=counts,max_abs_ratio=ratios)
def interp(x,y,q):
 assert np.all(np.diff(x)>0) and q.min()>=x[0] and q.max()<=x[-1]
 return np.interp(q,x,y)
def thin(n,k):
 return np.unique(np.r_[np.arange(0,n,k),n-1])
def inverse_pair(A,B,q,step=1):
 out={}
 for key in ['a','time_s','zbar']:
  result=[]
  for m in [A,B]:
   x=m['x_HII'];idx=thin(len(x),step);assert np.all(np.diff(x)>0)
   result.append(interp(x[idx],m[key][idx],q))
  out[key]=result[1]-result[0]
 return out
def main():
 old=load(Y/'RUN.json')['rows'];run=load(D/'RUN.json')['rows'];data={};refs={};gate={};joins={}
 for row in run:
  case=row['case'];prior=next(x for x in old if x['case']==case)
  f=S/case/'history.csv';assert sha(f)==row['manifest']['history.csv']
  data['T2',case]=arrays(f.read_bytes())
  prev=previous(case,prior);curr=data['T2',case]
  joins[case]={k:float(curr[k][0]-prev[k][-1]) for k in curr};assert all(v==0 for v in joins[case].values()),joins[case]
  assert row['summary']['start_counts']==prior['summary']['end_counts']
  assert row['summary']['delta_counts']['accepted']==65536 and row['summary']['delta_counts']['rejects']==0 and row['exit']==10
  assert sha(S/case/'ledgers.csv')==row['manifest']['ledgers.csv']
  gate[case]=ledger(S/case/'ledgers.csv')
  data['T1',case],refs[case]=t1(case)
  for tag in ['T1','T2']:
   v=data[tag,case];assert np.all(np.diff(v['a'])>0) and np.all(np.diff(v['time_s'])>0)
 A,B=data['T2','ZERO'],data['T2','PLUS']
 a=np.linspace(max(A['a'][0],B['a'][0]),min(A['a'][-1],B['a'][-1]),2049)
 ta=interp(A['a'],A['time_s'],a);tb=interp(B['a'],B['time_s'],a);ok=(tb>=A['time_s'][0])&(tb<=A['time_s'][-1]);a,ta,tb=a[ok],ta[ok],tb[ok]
 delta_t=tb-ta;assert len(a)>0
 va=interp(A['a'],A['x_HII'],a);vb=interp(B['a'],B['x_HII'],a);vbt=interp(A['time_s'],A['x_HII'],tb)
 clock=vbt-va;intrinsic=vb-vbt;total=vb-va;assert np.max(abs(total-intrinsic-clock))<1e-16
 # Secant of native reference trajectory at current coordinate; derivative from shape-preserving spline in scaled time.
 unit=1e14;t0=A['time_s'][0];der=PchipInterpolator((A['time_s']-t0)/unit,A['x_HII']).derivative()((ta-t0)/unit)/unit
 approx=der*delta_t;rem=clock-approx
 qx=np.linspace(max(A['x_HII'][0],B['x_HII'][0]),min(A['x_HII'][-1],B['x_HII'][-1]),1025)
 monotone={k:dict(min_dx=float(np.min(np.diff(v['x_HII']))),max_dx=float(np.max(np.diff(v['x_HII']))),range=[float(v['x_HII'][0]),float(v['x_HII'][-1])],min_dxdt=float(np.min(np.diff(v['x_HII'])/np.diff(v['time_s'])))) for k,v in [('ZERO',A),('PLUS',B)]}
 out=dict(a=a,delta_t=delta_t,matched_a_response=total,at_plus_time_response=intrinsic,clock=clock,clock_linear=approx,clock_remainder=rem)
 result=dict(gates=gate,joins=joins,clock_shift_s=stats(delta_t),x_matched_a=stats(total),x_matched_at_plus_time=stats(intrinsic),reference_clock=stats(clock),linear_clock=stats(approx),linear_remainder=stats(rem),relative_gross_remainder=float(np.linalg.norm(rem)/max(np.linalg.norm(clock),1e-300)),monotone=monotone)
 if qx[0]<qx[-1] and all(v['min_dx']>0 for v in monotone.values()):
  q=inverse_pair(A,B,qx);out.update(x_shared=qx,**{'inverse_'+k:v for k,v in q.items()})
  result['same_abundance']={'range':[float(qx[0]),float(qx[-1])],'shifts':{k:stats(v) for k,v in q.items()},'decimation':{str(step):{k:stats(v-q[k]) for k,v in inverse_pair(A,B,qx,step).items()} for step in [2,4,8]}}
 else:result['same_abundance']={'status':'REFUSED_NONMONOTONE_OR_NO_OVERLAP'}
 # Independently compare T1 and T2 inverse on the actual common branch; no third-level convergence claim.
 C,F=data['T1','ZERO'],data['T1','PLUS'];lx=max(v['x_HII'][0] for v in [A,B,C,F]);hx=min(v['x_HII'][-1] for v in [A,B,C,F])
 if lx<hx and all(np.all(np.diff(v['x_HII'])>0) for v in [A,B,C,F]):
  x=np.linspace(lx,hx,1025);u=inverse_pair(A,B,x);v=inverse_pair(C,F,x);out['x_T1_T2']=x
  for key in u:out['T1_inverse_'+key]=v[key];out['T2_inverse_'+key]=u[key]
  result['T1_T2_relational']={'range':[float(lx),float(hx)],'T2':{k:stats(v0) for k,v0 in u.items()},'T1':{k:stats(v0) for k,v0 in v.items()},'difference':{k:stats(u[k]-v[k]) for k in u}}
 else:result['T1_T2_relational']={'status':'REFUSED_FULL_T1_NONMONOTONE_OR_NO_OVERLAP'}
 result['milestones']={case:{str(x):'NOT_REACHED_IN_NEW_SEGMENT' if v['x_HII'][-1]<x else 'LEFT_CENSORED' if v['x_HII'][0]>=x else 'CROSSING_AVAILABLE' for x in [.1,.5,.9]} for case,v in [('ZERO',A),('PLUS',B)]}
 result['scope']='actual two T2 trajectories, exact segment join, independent conservation audit, inverse shared monotone branch and sampled interpolation error; not a continuum convergence proof or unique gauge-independent observable'
 result['T1_source_sha']=refs
 np.savez_compressed(D/'RELATIONAL.npz',**out);result['raw_sha']=sha(D/'RELATIONAL.npz')
 (D/'RELATIONAL.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
