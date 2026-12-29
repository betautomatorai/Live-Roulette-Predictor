import csv
import panchang_shadow
from result_reader import Banner
from history_strip import History

class Board:
    def __init__(self,send):
        self.send=send
        self.reader=Banner()
        self.history=History(self.reader)
        self.pending=None
        self.n=None
        self.counts=dict(exact=0,sector=0,miss=0,unverified=0,skipped=0)

    def preview(self,data):
        self.pending=data
        self.send(early=data)

    def begin(self,folder,n,t):
        if n==self.n:return
        # A dropped first fragment may never produce an end packet. Keep a recent,
        # locked call through a zoom if the result has not appeared.
        carry=(self.n is not None and self.done is None and self.forecast and
               self.forecast.get('early') and 0<t-self.forecast['at']<12)
        if self.n is not None and (0<t-self.start<7 or carry) and self.number is None and (
            not self.done or self.done.get('status')=='view lost'):
            # A fast camera zoom continues the same physical spin.
            self.n=n
            self.done=None
            self.reader.hist.clear()
            self.history.reset()
            self.start=t
            self.send(spinStart=n)
            if self.forecast:
                self.forecast=dict(self.forecast,spin=n)
                self.send(prediction=self.forecast)
            return
        self.finish()
        self.folder,self.n,self.start=folder,n,t
        self.reader.hist.clear()
        self.history.reset()
        self.origin=None
        self.done=self.forecast=self.number=self.read_at=None
        early=self.pending
        self.pending=None
        self.send(spinStart=n)
        if early and 0<=t-early['at']<=22:
            self.lock(dict(spin=n,picks=early['picks'],at=early['at'],early=True,kind=early.get('kind','rear'),countdown=early.get('countdown'),used=early['laps']))

    def lock(self,d):
        if self.n==d['spin'] and self.forecast is None and self.number is None:
            self.forecast=d
            self.send(prediction=d)
            if not d.get('early') and d.get('picks') and d.get('at') is not None:
                panchang_shadow.lock(self.folder,d['at'],d['picks'][(len(d['picks'])-1)//2],self.send)

    def end(self,d):
        if d['spin']!=self.n:return
        self.done=d
        if self.number is not None:self.finish()
        else:self.send(checking=True)

    def observe(self,img,t):
        if self.n is None:return
        history=self.history.observe(img,t,t-self.start) if self.number is None else None
        if self.done and t-self.done['end_s']>8:
            self.finish()
        elif t-self.start>=3 and self.number is None:
            # A stable result strip takes priority over moving wheel lettering.
            self.number=self.reader.observe(img,t) if self.history.previous is None else None
            if self.number is not None:self.origin='banner'
            elif history is not None:
                self.number=history
                self.origin='history'
            if self.number is not None:
                self.read_at=round(t,3)
                if self.done:self.finish()

    def finish(self):
        if self.n is None:return
        d=self.done or {}
        f=self.forecast or {}
        picks=f.get('picks') or []
        center=picks[(len(picks)-1)//2] if picks else None
        actual=self.number
        optical=d.get('optical_number')
        conflict=optical is not None and actual is not None and optical!=actual
        key=('skipped' if not picks else 'unverified' if actual is None or conflict else
             'exact' if actual==center else 'sector' if actual in picks else 'miss')
        self.counts[key]+=1
        row=dict(spin=self.n,method=f.get('kind','rear').lower().replace(' ','_') if f.get('early') else 'overhead' if picks else '',locked_s=f.get('at') if picks else None,samples=f.get('used'),
                 center=center,sector=' '.join(map(str,picks)),result_source=self.origin,banner=actual,banner_s=self.read_at,
                 optical=optical,conflict=conflict,verdict=key,status=d.get('status'),
                 coverage=d.get('ball_coverage_pct'),scale=d.get('view_scale'),aspect=d.get('aspect'))
        with (self.folder/'scores.csv').open('a',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=row)
            if not out.tell():writer.writeheader()
            writer.writerow(row)
        self.send(verdict=row,counts=self.counts.copy())
        panchang_shadow.settle(self.folder,row,self.send)
        self.n=None
