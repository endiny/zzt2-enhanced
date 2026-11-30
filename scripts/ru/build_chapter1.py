"""Build an isolated, guarded RU text-bank trial from immutable JP resources."""
import argparse,collections,json,struct
from pathlib import Path
from build_font_probe import ROOT,load,sha,dump,ru_records,runtime_dat
from extract import digest_file,iso_entries
from font_runtime_patch import apply_patch
from choice_support_patch import apply_choice_color_patch
from resident_text_bank import build_bank,extend_elf,BANK_VA,DELTA,align
from chapter1_runtime import name_pairs,append_helpers,patch_calls
from prepare_russian_chapter1 import validate_text
from ru_layout import wrap,document,LayoutError,measure
from prepare_inventory_menu_buttons import prepare_archives as prepare_menu_archives


def compile_entries(metrics):
    frozen=load('translation/ru/chapter1_source_records.json')
    assert sha((ROOT/'translation/ru/chapter1_sources.json').read_bytes())==frozen['source_catalog_sha256']
    texts={r['id']:r for r in ru_records()};choices=load('translation/ru/chapter1_choice_sources.json')
    choice_refs={(f['file'],o['pointer_offset']) for f in choices['files'] for call in f['resolved'] for o in call['options']}
    grouped={}
    for source in frozen['entries']:
        # Window ownership outranks a generic alias's source-card category.
        # MCMENU duplicates used to overwrite memory_card with unmarked,
        # silently applying the unrelated two-row budget to boot messages.
        if source['file']=='MCMENU.BIN':source=dict(source,kind='memory_card')
        key=(source['file'],tuple(source['pointer_offsets']))
        if key in grouped:
            entry=grouped[key]
            assert entry['expected_jp']==source['expected_jp'] and entry['offset']==source['offset']
            assert texts[entry['ru_source_ids'][0]]['target_ru']==texts[source['ru_source_id']]['target_ru'],'RU aliases disagree'
            entry['ru_source_ids'].append(source['ru_source_id'])
        else:grouped[key]=dict(source,ru_source_ids=[source['ru_source_id']])
    entries=[];held=[]
    for e in grouped.values():
        r=texts[e['ru_source_ids'][0]];text=r['target_ru'];kind=e['kind']
        is_choice=any((e['file'],p) in choice_refs for p in e['pointer_offsets'])
        try:
            if any(i in (1888,1889) for i in e['ru_source_ids']):raise LayoutError('memory_card_semantics_pending_review')
            if kind=='document':target=document(text,metrics);profile='document_384_5rows_400bytes'
            elif is_choice:target=wrap(text,metrics,528,6,69);profile='choice_528_6rows_69bytes'
            elif kind=='message':target=wrap(text,metrics,528,2,79);profile='subtitle_528_2rows_79bytes'
            elif kind=='memory_card':target=wrap(text,metrics,396,7,79,preserve_paragraphs=True);profile='memory_card_396_7rows'
            elif kind in ('news_body','body','river_alert','river_breach','emergency_evacuation'):target=wrap(text,metrics,600,3,79,step=21);profile='news_600_3rows_step21'
            elif kind in ('news_header','header'):target=wrap(text,metrics,600,1,79,step=21);profile='news_header_600_step21'
            else:
                rows=1 if kind=='item_name' else 2
                target=wrap(text,metrics,384 if kind.startswith(('item_','inventory_')) else 528,rows,79)
                profile='conservative_1row' if rows==1 else 'conservative_2rows'
            validate_text(e['expected_jp'],target)
            entries.append(dict(e,target_ru=target,layout_profile=profile,is_choice=is_choice,semantic_shortening=False))
        except LayoutError as exc:
            if kind=='message':raise LayoutError(f"Subtitle requires placement before build: {e['file']} {e['id']}: {exc}") from exc
            held.append(dict(e,target_ru=text,reason=str(exc)))
    # Confirm each resolved choice group has a conservative vertical budget.
    included={(e['file'],p):e for e in entries for p in e['pointer_offsets']}
    for f in choices['files']:
        for call in f['resolved']:
            rows=sum(included.get((f['file'],o['pointer_offset']),{}).get('target_ru',o['jp']).count('\n')+1 for o in call['options'])
            if rows>12:raise LayoutError(('choice group height',f['file'],call['call_offset'],rows))
    return entries,held,choices


def prepare():
    manifest=load('manifests/jp.json');disc={e['path']:e for e in manifest['disc']};members={e['path']:e for e in manifest['archives']['ROOT']}
    paths={Path(p).name:p for p in members};font=load('build/ru/cyrillic-font/report.json')
    entries,held,choices=compile_entries(font['proposed_compact_metrics'])
    original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();assert sha(original)==disc['SLPS_256.06']['sha256']
    elf,engine=apply_patch(original,font);elf,_=apply_choice_color_patch(elf)
    names=load('translation/ru/character_name_sources.json')
    for item in names:
        jp=item['jp'];table=jp['table_offset']
        assert struct.unpack_from('<II',original,table)==(jp['flags'],jp['id'])
        for field,offset in zip(('display','surname','given'),jp['string_offsets']):
            raw=jp[field].encode('cp932')+b'\0';assert original[offset:offset+len(raw)]==raw
        assert list(struct.unpack_from('<3I',original,table+8))==[v+DELTA for v in jp['string_offsets']]
    pairs=name_pairs(names,load('translation/ru/glossary.json')['names'])
    extra=[{'target_ru':target} for source,target in pairs]
    bank,addresses=build_bank(entries+extra)
    bank,helpers=append_helpers(bank,addresses,pairs,original,engine)
    elf=patch_calls(elf,original,helpers,engine)
    source={'SLPS_256.06':original};modified={'SLPS_256.06':bytearray(elf)};written={}
    for e in entries:
        file=e['file'];path=paths.get(file)
        if file not in source:
            source[file]=(ROOT/'extracted/jp/archives/ROOT'/path).read_bytes()
            assert sha(source[file])==members[path]['sha256']
            modified[file]=bytearray(source[file])
        raw=source[file];base=DELTA if file=='SLPS_256.06' else struct.unpack_from('<I',raw,8)[0]
        offset=e['offset'];expected=e['expected_jp'].encode('cp932')+b'\0'
        assert raw[offset:offset+len(expected)]==expected,(file,e['id'],'JP text')
        address=addresses[e['target_ru'].encode('cp932')];e['new_address']=address
        for ref in e['pointer_offsets']:
            assert ref%4==0 and struct.unpack_from('<I',raw,ref)[0]==base+offset,(file,e['id'],ref,'JP pointer')
            if (file,ref) in written:assert written[file,ref]==address
            written[file,ref]=address
            assert modified[file][ref:ref+4]==raw[ref:ref+4],'Text pointer overlaps engine patch'
            struct.pack_into('<I',modified[file],ref,address)
    # All original strings remain byte-identical, including overlapping pools.
    for e in entries:
        raw=e['expected_jp'].encode('cp932')+b'\0';off=e['offset']
        assert modified[e['file']][off:off+len(raw)]==raw
    elf,segment=extend_elf(bytes(modified.pop('SLPS_256.06')),bank,executable=True)
    resources={paths[file]:bytes(data) for file,data in modified.items()}
    rel=paths['MCMENU.BIN'];old=source['MCMENU.BIN'];data=bytearray(resources[rel])
    assert struct.unpack_from('<I',old,0x1784)[0]==0x0c0b93d2
    struct.pack_into('<I',data,0x1784,3<<26|engine['entries']['measure_window']>>2)
    assert old[0x1794:0x17b8].hex()=='181022020300410443180200010042244318020003006104431003000100622443100200'
    data[0x1794:0x17b8]=struct.pack('<I',0x00021042)+bytes(32);resources[rel]=bytes(data)
    for name in ('FONTALL','FONT_IMENU'):
        tbl=(ROOT/f'build/ru/cyrillic-font/{name}.TBL').read_bytes();dat=(ROOT/f'build/ru/cyrillic-font/{name}.DAT').read_bytes()
        assert sha(tbl)==font['files'][name]['tbl_sha256'] and sha(dat)==font['files'][name]['dat_sha256']
        assert dat[:501296]==(ROOT/f'extracted/jp/archives/ROOT/FONT/{name}.DAT').read_bytes()
        if name=='FONTALL':
            style=load('translation/ru/font_style.json')
            if style['fontall']=='mild_weight':
                weight=load(style['report']);candidate=(ROOT/style['candidate']).read_bytes()
                assert weight['base_dat_sha256']==sha(dat) and weight['candidate_dat_sha256']==sha(candidate)
                assert candidate[:501296]==dat[:501296] and len(candidate)==len(dat)
                dat=candidate
            elif style['fontall']!='accepted_balanced':raise ValueError('Unknown RU font style')
        resources[f'FONT/{name}.TBL']=tbl;resources[f'FONT/{name}.DAT']=runtime_dat(dat)
    menu_files,menu_audit=prepare_menu_archives(spec_path='translation/ru/ui/inventory_buttons.json')
    for name,data in menu_files.items():
        assert name not in resources and name in members
        assert len(data)==members[name]['size']
        resources[name]=data
    fat=bytearray((ROOT/'extracted/jp/disc/ROOT.FAT').read_bytes());assert sha(fat)==disc['ROOT.FAT']['sha256']
    count=struct.unpack_from('<I',fat,4)[0];table=struct.unpack_from('<I',fat,244)[0]
    cursor=disc['ROOT.DAT']['size'];appended=[];fat_changes=[]
    for name in ('FONT/FONTALL.DAT','FONT/FONT_IMENU.DAT'):
        cursor=align(cursor,2048);data=resources[name];found=[]
        for i in range(count):
            pos=table+i*12;off,size,ptr=struct.unpack_from('<III',fat,pos)
            if fat[ptr:fat.index(0,ptr)].decode('ascii').replace('\\','/')==name:found.append((pos,off,size))
        assert len(found)==1;pos,off,size=found[0];assert (off,size)==(members[name]['offset'],members[name]['size'])
        struct.pack_into('<II',fat,pos,cursor,len(data))
        fat_changes.append(dict(file=name,fat_offset=pos,old_offset=off,old_size=size,new_offset=cursor,new_size=len(data)))
        appended.append((disc['ROOT.DAT']['offset']+cursor,data));cursor+=len(data)
    spec=dict(name='ru_chapter1_resident_bank_trial',language='ru',source='immutable_jp',runtime_verified=False,entries=entries,held_entries=held,
              engine=engine,resident_helpers=helpers,resident_segment=segment,fat_changes=fat_changes,font_style=style,
              inventory_buttons_patch='temporary_english_payloads_v1',inventory_button_assets=menu_audit,
              limitations=['Only statically addressed prepared package; not all chapter branches.',
                            'Unproven long inventory/other windows withheld with reasons; original JP retained.',
                            'Display-time exact name mapping; custom names and save fields retained.',
                            'All included MES limited to two rows; timed native pagination is not assumed.'])
    return manifest,disc,members,resources,elf,bytes(fat),appended,align(cursor,2048),spec


def records(stream):
    stream.seek(16*2048);pvd=stream.read(2048);root=pvd[156:190]
    block=struct.unpack_from('<I',root,2)[0]*2048;size=struct.unpack_from('<I',root,10)[0]
    stream.seek(block);data=stream.read(size);pos=0;result={}
    while pos<len(data):
        n=data[pos]
        if not n:pos=align(pos+1,2048);continue
        rec=data[pos:pos+n];result[rec[33:33+rec[32]].decode('ascii')]=block+pos;pos+=n
    return result


def fixed_resource_patches(disc,members,resources,fat_changes):
    """Only relocated resources are excluded; fixed-size menu DAT must be written."""
    relocated={r['file'] for r in fat_changes}
    result=[]
    for name,data in resources.items():
        if name in relocated:continue
        assert len(data)==members[name]['size'],('Fixed resource size differs',name)
        result.append((disc['ROOT.DAT']['offset']+members[name]['offset'],data))
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--preflight',action='store_true');args=p.parse_args()
    manifest,disc,members,resources,elf,fat,appended,root_size,spec=prepare()
    dump(ROOT/'build/ru/chapter1_candidate_spec.json',spec)
    print(json.dumps(dict(entries=len(spec['entries']),held=len(spec['held_entries']),bank_bytes=spec['resident_segment']['bank_bytes'],elf_bytes=len(elf),held_by_kind=dict(collections.Counter(e['kind'] for e in spec['held_entries']))),ensure_ascii=False),flush=True)
    if args.preflight:return
    original=Path(manifest['source']);out=ROOT/'build/ZZT2_JP_Russian_Probe.iso'
    assert original.stat().st_size==manifest['source_size'] and digest_file(original)==manifest['source_sha256']
    elf_offset=disc['ROOT.DAT']['offset']+root_size;new_size=align(elf_offset+len(elf),2048)+2048
    patches=[(disc['ROOT.FAT']['offset'],fat),(elf_offset,elf)]+appended
    patches.extend(fixed_resource_patches(disc,members,resources,spec['fat_changes']))
    with original.open('rb') as src:directory=records(src)
    patches.extend([(directory['ROOT.DAT;1']+10,struct.pack('<I',root_size)+struct.pack('>I',root_size)),
                    (directory['SLPS_256.06;1']+2,struct.pack('<I',elf_offset//2048)+struct.pack('>I',elf_offset//2048)),
                    (directory['SLPS_256.06;1']+10,struct.pack('<I',len(elf))+struct.pack('>I',len(elf))),
                    (16*2048+80,struct.pack('<I',new_size//2048)+struct.pack('>I',new_size//2048))])
    patches.sort();assert all(a+len(b)<=c for (a,b),(c,_) in zip(patches,patches[1:])), 'Overlapping ISO writes'
    print('Building independent RU ISO...',flush=True)
    # Opening the destination first detects the PCSX2 lock before any copy.
    with out.open('wb') as dest,original.open('rb') as src:
        while block:=src.read(4*1024*1024):dest.write(block)
        dest.truncate(new_size)
    with out.open('r+b') as dest:
        for offset,data in patches:dest.seek(offset);dest.write(data)
    print('Verifying every ISO byte...',flush=True)
    with original.open('rb') as src,out.open('rb') as dest:
        pos=0
        while pos<new_size:
            size=min(4*1024*1024,new_size-pos);expected=bytearray(src.read(size).ljust(size,b'\0'))
            for offset,data in patches:
                a,b=max(pos,offset),min(pos+size,offset+len(data))
                if a<b:expected[a-pos:b-pos]=data[a-offset:b-offset]
            assert dest.read(size)==expected,('Unexpected ISO bytes',pos);pos+=size
        assert not dest.read(1)
    with out.open('rb') as src:
        parsed={e['path']:e for e in iso_entries(src)}
        assert parsed['ROOT.DAT']['size']==root_size
        assert (parsed['SLPS_256.06']['offset'],parsed['SLPS_256.06']['size'])==(elf_offset,len(elf))
        src.seek(elf_offset);assert src.read(len(elf))==elf
        for name,data in resources.items():
            f=next((e for e in spec['fat_changes'] if e['file']==name),None)
            offset=f['new_offset'] if f else members[name]['offset'];size=f['new_size'] if f else members[name]['size']
            assert size==len(data);src.seek(disc['ROOT.DAT']['offset']+offset);assert src.read(size)==data
    for name,data in resources.items():
        target=ROOT/'build/ru/resources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    target=ROOT/'build/ru/executables/SLPS_256.06';target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(elf)
    (ROOT/'build/ru/ROOT.FAT').write_bytes(fat)
    dump(ROOT/'build/ru_build_spec.json',spec)
    dump(ROOT/'build/ru_build_report.json',dict(name=spec['name'],output_iso=str(out),output_bytes=new_size,output_sha256=digest_file(out),elf_sha256=sha(elf),source_sha256=manifest['source_sha256'],entries=len(spec['entries']),held_entries=len(spec['held_entries']),inventory_buttons_patch=spec['inventory_buttons_patch'],runtime_verified=False,verification='Full ISO byte comparison; ISO9660 extent/size and all resources verified',resources={k:dict(bytes=len(v),sha256=sha(v)) for k,v in resources.items()}))
    print('Built',out,'; gameplay validation pending.',flush=True)

if __name__=='__main__':main()
