"""Read-only direct choice groups for every locked MWo3 BIN, with PO aliases."""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from catalog_choice_menus import audit_file,text_record

def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    scope_path=HERE/'audit.json';scope=json.loads(scope_path.read_text(encoding='utf-8'))
    rows={r['key']:r for r in scope['rows']}
    by_pointer=defaultdict(list)
    for row in rows.values():
        for ptr in row['pointer_offsets']:by_pointer[row['file'],ptr].append(row)
    for name,expected in scope['input_hashes']['catalogs'].items():
        assert sha((ROOT/'translation/catalogs/en'/name).read_bytes())==expected
    files=[];groups=[];unresolved=[];skipped=[]
    for name,locked in scope['source_lock'].items():
        if not name.endswith('.BIN'):continue
        source=ROOT/'extracted/jp'/locked['path'];data=source.read_bytes()
        assert sha(data)==locked['sha256']
        if data[:4]!=b'MWo3':skipped.append(dict(file=name,reason='not_MWo3'));continue
        expected_path=ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/name
        assert source.resolve()==expected_path.resolve()
        result=audit_file(name);assert result['source_sha256']==locked['sha256']
        files.append(dict(file=name,source_sha256=locked['sha256'],load_base=result['load_base'],
            direct_calls=result['direct_calls'],resolved_groups=len(result['resolved']),unresolved_calls=len(result['unresolved'])))
        for menu in result['resolved']:
            group_id=name+':choice_call@0x'+format(menu['call_offset'],'08X')
            options=[]
            for option in menu['options']:
                bindings=by_pointer[name,option['pointer_offset']]
                assert all(r['original_JP']==option['jp'] for r in bindings)
                targets=defaultdict(list)
                for row in bindings:targets[row['current_PO_EN']].append(row['key'])
                canon=[r for r in bindings if r['active_key'] or r['selected_for_addition']]
                assert len(canon)<=1
                options.append(dict(option,PO_keys=[r['key'] for r in bindings],
                    PO_target_variants=[dict(target_EN=text,keys=keys) for text,keys in targets.items()],
                    canonical_key=canon[0]['key'] if canon else None,
                    canonical_target_EN=canon[0]['current_PO_EN'] if canon else None,
                    canonical_is_active=canon[0]['active_key'] if canon else False,
                    blockers_by_key={r['key']:r['blocking_reasons'] for r in bindings if r['blocking_reasons']},
                    target_status='canonical_current_PO' if canon else 'no_selected_target_original_JP_preserved'))
            groups.append(dict(menu,group_id=group_id,options=options,
                same_file_unresolved_calls=len(result['unresolved']),runtime_verified=False,
                layout_status='experimental_not_verified',
                complete_target_group=all(o['canonical_key'] for o in options)))
        for call in result['unresolved']:
            hints=[]
            for value in call.get('argument_values',[]):
                if value is None or value==0:continue
                try:record=text_record(data,result['load_base'],value)
                except (ValueError,UnicodeError):continue
                hints.append(dict(record,PO_keys=[r['key'] for r in by_pointer[name,record['pointer_offset']]]))
            unresolved.append(dict(call,record_argument_hints_not_full_menu=hints))
    consumers=defaultdict(list)
    for menu in groups:
        for option in menu['options']:consumers[menu['file'],option['pointer_offset']].append(menu['group_id'])
    parent={m['group_id']:m['group_id'] for m in groups}
    def find(key):
        while parent[key]!=key:parent[key]=parent[parent[key]];key=parent[key]
        return key
    for calls in consumers.values():
        for other in calls[1:]:parent[find(other)]=find(calls[0])
    components=defaultdict(list)
    for menu in groups:components[find(menu['group_id'])].append(menu['group_id'])
    component_rows=[]
    menu_by_id={m['group_id']:m for m in groups}
    for i,calls in enumerate(sorted(components.values(),key=lambda c:sorted(c)[0])):
        calls=sorted(calls);key='DIRECT_COMPONENT_'+str(i+1).zfill(4)
        pointers=sorted({(menu_by_id[c]['file'],o['pointer_offset']) for c in calls for o in menu_by_id[c]['options']})
        component_rows.append(dict(id=key,groups=calls,pointers=[dict(file=f,pointer_offset=p) for f,p in pointers],
            scope='Known direct resolved calls only; indirect/unknown consumers not proven absent.'))
        for c in calls:
            menu_by_id[c]['shared_consumer_component']=key
            menu_by_id[c]['shared_consumer_closure_groups']=calls
    summary=dict(locked_MWo3_files=len(files),direct_calls=sum(f['direct_calls'] for f in files),
        resolved_groups=len(groups),unresolved_calls=len(unresolved),unique_option_pointer_fields=len(consumers),
        option_pointer_fields_with_multiple_groups=sum(len(c)>1 for c in consumers.values()),
        direct_components=len(component_rows),components_with_shared_groups=sum(len(c['groups'])>1 for c in component_rows),
        groups_with_complete_selected_PO_target_vector=sum(g['complete_target_group'] for g in groups),
        skipped_non_MWo3_files=len(skipped),runtime_verified=False)
    output=dict(summary=summary,scope_audit_sha256=sha(scope_path.read_bytes()),PO_catalog_sha256=scope['input_hashes']['catalogs'],
        files=files,groups=groups,unresolved_calls=unresolved,shared_consumer_components=component_rows,skipped_files=skipped,
        limitations=['Uses existing catalog_choice_menus.audit_file over every source-locked MWo3 BIN.',
            'Only direct JAL1D2F00 with complete constant a2..t3 list and zero terminator accepted.',
            'Unsupported instructions/loaded pointers/stack varargs/indirect calls remain unresolved.',
            'Connected components are direct-consumer closure, not full runtime reachability proof.',
            'Source JP/current PO targets preserved; no padding/wrap/target/recipe/profile writes.',
            'Actual style/font loaded state and pixel/row/timing fit remain experimental.'])
    (HERE/'choice_groups.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
