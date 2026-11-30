"""Create the initial editable translation experiment; never overwrite existing work."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INTRO = {1: 'The Geo Frontier Project, centered\non the Media Tower,',
 2: 'has created a vast underground\ncity here: "Geo City".',
 3: 'Geo City unites the surface\nand underground.',
 4: 'It has grown into a worthy model\nfor future urban planning.',
 5: 'Security and disaster measures\nare thorough,',
 11: 'and the city will continue to evolve.',
 12: "Despite the past few days'\nrecord rainfall,",
 13: 'nothing will happen in Geo City\nto alarm its residents.',
 14: 'No need to fear it sinking\ninto the sea.',
 6: 'As mayor when the project was planned,',
 7: 'and now as governor, he has\ndevoted great effort to it.',
 8: 'Governor Tanabe, a true hero of\nTomisaka, will now lead our toast.',
 9: 'Governor, if you please.',
 10: 'Please welcome him\nwith a round of applause.'}
SCENE = {257: 'Welcome to Geo City, and thank you\nfor coming out in this rain.',
 258: 'We were able to complete this\nunique underground city thanks to...',
 259: 'everyone who supported this project,\nand our skilled, trusted engineers...',
 260: 'and, above all, the cooperation\nof all the citizens who love this city.',
 261: 'As Governor, I intend to make\nthis city even more attractive.',
 897: 'Did you know? I hear Fujimiya\nis from a very rich family.',
 898: "That's quite interesting.",
 899: 'Yeah. Why not try marrying into money?',
 900: "Haha... I don't know.",
 901: 'Why is she working part-time?',
 902: "Who knows? Maybe a rich girl's whim.",
 903: "Hmm... I'm not interested.",
 904: "Really? Isn't that a little too cold?"}


def main():
    target = ROOT / 'translation/dialogue/intro_probe.json'
    if target.exists():
        raise FileExistsError(f'Refusing to overwrite editable translation: {target}')
    jp = json.loads((ROOT / 'analysis/text/jp_messages.json').read_text(encoding='utf-8'))
    en = {(r['file'], r['id']): r for r in json.loads(
        (ROOT / 'analysis/text/undub_messages.json').read_text(encoding='utf-8'))}
    entries = []
    for row in jp:
        file, ident = row['file'], row['id']
        targets = INTRO if file == 'M1_00_00.BIN' else SCENE if file == 'M1_01_00.BIN' else {}
        if not targets or not ident.endswith('_EVE'):
            continue
        number = int(ident.split('_')[4])
        if number not in targets:
            continue
        entries.append({'file': file, 'id': ident, 'offset': row['text_offset'],
                        'pointer_offsets': [row['text_pointer_offset']],
                        'expected_jp': row['text'], 'source_en': en[(file, ident)]['text'],
                        'target_en': targets[number],
                        'kind': 'choice_and_spoken' if file == 'M1_01_00.BIN' and number in (898, 901, 903)
                        else 'message'})
    assert len(entries) == len(INTRO) + len(SCENE)
    target.write_text(json.dumps({'name': 'intro_probe_v2', 'language': 'en',
                                 'strategy': 'in_place_with_zero_padding', 'entries': entries},
                                ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Created {target}: {len(entries)} entries, including 3 choice records.')


if __name__ == '__main__':
    main()
