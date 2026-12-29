"""Electronic City IST. Research-only forecasts, independent of the primary scorer."""
import csv,sys,math
from datetime import datetime,timedelta,timezone
from pathlib import Path
from functools import lru_cache
from calibrate import ORDER
ROOT=Path(__import__('os').environ.get('WHEELLAB_DATA',Path(__file__).resolve().parent))
DEST=ROOT/'analysis'/'panchang'

try:import swisseph as sw
except ImportError:sw=None
IST=timezone(timedelta(hours=5,minutes=30))
POS=(77.67,12.85,0)
DAY=timedelta(days=1)
MANSIONS='Ashwini Bharani Krittika Rohini Mrigashira Ardra Punarvasu Pushya Ashlesha Magha PurvaPhalguni UttaraPhalguni Hasta Chitra Swati Vishakha Anuradha Jyeshtha Mula PurvaAshadha UttaraAshadha Shravana Dhanishta Shatabhisha PurvaBhadrapada UttaraBhadrapada Revati'.split()
YOGAS='Vishkumbha Priti Ayushman Saubhagya Shobhana Atiganda Sukarma Dhriti Shula Ganda Vriddhi Dhruva Vyaghata Harshana Vajra Siddhi Vyatipata Variyana Parigha Shiva Siddha Sadhya Shubha Shukla Brahma Indra Vaidhriti'.split()
KAR=['Kimstughna']+'Bava Balava Kaulava Taitila Gara Vanija Vishti'.split()*8+['Shakuni','Chatushpada','Naga']
TITHI='Pratipada Dwitiya Tritiya Chaturthi Panchami Shashthi Saptami Ashtami Navami Dashami Ekadashi Dwadashi Trayodashi Chaturdashi Purnima'.split()
HORA='Saturn Jupiter Mars Sun Venus Mercury Moon'.split()
KEYS=('vara','tithi','nakshatra','yoga','karana','hora','period')
MODELS=('motion','history','clock','panchang','motionClock','motionPanchang')
def start(folder):return datetime.strptime(folder.name,'%Y%m%d-%H%M%S-%f').replace(tzinfo=IST)
def jd(dt):return 2440587.5+dt.timestamp()/86400
@lru_cache(maxsize=48)
def sun(day):
    if sw is None:raise ModuleNotFoundError("Optional calendar engine is absent")
    base=datetime.combine(day,datetime.min.time(),tzinfo=IST)
    def event(flag):
        status,result=sw.rise_trans(jd(base),sw.SUN,flag,POS,0,15,sw.FLG_MOSEPH)
        if status!=0:raise ValueError('Missing solar event')
        return base+timedelta(days=result[0]-jd(base))
    return event(sw.CALC_RISE),event(sw.CALC_SET)
def calendar(dt):
    dt=dt.astimezone(IST)
    day=dt.date()
    if dt<sun(day)[0]:day-=DAY
    rise,setting=sun(day);tomorrow=sun(day+DAY)[0]
    w=day.weekday()
    isday=dt<setting
    period='Night'
    if isday:
        span=(dt-rise)/(setting-rise)
        h=int(span*12)
        eighth=int(span*8)+1
        period='Other daylight'
        for name,seq in [('Rahu',[2,7,5,6,4,3,8]),('Yamaganda',[4,3,2,1,7,6,5]),('Gulika',[6,5,4,3,2,1,7])]:
            if eighth==seq[w]:period=name
    else:h=12+int(12*((dt-setting)/(tomorrow-setting)))
    planet=HORA[([6,2,5,1,4,0,3][w]+h)%7]
    sw.set_sid_mode(sw.SIDM_LAHIRI)
    lon=lambda obj:sw.calc_ut(jd(dt),obj,sw.FLG_MOSEPH|sw.FLG_SIDEREAL)[0][0]
    moon,solar=lon(sw.MOON),lon(sw.SUN)
    phase=(moon-solar)%360
    ti=int(phase/12)
    return dict(vara=day.strftime('%A'),tithi=('Shukla ' if ti<15 else 'Krishna ')+(TITHI[ti%15] if ti!=29 else 'Amavasya'),
        nakshatra=MANSIONS[int(moon*27/360)],yoga=YOGAS[int(((moon+solar)%360)*27/360)],karana=KAR[int(phase/6)],
        hora=planet,period=period,hour=dt.hour,sunrise=rise.isoformat(timespec='seconds'),sunset=setting.isoformat(timespec='seconds'))
def pockets(centre,width):
    idx=ORDER.index(centre)
    return [ORDER[(idx+j)%37] for j in range(-((width-1)//2),width//2+1)]
def predict(tags,past,centre):
    # Same 15-pocket objective for all contextual forecasts. No target-result inputs.
    counts=[[0]*37 for _ in range(3)]
    for prev,actual in past:
        j=ORDER.index(actual)
        weights=(7,7+7*int(tags['hour']==prev['hour']),7+sum(tags[k]==prev[k] for k in KEYS))
        for c,wt in zip(counts,weights):c[j]+=wt
    def best(c,anchor=None):
        base=0 if anchor is None else ORDER.index(anchor)
        offsets=range(-18,19) if anchor is None else range(-2,3)
        def score(delta):
            return sum(c[(base+delta+j)%37] for j in range(-7,8)),-abs(delta),-delta
        return ORDER[(base+max(offsets,key=score))%37]
    return dict(motion=centre,history=best(counts[0]),clock=best(counts[1]),panchang=best(counts[2]),
                motionClock=best(counts[1],centre),motionPanchang=best(counts[2],centre))
def write(path,rows):
    if not rows:return
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    tmp.replace(path)
def append(path,item):
    with path.open('a',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(item))
        if not f.tell():w.writeheader()
        w.writerow(item)
def read(path):
    if not path.exists():return []
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def signature(tags):return tuple(tags[k] for k in KEYS)
def score(item,actual):
    item['actual']=actual
    for name in MODELS:
        for width in (12,15):
            item[name+str(width)+'Hit']=int(actual in pockets(int(item[name]),width))
def entry(folder,at,dt,tags,past,centre):
    picks=predict(tags,past,centre)
    return dict(session=folder.name,at=at,lockIST=dt.isoformat(timespec='milliseconds'),training=len(past),**tags,**picks,
        panchang15=' '.join(map(str,pockets(picks['panchang'],15))),
        motionPanchang15=' '.join(map(str,pockets(picks['motionPanchang'],15))))

