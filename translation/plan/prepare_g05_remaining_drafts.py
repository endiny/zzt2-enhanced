"""Historical author draft preparation. Refuses to overwrite any target file."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from extract_names import read_table

GROUPS = {
    'G05-C': [49, 50, 51, 52, *range(54, 62)],
    'G05-D': list(range(64, 81)),
    'G05-E': [90, 91, 92, 93, *range(95, 111)],
    'G05-F': [*range(111, 122), 123, 124, 126],
    'G05-G': [*range(143, 149), *range(168, 174), 176, 177, 178],
    'G05-H': [17, 18],
}
T = {
17: ('Male Student', 'Male Student Who Looks Distressed', 'Male Student Who Looks Distressed'),
18: ('Male Student', 'Worn-Out Male Student', 'Worn-Out Male Student'),
49: ('Security', 'Security', 'Security'),
50: ('Middle-Aged Woman', 'Evacuating Middle-Aged Woman', 'Evacuating Middle-Aged Woman'),
51: ('NPC116', 'NPC116', 'NPC116'),
52: ('NPC117', 'NPC117', 'NPC117'),
54: ('Officer', 'Police Officer Guiding Evacuees', 'Officer'),
55: ('Prison Guard', 'Prison Guard', 'Prison Guard'),
56: ('Officer', 'Police Officer on Patrol', 'Officer'),
57: ('Man', 'Male Party Guest', 'Male Guest'),
58: ('Woman', 'Female Party Guest', 'Female Guest'),
59: ('Chef', 'Chef', 'Chef'),
60: ('Geo', 'Geo', 'Geo'),
61: ('Janitor', 'Cleaning Lady', 'Cleaning Lady'),
64: ('Man', 'Selfish Male Guest', 'Male Guest 2'),
65: ('Woman', 'Woman', 'Woman'),
66: ('Man', 'Man', 'Man'),
67: ('Man', 'Man', 'Man'),
68: ('Citizen', 'Citizen', 'Citizen'),
69: ('Citizen', 'Citizen', 'Citizen'),
70: ('Station Manager', 'Station Manager', 'NPC135'),
71: ('Rescue Crew', 'Friendly Rescue Worker', 'Friendly Rescue Worker'),
72: ('Rescue Crew', 'Calm Rescue Worker', 'Calm Rescue Worker'),
73: ('Man', 'Fujimiya Family Butler', 'Fujimiya Family Butler'),
74: ('Man', 'Fujimiya Family Driver', 'Fujimiya Family Driver'),
75: ('Group of Men and Women', 'Group of Men and Women', 'Group of Men and Women'),
76: ('Group of Men and Women', 'Group of Men and Women', 'Group of Men and Women'),
77: ('Group of Men and Women', 'Group of Men and Women', 'Group of Men and Women'),
78: ('Press Crew', 'Busy-Looking Press Crew', 'Busy-Looking Press Crew'),
79: ('Press', 'Three-Person Guest Group E', 'Three-Person Guest Group E'),
80: ('Newscaster', 'Newscaster', 'Newscaster'),
90: ('Man', 'Man Who Looks Knowledgeable', 'Man Who Looks Knowledgeable'),
91: ('Man', 'Tired-Looking Man', 'Tired-Looking Man'),
92: ('Woman', 'Young Female Guide', 'Guide'),
93: ('Instructor Geo', 'Instructor Geo', 'Instructor Geo'),
95: ('Rescue Crew', 'Courageous Rescue Worker', 'Courageous Rescue Worker'),
96: ('Patient', 'Moaning Patient', 'NPC161'),
97: ('Patient', 'Patient in Apparent Distress', 'NPC162'),
98: ('Refugee', 'Refugee Who Looks Cold', 'NPC163'),
99: ('Refugee', 'Impatient Refugee', 'NPC164'),
100: ('Refugee', 'Strong-Willed Refugee', 'NPC165'),
101: ('Patient', 'Tired-Looking Patient', 'NPC166'),
102: ('Nurse', 'Nurse', 'NPC167'),
103: ('Refugee', 'Tired-Looking Refugee', 'NPC168'),
104: ('Circus Troupe Member', 'Circus Troupe Member', 'NPC169'),
105: ('Emergency Patient', 'Emergency Patient Needing Treatment', 'NPC170'),
106: ('Refugee', 'Steadfast Refugee', 'NPC171'),
107: ('Refugee', 'Resigned Refugee', 'NPC172'),
108: ('Officer', 'Stern-Looking Police Officer', 'NPC173'),
109: ('Officer', 'Kind-Looking Police Officer', 'NPC174'),
110: ('Officer', 'Police Officer with a Nasty Gaze', 'NPC175'),
111: ('Middle-Aged Woman', 'Exhausted Middle-Aged Woman', 'NPC176'),
112: ('Old Lady', 'Unflappable Old Lady', 'NPC177'),
113: ('Old Man', 'Patiently Enduring Old Man', 'NPC178'),
114: ('Ringmaster', 'Ringmaster', 'NPC179'),
115: ('Female College Student', 'Optimistic Female College Student', 'NPC180'),
116: ('Female College Student', 'Self-Righteous Female College Student', 'NPC181'),
117: ('Man', 'Hot-Tempered Man', 'NPC182'),
118: ('Man', 'Man Who Looks Unwell', 'NPC183'),
119: ('Father', 'Father with a Desperate Look', 'NPC184'),
120: ('Mother', 'Worried-Looking Mother', 'NPC185'),
121: ('Kid', 'Child Lying Weakly', 'NPC186'),
123: ('Convenience Store Clerk', 'Worry-Prone Convenience Store Clerk', 'Convenience Store Clerk A'),
124: ('Convenience Store Clerk', 'Meddlesome Convenience Store Clerk', 'Convenience Store Clerk B'),
126: ('Male Teacher', 'Male Teacher', 'Male Teacher'),
143: ('Lost Child', 'Crying and Screaming Lost Child', 'Crying and Screaming Lost Child'),
144: ('Officer', 'Police Officer on Guard Duty', 'Police Officer on Guard Duty'),
145: ('Officer', 'Cheerful Police Officer', 'Cheerful Police Officer'),
146: ('Officer', 'Shy Police Officer', 'Shy Police Officer'),
147: ('Man', "Tanabe's Close Aide", "Tanabe's Close Aide"),
148: ('Man', "Tanabe's Right-Hand Man", "Tanabe's Right-Hand Man"),
168: ('Man', 'Male Guest', 'Male Guest'),
169: ('Man', 'Male Guest', 'Male Guest'),
170: ('Man', 'Male Guest', 'Male Guest'),
171: ('Man', 'Male Guest', 'Male Guest'),
172: ('Man', 'Male Guest', 'Male Guest'),
173: ('Man', 'Male Guest', 'Male Guest'),
176: ('Woman', 'Female Guest', 'Female Guest'),
177: ('Drunk', 'Drunk', 'Drunk'),
178: ('Person on the Phone', "Fujimiya's Father", "Fujimiya's Father"),
}
assert set(T) == {i for ids in GROUPS.values() for i in ids}
for seg in GROUPS:
    assert not (ROOT / f'translation/segments/{seg}/names.json').exists(), seg
jp, us = read_table('jp'), read_table('undub')
fields = ('display', 'surname', 'given')
data = {v: (ROOT / 'extracted' / v / 'disc' / f).read_bytes()
        for v, f in [('jp', 'SLPS_256.06'), ('undub', 'SLUS_215.01')]}

def binding(v, row, index):
    pointer = row['table_offset'] + 8 + 4 * index
    text = row[fields[index]]
    return dict(table_offset=row['table_offset'], flags=row['flags'], pointer_offset=pointer,
                pointer_va=struct.unpack_from('<I', data[v], pointer)[0],
                offset=row['string_offsets'][index], text=text, raw_hex=text.encode('cp932').hex(),
                table_record_hex=data[v][row['table_offset']:row['table_offset']+20].hex())

for seg, ids in GROUPS.items():
    folder = ROOT / 'translation/segments' / seg
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for ident in ids:
        for index, field in enumerate(fields):
            j, u = binding('jp', jp[ident], index), binding('undub', us[ident], index)
            text = T[ident][index]
            marker = text.startswith('NPC') or (ident, field) in [(64, 'given'), (79, 'surname'), (79, 'given'), (123, 'given'), (124, 'given')]
            reason = ('Good US matches JP in this precise field; retained.' if text == u['text'] else
                      'Restore exact JP role/detail or original disclosure level omitted/changed by US; preserve generic display separately. No invented proper identity. See full JP/US and context questions.')
            if marker:
                reason += ' Literal source marker/designator retained or width-normalized; visibility not established, no invented identity.'
            entries.append(dict(key=f'CHAR_{ident:03}.{field}', character_id=ident, field=field,
                                jp=j, source_en=u, target_en=text,
                                us_decision='retained' if text == u['text'] else 'JP_correction',
                                reason=reason, classification='literal_marker_visibility_unknown' if marker else 'role_or_name_candidate',
                                status='draft', timing='manual_candidate_runtime_unverified'))
    manifest = dict(segment=seg, parent='G05', source=f'translation/segments/{seg}/names.json',
                    character_ids=ids, required_keys=[r['key'] for r in entries],
                    original_sha256={v: hashlib.sha256(b).hexdigest() for v, b in data.items()},
                    stage='draft', build_status='not_integrated', runtime_verified=False,
                    open_checks=['Full independent JP/US review then English edit and JP recheck of changes.',
                                 'Actual consumers, field selection, availability, width/buffers/global aliases unknown.',
                                 'Literal NPC/internal suffix markers do not prove visible character identities.',
                                 'Role meanings needing context:50age/familiarity;74car duty;79internal group;92guide;96moaning;106/107demeanor;112mettle;121lying state.'])
    for name, value in [('names.json', dict(segment=seg, parent='G05', entries=entries)), ('manifest.json', manifest)]:
        (folder / name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (folder / 'scene-card.md').write_text(
        f'# {seg} — ограниченная группа общих ролей\n\n'
        f'Полные ID: {ids}; {len(entries)}полей display/surname/given. Автор root, независимый рецензент C.\n'
        'JP первичен, US по полному ID. Подробности не переносить в generic display. '
        'Источник роли не доказывает consumer Give или одновременную доступность NPC.\n'
        'Literal NPC-маркеры/цифры/буквы сохраняются и классифицируются отдельно; не давать выдуманные имена.\n'
        'Полные исходные строки/точные bindings/причины в names.json. Вопросы в manifest, '
        'read-only контекст reviews/G05-preparation/JP_scope.json. Это не независимое approval новых EN.\n'
        'Generic source fields не раскрывают родство/имя раньше JP. Хороший US сохранён; грубые/негативные определения не смягчать.\n'
        'Реальные ширина/буферы/пагинация/timing/consumer pending; пользовательская будущая обратная связь не означает fit.\n'
        'Никаких silent shortenings, ISO/active bank/RU/extracted не менять. '
        'Генератор translation/plan/prepare_g05_remaining_drafts.py — исторический, отказывается перезаписывать targets.\n', encoding='utf-8')
    print(seg, len(entries), 'draft fields')
