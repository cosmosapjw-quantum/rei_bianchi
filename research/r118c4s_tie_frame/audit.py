"""Raw long-double array, source identity, pressure and duplicate audit."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';Q=D.parent/'r118c4r_stock_chain'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=np.longdouble)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
def main():
 r=json.loads((D/'TIE.json').read_text());z=np.load(D/'TIE.npz');p=P/'base_dg_22.txt'
 assert r['source_sha']==sha(p) and r['dual_sha']==sha(D/'wide.cpp') and r['prior_sha']==sha(Q/'stock.cpp') and len(r['rows'])==4 and len(r['observable'])==4
 rows=[]
 for x in r['rows']:
  k=f"{x['case']}_{x['direction']}";J=z[k+'_J'];Pj=z[k+'_pressure'];s=z[k+'_pressure_stock'];o=z[k+'_pressure_orientation'];assert rel(s+o,Pj)<1e-14
  assert x['energy']<1e-12 and x['dual_primal_gap']<1e-10
  for t in x['tests']:
   fd=z[f"{k}_{t['eps']:g}_fd"];assert abs(rel(fd,J)-t['array_relative'])<1e-12
  best=min(x['tests'],key=lambda t:t['array_relative']);v=(z[f"{k}_{best['eps']:g}_fd"]-J).reshape(2,32,129);power=np.sum(v*v,axis=(0,1));idx=np.argsort(-power)[:5]
  rows.append(dict(case=x['case'],direction=x['direction'],best_array=best['array_relative'],best_pressure=min(t['pressure_relative'] for t in x['tests']),source_primal_gap=x['source_primal_gap'],top_error_channels=[dict(index=int(i),fraction=float(power[i]/power.sum())) for i in idx]))
 for x in r['observable']:
  Y=z['obs_'+x['case']];S=Y-np.eye(3,dtype=np.longdouble)*np.trace(Y)/3;assert rel(S,np.array(x['pressure_stf']))<1e-15 and x['energy']<1e-12
 add=rel(z['obs_combined'],z['obs_diagonal']+z['obs_off_diagonal']);assert abs(add-r['observable_additivity'])<1e-15 and add<1e-10
 partial=np.load(D/'PARTIAL.npz');assert all(np.array_equal(partial[k],z[k]) for k in partial.files) and json.loads((D/'PARTIAL.json').read_text())['rows']==r['rows']
 out=dict(rows=rows,observable_additivity=add,nonadditivity={k:rel(z[k+'_1_J'],-z[k+'_-1_J']) for k in ['captured_normalized','paired']},duplicate=dict(npz=sha(D/'PARTIAL.npz'),json=sha(D/'PARTIAL.json'),arrays=len(partial.files)),scope='same-source long-double finite comparisons; near-tie minus array remains unresolved, no stronger native primal claim',artifact_sha256={f.name:sha(f) for f in D.iterdir() if f.is_file() and f.suffix in ('.py','.cpp','.json','.npz','.log') and f.name not in ['AUDIT.json','PARTIAL.npz','PARTIAL.json']})
 (D/'AUDIT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='artifact_sha256'},indent=2))
if __name__=='__main__':main()
