"""Build a small, isolated RU font/dialogue/inventory probe from original JP."""
import argparse,hashlib,json,re,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(1,str(ROOT/'scripts'))
from extract import digest_file,iso_entries
from repack_strings import repack_pool,reject_code_references
from font_runtime_patch import apply_patch
from choice_support_patch import apply_choice_color_patch
from prepare_russian_chapter1 import validate_text
from check_cyrillic_font import LETTERS

def load(path):return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))
def sha(data):return hashlib.sha256(data).hexdigest()
def ru_records():
 catalogue=load('translation/ru/chapter1_sources.json');texts={}
 for path in sorted((ROOT/'translation/ru/text').glob('*.txt')):
  for line in path.read_text(encoding='utf-8-sig').splitlines():
   if not line or line.startswith('#'):continue
   ident,text=line.split('|',1);ident=int(ident)
   if ident in texts:raise ValueError(('Duplicate RU id',ident))
   texts[ident]=text.replace(chr(92)+'n',chr(10))
 known={r['id'] for r in catalogue['records']}
 if set(texts)!=known:raise ValueError('Missing or unknown RU ids')
 result=[]
 for r in catalogue['records']:
  if sha((r['jp']+'\0'+r['target_en']).encode())!=r['pair_sha256']:raise ValueError('Frozen RU source hash mismatch')
  validate_text(r['jp'],texts[r['id']]);result.append(dict(r,target_ru=texts[r['id']]))
 return result

def dump(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def line_width(text,report,step=24):
 total=0
 for c in text:
  if c in LETTERS:total+=(report['proposed_compact_metrics'][c]['advance']*step+23)//24
  elif c==' ':total+=(7*step+23)//24
  elif ord(c)<128:total+=step//2
  else:raise ValueError(('Unsupported probe character',c))
 return total

def wrap(text,report,budget,rows):
 lines=[]
 for paragraph in text.split('\n'):
  line=''
  for word in paragraph.split(' '):
   candidate=(line+' '+word) if line else word
   if line_width(candidate,report)>budget:
    if not line or line_width(word,report)>budget:raise ValueError('Unbreakable probe word')
    lines.append(line);line=word
   else:line=candidate
  lines.append(line)
 if len(lines)>rows:raise ValueError(('Probe visible-row budget',lines))
 assert text.split()=='\n'.join(lines).split()
 return '\n'.join(lines)

def runtime_dat(data):
 # Keep the original 3481 glyphs verbatim; shift only the appended RU rasters
 # to ink x=0. FIT advances then leave two empty columns between all letters.
 result=bytearray(data)
 for index in range(3481,3547):
  pos=32+index*144;raw=data[pos:pos+144]
  pixels=[[(raw[y*6+x//4]>>(2*(x%4)))&3 for x in range(24)] for y in range(24)]
  left=min(x for row in pixels for x,v in enumerate(row) if v)
  shifted=[row[left:]+[0]*left for row in pixels]
  packed=bytes(sum(shifted[y][x+k]<<(2*k) for k in range(4)) for y in range(24) for x in range(0,24,4))
  result[pos:pos+144]=packed
 assert result[:501296]==data[:501296]
 return bytes(result)+bytes(144) # complete the final pair with an unmapped guard

def prepare():
 manifest=load('manifests/jp.json');report=load('build/ru/cyrillic-font/report.json')
 bypath={e['path']:e for e in manifest['archives']['ROOT']};disc={e['path']:e for e in manifest['disc']}
 records=ru_records()
 entries=[];plan=load('translation/ru/font_probe_source.json')
 for e in plan['entries']:
  if e['file']=='M1_01_00.BIN' and any(f'_{n}_' in e['id'] for n in range(897,905)):
   matches=[r for r in records if r['jp']==e['expected_jp'] and r['target_en']==e['target_en']]
   if len(matches)!=1:raise ValueError('Ambiguous RU source')
   r=matches[0];target=wrap(r['target_ru'],report,432,2)
   if e['id'] in {f'MES_01_01_00_{n}_EVE' for n in (898,901,903)}:
    # Live choice profile: 30 rows in each 2100-byte array -> 70 bytes/row.
    assert all(len(line.encode('cp932'))<70 for line in target.split('\n')), 'RU choice exceeds captured 70-byte capacity'
   validate_text(e['expected_jp'],target)
   entries.append({k:e[k] for k in ('file','id','offset','pointer_offsets','expected_jp')}|{'ru_source_id':r['id'],'target_ru':target,'max_line_length':1000,'max_lines':2,'width_budget_native24':432,'semantic_shortening':False})
 assert len(entries)==8
 pool=next(p for p in plan['string_pools'] if p['file']=='M1_01_00.BIN' and p['start']==991776)
 relative='OVERLAY/DISC/M1_01_00.BIN';old=(ROOT/'extracted/jp/archives/ROOT'/relative).read_bytes()
 assert sha(old)==bypath[relative]['sha256']
 new,ranges,pool_report=repack_pool(old,pool,entries[3:])
 bank=next(p for p in plan['string_pools'] if p['file']=='M1_01_00.BIN' and p['start']==962752)
 new,bank_ranges,bank_report=repack_pool(new,bank,[])
 tail=bank['end']-bank_report['free_bytes'];modified=bytearray(new);base=struct.unpack_from('<I',old,8)[0];bank_texts=[]
 for entry in entries[:3]:
  encoded=validate_text(entry['expected_jp'],entry['target_ru'])+b'\0'
  assert tail+len(encoded)<=bank['end'] and not any(new[tail:tail+len(encoded)])
  modified[tail:tail+len(encoded)]=encoded
  expected=next(m['new_offset'] for m in pool_report['mapping'] if m['old_offset']==entry['offset'])
  for ref in entry['pointer_offsets']:
   assert struct.unpack_from('<I',new,ref)[0]==base+expected
   struct.pack_into('<I',modified,ref,base+tail)
  bank_texts.append({'id':entry['id'],'offset':tail,'bytes':len(encoded)});tail+=len(encoded)
 resources={relative:bytes(modified)};storage=[{'file':relative,'ranges':ranges+bank_ranges,'pool_report':pool_report,'bank_report':bank_report,'bank_texts':bank_texts,'byte_alignment':1}]
 # Inventory: compact the already vetted JP pool without translating it,
 # then use its 83-byte tail for one complete RU help string (82 incl NUL).
 relative='OVERLAY/DISC/IMENU.BIN';old=(ROOT/'extracted/jp/archives/ROOT'/relative).read_bytes();assert sha(old)==bypath[relative]['sha256']
 imenu_pool=plan['inventory_pool']
 new,ranges,pool_report=repack_pool(old,imenu_pool,[])
 r=next(r for r in records if r['id']==1471);target=wrap(r['target_ru'],report,384,2);encoded=validate_text(r['jp'],target)+b'\0'
 base,code_size=struct.unpack_from('<II',old,8);source_offset=127984;pointer=124580
 assert old[source_offset:source_offset+len(r['jp'].encode('cp932'))+1]==r['jp'].encode('cp932')+b'\0'
 assert struct.unpack_from('<I',old,pointer)[0]==base+source_offset
 reject_code_references(old,base,64+code_size,source_offset,source_offset+len(r['jp'].encode('cp932'))+1)
 # Reject every raw interior/alias pointer, including unaligned occurrences.
 actual=[i for i in range(len(old)-3) if base+source_offset<=int.from_bytes(old[i:i+4],'little')<base+source_offset+len(r['jp'].encode('cp932'))+1]
 assert actual==[pointer],actual
 tail=imenu_pool['end']-pool_report['free_bytes'];assert len(encoded)<=pool_report['free_bytes'] and not any(new[tail:imenu_pool['end']])
 modified=bytearray(new);modified[tail:tail+len(encoded)]=encoded;struct.pack_into('<I',modified,pointer,base+tail)
 resources[relative]=bytes(modified);ranges.append({'offset':pointer,'capacity':4,'kind':'ru_help_pointer'})
 storage.append({'file':relative,'ranges':ranges,'pool_report':pool_report,'added_text_offset':tail,'added_bytes':len(encoded),'byte_alignment':1})
 entries.append({'file':'IMENU.BIN','id':'IMENU_HELP@0x0001E6A4','offset':source_offset,'pointer_offsets':[pointer],'expected_jp':r['jp'],'ru_source_id':1471,'target_ru':target,'width_budget_native24':384,'max_lines':2,'semantic_shortening':False})
 # First boot messages are a quicker font check than reaching a dialogue.
 memory=[];diagnostic=[];diagnostic_plan=load('translation/ru/font_diagnostic.json')
 for number in (0,6,8,9,10,16,23,32,33):
  e=next(e for e in plan['entries'] if e['id']==f'MCMENU_CARD_{number:02d}')
  matches=[r for r in records if r['jp']==e['expected_jp'] and r['target_en'].split()==e['target_en'].split()]
  assert matches and len({r['target_ru'] for r in matches})==1
  r=matches[0];target=wrap(r['target_ru'],report,396,7);validate_text(e['expected_jp'],target)
  memory.append({k:e[k] for k in ('file','id','offset','pointer_offsets','expected_jp')}|{'ru_source_id':r['id'],'target_ru':target,'max_line_length':1000,'max_lines':7,'width_budget_native24':396,'semantic_shortening':False})
  if diagnostic_plan.get('enabled',True) and e['id']==diagnostic_plan['id']:
   entry=memory[-1];entry['normal_target_ru']=entry['target_ru'];entry['target_ru']='\n'.join(diagnostic_plan['lines'])
   entry['purpose']=diagnostic_plan['purpose'];entry['diagnostic']=True;entry.pop('semantic_shortening')
   validate_text(entry['expected_jp'],entry['target_ru'])
   assert len(diagnostic_plan['lines'])<=7 and all(line_width(line,report)<=396 for line in diagnostic_plan['lines'])
   diagnostic.append(entry)

 relative='OVERLAY/DISC/MCMENU.BIN';old=(ROOT/'extracted/jp/archives/ROOT'/relative).read_bytes();assert sha(old)==bypath[relative]['sha256']
 memory_pool=dict(next(p for p in plan['string_pools'] if p['file']=='MCMENU.BIN'),alignment=1)
 new,ranges,pool_report=repack_pool(old,memory_pool,memory);resources[relative]=new
 storage.append({'file':relative,'ranges':ranges,'pool_report':pool_report,'byte_alignment':1});entries+=memory
 elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();patched,engine=apply_patch(elf,report);patched,_=apply_choice_color_patch(patched)
 # MCMENU originally centers strlen*step/2. A CP932 byte count cannot center
 # proportional RU. Use the shared window-unit measurement entry, then /2.
 relative='OVERLAY/DISC/MCMENU.BIN';modified=bytearray(resources[relative]);source=(ROOT/'extracted/jp/archives/ROOT'/relative).read_bytes()
 assert struct.unpack_from('<I',source,0x1784)[0]==0x0c0b93d2
 struct.pack_into('<I',modified,0x1784,3<<26|engine['entries']['measure_window']>>2)
 assert source[0x1794:0x17b8].hex()=='181022020300410443180200010042244318020003006104431003000100622443100200'
 modified[0x1794:0x17b8]=struct.pack('<I',0x00021042)+bytes(32)
 resources[relative]=bytes(modified)
 storage[-1]['ranges']+=[{'offset':0x1784,'capacity':4,'kind':'mcmenu_measure_call'},{'offset':0x1794,'capacity':36,'kind':'mcmenu_center_font_units'}]

 for name in ('FONTALL','FONT_IMENU'):
  tbl=(ROOT/f'build/ru/cyrillic-font/{name}.TBL').read_bytes();dat=(ROOT/f'build/ru/cyrillic-font/{name}.DAT').read_bytes()
  assert sha(tbl)==report['files'][name]['tbl_sha256'] and sha(dat)==report['files'][name]['dat_sha256']
  assert dat[:501296]==(ROOT/f'extracted/jp/archives/ROOT/FONT/{name}.DAT').read_bytes()
  resources[f'FONT/{name}.TBL']=tbl
  resources[f'FONT/{name}.DAT']=runtime_dat(dat)
 # Preserve all original ROOT extents and append two larger DATs. Only their
 # FAT offset/length fields change; TBLs and overlays retain original extents.
 fat=bytearray((ROOT/'extracted/jp/disc/ROOT.FAT').read_bytes());assert sha(fat)==disc['ROOT.FAT']['sha256']
 count=struct.unpack_from('<I',fat,4)[0];table,names,base=struct.unpack_from('<III',fat,244)
 assert names==struct.unpack_from('<I',fat,264)[0] and base==0
 cursor=disc['ROOT.DAT']['size'];appended=[];fat_changes=[]
 for name in ('FONT/FONTALL.DAT','FONT/FONT_IMENU.DAT'):
  cursor=(cursor+2047)//2048*2048;data=resources[name];found=[]
  for i in range(count):
   pos=table+i*12;off,size,ptr=struct.unpack_from('<III',fat,pos);end=fat.index(0,ptr);path=fat[ptr:end].decode('ascii').replace('\\','/')
   if path==name:found.append((pos,off,size))
  assert len(found)==1
  pos,off,size=found[0];assert (off,size)==(bypath[name]['offset'],bypath[name]['size'])
  struct.pack_into('<II',fat,pos,cursor,len(data));fat_changes.append({'file':name,'fat_offset':pos,'old_offset':off,'old_size':size,'new_offset':cursor,'new_size':len(data)})
  appended.append((disc['ROOT.DAT']['offset']+cursor,data));cursor+=len(data)
 new_root_size=(cursor+2047)//2048*2048
 spec={'name':'ru_font_dialogue_inventory_probe','language':'ru','source':'original_jp','entries':entries,'runtime_verified':False,'profile':'FIT; dialogue/choice 432 native24 units and <=2 rows; inventory 384 and <=2 rows; MCMENU 396 within known 432-unit window and <=7 rows','engine':engine,'storage':storage,'diagnostic_entries':diagnostic,'diagnostic_storage':({'file':'MCMENU.BIN','id':diagnostic_plan['id'],'temporary':True} if diagnostic else None),'font_guard_glyph':3547,'font_glyphs':3548,'fat_changes':fat_changes}
 return manifest,disc,bypath,resources,patched,bytes(fat),appended,new_root_size,spec

def root_record_offset(stream):
 stream.seek(16*2048);pvd=stream.read(2048);root=pvd[156:156+pvd[156]]
 extent,size=struct.unpack_from('<I',root,2)[0],struct.unpack_from('<I',root,10)[0];stream.seek(extent*2048);data=stream.read(size)
 pos=0;matches=[]
 while pos<len(data):
  n=data[pos]
  if not n:pos=(pos//2048+1)*2048;continue
  rec=data[pos:pos+n];name=rec[33:33+rec[32]]
  if name==b'ROOT.DAT;1':matches.append(extent*2048+pos)
  pos+=n
 assert len(matches)==1
 return matches[0]

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--preflight',action='store_true');args=parser.parse_args()
 manifest,disc,members,resources,elf,fat,appended,root_size,spec=prepare()
 if args.preflight:
  print(json.dumps({'entries':len(spec['entries']),'root_size':root_size,'font_sizes':[(n,len(b)) for n,b in resources.items() if n.endswith('.DAT')],'runtime_verified':False},ensure_ascii=False));return
 original=Path(manifest['source']);out=ROOT/'build/ZZT2_JP_Russian_Probe.iso'
 assert out.resolve().parent==(ROOT/'build').resolve() and out.resolve()!=original.resolve()
 assert original.stat().st_size==manifest['source_size'] and digest_file(original)==manifest['source_sha256']
 patches=[(disc['SLPS_256.06']['offset'],elf),(disc['ROOT.FAT']['offset'],fat)]
 for name,data in resources.items():
  if not name.endswith('.DAT'):patches.append((disc['ROOT.DAT']['offset']+members[name]['offset'],data))
 with original.open('rb') as stream:
  record=root_record_offset(stream);stream.seek(16*2048);pvd=stream.read(2048)
  assert pvd[:7]==b'\x01CD001\x01'
  new_iso_size=disc['ROOT.DAT']['offset']+root_size+2048
  blocks=new_iso_size//2048
  patches.extend([(record+10,struct.pack('<I',root_size)+struct.pack('>I',root_size)),(16*2048+80,struct.pack('<I',blocks)+struct.pack('>I',blocks))])
 patches+=appended;patches.sort()
 assert all(a+len(b)<=c for (a,b),(c,_) in zip(patches,patches[1:])), 'Overlapping ISO writes'
 print('Copying original JP to independent RU ISO...',flush=True)
 with original.open('rb') as src,out.open('wb') as dest:
  while block:=src.read(4*1024*1024):dest.write(block)
  dest.truncate(new_iso_size)
 with out.open('r+b') as dest:
  for offset,data in patches:dest.seek(offset);dest.write(data)
 print('Verifying complete RU ISO and extended archive...',flush=True)
 changed=0
 with original.open('rb') as src,out.open('rb') as dest:
  position=0
  while position<new_iso_size:
   size=min(4*1024*1024,new_iso_size-position);old=src.read(size);expected=bytearray(old.ljust(size,b'\0'));actual=dest.read(size)
   for offset,data in patches:
    a,b=max(position,offset),min(position+size,offset+len(data))
    if a<b:expected[a-position:b-position]=data[a-offset:b-offset]
   assert actual==expected,('Unexpected ISO bytes',position)
   padded=old.ljust(size,b'\0')
   if actual!=padded:changed+=sum(a!=b for a,b in zip(actual,padded))
   position+=size
  assert not dest.read(1)
 with out.open('rb') as stream:
  parsed={e['path']:e for e in iso_entries(stream)};assert parsed['ROOT.DAT']['size']==root_size
  for name,data in resources.items():
   member=next((p for p in spec['fat_changes'] if p['file']==name),None)
   offset=member['new_offset'] if member else members[name]['offset'];size=member['new_size'] if member else members[name]['size']
   assert size==len(data);stream.seek(disc['ROOT.DAT']['offset']+offset);assert stream.read(size)==data
 for name,data in resources.items():
  dest=ROOT/'build/ru/resources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
 dest=ROOT/'build/ru/executables/SLPS_256.06';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(elf)
 (ROOT/'build/ru/ROOT.FAT').write_bytes(fat)
 dump(ROOT/'translation/ru/font_probe.json',spec)
 dump(ROOT/'build/ru_build_spec.json',spec)
 dump(ROOT/'build/ru_build_report.json',{'name':spec['name'],'source_sha256':manifest['source_sha256'],'output_iso':str(out),'output_sha256':digest_file(out),'output_bytes':new_iso_size,'changed_bytes':changed,'entries':len(spec['entries']),'translation_entries':sum(not e.get('diagnostic',False) for e in spec['entries']),'diagnostic_entries':len(spec['diagnostic_entries']),'resources':{k:{'bytes':len(v),'sha256':sha(v)} for k,v in resources.items()},'elf_sha256':sha(elf),'root_fat_sha256':sha(fat),'verification':'Full ISO comparison including appended FONT DAT, FAT and ISO9660 size fields passed','runtime_verified':False})
 print('Built',out,len(spec['entries']),'RU text entries; runtime not verified.')
if __name__=='__main__':main()
