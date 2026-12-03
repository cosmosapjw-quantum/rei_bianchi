"""Draw the native spectral refinement test on both original time grids."""
import json
from pathlib import Path
import matplotlib as mpl
mpl.use("pgf")
mpl.rcParams.update({"font.family":"serif","font.size":9.2,"pgf.texsystem":"pdflatex",
                     "pgf.rcfonts":False,"text.usetex":True,
                     "axes.spines.top":False,"axes.spines.right":False})
import matplotlib.pyplot as plt
import numpy as np

here = Path(__file__).resolve().parent
archive = json.loads((here/"baseline_ladder.json").read_text())["comparisons"]
threshold = json.loads((here/"threshold_ladder.json").read_text())["comparisons"]
imex = json.loads((here.parent/"vigilode"/"full.json").read_text())["comparisons"]
pairs = ["512_1024", "1024_2048", "2048_4096"]
fig, axes = plt.subplots(1,2,figsize=(7.10,2.72),sharey=True)
series = [(archive, "", "Original", "s", "#172b4d", -.13),
          (threshold, "", "Edge-resolved", "o", "#a64408", 0.),
          (imex, "spectral_", "Edge-resolved + IMEX", "^", "#15665a", .13)]
for ax,clock,title in zip(axes, ["fixed_a","fixed_t"], ["(a) Matched scale factor", "(b) Matched proper time"]):
    ax.axhline(.1, color="0.32", lw=.8, ls="--", zorder=0)
    ax.text(2.27, .125, r"$10\%$", fontsize=8, ha="right",va="bottom",color="0.25")
    for receipt, prefix, label, marker, clr, offset in series:
        x, y = [], []
        for i,pair in enumerate(pairs):
            if prefix+pair in receipt:
                x.append(i+offset)
                y.append(receipt[prefix+pair][clock]["max_relative_active"])
        ax.scatter(x,y,s=31, facecolor="white" if marker!="^" else clr,
                   marker=marker,edgecolor=clr,lw=1.15,label=label,zorder=3)
    ax.set(yscale="log",ylim=(1.5e-7,8.0),xlim=(-.35,2.35),
           xticks=[0,1,2],xticklabels=[r"$512\!\to\!1024$",r"$1024\!\to\!2048$",r"$2048\!\to\!4096$"],
           yticks=[1e-6,1e-4,1e-2,1],xlabel="Ionizing spectral cells")
    ax.set_title(title,loc="left",fontsize=10)
    ax.grid(axis="y",color=".88",lw=.5)
    ax.tick_params(length=3,pad=3)
axes[0].set_ylabel(r"Maximum $|\Delta D|/|D_{\rm fine}|$")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles,labels,loc="upper center",ncol=3,frameon=False,fontsize=9.,
           bbox_to_anchor=(.53,1.0),handletextpad=.3,columnspacing=1.45)
fig.subplots_adjust(left=.103,right=.978,bottom=.195,top=.77,wspace=.16)
out = here.parent/"paper"/"fig"/"solver.pdf"
out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out,backend="pgf")
