"""Alternative cut ownership by left endpoint and lexicographic derivative."""
from pathlib import Path
D=Path(__file__).resolve().parent;s=(D/'frame.cpp').read_text()
def ch(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
ch('std::vector<Jet> cc(nc),hh(nc),cuts;','std::vector<Jet> cc(nc),hh(nc),cuts;std::vector<std::vector<Jet>> edge(nr,std::vector<Jet>(nc+1));for(int i=0;i<nr;++i)for(int k=0;k<=nc;++k)edge[i][k]=jlog(e[k]*djets[i]);')
ch('Jet t=jlog(e[k]*djets[i]);','Jet t=edge[i][k];')
ch('while(a+1<nc&&qi>=e[a+1])++a;','while(a+1<nc&&l>=edge[i][a+1])++a;')
ch('while(b+1<nc&&qj>=e[b+1])++b;','while(b+1<nc&&l>=edge[j][b+1]-eta)++b;')
ch('while(bl+1<nb&&y>=cuts[bl+1])++bl;','while(bl+1<nb&&l>=cuts[bl+1])++bl;')
ch('while(br+1<nb&&y+eta>=cuts[br+1])++br;','while(br+1<nb&&l>=cuts[br+1]-eta)++br;')
ch('while(a+1<nc&&q>=e[a+1])++a;','while(a+1<nc&&cuts[j]>=edge[k][a+1])++a;')
(D/'topology.cpp').write_text(s)
s=(D/'study.py').read_text().replace("D/'frame.cpp'","D/'topology.cpp'").replace("D/'FRAME","D/'TOPOLOGY")
s=s.replace("[1e-6,1e-7,3e-8]","[1e-7,3e-8]").replace("[1e-6,1e-7]","[1e-8,1e-9,1e-10]")
(D/'topology_study.py').write_text(s)
