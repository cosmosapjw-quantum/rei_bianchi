"""New bounded continuation on ext4 from the original source-qualified T2 checkpoints."""
from pathlib import Path
import json,hashlib,subprocess as sp,shutil,time,os,tarfile,resource,gzip,csv
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent;H=Path.home();ROOT=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');TMP=H/'r118c4z_ax11_run'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def main():
 assert not TMP.exists();TMP.mkdir();assert os.statvfs(TMP).f_bavail*os.statvfs(TMP).f_frsize>2**30
 partial=json.loads(sp.check_output(['git','-C',str(D.parents[1]),'show','59785553567e1aac491b43ba4d2547ec1fc980fc:research/rei_ax11_t2_wave_20261118/PARTIAL_T2_ANALYSIS_20261119.json']))
 bind=json.loads((ROOT/'FULL_EXECUTION_BINDING.json').read_text())
 exe=ROOT/'build/release/examples/ax11_production_segment';binary='989aee18e46242cf0af7f4b38fe0859466dfbe4c1560b7cc7d9ae13f54af6329';assert sha(exe)==binary
 loc=TMP/'ax11_production_segment';shutil.copy2(exe,loc);assert sha(loc)==binary
 inputs={}
 for c in ['ZERO','PLUS']:
  original=ROOT/'cases'/c/'segment_000';p=original/'checkpoint.txt';cfg=ROOT/'inputs'/(c+'_T2_BOUND.cfg');source=original/'source_identity.txt'
  prior=partial['rows_and_consistency'][c];assert sha(p)==prior['checkpoint_sha256'];assert sha(cfg)==bind['cases'][c]['config_sha256'];assert sha(source)==partial['sources'][c]['source_identity_sha256']
  for suffix,path in [('checkpoint.txt',p),('config.cfg',cfg),('source_identity.txt',source)]:shutil.copyfile(path,D/(c+'_start_'+suffix))
  inputs[c]=dict(checkpoint_sha=sha(p),config_sha=sha(cfg),source_sha=sha(source),counts=prior['checkpoint_count'],prior_wall=prior['checkpoint_wall_s'],caps=bind['cases'][c]['caps'])
 write(D/'AX11_INPUT.json',dict(binary_sha=binary,bind_sha=sha(ROOT/'FULL_EXECUTION_BINDING.json'),inputs=inputs,new_accepted_cap_per_case=2048,new_wall_cap_per_case=120,automatic_retries=0,prior_debit='preserved; prior ENOSPC failure unchanged'))
 def run(c):
  a=inputs[c];out=TMP/c
  cmd=[str(loc),str(D/(c+'_start_config.cfg')),str(D/(c+'_start_checkpoint.txt')),str(out),c,'2048','120']
  st=time.monotonic()
  with (D/(c+'_native.log')).open('w') as f:rc=sp.run(cmd,env=os.environ|{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'},stdout=f,stderr=sp.STDOUT,timeout=150).returncode
  z=json.loads((out/'segment_summary.json').read_text())
  assert rc==10 and z['checkpoint_saved'] and z['error']=='NONE' and z['finalization_error']=='NONE' and z['delta_counts']['accepted']==2048 and not z['scientific_endpoint_reached'],(rc,z)
  assert z['start_counts']['accepted']==a['counts']['accepted'] and z['start_counts']['trials']==a['counts']['trials'] and z['start_counts']['rhs_evaluations']==a['counts']['rhs_evaluations'],(z['start_counts'],a['counts'])
  assert sha(out/'source_identity.start.txt')==sha(out/'source_identity.end.txt')==a['source_sha']
  assert sha(out/'checkpoint.start.txt')==a['checkpoint_sha'] or sha(out/'input_checkpoint.txt')==a['checkpoint_sha']
  # Retain every byte of generated result; no raw data discarded.
  arc=D/(c+'_new_segment.tar.gz');manifest={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
  with tarfile.open(arc,'w:gz',compresslevel=4) as t:
   for f in sorted(manifest):t.add(out/f,arcname=f)
  with tarfile.open(arc) as t:
   assert set(t.getnames())==set(manifest)
   for f in manifest:assert hashlib.sha256(t.extractfile(f).read()).hexdigest()==manifest[f]
  # Small direct analysis files and checkpoint for reuse.
  for f in ['segment_summary.json','checkpoint.end.txt','RETURN.txt','history.csv','ledgers.csv']:
   if f.endswith('.csv'):(D/(c+'_'+f+'.gz')).write_bytes(gzip.compress((out/f).read_bytes(),mtime=0))
   else:shutil.copyfile(out/f,D/(c+'_'+f))
  return dict(case=c,command=cmd,exit=rc,seconds=time.monotonic()-st,summary=z,archive_sha=sha(arc),manifest=manifest,end_sha=sha(out/'checkpoint.end.txt'))
 with ThreadPoolExecutor(2) as ex:rows=list(ex.map(run,['ZERO','PLUS']))
 write(D/'AX11_RUN.json',dict(rows=rows,scope='bounded new accepted T2 continuation, original zbar4 not reached, original AX11 incomplete'))
 print(json.dumps([{k:v for k,v in r.items() if k!='manifest'} for r in rows],indent=2),flush=True)
if __name__=='__main__':main()
