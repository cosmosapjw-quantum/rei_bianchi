"""Audit the time mesh, threshold-only cross-method agreement and signed spectral response."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.interpolate import PchipInterpolator

PIN = "50fa4aeeb506692ce072573abf54fd3b28141fc1"
REF = "research/rei_rust_integrated_20261202/reference/THREE_LEVEL"
FIELDS = ("x_HII", "x_HI", "x_HeI", "x_HeII", "x_HeIII", "xe_per_H", "temperature_K")
CLOCKS = {"fixed_a": "a", "fixed_t": "time_s"}


def load_pair(directory, cells, steps, query, receipt, label):
    responses = {}
    for case in ("ZERO", "PLUS"):
        path = directory / f"{case}_{cells}.csv"
        raw = path.read_bytes()
        history = np.genfromtxt(io.BytesIO(raw), names=True, delimiter=",")
        h, y, z = [history[k] for k in ("xHII", "xHeII", "xHeIII")]
        assert len(history) == steps + 1 and history["a"][0] == 1/21 and history["a"][-1] == .2
        assert np.isfinite(history.view("f8")).all()
        assert np.all((h >= 0) & (h <= 1) & (y >= 0) & (z >= 0) & (y + z <= 1 + 1e-13) & (history["T"] > 0))
        ledgers = {k: float(max(abs(history[k]) / np.maximum(1., history[n])))
                   for k, n in (("Nres","sourceN"), ("Ures","sourceU"), ("photUres","sourceU"))}
        assert max(ledgers.values()) < 1e-8 and max(history["maxRoot"]) <= 1e-13
        assert max(history["fallback"]) == 0
        receipt[f"{label}/{case}"] = {"sha256": hashlib.sha256(raw).hexdigest(),
                                      "root_linf": float(max(history["maxRoot"])),
                                      "ledgers": ledgers, "newton_rhs": int(history["rhs"][-1]),
                                      "steps": steps, "cells": cells}
        fields = np.stack((h, 1-h, 1-y-z, y, z, history["xe"], history["T"]))
        for name, key in CLOCKS.items():
            assert np.all(np.diff(history[key]) > 0)
            values = PchipInterpolator(history[key], fields, axis=1, extrapolate=False)(query[name])
            assert values.shape == (7, 611) and np.isfinite(values).all()
            if case == "ZERO":
                responses[name] = -values
            else:
                responses[name] += values
    return responses


def agreement(old, new, floor):
    active = abs(new) >= floor[:, None]
    err = abs(new - old)
    rel = np.divide(err, abs(new), out=np.zeros_like(err), where=active)
    failed = active & (rel >= .1)
    return {"active": int(active.sum()), "miss": int(failed.sum()),
            "max_relative_active": float(rel.max()),
            "field_max_abs": dict(zip(FIELDS, err.max(axis=1).tolist())),
            "field_max_relative_active": dict(zip(FIELDS, rel.max(axis=1).tolist())),
            "field_misses": dict(zip(FIELDS, failed.sum(axis=1).tolist()))}


def run(repo, root, threshold, output):
    def git(suffix):
        return subprocess.check_output(["git", "-C", repo, "show", PIN + ":" + REF + suffix])
    query_file = np.load(io.BytesIO(git(".npz")))
    query = {k: query_file[k+"_coordinate"] for k in CLOCKS}
    reference = json.loads(git(".json"))["rows"]
    floors = {k: np.array([reference[k]["observables"][f]["floor"] for f in FIELDS]) for k in CLOCKS}
    receipt, histories = {}, {}
    for grid in (512, 1024, 2048):
        for scheme, directory in (("imex", root/"campaign"), ("midpoint", threshold)):
            name = f"{scheme}_C{grid}_T16384"
            histories[name] = load_pair(directory, grid, 16384, query, receipt, name)
    for nt in (8192, 32768):
        name = f"imex_C512_T{nt}"
        histories[name] = load_pair(root/f"time{nt}", 512, nt, query, receipt, name)
    tests = {}
    for low, high in ((512, 1024), (1024, 2048)):
        tests[f"spectral_{low}_{high}"] = (f"imex_C{low}_T16384", f"imex_C{high}_T16384")
    for low, high in ((8192, 16384), (16384, 32768)):
        tests[f"temporal_{low}_{high}"] = (f"imex_C512_T{low}", f"imex_C512_T{high}")
    for grid in (512, 1024, 2048):
        tests[f"cross_method_{grid}"] = (f"midpoint_C{grid}_T16384", f"imex_C{grid}_T16384")
    report = {"rei": PIN, "vigilode": "27840896398b03efe64ba6f3da196741b3421047",
              "fields": FIELDS, "rule": "active at high resolution if abs(D_high)>=native floor; miss if abs(D_high-D_low)>=0.10*abs(D_high)",
              "checks":receipt, "comparisons":{}}
    for test, (lo, hi) in tests.items():
        report["comparisons"][test] = {k:agreement(histories[lo][k], histories[hi][k], floors[k]) for k in CLOCKS}
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for key, clocks in report["comparisons"].items():
        print(key, [(v["miss"], v["active"], v["max_relative_active"]) for v in clocks.values()])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("repo", "run_root", "threshold_midpoint", "out_json"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    run(args.repo, args.run_root, args.threshold_midpoint, args.out_json)
