import unittest
from novalang.lexer import tokenize, LexError

class LexerTests(unittest.TestCase):
    def test_keywords_and_identifiers(self):
        kinds = [t.kind for t in tokenize('let letter: int = 12;')]
        self.assertEqual(kinds, ['LET','IDENT',':','INT','=','NUMBER',';','EOF'])

    def test_multichar_operators(self):
        kinds = [t.kind for t in tokenize('a->b == c <= 2 != 3')]
        self.assertEqual(kinds, ['IDENT','ARROW','IDENT','EQ','IDENT','LE','NUMBER','NE','NUMBER','EOF'])

    def test_lines_and_comments(self):
        tokens = tokenize('// ignored\nlet x = 3;')
        self.assertEqual((tokens[0].line, tokens[0].column), (2, 1))

    def test_unknown_character(self):
        with self.assertRaises(LexError):
            tokenize('let x = @;')

if __name__ == '__main__':
    unittest.main()
