"""Verify NEXTGEN P5 BOS_UP support from pinned native trace and raw OHLC."""

import math
from statistics import mean
from scanner import comparable


def verify_p5_bos(row, plan, days, bars, known_pivots):
    support = plan['support']
    t = support['known']
    structure = row['structure']
    trace = structure['trace']
    if (plan.get('pattern') != 'P5' or type(t) is not int or not 14 <= t < len(days)
            or t != plan.get('trigger') or len(trace) != len(days)
            or support.get('source_ids') != [f'BOS_UP:{t}']
            or support.get('id') != f'P5:{t}' or support.get('role') != 'PROTECTED_HL'
            or support.get('rationale') != 'NEW_UP_BOS_PROTECTED_LOW'):
        raise ValueError('INVALID_NATIVE_P5_SUPPORT')
    before, event = trace[t-1:t+1]
    direction = before.get('direction')
    events = event.get('events')
    if (before.get('t') != t-1 or event.get('t') != t or
            direction not in ('UP_CANDIDATE','DOWN_CANDIDATE','RANGE','UNKNOWN','DOWNTREND') or
            event.get('direction') != 'UPTREND' or event.get('origin_verified') is not True or
            event.get('protected_low_active') is not True or not isinstance(events,list) or
            'BOS_UP' not in events or type(before.get('epoch')) is not int or
            type(event.get('epoch')) is not int or event['epoch'] != before['epoch']+1):
        raise ValueError('NO_MATCHING_MAJOR_UP_BREAK')

    def pivot(ref, kind):
        matches = [p for p in structure['pivots'] if p['id']==ref['id']]
        if len(matches)!=1 or ref['id'] not in known_pivots:
            raise ValueError('MISSING_BOS_LINKED_PIVOT')
        p = matches[0]
        k = p['center']
        if (k<3 or p['known'] != k+3 or p['known'] >= t or p.get('degree') != 'MAJOR'
                or p.get('kind') != kind or not p['id'].startswith(f'33:{kind}:')
                or any(ref.get(f)!=p.get(f) for f in ('center','known','kind','price'))):
            raise ValueError('INVALID_BOS_LINKED_PIVOT')
        attr = 'h' if kind=='H' else 'l'
        price = getattr(bars[days[k],row['code']],attr)
        neighbors = [getattr(bars[days[i],row['code']],attr)
                     for i in range(k-3,k+4) if i!=k]
        if price!=p['price'] or not all(
                price>x if kind=='H' else price<x for x in neighbors):
            raise ValueError('BOS_LINKED_PIVOT_RAW_MISMATCH')
        return k,price

    major = [p for p in structure['pivots'] if p.get('degree')=='MAJOR' and p['known']<t]
    highs = sorted((p for p in major if p.get('kind')=='H'),key=lambda p:p['known'])
    lows = sorted((p for p in major if p.get('kind')=='L'),key=lambda p:p['known'])
    if (not highs or len(lows)<2 or event['major_high']['id']!=highs[-1]['id'] or
            event['major_low']['id']!=lows[-1]['id']):
        raise ValueError('BOS_REQUIRES_LATEST_CONFIRMED_HI_AND_HL')
    high_i,high = pivot(event['major_high'],'H')
    low_i,low = pivot(event['major_low'],'L')
    prev_i,prior_low = pivot(lows[-2],'L')
    px = [bars[days[i],row['code']] for i in range(min(high_i-3,low_i-3,prev_i-3,t-14),t+1)]
    if (not all(comparable(a,b) for a,b in zip(px,px[1:])) or high_i>=low_i or
            not px[-2].c<=high<px[-1].c or event.get('protected_low')!=low or low<=prior_low or
            (direction=='DOWNTREND' and ('CHOCH_UP' not in events or
             before.get('protected_high_active') is not True or
             px[-1].c<=before['protected_high']))):
        raise ValueError('BOS_CLOSE_OR_PROTECTED_LOW_NOT_VERIFIED')
    tr = [max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(px[-15:],px[-14:])]
    width = .25*mean(tr)
    if not all(math.isclose(support[key],expected,rel_tol=1e-12,abs_tol=1e-8) for key,expected
               in (('low',low-width),('high',low+width))):
        raise ValueError('BOS_SUPPORT_RANGE_NOT_VERIFIED')
    return t
