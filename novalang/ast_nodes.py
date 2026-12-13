"""Abstract syntax tree nodes for NovaLang."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Program:
    functions: list

@dataclass(frozen=True)
class Function:
    name: str
    parameters: list
    return_type: str
    body: 'Block'

@dataclass(frozen=True)
class Parameter:
    name: str
    type_name: str

@dataclass(frozen=True)
class Block:
    statements: list

@dataclass(frozen=True)
class VarDecl:
    name: str
    type_name: str
    initializer: object

@dataclass(frozen=True)
class Assign:
    name: str
    value: object

@dataclass(frozen=True)
class Print:
    value: object

@dataclass(frozen=True)
class Return:
    value: object

@dataclass(frozen=True)
class ExprStmt:
    expression: object

@dataclass(frozen=True)
class If:
    condition: object
    then_branch: Block
    else_branch: Block | None

@dataclass(frozen=True)
class While:
    condition: object
    body: Block

@dataclass(frozen=True)
class Integer:
    value: int

@dataclass(frozen=True)
class Variable:
    name: str

@dataclass(frozen=True)
class Binary:
    operator: str
    left: object
    right: object

@dataclass(frozen=True)
class Unary:
    operator: str
    operand: object

@dataclass(frozen=True)
class Call:
    name: str
    arguments: list
