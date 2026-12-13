"""Recursive-descent parser with precedence climbing for NovaLang."""
from .lexer import tokenize
from . import ast_nodes as ast

class ParseError(Exception):
    pass

PRECEDENCE = {'EQ': 1, 'NE': 1, '<': 2, '>': 2, 'LE': 2, 'GE': 2,
              '+': 3, '-': 3, '*': 4, '/': 4}

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0

    @property
    def current(self):
        return self.tokens[self.index]

    def accept(self, kind):
        if self.current.kind == kind:
            token = self.current
            self.index += 1
            return token
        return None

    def expect(self, kind):
        token = self.accept(kind)
        if token is None:
            got = self.current
            raise ParseError(f'{got.line}:{got.column}: expected {kind}, got {got.kind} ({got.value!r})')
        return token

    def parse(self):
        functions = []
        while self.current.kind != 'EOF':
            functions.append(self.function())
        self.expect('EOF')
        return ast.Program(functions)

    def function(self):
        self.expect('FN')
        name = self.expect('IDENT').value
        self.expect('(')
        params = []
        if self.current.kind != ')':
            while True:
                param_name = self.expect('IDENT').value
                self.expect(':')
                type_name = self.expect('INT').value
                params.append(ast.Parameter(param_name, type_name))
                if not self.accept(','):
                    break
        self.expect(')')
        self.expect('ARROW')
        return_type = self.expect('INT').value
        return ast.Function(name, params, return_type, self.block())

    def block(self):
        self.expect('{')
        statements = []
        while self.current.kind != '}':
            if self.current.kind == 'EOF':
                self.expect('}')
            statements.append(self.statement())
        self.expect('}')
        return ast.Block(statements)

    def statement(self):
        if self.accept('LET'):
            name = self.expect('IDENT').value
            self.expect(':')
            type_name = self.expect('INT').value
            self.expect('=')
            value = self.expression()
            self.expect(';')
            return ast.VarDecl(name, type_name, value)
        if self.accept('PRINT'):
            self.expect('(')
            value = self.expression()
            self.expect(')')
            self.expect(';')
            return ast.Print(value)
        if self.accept('RETURN'):
            value = self.expression()
            self.expect(';')
            return ast.Return(value)
        if self.accept('IF'):
            self.expect('(')
            condition = self.expression()
            self.expect(')')
            then_branch = self.block()
            else_branch = self.block() if self.accept('ELSE') else None
            return ast.If(condition, then_branch, else_branch)
        if self.accept('WHILE'):
            self.expect('(')
            condition = self.expression()
            self.expect(')')
            return ast.While(condition, self.block())
        if self.current.kind == '{':
            return self.block()
        if self.current.kind == 'IDENT' and self.tokens[self.index + 1].kind == '=':
            name = self.expect('IDENT').value
            self.expect('=')
            value = self.expression()
            self.expect(';')
            return ast.Assign(name, value)
        expression = self.expression()
        self.expect(';')
        return ast.ExprStmt(expression)

    def expression(self, min_precedence=1):
        left = self.unary()
        while PRECEDENCE.get(self.current.kind, 0) >= min_precedence:
            token = self.current
            self.index += 1
            precedence = PRECEDENCE[token.kind]
            right = self.expression(precedence + 1)  # left-associative
            left = ast.Binary(token.value, left, right)
        return left

    def unary(self):
        if self.current.kind == '-':
            self.index += 1
            return ast.Unary('-', self.unary())
        return self.primary()

    def primary(self):
        if token := self.accept('NUMBER'):
            return ast.Integer(int(token.value))
        if token := self.accept('IDENT'):
            if self.accept('('):
                arguments = []
                if self.current.kind != ')':
                    while True:
                        arguments.append(self.expression())
                        if not self.accept(','):
                            break
                self.expect(')')
                return ast.Call(token.value, arguments)
            return ast.Variable(token.value)
        if self.accept('('):
            value = self.expression()
            self.expect(')')
            return value
        got = self.current
        raise ParseError(f'{got.line}:{got.column}: expected expression, got {got.kind} ({got.value!r})')

def parse(source: str):
    return Parser(tokenize(source)).parse()
