"""Read-only process analysis. Raw v1 has no arc ID: association is provisional.

The numeric engine is independent of Django, equipment brands and transport.
TIG DC interpretation is opt-in; other processes must not inherit its rules.
"""
from dataclasses import dataclass
from statistics import median, pstdev
from math import sqrt

VERSION = 'arc-analysis-v2'
MAX_ROWS = 120_000
GAP = 0.05
MATCH_TOLERANCE = 3.0


@dataclass(frozen=True)
class Sample:
    boot: str
    seq: int
    t: float  # monotonic seconds
    received: float  # UTC reception, not acquisition
    utc: float | None
    i: float | None
    u: float | None
    fi: float | None
    fu: float | None
    source: int | None
    arc: int


def associate(rows, start, end):
    """Return a unique, bracketed run near BOTH recorded HTTP boundaries.

    Never silently join boots or choose the nearest of ambiguous candidates.
    Raw v1 reception can be delayed; this is not a permanent association.
    """
    candidates = []
    by_boot = {}
    for p in rows:
        by_boot.setdefault(p.boot, []).append(p)
    for group in by_boot.values():
        group.sort(key=lambda p: p.seq)
        n = len(group)
        k = 0
        while k < n:
            if not group[k].arc:
                k += 1
                continue
            a = k
            while k < n and group[k].arc:
                k += 1
            b = k
            run = group[a:b]
            # Require visible non-arc boundaries and continuous sequence there.
            if a == 0 or b == n or group[a-1].seq + 1 != run[0].seq or run[-1].seq + 1 != group[b].seq:
                continue
            if group[a-1].arc or group[b].arc or any(p.source != 1 for p in run):
                continue
            utc = all(p.utc is not None for p in run)
            clock = lambda p: p.utc if utc else p.received
            if abs(clock(run[0])-start) > MATCH_TOLERANCE or abs(clock(run[-1])-end) > MATCH_TOLERANCE:
                continue
            if abs((run[-1].t-run[0].t)-(end-start)) > MATCH_TOLERANCE:
                continue
            # Reception-only associations with a substantial delay/jump are not reliable.
            offsets = [clock(p)-p.t for p in run]
            if max(offsets)-min(offsets) > MATCH_TOLERANCE:
                continue
            candidates.append((group, a, b, 'utc_estimate' if utc else 'reception_estimate'))
    return candidates[0] if len(candidates) == 1 else None


def contiguous(a, b):
    return b.seq == a.seq + 1 and 0 < b.t-a.t <= GAP


def stats(values):
    if not values:
        return {'mean': None, 'min': None, 'max': None, 'std': None, 'rms': None}
    return {'mean': sum(values)/len(values), 'min': min(values), 'max': max(values),
            'std': pstdev(values), 'rms': sqrt(sum(v*v for v in values)/len(values))}


def linear_fit(points):
    if len(points) < 4:
        return None
    x = sum(t for t, _ in points)/len(points)
    y = sum(v for _, v in points)/len(points)
    denom = sum((t-x)**2 for t, _ in points)
    if not denom:
        return None
    slope = sum((t-x)*(v-y) for t,v in points)/denom
    intercept = y-slope*x
    error = sqrt(sum((v-slope*t-intercept)**2 for t,v in points)/len(points))
    return slope, intercept, error


def tig_dc(run):
    """Estimate a single trapezoidal DC envelope; reject unrecognised shapes.

    Edge currents are observed estimates, not actual machine settings.
    No pulse/AC classifier, gas sensing or defect verdict is implied.
    """
    if len(run) < 30 or any(p.fi is None for p in run):
        return None, []
    t0 = run[0].t
    duration = run[-1].t-t0
    if duration < 1:
        return None, []
    bins = {}
    for p in run:
        bins.setdefault(int((p.t-t0)*10), []).append(p.fi)
    curve = [(k/10+0.05, median(v)) for k,v in sorted(bins.items()) if len(v)>=3]
    middle = [v for t,v in curve if duration*.25 <= t <= duration*.75]
    if not middle:
        return None, []
    main = median(middle)
    tol = max(1.5, main*.04)
    if main < 5 or min(p.fi for p in run) < -tol or sum(abs(v-main)<=tol for v in middle)/len(middle)<.95:
        return None, []
    # Dominant plateau; avoid interpreting oscillatory/multiple plateaux as one ramp.
    plateau = [(t,v) for t,v in curve if abs(v-main)<=tol]
    if len(plateau)<5:
        return None, []
    left, right = plateau[0][0], plateau[-1][0]
    if right-left < .4 or any(abs(v-main)>tol for t,v in curve if left+.1<t<right-.1):
        return None, []
    initial = median([p.fi for p in run if .035 <= p.t-t0 <= .11] or [run[0].fi])
    final = median([p.fi for p in run if duration-.035 <= p.t-t0 <= duration] or [run[-1].fi])
    def ramp(edge, ascending):
        delta = main-edge
        if delta < max(3, main*.12):
            return None
        low, high = edge+delta*.15, edge+delta*.85
        points = [(t,v) for t,v in curve if low<=v<=high and (t<left if ascending else t>right)]
        fit = linear_fit(points)
        if fit is None:
            return None
        slope, intercept, error = fit
        if (slope<=0 if ascending else slope>=0) or error>tol:
            return None
        a,b = sorted(((edge-intercept)/slope,(main-intercept)/slope))
        if a < -.25 or b > duration+.25 or b-a < .2:
            return None
        return max(0,a), min(duration,b), b-a
    up, down = ramp(initial, True), ramp(final, False)
    if up is None or down is None or up[1]>=down[0]:
        return None, []
    phases = [
        {'kind':'rise','start':up[0],'end':up[1]},
        {'kind':'main','start':up[1],'end':down[0]},
        {'kind':'fall','start':down[0],'end':down[1]},
    ]
    if up[0]>=.2:
        initial_hold=[p.fi for p in run if .035<=p.t-t0<up[0]]
        if initial_hold and all(abs(v-initial)<=tol for v in initial_hold):
            phases.insert(0,{'kind':'initial_hold','start':0.,'end':up[0]})
    if duration-down[1]>=.2:
        final_hold=[p.fi for p in run if p.t-t0>down[1]]
        if final_hold and all(abs(v-final)<=tol for v in final_hold):
            phases.append({'kind':'final_hold','start':down[1],'end':duration})
    for phase in phases:
        points=[p for p in run if phase['start']<=p.t-t0<=phase['end']]
        phase['current']=stats([p.i for p in points if p.i is not None])
        phase['voltage']=stats([p.u for p in points if p.u is not None])
    # Distinguish an observed electrical condition from its physical cause.
    anomalies = []
    low = []
    def finish():
        if len(low)>1 and low[-1].t-low[0].t>=.1:
            anomalies.append({'kind':'low_voltage','start':low[0].t-t0,'end':low[-1].t-t0,
                              'min_voltage':min(p.fu for p in low),
                              'mean_current':sum(p.fi for p in low)/len(low)})
    for p in run:
        if p.fi is not None and p.fu is not None and p.fi>=main*.5 and p.fu<3:
            if low and not contiguous(low[-1],p):
                finish(); low=[]
            low.append(p)
        else:
            finish(); low=[]
    finish()
    return {'initial_current':initial,'initial_percent':100*initial/main,
            'main_current':main,'rise_seconds':up[2], 'main_seconds':down[0]-up[1],
            'fall_seconds':down[2],'final_current':final,'final_percent':100*final/main,
            'phases':phases}, anomalies


def ignition_voltage(group, a):
    """Describe the analogue voltage around the recorded signal edge, not HF ignition.

    Compare medians in fixed windows; preserve both signs and the observed extrema.
    A complete, valid, source-on window is required. No threshold or arc verdict.
    """
    t0 = group[a].t
    window = [p for p in group if -.5 <= p.t-t0 <= .15]
    if (not window or window[0].t-t0 > -.45 or window[-1].t-t0 < .1 or
            any(p.source != 1 or p.u is None for p in window) or
            any(not contiguous(p,q) for p,q in zip(window,window[1:]))):
        return None
    before = [p.u for p in window if -.5 <= p.t-t0 <= -.05 and not p.arc]
    after = [p.u for p in window if 0 <= p.t-t0 <= .1 and p.arc]
    near = [p.u for p in window if -.15 <= p.t-t0 <= .15]
    if len(before)<5 or len(after)<3 or not near:
        return None
    baseline, onset = median(before), median(after)
    return {'before_voltage':baseline, 'after_voltage':onset,
            'delta_voltage':onset-baseline, 'min_voltage':min(near), 'max_voltage':max(near)}


def analyze_match(match, profile):
    group,a,b,association = match
    run = group[a:b]
    t0 = run[0].t
    duration = run[-1].t-t0
    gaps = sum(not contiguous(p,q) for p,q in zip(run,run[1:]))
    missing = sum(max(0,q.seq-p.seq-1) for p,q in zip(run,run[1:]))
    valid = [p for p in run if p.i is not None and p.u is not None]
    energy = covered = 0.0
    for p,q in zip(run,run[1:]):
        if contiguous(p,q) and all(v is not None for v in (p.i,p.u,q.i,q.u)):
            dt=q.t-p.t
            energy+=(p.i*p.u+q.i*q.u)*dt/2
            covered+=dt
    cycle, anomalies = tig_dc(run) if profile=='tig_dc' and gaps==0 and len(valid)==len(run) else (None,[])
    # Diagnostic surroundings do not contribute to arc metrics.
    points=[]
    for p in group:
        t=p.t-t0
        if -2<=t<=duration+2:
            points.append({'t':t,'i':p.i,'u':p.u,'fi':p.fi,'fu':p.fu,
                           'power':p.i*p.u if p.i is not None and p.u is not None else None,
                           'sequence':p.seq,'arc':bool(p.arc),'source_on':p.source})
    return {'association':association,'boot_id':run[0].boot,'first_sequence':run[0].seq,
            'last_sequence':run[-1].seq,'duration':duration,'count':len(run),'valid_count':len(valid),
            'frequency':(len(run)-1)/duration if duration else None,
            'max_gap_ms':max((q.t-p.t)*1000 for p,q in zip(run,run[1:])) if len(run)>1 else None,
            'gaps':gaps,'missing_sequence':missing,'current':stats([p.i for p in run if p.i is not None]),
            'voltage':stats([p.u for p in run if p.u is not None]),
            'power':stats([p.i*p.u for p in valid]), 'energy_j':energy if profile=='tig_dc' and covered else None,
            'covered_seconds':covered,'cycle':cycle,'anomalies':anomalies,'ignition':ignition_voltage(group,a),'points':points}
