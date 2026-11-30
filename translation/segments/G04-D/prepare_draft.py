"""Historical final32 item drafts; diagnostic/attachment labels remain explicit."""
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'translation/segments/G04-A'))
from prepare_draft import prepare

scope=json.loads((ROOT/'translation/plan/G04_remaining_scope.json').read_text(encoding='utf-8'))['items'][120:]
targets={
167:('Crowbar','A tool that uses leverage to lift objects or pry them open.'),
65:('Kitchen Phone','None'),
997:('Ignition Item','An ignition item.'),
112:('Relief Kitchen Meal','A meal from a relief kitchen.'),
136:('Cosmetics Set','Makeup tools for keeping your appearance neat.'),
215:("Old Guy's Glass",'A glass held by a drunk man.'),
216:('Mug (Attachment)','A character attachment item.'),
217:('Blanket (Attachment)','A character attachment item.'),
218:('Oar','An oar used for a rowboat.'),
219:("Aoyama's Knife (Attachment)",'A character attachment item.'),
220:('Hatsuka (Attachment)','For attachment to NPC198.'),
124:("Akimoto's Radio","Tentative: Akimoto's radio."),
227:("Tentative: Photo of Fujimiya's Mother","Tentative: A photo of Fujimiya's mother."),
231:("Tanabe's Handgun",'A character attachment item.'),
248:('Oar','An oar used for a rowboat.'),
213:('Gun','Tentative: Gun.'),
252:('Pinup Magazine (Attachment)','A character attachment item.'),
261:('Note (Attachment)','A character attachment item.'),
260:("Aoyama's Glasses (Attachment)",'A character attachment item.'),
263:("Saeki's Older Brother's Letter (Attachment)",'A character attachment item.'),
265:("Son's Photo (Attachment)",'For character attachment.'),
235:('Cigarette (Attachment)','A character attachment item.'),
266:('Confidential Document (Attachment)','A character attachment item.'),
236:('Coffee Milk (Attachment)','A character attachment item.'),
268:("Saeki's Older Brother's Letter (Hayami Attachment)",'A character attachment item for PL05.'),
269:("Saeki's Older Brother's Letter (Naruse Attachment)",'A character attachment item for NPC06.'),
237:("Hayami's Employee ID",'A character attachment item.'),
273:('Data Disc (Attachment)','A character attachment item for PL01.'),
250:('Spoon (Attachment)','A character attachment item.'),
270:('Blanket (Character Attachment)','A character attachment item.'),
279:('Data Disc (Attachment)','A character attachment item for PL06.'),
141:('Meal','A meal.'),
}
notes={
167:'Restore leverage/lifting/prying purpose; US adds nails and broken doors absent from JP.',
65:'JP description literallyなし; preserve None as diagnostic text, not empty string or invented phone function.',
997:'Preserve generic ignition-item marker. Definition does not establish a concrete obtainable tool.',
112:'Restore relief-kitchen origin rather than generic US Food/plate.',
136:'Restore set and grooming-appearance purpose.',
215:'Restore colloquial older-man role in name and drunk-holder association; no unsupported proper name.',
216:'JPマグカップ is mug, not US cap typo. Source attachment suffix/purpose retained.',
217:'Source blanket/attachment matches US; retained with casing/padding normalization.',
218:'JP only rowboat oar; no added US pole shape/broad blade/steering-specific description.',
219:'Original Aoyama from glossary, not US Aidan; source attachment suffix retained.',
220:'Originalハツカ transliterated Hatsuka as project proposal, not US HikaChu. NPC198 literal kept; no new identity/species claim.',
124:'Original秋元 rendered Akimoto, consistent reading of glossary秋本 but original kanji left intact; Tentative marker retained.',
227:'Source仮 explicitly retained in both fields, surname-only Fujimiya and mother relation not expanded to a given name.',
231:'Original Tanabe name, explicit handgun. Attachment descriptor is literal, not gameplay acquisition claim.',
248:'Same JP description as218; same EN. Remove unmentioned US blade/pole/steering detail.',
213:'Original description has仮 and must remain Tentative; US drops it.',
252:'JPグラビア is pinup/photo-model magazine, not US gossip genre; original attachment label preserved.',
261:'US note/attachment corresponds to JP; retained with case normalization.',
260:'Original Aoyama and attachment suffix, not localized Aidan; exact attachment description retained.',
263:'Source older-brother distinction preserved; no added Satoshi/PIL or assumed ownership/read link to other item IDs.',
265:'Source son/photo and attachment label preserved, no invented father/son name or actor.',
235:'US matches cigarette/attachment; retained with case normalization.',
266:'US confidential document/attachment matches JP; retained with case normalization.',
236:'US coffee milk/attachment matches JP; retained with case normalization.',
268:'Source older brother, static Saeki, Hayami-attachment specificity and PL05 literal retained; no inferred runtime NPC availability.',
269:'Source older brother, static Saeki, Naruse-attachment specificity and NPC06 literal retained.',
237:'Original Hayami name, no US Ivan; source attachment descriptor retained though name lacks explicit suffix.',
273:'Source data disc/attachment and exact PL01 preserved.',
250:'US spoon/attachment matches JP; retained with case normalization.',
270:'US blanket/character attachment matches JP; retained with case normalization.',
279:'Source data disc/attachment and exact PL06 preserved; no merge with separate273 definition.',
141:'JP generic meal, not necessarily ration; good US description retained.',
}

if __name__=='__main__':
    prepare('G04-D',scope,targets,notes,OUT)
    p=OUT/'items.json';card=json.loads(p.read_text(encoding='utf-8'))
    for row in card['items']:
        jp=row['jp_record']; combined=jp['name']['text']+' '+jp['description']['text']
        if 'アタッチ' in combined or 'キャラタッチ' in combined:
            row['classification_status']='character_attachment_definition_runtime_visibility_unknown'
        elif '仮' in combined or row['item_id'] in (65,997):
            row['classification_status']='literal_diagnostic_or_placeholder_definition_runtime_visibility_unknown'
    p.write_text(json.dumps(card,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
