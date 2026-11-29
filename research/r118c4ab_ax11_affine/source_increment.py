"""All 13 actual prepared-source output increments.
Capture-based independent replay of native scheme2; not production patch.
Different node topology is explicitly separated; tiny control is not re-prepared.
"""
from pathlib import Path
import sys,json,hashlib,math,importlib.util
import numpy as np,mpmath as mp
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4aa_ax11_increment';P=D.parent/'r118c4k_moving_nodes';S=P/'1024_4_base.log'
spec=importlib.util.spec_from_file_location('c4aa_inc',Y/'increment.py');inc=importlib.util.module_from_spec(spec);spec.loader.exec_module(inc)
mp.mp.dps=80
C=29979245800.;EV=1.602176634e-12;TH=np.array([13.598434599702,24.587389011,54.41776])
LABEL=['number','energy_ref','gamma_HI','gamma_HeI','gamma_HeII','heat_rate_HI','heat_rate_HeI','heat_rate_HeII','absorbed_HI','absorbed_HeI','absorbed_HeII','binding_eV_H','heat_eV_H']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read():
 cases={};nodes={}
 for line in S.open():
  a=line.strip().split(',')
  if a[0]=='C4K_CASE':
   key=(int(a[1]),int(a[2]),float(a[3]));cases[key]=np.array(a[4:],float);nodes[key]=[]
  elif a[0]=='C4K_NODE':
   key=(int(a[1]),int(a[2]),float(a[3]));nodes[key].append((int(a[4]),np.array(a[5:],float)))
 for key,c in cases.items():
  n=sorted(nodes[key],key=lambda r:r[0]);assert [i for i,_ in n]==list(range(int(c[11]))) and c[2]==2
  nodes[key]=np.stack([x for _,x in n])
 return cases,nodes
def output(v,c,high=False):
 q,N,*r=v;sig=r[:3];ex=r[3:];nh,dt=c[3:5];a=c[5:8]
 if high:
  q,N=mp.mpf(float(q)),mp.mpf(float(N));sig=list(map(lambda x:mp.mpf(float(x)),sig));ex=list(map(lambda x:mp.mpf(float(x)),ex))
  if isinstance(v[0],mp.mpf):q,N=v[:2];sig=v[2:5];ex=v[5:8]
  nh,dt,a=mp.mpf(float(nh)),mp.mpf(float(dt)),list(map(mp.mpf,a))
  cc=mp.mpf(C);ev=mp.mpf(EV);th=list(map(mp.mpf,TH));z=cc*dt*mp.fsum(a[j]*sig[j] for j in range(3))
  surv,mean,_=inc.mv(mp.mpf(0),N,z);sumf=mp.fsum
 else:
  cc=C;ev=EV;th=TH;z=cc*dt*math.fsum(a*sig);surv,mean,_=inc.v(0.,N,z);sumf=math.fsum
 rates=[cc*nh*x*mean for x in sig];heat=[rates[j]*ex[j]*ev for j in range(3)];events=[cc*dt*a[j]*sig[j]*mean for j in range(3)]
 return [surv,q*surv,*rates,*heat,*events,sumf(events[j]*th[j] for j in range(3)),sumf(events[j]*ex[j] for j in range(3))]
def delta_prod(a,b,da,db):return math.fsum([a*db,b*da,da*db])
def diff(v,d,c):
 q,N=v[:2];dq,dN=d[:2];sig=v[2:5];ex=v[5:8];ds=d[2:5];de=d[5:8];nh,dt=c[3:5];a=c[5:8]
 z=C*dt*math.fsum(a*sig);dz=C*dt*math.fsum(a*ds)
 surv,mean,_=inc.v(0.,N,z);dn,dm,_=inc.diff(0.,N,z,0.,dN,dz)
 change=[delta_prod(sig[j],mean,ds[j],dm) for j in range(3)]
 rates=C*nh*sig*mean;events=C*dt*a*sig*mean;dr=np.array(change)*C*nh;dj=np.array(change)*C*dt*a
 dh=[EV*delta_prod(rates[j],ex[j],dr[j],de[j]) for j in range(3)]
 return [dn,delta_prod(q,surv,dq,dn),*dr,*dh,*dj,math.fsum(dj*TH),math.fsum(delta_prod(events[j],ex[j],dj[j],de[j]) for j in range(3))]
def sum_float(m):return np.array([math.fsum(v) for v in zip(*m)])
def sum_mp(m):return [mp.fsum(v) for v in zip(*m)]
def metric(y,ref,gross):
 err=np.array([float(abs(mp.mpf(float(x))-v)) for x,v in zip(y,ref)])
 r=np.array([float(abs(v)) for v in ref]);active=gross>0
 assert np.all(err[~active]==0)
 return dict(gross_relative=float(max(err[active]/gross[active],default=0.)),signal_relative=float(max(err[r>0]/r[r>0],default=0.)),active_components=int(active.sum()),abs_error=err.tolist())
def main():
 cases,nodes=read();primal={};mpnodes={};raw={};rows=[];controls=[];top=[];arr={}
 for key,c in cases.items():
  vs=nodes[key];raw[key]=[output(v,c) for v in vs];mpnodes[key]=[output(v,c,True) for v in vs]
  got=sum_float(raw[key]);ref=sum_mp(mpnodes[key]);out=c[12:];assert len(out)==13
  scale=np.maximum(abs(out),np.abs(got));act=scale>0;assert np.array_equal(out[~act],got[~act])
  rel=float(max(abs(got[act]-out[act])/scale[act],default=0.));assert rel<2e-11,(key,rel)
  # Source energy convention: the reference coordinate q times the represented ray scale r.
  support=vs[:,2:5]>0;local=c[0]*vs[:,0,None];excess=vs[:,5:8]+TH
  e_rel=float(max((abs(local-excess)/np.maximum(abs(local),1e-300))[support],default=0.))
  total_in=math.fsum(vs[:,1]);lost=math.fsum(got[8:11]);nd=abs(total_in-got[0]-lost)/max(total_in,1e-300)
  energy=math.fsum(c[0]*v[0]*math.fsum(r[8:11]) for v,r in zip(vs,raw[key]))
  ed=abs(energy-got[11]-got[12])/max(abs(energy),1e-300)
  assert max(nd,ed,e_rel)<1e-12,(key,nd,ed,e_rel)
  primal[str(key)]=dict(native_relative=rel,number_budget_relative=nd,event_energy_relative=ed,threshold_relation=e_rel)
 for key,c in cases.items():
  i,mode,ep=key
  if ep==0:continue
  base=(i,0,0.);a,b=nodes[base],nodes[key];bc=cases[base];assert np.array_equal(c[2:8],bc[2:8])
  ref=[x-y for x,y in zip(sum_mp(mpnodes[key]),sum_mp(mpnodes[base]))]
  native=c[12:]-bc[12:];direct=sum_float(raw[key])-sum_float(raw[base])
  same=len(a)==len(b) and np.array_equal(a[:,2:5]>0,b[:,2:5]>0)
  if not same:
   # No arbitrary node pairing. Gross endpoint scale; independent endpoint MP reference.
   gross=np.array(list(map(float,[abs(x)+abs(y) for x,y in zip(sum_mp(mpnodes[key]),sum_mp(mpnodes[base]))])))
   top.append(dict(key=list(key),base_nodes=len(a),new_nodes=len(b),status='TOPOLOGY_CHANGED',native=metric(native,ref,gross),direct=metric(direct,ref,gross)));continue
  d=b-a;paired=[diff(v,dv,bc) for v,dv in zip(a,d)];refnodes=[[x-y for x,y in zip(m,n)] for m,n in zip(mpnodes[key],mpnodes[base])];gross=np.array([float(mp.fsum(abs(x) for x in v)) for v in zip(*refnodes)])
  stable=sum_float(paired);r=dict(key=list(key),nodes=len(a),stable=metric(stable,ref,gross),direct=metric(direct,ref,gross),native=metric(native,ref,gross))
  assert r['stable']['gross_relative']<1e-9,r
  rows.append(r);arr[str(key)+'_stable']=stable;arr[str(key)+'_mp']=np.array(list(map(float,ref)));arr[str(key)+'_direct']=direct;arr[str(key)+'_native']=native
  # Two controlled tiny amplitudes along the represented positive branch of the real probe.
  if ep!=.0001:continue
  for tiny in [1e-8,1e-12]:
   dd=d*(tiny/ep);new=a+dd
   assert np.all(new[:,1:]>=0) and np.array_equal(new[:,2:5]>0,a[:,2:5]>0)
   vals=[[mp.mpf(float(v))+mp.mpf(float(dv)) for v,dv in zip(v0,di)] for v0,di in zip(a,dd)]
   mnew=[output(v,bc,True) for v in vals];rn=[[x-y for x,y in zip(m,n)] for m,n in zip(mnew,mpnodes[base])]
   rr=sum_mp(rn);gross=np.array([float(mp.fsum(abs(x) for x in v)) for v in zip(*rn)])
   st=sum_float([diff(v,di,bc) for v,di in zip(a,dd)]);df=sum_float([output(v,bc) for v in new])-sum_float(raw[base])
   r=dict(key=list(key),amplitude=tiny,nodes=len(a),stable=metric(st,rr,gross),direct=metric(df,rr,gross))
   assert r['stable']['gross_relative']<1e-9,r
   controls.append(r);arr[str(key)+str(tiny)+'_stable']=st;arr[str(key)+str(tiny)+'_mp']=np.array(list(map(float,rr)))
 assert len(cases)==45 and len(rows)==36 and len(top)==4 and len(controls)==20
 out=dict(source_sha=sha(S),transport_sha=sha(P/'instrumented_transport.rs'),driver_sha=sha(P/'instrumented_driver.rs'),constants_sha=sha(D.parents[1]/'rust/rei_microphysics/src/hhe_events.rs'),prior_increment_sha=sha(Y/'increment.py'),labels=LABEL,primal=primal,paired=rows,topology_changed=top,controlled=controls,scope='native captured scalar prepared birth scheme2; exact represented operands, 13 output components, controlled tiny path from captured node changes, no new full thermal solve or production integration')
 (D/'SOURCE_INCREMENT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');np.savez_compressed(D/'SOURCE_INCREMENT.npz',**arr)
 print('primal max',max(x['native_relative'] for x in primal.values()),'energy',max(x['event_energy_relative'] for x in primal.values()),'paired',len(rows),'changed',len(top))
 print('actual stable/direct gross',max(x['stable']['gross_relative'] for x in rows),max(x['direct']['gross_relative'] for x in rows),'native',max(x['native']['gross_relative'] for x in rows))
 for eps in [1e-8,1e-12]:
  z=[x for x in controls if x['amplitude']==eps];print(eps,'stable gross',max(x['stable']['gross_relative'] for x in z),'direct gross',max(x['direct']['gross_relative'] for x in z),'stable signal',max(x['stable']['signal_relative'] for x in z))
if __name__=='__main__':main()
