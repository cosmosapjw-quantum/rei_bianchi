"""Plot published Bianchi IGM diagnostics from the archived physical histories.

Run python make_figures.py --data <directory containing receiver.py>.
Requires NumPy, pandas, SciPy, Matplotlib, and a working PGF/pdfLaTeX.
"""
from pathlib import Path
import argparse
import json
import sys

import matplotlib as mpl
mpl.use("pgf")
mpl.rcParams.update({
    "pgf.texsystem":"pdflatex","pgf.rcfonts":False,"text.usetex":True,
    "font.family":"serif","font.size":10, "axes.titlesize":10.5,"axes.labelsize":10,
    "legend.fontsize":9,"xtick.labelsize":9,"ytick.labelsize":9,
    "axes.titlelocation":"left","axes.titlepad":6,"legend.frameon":False,
    "axes.spines.top":False,"axes.spines.right":False,"axes.linewidth":.7,
    "axes.axisbelow":True,"axes.formatter.useoffset":False,"lines.linewidth":1.65,
    "figure.constrained_layout.h_pad":.055,"figure.constrained_layout.w_pad":.055,
})
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import brentq

BLUE, ORANGE, GREEN, PLUM, BLACK = "#205493","#b44a16","#006d60","#804575","#242932"
STYLES=[(BLUE,"-"),(ORANGE,"--"),(GREEN,"-."),(PLUM,":")]
U_LABEL=r"Emission offset $u$ (km s$^{-1}$)"
Z_LABEL=r"Mean redshift $\bar z$"

def decorate(ax):
    for a in np.asarray(ax).flat:
        a.grid(axis="y",color="0.86",lw=.55)
        a.tick_params(direction="out",length=3)

def panels(n=2,height=2.75,rows=1,**kw):
    fig,ax=plt.subplots(rows,n,figsize=(7.1,height),layout="constrained",**kw)
    decorate(ax)
    return fig,ax

def save(fig,name):
    fig.savefig(out/(name+".pdf"),backend="pgf")
    plt.close(fig)

def iso_beam(h):
    a,t,x,_,_,_,T=h.T
    return np.exp(-ray(0,1,u,order=8,history_data=(a,t,np.zeros_like(a),nh0/a**3,1-x,T)))

def contact():
    fig,ax=panels(rows=2,height=3.98)
    for a in ax[:,0]:
        a.set(xlim=(16,4),xticks=[16,12,8,4])
    for a in ax[:,1]:
        a.set(xlim=(100,1000),xticks=[200,400,600,800,1000])
    ax[0,0].plot(z,base[:,2],"-",color=BLUE,label=r"$f_{\rm esc}=0.20$")
    ax[0,0].plot(z,high[:,2],"--",color=ORANGE,label=r"$f_{\rm esc}=0.25$")
    ax[0,0].set(title="(a) Hydrogen",ylabel=r"$x_{\rm H\,II}$",ylim=(-.04,1.07))
    ax[0,0].legend(loc="upper left",fontsize=8.6)
    for j,(col,ls,name) in enumerate([(GREEN,"-","He II"),(PLUM,"--","He III")],3):
        y=base[:,j]
        ax[1,0].plot(z,np.where(y>0,y,np.nan),ls,color=col,label=name)
    ax[1,0].set(title=r"(c) Helium at $f_{\rm esc}=0.20$",ylabel="Ion fraction",xlabel=Z_LABEL,
                yscale="log",ylim=(1e-8,1.55),yticks=[1e-8,1e-4,1])
    ax[1,0].legend(loc="lower right",fontsize=8.5)
    ax[0,1].plot(u,beam_base,"-",color=BLUE,label=r"$f_{\rm esc}=0.20$")
    ax[0,1].plot(u,beam_high,"--",color=ORANGE,label=r"$f_{\rm esc}=0.25$")
    ax[0,1].set(title=r"(b) Direct beam at $z=7$",ylabel=r"$T_{\rm FLRW}$",ylim=(.61,.93))
    ax[0,1].legend(loc="upper left",fontsize=8.5)
    delta=100*(beam_axis-beam_across)
    ax[1,1].plot(u,delta,color=GREEN)
    k=np.where(u==200)[0][0]
    ax[1,1].plot(u[k],delta[k],"o",color=GREEN,mfc="white",ms=4)
    ax[1,1].annotate(f"{delta[k]:.3f} pp",xy=(u[k],delta[k]),xytext=(405,.35),
                     arrowprops={"arrowstyle":"-","lw":.7},fontsize=9)
    ax[1,1].set(title="(d) Axial minus transverse",ylabel="Difference (pp)",
                xlabel=U_LABEL,ylim=(.1,.395))
    for a in ax[0]: a.tick_params(labelbottom=False)
    save(fig,"contact_figure")

def overview():
    fig,ax=panels(height=2.82)
    for beam,(col,ls),f in zip((beam_base,beam_high),STYLES,("0.20","0.25")):
        ax[0].plot(u,beam,ls,color=col,label=rf"$f_{{\rm esc}}={f}$")
    ax[0].set(title="(a) Isotropic transmission",ylabel=r"$T_{\rm dir}$",ylim=(.60,.90))
    ax[0].legend(loc="upper left")
    flrw=np.exp(-ray(0,1,u,order=8))
    for beam,col,ls,name,symbol in [(beam_axis,GREEN,"-","Axial","o"),(beam_across,PLUM,"--","Transverse","s")]:
        dy=100*(beam-flrw)
        ax[1].plot(u,dy,ls,color=col,label=name)
        ax[1].plot(200,dy[u==200],symbol,mfc="white",mec=col,ms=5)
    ax[1].axhline(0,color=BLACK,lw=.7)
    ax[1].set(title=r"(b) Directional shift at $f_{\rm esc}=0.20$",
              ylabel=r"$100(T_{\rm dir}-T_{\rm FLRW})$ (pp)",ylim=(-.18,.33))
    ax[1].legend(loc="upper right",ncol=2,columnspacing=.8)
    for a in ax:a.set(xlim=(100,1000),xticks=[200,400,600,800,1000],xlabel=U_LABEL)
    save(fig,"overview")

def abundances():
    df=pd.read_csv(data/"inputs/five_case_abundances.csv.gz")
    ref=df[df["case"]=="ZERO"]
    zz=ref.zbar.to_numpy()
    tt=ref.time_s.to_numpy()/(365.25*86400*1e9)
    fig,ax=panels(rows=2,height=4.10,sharex=True)
    fam=[[("Y_HI","H I"),("Y_HII","H II")],
         [("Y_HeI","He I"),("Y_HeII","He II"),("Y_HeIII","He III")],
         [("Y_e",r"$e^-$")]]
    for a,group in zip(ax.flat,fam):
        for (field,name),(col,ls) in zip(group,STYLES):
            y=ref[field].to_numpy()
            a.plot(zz,np.where(y>0,y,np.nan),ls,color=col,label=name)
        a.set(yscale="log",ylim=(1e-10,1.8),yticks=[1e-10,1e-8,1e-6,1e-4,.01,1])
        if len(group)>1:a.legend(loc="lower right",fontsize=8.4,labelspacing=.12)
    a=ax[1,1]
    for shear,col,ls in [(.005,BLUE,"-"),(.01,ORANGE,"--")]:
        p=df[df.q_ref==shear]; m=df[df.q_ref==-shear]
        assert np.array_equal(p.zbar,zz) and np.array_equal(m.zbar,zz)
        assert np.max(np.abs(p.Y_e.to_numpy()-m.Y_e.to_numpy()))<8e-15
        a.plot(zz,1e6*(p.Y_e.to_numpy()-ref.Y_e.to_numpy()),ls,color=col,label=rf"$|q|={shear:.3f}$")
    a.legend(loc="lower left",fontsize=8.4)
    a.set_ylabel(r"$10^6(Y_e-Y_{e,0})$")
    for a,h in zip(ax.flat,["(a) Hydrogen","(b) Helium","(c) Free electrons","(d) Shear response"]):
        a.set(title=h,xlim=(20,4),xticks=[20,16,12,8,4])
    for a in ax[:,0]:a.set_ylabel("Number per baryon")
    for a in ax[1]:a.set_xlabel(Z_LABEL)
    for a in ax[0]:
        top=a.secondary_xaxis("top")
        top.set(xticks=np.interp([0.,.3,1.],tt,zz),xticklabels=["0","0.3","1.0"])
        top.set_xlabel(r"$t-t_{20}$ (Gyr)",labelpad=1)
        top.tick_params(direction="out",length=3,pad=1)
        top.spines["top"].set_visible(True)
    save(fig,"abundances")

def sensitivity():
    fig,ax=panels(rows=2,height=4.05,sharex=True)
    for j,(h,head,m1,m2,col,ls) in enumerate([
        (high,r"(a) Raise $f_{\rm esc}$ to 0.25",1.,.001,ORANGE,"-"),
        (warm,r"(b) Start the gas at 20 K",1e5,1.,BLUE,"--")]):
        ax[0,j].plot(z,(h[:,2]-base[:,2])*m1,ls,color=col)
        ax[1,j].plot(z,(h[:,-1]-base[:,-1])*m2,ls,color=col)
        ax[0,j].set(title=head,ylabel=r"$\Delta x_{\rm H\,II}$" if j==0 else r"$10^5\,\Delta x_{\rm H\,II}$")
        ax[1,j].set(ylabel=r"$\Delta T_g$ ($10^3$ K)" if j==0 else r"$\Delta T_g$ (K)",
                    xlabel=Z_LABEL,xlim=(20,4),xticks=[20,16,12,8,4])
        for a in ax[:,j]:a.axhline(0,color=BLACK,lw=.7)
    ax[1,0].axvline(5.83786,color="0.4",ls=":",lw=1)
    ax[1,0].annotate(r"$\bar z=5.84$",xy=(5.83786,0),xytext=(10,-.85),ha="center",
                     arrowprops={"arrowstyle":"-","lw":.6})
    # The 12 K initial offset otherwise hides the late sub-kelvin crossing.
    zoom=ax[1,1].inset_axes([.52,.56,.45,.41])
    zoom.plot(z,warm[:,-1]-base[:,-1],"--",color=BLUE,lw=1.15)
    zoom.axhline(0,color=BLACK,lw=.65)
    zoom.axvline(5.66757,color="0.35",lw=.65,ls=":")
    zoom.set(xlim=(6.3,5.),ylim=(-.16,.07),xticks=[6,5.5],yticks=[-.1,0])
    zoom.tick_params(labelsize=7.5,direction="out",pad=1,length=2)
    zoom.set_title(r"$\Delta T_g$ (K), late times",fontsize=7.6,pad=1.5)
    save(fig,"sensitivity")

def cavity():
    fig,ax=panels(height=2.8)
    for b,(col,ls) in zip([.25,.5,1.,2.],STYLES):
        ax[0].plot(u,np.exp(-ray(.01,1.,u,begin=b,order=8)),ls,color=col,label=f"{b:g} pMpc")
    ax[0].set(title=r"(a) Transparent inner path $B$",ylabel=r"Axial $T_{\rm dir}$",xlabel=U_LABEL,
              xlim=(100,1000),xticks=[200,400,600,800,1000],ylim=(.18,1))
    ax[0].legend(loc="lower right",ncol=2,columnspacing=.8,handlelength=1.7)
    offsets=np.array([100.,200.,500.])
    L=np.geomspace(1,10,120)
    def tau(end):return ray(.01,1.,offsets,begin=1.,end=end,order=8)
    total=tau(10)
    frac=np.vstack([np.zeros_like(offsets)]+[tau(i)/total for i in L[1:]])
    assert np.all(np.diff(frac,axis=0)>=0)
    med=[]
    for k,(velocity,(col,ls)) in enumerate(zip(offsets,STYLES)):
        ax[1].plot(L,frac[:,k],ls,color=col,label=rf"{velocity:g} km s$^{{-1}}$")
        med.append(brentq(lambda l:tau(l)[k]/total[k]-.5,1.+1e-8,10,xtol=1e-11))
    ax[1].axhline(.5,color="0.3",ls=":",lw=.7)
    ax[1].set(title="(b) Where the opacity accumulates",xlim=(1,10),xlabel=r"Path length $L$ (proper Mpc)",
              ylabel=r"$\tau(1,L)/\tau(1,10)$",xticks=[1,3,5,7,9],ylim=(0,1.04))
    ax[1].legend(loc="lower right",fontsize=8)
    save(fig,"cavity")
    from receiver import AE,C,MPC,NU,opacity
    a,t,b,nh,x,T=history(.01)
    distance=(t-np.interp(AE,a,t))*C/MPC
    path=np.linspace(1.,10.,65537)
    aa,bb,nn,xx,temp=[np.interp(path,distance,k) for k in (a,b,nh,x,T)]
    ratio=AE/aa*np.exp(-2*(bb-np.interp(0.,distance,b)))
    du=NU*(1.-ratio[:,None]*(1.-offsets*1e5/C))
    integ=MPC*(nn*xx)[:,None]*opacity(du,temp[:,None])
    independent=cumulative_trapezoid(integ,path,axis=0,initial=0.)
    mid=np.array([np.interp(v/2.,independent[:,j],path) for j,v in enumerate(independent[-1])])
    r=dict(velocity_offset_kms=offsets.tolist(),half_depth_path_proper_Mpc=med,total_tau=total.tolist(),
           begin_proper_Mpc=1,end_proper_Mpc=10,independent_trapezoid_nodes=len(path),
           max_abs_half_depth_difference_proper_Mpc=float(max(abs(mid-med))),
           max_abs_total_optical_depth_difference=float(max(abs(independent[-1]-total))))
    assert r["max_abs_half_depth_difference_proper_Mpc"]<2e-8 and r["max_abs_total_optical_depth_difference"]<1e-8
    (out/"opacity_depth.json").write_text(json.dumps(r,indent=2)+"\n")

def spatial():
    fig,ax=panels(height=2.75,sharex=True,sharey=True)
    raw=np.load(data/"skewers.npz")
    for a,k,col,name in zip(ax,["uniform","inside_out"],[BLUE,ORANGE],["(a) Uniform neutral fraction","(b) Low-density cells neutral"]):
        lo,md,hi=np.quantile(raw[k],[.1,.5,.9],axis=0)
        a.fill_between(u,lo,hi,color=col,alpha=.14)
        for y in (lo,hi):a.plot(u,y,":",lw=1.2,color=col)
        a.plot(u,md,color=col,lw=1.85)
        a.set(title=name,xlabel=U_LABEL,xlim=(100,1000),xticks=[200,400,600,800,1000],ylim=(.44,.99))
        a.text(.04,.96,"Median and 10--90\\% range",transform=a.transAxes,va="top",fontsize=8.5)
    ax[0].set_ylabel(r"$T_{\rm dir}$")
    save(fig,"spatial")

def scattering():
    fig,ax=panels(height=2.75)
    d=pd.read_csv(data/"scattering/profile.csv")
    stats=json.loads((data/"scattering/checks.json").read_text())
    for name,col,ls,label in [
        ("All impact parameters",BLUE,"-","All photons"),
        ("Projected radius < 0.25 r*",ORANGE,"--",r"$R_\perp<0.261$ pMpc")]:
        q=d[(d.quantity=="source frame")&(d.selection==name)]
        edges=np.r_[q.lower_scaled,q.upper_scaled.iloc[-1]]*stats["owner_anchor"]["ustar_kms"]
        ax[0].stairs(q.density,edges,baseline=None,color=col,linestyle=ls,label=label)
    ax[0].set(xscale="log",title="(a) Aperture-selected spectrum",xlabel=r"Source-frame red offset (km s$^{-1}$)",
              ylabel=r"$dP/d\ln u_{\rm src}$")
    ax[0].legend(loc="upper left",fontsize=8.5)
    for j,(case,col,m) in enumerate([("Isotropic",BLACK,"o"),("REI shear",GREEN,"s"),("Gradient stress test",PLUM,"^")]):
        v=stats["cases"][case]
        ax[1].errorbar(v["mean_last_P2"]-v["target_last_P2"],j,xerr=v["SE"],fmt=m,color=col,capsize=3)
    ax[1].axvline(0,color=BLACK,ls="--",lw=.7)
    ax[1].set(title="(b) Angular Monte Carlo check",yticks=[0,1,2],yticklabels=["Isotropic","Gas shear","Stress test"],
              xlabel=r"$\langle P_2\rangle_{\rm MC}-\epsilon/5$",ylim=(2.6,-.6),xlim=(-.006,.004),
              xticks=[-.005,0,.003])
    save(fig,"scattering")

def refinement():
    raw=json.loads((data/"donors/matched_receiver_2048.json").read_text())
    fig,ax=panels(height=2.60,sharex=True)
    x=raw["velocity_offset_kms"]
    for a,k,scale,title,ylab in [
        (ax[0],"ZERO",1e7,"(a) Isotropic transmission",r"$10^7|\delta T_{\rm FLRW}|$"),
        (ax[1],"D_axis_minus_transverse",1e9,"(b) Directional contrast",r"$10^9|\delta(T_\parallel-T_\perp)|$")]:
        for i,(pair,col,ls,symbol,label) in enumerate([
            ("512_to_1024",BLUE,"-","o",r"$512\to1024$"),("1024_to_2048",ORANGE,"--","s",r"$1024\to2048$")]):
            y=np.array(raw["errors"][pair][k]["abs"])*scale
            a.plot(x,y,ls,marker=symbol,color=col,mfc="white",label=label)
        a.set(title=title,xlabel=U_LABEL,ylabel=ylab,xticks=x,xlim=(70,530),ylim=(0,None))
        a.legend(loc="best",fontsize=8.6)
    save(fig,"refinement")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--output",type=Path,default=Path(__file__).resolve().parent/"fig")
    args=parser.parse_args()
    data=args.data.resolve()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(data))
    from receiver import history,ray
    u=np.arange(100.,1001.,10)
    raw=np.load(data/"ax12/fine_states.npz")
    base,high,warm=[raw[k] for k in ("BASE_ZERO","FESC_025_ZERO","TGAS20K_ZERO")]
    z=1/base[:,0]-1
    a,_,_,nh,_,_=history(0)
    nh0=np.median(nh*a**3)
    beam_base=iso_beam(base)
    beam_high=iso_beam(high)
    beam_axis,beam_across=[np.exp(-ray(.01,mu,u,order=8)) for mu in (1.,0.)]
    contact()
    overview()
    abundances()
    sensitivity()
    cavity()
    spatial()
    scattering()
    refinement()
