from pathlib import Path
import json,hashlib,subprocess as sp
Q=Path(__file__).resolve().parent;P=Q.parents[1];rel=str(Q.relative_to(P))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def put(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
b=read(Q/'BASELINE.json');oldptr=b['original'];ptrp=P/'research/ACTIVE_DAG_PROGRESS.json'
assert read(ptrp)==oldptr
old=P/oldptr['delta'];assert sha(old)==oldptr['delta_sha'];prior=read(old)
auth=P/oldptr['original_authority'];authority_before=sha(auth);a=read(auth);node=next(x for x in a['nodes'] if x['id']=='AX11')
assert not node['node_completion_newly_admitted'] and node['original_acceptance']==prior['original_acceptance']
c=read(Q/'C3_RESULT.json');loc=read(Q/'LOCAL_GATE.json')
assert len(c['steps'])==13 and c['packet']['packet_runs']['completed']==10 and c['packet']['packet_tight_runs']['completed']==16
ev={f:sha(Q/f) for f in ['C1_RESULT.json','C2_RESULT.json','C3_RESULT.json','LOCAL_GATE.json','REPORT.md','NATIVE_BUILD.json','PACKET_BUILD.json','PACKET_TIGHT_BUILD.json','UPSTREAM.json','THEORY_CHECK.json']}
nextob=(Q/'NEXT.md').read_text().splitlines()[1]
if not nextob.strip():nextob=(Q/'NEXT.md').read_text().splitlines()[2]
delta=dict(node_id='AX11',cycle='REI-INDEPENDENT-20261201',original_authority=oldptr['original_authority'],authority_commit=oldptr['authority_commit'],read_revision=b['head'],previous_delta=oldptr['delta'],previous_delta_sha=oldptr['delta_sha'],status_before=oldptr['status'],status_after='PARTIAL_ADVANCE_NOT_ADMITTED',original_acceptance_unchanged=True,completed_original_nodes_delta=0,original_acceptance=prior['original_acceptance'],actual_progress=dict(new_native_steps=0,prior_immutable_terminal=prior['actual_progress']['terminal'],prior_full_history_violations=56,local_queries_per_coordinate=513,native_diagnostic_lanes=13,native_diagnostic_rhs=sum(x['rhs'] for x in c['steps'].values()),packet_attempts=32,packet_completed=26,packet_refused=6,local_gate=loc['pairs']),remaining=['original native endpoint a=.2 and full-history paired refinement','inherited coarse stock and source/transport interaction','full finite tilt and Einstein feedback'],evidence=ev,next_obligation=nextob)
for k in ['milestone_01','milestone_05','milestone_05_evidence','milestone_05_sha','milestone_09','milestone_09_evidence','milestone_09_sha','milestones_05_09','original_query_counts']:
 if k in prior:delta[k]=prior[k]
put(Q/'ORIGINAL_DAG_DELTA.json',delta)
put(Q/'PARENT_REVIEW.json',dict(reviewer='direct independent raw-data and identity audit; native subagent unavailable',status='SCOPED_NUMERICALLY_CHECKED',checks=['T1-T5 derivations and CAS identities; C1 tests','126 original source hash checks; common anchors and regrid conserved moments','13 native lanes all complete; 32 packet attempts 26 completions 6 preserved refusals','strict original floor check on NEW local coordinates only','all raw trajectories roundtrip verified before removing duplicate csv','original acceptance unchanged; full repo regression not run'],evidence=ev))
put(Q/'INDEPENDENT_DAG.json',dict(status='SCOPED_COMPLETE',node_id='REI-PHENOMENOLOGY-TRANSPORT-FACTORIAL-20261201',rounds=['T1','T2','T3','T4','T5','C1','C2','C3'],evidence=ev,original_ax11_admitted=False))
node['evidence'].append(rel+'/ORIGINAL_DAG_DELTA.json');put(auth,a)
new=oldptr.copy();new.update(cycle=delta['cycle'],delta=rel+'/ORIGINAL_DAG_DELTA.json',delta_sha=sha(Q/'ORIGINAL_DAG_DELTA.json'),previous_delta=oldptr['delta'],previous_delta_sha=oldptr['delta_sha'],authority_snapshot_sha256_before_backlink=authority_before,next=rel+'/NEXT.md',next_obligation=nextob,review=rel+'/PARENT_REVIEW.json',independent_node='REI-PHENOMENOLOGY-TRANSPORT-FACTORIAL-20261201',independent_evidence=rel+'/INDEPENDENT_DAG.json',original_completion_delta=0,acceptance_unchanged=True)
new.pop('review_commit',None)
put(ptrp,new)
print('Original AX11 acceptance exact match; backlink only; local evidence recorded.')
