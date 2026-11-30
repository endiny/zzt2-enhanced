"""Historical S14 draft assembly. Refuses to overwrite reviewed/manual JSON cards."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from find_text import messages
from catalog_items import export_catalog
from catalog_choice_menus import audit_file

FOLDER = Path(__file__).parent


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def write(name, value):
    path = FOLDER / name
    if path.exists():
        raise FileExistsError('Refusing to overwrite manual source: ' + str(path))
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def targets(name):
    result = {}
    file = None
    for line in (FOLDER / (name + '-targets.tsv')).read_text(encoding='utf-8').splitlines():
        if '\t' not in line:
            file = line
            continue
        key, text = line.split('\t', 1)
        key = (file, key if name == 'mes' else int(key, 16))
        assert key not in result
        result[key] = text.replace('\\n', '\n')
    return result


def main():
    for name in ['scene.json', 'unmarked.json', 'items.json', 'manifest.json']:
        assert not (FOLDER / name).exists(), 'Manual cards already exist; do not regenerate.'
    q = read('analysis/segmentation/segments/S14.json')
    scope = read('analysis/segmentation/S14_item_scope.json')
    mt, ut = targets('mes'), targets('unmarked')
    groups, choices, hashes, all_unmarked = [], [], {}, []
    for file in q['files']:
        records = {}
        for edition in ['jp', 'undub']:
            path = ROOT / 'extracted' / edition / 'archives/ROOT/OVERLAY/DISC' / file
            hashes[str(path.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(path.read_bytes()).hexdigest()
            records[edition] = {r['id']: dict(r, file=file) for r in messages(path)[0]}
        entries = []
        for r in q['mes']:
            if r['file'] != file:
                continue
            jp, us = records['jp'][r['id']], records['undub'].get(r['id'])
            target = mt.pop((file, r['id'].split('_')[-2]))
            entries.append(dict(file=file, id=r['id'], jp=jp['text'], jp_record=jp,
                source_en=us['text'] if us else None, source_en_record=us,
                source_en_pair_status='unique_file_and_full_id' if us else 'no_unique_pair',
                target_en=target, meaning_status='draft',
                reason='Полный JP прочитан до EN/US. Сохранены событие/регистр/неуверенность и порядок команд; отличия US описаны в scene-card.md.',
                author_check_status='jp_checked_by_author_not_independent',
                layout_status='unknown_window_and_timing_no_extra_displays', runtime_verified=False))
        groups.append(dict(key=file.removesuffix('.BIN'), file=file, timing='unknown',
            context_source='translation/segments/S14/context.md', entries=entries))
        for r in q['unmarked']:
            if r['file'] == file:
                e=dict(r, source_en=None, source_en_pair_status='not_mapped_no_same_offset_assumption',
                    target_en=ut.pop((file,r['record_offset'])),meaning_status='draft',
                    reason='Полный JP/соседний контекст прочитан автором; предметы, выборы и реакции сохранены без сокращения.',
                    author_check_status='jp_checked_by_author_not_independent',runtime_verified=False)
                all_unmarked.append(e)
        audit=audit_file(file)
        for c in audit['resolved']:
            choices.append(dict(file=file,call_offset=c['call_offset'],
                option_keys=[f'{file}:record@0x{o["record_offset"]:08X}' for o in c['options']]))
    assert not mt and not ut, (mt,ut)
    itemtargets={}
    for line in (FOLDER/'item-targets.tsv').read_text(encoding='utf-8').splitlines():
        key,name,desc=line.split('\t');assert key not in itemtargets
        itemtargets[key]=dict(name=name,description=desc)
    catalog={r['key']:r for r in export_catalog()['items']}
    items=[]
    for key in scope['new_keys']:
        r=catalog[key]; jp,us=r['jp'],r['source_en']
        files=[file for file in q['files'] if jp['model']['text'].lower().encode('ascii') in (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/file).read_bytes().lower()]
        items.append(dict(key=key,item_id=r['item_id'],global_table_index=jp['index'],category=jp['category'],
            model=jp['model']['text'],record_offset=jp['record_offset'],
            jp={f:jp[f]['text'] for f in ['name','description']},source_en={f:us[f]['text'] for f in ['name','description']},
            target_en=itemtargets.pop(key),fields={f:dict(offset=jp[f]['offset'],pointer_offset=jp[f]['pointer_offset'],jp_raw_hex=jp[f]['raw_hex'],source_en_offset=us[f]['offset'],source_en_pointer_offset=us[f]['pointer_offset'],source_en_raw_hex=us[f]['raw_hex']) for f in ['name','description']},
            source_bindings=r,availability_status='model_candidate',model_files=files,
            meaning_status='draft',author_check_status='jp_checked_by_author_not_independent',
            reason='JP name/description compared with US. No inferred pickup; full semantic details retained. Project readings, not official English branding.',
            runtime_verified=False,build_status='not_integrated'))
    assert not itemtargets
    external=[dict(key=k,source=v,availability_status='model_candidate',binding_status='grant_use_read_unconfirmed') for k,v in scope['external_sources'].items()]
    queue=[f'ITEM_{ident:04d}' for ident in q['item_candidates']]
    assert len(set(queue))==len(queue) and set(queue)<=set(scope['all_keys'])
    prefix='translation/segments/S14/'
    write('scene.json',dict(segment='S14',scene_id='S14_residence_and_reporter',status='draft',groups=groups,runtime_verified=False))
    write('unmarked.json',dict(segment='S14',status='draft',entries=all_unmarked,choice_groups=choices,runtime_verified=False))
    write('items.json',dict(segment='S14',status='draft',items=items,documents=[],inventory_ui=[],external_item_dependencies=external,runtime_verified=False))
    write('item-scope-evidence.json',dict(scope,expected_queue_item_keys=queue,resource_model_is_not_grant=True))
    for edition,elf in [('jp','SLPS_256.06'),('undub','SLUS_215.01')]:
        path=ROOT/'extracted'/edition/'disc'/elf;hashes[str(path.relative_to(ROOT)).replace('\\','/')]=hashlib.sha256(path.read_bytes()).hexdigest()
    write('source-hashes.json',[dict(path=p,sha256=sha) for p,sha in hashes.items()])
    write('manifest.json',dict(segment='S14',scene_sources=[prefix+'scene.json'],unmarked_sources=[prefix+'unmarked.json'],item_source=prefix+'items.json',required_item_keys=scope['new_keys'],required_document_keys=[],required_inventory_ui_keys=[],external_item_dependencies=external,external_document_dependencies=[dict(key='ITEM_0066:read',source='translation/segments/S08/items.json',binding_status='read_dispatch_in_S14_unconfirmed')],expected_queue_item_keys=queue,status='draft_author_complete_independent_review_pending',source_hashes=prefix+'source-hashes.json',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False))
    write('timing_status.json',dict(segment='S14',status='unknown',groups=[dict(key=g['key'],timing='unknown',intervals=None,extra_displays_authorized=False) for g in groups],unmarked_default='unknown',documents='read_dispatch_and_window_binding_pending',runtime_verified=False))
    print('S14 assembled80MES/133unmarked/0newitemfields;26externalmodels,1externaldoc. All draft.')


if __name__=='__main__':
    main()
