from pathlib import Path
import json,numpy as np,math,hashlib,provider as p
D=Path(__file__).resolve().parent
z=np.load(D/'CHAIN.npz');meta=z['131_meta'];nh,nhe,dt,a,*state=meta;u=np.array(state);x=z['131_nodes'][:,0];tc=z['131_native_base'][1]
rows=[]
for target in [5500.,.8*11605.,118348/p.LCAP,13179/p.LCAP,473638/p.LCAP]:
 t=u.copy();ne=nh*t[0]+nhe*(t[1]+2*t[2]);t[3]=target*3*p.KB*(nh+nhe+ne)/(2*nh*p.EV);v=np.array([0.,0.,0.,t[3]])
 guard=p.smooth_guard(t,v,1e-6,nh,nhe,dt,tc,x);rows.append(dict(type='provider_branch',temperature=target,smooth=guard));assert not guard
# A Gaunt g-axis interior knot; material remains physically admissible.
gamma=10**(-6+.2*40);target=13.605693122994/(8.617333262145e-5*gamma)
t=u.copy();ne=nh*t[0]+nhe*(t[1]+2*t[2]);t[3]=target*3*p.KB*(nh+nhe+ne)/(2*nh*p.EV);v=np.array([0,0,0,t[3]])
assert p.provider(t,np.zeros(4),nh,nhe,dt,tc)['branch']==p.provider(t+1e-7*v,np.zeros(4),nh,nhe,dt,tc)['branch']==p.provider(t-1e-7*v,np.zeros(4),nh,nhe,dt,tc)['branch']
guard=p.smooth_guard(t,v,1e-7,nh,nhe,dt,tc,x);assert not guard;rows.append(dict(type='gaunt_knot',temperature=target,smooth=guard))
# The actual state has at least one usable smooth finite step.
v=np.array([0.,0.,0.,u[3]]);actual=[dict(eps=e,smooth=p.smooth_guard(u,v,e,nh,nhe,dt,tc,x)) for e in [1e-3,1e-5,1e-7]];assert any(r['smooth'] for r in actual)
refusal=False
try:p.provider([0,0,0,1e-3],[0]*4,nh,nhe,dt,tc)
except ValueError:refusal=True
assert refusal
run=json.loads((D/'RUN.json').read_text());ex=[]
for r in run['rows']:
 s=r['summary'];n=s['delta_counts']['accepted'];da=s['a_end']-s['a_start'];dl=math.log(s['a_end']/s['a_start'])/n;remain=math.log(.2/s['a_end'])/dl;secs=remain*s['fresh_evolution_wall_s']/n
 ex.append(dict(case=r['case'],a_start=s['a_start'],a_end=s['a_end'],zbar_end=1/s['a_end']-1,delta_a=da,delta_a_per_accepted=da/n,delta_lna_per_accepted=dl,accepted_remaining_under_observed_constant_log_step=remain,segments_65536_remaining=remain/65536,wall_s_if_local_cost_and_step_persist=secs,accepted_cap_remaining=s['case_caps']['accepted']-s['end_counts']['accepted'],wall_cap_remaining_s=s['case_caps']['wall_s']-s['cumulative_wall_s'],interpretation='local extrapolation only; future adaptive step, rates and per-step cost can change; scientific endpoint a=0.2 not reached'))
chain=json.loads((D/'CHAIN.json').read_text());out=dict(guards=rows,actual_steps=actual,zero_electron_domain_refused=refusal,clipping=sum(r['stats']['clip'] for r in chain['rows']),thick=sum(r['stats']['thick'] for r in chain['rows']),gaunt_crossing_ladder_rows=sum(v['status']=='BRANCH_CROSSING' for r in chain['rows'] for v in r['ladder']),minimum_actual_gaunt_knot_distance=min(r['stats']['min_knot'] for r in chain['rows'] if r['stats']['min_knot'] is not None),extrapolation=ex,script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
(D/'STABILITY.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
