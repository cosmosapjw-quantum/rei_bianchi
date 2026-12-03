"""Fixed zbar=7 direct Lyα transfer across native AX11 frequency cell counts."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import receiver

VELOCITY = np.array([100., 200., 500.])


def prepared(path, q, n0):
    if path.suffix == '.npz':
        with np.load(path, allow_pickle=False) as compact:
            a,t,xhii,temp=compact['PLUS' if q else 'ZERO'].T
    else:
        data = pd.read_csv(path, usecols=['a','time_s','xHII','T'],float_precision='round_trip')
        a,t,xhii,temp=(data[key].to_numpy() for key in ('a','time_s','xHII','T'))
    H,s=receiver.rates(a,q)
    b=cumulative_trapezoid(s/H,np.log(a),initial=0.)
    neutral=1-xhii
    assert len(a)==16385 and np.all(np.diff(a)>0) and np.all(np.diff(t)>0)
    assert a[0]==1/21 and a[-1]==.2 and np.all((neutral>=0)&(neutral<=1)) and min(temp)>0
    return a,t,b,n0/a**3,neutral,temp


def run(new=None):
    native=pd.read_csv(receiver.ROOT/'inputs/five_case_abundances.csv.gz')
    zero=native[native['case']=='ZERO']
    n0=np.median(zero.nH_proper_cm3*zero.a**3)
    path={512:[HERE/f'n512_{s}.csv.gz' for s in ('ZERO','PLUS')],
          1024:[receiver.ROOT/'inputs'/f'hh_{s}.csv.gz' for s in ('ZERO','PLUS')]}
    if new is not None:
        path[2048]=[]
        for s in ('ZERO','PLUS'):
            p=next(p for suffix in ('.csv','.csv.gz') if (p:=new/(s+suffix)).exists())
            path[2048].append(p)
    else:
        path[2048]=[HERE/'n2048_native.npz']*2
    outputs={}
    times={}
    inputs={}
    for cells,files in path.items():
        ts={}
        inputs[cells]={}
        for q,p in zip((0.,.01),files):
            state=prepared(p,q,n0)
            inputs[cells][p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
            if q in times:
                assert all(np.array_equal(x,y) for x,y in zip(times[q],state[:2]))
            else:
                times[q]=state[:2]
            for mu in (0.,1.):
                tau=receiver.ray(q,mu,VELOCITY,order=8,history_data=state)
                t16=receiver.ray(q,mu,VELOCITY,order=16,history_data=state)
                assert np.max(abs(tau-t16))<2e-13
                ts[q,mu]=np.exp(-tau)
        assert np.array_equal(ts[0.,0.],ts[0.,1.])
        outputs[cells]={'PLUS_axial':ts[.01,1.], 'PLUS_transverse':ts[.01,0.],
                        'ZERO':ts[0.,1.], 'D_axis_minus_transverse':ts[.01,1.]-ts[.01,0.],
                        'D_PLUSax_minus_ZEROax':ts[.01,1.]-ts[0.,1.]}
    errors={}
    for coarse,fine in zip(path,list(path)[1:]):
        result={}
        for quantity in outputs[coarse]:
            c=outputs[coarse][quantity]; f=outputs[fine][quantity]
            result[quantity]=dict(signed_fine_minus_coarse=(f-c).tolist(),abs=np.abs(f-c).tolist(),
                                  relative_to_fine=(np.abs(f-c)/abs(f)).tolist())
        errors[f'{coarse}_to_{fine}']=result
    return dict(velocity_offset_kms=VELOCITY.tolist(),redshift_emit=7,inner_pMpc=1.,outer_pMpc=10.,
        n_time_intervals=16384,cell_tallies=list(path),same_clock_grid_exactly_verified=True,
        input_sha256=inputs,output={c:{k:v.tolist() for k,v in row.items()} for c,row in outputs.items()},
        errors=errors)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--n2048-dir',type=Path)
    cli.add_argument('--out',type=Path,default=HERE/'matched_receiver.json')
    args=cli.parse_args()
    result=run(args.n2048_dir)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    for level,row in result['errors'].items():
        print(level,[(k,row[k]['abs'],row[k]['relative_to_fine']) for k in row if k.startswith('D_')])
