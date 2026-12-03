"""Draw the accepted-step thermal budget and the coupled Gaunt-factor response."""
import argparse
import json
from pathlib import Path

import matplotlib as mpl
mpl.use("pgf")
mpl.rcParams.update({
    "pgf.texsystem":"pdflatex","pgf.rcfonts":False,"text.usetex":True,
    "font.family":"serif","font.size":10,"axes.labelsize":10,"axes.titlesize":10.5,
    "axes.titlelocation":"left","xtick.labelsize":9,"ytick.labelsize":9,
    "axes.spines.top":False,"axes.spines.right":False,"axes.axisbelow":True,
    "axes.linewidth":.7,"lines.linewidth":1.65,"legend.fontsize":9,"legend.frameon":False,
})
import matplotlib.pyplot as plt
import numpy as np

BLUE, ORANGE, GREEN = "#205493", "#b44a16", "#006d60"
HERE = Path(__file__).resolve().parent
CHANNELS = {
    "photo_HI":r"H\,I photoheating","photo_He":"He photoheating",
    "coll_ion":"Coll. ionization","coll_exc":"Coll. excitation",
    "recomb":"Recombination","freefree":"Free--free","Compton":"Compton",
    "expansion":"Expansion","particles":"Particle number",
}

def budget(output):
    values=json.loads((HERE/"thermal_summary.json").read_text())["grids"]["512"]["FESC_025"]["crossings"][0]
    fig,axes=plt.subplots(1,2,figsize=(7.1,3.36),sharey=True)
    fig.subplots_adjust(left=.176,bottom=.19,right=.978,top=.88,wspace=.18)
    for ax,stat,scale,title,label in zip(axes,("group_local_contrast_K_Myr","group_cumulative_contrast_K"),(1.,.001),
                ["(a) Rate at the crossing","(b) Integrated to the crossing"],
                [r"$\Delta\dot T$ (K Myr$^{-1}$)",r"$\int\Delta\dot T\,dt$ ($10^3$ K)"]):
        for j,k in enumerate(CHANNELS):
            v=scale*values[stat][k]
            color=ORANGE if v>0 else BLUE
            ax.hlines(j,0,v,color=color,lw=1.5)
            ax.plot(v,j,"o" if v>0 else "s",mfc="white" if v>0 else color,
                    mec=color,mew=1.2,ms=4.6,clip_on=False)
        ax.axvline(0,color=".25",lw=.7,zorder=0)
        ax.grid(axis="y",color=".9",lw=.5)
        ax.set_title(title,pad=7)
        ax.set_xlabel(label)
        ax.tick_params(direction="out",length=3)
    axes[0].set(ylim=(len(CHANNELS)-.55,-.45),yticks=range(len(CHANNELS)),yticklabels=list(CHANNELS.values()),xlim=(-65,22),xticks=[-60,-40,-20,0,20])
    axes[1].set(xlim=(-1.8,3.7),xticks=[-1,0,1,2,3])
    fig.savefig(output/"thermal.pdf")
    plt.close(fig)

def feedback(output):
    fields=np.load(HERE/"rkte_feedback.npz")
    metrics=json.loads((HERE/"rkte_feedback.json").read_text())["grids"]["512"]
    z=fields["512_z"]
    fig,axes=plt.subplots(1,2,figsize=(7.1,2.8),layout="constrained")
    for ax,field,factor,title,axislabel,key in zip(axes,("dT_K","dxHI"),(1.,1.e6),
            ["(a) Gas temperature","(b) Neutral hydrogen"],
            [r"$T_{\rm RKTE}-T_{\rm ref}$ (K)",r"$10^6\,(x_{\rm HI,RKTE}-x_{\rm HI,ref})$"],
            ["dT_K","dxHI"]):
        for case,fesc,c,ls,m in [("BASE","0.20",BLUE,"-","o"),("FESC_025","0.25",ORANGE,"--","s")]:
            ax.plot(z,factor*fields["512_"+case+"_"+field],ls,color=c,label=rf"$f_{{\rm esc}}={fesc}$")
            ax.plot(7.,factor*metrics[case]["z7"][key],m,mfc="white",mec=c,ms=4)
        ax.set(xlim=(20,4),xticks=[20,16,12,8,4],xlabel=r"Mean redshift $\bar z$",ylabel=axislabel)
        ax.set_title(title)
        ax.grid(axis="y",color=".87",lw=.55)
    axes[0].legend(loc="lower left")
    fig.savefig(output/"rkte_feedback.pdf")
    plt.close(fig)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE.parent/"paper"/"fig")
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    budget(args.output)
    feedback(args.output)
