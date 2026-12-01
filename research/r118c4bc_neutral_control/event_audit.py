"""Source-exact native photo/CI/RR ledger and stage-versus-output-rate decomposition."""
from pathlib import Path
import numpy as np, math,json,csv,io,tarfile,hashlib
import event_clock as ec
D=Path(__file__).resolve().parent;Y=ec.Y
def stats(a):return ec.stats(np.asarray(a))
def read_ledgers(path,n):
 names=['photo_events_0_per_H','CI_events_0_per_H','RR_events_0_per_H'];rows={k:[] for k in names};count={};ratio={}
 with path.open() as f:
  for r in csv.DictReader(f):
   k=r['ledger_name'];s=r['status'];count[s]=count.get(s,0)+1
   if s=='PASS':
    z=abs(float(r['residual']))/float(r['tolerance']);assert z<=1;ratio[k]=max(ratio.get(k,0),z)
   else:
    assert s=='VALUE' and not r['tolerance']
    if k in rows:rows[k].append((float(r['time_s']),float(r['residual'])))
 assert count['PASS']==3*(n+1) and len(ratio)==3
 vals={k:np.asarray(v) for k,v in rows.items()};assert all(len(v)==n+1 for v in vals.values())
 return vals,dict(counts=count,max_abs_ratio=ratio)
def archived(scope,row,key):
 raw=b''.join((scope/v['name']).read_bytes() for v in row['parts']);assert ec.hs(raw)==row['archive_sha']
 with tarfile.open(fileobj=io.BytesIO(raw)) as t:b=t.extractfile(key).read()
 assert ec.hs(b)==row['manifest'][key];return b
def main():
 run=ec.load(D/'RUN.json')['rows'];old=ec.load(Y/'RUN.json')['rows'];pre=Y.parent/'r118c4ba_mixed_controller';pre_run=ec.load(pre/'RUN.json')['rows']
 gates={};joins={};audit={};raw={};stage={}
 for row in run:
  case=row['case'];n=row['summary']['delta_counts']['accepted'];f=ec.S/case/'history.csv';l=ec.S/case/'ledgers.csv';assert ec.sha(f)==row['manifest']['history.csv'] and ec.sha(l)==row['manifest']['ledgers.csv']
  cur=ec.arrays(f.read_bytes());p=next(x for x in old if x['case']==case);q=next(x for x in pre_run if x['case']==case);b=ec.arrays(archived(Y,p,'history.csv'));a=ec.arrays(archived(pre,q,'history.csv'))
  joins[case]={'old_new':{k:float(cur[k][0]-b[k][-1]) for k in cur},'older_old':{k:float(b[k][0]-a[k][-1]) for k in b}}
  assert all(x==0 for v in joins[case].values() for x in v.values())
  assert row['summary']['start_counts']==p['summary']['end_counts'] and row['exit'] in [0,10] and row['summary']['delta_counts']['rejects']>=0
  vals,gates[case]=read_ledgers(l,n);assert np.array_equal(cur['time_s'],vals['photo_events_0_per_H'][:,0])
  P,CI,RR=[vals[k][:,1] for k in ['photo_events_0_per_H','CI_events_0_per_H','RR_events_0_per_H']]
  assert all(np.all(np.diff(z)>=0) for z in [P,CI,RR])
  dx=np.diff(cur['x_HII']);dP,dCI,dRR=map(np.diff,[P,CI,RR]);res=dx-dP-dCI+dRR
  assert abs(float(math.fsum(res)))<=2*n*row['summary']['max_newton_residual']+1e-12
  t=cur['time_s'];dt=np.diff(t);rate=cur['Gamma_HI_per_s']*(1-cur['x_HII']);trap=dt*(rate[:-1]+rate[1:])/2;end=dt*rate[1:]
  audit[case]=dict(new_steps=n,stoich_max_abs=float(np.max(abs(res))),stoich_cumulative=float(math.fsum(res)),newton_bound=2*n*row['summary']['max_newton_residual'],native_delta=float(P[-1]-P[0]),trap_delta=float(math.fsum(trap)),right_endpoint_delta=float(math.fsum(end)),relative_trap=float((math.fsum(trap)-(P[-1]-P[0]))/(P[-1]-P[0])),relative_right=float((math.fsum(end)-(P[-1]-P[0]))/(P[-1]-P[0])),local_relative_trap=stats((trap-dP)/dP),local_relative_right=stats((end-dP)/dP),milestones={str(v):'PREVIOUSLY_LOCALIZED_R118_C4AR' if v==.1 else 'NOT_REACHED_IN_COMBINED_SEGMENTS' if max(np.max(cur['x_HII']),np.max(b['x_HII']),np.max(a['x_HII']))<v else 'REQUIRES_CROSSING_LOCALIZATION' for v in [.1,.5,.9]})
  raw[case+'_time']=t;raw[case+'_event_inc']=dP;raw[case+'_trap_inc']=trap;raw[case+'_endpoint_inc']=end;raw[case+'_stoich_res']=res
  stage[case]={'status':'NOT_APPLICABLE_RATE_DIAGNOSTIC_SEPARATE'}
 np.savez_compressed(D/'EVENT_AUDIT.npz',**raw);out=dict(scope='immutable production native ledger, source-exact stoichiometry over new segment and exact previous joins; threshold geometry diagnostic separate',gates=gates,joins=joins,audit=audit,stage=stage,raw_sha=ec.sha(D/'EVENT_AUDIT.npz'),prior_milestone=dict(path='research/r118c4ar_coupled_packets/MILESTONE.json',sha256=ec.sha(D.parent/'r118c4ar_coupled_packets/MILESTONE.json')))
 ec.put(D/'EVENT_AUDIT.json',out);print(json.dumps(out,indent=2),flush=True)
if __name__=='__main__':main()
