"""Build the selected initial chapter with a resident English bank."""
import argparse
import hashlib
import json
import re
import struct
from collections import defaultdict
from pathlib import Path
from en_text_codec import encode_text

from extract import digest_file, iso_entries, SECTOR
from global_text_bank import build_bank, extend_elf, BANK_VA, DELTA
from news_layout_patch import apply_news_layout_patch
from choice_color_patch import apply_choice_color_patch
from imenu_spacing_patch import apply_imenu_spacing_patch, scaled_helper_code
from imenu_text_layout import advances as imenu_advances
from inventory_scroll_patch import apply_scroll_patch,helper_code as scroll_helper_code
from default_names_patch import MODE as DEFAULT_NAMES_MODE, helper_code as name_helper_code, apply_elf as apply_name_elf, apply_title as apply_name_title
from prepare_inventory_menu_buttons import prepare_archives as prepare_menu_archives
from prepare_map_graphics_probe import prepare_map_archives
from prepare_opening_title_probe import prepare_opening_titles
from prepare_title_card import prepare_title_card
from frontend_sprite_layout import apply as apply_frontend_sprites
from result_value_layout import LOCAL_HELPER as RESULT_VALUE_HELPER, apply as apply_result_values
from prepare_epilogue_menus import prepare as prepare_epilogue_menus, apply_format as apply_epilogue_menu_format, MODE as EPILOGUE_MENU_MODE
from memory_card_patch import MODE as MEMORY_CARD_MODE, apply as apply_memory_card
from prepare_transition_titles import prepare as prepare_transition_titles
from save_list_layout import MODE as SAVE_LIST_MODE, helper_code as save_list_code, apply as apply_save_list, validate_locations
from epilogue_text import MODE as EPILOGUE_MODE, helper_code as epilogue_code, apply as apply_epilogue, audit_pages
from transition_sprite_layout import MODE as TRANSITION_SPRITE_MODE, files as transition_sprite_files, apply as apply_transition_sprites
import native_mes_storage

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def pointer_patch(original, entries, addresses, elf=False, local_addresses=None):
    modified, changed = bytearray(original), {}
    base = DELTA if elf else struct.unpack_from('<I',original,8)[0]
    minimum = 0x2c0000 if elf else 0x40+struct.unpack_from('<I',original,12)[0]
    for entry in entries:
        offset = entry['offset']
        old = entry['expected_jp'].encode('cp932') + b'\0'
        if original[offset:offset+len(old)] != old:
            raise ValueError(f'Original text differs: {entry["id"]}')
        if re.findall(r'\[[^\]]+\]|<(?:mc|mn)>',entry['expected_jp']) != re.findall(r'\[[^\]]+\]|<(?:mc|mn)>',entry['target_en']):
            raise ValueError(f'Commands differ: {entry["id"]}')
        target = (local_addresses or {}).get(entry['id'])
        if target is None:
            target = addresses[encode_text(entry['target_en'])]
        if not entry['pointer_offsets']:
            raise ValueError('Missing source reference')
        for ref in entry['pointer_offsets']:
            if ref < minimum or ref%4 or struct.unpack_from('<I',original,ref)[0] != base+offset:
                raise ValueError(f'Invalid record reference: {entry["id"]}/{ref:#x}')
            if ref in changed and changed[ref] != target:
                raise ValueError('Two translations assigned to one record reference')
            changed[ref] = target
            struct.pack_into('<I',modified,ref,target)
    for index,(a,b) in enumerate(zip(original,modified)):
        if a!=b and index//4*4 not in changed:
            raise ValueError('Unexpected non-pointer change')
    return bytes(modified), sorted(changed)


def root_elf_record(stream):
    stream.seek(16*SECTOR)
    pvd=stream.read(SECTOR)
    if pvd[:7]!=b'\x01CD001\x01':raise ValueError('Unsupported ISO')
    root=pvd[156:156+pvd[156]]
    lba,size=struct.unpack_from('<I',root,2)[0],struct.unpack_from('<I',root,10)[0]
    stream.seek(lba*SECTOR)
    data=stream.read(size)
    pos=0;matches=[]
    while pos<len(data):
        length=data[pos]
        if not length:pos=(pos//SECTOR+1)*SECTOR;continue
        record=data[pos:pos+length]
        if record[33:33+record[32]]==b'SLPS_256.06;1':matches.append((lba*SECTOR+pos,record))
        pos+=length
    if len(matches)!=1:raise ValueError('ELF directory entry is not unique')
    return matches[0],pvd


def prepare(spec):
    if spec.get('transition_sprite_patch') not in (None,TRANSITION_SPRITE_MODE):
        raise ValueError('Unknown transition sprite patch')
    if spec.get('epilogue_patch') not in (None,EPILOGUE_MODE):
        raise ValueError('Unknown epilogue renderer patch')
    if spec.get('save_list_layout_patch') not in (None, SAVE_LIST_MODE):
        raise ValueError('Unknown save-list layout patch')
    if spec.get('transition_titles_patch') not in (None, 'fontall_v1'):
        raise ValueError('Unknown transition-titles patch')
    if spec.get('memory_card_patch') not in (None, MEMORY_CARD_MODE):
        raise ValueError('Unknown memory-card patch')
    if spec.get('title_card_patch') not in (None, 'fontall_v1'):
        raise ValueError('Unknown title-card patch')
    if spec.get('warm_menu_patch') not in (None, 'us_payloads_v1'):
        raise ValueError('Unknown warm menu graphics patch')
    if spec.get('opening_titles_patch') not in (None,'fontall_v1'):
        raise ValueError('Unknown opening title graphics patch')
    if spec.get('map_graphics_patch') not in (None,'native_map_v1'):
        raise ValueError('Unknown map graphics patch')
    if spec.get('inventory_buttons_patch') not in (None,'us_payloads_v1'):
        raise ValueError('Unknown inventory button image patch')
    if spec.get('player_name_patch') not in (None,DEFAULT_NAMES_MODE):
        raise ValueError('Unknown player name patch')
    if spec.get('inventory_color_scroll_patch') not in (None,'palette_rows_v1'):
        raise ValueError('Unknown font scroll color patch')
    if spec.get('imenu_spacing_patch') not in (None,'native24_v1','scaled_v2'):
        raise ValueError('Unknown inventory spacing patch')
    manifest=read('manifests/jp.json')
    all_entries=[*spec['entries'],*spec['executable_entries']]
    if spec.get('save_list_layout_patch')==SAVE_LIST_MODE:
        validate_locations(all_entries)
    archive={Path(r['path']).name:r for r in manifest['archives']['ROOT']}
    disc={r['path']:r for r in manifest['disc']}
    grouped=defaultdict(list)
    for entry in all_entries:grouped[entry['file']].append(entry)
    storage_mode = spec.get('text_storage')
    if storage_mode not in (None, native_mes_storage.MODE):
        raise ValueError('Unknown text storage mode')
    local_slots, local_addresses = {}, {}
    if storage_mode:
        for file, entries in grouped.items():
            if file == 'SLPS_256.06':
                continue
            member = archive[file]
            original = (ROOT/'extracted/jp/archives/ROOT'/member['path']).read_bytes()
            if hashlib.sha256(original).hexdigest() != member['sha256']:
                raise ValueError('Native MES source hash differs: ' + file)
            slots = native_mes_storage.plan(original, entries)
            local_slots[file] = slots
            local_addresses[file] = {key: row['address'] for row in slots for key in row['ids']}
    bank,addresses=build_bank([entry for entry in all_entries
                              if entry['id'] not in local_addresses.get(entry['file'], {})])
    if spec.get('transition_sprite_patch')==TRANSITION_SPRITE_MODE:
        for file in transition_sprite_files():grouped.setdefault(file, [])
    if spec.get('memory_card_patch')==MEMORY_CARD_MODE:
        grouped.setdefault('MCMENU.BIN', [])
    overlays,patches,reports={},[],[]
    original_elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    if hashlib.sha256(original_elf).hexdigest()!=disc['SLPS_256.06']['sha256']:raise ValueError('Original ELF hash differs')
    changed_elf,elf_refs=pointer_patch(original_elf,grouped.pop('SLPS_256.06'),addresses,True)
    changed_elf,news=apply_news_layout_patch(changed_elf)
    changed_elf,choices=apply_choice_color_patch(changed_elf)
    spacing=[];helper_address=None
    if spec.get('imenu_spacing_patch') in ('native24_v1','scaled_v2'):
        if spec['imenu_spacing_patch']=='scaled_v2':
            pad=(-(BANK_VA+len(bank)))%16
            bank+=b'\0'*pad
            helper_address=BANK_VA+len(bank)
            bank+=scaled_helper_code(helper_address)
        changed_elf,spacing=apply_imenu_spacing_patch(changed_elf,helper_address)
        for entry in all_entries:
            if entry['file']=='IMENU.BIN':
                lines=entry['target_en'].split('\n')
                if len(lines)>2 or any(sum(imenu_advances(line))>384 for line in lines):
                    raise ValueError(f'Inventory text exceeds measured two-row profile: {entry["id"]}')
    color_scroll=[];scroll_address=None
    if spec.get('inventory_color_scroll_patch')=='palette_rows_v1':
        bank+=b'\0'*((-(BANK_VA+len(bank)))%16)
        scroll_address=BANK_VA+len(bank)
        bank+=scroll_helper_code(scroll_address)
        changed_elf,color_scroll=apply_scroll_patch(changed_elf,scroll_address)
    names=[];name_address=None;name_labels={}
    if spec.get('player_name_patch')==DEFAULT_NAMES_MODE:
        bank+=b'\0'*((-(BANK_VA+len(bank)))%16)
        name_address=BANK_VA+len(bank)
        code,name_labels=name_helper_code(name_address,original_elf,changed_elf)
        bank+=code
        changed_elf,names=apply_name_elf(changed_elf,name_labels)
        grouped.setdefault('TITLE.BIN',[])
    map_assets=None;map_files={};map_engine=[]
    if spec.get('map_graphics_patch')=='native_map_v1':
        map_files,map_assets=prepare_map_archives()
        result=bytearray(changed_elf)
        for row in [*map_assets['sprite_coordinate_patches'],*map_assets.get('date_renderer_patches',[])]:
            offset=int(row['file_offset'],0);old=bytes.fromhex(row['expected_hex']);new=bytes.fromhex(row['replacement_hex'])
            if result[offset:offset+len(old)]!=old:raise ValueError('Map patch conflicts with existing ELF changes')
            result[offset:offset+len(old)]=new
            map_engine.append(dict(id='map_layout_'+row['va'],offset=offset,capacity=len(old),old_hex=old.hex(),new_hex=new.hex()))
        changed_elf=bytes(result)
    warm_assets=None;warm_files={};warm_uv=[]
    if spec.get('warm_menu_patch')=='us_payloads_v1':
        warm_files,warm_assets=prepare_menu_archives(spec_path='translation/ui/warm_menu_buttons.json')
        result=bytearray(changed_elf)
        for row in read('translation/ui/warm_menu_buttons.json')['elf_uv_patches']:
            offset=row['offset'];old=bytes.fromhex(row['old_hex']);new=bytes.fromhex(row['new_hex'])
            if len(old)!=2 or len(new)!=2 or result[offset:offset+2]!=old:
                raise ValueError('Warm menu UV source differs')
            result[offset:offset+2]=new
            warm_uv.append(dict(id=row['id'],offset=offset,capacity=2,old_hex=old.hex(),new_hex=new.hex()))
        changed_elf=bytes(result)
    save_list_address=None
    if spec.get('save_list_layout_patch')==SAVE_LIST_MODE:
        bank+=b'\0'*((-(BANK_VA+len(bank)))%16)
        save_list_address=BANK_VA+len(bank)
        bank+=save_list_code(save_list_address)
        grouped.setdefault('MCMENU.BIN', [])
    epilogue_address=None;epilogue_patches=[];epilogue_pages=None
    if spec.get('epilogue_patch')==EPILOGUE_MODE:
        epilogue_pages=audit_pages(original_elf,all_entries)
        bank+=b'\0'*((-(BANK_VA+len(bank)))%16)
        epilogue_address=BANK_VA+len(bank);bank+=epilogue_code(epilogue_address)
        changed_elf,epilogue_patches=apply_epilogue(changed_elf,epilogue_address)
    result_value_address=None
    if spec.get('epilogue_menu_patch')==EPILOGUE_MENU_MODE:
        result_value_address=RESULT_VALUE_HELPER
    changed_elf,bank_report=extend_elf(changed_elf,bank,executable=helper_address is not None or scroll_address is not None or name_address is not None or save_list_address is not None or epilogue_address is not None or result_value_address is not None)
    for file,entries in grouped.items():
        member=archive[file]
        original=(ROOT/'extracted/jp/archives/ROOT'/member['path']).read_bytes()
        if hashlib.sha256(original).hexdigest()!=member['sha256']:raise ValueError(f'Original overlay hash differs: {file}')
        modified,refs=pointer_patch(original,entries,addresses,
                                    local_addresses=local_addresses.get(file))
        slots = local_slots.get(file, [])
        modified = native_mes_storage.apply(modified, original, slots)
        for row in slots:
            offset = row['offset']; size = len(bytes.fromhex(row['new_hex']))
            at = disc['ROOT.DAT']['offset'] + member['offset'] + offset
            patches.append((at, original[offset:offset+size], modified[offset:offset+size]))
        overlay_engine=[]
        if file=='MCMENU.BIN' and spec.get('memory_card_patch')==MEMORY_CARD_MODE:
            modified, overlay_engine=apply_memory_card(modified)
        if file=='MCMENU.BIN' and save_list_address is not None:
            modified, save_list_patches=apply_save_list(modified,save_list_address)
            overlay_engine+=save_list_patches
        if spec.get('transition_sprite_patch')==TRANSITION_SPRITE_MODE:
            modified,sprite_patches=apply_transition_sprites(modified,file)
            overlay_engine+=sprite_patches
        if file=='TITLE.BIN' and spec.get('player_name_patch')==DEFAULT_NAMES_MODE:
            modified,overlay_engine=apply_name_title(modified,name_labels)
        if file=='OPTION.BIN' and spec.get('frontend_menu_patch')==EPILOGUE_MENU_MODE:
            modified,frontend_patches=apply_frontend_sprites(modified)
            overlay_engine+=frontend_patches
        if file=='GAMERESULT.BIN' and result_value_address is not None:
            modified,value_patches=apply_result_values(modified,result_value_address)
            overlay_engine+=value_patches
        overlays[file]=modified
        for ref in refs:
            at=disc['ROOT.DAT']['offset']+member['offset']+ref
            patches.append((at,original[ref:ref+4],modified[ref:ref+4]))
        for patch in overlay_engine:
            offset=patch['offset'];size=patch['capacity']
            at=disc['ROOT.DAT']['offset']+member['offset']+offset
            patches.append((at,original[offset:offset+size],modified[offset:offset+size]))
        reports.append(dict(file=file,entries=len(entries),references=len(refs),engine_patches=overlay_engine,patched_sha256=hashlib.sha256(modified).hexdigest()))
    opening_assets=None
    if spec.get('opening_titles_patch')=='fontall_v1':
        opening_file,opening_assets=prepare_opening_titles()
        member=next(r for r in manifest['archives']['ROOT'] if r['path']==opening_assets['source'])
        original=(ROOT/'extracted/jp/archives/ROOT'/opening_assets['source']).read_bytes()
        if hashlib.sha256(original).hexdigest()!=opening_assets['original_sha256'] or len(opening_file)!=member['size']:
            raise ValueError('Opening archive source differs')
        for row in opening_assets['members']:
            start=row['offset']+64;end=start+row['image_bytes']+row['palette_bytes']
            at=disc['ROOT.DAT']['offset']+member['offset']+start
            patches.append((at,original[start:end],opening_file[start:end]))
    if map_assets is not None:
        members_by_path={r['path']:r for r in manifest['archives']['ROOT']}
        for asset in map_assets['archives']:
            file=asset['archive'];member=members_by_path[file]
            original=(ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            if hashlib.sha256(original).hexdigest()!=asset['original_sha256'] or len(map_files[file])!=member['size']:
                raise ValueError('Map archive source differs')
            for row in asset['members']:
                start=row['offset']+64;end=start+row['image_bytes']+row['palette_bytes']
                at=disc['ROOT.DAT']['offset']+member['offset']+start
                patches.append((at,original[start:end],map_files[file][start:end]))
    menu_buttons=None
    if spec.get('inventory_buttons_patch')=='us_payloads_v1':
        menu_files,menu_buttons=prepare_menu_archives()
        members_by_path={r['path']:r for r in manifest['archives']['ROOT']}
        for asset in menu_buttons['archives']:
            file=asset['file'];member=members_by_path[file]
            original=(ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            if hashlib.sha256(original).hexdigest()!=member['sha256'] or len(menu_files[file])!=member['size']:
                raise ValueError(f'Original menu archive hash/size differs: {file}')
            for payload in asset['approved_payloads']:
                start=payload['offset']+payload['start'];end=payload['offset']+payload['end']
                old,new=original[start:end],menu_files[file][start:end]
                if hashlib.sha256(new).hexdigest()!=payload['replacement_payload_sha256']:
                    raise ValueError('Menu payload donor differs')
                at=disc['ROOT.DAT']['offset']+member['offset']+start
                patches.append((at,old,new))
    if warm_assets is not None:
        members_by_path={r['path']:r for r in manifest['archives']['ROOT']}
        for asset in warm_assets['archives']:
            file=asset['file'];member=members_by_path[file]
            original=(ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            if hashlib.sha256(original).hexdigest()!=member['sha256'] or len(warm_files[file])!=member['size']:
                raise ValueError('Warm menu archive source differs')
            for payload in asset['approved_payloads']:
                start=payload['offset']+payload['start'];end=payload['offset']+payload['end']
                old,new=original[start:end],warm_files[file][start:end]
                if hashlib.sha256(new).hexdigest()!=payload['replacement_payload_sha256']:
                    raise ValueError('Warm menu payload differs')
                patches.append((disc['ROOT.DAT']['offset']+member['offset']+start,old,new))
    memory_card_assets=None
    if spec.get('memory_card_patch')==MEMORY_CARD_MODE:
        menu_files,memory_card_assets=prepare_menu_archives(spec_path='translation/ui/memory_card_buttons.json')
        members_by_path={r['path']:r for r in manifest['archives']['ROOT']}
        for asset in memory_card_assets['archives']:
            file=asset['file'];member=members_by_path[file]
            original=(ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            for payload in asset['approved_payloads']:
                start=payload['offset']+payload['start'];end=payload['offset']+payload['end']
                patches.append((disc['ROOT.DAT']['offset']+member['offset']+start,
                                original[start:end],menu_files[file][start:end]))
    transition_assets=None
    if spec.get('transition_titles_patch')=='fontall_v1':
        transition_files,transition_assets=prepare_transition_titles()
        members_by_path={r['path']:r for r in manifest['archives']['ROOT']}
        for payload in transition_assets['payloads']:
            file=payload['file'];member=members_by_path[file]
            original=(ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            start,end=payload['start'],payload['end']
            patches.append((disc['ROOT.DAT']['offset']+member['offset']+start,
                            original[start:end],transition_files[file][start:end]))
    title_card_assets=None
    if spec.get('title_card_patch')=='fontall_v1':
        title_files,title_card_assets=prepare_title_card()
        members_by_path={r['path']:r for r in manifest['archives']['ROOT']}
        for asset in title_card_assets['archives']:
            file=asset['file'];member=members_by_path[file]
            original=(ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            if hashlib.sha256(original).hexdigest()!=asset['original_sha256'] or len(title_files[file])!=member['size']:
                raise ValueError('Title-card archive source differs')
            start=asset['offset']+asset['start'];end=asset['offset']+asset['end']
            old,new=original[start:end],title_files[file][start:end]
            if hashlib.sha256(new).hexdigest()!=asset['replacement_payload_sha256']:
                raise ValueError('Title-card payload differs')
            patches.append((disc['ROOT.DAT']['offset']+member['offset']+start,old,new))
    epilogue_menu_assets = None
    epilogue_menu_patches = []
    if spec.get('epilogue_menu_patch') is not None:
        if spec['epilogue_menu_patch'] != EPILOGUE_MENU_MODE:
            raise ValueError('Unknown epilogue menu patch')
        menu_files, epilogue_menu_assets = prepare_epilogue_menus()
        changed_elf, epilogue_menu_patches = apply_epilogue_menu_format(changed_elf)
        root_members = {r['path']: r for r in manifest['archives']['ROOT']}
        for asset in epilogue_menu_assets['archives']:
            file = asset['file']; member = root_members[file]
            original = (ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            for payload in asset['approved_payloads']:
                start = payload['offset']+payload['start']; end = payload['offset']+payload['end']
                old, new = original[start:end], menu_files[file][start:end]
                patches.append((disc['ROOT.DAT']['offset']+member['offset']+start,old,new))
    frontend_assets = None
    if spec.get('frontend_menu_patch') is not None:
        if spec['frontend_menu_patch'] != EPILOGUE_MENU_MODE:
            raise ValueError('Unknown frontend menu patch')
        frontend_files, frontend_assets = prepare_epilogue_menus(
            spec_path='translation/graphics/frontend-menus.json')
        root_members = {r['path']: r for r in manifest['archives']['ROOT']}
        for asset in frontend_assets['archives']:
            file = asset['file']; member = root_members[file]
            original = (ROOT/'extracted/jp/archives/ROOT'/file).read_bytes()
            for payload in asset['approved_payloads']:
                start = payload['offset']+payload['start']; end = payload['offset']+payload['end']
                patches.append((disc['ROOT.DAT']['offset']+member['offset']+start,
                                original[start:end],frontend_files[file][start:end]))
    for entry in all_entries:
        raw=encode_text(entry['target_en'])
        local = local_addresses.get(entry['file'], {}).get(entry['id'])
        if local is not None:
            at = entry['offset']
            if overlays[entry['file']][at:at+len(raw)+1] != raw+b'\0':
                raise ValueError('Native MES round trip failed')
            continue
        at=addresses[raw]-BANK_VA
        if bank[at:at+len(raw)+1]!=raw+b'\0':raise ValueError('Bank round trip failed')
    report=dict(name=spec['name'],entries=len(all_entries),bank=bank_report,overlays=reports,
                text_storage=storage_mode, native_mes_slots=local_slots,
                executable_references=len(elf_refs),news_layout_patch='dynamic_news_v2',choice_color_patch='option_rows_v1',
                imenu_spacing_patch=spec.get('imenu_spacing_patch'),
                imenu_helper_va=helper_address,
                inventory_color_scroll_patch=spec.get('inventory_color_scroll_patch'),scroll_helper_va=scroll_address,
                player_name_patch=spec.get('player_name_patch'),name_helper_va=name_address,name_helpers=name_labels,
                inventory_buttons_patch=spec.get('inventory_buttons_patch'),inventory_button_assets=menu_buttons,
                map_graphics_patch=spec.get('map_graphics_patch'),map_graphic_assets=map_assets,
                opening_titles_patch=spec.get('opening_titles_patch'),opening_title_assets=opening_assets,
                warm_menu_patch=spec.get('warm_menu_patch'),warm_menu_assets=warm_assets,
                title_card_patch=spec.get('title_card_patch'),title_card_assets=title_card_assets,
                memory_card_patch=spec.get('memory_card_patch'),memory_card_assets=memory_card_assets,
                transition_titles_patch=spec.get('transition_titles_patch'),transition_title_assets=transition_assets,
                save_list_layout_patch=spec.get('save_list_layout_patch'),save_list_helper_va=save_list_address,
                epilogue_patch=spec.get('epilogue_patch'),epilogue_helper_va=epilogue_address,epilogue_pages=epilogue_pages,
                transition_sprite_patch=spec.get('transition_sprite_patch'),
                epilogue_menu_patch=spec.get('epilogue_menu_patch'),epilogue_menu_assets=epilogue_menu_assets,
                result_value_helper_va=result_value_address,
                frontend_menu_patch=spec.get('frontend_menu_patch'),frontend_menu_assets=frontend_assets,
                engine_patches=[*news,*choices,*spacing,*color_scroll,*names,*map_engine,*warm_uv,*epilogue_patches,*epilogue_menu_patches],runtime_verified=False)
    return manifest,bank,changed_elf,overlays,patches,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec',default='translation/dialogue/chapter1_bank.json')
    parser.add_argument('--preflight',action='store_true')
    args=parser.parse_args()
    spec=read(args.spec)
    if spec.get('strategy')!='resident_english_bank_v1':raise ValueError('Wrong storage strategy')
    manifest,bank,elf,overlays,patches,report=prepare(spec)
    source=Path(manifest['source'])
    with source.open('rb') as stream:
        (record_offset,record),pvd=root_elf_record(stream)
    append_at=manifest['source_size']
    if append_at%SECTOR:raise ValueError('Source ISO is not sector aligned')
    old_extent,old_size=struct.unpack_from('<I',record,2)[0],struct.unpack_from('<I',record,10)[0]
    member=next(r for r in manifest['disc'] if r['path']=='SLPS_256.06')
    if (old_extent*SECTOR,old_size)!=(member['offset'],member['size']):raise ValueError('Original ELF directory record differs')
    total=(append_at+len(elf)+SECTOR-1)//SECTOR*SECTOR
    updated=bytearray(record)
    updated[2:10]=struct.pack('<I',append_at//SECTOR)+struct.pack('>I',append_at//SECTOR)
    updated[10:18]=struct.pack('<I',len(elf))+struct.pack('>I',len(elf))
    patches.append((record_offset,record,bytes(updated)))
    patches.append((16*SECTOR+80,pvd[80:88],struct.pack('<I',total//SECTOR)+struct.pack('>I',total//SECTOR)))
    patches.sort()
    if any(a[0]+len(a[1])>b[0] for a,b in zip(patches,patches[1:])):raise ValueError('Overlapping ISO patches')
    report.update(source_sha256=manifest['source_sha256'],iso_bytes=total,original_iso_bytes=append_at,
                  spec_source=args.spec,spec_sha256=hashlib.sha256(json.dumps(spec,ensure_ascii=False,sort_keys=True).encode()).hexdigest())
    if args.preflight:
        print(json.dumps(dict(entries=report['entries'],bank_bytes=len(bank),heap_start=hex(report['bank']['heap_start']),
                              iso_growth=total-append_at,overlays=len(overlays),
                              inventory_buttons_patch=report['inventory_buttons_patch'],
                              imenu_spacing_patch=report['imenu_spacing_patch'],iso_written=False)))
        return
    print('Validating original ISO...',flush=True)
    if source.stat().st_size!=append_at or digest_file(source)!=manifest['source_sha256']:raise ValueError('Source ISO hash/size differs')
    output=ROOT/'build';output.mkdir(exist_ok=True)
    target=output/'ZZT2_JP_English_Intro_Probe.iso'
    if target.resolve()==source.resolve():raise ValueError('Unsafe output path')
    print('Replacing current ISO...',flush=True)
    with source.open('rb') as src,target.open('wb') as dest:
        while chunk:=src.read(4*1024*1024):dest.write(chunk)
    with target.open('r+b') as dest:
        for offset,old,new in patches:
            dest.seek(offset)
            if dest.read(len(old))!=old:raise ValueError('ISO patch source differs')
            dest.seek(offset);dest.write(new)
        dest.seek(append_at);dest.write(elf);dest.write(b'\0'*(total-append_at-len(elf)))
    print('Verifying every byte of ISO and appended ELF...',flush=True)
    with source.open('rb') as src,target.open('rb') as dest:
        position=0
        while chunk:=src.read(4*1024*1024):
            expected=bytearray(chunk)
            for offset,_,new in patches:
                a,b=max(position,offset),min(position+len(chunk),offset+len(new))
                if a<b:expected[a-position:b-position]=new[a-offset:b-offset]
            if dest.read(len(chunk))!=expected:raise ValueError(f'Unexpected ISO bytes at {position:#x}')
            position+=len(chunk)
        if dest.read(len(elf))!=elf or dest.read()!=b'\0'*(total-append_at-len(elf)):raise ValueError('Appended ELF differs')
    with target.open('rb') as stream:
        entries={r['path']:r for r in iso_entries(stream)}
        if entries['SLPS_256.06']!={'path':'SLPS_256.06','offset':append_at,'size':len(elf)}:raise ValueError('New ELF is not reachable from ISO directory')
        for old in manifest['disc']:
            if old['path']!='SLPS_256.06' and (entries[old['path']]['offset'],entries[old['path']]['size'])!=(old['offset'],old['size']):raise ValueError('Unrelated ISO member moved')
    for file,data in overlays.items():
        path=output/'overlays'/file;path.parent.mkdir(exist_ok=True);path.write_bytes(data)
    path=output/'executables/SLPS_256.06';path.parent.mkdir(exist_ok=True);path.write_bytes(elf)
    (output/'build_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report.update(output_iso=str(target),output_sha256=digest_file(target),verification='Every original ISO byte checked against approved pointer/directory/engine/texture-payload patches; appended ELF checked byte-for-byte; ISO directory reparsed.')
    (output/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Built {target}: {report["entries"]} entries, bank {len(bank)} bytes.')


if __name__=='__main__':main()
