"""Apply guarded menu rasters and epilogue header display to a supplied state."""
import copy
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path
import en_catalog as catalog
from extract import archive_entries
from imenu_spacing_patch import Assembler
from patch_map_savestate import patch_texture
from prepare_epilogue_menus import prepare, apply_format

ROOT=catalog.ROOT
SCRATCH=0x1FE0000


def slot_helper(address):
    a=Assembler();a.at(address)
    a.address(12,'names');a.i(9,13,0,6)
    a.label('find');a.i(35,14,12,0);a.i(35,15,6,0)
    a.branch(5,14,15,'next');a.emit(0)
    a.i(35,14,12,4);a.i(35,15,6,4)
    a.branch(5,14,15,'next');a.emit(0)
    a.i(35,6,12,8);a.branch(4,0,0,'print');a.emit(0)
    a.label('next');a.i(9,12,12,12);a.i(9,13,13,-1)
    a.branch(5,13,0,'find');a.emit(0)
    a.label('print');a.jump(0x2e47b0);a.emit(0)
    pairs=[('篠原','Shinohara'),('佐伯','Saeki'),('柘植','Tsuge'),('西崎','Nishizaki'),('白衣の男','Man in White'),('男性','Man')]
    a.label('names')
    # Precompute string addresses after the fixed six12-byte records.
    cursor=a.pc+72
    for jp,en in pairs:
        raw=jp.encode('cp932').ljust(8,b'\0')
        a.emit(struct.unpack_from('<I',raw,0)[0]);a.emit(struct.unpack_from('<I',raw,4)[0]);a.emit(cursor)
        cursor+=(len(en)+1+3)//4*4
    for _,en in pairs:
        raw=(en.encode()+b'\0');raw+=b'\0'*((-len(raw))%4)
        for i in range(0,len(raw),4):a.emit(struct.unpack_from('<I',raw,i)[0])
    a.resolve()
    return b''.join(struct.pack('<I',a.blocks[p]) for p in sorted(a.blocks))


def patch(source,output):
    source_sha=catalog.sha(source.read_bytes())
    candidates,_=prepare()
    with zipfile.ZipFile(source) as z:
        before_ee,before_gs=z.read('eeMemory.bin'),z.read('GS.bin')
        ee,gs=bytearray(before_ee),bytearray(before_gs)
        path=ROOT/'extracted/jp/archives/ROOT/EPIREAD/EPIREAD.DAT'
        old_archive=path.read_bytes();entries={r['path']:r for r in archive_entries(path,path)}
        textures=[]
        for n in (17305,17600,17609):
            e=entries[f'TEX/{n}.TM2'];at,size=e['offset'],e['size']
            old,new=old_archive[at:at+size],candidates['EPIREAD/EPIREAD.DAT'][at:at+size]
            try:
                detail=patch_texture(ee,gs,old,new,pages=(struct.unpack_from('<H',old,36)[0]+127)//128)
            except ValueError as error:
                if str(error)!='Expected one exact GS texture, found []':
                    raise ValueError(f'{n}: {error}') from error
                # The saved success modal does not draw a Yes/No selection.
                # Its future texture upload must read the modified EE copy.
                hits=[];start=0
                while (start:=ee.find(old,start))>=0:
                    hits.append(start);ee[start:start+len(new)]=new;start+=len(old)
                if not hits:raise ValueError('Menu texture absent from EE')
                w,h=struct.unpack_from('<HH',old,36)
                detail=dict(width=w,height=h,bits=4 if old[35]==4 else 8,ee_addresses=list(map(hex,hits)),gs_file_base=None,pages_per_row=(w+127)//128,gs_resident=False)
                if n==17600:
                    from patch_map_savestate import pixel_address
                    # Supplied state:1024-wide PSMT8 cache, top-left320x64
                    # reused by the success modal. Never write that reused area.
                    base=425+0x357c00;pages=8;missing=0
                    for y in range(h):
                        for x in range(w):
                            at=base+pixel_address(x,y,8,pages)
                            expected=old[64+y*w+x]
                            if x<320 and y<64:
                                missing+=gs[at]!=expected
                                continue
                            if gs[at]!=expected:raise ValueError('Unexpected background cache outside the modal reuse region')
                            gs[at]=new[64+y*w+x]
                    if missing!=8733:raise ValueError('Unexpected modal cache reuse fingerprint')
                    detail.update(gs_file_base=hex(base),pages_per_row=pages,gs_resident='partial',excluded_gs_rect=[0,0,320,64],header_requires_texture_reupload=True)
            textures.append(dict(member=e['path'],**detail))
        # Apply only the fixed format string, without replacing resident RAM.
        elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        _,formats=apply_format(elf)
        code=[]
        def write(at,old,new,label):
            if len(old)!=len(new) or bytes(ee[at:at+len(old)])!=old:raise ValueError('State source guard differs: '+label)
            ee[at:at+len(new)]=new
            code.append(dict(id=label,address=hex(at),size=len(new),old_sha256=catalog.sha(old),new_sha256=catalog.sha(new)))
        for p in formats:
            write(p['offset']+0xfef80,bytes.fromhex(p['old_hex']),bytes.fromhex(p['new_hex']),p['id'])
        old_suffix=b"'s epilogue data.\0"
        _,_,rows=catalog.load()
        suffix=next(row.msgstr for row in rows.values() if row.msgid=='のエピローグデータです').encode()+b'\0'
        if before_ee.count(old_suffix)!=1:raise ValueError('Epilogue suffix source is ambiguous')
        write(before_ee.index(old_suffix),old_suffix,suffix,'epilogue_slot_suffix')
        helper=slot_helper(SCRATCH)
        write(SCRATCH,bytes(len(helper)),helper,'epilogue_slot_display_helper')
        write(0x34bf88,struct.pack('<I',0x0c0b91ec),struct.pack('<I',0x0c000000|SCRATCH>>2),'epilogue_slot_display_call')
        # Execute the exact temporary helper and verify all date arguments.
        sys.path.insert(0,str(ROOT/'tests'))
        from news_mips import Machine,DELTA
        m=Machine(bytes(ee)[DELTA:]);observed=[]
        m.hooks[0x2e47b0]=lambda m:observed.append((m.string(m.r[6]),tuple(m.r[4:12])))
        m.r[4:12]=[0x1fd0000,0x48a6d0,0x714be4,26,12,1,15,19]
        sp=m.r[29];m.run(SCRATCH-DELTA)
        assert observed[0][0]==b'Shinohara'
        assert observed[0][1][3:]==(26,12,1,15,19) and m.r[29]==sp
        allowed_ee=set();allowed_gs=set()
        from patch_map_savestate import pixel_address
        for t in textures:
            w,h,bits=t['width'],t['height'],t['bits']
            for address in t['ee_addresses']:
                at=int(address,16)+64;allowed_ee.update(range(at,at+w*h*bits//8))
            if t['gs_file_base'] is not None:
                base=int(t['gs_file_base'],16)
                allowed_gs.update(base+pixel_address(x,y,bits,t['pages_per_row'])//(1 if bits==8 else 2) for y in range(h) for x in range(w))
        for p in code:allowed_ee.update(range(int(p['address'],16),int(p['address'],16)+p['size']))
        assert all(i in allowed_ee for i,(a,b) in enumerate(zip(before_ee,ee)) if a!=b)
        assert all(i in allowed_gs for i,(a,b) in enumerate(zip(before_gs,gs)) if a!=b)
        with zipfile.ZipFile(output,'w') as out:
            out.comment=z.comment
            for info in z.infolist():out.writestr(copy.copy(info),ee if info.filename=='eeMemory.bin' else gs if info.filename=='GS.bin' else z.read(info))
        with zipfile.ZipFile(output) as out:
            assert out.testzip() is None
            for n in z.namelist():assert out.read(n)==(ee if n=='eeMemory.bin' else gs if n=='GS.bin' else z.read(n))
    assert catalog.sha(source.read_bytes())==source_sha
    report=dict(source=str(source),output=str(output),source_sha256=source_sha,output_sha256=catalog.sha(output.read_bytes()),textures=textures,code=code,native_header_helper_checked=True,other_zip_members_unchanged=True,screenshot_unchanged=True,zip_crc_verified=True,runtime_verified=False)
    return report


if __name__=='__main__':
    source,output=map(Path,sys.argv[1:])
    if source.resolve()==output.resolve():raise ValueError('Prepare separate output before replacing state')
    report=patch(source,output)
    catalog.dump(output.with_suffix('.json'),report)
    print(json.dumps(report,ensure_ascii=False))
