"""Author-read JP/US drafts; generators enumerate exact source table variants, not approvals."""
RESULT = {
0x44D0:'(Tentative): Ending pattern unknown',
0x47F0:'End?',0x4B10:'Obtained',0x4B30:'Unconfirmed',
0x4B50:'"HARD" difficulty and "FREE GAME"\nhave been added.',
0x4B70:'Collection Added\nAn entry has been added to your collection.',
0x4B90:'[V0] Added\nAn entry has been added to your collection.',
0x4BB0:'Save your results so far?',0x4BD0:'Save completion data?',
0x4BF0:'Yes',0x4C10:'No',0x4C30:'Are you sure?',0x4C50:'Are you sure?',
0x4C70:'Save',0x4C90:"Don't save",0x4E30:'[V0]: [V1]: [V2]',
0x4E50:'[V0] times',0x4E70:'[V0] times',0x4E90:'[V0] km',
0x4EB0:'[V0]: [V1]: [V2]',0x4ED0:'[V0] times',0x4EF0:'[V0] times',0x4F10:'[V0] km'
}
TYPES=['1-A','1-B','1-C','2-A','2-B','3-A','3-B','4-A','4-B','5-A','5-B','5-C','6-A','7-A','7-B']
for i,t in enumerate(TYPES):
    RESULT[0x44F0+i*32]='TYPE '+t
    RESULT[0x4810+i*32]=t
for i,t in enumerate('PQRSTUVWX'):
    RESULT[0x46D0+i*32]='Ending Pattern '+t
    RESULT[0x49F0+i*32]='End '+t
for ident in range(1,7):
    RESULT[0x4CB0+(ident-1)*32]=f'[PIL,{ident}] [PIF,{ident}]'
    RESULT[0x4D70+(ident-1)*32]=f'[PIL,{ident}]'

MEMORY = {
0x3BC0:'My name is...',0x3BE0:'[PIL,5]',0x3C00:'[PIF,5]',0x3C20:'Satoshi',
0x3C40:'Kawamura',0x3C60:'[PIL,2]',0x3C80:'Recovered a memory\nabout my name.',
0x3CA0:'It seems my name is\n[PIL,5] [PIF,5]...',
0x3CC0:'<My Name>\nIt seems my name was\n[PIL,5] [PIF,5]...',
0x3CE0:'My work was...',0x3D00:'Wears a white coat',0x3D20:'Called a doctor',
0x3D40:"[PIL,2] Satoshi's colleague",0x3D60:'Was doing some kind of research',
0x3D80:'Echidna',0x3DA0:'Air mattress',0x3DC0:'Recovered a memory\nabout my work.',
0x3DE0:'It seems I was\na doctor...',0x3E00:'It seems I was\nan air mattress researcher...',
0x3E20:'It seems I was\nan Echidna researcher...',
0x3E40:'"My Work"\nIt seems I was a doctor...',
0x3E60:'"My Work"\nIt seems I was\nan air mattress researcher...',
0x3E80:'"My Work"\nIt seems I was\nan "Echidna" researcher...',
0x3EA0:'My personality was...',0x3EC0:'Loyal to friends',0x3EE0:'Devoted',
0x3F00:'Strong sense of justice',0x3F20:'Inquisitive',0x3F40:'Self-centered',
0x3F60:'Likes Saya Naruse',0x3F80:'Honors obligations',0x3FA0:'Brave',
0x3FC0:'Narcissist',0x3FE0:'Irresponsible',0x4000:'Pervert',0x4020:'Terrifying scientist',
0x4040:'Saya Naruse',0x4060:'Likes',0x4080:'Recovered a memory\nabout my personality.',
0x49A0:'My connection to Echidna is...',0x49C0:'With [PIL,2] Satoshi',0x49E0:'Development',
0x4A00:"Apollon's orders",0x4A20:'Killer virus',
0x4A40:'Recovered a memory\nabout my connection to Echidna.',
0x4A60:'It seems that, under a man called Apollon,\nI was working with [PIL,2] Satoshi...\n\nto develop a killer virus\ncalled "Echidna"...',
0x4A80:'<Echidna and Me>\nIt seems that, under a man called Apollon,\nI was working with [PIL,2] Satoshi\nto develop a killer virus called "Echidna".',
0x4AA0:'Who is "Apollon"...?',0x4AC0:'Tanabe',0x4AE0:"Mastermind behind Echidna's development",
0x4B00:'Provides research funding',0x4B20:"Attends the governor's party",
0x4B40:'Has a secretary',0x4B60:'Had Echidna transported\nto Okutomi Dam',
0x4B80:'Recovered a memory\nabout "Apollon".',
0x4BA0:'"Apollon," the mastermind\nbehind Echidna\'s development,\nis Governor Tanabe.',
0x4BC0:'<Who Is Apollon?>\n"Apollon," the mastermind\nbehind Echidna\'s development,\nis Governor Tanabe.',
0x4BE0:'To dispose of Echidna...',0x4C00:'Electricity',0x4C20:'Die out',0x4C40:'Cause',
0x4C60:'Storage',0x4C80:'Echidna',0x4CA0:'Within the bounds of everyday life...',
0x4CC0:'Recovered a memory\nabout how to dispose of Echidna.',
0x4CE0:"Echidna is vulnerable to electricity.\nIt won't die out under everyday conditions,\nbut a stronger electric shock\nshould make it possible to dispose of it.",
0x4D00:"<How to Dispose of Echidna>\nEchidna is vulnerable to electricity.\nIt won't die out under everyday conditions,\nbut a stronger electric shock\ncan dispose of it.",
0x4D20:"What is Governor Tanabe's aim...?",
0x4D40:'Governor Tanabe is from Okutomi Village',
0x4D60:'Okutomi Village burned down in a forest fire',
0x4D80:'Decades ago, an epidemic\nwiped out Okutomi Village',
0x4DA0:'The government at the time\ntried to hide the epidemic in Okutomi Village',
0x4DC0:'Tanabe is the de facto owner\nof Shintomi Pharmaceuticals',
0x4DE0:'Tanabe used his position as governor\nto favor Shintomi Pharmaceuticals',
0x4E00:'Tanabe had Shintomi Pharmaceuticals\ndevelop a killer virus',
0x4E20:'Tanabe tried to spread\na killer virus through Tomisaka',
0x4E40:'The killer virus is called "Echidna"',0x4E60:'Of course! Governor Tanabe...!',
0x4E80:'''Governor Tanabe was the de facto owner of Shintomi Pharmaceuticals.
He also used his position as governor to favor the company.
There, he developed the killer virus "Echidna."
Could his motive have been "revenge" against the government
and Tomisaka, which destroyed his hometown of Okutomi Village...?''',
0x4EA0:'''Governor Tanabe's hometown, Okutomi Village,
is said to have burned down in a forest fire.

But it seems the truth is that the government at the time
isolated the village to prevent the epidemic there from spreading,
then disguised the destruction as a forest fire to conceal the evidence.

Governor Tanabe gained control of Shintomi Pharmaceuticals
through multiple holding companies. He also used his position
as governor to grant the company various forms of preferential treatment.

He used Shintomi Pharmaceuticals' development capabilities
to create the killer virus "Echidna"...

Could he have been trying to recreate the tragedy of Okutomi Village
and take "revenge" on the government and Tomisaka?'''
}

# Both exact six-by-six source tables were read in full. Their final row has
# present conjecture in the first table and past conjecture in the second.
FIRST=['was loyal to my friends','was devoted','had a strong sense of justice',
       'was inquisitive','was self-centered','liked Saya Naruse']
SECOND=['honored my obligations','was brave','was a narcissist','was irresponsible',
        'was a pervert','was a terrifying scientist']
for table,start in enumerate([0x40A0,0x4520]):
    for first in range(6):
        for second in range(6):
            clause=FIRST[first]+'\nand '+SECOND[second]
            if table==0 and first==5:
                clause='like Saya Naruse\nand '+SECOND[second].replace('honored','honor').replace('was ','am ')
            text='It seems I '+clause+'...'
            MEMORY[start+(first*6+second)*32]=('<My Personality>\n' if table else '')+text
