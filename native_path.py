"""Optional bit-compatible native replacement for the frozen slow Python A*."""
import ctypes,math
import os
import platform
from pathlib import Path
import numpy as np
from k2d_support import ROOT as PACKAGE, digest as sha
import json

def load(p):
    return json.loads(p.read_text())

def supported():
    return platform.system() == 'Linux' and platform.machine().lower() in ('x86_64', 'amd64')


def library_dir():
    mode = os.environ.get('K2D_NATIVE', 'auto')
    if mode not in ('auto', '0', '1', 'local'):
        raise ValueError('K2D_NATIVE must be auto, 0, 1 or local')
    return PACKAGE / 'native' / 'local' if mode == 'local' else PACKAGE / 'native'


def enabled():
    if not supported() or os.environ.get('K2D_NATIVE') == '0':
        return False
    binary = library_dir() / 'libexact_path.so'
    if os.environ.get('K2D_NATIVE') in ('1', 'local') and not binary.is_file():
        raise RuntimeError('Missing native library. Build it first or use K2D_NATIVE=0.')
    return binary.is_file()


def implementation(original, directory=None):
    directory = library_dir() if directory is None else Path(directory)
    manifest = load(directory / 'build.json')
    binary = directory / 'libexact_path.so'
    if sha(PACKAGE/'native_path.cpp') != manifest['source_sha256'] or sha(binary) != manifest['binary_sha256']:
        raise RuntimeError('Unverified A* library or source')
    library=ctypes.CDLL(str(binary));native=library.exact_path
    native.argtypes=[ctypes.POINTER(ctypes.c_int16),ctypes.POINTER(ctypes.c_double)]+[ctypes.c_int]*8+[
        ctypes.c_double,ctypes.c_int]+[ctypes.c_double]*4+[ctypes.c_int,ctypes.c_double,
        ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_double)]
    native.restype=ctypes.c_int
    def find(self,start,end,large=False,influence=False,heuristic_accuracy=1,window=None,distance_from_target=None):
        sx,sy=int(round(start[0])),int(round(start[1]));ex,ey=int(round(end[0])),int(round(end[1]))
        if not self._inside((sx,sy)) or not self._inside((ex,ey)):return [],math.inf
        if window:
            xl,xh=sorted((window[0][0],window[1][0]));yl,yh=sorted((window[0][1],window[1][1]))
        else:xl=yl=xh=yh=0.
        if not math.isfinite(heuristic_accuracy) or (window and not all(math.isfinite(x) for x in (xl,xh,yl,yh))):
            return original(self,start,end,large,influence,heuristic_accuracy,window,distance_from_target)
        maze=np.ascontiguousarray(self._map,dtype=np.int16);cost=np.ascontiguousarray(self._influence,dtype=np.float64)
        output=np.empty((maze.size,2),dtype=np.int32);result=ctypes.c_double()
        n=native(maze.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),cost.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            maze.shape[0],maze.shape[1],sx,sy,ex,ey,int(bool(large)),int(bool(influence)),float(heuristic_accuracy),
            int(bool(window)),float(xl),float(yl),float(xh),float(yh),int(distance_from_target is not None),
            float(distance_from_target or 0),output.ctypes.data_as(ctypes.POINTER(ctypes.c_int)),ctypes.byref(result))
        if n<0:raise RuntimeError(f'Exact native path failed: {n}')
        return [tuple(map(int,p)) for p in output[:n]],result.value
    return find,manifest

def install():
    from sc2pathlib.sc2pathlib import PathFind
    original=PathFind.find_path;accelerated,manifest=implementation(original)
    stats=dict(calls=0,compared=0,fallback=0)
    def find(self,*args,**kwargs):
        if type(self) is not PathFind:return original(self,*args,**kwargs)
        result=accelerated(self,*args,**kwargs);stats['calls']+=1
        if stats['calls']<=4 or (stats['calls']%256==0 and stats['compared']<16):
            expected=original(self,*args,**kwargs)
            if result != expected:
                raise RuntimeError('Live native/Python path or cost mismatch')
            stats['compared']+=1
        return result
    PathFind.find_path=find
    return lambda:dict(passed=True,version='exact-python-fallback-astar-v1',**manifest,**stats)
