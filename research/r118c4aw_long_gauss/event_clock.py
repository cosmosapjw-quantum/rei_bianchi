"""Independent AX11 raw audit and source-exposure relational diagnostic."""
from pathlib import Path
import numpy as np,json,hashlib,tarfile,io,csv,math,subprocess as sp
from scipy.integrate import cumulative_trapezoid
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4av_recursive_crossing';H=Path.home();S=H/'r118c4aw_rei_ax11_run'
T=H/'research_backups/rei_ax11_t1_wave_20261116_v1/exports_v1'
fields=['a','time_s','zbar','x_HII','x_HeII','x_HeIII','temperature_K','photon_n_per_H','photon_u_eV_per_H','Gamma_HI_per_s','x_HI','x_HeI','ne_proper_cm3','nH_proper_cm3']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def hs(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_text())
def put(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def stats(a):return dict(min=float(np.min(a)),max=float(np.max(a)),maxabs=float(np.max(abs(a))),mean=float(np.mean(a)))
def arrays(raw):
 f=io.BytesIO(raw);keys=f.readline().decode().strip().split(',');z=np.loadtxt(f,delimiter=',',usecols=[keys.index(x) for x in fields],ndmin=2);assert np.isfinite(z).all()
 out={k:z[:,i] for i,k in enumerate(fields)};out['xe_per_H']=out['ne_proper_cm3']/out['nH_proper_cm3'];return out
def previous(row):
 raw=b''.join((Y/p['name']).read_bytes() for p in row['parts']);assert hs(raw)==row['archive_sha']
 with tarfile.open(fileobj=io.BytesIO(raw)) as t:
  h=t.extractfile('history.csv').read();assert hs(h)==row['manifest']['history.csv']
 return arrays(h)
def t1(case):
 p=T/f'T1_{case}_segment_000.tar.gz';m=load(Path(str(p)+'.manifest.json'));key=f'cases/{case}/segment_000/history.csv'
 with tarfile.open(p) as t:raw=t.extractfile(key).read()
 assert len(raw)==m[key]['bytes'] and hs(raw)==m[key]['sha256']
 return arrays(raw),hs(raw)
def ledger(path,n):
 counts={};ratios={};events=[]
 with path.open() as f:
  for row in csv.DictReader(f):
   k=row['ledger_name'];st=row['status'];counts[st]=counts.get(st,0)+1
   if st=='PASS':
    assert k in ['photon_count','augmented_energy_eV_per_H','J1_eV_per_H'];x=abs(float(row['residual']))/float(row['tolerance']);assert x<=1;ratios[k]=max(ratios.get(k,0.),x)
   else:
    assert st=='VALUE' and not row['tolerance']
    if k=='photo_events_0_per_H':events.append((float(row['time_s']),float(row['residual'])))
 assert counts['PASS']==3*(n+1) and len(ratios)==3 and len(events)==n+1
 ev=np.asarray(events);assert np.isfinite(ev).all()
 return dict(counts=counts,max_abs_ratio=ratios,photo_event_value_first=float(ev[0,1]),photo_event_value_last=float(ev[-1,1]),photo_event_value_monotone=bool(np.all(np.diff(ev[:,1])>=0))),ev
def interp(x,y,q):
 assert np.all(np.diff(x)>0) and np.min(q)>=x[0] and np.max(q)<=x[-1]
 return np.interp(q,x,y)
def cum(t,r):
 assert len(t)==len(r) and np.all(np.diff(t)>0) and np.all(r>=0)
 ld=np.longdouble;dt=np.diff(t.astype(ld));v=r.astype(ld)
 a=np.r_[ld(0),np.cumsum(dt*(v[:-1]+v[1:])/2,dtype=ld)].astype(float)
 b=cumulative_trapezoid(r,t,initial=0.)
 assert np.max(abs(a-b))<2e-12*max(abs(a[-1]),1e-300)
 return a
def anchor(v,a0,step=1):
 a=v['a'];assert a[0]<=a0<a[-1];idx=np.searchsorted(a,a0,side='right')
 k=np.unique(np.r_[np.arange(idx,len(a),step),len(a)-1])
 out={key:np.r_[np.interp(a0,a,val),val[k]] for key,val in v.items()}
 assert out['a'][0]==a0 and np.all(np.diff(out['a'])>0) and np.all(np.diff(out['time_s'])>0)
 return out
def exposure(v,a0,step=1):
 q=anchor(v,a0,step);t=q['time_s'];r=q['Gamma_HI_per_s'];assert min(r)>0
 q['tau']=cum(t,r);q['proxy']=cum(t,r*(1-q['x_HII']))
 assert np.all(np.diff(q['tau'])>0)
 return q
def pair(A,B,key,n=2049):
 lo=max(A[key][0],B[key][0]);hi=min(A[key][-1],B[key][-1]);assert hi>lo
 x=np.linspace(lo,hi,n);out={}
 for k in ['a','time_s','zbar','x_HII','temperature_K','tau','proxy']:
  out[k]=interp(B[key],B[k],x)-interp(A[key],A[k],x)
 return x,out
def decimation(A,B,a0,x):
 full=pair(exposure(A,a0),exposure(B,a0),'tau',len(x))[1];out={}
 for step in [2,4,8]:
  U,V=exposure(A,a0,step),exposure(B,a0,step)
  xx=x[(x>=max(U['tau'][0],V['tau'][0]))&(x<=min(U['tau'][-1],V['tau'][-1]))]
  ids=np.searchsorted(x,xx);assert np.array_equal(x[ids],xx)
  vals={k:interp(V['tau'],V[k],xx)-interp(U['tau'],U[k],xx) for k in ['a','time_s','zbar','x_HII','temperature_K']}
  out[str(step)]=dict(samples=len(xx),maxabs={k:stats(v-full[k][ids])['maxabs'] for k,v in vals.items()},end_exposure_difference=[float(U['tau'][-1]-exposure(A,a0)['tau'][-1]),float(V['tau'][-1]-exposure(B,a0)['tau'][-1])])
 return out
def main():
 old=load(Y/'RUN.json')['rows'];run=load(D/'RUN.json')['rows'];data={};refs={};gates={};joins={};native={}
 for row in run:
  case=row['case'];prior=next(x for x in old if x['case']==case);f=S/case/'history.csv';assert sha(f)==row['manifest']['history.csv']
  curr=arrays(f.read_bytes());prev=previous(prior);data['T2',case]=curr
  joins[case]={k:float(curr[k][0]-prev[k][-1]) for k in curr};assert all(v==0 for v in joins[case].values()),joins
  assert row['summary']['start_counts']==prior['summary']['end_counts'] and 0<row['summary']['delta_counts']['accepted']<=65536 and row['summary']['delta_counts']['rejects']==0 and row['exit']==10
  led=S/case/'ledgers.csv';assert sha(led)==row['manifest']['ledgers.csv'];gates[case],native[case]=ledger(led,row["summary"]["delta_counts"]["accepted"])
  data['T1',case],refs[case]=t1(case)
  for tag in ['T1','T2']:
   v=data[tag,case];assert np.all(np.diff(v['a'])>0) and np.all(np.diff(v['time_s'])>0)
 A,B=data['T2','ZERO'],data['T2','PLUS'];a0=max(A['a'][0],B['a'][0]);U,V=exposure(A,a0),exposure(B,a0)
 raw={};metrics={}
 for key in ['a','time_s','tau']:
  x,o=pair(U,V,key);raw['T2_'+key]=x
  for k,v in o.items():raw[f'T2_{key}_{k}']=v
  metrics[key]={k:stats(v) for k,v in o.items()}
 a=raw['T2_a'];u=interp(U['a'],U['tau'],a);v=interp(V['a'],V['tau'],a)
 keep=(v>=U['tau'][0])&(v<=U['tau'][-1]);a,u,v=a[keep],u[keep],v[keep]
 xu=interp(U['a'],U['x_HII'],a);xv=interp(V['a'],V['x_HII'],a);xm=interp(U['tau'],U['x_HII'],v)
 chem=xv-xm;clock=xm-xu;total=xv-xu
 assert np.max(abs(total-chem-clock))<1e-16
 raw.update(decomp_a=a,decomp_tau0=u,decomp_tauplus=v,decomp_total=total,decomp_same_exposure=chem,decomp_exposure_shift=clock)
 result=dict(scope='actual T2 segment and common-anchor integrated Gamma_HI; history quadrature of rate, not optical depth or native reaction count. No extrapolated T0/T1/T2 convergence.',gates=gates,joins=joins,anchor_a=float(a0),anchor_times_s=[float(U['time_s'][0]),float(V['time_s'][0])],end_exposure=[float(U['tau'][-1]),float(V['tau'][-1])],end_weighted_proxy=[float(U['proxy'][-1]),float(V['proxy'][-1])],metrics=metrics,decomposition=dict(total=stats(total),same_exposure=stats(chem),exposure_shift=stats(clock),exact_defect=float(np.max(abs(total-chem-clock)))),decimation=decimation(A,B,a0,raw['T2_tau']),T1_sha=refs)
 # Compare T1/T2 on only their overlapping post-anchor interval; no extrapolation.
 C,F=data['T1','ZERO'],data['T1','PLUS'];hi=min(C['a'][-1],F['a'][-1],U['a'][-1],V['a'][-1])
 if a0<hi and max(C['a'][0],F['a'][0])<=a0:
  W,Z=exposure(C,a0),exposure(F,a0);rows={}
  for key in ['a','time_s','tau']:
   lo=max(m[key][0] for m in [U,V,W,Z]);end=min(m[key][-1] for m in [U,V,W,Z])
   if end<=lo:rows[key]={'status':'NO_COMMON_DOMAIN'};continue
   x=np.linspace(lo,end,1025);raw['T12_'+key]=x;d={}
   for k in ['x_HII','temperature_K','a','time_s','zbar','tau','proxy']:
    r2=interp(V[key],V[k],x)-interp(U[key],U[k],x);r1=interp(Z[key],Z[k],x)-interp(W[key],W[k],x);raw[f'T12_{key}_{k}_T1']=r1;raw[f'T12_{key}_{k}_T2']=r2
    d[k]=dict(T1=stats(r1),T2=stats(r2),difference=stats(r2-r1))
   rows[key]=dict(range=[float(lo),float(end)],observables=d)
  result['T1_T2_overlap']=rows
 else:result['T1_T2_overlap']={'status':'NO_COMMON_DOMAIN'}
 result['T0_terminal_only']={}
 repo=D.parents[1];base=load(D/'BASELINE.json')['base'];manpath='research/rei_ax11_owner_delta_20261116/SOURCE_OUTPUT_MANIFEST.json';manifest=json.loads(sp.check_output(['git','-C',str(repo),'show',base+':'+manpath]))['files']
 for case in ['ZERO','PLUS']:
  path=f'research/rei_ax11_owner_delta_20261116/native_inputs/T0_{case}_terminal_history.csv';bb=sp.check_output(['git','-C',str(repo),'show',base+':'+path]);assert hs(bb)==manifest[path]['sha256'];t0=arrays(bb);assert len(t0['a'])==1 and t0['a'][0]==.2
  result['T0_terminal_only'][case]=dict(sha=hs(bb),a=float(t0['a'][0]),x_HII=float(t0['x_HII'][0]),status='NO_MATCHED_T0_HISTORY_FROM_TERMINAL_RECORD')
 result['milestones']={c:{str(x):'NOT_REACHED_IN_NEW_SEGMENT' if v['x_HII'].max()<x else 'REQUIRES_CROSSING_AUDIT' for x in [.1,.5,.9]} for c,v in [('ZERO',A),('PLUS',B)]}
 for case,m in native.items():raw[case+'_native_photo_event_value']=m
 np.savez_compressed(D/'EVENT_CLOCK.npz',**raw);result['raw_sha']=sha(D/'EVENT_CLOCK.npz');put(D/'EVENT_CLOCK.json',result)
 print({k:v for k,v in result.items() if k not in ['metrics','T1_T2_overlap','decimation']},flush=True)
if __name__=='__main__':main()
