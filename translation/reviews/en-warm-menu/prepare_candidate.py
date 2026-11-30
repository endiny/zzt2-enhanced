"""Bounded WARM menu candidate; writes only this review folder, never original/build/ISO."""
import json,sys,struct,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from extract import archive_entries
from prepare_inventory_menu_buttons import texture,preview
from catalog_graphic_text import decode
from inspect_font import png
from check_segment_sources import source
sha=lambda x:hashlib.sha256(x).hexdigest()
jp=source('jp','archives/ROOT/WARM/WARM.DAT');us=source('undub','archives/ROOT/WARM/WARM.DAT');elf=source('jp','disc/SLPS_256.06');uself=source('undub','disc/SLUS_215.01')
jp_path=ROOT/'extracted/jp/archives/ROOT/WARM/WARM.DAT';us_path=ROOT/'extracted/undub/archives/ROOT/WARM/WARM.DAT';jl=archive_entries(jp_path,jp_path);ul=archive_entries(us_path,us_path);assert jl==ul
jm={x['path']:x for x in jl};um={x['path']:x for x in ul};candidate=bytearray(jp);spans=[];rows=[];texspec=[]
for number,role in ((12506,'normal white menu labels'),(12507,'selected orange menu labels')):
 member=f'TEX/{number}.TM2';a=jm[member];b=um[member];old=jp[a['offset']:a['offset']+a['size']];donor=us[b['offset']:b['offset']+b['size']]
 spec={'member':member,'role':role,'width':280,'height':152,'image_type':4,'palette_type':3};info=texture(old,spec);ui=texture(donor,spec);assert info==ui and len(old)==len(donor)
 diff=[i for i in range(info['start']) if old[i]!=donor[i]];assert diff==[41,42]
 v=struct.unpack_from('<Q',old,40)[0];w=struct.unpack_from('<Q',donor,40)[0];assert ((v^w)&~(63<<14))==0 and (v>>14)&63==0 and(w>>14)&63==6
 begin=a['offset']+info['start'];end=a['offset']+info['end'];replacement=donor[info['start']:info['end']];candidate[begin:end]=replacement;spans.append((begin,end));assert candidate[a['offset']:a['offset']+info['start']]==old[:info['start']]
 member_candidate=old[:info['start']]+replacement+old[info['end']:];assert len(member_candidate)==len(old)
 for prefix,raw in (('jp',old),('undub',donor),('candidate',member_candidate)):preview(raw,info,OUT/f'{prefix}_{number}.png')
 rows.append({'member':member,'role':role,'member_offset':a['offset'],'member_bytes':a['size'],'profile':info,'payload_begin':begin,'payload_end_exclusive':end,'image_and_CLUT_replaced_together':True,'original_member_sha256':sha(old),'donor_member_sha256':sha(donor),'candidate_member_sha256':sha(member_candidate),'original_payload_sha256':sha(old[info['start']:info['end']]),'donor_payload_sha256':sha(replacement),'replacement_payload_sha256':sha(replacement),'original_CLUT_sha256':sha(old[info['start']+info['image_bytes']:info['end']]),'donor_CLUT_sha256':sha(donor[info['start']+info['image_bytes']:info['end']]),'JP_header_preserved':True,'preserved_header_differences':diff,'TEX0_TBW_before':0,'donor_TEX0_TBW':6,'candidate_TEX0_TBW':0});texspec.append(spec)
previous=0
for begin,end in sorted(spans):assert jp[previous:begin]==candidate[previous:begin];previous=end
assert jp[previous:]==candidate[previous:] and len(jp)==len(candidate)
dest=OUT/'candidate/WARM/WARM.DAT';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(candidate);assert archive_entries(dest,dest)==jl
records=[];uvpatches=[];D=0xfef80
for textureid in (12506,12507):
 ja=[o for o in range(0,len(elf)-20,4) if struct.unpack_from('<I',elf,o)[0]==textureid];ua=[o for o in range(0,len(uself)-20,4) if struct.unpack_from('<I',uself,o)[0]==textureid];assert len(ja)==len(ua)==10
 for jo,uo in zip(ja,ua):
  jv=struct.unpack_from('<10h',elf,jo);uv=struct.unpack_from('<10h',uself,uo);diff=[i for i,(a,b) in enumerate(zip(jv,uv)) if a!=b]
  if diff:assert diff==[4] and jv[2:6]==(110,90,102,21) and uv[2:6]==(110,90,128,21)
  row={'texture_id':textureid,'JP_record_file_offset':jo,'JP_record_va':hex(jo+D),'US_record_file_offset':uo,'JP_record_hex':elf[jo:jo+20].hex(),'US_record_hex':uself[uo:uo+20].hex(),'uv_JP':list(jv[2:6]),'uv_US':list(uv[2:6]),'different_i16_fields':diff};records.append(row)
  if diff:uvpatches.append({'id':f'warm_look_around_width_{textureid}','file':'SLPS_256.06','va':hex(jo+8+D),'offset':jo+8,'old_hex':'6600','new_hex':'8000','bytes':2,'meaning':'US Look Around crop width128 replaces JP102; preserve u/v/height/coordinates','source_record':row})
assert len(uvpatches)==2
# Actual ink inside donor crop: seven visible captions, same UV except Look Around expanded toUS128.
caption_names=[('Warm up',0,0,102,21),('Eat',0,30,102,21),('Item Menu',0,60,160,21),('Save',0,90,102,21),('Close',0,120,102,21),('Look Around',110,90,128,21),('Navigation',110,120,102,21)]
caption_checks=[]
for textureid in(12506,12507):
 a=um[f'TEX/{textureid}.TM2'];raw=us[a['offset']:a['offset']+a['size']];info=texture(raw,texspec[0]);palette=raw[info['start']+info['image_bytes']:info['end']]
 for label,u,v,width,height in caption_names:
  ink=[]
  for y in range(height):
   for x in range((170 if u==110 else 164 if label=='Item Menu' else 110)):
    pos=(v+y)*280+u+x;index=(raw[info['start']+pos//2]>>(4*(pos%2)))&15
    if palette[index*4+3]>0:ink.append((x,y))
  assert ink and max(x for x,y in ink)<width;caption_checks.append({'texture_id':textureid,'label':label,'uv':[u,v,width,height],'ink_bbox_inclusive':[min(x for x,y in ink),min(y for x,y in ink),max(x for x,y in ink),max(y for x,y in ink)],'all_ink_within_selected_crop':True})
spec={'schema_version':1,'language':'en','scope':'Exact user screenshot WARM menu; reuse two US caption atlases and two verified Look Around UV widths only.','archive_group':'WARM','archives':['WARM.DAT'],'textures':texspec,'elf_uv_patches':uvpatches,'source_labels':{'あたたまる':'Warm up','食事する':'Eat','アイテムメニュー':'Item Menu','セーブ':'Save','閉じる':'Close','見回す':'Look Around','カーナビ':'Navigation'},'integrator_note':'Existing inventory helper hardcodesIMENU and donorTBW2/4; adapt narrowly for thisWARM pair and verifiedTBW6, preserveJPheader rather than global relaxation.','excluded_members':[x['path'] for x in jl if x['path'] not in {r['member'] for r in rows}]}
report={'source_sha256':{'jp_WARM_DAT':sha(jp),'undub_WARM_DAT':sha(us),'jp_ELF':sha(elf),'undub_ELF':sha(uself)},'archive':'WARM/WARM.DAT','candidate_path':str(dest.relative_to(ROOT)).replace('\\','/'),'original_bytes':len(jp),'candidate_bytes':len(candidate),'candidate_sha256':sha(candidate),'approved_payloads':rows,'texture_records':records,'elf_uv_patches':uvpatches,'caption_ink_checks':caption_checks,'outside_payloads_unchanged':True,'FAT_and_all_member_offsets_sizes_unchanged':True,'all_JP_TIM2_headers_preserved':True,'states':'12506white normal +12507orange selected verified visually; runtime dimming/tint may apply additionally, no third caption texture found','not_transferred':['29210 has US X-confirm/Triangle-cancel differing from JP Circle-confirm/X-cancel; no control-glyph substitution authorized.','29203/29207/29208 item-name textures contain partial/unreliableUSlocalization; not part of screenshot fix.','12509Fire/Fuel/Ingredients is a separate atlas and not included in these menu-caption replacements.'],'runtime_verified':False,'ISO_written':False,'common_scripts_changed':False}
for name,obj in [('warm_menu_buttons.json',spec),('candidate_report.json',report)]: (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'payloads':len(rows),'uv_patches':len(uvpatches),'candidate_sha256':sha(candidate),'candidate_bytes':len(candidate),'outside_unchanged':True}))
