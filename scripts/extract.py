"""Read-only ISO9660 and IREM FAT/DAT extraction; Python standard library only."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECTOR = 2048


def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def destination(base, name):
    target = (base / name.replace('\\', '/')).resolve()
    if not target.is_relative_to(base.resolve()) or target == base.resolve():
        raise ValueError(f'Unsafe output path: {name!r}')
    return target


def digest_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def copy_member(stream, offset, size, target):
    if offset < 0 or size < 0:
        raise ValueError('Negative extent')
    stream.seek(0, 2)
    if offset + size > stream.tell():
        raise ValueError(f'Extent outside source: {target}')
    if target.exists():
        raise FileExistsError(f'Refusing to overwrite {target}')
    target.parent.mkdir(parents=True, exist_ok=True)
    stream.seek(offset)
    checksum = hashlib.sha256()
    with target.open('xb') as output:
        remaining = size
        while remaining:
            block = stream.read(min(1024 * 1024, remaining))
            if not block:
                raise EOFError(target)
            output.write(block)
            checksum.update(block)
            remaining -= len(block)
    expected = checksum.hexdigest()
    if target.stat().st_size != size or digest_file(target) != expected:
        raise ValueError(f'Output verification failed: {target}')
    return expected


def iso_entries(stream):
    stream.seek(16 * SECTOR)
    pvd = stream.read(SECTOR)
    if pvd[:7] != b'\x01CD001\x01':
        raise ValueError('Expected ISO9660 primary volume descriptor')
    if int.from_bytes(pvd[128:130], 'little') != SECTOR:
        raise ValueError('Unsupported logical block size')
    visited = set()

    def walk(record, prefix=''):
        extent, size = u32(record, 2), u32(record, 10)
        if extent in visited:
            raise ValueError('Directory cycle')
        visited.add(extent)
        stream.seek(extent * SECTOR)
        data = stream.read(size)
        pos = 0
        while pos < len(data):
            length = data[pos]
            if not length:
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            entry = data[pos:pos + length]
            pos += length
            if len(entry) < 34:
                raise ValueError('Truncated directory record')
            ident = entry[33:33 + entry[32]]
            if ident in (b'\x00', b'\x01'):
                continue
            name = ident.decode('ascii').removesuffix(';1')
            path = f'{prefix}/{name}' if prefix else name
            if entry[25] & 128:
                raise ValueError('Multi-extent ISO files unsupported')
            if entry[25] & 2:
                yield from walk(entry, path)
            else:
                yield {'path': path, 'offset': u32(entry, 2) * SECTOR,
                       'size': u32(entry, 10)}
    return list(walk(pvd[156:156 + pvd[156]]))


def archive_entries(fat_path, dat_path):
    # Format reference: Souzooka/Raw-Data, Header.cs (see docs/tooling.md).
    header = fat_path.read_bytes()
    if len(header) < 256 or header[:4] != b'FAT ':
        raise ValueError(f'Invalid FAT: {fat_path}')
    count, table, names, base = (u32(header, o) for o in (4, 244, 248, 252))
    if not count:
        return []
    step = 12 if names == u32(header, 264) else 16
    if table + count * step > len(header):
        raise ValueError('FAT table outside header')
    entries = []
    seen = set()
    for i in range(count):
        start = table + i * step
        offset, size = u32(header, start), u32(header, start + 4)
        pointer = u32(header, start + step - 4)
        if pointer >= len(header):
            raise ValueError('Name pointer outside header')
        end = header.index(b'\0', pointer)
        name = header[pointer:end].decode('ascii').replace('\\', '/')
        if name.casefold() in seen:
            raise ValueError(f'Duplicate archive path: {name}')
        seen.add(name.casefold())
        if base + offset + size > dat_path.stat().st_size:
            raise ValueError(f'Archive extent outside DAT: {name}')
        entries.append({'path': name, 'offset': base + offset, 'size': size})
    return entries


def extract_entries(source, output, entries):
    # Validate all paths before creating any output.
    for entry in entries:
        target = destination(output, entry['path'])
        if target.exists():
            raise FileExistsError(f'Refusing to overwrite {target}')
    with source.open('rb') as stream:
        for entry in entries:
            target = destination(output, entry['path'])
            entry['sha256'] = copy_member(stream, entry['offset'], entry['size'], target)


def run(version, config):
    source = Path(config['path'])
    if not source.is_absolute():
        source = ROOT / source
    output = ROOT / 'extracted' / version
    report = ROOT / 'manifests' / f'{version}.json'
    if report.exists() or (output.exists() and any(output.rglob('*'))):
        raise FileExistsError(f'{version} already has extraction output; use a fresh destination')
    print(f'{version}: hashing source ISO...', flush=True)
    source_hash = digest_file(source)
    with source.open('rb') as stream:
        entries = iso_entries(stream)
        boot = next(e for e in entries if e['path'] == 'SYSTEM.CNF')
        stream.seek(boot['offset'])
        system_cnf = stream.read(boot['size']).decode('ascii')
        if config['boot'] not in system_cnf:
            raise ValueError('Unexpected game version')
    extract_entries(source, output / 'disc', entries)
    result = {'source': str(source.resolve()), 'source_size': source.stat().st_size,
              'source_sha256': source_hash, 'system_cnf': system_cnf,
              'disc': entries, 'archives': {}}
    for name, relative in [('ROOT', 'ROOT'), ('STR', 'STR/STR')]:
        dat = output / 'disc' / f'{relative}.DAT'
        fat = dat.with_suffix('.FAT')
        members = archive_entries(fat, dat)
        print(f'{version}: extracting {name}: {len(members)} files...', flush=True)
        extract_entries(dat, output / 'archives' / name, members)
        result['archives'][name] = members
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{version}: complete; all extracted files verified. Manifest: {report}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', choices=['jp', 'undub', 'all'])
    args = parser.parse_args()
    config = ROOT / 'project.local.json'
    if not config.exists():
        config = ROOT / 'project.json'
    sources = json.loads(config.read_text(encoding='utf-8'))['sources']
    for version in sources if args.version == 'all' else [args.version]:
        run(version, sources[version])
