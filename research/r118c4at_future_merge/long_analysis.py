from pathlib import Path
import json,csv,math,hashlib
D=Path(__file__).resolve().parent;L=D/'long_span65536'
def main():
 m=json.loads((L/'LONG_RUN.json').read_text());out=[]
 for name,h in m['files'].items():assert hashlib.sha256((L/name).read_bytes()).hexdigest()==h
 for case in ['ZERO','PLUS']:
  status=next(r for r in m['rows']if r['case']==case);assert status['exit']==0
  raw=list(csv.DictReader((L/(case+'_COUPLED.csv')).open()));assert len(raw)==3
  rr=[{k:(v if k in ('case','lane')else float(v))for k,v in r.items()}for r in raw];ref=rr[0];assert ref['lane']=='packet_16'
  for r in rr:
   assert r['stock_parity_error']==0 and all(math.isfinite(v)for k,v in r.items()if k not in ('case','lane'))
   assert abs(r['N_defect'])<1e-8*max(1.,r['N0']+r['source_N'])
   assert abs(r['U_defect'])<1e-8*max(1.,r['U0']+r['source_U'])
   assert abs(r['photon_N_defect'])<1e-9*(r['N0']+r['source_N'])
   assert abs(r['photon_U_defect'])<1e-9*(r['U0']+r['source_U'])
   if r['lane']=='future_16_6':assert r['forecast_feature_relative']<=1e-6+5e-12
   out.append(dict(case=case,span=65536,split=256,lane=r['lane'],a_end=r['a_end'],packets=int(r['packets']),dx=r['xHII']-ref['xHII'],dT_K=r['T']-ref['T'],photo_HI_relative=(r['photo_HI']-ref['photo_HI'])/ref['photo_HI'],boundary_N=r['boundary_N'],forecast_feature_relative=r['forecast_feature_relative'],forecast_splits=int(r['forecast_splits']),N_balance_abs=abs(r['N_defect']),U_balance_abs=abs(r['U_defect']),wall_s=r['wall_s'],same_step_wall_ratio=ref['wall_s']/r['wall_s']))
 result=dict(status='SCOPED_NUMERICALLY_CHECKED',assertion_tested='6 nonlinear coupled same-source16 rows at65536 native-next-step-equivalent span,split256',opportunities=m['opportunities'],rows=out,conclusion='Initial stock/source threshold crossings exist, but no within-current-class forecast partition split was realized. Future feature compression changes final packet counts and has similar physical errors; guard-driven improvement is not established.',nonclaims=['No global nonlinear bound','No matched-accuracy timing claim','No replacement of original native production/refinement acceptance'],run_sha=hashlib.sha256((L/'LONG_RUN.json').read_bytes()).hexdigest())
 (L/'ANALYSIS.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
