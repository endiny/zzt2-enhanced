"""Historical author draft, never overwrite current item targets."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).parent
scope = json.loads((ROOT / 'translation/plan/G04_remaining_scope.json').read_text(encoding='utf-8'))['items'][:40]
# Every JP/US field read together; retained US fields are selected explicitly.
targets = {
2: ('Adhesive Strip', 'An easy-to-use adhesive bandage for treating scrapes.'),
3: ('Bandage', 'A clean, stretchy bandage that restores half your BT.'),
177: ('Ramen', 'Rich, greasy ramen made with back fat. Requires cooking and prevents BT from dropping for a while.'),
191: ('Cup Noodles', 'Miso ramen that requires cooking and continuously restores BT for a while.'),
185: ('Wasabi Paste', 'Wasabi paste with a sharp, authentic kick, used as a topping for cooked food.'),
251: ('Thermal Box (Full)', 'A thermal box containing "[V0][V1]".'),
20: ('Trash Bag Foot Covers (A)', ''),
500: ('Taxi Driver Cap', 'A hat worn by taxi drivers that gives a clean, neat impression.'),
567: ('Hooded Jacket', 'A jacket made of thin fabric that blocks the wind.'),
509: ('Taxi Driver Coat', 'A jacket worn by taxi drivers that gives a clean, neat impression.'),
544: ('Lab Coat', 'A thin-fabric jacket worn by doctors that gives a very clean impression.'),
548: ('Leather Jacket', 'A leather jacket with a special coating that keeps light rain from soaking in.'),
562: ('Designer Suit Jacket', 'A warm, custom-made jacket that is easy to move in and showcases meticulous craftsmanship.'),
601: ('White Jacket', "A light, casually worn women's jacket that gives a neat, clean impression."),
602: ('Peacoat', "An elegant women's coat made from carefully selected thin, refined fabric."),
603: ('Logo Jacket', 'A nylon jacket for female staff that blocks wind and resists rain.'),
519: ('Knit Sweater', "A warm, knitted sweater that fits the contours of a man's body."),
557: ('Tank Top', 'A thin, sleeveless shirt favored by men who take pride in their physique.'),
564: ('Dress Shirt', "A men's shirt with a basic design and a soft feel."),
610: ('Pink T-shirt', "A woman's small, pink T-shirt."),
611: ('Knit Turtleneck', "A knitted women's top that keeps you warm right up to the neck."),
612: ('School Blazer', 'A uniform worn by female high school students.'),
615: ('Gym Shirt', 'Clothing worn by female high school students, designed for ease of movement.'),
617: ('One-piece Dress', "A custom-made women's dress with thin, light fabric that still provides plenty of warmth."),
618: ('Velour Dress', "A collared women's dress made with elegant, luxurious-looking velour."),
523: ('Driving Pants', 'Slacks worn by male taxi drivers that give a clean, neat impression.'),
526: ('Black Pants', "Warm men's formal pants that are easy to move in."),
565: ("Men's Slacks", "Wrinkle-resistant men's slacks that showcase a craftsman's meticulous attention to detail."),
620: ('Suede Skirt', 'A leather skirt with a cute design.'),
621: ('Black Slacks', "Warm women's formal pants that are easy to move in."),
622: ('School Skirt', "A female high school student's skirt."),
624: ('Gym Pants', 'Pants worn by female high school students, designed for ease of movement.'),
530: ('Woven Sandals', "A pair of men's straw sandals that\nare rarely seen these days."),
531: ('Driving Shoes', 'Shoes worn by male taxi drivers that give a clean, neat impression.'),
627: ('Waitress Shoes', 'Simply designed shoes worn by waitresses.'),
628: ('Black High Heels', "High-heeled women's shoes that project a celebrity image."),
631: ('Leather Boots', "Women's boots crafted with care from leather given a water-repellent finish."),
632: ('School Shoes', 'A pair of shoes worn by girl students.'),
633: ('Indoor Shoes', "A girl's pair of shoes worn indoors."),
636: ("Saeki's Bare Feet", 'You get cold from the feet up without shoes.'),
}
notes = {
2: 'JP treats scrapes; US adds small size and minimal BT restoration, which JP does not state.',
3: 'Restore stretchy/elastic property and half-BT recovery; US fits-anywhere paraphrase loses elasticity.',
177: 'Restore ramen/back fat and finite while-duration; no pork species is added beyond JP back fat.',
191: 'Restore cup in name, miso ramen and continuous finite-duration BT recovery; US small cup not stated.',
185: 'Restore paste and sharp authentic pungency; do not add US traditional Japanese provenance.',
251: 'Restore full marker; V0/V1 exact order and adjacency retained, no invented fixed contents.',
20: 'Preserve garbage-bag material and A variant. Original description is exactly empty in both editions; invent nothing.',
500: 'Restore clean/neat impression, not a claim of actual hygiene.',
567: 'JPパーカー is hooded outerwear; not necessarily a thick parka. Thin fabric and wind exclusion retained.',
509: 'Restore clean/neat impression and taxi-driver use.',
544: 'White coat is medical upper garment, not US gown; preserve thin fabric/doctor/clean impression.',
548: 'Restore conditional light-rain resistance; US blanket waterproof is stronger than JP.',
562: 'Restore suit/brand role, ease of movement, warmth, custom manufacture and craftsmanship.',
601: 'Restore white jacket and women; casually/lightly worn rather than claiming overcoat.',
602: 'Peacoat is explicit JP; preserve material selection, thinness and elegant impression.',
603: 'Restore logo/nylon/female-staff role. Rain-resistant is not absolute waterproof.',
519: 'Restore male body-contour fit and yarn knitting/warmth.',
557: 'Restore male physique-pride use, omitted US; no extra motivation beyond JP.',
564: 'Preserve basic design, male use and soft touch, no additional formal-fabric claim.',
610: 'Both US fields correspond to JP name plus explicit small/pink/female description; retained.',
611: 'Restore warmth up to neck, knitting and female use.',
612: 'Restore female high-school level rather than generic student.',
615: 'Restore gym purpose, female high-school use and ease of movement; no inferred jersey fabric.',
617: 'Restore custom-made/warm despite thin-light fabric; omit US tight/formfitting/low-insulation additions.',
618: 'Velour and velvet are not silently equated; restore collar and luxurious material impression.',
523: 'Restore male taxi-driver slacks and clean impression.',
526: 'Restore formal role and ease of movement alongside male warmth.',
565: 'Restore wrinkle resistance and workmanship, not unsupported tailor-made process.',
620: 'US name and description match JP suede/leather and cute design; retained.',
621: 'Restore movement comfort alongside female/formal/warm.',
622: 'US name and description match JP; retained.',
624: 'JP pants do not establish exact bloomer cut. Preserve gym purpose, female high-school use and movement.',
530: 'US matches male straw sandals and present-day rarity; retained with trailing padding trimmed.',
531: 'Restore male taxi-driver role and clean impression.',
627: 'Restore waitress role in name and simple design; US comfort/might wear adds/weakens information.',
628: 'JP projects celebrity/high-status image, not US sexy appeal; heel and female use retained.',
631: 'Preserve care in leather use plus water-repellent treatment; not waterproof.',
632: 'US correctly identifies girls/student shoes; retained.',
633: 'JP indoor shoes not necessarily slippers; female use retained.',
636: 'JP Saeki name follows project glossary, no US Amber. Bare feet plural and cold starting at feet preserved.',
}

def prepare(segment, rows, translations, reasons, directory):
    assert not (directory/'items.json').exists(), 'Never overwrite manual targets.'
    jp = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
    us = (ROOT / 'extracted/undub/disc/SLUS_215.01').read_bytes()
    entries=[]
    for row in rows:
        ident=row['item_id']; names=translations[ident]; reason=reasons[ident]
        entry=dict(key=row['key'],item_id=ident,jp_record=row['jp'],source_en_record=row['source_en'],
                   jp_record_hex=jp[row['jp']['record_offset']:row['jp']['record_offset']+0x4c].hex(),
                   us_record_hex=us[row['source_en']['record_offset']:row['source_en']['record_offset']+0x4c].hex(),
                   target_en=dict(zip(('name','description'),names)),reason={'name':reason,'description':reason},
                   status='draft',model_status='global_definition_scene_binding_pending',
                   runtime_verified=False,layout_status='pending_actual_item_panels_and_dynamic_expansion')
        if row['jp']['description']['text']=='':
            assert row['source_en']['description']['text']=='' and names[1]==''
            entry['source_empty_description_intentionally_preserved']=True
        entries.append(entry)
    def save(file,obj):
        (directory/file).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    save('items.json',dict(segment=segment,parent='G04',items=entries))
    save('manifest.json',dict(segment=segment,parent='G04',source=f'translation/segments/{segment}/items.json',
                            item_ids=[r['item_id'] for r in rows],required_keys=[r['key']+'.'+f for r in rows for f in ('name','description')],
                            status='draft',build_status='not_integrated',runtime_verified=False,
                            binding_note='Global definitions only, no scene grant/use/unlock claim.'))
    print(f'{segment}: {len(entries)}definitions/{len(entries)*2}fields drafted.')

if __name__=='__main__':
    prepare('G04-A',scope,targets,notes,OUT)
