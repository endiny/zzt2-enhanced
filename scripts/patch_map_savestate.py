"""Patch only two locked map textures in both EE RAM and swizzled GS VRAM.

PSMT8/PSMT4 address bit permutations are checked against PCSX2 GSTables.cpp:
https://github.com/PCSX2/pcsx2/blob/master/pcsx2/GS/GSTables.cpp
No framebuffer, CLUT, GS registers, emulator structures or screenshot edits.
"""
import argparse
import copy
import hashlib
import json
import struct
import zipfile

from prepare_map_graphics_probe import original, prepare_map_archives


def pixel_address(x, y, bits, pages=1):
    """Return byte (PSMT8) or nibble (PSMT4) offset from the texture base."""
    if bits == 8:
        block = ((x >> 4) & 1) | (((y >> 4) & 1) << 1) | (((x >> 5) & 1) << 2) | (((y >> 5) & 1) << 3) | (((x >> 6) & 1) << 4)
        col = ((x & 1) << 2) | ((x & 2) << 3) | ((((x >> 2) ^ (y >> 1) ^ (y >> 2)) & 1) << 5) | ((x & 8) >> 2) | ((y & 1) << 3) | ((y & 2) >> 1) | ((y & 4) << 4) | ((y & 8) << 4)
        return (y // 64 * pages + x // 128) * 8192 + block * 256 + col
    if bits != 4:
        raise ValueError('Unsupported texture format')
    block = ((y >> 4) & 1) | (((x >> 5) & 1) << 1) | (((y >> 5) & 1) << 2) | (((x >> 6) & 1) << 3) | (((y >> 6) & 1) << 4)
    col = ((x & 1) << 3) | ((x & 2) << 4) | ((((x >> 2) ^ (y >> 1) ^ (y >> 2)) & 1) << 6) | ((x & 8) >> 2) | ((x & 16) >> 2) | ((y & 1) << 4) | ((y & 2) >> 1) | ((y & 4) << 5) | ((y & 8) << 5)
    return (y // 128 * pages + x // 128) * 16384 + block * 512 + col


def values(texture):
    w, h = struct.unpack_from('<HH', texture, 36)
    bits = {4: 4, 5: 8}[texture[35]]
    return w, h, bits, [texture[64+i] if bits == 8 else
                        (texture[64+i//2] >> (4*(i % 2))) & 15 for i in range(w*h)]


def patch_texture(ee, gs, old, new, pages=1):
    w, h, bits, before = values(old)
    _, _, _, after = values(new)
    ib = struct.unpack_from('<I', old, 24)[0]
    assert new[:64] == old[:64] and new[64+ib:] == old[64+ib:]
    # This supplied state is GS format9, 425-byte prefix, 4MiB VRAM, 84-byte tail.
    if len(gs) != 4194813 or struct.unpack_from('<I', gs)[0] != 9:
        raise ValueError('Unexpected GS state layout')
    vram_begin, vram_end = 425, 425+4*1024*1024
    positions = [pixel_address(x, y, bits, pages) for y in range(h) for x in range(w)]
    def read(base, position):
        return gs[base+position] if bits == 8 else (gs[base+position//2] >> (4*(position % 2))) & 15
    block_width = 16 if bits == 8 else 32
    # A transparent first tile occurs at many VRAM offsets. Search using the
    # most distinctive complete tile, then validate the entire image as before.
    anchors=[]
    for y0 in range(0,h-15,16):
        for x0 in range(0,w-block_width+1,block_width):
            block=bytearray(256)
            for y in range(16):
                for x in range(block_width):
                    address=pixel_address(x,y,bits);value=before[(y+y0)*w+x+x0]
                    if bits==8:block[address]=value
                    else:block[address//2]|=value<<(4*(address%2))
            anchors.append((len(set(block)),bytes(block),pixel_address(x0,y0,bits,pages)//(1 if bits==8 else 2)))
    if not anchors:raise ValueError('Texture has no complete GS block')
    _,block,anchor_offset=max(anchors,key=lambda a:a[0])
    matches, start = [], vram_begin
    while (start := gs.find(block, start)) >= 0:
        base=start-anchor_offset
        end = base+max(positions)//(1 if bits == 8 else 2)+1
        if base >= vram_begin and end <= vram_end and all(read(base, p) == value for p, value in zip(positions, before)):
            matches.append(base)
        start += 1
    if len(matches) != 1:
        raise ValueError(f'Expected one exact GS texture, found {matches}')
    base = matches[0]
    for address, value in zip(positions, after):
        if bits == 8:
            gs[base+address] = value
        else:
            at, shift = base+address//2, 4*(address % 2)
            gs[at] = (gs[at] & ~(15 << shift)) | (value << shift)
    assert all(read(base, p) == value for p, value in zip(positions, after))
    matches_ee, start = [], 0
    while (start := ee.find(old, start)) >= 0:
        matches_ee.append(start)
        start += len(old)
    if not matches_ee:
        raise ValueError('Exact source TIM2 not found in EE RAM')
    for address in matches_ee:
        ee[address:address+len(new)] = new
    return dict(width=w, height=h, bits=bits, gs_file_base=hex(base),
                pages_per_row=pages,
                ee_addresses=list(map(hex, matches_ee)),
                all_source_and_target_texels_verified=w*h,
                header_and_palette_unchanged=True)


def main():
    from pathlib import Path
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        raise ValueError('Keep source state unchanged')
    source_sha = hashlib.sha256(args.source.read_bytes()).hexdigest()
    candidates, _ = prepare_map_archives()
    _, source, entries = original('jp', 'TTBL/INFO.DAT')
    with zipfile.ZipFile(args.source) as archive:
        ee_before, gs_before = archive.read('eeMemory.bin'), archive.read('GS.bin')
        ee, gs = bytearray(ee_before), bytearray(gs_before)
        report = []
        for number in (12521, 12554):
            entry = entries[f'TEX/{number}.TM2']; at, size = entry['offset'], entry['size']
            old, new = source[at:at+size], candidates['TTBL/INFO.DAT'][at:at+size]
            report.append(dict(member=entry['path'], **patch_texture(ee, gs, old, new)))
        allowed_ee, allowed_gs = set(), set()
        for item in report:
            w, h, bits = item['width'], item['height'], item['bits']
            for address in item['ee_addresses']:
                begin = int(address, 16)+64
                allowed_ee.update(range(begin, begin+w*h*bits//8))
            base = int(item['gs_file_base'], 16)
            allowed_gs.update(base+pixel_address(x, y, bits, item['pages_per_row'])//(1 if bits == 8 else 2)
                              for y in range(h) for x in range(w))
        assert all(i in allowed_ee for i, (a, b) in enumerate(zip(ee_before, ee)) if a != b)
        assert all(i in allowed_gs for i, (a, b) in enumerate(zip(gs_before, gs)) if a != b)
        replacements = {'eeMemory.bin': ee, 'GS.bin': gs}
        with zipfile.ZipFile(args.output, 'w') as output:
            output.comment = archive.comment
            for info in archive.infolist():
                output.writestr(copy.copy(info), replacements.get(info.filename, archive.read(info)))
        with zipfile.ZipFile(args.output) as output:
            assert output.testzip() is None and output.namelist() == archive.namelist()
            for name in archive.namelist():
                assert output.read(name) == replacements.get(name, archive.read(name))
    assert hashlib.sha256(args.source.read_bytes()).hexdigest() == source_sha
    report = dict(source=str(args.source), source_sha256=source_sha,
                  output=str(args.output), output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
                  textures=report, changed_ee_bytes=sum(a != b for a, b in zip(ee_before, ee)),
                  changed_gs_bytes=sum(a != b for a, b in zip(gs_before, gs)),
                  zip_crc_and_all_members_verified=True, runtime_verified=False)
    args.output.with_suffix('.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
