"""Anonymous handover checks. Only operator confirmation creates a new shift."""
import csv, json, secrets, threading, queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from statistics import median

def signal(history,since):
    # Exclude clipped fragments and compare wheel magnitudes across both directions.
    rounds=[]
    for h in history:
        w=h.get('wheel_early')
        if h.get('start_s',0)<since or h.get('seconds',0)<4 or not w or not 4<abs(w)<27:continue
        if rounds and h['start_s']-rounds[-1][0]<20:continue
        rounds.append((h['start_s'],w))
    if len(rounds)<12:return ''
    recent=rounds[-12:]
    if any(not 20<b[0]-a[0]<58 for a,b in zip(recent,recent[1:])):return ''
    before=[abs(w) for _,w in recent[:8]]
    after=[abs(w) for _,w in recent[8:]]
    base=median(before)
    delta=median(after)-base
    noise=median(abs(v-base) for v in before)
    if abs(delta)>=max(2.5,3*noise) and all((v-base)*delta>0 for v in after):
        return f'Wheel shift {delta:+.1f} RPM'
    return ''

def bridge(inbox):
    # Only the local dashboard receives this per-worker capability via Electron.
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            super().setup()
            self.connection.settimeout(2)
        def do_POST(self):
            try:
                size=int(self.headers.get('Content-Length','0'))
                if (self.path!='/dealer' or self.headers.get('Origin') not in (None,'null','file://')
                    or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}'
                    or not 0<size<=512):raise ValueError
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict) or data.get('token')!=token:raise ValueError
                name=data.get('name','')
                if not isinstance(name,str):raise ValueError
                name=name.strip()
                if type(data.get('compare')) is bool:name=data['compare']
                elif data.get('same') is True:name=None
                elif not name or len(name)>32 or not name.isprintable() or name[0] in '=+-@':raise ValueError
                inbox.put_nowait(name)
            except (ValueError,queue.Full):
                self.send_error(400)
                return
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin',self.headers.get('Origin','null'))
            self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,dict(port=server.server_port,token=token)

def log(s,t,event,detail):
    with (s.folder/'dealers.csv').open('a',newline='',encoding='utf8') as stream:
        out=csv.writer(stream)
        if not stream.tell():out.writerow(['seconds','event','shift','alias','detail'])
        out.writerow([round(t,3),event,s.shift,s.alias,detail])

def handover(s,t,likely):
    if t-getattr(s,'checked_at',0)<30:return
    if likely:
        s.previous_dealer=(s.shift,s.alias,s.shift_start)
        s.shift+=1
        s.alias=f'Auto {s.shift}'
        s.shift_start=s.checked_at=t
        s.dealer_reason='Likely handover'
        log(s,t,'inferred','Departure, empty position and sustained clothing colour change')
    elif not getattr(s,'previous_dealer',None):
        # During launch the presenter frequently leans out and back into view.
        # This suppresses only weak position cues, never a likely handover.
        timer=getattr(s,'timer',None)
        if timer and 0<=t-timer[0]<3 and timer[1]<=4:return
        if 0<=t-getattr(s,'early_at',-100)<7:return
        if getattr(s,'dealer_reason',''):return
        s.position_notice=t
        s.dealer_reason='Position changed'
        log(s,t,'check',s.dealer_reason)
    s.dealer_push=0

def comparison_setting(folder,enabled=None):
    marker=folder/'astra-enabled'
    pref=folder.parent/'.astra-compare'
    if enabled is None:
        enabled=marker.exists() or (pref.exists() and pref.read_text().strip()=='on')
    else:
        pref.write_text('on' if enabled else 'off')
    if enabled and not marker.exists():marker.write_text('Live comparison')
    if not enabled:marker.unlink(missing_ok=True)
    return enabled

def update(source,t):
    s=source.session
    if t<getattr(s,'dealer_poll',0):return
    s.dealer_poll=t+.5
    if hasattr(s,'dealer_link') and getattr(s,'dealer_version',0)<3:
        old=s.server
        s.server,s.dealer_link=bridge(s.inbox)
        threading.Thread(target=old.shutdown,daemon=True).start()
        s.dealer_version=3
    if not hasattr(s,'dealer_link'):
        s.dealer_version=3
        s.inbox=queue.Queue(4)
        s.server,s.dealer_link=bridge(s.inbox)
        s.shift=0
        s.alias=''
        s.shift_start=s.checked_at=0
        s.dealer_reason=''
        s.dealer_push=0
    if not getattr(s,'comparison_initialized',False):
        comparison_setting(s.folder)
        s.comparison_initialized=True
    if not s.inbox.empty():
        alias=s.inbox.get_nowait()
        if type(alias) is bool:
            comparison_setting(s.folder,alias)
            s.dealer_push=0
            return
        previous=getattr(s,'previous_dealer',None)
        s.previous_dealer=None
        if previous and alias is None:
            s.shift,s.alias,s.shift_start=previous
        elif alias is not None:
            if not previous:s.shift+=1
            s.alias=alias
            if not previous:s.shift_start=t
        s.checked_at=t
        s.dealer_reason=''
        s.dealer_push=0
        event=('confirmed' if alias is not None else 'reverted') if previous else ('handover' if alias is not None else 'same')
        log(s,t,event,'Operator confirmed')
    if t<s.dealer_push:return
    s.dealer_push=t+2
    last=max(getattr(s,'early_at',0),s.history[-1].get('end_s',0) if s.history else 0)
    idle=max(0,int(t-last))
    visible=t-getattr(s,'last_presenter',-100)<5
    if s.dealer_reason=='Position changed' and t-getattr(s,'position_notice',-100)>=20:
        s.dealer_reason=''
    if not s.dealer_reason and idle<90 and last>0:
        reason=signal(s.history,s.checked_at)
        if not reason and t-s.checked_at>=1800:reason='30 min check'
        if reason:
            s.dealer_reason=reason
            log(s,t,'check',reason)
    source.board.send(comparing=(s.folder/'astra-enabled').exists(),dealer=dict(**s.dealer_link,shift=s.shift,alias=s.alias,
        age=int(t-s.shift_start),reason=s.dealer_reason,visible=visible,idle=idle))
