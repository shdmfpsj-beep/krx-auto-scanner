"""Causal structure, support and first-pullback events for NG SHADOW 1.0."""
from copy import deepcopy
from datetime import datetime
from statistics import mean
import hashlib
import json

from c3_nextgen_logic import (Bar, PullbackModel, atr14, confirmed_pivots,
    structure_trace, cluster_pivots, choose_support, compression_box,
    compression_direction, volume_phase, anchored_average, validate_bars)


def identifier(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()[:24]


def normalize(rows):
    """The real adapter requires turnover; Bar's example defaults are never used."""
    dates = [r['date'] for r in rows]
    for value in dates:
        if not isinstance(value, str) or datetime.strptime(value, '%Y%m%d').strftime('%Y%m%d') != value:
            raise ValueError('NG_INVALID_SESSION_DATE')
    if len(dates) != 60 or dates != sorted(set(dates)):
        raise ValueError('NG_EXACT_60_UNIQUE_ORDERED_SESSIONS_REQUIRED')
    bars = [Bar(*(float(r[k]) for k in ('open', 'high', 'low', 'close', 'volume', 'value')))
            for r in rows]
    validate_bars(bars, require_60=True)
    return bars, dates


def market_structure(bars, dates=None):
    trace = structure_trace(bars)
    pivots = []
    for degree, width in [('MAJOR', 3), ('INTERNAL', 2)]:
        previous = {}
        for p in confirmed_pivots(bars, width, width):
            old = previous.get(p['kind'])
            relationship = None if old is None else (
                ('HH' if p['price'] > old else 'LH' if p['price'] < old else 'EH')
                if p['kind'] == 'H' else
                ('HL' if p['price'] > old else 'LL' if p['price'] < old else 'EL'))
            previous[p['kind']] = p['price']
            row = dict(p, degree=degree, relationship=relationship,
                       occurred=p['center'], confirmed=p['known'],
                       recognized=p['known'], available_from=p['known']+1)
            if dates:
                row.update(occurred_date=dates[p['center']], confirmed_date=dates[p['known']],
                           recognized_date=dates[p['known']],
                           usable_date=dates[p['known']+1] if p['known']+1 < len(dates) else None,
                           usable_on_next_observed_session=p['known']+1 >= len(dates))
            pivots.append(row)
    internal = [p for p in pivots if p['degree'] == 'INTERNAL' and p['known'] < len(bars)-1]
    highs = [p for p in internal if p['kind'] == 'H']
    lows = [p for p in internal if p['kind'] == 'L']
    hrel = highs[-1]['relationship'] if highs else None
    lrel = lows[-1]['relationship'] if lows else None
    internal_direction = ('UP' if (hrel, lrel) == ('HH', 'HL') else
                          'DOWN' if (hrel, lrel) == ('LH', 'LL') else 'MIXED_OR_UNKNOWN')
    last = deepcopy(trace[-1])
    last.update(internal_direction=internal_direction,
                degree_conflict=(last['direction'] == 'UPTREND' and internal_direction == 'DOWN'
                                 or last['direction'] == 'DOWNTREND' and internal_direction == 'UP'),
                total_pullback_count=None, future_pivots_used=False)
    events = [dict(t=s['t'], date=dates[s['t']] if dates else None,
                   usable_from=s['t']+1, name=e, direction=s['direction'],
                   protected_low=s['protected_low'], protected_high=s['protected_high'],
                   epoch=s['epoch']) for s in trace for e in s['events']]
    return dict(latest=last, trace=trace, pivots=pivots, events=events)


def _reaction(zone, bars, asof, atr):
    """Three elapsed closes only; no future response is backdated to a touch."""
    episodes = []; inside = False; separated = True
    for t in range(zone['known']+1, asof+1):
        b = bars[t]
        if b.c > zone['high']+.5*atr:
            separated = True; inside = False
        touches = b.l <= zone['high'] and b.h >= zone['low'] and b.c >= zone['low']
        if touches and separated and not inside:
            response = ((max(x.c for x in bars[t+1:t+4])-zone['high'])/atr
                        if t+3 <= asof else None)
            episodes.append(dict(t=t, response_3_closes_at=t+3,
                                 response_atr=response, response_status='KNOWN' if response is not None else 'PENDING'))
            separated = False; inside = True
    return episodes


def support_zones(bars, pivots, trace, asof):
    if asof < 14:
        return []
    current_atr = atr14(bars[:asof+1])
    atoms = []
    for p in pivots:
        if p['kind'] != 'L' or p['degree'] != 'INTERNAL' or not 14 <= p['known'] < asof:
            continue
        a = atr14(bars[:p['known']+1])
        if a:
            atoms.append(dict(id=p['id'], price=p['price'], atr=a, known=p['known']))
    zones = []
    for group in cluster_pivots(atoms, asof):
        role = 'PIVOT_CLUSTER' if group['members'] > 1 else 'RECENT_PIVOT'
        zones.append(dict(group, id=identifier(group), role=role,
                          rationale='CONFIRMED_REAL_LOW_PIVOT_COMPLETE_LINK', source_ids=group['ids']))
    state = trace[asof]
    if state['direction'] == 'UPTREND' and state['protected_low'] is not None:
        lows = [p for p in pivots if p['kind'] == 'L' and p['degree'] == 'MAJOR'
                and 14 <= p['known'] < asof and p['price'] == state['protected_low']]
        if lows:
            p = lows[-1]; a = atr14(bars[:p['known']+1])
            zones.append(dict(id='PROTECTED:'+p['id'], role='PROTECTED_HL', known=p['known'],
                              low=p['price']-.25*a, high=p['price']+.25*a,
                              source_ids=[p['id']], rationale='LOW_CAUSALLY_LINKED_TO_MAJOR_BOS'))
    for s in trace[:asof]:
        p = s['major_high']
        if not p or not any(e in s['events'] for e in ('BOS_UP', 'PRICE_EXTENSION')) or s['t'] < 14:
            continue
        a = atr14(bars[:s['t']+1])
        zones.append(dict(id='RETEST:'+str(s['t'])+':'+p['id'], role='BOS_RETEST', known=s['t'],
                          low=p['price']-.25*a, high=p['price']+.25*a,
                          source_ids=[p['id'], 'CLOSE_BREAK:'+str(s['t'])],
                          rationale='PREKNOWN_HIGH_CLOSED_ABOVE_THEN_TESTED'))
    for z in zones:
        z['active'] = (asof-z['known'] <= 25 and z['high']-z['low'] <= current_atr
                       and not any(b.c < z['low'] for b in bars[z['known']+1:asof+1]))
        z['zone_version'] = identifier([z['id'], z['low'], z['high'], z['known']])
    return zones


def resistance_zones(bars, pivots, asof):
    atoms = {}
    for p in pivots:
        if p['kind'] != 'H' or not 14 <= p['known'] < asof:
            continue
        # Same actual high in both degrees is one fact, not two votes.
        key = (p['center'], p['price'])
        if key in atoms:
            continue
        a = atr14(bars[:p['known']+1])
        # A confirmed high ceases being overhead resistance on a later CLOSE
        # above its actual price. A newly clustered neighbour must not revive it.
        if not any(b.c > p['price'] for b in bars[p['known']+1:asof+1]):
            atoms[key] = dict(id=p['id'], price=p['price'], atr=a, known=p['known'])
    groups = []
    for p in sorted(atoms.values(), key=lambda x: (x['price'], x['id'])):
        if groups and p['price']-groups[-1][0]['price'] <= .5*min(x['atr'] for x in groups[-1]+[p]):
            groups[-1].append(p)
        else:
            groups.append([p])
    result = []
    for g in groups:
        lo = min(x['price']-.25*x['atr'] for x in g)
        hi = max(x['price']+.25*x['atr'] for x in g)
        known = max(x['known'] for x in g)
        result.append(dict(id='RES:'+identifier(g), low=lo, high=hi, known=known,
                           active=not any(b.c > hi for b in bars[known+1:asof+1]),
                           source_ids=[x['id'] for x in g], role='CONFIRMED_HIGH_ZONE'))
    return result


def pattern_events(bars, structure):
    """Independent OR paths; supports and hypotheses are frozen before risk math."""
    trace, pivots = structure['trace'], structure['pivots']
    events = []; pb_trace = []; model = None; selected = None; epoch = None
    impulse_start = None; last_state = None
    for t, b in enumerate(bars):
        s = trace[t]
        if s['direction'] != 'UPTREND':
            if model and s['direction'] in ('DOWN_CANDIDATE', 'DOWNTREND'):
                model.state = 'INVALIDATED'
            pb_trace.append(dict(t=t, state='INVALIDATED' if model else 'BASE',
                                 observed_count=model.count if model else 0,
                                 first_verified=False, origin='LEFT_CENSORED'))
            last_state = s['direction']; continue
        if t < 14:
            pb_trace.append(dict(t=t, state='BASE', observed_count=0,
                                 first_verified=False, origin='ATR_ANCHOR_UNAVAILABLE'))
            last_state = s['direction']; continue
        if model is None or epoch != s['epoch'] or last_state != 'UPTREND':
            a = atr14(bars[:t+1]); epoch = s['epoch']; impulse_start = t
            model = PullbackModel(s['protected_low'], s['protected_low'], a,
                                  (float('inf'), float('inf')), s['origin_verified'], max_age=None)
            selected = None
            # P5 is a new major BOS after an observed reversal, not CHoCH alone.
            if s['origin_verified'] and 'BOS_UP' in s['events']:
                z = dict(id='P5:'+str(t), role='PROTECTED_HL', low=s['protected_low']-.25*a,
                         high=s['protected_low']+.25*a, known=t,
                         source_ids=['BOS_UP:'+str(t)], rationale='NEW_UP_BOS_PROTECTED_LOW')
                events.append(dict(pattern='P5', trigger=t, support=z,
                                   invalidation=s['protected_low'], hypothesis='NEW_UP_STRUCTURE_DEFENCE'))
        model.protected_low = max(model.protected_low, s['protected_low'])
        new_episode = (model.state in ('IMPULSE', 'CONTINUATION') and model.history
                       and model.peak-b.c >= model.atr and b.c < model.history[-1].c)
        if new_episode:
            selected = None; model.zone = (float('inf'), float('inf'))
        lows = [x.l for x in model.pb_bars]+[b.l]
        highs = [x.h for x in model.pb_bars]+[b.h]
        if selected is None:
            selected = choose_support(support_zones(bars, pivots, trace, t), t, min(lows), max(highs))
            if selected:
                model.zone = (selected['low'], selected['high'])
        old_state = model.state
        episode_start = model.pb_start
        recovered_now = bool(selected and episode_start is not None and len(model.pb_bars) >= 2
                             and (model.support_seen or b.l <= selected['high'] and b.h >= selected['low']
                                  and b.c >= selected['low'])
                             and b.c > max(x.h for x in model.pb_bars[-2:]) and b.c > b.o)
        episode_low = min([x.l for x in model.pb_bars]+[b.l])
        row = dict(model.step(b), t=t, episode_id=f'{epoch}:{model.count}',
                   support_id=selected['id'] if selected else None,
                   total_episode_number=model.count if model.origin_verified else None)
        pb_trace.append(row)
        if recovered_now and old_state != 'RECOVERY':
            inv = min(selected['low'], episode_low)
            patterns = ['P1', 'P3'] if row['first_verified'] else ['P3']
            for pattern in patterns:
                events.append(dict(pattern=pattern, trigger=t, support=deepcopy(selected),
                                   invalidation=inv, hypothesis='FIRST_PULLBACK_LOCAL_DEFENCE'
                                   if pattern == 'P1' else 'VALID_SUPPORT_LOCAL_DEFENCE',
                                   first_verified=row['first_verified'], episode=row['observed_count'],
                                   pullback_start=impulse_start+episode_start,
                                   impulse_start=impulse_start))
        last_state = s['direction']
    # P3 also has a local, independently identified support-test hypothesis.
    # Its invalidation uses ONLY the reaction following that confirmed zone;
    # an earlier, unrelated whole-cycle low is not mixed into this hypothesis.
    # Selection is role/confirmation ordered BEFORE any risk calculation.
    for t in range(20, len(bars)):
        if trace[t]['direction'] != 'UPTREND' or bars[t].c <= bars[t].o:
            continue
        if bars[t].c <= max(x.h for x in bars[t-2:t]):
            continue
        zones = support_zones(bars, pivots, trace, t)
        tests = []
        for z in zones:
            if not z['active']:
                continue
            touches = [i for i in range(max(z['known']+1, t-2), t+1)
                       if bars[i].l <= z['high'] and bars[i].h >= z['low'] and bars[i].c >= z['low']]
            if touches:
                tests.append((z, touches[0]))
        chosen = choose_support([z for z, _ in tests], t,
                                min(x.l for x in bars[t-2:t+1]), max(x.h for x in bars[t-2:t+1]))
        if chosen:
            start = next(i for z, i in tests if z['id'] == chosen['id'])
            events.append(dict(pattern='P3', trigger=t, support=deepcopy(chosen),
                invalidation=min(chosen['low'], min(b.l for b in bars[start:t+1])),
                hypothesis='CONFIRMED_LOCAL_SUPPORT_TEST_RECOVERY',
                pullback_start=start, impulse_start=max(chosen['known'], start-3)))
    # P2: preknown broken resistance, subsequent tests, then a two-bar recovery.
    for s in trace:
        t0 = s['t']; high = s['major_high']
        if t0 < 14 or not high or not any(x in s['events'] for x in ('BOS_UP', 'PRICE_EXTENSION')):
            continue
        a = atr14(bars[:t0+1]); lo, hi = high['price']-.25*a, high['price']+.25*a
        tested = False
        for t in range(t0+1, min(len(bars), t0+26)):
            b = bars[t]
            if b.c < lo or trace[t]['direction'] != 'UPTREND':
                break
            tested = tested or b.l <= hi and b.h >= lo and b.c >= lo
            if tested and t >= t0+3 and b.c > max(x.h for x in bars[t-2:t]) and b.c > b.o:
                z = dict(id='P2:'+str(t0)+':'+high['id'], role='BOS_RETEST', low=lo, high=hi,
                         known=t0, source_ids=[high['id'], 'CLOSE_BREAK:'+str(t0)],
                         rationale='FIXED_RESISTANCE_BREAK_TEST_RECOVERY')
                events.append(dict(pattern='P2', trigger=t, support=z,
                                   invalidation=min(lo, min(x.l for x in bars[t0+1:t+1])),
                                   hypothesis='BREAKOUT_RETEST_LOCAL_DEFENCE', pullback_start=t0+1,
                                   impulse_start=t0))
                break
    # P4: a frozen box remains fixed for its five-session life.
    box = None
    for t, b in enumerate(bars):
        if box:
            direction = compression_direction(box, b, t)
            if direction == 'UP' and trace[t]['direction'] == 'UPTREND' and t >= 19:
                z = dict(id='P4:'+str(box['known']), role='COMPRESSION_BOX', low=box['low'],
                         high=box['high'], known=box['known'], source_ids=['TR_BOX:'+str(box['known'])],
                         rationale='FROZEN_TR_CONTRACTION_THEN_UP_CLOSE')
                events.append(dict(pattern='P4', trigger=t, support=z, invalidation=box['low'],
                                   hypothesis='COMPRESSION_BOX_DEFENCE', compression=deepcopy(box)))
            if direction in ('UP', 'DOWN', 'EXPIRED'):
                box = None
        if box is None and t >= 10:
            proposal = compression_box(bars[:t+1], t)
            if proposal['status'] == 'ARMED':
                box = proposal
    return dict(events=events, pullback_trace=pb_trace,
                latest=pb_trace[-1], compression=box or compression_box(bars, len(bars)-1))


def support_reactions(zone, bars, asof):
    a = atr14(bars[:zone['known']+1])
    return _reaction(zone, bars, asof, a) if a else []
