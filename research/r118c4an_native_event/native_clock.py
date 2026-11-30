"""Actual native photo-event clock and independent joined history audit."""
import event_clock as ec
from pathlib import Path
import numpy as np,json,math
D=Path(__file__).resolve().parent
def attach(v,ev):
 assert np.array_equal(v['time_s'],ev[:,0])
 assert np.all(np.diff(ev[:,1])>0)
 return dict(v,photo=ev[:,1])
def match(A,B,key,q=None):
 lo=max(A[key][0],B[key][0]);hi=min(A[key][-1],B[key][-1]);assert hi>lo
 q=np.linspace(lo,hi,2049) if q is None else q
 keys=['a','time_s','zbar','x_HII','temperature_K','tau','proxy','event']
 return q,{k:ec.interp(B[key],B[k],q)-ec.interp(A[key],A[k],q) for k in keys}
def clock(v,a0,step=1):
 q=ec.exposure(v,a0,step);q['event']=q['photo']-q['photo'][0]
 assert q['event'][0]==0 and np.all(np.diff(q['event'])>0)
 return q
def main():
 run=ec.load(D/'RUN.json')['rows'];old=ec.load(ec.Y/'RUN.json')['rows'];prevraw=np.load(ec.Y/'EVENT_CLOCK.npz');assert ec.sha(ec.Y/'EVENT_CLOCK.npz')==ec.load(ec.Y/'EVENT_CLOCK.json')['raw_sha']
 data={};gates={};joins={};raw={}
 for row in run:
  c=row['case'];p=next(r for r in old if r['case']==c);f=ec.S/c/'history.csv';led=ec.S/c/'ledgers.csv'
  assert ec.sha(f)==row['manifest']['history.csv'] and ec.sha(led)==row['manifest']['ledgers.csv']
  prev=ec.previous(p);curr=ec.arrays(f.read_bytes());gates[c],ev=ec.ledger(led,row['summary']['delta_counts']['accepted']);prev=attach(prev,prevraw[c+'_native_photo_event_value']);curr=attach(curr,ev)
  joins[c]={k:float(curr[k][0]-prev[k][-1]) for k in curr};assert all(v==0 for v in joins[c].values()),joins
  assert row['summary']['start_counts']==p['summary']['end_counts'] and row['exit']==10 and row['summary']['delta_counts']['rejects']==0
  data[c]={k:np.r_[prev[k],curr[k][1:]] for k in curr};assert np.all(np.diff(data[c]['photo'])>0);raw[c+'_native_photo_event_value']=ev
 A,B=data['ZERO'],data['PLUS'];a0=max(A['a'][0],B['a'][0]);a1=max(r['summary']['a_start'] for r in run);results={}
 for label,anchor in [('combined',a0),('new_anchor',a1)]:
  U,V=clock(A,anchor),clock(B,anchor);out={}
  for key in ['a','time_s','event','tau','proxy']:
   q,o=match(U,V,key);raw[label+'_'+key]=q
   for k,v in o.items():raw[label+'_'+key+'_'+k]=v
   out[key]={k:ec.stats(v) for k,v in o.items()}
  a=raw[label+'_a'];nu=ec.interp(U['a'],U['event'],a);nv=ec.interp(V['a'],V['event'],a);ok=(nv>=U['event'][0])&(nv<=U['event'][-1]);a,nu,nv=a[ok],nu[ok],nv[ok]
  xu=ec.interp(U['a'],U['x_HII'],a);xv=ec.interp(V['a'],V['x_HII'],a);xm=ec.interp(U['event'],U['x_HII'],nv);d=xv-xu;chem=xv-xm;shift=xm-xu;assert np.max(abs(d-chem-shift))<1e-16
  raw.update({label+'_decomp_a':a,label+'_total':d,label+'_same_event':chem,label+'_event_shift':shift})
  q=raw[label+'_event'];full=match(U,V,'event',q)[1];dec={}
  for step in [2,4,8]:
   u,v=clock(A,anchor,step),clock(B,anchor,step);z=q[q<=min(u['event'][-1],v['event'][-1])];ids=np.searchsorted(q,z);dif=match(u,v,'event',z)[1]
   dec[str(step)]={k:ec.stats(val-full[k][ids])['maxabs'] for k,val in dif.items()}
  result=dict(anchor_a=float(anchor),event_domain=[float(q[0]),float(q[-1])],observables=out,decomposition=dict(total=ec.stats(d),same_event=ec.stats(chem),event_shift=ec.stats(shift),defect=float(np.max(abs(d-chem-shift)))),decimation=dec,proxy_comparison={case:dict(end_event=float(v['event'][-1]),end_proxy=float(v['proxy'][-1]),difference=ec.stats(v['proxy']-v['event']),relative_end=float((v['proxy'][-1]-v['event'][-1])/v['event'][-1])) for case,v in [('ZERO',U),('PLUS',V)]})
  results[label]=result
 np.savez_compressed(D/'NATIVE_CLOCK.npz',**raw);j=dict(scope='actual native cumulative photo_events_0_per_H on two joined T2 segments; anchored event count vs integrated rate/neutral proxy, no gauge-independent claim',gates=gates,joins=joins,results=results,raw_sha=ec.sha(D/'NATIVE_CLOCK.npz'),prior_sha=ec.sha(ec.Y/'EVENT_CLOCK.npz'))
 ec.put(D/'NATIVE_CLOCK.json',j);print(json.dumps(j,indent=2),flush=True)
if __name__=='__main__':main()
