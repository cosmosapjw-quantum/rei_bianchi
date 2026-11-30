from pathlib import Path
import json,math,random,hashlib
D=Path(__file__).resolve().parent
# Constructive replay and nearby real endpoint representability cases. Not proof all cases.
def safe(a,nom,end):
 target=min(nom,end)
 for k in range(17):
  if not (math.isfinite(target) and target>a):return None
  du=math.log(target/a);x=a*math.exp(du)
  if du>0 and a<x<=end:return x,k
  target=math.nextafter(target,-math.inf)
 return None
def main():
 a=4.76192460326318109e-2;end=1/(1+19.99990);r=safe(a,end,end);assert r and r[0]<=end
 cases=[];g=random.Random(118)
 for i in range(5000):
  a=math.exp(g.uniform(-10,-1.6));delta=10**g.uniform(-16,-2);end=a*(1+delta)
  if end<=a:continue
  q=safe(a,math.nextafter(end,math.inf),end)
  if q:assert a<q[0]<=end
  cases.append(q)
 out=dict(actual=r,finite_trials=len(cases),safe=sum(x is not None for x in cases),refused=sum(x is None for x in cases),max_backoff=max(x[1] for x in cases if x),scope='finite float64 Python test; Rust bridge is independent actual replay')
 (D/'ENDPOINT_TEST.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
