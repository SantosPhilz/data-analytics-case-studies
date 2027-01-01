"""Generate the visual from CSV outputs. Requires matplotlib; analysis itself does not."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

BASE = Path(__file__).resolve().parent
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none",
    "svg.hashsalt": "mrrbridge-5107", "axes.spines.top": False, "axes.spines.right": False,
    "axes.labelcolor": "#334155", "xtick.color": "#334155", "ytick.color": "#334155",
    "text.color": "#1e293b", "figure.facecolor": "#f8fafc", "axes.facecolor": "#f8fafc",
})
with (BASE/"results/monthly_bridge.csv").open() as f:
    rows = list(csv.DictReader(f))
with (BASE/"results/restatement_audit.csv").open() as f:
    revisions = list(csv.DictReader(f))

fig, ax = plt.subplots(2, 2, figsize=(12, 8.6), gridspec_kw={"height_ratios":[1,1.05]})
fig.subplots_adjust(left=.085,right=.96,top=.86,bottom=.15,wspace=.31,hspace=.50)
fig.text(.085,.963,"Recurring revenue is growing; existing accounts are losing value",
         fontsize=19,fontweight="bold",ha="left")
fig.text(.085,.925,"Synthetic subscription ledger · Jan–Jun 2025 · USD monthly equivalent · restated 31 Jul",
         fontsize=11,color="#475569")
labels = ["Jan","Feb","Mar","Apr","May","Jun"]
money = lambda k: [int(r[k])/100 for r in rows]
a = ax[0,0]
a.set_title("A  |  Closing monthly recurring revenue",loc="left",fontweight="bold",pad=12)
a.bar(labels,money("closing_cents"),color="#0f766e",width=.60)
a.set_ylim(0,80000)
a.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x,p: f"${x/1000:.0f}k"))
for i,v in enumerate(money("closing_cents")):
    a.text(i,v+1200,f"${v/1000:.1f}k",ha="center",fontsize=9)
a.grid(axis="y",alpha=.22)
a.set_axisbelow(True)

a = ax[0,1]
a.set_title("B  |  Monthly existing-account retention",loc="left",fontweight="bold",pad=12)
a.plot(labels,[float(r["nrr_pct"]) for r in rows],marker="o",color="#0f766e",label="Net (includes expansion)")
a.plot(labels,[float(r["grr_pct"]) for r in rows],marker="s",color="#9f3451",label="Gross (excludes expansion)")
a.axhline(100,color="#64748b",ls="--",lw=1)
a.set_ylim(89,101)
a.yaxis.set_major_formatter(ticker.PercentFormatter(100,decimals=0))
a.grid(axis="y",alpha=.22)
a.legend(loc="lower left",bbox_to_anchor=(0,-.35),frameon=False,fontsize=9)
a.annotate("92.4% NRR",xy=(4,float(rows[4]["nrr_pct"])),xytext=(2.7,98),
           arrowprops={"arrowstyle":"-","color":"#475569"},fontsize=9)

a = ax[1,0]
a.set_title("C  |  June MRR movement",loc="left",fontweight="bold",pad=12)
# Float only the five signed increments; show opening and closing as full bars.
r = rows[-1]
opening = int(r["opening_cents"])/100
closing = int(r["closing_cents"])/100
names = ["Open","New","React.","Expand","Contract","Churn","Close"]
steps = [int(r[k+"_cents"])/100 for k in ("new","reactivation","expansion","contraction","churn")]
a.bar(0,opening,color="#334155",width=.65)
level = opening
for i,delta in enumerate(steps,1):
    a.plot([i-.675,i-.325],[level,level],color="#94a3b8",lw=.8)
    a.bar(i,abs(delta),bottom=min(level,level+delta),color="#0f766e" if delta>0 else "#9f3451",width=.65)
    a.text(i,max(level,level+delta)+1250,f"{delta:+,.0f}",ha="center",fontsize=8)
    level += delta
a.bar(6,closing,color="#334155",width=.65)
a.text(0,opening+1250,f"{opening/1000:.1f}k",ha="center",fontsize=8)
a.text(6,closing+1250,f"{closing/1000:.1f}k",ha="center",fontsize=8)
a.set_xticks(range(len(names)),names,rotation=22,ha="right")
a.set_ylim(0,85000)
a.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x,p: f"${x/1000:.0f}k"))
a.grid(axis="y",alpha=.22)
a.set_axisbelow(True)

a = ax[1,1]
a.set_title("D  |  Late-event revision of booked MRR",loc="left",fontweight="bold",pad=12)
delta = [int(r["delta_cents"])/100 for r in revisions]
a.bar(labels,delta,color="#9f3451",width=.60)
a.axhline(0,color="#64748b",lw=.9)
a.set_ylim(min(delta)*1.20,100)
a.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x,p:f"-${abs(x):,.0f}" if x<0 else f"${x:,.0f}"))
for i,v in enumerate(delta):
    a.text(i,v-45,f"{v:,.0f}",ha="center",va="top",fontsize=9)
a.grid(axis="y",alpha=.22)
a.set_axisbelow(True)

fig.text(.085,.055,"Definitions: MRR = normalized contracted recurring amount, not recognized or cash revenue. "
         "Each month compares positive opening accounts against closing balance.",fontsize=8.5,color="#475569")
fig.text(.085,.031,"Booked cutoff = two calendar days into the next month; subsequent revisions and late events can change the historical result.",
         fontsize=8.5,color="#475569")
fig.savefig(BASE/"subscription-bridge.svg",format="svg",metadata={"Date":None})
fig.savefig(BASE/"subscription-bridge-preview.png",dpi=130)
