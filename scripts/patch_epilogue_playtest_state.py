"""Patch the supplied epilogue state using locked previous raster hashes.

Previous hashes were checked against the pre-fix ISO. Other ZIP members,
including the thumbnail, are retained. Nonresident textures await EE upload.
"""
import copy
import argparse
import struct
import zipfile
from pathlib import Path
import en_catalog as catalog
from extract import archive_entries
from prepare_epilogue_menus import prepare
from patch_map_savestate import patch_texture,pixel_address
import result_value_layout

ROOT=catalog.ROOT
PREVIOUS={
    'TEX/17001.TM2':'4b3e9b1ce272113357d2dc50a926aa2d7256a0b63bafe7719ea7f32f864ea5af',
    'TEX/29850.TM2':'25af4b579d27938760ffa0c039530f179e4f6e4dfdaaf1ccceb76539a7a385a2',
    'TEX/29852.TM2':'4003db28556aff67dc5bdc55fe83a3550f2054843e91830c1bd48dc507a90275'}

def patch(source,output):
    if source.resolve()==output.resolve():raise ValueError('Use a distinct output')
    candidates,_=prepare()
    textures=[];allowed_ee=set();allowed_gs=set()
    with zipfile.ZipFile(source) as z:
        before_ee,before_gs=z.read('eeMemory.bin'),z.read('GS.bin')
        ee,gs=bytearray(before_ee),bytearray(before_gs)
        for rel,member in [('AREA01/M1_05_00_I01.DAT','TEX/17001.TM2'),
                           ('GAMERESULT/GAMERESULT.DAT','TEX/29850.TM2'),
                           ('GAMERESULT/GAMERESULT.DAT','TEX/29852.TM2')]:
            p=ROOT/'extracted/jp/archives/ROOT'/rel
            entry=next(e for e in archive_entries(p,p) if e['path']==member)
            offset=entry['offset'];size=entry['size']
            native=p.read_bytes()[offset:offset+size];old=None;start=0
            while (start:=ee.find(native[:64],start))>=0:
                raw=bytes(ee[start:start+size])
                if catalog.sha(raw)==PREVIOUS[member]:
                    if old is not None:raise ValueError('Ambiguous previous raster')
                    old=raw
                start+=64
            if old is None:raise ValueError('Locked previous raster missing: '+member)
            new=candidates[rel][offset:offset+size]
            if old[:64]!=new[:64] or old[64+struct.unpack_from('<I',old,24)[0]:]!=new[64+struct.unpack_from('<I',new,24)[0]:]:
                raise ValueError('Previous raster header/palette differs')
            hits=[];at=0
            while (at:=ee.find(old,at))>=0:hits.append(at);at+=size
            if len(hits)!=1:raise ValueError('Expected one locked previous raster in EE: '+member)
            try:
                detail=None
                for pages in dict.fromkeys(((struct.unpack_from('<H',old,36)[0]+127)//128,8)):
                    try:
                        detail=patch_texture(ee,gs,old,new,pages=pages);break
                    except ValueError as error:
                        if str(error)!='Expected one exact GS texture, found []':raise
                if detail is None:raise ValueError('Expected one exact GS texture, found []')
            except ValueError as error:
                if str(error)!='Expected one exact GS texture, found []':raise
                ee[hits[0]:hits[0]+size]=new
                detail=dict(gs_resident=False,ee_addresses=list(map(hex,hits)),texture_reupload_required=True)
            allowed_ee.update(range(hits[0]+64,hits[0]+64+struct.unpack_from('<I',old,24)[0]))
            if 'gs_file_base' in detail:
                base=int(detail['gs_file_base'],16);w,h=struct.unpack_from('<HH',old,36)
                bits=detail['bits'];pages=detail['pages_per_row']
                allowed_gs.update(base+pixel_address(x,y,bits,pages)//(1 if bits==8 else 2)
                                  for y in range(h) for x in range(w))
            textures.append(dict(member=member,old_sha256=catalog.sha(old),new_sha256=catalog.sha(new),**detail))
        overlay_path=ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/GAMERESULT.BIN'
        size=overlay_path.stat().st_size;base=result_value_layout.BASE
        modified,changes=result_value_layout.apply(bytes(ee[base:base+size]))
        for change in changes:
            at=base+change['offset'];n=change['capacity'];ee[at:at+n]=modified[change['offset']:change['offset']+n]
            allowed_ee.update(range(at,at+n))
        if any(i not in allowed_ee for i,(a,b) in enumerate(zip(before_ee,ee)) if a!=b):raise ValueError('EE change outside approved regions')
        if any(i not in allowed_gs for i,(a,b) in enumerate(zip(before_gs,gs)) if a!=b):raise ValueError('GS change outside approved regions')
        with zipfile.ZipFile(output,'w') as dest:
            for info in z.infolist():
                data=bytes(ee) if info.filename=='eeMemory.bin' else bytes(gs) if info.filename=='GS.bin' else z.read(info.filename)
                dest.writestr(copy.copy(info),data)
    with zipfile.ZipFile(source) as a,zipfile.ZipFile(output) as b:
        if b.testzip():raise ValueError('Invalid ZIP CRC')
        for name in a.namelist():
            if name not in ('eeMemory.bin','GS.bin') and a.read(name)!=b.read(name):raise ValueError('Other ZIP member changed')
    return dict(source_sha256=catalog.sha(source.read_bytes()),output_sha256=catalog.sha(output.read_bytes()),
                textures=textures,helper_address=hex(result_value_layout.LOCAL_HELPER),overlay_patches=changes,other_zip_members_unchanged=True,
                runtime_verified=False)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'build/epilogue.p2s')
    parser.add_argument('--output',type=Path,default=ROOT/'build/epilogue-fixed.p2s')
    args=parser.parse_args();source=args.input;output=args.output
    report=patch(source,output);catalog.dump(ROOT/'build/epilogue_patch_report.json',report)
    print(dict(output=str(output),sha256=report['output_sha256'],textures=len(report['textures'])))
