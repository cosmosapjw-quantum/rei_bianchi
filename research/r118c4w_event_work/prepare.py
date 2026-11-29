from pathlib import Path
D=Path(__file__).resolve().parent;V=D.parent/'r118c4v_quad_cuts'
s=(V/'quad.cpp').read_text();i=s.index('// Long double ABI');s=s[:i];w=(V/'wrapper.inc').read_text()
a='const int* pairs,int npair,long double* out)';assert w.count(a)==1;w=w.replace(a,'const int* pairs,int npair,const long double* nodes,const long double* weights,int nq,long double* out)').replace('int quad_run(','int event_run(')
i=w.index(' std::vector<Q>base(8*L)');w=w[:i]+''' std::vector<Q>base(8*L),p1(8*L),mid(8*L),acc(4*L,0);int rc=eval(0,sg,base);if(rc)return rc;
 Q h=(Q)eps[0];rc=eval(sg*h,0,p1);if(rc)return rc;
 for(int k=0;k<2*L;k++){out[k]=(long double)((p1[k]-base[k])/h);out[2*L+k]=(long double)((p1[4*L+k]-base[4*L+k])/h);out[4*L+k]=(long double)base[2*L+k];out[6*L+k]=(long double)base[6*L+k];}
 rc=eval(sg*h/2,sg,mid);if(rc)return rc;
 for(int k=0;k<2*L;k++){out[8*L+k]=(long double)mid[2*L+k];out[10*L+k]=(long double)mid[6*L+k];}
 for(int j=0;j<nq;j++){rc=eval(sg*(Q)nodes[j],sg,mid);if(rc)return rc;Q w=(Q)weights[j];for(int k=0;k<2*L;k++){acc[k]+=w*mid[2*L+k];acc[2*L+k]+=w*mid[6*L+k];out[(16+4*j)*L+k]=(long double)mid[2*L+k];out[(18+4*j)*L+k]=(long double)mid[6*L+k];}}
 for(int k=0;k<4*L;k++)out[12*L+k]=(long double)acc[k];
 return 0;
}
'''
(D/'event.cpp').write_text(s+w)
