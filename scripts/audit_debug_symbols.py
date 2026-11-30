"""Read-only audit of extracted ELF, MWo3 and IOP containers."""
import json
import re
import struct
from pathlib import Path

from extract import archive_entries

ROOT = Path(__file__).resolve().parents[1]


def zstr(data, offset):
    end = data.find(b'\0', offset)
    return data[offset:end if end >= 0 else len(data)].decode('ascii', 'replace')


def elf(data):
    assert data[:7] == b'\x7fELF\x01\x01\x01'
    h = struct.unpack_from('<16sHHIIIIIHHHHHH', data)
    off, step, count, names_index = h[6], h[11], h[12], h[13]
    assert step >= 40 and off + step * count <= len(data)
    sections = [struct.unpack_from('<10I', data, off + i * step) for i in range(count)]
    ns = sections[names_index]
    names = data[ns[4]:ns[4] + ns[5]]
    result = {'elf_type': h[1], 'sections': [], 'symbols': []}
    for s in sections:
        name = zstr(names, s[0])
        assert s[1] == 8 or s[4] + s[5] <= len(data)
        if name or s[1] in (2, 11):
            result['sections'].append({'name': name, 'type': s[1], 'size': s[5]})
        if s[1] in (2, 11) and s[5]:
            assert s[9] >= 16 and s[5] % s[9] == 0
            st = sections[s[6]]
            strings = data[st[4]:st[4] + st[5]]
            for pos in range(s[4], s[4] + s[5], s[9]):
                n, value, size, info, other, index = struct.unpack_from('<IIIBBH', data, pos)
                result['symbols'].append({'name': zstr(strings, n), 'value': value,
                                          'size': size, 'type': info & 15, 'section': index})
    result['debug_sections'] = [s for s in result['sections']
                                if s['name'].startswith(('.debug', '.zdebug', '.stab')) and s['size']]
    return result


def diagnostics(data):
    strings = list(re.finditer(rb'[ -~]{5,}\x00', data))
    sources = [m for m in strings if re.search(rb'\.(?:c|cpp|h)(?:\x00|[:(])', m.group())]
    return [{'offset': m.start(), 'text': m.group()[:-1].decode('ascii')} for m in sources]


def main():
    report = {}
    for region in ('jp', 'undub'):
        root = ROOT / 'extracted' / region
        rows = {'elf': [], 'overlays': [], 'sidecar_names': []}
        for p in sorted(root.rglob('*')):
            if not p.is_file():
                continue
            if p.suffix.lower() in ('.map', '.sym', '.dbg', '.pdb', '.elf'):
                rows['sidecar_names'].append(str(p.relative_to(ROOT)))
            with p.open('rb') as stream:
                magic = stream.read(4)
            if magic not in (b'\x7fELF', b'MWo3'):
                continue
            data = p.read_bytes()
            name = str(p.relative_to(ROOT))
            if magic == b'\x7fELF':
                rows['elf'].append({'file': name, **elf(data)})
            else:
                code, initialized, bss = struct.unpack_from('<III', data, 12)
                rows['overlays'].append({'file': name, 'size': len(data),
                    'code_field': code, 'data_field': initialized, 'bss': bss,
                    'extra_after_declared_payload': len(data) - (64 + code + initialized),
                    'embedded_elf_offsets': [m.start() for m in re.finditer(b'\x7fELF', data)],
                    'debug_markers': [s.decode() for s in
                        (b'.symtab', b'.strtab', b'.debug', b'.stab') if s in data],
                    'source_strings': diagnostics(data)})
        p = root / 'disc/IOP/IOP.DAT'
        data = p.read_bytes()
        for entry in archive_entries(p, p):
            start, size = entry['offset'], entry['size']
            rows['elf'].append({'file': str(p.relative_to(ROOT)), 'member': entry['path'],
                                'offset': start, **elf(data[start:start + size])})
        p = root / 'disc/IOP/IOPRP300.IMG'
        data = p.read_bytes()
        # ROMDIR begins at 0 here. Each entry: name[10], extinfo_size u16, size u32.
        pos = start = 0
        while data[pos:pos + 10].strip(b'\0'):
            name = zstr(data[pos:pos + 10], 0)
            size = struct.unpack_from('<I', data, pos + 12)[0]
            assert start + size <= len(data)
            member = data[start:start + size]
            if member.startswith(b'\x7fELF'):
                rows['elf'].append({'file': str(p.relative_to(ROOT)), 'member': name,
                                    'offset': start, **elf(member)})
            start += (size + 15) & ~15
            pos += 16
        report[region] = rows
        es, ovs = rows['elf'], rows['overlays']
        print(region, 'ELFs:', len(es), 'overlays:', len(ovs),
              'named symbols:', sum(bool(s['name']) for e in es for s in e['symbols']),
              'debug sections:', sum(bool(e['debug_sections']) for e in es),
              'overlay trailing bytes:', sorted(set(o['extra_after_declared_payload'] for o in ovs)),
              'overlays with source names:', sum(bool(o['source_strings']) for o in ovs))
        for e in es:
            if e['symbols'] or e['debug_sections']:
                print(e.get('member', e['file']), 'symbols', len(e['symbols']),
                      'debug', e['debug_sections'])
    out = ROOT / 'analysis/debug-symbols.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
