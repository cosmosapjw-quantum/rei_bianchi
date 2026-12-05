"""Publish original JSON/NPZ interchange layouts from Rust-computed values."""
import gzip
import hashlib
import json
from pathlib import Path
import struct
from zipfile import ZipFile, ZIP_DEFLATED

CLOCKS={"fixed_a":"a","fixed_t":"time_s"}
COMMON=("active","miss","max_relative_active","field_max_abs","field_max_relative_active","field_misses")


def subset(data,keys):
    return {k:data[k] for k in keys}


def sha(path):
    path=Path(path)
    with (gzip.open(path,"rb") if path.suffix==".gz" else path.open("rb")) as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def npy(values,shape):
    # File serialization only. Values are final Rust f64s in row-major order.
    descriptor=repr({"descr":"<f8","fortran_order":False,"shape":tuple(shape)})
    padding=(-(10+len(descriptor)+1))%64
    header=(descriptor+" "*padding+"\n").encode("ascii")
    return b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+struct.pack(f"<{len(values)}d",*values)


def legacy_outputs(job,result,root):
    root=Path(root)
    def save(name,data):
        (root/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    checks=result["checks"];comparisons=result["comparisons"];history=job["histories"]
    fields=result["fields"];floors=result["floors"]; coords=result["coordinates"]
    pin="50fa4aeeb506692ce072573abf54fd3b28141fc1"
    grids=(512,1024,2048,4096)
    for method in ("baseline","threshold"):
        report=dict(base_pin=pin,cells=grids,steps=16384,angles=8,gauss_order=3,
                    checks={},native_csv_sha256={},comparisons={})
        for n in grids:
            for case in ("ZERO","PLUS"):
                name=f"{case}_{n}"; key=f"{method}/{n}/16384/{case}"
                c=checks[key]
                report["checks"][name]={**subset(c,("ledgers","fallback","remaps")),"max_root":c["root_linf"]}
                report["native_csv_sha256"][name]=sha(history[key]["path"])
        for lo,hi in zip(grids,grids[1:]):
            g=f"{lo}_{hi}"
            report["comparisons"][g]={}
            for c,v in comparisons[f"{method}/{g}"].items():
                report["comparisons"][g][c]={**subset(v,("active","miss","max_relative_active","max_inactive_floor_units")),"field_failures":v["field_misses"]}
        save(f"{method}_ladder.json",report)
        with ZipFile(root/f"{method}_ladder.npz","w",compression=ZIP_DEFLATED) as z:
            for clock in CLOCKS:
                z.writestr(clock+"_coords.npy",npy(coords[clock],(len(coords[clock]),)))
                z.writestr(clock+"_floor.npy",npy(floors[clock],(len(fields),)))
                rows=[v for n in grids for v in result["samples"][f"{method}/{n}"][clock]]
                z.writestr(clock+"_response.npy",npy(rows,(len(grids),len(fields),len(coords[clock]))))
    evidence={}; signed={}
    for key, h in history.items():
        parts=key.split("/")
        if parts[0] in ("threshold","imex") and int(parts[1])<=2048:
            method,n,t,case=parts
            label="midpoint" if method=="threshold" else "imex"
            evidence[f"{label}_C{n}_T{t}/{case}"]={**subset(checks[key],("root_linf","ledgers","newton_rhs","steps")),
                                                  "cells":int(n),"sha256":sha(h["path"])}
    for k,cc in comparisons.items():
        if k.startswith("ax11/"):
            signed[k.split("/")[1]]={c:subset(v,COMMON) for c,v in cc.items()}
    save("full.json",dict(rei=pin,vigilode="27840896398b03efe64ba6f3da196741b3421047",fields=fields,
         rule="active at high resolution if abs(D_high)>=native floor; miss if abs(D_high-D_low)>=0.10*abs(D_high)",
         checks=evidence,comparisons=signed))
    variants={}; signed={}
    for key,h in history.items():
        if key.startswith("ax12/"):
            variants[key.split("/",1)[1]]={**subset(checks[key],("ledgers","root_linf","T_range_K","max_source_ratio_error")),
                                          "sha256":sha(h["path"])}
    for k,cc in comparisons.items():
        if k.startswith("ax12/"):
            _,grids,scenario,label=k.split("/")
            for c,v in cc.items():
                signed.setdefault(grids,{}).setdefault(CLOCKS[c],{}).setdefault(scenario,{})[label]=subset(v,COMMON+("field_active","max_inactive_floor_units"))
    save("ax12_full.json",dict(rei=pin,cells=[256,512,1024],steps_per_cell=16,fields=fields,floors=floors["fixed_a"],
        query_sha256=sha(job["queries"]),checks=variants,refinement=signed))
