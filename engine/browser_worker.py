"""Browser viewport frames are processed transiently, never written to disk. No desktop source."""
import json
import queue
from score import Board
import struct
import sys
import cv2
import numpy as np
from capture import Session, DEFAULT

def send(**values):
    print(json.dumps(values,ensure_ascii=True),flush=True)

class Viewport:
    def __init__(self):
        self.count=0
        self.board=Board(send)
        self.last_change=0
        self.prev=None
        self.epoch=None
    def drain(self):
        s=self.session
        while not s.events.empty():
            kind,data=s.events.get()
            if kind in ('error','note'):send(note=str(data))
            if kind=='early':self.board.preview(data)
            if kind=='prediction':self.board.lock(data)
            if kind=='spin':
                send(result=data)
                self.board.end(data)
    def next_frame(self):
        s=self.session
        if s.latest and self.count and self.count%4==0:
            draw,t,b,w,n,_,_,ms,_=s.latest
            send(phase=s.state,ball=b,wheel=w,spin=n,rounds=len(s.history),
                 frames=self.count,t=t,still=round(max(0,t-self.last_change),2),folder=s.folder.name)
        self.drain()
        send(ready=True)
        header=sys.stdin.buffer.read(16)
        if len(header)!=16:return None
        size,flags,t=struct.unpack('<IId',header)
        if not 0<size<=16000000:return None
        width=(flags>>8)&255
        s.width=width if 5<=width<=18 else 7
        if flags&1:s.reload_pending.set()
        if flags&2:s.ask()
        raw=sys.stdin.buffer.read(size)
        if len(raw)!=size:return None
        img=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
        if img is None:raise ValueError('Invalid browser frame')
        if self.epoch is None:self.epoch=t
        t-=self.epoch
        tiny=cv2.resize(img,(96,54),interpolation=cv2.INTER_AREA)
        if self.prev is None or cv2.absdiff(tiny,self.prev).mean()>.45:self.last_change=t
        self.prev=tiny
        self.count+=1
        self.board.observe(img,t)
        return t,img

if __name__=='__main__':
    if '--self-test' in sys.argv:
        from goal180 import PLAN
        from motion import demo
        assert len(json.loads(PLAN.read_text())['starts'])==180
        assert cv2.imencode('.jpg',demo(0))[0]
        Viewport()
        print('Worker OK')
        sys.exit(0)
    source=Viewport()
    source.session=Session(source,DEFAULT,False,queue.Queue())
    if '--test' in sys.argv:
        source.session.folder=source.session.folder.parents[1]/'browser-tests'/source.session.folder.name
    source.session.run()
    source.drain()
    source.board.finish()
    send(finished=True,rounds=len(source.session.history),folder=source.session.folder.name)
