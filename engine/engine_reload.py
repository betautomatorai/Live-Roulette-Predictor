"""Load local, fixed-name analytics modules and swap only between measurements."""
import importlib.util
from pathlib import Path
import sys

def load(name):
    spec=importlib.util.spec_from_file_location('wheellab_'+name,Path(__file__).with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def prepare():
    scoring=load('score')
    scoring.Banner=load('result_reader').Banner
    scoring.History=load('history_strip').History
    board=scoring.Board(lambda **v:None)
    return board,load('trial').record

def install(board):
    source=getattr(sys.modules.get('__main__'),'source',None)
    current=getattr(source,'board',None)
    if not current:return True
    if current.n is not None:return False
    board.counts=current.counts.copy()
    board.pending=current.pending
    board.send=current.send
    source.board=board
    board.send(note='Result reader updated. Session scores preserved.')
    return True
