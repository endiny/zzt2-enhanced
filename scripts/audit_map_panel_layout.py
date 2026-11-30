"""Read-only guards for JP map Damage/Weather sprite positions."""
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DELTA=0xfef80

def main():
    path=ROOT/'extracted/jp/disc/SLPS_256.06';data=path.read_bytes()
    manifest=json.loads((ROOT/'manifests/jp.json').read_text(encoding='utf-8'))
    expected=next(r['sha256'] for r in manifest['disc'] if r['path']=='SLPS_256.06')
    assert hashlib.sha256(data).hexdigest()==expected
    groups={
        'damage':[(0x28ddc8,513),(0x28ddf4,513),(0x28de18,553),(0x28de44,513),(0x28de68,553),(0x28de8c,594)],
        'weather':[(0x28e048,521),(0x28e070,521),(0x28e088,574),(0x28e0a4,594)]}
    rows=[]
    for group,positions in groups.items():
        for va,x in positions:
            word=struct.unpack_from('<I',data,va-DELTA)[0]
            assert word==0x24050000|x,hex(va)
            rows.append(dict(group=group,va=hex(va),file_offset=hex(va-DELTA),original_word=hex(word),x=x))
    sprites=[]
    for index in [3,5,11,12,13]:
        va=0x432400+20*index
        texture,u,v,w,h,*_=struct.unpack_from('<I8h',data,va-DELTA)
        assert texture==(12524 if index==3 else 12535)
        sprites.append(dict(index=index,va=hex(va),file_offset=hex(va-DELTA),texture=texture,uv=[u,v,w,h]))
    report=dict(elf_sha256=expected,coordinate_system='native game UI coordinates, not screenshot pixels',
                runtime_verified=False,game_files_written=False,positions=rows,sprites=sprites,
                notes=['Slashes are baked into12524; values are separate sprite draws.',
                       'Three-value states must be checked before choosing a common positive X delta.'])
    out=ROOT/'analysis/graphics/map_panel_layout.json'
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(position_guards=len(rows),sprite_records=len(sprites),game_files_written=False,runtime_verified=False)))

if __name__=='__main__':main()
