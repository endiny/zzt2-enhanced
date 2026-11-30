"""Read-only evidence for three opening title images; writes analysis only."""
import hashlib
import json
import struct
from pathlib import Path
from extract import archive_entries
from catalog_graphic_text import decode
from inspect_font import png

ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'analysis/graphics/opening_titles';out.mkdir(parents=True,exist_ok=True)
    report=[]
    for edition in ('jp','undub'):
        relative='AREA01/M1_00_00_I00.DAT';p=ROOT/f'extracted/{edition}/archives/ROOT'/relative;d=p.read_bytes()
        m=json.loads((ROOT/f'manifests/{edition}.json').read_text(encoding='utf-8'))
        assert hashlib.sha256(d).hexdigest()==next(r['sha256'] for r in m['archives']['ROOT'] if r['path']==relative)
        for e in archive_entries(p,p):
            if e['path'] not in ('TEX/12652.TM2','TEX/12653.TM2','TEX/12681.TM2'):continue
            raw=d[e['offset']:e['offset']+e['size']];info,pixels=decode(raw)
            target=out/f'{edition}_{Path(e["path"]).stem}.png';png(target,info['width'],info['height'],pixels)
            report.append(dict(edition=edition,source=str(p.relative_to(ROOT)),source_sha256=hashlib.sha256(d).hexdigest(),
                               **e,**info,member_sha256=hashlib.sha256(raw).hexdigest(),preview=str(target.relative_to(ROOT)),preview_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    p=ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/M1_00_00.BIN';d=p.read_bytes();base=struct.unpack_from('<I',d,8)[0]
    sprites=[]
    for off,number in [(0xe6e0,12652),(0xe700,12653),(0xe860,12681)]:
        assert struct.unpack_from('<H',d,off+2)[0]==number
        sprites.append(dict(file_offset=hex(off),va=hex(base+off),texture=number,record_hex=d[off:off+32].hex()))
    (out/'evidence.json').write_text(json.dumps(dict(resources=report,overlay=str(p.relative_to(ROOT)),overlay_sha256=hashlib.sha256(d).hexdigest(),sprite_descriptors=sprites,runtime_verified=False,timing_dispatch='not_traced'),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('6 JP/Undub images, source SHA and3JP sprite descriptor IDs verified; no game files changed.')
if __name__=='__main__':main()
