"""Exact title-card TIM2 source evidence; reads originals, writes this review only."""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE=Path(__file__).parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from extract import archive_entries
from catalog_graphic_text import decode
from inspect_font import png

def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    sources=[];sprites=[]
    for edition in ('jp','undub'):
        manifest=json.loads((ROOT/f'manifests/{edition}.json').read_text(encoding='utf-8'))
        for scene,sprite_offset in [('M1_00_00',0xe6c0),('M1_01_00',0x9d510)]:
            archive_rel=f'AREA01/{scene}_I00.DAT';path=ROOT/f'extracted/{edition}/archives/ROOT'/archive_rel
            archive=path.read_bytes();locked=next(r for r in manifest['archives']['ROOT'] if r['path']==archive_rel)
            assert sha(archive)==locked['sha256']
            member=next(r for r in archive_entries(path,path) if r['path']=='TEX/12651.TM2')
            raw=archive[member['offset']:member['offset']+member['size']]
            info,pixels=decode(raw);w,h=struct.unpack_from('<HH',raw,36);ib=struct.unpack_from('<I',raw,24)[0];pb=struct.unpack_from('<I',raw,20)[0]
            target=HERE/f'{edition}_{scene}_12651.png';png(target,w,h,pixels)
            palette=raw[64+ib:64+ib+pb]
            source=dict(edition=edition,archive=archive_rel,archive_sha256=sha(archive),member=member,
                member_sha256=sha(raw),header_hex=raw[:64].hex(),palette_hex=palette.hex(),
                dimensions=[w,h],image_type=raw[35],palette_type=raw[34],image_bytes=ib,palette_bytes=pb,
                preview=target.name,preview_sha256=sha(target.read_bytes()),pixel_decode_info=info)
            if edition=='jp':
                palette_rows=list(struct.iter_unpack('<4B',palette));source['palette_RGBA_PS2']=palette_rows
                assert (w,h,raw[35],pb)==(370,224,4,64) and palette_rows[0]==(0,0,0,0)
                bands=[]
                for role,y0,y1 in [('main_title',0,65),('subtitle',65,104),('occupation',185,224)]:
                    crop=b''.join(pixels[y*w*3:(y+1)*w*3] for y in range(y0,y1))
                    crop_path=HERE/f'{edition}_{scene}_{role}.png';png(crop_path,w,y1-y0,crop)
                    hits=[]
                    for y in range(y0,y1):
                        for x in range(w):
                            nibble=raw[64+y*w//2+x//2]>>(4*(x&1))&15
                            r,g,b,a=palette_rows[nibble]
                            if a>=32 and max(r,g,b)>=128:hits.append((x,y))
                    box=[min(x for x,y in hits),min(y for x,y in hits),max(x for x,y in hits)+1,max(y for x,y in hits)+1]
                    bands.append(dict(role=role,source_band=[0,y0,w,y1],white_ink_bbox_exclusive=box,preview=crop_path.name))
                source['three_label_bands']=bands
            sources.append(source)
            overlay_path=ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{scene}.BIN'
            overlay=overlay_path.read_bytes();base=struct.unpack_from('<I',overlay,8)[0]
            descriptor=overlay[sprite_offset:sprite_offset+32]
            assert struct.unpack_from('<HH',descriptor)==(1,12651)
            shorts=struct.unpack_from('<8H',descriptor)
            assert shorts[3:7]==(0,0,370,104 if scene=='M1_00_00' else 224)
            sprites.append(dict(edition=edition,overlay=scene+'.BIN',overlay_sha256=sha(overlay),load_base=base,
                descriptor_file_offset=sprite_offset,descriptor_VA=base+sprite_offset,descriptor_hex=descriptor.hex(),
                raw_u16=list(shorts),sprite_local_id=1,texture_id=12651,UVWH=list(shorts[3:7]),
                scale_words=list(struct.unpack_from('<2f',descriptor,20)),color_RGBA=list(descriptor[28:32]),
                direct_constant_consumer='not_resolved_in_this_bounded_pass'))
    jp=[r for r in sources if r['edition']=='jp'];us=[r for r in sources if r['edition']=='undub']
    assert jp[0]['member_sha256']==jp[1]['member_sha256']
    result=dict(status='exact_source_localized_not_integrated',runtime_verified=False,ISO_written=False,
        screenshot='C:/Users/Endiny/AppData/Local/Temp/codex-clipboard-21adde51-e2b8-45a1-85b8-5cd336bc8902.png',
        source_labels=dict(main_title='絶体絶命都市２',subtitle='－凍てついた記憶たち－',occupation='アルバイト学生（男性・22才）'),
        sources=sources,sprite_descriptors=sprites,
        proposal=dict(member='TEX/12651.TM2',archives=[r['archive'] for r in jp],
            renderer='Reuse prepare_opening_title_probe.raster with original FONTALL; new dedicated bounded spec/transparent palette.',
            preserve=['JP64-byte TIM2 headers','member/archive size and FAT','original sprite/crop/scale/color','upper labels withinY0..104','occupation withinY185..224'],
            reject_full_US_donor=True,reason='US has376x224/8bpp/256palette and RAWDANGER/Waiter localization differing from JP.'),
        limits=['Pixel source and original descriptor match found; no full scene-consumer or timer execution trace.',
            'Observed screenshot matches whole JP12651 atlas; M1_01 descriptor includes all224rows, M1_00 crops upper104rows.',
            'No English title/occupation wording committed here; profile author/coordinator decide faithful fitting text.',
            'Existing three-card opening helper only handles one archive and one size per item; extend narrowly for two archives/mixed line sizes if needed.'])
    (HERE/'evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(sources=len(sources),sprites=len(sprites),JP_duplicate_member=True,JP_dimensions=jp[0]['dimensions'],US_dimensions=us[0]['dimensions'],US_member_bytes=us[0]['member']['size'])))

if __name__=='__main__':main()
