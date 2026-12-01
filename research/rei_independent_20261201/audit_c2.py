from pathlib import Path
import csv,json,hashlib,numpy as np
Q=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return {r['mode']:{k:float(v) for k,v in r.items() if k!='mode'} for r in csv.DictReader(p.open())}
res={"scope":"conditional actual common-anchor positive stock lifts; no unknown spectrum reconstruction; geometry-only no source/chemistry","anchors":{},"regrid":{},"geometry":{},"source":{}}
for c in ['ZERO','PLUS']:
 a=np.genfromtxt(Q/f'{c}_anchor.csv',delimiter=',',names=True)
 assert a['a'][-1]==.1506 and np.all(np.diff(a['a'])>0)
 assert np.all(a['metric'][1:]<6.25e-7)
 assert np.all(a['N']>=0) and np.max(np.abs(a['Nres']))<1e-8 and np.max(np.abs(a['Ures']))<1e-7
 res['anchors'][c]={"a":float(a['a'][-1]),"time_s":float(a['time_s'][-1]),"xHII":float(a['xHII'][-1]),"T":float(a['T'][-1]),"accepted":int(a['step'][-1]),"rhs":int(a['rhs'][-1]),"checkpoint_sha":sha(Q/f'{c}_anchor.txt')}
 g=rows(Q/f'{c}_regrid.csv');b=g['base'];d={}
 for mode,v in g.items():
  assert v['a']==b['a'] and v['xHII']==b['xHII'] and v['T']==b['T']
  dif={k:abs(v[k]-b[k])/max(abs(b[k]) if k not in ('J1','J2') else b['U'],1e-30) for k in ['N','U','J1','J2','GammaH','GammaHeI','GammaHeII','heatH','heatHeI','heatHeII']}
  assert max(dif.values())<5e-12,(c,mode,dif)
  d[mode]=dif
 res['regrid'][c]=d
 g=rows(Q/f'{c}_geometry.csv')
 geo={}
 for mode,v in g.items():
  exact=g[mode.split('_')[0]+'_exact']
  nr=abs(v['N']+v['boundaryN']-b['N']);ur=abs(v['U']+v['boundaryU']+v['work']-b['U'])
  assert nr<5e-12*max(b['N'],1e-30) and ur<5e-12*max(b['U'],1e-30),(c,mode,nr,ur)
  geo[mode]={"N":v['N'],"escaped_N":v['boundaryN'],"escaped_N_error":v['boundaryN']-exact['boundaryN'],"E2_rel":(v['E2']-exact['E2'])/exact['E2'],"sigmaH_rel":(v['sigmaH']-exact['sigmaH'])/exact['sigmaH'],"sigmaHeI_rel":(v['sigmaHeI']-exact['sigmaHeI'])/exact['sigmaHeI'],"heat_rel":(v['heat_sum']-exact['heat_sum'])/exact['heat_sum'],"number_res":nr,"energy_res":ur}
 res['geometry'][c]=geo
 sm=rows(Q/f'{c}_source.csv')
 res['source'][c]={name:{k:(v[k]-sm['base'][k])/max(abs(sm['base'][k]),1e-30) for k in v} for name,v in sm.items()}
 print(c,res['anchors'][c])
 print('max regrid',max(v for m in d.values() for v in m.values()))
 for m in ['base_exact','base_1','base_16','base_128','base_1024','E32_1024','E64_1024']:print(m,geo[m])
 print('source32',res['source'][c]['S32'])
res['sha256']={p.name:sha(p) for p in Q.glob('*_*.csv') if p.name.endswith(('_anchor.csv','_regrid.csv','_geometry.csv','_source.csv'))}
(Q/'C2_RESULT.json').write_text(json.dumps(res,indent=2,allow_nan=False))
print('C2 AUDIT PASS')
