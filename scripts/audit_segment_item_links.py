"""Read-only static item/document links; no claim about acquisition or execution."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from catalog_items import export_catalog
from check_segment_sources import read, require, source

ROOT = Path(__file__).resolve().parents[1]
DELTA = 0xFEF80


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def audit(segment):
    elf = source('jp', 'disc/SLPS_256.06')
    # Original ID table initializer indexes definitions starting eight bytes
    # after catalog records, and advances 0x4c. Exact words guard this inference.
    instructions = {0x1C2E10: 0x3C08003D, 0x1C2E18: 0x2508E630,
                    0x1C2E20: 0x8D030000, 0x1C2E24: 0x00031880,
                    0x1C2E48: 0x10200009, 0x1C2E4C: 0xAC680000,
                    0x1C2E7C: 0x2508004C}
    for va, expected in instructions.items():
        require(word(elf, va - DELTA) == expected, f'Item initializer changed: {va:#x}')
    overlay = source('jp', 'archives/ROOT/OVERLAY/DISC/IMENU_READ.BIN')
    base = word(overlay, 8)
    # Selection -> node+0xc -> definition+0x3c -> association+4 -> parser.
    # Address keys are derived from VA 0x737878..0x737894 and actual load base.
    selection_words = {va - base: expected for va, expected in {
        0x737880: 0x8C42000C, 0x737884: 0x8C42003C,
        0x737888: 0x8C440004, 0x73788C: 0x10800023,
        0x737894: 0x0C0822E0}.items()}
    for offset, expected in selection_words.items():
        require(word(overlay, offset) == expected, f'Read selection changed: {offset:#x}')
    manifest = read(f'translation/segments/{segment}/manifest.json')
    manual = read(manifest['item_source'])
    catalog = {r['key']: r for r in export_catalog()['items']}
    links, non_inventory_documents = [], []
    for doc in manual['documents']:
        if doc.get('document_kind') == 'computer_mail_candidate' and 'item_id' not in doc:
            non_inventory_documents.append(dict(document_key=doc['key'],
                binding_status='computer_reader_and_script_dispatch_unconfirmed',
                reason='No inventory item ID assigned; item definition mapping cannot establish this reader.'))
            continue
        key = f'ITEM_{doc["item_id"]:04d}'
        item = catalog[key]
        definition = item['jp']['record_offset'] + 8
        association_va = word(elf, definition + 0x3C)
        association = association_va - DELTA
        require(0 <= association <= len(elf) - 8, f'No read association: {key}')
        action_id, record_va = struct.unpack_from('<II', elf, association)
        require(record_va == doc['record_offset'] + DELTA,
                f'Item/document link differs: {key}')
        links.append(dict(item_key=key, document_key=doc['key'],
            catalog_record_offset=item['jp']['record_offset'], definition_offset=definition,
            association_pointer_offset=definition + 0x3C, association_offset=association,
            association_action_id=action_id, document_record_va=record_va,
            binding_status='static_item_definition_to_document_record_confirmed',
            runtime_available=False, full_read_dispatch_executed=False))
    return dict(segment=segment, source_sha256=hashlib.sha256(elf).hexdigest(),
        read_overlay_sha256=hashlib.sha256(overlay).hexdigest(), links=links,
        non_inventory_documents=non_inventory_documents,
        original_instruction_words_checked=len(instructions) + len(selection_words),
        limitations=['Item acquisition/use IDs and executed branches not confirmed.',
            'Selected runtime node+0xc population was not traced; this is not full dispatch execution.',
            'Window dimensions, document wrapping and gameplay not checked.'], iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment')
    args = parser.parse_args()
    report = audit(args.segment)
    out = ROOT / 'analysis/segmentation' / f'{args.segment}_item_links.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
