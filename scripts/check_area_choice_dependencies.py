"""Recheck recorded cross-overlay menu candidates; do not infer the loaded overlay."""
import argparse
import hashlib
import json
import struct

from catalog_choice_menus import audit_file
from check_segment_sources import ROOT, read, require, source
from find_text import cstring


def audit(segment='A01'):
    evidence_path = f'translation/segments/{segment}/choice-dependency-evidence.json'
    evidence = read(evidence_path)
    require(evidence['segment'] == segment, 'Wrong evidence segment')
    calls, source_hashes, target_hashes, unique_keys = [], {}, {}, set()
    seen_calls = set()
    for call in evidence['calls']:
        identity = call['file'], call['call_offset']
        require(identity not in seen_calls, 'Duplicate call evidence')
        seen_calls.add(identity)
        caller = source('jp', 'archives/ROOT/OVERLAY/DISC/' + call['file'])
        source_hashes[call['file']] = hashlib.sha256(caller).hexdigest()
        current = audit_file(call['file'])
        matches = [r for r in current['resolved'] + current['unresolved']
                   if r['call_offset'] == call['call_offset']]
        require(len(matches) == 1, 'Call coverage differs')
        live = matches[0]
        require(live['target_va'] == 0x1D2F00 and
                live['code_hex'] == call['code_hex'] and
                live['argument_values'] == call['argument_values'], 'Recorded call differs')
        code = bytes.fromhex(call['code_hex'])
        start = call['call_offset'] + 8 - len(code)
        require(start >= 0 and caller[start:start + len(code)] == code,
                'Original caller bytes differ')
        values = call['argument_values']
        require(0 in values, 'No proven register terminator')
        arguments = values[:values.index(0)]
        require(arguments and all(isinstance(v, int) and v > 0 for v in arguments),
                'Nonconstant option argument')
        jp_sequences, en_sequences, candidate_files = set(), set(), []
        for candidate in call['candidates']:
            file = candidate['file']
            require(file not in candidate_files, 'Duplicate candidate overlay')
            candidate_files.append(file)
            data = source('jp', 'archives/ROOT/OVERLAY/DISC/' + file)
            sha = hashlib.sha256(data).hexdigest()
            require(sha == candidate['source_sha256'], 'Candidate source hash differs')
            source_hashes[file] = sha
            base, code_size = struct.unpack_from('<II', data, 8)
            options = candidate['options']
            require(len(options) == len(arguments), 'Candidate option coverage differs')
            for row, va in zip(options, arguments):
                record = va - base
                require(record >= 0x40 + code_size and record + 32 <= len(data),
                        'Candidate record outside data region')
                require(row['file'] == file and row['record_va'] == va and
                        row['record_offset'] == record and row['pointer_offset'] == record + 4,
                        'Candidate pointer metadata differs')
                flags, pointer, ident = struct.unpack_from('<III', data, record)
                require(flags & 0xFF000000 == 0x01000000 and ident == 0 and
                        row['record_flags'] == flags, 'Candidate flags or ID differ')
                jp, raw = cstring(data, pointer - base)
                require(row['text_offset'] == pointer - base and row['jp'] == jp and
                        row['jp_raw_hex'] == raw.hex() and
                        row['key'] == f'{file}:record@0x{record:08X}', 'Candidate text differs')
                authority = row['target_source']
                target_sha = hashlib.sha256((ROOT / authority).read_bytes()).hexdigest()
                require(target_sha == row['target_source_sha256'], 'Target authority hash differs')
                target_hashes[authority] = target_sha
                target_rows = [r for r in read(authority)['entries'] if r['key'] == row['key']]
                require(len(target_rows) == 1 and target_rows[0]['jp'] == jp and
                        target_rows[0]['target_en'] == row['target_en'], 'Target authority differs')
                unique_keys.add(row['key'])
            jp_sequences.add(tuple(r['jp'] for r in options))
            en_sequences.add(tuple(r['target_en'] for r in options))
        require(bool(candidate_files), 'No candidate overlay found')
        require(call['candidate_JP_sequences_equal'] == (len(jp_sequences) <= 1) and
                call['candidate_EN_sequences_equal'] == (len(en_sequences) <= 1),
                'Ambiguity metadata differs')
        calls.append(dict(file=call['file'], call_offset=call['call_offset'],
            candidate_files=candidate_files, option_count=len(arguments),
            ambiguous=len(candidate_files) > 1,
            loaded_overlay_identity_confirmed=False))
    return dict(segment=segment, calls=calls, call_count=len(calls),
        unique_candidate_keys=len(unique_keys), ambiguous_calls=sum(c['ambiguous'] for c in calls),
        source_sha256=source_hashes, target_authority_sha256=target_hashes,
        evidence_sha256=hashlib.sha256((ROOT / evidence_path).read_bytes()).hexdigest(),
        loaded_overlay_execution_verified=False, runtime_verified=False,
        iso_written=False,
        limitation='Exact original candidate records do not establish which overlay was loaded for a call.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment', nargs='?', default='A01')
    args = parser.parse_args()
    report = audit(args.segment)
    (ROOT / f'analysis/segmentation/{args.segment}_choice_dependency_check.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('segment', 'call_count', 'unique_candidate_keys',
        'ambiguous_calls', 'loaded_overlay_execution_verified', 'iso_written')}))
