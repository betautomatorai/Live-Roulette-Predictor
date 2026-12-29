"""Allowlisted measurements only. No dealer names, frames, URLs, or model picks."""
import json
from statistics import mean,pstdev

def stats(rows):
    def describe(key,absolute=False):
        values=[abs(r[key]) if absolute else r[key] for r in rows if r.get(key) is not None]
        if not values:return None
        return [len(values),round(mean(values),3),round(pstdev(values),3)]
    return dict(firstBallAbsRPM=describe('first',True),ballAbsRPM=describe('ball',True),
                rotorAbsRPM=describe('wheel',True),ballRPMperSec=describe('ballSlope'),
                rotorRPMperSec=describe('wheelSlope'))

def context(s,at,live=None):
    start=getattr(s,'shift_start',0)
    rows=[r for r in getattr(s,'lab_packet',{}).get('rows',[])
          if start<=r['at']<r['resultAt']<at and r.get('ball') and r.get('wheel')]
    def history(r):
        m=r.get('launch') or {}
        return [r['view'],r.get('first'),r['ball'],r['wheel'],round(r['ball']-r['wheel'],2),
                m.get('angle'),m.get('hold'),m.get('phase'),r.get('ballSlope'),r.get('wheelSlope'),
                r.get('drop'),r.get('scatter'),r['actual']]
    out=dict(shiftStats=stats(rows),last30MinutesStats=stats([r for r in rows if r['at']>=at-1800]),
             secondsSinceShiftBoundary=round(at-start,2),statOrder=['n','mean','populationSD'],
             byBallDirection={name:stats([r for r in rows if r['ball']*sign>0]) for name,sign in [('CW',1),('CCW',-1)]},
             historyFields='view firstBallRPM ballRPM rotorRPM relativeRPM firstOrCrossingDeg possibleHoldDeg offsetFromZeroDeg ballRPMperSec rotorRPMperSec inwardPocket scatterPockets result',
             recent=[history(r) for r in rows[-24:]])
    if live:
        out['sameViewDirectionStats']=stats([r for r in rows if r['view']==live['view'] and r['ball']*live['ballRPM']>0])
    return out

def motion(data,record,drag,brake):
    m=record.get('launch') or {}
    return dict(view=record['view'],quality=record['quality'],countdown=record['countdown'],
        firstBallRPM=data.get('first_rpm'),ballRPM=data['current_rpm'],rotorRPM=data['wheel_rpm'],
        relativeRPM=record['relative'],ballAngleDeg=record['angle'],greenZeroDegAtObservation=record['zero'],
        zeroAgeSeconds=data['zero_age_s'],firstOrCrossingDeg=m.get('angle'),possibleHoldDeg=m.get('hold'),
        observedHoldSeconds=m.get('dwell'),offsetFromZeroDeg=m.get('phase'),
        firstSeenAgoSeconds=round(data['at']-m['seen'],4) if 'seen' in m else None,
        traceSeconds=data.get('span'),laps=data.get('laps'),estimatedRemainingSeconds=data.get('remaining_s'),
        observedDragPerSec=drag,observedRotorRPMperSec=brake,estimatedDragPerSec=record.get('drag'),
        estimatedRotorRPMperSec=record.get('rotorSlope'),similarLaunchMedianRPM=record.get('baseline'),
        similarSamples=record.get('samples'))

def audit(s,at,payload):
    with (s.folder/'astra-inputs.jsonl').open('a',encoding='utf8') as stream:
        stream.write(json.dumps(dict(at=at,payload=payload),separators=(',',':'),allow_nan=False)+'\n')

