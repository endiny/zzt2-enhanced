"""Record independent manual review of ITEM0538 and verify static request bytes."""
import json,hashlib,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from check_segment_sources import check
from find_text import cstring
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def main():
    item=next(r for r in read('translation/segments/S06/items.json')['items'] if r['key']=='ITEM_0538')
    original=next(r for r in read('analysis/items/global_catalog.json')['items'] if r['key']=='ITEM_0538')
    evidence=read('translation/segments/S06/reward-item-evidence.json');b=evidence['binding']
    raw=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/M1_06_00.BIN').read_bytes();assert hashlib.sha256(raw).hexdigest()==evidence['source_sha256']
    assert raw[b['code_offset']:b['code_offset']+len(bytes.fromhex(b['code_hex']))].hex()==b['code_hex']
    call,delay=struct.unpack_from('<II',raw,b['call_offset']);assert call==0x0c0727c0 and delay==0x2404021a
    base=struct.unpack_from('<I',raw,8)[0]
    mes=next(r for r in read('analysis/text/jp_messages.json') if r['file']=='M1_06_00.BIN' and r['id']=='MES_01_06_00_499_EVE')
    assert base+mes['text_pointer_offset']-4==0x78b440
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    guards={0x1c9f14:0x0c082098,0x208270:0x0080a02d,0x208350:0x0c070208,0x208354:0x0280202d,0x1c085c:0x3c020061,0x1c0860:0x00101880,0x1c0864:0x244265c0,0x1c0868:0x00431021,0x1c0870:0x8c420000,0x1c2e14:0x3c050061,0x1c2e1c:0x24a565c0,0x1c2e3c:0x00041880,0x1c2e4c:0xac680000}
    for va,w in guards.items():assert struct.unpack_from('<I',elf,va-0xfef80)[0]==w
    rows=[]
    for fld in ['name','description']:
        for edition,filename in [('jp','SLPS_256.06'),('source_en','SLUS_215.01')]:
            data=(ROOT/f'extracted/{"jp" if edition=="jp" else "undub"}/disc/{filename}').read_bytes();v=original[edition][fld]
            off=struct.unpack_from('<I',data,v['pointer_offset'])[0]-0xfef80;t,enc=cstring(data,off)
            assert off==v['offset'] and t==item[edition][fld]==v['text'] and enc.hex()==v['raw_hex']
        rows.append(dict(key='ITEM_0538.'+fld,jp=item['jp'][fld],target_en=item['target_en'][fld],source_en=item['source_en'][fld],manual_jp_review='completed',manual_english_read='completed',result='accepted',reason_ru='Имя海賊帽=Pirate Hat; описание возвращает広い/雄大な海, без добавленного US pirate captain. Реплика о шапке клоуна не меняет каноническое имя.'))
    save('supplemental_review.json',dict(segment='S06',reviewer='/root/author_s02',date='2026-11-28',coverage='Additional two fields only; previous292 already reviewed.',entries=rows,static_request_ID=538,static_request_verified=True,evidence_chain=['Prior dialogue recordVA0x78B440 maps to MES499.','CallVA0x74E18C JAL1C9F00 with ADDIU a0,zero,538 in delay slot.','1C9F00 forwards unchanged a0 to208260;208260 preserves it in s4 and calls1C0820 with thatID.','1C0820 indexes0x6165C0 by ID*4;1C2E10 initializes pointers by definition ID.'],raw_instruction_guards={hex(k):hex(v) for k,v in guards.items()},source_hashes={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'translation/segments/S06/items.json',ROOT/'translation/segments/S06/manifest.json',ROOT/'translation/segments/S06/reward-item-evidence.json',ROOT/'extracted/jp/disc/SLPS_256.06',ROOT/'extracted/undub/disc/SLUS_215.01']},meaning_accepted=True,item_binding_status='static_request538confirmed_runtime_result_pending',runtime_verified=False,layout_checked=False,iso_written=False))
    findings=read('translation/reviews/S06/findings.json')
    for q in findings['context_questions']:
        if q['key']=='MES_01_06_00_499_EVE':q.update(status='static_request538confirmed_runtime_result_pending',reason_ru='Независимо подтверждены байты вызова/цепьID538; получение и результат очереди в игре ещё не проверены.',supplement='translation/reviews/S06/supplemental_review.json')
    save('findings.json',findings);save('source-check-after-supplement.json',check('S06'))
    print('Accepted two additional ITEM0538 fields; static request538 verified; runtime remains pending.')
if __name__=='__main__':main()
