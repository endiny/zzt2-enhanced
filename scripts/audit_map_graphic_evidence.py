"""Verify static map evidence and curated graphics registry; never patch game data."""
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'analysis/graphics'
DELTA=0xfef80

def sha(d): return hashlib.sha256(d).hexdigest()

def main():
    p=ROOT/'extracted/jp/disc/SLPS_256.06';d=p.read_bytes()
    m=json.loads((ROOT/'manifests/jp.json').read_text(encoding='utf-8'))
    assert sha(d)==next(r['sha256'] for r in m['disc'] if r['path']=='SLPS_256.06')
    word=lambda va:struct.unpack_from('<I',d,va-DELTA)[0]
    text=lambda va:d[va-DELTA:d.index(0,va-DELTA)].decode('cp932')
    guards={0x28e140:0x0c0cbc40,0x28e178:0x0c0cbc40,0x28e1d0:0x0c0cbc40,
            0x28e208:0x0c0cbc40,0x28e25c:0x0c0cbc40,0x28e250:0x8c455584,
            0x28e328:0x0c0cbc40,0x28e32c:0x8e440004,
            0x28e4e8:0x0c07b218,0x28e504:0x0c0cbc40,
            0x28ffd8:0x3c020043,0x28ffdc:0x24425db0,0x290008:0x8c420000}
    for va,w in guards.items():assert word(va)==w,hex(va)
    assert text(word(0x433e84))=='パーティー会場　付近'
    assert text(word(0x435584))==' 現在'
    dates=[dict(table_va=hex(0x436540+i*4),record_va=hex(word(0x436540+i*4)),
                string_va=hex(word(word(0x436540+i*4)+4)),text=text(word(word(0x436540+i*4)+4))) for i in range(4)]
    locations=[]
    for i in range(21):
        record=word(0x4322a0+i*4);string_record=word(record);string_va=word(string_record+4)
        locations.append(dict(index=i,record_va=hex(record),string_record_va=hex(string_record),
                              pointer_file_offset=hex(string_record+4-DELTA),string_file_offset=hex(string_va-DELTA),
                              text=text(string_va),record_bytes=d[record-DELTA:record-DELTA+24].hex()))
    resource_report=json.loads((OUT/'resources.json').read_text(encoding='utf-8'))
    resources=resource_report['resources']
    registry=json.loads((ROOT/'translation/graphics/inventory.json').read_text(encoding='utf-8'))
    checks=[]
    for asset in registry['assets']:
        matches=[r for r in resources if r['edition']=='jp' and r['member']==asset['member'] and
                 any(r['source'].endswith(s) for s in asset['sources'])]
        assert matches,asset['id']
        for r in matches:
            if 'preview'in r:assert sha((ROOT/r['preview']).read_bytes())==r['preview_sha256']
        checks.append(dict(id=asset['id'],occurrences=len(matches),member_hashes=sorted(set(r['sha256'] for r in matches))))
    result=dict(elf_sha256=sha(d),runtime_verified=False,
                instructions=[dict(va=hex(va),file_offset=hex(va-DELTA),word=hex(w)) for va,w in guards.items()],
                dates=dates,locations=locations,current_label=dict(va=hex(word(0x435584)),file_offset=hex(word(0x435584)-DELTA),text=text(word(0x435584))),
                registry_checks=checks,resources=len(resources),previews=sum('preview'in r for r in resources),decode_errors=sum('decode_error'in r for r in resources))
    (OUT/'map_evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(guarded_instructions=len(guards),locations=len(locations),dates=len(dates),registry_assets=len(checks),runtime_verified=False)))

if __name__=='__main__':main()
