from pathlib import Path
import json,hashlib,os,subprocess,concurrent.futures,time
D=Path(__file__).resolve().parent;P=D.parent/'r118c4ba_mixed_controller';X=Path.home()/'rei_full_history_20261201_build/target/release/examples/rei_full_history'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(X)==json.loads((D/'BUILD.json').read_text())['exe_sha']
def run(row):
 name,q,h=row;tag=f'{name}_packet_4096_S32_B20006';d=D/'geometry_runs'/tag;d.mkdir(parents=True,exist_ok=False)
 cfg=(P/'PLUS_start_config.cfg').read_text();assert cfg.count('q_ref=0.01')==cfg.count('same_h=false')==1;cfg=cfg.replace('q_ref=0.01','q_ref='+str(q)).replace('same_h=false','same_h='+str(h).lower())
 p=d/'CONFIG.cfg';p.write_text(cfg)
 ident=P/'PLUS_start_source_identity.txt';path=d/'RESULT.csv';cmd=[str(X),str(p),str(ident),str(path),'packet','4096','32','20006','0'];t=time.monotonic()
 with (d/'RUN.log').open('w') as f:
  try:rc=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=os.environ|{'AX11_CACHE':'1','AX11_LAZY':'1','OPENBLAS_NUM_THREADS':'1','RAYON_NUM_THREADS':'1'},timeout=195).returncode
  except subprocess.TimeoutExpired:rc=124
 j=dict(tag=tag,case=name,q=q,same_h=h,exit=rc,seconds=time.monotonic()-t,argv=cmd,cfg_sha=sha(p),identity_sha=sha(ident),raw_sha=sha(path) if path.exists() else None,log_sha=sha(d/'RUN.log'))
 (d/'RECEIPT.json').write_text(json.dumps(j,indent=2)+'\n');print(tag,rc,j['seconds'],flush=True);return j
with concurrent.futures.ThreadPoolExecutor(3) as pool:r=list(pool.map(run,[('MINUS',-.01,False),('SAMEH',.01,True),('HALF',.005,False)]))
(D/'GEOMETRY_EXECUTION.json').write_text(json.dumps(r,indent=2)+'\n')
