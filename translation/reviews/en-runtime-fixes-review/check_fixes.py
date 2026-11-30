"""Independent read-only byte/PO integration review of root runtime fixes."""
import copy
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE=Path(__file__).parent;ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'scripts')]
import en_catalog as ec
from prepare_inventory_menu_buttons import prepare_archives,original,texture,preview
from build_chapter1 import prepare
from en_text_codec import encode_text

def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    index,profiles,po=ec.load();spec,compilation=ec.compile_current()
    baseline=ec.read(ROOT/'translation/reviews/full-playtest-scope/audit.json')
    changes=[dict(key=r['key'],before=r['current_PO_EN'],after=po[r['key']].msgstr) for r in baseline['rows'] if r['current_PO_EN']!=po[r['key']].msgstr]
    fixes=[]
    for key,row in po.items():
        if not any(key.endswith('0x'+code) for code in ('002DA880','002DA8A0','002DA8C0','00306750','00306770','00306790')):continue
        unit=index['units'][key];old=ec.read(ROOT/unit['source'])
        for component in unit['path'][:-1]:old=old[component]
        entry=next(e for e in [*spec['entries'],*spec['executable_entries']] if e['id']==unit['local_id'] and e['file']==unit['file'])
        fixes.append(dict(key=key,JP=row.msgid,US=old.get('source_en'),current_EN=row.msgstr,
            compiled_EN=entry['target_en'],layout_assessment=entry.get('layout_assessment'),
            encoded_hex=encode_text(entry['target_en']).hex(),source_count_check=all(row.msgstr.count(c)<=row.msgid.count(c) for c in set(row.msgstr)&ec.EN_GLYPHS)))
    assert len(fixes)==6 and all(r['source_count_check'] for r in fixes)
    for row in fixes:
        if 'G03-A/' in row['key']:assert row['current_EN']==row['JP']
        else:
            assessment=row['layout_assessment'];assert assessment['rows']<=2
            assert all(w<=400 for w in assessment['estimated_line_pixels'])
    warm=ec.read(ROOT/'translation/ui/warm_menu_buttons.json')
    candidates,asset_report=prepare_archives(spec_path='translation/ui/warm_menu_buttons.json')
    _,jp,jmembers=original('jp','WARM.DAT','WARM');_,us,umembers=original('undub','WARM.DAT','WARM')
    candidate=candidates['WARM/WARM.DAT'];selected={r['member']:r for r in warm['textures']};spans=[];member_checks=[]
    for name,member in jmembers.items():
        a=member['offset'];z=a+member['size'];old=jp[a:z];new=candidate[a:z]
        if name not in selected:
            assert new==old;member_checks.append(dict(member=name,unchanged=True));continue
        donor_member=umembers[name];donor=us[donor_member['offset']:donor_member['offset']+donor_member['size']]
        info=texture(old,selected[name]);start,end=info['start'],info['end']
        assert new[:start]==old[:start] and new[end:]==old[end:]
        assert new[start:end]==donor[start:end]
        spans.append((a+start,a+end));member_checks.append(dict(member=name,header_preserved=True,payload_exact_US=True,tail_preserved=True))
        for edition,data in [('JP',old),('US',donor),('candidate',new)]:preview(data,info,HERE/(edition+'_'+Path(name).stem+'.png'))
    mask=set(i for start,end in spans for i in range(start,end))
    assert len(candidate)==len(jp) and all(a==b or i in mask for i,(a,b) in enumerate(zip(jp,candidate)))
    jpelf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();uself=(ROOT/'extracted/undub/disc/SLUS_215.01').read_bytes()
    uv_checks=[]
    for patch in warm['elf_uv_patches']:
        source=patch['source_record'];at=source['JP_record_file_offset'];other=source['US_record_file_offset']
        assert jpelf[at:at+20].hex()==source['JP_record_hex'] and uself[other:other+20].hex()==source['US_record_hex']
        old=bytes.fromhex(patch['old_hex']);new=bytes.fromhex(patch['new_hex'])
        assert patch['offset']==at+8 and jpelf[patch['offset']:patch['offset']+2]==old and uself[other+8:other+10]==new
        assert all(a==b for i,(a,b) in enumerate(zip(jpelf[at:at+20],uself[other:other+20])) if i not in (8,9))
        uv_checks.append(dict(id=patch['id'],JP_record_exact=True,US_record_exact=True,only_width_differs=True,old_width=int.from_bytes(old,'little'),new_width=int.from_bytes(new,'little')))
    def uv_catalog(data):
        found={}
        for at in range(0x2c0000,len(data)-20,4):
            tid=struct.unpack_from('<I',data,at)[0]
            if tid not in (12506,12507):continue
            u,v,w,h=struct.unpack_from('<4h',data,at+4)
            if 0<=u<280 and 0<=v<152 and 0<w<=280-u and 0<h<=152-v:
                key=(tid,u,v,h);assert key not in found
                found[key]=dict(offset=at,width=w,raw=data[at:at+20].hex())
        return found
    jp_uv,us_uv=uv_catalog(jpelf),uv_catalog(uself)
    assert set(jp_uv)==set(us_uv) and len(jp_uv)==20
    all_uv=[]
    for key in jp_uv:
        left,right=jp_uv[key],us_uv[key]
        differences=[i for i,(a,b) in enumerate(zip(bytes.fromhex(left['raw']),bytes.fromhex(right['raw']))) if a!=b]
        assert not differences or key[1:3]==(110,90) and differences==[8]
        all_uv.append(dict(texture=key[0],u=key[1],v=key[2],h=key[3],JP=left,US=right,different_record_bytes=differences))
    enabled=prepare(spec);without=copy.deepcopy(spec);without.pop('warm_menu_patch',None);disabled=prepare(without)
    assert enabled[0]==disabled[0] and enabled[1]==disabled[1] and enabled[3]==disabled[3]
    allowed={row['offset']+i for row in warm['elf_uv_patches'] for i in range(2)}
    delta=[i for i,(a,b) in enumerate(zip(enabled[2],disabled[2])) if a!=b]
    assert set(delta)<=allowed and len(enabled[2])==len(disabled[2])
    assert enabled[4][:-2]==disabled[4] and len(enabled[4])-len(disabled[4])==2
    try:
        encode_text('\x7f');del_rejected=False
    except ValueError:del_rejected=True
    record=dict(status='independent_file_review_passed_current_payloads_with_codec_DEL_followup' if not del_rejected else 'independent_file_review_passed_current_payloads',runtime_verified=False,ISO_written=False,
        compilation_summary=compilation,PO_changes_from_pre_runtime_fix_baseline=changes,reviewed_text_fixes=fixes,
        WARM=dict(asset_report=asset_report,member_checks=member_checks,UV_checks=uv_checks,
            all_20_native_UV_records=all_uv,
            exact_changed_ELF_byte_offsets=delta,builder_without_WARM_preserves_bank_overlays_and_other_patches=True),
        codec_DEL_rejected=del_rejected,limits=['No game visual/timing test.','Prior glyphnative evidence was authored by this reviewer; not counted as independent approval here.',
            'WARM JP/US source selection and all-outside-byte equality checked independently of supplied prose.',
            'Map-label fix handled by another reviewer; this receipt does not approve it.'])
    record['inputs']={str(path.relative_to(ROOT)).replace('\\','/'):sha(path.read_bytes()) for path in [
        ROOT/'scripts/en_text_codec.py',ROOT/'scripts/playtest_layout.py',ROOT/'scripts/en_catalog.py',ROOT/'scripts/global_text_bank.py',
        ROOT/'scripts/build_chapter1.py',ROOT/'scripts/check_en_iso_text.py',ROOT/'scripts/prepare_inventory_menu_buttons.py',
        ROOT/'translation/ui/warm_menu_buttons.json',ROOT/'translation/catalogs/en/segments/G03-A/messages.po',ROOT/'translation/catalogs/en/segments/G03-W/messages.po']}
    (HERE/'evidence.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(text_fixes=len(fixes),PO_changes=len(changes),WARM_selected=len(selected),other_members_preserved=len(jmembers)-len(selected),ELF_changed_bytes=delta,entries=enabled[-1]['entries'],bank=enabled[-1]['bank']['bank_bytes'])))

if __name__=='__main__':main()
