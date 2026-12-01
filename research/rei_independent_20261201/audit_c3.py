from pathlib import Path
import json,csv,numpy as np,hashlib,gzip,re,math,os
Q=Path(__file__).resolve().parent
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def open_csv(p):
 if p.exists():return p.open()
 return gzip.open(str(p)+'.gz','rt')
def read_table(p):
 with open_csv(p) as f:
  h=f.readline().strip().split(',');v=np.loadtxt(f,delimiter=',',ndmin=2)
 assert v.shape[1]==len(h) and np.all(np.isfinite(v))
 return dict(zip(h,v.T))
fields=['xHII','xHeII','xHeIII','xe','T','N','U','J2','GammaH','GammaHeI','GammaHeII']
floors=dict(xHII=1e-7,xHeII=1e-7,xHeIII=1e-7,xe=1.243904055128545e-7,T=.01,N=1e-8,U=1e-8,J2=1e-10,GammaH=1e-25,GammaHeI=1e-25,GammaHeII=1e-25)
E=json.loads((Q/'C3_EXECUTION.json').read_text())
assert len(E['lanes'])==13 and all(v['exit']==0 for v in E['lanes'])
assert E['exe_sha']==json.loads((Q/'NATIVE_BUILD.json').read_text())['exe_sha']
for c,v in E['anchors'].items():assert v==sha(Q/f'{c}_anchor.txt')
raw={};steps={};all_files=[]
def check(v):
 assert v['a'][0]==.1506 and v['a'][-1]==.1517 and np.all(np.diff(v['a'])>0)
 assert np.all(np.diff(v['time_s'])>0)
 assert np.all((v['xHII']>=0)&(v['xHII']<=1)) and np.all(v['xHeII']>=0) and np.all(v['xHeIII']>=0) and np.all(v['xHeII']+v['xHeIII']<=1)
 assert np.all(v['T']>0) and np.all(v['N']>=0) and np.all(v['U']>=0)
 assert np.all(np.abs(v['Nres'])<1e-8*np.maximum(v['sourceN'],1))
 assert np.all(np.abs(v['Ures'])<1e-8*np.maximum(v['sourceU'],1))
 assert np.all(np.abs(v['J1'])<1e-12*np.maximum(v['U'],1e-30))
 return dict(max_Nres=float(np.max(np.abs(v['Nres']))),max_Ures=float(np.max(np.abs(v['Ures']))),max_J1_over_U=float(np.max(np.abs(v['J1'])/v['U'])))
for v in E['lanes']:
 name=v['name'];log=(Q/f'C3_{name}.log').read_text();m=re.search(r'accepted=(\d+) rejected=(\d+)',log);assert m
 if name.startswith('single_'):
  c=name.split('_')[1];path=Q/f'{c}_independent.csv';a=read_table(path);s=check(a)
  assert np.max(a['metric'])<6.25e-7
  assert len(a['a'])==int(m[1])+1
  raw.setdefault('independent',{})['Z' if c=='ZERO' else 'P']=a
  steps[name]=dict(accepted=int(m[1]),rejected=int(m[2]),rhs=int(a['rhs'][-1]),seconds=v['seconds'],**s)
 else:
  path=Q/f'pair_{name}.csv';a=read_table(path);z={k[2:]:vv for k,vv in a.items() if k.startswith('Z_')};p={k[2:]:vv for k,vv in a.items() if k.startswith('P_')};s=check(z);t=check(p)
  assert np.array_equal(z['a'],p['a']) and len(z['a'])==int(m[1])+1
  target=float(v['command'][-2])
  assert np.max(a['metric_Z'])<target and np.max(a['metric_P'])<target
  if name.startswith('paired'):assert np.max(a['paired_local'])<.002
  steps[name]=dict(accepted=int(m[1]),rejected=int(m[2]),rhs=int(a['rhs_Z'][-1]+a['rhs_P'][-1]),seconds=v['seconds'],max_metric=float(max(np.max(a['metric_Z']),np.max(a['metric_P']))),max_paired_local=float(np.max(a['paired_local'])),Z=s,P=t)
  raw[name]={'Z':z,'P':p}
 all_files.append(path)
# Explicit same-anchor stock/source and time-slice identity to preserved lift rows.
base=raw['base_T1']
for name,case in raw.items():
 for c,v in case.items():
  for k in ['xHII','xHeII','xHeIII','T']:assert v[k][0]==base[c][k][0],(name,c,k)
  for k in ['N','U','GammaH','GammaHeI','GammaHeII','heatH','heatHeI','heatHeII']:
   assert abs(v[k][0]-base[c][k][0])<5e-12*max(abs(base[c][k][0]),1e-30),(name,c,k)
qa=np.linspace(.1506,.1517,513)
qt=np.linspace(max(v['time_s'][0] for p in raw.values() for v in p.values()),min(v['time_s'][-1] for p in raw.values() for v in p.values()),513)
assert qt[-1]>qt[0]
data=dict(a=qa,t=qt)
endpoints={}
for name,p in raw.items():
 ep={}
 for k in fields:
  ep[k]=dict(Z=float(p['Z'][k][-1]),P=float(p['P'][k][-1]),R=float(p['P'][k][-1]-p['Z'][k][-1]))
  for coord,grid in [('a',qa),('t',qt)]:
   vals={}
   for case,v in p.items():
    xx=np.log(v['a']) if coord=='a' else v['time_s'];qq=np.log(grid) if coord=='a' else grid
    vals[case]=np.interp(qq,xx,v[k]);data[f'{name}_{coord}_{k}_{case}']=vals[case]
   data[f'{name}_{coord}_{k}_R']=vals['P']-vals['Z']
 endpoints[name]=ep
comparisons={}
for low,high in [('independent','base_T0'),('paired_T0','base_T0'),('base_T0','base_T1'),('base_T1','base_T2'),('E32_T1','base_T1'),('E64_T1','E32_T1'),('S32_T1','base_T1'),('E32S32_T1','E32_T1'),('A16_T1','base_T1'),('A32_T1','A16_T1'),('E32S32A16_T1','E32S32_T1')]:
 comp={}
 for coord in ['a','t']:
  for k in fields:
   rr=data[f'{low}_{coord}_{k}_R'];ref=data[f'{high}_{coord}_{k}_R'];d=np.abs(rr-ref);mask=np.abs(ref)>floors[k]
   comp[f'{coord}_{k}']=dict(max_abs=float(np.max(d)),max_individual=float(max(np.max(np.abs(data[f'{low}_{coord}_{k}_{c}']-data[f'{high}_{coord}_{k}_{c}'])) for c in ['Z','P'])),above_floor=int(mask.sum()),misses=int(np.count_nonzero(mask&(d>.1*np.abs(ref)))),max_relative_above_floor=float(np.max(d[mask]/np.abs(ref[mask]))) if mask.any() else None)
 comparisons[low+'__'+high]=comp
# Interaction of transport grid and injection quadrature, separate from primary pair gate.
interaction={k:float(np.max(np.abs(data[f'E32S32_T1_a_{k}_R']-data[f'E32_T1_a_{k}_R']-data[f'S32_T1_a_{k}_R']+data[f'base_T1_a_{k}_R']))) for k in fields}
np.savez_compressed(Q/'C3_CURVES.npz',**data)
packet={}
for root,execution in [('packet_runs','PACKET_EXECUTION.json'),('packet_tight_runs','PACKET_TIGHT_EXECUTION.json')]:
 ex=json.loads((Q/execution).read_text()); assert len(ex)==16
 pairs={};refusals=[]
 for v in ex:
  p=Q/root/v['name'];c=v['name'].split('_')[0]
  rows=list(csv.DictReader((p/f'{c}_RESULT.csv').open()));fail=list(csv.DictReader((p/f'{c}_REFUSALS.csv').open()))
  assert (len(rows)==1 and not fail) or (not rows and len(fail)==1) or v['exit']!=0
  if not rows:
   refusals.append(dict(name=v['name'],exit=v['exit'],detail=fail));continue
  assert v['exit']==0
  r={k:float(x) for k,x in rows[0].items() if k not in ['case','lane']}
  assert r['a_end']==.1517 and r['accepted']==r['split'] and r['reject']==0
  assert abs(r['N_defect'])<1e-8*max(1,r['source_N']) and abs(r['U_defect'])<1e-8*max(1,r['source_U'])
  assert r['survival_rel']<2e-12 and r['compress_feature_rel']<=10**(-(int(r['bins'])-20000))+5e-12
  assert all(np.isfinite(x) for x in r.values())
  pairs.setdefault(v['name'][len(c)+1:],{})[c]=r
 for name,v in pairs.items():
  if set(v)=={'ZERO','PLUS'}:v['R']={k:v['PLUS'][k]-v['ZERO'][k] for k in ['xHII','xHeII','xHeIII','T','N','U','Gamma_HI','Gamma_HeI','Gamma_HeII','boundary_N']}
 packet[root]=dict(attempts=len(ex),completed=sum(len([c for c in v if c!='R']) for v in pairs.values()),refused=refusals,pairs=pairs)
assert packet['packet_runs']['completed']==10 and len(packet['packet_runs']['refused'])==6
assert packet['packet_tight_runs']['completed']==16 and not packet['packet_tight_runs']['refused']
# Compress actual trajectories, verify complete raw-byte round trip before deleting redundant raw.
manifest={}
for p in all_files:
 dst=Path(str(p)+'.gz')
 if p.exists():
  digest=sha(p);size=p.stat().st_size
  with p.open('rb') as f,dst.open('wb') as g,gzip.GzipFile(fileobj=g,mode='wb',compresslevel=5,mtime=0) as h:
   for b in iter(lambda:f.read(1<<20),b''):h.write(b)
  x=hashlib.sha256()
  with gzip.open(dst,'rb') as f:
   for b in iter(lambda:f.read(1<<20),b''):x.update(b)
  assert x.hexdigest()==digest;p.unlink()
 else:
  x=hashlib.sha256();size=0
  with gzip.open(dst,'rb') as f:
   for b in iter(lambda:f.read(1<<20),b''):x.update(b);size+=len(b)
  digest=x.hexdigest()
 manifest[dst.name]=dict(raw_sha256=digest,raw_bytes=size,archive_sha256=sha(dst),archive_bytes=dst.stat().st_size)
result=dict(scope='actual same-case common anchors, fixed external density-fixed LRS geometry; 513 new local fixed-a and fixed-time queries, NOT original AX11 grid; packet fixed-a endpoint only; inherited stock coarse and pre-anchor history unresolved',steps=steps,endpoints=endpoints,comparisons=comparisons,interaction=interaction,packet=packet,trajectory_manifest=manifest,curve_sha=sha(Q/'C3_CURVES.npz'))
(Q/'C3_RESULT.json').write_text(json.dumps(result,indent=2,allow_nan=False))
print('C3 AUDIT PASS',len(E['lanes']),sum(x['rhs'] for x in steps.values()),'native RHS')
for name,v in endpoints.items():print(name,'HII',v['xHII'],'T',v['T']['R'],'U',v['U']['R'])
for name,v in comparisons.items():print(name,'HII fixed-a',v['a_xHII'],'HII fixed-t',v['t_xHII'])
for root,v in packet.items():
 print(root,'completed',v['completed'],'refused',len(v['refused']))
 for name,r in v['pairs'].items():
  if 'R' in r:print(name,'R',r['R']['xHII'],'ZERO',r['ZERO']['xHII'],'N boundary',r['ZERO']['boundary_N'],'max U defect',max(abs(r[c]['U_defect']) for c in ['ZERO','PLUS']))
