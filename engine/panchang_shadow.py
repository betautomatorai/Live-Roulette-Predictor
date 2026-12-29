"""Independent numeric trial. A failure must never block WheelLab scoring."""
from datetime import datetime
from pathlib import Path
import csv
ROOT=Path(__import__('os').environ.get('WHEELLAB_DATA',Path(__file__).resolve().parent))

def load_history(study,folder,dt):
    rows=study.read(study.DEST/'rounds.csv')
    past=[(r,int(r['actual'])) for r in rows if r['reviewed']=='0' and r['session']<folder.name
          and datetime.fromisoformat(r['resultIST'])<dt]
    for r in study.read(folder/'panchang-results.csv'):
        if datetime.fromisoformat(r['resultIST'])<dt:past.append((r,int(r['actual'])))
    return past

def lock(folder,at,center,send):
    if folder.parent!=ROOT/'sessions' or center is None:return
    try:
        import panchang_study as study
        dt=datetime.now(study.IST)
        past=load_history(study,folder,dt)
        item=study.entry(folder,at,dt,study.calendar(dt),past,int(center))
        study.append(folder/'panchang-locks.csv',item)
        send(panchang=item)
    except ModuleNotFoundError:return
    except Exception as exc:
        send(note='Calendar trial skipped / '+type(exc).__name__)

def settle(folder,row,send):
    if folder.parent!=ROOT/'sessions' or row['verdict'] not in ('miss','sector','exact'):return
    try:
        import panchang_study as study
        items=study.read(folder/'panchang-locks.csv')
        if not items:return
        item=items[-1]
        if float(item['at'])!=float(row['locked_s']):return
        if not float(item['at'])<float(row['banner_s']):return
        item.update(spin=row['spin'],resultIST=datetime.now(study.IST).isoformat(timespec='milliseconds'))
        study.score(item,int(row['banner']))
        study.append(folder/'panchang-results.csv',item)
        send(panchang=item)
    except ModuleNotFoundError:return
    except Exception as exc:
        send(note='Calendar scoring skipped / '+type(exc).__name__)

