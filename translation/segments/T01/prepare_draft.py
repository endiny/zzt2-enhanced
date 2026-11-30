"""Historical T01 author draft; refuses to overwrite manual JSON targets."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from find_text import messages
from check_unmarked_text import structural_records
from catalog_choice_menus import audit_file

OUT = Path(__file__).parent
assert not (OUT / 'scene.json').exists(), 'Never overwrite manual targets.'
queue = json.loads((ROOT / 'analysis/segmentation/segments/T01.json').read_text(encoding='utf-8'))
mes_changes = {
1: ('Could you go to the rooms downstairs first?', 'JP polite request to go to downstairs rooms; US adds love and changes request into looking.'),
3: ("Please, don't say that...", 'JP polite pleading; US invents profanity/abuse.'),
5: ("I'm sorry\nfor splashing water on you earlier...", 'Restore apology for earlier water splash; US drops event.'),
7: ("You're taking on the final room, then.", 'Natural connected JP challenge statement.'),
10: ("You might be the fastest\nI've ever seen.", 'JPかも hedges fastest claim; US makes categorical.'),
12: ("I'd say you're doing pretty well.", 'Preserve tentative assessment instead of definite US pretty good job.'),
13: ('You really took your time there.', 'JPもたついてた describes slow progress, not general ability.'),
16: ("You might be the wettest person\nI've ever seen.", 'JPかもしれない hedges superlative; keep wetness.'),
17: ("You're doing pretty well.", 'Repair US adverb good→well without semantic change.'),
18: ('As always, drying off when you get wet\nis the basic rule.', 'Restoreやっぱり/basic rule; dry off rather than dry up.'),
19: ("Don't worry about collapsing like that.", '行き倒れ specifically collapsing, not generic failure.'),
20: ("What matters is that you don't collapse\nin a real disaster.", 'Restore actual disaster and collapse; do not generalize to failure/situation.'),
22: ("That might be the best shout\nI've ever heard.", 'JPかも hedges best shout; US categorical.'),
27: ("It's finally time to take on\nthe rooms on the second floor.", 'Restore challenge rooms rather than mere movement upstairs.'),
28: ("To dash across that narrow bridge...", '一本橋 is narrow bridge; log material not stated. Retain astonishment.'),
30: ('You really commit to your jumps.', '思いきりがいい means decisiveness/boldness, not proof of fearlessness.'),
33: ("Pull yourself together.\nThe final room is next.", 'Restore recovery after setbacks and next-room relation.'),
34: ('Your legs are incredibly strong!', 'JP specifically legs/lower body; US generic strength loses feature.'),
35: ("I've never seen legs\nas strong as yours.", 'Continue same strong-legs praise, not overall strength.'),
36: ("To make it all the way to Geo...", 'Restore reach-all-the-way emphasis with source trailing thought.'),
39: ('I wonder if anyone can earn a "COOL."', 'Preserve literal grade COOL rather than normalize its display case.'),
40: ('Please go over to Geo\nand try talking to him.', 'Restore both approaching and trying to talk.'),
41: ('Hold down [C,2]×[C,15]\nand tilt the [C,14]left analog stick[C,15].', 'Exact JP button glyph and color order retained; US font-code character not imported.'),
42: ('Tilt the [C,14]left analog stick[C,15] all the way\nto "Dash" (move at full speed).', 'JP dash/full stick/full speed; US incorrectly Walk.'),
43: ('Tilt it slightly to "Run"\n(move at a jog).', 'JP slight tilt/jog; US adds cross-button requirement and color command.'),
45: ('Face something that interests you and press\n[C,4]○[C,15] to "Examine" it.', 'Restore facing/interest and original circle glyph; examine action.'),
46: ('To talk to someone, face them\nand press [C,4]○[C,15].', 'Restore facing person and source circle glyph.'),
48: ('Try picking up the warmer.', 'カイロ is pocket warmer, not US heating pad; generic speech distinct from quoted current item name.'),
49: ('An "Item" is indicated\nby a [C,2]blue arrow[C,15].', 'Faithful source arrow/color and item label, natural English.'),
50: ('Face an item and press [C,4]○[C,15]\nto pick it up.', 'Original circle glyph; preserve facing item.'),
51: ('Try using the warmer.', 'Restore JP warmer rather than US heating pad.'),
52: ('Press [C,7]□[C,15] to open the item menu.', 'Original square glyph, exact color sequence.'),
53: ('From the item menu, select "Use" →\n"Disposable Warmer."', 'Preserve source arrow; use current user-approved ITEM0051 name.'),
56: ('A [C,12]yellow arrow[C,15] indicates\na "Warming Point."', 'Project Warming Point, not US Survival Point; exact color order.'),
57: ('At Warming Points, your clothes dry\nand your condition improves.', 'Preserve JP drying and recovery; generic体調 not expand into invented numerical mechanism.'),
58: ("You can also save and eat,\nthough you can't do that here.", 'Restore explicit here-exclusion and eating, not US universal saving/cooking at any point.'),
60: ('Press [C,14]L1[C,15] to "Shout."', 'Good US content retained, trim trailing padding; JP fullwidth button label localized.'),
63: ('Face the chair, hold down [C,4]○[C,15],\nand use the left analog stick to move it.', 'Restore facing/moving chair; no extra US color commands. Source circle retained.'),
65: ('Hold down [C,14]R1[C,15] and move the [C,14]left analog stick[C,15]\nto "Crawl."', 'Preserve JP command order: R1 before stick, unlike US reordering.'),
66: ('Try jumping to the platform over there.', 'Restore destination platform, not generic other side.'),
67: ('Run toward a gap in the footing\nto "Jump."', 'JP running toward place without footing, no new jump button.'),
68: ('Try climbing onto the platform over there.', 'Restore destination platform omitted by US.'),
71: ('Try climbing up the step.', 'No added Now; JP step action.'),
74: ('Face the ladder and press [C,4]○[C,15]\nto grab it.', 'Restore original circle and facing ladder.'),
75: ('Use the left analog stick\nto climb up and down the ladder.', 'JP has no added US color commands; both directions retained.'),
76: ('Try crossing the narrow bridge.', 'No unproved log material; JP narrow bridge.'),
77: ('Tilt the [C,14]left analog stick[C,15]\nto "Walk."', 'US matches JP instruction; whitespace cleanup only.'),
79: ('Try hanging down and dropping off.', 'Differentiate release/drop from climbing down.'),
81: ('While hanging, press [C,2]×[C,15]\nto let go and "Drop Down."', 'Restore letting go, source cross glyph; US Descend lacks release.'),
83: ("You'll be swept away\nwhere the current is strong.", 'Natural JP causal location; no omitted content.'),
84: ('Try pressing [C,14]R1[C,15] near the pillar.', 'JP asks pressing near pillar, US asserts resulting cling; preserve actual instruction.'),
85: ('Press [C,14]R1[C,15] to "Brace."\nNear pillars and similar objects, you "Cling."', 'Restore two distinct mechanics: brace in current versus cling near structure.'),
86: ('Bracing or clinging\nlets you withstand the current.', 'Restore bracing alternative omitted by US.'),
88: ('Cling to an object and move the [C,14]left analog stick[C,15]\nto move while clinging.', 'Retain source object/action/command; natural movement term.'),
89: ('Face a door and press [C,4]○[C,15]\nto open it.', 'Original circle glyph.'),
91: ('In Room 2, you can try using "Items"\nand "Warming Points."', 'Restore experience/try, not US importance of survival point.'),
93: ('In Room 3, you can try special actions\nsuch as "Shouting" and "Carrying."', 'JP special-action examples; US adds attention purpose and items-only carry.'),
95: ('In Room 4, you can try special movement\nsuch as "Jumping" and using "Ladders."', 'Preserve special movement examples.'),
97: ('In Room 5, you can try ways to avoid danger,\nsuch as "Clinging."', 'Restore avoiding danger, omitted US.'),
98: ("This fountain is modeled after Tomisaka.\nWhat do you think? Isn't it beautiful?", 'Preserve city/place and question; US Del Ray not imported.'),
99: ("This is the center's reception desk.", 'Preserve当センター possession.'),
101: ('You can see into Room 2\nfrom here.', 'Restore here viewpoint.'),
104: ('Welcome.\nWelcome to the Tomisaka Civic Disaster Center.', 'Original named civic disaster center, not localized relief center. Project translation, not official English name.'),
105: ('The center has five rooms where you can\nexperience various disaster situations.', 'Restore disaster situations purpose, not unspecified different experience.'),
106: ("If you get plenty of practice here,\nyou'll be ready even for a sudden disaster.", 'JP reassurance through experience, not added virtual technology/vital knowledge claim.'),
107: ("Now, I'll show you to the first room.", 'Restore guide and first room, not generic training start.'),
108: ('The first room is this way.', 'JP directs to first room, not Welcome.'),
111: ('"Disaster Master."', 'Restore災害 qualifier in rank.'),
112: ("You've completely mastered our center.\nCongratulations!", 'JP full mastery, not extra flawlessly/every simulation performance claim.'),
113: ("But don't let your guard down\nin a real disaster.", 'US completely replaces warning with learning techniques; restore warning/real disaster.'),
114: ('"Disaster Elite."', 'Restore災害 rank qualifier.'),
115: ("That's an excellent score.\nTry aiming even higher.", 'Restore praise and suggestion; no invented conquer-new-goals clause.'),
116: ('"Disaster Honor Student."', 'JP優等生 is high-achieving student, not US Average.'),
117: ('By moving more efficiently,\nyou can further improve your skills.', 'Restore efficiency and polish actions, no added score requirement.'),
118: ('"Disaster Trainee."', 'JP練習生 trainee, not US Satisfactory.'),
119: ('Try acting more cautiously.\nYou should make far fewer mistakes.', 'Preserve advice and predicted fewer mistakes; no invented higher-score clause.'),
120: ('"Disaster Beginner."', 'JP初心者 beginner, not US Adequate.'),
121: ("You don't seem used to it yet.\nTry a few more times and you'll surely improve.", 'Restore unfamiliarity, repeated experience, reassurance.'),
122: ('When disaster strikes,\nput what you experienced here to use.', 'Restore imperative/practical future use instead of US abstract skills.'),
126: ("There's a Geo in every room.", 'No invented anxious waiting from US.'),
127: ("Talking to Geo ends\nthat room's simulation.", 'JP explicit end-condition; US helpful information/reward is invented.'),
128: ('Now, go over to Geo\nand try talking to him.', 'Restore both approach and try talking.'),
129: ('Tilt the [C,14]left analog stick[C,15] all the way\nto "Dash" (move at full speed).', 'JP Dash/full tilt/full speed, US mistakenly Walk.'),
130: ('Tilt it slightly to "Run"\n(move at a jog).', 'No extra US cross-button requirement/color commands.'),
131: ('Hold down [C,2]×[C,15]\nand tilt the [C,14]left analog stick[C,15].', 'Original cross and source color command order.'),
132: ('Face something that interests you and press\n[C,4]○[C,15] to "Examine" it.', 'Original circle, facing and interest; natural English.'),
133: ('To talk to someone, face them\nand press [C,4]○[C,15].', 'Restore facing and source circle.'),
136: ("I'll give you a stamp\nto show you made it to me.", 'JP reaching mascot, not US completing several simulations.'),
137: ('Check the map later.\nPress [C,14]R3[C,15] to view it.', 'Restore later map-check request plus R3 instruction.'),
138: ("See you! I'll be waiting\nin the next room!", 'No invented good luck; casual mascot farewell retained.'),
139: ('Press [C,8]△[C,15] to enter "First-Person View."', 'Original triangle glyph, no US font-code substitute.'),
140: ('Hold down [C,8]△[C,15] and move the [C,14]left analog stick[C,15]\nto look around.', 'Source command order triangle before stick; US reverses.'),
141: ('Press [C,14]L2[C,15] to move the camera\nback behind you.', 'JP camera behind player, not asserted switch to third-person mode.'),
142: ('From here on,\nyou can choose the rooms freely.', 'Preserve freedom to select rooms, not singular desired room.'),
143: ('Face a door and press [C,4]○[C,15]\nto open it.', 'Original circle and facing door.'),
144: ("I'll accompany you as your guide.", 'Restore accompanying role.'),
145: ("It's a pleasure to be your guide.", 'Contextual politeよろしく continuing guide introduction; no added successful completion claim.'),
149: ('If you stay wet, your body temperature (BT)\nwill gradually decrease.', 'User-approved BT terminology; source gradual wetness effect.'),
150: ('When your condition worsens (BT gets low),\nyou can no longer dash.', 'Restore low condition/BT threshold rather than always decreasing ability.'),
151: ('If it gets even worse, you will "Collapse,"\nresulting in a game over.', 'Preserve progression and collapse/end outcome.'),
152: ('Try warming yourself up with that warmer.', 'US wrongly says dry clothes over there; JP use that pocket warmer.'),
154: ('Face an item and press [C,4]○[C,15]\nto pick it up.', 'Original circle and facing item.'),
155: ('Now, try picking up the warmer.', 'Preserve introductoryそれでは and correct warmer object.'),
156: ('Try picking up the warmer.', 'Correct warmer, not US heating pad.'),
157: ('Press [C,7]□[C,15] to open the item menu.', 'Original square glyph.'),
158: ('From the item menu, select "Use" →\n"Disposable Warmer."', 'Original arrow and current canonical item name.'),
159: ('Try using the warmer.', 'Correct warmer object.'),
160: ('Now, please go over to Geo.', 'Preserve transition and politely proceed.'),
162: ('A [C,12]yellow arrow[C,15] indicates\na "Warming Point."', 'Current Warming Point term, exact colors.'),
163: ('At Warming Points, your clothes dry\nand your body temperature (BT) recovers.', 'Preserve both effects and explicit BT label.'),
164: ("You can also save and eat,\nthough you can't do that here.", 'Restore tutorial here-exclusion; US universal point claim wrong.'),
165: ('Now, please move to the Warming Point.', 'Current term, transition, move instruction.'),
166: ('A real soaking-wet heartthrob, huh?', 'Preserve水もしたたるいい男 pun on wetness and handsome man; US deletes joke.'),
168: ("Geo is facing the other way.\nHe doesn't seem to have noticed you.", 'Preserve seems instead of definite failure to see.'),
173: ('A [C,8]green arrow[C,15] indicates an object\nyou can "Carry."', 'Good US meaning retained; direct action label and whitespace normalization.'),
174: ('Face the chair, hold down [C,4]○[C,15],\nand use the [C,14]left analog stick[C,15] to move it.', 'Restore chair/facing/move; source commands circle before stick.'),
176: ('Hold down [C,14]R1[C,15] and move the [C,14]left analog stick[C,15]\nto "Crawl."', 'Restore crawl, exact JP command order.'),
179: ("All right!\nI'll give you a stamp.", 'JP future stamp action, no added evaluation beyondよーし.'),
180: ("The rooms on the second floor\nshould be open by now.", 'Restore tentative availability, not categorical permission.'),
182: ("Geo is up there...", 'JP that location, not necessarily far distance; contrast later遠く explicitly far.'),
183: ('Find some way to make it over to Geo.', 'Restore何とかして effort, no new method.'),
185: ('Try jumping to the platform over there.', 'Restore explicit platform destination.'),
186: ('If your hands can reach a ledge,\nyou can "Hang" from it.', 'Remove extra US successfully, natural ledge.'),
187: ('While hanging, tilt the [C,14]left analog stick[C,15]\nto "Climb Up."', 'Preserve source tilting and hanging condition.'),
188: ('Try climbing onto the platform over there.', 'Restore destination platform.'),
191: ('Face the ladder and press [C,4]○[C,15]\nto grab it.', 'Original circle glyph.'),
194: ('While walking, you can hang on\neven if you lose your footing.', 'US wrongly replaces entire statement with walking stick instruction.'),
195: ('Try crossing the narrow bridge.', 'Avoid unproved log material.'),
197: ('While hanging, press [C,2]×[C,15]\nto let go and "Drop Down."', 'Restore letting go and source cross glyph.'),
198: ('Try hanging down and dropping off.', 'Release/drop action, not generic getting down.'),
203: ('Geo is so far away...', 'Good source meaning retained, natural corresponding phrase.'),
205: ("You'll be swept away\nwhere the current is strong.", 'Natural causal location.'),
207: ('Press [C,14]R1[C,15] to "Brace."\nNear pillars and similar objects, you "Cling."', 'Restore distinct bracing and clinging mechanics.'),
208: ('Bracing or clinging\nlets you withstand the current.', 'Restore bracing option omitted by US.'),
209: ("But if you keep bracing in the water,\nyou'll be unable to breathe, resulting in a game over.", 'Preserve bracing-specific prolonged-water condition and explicit game over; no generic fully-submerged replacement.'),
210: ('Try pressing [C,14]R1[C,15] near the pillar.', 'JP specific instruction, no added assertion of result.'),
213: ('A real soaking-wet heartthrob, huh?\nHuh? ...Did I say that already?', 'Restore repeated wet-handsome pun and self-check question, wholly omitted by US.'),
214: ("Here, I'll give you a stamp.", 'Preserve future stamping rather than handing already-made object.'),
215: ('See you! Bye-bye!', 'Restore double casual farewell.'),
216: ('Normally, "Collapsing" like this\nresults in a game over.', 'Restore通常、本来 exception relevant tutorial recovery.'),
217: ("If your head stays underwater for a while,\nyou'll suffocate, resulting in a game over.", 'Restore timed head-submersion and suffocation, explicit game over.'),
218: ("This is a special exception.\nPlease try again.", 'Restore explicit special exception and invitation.'),
219: ("Oh, well.\nPlease try again.", 'しょうがない resignation; no invented failed again/one last chance.'),
226: ("You've got a nice voice.", 'JP voice quality, not added good shout action.'),
227: ('Please do not raise your voice.', 'Preserve polite request not to be loud.'),
229: ('I need to warm up somewhere...', 'Restore somewhere/ellipsis.'),
231: ('How am I supposed to get through that hole...?', 'Restore puzzlement/location and question punctuation.'),
235: ('I... I give up...', 'Preserve stammer and giving up rather than merely considering it.'),
}

unmarked_changes = {
2: ("It looks like you really took your time,\nbut don't worry about it.", 'Preserve tentativeみたい, slow progress and reassurance rather than US direct insult.'),
3: ('Just as I expected, you breezed through this one too.', 'Restore expected ability, ease and also; US generic praise omits all.'),
4: ("You seem to be doing well.", 'Restore looks/seems, repair US good→well.'),
5: ("Don't worry about collapsing.", 'Restore specific collapse event instead of US no big deal.'),
6: ("It's nothing compared to collapsing\nin a real disaster.", 'Restore explicit comparison with real disaster; US training room addition omits comparison.'),
7: ('That was a great shout.\nIt really touched my heart.', 'Restore heart resonance; US adds assertive.'),
8: ("You're doing well.\nIt's finally time to take on the rooms upstairs.", 'Second floor source; upstairs relative currentfirstfloor. Explicit second floor kept in alternate full MES.'),
9: ("It's finally time to take on the third-floor rooms.\nStay focused!", 'Restore third floor and focus warning, US generic praise omitted.'),
10: ('Your bold jumps\nare a pleasure to watch.', 'Restore admiration for decisive jumps without factual fearlessness claim.'),
11: ('You looked good\nclimbing that ladder.', 'サマになる looks good, not categorical confidence.'),
12: ('Looks like you had a tough time.\nPull yourself together for the final room!', 'Restore tentative tough time and encouragement.'),
13: ('Tilt the [C,3]left analog stick[C,15] all the way to "Dash,"\nor tilt it slightly to "Run."', 'Explicit full versus slight stick tilt; sourcecommands exact.'),
14: ('Face something that interests you and press\n[C,4]○[C,15] to "Examine" it.', 'Restore circle, facing and interest.'),
15: ('To talk to someone, face them\nand press [C,4]○[C,15].', 'Restore facing person and circle.'),
16: ('Press [C,8]△[C,15] to enter "First-Person View."', 'Original triangle glyph.'),
17: ('Hold down [C,8]△[C,15] and move the [C,3]left analog stick[C,15]\nto look around.', 'Source command order triangle before stick.'),
19: ('You can also press [C,3]L2[C,15]\nto move the camera back behind you.', 'Restore also and behind player; no vague reset viewpoint.'),
20: ('An "Item" is indicated\nby a [C,2]blue arrow[C,15].', 'Source arrow/color preserved, natural English.'),
21: ('Face an item and press [C,4]○[C,15]\nto pick it up.', 'Original circle glyph.'),
22: ('On the "Item Menu" screen,\nselect "Item" → "Use"', 'First half of JP two-record sentence: original selection order retained. Arrow not in JP, omit in final correction below.'),
23: ('to use an item.', 'Second half completes previous selection instruction; US reverses record content.'),
25: ('You can dry yourself off\nwith various "warm things."', 'JP dry wet body with various warm objects, not US generic warming with things.'),
27: ('At a "Warming Point," your clothes dry\nand your condition improves.', 'Project term and both effects retained.'),
28: ("You can also save and eat,\nthough you can't do that here.", 'Restore tutorial here-exclusion; eating not generic cooking.'),
29: ('Press [C,3]L1[C,15] to "Shout."', 'JP usesC3, US hasC14; restore original command.'),
31: ('Objects indicated by a [C,8]green arrow[C,15]\ncan be moved.', 'Natural subject and source arrowcolor.'),
32: ('Face the chair, hold down [C,4]○[C,15],\nand use the [C,3]left analog stick[C,15] to move it.', 'Sourcecommandorder circle then stick; restore face/move chair.'),
34: ('Hold down [C,3]R1[C,15] and move the [C,3]left analog stick[C,15]\nto crawl on all fours.', 'Preserve sourcecommandorder and four-limbed posture.'),
36: ('Do your best to make it over to Geo.', 'Restoreがんばって effort encouragement.'),
39: ('Face the ladder and press [C,4]○[C,15]\nto grab it.', 'Source circle; repair English.'),
41: ('Hold down [C,2]×[C,15] and move the [C,3]left analog stick[C,15]\nto "Walk."', 'Source cross and commandorder.'),
43: ('Press [C,2]×[C,15] to let go\nand drop down.', 'Repair broken US color token, source cross/colors exact.'),
44: ('While hanging, move the [C,3]left analog stick[C,15]\nto climb back up where you were.', 'SourceC3 notUSC14; restore original place.'),
45: ("You'll be swept away where the current is strong.\nBe careful!", 'Restore warning omittedUS.'),
46: ('"Cling" to an object\nto withstand the current!', 'Restore resistance, no categorical never swept away claim.'),
49: ('Try moving the [C,3]left analog stick[C,15]\nwhile clinging!', 'Natural English/source exactcommand.'),
55: ("I'll give you a stamp\nafter you warm up by the stove.", 'JP warming bystove, not US completely drying clothes.'),
58: ('Basic Movement', 'Source section title translated; US bracket-font artifacts not commands.'),
59: ('Examine and Talk', 'Source section title; consistent examine action.'),
60: ('Camera Controls', 'Natural section heading.'),
61: ('Body Temperature (BT)', 'User-approved TP→BT term, no font bracket artifacts.'),
62: ('Picking Up Items', 'Section title meaning.'),
63: ('Using Items', 'Section title meaning.'),
64: ('Warming Points', 'Project term, noUSSurvivalPoint.'),
65: ('Shouting', 'Section title, nofont bracket artifacts.'),
66: ('Carrying', 'Section title.'),
67: ('Crawling', 'Section title.'),
68: ('Jumping', 'Section title.'),
69: ('Hanging and Climbing', 'Section title preserves bothactions.'),
70: ('Climbing Steps', 'Restore step-climbingaction.'),
71: ('Ladders', 'Section title.'),
72: ('Walking', 'Section title.'),
73: ('Hanging and Dropping Down', 'Release/drop action, not genericdescend.'),
74: ('Water Currents', 'Section title water context.'),
75: ('Bracing and Clinging', 'Two distinctJP actions, USdropsbrace.'),
76: ('Moving While Clinging', 'Natural section heading.'),
79: ('They seem to be cleaning in there...', 'Restore tentative ongoingcleaning; USadds inabilityenter.'),
81: ('Continue.', 'JP continue, not USYes; retainliteralchoice rather thaninfer answer to precedingprompt.'),
82: ('Quit.', 'JP quit, not USNo; retainliteralchoice.'),
83: ("There's a map of the Tomisaka Civic Disaster Center.", 'Restore mapgrammarand originalcentername.'),
85: ('A promotional video for Tomisaka is playing.', 'OriginalcitynotlocalizedDelRay.'),
86: ("It seems to be a corporate promotional video\nshowcasing Geo City's facilities.", 'JP corporateaudience/fullfacilities; USinventsnegativeinfomercialjudgment.'),
87: ('The elevator seems to be on the left.', 'Restoreseemsandgrammar.'),
88: ('The elevator seems to be on the right.', 'Restoreseemsandgrammar.'),
89: ('The blinds inside the room are down.', 'Restoreinside-roomlocation.'),
90: ("It doesn't look like I can see inside...", 'Restore tentative見えそうにない.'),
93: ("There's a miniature Geo\nwearing a green uniform.", 'Restoreuniformnotjustgreen.'),
99: ("I can't buy any after 11 p.m...", 'JP timeafter23:00, not USsoldoutclaim.'),
101: ("Tomisaka's upcoming events\nare posted on the wall.", 'Originalcityandfutureeventsschedule.'),
102: ('There are pamphlets about Tomisaka.', 'Originalcity, naturalpreposition.'),
103: ('There is a "Tomisaka Disaster Preparedness Manual."', 'Restore citynamedmanual andmeaning防災.'),
104: ("There's an LCD monitor.", 'USarticlecorrection.'),
109: ('There is a copy of the discontinued\n"Tomisaka Monthly."', 'Restore discontinuedpublication; originalcitytitle.'),
110: ('There is a special issue of\n"Strolling Through Tomisaka."', 'Restore増刊specialissueandJPtourtitle, notUSgenericguide; projecttitleproposal.'),
111: ('There is "Tomisaka Couponpon," a magazine\ncollecting coupons for shops around Tomisaka.', 'Restore namedmagazine/cityshops; proposedtitlewordplaynotofficialbranding.'),
113: ('Vegetable juice, black vinegar\nand soy milk are lined up.', 'Restore threeexplicitdrinks rather than generichealthy.'),
115: ("It's a vending machine for sports drinks.", 'JP sportsdrinksnotenergy drinks.'),
118: ("It's full of dark, cloudy water,\nperhaps used for cleaning.", 'Restore waterappearanceandtentativecleaningcause.'),
}
# Do not add a source arrow where JP contains only quoted menu labels.
unmarked_changes[22] = ('On the "Item Menu" screen,\nselect "Item," then "Use"', 'First half of two-record JP sentence; US splits/reverses selection/content. No new arrow or page commands.')

def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))

def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

sources = {(edition, f): (ROOT / f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{f}').read_bytes()
           for edition in ('jp', 'undub') for f in queue['files']}
live_mes = {(edition, f): {r['id']: dict(r, file=f) for r in messages(ROOT / f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{f}')[0]}
            for edition in ('jp', 'undub') for f in queue['files']}
scene_entries = []
for index, original in enumerate(queue['mes']):
    f, ident = original['file'], original['id']
    j, u = live_mes['jp', f][ident], live_mes['undub', f][ident]
    text, reason = mes_changes.get(index, (u['text'].strip(), 'JP/US individually read in its full tutorial branch; corresponding US retained with edge whitespace cleanup only.'))
    scene_entries.append(dict(file=f, id=ident, jp=j['text'], jp_record=j,
                              source_en=u['text'], source_en_record=u,
                              target_en=text, reason=reason, meaning_status='draft',
                              author_check_status='jp_checked_by_author_not_independent', runtime_verified=False))
save('scene.json', dict(segment='T01', status='draft', groups=[dict(key=f.removesuffix('.BIN'), file=f, timing='unknown', entries=[r for r in scene_entries if r['file']==f]) for f in queue['files']]))

us_records = {f:{r['record_offset']:r for r in structural_records(sources['undub', f], f)} for f in queue['files']}
entries = []
for index, original in enumerate(queue['unmarked']):
    row = dict(original)
    f, rec = row['file'], row['record_offset']
    u = us_records[f][rec]
    text, reason = unmarked_changes.get(index, (u['jp'].strip(), 'JP/US individually compared within full tutorial/control/local inspection group; matching US retained with edge whitespace cleanup.'))
    row.update(source_en=u['jp'], source_en_offset=u['offset'], source_en_pointer_offsets=u['pointer_offsets'],
               source_en_raw_hex=u['jp_raw_hex'], source_en_record_offset=rec,
               source_en_record_hex=sources['undub', f][rec:rec+32].hex(),
               jp_record_hex=sources['jp', f][rec:rec+32].hex(),
               pairing_basis='Full JP/US bounded tutorial/inspection groups manually read for subject, role and control details; identical record slot is supporting evidence only; individual divergences documented.',
               source_en_pair_status='author_semantically_compared_group_pair_not_independent',
               target_en=text, reason=reason, meaning_status='draft',
               author_check_status='jp_checked_by_author_not_independent', runtime_verified=False)
    entries.append(row)
audits = [audit_file(f) for f in queue['files']]
choices = [dict(file=a['file'], call_offset=c['call_offset'], option_keys=[f'{a["file"]}:record@0x{o["record_offset"]:08X}' for o in c['options']]) for a in audits for c in a['resolved']]
save('unmarked.json', dict(segment='T01', status='draft', entries=entries, choice_groups=choices))
save('choice-evidence.json', audits)

# References to already prepared AREA01 targets; no copied EN snapshots.
local_mes = {(r['file'], r['id']) for r in scene_entries}
mes_deps = []
authority = 'translation/scenes/area01_banquet.json'
for group in load(authority)['groups']:
    for row in group['entries']:
        f = 'AREA01.BIN'
        if (f,row['id']) not in local_mes:
            mes_deps.append(dict(file=f,id=row['id'],source=authority,text_pointer_offset=row['jp_record']['text_pointer_offset']))
unmarked_deps = []
for authority in ('translation/chapter1/area01_unmarked.json','translation/chapter1/area01_unmarked_shared.json'):
    card=load(authority)
    rows=card.get('entries',[])+[r for g in card.get('groups',[]) for r in g['entries']]
    for row in rows:
        unmarked_deps.append(dict(file='AREA01.BIN',key=row['key'],source=authority,pointer_offsets=row['pointer_offsets']))
assert len(mes_deps)==185 and len(unmarked_deps)==140
save('items.json',dict(segment='T01',status='draft',items=[],documents=[],inventory_ui=[]))
save('manifest.json',dict(segment='T01',scene_sources=['translation/segments/T01/scene.json'],
    unmarked_sources=['translation/segments/T01/unmarked.json'],item_source='translation/segments/T01/items.json',
    external_prepared_mes_dependencies=mes_deps,external_prepared_unmarked_dependencies=unmarked_deps,
    required_item_keys=[],required_document_keys=[],required_inventory_ui_keys=[],expected_queue_item_keys=[],
    external_item_dependencies=[dict(key='ITEM_0051',source='translation/chapter1/resource_item_candidates.json',binding_status='Explicit tutorial named item; full runtime grant/use ID not independently traced.')],
    external_document_dependencies=[],status='draft_author_complete_independent_review_pending',
    source_hashes='translation/segments/T01/source-hashes.json',build_status='not_integrated',runtime_verified=False,
    active_build_manifest_changed=False,open_checks=['All356new records require independent full JP/US review and connected English edit.',
        'Subset coverage with185existingMES/140existingunmarked refs needs coordinator validator support.',
        'Button circles/crosses/square/triangle/arrows retained as source glyphs; ASCII bank support/layout pending.',
        'Actual widths/fonts/buffers, page displays and manual/automatic timing unverified.',
        'Literal question/continue/quit pairing is preserved despite apparent US yes/no reversal; runtime menu semantics pending.',
        'Center and magazine English names are project translations, not official branding.']))
save('source-hashes.json',[dict(path=f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{f}',sha256=hashlib.sha256(raw).hexdigest()) for (edition,f),raw in sources.items()])
save('author-stage.json',dict(segment='T01',stage='draft_author_JP_read_not_independent',new_mes=len(scene_entries),new_unmarked=len(entries),external_prepared_mes=len(mes_deps),external_prepared_unmarked=len(unmarked_deps),independent_review='pending',layout='pending',build='not_integrated',runtime_verified=False,iso_written=False))
print('Prepared T01:236newMES/120newunmarked +185/140external prepared refs; no game files changed.')
