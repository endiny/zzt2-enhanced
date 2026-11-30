"""Historical G04-C author draft; source placeholders kept explicit."""
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'translation/segments/G04-A'))
from prepare_draft import prepare

scope=json.loads((ROOT/'translation/plan/G04_remaining_scope.json').read_text(encoding='utf-8'))['items'][80:120]
targets={
211:("Tsuge's Phone","Tsuge's cell phone."),
212:('Broken Music Box','A broken music box.'),
125:("Honda's ID Card",'An ID card belonging to Honda.'),
230:('DVD','A DVD.'),
234:("[PIL,2]'s Employee ID","[PIL,2] Satoshi's employee ID."),
16:('Placed White Trash Bag (Half Full)',''),
17:('Placed White Trash Bag (Full)',''),
45:('Mineral Water','Mineral water.'),
135:('Black Umbrella','A commonly used tool for keeping the rain off.'),
246:("Bejeweled Woman's Umbrella","For the bejeweled woman's exclusive use."),
800:('Lighter Fluid A','Type A refill fluid for a lighter.'),
801:('Lighter Fluid B','Type B refill fluid for a lighter.'),
19:('Fuel','A source of fuel.'),
113:('Nonflammables','Nonflammable material.'),
114:('Flammable Garbage','Garbage that you can light if you have a lighter, drying your clothes and restoring half your BT.'),
115:('Large Flammable Garbage','Large garbage that you can light if you have a lighter, allowing you to warm up.'),
79:('Flyer','A PAPCO flyer.'),
93:("Geo's Guidelines 2","Geo's guidelines 2."),
94:("Geo's Guidelines 3","Geo's guidelines 3."),
96:('Disaster Master Certificate','A certificate recognizing the title of "Disaster Master."'),
110:('Weekly Magazeen','A weekly magazine.'),
116:("Fujimiya's Snapshot",'A snapshot of Haruka Fujimiya.'),
129:('21 Drug Advertisement','Aiming for number one in the industry!\nYour medicine cabinet: 21 Drug!'),
133:("Negishi's Documents",'Documents belonging to Negishi.'),
169:('Note','A note.'),
170:('Document','A reference document.'),
171:('Code Chart','A code chart.'),
172:('Confidential Documents','Confidential documents.'),
173:('Letter from Fujimiya','A letter from Fujimiya.'),
204:('GEO Guide','A guide to the Geo Section.'),
233:('Shintomi Pharmaceuticals Facility Plan','A guide showing the layout of the facility.'),
238:("Satoshi's Email Copy",'A copy of the email text left on\n[PIL,2] Satoshi\'s computer.'),
239:("[PIL,5]'s Email Copy",'A copy of the email text left on\n[PIL,5] [PIF,5]\'s computer.'),
153:('Drum Bonfire','A bonfire in a drum.'),
998:('Warming Point','The NULL version of a Warming Point.'),
120:('Soft-top',"A part fitted in place of a window\nto protect the vehicle's interior from rain."),
400:('Starting Compass','A compass you have from the start.'),
401:('Civic Disaster Center Compass','A compass received for completing training at the Tomisaka Civic Disaster Center.'),
437:('Oyoyo Compass','A compass of "Oyoyo," the partner of "Gussun." On rare occasions, Oyoyo is apparently mistaken for Gussun.'),
999:('???',''),
}
notes={
211:'Tsuge follows original JP/project glossary, not US Schiller. No new role or behavior inferred.',
212:'US name/description match JP broken music box; retained.',
125:'Honda follows JP/project glossary, not US Briggs; ID ownership only.',
230:'JP literal spaced DVD normalized to readable DVD; good US description retained.',
234:'Restore employee-specific ID and Satoshi project reading; exact PIL2 unchanged and current partial fixed-name order followed.',
16:'Literal placed/white/HALF state marker preserved in name; original description empty in both editions, no invented effect.',
17:'Literal placed/white/FULL state marker preserved in name; original description empty in both editions.',
45:'JP simply mineral water; no extra definition required. Name/description kept natural and equivalent.',
135:'Restore generic commonly used rain-prevention tool description; black retained in name.',
246:'JP descriptive woman-with-jewels role deliberately retained, not US Phillis proper name. Exclusive intended use does not prove runtime restriction.',
800:'Restore refill purpose, type A unchanged.',
801:'Restore refill purpose, type B unchanged.',
19:'US matches literal fuel; retained.',
113:'US matches nonflammable material; retained.',
114:'Restore possession of lighter as condition, clothes drying and half-BT recovery; no blanket unconditional warmth effect.',
115:'Preserve lighter possession condition and warming purpose for large garbage; existing US mostly matches, natural wording aligned with114.',
79:'Original PAPCO branding and flyer form, not US ICON Shopping Mall. ASCII rendering follows original fullwidth letters.',
93:'Match existing ITEM0086 Geo\'s Guidelines title, retain sequel2.',
94:'Match existing ITEM0086 title, retain sequel3.',
96:'Restore explicit Disaster Master title award, consistent T01 grade; no invented complete-all-courses/US center claim.',
110:'Originalマガジーン product title rendered Magazeen, not US Grove; proposed English branding only. Good weekly-magazine description retained.',
116:'Name remains surname-only; description explicitly has full Haruka Fujimiya in JP. No US Stephanie substituted.',
129:'Restore brand21Drug, aspiring number-one slogan and medicine-cabinet metaphor; US best-service/neighborhood slogan differs.',
133:'JP Negishi ownership, not US Jaden authorship; no unsupported author claim.',
169:'US matches generic note; retained.',
170:'US reference-document rendering corresponds to資料; retained.',
171:'US code chart matches JP; retained.',
172:'Confidential materials, no added US very-intensifier.',
173:'JP says only Fujimiya, not specific Stephanie/full name; no new gender or relationship inferred.',
204:'Original GEO title and Geo Section setting, not US Downtown Geo.',
233:'Restore full Shintomi Pharmaceuticals company, facility-plan form and structural-layout purpose; no US NorCal branding.',
238:'Restore copy-of-email distinction and original Satoshi; exact PIL2 unchanged, no US David.',
239:'Preserve PIL5 then PIF5 as original command order, not US reversal; copy-of-email and PC source retained.',
153:'JP drum bonfire does not state empty or oil contents; no US added oil-barrel claim.',
998:'Source explicitly NULL version; preserve diagnostic placeholder rather than invent unuseable gameplay restriction.',
120:'Restore replacement of window and protection of cabin from rain; US window-section position is incomplete.',
400:'Source from-start possession, not invented ordinary/standard performance claim.',
401:'Original civic disaster center and completing training; align with T01 project center name. No source-level shortening to Cmp.',
437:'Original Oyoyo/Gussun names, partner relation and rare mistaken identity; US cartoon/Kiddo substitution omitted. Romanizations are project proposals, not verified official branding.',
999:'Literal unknown marker retained as ASCII???; source description empty, unknown runtime visibility and no invented identity.',
}

if __name__=='__main__':
    prepare('G04-C',scope,targets,notes,OUT)
    p=OUT/'items.json';card=json.loads(p.read_text(encoding='utf-8'))
    for row in card['items']:
        if row['item_id'] in (16,17,998,999):
            row['classification_status']='literal_source_state_or_placeholder_preserved_runtime_visibility_unknown'
    p.write_text(json.dumps(card,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
