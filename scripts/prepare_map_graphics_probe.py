"""Build native TIM2/DAT map candidates and guarded sprite-X patch proposal.

No image generation, screenshot editing, ISO writes, or string patches.
"""
import hashlib
import json
import struct
import math
from pathlib import Path
from extract import archive_entries
from catalog_graphic_text import decode
from inspect_font import png

ROOT=Path(__file__).resolve().parents[1]
sha=lambda d:hashlib.sha256(d).hexdigest()

def original(edition,relative):
    p=ROOT/f'extracted/{edition}/archives/ROOT'/relative;d=p.read_bytes()
    m=json.loads((ROOT/f'manifests/{edition}.json').read_text(encoding='utf-8'))
    assert sha(d)==next(x['sha256'] for x in m['archives']['ROOT'] if x['path']==relative)
    return p,d,{x['path']:x for x in archive_entries(p,p)}

def indices(d):
    w,h=struct.unpack_from('<HH',d,36);kind=d[35]
    assert kind==4
    return [[(d[64+(y*w+x)//2]>>(4*((y*w+x)%2)))&15 for x in range(w)] for y in range(h)]

def pack(d,grid):
    result=bytearray(d);w,h=struct.unpack_from('<HH',d,36)
    for y in range(h):
        for x in range(0,w,2):result[64+(y*w+x)//2]=grid[y][x]|grid[y][x+1]<<4
    assert result[:64]==d[:64] and result[64+w*h//2:]==d[64+w*h//2:]
    return bytes(result)

def prepare_map_archives(output=None,preview_directory=None):
    from map_header_graphics import labels, prepare_header
    spec=json.loads((ROOT/'translation/graphics/map-probe.json').read_text(encoding='utf-8'))
    header_text=labels()
    out=output;pre=preview_directory
    if out is not None:out.mkdir(parents=True,exist_ok=True)
    if pre is not None:pre.mkdir(parents=True,exist_ok=True)
    fp=ROOT/'extracted/jp/archives/ROOT/FONT';font=(fp/'FONTALL.DAT').read_bytes();tbl=(fp/'FONTALL.TBL').read_bytes()
    fm=json.loads((ROOT/'manifests/jp.json').read_text(encoding='utf-8'))
    for name,data in [('FONTALL.DAT',font),('FONTALL.TBL',tbl)]:
        assert sha(data)==next(x['sha256'] for x in fm['archives']['ROOT'] if x['path']=='FONT/'+name)
    header_font=(fp/'FONT_IMENU.DAT').read_bytes();header_table=(fp/'FONT_IMENU.TBL').read_bytes()
    for name,data in [('FONT_IMENU.DAT',header_font),('FONT_IMENU.TBL',header_table)]:
        assert sha(data)==next(x['sha256'] for x in fm['archives']['ROOT'] if x['path']=='FONT/'+name)
    glyph_log=[]
    def draw(grid,label,color_indices,palette=None):
        x0,y0,size=label['x'],label['y'],label['size'];advance=0
        for c in label['text']:
            index=struct.unpack_from('<H',tbl,ord(c)*2)[0];assert index!=65535
            raw=font[32+index*144:32+(index+1)*144];assert len(raw)==144
            values=[[(raw[y*6+x//4]>>(2*(x%4)))&3 for x in range(24)] for y in range(24)]
            right=max((x for y in range(24) for x in range(24) if values[y][x]),default=10)
            for yy in range(size):
                for xx in range(size):
                    # Exact area average of the original 2bpp coverage; no nearest-neighbour loss.
                    xa,xb=xx*24/size,(xx+1)*24/size;ya,yb=yy*24/size,(yy+1)*24/size
                    coverage=sum(values[sy][sx]/3 * (min(xb,sx+1)-max(xa,sx)) * (min(yb,sy+1)-max(ya,sy))
                                 for sy in range(int(ya),min(24,math.ceil(yb)))
                                 for sx in range(int(xa),min(24,math.ceil(xb)))) / ((xb-xa)*(yb-ya))
                    if coverage>0:
                        x=x0+round(advance*size/24)+xx;y=y0+yy
                        assert 0<=y<len(grid) and 0<=x<len(grid[0])
                        if palette is None:grid[y][x]=color_indices[min(2,int(coverage*3))]
                        else:
                            colors=list(struct.iter_unpack('<4B',palette));bg=colors[grid[y][x]]
                            target_a=coverage*128+(1-coverage)*bg[3]
                            target_rgb=[(1-coverage)*bg[k]*bg[3]/128 for k in range(3)]
                            grid[y][x]=min(range(len(colors)),key=lambda i:
                                sum((colors[i][k]*colors[i][3]/128-target_rgb[k])**2 for k in range(3))+
                                3*(colors[i][3]-target_a)**2)
            advance+=max(12,right+2)
        glyph_log.append(dict(**label,advance=round(advance*size/24)))
    results=[];candidates={}
    for rel in spec['archives']:
        jp_path,jp,je=original('jp',rel);_,us,ue=original('undub',rel);candidate=bytearray(jp);spans=[];members=[]
        for n in spec['members']:
            name=f'TEX/{n}.TM2';a,b=je[name],ue[name];old=jp[a['offset']:a['offset']+a['size']];donor=us[b['offset']:b['offset']+b['size']]
            info,_=decode(old)
            if n in (12521,12554):
                key='DISASTER_INFO' if n==12521 else 'TMN_NEWS'
                layout=spec['headers'][key]
                if layout['font']=='FONTALL':selected_font,selected_table=font,tbl
                elif layout['font']=='FONT_IMENU':selected_font,selected_table=header_font,header_table
                else:raise ValueError('Unknown map header font')
                new=prepare_header(old,n,header_text[key],selected_font,selected_table,layout)
            elif n==12522:
                di,_=decode(donor);assert info==di and len(old)==len(donor)
                start=64;end=start+info['image_bytes']+info['palette_bytes']
                new=old[:start]+donor[start:end]+old[end:]
            else:
                grid=indices(old)
                palette=old[64+info['image_bytes']:64+info['image_bytes']+info['palette_bytes']]
                if n==12523:
                    palette=old[64+info['image_bytes']:]
                    white=max(range(16),key=lambda i:sum(palette[i*4:i*4+3])*palette[i*4+3])
                    for district in spec['district']['slots']:
                        y0=district['slot']*50
                        text=header_text[district['label']]
                        lines=text.split(' ')
                        if len(lines)!=2:raise ValueError('District label requires two words')
                        for y in range(y0,y0+50):grid[y]=[0]*info['width']
                        for row,line in enumerate(lines):draw(grid,dict(text=line,x=district['x'],y=y0+row*24,size=24),[white]*3)
                elif n==12578:
                    grid=[[0]*32 for _ in range(48)]
                    draw(grid,dict(text='Flood',x=0,y=spec['value_glyphs']['flood_y'],size=12),None,palette)
                    draw(grid,dict(text='Snow',x=0,y=spec['value_glyphs']['snow_y'],size=12),None,palette)
                elif n==12535:
                    # Keep US values for other states; Rain uses actual game glyphs and its full19px UV slot.
                    di,_=decode(donor);assert di==info
                    grid=indices(donor);palette=donor[64+info['image_bytes']:64+info['image_bytes']+info['palette_bytes']]
                    for y in range(80,99):grid[y]=[0]*32
                    draw(grid,dict(text='Rain',x=0,y=spec['value_glyphs']['rain_y'],size=14),None,palette)
                    old_palette=old[64+info['image_bytes']:]
                else:
                    for x0,y0,x1,y1 in spec['card']['erase_rectangles']:
                        for y in range(y0,y1):
                            for x in range(x0,x1):grid[y][x]=grid[y][spec['card']['paper_sample_x']]
                    for key in ('title','damage','weather'):draw(grid,spec['card'][key],None,palette)
                    for key in ('damage','weather'):
                        draw(grid,dict(text='/',x=spec['card']['slash_x'],y=spec['card'][key]['y'],size=16),None,palette)
                new=pack(donor if n==12535 else old,grid)
                if n==12535:new=old[:64]+new[64:]
                if n==12523:
                    changed_rows=set()
                    for district in spec['district']['slots']:changed_rows.update(range(district['slot']*50,(district['slot']+1)*50))
                    for y in range(info['height']):
                        if y not in changed_rows:assert new[64+y*72:64+(y+1)*72]==old[64+y*72:64+(y+1)*72]
            assert len(new)==len(old) and new[:64]==old[:64]
            start=a['offset']+64;end=a['offset']+64+info['image_bytes']+info['palette_bytes'];spans.append((start,end))
            candidate[a['offset']:a['offset']+a['size']]=new
            if out is not None:
                tm=out/Path(rel).stem/'TEX'/f'{n}.TM2';tm.parent.mkdir(parents=True,exist_ok=True);tm.write_bytes(new)
            if pre is not None:
                info,rgb=decode(new);preview=pre/f'{Path(rel).stem}_{n}.png';png(preview,info['width'],info['height'],rgb)
            members.append(dict(member=name,offset=a['offset'],size=a['size'],image_bytes=info['image_bytes'],palette_bytes=info['palette_bytes'],source_sha256=sha(old),candidate_sha256=sha(new),header_preserved=True))
        previous=0
        for start,end in sorted(spans):assert candidate[previous:start]==jp[previous:start];previous=end
        assert candidate[previous:]==jp[previous:]
        candidates[rel]=bytes(candidate)
        if out is not None:
            target=out/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(candidate)
            assert target.read_bytes()==candidate and archive_entries(target,target)==list(je.values())
        results.append(dict(archive=rel,original_sha256=sha(jp),candidate_sha256=sha(candidate),size=len(candidate),members=members,outside_payloads_unchanged=True))
    # Separate proposal; never replace the active EN ELF with an original ELF.
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    assert sha(elf)==next(x['sha256'] for x in fm['disc'] if x['path']=='SLPS_256.06')
    positions=[(0x28ddc8,513),(0x28ddf4,513),(0x28de18,553),(0x28de44,513),(0x28de68,553),(0x28de8c,594),
               (0x28e048,521),(0x28e070,521),(0x28e088,574),(0x28e0a4,594)]
    patches=[]
    for va,old_x in positions:
        r=dict(va=hex(va),file_offset=hex(va-0xfef80),original_word=hex(0x24050000|old_x),x=old_x)
        off=int(r['file_offset'],0);w=struct.unpack_from('<I',elf,off)[0];assert w==int(r['original_word'],0)
        delta=spec['damage_first_x_delta'] if old_x==513 else spec['sprite_value_x_delta']
        x=r['x']+delta;assert x+32<=640
        patches.append(dict(**r,new_x=x,expected_hex=elf[off:off+4].hex(),replacement_hex=struct.pack('<I',(w&0xffff0000)|x).hex()))
    renderer_patches=[]
    def patch(va,new_words,expected_words=None):
        off=va-0xfef80;old=elf[off:off+4*len(new_words)]
        if expected_words is not None:assert old==struct.pack('<'+'I'*len(expected_words),*expected_words)
        renderer_patches.append(dict(va=hex(va),file_offset=hex(off),expected_hex=old.hex(),replacement_hex=struct.pack('<'+'I'*len(new_words),*new_words).hex()))
    for va in [0x28dddc,0x28de08,0x28de2c,0x28de58,0x28de7c,0x28dea0]:
        patch(va,[0x24060000|(163+spec['value_y_delta']['damage'])],[0x240600a3])
    for va in [0x28e058,0x28e080,0x28e094,0x28e0b4]:
        patch(va,[0x24060000|(191+spec['value_y_delta']['weather'])],[0x240600bf])
    patch(0x28e0f8,[0x2404001c],[0x24040024])
    patch(0x28e114,[0x2404003a,0x24050052,0x0c0cbd88,0,0x8e040004,0x0c0cbc40,0,0x08000000|(0x28e210>>2),0],
          [0x27a40020,0x0000282d,0x0c0b8aea,0x24060011,0x8e050004,0x27a40020,0x0c0b94fa,0x24060002,0x2404003a])
    report=dict(status='candidate_only_runtime_pending',revision=spec['revision'],
                source_spec_sha256=sha((ROOT/'translation/graphics/map-probe.json').read_bytes()),
                generator_sha256=sha(Path(__file__).read_bytes()),
                raster_resampling='exact area coverage of original2bpp glyphs; premultiplied RGBA nearest palette color',
                archives=results,sprite_coordinate_patches=patches,date_renderer_patches=renderer_patches,
                font_sha256=sha(font),font_table_sha256=sha(tbl),header_font_sha256=sha(header_font),header_font_table_sha256=sha(header_table),header_text=header_text,glyph_layout=glyph_log,
                iso_written=False,active_spec_changed=False,string_elements_changed=False,runtime_verified=False,
                limitations=['All nine district slots translated; readings retain project glossary status.',
                            'Rain/Flood/Snow and card use native FONTALL; remaining12535 states reuse US.',
                            'Source generator does not write ISO; final integration status belongs to build_report.'])
    if out is not None:(out/'map_graphics_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return candidates,report

def main():
    _,report=prepare_map_archives(ROOT/'build/map_graphics',ROOT/'analysis/graphics/map_probe')
    results=report['archives'];patches=report['sprite_coordinate_patches']
    print(json.dumps(dict(archives=len(results),tim2_members=sum(len(a['members']) for a in results),sprite_patch_proposals=len(patches),iso_written=False,runtime_verified=False)))

if __name__=='__main__':main()
