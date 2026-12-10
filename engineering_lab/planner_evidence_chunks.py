"""Lossless, bounded transport for offline planner evidence.
Every record uses the existing registry v1 limit; manifest published last.
Exclusive directory and serial owner-controlled use; no authenticity claim.
"""
import base64
import json
import os
from pathlib import Path
from . import registry as reg

LIMIT = reg.LIMIT
CHUNK = 512 * 1024
TOTAL_LIMIT = 180 * 1024 * 1024
MAX_PARTS = TOTAL_LIMIT // CHUNK


def read(path):
    data = reg.bounded_bytes(path)
    return json.loads(data, object_pairs_hook=reg.no_duplicates), data


def write(directory, report):
    data=reg.canonical(report)+b'\n'
    reg.require(len(data)<=TOTAL_LIMIT,'total evidence exceeds budget')
    directory=Path(directory)
    directory.mkdir(mode=0o700) # refuses reuse or symlink
    parts=[]
    for i,start in enumerate(range(0,len(data),CHUNK)):
        raw=data[start:start+CHUNK]; name=f'part-{i:06d}.json'; obj={'index':i,'data':base64.b64encode(raw).decode('ascii')}
        reg.publish_once(directory/name,obj)
        parts.append({'name':name,'sha256':reg.checksum(reg.canonical(obj)+b'\n'),'bytes':len(raw)})
    manifest={'schema':1,'format':'apex-canonical-json-chunks-v1','bytes':len(data),'sha256':reg.checksum(data),'parts':parts}
    reg.publish_once(directory/'manifest.json',manifest)
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    fd=os.open(directory.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return manifest

def restore(directory):
    directory=Path(directory)
    reg.require(directory.is_dir() and not directory.is_symlink(),'invalid directory')
    m,encoded=read(directory/'manifest.json')
    reg.require(reg.canonical(m)+b'\n'==encoded,'manifest canonical parity')
    reg.require(type(m) is dict and set(m)=={'schema','format','bytes','sha256','parts'},'manifest fields')
    reg.require(type(m['schema']) is int and m['schema']==1 and m['format']=='apex-canonical-json-chunks-v1','manifest format')
    reg.require(type(m['bytes']) is int and 0<m['bytes']<=TOTAL_LIMIT,'total budget')
    reg.require(reg.sha64(m['sha256']),'manifest hash')
    reg.require(type(m['parts']) is list and 0<len(m['parts'])<=MAX_PARTS and len(m['parts'])==(m['bytes']+CHUNK-1)//CHUNK,'part count')
    expected={'manifest.json'}|{f'part-{i:06d}.json' for i in range(len(m['parts']))}
    reg.require({p.name for p in directory.iterdir()}==expected,'unexpected or missing files')
    data=bytearray()
    for i,p in enumerate(m['parts']):
        name=f'part-{i:06d}.json'
        reg.require(type(p) is dict and set(p)=={'name','sha256','bytes'} and p['name']==name,'part order/name')
        obj,b=read(directory/name)
        reg.require(reg.sha64(p['sha256']) and reg.checksum(b)==p['sha256'],'part hash')
        reg.require(reg.canonical(obj)+b'\n'==b,'part canonical parity')
        reg.require(type(obj) is dict and set(obj)=={'index','data'} and type(obj['index']) is int and obj['index']==i and type(obj['data']) is str,'part fields')
        raw=base64.b64decode(obj['data'],validate=True)
        reg.require(type(p['bytes']) is int and len(raw)==p['bytes']==min(CHUNK,m['bytes']-len(data)),'part size')
        data.extend(raw)
    reg.require(len(data)==m['bytes'] and reg.checksum(data)==m['sha256'],'report identity')
    result=json.loads(data,object_pairs_hook=reg.no_duplicates)
    reg.require(reg.canonical(result)+b'\n'==data,'canonical parity')
    return bytes(data)
