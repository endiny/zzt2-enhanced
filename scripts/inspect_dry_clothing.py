"""Read JP clothing protection and execute the dry cooling COP1 slice; no game writes."""
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DELTA, GP = 0xFEF80, 0x4929F0


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def dry_loss(data, protection, demand):
    # Execute original 0x14a620..0x14a65c, ending before the wet+dry addition.
    regs = {17: 0x900000, 28: GP}
    memory = {0x9018C0: f32(protection), 0x9018C4: f32(demand)}
    floats = [0.0] * 32
    condition = False
    pc = 0x14A620
    while pc < 0x14A65C:
        word = struct.unpack_from('<I', data, pc - DELTA)[0]
        op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        if word == 0:
            pass
        elif op == 49:  # LWC1
            imm = struct.unpack('<h', struct.pack('<H', word & 65535))[0]
            address = regs[rs] + imm
            floats[rt] = (memory[address] if address in memory else
                          struct.unpack_from('<f', data, address - DELTA)[0])
        elif op == 17 and rs == 16:  # COP1.S
            ft, fs, fd, fn = rt, (word >> 11) & 31, (word >> 6) & 31, word & 63
            if fn == 1:
                floats[fd] = f32(floats[fs] - floats[ft])
            elif fn == 3:
                floats[fd] = f32(floats[fs] / floats[ft])
            elif fn == 54:
                condition = floats[fs] <= floats[ft]
            else:
                raise ValueError(hex(word))
        elif op == 17 and rs == 8 and rt == 1:  # BC1T, verified NOP delay slot
            assert struct.unpack_from('<I', data, pc + 4 - DELTA)[0] == 0
            if condition:
                pc += 4 + struct.unpack('<h', struct.pack('<H', word & 65535))[0] * 4
                continue
        else:
            raise ValueError(hex(word))
        pc += 4
    return floats[1]


def main():
    import catalog_items
    rows = catalog_items.read_items('jp')  # Includes manifest SHA validation.
    data = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
    coefficients = {}
    for row in rows:
        if row['item_id'] in (533, 534, 542, 609, 613, 619, 627):
            auxiliary = struct.unpack_from('<I', data, row['record_offset'] + 0x44)[0]
            value = struct.unpack_from('<f', data, auxiliary + 8 - DELTA)[0]
            coefficients[row['item_id']] = value
            print(row['item_id'], row['name']['text'], f'{value:.3f}')
    outfits = {'nurse_and_cap': [613, 542], 'waitress_raincoat_waders': [609, 533, 534]}
    # Common waitress shoes; no wetness, food or scene modifiers in this comparison.
    totals = {name: sum(coefficients[i] for i in ids + [627]) for name, ids in outfits.items()}
    for demand in (0.5, 0.7, 1.2, 2.0):
        result = {name: dry_loss(data, value, demand) for name, value in totals.items()}
        for name, loss in result.items():
            assert abs(loss - max(0, demand - totals[name]) / 1.5) < 1e-6
        assert result['nurse_and_cap'] <= result['waitress_raincoat_waders']
        print(json.dumps({'demand': demand, 'dry_loss_before_common_modifiers': result}))
    print('PASS: 8 original-code dry calculations; source manifest verified; no runtime test.')


if __name__ == '__main__':
    main()
