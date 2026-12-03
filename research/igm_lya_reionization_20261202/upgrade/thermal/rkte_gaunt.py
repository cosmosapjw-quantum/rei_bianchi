"""Recompute the H II bolometric Gaunt factor used by the coupled native solver.

For Z=1, gamma^2=Ry/(k_B T) and u=h*nu/(k_B T). The bolometric
coefficient is the thermal spectral average int g_ff(gamma^2,u) exp(-u) du.
The quadrature is split at the original 0.2-dex interpolation knots.
"""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from numpy.polynomial.legendre import leggauss

RY_K = 157887.51240199353
HERE = Path(__file__).resolve().parent
LIB_SOURCE = r"""
#include <stddef.h>
extern double gauntff(double gam2,double u);
void integrate_g(double gamma2, size_t n, const double *u, const double *w, double *out){
    double val=0.0;
    for(size_t i=0; i<n; ++i) val+=w[i]*gauntff(gamma2,u[i]);
    *out=val;
}
"""

def quadrature(n):
    bounds=np.r_[np.arange(-16.,1.7,.2),np.log10(60.)]
    node,weight=leggauss(n)
    width=.5*np.diff(bounds)[:,None]
    x=(bounds[:-1,None]+width)+width*node
    u=10.**x
    w=weight*width*np.log(10.)*u*np.exp(-u)
    return u.flatten(),w.flatten()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plasma",type=Path,default=HERE.parents[1]/"pm"/"plasma")
    parser.add_argument("--output",type=Path,default=HERE/"rkte_gaunt.json")
    args=parser.parse_args()
    f=args.plasma/"interpolate_reference.c";tab=args.plasma/"gauntff_merged_Z01.dat"
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (f,tab)}
    expected={"gauntff_merged_Z01.dat":"d13d222d6c8e747015cdd936627418d7c1a5c736bb5191019c62ce46295e40a6",
              "interpolate_reference.c":"0877128b024fa3a187ccf5c699e3bf1545656a3144cb4ba4bd9c2d40bcaea8fd"}
    if hashes != expected: raise ValueError("Hydrogen Gaunt source or table does not match the recorded release")
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"integrate.c";so=Path(tmp)/"gaunt.so"
        src.write_text(LIB_SOURCE)
        subprocess.run(["cc","-shared","-fPIC","-Wl,-Bsymbolic","-O2","-std=gnu11",str(src),str(f.resolve()),"-o",str(so),"-lm"],check=True)
        kernel=ctypes.CDLL(str(so))
        kernel.read_table.argtypes=[ctypes.c_char_p]
        kernel.read_table.restype=None
        kernel.read_table(str(tab.resolve()).encode())
        arr=np.ctypeslib.ndpointer(dtype=np.float64,ndim=1,flags="C_CONTIGUOUS")
        kernel.integrate_g.argtypes=[ctypes.c_double,ctypes.c_size_t,arr,arr,arr]
        kernel.integrate_g.restype=None
        def g(t,q):
            u,w=q;ans=np.empty(1)
            kernel.integrate_g(RY_K/t,len(u),u,w,ans)
            return ans[0]
        q8,q16=quadrature(8),quadrature(16)
        t=np.geomspace(1,1e6,1025)
        computed=np.array([g(v,q16) for v in t])
        stored=np.fromstring((HERE/"rkte_gaunt_table.rs.inc").read_text().strip('[]\n ').strip(','),sep=',')
        if stored.shape!=t.shape: raise ValueError("Coefficient table length mismatch")
        err=float(np.max(abs(computed/stored-1)))
        assert err<2e-12
        held=np.geomspace(1.08,9.75e5,64)
        exact=np.array([g(v,q16) for v in held])
        quadrature_err=float(np.max(abs(np.array([g(v,q8) for v in held])/exact-1)))
        interp_err=float(np.max(abs(np.interp(np.log10(held),np.log10(t),stored)/exact-1)))
        assert quadrature_err<1.e-11 and interp_err<9e-7
        examples={str(int(v)):{"g_RKTE_H":float(g(v,q16)),"g_native":float(1.1+.34*np.exp(-(5.5-np.log10(v))**2/3.))} for v in (8,1000,10000,12000)}
        out={"input_sha256":hashes,"T_grid_K":[1,1000000],"nodes":len(t),"RY_K":RY_K,
             "log_u_domain":[-16.,float(np.log10(60))],"heldout_temperature_checks":len(held),
             "max_relative_difference_vs_used_table":err,"max_relative_table_interpolation_error":interp_err,
             "max_relative_quadrature_error":quadrature_err,"sample":examples}
        args.output.write_text(json.dumps(out,indent=2)+"\n")
        print(json.dumps(out,indent=2))

if __name__=="__main__":
    main()
