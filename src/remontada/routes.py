"""KRT1. Bounded football review records with shot-local delta predictors."""
from struct import Struct
import zlib

_MAGIC = b'KRT1'
_REAL = Struct('<d')
_LIMIT = 32*1024*1024
_FRAMES = 50000
_PEOPLE = 250000
_MAX = 2**31-1
# Codes 0..2 are the original untagged KRT1 records. Never infer a source.
_BALL = (('missing',None),('observed',None),('interpolated',None),
         ('observed','manual'),('observed','optical'),('missing','none'),('observed','detector'))


def _check(ok):
    if not ok:
        raise ValueError('Invalid or over-limit KRT1 track stream')


def _number(x,low,high):
    _check(type(x) in (float,int) and low<=x<=high)
    return x


class _Stream:
    """One schema for writing, quantizing and reading the review projection."""
    def __init__(self,data=None):
        self.reading = data is not None
        self.data = data if self.reading else bytearray()
        self.pos = 0
        self.keys = {}
        self.ids = []
        self.last = {}

    def raw(self,value,size):
        if self.reading:
            begin = self.pos
            self.pos += size
            _check(self.pos<=len(self.data))
            return self.data[begin:self.pos]
        _check(len(self.data)+size<=_LIMIT)
        self.data.extend(value)
        return value

    def uint(self,value,maximum=_MAX):
        if self.reading:
            value = 0
            for shift in range(0,35,7):
                b = self.raw(None,1)[0]
                value |= (b&127)<<shift
                if b<128:
                    _check((not shift or b) and value<=maximum)
                    return value
            raise ValueError('Invalid KRT1 integer')
        _check(type(value)==int and 0<=value<=maximum)
        rest = value
        while rest>=128:
            self.data.append(128|(rest&127))
            rest >>= 7
        self.data.append(rest)
        _check(len(self.data)<=_LIMIT)
        return value

    def real(self,value,low,high):
        raw = None if self.reading else _REAL.pack(_number(value,low,high))
        return _number(_REAL.unpack(self.raw(raw,8))[0],low,high)

    def text(self,value):
        if self.reading:
            value = self.raw(None,self.uint(None,255)).decode('utf-8')
        else:
            _check(isinstance(value,str) and len(value)<=255)
            encoded = value.encode('utf-8')
            self.raw(encoded,self.uint(len(encoded),255))
        _check(value and value.isprintable())
        return value

    def ident(self,value):
        if not self.reading:
            _check(type(value) in (str,int))
        ref = self.uint(0 if self.reading else self.keys.get(value,0),len(self.ids))
        if ref:
            return self.ids[ref-1]
        _check(len(self.ids)<65535)
        numeric = self.uint(int(type(value)==int),1)
        key = self.uint(value) if numeric else self.text(value)
        _check(key not in self.keys and str(key).strip())
        self.ids.append(key)
        self.keys[key] = len(self.ids)
        return key

    def state(self,obj,key):
        # 0 absent, 1 explicit null, 2 present.
        return self.uint(0 if key not in obj else 1 if obj[key] is None else 2,2)

    def vector(self,source,key,scale=4,size=2):
        old = self.last.get(key,(0,)*size)
        if not self.reading:
            _check(isinstance(source,(tuple,list)) and len(source)==size)
        points = []
        for i in range(size):
            delta = 0
            if not self.reading:
                delta = round(_number(source[i],-1000000,1000000)*scale)-old[i]
            u = self.uint(2*delta if delta>=0 else -2*delta-1)
            cur = old[i]+((u>>1)^-(u&1))
            _check(abs(cur)<=1000000*scale)
            points.append(cur)
        self.last[key] = points
        return [v/scale for v in points]

    def person(self,src):
        _check(isinstance(src,dict))
        key = self.ident(src.get('id'))
        row = dict(id=key,xy=self.vector(src.get('xy'),(key,'xy')))
        fields = ('metres','box','confidence','team_confidence','team')
        flags = self.uint(sum((0 if k not in src else 1 if src[k] is None else 2)<<(2*i)
                              for i,k in enumerate(fields)),1023)
        for i,name in enumerate(fields):
            state = (flags>>(2*i))&3
            _check(state!=3)
            if state==0:
                continue
            value = src.get(name)
            if state==1:
                row[name] = None
            elif name=='metres':
                row[name] = self.vector(value,(key,name),100)
            elif name=='box':
                box = self.vector(value,(key,name),4,4)
                _check(box[0]<box[2] and box[1]<box[3])
                row[name] = box
            elif name=='team':
                _check(self.reading or value in ('A','B'))
                row[name] = ('A','B')[self.uint(int(value=='B'),1)]
            else:
                q = 0 if self.reading else round(_number(value,0,1)*1000)
                row[name] = self.uint(q,1000)/1000
        return row

    def ball(self,src):
        _check(isinstance(src,dict))
        tag = src.get('status'),src.get('source')
        _check(self.reading or tag in _BALL and ('source' not in src or tag[1] is not None))
        status,source = _BALL[self.uint(0 if self.reading else _BALL.index(tag),len(_BALL)-1)]
        if status=='missing':
            _check(src.get('xy') is None)
        xy = None if status=='missing' else self.vector(src.get('xy'),'ball')
        ball = dict(status=status,xy=xy)
        if source is not None:
            ball['source'] = source
        if self.uint(int('airborne' in src),1):
            _check(self.reading or type(src['airborne'])==bool)
            ball['airborne'] = bool(self.uint(int(src.get('airborne',False)),1))
        state = self.state(src,'uncertainty_px')
        if state:
            q = 0 if self.reading or state==1 else round(_number(src['uncertainty_px'],0,1000000)*4)
            ball['uncertainty_px'] = self.uint(q,4000000)/4 if state==2 else None
        return ball

    def focus(self,src,frames):
        _check(isinstance(src,dict))
        key = self.ident(src.get('id'))
        # Refer to existing positions rather than transmitting a second path.
        locations = {(f['shot'],f['frame']):p['xy'] for f in frames for p in f['people'] if p['id']==key}
        _check(locations and len({shot for shot,t in locations})==1)
        distance = self.real(src.get('distance_m'),0,1e12) if self.uint(int(src.get('distance_m') is not None),1) else None
        steps = self.uint(src.get('measured_steps'),len(frames))
        _check((distance is None)==(steps==0) and steps<len(locations))
        result = dict(id=key,distance_m=distance,measured_steps=steps)
        controlled = {(f['shot'],f['frame']) for f in frames if f.get('owner')==key}
        for field in ('segments','intervals'):
            records = src.get(field,[])
            _check(isinstance(records,list))
            rows = []
            expected = set(locations) if field=='segments' else controlled
            for i in range(self.uint(len(records),len(frames))):
                row = {} if self.reading else records[i]
                _check(isinstance(row,dict))
                shot,start,end = (self.uint(row.get(k)) for k in ('shot','start','end'))
                _check(start<=end and (not rows or start>rows[-1]['end']))
                item = dict(shot=shot,start=start,end=end)
                _check(end-start+1<=len(expected))
                for t in range(start,end+1):
                    _check((shot,t) in expected)
                    expected.remove((shot,t))
                if field=='segments':
                    item['xy'] = [locations[shot,t] for t in range(start,end+1)]
                else:
                    _check(self.reading or row.get('uncertain') is True)
                    item['uncertain'] = True
                rows.append(item)
            _check(not expected)
            result[field] = rows
        return result

    def report(self,src):
        _check(isinstance(src,dict))
        width,height = (self.uint(int(v) if type(v)==float and v.is_integer() else v,65535)
                        for v in (src.get('width'),src.get('height')))
        _check(width and height)
        result = dict(width=width,height=height,fps=self.real(src.get('fps'),1e-6,1e6),frames=[])
        if self.uint(int('illustrative' in src),1):
            _check(self.reading or type(src.get('illustrative'))==bool)
            result['illustrative'] = bool(self.uint(int(src.get('illustrative',False)),1))
        frames = src.get('frames',[] if self.reading else None)
        _check(isinstance(frames,list))
        previous,last_shot,total = -1,None,0
        seen = set()
        for i in range(self.uint(len(frames),_FRAMES)):
            f = {} if self.reading else frames[i]
            _check(isinstance(f,dict))
            _check(self.reading or type(f.get('frame'))==int)
            number = previous+1+self.uint(f.get('frame',0)-previous-1)
            _check(number<=_MAX)
            shot = self.uint(f.get('shot'))
            if shot!=last_shot:
                _check(shot not in seen)
                seen.add(shot)
                self.last.clear()
            previous,last_shot = number,shot
            obs = f.get('people',[] if self.reading else None)
            _check(isinstance(obs,list))
            count = self.uint(len(obs),128)
            total += count
            _check(total<=_PEOPLE)
            people = [self.person({} if self.reading else obs[j]) for j in range(count)]
            ids = {p['id'] for p in people}
            _check(len(set(map(str,ids)))==count)
            row = dict(frame=number,shot=shot,people=people)
            for key,transfer in [('ball',self.ball),('owner',self.ident),('reason',self.text)]:
                state = self.state(f,key)
                if state:
                    row[key] = transfer(f.get(key,{})) if state==2 else None
            _check(row.get('owner') is None or row['owner'] in ids)
            if row.get('owner') is not None and row.get('ball') is not None:
                _check(row['ball']['status']=='observed')
            result['frames'].append(row)
        state = self.state(src,'focus')
        if state:
            result['focus'] = self.focus(src.get('focus',{}),result['frames']) if state==2 else None
        return result


def encode_tracks(report):
    """Project onto the KRT1 review fields and pack shot-local motion deltas."""
    stream = _Stream()
    stream.report(report)
    return _MAGIC+zlib.compress(stream.data,9)


def decode_tracks(data):
    """Decode one complete, bounded KRT1 stream. No executable payloads."""
    _check(isinstance(data,(bytes,bytearray)) and len(data)<=_LIMIT+65536 and data.startswith(_MAGIC))
    source = zlib.decompressobj()
    try:
        raw = source.decompress(data[len(_MAGIC):],_LIMIT+1)
    except zlib.error as exc:
        raise ValueError('Corrupt KRT1 compression') from exc
    _check(source.eof and not source.unused_data and len(raw)<=_LIMIT)
    reader = _Stream(raw)
    result = reader.report({})
    _check(reader.pos==len(raw))
    return result
