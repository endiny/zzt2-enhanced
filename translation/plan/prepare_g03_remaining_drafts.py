"""Historical complete remaining G03 drafts, bounded by complete UI/news groups."""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
from check_segment_sources import source
from check_global_segment_sources import original
from find_text import cstring

read = lambda p: json.loads((ROOT/p).read_text(encoding='utf-8'))
done = {r['key'] for p in ('analysis/segmentation/candidate_plan.json', 'translation/plan/en_common_text_review_checkpoint.json') for r in read(p)['entries']}
rows = [r for r in read('analysis/segmentation/segments/G03.json')['elf_records'] if r['key'] not in done]
assert len(rows) == 383
T = {}
A = [
'PAUSE','CONTINUE','EXIT','Yes','No','Do you wish to exit?',
'Return to game.','End game and return to Title Screen.','End game and return to the selection screen.',
' ','Return to the Title Screen.','Basic Movement','Search and Talk','Pick up an Item','Use an Item',
'Getting Wet','Warming Points','Shout','Carry','Crawl','Jump','Hang and Climb','Climb a Step','Ladder',
'Walk','Hang and Descend','Water Currents','Cling','Cling and Move','Proceed to the next room.',
'You can experience simulated disasters\nat the Tomisaka Civic Disaster Center.',
'We both seem close to our limits.',
"Are you all right? Let's keep going a little longer.",
'Are you okay? Keep your spirits up.',
"Are you all right? You shouldn't push so hard.",
"Thank you. I think I'll be fine.",
"If we don't warm up somewhere... we'll be in danger.",
"Thank you. I'm feeling better.",
'Thank you. You saved my life.',
"Let's find a place to warm up while we can still move.",
"Stop messing around. Let's find a safe place.",
'[PIL,1], what are you thinking?', '[PIF,1], what are you thinking?',
"[PIL,1]... You're... warm...", "[PIF,1]... You're... warm...",
'Hang in there... Please...',
"There's a boat.\nDo you wish to carry it?",'Yes','No',
'Do you want to place the boat here?','Yes','No','You cannot place the boat here.',
'Do you want to carry the stretcher?', 'Do you want to put the stretcher down?',
]
assert len(A) == 55
T.update(enumerate(A))
B = ['December 24','December 25','December 26','December 27',
'Near Okutomi Dam','Near Oshine Pass','Near Kakinuma Service Area',
'Near Tomisaka West Interchange','Near Tomisaka East Interchange','Near Angelina Restaurant',
'Near Izumi New Town','Near Tomisaka Commercial High School','Convenience Store Area',
'Near Residence Ichinotani','Near Tomisaka Civic Park','Near Central Geo Section 2','Near Media Tower',
'Near Haneshiro River Tunnel','Near Nirasawa Station','Near Nirasawa Geo Section','Near the Banquet Venue',
'Near Nirasawa Police Station','Near Shintomi Pharmaceuticals','Near Tomisaka Station','Near the Care Center']
assert len(B) == 25
T.update({55+i:t for i,t in enumerate(B)})
# Exact duplicate JP fragments use the same EN only within the news sequence;
# all source occurrences still receive individual independent review keys.
news = {
80:'This is an emergency update on the flooding.',
81:'The Haneshiro River has burst its banks.',
82:'Rainfall is still increasing,',
83:'and the western part of the city is beginning to flood.',
84:'In other news,',85:'a murder suspect is on the run.',86:'Residents are asked to remain vigilant.',
87:'The rain is still showing no sign of stopping,',
88:"and the breach in the Haneshiro River's banks continues to widen.",
89:'There appears to have been an accident at Nirasawa Station.',
90:'We will bring you further information as it becomes available.',
91:'Damage from flooding in the city continues to spread.',
92:'Special evacuation buses from Nirasawa Station',
93:'are running to Tomisaka West Interchange.',
94:'If you are evacuating and are near Nirasawa Station,',95:'please use these buses.',
96:'Here is an update on the flooding.',
97:'The western part of the city is now almost completely submerged.',
98:'The ground has also loosened,',99:'causing frequent incidents of subsidence.',
100:'Flooding has also begun east of the Haneshiro River,',101:'so caution is needed near the East Interchange.',
104:'Rainfall has also caused river levels to rise,',
105:"and Okutomi Dam's permitted storage capacity",106:'is reportedly being exceeded.',
107:'In Tomisaka, even areas that have not flooded',108:'have mostly taken on the appearance',109:'of ghost towns.',
110:'Due to the torrential rain,',111:'there is now a risk of a breach along the coast.',
112:'If a breach occurs, the whole city could become',113:'completely submerged.',
114:'Flooding now appears to be spreading',115:'as far as Hasuno Ward.',
116:'Following the western and northern parts of Tomisaka,',
117:'the eastern areas are also suffering',118:'severe flood damage.',
119:'The city is bringing in additional rescue helicopters,',120:'but',
121:'the large number of evacuees',122:'appears to be making rescue operations extremely difficult.',
123:'Many people are gathering',124:'at Tomisaka Civic Park, which is serving as an evacuation shelter.',
125:'Breaches at the dam and along the coast',126:'have left all of Tomisaka submerged.',
127:'Only Tomisaka Station and Media Tower',128:'appear to have escaped flooding,',
129:'but they too are expected to be inundated before long.',
130:'Rescue boats and helicopters',131:'are heading out to rescue evacuees.',
132:'Evacuees are urged not to give up,',133:'and to keep making their way to safety.',
138:'Near Nirasawa Geo Section,',139:'the heavy rain is causing traffic congestion.',
144:'There appears to have been an accident at Nirasawa Station.',
145:'We will provide further information as it becomes available.',
147:'The ground throughout Nirasawa Ward has loosened,',
148:'and the area around the Haneshiro River Tunnel',149:'is also in a dangerous condition.',
150:'The rain is still showing no sign of easing,',151:"and the city's flooded areas continue to expand.",
152:'The damage is spreading from western Tomisaka',153:'toward the north.',154:'Residents should evacuate immediately.',
155:'The ground has also loosened severely in Umekawa Ward,',156:'so even greater caution is required.',
162:'In Hasuno Ward, most residents have evacuated,',163:'leaving it a ghost town.',
169:'Heavy rain is covering the whole city.',170:'Residents near the coast and rivers',171:'should exercise great caution.',
172:'The rain is causing continued traffic congestion',173:'in Nirasawa Geo Section.',
176:'Rainfall is still increasing,',
178:'Floodwater has now reached the area around Nirasawa Police Station,',
179:'and there is a risk of secondary disasters such as subsidence.',
184:'Flooding in Nirasawa Ward is accelerating.',185:'Please evacuate immediately.',
187:"The breach in the Haneshiro River's banks continues to widen.",
188:'The risk of flooding',189:'is also rising in Haneshiro Ward.',
191:'Residents continue to evacuate from various areas,',192:'while the flooded areas continue to expand.',
197:'Residents should exercise great caution',198:'and evacuate promptly.',
204:'Evacuees are currently stranded',205:'at Tomisaka Commercial High School.',
206:'Rescue teams are being dispatched,',207:'but rescue efforts are proving extremely difficult.',
208:'Flooding in Haneshiro Ward is accelerating,',209:'and it is now extremely dangerous',210:'to enter the ward.',211:'Please evacuate immediately.',
212:'Flooding at Tomisaka Station is currently minor.',213:'However, the station is expected',
214:'to be inundated within a short time.',215:'People nearby should exercise the utmost caution',216:'as they evacuate.',
217:'Flooding in Haneshiro Ward is accelerating,',
221:'There are also reports that evacuees',222:'are in extremely poor health.',
223:'The flooded areas of Umekawa Ward are expanding.',224:'Almost the entire ward is submerged,',
225:'making travel by car difficult.',226:'Rescue helicopters are heading',227:'to the flooded areas to help residents.',
228:'Please remain calm as you evacuate.',233:'Please evacuate immediately.',
234:"Hasuno Ward's residents have completed their evacuation,",
238:'If a breach occurs, the entire city',239:'could become submerged.',240:'Please evacuate Tomisaka immediately.',
241:'Flooding is also spreading in Chuo Ward.',242:'Part of the office district is submerged,',243:'making it a dangerous area.',
245:'Most of the city',246:'has lost power due to flooding.',
247:'There is no prospect of restoring essential services,',
248:'and although rescue teams are being reinforced,',249:'rescue efforts remain extremely difficult.',
}
cache = {rows[i]['jp']: t for i,t in news.items()}
for i in range(80,250):
    assert i in news or rows[i]['jp'] in cache, (i,rows[i]['jp'])
    T[i] = news.get(i,cache.get(rows[i]['jp']))
F = [
'Kakinuma Ward','Fushiyama Ward','Hasuno Ward','Haneshiro Ward','Minato Ward','Nirasawa Ward','Inaho Ward','Umekawa Ward','Chuo Ward',' Currently',
'Okutomi Dam','West Interchange','East Interchange','Angelina','Izumi New Town','Tomisaka Commercial High School',
'Umekawa Ward West Intersection','Residence Ichinotani','Tomisaka Sports Park','Central Geo Section 2','Media Tower',
'Haneshiro River Tunnel','Nirasawa Station','Nirasawa Geo Section','Banquet Venue','Nirasawa Police Station',
'Shintomi Pharmaceuticals','Tomisaka Station','Drain',
"It's a station near Nirasawa Geo Section.\nIt seems badly affected by the Haneshiro River breach.",
"There's a suburban shopping center nearby.\nIt seems little affected by the disaster, but...",
'A residential area with the apartment building I visited during the day.\nI also saw a man named Negishi around here...',
'The western interchange of the expressway\nrunning east to west through Tomisaka.',
'The eastern interchange of the expressway\nrunning east to west through Tomisaka.',
'The area around the family restaurant Angelina.',
'A new residential area that also serves as a commuter town for the city.',
"Tomisaka's only public commercial high school,\nwith a high proportion of female students.",
'Seek Time, a convenience store\non the outskirts of Izumi New Town.',
'Residence Ichinotani, a stylish apartment building\nin Izumi New Town.',
'This is Tomisaka Sports Park.\nA circus is currently performing here.',
'An office district built during the initial\nGeo Frontier Project.',
'This is Media Tower, a symbol\nof the Geo Frontier Project.',
'A tunnel with a viewing facility on the riverbed.',
'A monorail station in Nirasawa,\nin the western part of Tomisaka.',
'This is Nirasawa Geo Section.','This is the banquet venue.',
'A police station in Nirasawa,\nin the western part of Tomisaka.',
'This is Shintomi Pharmaceuticals.','This is Tomisaka Station.','This is a drain.',
'[PIL,1] shouted.\n[PIL,2] was caught by Detective Akimoto.',
'[PIF,1] rescued [PIL,2] from the car.',
'[PIL,1] called out to [PIL,2].\n[PIL,2] opened the shutter.',
"[PIL,1] called out to [PIL,2].\n[PIL,2] didn't open the shutter.",
'[PIL,1] asked [PIL,2] for help.\n[PIL,2] accepted the request.',
'[PIL,1] asked [PIL,2] for help.\n[PIL,2] declined the request.',
'[PIL,2] helped with the seesaw.',
"[PIL,2] didn't help with the seesaw.",
'[PIL,1] asked [PIL,3] for a ride.\n[PIL,3] let [PIL,1] into the taxi.',
'[PIL,1] asked [PIL,3] for a ride.\n[PIL,3] refused.',
]
assert len(F) == 60, len(F)
T.update({250+i:t for i,t in enumerate(F)})
G = [
"They don't seem interested.","...They don't seem to notice.",'Thank you.',"I can't accept this.",
'Thanks. This will help.',"I'm fine. You should use it, [PIL,2].",
'Thank you, but the thought is enough.',"I'll put it on right away.",'Thank you. That helped.',
'Um... Wait... That...',"Oh, no, I'm fine for now...","I've wanted to try wearing something like this.",
'[C,5]Changing the Upper- and Lower-Body Clothing\nof a Character Wearing a One-Piece Dress[C,15]',
'[C,5]By giving them compatible lower-body clothing\nand upper-body clothing (such as policewoman or waitress uniforms)[C,15]',
'[C,5]one after the other, you can change both\ntheir upper- and lower-body clothing.[C,15]',
"[C,5]Equipment you give away\nwill be removed from the player's inventory.[C,15]",
"I'm so happy!","I don't need that sort of thing!","...I don't want it.","I'll try it on right away.",
"If there's anything you don't need, I'll take it.",'Leave an item.','Take an item.','Do nothing.','Oh, really?',
"If there's anything you don't need,\njust let me know anytime.","If there's anything you don't need,\njust let me know anytime.",
"...Looks like you're not carrying anything you don't need...",
"Sorry, I don't have anything right now.","I'm carrying all I can.\nI can't take any more.",
'[C,5]By talking to the "Item Collector,"\nyou can leave items with him or collect them.',
'[C,5]You can also collect items left by\nother protagonists.',
"They don't seem to be carrying anything.",None,
'Forget that! Hurry up and help me!','Hold on to this for a little while.','Use that to open the emergency exit.',
'Take that upstairs... Hurry, get help...',"I'll use this later.",'Forget about that! Hurry up and help me!',
"Thanks. That'll help.",'I appreciate the thought.','Forget about that!\nHurry up and go get help!',
'2010 Tomisaka Flood','From the notes of a survivor','[PIL,1] [PIF,1]',
'Hoto Newspaper Reporter',"From Masayuki Sudo's reporting notes",'December 2010, Tomisaka',
'December 2010, Nirasawa Police Station, Tomisaka','Statement of the suspect, [PIL,2] [PIF,2]',
'To Aoyama','[PIL,2] [PIF,2]','Testimony of taxi driver [PIL,3] [PIF,3]',
'Memories of [PIL,4] [PIF,4]',"Saya Naruse's Memoirs",' ',None,
'What?\nF-For me?','Oh, thank you, [PL]...',"They're suffering too much to notice...",
'N-Never mind that. Take me to the rooftop...\nPlease...',
'Thank you, [PL].\nThat makes me happy.',"But I'm all right,\nso you should use it, [PL].",
"I-I can't manage it if you give it to me.\nPlease, [PL]... You...",
'F-Forget that sort of thing.\nGo find something that looks more useful.',
"They don't seem interested.","What's wrong?\nI asked you to see what it's like outside.",
"'s epilogue data.",'Do you wish to replay this epilogue?',': Save here?',': Overwrite here?','No data available.',
]
assert len(G) == 73, len(G)
T.update({310+i:t for i,t in enumerate(G)})
assert set(T) == set(range(383))
jp, us = source('jp','disc/SLPS_256.06'), source('undub','disc/SLUS_215.01')
groups = [('G03-A',0,55),('G03-B',55,80),('G03-C',80,134),('G03-D',134,180),('G03-E',180,250),('G03-F',250,310),('G03-G',310,383)]
for seg,start,end in groups:
    folder = ROOT/'translation/segments'/seg
    folder.mkdir(parents=True,exist_ok=True)
    assert not (folder/'messages.json').exists(), 'Never overwrite manual targets.'
    entries,preserved = [],[]
    for i in range(start,end):
        record = rows[i]['record_offset']
        row = original(jp,record)
        if T[i] is None:
            row.update(classification='nontext_candidate_visibility_unresolved',reason='One/two-byte nonprose-like source fragments in structural scan; preserve exact original bytes without inventing English or claiming nonvisibility. Requires classification before modifying/integrating.')
            preserved.append(row)
            continue
        delta = 0x780 if record < 0x344000 else (0x540 if record < 0x34db80 else (0x740 if record <= 0x34dce0 else 0x770))
        urecord = record+delta
        flags,pointer,ident = struct.unpack_from('<III',us,urecord)
        en,encoded = cstring(us,pointer-0xfef80)
        valid = flags & 0xff000000 == 0x1000000 and not ident and not any(ord(c)<32 and c!='\n' for c in en)
        row.update(file='SLPS_256.06',target_en=T[i],status='draft',timing='automatic_or_unknown' if 80<=i<250 else 'unknown',
                   us_decision='retained' if valid and en==T[i] else 'JP_correction_or_complete_connected_English_edit',
                   reason='Read complete JP/US context groups: preserve JP meaning, place/number, condition/degree, actor, tense and exact dynamic-command order; neighboring sentence fragments edited jointly. US news reflows content across rows, so no false row-level semantic equality.',
                   classification='source_whitespace_visibility_unknown' if not row['jp'].strip() else 'text_candidate_consumers_pending')
        if not row['jp'].strip():
            row['source_blank_intentionally_preserved']=True
        if valid:
            row.update(source_en=en,source_en_offset=pointer-0xfef80,source_en_pointer_offsets=[urecord+4],source_en_raw_hex=encoded.hex(),
                       source_en_record_offset=urecord,source_en_record_hex=us[urecord:urecord+32].hex(),
                       pairing_basis='Full JP/US groups manually read by content then exact metadata/pointers checked; late region deltas vary. News correspondence is at connected group level, not semantic equality of each row.')
        else:
            row.update(source_en=None,source_en_pair_status='No meaningful verified US counterpart for this whitespace/nonprose structural candidate; original JP preserved.')
        entries.append(row)
    manifest = dict(segment=seg,parent='G03',source=f'translation/segments/{seg}/messages.json',required_keys=[r['key'] for r in rows[start:end]],
                    scope_record_ranges=[[r['record_offset'],r['record_offset'],32] for r in rows[start:end]],external_dependencies=[],
                    preserved_original_records=preserved,status='draft',build_status='not_integrated',runtime_verified=False)
    for name,value in [('messages.json',dict(segment=seg,parent='G03',entries=entries)),('manifest.json',manifest)]:
        (folder/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (folder/'scene-card.md').write_text(
        f'# {seg} — bounded общая группа\n\nAssigned source rows {start}–{end-1}; {len(entries)}новых targets, {len(preserved)}original payload candidates preserved without target.\n'
        'Автор root; независимый review другого работника обязателен для каждого ключа. JP первичен, все JP/US группы прочитаны целиком, '
        'точные record/flags/pointers/CP932/NUL сохранены. Соседние части предложений совместно редактировались. '
        'US news меняет/сдвигает смысл между рядами; одинаковая дельта не доказывает semantic pair.\n'
        'Открыто: фактический consumer/ширина/буферы/pagination/тайминг, особенно news automatic/unknown; '
        'не добавлять новые показы без renderer/audio sync. Существующий рассинхрон не закрывается source-check.\n'
        'Поздние US offsets+0x540/+0x740/+0x770, ранние+0x780; все сверены по содержанию. '
        'Два несловесных кандидата и два whitespace record сохраняются буквально и не выдумываются как диалог.\n'
        'Названия мест/людей проектные из текущих источников; Kakinuma/Oshine/Fushiyama/Inaho/Seek Time не официально подтверждённые чтения. '
        'Tomisaka Sports Park не подменять Civic Park, original label differences сохранены.\n'
        'Составные epilogue/save fragments и PIL/PIF name composition требуют renderer proof; порядок исходных команд сохранён, names неhardcode. '
        'Generic display не раскрывать родство/имя раньше JP. Никакого ISO/active bank/RU/extracted. '
        'Этот generator исторический, reviewed JSON не перегенерировать.\n',encoding='utf-8')
    print(seg,len(entries),'draft targets,',len(preserved),'preserved original records')
