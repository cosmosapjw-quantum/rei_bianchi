"""Restore preserved C4AH raw payload for read-only analysis, without new evolution.
Usage: python3 restore_ax11.py --output ABSENT_DIRECTORY
Then compare.py reads the default /home/cosmosapjw/r118c4ah_rei_ax11_run path.
"""
from pathlib import Path
import argparse,json,hashlib,tarfile,tempfile
D=Path(__file__).resolve().parent
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);args=ap.parse_args();dest=Path(args.output).resolve();assert not dest.exists(),'refuse to overwrite existing directory';run=json.loads((D/'RUN.json').read_text())
 # Validate source parts before creating the restore destination.
 for row in run['rows']:
  for p in row['parts']:
   src=D/p['name'];assert src.stat().st_size==p['bytes'] and sha(src)==p['sha']
 dest.mkdir(parents=True)
 for row in run['rows']:
  case=dest/row['case'];case.mkdir()
  with tempfile.TemporaryFile() as stream:
   h=hashlib.sha256()
   for p in row['parts']:
    with (D/p['name']).open('rb') as f:
     for b in iter(lambda:f.read(1<<20),b''):h.update(b);stream.write(b)
   assert h.hexdigest()==row['archive_sha'];stream.seek(0)
   with tarfile.open(fileobj=stream,mode='r:gz') as t:
    seen={}
    for member in t.getmembers():
     assert member.isfile() and not member.name.startswith('/') and '..' not in Path(member.name).parts and member.name in row['manifest']
     raw=t.extractfile(member).read();digest=hashlib.sha256(raw).hexdigest();assert digest==row['manifest'][member.name];seen[member.name]=digest
     target=case/member.name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    assert seen==row['manifest']
  print(row['case'],len(seen),row['archive_sha'],flush=True)
if __name__=='__main__':main()
