"""Historical draft only; refuses to overwrite manually reviewed JSON."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from check_global_segment_sources import original

OUT = Path(__file__).parent
assert not (OUT / 'messages.json').exists(), 'Never overwrite manual targets.'
research = json.loads((ROOT / 'translation/reviews/G03-W/bounded_scope.json').read_text(encoding='utf-8'))
jp = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
us = (ROOT / 'extracted/undub/disc/SLUS_215.01').read_bytes()
texts = [
    'Phew... My body feels warm.',
    'Phew, that was delicious...',
    'What do you wish to do?',
    'What do you wish to eat?',
    'Whom do you wish to eat with?',
    'This stove seems to be broken and unusable.',
    'Please select a topping.',
    "Phew, I'm warm now.\nThank you for the meal.",
    'Oh, this is my favorite.\nThank you for the meal.',
    "Oh, I'm not fond of this...\n...Thank you for the meal.",
    'You need fuel to warm up here.',
    'Please set "[WPI]" in place.',
    "You can't warm up because it hasn't been lit.",
    'Use an item that can light it\nto start the fire.',
    '"[WPI]" has been set as fuel.',
    "It's lit.",
    "It's lit.",
    "You can't light it because\nno fuel has been set in place.",
    'You can warm up here\nif you light it with an item.',
    "You can't warm up because\nthe taxi is badly damaged.",
    "You can't eat because\nyou have no ingredients.",
    "You can't eat because\nyou have no cooking utensils.",
    "You can't eat because\nyou have no ingredients or cooking utensils.",
    '"[V0][V1]" is ready.',
    '"[V0]" has been cooked.',
    "Phew... I'm warm now.",
    'Ah... That was delicious.',
    "Ugh... I'm full, but the taste...",
    'Huh?! That was surprisingly good.',
    "Phew, I'm full now.",
    "The taste wasn't quite right.",
    'That was surprisingly good.',
    "Ah... I'm warm now.",
    'It was very good.',
    '...Thank you.',
    "I'll eat by myself.",
    'Eat with %s.',
    'Give all the food to %s.',
    'Share with everyone.',
    'Put into "%s."',
    '"[V0][V1]" has been put\ninto "[V2]".',
    'This cannot be used in the tutorial.',
]
source_rows = research['core_entries'] + research['optional_container_extension']
assert len(texts) == len(source_rows) == 42
entries = []
for source_row, text in zip(source_rows, texts):
    row = original(jp, source_row['JP_source']['record_offset'])
    counterpart = source_row['US_source']
    row.update(file='SLPS_256.06', source_en=counterpart['text'],
               source_en_offset=counterpart['offset'], source_en_pointer_offsets=counterpart['pointer_offsets'],
               source_en_raw_hex=counterpart['raw_hex'],
               source_en_record_offset=counterpart['record_offset'],
               source_en_record_hex=us[counterpart['record_offset']:counterpart['record_offset']+32].hex(),
               pairing_basis=source_row['pair_status'], target_en=text,
               us_decision='retained' if text == counterpart['text'] else 'JP_correction_or_complete_English_edit',
               reason='Read with the full JP warming/eating group: preserve stated cause, effect, reaction, politeness, and exact dynamic-command order; US adds or omits information in several records. Full meaning retained without assuming window limits.',
               status='draft', timing='unknown', build_status='not_integrated', runtime_verified=False)
    entries.append(row)

def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

save('messages.json', dict(segment='G03-W', parent='G03', entries=entries))
deps = [dict(key=r['key'], source=r['preferred_authority']) for r in research['existing_cooking_dependencies']]
save('manifest.json', dict(segment='G03-W', parent='G03', source='translation/segments/G03-W/messages.json',
    required_keys=[r['key'] for r in entries]+[r['key'] for r in deps], external_dependencies=deps,
    scope_record_ranges=[[0x3064d0, 0x3069f0, 32], [0x344510, 0x344610, 32]],
    stage='draft', build_status='not_integrated', runtime_verified=False,
    scope_note='42 complete warming/eating/container records plus9authoritative cooking records; does not prove coverage of graphical buttons/save actions.',
    open_checks=research['questions']))
print('Draft G03-W:42 local records +9 external authorities; no game files changed.')
