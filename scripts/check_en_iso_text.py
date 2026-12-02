"""Read back every compiled EN pointer and NUL-terminated target from the ISO."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from extract import digest_file, iso_entries
from en_text_codec import encode_text

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return Path(path).read_text(encoding='utf-8')


def verify(spec, report, manifest):
    canonical = json.dumps(spec, ensure_ascii=False, sort_keys=True).encode()
    if hashlib.sha256(canonical).hexdigest() != report['spec_sha256']:
        raise ValueError('Build report and specification differ')
    iso = Path(report['output_iso'])
    actual_sha = digest_file(iso)
    if actual_sha != report['output_sha256'] or iso.stat().st_size != report['iso_bytes']:
        raise ValueError('ISO hash/size differs from build report')
    entries = [*spec['entries'], *spec['executable_entries']]
    if len(entries) != report['entries']:
        raise ValueError('Entry count differs from build report')
    checks = []
    with iso.open('rb') as stream:
        disc = {row['path']: row for row in iso_entries(stream)}
        elf = disc['SLPS_256.06']
        bank = report['bank']
        native_slots = {(file, key): row for file, rows in report.get('native_mes_slots', {}).items()
                        for row in rows for key in row['ids']}
        if bank['bank_file_offset'] + bank['bank_bytes'] > elf['size']:
            raise ValueError('Bank lies outside the ISO executable')
        for entry in entries:
            if entry['file'] == 'SLPS_256.06':
                origin, size = elf['offset'], elf['size']
            else:
                matches = [row for row in manifest['archives']['ROOT']
                           if Path(row['path']).name == entry['file']]
                if len(matches) != 1:
                    raise ValueError('Nonunique archive member: ' + entry['file'])
                member = matches[0]
                origin = disc['ROOT.DAT']['offset'] + member['offset']
                size = member['size']
            target = encode_text(entry['target_en']) + b'\0'
            if not entry['pointer_offsets']:
                raise ValueError('Missing pointer: ' + entry['id'])
            for pointer in entry['pointer_offsets']:
                if not 0 <= pointer <= size - 4:
                    raise ValueError('Pointer lies outside its member')
                stream.seek(origin + pointer)
                address = struct.unpack('<I', stream.read(4))[0]
                native = native_slots.get((entry['file'], entry['id']))
                if native is not None:
                    if (report.get('text_storage') != 'native_mes_slots_v1' or
                        entry['kind'] != 'message' or not entry['id'].startswith('MES_') or
                        entry['file'] == 'SLPS_256.06' or native['offset'] != entry['offset'] or
                        pointer not in native['refs'] or address != native['address'] or
                        len(target) > len(entry['expected_jp'].encode('cp932')) + 1):
                        raise ValueError('Invalid native MES storage record')
                    source = Path(__file__).resolve().parents[1]/'extracted/jp/archives/ROOT'/member['path']
                    base = struct.unpack_from('<I', source.read_bytes(), 8)[0]
                    if address != base + entry['offset']:
                        raise ValueError('Native MES address differs from original slot')
                    stream.seek(origin + entry['offset'])
                    if stream.read(len(target)) != target:
                        raise ValueError('ISO native MES target differs: ' + entry['id'])
                    checks.append(dict(file=entry['file'], id=entry['id'], pointer_offset=pointer,
                                       native_slot_va=address, target_with_NUL_sha256=hashlib.sha256(target).hexdigest()))
                    continue
                relative = address - bank['bank_va']
                if not 0 <= relative <= bank['bank_bytes'] - len(target):
                    raise ValueError('Target lies outside the bank: ' + entry['id'])
                stream.seek(elf['offset'] + bank['bank_file_offset'] + relative)
                if stream.read(len(target)) != target:
                    raise ValueError('ISO target differs: ' + entry['id'])
                checks.append(dict(file=entry['file'], id=entry['id'], pointer_offset=pointer,
                                   bank_va=address, target_with_NUL_sha256=hashlib.sha256(target).hexdigest()))
    return dict(status='all_ISO_text_pointers_and_targets_passed', entries=len(entries),
                pointers=len(checks), unique_pointer_fields=len({(r['file'], r['pointer_offset']) for r in checks}),
                unique_target_strings=len({r['target_en'] for r in entries}),
                output_iso=str(iso), output_sha256=actual_sha, iso_bytes=iso.stat().st_size,
                runtime_verified=False, checks=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', type=Path, default=ROOT / 'build/build_spec.json')
    parser.add_argument('--report', type=Path, default=ROOT / 'build/build_report.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/en_catalog/iso_text_check.json')
    args = parser.parse_args()
    result = verify(json.loads(read(args.spec)), json.loads(read(args.report)),
                    json.loads(read(ROOT / 'manifests/jp.json')))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items() if key != 'checks'}))


if __name__ == '__main__':
    main()
