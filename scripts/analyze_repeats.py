"""Per-cell mean and spread over the repeated Phase 3 runs.

Usage: .venv/bin/python scripts/analyze_repeats.py
Reads replica 0's EPISODE REPORT and ATTACK lines. Metrics (same as the paper):
  trap:          throughput after the attack (1,080 s to end), recovery time after the attack
                 (first Zyzzyva epoch; it stays there in every run), time the selector settles
                 on Prime (start of its first >= 60 s stay on Prime after the attack starts);
  onoff/noattack: average throughput from 60 s to the end (900 s);
  rebait/hold:   throughput from settling on Prime to 1,980 s, and the attacker's effective
                 attack time after settling (its cost of keeping or re-baiting the trap).
"""
import glob
import re
import statistics as st
import subprocess

EP = re.compile(r"protocol = (\w+) , throughput = ([\d.]+)req/s , episode time = ([\d.]+)s, overall time = ([\d.]+)s")
STATE = re.compile(r"\[ATTACK STATE\] time-ms=(\d+) attacking=(\w+)")
COST = re.compile(r"\[ATTACK COST\] time-ms=(\d+) effective-ms=(\d+)")
ATTACK_START, ATTACK_END = 180.0, 1080.0

CELLS = {
    "trap orig": ["phase3-trap-quadratic-long", "p3-trap-orig-r2", "p3-trap-orig-r3"],
    "trap probe": ["phase3-trap-probe", "p3-trap-probe-r2", "p3-trap-probe-r3"],
    "trap probe cap40": ["p3-trap-probe40"],
    "onoff orig": ["phase2-adaptive", "p3-onoff-orig-r2", "p3-onoff-orig-r3"],
    "onoff probe": ["p3-onoff-probe", "p3-onoff-probe-r2", "p3-onoff-probe-r3"],
    "noattack orig": ["p3-noattack-orig", "p3-noattack-orig-r2", "p3-noattack-orig-r3"],
    "noattack probe": ["p3-noattack-probe", "p3-noattack-probe-r2", "p3-noattack-probe-r3"],
    "rebait orig": ["p3-rebait-orig", "p3-rebait-orig-r2", "p3-rebait-orig-r3"],
    "rebait probe": ["p3-rebait-probe", "p3-rebait-probe-r2", "p3-rebait-probe-r3"],
    "hold orig": ["p3-hold-orig"],
    "hold probe": ["p3-hold-probe", "p3-hold-probe-r2", "p3-hold-probe-r3"],
}


def lines(run):
    for path in glob.glob(f"results/{run}/logs/*u0.log"):
        yield from open(path)


def episodes(run):
    eps = []
    for line in lines(run):
        m = EP.search(line)
        if m:
            p, t, d, total = m.groups()
            eps.append((float(total) - float(d), p, float(t), float(d)))
    return sorted(eps)


def avg(eps, a, b):
    w = [e for e in eps if a <= e[0] < b]
    return sum(e[2] * e[3] for e in w) / sum(e[3] for e in w)


def first_stay(eps, proto, after, hold=60.0):
    """Start of the first stretch (after `after`) spent only on `proto` for >= hold seconds."""
    start = None
    for t, p, _, _ in eps:
        if t < after:
            continue
        if p == proto:
            if start is None:
                start = t
            if t - start >= hold:
                return start
        else:
            start = None
    return None


def cost_after(run, t_rel):
    """Attacker's effective attack time (s) from t_rel seconds to the end of the run."""
    t0, costs = None, []
    for line in lines(run):
        m = STATE.search(line)
        if m and t0 is None and m.group(2) == "true":
            t0 = int(m.group(1)) - ATTACK_START * 1000  # schedule turns the attacker on at 180 s
        m = COST.search(line)
        if m:
            costs.append((int(m.group(1)), int(m.group(2))))
    if t0 is None or not costs:
        return None
    at = max((c for c in costs if c[0] <= t0 + t_rel * 1000), default=(0, 0))[1]
    return (costs[-1][1] - at) / 1000


def phase2_avg(runs):
    out = subprocess.run([".venv/bin/python", "scripts/analyze_phase2.py"] + [f"results/{r}" for r in runs],
                         capture_output=True, text=True).stdout
    vals = {}
    for line in out.splitlines():
        parts = line.split()
        if parts and parts[0] in runs:
            vals[parts[0]] = float(parts[1])
    return vals


def fmt(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return "-"
    if len(xs) == 1:
        return f"{xs[0]:.0f}"
    return f"{st.mean(xs):.0f} ± {st.stdev(xs):.0f}  (min {min(xs):.0f}, max {max(xs):.0f})"


for cell, runs in CELLS.items():
    print(f"== {cell}")
    kind = cell.split()[0]
    if kind == "trap":
        rows = []
        for r in runs:
            e = episodes(r)
            settle = first_stay(e, "prime", ATTACK_START)
            rec = next((t for t, pr, _, _ in e if t >= ATTACK_END and pr == "zyzzyva"), None)
            after = avg(e, ATTACK_END, 2000)
            rows.append((after, None if rec is None else rec - ATTACK_END, settle))
            print(f"   {r:<28} after={after:7.0f}  recovery={'never' if rec is None else f'{rec - ATTACK_END:.0f} s':>8}"
                  f"  settled on Prime at {settle:.0f} s")
        print(f"   after-attack tput: {fmt([x[0] for x in rows])}")
        print(f"   recovery (s):      {fmt([x[1] for x in rows])}")
        print(f"   settle (s):        {fmt([x[2] for x in rows])}")
    elif kind in ("onoff", "noattack"):
        v = phase2_avg(runs)
        for r in runs:
            print(f"   {r:<28} avg={v.get(r, float('nan')):7.0f}")
        print(f"   avg tput: {fmt(list(v.values()))}")
    else:
        rows = []
        for r in runs:
            e = episodes(r)
            settle = first_stay(e, "prime", ATTACK_START)
            t = avg(e, settle, 1980)
            c = cost_after(r, settle)
            rows.append((t, c))
            print(f"   {r:<28} tput settle-1980={t:7.0f}  attack after settling={c if c is None else f'{c:.0f} s'}"
                  f"  settled at {settle:.0f} s")
        print(f"   tput:      {fmt([x[0] for x in rows])}")
        print(f"   attack(s): {fmt([x[1] for x in rows])}")
