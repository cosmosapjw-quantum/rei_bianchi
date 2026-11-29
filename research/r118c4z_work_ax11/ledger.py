"""Verify native stable-work promotion against previous byte-bound raw native trajectory."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent;B=Path.home()/'worktrees/bass-r109-native-20261124/research';N=B/'r118c4z_rate_live_line';Y=B/'r118c4y_incremental_source';P=D.parent/'r118c4n_dg_jvp'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 old=json.loads((Y/'BUILD.json').read_text());new=json.loads((N/'BUILD.json').read_text());assert all(old['parity'].values()) and new['exit']==0 and new['stable_work']
 parity={};dif={}
 for name in ['history','external','matter','stock']:
  p=P/('base_'+name+'.csv');q=N/('run_'+name+'.csv');assert sha(q)==new['files'][name+'.csv']
  a=np.genfromtxt(p,delimiter=',',names=True);b=np.genfromtxt(q,delimiter=',',names=True);assert a.dtype.names==b.dtype.names and a.shape==b.shape
  parity[name]=sha(p)==sha(q);dif[name]={k:float(np.max(abs(a[k]-b[k]))) for k in a.dtype.names if a[k].dtype.kind=='f' and np.any(a[k]!=b[k])}
 h=np.genfromtxt(N/'run_history.csv',delimiter=',',names=True);o=np.genfromtxt(P/'base_history.csv',delimiter=',',names=True)
 # Reconstruct actual cumulative secondary work from accepted fine half maps (not estimator).
 work=json.loads((D/'BIRTH_WORK.json').read_text());rows=work['fine_calls'];checks=[]
 for i in range(1,len(h)):
  # Coupler calls twice per accepted outer step. second call supplies accepted state.
  step=rows[2*i-1];previous=h['secondary_work'][i-1];current=h['secondary_work'][i]
  # Cooling work is also included; compare raw/stable difference, not total to DG alone.
  d=float((current-o['secondary_work'][i])-(previous-o['secondary_work'][i-1]));expected=step['stable']-step['raw']
  checks.append(dict(step=i,ledger_increment_difference=d,expected_DG_difference=expected,absolute_gap=abs(d-expected)))
 assert max(abs(h['ledger']))<1e-8 and max(abs(h['gauss']))<1e-9 and h['accepted'][-1]==4 and h['rejected'][-1]==0
 out=dict(raw_reference_source='C4Y verified byte parity with C4N',new_build_sha=sha(N/'BUILD.json'),raw_file_parity=parity,changed_columns=dif,accepted=4,rejected=0,max_total_ledger_eV_H=float(max(abs(h['ledger']))),max_raw_total_ledger_eV_H=float(max(abs(o['ledger']))),max_gauss=float(max(abs(h['gauss']))),work_increment_crosschecks=checks,actual_H_pair=work['actual_H_pair'],scope='isolated native stable DG work replaces raw formula; actual four macro steps and H pair; total ledger remains binary64 and can be limited by other terms')
 (D/'LEDGER.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
