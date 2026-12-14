"""Optional, lossy Crowzip encoding for English status prose only.

Pass only the human-readable status field. Keep graph IDs, instructions,
commands, metrics and payloads separate from this display string.
"""
from functools import lru_cache, partial
from hashlib import sha256
from importlib.resources import files
import json
import re

# gabe-maxxing/crowzip at 69b08e31a2ec8f86507204b03f0e84d189bfcb1f.
BOOK_SHA256 = '96922dc297970384ddca7dd0c7db9c21b5c31e6f08313d49a2127f2e9404cced'


@lru_cache(maxsize=1)
def _encoder():
    from crowzip import encode
    raw = files('crowzip').joinpath('codebook.json').read_bytes()
    if sha256(raw).hexdigest()!=BOOK_SHA256:
        return None
    # Crowzip can build a missing default book by fetching tokenizers.
    # Always pass the verified, packaged book and never call that path.
    return partial(encode,book=json.loads(raw))


def crow_message(text):
    """Return original prose when encoding is unavailable or saves no UTF-8 bytes."""
    if not isinstance(text,str):
        raise TypeError('Expected an English status string')
    # This is a conservative guard for accidental structured or shell input.
    # Callers still decide which fields are prose. Keep modal qualifiers intact.
    if (' ' not in text.strip() or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 ,.!?'%:]*",text)
            or re.match(r'(?:remontada|python[0-9.]*|git|ffmpeg|ffprobe|bash|sh|pip|echo|curl)\b',text,re.I)
            or re.search(r'\b(?:should|could|would|will)\b',text,re.I)):
        return text
    try:
        encode = _encoder()
        if encode is None:
            return text
        short = encode(text)
    except (ImportError,OSError,ValueError,TypeError,KeyError):
        return text
    if not isinstance(short,str) or not short.strip() or len(short.encode())>=len(text.encode()):
        return text
    keep = r"\d+(?:\.\d+)?%?|\b(?:no|not|never|without)\b"
    if re.findall(keep,text.lower())!=re.findall(keep,short.lower()):
        return text
    return short
