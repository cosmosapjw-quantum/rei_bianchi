# Physical nonphoto derivative and fixed-mean curvature

## 1. Exact finite-map derivative

Fix n_H>0, n_He>0, a>0, dt>0 and the initial discrete spectrum. The material variables are Y=(x,y,z,w), with fractions x=x_HII, y=x_HeII, z=x_HeIII, x in (0,1), y,z>0, y+z<1 and thermal w in eV/H. Set r=n_He/n_H, e=x+r y+2r z, I=x+r y+4r z, P=1+r+e. Then

T=2w/(3 k_B,eV P), f=4r z/I,
B=n_H e I Lambda_ff(T) dt/eV_erg,
C=theta_e c sigma_T n_H e dt, theta_e=k_B T/(m_e c^2),

where consistent cm units give c in cm/s, sigma_T in cm^2, n_H in cm^-3. The code may use the exactly equivalent SI density conversion. B and all spectral energy transfers Q are eV/H; C is dimensionless.

For any fixed direction dY:

de=dx+r dy+2r dz; dI=dx+r dy+4r dz;
dT=T(dw/w-de/P);
df=4r(dz I-z dI)/I^2;
dB=B(de/e+dI/I+beta_ff dT/T);
dC=C(de/e+dT/T).

The native coefficient is Lambda_ff=A sqrt(T)(1.1+0.34 exp[-u^2/3]), u=5.5-log10(T), A=1.43e-27 in its original erg cm^3 s^-1 normalization. Therefore

beta_ff = 1/2 + [0.34 exp(-u^2/3)/(1.1+0.34 exp(-u^2/3))] 2u/(3 ln 10).

Other provider coefficients are the exact finite formulas in igm_rates.rs. Differentiate exp, products, quotient and powers by ordinary chain rule on each open branch. The active rate-floor derivative is zero. Preserve branches at T=5500 K, T/TEVK=0.8, CE exponential cap and the CI max floor; refuse cross-branch finite comparisons rather than silently extrapolating.

Let the three event net rates be d_i=CI_i-RR_i-delta_i1 DR. Let K=(dt/(n_H eV_erg))(CI_thermal+RR_thermal+DR_thermal+CE_thermal), excluding bolometric free-free. Native spectral replacement gives

g=(dt d_0/n_H, dt(d_1-d_2)/n_He, dt d_2/n_He, -K-Q_C1-Q_FF-Q_C2).

This follows by replacing native CMB exchange by -(Q_C1+Q_C2) n_H eV_erg/dt and applying FF emission/absorption: -emission+absorption=-Q_FF n_H eV_erg/dt. The provider's original gross FF B is therefore absent from K. No extra CMB derivative survives.

R(Y)=Y-Y_old-g(Y); hence dR=dY-dg and dR_E=dw+dK+dQ_C1+dQ_FF+dQ_C2. Compose the C4AG stable spectral dual map with (dT,df,dB,dC). Preserve old spectral values, then C/2–FF–C/2 composition, including each subflow's propagated spectral derivative. This defines the complete finite nonphoto JVP at fixed incoming spectrum. It does not differentiate evolving geometry or the previous accepted state.

The stable FF increment is Delta=(f_eq-f_bb-d)(-expm1(-tau)); compute its derivative directly. Differentiating (new-old) after large-stock subtraction can erase the tiny energy response even when the final stock is accurate. Sum channels independently before the residual combination. At a Gaunt knot the interpolant is continuous but generally not differentiable, so use branch-specific one-sided statements or a marked refusal.

## 2. Mean-parameterized positive tilt

For fixed real nodes v_i and positive weights w_i with total N, define p_i(lambda)=w_i exp(lambda v_i)/sum_j w_j exp(lambda v_j), mean mu, variance V, and third central moment kappa_3. V>0 when at least two positive-weight nodes differ. Because dmu/dlambda=V>0, lambda is locally a smooth function of mu; globally mu spans the open convex hull. Let t_i=v_i-mu. The exact identities are

dp_i/dlambda=p_i t_i, dV/dlambda=kappa_3, dt_i/dlambda=-V.

Consequently

p'_i(mu)=p_i t_i/V,
p''_i(mu)=p_i[(t_i^2-V)/V^2 - t_i kappa_3/V^3].

Proof: apply (1/V)d/dlambda to p_i t_i/V. The product derivative produces p_i(t_i^2-V)/V^2 and derivative of 1/V gives the final third-moment term. Summing yields sum p'=sum p''=0; multiplying by v and summing yields sum v p'=1 and sum v p''=0. Units: p' has inverse-node units and p'' inverse-node-squared units. No assumption about node ordering is needed.

For any fixed kernel K_i, F(mu)=N sum p_i K_i has F'=N sum p'_i K_i and F''=N sum p''_i K_i. All native fixed-node number/energy/photo/heat/event channels are such linear kernels. For two nodes p is affine in mu, so p''=0 exactly, a nontrivial degeneracy check. V=0 is excluded because a fixed single node cannot vary its mean. Moving v_i, absorption cross sections or optical depths introduce additional terms and are outside this identity.

A centered high-precision mean perturbation supplies an independent finite test of F''. A finite quadratic Taylor model is local; no uniform truncation bound is claimed from a finite sample. The theory establishes derivatives, not the size of a safe production Newton step.

## 3. Physical boundary extension used after the actual capture

C6 found y=z=0 at the first native evaluation. The displayed provider/EOS expressions contain no division by y or z; with x>0, e>0, I>0 and w>0 they have a smooth algebraic extension in these coordinates on each fixed temperature branch. Restricting that extension to boundary-preserving directions therefore gives the physical face derivative. The verified initial H/thermal/mixed directions keep y=z=0; its two scaled helium directions are identically zero. No full four-coordinate boundary Jacobian or two-sided physical variation into negative fractions is asserted. This is the explicit domain extension behind the C6 correction, while R3 preserves the original pre-capture contract.
