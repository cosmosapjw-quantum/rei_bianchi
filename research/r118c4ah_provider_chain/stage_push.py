from pathlib import Path
import subprocess as sp,json,datetime,hashlib,sys
R=Path('/home/cosmosapjw/worktrees/rei-htt-thomson-20261124')
D=R/'research/r118c4ah_provider_chain';D.mkdir(exist_ok=True)
stage=sys.argv[1]
def git(*a):return sp.check_output(['git','-C',str(R),*a],text=True).strip()
assert (D/(stage+'.md')).is_file()
assert not any(x.name.endswith('.lock') for x in D.iterdir())
sp.run(['git','-C',str(R),'add','--sparse',str(D)],check=True)
if len(sys.argv)>2:
 for f in sys.argv[2:]:sp.run(['git','-C',str(R),'add','--sparse',f],check=True)
sp.run(['git','-C',str(R),'commit','-m','R118-C4AH REI '+stage+': '+(D/(stage+'.md')).read_text().splitlines()[0].lstrip('# ')],check=True)
branch=git('branch','--show-current');head=git('rev-parse','HEAD');tree=git('rev-parse','HEAD^{tree}')
sp.run(['git','-C',str(R),'push','origin','HEAD:refs/heads/'+branch],check=True)
remote=git('ls-remote','origin','refs/heads/'+branch).split()[0];assert remote==head
row=dict(stage=stage,head=head,tree=tree,remote=remote,time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
with Path('/home/cosmosapjw/r118c4ah_rei_receipts.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
print(json.dumps(row),flush=True)
