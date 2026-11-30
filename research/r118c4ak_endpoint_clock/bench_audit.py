from pathlib import Path
import json, numpy as np, hashlib, gzip, math
D=Path(__file__).resolve().parent
Y=D.parent/'r118c4aj_branch_newton'
def load(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def arr(p):return np.genfromtxt(p,delimiter=',',names=True,dtype=float)
def rel(a,b):return float(np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-300))
def main():
 j=load(D/'BENCH.json');b=load(D/'BUILD.json');assert len(j['rows'])==2 and j['build_sha']==sha(D/'BUILD.json')
 assert hashlib.sha256(gzip.decompress((D/'NATIVE_BINARY.gz').read_bytes())).hexdigest()==b['binary_sha']
 data={};rows={}
 for r in j['rows']:
  case=r['case'];assert r['exit']==0 and sha(D/(case+'_time.txt'))==r['time_sha']
  for name,check in r['files'].items():assert sha(D/(case+'_'+name))==check
  ret=dict(x.split('=',1) for x in (D/(case+'_RETURN.txt')).read_text().splitlines() if '=' in x)
  assert ret['status']=='COMPLETE' and int(ret['accepted'])==8 and int(ret['rejected'])==0
  h=arr(D/(case+'_history.csv'));o=arr(Y/(case+'_history.csv'));assert len(h)==9 and len(o)==8
  assert np.all(np.diff(h['a'])>0) and h['accepted'][-1]==8
  ll=(D/(case+'_NATIVE.log')).read_text().splitlines(); ep=[x.split(',') for x in ll if x.startswith('C4AK_ENDPOINT,')];assert len(ep)==1
  prev,end,target,realized=map(float,ep[0][1:5]);assert prev<realized<=end and end==target==realized==h['a'][-1]
  prefix={key:float(np.max(abs(h[key][:len(o)]-o[key]))) for key in h.dtype.names if np.isfinite(h[key]).all() and np.isfinite(o[key]).all()}
  data[case]=h;rows[case]=dict(return_status=ret,endpoint=[prev,end,target,realized,int(ep[0][5])],end_ulp_distance=int(abs(np.float64(end).view(np.int64)-np.float64(realized).view(np.int64))),prior_prefix_maxabs=prefix,analytic_uses=sum(x.strip()=='C4AI_USED' for x in ll),fallback_markers=sum('C4AI_FALLBACK' in x for x in ll),wall_s=r['seconds'])
 a,c=data['analytic8'],data['control8'];assert np.array_equal(a['a'],c['a'])
 cols=['xHII','xHeII','xHeIII','T','h','primary','thermal','binding','N','ledger','proper_s']
 parity={k:dict(maxabs=float(np.max(abs(a[k]-c[k]))),relative_norm=rel(a[k],c[k])) for k in cols}
 result=dict(summary=dict(complete=True,accepted_each=8,control_rhs=int(rows['control8']['return_status']['rhs']),analytic_rhs=int(rows['analytic8']['return_status']['rhs']),analytic_uses=rows['analytic8']['analytic_uses'],fallback_markers=rows['analytic8']['fallback_markers'],wall_speedup=rows['control8']['wall_s']/rows['analytic8']['wall_s'],endpoint_ulp_distance=rows['analytic8']['end_ulp_distance'],xHII_maxabs=parity['xHII']['maxabs'],T_maxabs=parity['T']['maxabs']),runs=rows,parity=parity,scope='matched 8-step native diagnostic on same cfg, source and target; no isolated speed benchmark or general production admission')
 (D/'BENCH_AUDIT.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result['summary'],indent=2))
if __name__=='__main__':main()
