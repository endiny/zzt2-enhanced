import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from audit_dialogue_pagination import variants,default_expansion
import en_catalog as catalog


class DialoguePaginationAuditTests(unittest.TestCase):
    def test_reflow_keeps_all_words_and_command_order(self):
        text='Have you found\n[PIL,2]\n[PIF,2]?'
        result=variants(text,42)
        self.assertEqual(result['lines'],2)
        self.assertEqual(result['hypothetical_two_row_pages'],1)
        self.assertEqual(catalog.normalized(result['text']),catalog.normalized(text))
        self.assertEqual(catalog.COMMANDS.findall(result['text']),['[PIL,2]','[PIF,2]'])
        self.assertTrue(all(n<=42 for n in result['reserved_line_lengths']))

    def test_explicit_pages_and_other_control_boundaries_are_not_flattened(self):
        for text in ['First<p>Second','First\rSecond','First\tSecond']:
            self.assertNotEqual(variants(text,42)['status'],'whitespace_only_candidate')

    def test_preserved_author_paragraphs_are_separate_from_flattening(self):
        text='Hey!\nYou!\nStop!'
        self.assertEqual(variants(text,42)['lines'],1)
        self.assertEqual(variants(text,42,True)['text'],text)
        self.assertEqual(variants(text,42,True)['lines'],3)

    def test_overlong_word_is_reported_without_truncation(self):
        result=variants('X'*43,42)
        self.assertEqual(result['status'],'unbreakable_word_exceeds_profile')
        self.assertNotIn('text',result)

    def test_default_expansion_only_uses_available_character_components(self):
        text='[PIL,2] [PIF,2] [PIL,6] [V0]'
        self.assertEqual(default_expansion(text,{(1,'surname'):'Saeki',(1,'given'):'Yuko'}),
                         'Saeki Yuko [PIL,6] [V0]')
        full=variants('[PIL,2] [PIF,2]',42)
        self.assertEqual(full['reserved_line_lengths'],[41])


if __name__=='__main__':unittest.main()
