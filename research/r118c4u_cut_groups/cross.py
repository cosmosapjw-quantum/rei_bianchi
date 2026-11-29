from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=np.longdouble)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
def main():
 z=np.load(D/'CUTS.npz');r=json.loads((D/'CUTS.json').read_text());A=z['grouped_additive_-1_parts'];rows=[]
 for ep in ['1e-8','1e-10','1e-12']:
  fd=z[f'captured_additive_-1_{ep}_fd'];row=dict(eps=float(ep),direct_relative=rel(fd[0],A[0,1]),common_relative=rel(fd[1],A[1,1]),total_relative=rel(fd.sum(0),A[:,1].sum(0)));rows.append(row)
 out=dict(rows=rows,source_sha=hashlib.sha256((D/'CUTS.npz').read_bytes()).hexdigest(),negative_crossings=[x for x in r['near_crossings'] if x['linear_crossing']<0],scope='compare grouped one-sided derivative to finite original represented secants; no exact infinitesimal derivative proof or production geometry merging')
 (D/'CROSS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
