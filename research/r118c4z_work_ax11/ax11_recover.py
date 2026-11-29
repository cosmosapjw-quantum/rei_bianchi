import sys
from ax11_resume import *
def main():
 inputs=json.loads((D/'AX11_INPUT.json').read_text())['inputs']
 loc=TMP/'ax11_production_segment'
 assert sha(loc)==json.loads((D/'AX11_INPUT.json').read_text())['binary_sha']
 def run(c):
  a=inputs[c];out=TMP/c
  cmd=[str(loc),str(D/(c+'_start_config.cfg')),str(D/(c+'_start_checkpoint.txt')),str(out),c,'2048','120']
  assert 'SEGMENT_ACCEPTED_BOUNDARY' in (out/'RETURN.txt').read_text()
  rc=json.loads((out/'segment_summary.json').read_text())['exit_code']
  st=time.monotonic()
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
  return dict(case=c,command=cmd,exit=rc,seconds=z['process_wall_s_at_summary'],summary=z,archive_sha=sha(arc),manifest=manifest,end_sha=sha(out/'checkpoint.end.txt'))
 with ThreadPoolExecutor(2) as ex:rows=list(ex.map(run,['ZERO','PLUS']))
 write(D/'AX11_RUN.json',dict(rows=rows,scope='bounded new accepted T2 continuation, original zbar4 not reached, original AX11 incomplete'))
 print(json.dumps([{k:v for k,v in r.items() if k!='manifest'} for r in rows],indent=2),flush=True)
if __name__=='__main__':main()
