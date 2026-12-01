"""Finite physical/numerical audit of new native and diagnostic outputs."""
from pathlib import Path
import csv,json,hashlib,math
D=Path(__file__).resolve().parent
def load(f):return json.loads((D/f).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
 rows=list(csv.DictReader(p.open()))
 return [{k:(v if k in ('case','lane') else float(v))for k,v in r.items()}for r in rows]
def main():
 diag=load('DIAGNOSTIC.json');run=load('RUN.json');ev=load('EVENT_AUDIT.json');three=load('THREE_LEVEL.json');composition=load('COMPOSITION.json')
 rows=[];convergence={};repair_delta={};limits={};fields=['xHII','xHeII','xHeIII','T','photo_HI','photo_HeI','photo_HeII','boundary_N','N','U']
 for case in ['ZERO','PLUS']:
  source=next(r for r in diag['rows']if r['case']==case)
  for name,h in source['files'].items():assert sha(D/name)==h
  rr=read(D/(case+'_COUPLED.csv'));assert len(rr)==19
  old=read(D/'first_direct_ratio'/(case+'_COUPLED.csv'));assert len(old)==len(rr)
  c={}
  for r,o in zip(rr,old):
   assert (r['split'],r['lane'])==(o['split'],o['lane'])
   assert all(math.isfinite(v)for k,v in r.items()if k not in ['case','lane'])
   assert r['stock_parity_error']==0
   assert abs(r['N_defect'])<1e-8*max(1.,r['N0']+r['source_N'])
   assert abs(r['U_defect'])<1e-8*max(1.,r['U0']+r['source_U'])
   ref=next(x for x in rr if x['split']==r['split'] and x['lane']=='packet_16')
   native=next(x for x in rr if x['split']==r['split'] and x['lane']=='native')
   if r['lane']!='native':
    assert abs(r['photon_N_defect'])<1e-9*(r['N0']+r['source_N'])
    assert abs(r['photon_U_defect'])<1e-9*(r['U0']+r['source_U'])
    assert r['compression_N_relative']<1e-11 and r['compression_U_relative']<1e-11
    chi=[13.598434599702,24.587389011,54.41776]
    heat_res=r['absorbed_U']-r['heat']-sum(r[k]*x for k,x in zip(['photo_HI','photo_HeI','photo_HeII'],chi))
    assert abs(heat_res)<1e-9*(r['U0']+r['source_U'])
   else:heat_res=None
   if r['lane'].startswith('future_'):
    tol=10**(-int(r['lane'].split('_')[-1]))
    assert r['forecast_feature_relative']<=tol+5e-12
   item={k:r[k]for k in ['case','split','lane','source_subdivisions','packets','max_packets','rhs','a_end','xHII','T','photo_HI','boundary_N','wall_s','forecast_feature_relative','forecast_splits','rounded_refusals','compression_N_relative','compression_U_relative','max_Newton']}
   item.update(source_matches_packet16=(r['source_subdivisions']==16),dx_vs_packet16_reference=r['xHII']-ref['xHII'],dT_vs_packet16_reference_K=r['T']-ref['T'],photo_HI_relative_vs_packet=(r['photo_HI']-ref['photo_HI'])/ref['photo_HI'],same_step_wall_ratio_packet_over_lane=ref['wall_s']/r['wall_s'],dx_vs_native=r['xHII']-native['xHII'],dT_vs_native_K=r['T']-native['T'],N_defect_abs=abs(r['N_defect']),U_defect_abs_eV_H=abs(r['U_defect']),photon_N_relative=abs(r['photon_N_defect'])/(r['N0']+r['source_N']),photon_U_relative=None if r['lane']=='native' else abs(r['photon_U_defect'])/(r['U0']+r['source_U']),heat_identity_abs=heat_res,stage_event_defect=r['stage_event_defect'])
   rows.append(item)
  for lane in ['packet_16','rate_16_6','future_16_4','future_16_6','future_16_8','native']:
   lv=[next(r for r in rr if r['split']==n and r['lane']==lane)for n in [128,256,512]]
   c[lane]={k:{'delta128_256':lv[1][k]-lv[0][k],'delta256_512':lv[2][k]-lv[1][k],'signed_difference_ratio':(lv[1][k]-lv[0][k])/(lv[2][k]-lv[1][k])if lv[2][k]!=lv[1][k]else None}for k in ['xHII','T','photo_HI','boundary_N']}
  convergence[case]=c
  repair_delta[case]={k:max(abs(r[k]-o[k])for r,o in zip(rr,old))for k in fields}
  assert all(v==0. for v in repair_delta[case].values())
  limits[case]=dict(forecast_partition_splits=sum(int(r['forecast_splits'])for r in rr),current_future_eps6_same_packets=all(next(r['packets']for r in rr if r['split']==n and r['lane']=='rate_16_6')==next(r['packets']for r in rr if r['split']==n and r['lane']=='future_16_6')for n in [128,256,512]))
 gates=sum(g['counts']['PASS']for g in ev['gates'].values());assert gates==2*3*(65536+1)
 assert all(all(x==0 for x in join.values())for joins in ev['joins'].values()for join in joins.values())
 result=dict(status='SCOPED_NUMERICALLY_CHECKED',assertion_tested='38 source-identical coupled diagnostic rows, two exact-native continued segments, finite provider cut regressions and four actual sampled charge histories',scope='Original AX11 full endpoint/refinement admission remains open; future cuts are protected at next discrete geometry samples, with frozen-weight feature bounds. No guard-driven improvement was observed in these smooth diagnostic histories.',native=dict(new_steps=131072,new_gate_count=gates,rows=[dict(case=r['case'],a_end=r['summary']['a_end'],status=r['summary']['status'],accepted=r['summary']['delta_counts']['accepted'],rejects=r['summary']['delta_counts']['rejects'])for r in run['rows']],fixed_a_samples=three['rows']['fixed_a']['samples'],fixed_t_samples=three['rows']['fixed_t']['samples']),diagnostic=dict(rows=rows,temporal_differences=convergence,guard_activity=limits,first_vs_sequential_repair_physical_maxabs=repair_delta,timing_scope='one concurrent-host same-subdivision cost observation; no matched-accuracy performance claim'),independent=composition,hashes={f:sha(D/f)for f in ['RUN.json','DIAGNOSTIC.json','EVENT_AUDIT.json','THREE_LEVEL.json','COMPOSITION.json']})
 (D/'SCIENCE_AUDIT.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
 print(json.dumps({'native':result['native'],'guard':limits,'selected256':[r for r in rows if r['split']==256],'repair':repair_delta},indent=2))
if __name__=='__main__':main()
