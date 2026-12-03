"""Local direct-beam Ly-alpha receivers for the conditional REI scenario. Units in variable names."""
from pathlib import Path
from functools import lru_cache
import numpy as np
import pandas as pd
from numpy.polynomial.legendre import leggauss
from scipy.integrate import cumulative_trapezoid
from scipy.special import voigt_profile
from scipy import constants as const

ROOT = Path(__file__).resolve().parent
MPC = const.parsec * 1e8                 # cm
C = const.c * 100                         # cm/s
R_E = const.physical_constants['classical electron radius'][0] * 100
KB = const.k * 1e7
MH = const.m_p * 1e3
LAM = 1215.6701e-8                        # cm
NU = C / LAM
FOSC = 0.4162
GAMMA = 6.265e8                           # Einstein A, /s
AREA = np.pi * R_E * C * FOSC             # integrated sigma, cm² Hz
WING = R_E * C * FOSC * GAMMA * LAM**2 / (4*np.pi)
AREF = 1/21
AE = 1/8
NAMES = {0:'ZERO', .01:'PLUS', -.01:'MINUS', .005:'HALF_PLUS', -.005:'HALF_MINUS'}


def rates(a, q):
    def hf(scale):
        return 67.4*np.sqrt(.000092/scale**4 + .315/scale**3 + 1-.315-.000092)
    s = q*hf(AREF)*(AREF/a)**3
    return np.hypot(hf(a), s), s           # km/s/Mpc


def opacity(detuning_hz, temperature):
    if np.any(np.asarray(temperature) <= 0):
        raise ValueError('positive gas temperature required')
    std = NU/C * np.sqrt(KB*temperature/MH)
    return AREA * voigt_profile(detuning_hz, std, GAMMA/(4*np.pi))


def wing(u_kms, h_kms_mpc, begin, end, n_hi):
    u = np.asarray(u_kms)
    if (end <= begin or begin < 0 or n_hi < 0 or
            np.any(u + h_kms_mpc*begin <= 0) or np.any(u + h_kms_mpc*end <= 0)):
        raise ValueError('red-side ordered finite patch required')
    return n_hi * WING * MPC * (end-begin) / ((u+h_kms_mpc*begin)*(u+h_kms_mpc*end)*1e10)


@lru_cache(maxsize=8)
def history(q, family='screen'):
    original = pd.read_csv(ROOT/'inputs/five_case_abundances.csv.gz')
    base = original[original['case']=='ZERO']
    n0 = np.median(base.nH_proper_cm3 * base.a**3)
    if family=='screen':
        if q not in (0,.01): raise ValueError('native screen only has ZERO/PLUS')
        df = pd.read_csv(ROOT/f'inputs/hh_{NAMES[q]}.csv.gz')
        a = df.a.to_numpy()
        h,s = rates(a,q)
        b = cumulative_trapezoid(s/h,np.log(a),initial=0)
        return a, df.time_s.to_numpy(), b, n0/a**3, (1-df.xHII).to_numpy(), df['T'].to_numpy()
    if family!='original': raise ValueError('unknown family')
    name = 'SHEAR_'+NAMES[q] if q else 'ZERO'
    df = original[original['case']==name]
    return tuple(df[k].to_numpy() for k in ['a','time_s','b','nH_proper_cm3','x_HI','temperature_K'])


def quadrature(edges, order):
    x,w = leggauss(order)
    mid = (edges[1:]+edges[:-1])*.5
    half = np.diff(edges)*.5
    return (mid[:,None]+half[:,None]*x).ravel(), (half[:,None]*w).ravel()


def sample(a, t, arrays, rq):
    if np.min(rq)<t[0] or np.max(rq)>t[-1]:
        raise ValueError('ray outside history support')
    return [np.interp(rq,t,col) for col in [a,*arrays]]


def ray(q, mu, u_kms, begin=1., end=10., order=4, family='screen', ae=AE, history_data=None):
    if abs(mu)>1 or not 0<=begin<end or np.any(np.asarray(u_kms)>=C/1e5):
        raise ValueError('invalid ray')
    a,t,b,n,x,T = history(q,family) if history_data is None else history_data
    if not a[0]<=ae<=a[-1]: raise ValueError('emission outside history')
    te=np.interp(ae,a,t)
    pos=(t-te)*C/MPC
    be=np.interp(0.,pos,b)
    edges=np.r_[begin,pos[(pos>begin)&(pos<end)],end]
    r,w=quadrature(edges,order)
    ar,br,nr,xr,Tr=sample(a,pos,[b,n,x,T],r)
    # Use expm1 for accurate red offsets at emission and small shear.
    d=br-be
    log_ratio=np.log(ae/ar)+.5*np.log1p((1-mu*mu)*np.expm1(2*d)+mu*mu*np.expm1(-4*d))
    du=-np.expm1(log_ratio)
    u=np.atleast_1d(u_kms)
    detuning=NU*(du[:,None]+np.exp(log_ratio[:,None])*u*1e5/C)
    return np.einsum('i,ij->j',w*nr*xr*MPC,opacity(detuning,Tr[:,None]))


def emission(q, family='screen'):
    a,t,b,n,x,T=history(q,family)
    return [float(np.interp(AE,a,col)) for col in [n,x,T]]


def tracer_neutral_density(rho, fraction):
    """Inside-out proxy: lowest-density cells neutral first, exactly matched neutral mass."""
    v=rho.ravel()
    idx=np.argsort(v,kind='stable')
    stock=np.cumsum(v[idx],dtype='float64')
    if not 0<=fraction<=1: raise ValueError('bad neutral fraction')
    target=fraction*stock[-1]
    k=np.searchsorted(stock,target)
    out=np.zeros(v.size)
    out[idx[:k]]=v[idx[:k]]
    if k<len(v): out[idx[k]]=target-(stock[k-1] if k else 0)
    return out.reshape(rho.shape)


def skewers(grid, offsets, fraction, nH, temperature, h, begin=1., end=10.,
            count=192, order=6, seed=1202, velocities=True, mode='uniform'):
    """Pencil beams in the +z direction at uniformly sampled integer mesh origins."""
    rho=grid['rho_over_mean'].astype('float64')
    vel=grid['vz_kms']; cells=rho.shape[-1]
    dx=float(grid['L_Mpch'])/float(grid['h'])/(1+float(grid['z']))/cells
    neutral=rho*fraction if mode=='uniform' else tracer_neutral_density(rho,fraction)
    if mode not in ('uniform','inside-out'): raise ValueError('unknown neutral model')
    edges=np.r_[begin,np.arange(np.floor(begin/dx)+1,np.ceil(end/dx))*dx,end]
    r,w=quadrature(edges,order)
    shift=np.floor(r/dx).astype(int); weight=r/dx-shift
    rng=np.random.default_rng(seed)
    origins=rng.integers(cells,size=(count,3))
    spectra=[]
    for i,j,k in origins:
        L=(k+shift)%cells; R=(L+1)%cells
        nHI=nH*((1-weight)*neutral[i,j,L]+weight*neutral[i,j,R])
        dv=((1-weight)*vel[i,j,L]+weight*vel[i,j,R]-vel[i,j,k]) if velocities else 0.
        u=offsets[None,:]+(h*r+dv)[:,None]
        sigma=opacity(NU*u*1e5/C,temperature)
        spectra.append(np.exp(-((w*nHI*MPC)@sigma)))
    return np.array(spectra), origins
