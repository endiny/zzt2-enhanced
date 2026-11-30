"""Reproduce the read-only name-state audit; no ISO or game files are written."""
import hashlib
import csv
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    paths = {
        'jp': ROOT/'extracted/jp/disc/SLPS_256.06',
        'built': ROOT/'build/executables/SLPS_256.06',
        'title_jp': ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/TITLE.BIN',
        'title_us': ROOT/'extracted/undub/archives/ROOT/OVERLAY/DISC/TITLE.BIN',
    }
    data = {k: p.read_bytes() for k, p in paths.items()}

    def at(key, va):
        d = data[key]
        if d[:4] == b'MWo3':
            return va - struct.unpack_from('<I', d, 8)[0]
        phoff = struct.unpack_from('<I', d, 28)[0]
        count, stride = struct.unpack_from('<HH', d, 44)[0], struct.unpack_from('<H', d, 42)[0]
        for i in range(count):
            kind, off, start, _, size, *_ = struct.unpack_from('<8I', d, phoff+i*stride)
            if kind == 1 and start <= va < start+size:
                return off+va-start
        raise ValueError(hex(va))

    def word(key, va):
        return struct.unpack_from('<I', data[key], at(key, va))[0]

    def string(key, va):
        off = at(key, va)
        return data[key][off:data[key].index(0, off)].decode('cp932')

    # Raw words, independent of Capstone's treatment of EE instructions.
    checks = {
        'jp': {
            0x195078: 0x2442ffff, 0x195094: 0x0c07b218,
            0x1ec8a0: 0x8ca20008, 0x1ec890: 0x8c450000,
            0x1ecb4c: 0x26104350, 0x1ecb54: 0xaf90b99c,
            0x1ecbf4: 0x0c0b938c, 0x1ecbf8: 0x26640036,
            0x1ecbe0: 0x00431021, 0x1ecbdc: 0x000310c0,
            0x1ece54: 0x000718c0, 0x1ece5c: 0x00671821,
            0x1ece70: 0x24640036, 0x1ece80: 0xaca40008,
            0x1eb710: 0x24060008, 0x1eb724: 0x24060008,
            0x1eb73c: 0x24060008,
            0x1eca08: 0x080b8a7c, 0x1eca0c: 0x240636cb,
            0x1eca14: 0x080b8a7c, 0x1eca18: 0x240636cb,
            0x21bcbc: 0x0c07b280, 0x21bcc0: 0x24846130,
            0x21b5e4: 0x0807b284,
            0x2e4f20: 0x90a20000, 0x2e4f28: 0xa0620000,
        },
        'title_jp': {
            0x74deb4: 0x0c1d35bc, 0x74d6f0: 0x27bdff90,
            0x74d72c: 0x0c0b8aea, 0x74d730: 0x24060009,
            0x74d7a4: 0x24060008, 0x74d7b8: 0x24060008,
            0x74c6d8: 0x28410004, 0x74cbd8: 0x24060002,
            0x74cbdc: 0x00031840,
            0x74d5d0: 0x24060008, 0x74d5e8: 0x24060008,
            0x74d5d4: 0x27b70099, 0x74d63c: 0x0c07adb4,
        },
        'title_us': {
            0x74f440: 0x27bdffa0,
            0x74f488: 0x24060009,
            0x74f510: 0x24060008, 0x74f524: 0x24060008,
            0x74f544: 0x28620008, 0x74f550: 0x24030007,
        },
    }
    for key, sites in checks.items():
        for va, expected in sites.items():
            actual = word(key, va)
            assert actual == expected, (key, hex(va), hex(actual), hex(expected))
    build_report = json.loads((ROOT/'build/build_report.json').read_text(encoding='utf-8'))
    for va in checks['jp']:
        if word('built', va) != word('jp', va):
            patches = [p for p in build_report.get('engine_patches',[])
                       if p['id'].startswith('name_') and p['offset'] <= at('built',va)
                       < p['offset']+p['capacity']]
            assert len(patches)==1, ('unreported built code differs',hex(va))
            p=patches[0];off=p['offset']
            assert data['built'][off:off+p['capacity']].hex()==p['new_hex']
    assert struct.unpack_from('<7h', data['jp'], at('jp', 0x3a6318)) == (0,1,2,3,4,5,-1)
    assert [word('jp', v) for v in (0x3bda70,0x3bda78,0x3bda7c)] == [0x45cde0,0x195060,1]
    assert string('jp', 0x45cde0) == 'PIL'
    names = {}
    for key in ('jp', 'built'):
        names[key] = []
        for ident in range(6):
            ptrs = [word(key, 0x405ea8+ident*20+j*4) for j in range(3)]
            names[key].append([string(key, p) for p in ptrs])
    assert names['jp'][0] == ['篠原','篠原','一弥']
    assert names['built'][0] == ['Shinohara','Shinohara','Kazuya']
    runtime = json.loads((ROOT/'translation/chapter1/runtime_names.json').read_text(encoding='utf-8'))
    targets = {e['id']:e['target_en'] for e in runtime['entries']}
    glossary = {int(r['character_id']):r for r in csv.DictReader(
        (ROOT/'translation/glossary/names.csv').read_text(encoding='utf-8-sig').splitlines())}
    playable = []
    for ident in range(6):
        display,surname,given = [targets[f'CHAR_{ident:03}.{f}'] for f in ('display','surname','given')]
        full = given+' '+surname
        assert full == glossary[ident]['target_en']
        assert [display,surname,given] == names['built'][ident]
        playable.append(dict(id=ident, surname=surname, given=given, full=full,
                             surname_bytes=len(surname.encode('cp932')),
                             given_bytes=len(given.encode('cp932')),
                             full_bytes=len(full.encode('cp932')),
                             display=display, display_bytes=len(display.encode('cp932'))))
    # Model only the proven sequential strcpy loop, not the whole EE program.
    modeled = {}
    oversized = {}
    for key, rows in names.items():
        ram = bytearray(0xa2)
        for ident, row in enumerate(rows):
            for field, value in enumerate(row):
                raw = value.encode('cp932')+b'\0'
                start = field*0x36+ident*9
                ram[start:start+len(raw)] = raw
        modeled[key] = ram[0x36:ram.index(0, 0x36)].decode('cp932')
        oversized[key] = [dict(id=i, field=j, text=s, bytes=len(s.encode('cp932')))
                          for i,row in enumerate(rows) for j,s in enumerate(row)
                          if len(s.encode('cp932')) > 8]
    assert modeled['jp'] == '篠原'
    assert modeled['built'] == 'ShinoharaSaeki'
    report = {
        'input_sha256': {k: hashlib.sha256(v).hexdigest() for k,v in data.items()},
        'raw_instruction_checks': sum(map(len, checks.values())),
        'overlay_mapping': 'VA = header.u32[8] + file_offset (header included)',
        'names_display_surname_given': names,
        'unpatched_sequential_strcpy_model_surname0': modeled,
        'active_player_name_patch': build_report.get('player_name_patch'),
        'defaults_over_eight_bytes': oversized,
        'editable_character_ids': list(range(6)),
        'playable_name_lengths': playable,
        'max_payload_bytes': {f:max(r[f+'_bytes'] for r in playable)
                              for f in ('surname','given','full','display')},
        'state_base': '0x634350', 'state_size': '0x36cb',
        'save_state_copy': {'address':'0x666130', 'offset_in_block_65f900':'0x6830'},
        'limitation': 'Static checks; strcpy model deliberately omits name engine hooks to reproduce the original defect. No game, RAM, memory-card or savestate verification.',
    }
    out = ROOT/'analysis/names/state_audit.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f'{report["raw_instruction_checks"]} raw instruction checks passed; report: {out}')


if __name__ == '__main__':
    main()



