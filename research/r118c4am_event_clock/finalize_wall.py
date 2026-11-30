"""Finalize already completed normal wall-capped segments; never invokes solver."""
from pathlib import Path
import hashlib,json,tarfile,shutil,gzip
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent;H=Path.home();T=H/'r118c4am_rei_ax11_run';Y=D.parent/'r118c4al_relational_clock'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def load(p):return json.loads(p.read_text())
def members(p):
 with tarfile.open(p) as t:return {m.name:hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
def main():
 assert not (D/'RUN.json').exists()
 bind=load(D/'INPUT.json');prior=load(Y/'RUN.json')['rows'];assert sha(T/'ax11_production_segment')==bind['binary_sha']==sha(Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1/build/release/examples/ax11_production_segment'))
 assert bind['parent_run_sha']==sha(Y/'RUN.json') and bind['parent_input_sha']==sha(Y/'INPUT.json')
 def run(c):
  a=bind['inputs'][c];p=next(r for r in prior if r['case']==c);out=T/c;z=load(out/'segment_summary.json');n=z['delta_counts']['accepted'];ret=dict(x.split('=',1) for x in (out/'RETURN.txt').read_text().splitlines() if '=' in x)
  tf=D/(c+'_time.txt');log=D/(c+'_native.log')
  assert 'Exit status: 10' in tf.read_text() and 'AX11_T2_END' in log.read_text()
  assert z['exit_code']==10 and z['status'] in ['SEGMENT_WALL_BOUNDARY','SEGMENT_ACCEPTED_BOUNDARY'] and z['checkpoint_saved'] and z['error']==z['finalization_error']=='NONE' and not z['scientific_endpoint_reached']
  assert 0<n<=65536 and z['delta_counts']['rejects']==0 and z['start_counts']==a['counts']==p['summary']['end_counts']
  assert z['end_counts']['accepted']-z['start_counts']['accepted']==n and z['end_counts']['trials']-z['start_counts']['trials']==3*n
  assert z['end_counts']['accepted']<=a['caps']['accepted'] and z['end_counts']['trials']<=a['caps']['trials'] and z['end_counts']['rhs_evaluations']<=a['caps']['rhs'] and z['cumulative_wall_s']<=a['caps']['wall_s']
  assert z['fresh_evolution_wall_s']<=240.1 and ret['status']==z['status'] and int(ret['accepted'])==z['end_counts']['accepted']
  assert sha(out/'source_identity.start.txt')==sha(out/'source_identity.end.txt')==a['source_sha'];assert sha(out/'input_checkpoint.txt')==a['checkpoint_sha']==p['end_sha']
  assert sha(D/(c+'_start_config.cfg'))==a['config_sha'] and sha(D/(c+'_start_source_identity.txt'))==a['source_sha']
  arc=T/(c+'_segment.tar.gz');manifest={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
  assert not arc.exists()
  with tarfile.open(arc,'w:gz',compresslevel=4) as t:
   for f in sorted(manifest):t.add(out/f,arcname=f)
  assert members(arc)==manifest and arc.stat().st_size<95*2**20
  parts=[]
  with arc.open('rb') as stream:
   j=0
   while (chunk:=stream.read(32*2**20)):
    f=D/f'{c}_segment.part{j:03d}';assert not f.exists();f.write_bytes(chunk);parts.append(dict(name=f.name,bytes=f.stat().st_size,sha=sha(f)));j+=1
  h=hashlib.sha256()
  for x in parts:h.update((D/x['name']).read_bytes())
  assert h.hexdigest()==sha(arc)
  for f in ['segment_summary.json','checkpoint.end.txt','RETURN.txt']:shutil.copy2(out/f,D/(c+'_'+f))
  cmd=[str(T/'ax11_production_segment'),str(D/(c+'_start_config.cfg')),str(D/(c+'_start_checkpoint.txt')),str(out),c,'65536','240']
  return dict(case=c,command=cmd,exit=10,summary=z,archive_sha=sha(arc),archive_bytes=arc.stat().st_size,parts=parts,manifest=manifest,end_sha=sha(out/'checkpoint.end.txt'),time_sha=sha(tf),native_log_sha=sha(log),finalization='RECOVERED_ALREADY_COMPLETE_WALL_CENSORED_SEGMENT_NO_RERUN')
 with ThreadPoolExecutor(2) as e:rows=list(e.map(run,['ZERO','PLUS']))
 (D/'RUN.json').write_text(json.dumps(dict(rows=rows,scope='exact existing normal wall-censored T2 segments; wrapper assertion rejected fewer than requested steps, no solver restart; endpoint not reached'),indent=2,allow_nan=False)+'\n')
 print([(r['case'],r['summary']['delta_counts'],r['summary']['a_end']) for r in rows],flush=True)
if __name__=='__main__':main()
