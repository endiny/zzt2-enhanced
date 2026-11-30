"""Execute the native scroll reproducer and verify palette/text row parity."""
import sys
import unittest
from pathlib import Path

sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'scripts')]
from news_mips import Machine,DELTA
from inventory_scroll_patch import helper_code,apply_scroll_patch,ENTRY

ROOT=Path(__file__).resolve().parents[1]
HELPER=0x880000
FONT=0x850000


class ColorScrollTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.patched,_=apply_scroll_patch(cls.original,HELPER)
        cls.code=helper_code(HELPER)

    def machine(self,patched=False,columns=32,rows=2):
        m=Machine(self.patched if patched else self.original)
        m.write(FONT+0x1074,columns);m.write(FONT+0x1078,rows)
        for i,value in enumerate(self.code):m.write(HELPER+i,value,1)
        return m

    def row(self,m,row,columns,color=False):
        return bytes(m.read(FONT+(0x834 if color else 0)+row*columns+i,1) for i in range(columns))

    def run_scroll(self,m,caller=0x192cb8):
        m.r[31]=caller
        m.run(ENTRY-DELTA,caller-DELTA)

    def test_reproduce_exact_two_black_letters_and_fix(self):
        for patched in (False,True):
            m=self.machine(patched)
            for row,text in enumerate((b'Disassemble an item in your',b'inventory to obtain different')):
                for col in range(32):
                    m.write(FONT+row*32+col,text[col] if col<len(text) else 0,1)
                    m.write(FONT+0x834+row*32+col,15 if col<len(text) else 0,1)
            m.r[4:9]=[FONT,0,0,31,1];self.run_scroll(m)
            self.assertEqual(m.string(FONT),b'inventory to obtain different')
            palette=self.row(m,0,32,True)
            self.assertEqual(palette[:27],bytes([15])*27)
            self.assertEqual(palette[27:29],bytes([15,15]) if patched else b'\0\0')

    def test_subrectangles_move_colors_exactly_with_native_characters(self):
        for columns,rows,x0,x1,y0,y1 in ((12,2,0,11,0,1),(32,3,3,28,0,2),(70,30,0,69,27,29),(8,3,2,5,1,2)):
            a,b=self.machine(False,columns,rows),self.machine(True,columns,rows)
            before=[]
            for row in range(rows):
                colors=[]
                for col in range(columns):
                    char=65+(row+col)%26;color=(row*3+col)%19
                    for m in (a,b):
                        m.write(FONT+row*columns+col,char,1)
                        m.write(FONT+0x834+row*columns+col,color,1)
                    colors.append(color)
                before.append(colors)
            for m in (a,b):m.r[4:9]=[FONT,x0,y0,x1,y1];self.run_scroll(m,caller=0x192d74)
            for row in range(rows):
                self.assertEqual(self.row(a,row,columns),self.row(b,row,columns))
                expected=list(self.row(a,row,columns,True))
                if y0<=row<y1:expected[x0:x1+1]=before[row+1][x0:x1+1]
                self.assertEqual(self.row(b,row,columns,True),bytes(expected))

    def test_no_shift_keeps_native_bottom_row_clear_behavior(self):
        results=[]
        for patched in (False,True):
            m=self.machine(patched)
            for i in range(64):m.write(FONT+i,65,1);m.write(FONT+0x834+i,17,1)
            m.r[4:9]=[FONT,0,1,31,1];self.run_scroll(m)
            results.append(bytes(m.read(FONT+i,1) for i in range(0x1080)))
        self.assertEqual(*results)

    def test_explicit_row_copy_wrapper_keeps_native_palette_behavior(self):
        results=[]
        for patched in (False,True):
            m=self.machine(patched)
            for row in (0,1):
                for col in range(32):
                    m.write(FONT+row*32+col,65+row,1)
                    m.write(FONT+0x834+row*32+col,15+row,1)
            m.r[4:9]=[FONT,0,0,31,1];self.run_scroll(m,caller=0x191d7c)
            results.append(bytes(m.read(FONT+i,1) for i in range(0x1080)))
        self.assertEqual(*results)


if __name__=='__main__':unittest.main()
