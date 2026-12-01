"""Probe reported TMN lines and all nine district labels in a separate state."""
import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

from patch_map_savestate import patch_texture, pixel_address
from patch_tmn_savestate import render
from prepare_map_graphics_probe import prepare_map_archives, original

CHANGES = (
    (b'If you are evacuating and are near\nNirasawa Station,',
     b'If you are evacuating near\nNirasawa Station,'),
    (b'Damage from flooding in the city\ncontinues to spread.',
     b'Damage from flooding in the\ncity continues to spread.'),
    (b'Flooding has also begun east of the\nHaneshiro River,',
     b'Flooding has also begun east\nof the Haneshiro River,'),
    (b'so caution is needed near the East\nInterchange.',
     b'so caution is needed near\nthe East Interchange.'),
    (b'The western part of the city is now\nalmost completely submerged.',
     b"The city's west is now\nalmost completely submerged."),
)


def main():
    source, output = map(Path, sys.argv[1:])
    assert source.resolve() != output.resolve()
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    files, _ = prepare_map_archives()
    _, jp, entries = original('jp', 'TTBL/INFO.DAT')
    entry = entries['TEX/12523.TM2']; at, size = entry['offset'], entry['size']
    new_texture = files['TTBL/INFO.DAT'][at:at+size]
    # Reconstruct the previously integrated atlas: English slot0, eight Japanese slots.
    old_texture = bytearray(new_texture)
    begin, end = 64+50*72, 64+450*72
    old_texture[begin:end] = jp[at+begin:at+end]
    with zipfile.ZipFile(source) as archive:
        ee_before, gs_before = archive.read('eeMemory.bin'), archive.read('GS.bin')
        ee, gs = bytearray(ee_before), bytearray(gs_before)
        if new_texture in ee_before:
            old_texture = bytearray(new_texture)
        texture = patch_texture(ee, gs, bytes(old_texture), new_texture, pages=2)
        allowed_ee = set()
        for address in texture['ee_addresses']:
            allowed_ee.update(range(int(address, 16)+begin, int(address, 16)+end))
        gs_base = int(texture['gs_file_base'], 16)
        allowed_gs = {gs_base+pixel_address(x, y, 4, 2)//2 for y in range(50, 450) for x in range(144)}
        texts = []
        for old, new in CHANGES:
            assert len(new) <= len(old)
            assert len(new.split(b'\n')) == 2 and max(map(len, new.split(b'\n'))) <= 28
            positions = render(ee_before, new.decode('ascii'))
            assert bytes(c for c, _, _ in positions) == new.replace(b'\n', b'')
            assert all(0 <= y < 42 and 0 <= x and x+21 <= 300 for _, x, y in positions)
            hits, pos = [], 0
            while (pos := ee.find(old+b'\0', pos)) >= 0:
                hits.append(pos)
                replacement = (new+b'\0').ljust(len(old)+1, b'\0')
                ee[pos:pos+len(replacement)] = replacement
                allowed_ee.update(range(pos, pos+len(replacement)))
                pos += len(replacement)
            already_patched = False
            if not hits:
                already_patched = True
                pos = 0
                while (pos := ee.find(new+b'\0', pos)) >= 0:
                    hits.append(pos)
                    pos += len(new)+1
                if not hits:raise ValueError('Expected old or corrected TMN message not found')
            texts.append(dict(old=old.decode(), new=new.decode(), addresses=list(map(hex, hits)),
                              already_patched=already_patched,line_lengths=list(map(len, new.split(b'\n')))))
        delta_ee = {i for i, (a, b) in enumerate(zip(ee_before, ee)) if a != b}
        delta_gs = {i for i, (a, b) in enumerate(zip(gs_before, gs)) if a != b}
        assert delta_ee <= allowed_ee and delta_gs <= allowed_gs
        replacements = {'eeMemory.bin': ee, 'GS.bin': gs}
        with zipfile.ZipFile(output, 'w') as out:
            out.comment = archive.comment
            for info in archive.infolist():
                out.writestr(copy.copy(info), replacements.get(info.filename, archive.read(info)))
        with zipfile.ZipFile(output) as out:
            assert out.testzip() is None and out.namelist() == archive.namelist()
            for name in archive.namelist():
                assert out.read(name) == replacements.get(name, archive.read(name))
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_sha
    report = dict(source=str(source), source_sha256=source_sha, output=str(output),
                  output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  texts=texts, texture=texture, changed_ee_bytes=len(delta_ee),
                  changed_gs_bytes=len(delta_gs), other_members_and_CRC_verified=True,
                  runtime_verified=False)
    output.with_suffix('.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
