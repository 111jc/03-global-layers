"""Render the registered A-sample ranks. Optional dependency: matplotlib==3.10.7."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

ROOT=Path(__file__).resolve().parents[1]
rows=json.loads((ROOT/"evidence/pilot/selection.json").read_text(encoding="utf-8"))["scores"]
plt.rcParams.update({"font.family":"DejaVu Sans","svg.fonttype":"none","svg.hashsalt":"global-layers-pilot"})
fig,ax=plt.subplots(figsize=(7.25,1.67))
settings=[(b,s) for b in ("lower","upper") for s in ("early-cal_a","mid-cal_a")]
grid=[[r["rank"] for r in sorted(rows,key=lambda x:x["layer"]) if (r["band"],r["sweep"])==(b,s)]
      for b,s in settings]
cmap=LinearSegmentedColormap.from_list("layer_rank",["#155852","#8ac4ae","#f6f4e9"])
ax.imshow(grid,cmap=cmap,vmin=1,vmax=12,aspect="auto",interpolation="nearest")
for i,rankrow in enumerate(grid):
    for j,v in enumerate(rankrow):
        ax.text(j,i,f"{v:g}",ha="center",va="center",fontsize=8,color="white" if v<=3 else "#142b29")
ax.set_yticks(range(4),["128-159 / 16k","128-159 / 72k","384-415 / 16k","384-415 / 72k"],fontsize=8)
ax.set_xticks(range(12),[str(i) for i in range(12)],fontsize=8)
ax.xaxis.tick_top()
ax.set_xlabel("Layer (zero-based)",fontsize=8,labelpad=4)
ax.xaxis.set_label_position("top")
ax.set_xticks([i-.5 for i in range(13)],minor=True)
ax.set_yticks([i-.5 for i in range(5)],minor=True)
ax.grid(which="minor",color="white",linewidth=1.2)
ax.axhline(1.5,color="white",linewidth=3)
ax.tick_params(which="both",length=0)
for spine in ax.spines.values():
    spine.set_visible(False)
fig.subplots_adjust(left=.16,right=.995,top=.73,bottom=.04)
target=ROOT/"paper/layer-ranks.svg"
fig.savefig(target,metadata={"Date":None,"Title":"Layer rank across checkpoints and retrieval distances"})
plt.close(fig)
svg=target.read_text(encoding="utf-8")
target.write_text("\n".join(line.rstrip() for line in svg.splitlines())+"\n",encoding="utf-8",newline="\n")
