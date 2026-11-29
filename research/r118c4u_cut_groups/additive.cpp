// Direct canonical DG weak pair projection, split all mapped ray edges.
// C ABI, long double inputs; long double accumulated stock and energy.
#include <vector>
#include <algorithm>
#include <cmath>
#include <limits>
#include <omp.h>


#include <type_traits>
template<class T> struct Dual {
 T v;long double d;
 Dual(T a=0,long double b=0):v(a),d(b){}
 template<class U> Dual(Dual<U> a):v(a.v),d(a.d){}
 template<class U> Dual& operator+=(Dual<U> b){return *this=Dual(*this+b);}
 template<class U> Dual& operator-=(Dual<U> b){return *this=Dual(*this-b);}
};
template<class T,class U> using Common=Dual<std::common_type_t<T,U>>;
template<class T,class U> Common<T,U> operator+(Dual<T>a,Dual<U>b){return {a.v+b.v,a.d+b.d};}
template<class T,class U> Common<T,U> operator-(Dual<T>a,Dual<U>b){return {a.v-b.v,a.d-b.d};}
template<class T> Dual<T> operator-(Dual<T>a){return {-a.v,-a.d};}
template<class T,class U> Common<T,U> operator*(Dual<T>a,Dual<U>b){return {a.v*b.v,a.d*b.v+a.v*b.d};}
template<class T,class U> Common<T,U> operator/(Dual<T>a,Dual<U>b){return {a.v/b.v,(a.d-(long double)a.v/b.v*b.d)/b.v};}
template<class T,class U> bool operator<(Dual<T>a,Dual<U>b){return a.v<b.v||(a.v==b.v&&a.d<b.d);}
template<class T,class U> bool operator==(Dual<T>a,Dual<U>b){return a.v==b.v&&a.d==b.d;}
template<class T,class U> bool operator>(Dual<T>a,Dual<U>b){return b<a;}
template<class T,class U> bool operator<=(Dual<T>a,Dual<U>b){return !(b<a);}
template<class T,class U> bool operator>=(Dual<T>a,Dual<U>b){return !(a<b);}
#define SCALAR(OP) \
template<class T,class U,std::enable_if_t<std::is_arithmetic_v<U>,int> =0> auto operator OP(Dual<T>a,U b){return a OP Dual<U>(b);} \
template<class T,class U,std::enable_if_t<std::is_arithmetic_v<U>,int> =0> auto operator OP(U a,Dual<T>b){return Dual<U>(a) OP b;}
SCALAR(+) SCALAR(-) SCALAR(*) SCALAR(/) SCALAR(<) SCALAR(>) SCALAR(<=) SCALAR(>=) SCALAR(==)
#undef SCALAR
using Jet=Dual<long double>;using Acc=Dual<long double>;
static Jet jexp(Jet a){long double z=std::exp(a.v);return {z,z*a.d};}
static Jet jexpm1(Jet a){return {std::expm1(a.v),std::exp(a.v)*a.d};}
static Jet jlog(Jet a){return {std::log(a.v),a.d/a.v};}
static Jet jsqrt(Jet a){long double z=std::sqrt(a.v);return {z,a.d/(2*z)};}
extern "C" int dg_dual(int nr,int nc,const long double* e,const long double* d,const long double* n,const long double* w,const long double* w0,const long double* A,const long double* B,long double ymin,long double ymax,long double theta,long double tr,int ngh,const long double* zh,const long double* wh,int ngl,const long double* zl,const long double* wl,long double* outN,long double* outV,long double* outDN,long double* outDV,const long double* logd,long double logtheta,const long double* dn,const long double* dw,const long double* dA,const long double* dB,long double logtr,long double* split){
 Jet trj(tr,(long double)tr*logtr);std::vector<Jet> Aj(nr*nc),Bj(nr*nc);for(int k=0;k<nr*nc;++k){Aj[k]=Jet(A[k],dA[k]);Bj[k]=Jet(B[k],dB[k]);}
 std::vector<Jet> njets(3*nr),wjets(nr);for(int i=0;i<nr;++i){wjets[i]=Jet(w[i],dw[i]);for(int k=0;k<3;++k)njets[3*i+k]=Jet(n[3*i+k],dn[3*i+k]);}
 std::vector<Jet> djets(nr);for(int i=0;i<nr;++i)djets[i]=Jet(d[i],(long double)d[i]*logd[i]);Jet tj(theta,(long double)theta*logtheta);
 const int L=nr*nc;
 std::vector<Jet> cc(nc),hh(nc),cuts;std::vector<std::vector<Jet>> edge(nr,std::vector<Jet>(nc+1));for(int i=0;i<nr;++i)for(int k=0;k<=nc;++k)edge[i][k]=jlog(Jet(e[k]))+jlog(djets[i]);cuts.reserve(nr*(nc+1)+2);
 for(int k=0;k<nc;++k){cc[k]=(e[k]+e[k+1])/2;hh[k]=(e[k+1]-e[k])/2;}
 for(int i=0;i<nr;++i)for(int k=0;k<=nc;++k){Jet t=edge[i][k];if(t>ymin&&t<ymax)cuts.push_back(t);}
 cuts.push_back(ymin);cuts.push_back(ymax);std::sort(cuts.begin(),cuts.end());cuts.erase(std::unique(cuts.begin(),cuts.end()),cuts.end());
 const int threads=omp_get_max_threads();
 const int nb=cuts.size()-1;std::vector<Jet> xc(nb);
 for(int k=0;k<nb;++k)xc[k]=jexp((cuts[k]+cuts[k+1])/2);
 std::vector<std::vector<Acc>> MN(threads,std::vector<Acc>(nb,0)),MV=MN;
 std::vector<std::vector<Acc>> NN(threads,std::vector<Acc>(L,0)),VV=NN;
 std::vector<Acc> raw(threads,0),ab(threads,0);int fail=0;
 #pragma omp parallel for schedule(dynamic) reduction(|:fail)
 for(int pair=0;pair<nr*nr;++pair){
  int i=pair/nr,j=pair%nr;if(i==j)continue;
  int tid=omp_get_thread_num();auto& N=NN[tid];auto& V=VV[tid];auto& M=MN[tid];auto& X=MV[tid];
  Jet mu=0.;for(int k=0;k<3;++k)mu+=njets[3*i+k]*njets[3*j+k];
  mu=std::clamp(mu,Jet(-1.L),Jet(1.L));if(mu>=1.-1e-14)continue;
  Jet sig=jsqrt(4*tj*(1-mu)),K=.75*(1+mu*mu)*wjets[i]*wjets[j];
  for(int z=0;z<ngh;++z){
   if(zh[z]<=0)continue;
   Jet eta=sig*zh[z],ex=jexp(eta),em=jexpm1(eta),hi=ymax-eta;
   if(hi<=ymin)continue;
   std::vector<Jet> cut;cut.reserve(cuts.size()*2+2);cut.push_back(ymin);cut.push_back(hi);
   for(Jet c:cuts){if(c>ymin&&c<hi)cut.push_back(c);Jet v=c-eta;if(v>ymin&&v<hi)cut.push_back(v);}
   std::sort(cut.begin(),cut.end());cut.erase(std::unique(cut.begin(),cut.end()),cut.end());
   int a=0,b=0,bl=0,br=0;
   for(size_t s=0;s+1<cut.size();++s){
    Jet l=cut[s],r=cut[s+1];if(r<=l)continue;
    Jet y=(l+r)/2,h=(r-l)/2,xm=jexp(y),xpm=xm*ex;
    Jet qi=xm/djets[i],qj=xpm/djets[j];
    while(a+1<nc&&l>=edge[i][a+1])++a;
    while(b+1<nc&&l>=edge[j][b+1]-eta)++b;
    if(qi<e[0]||qi>e[nc]||qj<e[0]||qj>e[nc])fail=1;
    while(bl+1<nb&&l>=cuts[bl+1])++bl;
    while(br+1<nb&&l>=cuts[br+1]-eta)++br;
    Acc mass=0,center=0;
    for(int g=0;g<ngl;++g){
     Jet dx=xm*jexpm1(h*zl[g]),x=xm+dx,xp=x*ex;
     Jet q=x/djets[i],qp=xp/djets[j];
     Jet ri=w0[i]/(djets[i]*djets[i]*djets[i]*wjets[i])/jexpm1(q),rj=w0[j]/(djets[j]*djets[j]*djets[j]*wjets[j])/jexpm1(qp);
     Jet di=ri*(Aj[i*nc+a]+Bj[i*nc+a]*(q-cc[a])/hh[a]),dj=rj*(Aj[j*nc+b]+Bj[j*nc+b]*(qp-cc[b])/hh[b]);
     Jet dg=x*em/trj;
     Jet C=K*wh[z]*h*wl[g]*std::min(x*x*x,xp*xp*xp*jexp(-dg));
     Acc F=Acc(C)*(Acc(di)-dj-jexpm1(dg)*(Acc(dj)*(1+ri)+Acc(rj)*di+Acc(di)*dj));
     mass+=F;center+=F*dx;raw[tid]+=F*x*em;
    }
    // Direct pair contributions, exactly the same integral as reference.
    N[i*nc+a]-=mass;V[i*nc+a]-=mass*(xm/djets[i]-cc[a])+center/djets[i];
    N[j*nc+b]+=mass;V[j*nc+b]+=mass*(xpm/djets[j]-cc[b])+center*ex/djets[j];
    // Common-bin signed angular mean: postpone its per-ray projection.
    M[bl]+=mass;X[bl]+=mass*(xm-xc[bl])+center;
    M[br]-=mass;X[br]-=mass*(xpm-xc[br])+center*ex;
   }
  }
 }
 if(fail)return 1;
 // Every physical bin is bounded by all mapped canonical edges. The
 // same mass/first moment therefore projects exactly to each ray cell.
 std::vector<Acc> M(nb,0),X(nb,0);
 for(int j=0;j<nb;++j)for(int t=0;t<threads;++t){M[j]+=MN[t][j];X[j]+=MV[t][j];}
 for(int k=0;k<L;++k){Acc a=0,b=0;for(int t=0;t<threads;++t){a+=NN[t][k];b+=VV[t][k];NN[t][k]=0;VV[t][k]=0;}split[k]=a.v;split[L+k]=b.v;split[2*L+k]=a.d;split[3*L+k]=b.d;}
 for(int k=0;k<nr;++k){
  int a=0;
  for(int j=0;j<nb;++j){
   Jet q=xc[j]/djets[k];while(a+1<nc&&cuts[j]>=edge[k][a+1])++a;
   if(q<e[0]||q>e[nc])return 1;
   NN[0][k*nc+a]+=wjets[k]*M[j];VV[0][k*nc+a]+=wjets[k]*(M[j]*(q-cc[a])+X[j]/djets[k]);
  }
 }
 for(int k=0;k<L;++k){Acc a=0,b=0;for(int t=0;t<threads;++t){a+=NN[t][k];b+=VV[t][k];}split[4*L+k]=a.v;split[5*L+k]=b.v;split[6*L+k]=a.d;split[7*L+k]=b.d;outN[k]=a.v+split[k];outV[k]=b.v+split[L+k];outDN[k]=a.d+split[2*L+k];outDV[k]=b.d+split[3*L+k];}return 0;
}
