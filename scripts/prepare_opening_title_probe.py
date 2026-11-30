"""Build three consistently styled native opening TIM2 images from FONTALL.

Standard library; preserves JP TIM2 headers, archive directory and member sizes.
Never edits extracted originals, active build spec or ISO.
"""
import binascii
import hashlib
import json
import math
import struct
import zlib
from pathlib import Path
from extract import archive_entries
from inspect_font import png

ROOT=Path(__file__).resolve().parents[1]
def sha(d):return hashlib.sha256(d).hexdigest()

def write_rgba(path,w,h,rgba):
    def chunk(kind,body):return struct.pack('>I',len(body))+kind+body+struct.pack('>I',binascii.crc32(kind+body)&0xffffffff)
    scan=b''.join(b'\0'+rgba[y*w*4:(y+1)*w*4] for y in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(scan))+chunk(b'IEND',b''))

def raster(text,size,font,table):
    glyphs=[];advance=0
    for char in text:
        index=struct.unpack_from('<H',table,ord(char)*2)[0];assert index!=65535
        raw=font[32+index*144:32+(index+1)*144];assert len(raw)==144
        values=[[(raw[y*6+x//4]>>(2*(x%4)))&3 for x in range(24)] for y in range(24)]
        right=max((x for y in range(24) for x in range(24) if values[y][x]),default=10)
        glyphs.append((advance,values));advance+=max(12,right+2)
    source=[[0.0]*(advance+24) for _ in range(24)]
    for x0,values in glyphs:
        for y in range(24):
            for x in range(24):source[y][x0+x]=max(source[y][x0+x],values[y][x]/3)
    w=math.ceil(advance*size/24);result=[[0.0]*w for _ in range(size)]
    for yy in range(size):
        ya,yb=yy*24/size,(yy+1)*24/size
        for xx in range(w):
            xa,xb=xx*24/size,(xx+1)*24/size
            result[yy][xx]=sum(source[y][x]*(min(xb,x+1)-max(xa,x))*(min(yb,y+1)-max(ya,y))
                               for y in range(int(ya),min(24,math.ceil(yb)))
                               for x in range(int(xa),math.ceil(xb)))/((xb-xa)*(yb-ya))
    return result

def prepare_opening_titles(output=None,asset_directory=None):
    spec_path=ROOT/'translation/graphics/opening-title-probe.json';spec=json.loads(spec_path.read_text(encoding='utf-8'))
    manifest=json.loads((ROOT/'manifests/jp.json').read_text(encoding='utf-8'));members={r['path']:r for r in manifest['archives']['ROOT']}
    archive=ROOT/'extracted/jp/archives/ROOT'/spec['archive'];original=archive.read_bytes();assert sha(original)==members[spec['archive']]['sha256']
    entries={r['path']:r for r in archive_entries(archive,archive)}
    folder=ROOT/'extracted/jp/archives/ROOT/FONT';font=(folder/'FONTALL.DAT').read_bytes();table=(folder/'FONTALL.TBL').read_bytes()
    for name,data in [('FONTALL.DAT',font),('FONTALL.TBL',table)]:assert sha(data)==members['FONT/'+name]['sha256']
    out=output;assets=asset_directory
    if out is not None:out.mkdir(parents=True,exist_ok=True)
    if assets is not None:assets.mkdir(parents=True,exist_ok=True)
    candidate=bytearray(original);report=[];spans=[]
    for item in spec['textures']:
        entry=entries[f'TEX/{item["id"]}.TM2'];off=entry['offset'];old=original[off:off+entry['size']];w,h=struct.unpack_from('<HH',old,36)
        assert old[:8]==b'TIM2\x04\x00\x01\x00' and old[34:36]==bytes([3,4]) and struct.unpack_from('<H',old,28)[0]==48
        ib,=struct.unpack_from('<I',old,24);assert ib==w*h//2
        palette=([(0,0,0,0),(0,0,0,85)]+[(255,255,255,round(i*128/14)) for i in range(1,15)] if item['transparent'] else [(round(i*255/15),)*3+(128,) for i in range(16)])
        grid=[[0]*w for _ in range(h)];placements=[]
        for line in item['lines']:
            glyphs=raster(line['text'],item['size'],font,table);tw=len(glyphs[0]);x0=(w-tw)//2;y0=line['y'];assert x0>=0 and y0>=0 and y0+len(glyphs)+1<=h
            if item['transparent']:
                for y,row in enumerate(glyphs):
                    for x,c in enumerate(row):
                        if c>.15:grid[y0+y+1][x0+x+1]=1
            for y,row in enumerate(glyphs):
                for x,c in enumerate(row):
                    if c>0:grid[y0+y][x0+x]=(1+max(1,min(14,round(c*14)))) if item['transparent'] else max(1,min(15,round(c*15)))
            placements.append(dict(text=line['text'],x=x0,y=y0,width=tw,height=item['size']))
        image=bytes(grid[y][x]|grid[y][x+1]<<4 for y in range(h) for x in range(0,w,2))
        new=old[:64]+image+b''.join(bytes(c) for c in palette)+old[64+ib+64:]
        assert len(new)==len(old) and new[:64]==old[:64]
        if out is not None:
            tm=out/'TEX'/f'{item["id"]}.TM2';tm.parent.mkdir(exist_ok=True);tm.write_bytes(new);assert tm.read_bytes()==new
        candidate[off:off+len(new)]=new;spans.append((off+64,off+64+ib+64))
        rgba=bytearray();rgb=bytearray()
        for row in grid:
            for i in row:
                r,g,b,a=palette[i];a=min(255,a*2);rgba.extend((r,g,b,a));rgb.extend((r*a//255,g*a//255,b*a//255))
        if assets is not None:
            write_rgba(assets/f'{item["id"]}.png',w,h,rgba);png(assets/f'{item["id"]}_preview.png',w,h,rgb)
        report.append(dict(member=entry['path'],offset=off,size=len(old),image_bytes=ib,palette_bytes=64,width=w,height=h,header_preserved=True,original_sha256=sha(old),candidate_sha256=sha(new),placements=placements))
    previous=0
    for start,end in sorted(spans):assert candidate[previous:start]==original[previous:start];previous=end
    assert candidate[previous:]==original[previous:]
    if out is not None:
        target=out/Path(spec['archive']).name;target.write_bytes(candidate);assert archive_entries(target,target)==list(entries.values())
    result=dict(source=spec['archive'],original_sha256=sha(original),candidate_sha256=sha(candidate),font_sha256=sha(font),font_table_sha256=sha(table),source_spec_sha256=sha(spec_path.read_bytes()),members=report,outside_payloads_unchanged=True,iso_written=False,runtime_verified=False)
    if out is not None:(out/'opening_titles_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return bytes(candidate),result

def main():
    candidate,_=prepare_opening_titles(ROOT/'build/opening_titles',ROOT/'assets/graphics/opening_titles')
    print(json.dumps(dict(tim2_members=3,archive_bytes=len(candidate),headers_fat_sizes_preserved=True,iso_written=False,runtime_verified=False)))
if __name__=='__main__':main()
