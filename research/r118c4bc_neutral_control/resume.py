"""Exact checkpoint continuation from C4AZ; no original-mount writes or retry."""
from pathlib import Path
import json,hashlib,subprocess as sp,shutil,time,os,tarfile,gzip
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4bb_residual_newton';H=Path.home();TMP=H/'r118c4bc_rei_ax11_run'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def members(p):
 with tarfile.open(p) as t:
  return {m.name:hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
def main():
 assert not TMP.exists();TMP.mkdir();assert shutil.disk_usage(TMP).free>10*2**30
 old=json.loads((Y/'RUN.json').read_text());bind=json.loads((Y/'INPUT.json').read_text())
 orig=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1/build/release/examples/ax11_production_segment');loc=TMP/'ax11_production_segment'
 raw=gzip.decompress((Y.parent/'r118c4aa_ax11_increment/AX11_BINARY.gz').read_bytes());assert hashlib.sha256(raw).hexdigest()==bind['binary_sha'];loc.write_bytes(raw);loc.chmod(0o700);assert sha(loc)==bind['binary_sha'];assert sha(orig)==bind['binary_sha']
 inputs={}
 for row in old['rows']:
  c=row['case'];z=row['summary'];p=Y/(c+'_checkpoint.end.txt');cfg=Y/(c+'_start_config.cfg');source=Y/(c+'_start_source_identity.txt');assert sha(p)==row['end_sha'];assert sha(cfg)==bind['inputs'][c]['config_sha'];assert sha(source)==bind['inputs'][c]['source_sha']
  h=hashlib.sha256()
  for part in row['parts']:
   q=Y/part['name'];assert q.stat().st_size==part['bytes'] and sha(q)==part['sha'];h.update(q.read_bytes())
  assert h.hexdigest()==row['archive_sha']
  for f,q in [('checkpoint.txt',p),('config.cfg',cfg),('source_identity.txt',source)]:shutil.copy2(q,D/(c+'_start_'+f))
  assert z['end_counts']['accepted']+65536<=z['case_caps']['accepted']
  inputs[c]=dict(checkpoint_sha=sha(p),config_sha=sha(cfg),source_sha=sha(source),counts=z['end_counts'],prior_wall=z['cumulative_wall_s'],caps=z['case_caps'],previous_archive_sha=row['archive_sha'])
 write(D/'INPUT.json',dict(binary_sha=sha(loc),parent_run_sha=sha(Y/'RUN.json'),parent_input_sha=sha(Y/'INPUT.json'),inputs=inputs,new_accepted_per_case=65536,fresh_wall_cap=240,automatic_retries=0,prior_CPU='historical failure debit preserved; C4Z CPU not measured separately; do not reset counters'))
 def run(c):
  a=inputs[c];out=TMP/c;cmd=[str(loc),str(D/(c+'_start_config.cfg')),str(D/(c+'_start_checkpoint.txt')),str(out),c,'65536','240']
  st=time.monotonic();timefile=D/(c+'_time.txt')
  with (D/(c+'_native.log')).open('w') as f:rc=sp.run(['/usr/bin/time','-v','-o',str(timefile),*cmd],env=os.environ|{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'},stdout=f,stderr=sp.STDOUT,timeout=275).returncode
  z=json.loads((out/'segment_summary.json').read_text())
  assert ((rc==10 and z['status'] in ['SEGMENT_WALL_BOUNDARY','SEGMENT_ACCEPTED_BOUNDARY']) or (rc==0 and z['status']=='SCIENTIFIC_ENDPOINT_ZBAR4' and z['scientific_endpoint_reached'])) and z['checkpoint_saved'] and z['error']=='NONE' and z['finalization_error']=='NONE' and 0<z['delta_counts']['accepted']<=65536 and z['delta_counts']['rejects']>=0 and z['maximum_accepted_local_metric_this_segment']<=6.25e-7,(rc,z)
  assert z['fresh_evolution_wall_s']<=240.1 and all(z['end_counts'][k]<=a['caps'][cap] for k,cap in [('accepted','accepted'),('trials','trials'),('rhs_evaluations','rhs')]) and z['cumulative_wall_s']<=a['caps']['wall_s']
  assert z['start_counts']==a['counts'],(z['start_counts'],a['counts'])
  assert sha(out/'source_identity.start.txt')==sha(out/'source_identity.end.txt')==a['source_sha'];assert sha(out/'input_checkpoint.txt')==a['checkpoint_sha']
  arc=TMP/(c+'_segment.tar.gz');manifest={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
  with tarfile.open(arc,'w:gz',compresslevel=4) as t:
   for f in sorted(manifest):t.add(out/f,arcname=f)
  assert members(arc)==manifest and arc.stat().st_size<95*2**20
  parts=[]
  with arc.open('rb') as stream:
   j=0
   while (chunk:=stream.read(32*2**20)):
    p=D/f'{c}_segment.part{j:03d}';p.write_bytes(chunk);parts.append(dict(name=p.name,bytes=p.stat().st_size,sha=sha(p)));j+=1
  h=hashlib.sha256()
  for p in parts:h.update((D/p['name']).read_bytes())
  assert h.hexdigest()==sha(arc)
  for f in ['segment_summary.json','checkpoint.end.txt','RETURN.txt']:shutil.copy2(out/f,D/(c+'_'+f))
  return dict(case=c,command=cmd,exit=rc,wall_archive_s=time.monotonic()-st,summary=z,archive_sha=sha(arc),archive_bytes=arc.stat().st_size,parts=parts,manifest=manifest,end_sha=sha(out/'checkpoint.end.txt'),time_sha=sha(timefile))
 with ThreadPoolExecutor(2) as e:rows=list(e.map(run,['ZERO','PLUS']))
 write(D/'RUN.json',dict(rows=rows,scope='actual original T2 continuation; endpoint state determined by native summary'))
 print([(r['case'],r['summary']['end_counts'],r['summary']['a_end'],r['archive_bytes']) for r in rows],flush=True)
if __name__=='__main__':main()
