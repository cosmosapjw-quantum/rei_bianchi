from pathlib import Path
D=Path(__file__).resolve().parent;s=(D.parent/'r118c4s_tie_frame/wide.cpp').read_text()
def ch(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
ch('long double logtr){','long double logtr,long double* split){')
# Save pair contributions before mean deposition, then save mean separately.
ch('for(int k=0;k<nr;++k){\n  int a=0;', '''for(int k=0;k<L;++k){Acc a=0,b=0;for(int t=0;t<threads;++t){a+=NN[t][k];b+=VV[t][k];NN[t][k]=0;VV[t][k]=0;}split[k]=a.v;split[L+k]=b.v;split[2*L+k]=a.d;split[3*L+k]=b.d;}
 for(int k=0;k<nr;++k){
  int a=0;''')
ch('outN[k]=a.v;outV[k]=b.v;outDN[k]=a.d;outDV[k]=b.d;', 'split[4*L+k]=a.v;split[5*L+k]=b.v;split[6*L+k]=a.d;split[7*L+k]=b.d;outN[k]=a.v+split[k];outV[k]=b.v+split[L+k];outDN[k]=a.d+split[2*L+k];outDV[k]=b.d+split[3*L+k];')
(D/'split.cpp').write_text(s)
