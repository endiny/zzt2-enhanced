"""Guard the assembled probe's storage, font images and ISO metadata plan."""
import json,struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/ru'),str(ROOT/'scripts')]
from build_font_probe import prepare,line_width,runtime_dat
class ProbeBuildTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.parts=prepare()
 def test_selected_text_pointer_and_native_widths(self):
  _,_,_,resources,_,_,_,_,spec=self.parts;report=json.loads((ROOT/'build/ru/cyrillic-font/report.json').read_text(encoding='utf-8'))
  for e in spec['entries']:
   data=resources['OVERLAY/DISC/'+e['file']];base=struct.unpack_from('<I',data,8)[0]
   for ref in e['pointer_offsets']:
    off=struct.unpack_from('<I',data,ref)[0]-base;end=data.index(0,off)
    self.assertEqual(data[off:end].decode('cp932'),e['target_ru'])
   self.assertTrue(all(line_width(line,report)<=e['width_budget_native24'] for line in e['target_ru'].split('\n')))
   self.assertLessEqual(len(e['target_ru'].split('\n')),e.get('max_lines',2))
 def test_runtime_glyphs_keep_shapes_and_original_prefix(self):
  _,_,_,resources,_,_,_,_,_=self.parts
  for name in ('FONTALL','FONT_IMENU'):
   old=(ROOT/f'build/ru/cyrillic-font/{name}.DAT').read_bytes();new=resources[f'FONT/{name}.DAT']
   self.assertEqual(len(new),510944);self.assertEqual(new[:501296],old[:501296]);self.assertEqual(new[-144:],bytes(144))
   for i in range(3481,3547):
    def points(data):
     raw=data[32+i*144:32+(i+1)*144];return {(x,y):(raw[y*6+x//4]>>(2*(x%4)))&3 for y in range(24) for x in range(24) if (raw[y*6+x//4]>>(2*(x%4)))&3}
    a,b=points(old),points(new);left=min(x for x,y in a)
    self.assertEqual({(x-left,y):v for (x,y),v in a.items()},b)
 def test_overlay_changes_stay_in_vetted_pools_and_references(self):
  _,_,_,resources,_,_,_,_,spec=self.parts
  for item in spec['storage']:
   old=(ROOT/'extracted/jp/archives/ROOT'/item['file']).read_bytes();new=resources[item['file']];allowed=set()
   for r in item['ranges']:allowed.update(range(r['offset'],r['offset']+r['capacity']))
   self.assertEqual(len(old),len(new));self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,new))))
 def test_normal_memory_card_restored_and_diagnostic_preserved(self):
  _,_,_,resources,elf,_,_,_,spec=self.parts
  from check_cyrillic_font import LETTERS
  report=json.loads((ROOT/'build/ru/cyrillic-font/report.json').read_text(encoding='utf-8'))
  self.assertEqual(spec['diagnostic_entries'],[])
  self.assertIsNone(spec['diagnostic_storage'])
  e=next(e for e in spec['entries'] if e['id']=='MCMENU_CARD_00')
  self.assertIn('Идёт проверка карты памяти',e['target_ru'])
  plan=json.loads((ROOT/'translation/ru/font_diagnostic.json').read_text(encoding='utf-8'))
  self.assertFalse(plan['enabled'])
  lines=plan['lines'];self.assertLessEqual(len(lines),7)
  self.assertEqual(''.join(lines[2:6]),LETTERS)
  self.assertTrue(all(line_width(line,report)<=396 and len(line.encode('cp932'))<255 for line in lines))
  original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
  self.assertEqual(elf[0x36e5e0:0x36e810],original[0x36e5e0:0x36e810])
 def test_builder_does_not_read_active_english_specs_or_analysis_export(self):
  import build_font_probe
  from unittest.mock import patch
  original=build_font_probe.load
  def isolated(path):
   self.assertFalse(str(path).startswith(('analysis/','translation/dialogue/')))
   return original(path)
  with patch.object(build_font_probe,'load',side_effect=isolated):parts=build_font_probe.prepare()
  self.assertEqual(parts[4],self.parts[4]);self.assertEqual(parts[3],self.parts[3])
 def test_only_font_dat_records_change_in_fat(self):
  _,disc,members,resources,_,fat,appended,root_size,spec=self.parts
  old=(ROOT/'extracted/jp/disc/ROOT.FAT').read_bytes();allowed=set()
  for r in spec['fat_changes']:
   pos=r['fat_offset'];allowed.update(range(pos,pos+8));self.assertEqual(struct.unpack_from('<II',fat,pos),(r['new_offset'],510944));self.assertEqual(r['new_offset']%2048,0)
  self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,fat))))
  self.assertEqual(len(fat),len(old));self.assertEqual(root_size%2048,0)
  self.assertTrue(all(off>=disc['ROOT.DAT']['offset']+disc['ROOT.DAT']['size'] for off,data in appended))
if __name__=='__main__':unittest.main()
