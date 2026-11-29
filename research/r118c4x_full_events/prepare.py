"""Generate full-grid finite path experiment from C4W source; single midpoint per event segment."""
from pathlib import Path
D=Path(__file__).resolve().parent;W=D.parent/'r118c4w_event_work'
s=(W/'event.cpp').read_text()
# eliminate redundant whole-interval midpoint evaluation (it is not the partition estimate).
a=' rc=eval(sg*h/2,sg,mid);if(rc)return rc;\n for(int k=0;k<2*L;k++){out[8*L+k]=(long double)mid[2*L+k];out[10*L+k]=(long double)mid[6*L+k];}'
assert s.count(a)==1
s=s.replace(a,' // Whole interval midpoint slot not computed; fill it only if equal to a partition node.\n for(int k=0;k<4*L;k++)out[8*L+k]=0;')
(D/'event_full.cpp').write_text(s)
s=(W/'event.py').read_text()
s=s.replace("pairs0=[(1,3),(3,1),(9,11),(11,9),(13,15),(15,13),(8,12),(12,8)]","pairs0=[(i,j) for i in range(nr) for j in range(nr) if i!=j]")
s=s.replace("[(-1,'1e-10'),(1,'1e-10'),(-1,'1e-8')]","[(-1,'1e-10')]")
s=s.replace("for z0 in [-1/mp.sqrt(3),1/mp.sqrt(3)]:x.append((l+r)/2+z0*(r-l)/2);wt.append((r-l)/(2*h))","x.append((l+r)/2);wt.append((r-l)/h)")
s=s.replace("D/'event.cpp'","D/'event_full.cpp'")
s=s.replace("midpoint=errors(mid),","")
s=s.replace("'EVENT.npz'","'FULL_EVENT.npz'").replace("'EVENT.json'","'FULL_EVENT.json'")
s=s.replace("8 ordered pairs full 32x129 edges; same-edge root events, GL2 on smooth intervals, endpoint binary128 reference; not complete shifted-cut/minimum event enumeration","all 992 ordered pairs full 32x129 edges; same-edge root events, midpoint on smooth intervals, endpoint binary128 reference; not complete shifted-cut/minimum event enumeration")
# checkpoint before final reporting
s=s.replace("rows.append(row);arr[key+'_out']=out;","rows.append(row);arr[key+'_out']=out;")
(D/'full.py').write_text(s)
