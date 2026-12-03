"""Repeat the finite-ray and equal-redshift shear diagnostics from original inputs."""
from pathlib import Path
import argparse
import json
import sys
import numpy as np
import pandas as pd

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",required=True,type=Path)
    parser.add_argument("--output",type=Path,default=Path(__file__).with_name("path_shear_checks.json"))
    args=parser.parse_args()
    data=args.data.resolve()
    sys.path.insert(0,str(data))
    from receiver import ray,rates,history
    red=7.; offset=200.; inner=1.
    r={"path_coordinate":"c*(t-t_em) in proper Mpc, continuing the same homogeneous gas",
       "z_em":red,"u_kms":offset,"inner_path_pMpc":inner,"quadrature_order":8,
       "outer_path_pMpc":{},"shear_amplitude_at_z20":{}}
    for end in (10,15,20,30,50):
        t0,tax,ttr=[np.exp(-ray(q,mu,np.array([offset]),begin=inner,end=end,
                                 order=8,ae=1/(1+red)))[0]
                    for q,mu in ((0,1),(.01,1),(.01,0))]
        r["outer_path_pMpc"][end]={"T_FLRW":t0,"T_axial":tax,"T_transverse":ttr,"direction_pp":100*(tax-ttr)}
    df=pd.read_csv(data/"inputs/five_case_abundances.csv.gz")
    ref=df[df.q_ref==0]
    for q in (.005,.01):
        pos=df[df.q_ref==q]; neg=df[df.q_ref==-q]
        assert np.array_equal(pos.zbar,ref.zbar) and np.array_equal(neg.zbar,ref.zbar)
        r["shear_amplitude_at_z20"][q]={
            "max_abs_delta_Ye_plus_from_FLRW":max(abs(pos.Y_e.to_numpy()-ref.Y_e.to_numpy())),
            "max_abs_delta_Ye_plus_minus":max(abs(neg.Y_e.to_numpy()-pos.Y_e.to_numpy()))}
    h,s=rates(1/8,.01)
    r["z7_expansion"]={"mean_kms_Mpc":h,"shear_kms_Mpc":s,"fractional_axial_minus_transverse":3*s/h}
    assert abs(r["outer_path_pMpc"][10]["T_FLRW"]-.6754189435)<1e-9
    assert abs(r["outer_path_pMpc"][20]["T_FLRW"]-.6602065138)<1e-9
    assert all(v["max_abs_delta_Ye_plus_minus"]<8e-15 for v in r["shear_amplitude_at_z20"].values())
    args.output.write_text(json.dumps(r,indent=2)+"\n")

if __name__=="__main__": main()
