"""Exact checkpoint continuation from C4AZ; no original-mount writes or retry."""
from pathlib import Path
import json,hashlib,subprocess as sp,shutil,time,os,tarfile,gzip
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ba_mixed_controller';H=Path.home();TMP=H/'r118c4bb_rei_ax11_run'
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
 assert TMP.is_dir()
 bind=json.loads((D/'INPUT.json').read_text());inputs=bind['inputs'];loc=TMP/'ax11_production_segment'
 assert sha(loc)==bind['binary_sha']
 old=json.loads((Y/'RUN.json').read_text())
 for c in ['ZERO','PLUS']:
  assert sha(D/(c+'_start_checkpoint.txt'))==inputs[c]['checkpoint_sha']
  assert sha(D/(c+'_start_config.cfg'))==inputs[c]['config_sha']
  assert sha(D/(c+'_start_source_identity.txt'))==inputs[c]['source_sha']
  assert not (TMP/(c+'_segment.tar.gz')).exists()
 def run(c):
  a=inputs[c];out=TMP/c;cmd=[str(loc),str(D/(c+'_start_config.cfg')),str(D/(c+'_start_checkpoint.txt')),str(out),c,'65536','240']
  st=time.monotonic();timefile=D/(c+'_time.txt')
  receipt=(D/(c+'_native.log')).read_text();z0=json.loads((out/'segment_summary.json').read_text());rc=z0['exit_code']
  assert f'Exit status: {rc}' in timefile.read_text() and f'exit={rc}' in receipt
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
 write(D/'RUN.json',dict(rows=rows,scope='actual original T2 continuation; packaging recovered from completed native outputs without any new execution; accepted/rejected counters preserved'))
 print([(r['case'],r['summary']['end_counts'],r['summary']['a_end'],r['archive_bytes']) for r in rows],flush=True)
if __name__=='__main__':main()
