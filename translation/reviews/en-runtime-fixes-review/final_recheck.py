"""Compact final recheck; reads current PO/spec and ten modified ISO targets."""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE=Path(__file__).parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as ec
from en_text_codec import encode_text,BUTTON_GLYPHS,FULLWIDTH_LATIN
from extract import iso_entries

def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    try:encode_text('\x7f')
    except ValueError:pass
    else:raise AssertionError('DEL accepted')
    assert FULLWIDTH_LATIN==frozenset('ＡＣＥＩＮＯＰＳＴＵＸ') and BUTTON_GLYPHS==frozenset('○×△□←→')
    for bad in ('◎','Ｆ','漢'):
        try:encode_text(bad)
        except UnicodeEncodeError:pass
        else:raise AssertionError('Unapproved glyph accepted')
    index,profiles,po=ec.load();spec,summary=ec.compile_current()
    old=ec.read(ROOT/'translation/reviews/full-playtest-scope/audit.json')
    keys=[r['key'] for r in old['rows'] if r['current_PO_EN']!=po[r['key']].msgstr]
    assert len(keys)==10
    recipe=ec.read(ec.RECIPE);compiled={(e['file'],e['id']):e for e in [*spec['entries'],*spec['executable_entries']]}
    report=ec.read(ROOT/'build/build_report.json');built=ec.read(ROOT/report['spec_source'])
    assert report['entries']==9510 and report['output_sha256']=='19f9bfe68a1e33ad31a49e4508183d3e15cd6bd847e9b0600553f0428aae8f6b'
    assert sha(json.dumps(built,ensure_ascii=False,sort_keys=True).encode())==report['spec_sha256']
    built_entries={(e['file'],e['id']):e for e in [*built['entries'],*built['executable_entries']]}
    records=[]
    for key in keys:
        u=index['units'][key];entry=compiled[u['file'],u['local_id']]
        assert entry==built_entries[u['file'],u['local_id']]
        assert ec.COMMANDS.findall(entry['target_en'])==ec.COMMANDS.findall(po[key].msgid)
        records.append(dict(key=key,JP=po[key].msgid,current_PO_EN=po[key].msgstr,compiled_EN=entry['target_en'],
            file=entry['file'],id=entry['id'],pointer_offsets=entry['pointer_offsets']))
    cart=next(r for r in records if r['key'].endswith('0x0009E8E0'))
    assert cart['current_PO_EN']=='[C,5]Stand in front of the cart and\npress [C,4]○[C,5] to grab it.'
    assert cart['compiled_EN'].count('\n')==1 and '[C,4]○[C,5]' in cart['compiled_EN']
    maps=[r for r in records if '/G02-B/' in r['key']]
    assert [r['current_PO_EN'] for r in maps]==['Disaster Center','Disaster Center 1F','Disaster Center 2F']
    examine=[]
    for section in ('entries','executable_entries'):
        for instruction in recipe[section]:
            key=instruction['unit'];settings=instruction.get('playtest_layout',{})
            if settings.get('method')=='whitespace_snapshot' and 'user-reported Examine hint' in settings.get('basis',''):
                u=index['units'][key];entry=compiled[u['file'],u['local_id']]
                assert entry['target_en'].count('\n')==1 and ec.normalized(entry['target_en'])==ec.normalized(po[key].msgstr)
                assert ec.COMMANDS.findall(entry['target_en'])==ec.COMMANDS.findall(po[key].msgid)
                examine.append(dict(key=key,compiled_EN=entry['target_en'],PO_unchanged=key not in keys))
    assert len(examine)==3 and all(r['PO_unchanged'] for r in examine)
    manifest=ec.read(ROOT/'manifests/jp.json');members={Path(r['path']).name:r for r in manifest['archives']['ROOT']}
    iso=Path(report['output_iso'])
    with iso.open('rb') as stream:
        disc={r['path']:r for r in iso_entries(stream)}
        for row in records:
            origin=disc['SLPS_256.06']['offset'] if row['file']=='SLPS_256.06' else disc['ROOT.DAT']['offset']+members[row['file']]['offset']
            target=encode_text(row['compiled_EN'])+b'\0'
            for pointer in row['pointer_offsets']:
                stream.seek(origin+pointer);address=struct.unpack('<I',stream.read(4))[0]
                relative=address-report['bank']['bank_va']
                assert 0<=relative<=report['bank']['bank_bytes']-len(target)
                stream.seek(disc['SLPS_256.06']['offset']+report['bank']['bank_file_offset']+relative)
                assert stream.read(len(target))==target
            row['actual_ISO_target_and_pointer_match']=True
    root_text=(ROOT/'scripts/build_chapter1.py').read_text(encoding='utf-8')
    assert 'map_label_font' not in root_text and 'apply_map_font' not in root_text
    result=dict(status='independent_final_recheck_passed',DEL_finding='closed',codec_fullwidth_allowlist='11 proven pause letters',
        current_PO_changes=10,reviewed_records=records,Examine_whitespace_only=examine,
        native_circle_preserved=True,map_short_labels_user_authorized=True,normal_map_font_no_extra_builder_font_hook=True,
        compile_entries=9510,bank_bytes=report['bank']['bank_bytes'],actual_ISO_modified_targets_read=10,
        reported_ISO_sha256=report['output_sha256'],whole_ISO_sha256_independently_rehashed_here=False,
        runtime_verified=False,ISO_written=False,
        limits=['Only ten changed targets read from actual ISO; parent performs full9510readback and whole-file SHA.',
            'No claim runtime fit/timing; image assets were checked in prior independent byte review.',
            'Map short-name choice explicitly authorized by user; not presented as full literal JP place-name translation.'],
        inputs={str(p.relative_to(ROOT)).replace('\\','/'):sha(p.read_bytes()) for p in [ec.RECIPE,ROOT/'scripts/en_text_codec.py',ROOT/'scripts/build_chapter1.py',ROOT/'scripts/prepare_map_graphics_probe.py']})
    (HERE/'final_recheck.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['status','DEL_finding','current_PO_changes','compile_entries','bank_bytes','actual_ISO_modified_targets_read']}))

if __name__=='__main__':main()
