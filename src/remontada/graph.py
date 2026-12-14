"""KAOG v1. A bounded, content-addressed file graph with optional delta delivery."""
from hashlib import sha256
import json
import lzma
from pathlib import Path
import re
from struct import Struct
import zlib

HEADER = Struct('<4sI32s')
MAGIC = b'KOG1'
CHUNK = 262144
LIMIT = 128*1024*1024
META = 1024*1024
MAX_FILE = LIMIT+META+HEADER.size
MAX_NODES = 256
RISK = {'CON','PRN','AUX','NUL'}|{prefix+str(i) for prefix in ('COM','LPT') for i in range(10)}


def _check(value):
    if not value:
        raise ValueError('Invalid or over-limit KAOG file graph')


def _name(name):
    _check(isinstance(name,str) and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,119}',name))
    _check(not name.endswith('.') and name.split('.')[0].upper() not in RISK)
    return name


def _graph(nodes,note):
    _check(isinstance(note,str) and len(note)<=256)
    _check(type(nodes)==list and 0<len(nodes)<=MAX_NODES)
    seen=set()
    size=0
    links={}
    for n in nodes:
        _check(type(n)==dict and set(n)=={'name','needs','size','blocks'})
        name=_name(n['name'])
        _check(name.lower() not in seen)
        seen.add(name.lower())
        _check(type(n['size'])==int and 0<=n['size']<=LIMIT)
        size+=n['size']
        _check(size<=LIMIT and type(n['blocks'])==list and len(n['blocks'])==(n['size']+CHUNK-1)//CHUNK)
        req=n['needs']
        _check(type(req)==list and len(req)<=MAX_NODES and all(isinstance(s,str) for s in req))
        _check(len(set(req))==len(req))
        links[name]=set(req)
    # Dependency order is independent of the order in the file.
    done=set()
    order=[]
    while len(done)<len(links):
        ready=sorted(k for k in links if k not in done and links[k]<=done)
        if not ready:
            raise ValueError('Missing dependency or cycle in KAOG graph')
        done.update(ready)
        order.extend(ready)
    return order


def _decode(codec,b,n):
    if codec=='raw':
        return b
    if codec=='xz':
        d=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=16*1024*1024)
        try:
            raw=d.decompress(b,max_length=n+1)
        except lzma.LZMAError as error:
            raise ValueError('Invalid XZ block') from error
    else:
        _check(codec=='z')
        d=zlib.decompressobj()
        try:
            raw=d.decompress(b,n+1)
        except zlib.error as error:
            raise ValueError('Invalid DEFLATE block') from error
    _check(d.eof and not d.unused_data and len(raw)<=n)
    return raw


def _encode(raw):
    options=[('raw',raw),('z',zlib.compress(raw,9))]
    # Avoid a costly XZ pass on high-entropy media.
    if len(raw)>1024 and len(options[1][1])<.98*len(raw):
        options.append(('xz',lzma.compress(raw,preset=4)))
    return min(options,key=lambda item:len(item[1]))


def _unique(items):
    result=dict(items)
    _check(len(items)==len(result))
    return result


def _archive(nodes,blocks,note):
    _graph(nodes,note)
    entries=[]
    payload=bytearray()
    for key,(codec,data) in sorted(blocks.items()):
        entries.append([key,codec,len(data)])
        payload.extend(data)
    raw=json.dumps([nodes,entries,note],sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    _check(len(raw)<=META)
    meta=zlib.compress(raw,9)
    _check(len(meta)<=META and len(payload)<=LIMIT)
    return HEADER.pack(MAGIC,len(meta),sha256(meta).digest())+meta+payload


def pack(files, *, needs=None, note='', base=None):
    """Pack an explicit mapping of flat names to bytes. Never scan directories."""
    if needs is None:
        needs={}
    _check(type(files)==dict and 0<len(files)<=MAX_NODES and type(needs)==dict and set(needs)<=set(files))
    _check(all(isinstance(b,bytes) for b in files.values()) and sum(map(len,files.values()))<=LIMIT)
    _check(all(type(v)==list for v in needs.values()) and all(isinstance(k,str) for k in files))
    nodes=[]
    blocks={}
    for name,b in sorted(files.items()):
        n=dict(name=_name(name),size=len(b),needs=needs.get(name,[]),blocks=[])
        for off in range(0,len(b),CHUNK):
            chunk=b[off:off+CHUNK]
            key=sha256(chunk).hexdigest()
            n['blocks'].append(key)
            if key not in blocks:
                blocks[key]=('base',b'') if base is not None and key in base.blocks else _encode(chunk)
        nodes.append(n)
    return _archive(nodes,blocks,note)


class Packet:
    """Verify every referenced block before releasing any file."""
    def __init__(self,data,*,base=None):
        _check(isinstance(data,bytes) and HEADER.size<=len(data)<=MAX_FILE)
        magic,size,digest=HEADER.unpack_from(data)
        _check(magic==MAGIC and 0<size<=META and len(data)>=HEADER.size+size)
        pos=HEADER.size+size
        meta=data[HEADER.size:pos]
        _check(sha256(meta).digest()==digest)
        try:
            obj=json.loads(_decode('z',meta,META).decode('utf-8'),object_pairs_hook=_unique)
        except RecursionError as error:
            raise ValueError('KAOG manifest too deeply nested') from error
        _check(type(obj)==list and len(obj)==3)
        nodes,entries,self.note=obj
        self.order=_graph(nodes,self.note)
        self.nodes={n['name']:n for n in nodes}
        wanted={}
        for n in nodes:
            for i,key in enumerate(n['blocks']):
                _check(isinstance(key,str) and re.fullmatch('[0-9a-f]{64}',key))
                length=min(CHUNK,n['size']-i*CHUNK)
                _check(wanted.setdefault(key,length)==length)
        _check(type(entries)==list and len(entries)==len(wanted))
        self.blocks={}
        self.sizes={}
        self.file_bytes=len(data)
        for entry in entries:
            _check(type(entry)==list and len(entry)==3)
            key,codec,length=entry
            _check(type(key)==str and key in wanted and key not in self.blocks and type(length)==int)
            _check(0<=length<=wanted[key] and pos+length<=len(data))
            if codec=='base':
                if length or base is None or key not in base.blocks:
                    raise ValueError('Missing block from the KAOG base packet')
                raw=base.blocks[key]
            else:
                raw=_decode(codec,data[pos:pos+length],wanted[key])
            _check(len(raw)==wanted[key] and sha256(raw).hexdigest()==key)
            self.blocks[key]=raw
            self.sizes[key]=length
            pos+=length
        _check(pos==len(data))

    @classmethod
    def open(cls,path,*,base=None):
        file=Path(path)
        _check(file.is_file() and file.stat().st_size<=MAX_FILE)
        with file.open('rb') as f:
            return cls(f.read(MAX_FILE+1),base=base)

    def route(self,targets=None):
        """Return just the requested files and all transitive inputs in dependency order."""
        if targets is None:
            return list(self.order)
        wanted=set(targets)
        _check(wanted and wanted<=set(self.order))
        for name in reversed(self.order):
            if name in wanted:
                wanted.update(self.nodes[name]['needs'])
        return [s for s in self.order if s in wanted]

    def read(self,name):
        if name not in self.nodes:
            raise ValueError('Unknown KAOG node')
        return b''.join(self.blocks[k] for k in self.nodes[name]['blocks'])

    def send(self,targets=None,*,base=None,note=None):
        """Send a route, referencing only the receiver's previously verified blocks."""
        names=self.route(targets)
        return pack({k:self.read(k) for k in names},
                    needs={k:self.nodes[k]['needs'] for k in names},
                    base=base,note=self.note if note is None else note)

    def extract(self,directory,targets=None):
        names=self.route(targets)
        root=Path(directory)
        root.mkdir(parents=True,exist_ok=False)
        for name in names:
            with (root/_name(name)).open('xb') as f:
                f.write(self.read(name))
        return names

    def manifest(self):
        return dict(nodes=[self.nodes[n] for n in self.order],bytes=self.sizes,
                    file_bytes=self.file_bytes,note=self.note)

    def graph_html(self):
        data=json.dumps(self.manifest(),ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
        return Path(__file__).with_name('graph.template.html').read_text(encoding='utf-8').replace('@@GRAPH@@',data)
