"""Cold-wing random flights, with independent analytic tests in the isotropic limit."""
from pathlib import Path
import json
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.integrate import quad
from scipy.stats import kstest

HERE = Path(__file__).resolve().parent
N = 131072
Y0 = 0.01
SNAPSHOTS = (0.03, 0.10)
# Dimensionless oracle tolerances fixed before execution.
MAX_Z = 5.0
KS_LIMIT = np.sqrt(np.log(2 / 1e-5) / (2*N))
P2 = np.polynomial.legendre.Legendre([0,0,1])


def physical_scales(data, case):
    row = data['samples'][case]
    cosmo = data['scenario_cosmology']
    om,orr = cosmo['omega_m'],cosmo['omega_r']
    H0 = cosmo['h0_km_s_mpc']*1e5/cosmo['mpc_cm']
    def hubble(a):
        return H0*np.sqrt(om/a**3+orr/a**4+(1-om-orr))
    a = float(row['a'])
    shear = float(row['q_ref'])*hubble(1/21)*(1/(21*a))**3
    H = np.hypot(hubble(a),shear)
    # cgs, ordinary (cycle) frequency. sigma(u)=C/u^2, u in cm/s.
    r_e,c,f12,Gamma,lam = 2.8179403262e-13,2.99792458e10,0.4162,6.265e8,1.21567e-5
    C = r_e*c*f12*Gamma*lam**2/(4*np.pi)
    nHI = float(row['x_HI'])*float(row['nH_proper_cm3'])
    u_star = nHI*C/H
    r_star = u_star/H
    bth = np.sqrt(2*1.380649e-16*float(row['temperature_K'])/1.6735575e-24)
    return dict(epsilon=2*shear/H,nHI_cm3=nHI,H_per_s=H,
                ustar_kms=u_star/1e5,rstar_proper_Mpc=r_star/cosmo['mpc_cm'],
                bth_kms=bth/1e5,inj_over_thermal=Y0*u_star/bth,zbar=float(row['zbar']))


def run_flights(epsilon, seed, capture):
    """Steady central source, isotropic direction at each coherent wing scattering.

    Position is in units of u*/H. y=(nu_alpha-nu)/(nu_alpha u*/c).
    A dimensionless tensor A=diag(1-eps/2,1-eps/2,1+eps) gives v/u*=A r.
    """
    rng = np.random.default_rng(seed)
    tensor = np.array([1-epsilon/2,1-epsilon/2,1+epsilon])
    if np.min(tensor)<=0:
        raise ValueError("This infinite homogeneous flow requires expansion in every direction")
    position = np.zeros((N,3))
    y = np.full(N,Y0)
    n_events = np.zeros(N,dtype=np.int32)
    last_mu = np.empty(N)
    impact = np.empty(N)
    y_src = np.empty(N)
    snap = {v:np.full(N,np.nan) for v in SNAPSHOTS} if capture else {}
    active = np.arange(N)
    while len(active):
        mu = rng.uniform(-1,1,len(active))
        phi = rng.uniform(0,2*np.pi,len(active))
        perp = np.sqrt(1-mu*mu)
        direction = np.column_stack([perp*np.cos(phi),perp*np.sin(phi),mu])
        k = 1+epsilon*P2(mu)
        start = y[active]
        xi = rng.exponential(size=len(active))
        product = k*xi*start
        hit = product < 1.0
        stop = np.full(len(active),np.inf)
        stop[hit] = start[hit]/(1-product[hit])
        for v,r2 in snap.items():
            within = (start<v)&(v<=stop)
            if np.any(within):
                point = (position[active[within]]
                         +direction[within]*((v-start[within])/k[within])[:,None])
                r2[active[within]]=np.sum(point*point,axis=1)
        leave = ~hit
        done = active[leave]
        last_mu[done] = mu[leave]
        pos = position[done]
        outgoing = direction[leave]
        impact[done] = np.linalg.norm(np.cross(pos,outgoing),axis=1)
        y_src[done] = start[leave]-np.sum(outgoing*tensor*pos,axis=1)
        active = active[hit]
        # Stable length (stop-start)/k even for tiny integrated optical depth.
        length = start[hit]**2*xi[hit]/(1-product[hit])
        position[active] += length[:,None]*direction[hit]
        y[active] = stop[hit]
        n_events[active] += 1
    return y, last_mu, impact, y_src, n_events, snap


def m2_exact(end):
    """Exact for isotropic coherent flights injected at a fixed origin at y0."""
    def inner(t):
        # E[n(s).n(t)] equals P(no collision between s and t).
        return quad(lambda s: np.exp(1/t-1/s),Y0,t,epsabs=1e-13)[0]
    return 2*quad(inner,Y0,end,epsabs=1e-13)[0]


def main():
    feed = json.loads((HERE/'input.json').read_text())
    anchor = physical_scales(feed,'SHEAR_PLUS')
    zero = physical_scales(feed,'ZERO')
    cases = [('Isotropic',0.,37001),('REI shear',anchor['epsilon'],37002),
             ('Gradient stress test',0.30,37003)]
    fig,axes = plt.subplots(1,2,figsize=(11.0,4.05))
    angle_bins=np.linspace(0,1,11)
    velocity_bins=np.geomspace(0.03,10,42)
    reports={}
    profiles=[]
    for j,(label,eps,seed) in enumerate(cases):
        y,mu,impact,observed,counts,snap=run_flights(eps,seed,j==0)
        p2=P2(mu)
        # E[P2^2] from stationary final directions p(mu)=(1+eps*P2(mu))/2.
        mean_target=eps/5
        se=np.sqrt((1/5+2*eps/35-mean_target**2)/N)
        zscore=(np.mean(p2)-mean_target)/se
        report=dict(seed=seed,epsilon=eps,N=N,mean_last_P2=float(np.mean(p2)),
                    target_last_P2=mean_target,SE=se,z_score=zscore,
                    mean_collisions=float(np.mean(counts)),
                    escaped_photons=len(mu),captured_aperture_p025=float(np.mean(impact<0.25)),
                    source_y_quantiles=np.quantile(observed,[.1,.5,.9]).tolist(),
                    finite_injection_TV_bound=np.exp(-1/(Y0*max(1-eps/2,1+eps))))
        scale = zero if j == 0 else anchor
        report['fraction_last_gas_offset_gt_0p1c'] = float(np.mean(y*scale['ustar_kms']>0.1*299792.458))
        report['fraction_source_offset_outside_plot'] = float(np.mean((observed<velocity_bins[0])|(observed>=velocity_bins[-1])))
        assert len(mu)==N and all(np.all(np.isfinite(x)) for x in (y,mu,observed,impact))
        assert abs(zscore)<MAX_Z, report
        if j==0:
            D=kstest(y,lambda yy: np.where(yy<Y0,0,np.exp(-1/np.maximum(yy,Y0)))).statistic
            zcounts=(counts.mean()-1/Y0)/np.sqrt(1/(Y0*N))
            report.update(ks_last_y=D,ks_DKW_limit=KS_LIMIT,collision_mean_z=zcounts)
            assert D<KS_LIMIT and abs(zcounts)<MAX_Z
            report['snapshots']={}
            for v,r2 in snap.items():
                exact=m2_exact(v)
                s=np.std(r2,ddof=1)/np.sqrt(N)
                z=(np.mean(r2)-exact)/s
                diffusion=2*(v**3-Y0**3)/3
                report['snapshots'][str(v)]=dict(mean_r2=float(np.mean(r2)),exact=exact,
                    diffusion=diffusion,ratio_exact_to_diffusion=exact/diffusion,standard_error=s,z=z)
                assert np.all(np.isfinite(r2)) and abs(z)<MAX_Z
        if j==1:
            for selection,mask,col in [('All impact parameters',np.ones(N,dtype=bool),'#173b69'),
                                    ('Projected radius < 0.25 r*',impact<.25,'#bf482a')]:
                # Normalize both to *all emitted photons*: area reduction is physical aperture loss.
                h,_=np.histogram(observed[mask],bins=velocity_bins)
                mid=np.sqrt(velocity_bins[1:]*velocity_bins[:-1])
                frac=h/(N*np.diff(np.log(velocity_bins)))
                axes[0].stairs(frac,velocity_bins*anchor['ustar_kms'],color=col,lw=2,label=selection,baseline=None)
                profiles.extend([('source frame',selection,float(x0),float(x1),int(n),float(val)) for
                    x0,x1,n,val in zip(velocity_bins[:-1],velocity_bins[1:],h,frac)])
        # All runs are retained numerically. Plot angular stress & control (owner signal is small).
        h,_=np.histogram(abs(mu),bins=angle_bins)
        dens=h/(N*np.diff(angle_bins))
        profiles.extend([('terminal angle',label,float(x0),float(x1),int(n),float(val)) for
                        x0,x1,n,val in zip(angle_bins[:-1],angle_bins[1:],h,dens)])
        if j!=0:
            colors=['','#176654','#774789']
            x=(angle_bins[1:]+angle_bins[:-1])/2
            dx=(j-1.5)*.012
            # Binomial marginal uncertainty for fraction in each angular bin.
            error=np.sqrt((h/N)*(1-h/N)/N)/np.diff(angle_bins)
            axes[1].errorbar(x+dx,dens,yerr=error,fmt='o',markersize=3.8,color=colors[j],label=label)
            grid=np.linspace(0,1,201)
            axes[1].plot(grid,1+eps*P2(grid),color=colors[j],lw=1.5)
        reports[label]=report
    axes[0].set(xscale='log',xlabel='Red velocity offset in source frame (km/s)',
        ylabel='Photon fraction per unit ln(offset)',title='Escaped spectrum in the source frame')
    axes[0].legend(frameon=False,fontsize=8)
    axes[1].set(xlim=(0,1),xlabel='Absolute escape-direction cosine |μ|',
        ylabel='Probability density',title='Direction of the escaping photons')
    axes[1].axhline(1,color='gray',lw=.7,ls=':')
    axes[1].legend(frameon=False,fontsize=8)
    for ax in axes:
        ax.spines[['top','right']].set_visible(False)
    fig.suptitle('Lyα multiple scattering in a locally expanding neutral medium',fontsize=14)
    fig.text(.5,.025,'Frozen REI gas at z̄ = %.3f  •  Cold, coherent wing  •  131,072 packets per case  •  Curves at right: analytic angular law'%anchor['zbar'],ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.07,1,.95))
    fig.savefig(HERE/'resonant_scattering.png',dpi=200)
    plt.close(fig)
    (HERE/'checks.json').write_text(json.dumps({'model':'cold coherent uniform infinite wing; local linear flow',
        'thresholds':{'max_standard_errors':MAX_Z,'KS_limit':KS_LIMIT},'y0':Y0,
        'owner_anchor':anchor,'owner_zero':zero,'cases':reports},indent=2)+'\n')
    with (HERE/'profile.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['quantity','selection','lower_scaled','upper_scaled','N_in_bin','density']);w.writerows(profiles)


if __name__=='__main__':
    main()
