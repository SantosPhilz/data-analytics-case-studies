"""Competing-risk service-ticket analysis using synthetic data, Python 3.10+.

Run: python ticket_competing_risks.py --output-dir .
No third-party packages are needed. All data are generated from a fixed seed.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

START = date(2025, 10, 1)
CUTOFF = date(2025, 12, 31)
HORIZON = 30
GROUPS = ("Standard", "Priority")
OUTCOMES = ("resolved", "withdrawn", "censored")


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    group: str
    opened: date
    last_observed: date
    outcome: str

    @property
    def duration(self):
        return (self.last_observed - self.opened).days


def generate(seed=20261231, n_per_group=700):
    """Simulate cohorts under different cause-specific arrival rates.

    Independent exponential times are simulation assumptions, not assumptions
    required by the estimator. Events are rounded up to service-day buckets.
    """
    if n_per_group <= 0:
        raise ValueError("n_per_group must be positive")
    rng = random.Random(seed)
    rates = {"Standard": (.060, .030), "Priority": (.105, .021)}
    rows = []
    for group in GROUPS:
        for i in range(n_per_group):
            opened = START + timedelta(days=rng.randrange((CUTOFF-START).days + 1))
            resolve = rng.expovariate(rates[group][0])
            withdraw = rng.expovariate(rates[group][1])
            event_day = max(1, math.ceil(min(resolve, withdraw)))
            outcome = "resolved" if resolve < withdraw else "withdrawn"
            follow = (CUTOFF - opened).days
            if event_day > follow:
                event_day, outcome = follow, "censored"
            rows.append(Ticket(f"{group[0]}-{i+1:04d}", group, opened,
                               opened + timedelta(days=event_day), outcome))
    validate(rows)
    return rows


def validate(rows):
    if not rows:
        raise ValueError("No tickets")
    seen = set()
    for r in rows:
        if not r.ticket_id or r.ticket_id in seen:
            raise ValueError("Blank or duplicate ticket ID")
        seen.add(r.ticket_id)
        if r.group not in GROUPS or r.outcome not in OUTCOMES:
            raise ValueError("Unknown group or outcome")
        if not START <= r.opened <= r.last_observed <= CUTOFF:
            raise ValueError("Dates must be ordered within the reporting window")
        if r.outcome == "censored" and r.last_observed != CUTOFF:
            raise ValueError("Administrative censor must end at cutoff")
        if r.outcome != "censored" and r.duration < 1:
            raise ValueError("Observed terminal event must occur after opening")


def curve(rows, horizon=HORIZON):
    """Discrete-time Aalen–Johansen and cause-specific Kaplan–Meier curves.

    Ties: events precede censoring within each integer day. All outcomes at time
    t share the same just-prior risk set. Resolved and withdrawn are absorbing.
    Return one row for every integer service day, including day zero.
    """
    if not rows or horizon < 0:
        raise ValueError("Empty group or negative horizon")
    if any(r.duration < 0 or r.outcome not in OUTCOMES or
           (r.duration == 0 and r.outcome != "censored") for r in rows):
        raise ValueError("Invalid duration/outcome")
    counts = Counter((r.duration, r.outcome) for r in rows)
    at_risk = len(rows)
    surv, f_res, f_with, km_res_surv = 1., 0., 0., 1.
    output = []
    for day in range(horizon + 1):
        d_res, d_with, c = (counts[day, outcome] for outcome in OUTCOMES)
        if d_res + d_with + c > at_risk:
            raise ValueError("Invalid event risk set")
        if at_risk:
            f_res += surv * d_res / at_risk
            f_with += surv * d_with / at_risk
            surv *= 1 - (d_res + d_with) / at_risk
            km_res_surv *= 1 - d_res / at_risk
        output.append(dict(day=day, at_risk=at_risk, resolved=d_res,
                           withdrawn=d_with, censored=c,
                           cif_resolved=f_res, cif_withdrawn=f_with,
                           event_free=surv, naive_1km=1-km_res_surv))
        at_risk -= d_res + d_with + c
    return output


def percentile(values, p):
    s = sorted(values)
    x = p * (len(s)-1)
    lo, hi = math.floor(x), math.ceil(x)
    return s[lo]+(x-lo)*(s[hi]-s[lo])


def bootstrap(rows, days=(7,14,30), seed=40302, replicates=700):
    """Ticket-level nonparametric percentile intervals within each cohort.

    Replicates with zero risk at the horizon still retain the last estimated
    probability; its interpretation beyond observed support is not reliable.
    The report always supplies the actual at-risk count.
    """
    if not rows or replicates < 2:
        raise ValueError("Need rows and >=2 bootstrap replicates")
    rng = random.Random(seed)
    draws = {d: [] for d in days}
    for _ in range(replicates):
        resample = rng.choices(rows, k=len(rows))
        c = curve(resample, max(days))
        for d in days:
            draws[d].append(c[d]["cif_resolved"])
    return {d: (percentile(v,.025), percentile(v,.975)) for d,v in draws.items()}, draws


def summarize(rows, c, intervals):
    out = []
    for day in (7,14,30):
        r = c[day]
        out.append(dict(
            group=rows[0].group, horizon_days=day, tickets=len(rows),
            at_risk=r["at_risk"],
            observed_resolved=sum(t.outcome=="resolved" and t.duration<=day for t in rows),
            observed_withdrawn=sum(t.outcome=="withdrawn" and t.duration<=day for t in rows),
            censored_before_day=sum(t.outcome=="censored" and t.duration<day for t in rows),
            resolution_cif=r["cif_resolved"],
            ci_low=intervals[day][0], ci_high=intervals[day][1],
            withdrawal_cif=r["cif_withdrawn"], event_free=r["event_free"],
            naive_resolution_1km=r["naive_1km"],
            naive_raw_fraction=sum(t.outcome=="resolved" and t.duration<=day
                                   for t in rows)/len(rows)))
    return out


def chart(curves, summary):
    """SVG with two panels: event probabilities, then estimator comparison."""
    colors={"Standard":"#177E89","Priority":"#6A4C93"}
    W,H=1010,570
    x0,x1,y0,y1=80,955,130,440
    # Panels have separate x axes, same scales.
    widths = [(80,476),(552,948)]
    def X(d,b): return b[0]+(b[1]-b[0])*d/30
    def Y(p): return y1-(y1-y0)*p
    def path(c, field, bounds):
        v = f"M {X(0,bounds):.2f} {Y(0):.2f}"
        for j,r in enumerate(c):
            if j:
                v += f" H {X(r['day'],bounds):.2f}"
            v += f" V {Y(r[field]):.2f}"
        return v
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">',
           '<title id="title">Service ticket resolution and withdrawal probabilities</title>',
           '<desc id="desc">Synthetic priority and standard ticket cohorts; competing-risk outcome curves and naive Kaplan–Meier resolution estimates over thirty days.</desc>',
           '<rect width="100%" height="100%" fill="#ffffff"/>',
           '<g font-family="Arial, Helvetica, sans-serif" fill="#263544" font-size="12">',
           '<text x="60" y="37" font-size="24" font-weight="700">Resolution with competing outcomes</text>',
           '<text x="60" y="61" font-size="14">Synthetic service-desk sample | 1,400 tickets | days since opening | common cutoff 31 Dec 2025</text>',
           '<text x="80" y="103" font-size="16" font-weight="700">A. Estimated outcome probabilities (AJ)</text>',
           '<text x="552" y="103" font-size="16" font-weight="700">B. Why withdrawal is not censoring</text>']
    for b in widths:
        for pct in range(0,101,20):
            y=Y(pct/100)
            lines += [f'<line x1="{b[0]}" y1="{y:.1f}" x2="{b[1]}" y2="{y:.1f}" stroke="#DFE5EC"/>',
                      f'<text x="{b[0]-9}" y="{y+4:.1f}" text-anchor="end">{pct}%</text>']
        for d in (0,7,14,21,30):
            x=X(d,b)
            lines += [f'<text x="{x:.1f}" y="{y1+20}" text-anchor="middle">{d}</text>']
        xa=X(14,b)
        lines.append(f'<line x1="{xa:.1f}" y1="{y0}" x2="{xa:.1f}" y2="{y1}" stroke="#77848F" stroke-dasharray="3 4"/>')
        lines.append(f'<text x="{(b[0]+b[1])/2:.1f}" y="{y1+40}" text-anchor="middle">Days since opening</text>')
    for group,c in curves.items():
        color=colors[group]
        for field,b,style in [("cif_resolved",widths[0],""),
                              ("cif_withdrawn",widths[0],' stroke-dasharray="5 5"'),
                              ("cif_resolved",widths[1],""),
                              ("naive_1km",widths[1],' stroke-dasharray="5 5"')]:
            lines.append(f'<path d="{path(c,field,b)}" fill="none" stroke="{color}" stroke-width="2.8"{style}/>')
        for day in (14,):
            row=next(r for r in summary if r["group"]==group and r["horizon_days"]==day)
            for b in widths:
                lines += [f'<line x1="{X(day,b):.2f}" x2="{X(day,b):.2f}" y1="{Y(row["ci_low"]):.2f}" y2="{Y(row["ci_high"]):.2f}" stroke="{color}" stroke-width="5" opacity=".55"/>',
                          f'<circle cx="{X(day,b):.2f}" cy="{Y(row["resolution_cif"]):.2f}" r="4" fill="{color}"/>']
    lines += ['<line x1="80" y1="506" x2="109" y2="506" stroke="#177E89" stroke-width="3"/><text x="116" y="510">Standard</text>',
              '<line x1="220" y1="506" x2="249" y2="506" stroke="#6A4C93" stroke-width="3"/><text x="256" y="510">Priority</text>',
              '<line x1="359" y1="506" x2="388" y2="506" stroke="#263544" stroke-width="3"/><text x="395" y="510">AJ resolved</text>',
              '<line x1="515" y1="506" x2="544" y2="506" stroke="#263544" stroke-width="3" stroke-dasharray="5 5"/><text x="551" y="510">A: AJ withdrawn / B: naive 1−KM</text>',
              '<text x="80" y="543" font-size="12">Day 14 points: ticket-level bootstrap 95% intervals. AJ = Aalen–Johansen. Dashed vertical line = SLA horizon.</text>',
              '</g></svg>']
    return "\n".join(lines)+"\n"


def csv_text(rows):
    import io
    f=io.StringIO(newline="")
    writer=csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:f"{v:.8f}" if isinstance(v,float) else v for k,v in row.items()})
    return f.getvalue()


def analysis():
    rows=generate()
    summary=[]; curves={}; draw_map={}
    for i,group in enumerate(GROUPS):
        cohort=[t for t in rows if t.group==group]
        c=curve(cohort); curves[group]=c
        ints, draws=bootstrap(cohort, seed=40302+i)
        summary.extend(summarize(cohort,c,ints))
        draw_map[group]=draws
    # Independent within-cohort bootstrap replicates, paired by replicate index.
    gap_draws=[p-s for p,s in zip(draw_map["Priority"][14],draw_map["Standard"][14])]
    gap=curves["Priority"][14]["cif_resolved"]-curves["Standard"][14]["cif_resolved"]
    comparison={"day14_priority_minus_standard":gap,
                "interval_low":percentile(gap_draws,.025),
                "interval_high":percentile(gap_draws,.975)}
    daily=[{"group":g,**r} for g,c in curves.items() for r in c]
    return {"summary":summary,"daily":daily,"comparison":comparison,
            "chart":chart(curves,summary)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",default=".",type=Path)
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    results=analysis()
    for name,key in [("ticket-risk-summary.csv","summary"),("ticket-risk-daily.csv","daily")]:
        (args.output_dir/name).write_text(csv_text(results[key]),encoding="utf-8")
    (args.output_dir/"ticket-risk-curves.svg").write_text(results["chart"],encoding="utf-8")
    print(json.dumps(results["comparison"],indent=2))


if __name__=="__main__":
    main()
