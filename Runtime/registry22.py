"""All semantic pixel tables are loaded from a pinned release artifact. No overrides."""
from pathlib import Path
import json,hashlib
from types import MappingProxyType

PIN='10655eab8dfa5b15b294a5d9a3a998df68e26bca4664eab5140bb038d87b8afb'
def read():
    path=Path(__file__).with_name('fixed_registry_v1.json')
    with path.open('rb') as src:
        wire=src.read(100001)
    if len(wire)>100000 or hashlib.sha256(wire).hexdigest()!=PIN:
        raise ValueError('固定词库内容已改变，请恢复原版词库。无法使用不同版本代替。')
    data=json.loads(wire)
    return (tuple(map(tuple,data['atoms'])),tuple(data['words']),
            MappingProxyType({k:int(v,16) for k,v in data['controls'].items()}))
ATOMS,WORDS,CONTROLS=read()
