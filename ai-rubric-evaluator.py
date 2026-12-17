"""CLI: python evaluate.py --input data/benchmark.jsonl --output report.md."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

DIMENSIONS = ("correctness", "reasoning", "precision")
ERRORS = {"none","incorrect_mechanism","insufficient_reasoning","missing_control","missing_unit","causal_overclaim"}

def read_rows(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return validate(rows)

def validate(rows):
    if not rows:
        raise ValueError("Empty benchmark")
    pairs, prompts = set(), {}
    for r in rows:
        fields = ("prompt_id","topic","prompt","reference","system","response")
        if any(not isinstance(r.get(k),str) or not r[k].strip() for k in fields):
            raise ValueError("Missing or invalid required text field")
        meta = r["topic"],r["prompt"],r["reference"]
        if prompts.setdefault(r["prompt_id"],meta) != meta:
            raise ValueError("Conflicting prompt metadata")
        key = r["prompt_id"],r["system"]
        if key in pairs:
            raise ValueError("Duplicate prompt/system")
        pairs.add(key)
        for k in ("rater_a","rater_b"):
            if not isinstance(r.get(k),list) or len(r[k]) != 3 or any(type(v) is not int or v not in (0,1,2) for v in r[k]):
                raise ValueError("Invalid rubric rating")
        if r.get("adjudicated_error") not in ERRORS:
            raise ValueError("Unknown error label")
    if len(pairs) != len(prompts)*len({r["system"] for r in rows}):
        raise ValueError("Unbalanced prompt/system coverage")
    return rows

def release(scores):
    """Gate: correctness fully met and total >= 5/6."""
    return scores[0]==2 and sum(scores)>=5

def agreement(a,b,weighted=False):
    """Cohen kappa with linear ordinal disagreement weights, or binary kappa."""
    if len(a)!=len(b) or not a:
        raise ValueError("Unpaired or empty scores")
    fa,fb=Counter(a),Counter(b)
    n=len(a)
    loss = (lambda x,y: abs(x-y)/2) if weighted else (lambda x,y: int(x!=y))
    observed=mean(loss(x,y) for x,y in zip(a,b))
    expected=sum(fa[x]*fb[y]*loss(x,y) for x in fa for y in fb)/(n*n)
    return sum(x==y for x,y in zip(a,b))/n, None if expected==0 else 1-observed/expected

def render(rows):
    out=["# Synthetic science-response evaluation","","Fictional portfolio demonstration. Responses and both rating streams are scripted. No model was queried and no human measurement is claimed.","",
         "## System summary","","| System | Responses | Mean total /6 | Both raters pass | Both fail | Split |",
         "|---|---:|---:|---:|---:|---:|"]
    for s in sorted({r["system"] for r in rows}):
        active=[r for r in rows if r["system"]==s]
        pass_count=Counter(sum(release(r[k]) for k in ("rater_a","rater_b")) for r in active)
        total=mean(sum(r[k]) for r in active for k in ("rater_a","rater_b"))
        out.append(f"| {s} | {len(active)} | {total:.2f} | {pass_count[2]} | {pass_count[0]} | {pass_count[1]} |")
    out+=["","## Agreement","","| Criterion | Exact agreement | Cohen’s κ |","|---|---:|---:|"]
    fmt=lambda x: "Undefined" if x is None else f"{x:.3f}"
    for i,d in enumerate(DIMENSIONS):
        raw,val=agreement([r["rater_a"][i] for r in rows],[r["rater_b"][i] for r in rows],True)
        out.append(f"| {d} (linear weights) | {raw:.1%} | {fmt(val)} |")
    a,b=([release(r[k]) for r in rows] for k in ("rater_a","rater_b"))
    raw,val=agreement(a,b)
    out.append(f"| Pass gate (binary) | {raw:.1%} | {fmt(val)} |")
    out+=["","## Error counts","","One preassigned primary error label per response. These labels are separate from gate decisions.","",
          "| System | Error | Count |","|---|---|---:|"]
    for (s,label),n in sorted(Counter((r["system"],r["adjudicated_error"]) for r in rows if r["adjudicated_error"]!="none").items()):
        out.append(f"| {s} | {label.replace('_',' ')} | {n} |")
    out+=["","## Cases with split gate decisions","","| Prompt | System | Rater A | Rater B |","|---|---|---|---|"]
    for r in rows:
        if release(r["rater_a"])!=release(r["rater_b"]):
            a,b=(("Pass" if release(r[k]) else "Fail") for k in ("rater_a","rater_b"))
            out.append(f"| {r['prompt_id']} | {r['system']} | {a} | {b} |")
    out+=["","## What to do next","","Use examples with missing units, weak explanations, and unsupported causal conclusions to calibrate the rubric. Then collect independently rated responses on a larger, preregistered benchmark before comparing real systems. This small, paired demo supports no general performance claim.",""]
    return "\n".join(out)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=Path("data/benchmark.jsonl"))
    parser.add_argument("--output",type=Path,default=Path("report.md"))
    args=parser.parse_args()
    args.output.write_text(render(read_rows(args.input)),encoding="utf-8")

if __name__=="__main__":
    main()
