"""Frozen 60-step historical fit. Only observed, non-conflicting results advance it."""
import sqlite3
from calibrate import ORDER

STARTS = (27,26,1,31,34,11,10,6,34,0,27,32,29,12,19,2,15,26,35,27,
          11,26,2,14,13,30,26,16,33,0,18,12,35,2,27,36,19,19,19,12,
          25,32,6,19,16,16,0,24,3,18,33,13,25,24,23,6,24,22,25,28)
BASE = 843

def sector(index):
    return [int(ORDER[(STARTS[index % 60]+i)%37]) for i in range(12)]


class Cycle:
    def __init__(self, path, session):
        self.session = session
        self.db = sqlite3.connect(path, timeout=1)
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS cycle(
                n INTEGER PRIMARY KEY, step INTEGER, picks TEXT, locked TEXT DEFAULT CURRENT_TIMESTAMP,
                session TEXT, spin INTEGER, actual INTEGER, hit INTEGER, settled TEXT,
                UNIQUE(session, spin))""")
            self._lock(0)
        self.hits = self.run = self.peak = self.count = 0
        self.last = ''
        for n,actual,hit in self.db.execute('SELECT n,actual,hit FROM cycle WHERE hit IS NOT NULL ORDER BY n'):
            self._count(n,actual,hit)

    def _lock(self,n):
        self.db.execute('INSERT OR IGNORE INTO cycle(n,step,picks) VALUES(?,?,?)',
                        (n,(BASE+n)%60+1,' '.join(map(str,sector(BASE+n)))))

    def _count(self,n,actual,hit):
        self.count=n+1
        self.hits+=hit
        self.run=0 if hit else self.run+1
        self.peak=max(self.run,self.peak)
        self.last=('Hit ' if hit else 'Miss ')+str(actual)

    def state(self):
        return dict(step=(BASE+self.count)%60+1,picks=sector(BASE+self.count),
                    hits=self.hits,total=self.count,run=self.run,peak=self.peak,last=self.last)

    def settle(self,row):
        actual=row['banner']
        if row['conflict'] or actual is None or int(actual) not in ORDER:
            return self.state()
        actual=int(actual)
        n=self.count
        hit=int(actual in sector(BASE+n))
        with self.db:
            changed=self.db.execute("""UPDATE OR IGNORE cycle SET session=?,spin=?,actual=?,hit=?,
                settled=CURRENT_TIMESTAMP WHERE n=? AND hit IS NULL""",
                (self.session,int(row['spin']),actual,hit,n))
            if not changed.rowcount:
                return self.state()
            self._lock(n+1)
        self._count(n,actual,hit)
        return self.state()
