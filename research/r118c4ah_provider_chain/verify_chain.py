from pathlib import Path
import json,hashlib,numpy as np,provider as p
D=Path(__file__).resolve().parent;S=D/'capture_NATIVE.log'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read():
 meta={};base={};nodes={};dirs={};fd={};grid={};refused=[]
 for line in S.open():
  a=line.strip().split(',');tag=a[0]
  if tag=='C4AH_CHAIN':meta[int(a[1])]=np.array(a[2:],float)
  elif tag=='C4AH_BASE':base[int(a[1])]=np.array(a[4:],float)
  elif tag=='C4AH_GRID':grid[int(a[1])]=(float(a[2]),int(a[3]))
  elif tag=='C4AH_NODE':nodes.setdefault(int(a[1]),[]).append((int(a[2]),np.array(a[3:],float)))
  elif tag=='C4AH_DIRECTION':dirs[int(a[1]),int(a[2])]=np.array(a[3:],float)
  elif tag=='C4AH_FD':fd[int(a[1]),int(a[2]),float(a[3])]=np.array(a[4:],float)
  elif tag=='C4AH_REFUSED':refused.append(a)
 return meta,base,nodes,dirs,fd,grid,refused
def main():
 meta,base,nodes,dirs,fd,grid,refused=read();assert len(meta)==4;rows=[];arr={};probes=[]
 for id,z in meta.items():
  nh,nhe,dt,a,*q=z;u=np.array(q);ns=np.stack([v for _,v in sorted(nodes[id])]);x,d0,cov=ns.T;dl,n=grid[id];assert n==len(x)==1024;tc=base[id][1];bb=base[id][4]
  arr[f'{id}_meta']=z;arr[f'{id}_nodes']=ns;arr[f'{id}_native_base']=base[id]
  jacs=[];jfd=[]
  for j in range(5):
   v=dirs[id,j];vv,der,stock,dstock,stats=p.run(u,v,nh,nhe,dt,tc,bb,x,d0,cov,dl);assert len(vv)==len(base[id])==32
   prim_idx=list(range(10))+list(range(17,32));pr=np.max(abs(vv[prim_idx]-base[id][prim_idx])/np.maximum(abs(base[id][prim_idx]),1e-280));assert pr<5e-12,(id,j,pr)
   qpar=abs(vv[10:13]-base[id][10:13])/np.maximum(abs(base[id][10:13]),1e-280)
   source=der[13:17];ladder=[];best=None
   for eps in [1e-3,1e-5,1e-7]:
    if (id,j,eps) not in fd or (id,j,-eps) not in fd:ladder.append(dict(eps=eps,status='NATIVE_REFUSED'));continue
    f=(fd[id,j,eps]-fd[id,j,-eps])/(2*eps);guard=p.smooth_guard(u,v,eps,nh,nhe,dt,tc,x)
    # Normalize by actual directional source size; absolute errors remain visible.
    scale=np.maximum(abs(source),1e-40);rel=abs(f[13:17]-source)/scale;norm=np.linalg.norm(f[13:17]-source)/max(np.linalg.norm(source),1e-40)
    rat=dict(eps=eps,status='SMOOTH_CELL' if guard else 'BRANCH_CROSSING',source_fd=f[13:17].tolist(),source_relative=rel.tolist(),source_abs_error=abs(f[13:17]-source).tolist(),vector_relative=float(norm),primitive_fd=f[:10].tolist(),q_fd=f[10:13].tolist())
    ladder.append(rat)
    if guard and (best is None or norm<best['vector_relative']):best=rat
   assert best is not None,(id,j,'NO_SMOOTH_STEP')
   row=dict(id=id,direction=j,primitive_primal_relative=float(pr),spectral_primal_relative=qpar.tolist(),source=vv[13:17].tolist(),source_derivative=source.tolist(),residual_derivative=(v-source).tolist(),stats=stats,best_step=best['eps'],best_relative=best['source_relative'],best_vector_relative=best['vector_relative'],ladder=ladder)
   row['zero_direction']=bool(np.all(v==0));row['finite_source_pass']=bool(best['vector_relative']<=3e-5 and max(best['source_relative'])<=1e-4);rows.append(row)
   arr[f'{id}_{j}_derivative']=der;arr[f'{id}_{j}_source_fd']=np.array(best['source_fd']);arr[f'{id}_{j}_stock_derivative']=dstock
   if j<4 and v[j]!=0:jacs.append(source/v[j]);jfd.append(np.array(best['source_fd'])/v[j])
   print(id,j,'primitive',pr,'source',source,'best',best['eps'],best['source_relative'],'pass',row['finite_source_pass'],flush=True)
  if len(jacs)!=4:
   probes.append(dict(id=id,status='DEGENERATE_COORDINATE_DIRECTIONS',reason='two helium fractions are exactly zero; native directions preserve the physical boundary'))
   continue
  J=np.eye(4)-np.array(jacs).T;Jfd=np.eye(4)-np.array(jfd).T
  # Matched correction on a fixed material residual, with physical scaling.
  rhs=np.array([1e-9*u[0],-1e-9*u[1],1e-9*u[2],1e-9*u[3]]);delta=np.linalg.solve(J,-rhs);deltafd=np.linalg.solve(Jfd,-rhs)
  probes.append(dict(id=id,jacobian_condition=float(np.linalg.cond(J)),jacobian_relative=float(np.linalg.norm(J-Jfd)/np.linalg.norm(J)),correction_relative=float(np.linalg.norm(delta-deltafd)/max(np.linalg.norm(delta),1e-300)),rhs=rhs.tolist(),delta=delta.tolist(),scope='same captured local nonphoto residual linear solve, prescribed diagnostic rhs; not full production Newton iteration'))
  arr[f'{id}_jacobian']=J;arr[f'{id}_jacobian_fd']=Jfd
 np.savez_compressed(D/'CHAIN.npz',**arr)
 out=dict(rows=rows,refused=refused,local_solve_probes=probes,all_finite_source_pass=all(r['finite_source_pass'] for r in rows),capture_sha=sha(S),provider_sha=sha(D/'provider.py'),spectral_dependency_sha=sha(p.Y/'spectral_jvp.py'),scope='complete fixed-spectrum nonphoto source derivative on captured native material states; Newton production unchanged')
 (D/'CHAIN.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');assert not refused
 print('SUMMARY',len(rows),out['all_finite_source_pass'],max(r['primitive_primal_relative'] for r in rows),max(r['best_vector_relative'] for r in rows))
if __name__=='__main__':main()
