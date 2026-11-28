"""Extend topology-owned mixed dual to canonical stock and temperature ratio."""
from pathlib import Path
D=Path(__file__).resolve().parent;s=(D.parent/'r118c4q_frame_cut/topology.cpp').read_text()
def ch(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
ch('const double* dn,const double* dw){','const double* dn,const double* dw,const double* dA,const double* dB,double logtr){\n Jet trj(tr,(long double)tr*logtr);std::vector<Jet> Aj(nr*nc),Bj(nr*nc);for(int k=0;k<nr*nc;++k){Aj[k]=Jet(A[k],dA[k]);Bj[k]=Jet(B[k],dB[k]);}')
ch('A[i*nc+a]+B[i*nc+a]','Aj[i*nc+a]+Bj[i*nc+a]')
ch('A[j*nc+b]+B[j*nc+b]','Aj[j*nc+b]+Bj[j*nc+b]')
ch('Jet dg=x*em/tr;','Jet dg=x*em/trj;')
(D/'stock.cpp').write_text(s)
