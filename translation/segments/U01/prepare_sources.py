"""Historical U01 draft; does not overwrite canonical targets."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('ui_draft_helper', ROOT / 'translation/segments/U02/prepare_sources.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
queue = json.loads((ROOT / 'analysis/segmentation/segments/U01.json').read_text(encoding='utf-8'))
tsv = dict((int(line.split('\t', 1)[0]), line.split('\t', 1)[1]) for line in (Path(__file__).parent / 'targets.tsv').read_text(encoding='utf-8').splitlines())
targets = {queue['unmarked'][index]['key']: target for index, target in tsv.items()}
pairs = {r['key']: r['record_offset'] - (0x680 if r['file'] == 'TITLE.BIN' else 0x80 if r['file'] == 'MCMENU.BIN' else 0) for r in queue['unmarked']}
memory = json.loads((ROOT / 'translation/scenes/memory_card_messages.json').read_text(encoding='utf-8'))
refs = [dict(file='MCMENU.BIN', key=f'MCMENU.BIN:record@0x{r["pointer_offset"]-4:08X}', source='translation/scenes/memory_card_messages.json', pointer_offsets=[r['pointer_offset']])
        for r in memory['entries'] if r['pointer_offset'] not in (0x4094, 0x40b4)]
assert len(refs) == 40
refs.append(dict(file='TITLE.BIN', key='TITLE.BIN:record@0x0000CE40', source='translation/chapter1/name_probe.json', source_entry_key='TITLE_PLAYER_SHINOHARA_PROFILE', pointer_offsets=[52804]))
reasons = {}
for index in range(7, 14):
    reasons[queue['unmarked'][index]['key']] = 'US omits source clear status and character-story relation. Preserve chapter number, PIL command and complete story-clear label. Dynamic field width pending.'
for index in range(15, 100):
    reasons[queue['unmarked'][index]['key']] = 'Compare complete JP/US map-location table. Retain matching US labels; restore original Japanese geography, room/floor/number and vicinity or functional detail where US localizes/omits it. Project readings are proposals, not official names.'
for index, reason in {
    6: 'JP explicitly says the name is not set; US Not decided omits name.',
    14: 'Source diagnostic specifies ten fullwidth characters. Preserve the number and width qualification; runtime visibility is unknown.',
    40: 'Source diagnostic is location name and eight characters; not US map name.',
    79: 'JP room03 differs from US003; preserve the exact source number, do not normalize it to nearby room003.',
    100: 'US Vibration ON OFF retained with readable slash; source ON/OFF unchanged.',
    101: 'JP sound output change is general; do not narrow it to US Stereo/Mono choices without actual menu proof.',
    103: 'Restore source color adjustment as well as brightness; US only brightness.',
    105: 'JP action restores defaults; use complete action label.',
    106: 'Return to previous screen, not necessarily the US Menu.',
    107: 'Restore button-assignment layout type rather than broad US Control Type.',
    108: 'US leaves Japanese operation inversion untranslated; translate generic control inversion without inventing axes.',
    116: 'Restore college second year plus murder-suspect role without adding specific guilt.',
    117: 'Restore three job changes absent in US; occupation remains taxi driver.',
    118: 'Restore original named school and first-year status; US only says high-school student.',
    119: 'JP gives amnesia and unknown descriptor; do not import US gender before disclosure. Exact fullwidth alignment requires actual profile.',
    120: 'Restore source male disaster survivor; US adds Capital Island, absent in this line.',
    128: 'Preserve the source two question marks, rather than US three.',
    129: 'JP says up to four characters each; retain exact source limit pending separate editor/defaults-engine task.',
    130: 'Restore JP four-character surname limit omitted by US; actual editor changes are separate.',
    131: 'Restore JP four-character given-name limit omitted by US; actual editor changes are separate.',
    132: 'Finish changing the name via END, as JP; no change to actual editor behavior.',
    133: 'Fixed source story title uses Shinohara project surname, not localized Harvell; not a replacement for dynamic PIL.',
    134: 'Fixed source story title uses Sudo project surname, not localized Helm; not a replacement for dynamic PIL.'
}.items():
    reasons[queue['unmarked'][index]['key']] = reason
for index in range(121, 127):
    reasons[queue['unmarked'][index]['key']] = 'JP explicitly says stage already cleared. Preserve already rather than a generic US Stage Complete label.'
helper.prepare('U01', targets, pairing_records=pairs, reasons=reasons, external_unmarked_dependencies=refs)
