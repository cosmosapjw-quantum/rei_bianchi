from pathlib import Path
D=Path(__file__).resolve().parent
src=D.parent/'r118c4p_cut_dual/mixed.cpp'
s=src.read_text()
def ch(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
ch('double logtheta){','double logtheta,const double* dn,const double* dw){\n std::vector<Jet> njets(3*nr),wjets(nr);for(int i=0;i<nr;++i){wjets[i]=Jet(w[i],dw[i]);for(int k=0;k<3;++k)njets[3*i+k]=Jet(n[3*i+k],dn[3*i+k]);}')
ch('double mu=0.;for(int k=0;k<3;++k)mu+=n[3*i+k]*n[3*j+k];','Jet mu=0.;for(int k=0;k<3;++k)mu+=njets[3*i+k]*njets[3*j+k];')
ch('mu=std::clamp(mu,-1.,1.);','mu=std::clamp(mu,Jet(-1.),Jet(1.));')
ch('K=.75*(1+mu*mu)*w[i]*w[j]','K=.75*(1+mu*mu)*wjets[i]*wjets[j]')
ch('djets[i]*w[i]','djets[i]*wjets[i]')
ch('djets[j]*w[j]','djets[j]*wjets[j]')
ch('NN[0][k*nc+a]+=w[k]*M[j];VV[0][k*nc+a]+=w[k]*','NN[0][k*nc+a]+=wjets[k]*M[j];VV[0][k*nc+a]+=wjets[k]*')
(D/'frame.cpp').write_text(s)
