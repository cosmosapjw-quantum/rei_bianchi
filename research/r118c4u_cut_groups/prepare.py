from pathlib import Path
D=Path(__file__).resolve().parent
s=(D.parent/'r118c4t_deposition_covariance/split.cpp').read_text()
a='edge[i][k]=jlog(e[k]*djets[i]);'
assert s.count(a)==1
s=s.replace(a,'edge[i][k]=jlog(Jet(e[k]))+jlog(djets[i]);')
(D/'additive.cpp').write_text(s)
