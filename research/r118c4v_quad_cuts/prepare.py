from pathlib import Path
D=Path(__file__).resolve().parent
s=(D.parent/'r118c4u_cut_groups/additive.cpp').read_text()
s=s.replace('#include <cmath>','#include <cmath>\n#include <quadmath.h>')
s=s.replace('long double','__float128').replace('std::exp(','expq(').replace('std::expm1(','expm1q(').replace('std::log(','logq(').replace('std::sqrt(','sqrtq(')
assert s.count('logtr,__float128* split){')==1
s=s.replace('logtr,__float128* split){','logtr,__float128* split,const int* pairs,int npair){')
s=s.replace('for(int pair=0;pair<nr*nr;++pair){','for(int pi=0;pi<npair;++pi){int pair=pairs[pi];')
s+= (D/'wrapper.inc').read_text()
(D/'quad.cpp').write_text(s)
