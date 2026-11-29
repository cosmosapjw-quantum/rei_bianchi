// Long double ABI; evaluate path and finite differences before rounding to ABI output.
using Q=__float128;
static std::vector<Q> castq(const long double* a,int n){std::vector<Q>x(n);for(int i=0;i<n;++i)x[i]=(Q)a[i];return x;}
extern "C" int quad_run(int nr,int nc,const long double* e,const long double* d0,const long double* n0,const long double* w0,const long double* A,const long double* B,long double ymin,long double ymax,long double theta,long double tr,int ngh,const long double* zh,const long double* wh,int ngl,const long double* zl,const long double* wl,const long double* S,const long double* dA,const long double* dB,int sg,const long double* eps,int neps,const int* pairs,int npair,long double* out){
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
 std::vector<Q>base(8*L),p1(8*L);int rc=eval(0,sg,base);if(rc)return rc;
 for(int k=0;k<8*L;k++)out[k]=(long double)base[k];
 for(int j=0;j<neps;j++){Q h=(Q)eps[j];rc=eval(sg*h,0,p1);if(rc)return rc;for(int k=0;k<2*L;k++){out[8*L+j*4*L+k]=(long double)((p1[k]-base[k])/h);out[8*L+j*4*L+2*L+k]=(long double)((p1[4*L+k]-base[4*L+k])/h);}}
 return 0;
}
