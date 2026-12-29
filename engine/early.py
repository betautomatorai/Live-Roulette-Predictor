"""Independent early estimates based on rear-rim motion. Never infer betting state."""
import csv, sys, math
import panchang_shadow
from calibrate import ORDER
from engine_reload import load
record_comparison=load('drift').record
research_trial=load('research').trial

def sector(index,width):
    return [ORDER[(index+i-(width-1)//2)%37] for i in range(width)]

def estimate(turns,wheel,zero,t,width):
    if len(turns)<2 or not wheel or not zero or t-zero[0]>3.5:return
    first=turns[0][2]
    current=turns[-1][2]
    previous=turns[-2][2]
    if any(row[3] and row[3]*wheel<0 for row in turns):return
    if current*wheel>=0 or not 34<abs(current)<135 or not .70<current/previous<1.15:return
    if turns[-1][0]!=turns[-2][1] or t-turns[-1][1]>.32:return
    # Decay towards last observable rim speed. Bound noise from short passes.
    elapsed=turns[-1][1]-turns[0][1]
    rate=math.log(abs(first/current))/max(.4,elapsed)
    drag=max(.035,min(.13,.5*rate+.5*.0615))
    remaining=math.log(abs(current)/27.3)/drag
    position=-math.asin(.58/1.47)/(2*math.pi)
    position+=math.copysign((abs(current)-27.3)/(60*drag),current)
    phase=zero[1]+wheel*(turns[-1][1]+remaining-zero[0])/60
    idx=round((position-phase)*37)%37
    return dict(at=round(t,3),first_rpm=first,current_rpm=current,wheel_rpm=wheel,
                zero_age_s=round(t-zero[0],3),laps=len(turns),centre=ORDER[idx],
                picks=sector(idx,width),remaining_s=round(remaining,2))

def project(t,ball,angle,wheel,zero,width,kind,span,first=None,laps=0):
    if not wheel or not ball or ball*wheel>=0 or not 4<abs(wheel)<27:return
    if zero is None or not 0<=t-zero[0]<=3.5 or not 25<abs(ball)<135:return
    age=t-zero[0]
    drag=.0615
    remaining=max(.45,math.log(abs(ball)/24.5)/drag)
    travel=ball*(1-math.exp(-drag*remaining))/(60*drag)
    phase=zero[1]+wheel*(age+remaining)/60
    idx=round((angle+travel-phase)*37)%37
    return dict(at=round(t,3),first_rpm=first or ball,current_rpm=ball,wheel_rpm=wheel,
                zero_age_s=round(age,3),laps=laps,centre=ORDER[idx],picks=sector(idx,width),
                remaining_s=round(remaining,2),kind=kind,span=round(span,3),_geometry=(float(angle),float(zero[1])))

def commit(source,data):
    if not data:return False
    session=source.session
    t=data['at']
    board=source.board
    if t-getattr(session,'early_at',-100)<24:return False
    if board.n is not None and (board.forecast or board.number is not None or board.done):return False
    if board.pending and t-board.pending['at']<22:return False
    timer=getattr(session,'timer',None)
    if timer and t-timer[0]<.55 and timer[1]>0:data['countdown']=timer[1]
    geometry=data.pop('_geometry',None)
    speeds=data.pop('_speeds',None)
    start=data.pop('_start',None)
    row=dict(data,picks=' '.join(map(str,data['picks'])),after_segment=len(session.history))
    row.pop('countdown',None)
    with (session.folder/'early-timing.csv').open('a',newline='') as f:
        writer=csv.writer(f)
        if not f.tell():writer.writerow(['seconds','view','centre','countdown','tick_age'])
        writer.writerow([t,data['kind'],data['centre'],data.get('countdown'),round(t-timer[0],3) if timer else None])
    with (session.folder/'early.csv').open('a',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=row)
        if not f.tell():writer.writeheader()
        writer.writerow(row)
    session.early_at=t
    if board.n is not None:
        board.send(speedSample=dict(at=t,current_rpm=data['current_rpm']))
        board.lock(dict(spin=board.n,picks=data['picks'],at=t,early=True,kind=data['kind'],countdown=data.get('countdown'),used=data['laps']))
    else:board.preview(data)
    if geometry:
        try:research_trial(source,dict(data,_start=start),*geometry,speeds)
        except Exception as err:session.events.put(('note','Research lock unavailable: '+type(err).__name__))
    panchang_shadow.lock(session.folder,t,data["centre"],board.send)
    try:record_comparison(session,data)
    except Exception as err:
        session.events.put(('note','Motion comparison unavailable: '+type(err).__name__))
    session.events.put(('note',f"{data['kind']} estimate {data['centre']} / sector {row['picks']} / "+(f"timer {data['countdown']}s" if data.get('countdown') else 'close time unknown')))
    return True

def first_ring(gate,t,a,b,w,z):
    source=getattr(sys.modules.get('__main__'),'source',None)
    if not hasattr(source,'board') or gate.closed or b is None or a is None or not w:return
    if gate.rows and t-gate.rows[0][0]>1.2:return
    if gate.fit[2]*268>source.frame_width*.105:return
    recent=[q for q in gate.outer if t-q[0]<.45]
    if len(recent)<5 or t-recent[0][0]<.16:return
    error=max(abs((value-a-b*(stamp-t)/60+.5)%1-.5) for stamp,value in recent)
    if error>.023:return
    data=project(t,b,float(a),w,(t,z),getattr(source.session,'width',7),
                 'Wide view',t-recent[0][0])
    if data:
        data['_start']=dict(seen=round(recent[0][0],5),angle=round(float((recent[0][1]+.5)%1-.5)*360,2),
                            hold=None,dwell=None,left=None)
        commit(source,data)

def expected_direction(history):
    # Only use an alternating pattern after four distinct full observations.
    speeds=[]
    for h in history:
        if h.get('seconds',0)<4 or not h.get('wheel_last_valid_rpm'):continue
        speeds.append(h['wheel_last_valid_rpm'])
    if len(speeds)>=4 and all(a*b<0 for a,b in zip(speeds[-4:-1],speeds[-3:])):
        return -math.copysign(1,speeds[-1])

def publish(arc,t):
    source=getattr(sys.modules.get('__main__'),'source',None)
    if not hasattr(source,'board') or arc.fired:return
    wheel=arc.wheel
    last=getattr(arc,'last_good',None)
    if not wheel and last and t-last[0]<.65:wheel=last[1]
    if not wheel or not arc.zero:return
    expected=expected_direction([h for h in source.session.history
        if h.get('start_s',0)>=getattr(source.session,'shift_start',0)])
    if expected and wheel*expected<0:return
    data=None
    short=getattr(arc,'short',None)
    if short and 0<=t-short[0]<.24:
        when,speed,angle,span=short
        data=project(t,speed,angle+speed*(t-when)/60,wheel,arc.zero,
                     getattr(source.session,'width',7),'Rear arc',span)
        origin=getattr(arc,'origin',None)
        if data and origin and 0<=t-origin['seen']<.6 and origin['rpm']*speed>0:
            data['_start']={k:v for k,v in origin.items() if k!='rpm'}
    if not data and arc.turns and 0<=t-arc.turns[-1][1]<.45:
        start,end,speed,_=arc.turns[-1]
        if abs(speed)>40:
            angle=-math.asin(.58/1.47)/(2*math.pi)+speed*(t-end)/60
            data=project(t,speed,angle,wheel,arc.zero,getattr(source.session,'width',7),
                         'Rear lap',end-start,arc.turns[0][2],len(arc.turns))
            if data:
                data['_start']=dict(seen=start,angle=round(-math.degrees(math.asin(.58/1.47)),3),
                                    hold=None,dwell=None,left=None,crossing=end)
    if data:
        data['_speeds']=(list(getattr(arc,'speed_trace',())),list(arc.turns))
        if commit(source,data):arc.fired=True
