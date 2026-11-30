"""Read-only current-PO pointer-scope audit for explicit experimental playtest."""
import hashlib
import json
import sys
from collections import Counter,defaultdict
from pathlib import Path

HERE=Path(__file__).parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as ec

def sha(data):return hashlib.sha256(data).hexdigest()
def save(name,obj):(HERE/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
    index,profiles,po=ec.load();resolver=ec.Resolver(index['source_lock'])
    recipe=ec.read(ec.RECIPE)
    instructions=[(section,instruction) for section in ('entries','executable_entries') for instruction in recipe[section]]
    active={instruction['unit'] for _,instruction in instructions}
    ptr_rows=defaultdict(list);rows={}
    for key,unit in index['units'].items():
        row=po[key];reasons=[]
        try:
            offset,pointers=resolver.resolve(unit['file'],unit['jp'],unit['selector'])
        except Exception as error:
            offset=None;pointers=[];reasons.append('locator:'+str(error))
        if 'fuzzy' in row.flags:reasons.append('fuzzy')
        if not row.msgstr.isascii():reasons.append('non_ascii')
        if not row.msgstr.strip() and row.msgid.strip():reasons.append('nonempty_source_empty_target')
        if any(ord(c)<32 and c!='\n' for c in row.msgstr) or '\x7f' in row.msgstr:reasons.append('control_byte')
        jp_commands=ec.COMMANDS.findall(row.msgid);en_commands=ec.COMMANDS.findall(row.msgstr)
        if jp_commands!=en_commands:reasons.append('command_mismatch')
        if key.startswith('segments/X01/') or '/X01/' in (unit['source'] or ''):reasons.append('X01_excluded')
        result=dict(key=key,file=unit['file'],local_id=unit['local_id'],catalog=unit['catalog'],
            source=unit['source'],selector=unit['selector'],original_text_offset=offset,pointer_offsets=pointers,
            original_JP=unit['jp'],current_PO_EN=row.msgstr,current_PO_sha256=sha(row.msgstr.encode('utf-8')),
            JP_commands=jp_commands,EN_commands=en_commands,flags=row.flags,active_key=key in active,
            blocking_reasons=reasons,profile=unit.get('profile'),runtime_verified=False)
        rows[key]=result
        for ptr in pointers:ptr_rows[unit['file'],ptr].append(key)
    conflict_ptrs={ptr:keys for ptr,keys in ptr_rows.items() if len({po[key].msgstr for key in keys})>1}
    conflicts=[]
    for (file,ptr),keys in sorted(conflict_ptrs.items()):
        variants=defaultdict(list)
        for key in keys:variants[po[key].msgstr].append(key)
        conflicts.append(dict(file=file,pointer_offset=ptr,
            difference='whitespace_only' if len({ec.normalized(text) for text in variants})==1 else 'wording_or_commands',
            variants=[dict(EN=text,keys=ks,active_keys=[key for key in ks if key in active]) for text,ks in variants.items()]))
    for key,row in rows.items():
        row['conflicting_pointer_offsets']=[ptr for ptr in row['pointer_offsets'] if (row['file'],ptr) in conflict_ptrs]
        if row['conflicting_pointer_offsets']:row['blocking_reasons'].append('different_EN_on_same_pointer')
    active_ptrs=set()
    for section,instruction in instructions:
        key=instruction['unit'];u=index['units'][key]
        assert instruction['file']==u['file'] and instruction['selector']==u['selector']
        _,pointers=resolver.resolve(u['file'],u['jp'],u['selector'])
        active_ptrs.update((u['file'],ptr) for ptr in pointers)
    selected=[];covered=set(active_ptrs)
    candidates=[key for key,row in rows.items() if not row['blocking_reasons'] and key not in active]
    # Prefer broad selectors, then stable key order. Existing active bindings always win.
    candidates.sort(key=lambda key:(-len(rows[key]['pointer_offsets']),key))
    for key in candidates:
        row=rows[key];pointers={(row['file'],ptr) for ptr in row['pointer_offsets']}
        if pointers<=covered:continue
        if pointers&covered:
            row['blocking_reasons'].append('partial_pointer_overlap_requires_split_selector');continue
        selected.append(key);covered.update(pointers)
    selected_set=set(selected);canonical={}
    for key in [*sorted(active),*selected]:
        row=rows[key]
        for ptr in row['pointer_offsets']:canonical.setdefault((row['file'],ptr),key)
    aliases=[]
    for key,row in rows.items():
        choices=sorted({canonical[(row['file'],ptr)] for ptr in row['pointer_offsets'] if (row['file'],ptr) in canonical})
        exact=all((row['file'],ptr) in canonical and po[canonical[row['file'],ptr]].msgstr==po[key].msgstr for ptr in row['pointer_offsets'])
        if key not in active|selected_set and exact:
            aliases.append(dict(alias=key,canonical_keys=choices,file=row['file'],pointer_offsets=row['pointer_offsets']))
        row['selected_for_addition']=key in selected_set
        row['pointer_coverage_after_proposal']=all((row['file'],ptr) in covered for ptr in row['pointer_offsets'])
    preserved=ec.read(ROOT/'translation/segments/G03-G/manifest.json')['preserved_original_records']
    special=[]
    for item in preserved:
        assert not any((('SLPS_256.06',ptr) in ptr_rows) for ptr in item['pointer_offsets'])
        original=resolver.data('SLPS_256.06')
        assert original[item['offset']:item['offset']+len(bytes.fromhex(item['jp_raw_hex']))+1]==bytes.fromhex(item['jp_raw_hex'])+b'\0'
        record=bytes.fromhex(item['original_record_hex'])
        assert original[item['record_offset']:item['record_offset']+len(record)]==record
        special.append(dict(item,scope_status='outside_PO_no_target_original_preserved_not_integrated',original_bytes_checked=True))
    reason_counts=Counter(reason for row in rows.values() for reason in row['blocking_reasons'])
    summary=dict(PO_units=len(rows),current_recipe_entries=len(instructions),current_active_unique_keys=len(active),
        PO_pointer_fields=len(ptr_rows),current_active_pointer_fields=len(active_ptrs),
        selected_addition_keys=len(selected),selected_addition_pointer_fields=len(covered-active_ptrs),
        resulting_recipe_entry_count=len(instructions)+len(selected),resulting_pointer_fields=len(covered),
        exact_alias_units=len(aliases),conflict_pointer_fields=len(conflicts),
        conflict_whitespace_only=sum(c['difference']=='whitespace_only' for c in conflicts),
        unique_blocked_units=sum(bool(row['blocking_reasons']) for row in rows.values()),
        blocking_reason_counts=dict(reason_counts),special_preserved_outside_PO=len(special),
        X01_PO_units=sum('X01_excluded' in row['blocking_reasons'] for row in rows.values()),
        uncovered_PO_pointer_fields=len(set(ptr_rows)-covered),runtime_layout_verified=False,
        pointer_covered_PO_units=sum(row['pointer_coverage_after_proposal'] for row in rows.values()),
        uncovered_PO_units=sum(not row['pointer_coverage_after_proposal'] for row in rows.values()),
        covered_with_same_current_PO_target_units=sum(all((row['file'],ptr) in canonical and po[canonical[row['file'],ptr]].msgstr==po[key].msgstr for ptr in row['pointer_offsets']) for key,row in rows.items()),
        selected_source_equal_target_noop_units=sum(po[key].msgid==po[key].msgstr for key in selected),
        selected_units_with_commands=sum(bool(rows[key]['EN_commands']) for key in selected),
        selected_units_with_PIL=sum(any(token.startswith('[PIL,') for token in rows[key]['EN_commands']) for key in selected),
        selected_ASCII_bytes_with_NUL_max=max(len(po[key].msgstr.encode('ascii'))+1 for key in selected),
        selected_ASCII_bytes_with_NUL_over419=sum(len(po[key].msgstr.encode('ascii'))+1>419 for key in selected),
        candidate_policy='Experimental layout expressly allowed; structural/encoding/command/conflicting-target checks retained.')
    save('audit.json',dict(summary=summary,rows=list(rows.values()),conflicts=conflicts,exact_aliases=aliases,
        excluded_preserved_original_records=special,source_lock=index['source_lock'],
        input_hashes=dict(index=sha(ec.INDEX.read_bytes()),recipe=sha(ec.RECIPE.read_bytes()),
            catalogs={name:sha((ec.CATALOGS/name).read_bytes()) for name in sorted({u['catalog'] for u in index['units'].values()})}),
        limits=['Existing active recipe formatting is preserved; audit uses current PO raw EN for alias/conflict detection.',
            'Whitespace-only target differences are still explicit conflicts, not silently normalized.',
            'No claims of window fit, dispatch reachability, timing or full game coverage.',
            'Two nonprose-like G03 records have no PO targets and remain original; X01 is excluded.']))
    save('canonical_addition_keys.json',dict(keys=selected,summary=summary,
        policy='All structural-safe conflict-free raw-PO additions, with current active pointers retained; no layout acceptance.'))
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
