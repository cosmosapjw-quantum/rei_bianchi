"""Preserve source double primal arithmetic and long-double accumulator precision."""
from pathlib import Path
D=Path(__file__).resolve().parent;s=(D/'dual.cpp').read_text()
header=r'''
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
using Jet=Dual<double>;using Acc=Dual<long double>;
static Jet jexp(Jet a){double z=std::exp(a.v);return {z,z*a.d};}
static Jet jexpm1(Jet a){return {std::expm1(a.v),std::exp(a.v)*a.d};}
static Jet jlog(Jet a){return {std::log(a.v),a.d/a.v};}
static Jet jsqrt(Jet a){double z=std::sqrt(a.v);return {z,a.d/(2*z)};}
'''
s=s[:s.index('struct Jet')]+header+s[s.index('extern "C"'):]
s=s.replace('std::vector<std::vector<Jet>> MN(threads,std::vector<Jet>(nb,0))','std::vector<std::vector<Acc>> MN(threads,std::vector<Acc>(nb,0))').replace('std::vector<std::vector<Jet>> NN(threads,std::vector<Jet>(L,0))','std::vector<std::vector<Acc>> NN(threads,std::vector<Acc>(L,0))').replace('std::vector<Jet> raw(threads,0),ab(threads,0)','std::vector<Acc> raw(threads,0),ab(threads,0)').replace('Jet mass=0,center=0','Acc mass=0,center=0').replace('Jet F=C*(di-dj-jexpm1(dg)*(dj*(1+ri)+rj*di+di*dj))','Acc F=Acc(C)*(Acc(di)-dj-jexpm1(dg)*(Acc(dj)*(1+ri)+Acc(rj)*di+Acc(di)*dj))').replace('std::vector<Jet> M(nb,0),X(nb,0)','std::vector<Acc> M(nb,0),X(nb,0)').replace('Jet a=0,b=0;for(int t=0;t<threads;++t)','Acc a=0,b=0;for(int t=0;t<threads;++t)')
(D/'mixed.cpp').write_text(s)
s=(D/'study.py').read_text().replace("D/'dual.cpp'","D/'mixed.cpp'").replace("D/'DUAL.npz'","D/'MIXED.npz'").replace("D/'DUAL.json'","D/'MIXED.json'")
s=s.replace("('shifted_geometry',.0002,v,0.),","").replace("[.001,.0003,.0001] if label=='base_theta' else [1e-5,3e-6,1e-6]","[.003,.001] if label=='base_theta' else [1e-7,3e-8]")
(D/'mixed_study.py').write_text(s)
