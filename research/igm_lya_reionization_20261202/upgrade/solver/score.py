"""Score full native trajectories on original clocks, components, masks and thresholds.

Inputs are pairs of {ZERO,PLUS}_<cells>.csv[.gz] in --data. The original
611 matched query coordinates and floors are read from the pinned Git object.
"""
from pathlib import Path
import argparse, gzip, io, subprocess, hashlib,json
import numpy as np
from scipy.interpolate import PchipInterpolator
PIN="50fa4aeeb506692ce072573abf54fd3b28141fc1"
REF="research/rei_rust_integrated_20261202/reference/THREE_LEVEL"
FIELDS=['x_HII','x_HI','x_HeI','x_HeII','x_HeIII','xe_per_H','temperature_K']
def score(repo, data, levels):
    def owner(ext):
        return subprocess.check_output(['git','-C',str(repo),'show',PIN+':'+REF+ext])
    native=np.load(io.BytesIO(owner('.npz')))
    spec=json.loads(owner('.json'))['rows']
    responses={}; checks={}; history_hash={}
    coords={'fixed_a':'a','fixed_t':'time_s'}
    for n in levels:
        for variant in ['ZERO','PLUS']:
            fn=data/f'{variant}_{n}.csv'
            if fn.exists(): raw=fn.read_bytes()
            else:raw=gzip.decompress(fn.with_suffix('.csv.gz').read_bytes())
            d=np.genfromtxt(io.BytesIO(raw),delimiter=',',names=True)
            h=d['xHII']; y=d['xHeII']; z=d['xHeIII']
            assert len(d)==16385 and d['a'][0]==1/21 and d['a'][-1]==.2
            assert np.isfinite(d.view('f8')).all() and np.all(np.diff(d['a'])>0) and np.all(np.diff(d['time_s'])>0)
            assert np.all((h>=0)&(h<=1)&(y>=0)&(z>=0)&(y+z<=1+1e-13)&(d['T']>0))
            ledgers={k:float(np.max(abs(d[k])/np.maximum(1,d[norm]))) for k,norm in [('Nres','sourceN'),('Ures','sourceU'),('photUres','sourceU')]}
            assert max(ledgers.values())<1e-8
            checks[f'{variant}_{n}']={'ledgers':ledgers,'max_root':float(max(d['maxRoot'])),'fallback':int(d['fallback'][-1]),'remaps':int(d['remaps'][-1])}
            history_hash[f'{variant}_{n}']=hashlib.sha256(raw).hexdigest()
            fields=np.stack([h,1-h,1-y-z,y,z,d['xe'],d['T']])
            for name,key in coords.items():
                interp=PchipInterpolator(d[key],fields,axis=1,extrapolate=False)(native[name+'_coordinate'])
                assert np.isfinite(interp).all() and interp.shape==(7,611)
                if variant=='ZERO':responses[n,name]=-interp
                else:responses[n,name]+=interp
    report={'base_pin':PIN,'cells':levels,'steps':16384,'angles':8,'gauss_order':3,'checks':checks,'native_csv_sha256':history_hash,'comparisons':{}}
    arr={}
    for name in coords:
        floor=np.array([spec[name]['observables'][k]['floor'] for k in FIELDS])[:,None]
        arr[name+'_coords']=native[name+'_coordinate']
        arr[name+'_floor']=floor[:,0]
        arr[name+'_response']=np.stack([responses[n,name] for n in levels])
        for lo,hi in zip(levels[:-1],levels[1:]):
            dhi=responses[hi,name]; err=abs(dhi-responses[lo,name]); act=abs(dhi)>=floor; miss=act & (err>=.1*abs(dhi))
            report['comparisons'].setdefault(f'{lo}_{hi}',{})[name]={'active':int(act.sum()),'miss':int(miss.sum()),'field_failures':dict(zip(FIELDS,map(int,miss.sum(1)))),'max_relative_active':float(max(err[act]/abs(dhi[act]))),'max_inactive_floor_units':float(np.max(np.where(~act,err/floor,0)))}
    return report,arr
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for arg in ['repo','data','out']: ap.add_argument('--'+arg,type=Path,required=True)
    ap.add_argument('--levels',type=int,nargs='+',required=True)
    args=ap.parse_args(); report,arr=score(args.repo,args.data,args.levels)
    args.out.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
    np.savez_compressed(args.out.with_suffix('.npz'),**arr)
    print(json.dumps({k:{c:v['miss'] for c,v in r.items()} for k,r in report['comparisons'].items()}))
