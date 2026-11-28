"""Generate analytic directional dual of source-owned discrete moving cut C++ kernel."""
from pathlib import Path
D=Path(__file__).resolve().parent;src=D.parent/'r118c4n_dg_jvp/original_dg_rhs.cpp'
s=src.read_text()
header=r'''
struct Jet {
 long double v,d;
 Jet(long double a=0,long double b=0):v(a),d(b){}
 friend Jet operator+(Jet a,Jet b){return {a.v+b.v,a.d+b.d};}
 friend Jet operator-(Jet a,Jet b){return {a.v-b.v,a.d-b.d};}
 friend Jet operator-(Jet a){return {-a.v,-a.d};}
 friend Jet operator*(Jet a,Jet b){return {a.v*b.v,a.d*b.v+a.v*b.d};}
 friend Jet operator/(Jet a,Jet b){return {a.v/b.v,(a.d-a.v/b.v*b.d)/b.v};}
 Jet& operator+=(Jet b){return *this=*this+b;}
 Jet& operator-=(Jet b){return *this=*this-b;}
 Jet& operator++(){v++;return *this;}
 friend bool operator<(Jet a,Jet b){return a.v<b.v||(a.v==b.v&&a.d<b.d);}
 friend bool operator==(Jet a,Jet b){return a.v==b.v&&a.d==b.d;}
 friend bool operator>(Jet a,Jet b){return b<a;}
 friend bool operator<=(Jet a,Jet b){return !(b<a);}
 friend bool operator>=(Jet a,Jet b){return !(a<b);}
};
static Jet jexp(Jet a){auto z=std::exp(a.v);return {z,z*a.d};}
static Jet jexpm1(Jet a){return {std::expm1(a.v),std::exp(a.v)*a.d};}
static Jet jlog(Jet a){return {std::log(a.v),a.d/a.v};}
static Jet jsqrt(Jet a){auto z=std::sqrt(a.v);return {z,a.d/(2*z)};}
'''
a=s.index('extern "C"');h=s[:a]+header
b=s[a:];b=b.replace('int dg_rhs(','int dg_dual(')
old='double* outN,double* outV,double* diag){';new='double* outN,double* outV,double* outDN,double* outDV,const double* logd,double logtheta){\n std::vector<Jet> djets(nr);for(int i=0;i<nr;++i)djets[i]=Jet(d[i],(long double)d[i]*logd[i]);Jet tj(theta,(long double)theta*logtheta);'
assert b.count(old)==1;b=b.replace(old,new)
# Transform only body; fixed inputs/angle calculation remain original.
a=b.index(' const int L=');first=b[:a];b=b[a:]
b=b.replace('std::vector<double>','std::vector<Jet>').replace('std::vector<long double>','std::vector<Jet>')
b=b.replace('long double mass','Jet mass').replace('long double F=','Jet F=').replace('(long double)C','C').replace('(long double)di','di').replace('(long double)dj','dj').replace('(long double)rj','rj')
for name in ['t=std::log','sig=std::sqrt','eta=sig','c:cuts','v=c-eta','l=cut','y=(l+r)','qi=xm','dx=xm','q=x/d','ri=w0','di=ri','dg=x','C=K','q=xc']:
 b=b.replace('double '+name,'Jet '+name)
b=b.replace('std::sqrt(4*theta','jsqrt(4*tj').replace('std::log(e[k]*d[i])','jlog(e[k]*djets[i])')
# Remaining d[] references in body are dual geometric factors.
for idx in ['i','j','k','k/nc']:b=b.replace('d['+idx+']','djets['+idx+']')
b=b.replace('std::exp(', 'jexp(').replace('std::expm1(', 'jexpm1(')
b=b.replace('raw[tid]+=F*x*em;ab[tid]+=std::abs(F);','raw[tid]+=F*x*em;')
# remove diagnostics derived from primal; output both arrays
a=b.index(' long double ns=');b=b[:a]+''' for(int k=0;k<L;++k){Jet a=0,b=0;for(int t=0;t<threads;++t){a+=NN[t][k];b+=VV[t][k];}outN[k]=a.v;outV[k]=b.v;outDN[k]=a.d;outDV[k]=b.d;}return 0;
}
'''
(D/'dual.cpp').write_text(h+first+b)
