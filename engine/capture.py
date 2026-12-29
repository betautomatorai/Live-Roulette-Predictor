import csv, json, os, shutil, subprocess, tempfile, threading, time
from pathlib import Path
from datetime import datetime
import cv2
import numpy as np
import mss
from motion import Sensor, Runs, demo, summarize, point

CODE=Path(__file__).resolve().parent
HOME=Path(__import__('os').environ.get('WHEELLAB_DATA',Path(__file__).resolve().parent))
from motion import DEFAULT
from calibrate import label
cv2.setNumThreads(1)

from ai_review import review

import importlib.util
from selective import Gate
from angle import Side

def turns(rows):
    # Fit each passage through the right-hand reference line using timestamps.
    points=[(r[0],(r[4]+.5)%1-.5) for r in rows if r[4] is not None and min(r[4],1-r[4])<.135]
    if not points:return
    times,angles=np.array(points).T
    prev=None
    for idx in np.split(np.arange(len(times)),np.flatnonzero(np.diff(times)>.27)+1):
        if len(idx)<4:continue
        x,y=times[idx],angles[idx]
        m,c=np.polyfit(x,y,1)
        if not .23<abs(m)<1.75 or np.std(y-m*x-c)>.025:continue
        t=-c/m
        if not x[0]-.05<t<x[-1]+.05:continue
        if prev is not None:
            dt=t-prev
            if .6<dt<3.35 and .65<abs(m)*dt<1.38:
                yield (rows[0][1],round(prev,4),round(t,4),round(dt,4),round(float(np.sign(m)*60/dt),2))
        prev=t

class Session:
    def __init__(self,source,settings,auto,events,reverse=False):
        self.reverse=reverse
        self.source,self.settings,self.auto,self.events=source,settings,auto,events
        self.reload_pending=threading.Event()
        self.stop=threading.Event()
        self.busy=threading.Lock()
        self.latest=None
        self.pending=None
        self.history=[]
        self.folder=HOME/'sessions'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    def ask(self):
        if not self.pending:
            self.events.put(('note','Waiting for three seconds of tracked motion.'))
            return
        if not self.busy.acquire(False):
            self.events.put(('note','Review in progress. Local capture continues.'))
            return
        packet=self.pending
        def request():
            started=time.perf_counter()
            n=packet[0]['spin']
            self.events.put(('note',f'Astra reviewing spin {n}…'))
            try:
                answer=review(*packet)
                msg=f'Spin {n}  ·  {time.perf_counter()-started:.1f}s  |  '+answer
                (self.folder/f'review-{n}.txt').write_text(msg,encoding='utf8')
            except Exception as e:
                msg='Astra unavailable. '+str(e)
            finally:
                self.busy.release()
            self.events.put(('note',msg))
        threading.Thread(target=request,daemon=True).start()
    def finish(self,d):
        self.history.append(d)
        with (self.folder/'spins.csv').open('a',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=d)
            if len(self.history)==1:
                writer.writeheader()
            writer.writerow(d)
        self.events.put(('spin',d))
    def save_round(self,result):
        data,rows=result
        laps=list(turns(rows))
        data.update(full_turns=len(laps),first_turn_rpm=laps[0][-1] if laps else None,
                    last_turn_rpm=laps[-1][-1] if laps else None)
        for name,header,records in [
            ('samples','seconds spin ball_rpm wheel_rpm ball_turn zero_turn',rows),
            ('turns','spin start_s end_s duration_s ball_rpm',laps)]:
            path=self.folder/(name+'.csv')
            with path.open('a',newline='') as f:
                writer=csv.writer(f)
                if f.tell()==0:writer.writerow(header.split())
                writer.writerows(records)
        self.add_angle(data,rows[0][0])
        self.finish(data)
        self.pending=(data,self.history[-6:-1])

    def add_angle(self,data,start):
        earlier=[row for row in self.angled if 0<start-row[1]<24]
        if not earlier or start-earlier[-1][1]>5: earlier=[]
        data.update(angled_turns=len(earlier),
                    angled_first_rpm=earlier[0][2] if earlier else None,
                    angled_last_rpm=earlier[-1][2] if earlier else None,
                    angled_first_read_s=earlier[0][1] if earlier else None)

    def refresh_trackers(self,gate,side):
        if not self.reload_pending.is_set() or gate.rows or gate.maps is not None or side.box is not None:
            return gate,side
        self.reload_pending.clear()
        try:
            # Load into separate namespaces so a syntax or startup error leaves the old classes intact.
            def load(name):
                spec=importlib.util.spec_from_file_location('wheellab_'+name,CODE/(name+'.py'))
                module=importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                return module
            new_gate=load('selective').Gate()
            new_side=load('angle').Side()
            probe=np.zeros((240,320,3),np.uint8)
            new_gate.update(probe,0)
            new_gate.diagram(None,False)
            new_side.update(probe,0)
            new_gate=type(new_gate)()
            new_side=type(new_side)()
            new_gate.n=gate.n
            if hasattr(gate,"views"):new_gate.views=gate.views
            self.events.put(('note','Trackers reloaded. Capture and session numbering continue.'))
            return new_gate,new_side
        except Exception as exc:
            self.events.put(('note','Reload failed. Previous trackers retained. '+str(exc)))
            return gate,side

    def run(self,fast=False):
        if self.source=='Demo':
            return self.simulate()
        cap=screen=None
        browser=hasattr(self.source,'next_frame')
        gate=Gate()
        side=Side()
        self.angled=[]
        last_side_log=-1
        next_status=0
        self.state='Waiting for wheel'
        self.heartbeat=None
        try:
            self.folder.mkdir(parents=True)
            if browser:
                self.state='Searching for wheel'
            elif isinstance(self.source,dict):
                screen=mss.MSS()
            else:
                cap=cv2.VideoCapture(self.source)
                if not cap.isOpened():raise ValueError('Cannot open recording')
            (self.folder/'settings.json').write_text(json.dumps(dict(
                source='browser' if browser else 'live' if screen else 'replay',profile='Adaptive v5' if browser else 'Red Door v2',
                clockwise_positive=True,mirrored_labels=self.reverse,
                time_unit='seconds',auto_review=self.auto)))
            start=time.perf_counter()
            preview=last=-1
            count=0
            while not self.stop.is_set():
                before=time.perf_counter()
                if browser:
                    item=self.source.next_frame()
                    if item is None:break
                    t,frame=item
                    if t<=last:continue
                    if last>=0 and (t-last>.65 or frame.shape!=previous_shape):
                        interrupted=gate.end('view lost')
                        if interrupted:self.save_round(interrupted)
                        gate.reset()
                        gate.maps=None
                        side=type(side)()
                    previous_shape=frame.shape
                elif screen:
                    frame=cv2.cvtColor(np.asarray(screen.grab(self.source)),cv2.COLOR_BGRA2BGR)
                    t=time.perf_counter()-start
                else:
                    if not cap.grab():break
                    t=cap.get(cv2.CAP_PROP_POS_MSEC)/1000
                    if t-last<.027:continue
                    ok,frame=cap.retrieve()
                    if not ok:break
                    if not fast and self.stop.wait(max(0,start+t-time.perf_counter())):break
                if self.reload_pending.is_set():
                    gate,side=self.refresh_trackers(gate,side)
                tick=time.perf_counter()
                done,packet,obs=gate.update(frame,t)
                if browser and hasattr(self.source,"board") and len(gate.rows)==1:
                    self.source.board.begin(self.folder,gate.n,t)
                view=None
                if gate.maps is None:
                    view=side.update(frame,t)
                elif side.box is not None:
                    side.box=None
                    side.reset()
                    side.search=0
                del frame
                if view:
                    speed,rotor,event=view
                    if event:
                        self.angled.append(event)
                        self.angled=self.angled[-35:]
                    if event or (rotor is not None and t-last_side_log>=.25):
                        with (self.folder/'angled.csv').open('a',newline='') as out:
                            log=csv.writer(out)
                            if not out.tell():log.writerow(['seconds','wheel_rpm','pass_start_s','pass_end_s','ball_rpm','rim_stretch'])
                            log.writerow([round(t,4),rotor,*(event[:3] if event else [None]*3),side.stretch])
                        last_side_log=t
                if done:self.save_round(done)
                if packet:
                    self.add_angle(packet,gate.rows[0][0] if gate.rows else t-3)
                    self.pending=(packet,self.history[-5:])
                    self.events.put(('checkpoint',packet))
                    if self.auto and packet['ball_coverage_pct']>=25:self.ask()
                count+=1
                last=t
                if t-preview>.065 and (obs or t-gate.last>.4):
                    preview=t
                    b,w=obs[:2] if obs else (None,None)
                    self.state='Scanning for a supported view'
                    if obs:
                        label=f'View {gate.profile} / spin {gate.visits}' if gate.profile else 'Calibrating'
                        self.state=f'{label} / tilt ~{gate.tilt:.0f} deg / {gate.state}'
                    elif gate.maps is not None:
                        self.state='Checking ring alignment' 
                    draw=gate.diagram(obs,self.reverse)
                    if view:
                        b,w=view[:2]
                        self.state='Partial rim / ball turns' if b else 'Partial rim / finding ball'
                        draw[:]=(28,20,12)
                        cv2.ellipse(draw,(300,255),(245,68),0,180,360,(80,214,199),3)
                        cv2.putText(draw,self.state,(117,320),0,.78,(235,240,240),1,cv2.LINE_AA)
                        cv2.putText(draw,f'{len(side.passes)} measured turns',(160,366),0,.7,(110,190,240),1)
                    self.latest=(draw,t,b,w,gate.n if gate.rows else 0,
                                 (count-1)/(t+.001),None,(time.perf_counter()-tick)*1000,False)
                if (screen or browser) and t>=next_status:
                    self.heartbeat=dict(seconds=round(t,2),frames=count,phase=self.state,
                                        rounds=len(self.history),reload_pending=self.reload_pending.is_set(),updated=datetime.now().isoformat(timespec='seconds'))
                    self.write_status()
                    with (self.folder/'tracking.csv').open('a',newline='') as stream:
                        log=csv.writer(stream)
                        if not stream.tell():log.writerow(['seconds','frames','phase','closed_segments','pocket_candidates','pocket_spread','reload_pending'])
                        log.writerow([round(t,2),count,self.state,len(self.history),len(gate.pocket),getattr(gate,'spread',None),self.reload_pending.is_set()])
                    next_status=t+3
                if screen:
                    time.sleep(max(0,(1/60 if gate.maps or side.box else .09)-(time.perf_counter()-before)))
        except Exception as e:
            self.events.put(('error',str(e)))
        finally:
            if screen or browser:
                if screen:screen.close()
                if self.heartbeat:
                    self.heartbeat['phase']='Stopped'
                    self.write_status()
            if cap:cap.release()
            try:
                done=gate.end('interrupted')
                if done:self.save_round(done)
                if browser and self.heartbeat:
                    self.heartbeat.update(rounds=len(self.history),seconds=round(last,2),frames=count,
                                          updated=datetime.now().isoformat(timespec='seconds'))
                    self.write_status()
            finally:self.events.put(('end',None))

    def write_status(self):
        try:
            tmp=self.folder/'status.tmp'
            tmp.write_text(json.dumps(self.heartbeat))
            tmp.replace(self.folder/'status.json')
        except OSError:
            pass

    def simulate(self):
        cap=screen=None
        try:
            self.folder.mkdir(parents=True)
            live=isinstance(self.source,dict)
            if live:
                screen=mss.MSS()
            elif self.source!='Demo':
                cap=cv2.VideoCapture(self.source)
                if not cap.isOpened():
                    raise ValueError('Unable to open recording')
            fps=(cap.get(cv2.CAP_PROP_FPS) or 30) if cap else 60
            runs=Runs()
            count=0
            start=time.perf_counter()
            preview=-1
            last=-1
            last_distinct=-1
            previous=None
            stamp=0
            dup=0
            with (self.folder/'samples.csv').open('w',newline='') as f:
                writer=csv.writer(f)
                writer.writerow(['seconds','spin','ball_rpm','wheel_rpm','ball_turn','zero_turn','duplicate','process_ms'])
                while not self.stop.is_set():
                    before=time.perf_counter()
                    t=count/fps
                    frame=demo(t)
                    if not live and self.stop.wait(max(0,start+t-time.perf_counter())):
                        break
                    clock=time.perf_counter()
                    if count==0:
                        h,w=frame.shape[:2]
                        sensor=Sensor(w,h,self.settings)
                        (self.folder/'settings.json').write_text(json.dumps(dict(settings=self.settings,size=[w,h],source='screen' if live else 'file' if cap else 'simulation')))
                    small=cv2.resize(frame,(160,120),interpolation=cv2.INTER_NEAREST)
                    same=previous is not None and np.array_equal(previous,small)
                    previous=small
                    if same:
                        if runs.rows and t-last_distinct>.85:
                            self.finish(summarize(runs.rows))
                            runs.rows=[]
                            runs.hits.clear()
                        dup+=1
                        values=(None,)*4
                    else:
                        last_distinct=t
                        values=sensor.read(frame,t)
                    b,z,ba,za=values
                    done=None if same else runs.push(t,*values)
                    if done:
                        self.finish(done)
                    if runs.rows and not same:
                        age=t-runs.rows[0][0]
                        if age>=3 and not runs.sent:
                            runs.sent=True
                            d=summarize(runs.rows)
                            self.pending=(d,self.history[-5:])
                            self.events.put(('checkpoint',d))
                            if self.auto and d['ball_coverage_pct']>=40:
                                self.ask()
                    ms=(time.perf_counter()-clock)*1000
                    writer.writerow([round(t,5),runs.n if runs.rows else '',*values,int(same),round(ms,3)])
                    count+=1
                    if t-preview>=.048 and (not same or t-last_distinct>.35):
                        preview=t
                        draw=frame.copy()
                        g=sensor.g
                        for r,a,color in [(g[4],ba,(197,226,68)),(g[5],za,(62,181,255))]:
                            for radius in [r-g[6],r+g[6]]:
                                cv2.ellipse(draw,(round(g[0]),round(g[1])),(round(g[2]*radius),round(g[3]*radius)),g[7],0,360,color,1)
                            if a is not None:
                                cv2.circle(draw,point(g,r,a),10,color,2)
                        label(draw,g,za,self.reverse)
                        self.latest=(draw,t,b,z,runs.n if runs.rows else 0,(count-1)/(t+.001),100*dup/count,ms,same)
                    if t-stamp>1:
                        f.flush()
                        stamp=t
                    last=t
                    if live:
                        time.sleep(max(0,1/60-(time.perf_counter()-before)))
                if runs.rows:
                    self.finish(summarize(runs.rows))
        except Exception as e:
            self.events.put(('error',str(e)))
        finally:
            if screen:
                screen.close()
            if cap:
                cap.release()
            self.events.put(('end',None))

