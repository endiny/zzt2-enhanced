"""Read-only, bounded TIM2 inventory; outputs only analysis/graphics (stdlib)."""
import hashlib
import json
import struct
from pathlib import Path
from extract import archive_entries
from inspect_font import png

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'analysis/graphics'
GROUPS = ('ATLAS', 'TTBL', 'NAVI', 'IMENU', 'COMPASSMENU', 'OPTION', 'GAMERESULT')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def decode(d):
    if d[:8] != b'TIM2\x04\x00\x01\x00':
        raise ValueError('unsupported TIM2 signature/count')
    total, cb, ib = struct.unpack_from('<III', d, 16)
    hb, colors = struct.unpack_from('<HH', d, 28)
    w, h = struct.unpack_from('<HH', d, 36)
    ct, kind = d[34:36]
    start = 16 + hb
    assert start + ib + cb <= len(d) and 16 + total <= len(d)
    assert kind in (3, 4, 5) and (ct & 127) in (0, 1, 3)
    expected = (w*h*{3:8, 4:1, 5:2}[kind]+1)//2
    assert expected <= ib <= (expected+15)//16*16
    pixels = bytearray()
    for pos in range(w*h):
        if kind == 3:
            r,g,b,a = d[start+pos*4:start+pos*4+4]
        else:
            index = (d[start+pos//2] >> (4*(pos%2))) & 15 if kind == 4 else d[start+pos]
            if kind == 5 and not (ct & 128):
                index = (index & ~24) | ((index & 8)<<1) | ((index & 16)>>1)
            assert index < colors
            p = start+ib+index*(2 if (ct & 127) == 1 else 4)
            if (ct & 127) == 1:
                v = struct.unpack_from('<H',d,p)[0]
                r,g,b = (((v>>s)&31)*255//31 for s in (0,5,10))
                a = 128 if v & 0x8000 else 0
            else:
                r,g,b,a = d[p:p+4]
        a = min(255,a*2)
        pixels.extend(c*a//255+35*(255-a)//255 for c in (r,g,b))
    return dict(width=w,height=h,image_type=kind,palette_type=ct,colors=colors,
                image_offset=start,image_bytes=ib,palette_offset=start+ib,palette_bytes=cb), pixels

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for edition in ('jp','undub'):
        base=ROOT/f'extracted/{edition}/archives/ROOT'
        manifest=json.loads((ROOT/f'manifests/{edition}.json').read_text(encoding='utf-8'))
        expected={r['path']:r for r in manifest['archives']['ROOT']}
        root_iso_offset=next(r['offset'] for r in manifest['disc'] if r['path']=='ROOT.DAT')
        sources=[]
        for group in GROUPS:
            sources.extend(sorted((base/group).glob('*.DAT')))
        sources.extend(sorted((base/'TEX').glob('*.TM2')))
        # All six player files are indexed, but duplicate previews are suppressed.
        for path in sources:
            rel=path.relative_to(base).as_posix(); data=path.read_bytes()
            assert sha(data)==expected[rel]['sha256'],rel
            members=archive_entries(path,path) if data[:4]==b'FAT ' else [dict(path=path.name,offset=0,size=len(data))]
            for entry in members:
                if not entry['path'].upper().endswith('.TM2'): continue
                d=data[entry['offset']:entry['offset']+entry['size']]
                key=f"{edition}_{rel.replace('/','_').replace('.','_')}_{Path(entry['path']).stem}"
                row=dict(edition=edition,source=f'extracted/{edition}/archives/ROOT/{rel}',
                         source_sha256=sha(data),member=entry['path'],offset=entry['offset'],size=len(d),sha256=sha(d))
                row['root_dat_offset']=expected[rel]['offset']+entry['offset']
                row['original_iso_offset']=root_iso_offset+row['root_dat_offset']
                try:
                    info,pixels=decode(d); row.update(info)
                    if not (rel.startswith('IMENU/IMENU_PL') and 'PL01' not in rel):
                        target=OUT/(key+'.png');png(target,info['width'],info['height'],pixels)
                        row.update(preview=target.relative_to(ROOT).as_posix(),preview_sha256=sha(target.read_bytes()))
                except (ValueError,AssertionError,IndexError,struct.error) as e:
                    row['decode_error']=str(e) or type(e).__name__
                rows.append(row)
    (OUT/'resources.json').write_text(json.dumps(dict(scope=list(GROUPS)+['TEX'],runtime_verified=False,resources=rows),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(resources=len(rows),previews=sum('preview' in r for r in rows),errors=sum('decode_error'in r for r in rows))))

if __name__=='__main__': main()
