"""Reconstruct the REI H/He producer and the original two AX12 perturbations."""
import argparse
import io
from pathlib import Path
import re
import subprocess
import tarfile

PIN = "50fa4aeeb506692ce072573abf54fd3b28141fc1"
HERE = Path(__file__).resolve().parent

def prepare(repo, work):
    work.mkdir(parents=True, exist_ok=False)
    crates = ["rust/rei_integrated", "rust/rei_microphysics"]
    queries = "research/rei_receiver_cells_20261202/queries.csv"
    source = subprocess.check_output(["git","-C",repo,"archive",PIN,*crates,queries])
    with tarfile.open(fileobj=io.BytesIO(source)) as archive:
        archive.extractall(work, filter="data")
    for path in (work/"rust").rglob("*.rs"):
        for relative in re.findall(r'include_(?:str|bytes)!\(\s*"([^"]+)"', path.read_text()):
            target = (path.parent/relative).resolve()
            if not target.exists():
                src = target.relative_to(work.resolve()).as_posix()
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(subprocess.check_output(["git","-C",repo,"show",PIN+":"+src]))
    for patch in (HERE.parent/"solver"/"threshold.patch", HERE/"rei_vigilode.patch"):
        subprocess.run(["git","apply","--check",str(patch)],cwd=work,check=True)
        subprocess.run(["git","apply",str(patch)],cwd=work,check=True)
    crate = work/"rust/rei_integrated"
    def replace(path, old, new):
        src = path.read_text()
        if src.count(old)!=1:
            raise ValueError("Source change cannot be applied: "+str(path))
        path.write_text(src.replace(old,new))
    replace(crate/"src/transport.rs", "pub source: AxbiSource,",
            "pub source: AxbiSource,\n    pub initial_temperature_k: f64,")
    replace(crate/"src/transport.rs", "            source,\n",
            "            source,\n            initial_temperature_k: T0,\n")
    replace(crate/"src/evolution.rs","            T0,\n","            self.initial_temperature_k,\n")
    driver = crate/"examples/ax12.rs"
    driver.write_text((crate/"examples/receiver_cells.rs").read_text())
    replace(driver,"a.len() != 7 && a.len() != 8","a.len() != 9")
    replace(driver,"[MODE]","MODE VARIANT")
    replace(driver,"a[2..].iter()","a[2..8].iter()")
    replace(driver,"let m = Model::new","let mut m = Model::new")
    replace(driver,"    run_mode(", """    match a[8].as_str() {
        "BASE" => {},
        "TGAS20K" => m.initial_temperature_k = 20.0,
        "FESC_025" => m.source = rei_microphysics::axbi_sources::AxbiSource::new(m.nh0, 0.25, 32, n[4]).map_err(|e| format!("{e:?}"))?,
        _ => return Err("unknown scenario".into()),
    };
    run_mode(""")
    return crate

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo",type=Path)
    cli.add_argument("work",type=Path)
    args=cli.parse_args()
    prepare(args.repo.resolve(),args.work.resolve())
