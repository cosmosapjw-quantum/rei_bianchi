"""Export exact native z=7 input segments bracketing the 0–20 pMpc interval."""
import argparse
from pathlib import Path
import numpy as np
from scipy import constants
from scipy.integrate import cumulative_trapezoid

def export(data, imex, output):
    from receiver import rates
    out = {}
    for geom, shear in [('ZERO',0), ('PLUS',0.01)]:
        names = [(f'midpoint{n}', data/f'{geom}_{n}.csv') for n in (512,1024,2048,4096)]
        names += [('imex2048', imex/f'{geom}_2048.csv')]
        for tag, path in names:
            d = np.genfromtxt(path, names=True, delimiter=',', usecols=('a', 'time_s', 'xHII', 'T'))
            a, t = d['a'], d['time_s']
            h, s = rates(a, shear)
            b = cumulative_trapezoid(s/h, np.log(a), initial=0)
            r = (t - np.interp(1/8,a,t))*constants.c/(constants.parsec*1e6)
            ix = slice(np.searchsorted(r,0)-1, np.searchsorted(r,20)+1)
            coordinate = np.array([a[ix], t[ix], b[ix]])
            key = geom+'_atb'
            if key in out:
                np.testing.assert_array_equal(out[key],coordinate)
            out[key] = coordinate
            out[f'{geom}_{tag}'] = np.array([1-d['xHII'][ix], d['T'][ix]])
    np.savez_compressed(output,**out)

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--imex',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    v=p.parse_args()
    export(v.data,v.imex,v.out)
