"""Fit a single historical sequence. Uses known outcomes, not a live forecast."""
from datetime import timedelta
from panchang_study import ROOT, DEST, ORDER, start, write, read
from review_scores import records
from streak_fit import fit


def main():
    rows = []
    excluded = 0
    for path in sorted((ROOT / 'sessions').glob('*/scores.csv')):
        for raw,r in zip(read(path),records(path),strict=True):
            assert raw['spin']==r['spin']
            if r['conflict'] != 'False' or not r['banner'].isdigit():
                excluded += 1
                continue
            t = start(path.parent) + timedelta(seconds=float(r['banner_s']))
            rows.append(dict(timeIST=t.isoformat(timespec='microseconds'),
                             session=path.parent.name, spin=int(r['spin']), raw=int(raw['banner']),
                             actual=int(r['banner']),source=r['result_source']))
    rows.sort(key=lambda r:r['timeIST'])
    assert len(set((r['session'],r['spin']) for r in rows)) == len(rows)
    for n,r in enumerate(rows,1):
        r['round'] = n
    starts = fit(rows, continuous=True, period=60, limit=3)
    schedule = []
    for phase,s in enumerate(starts):
        sector = (list(ORDER)*2)[s:s+12]
        schedule.append(dict(phase=phase, startIndex=s, sector=' '.join(map(str,sector))))
    run = 0
    for r in rows:
        selection = schedule[(r['round']-1)%len(schedule)]
        hit = int(str(r['actual']) in selection['sector'].split())
        run = 0 if hit else run+1
        r.update(selection,hit=hit,consecutiveMisses=run)
    write(DEST/'continuous-schedule.csv',schedule)
    output = DEST/'continuous-rounds.csv'
    write(output,rows)
    saved = read(output)
    assert len(saved)==len(rows)
    hits = []
    for i,r in enumerate(saved):
        assert int(r['round'])==i+1 and int(r['phase'])==i%len(starts)
        picks = [ORDER[(starts[i%len(starts)]+k)%37] for k in range(12)]
        assert picks==list(map(int,r['sector'].split()))
        hits.append(int(r['actual']) in picks)
        assert hits[-1]==int(r['hit'])
    windows=[sum(hits[j:j+4]) for j in range(len(hits)-3)]
    assert min(windows)>0
    for key in ('actual','raw'):
        flags=''.join('1' if r[key] in r['sector'].split() else '0' for r in saved)
        print(key,flags.count('1'),max(map(len,flags.split('1'))))
    print(len(rows),excluded,len(set(r['session'] for r in rows)),sum(hits),100*sum(hits)/len(rows),
          max(r['consecutiveMisses'] for r in rows),len(windows),starts)
    print([r['round'] for i,r in enumerate(rows) if i and r['session']!=rows[i-1]['session']])


if __name__ == '__main__':
    main()
