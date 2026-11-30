"""Historical G02 author drafts; original sources and reviewed targets untouched."""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from check_segment_sources import source
from check_global_segment_sources import original
from find_text import cstring

read = lambda p: json.loads((ROOT/p).read_text(encoding='utf-8'))
done = {r['key'] for p in ('analysis/segmentation/candidate_plan.json', 'translation/plan/en_common_text_review_checkpoint.json') for r in read(p)['entries']}
rows = [r for r in read('analysis/segmentation/segments/G02.json')['elf_records'] if r['key'] not in done]
assert len(rows) == 122
texts = [
'The Haneshiro River has burst its banks. Many people are reportedly missing\ndue to widespread flooding in the western part of the city.',
'An emergency evacuation order has been issued for the western part of the city.\nRescue teams have also begun rescue operations.',
'Do you wish to ride it?',
'You cannot get off here.',
'Do you wish to get off?',
'Yes', 'No',
'[C,5]Press the Action button to get on\nor off the jet ski.[C,15]',
'[C,5]You can also make a sudden stop\nby pressing the Cling button.[C,15]',
'Do you want to change the tire?', 'Yes', 'No',
'You cannot drive the vehicle.',
'No tires are available.',
"You're too far away to change the tire.",
"You can't get out while moving at speed.",
'[C,5]Your tires will go flat\nwhere there are glass shards.[C,15]',
'[C,5]A flat tire will slow you down.[C,15]',
'[C,5]To replace a flat tire, press the ○ button\nnext to another vehicle.[C,15]',
'[C,5]Collisions will cause increasing\ndamage to the taxi.[C,15]',
'[C,5]If it gets damaged, you can have it repaired\nby going to a repair shop.[C,15]',
"[C,5]If the taxi's windows break,\nyou will get wet in the rain.[C,15]",
'[C,5]You can open garbage cans\nwhile still inside the taxi.[C,15]',
'[C,5]After getting off the air mattress,\nyou can fold it up and carry it.[C,15]',
'Do you wish to use the boat?', 'Yes', 'No',
'Nirasawa Ward, Underground Facility 1, B4',
'Nirasawa Ward, Underground Facility 1, B4',
'Nirasawa Ward, Underground Facility 1, B4',
'Nirasawa Ward, Underground Facility 1, B3',
'Nirasawa Ward, Underground Facility 1, B1',
'Nirasawa Ward, Geo Section',
'PAPCO',
'Nirasawa Station Area',
'Nirasawa Station Area (North Side)',
'Inside Nirasawa Station',
'Nirasawa Station 2F',
'Nirasawa Station B1',
'Nirasawa Station B2',
'Tomisaka West Interchange',
'Kakinuma Service Area',
'Tomisaka East Interchange',
'Angelina', 'Angelina 1F', 'Angelina 2F', 'Angelina Area',
'Tsubaki Care Center',
'Tomisaka Civic Park',
'Central Geo Section 2',
'Tomisaka Station Area', 'Tomisaka Station', 'Tomisaka Station, Platform 4',
'Tomisaka Civic Disaster Center', 'Tomisaka Civic Disaster Center 1F', 'Tomisaka Civic Disaster Center 2F',
'Nirasawa Police Station', 'Nirasawa Police Station Detention Facility', 'Nirasawa Police Station Area',
'Geo City, Nirasawa Station Area', 'Nirasawa Station Area', 'Nirasawa Station B1', 'Nirasawa Station B2',
'Haneshiro River Tunnel Area', 'In Front of Haneshiro River Tunnel', 'Haneshiro River Tunnel',
'Residence Ichinotani', 'Residence Ichinotani 4F', 'Residence Ichinotani 1F', 'Residence Ichinotani Area', 'Residence Ichinotani B1', 'Residence Ichinotani B2',
'Angelina', 'Angelina 1F', 'Angelina 2F', 'Angelina Area',
'Okutomi Dam', 'Convenience Store Area', 'Nirasawa Geo Section', 'Nirasawa Police Station',
'Nirasawa Station Area', 'Inside Nirasawa Station', 'Nirasawa Station 2F', 'Nirasawa Station Underground Parking',
'Residence Ichinotani Area', 'Residence Ichinotani 4F', 'Residence Ichinotani 1F', 'Residence Ichinotani B1', 'Residence Ichinotani B2',
'Shintomi Pharmaceuticals Area', 'Shintomi Pharmaceuticals Repair Shop', 'Shintomi Pharmaceuticals New Drug Research Building B1',
'Shintomi Pharmaceuticals Headquarters 1F', 'Shintomi Pharmaceuticals Headquarters 2F',
'Izumi New Town', 'Izumi New Town', 'Tomisaka Commercial High School',
'Angelina', 'Angelina 1F', 'Angelina 2F', 'Angelina Area',
'Oshine Pass', 'Okutomi Dam', 'Tomisaka Station', 'Tomisaka Commercial High School',
'Tomisaka Commercial High School 1F', 'Tomisaka Commercial High School 2F', 'Tomisaka Commercial High School 3F',
'Convenience Store Area', 'Izumi New Town', 'Residence Ichinotani 4F', 'Izumi New Town',
'Angelina', 'Angelina 1F', 'Angelina 2F', 'Angelina Area',
'Room of the Man in White', 'The Room I Used to Live In',
'Central Geo Section 2', 'Central Geo Section 2', 'Substation', 'Tomisaka Station Area',
]
assert len(rows) == len(texts), (len(rows), len(texts))
jp, us = source('jp', 'disc/SLPS_256.06'), source('undub', 'disc/SLUS_215.01')
for seg, selected in [('G02-A', list(zip(rows, texts))[:27]), ('G02-B', list(zip(rows, texts))[27:])]:
    folder = ROOT/'translation/segments'/seg
    folder.mkdir(parents=True, exist_ok=True)
    assert not (folder/'messages.json').exists(), 'Never overwrite manual targets.'
    entries = []
    for candidate, text in selected:
        record = candidate['record_offset']
        row = original(jp, record)
        urecord = record+0x780
        offset = struct.unpack_from('<I', us, urecord+4)[0]-0xfef80
        en, encoded = cstring(us, offset)
        row.update(file='SLPS_256.06', target_en=text, source_en=en,
                   source_en_offset=offset, source_en_pointer_offsets=[urecord+4], source_en_raw_hex=encoded.hex(),
                   source_en_record_offset=urecord, source_en_record_hex=us[urecord:urecord+32].hex(),
                   pairing_basis='Complete JP/US groups read by content; exact source bindings checked after comparison, not offset-only matching.',
                   reason='Preserve complete JP cause/effect/conditions, actual place/number/floor and disclosure; retain good US when equivalent. No implicit truncation for layout.',
                   us_decision='retained' if en == text else 'JP_correction_or_contextual_English_edit',
                   classification='visible_text_candidate_consumers_pending', status='draft', timing='unknown')
        entries.append(row)
    manifest = dict(segment=seg, parent='G02', source=f'translation/segments/{seg}/messages.json',
                    required_keys=[r['key'] for r in entries], external_dependencies=[],
                    scope_record_ranges=[[r['record_offset'], r['record_offset'], 32] for r in entries],
                    status='draft', build_status='not_integrated', runtime_verified=False)
    for name, value in [('messages.json', dict(segment=seg, parent='G02', entries=entries)), ('manifest.json', manifest)]:
        (folder/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (folder/'scene-card.md').write_text(
        f'# {seg} — оставшийся общий ELF scope\n\n{len(entries)}новых записей. Автор root; независимый рецензент отдельно назначается.\n'
        'JP первичен, полные JP/US группы прочитаны; точные record/bytes/pointers/flags/NUL сохранены. '
        'Два уже готовых G02-выбора ride не копируются.\n'
        'Не подменять missing people смертью, не добавлять minimal-damage условие ремонта, '
        'сохранять Cling button вместо жестко заданного US R1, исходный ○ и colors.\n'
        'География JP и номера этажей/платформ сохраняются; Room of the Man in White не заменять раскрытым именем. '
        'Oshine/Kakinuma — проектные чтения, не официальное подтверждение. PAPCO fullwidth spacing не равно pixel spacing.\n'
        'Фактические consumer/ширина/динамика/буферы/pagination/timing неизвестны. Никакого ISO/active bank/RU/extracted. '
        'Генератор исторический, targets не перегенерировать.\n', encoding='utf-8')
    print(seg, len(entries), 'draft entries')
