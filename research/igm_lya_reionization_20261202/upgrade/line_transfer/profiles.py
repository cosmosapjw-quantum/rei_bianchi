"""Integrate direct Ly-alpha photon profiles and separate absorber responses.

Usage: python profiles.py --data /path/to/published/igm --plot
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data", type=Path, required=True)
parser.add_argument("--plot", action="store_true")
args = parser.parse_args()
sys.path.insert(0, str(args.data.resolve()))
from receiver import history, ray

raw = np.load(args.data / "ax12/fine_states.npz")
a0, _, _, n0, _, _ = history(0)
nh0 = np.median(n0 * a0**3)

def isotropic(case):
    a, t, x, _, _, _, temp = raw[case + "_ZERO"].T
    return a, t, np.zeros_like(a), nh0 / a**3, 1-x, temp

base, raised = isotropic("BASE"), isotropic("FESC_025")
assert np.array_equal(base[0], raised[0]) and np.array_equal(base[1], raised[1])
gas = history(.01)

def spectra(u):
    def direct(state, q, mu):
        return np.exp(-ray(q, mu, u, begin=1., end=10., order=8, history_data=state))
    beams = [direct((*base[:4], neutral, temp), 0, 0)
             for neutral in (base[4], raised[4]) for temp in (base[5], raised[5])]
    old, temp_only, neutral_only, new = beams
    neutral = .5 * ((neutral_only-old) + (new-temp_only))
    thermal = .5 * ((temp_only-old) + (new-neutral_only))
    np.testing.assert_allclose(new-old, neutral+thermal, rtol=0, atol=1e-14)
    def split(factor):
        st = (*gas[:2], gas[2]*factor, *gas[3:])
        return direct(st,.01,1)-direct(st,.01,0)
    def derivative(eps):
        return (split(eps)-split(-eps))/(2*eps)
    slope = derivative(.001)
    np.testing.assert_allclose(slope, derivative(.0005), rtol=0, atol=1e-9)
    return dict(T_FLRW=old,T_FLRW_fesc025=new,source_delta=new-old,neutral_factor=neutral,
                thermal_profile_factor=thermal,direction_delta=split(1),first_order_direction=slope)

def integrate(n):
    x, w = leggauss(n)
    u = 500.*(1+x)
    rows = []
    signals = spectra(u)
    for centre in (100.,200.,400.):
        W = np.exp(-.5*((u-centre)/80.)**2)
        rows.append(dict(centre_kms=centre,sigma_kms=80.,**{
            k:float(np.average(v,weights=w*W)) for k,v in signals.items()}))
    return rows

def plot():
    import matplotlib as mpl
    mpl.use("pgf")
    mpl.rcParams.update({"pgf.texsystem":"pdflatex","pgf.rcfonts":False,"text.usetex":True,
        "font.family":"serif","font.size":10,"axes.labelsize":10,"axes.titlesize":10,"legend.fontsize":8.5,
        "axes.spines.top":False,"axes.spines.right":False,"axes.formatter.useoffset":False})
    import matplotlib.pyplot as plt
    u = np.linspace(0.,1000.,1001)
    g = np.exp(-.5*((u-200.)/80.)**2)/(80.*np.sqrt(2*np.pi)*(ndtr(10.)-ndtr(-2.5)))
    s = spectra(u)
    fig, ax = plt.subplots(1,3,figsize=(7.1,2.6),sharex=True,layout="constrained")
    ax[0].plot(u,1000*g,"--",color=".18",label="Emitted")
    ax[0].plot(u,1000*g*s["T_FLRW"],color="#205493",label="Direct")
    ax[0].legend(frameon=False)
    for a,col,k,factor,linestyle in [(ax[1],"#b44a16","source_delta",1e3,"-"),(ax[2],"#006d60","direction_delta",1e5,"-.")]:
        y = factor*g*s[k]
        a.fill_between(u,0,y,color=col,alpha=.12)
        a.plot(u,y,linestyle,color=col)
    for a,title,lab in zip(ax,["(a) Direct photons","(b) Source response","(c) Directional response"],
                           [r"$10^3\,dP/du$",r"$10^3\,\Delta(dP/du)$",r"$10^5\,\Delta(dP/du)$"]):
        a.set_title(title,loc="left")
        a.set(xlabel=r"$u$ (km s$^{-1}$)",ylabel=lab,xlim=(0,560),xticks=[0,200,400],ylim=(0,None))
        a.grid(axis="y",color=".88",lw=.55)
    fig.savefig(HERE.parent/"paper"/"fig"/"line_profile.pdf")

if __name__=="__main__":
    rows48,rows96=integrate(48),integrate(96)
    error=max(abs(a[k]-b[k]) for a,b in zip(rows48,rows96) for k in a)
    assert error<1e-11
    (HERE/"results.json").write_text(json.dumps({
        "weights":"Truncated Gaussian over 0--1000 km/s, photon number in the source frame",
        "scenario":"z=7; gas interval [1,10] proper Mpc, identical emitted line across cases",
        "rows":rows96,"max_GL48_to_GL96":error,
        "units":"responses are transmitted fractions; multiply by 100 for percentage points"}, indent=2)+"\n")
    if args.plot:
        plot()
