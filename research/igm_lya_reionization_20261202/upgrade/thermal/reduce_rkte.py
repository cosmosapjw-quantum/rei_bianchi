"""Compare coupled thermal-feedback runs and repeat the finite, evolving IGM screen."""
import argparse
import importlib.util
import json
from pathlib import Path
import numpy as np
from reduce_budget import CHANNELS, digest

NH0 = 1.8981984507346786e-7  # median n_H a^3 in original five-case background, cm^-3
CASES = ("BASE","FESC_025")

def screen(state,ray):
    a=state["a"]
    d=(a,state["time_s"],np.zeros_like(a),NH0/a**3,1-state["xHII"],state["T"])
    return float(np.exp(-ray(0.,1.,200.,begin=1.,end=10.,order=8,ae=1./8,history_data=d))[0])

def main():
    p=argparse.ArgumentParser()
    for a in ("native","rkte","receiver_py","output"): p.add_argument(a,type=Path)
    arg=p.parse_args()
    spec=importlib.util.spec_from_file_location("igm_screen",arg.receiver_py)
    recv=importlib.util.module_from_spec(spec);spec.loader.exec_module(recv)
    summary={"nH0_cm3":NH0,"receiver_sha256":digest(arg.receiver_py),"grids":{}}
    curve={}
    for n in (256,512):
        runs={};fine={}
        for case in CASES:
            src=[d/f"{case}-{n}.csv" for d in (arg.native,arg.rkte)]
            base,feedback=[np.genfromtxt(f,delimiter=",",names=True) for f in src]
            assert np.array_equal(base["a"],feedback["a"])
            a=base["a"]; z=1/a-1
            diff=feedback["T"]-base["T"]
            xdiff=base["xHII"]-feedback["xHII"]
            pt=np.argmax(abs(diff))
            with src[1].with_suffix(".log").open() as f:
                step=np.loadtxt((l[6:] for l in f if l.startswith("THERM,")),delimiter=",")
            resid=np.diff(feedback["T"])-step[:,4:].sum(axis=1)
            t0=screen(base,recv.ray);t1=screen(feedback,recv.ray)
            metrics={"sha256_native":digest(src[0]),"sha256_rkte":digest(src[1]),"z7":{
                "T_native_K":float(np.interp(1/8,a,base["T"])),
                "dT_K":float(np.interp(1/8,a,diff)),"dxHI":float(np.interp(1/8,a,xdiff)),
                "Tdirect_native":t0,"Tdirect_feedback":t1,"delta_Tdirect_percentage_points":100*(t1-t0)},
                "max_abs_dT_K":float(abs(diff[pt])),"z_max_abs_dT":float(z[pt]),"end_dT_K":float(diff[-1]),
                "max_step_closure_K":float(max(abs(resid))),"max_cumulative_closure_K":float(max(abs(np.cumsum(resid)))),
                "max_rel_N":float(np.max(abs(feedback["Nres"])/np.maximum(feedback["sourceN"],1.))),
                "max_rel_U":float(np.max(abs(feedback["Ures"])/np.maximum(feedback["sourceU"],1.)))}
            runs[case]=metrics;fine[case]=feedback["T"]
            curve[f"{n}_{case}_dT_K"]=diff[::len(diff)//256]
            curve[f"{n}_{case}_dxHI"]=xdiff[::len(diff)//256]
            curve[f"{n}_z"]=z[::len(diff)//256]
        sd=fine["FESC_025"]-fine["BASE"];i=np.flatnonzero(sd[:-1]*sd[1:]<0).item()
        f=sd[i]/(sd[i]-sd[i+1])
        runs["source_contrast_cross_z"]=float(z[i]*(1-f)+z[i+1]*f)
        summary["grids"][str(n)]=runs
    arg.output.mkdir(exist_ok=True,parents=True)
    (arg.output/"rkte_feedback.json").write_text(json.dumps(summary,indent=2)+"\n")
    np.savez_compressed(arg.output/"rkte_feedback.npz",**curve)

if __name__=="__main__":
    main()
