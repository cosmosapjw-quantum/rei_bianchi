"""Crop native photoionization-history pairs for the z=7 direct-beam recheck.

Run on native AX12 runs with 1,024 spectral cells and 16,384 time steps.
Integrate b on the full time grid before cropping. Lengths are proper Mpc.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy import constants
from scipy.integrate import cumulative_trapezoid
from receiver import rates


def export(source, output):
    fields = {}
    hashes = {}
    for geom, shear in (("ZERO", 0.), ("PLUS", .01)):
        for scenario in ("BASE", "FESC_025"):
            name = f"{scenario}_{geom}_1024_16384.csv"
            path = source / name
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            data = np.genfromtxt(path, delimiter=",", names=True,
                                 usecols=("a", "time_s", "xHII", "T"))
            a, t = data["a"], data["time_s"]
            h, s = rates(a, shear)
            b = cumulative_trapezoid(s / h, np.log(a), initial=0.)
            length = (t-np.interp(1/8, a, t))*constants.c/(1e6*constants.parsec)
            interval = slice(np.searchsorted(length, 0.)-1, np.searchsorted(length, 20.)+1)
            fields[scenario+"_"+geom] = np.stack((a, t, b, 1.-data["xHII"], data["T"]))[:, interval]
    np.savez_compressed(output, **fields)
    output.with_suffix(".json").write_text(json.dumps(hashes, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    export(args.source, args.output)
