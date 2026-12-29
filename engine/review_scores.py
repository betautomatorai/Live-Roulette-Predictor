"""Apply session-local, opt-in result corrections without rewriting captured logs."""
import csv

def raw(path):
    if not path.exists():return []
    with path.open(newline='') as stream:return list(csv.DictReader(stream))

def records(path):
    rows=raw(path)
    if path.name not in ('scores.csv','prior-results.csv'):return rows
    folder=path.parent
    review={r['spin']:r['actual'] for r in raw(folder/'score-review.csv')}
    if not review:return rows
    prior=path.name=='prior-results.csv'
    if prior:
        locks={r['at']:r for r in raw(folder/'prior.csv')}
        results={r['spin']:r for r in records(folder/'scores.csv')}
    for r in rows:
        if r['spin'] not in review:continue
        actual=review[r['spin']]
        if prior:
            motion=results[r['spin']]
            r['motion_verdict']=motion['verdict']
            if motion['conflict']!='False' or not motion['banner_s'] or not 0<float(motion['banner_s'])-float(r['at'])<42:
                actual=''
            r['actual']=actual
            picks=locks.get(r['at'],{}).get('picks','').split()
            centre=r['centre']
        else:
            conflict=bool(r['optical'] and r['optical']!=actual)
            r.update(banner=actual,conflict=str(conflict),result_source='history')
            if conflict:actual=''
            picks=r['sector'].split()
            centre=r['center']
        r['verdict']=('skipped' if not picks and not prior else 'unverified' if not actual or not picks else
                      'exact' if actual==centre else 'sector' if actual in picks else 'miss')
    return rows
