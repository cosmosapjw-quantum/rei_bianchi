// Direct canonical DG weak pair projection, split all mapped ray edges.
// C ABI, __float128 inputs; __float128 accumulated stock and energy.
#include <vector>
#include <algorithm>
#include <cmath>
#include <quadmath.h>
#include <limits>
#include <omp.h>


#include <type_traits>
template<class T> struct Dual {
 T v;__float128 d;
 Dual(T a=0,__float128 b=0):v(a),d(b){}
 template<class U> Dual(Dual<U> a):v(a.v),d(a.d){}
 template<class U> Dual& operator+=(Dual<U> b){return *this=Dual(*this+b);}
 template<class U> Dual& operator-=(Dual<U> b){return *this=Dual(*this-b);}
};
template<class T,class U> using Common=Dual<std::common_type_t<T,U>>;
template<class T,class U> Common<T,U> operator+(Dual<T>a,Dual<U>b){return {a.v+b.v,a.d+b.d};}
template<class T,class U> Common<T,U> operator-(Dual<T>a,Dual<U>b){return {a.v-b.v,a.d-b.d};}
template<class T> Dual<T> operator-(Dual<T>a){return {-a.v,-a.d};}
template<class T,class U> Common<T,U> operator*(Dual<T>a,Dual<U>b){return {a.v*b.v,a.d*b.v+a.v*b.d};}
template<class T,class U> Common<T,U> operator/(Dual<T>a,Dual<U>b){return {a.v/b.v,(a.d-(__float128)a.v/b.v*b.d)/b.v};}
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
using Jet=Dual<__float128>;using Acc=Dual<__float128>;
static Jet jexp(Jet a){__float128 z=expq(a.v);return {z,z*a.d};}
static Jet jexpm1(Jet a){return {expm1q(a.v),expq(a.v)*a.d};}
static Jet jlog(Jet a){return {logq(a.v),a.d/a.v};}
static Jet jsqrt(Jet a){__float128 z=sqrtq(a.v);return {z,a.d/(2*z)};}
extern "C" int dg_dual(int nr,int nc,const __float128* e,const __float128* d,const __float128* n,const __float128* w,const __float128* w0,const __float128* A,const __float128* B,__float128 ymin,__float128 ymax,__float128 theta,__float128 tr,int ngh,const __float128* zh,const __float128* wh,int ngl,const __float128* zl,const __float128* wl,__float128* outN,__float128* outV,__float128* outDN,__float128* outDV,const __float128* logd,__float128 logtheta,const __float128* dn,const __float128* dw,const __float128* dA,const __float128* dB,__float128 logtr,__float128* split,const int* pairs,int npair){
 Jet trj(tr,(__float128)tr*logtr);std::vector<Jet> Aj(nr*nc),Bj(nr*nc);for(int k=0;k<nr*nc;++k){Aj[k]=Jet(A[k],dA[k]);Bj[k]=Jet(B[k],dB[k]);}
 std::vector<Jet> njets(3*nr),wjets(nr);for(int i=0;i<nr;++i){wjets[i]=Jet(w[i],dw[i]);for(int k=0;k<3;++k)njets[3*i+k]=Jet(n[3*i+k],dn[3*i+k]);}
 std::vector<Jet> djets(nr);for(int i=0;i<nr;++i)djets[i]=Jet(d[i],(__float128)d[i]*logd[i]);Jet tj(theta,(__float128)theta*logtheta);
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
 for(int pi=0;pi<npair;++pi){int pair=pairs[pi];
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
// Long double ABI; evaluate path and finite differences before rounding to ABI output.
using Q=__float128;
static std::vector<Q> castq(const long double* a,int n){std::vector<Q>x(n);for(int i=0;i<n;++i)x[i]=(Q)a[i];return x;}
extern "C" int event_run(int nr,int nc,const long double* e,const long double* d0,const long double* n0,const long double* w0,const long double* A,const long double* B,long double ymin,long double ymax,long double theta,long double tr,int ngh,const long double* zh,const long double* wh,int ngl,const long double* zl,const long double* wl,const long double* S,const long double* dA,const long double* dB,int sg,const long double* eps,int neps,const int* pairs,int npair,const long double* nodes,const long double* weights,int nq,long double* out){
 int L=nr*nc;auto E=castq(e,nc+1),D=castq(d0,nr),N=castq(n0,3*nr),W0=castq(w0,nr),AA=castq(A,L),BB=castq(B,L),DA=castq(dA,L),DB=castq(dB,L),ZH=castq(zh,ngh),WH=castq(wh,ngh),ZL=castq(zl,ngl),WL=castq(wl,ngl),SS=castq(S,9);
 auto eval=[&](Q p,int dir,std::vector<Q>&parts)->int{
  // Geometry path exp(p S). 16-term expansion at the tested tiny offsets.
  Q F[9]={1,0,0,0,1,0,0,0,1},V[9]={1,0,0,0,1,0,0,0,1};
  for(int k=1;k<=16;k++){Q T[9]={};for(int i=0;i<3;i++)for(int j=0;j<3;j++)for(int l=0;l<3;l++)T[3*i+j]+=V[3*i+l]*SS[3*l+j]*p/k;for(int i=0;i<9;i++){V[i]=T[i];F[i]+=T[i];}}
  std::vector<Q>d(nr),n(3*nr),w(nr),v(nr),dn(3*nr),dw(nr),a(L),b(L),da(L),db(L),R(2*L),J(2*L);
  Q sum=0,av=0;for(int i=0;i<nr;i++){Q x[3]={},q0=0,q1=0;for(int j=0;j<3;j++){q0+=N[3*i+j]*N[3*i+j];for(int k=0;k<3;k++)x[j]+=F[3*j+k]*N[3*i+k];q1+=x[j]*x[j];}Q r=sqrtq(q1);d[i]=D[i]*r/sqrtq(q0);for(int j=0;j<3;j++)n[3*i+j]=x[j]/r;w[i]=W0[i]/(d[i]*d[i]*d[i]);sum+=w[i];}
  for(int i=0;i<nr;i++){w[i]/=sum;Q t[3]={};for(int j=0;j<3;j++)for(int k=0;k<3;k++)t[j]+=dir*SS[3*j+k]*n[3*i+k];for(int j=0;j<3;j++)v[i]+=n[3*i+j]*t[j];for(int j=0;j<3;j++)dn[3*i+j]=t[j]-v[i]*n[3*i+j];av+=w[i]*v[i];}
  for(int i=0;i<nr;i++)dw[i]=-3*w[i]*(v[i]-av);
  for(int k=0;k<L;k++){a[k]=AA[k]+p*DA[k];b[k]=BB[k]+p*DB[k];da[k]=dir*DA[k];db[k]=dir*DB[k];}
  return dg_dual(nr,nc,E.data(),d.data(),n.data(),w.data(),W0.data(),a.data(),b.data(),ymin,ymax,(Q)theta*expq(p*0.3Q),(Q)tr*expq(p*0.2Q),ngh,ZH.data(),WH.data(),ngl,ZL.data(),WL.data(),R.data(),R.data()+L,J.data(),J.data()+L,v.data(),dir*0.3Q,dn.data(),dw.data(),da.data(),db.data(),dir*0.2Q,parts.data(),pairs,npair);
 };
 std::vector<Q>base(8*L),p1(8*L),mid(8*L),acc(4*L,0);int rc=eval(0,sg,base);if(rc)return rc;
 Q h=(Q)eps[0];rc=eval(sg*h,0,p1);if(rc)return rc;
 for(int k=0;k<2*L;k++){out[k]=(long double)((p1[k]-base[k])/h);out[2*L+k]=(long double)((p1[4*L+k]-base[4*L+k])/h);out[4*L+k]=(long double)base[2*L+k];out[6*L+k]=(long double)base[6*L+k];}
 rc=eval(sg*h/2,sg,mid);if(rc)return rc;
 for(int k=0;k<2*L;k++){out[8*L+k]=(long double)mid[2*L+k];out[10*L+k]=(long double)mid[6*L+k];}
 for(int j=0;j<nq;j++){rc=eval(sg*(Q)nodes[j],sg,mid);if(rc)return rc;Q w=(Q)weights[j];for(int k=0;k<2*L;k++){acc[k]+=w*mid[2*L+k];acc[2*L+k]+=w*mid[6*L+k];out[(16+4*j)*L+k]=(long double)mid[2*L+k];out[(18+4*j)*L+k]=(long double)mid[6*L+k];}}
 for(int k=0;k<4*L;k++)out[12*L+k]=(long double)acc[k];
 return 0;
}
