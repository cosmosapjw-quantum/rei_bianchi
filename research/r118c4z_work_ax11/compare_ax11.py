"""Common-domain T2 vs immutable T1 archive; no extrapolation, no rerun."""
from pathlib import Path
import json,gzip,hashlib,tarfile,io
import numpy as np
import pandas as pd
from ax11_resume import sha,write,D
T=Path.home()/'research_backups/rei_ax11_t1_wave_20261116_v1/exports_v1'
fields=['x_HII','x_HeII','x_HeIII','temperature_K','photon_n_per_H','photon_u_eV_per_H']
def main():
 run=json.loads((D/'AX11_RUN.json').read_text());data={};refs={};led={}
 for c in ['ZERO','PLUS']:
  data['T2',c]=pd.read_csv(D/(c+'_history.csv.gz'))
  L=pd.read_csv(D/(c+'_ledgers.csv.gz'))
  gate=L[L.tolerance.notna()];led[c]=dict(rows=len(L),gate_rows=len(gate),value_rows=int((L.status=='VALUE').sum()),all_pass=bool((gate.status=='PASS').all() and len(gate)>0 and ((L.status=='PASS')|(L.status=='VALUE')).all()),max_abs_over_tol=float(np.max(abs(gate.residual)/gate.tolerance)))
  assert led[c]['all_pass']
  arc=T/f'T1_{c}_segment_000.tar.gz';manifest=json.loads(Path(str(arc)+'.manifest.json').read_text());key=f'cases/{c}/segment_000/history.csv'
  with tarfile.open(arc) as t:
   raw=t.extractfile(key).read()
  assert len(raw)==manifest[key]['bytes'] and hashlib.sha256(raw).hexdigest()==manifest[key]['sha256']
  refs[c]=dict(archive=str(arc),member=key,member_sha=manifest[key]['sha256'])
  data['T1',c]=pd.read_csv(io.BytesIO(raw),usecols=['a','time_s']+fields)
  for k in ['T1','T2']:
   assert np.all(np.diff(data[k,c].a)>0) and np.all(np.diff(data[k,c].time_s)>0)
 rows=[];out={}
 for clock in ['a','time_s']:
  lo=max(v[clock].iloc[0] for v in data.values());hi=min(v[clock].iloc[-1] for v in data.values());assert hi>lo
  q=np.linspace(lo,hi,99);out[clock]=q;obs={}
  for field in fields:
   z={k:np.interp(q,v[clock],v[field]) for k,v in data.items()}
   d1=z['T1','PLUS']-z['T1','ZERO'];d2=z['T2','PLUS']-z['T2','ZERO'];dd=d2-d1
   for k,v in z.items():out[f'{clock}_{field}_{k[0]}_{k[1]}']=v
   out[clock+'_'+field+'_D12']=dd
   obs[field]=dict(max_abs_D12=float(abs(dd).max()),max_abs_T2_pair=float(abs(d2).max()),max_abs_T1_pair=float(abs(d1).max()),max_abs_single=float(max(abs(z['T2',c]-z['T1',c]).max() for c in ['ZERO','PLUS'])))
  rows.append(dict(clock=clock,lo=float(lo),hi=float(hi),samples=len(q),observables=obs))
 np.savez_compressed(D/'AX11_OVERLAP.npz',**out)
 write(D/'AX11_OVERLAP.json',dict(rows=rows,ledgers=led,refs=refs,run_sha=sha(D/'AX11_RUN.json'),scope='bounded new T2 segment vs original T1 archive on four-history overlap, not full endpoint or convergence order'))
 print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
