from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    column: int

class LexError(Exception):
    pass

PATTERNS = [
    ('WHITESPACE', r'[ \t\r\n]+'),
    ('COMMENT', r'//[^\n]*'),
    ('ARROW', r'->'),
    ('EQ', r'=='), ('NE', r'!='), ('LE', r'<='), ('GE', r'>='),
    ('NUMBER', r'[0-9]+'),
    ('IDENT', r'[A-Za-z_][A-Za-z_0-9]*'),
    ('SYMBOL', r'[{}():;,+*/=<>-]'),
]
KEYWORDS = {'fn', 'let', 'return', 'int', 'print', 'if', 'else', 'while'}
MASTER = re.compile('|'.join(f'(?P<{kind}>{pattern})' for kind, pattern in PATTERNS))

def tokenize(source: str) -> list[Token]:
    tokens = []
    pos, line, column = 0, 1, 1
    while pos < len(source):
        match = MASTER.match(source, pos)
        if not match:
            raise LexError(f'Unexpected character {source[pos]!r} at {line}:{column}')
        kind, value = match.lastgroup, match.group()
        if kind not in ('WHITESPACE', 'COMMENT'):
            if kind == 'IDENT' and value in KEYWORDS:
                kind = value.upper()
            elif kind == 'SYMBOL':
                kind = value
            tokens.append(Token(kind, value, line, column))
        pos = match.end()
        if '\n' in value:
            line += value.count('\n')
            column = len(value.rsplit('\n', 1)[-1]) + 1
        else:
            column += len(value)
    tokens.append(Token('EOF', '', line, column))
    return tokens
