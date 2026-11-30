"""Read-only S01 consumer evidence from current PO and original JP/US bytes.

Only this review directory receives output. No profile/build/translation writes.
"""
import hashlib
import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'scripts'))
from en_catalog import load,Resolver
from find_text import messages
from catalog_choice_menus import audit_file,word,signed16,transfer,step

def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def scan(data,base,records):
    code_end=0x40+struct.unpack_from('<I',data,12)[0]
    ins={at:word(data,at) for at in range(0x40,code_end,4)}
    branch_entries=set()
    for at,w in ins.items():
        op=w>>26
        if op in (1,4,5,6,7,20,21,22,23) or op in (16,17,18,19) and (w>>21)&31==8:
            branch_entries.add(at+4+signed16(w)*4)
        elif op==2:branch_entries.add(((w&0x3ffffff)<<2)-base)
    found=[];all_targets=Counter()
    for call,w in ins.items():
        if w>>26!=3:continue
        target=(w&0x3ffffff)<<2;all_targets[target]+=1
        start=max(0x40,call-0x100)
        for at in range(start,call,4):
            if transfer(ins[at]):start=at+8
        start=max([start,*[at for at in branch_entries if start<=at<=call]])
        regs=[None]*32;regs[0]=0
        for at in range(start,call,4):step(regs,ins[at])
        if transfer(word(data,call+4)):continue
        step(regs,word(data,call+4))
        hits=[dict(register=index,record_offset=value-base,keys=records[value-base]) for index,value in enumerate(regs[4:12],4) if value is not None and value-base in records]
        if hits:found.append(dict(call_offset=call,call_va=base+call,target_va=target,block_start=start,code_hex=data[start:call+8].hex(),argument_constants=regs[4:12],record_arguments=hits,proof='Bounded straight constant slice after previous control-transfer/delay slot and direct branch entries; indirect/loaded references unresolved.'))
    return found,[dict(target_va=k,direct_calls=v) for k,v in all_targets.most_common()]

def main():
    index,profiles,po=load();resolver=Resolver(index['source_lock'])
    units=[(k,u) for k,u in index['units'].items() if u['source'] in ('translation/segments/S01/scene.json','translation/segments/S01/unmarked.json')]
    assert len(units)==207
    file='M1_02_00.BIN';jp=resolver.data(file);base=struct.unpack_from('<I',jp,8)[0]
    by_record=defaultdict(list);rows=[]
    for key,unit in units:
        offset,refs=resolver.resolve(file,unit['jp'],unit['selector'])
        assert len(refs)==1
        rec=refs[0]-4;by_record[rec].append(key)
        en=po[key].msgstr
        rows.append(dict(po_id=key,local_id=unit['local_id'],catalog=unit['catalog'],file=file,record_offset=rec,record_va=base+rec,pointer_offset=refs[0],source_text_offset=offset,jp=unit['jp'],target_en_from_current_PO=en,profile=unit.get('profile'),profile_metadata=profiles.get(unit.get('profile')),source_flags=word(jp,rec),source_record_hex=jp[rec:rec+32].hex(),JP_explicit_LF_rows=unit['jp'].count('\n')+1,EN_explicit_LF_rows=en.count('\n')+1,EN_ascii_bytes_with_NUL=len(en.encode('ascii'))+1 if en.isascii() else None,timing='unknown',runtime_verified=False))
    calls,all_calls=scan(jp,base,by_record)
    by_key=defaultdict(list)
    for call in calls:
        for arg in call['record_arguments']:
            for key in arg['keys']:by_key[key].append(dict(target_va=call['target_va'],call_offset=call['call_offset'],argument_register=arg['register']))
    choices=audit_file(file)
    choice_records={o['record_offset'] for c in choices['resolved'] for o in c['options']}
    for row in rows:
        row['direct_record_argument_calls']=by_key[row['po_id']]
        row['choice_membership_static']=row['record_offset'] in choice_records
        row['consumer_class']='direct_choice_option' if row['choice_membership_static'] else 'record_argument_consumer_pending' if by_key[row['po_id']] else 'unresolved_static_consumer'
    jpelf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    guards=[]
    for name,start,end in [('message_queue_wrapper',0x1d06d0,0x1d0740),('message_queue_add',0x1d0740,0x1d0898),('choice_varargs',0x1d2f00,0x1d30c8),('choice_add_measure',0x1d3190,0x1d32b0),('line_measure',0x193520,0x193660)]:
        guards.append(dict(name=name,VA_start=start,VA_end_exclusive=end,file_offset=start-0xfef80,original_hex=jpelf[start-0xfef80:end-0xfef80].hex()))
    save('source_consumer_evidence.json',dict(file=file,source_sha256=hashlib.sha256(jp).hexdigest(),load_base=base,code_size=struct.unpack_from('<I',jp,12)[0],po_catalog_sha256={u['catalog']:hashlib.sha256((ROOT/'translation/catalogs/en'/u['catalog']).read_bytes()).hexdigest() for _,u in units},records=rows,record_constant_calls=calls,direct_call_histogram=all_calls,choice_evidence=choices,ELF_sha256=hashlib.sha256(jpelf).hexdigest(),native_instruction_guards=guards,limitations=['Static bounded argument evidence only; no actual runtime paths or overlay-load proof.','Unknown timing remains unknown for all rows.','Explicit LF counts are not physical rows or pages.','No physical width/capacity/profile approved.']))
    print(json.dumps(dict(records=len(rows),MES=sum('MES_' in r['local_id'] for r in rows),unmarked=sum('record@' in r['local_id'] for r in rows),choice_calls=len(choices['resolved']),choice_unique_records=len(choice_records),constant_record_calls=len(calls),records_with_constant_consumer=sum(bool(r['direct_record_argument_calls']) for r in rows),consumer_classes=dict(Counter(r['consumer_class'] for r in rows)),constant_consumer_targets=dict(Counter(hex(c['target_va']) for c in calls))),indent=2))

if __name__=='__main__':main()
