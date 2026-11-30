"""Historic complete remaining G01 draft; never overwrite manual targets."""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from check_global_segment_sources import original
from check_segment_sources import source
from check_unmarked_text import structural_records
from find_text import cstring

OUT = Path(__file__).parent
assert not (OUT / 'items.json').exists()
jp, us = source('jp', 'disc/SLPS_256.06'), source('undub', 'disc/SLUS_215.01')
texts = {
0x2cd130: (96, 'December 24, 2010\nTomisaka Civic Disaster Center\nGuide: Ai Satonaka\n\n\n\n\n\n\n\nDear Sir or Madam,\n\nAt this busy time at the end of the year,\nI am delighted to hear of your continued prosperity.\n\nThank you very much for your recent visit\nto the Tomisaka Civic Disaster Center.\n\nWe have sent you a commemorative gift\nto mark your achievement of the title\n"Master of Survival."\nWe hope you will accept it.\n\nPlease take good care of yourself\nat this time of year.\n\nYours sincerely,'),
0x2cd150: (93, "[Geo's Tips 2]\n\nThis is a placeholder message."),
0x2cd170: (110, "[Geo's Tips 3]\n\nThis is a placeholder message."),
0x2cd1b0: (129, "21 Drug\nYear-End Appreciation Sale Now On!\n\nDuring the sale,\n35% OFF everything in store at the register!\nEarn double the usual points!!\n\nWe won't be beaten by other stores."),
0x2cd210: (79, 'PAPCO Flyer'),
0x2cd2d0: (133, "Negishi's Documents"),
0x2cd2f0: (233, '[Facility Guide]\nThe Tomisaka headquarters grounds of Shintomi\nPharmaceuticals contain three buildings:\nthe Headquarters Building, the Plant Cultivation\nFacility, and the New Drug Research Building.\n\nThe Headquarters Building handles the planning\nand development of new products, as well as\nsales, sales promotion, distribution,\nquality control, and other operations.\n\nThe Plant Cultivation Facility grows and studies\nmedicinal herbs from countries around the world.\n\nThe New Drug Research Building researches\nmedicines to cure difficult diseases\nsaid to have no effective remedy yet.\n\nSmoking is prohibited throughout our grounds.\nThank you for your cooperation.'),
0x2cd310: (172, 'It is written in difficult technical terminology.'),
}
docs = []
for record, (ident, text) in texts.items():
    row = original(jp, record)
    urecord = record + 0x780
    offset = struct.unpack_from('<I', us, urecord+4)[0]-0xfef80
    en, encoded = cstring(us, offset)
    row.update(key=f'ITEM_{ident:04}:read', file='SLPS_256.06', item_id=ident,
               source_record_key=f'SLPS_256.06:record@0x{record:08X}',
               source_en=en, source_en_offset=offset, source_en_pointer_offsets=[urecord+4],
               source_en_raw_hex=encoded.hex(), source_en_record_hex=us[urecord:urecord+32].hex(),
               source_en_pair_status='Author read full JP and US document groups by content, then checked exact original record bindings; offset not sole proof.',
               target_en=text, status='draft', timing='manual_read_candidate_unverified',
               reason='JP document complete; US additions/omissions/localized names corrected. Source placeholder messages remain explicit placeholders, not invented content.',
               questions=['Actual item acquisition and selected reader node not traced; direct definition association checked separately.',
                          'Ai Satonaka reading is proposed from JP, not officially verified; Master of Survival retains equivalent US title.',
                          'Real window widths, full dynamic sizes and page count/timing pending; no silent meaning shortening.'])
    docs.append(row)
unmarked = []
for file in ('IMENU_READ.BIN', 'ITEMREAD.BIN'):
    raw = source('jp', 'archives/ROOT/OVERLAY/DISC/'+file)
    uraw = source('undub', 'archives/ROOT/OVERLAY/DISC/'+file)
    for row in structural_records(raw, file):
        uoffset = struct.unpack_from('<I', uraw, row['record_offset']+4)[0]-struct.unpack_from('<I', uraw, 8)[0]
        en, encoded = cstring(uraw, uoffset)
        row.update(target_en='PAGE' if row['jp']=='ＰＡＧＥ' else '/', source_en=en,
                   source_en_offset=uoffset, source_en_pointer_offsets=[row['record_offset']+4], source_en_raw_hex=encoded.hex(),
                   source_en_pair_status='Full two-label viewer group JP/US read and exact original pointers verified.',
                   pairing_basis='Semantically matched complete viewer-label group.', status='draft',
                   jp_record_hex=raw[row['record_offset']:row['record_offset']+32].hex())
        unmarked.append(row)

def save(name, value):
    (OUT/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

save('items.json', dict(segment='G01', items=[], documents=docs))
save('scene.json', dict(segment='G01', groups=[]))
save('unmarked.json', dict(segment='G01', entries=unmarked, choice_groups=[]))
save('manifest.json', dict(segment='G01', scene_sources=['translation/segments/G01/scene.json'],
    unmarked_sources=['translation/segments/G01/unmarked.json'], item_source='translation/segments/G01/items.json',
    required_item_keys=[], required_document_keys=[r['key'] for r in docs], required_inventory_ui_keys=[],
    external_item_dependencies=[], external_document_dependencies=[], expected_queue_item_keys=[],
    status='draft', build_status='not_integrated', runtime_verified=False, active_build_manifest_changed=False))
print('G01 draft8documents+2viewer labels. All8inventory association candidates identified by exact source records.')
