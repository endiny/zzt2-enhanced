"""Validate and export the separate, version-bound JP/EN 60 FPS core probe.

Never changes ISO, game files, emulator configuration or memory cards.
Incomplete transfers require --allow-incomplete and are not release artifacts.
"""
import argparse
from collections import defaultdict
import functools
import hashlib
import json
import operator
from pathlib import Path
import struct

from extract import iso_entries

ROOT = Path(__file__).resolve().parents[1]
DELTA = 0xFEF80
RESERVE = 0x1000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def crc(data):
    # PCSX2 ElfObject::GetCRC: XOR of complete little-endian words, not CRC32.
    return functools.reduce(operator.xor, (x[0] for x in struct.iter_unpack('<I', data[:len(data)//4*4])), 0)


def jump(address, link=False):
    if address & 3 or not 0 <= address < 0x10000000:
        raise ValueError('Invalid jump target')
    return (0x0C000000 if link else 0x08000000) | address >> 2


def memory_writes(elf, heap):
    """Own JP implementations for folded-out US conversions; reserve before heap."""
    writes = {}
    next_va = heap

    def emit(words):
        nonlocal next_va
        address = next_va
        for word in words:
            writes[next_va] = word
            next_va += 4
        return address

    def put(va, expected, value):
        actual = struct.unpack_from('<I', elf, va - DELTA)[0]
        if actual != expected:
            raise ValueError(f'JP helper guard failed at {va:08X}: {actual:08X}')
        if va in writes:
            raise ValueError('Duplicate helper site')
        writes[va] = value

    # Spline product -> product/2. The scratch FPU register is caller-saved;
    # this is the final calculation before the function returns.
    for site, original, end, store in [
        (0x104084, 0x46010002, 0x104094, 0xE6000044),
        (0x1043FC, 0x46000802, 0x10440C, 0xE4800044),
        (0x1044AC, 0x46000802, 0x1044BC, 0xE4800044),
    ]:
        stub = emit([original, 0x3C013F00, 0x44811000, 0x46020002, jump(end), store])
        put(site, original, jump(stub))
        put(site+4, 0x10000002, 0)
        if struct.unpack_from('<I', elf, site+8-DELTA)[0] != store:
            raise ValueError('Map spline store guard differs')
    # Fourth map spline: f1 is no longer needed after the product; keep f2 intact.
    site = 0x105154
    stub = emit([0x46000802, 0x3C013F00, 0x44810800, 0x46010002, jump(0x10515C), 0xE4800044])
    put(site, 0x46000802, jump(stub))
    put(site+4, 0xE4800044, 0)

    # Camera spline: scale the increment, keeping the accumulated position.
    for site, original, store in [(0x1748BC, 0x46000800, 0xE4600000),
                                  (0x17B3F4, 0x46000800, 0xE4600000)]:
        stub = emit([0x3C013F00, 0x44811000, 0x46020002, original, jump(site+8), store])
        put(site, original, jump(stub))
        put(site+4, store, 0)

    # Animation transition duration: double a2, preserving the original call's ra.
    anim = emit([0x00063040, jump(0x327900), 0])
    alternate_anim = emit([0x00063040, jump(0x327660), 0])
    for site, target in [(0x144D50, anim), (0x145278, anim),
                         (0x1F68FC, anim), (0x1F6B84, anim), (0x24E8D4, anim)]:
        put(site, jump(0x327900, True), jump(target, True))
    put(0x144D80, jump(0x327660, True), jump(alternate_anim, True))
    put(0x109CDC, 0x0220302D, 0x00113040)  # a2=s1*2 for map object animation

    # Native JP voiced-dialogue setters: scale explicit and default frame counts
    # by two. US uses a different three-times conversion and different data VAs.
    for start, field, default in [(0x199060,0x161E,0x8AFC),(0x199090,0x15F0,0x8AF8)]:
        old = [0x04800004,0,0x3C03003E,0x10000003,0xA4640000|field,
               0x1000FFFC,0x8F840000|default,0x03E00008,0]
        new = [0x04800005,0,0x00042040,0x3C03003E,0x03E00008,
               0xA4640000|field,0x8F840000|default,0x1000FFFA,0]
        for i,(before,after) in enumerate(zip(old,new)):
            put(start+i*4,before,after)
    # Non-voiced auto-advance interval (same native branch-delay design as US).
    put(0x1990F4,0,0x00042040)

    # Camera transition durations stored as float frame counts. Following lw
    # becomes a harmless delay slot; resume after it, not at it.
    for site, source, delay in [(0x1702A4, 0, 0x8F82B670),
                               (0x170550, 0, 0x8F82B670),
                               (0x17F4EC, 20, 0x8F83B670)]:
        add = 0x46000000 | source << 16 | source << 11  # add.s f0,fsource,fsource
        old = 0xE44003F8 | source << 16
        stub = emit([add, jump(site+8), 0xE44003F8])
        put(site, old, jump(stub))
        if struct.unpack_from('<I', elf, site+4-DELTA)[0] != delay:
            raise ValueError('Camera duration delay slot differs')

    # Dialogue gating before any stack/saved-register modification. Keep choices
    # and all states except the normal speed=2 path at the original update rate.
    timer = emit([0])
    hi, lo = (timer+0x8000) >> 16, timer & 0xFFFF
    stub_va = next_va
    # null a0 -> original entry; normal text speed=2 -> one update per two calls.
    resume = stub_va + 15*4
    gate = [0x1080000E, 0, 0x8C820198, 0x24030002, 0x1443000A,
            0x3C010000 | hi, 0x8C220000 | lo, 0x30430001,
            0x24420001, 0xAC220000 | lo, 0x10600004, 0,
            0x03E00008, 0, 0,
            0x27BDFF70, jump(0x193CA8), 0xFFBF0070]
    emit(gate)
    assert resume == stub_va + 60
    put(0x193CA0, 0x27BDFF70, jump(stub_va))
    put(0x193CA4, 0xFFBF0070, 0)

    # Reserve the scratch area from all three heap initializers. No PT_LOAD,
    # bank, original BSS clearing, or on-disk bytes are changed.
    new_heap = heap + RESERVE
    for hi_va, low_va, reg in [(0x1001D0, 0x1001D8, 4), (0x2D031C, 0x2D0320, 2)]:
        old_hi = 0x3C000000 | reg << 16 | (heap+0x8000) >> 16
        old_lo = 0x24000000 | reg << 21 | reg << 16 | heap & 0xFFFF
        put(hi_va, old_hi, 0x3C000000 | reg << 16 | (new_heap+0x8000) >> 16)
        put(low_va, old_lo, 0x24000000 | reg << 21 | reg << 16 | new_heap & 0xFFFF)
    put(0x43A334, heap, new_heap)  # file 0x33B3B4 + DELTA
    if next_va > heap + RESERVE:
        raise ValueError('Scratch reserve exhausted')
    return writes, {'base': heap, 'end': next_va, 'heap_start': new_heap, 'bytes_reserved': RESERVE,
                    'dialogue_gate': stub_va, 'dialogue_timer': timer}


def overlay_conditions(name, base, count):
    encoded = name.encode('ascii') + b'\0'
    if len(encoded) % 2:
        encoded += b'\0'
    pairs = list(struct.iter_unpack('<H', encoded))
    result = []
    for i, (value,) in enumerate(pairs):
        skip = count + len(pairs) - i - 1
        if skip > 255:
            raise ValueError('Conditional block too long')
        result.append(f'patch=1,EE,E0{skip:02X}{value:04X},extended,{base+0x20+i*2:08X}')
    return result


def prepare(recipe, report, manifest, allow_incomplete=False):
    if recipe['status'] != 'complete' and not allow_incomplete:
        raise ValueError('Transfer is incomplete: use --allow-incomplete only for a core probe')
    iso = Path(report['output_iso'])
    with iso.open('rb') as stream:
        disc = {r['path']: r for r in iso_entries(stream)}
        e = disc['SLPS_256.06']
        stream.seek(e['offset'])
        elf = stream.read(e['size'])
        if sha(elf) != recipe['target_elf_sha256']:
            raise ValueError('Unsupported translated ELF; revalidate against the new build')
        originals = (ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        if sha(originals) != recipe['jp_sha256']:
            raise ValueError('JP source hash differs')
        by_file = defaultdict(list)
        for r in recipe['records']:
            by_file[r['file']].append(r)
        inputs = {'SLPS_256.06': sha(elf)}
        boot = {}
        overlays = []
        checks = []
        for file, rows in sorted(by_file.items()):
            if file == 'SLPS_256.06':
                data, base = elf, DELTA
            else:
                members = [m for m in manifest['archives']['ROOT'] if Path(m['path']).name == file]
                if len(members) != 1:
                    raise ValueError('Nonunique overlay: '+file)
                member = members[0]
                stream.seek(disc['ROOT.DAT']['offset']+member['offset'])
                data = stream.read(member['size'])
                base = struct.unpack_from('<I', data, 8)[0]
                inputs[file] = sha(data)
                if inputs[file] != recipe['target_overlay_sha256'].get(file):
                    raise ValueError('Unsupported translated overlay: '+file)
                if data[0x20:0x20+len(file)+1] != file.encode('ascii')+b'\0':
                    raise ValueError('Overlay name differs: '+file)
            seen = set()
            for r in sorted(rows, key=lambda r:r['va']):
                va, size = r['va'], r['size']
                if size not in (2,4) or va % size or not 0 <= va-base <= len(data)-size:
                    raise ValueError('Invalid patch range')
                offsets = set(range(va,va+size))
                if seen & offsets:
                    raise ValueError('Overlapping records')
                seen |= offsets
                if int.from_bytes(data[va-base:va-base+size], 'little') != r['before']:
                    raise ValueError(f'Patch guard/conflict: {file}:{va:08X}')
                checks.append({'file':file, 'va':va, 'size':size})
                if file == 'SLPS_256.06':
                    boot[va] = (size,r['after'])
            if file != 'SLPS_256.06':
                overlays.append((file,base,sorted(rows,key=lambda r:r['va'])))
    scratch, scratch_info = memory_writes(elf, report['bank']['heap_start'])
    for va,value in scratch.items():
        if va in boot:
            raise ValueError(f'Helper collides with transfer at {va:08X}')
        boot[va] = (4,value)
    title = '60 FPS - INCOMPLETE CORE PROBE'
    lines = ['gametitle=Zettai Zetsumei Toshi 2 - English JP build', '',
             '// Based on Souzooka PR629, commit '+recipe['upstream_commit'],
             '// JP port: experimental; not a complete conversion. See included report.',
             '// ELF SHA256: '+sha(elf),
             '// Enable or disable only with a full game restart; load a memory-card save.',
             '// Do not transfer emulator savestates between 30 and 60 FPS.', '',
             '['+title+']', 'author=Souzooka (US base); zzt2-enhanced (JP core probe)',
             'description=[INCOMPLETE / Restart required] Core test only. Not validated for a playthrough. See 60fps_report.json.', '']
    for va,(size,value) in sorted(boot.items()):
        lines.append(f'patch=0,EE,{va:08X},{"word" if size==4 else "short"},{value:08X}')
    for file,base,rows in overlays:
        for start in range(0,len(rows),80):
            chunk = rows[start:start+80]
            lines += ['', '// '+file] + overlay_conditions(file,base,len(chunk))
            for r in chunk:
                prefix = 0x20000000 if r['size']==4 else 0x10000000
                lines.append(f'patch=1,EE,{r["va"]|prefix:08X},extended,{r["after"]:08X}')
    result = dict(status=recipe['status'], runtime_verified=False, elf_crc=f'{crc(elf):08X}',
                  input_sha256=inputs, guarded_records=len(checks), boot_writes=len(boot),
                  overlay_writes=sum(len(rows) for _,_,rows in overlays),
                  pending_mapping_rows=len(recipe['pending']),
                  withheld_atomic_records=len(recipe['atomic_groups_withheld']),
                  scratch=scratch_info, upstream_commit=recipe['upstream_commit'])
    return '\n'.join(lines)+'\n', result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-incomplete', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT/'build/patches')
    args = parser.parse_args()
    read = lambda path: json.loads((ROOT/path).read_text(encoding='utf-8'))
    recipe = read('translation/patches/en/60fps/transfer.json')
    text, report = prepare(recipe, read('build/build_report.json'), read('manifests/jp.json'), args.allow_incomplete)
    args.output.mkdir(parents=True, exist_ok=True)
    patch = args.output/f'SLPS-25606_{report["elf_crc"]}.pnach'
    patch.write_text(text, encoding='utf-8', newline='\n')
    report['pnach_sha256'] = sha(patch.read_bytes())
    (args.output/'60fps_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'patch':str(patch), **report}, ensure_ascii=False))


if __name__ == '__main__':
    main()
