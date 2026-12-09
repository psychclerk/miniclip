#!/usr/bin/env python3
# PATCH-v1  (auto-generated patches — see patch.py)
# PATCH-v2  ('!' as logical not)
# PATCH-v3  (STATIC var at file scope fixed)
# PATCH-v4  (DROP TABLE tolerant)
# PATCH-v5  (RETURN is a statement, not block-terminator)
# PATCH-v6  (suppress NEWLINE inside (), [], {})
# PATCH-v7  (USE NAME = literal; recursive-call diagnostics)
"""
MiniClip - CA-Clipper-compatible interpreter with TUI.

Usage: python miniclip.py [options] PROGRAM.PRG
Options:
  --db PATH        SQLite database file (default: miniclip.db)
  --script FILE    Run commands from FILE as if typed (for testing)
  --no-tui         Fall back to simple line I/O for ? and ACCEPT
"""
import sys, os, re, math, datetime, sqlite3, argparse, shutil, unicodedata


def _num_to_word(n):
    ones = ["","one","two","three","four","five","six","seven","eight","nine","ten",
            "eleven","twelve","thirteen","fourteen","fifteen","sixteen","seventeen",
            "eighteen","nineteen"]
    tens = ["","","twenty","thirty","forty","fifty","sixty","seventy","eighty","ninety"]
    if n == 0: return "zero"
    if n < 0: return "minus " + _num_to_word(-n)
    parts = []
    if n >= 1000000:
        parts.append(_num_to_word(n // 1000000) + " million")
        n %= 1000000
    if n >= 1000:
        parts.append(_num_to_word(n // 1000) + " thousand")
        n %= 1000
    if n >= 100:
        parts.append(ones[n // 100] + " hundred")
        n %= 100
    if n:
        if n < 20: parts.append(ones[n])
        else:
            t = tens[n // 10]; o = ones[n % 10]
            parts.append((t + "-" + o).rstrip("-"))
    return " ".join(parts)


# ============================================================
# errors
# ============================================================
class MiniClipError(Exception):
    def __init__(self, msg, line=None):
        self.line = line
        super().__init__(f"[line {line}] {msg}" if line else msg)
class LexError(MiniClipError): pass
class ParseError(MiniClipError): pass
class RuntimeErr(MiniClipError): pass

# ============================================================
# AST
# ============================================================
class Node: pass
class Literal(Node):
    def __init__(self, v): self.value = v
class NilLit(Node): pass
class BoolLit(Node):
    def __init__(self, v): self.value = v
class VarRef(Node):
    def __init__(self, name): self.name = name
class FieldRef(Node):
    def __init__(self, alias, name): self.alias, self.name = alias, name
class Unary(Node):
    def __init__(self, op, e): self.op, self.expr = op, e
class Binary(Node):
    def __init__(self, op, l, r): self.op, self.left, self.right = op, l, r
class Call(Node):
    def __init__(self, name, args): self.name, self.args = name, args
class Index(Node):
    def __init__(self, t, i): self.target, self.index = t, i
class ArrayLit(Node):
    def __init__(self, items): self.items = items
class CodeBlock(Node):
    def __init__(self, params, body): self.params, self.body = params, body
class Macro(Node):
    def __init__(self, e): self.expr = e

class Program(Node):
    def __init__(self, body): self.body = body
class VarDecl(Node):
    def __init__(self, kind, names): self.kind, self.names = kind, names
class Assign(Node):
    def __init__(self, target, expr): self.target, self.expr = target, expr
class ExprStmt(Node):
    def __init__(self, e): self.expr = e
class If(Node):
    def __init__(self, cond, then, els): self.cond, self.then_body, self.else_body = cond, then, els
class DoCase(Node):
    def __init__(self, cases, otherwise): self.cases, self.otherwise = cases, otherwise
class For(Node):
    def __init__(self, var, start, end, step, body):
        self.var, self.start, self.end, self.step, self.body = var, start, end, step, body
class DoWhile(Node):
    def __init__(self, cond, body): self.cond, self.body = cond, body
class Loop(Node): pass
class Exit(Node): pass
class Return(Node):
    def __init__(self, expr): self.expr = expr
class FuncDef(Node):
    def __init__(self, kind, name, params, body, is_static=False):
        self.kind, self.name, self.params, self.body, self.is_static = kind, name, params, body, is_static
class Print(Node):
    def __init__(self, exprs, newline): self.exprs, self.newline = exprs, newline
class Accept(Node):
    def __init__(self, prompt, target): self.prompt, self.target = prompt, target
class InputStmt(Node):
    def __init__(self, prompt, target): self.prompt, self.target = prompt, target
class Wait(Node):
    def __init__(self, prompt): self.prompt = prompt
class Clear(Node): pass
class SetCmd(Node):
    def __init__(self, name, args): self.name, self.args = name, args
class AtSay(Node):
    def __init__(self, row, col, expr): self.row, self.col, self.expr = row, col, expr
class AtGet(Node):
    def __init__(self, row, col, target, picture=None, length=None):
        self.row, self.col, self.target = row, col, target
        self.picture, self.length = picture, length
class Read(Node): pass
class DispBox(Node):
    def __init__(self, top, left, bottom, right, frame=None): 
        self.top, self.left, self.bottom, self.right, self.frame = top, left, bottom, right, frame
class Scroll(Node):
    def __init__(self, top, left, bottom, right, count=None):
        self.top, self.left, self.bottom, self.right, self.count = top, left, bottom, right, count
class Inkey(Node):
    def __init__(self, t): self.timeout = t
class ColorTo(Node):
    def __init__(self, spec): self.spec = spec
class SetCursor(Node):
    def __init__(self, spec): self.spec = spec
# DB
class DbUse(Node):
    def __init__(self, name, alias, new): self.name, self.alias, self.new = name, alias, new
class DbSelect(Node):
    def __init__(self, arg): self.arg = arg
class DbClose(Node):
    def __init__(self, what): self.what = what
class DbGo(Node):
    def __init__(self, mode, target): self.mode, self.target = mode, target
class DbSkip(Node):
    def __init__(self, amount): self.amount = amount
class DbAppendBlank(Node): pass
class DbAppend(Node):
    def __init__(self): pass
class DbReplace(Node):
    def __init__(self, assigns, scope="CURRENT"): self.assigns, self.scope = assigns, scope
class DbDelete(Node):
    def __init__(self, scope="CURRENT"): self.scope = scope
class DbRecall(Node):
    def __init__(self, scope="CURRENT"): self.scope = scope
class DbPack(Node): pass
class DbZap(Node): pass
class DbSeek(Node):
    def __init__(self, expr, softseek=False): self.expr, self.softseek = expr, softseek
class DbLocate(Node):
    def __init__(self, cond): self.cond = cond
class DbIndex(Node):
    def __init__(self, expr, tag): self.expr, self.tag = expr, tag
class DbSetOrder(Node):
    def __init__(self, tag): self.tag = tag
class DbCreateTable(Node):
    def __init__(self, name, fields): self.name, self.fields = name, fields

# ============================================================
# lexer
# ============================================================
KEYWORDS = {
    "IF","ELSE","ENDIF","DO","CASE","OTHERWISE","ENDCASE","ENDDO",
    "FOR","TO","STEP","NEXT","EXIT","LOOP","WHILE",
    "LOCAL","PRIVATE","PUBLIC","STATIC","FUNCTION","PROCEDURE","RETURN",
    "NIL","TRUE","FALSE",
    "AND",".AND.","OR",".OR.","NOT",".NOT.",".T.",".F.",
    "USE","SELECT","CLOSE","GO","GOTO","SKIP","APPEND","BLANK",
    "REPLACE","DELETE","RECALL","PACK","ZAP","SEEK","LOCATE",
    "INDEX","ON","TAG","ORDER","SET","CLEAR","CLS","WAIT",
    "ACCEPT","INPUT","NEW","ALIAS","INTO",
    "SAY","GET","READ","TO","PICTURE","ALL",
    "DATABASES","WITH","PACKED",
    "CREATE", "TABLE", "DROP", "CONTINUE", "SUM", "AVERAGE", "COUNT", "TOTAL", "SAVE", "RESTORE", "SCREEN", "LIST", "STRUCTURE", "FILTER", "RELATION", "FIELDS", "TONE", "DELIMITED",
}

TOKEN_RE = re.compile(r"""
    (?P<WS>[ \t\r]+)
  | (?P<NEWLINE>\n)
  | (?P<COMMENT>&&[^\n]*|//[^\n]*)
  | (?P<STRING>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<NUMBER>\d+\.\d+|\d+)
  | (?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<OP><=|>=|<>|!=|==|:=|\*\*|\->|\+|-|\*|/|%|\^|=|<|>|\$|\&|!|\.AND\.|\.OR\.|\.NOT\.|\.T\.|\.F\.)
  | (?P<PUNCT>[()\[\]{},;?@|])
""", re.VERBOSE | re.IGNORECASE)


# ---- PATCH-v1: new AST nodes ----
class DbDropTable(Node):
    def __init__(self, name): self.name = name
class DbListStructure(Node): pass
class DbCopyTo(Node):
    def __init__(self, name, scope="ALL", delimiter=","):
        self.name, self.scope, self.delimiter = name, scope, delimiter
class DbAppendFrom(Node):
    def __init__(self, name, delimiter=","): self.name, self.delimiter = delimiter
class DbSetFilter(Node):
    def __init__(self, cond): self.cond = cond
class DbSetRelation(Node):
    def __init__(self, target_alias, expr): self.target_alias, self.expr = target_alias, expr
class DbSetRelationOff(Node): pass
class DbContinue(Node): pass
class DbSum(Node):
    def __init__(self, fields, scope="ALL", to=None):
        self.fields, self.scope, self.to = fields, scope, to
class DbAverage(Node):
    def __init__(self, fields, scope="ALL", to=None):
        self.fields, self.scope, self.to = fields, scope, to
class DbCount(Node):
    def __init__(self, scope="ALL", to=None): self.scope, self.to = scope, to
class DbTotal(Node):
    def __init__(self, key_field, fields, to): 
        self.key_field, self.fields, self.to = key_field, fields, to
class AtSayPicture(Node):
    def __init__(self, row, col, expr, picture):
        self.row, self.col, self.expr, self.picture = row, col, expr, picture
class SaveScreen(Node):
    def __init__(self, name): self.name = name
class RestoreScreen(Node):
    def __init__(self, name): self.name = name

class Token:
    __slots__ = ("kind","value","line")
    def __init__(self, kind, value, line):
        self.kind, self.value, self.line = kind, value, line
    def __repr__(self):
        return f"Token({self.kind},{self.value!r},L{self.line})"

def tokenize(src):
    # join continuation lines ending in ';' (but not inside strings)
    lines = src.split("\n")
    joined = []
    i = 0
    while i < len(lines):
        cur = lines[i]
        if cur.lstrip().startswith("*"):
            joined.append("")
            i += 1
            continue
        stripped = re.sub(r"&&.*$", "", cur)
        if stripped.rstrip().endswith(";"):
            buf = stripped.rstrip()[:-1]
            i += 1
            while i < len(lines):
                nxt = lines[i]
                s2 = re.sub(r"&&.*$", "", nxt)
                if s2.rstrip().endswith(";"):
                    buf += " " + s2.rstrip()[:-1]
                    i += 1
                    continue
                else:
                    buf += " " + s2
                    i += 1
                    break
            joined.append(buf)
        else:
            joined.append(cur)
            i += 1
    src = "\n".join(joined)

    tokens = []
    line = 1
    pos = 0
    n = len(src)
    depth = 0   # PATCH-v6
    while pos < n:
        m = TOKEN_RE.match(src, pos)
        if not m:
            ch = src[pos]
            if ch == "|":
                # pipe for code block params
                tokens.append(Token("PUNCT", "|", line))
                pos += 1; continue
            raise LexError(f"Unexpected character {ch!r}", line)
        kind = m.lastgroup
        text = m.group()
        if kind in ("WS","COMMENT"):
            pos = m.end(); continue
        if kind == "NEWLINE":
            # PATCH-v6: suppress newlines inside (), [], {}
            if depth == 0:
                tokens.append(Token("NEWLINE", "\n", line))
            line += 1; pos = m.end(); continue
        if kind == "STRING":
            q = text[0]
            inner = text[1:-1]
            inner = re.sub(r"\\(.)", lambda mm: {"n":"\n","t":"\t","r":"\r","\\":"\\","\"":"\"","'":"'"}.get(mm.group(1), mm.group(1)), inner)
            inner = inner.replace(q+q, q)
            tokens.append(Token("STRING", inner, line))
        elif kind == "NUMBER":
            tokens.append(Token("NUMBER", float(text) if "." in text else int(text), line))
        elif kind == "IDENT":
            up = text.upper()
            if up in KEYWORDS:
                tokens.append(Token("KW", up, line))
            else:
                tokens.append(Token("IDENT", text, line))
        elif kind == "OP":
            up = text.upper()
            if up in (".AND.",".OR.",".NOT.",".T.",".F."):
                tokens.append(Token("KW", up, line))
            else:
                tokens.append(Token("OP", text, line))
        else:
            # PATCH-v6: track nesting depth for NEWLINE suppression
            tokens.append(Token("PUNCT", text, line))
            if text in ("(", "[", "{"): depth += 1
            elif text in (")", "]", "}"): depth = max(0, depth - 1)
        pos = m.end()
    tokens.append(Token("EOF", None, line))
    return tokens

# ============================================================
# parser
# ============================================================
PRECEDENCE = {
    ".OR.": 1, "OR": 1,
    ".AND.": 2, "AND": 2,
    "=": 3, "==": 3, "<>": 3, "#": 3, "!=": 3, "<": 3, ">": 3, "<=": 3, ">=": 3, "$": 3,
    "+": 4, "-": 4,
    "*": 5, "/": 5, "%": 5,
    "^": 6, "**": 6,
}

class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0

    def peek(self, k=0):
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else self.toks[-1]
    def cur(self): return self.toks[self.i]
    def advance(self):
        t = self.toks[self.i]; self.i += 1; return t
    def at(self, kind, value=None):
        t = self.cur()
        if t.kind != kind: return False
        if value is None: return True
        return str(t.value).upper() == value.upper()
    def at_kw(self, *vals):
        t = self.cur()
        return t.kind == "KW" and t.value in vals
    def expect(self, kind, value=None):
        if self.at(kind, value): return self.advance()
        raise ParseError(f"Expected {kind} {value or ''}, got {self.cur()}", self.cur().line)
    def skip_sep(self):
        while self.at("NEWLINE") or self.at("PUNCT", ";"):
            self.advance()

    def parse_program(self):
        return Program(self.parse_block(top=True))

    def parse_block(self, top=False):
        stmts = []
        self.skip_sep()
        while not self.at("EOF"):
            if not top and self._at_block_end():
                break
            stmts.append(self.parse_statement())
            self.skip_sep()
        return stmts

    def _at_block_end(self):
        # PATCH-v5: RETURN is a legal statement inside any block.
        # Blocks terminate only at ELSE/ENDIF/ENDCASE/ENDDO/NEXT/CASE/
        # OTHERWISE/EOF or at a new FUNCTION/PROCEDURE declaration.
        return self.at_kw("ELSE","ENDIF","ENDCASE","ENDDO","NEXT","CASE","OTHERWISE",
                          "FUNCTION","PROCEDURE","EOF")

    def parse_statement(self):
        t = self.cur()
        if t.kind == "KW":
            up = t.value
            if up == "IF": return self.parse_if()
            if up == "DO":
                if self.peek(1).kind == "KW" and self.peek(1).value == "WHILE":
                    return self.parse_dowhile()
                if self.peek(1).kind == "KW" and self.peek(1).value == "CASE":
                    return self.parse_docase()
                self.advance()
                name = self.expect("IDENT").value
                args = []
                if self.at_kw("WITH"):
                    self.advance()
                    while True:
                        args.append(self.parse_expr())
                        if self.at("PUNCT", ","): self.advance(); continue
                        break
                return ExprStmt(Call(name, args))
            if up == "FOR": return self.parse_for()
            if up == "LOCAL": return self.parse_decl("LOCAL")
            if up == "PRIVATE": return self.parse_decl("PRIVATE")
            if up == "PUBLIC": return self.parse_decl("PUBLIC")
            if up == "STATIC": return self.parse_static()
            if up in ("FUNCTION","PROCEDURE"): return self.parse_funcdef()
            if up == "RETURN":
                self.advance()
                if self.cur().kind in ("NEWLINE","EOF") or self._at_block_end():
                    return Return(None)
                return Return(self.parse_expr())
            if up == "EXIT": self.advance(); return Exit()
            if up == "LOOP": self.advance(); return Loop()
            if up == "ACCEPT": return self.parse_accept()
            if up == "INPUT": return self.parse_input()
            if up == "WAIT": return self.parse_wait()
            if up == "CLEAR": return self.parse_clear()
            if up == "CLS": self.advance(); return Clear()
            if up == "SET": return self.parse_set()
            if up == "USE": return self.parse_use()
            if up == "SELECT": return self.parse_select()
            if up == "CLOSE": return self.parse_close()
            if up in ("GO","GOTO"): return self.parse_go()
            if up == "SKIP": return self.parse_skip()
            if up == "APPEND": return self.parse_append()
            if up == "REPLACE": return self.parse_replace()
            if up == "DELETE": 
                self.advance(); return DbDelete(self._parse_scope_opt())
            if up == "RECALL":
                self.advance(); return DbRecall(self._parse_scope_opt())
            if up == "PACK": self.advance(); return DbPack()
            if up == "ZAP": self.advance(); return DbZap()
            if up == "SEEK": return self.parse_seek()
            if up == "LOCATE": return self.parse_locate()
            if up == "INDEX": return self.parse_index()

            # ---- PATCH-v1: extended commands ----
            if up == "CREATE":
                if self.peek(1).kind == "KW" and self.peek(1).value == "TABLE":
                    return self.parse_create_table()
            if up == "DROP":
                if self.peek(1).kind == "KW" and self.peek(1).value == "TABLE":
                    self.advance(); self.advance()
                    if self.at("OP", "&"):
                        self.advance()
                        name = Macro(Literal(self.expect("IDENT").value))
                    else:
                        name = self.expect("IDENT").value
                    return DbDropTable(name)
            if up == "CONTINUE":
                self.advance(); return DbContinue()
            if up == "SUM":
                return self.parse_agg("SUM")
            if up == "AVERAGE":
                return self.parse_agg("AVERAGE")
            if up == "COUNT":
                return self.parse_agg("COUNT")
            if up == "TOTAL":
                return self.parse_total()
            if up == "SAVE":
                if self.peek(1).kind == "IDENT" and self.peek(1).value.upper() == "SCREEN":
                    self.advance(); self.advance()
                    return SaveScreen(None)
            if up == "RESTORE":
                if self.peek(1).kind == "IDENT" and self.peek(1).value.upper() == "SCREEN":
                    self.advance(); self.advance()
                    return RestoreScreen(None)
            if up == "LIST":
                if self.peek(1).kind == "IDENT" and self.peek(1).value.upper() == "STRUCTURE":
                    self.advance(); self.advance()
                    return DbListStructure()
            if up == "READ": self.advance(); return Read()
        if t.kind == "PUNCT":
            if t.value in ("?","??"):
                return self.parse_print()
            if t.value == "@":
                return self.parse_at()
        return self.parse_expr_statement()

    def _parse_scope_opt(self):
        if self.at_kw("ALL"):
            self.advance(); return "ALL"
        if self.at_kw("REST"):
            self.advance(); return "REST"
        return "CURRENT"

    def parse_if(self):
        self.expect("KW", "IF")
        cond = self.parse_expr()
        self.skip_sep()
        then = self.parse_block()
        els = []
        if self.at_kw("ELSE"):
            self.advance(); self.skip_sep()
            els = self.parse_block()
        self.expect("KW", "ENDIF")
        return If(cond, then, els)

    def parse_docase(self):
        self.expect("KW", "DO"); self.expect("KW", "CASE")
        cases = []
        self.skip_sep()
        while self.at_kw("CASE"):
            self.advance()
            cond = self.parse_expr()
            self.skip_sep()
            body = self.parse_block()
            cases.append((cond, body))
        otherwise = []
        if self.at_kw("OTHERWISE"):
            self.advance(); self.skip_sep()
            otherwise = self.parse_block()
        self.expect("KW", "ENDCASE")
        return DoCase(cases, otherwise)

    def parse_dowhile(self):
        self.expect("KW", "DO"); self.expect("KW", "WHILE")
        cond = self.parse_expr()
        self.skip_sep()
        body = self.parse_block()
        self.expect("KW", "ENDDO")
        return DoWhile(cond, body)

    def parse_for(self):
        self.expect("KW", "FOR")
        var = self.expect("IDENT").value
        self.expect("OP", ":=")
        start = self.parse_expr()
        self.expect("KW", "TO")
        end = self.parse_expr()
        step = None
        if self.at_kw("STEP"):
            self.advance(); step = self.parse_expr()
        self.skip_sep()
        body = self.parse_block()
        self.expect("KW", "NEXT")
        return For(var, start, end, step, body)

    def parse_decl(self, kind):
        self.advance()
        names = []
        while True:
            n = self.expect("IDENT").value
            init = None
            if self.at("OP", ":="):
                self.advance(); init = self.parse_expr()
            names.append((n, init))
            if self.at("PUNCT", ","):
                self.advance(); continue
            break
        return VarDecl(kind, names)

    def parse_static(self):
        # PATCH-v3: STATIC FUNCTION/PROCEDURE vs STATIC var
        if self.peek(1).kind == "KW" and self.peek(1).value in ("FUNCTION","PROCEDURE"):
            self.advance()
            return self.parse_funcdef(is_static=True)
        return self.parse_decl("STATIC")

    def parse_funcdef(self, is_static=False):
        kind = self.advance().value
        name = self.expect("IDENT").value
        params = []
        if self.at("PUNCT", "("):
            self.advance()
            if not self.at("PUNCT", ")"):
                while True:
                    # skip optional LOCAL keyword before param
                    if self.at_kw("LOCAL"): self.advance()
                    params.append(self.expect("IDENT").value)
                    if self.at("PUNCT", ","): self.advance(); continue
                    break
            self.expect("PUNCT", ")")
        self.skip_sep()
        body = self.parse_block()
        return FuncDef(kind, name, params, body, is_static)


    # ---- PATCH-v1: parser helpers ----
    def parse_create_table(self):
        self.expect("KW", "CREATE"); self.expect("KW", "TABLE")
        name = self.expect("IDENT").value
        self.expect("PUNCT", "(")
        fields = []
        while True:
            fn = self.expect("IDENT").value
            ft = self.expect("IDENT").value
            w, d = 10, 0
            if self.at("PUNCT", "("):
                self.advance()
                w = int(self.expect("NUMBER").value)
                if self.at("PUNCT", ","):
                    self.advance()
                    d = int(self.expect("NUMBER").value)
                self.expect("PUNCT", ")")
            fields.append((fn, ft, w, d))
            if self.at("PUNCT", ","): self.advance(); continue
            break
        self.expect("PUNCT", ")")
        return DbCreateTable(name, fields)

    def parse_agg(self, kind):
        self.advance()
        fields = []
        if kind == "COUNT":
            if self.cur().kind == "IDENT":
                while True:
                    fields.append(self.expect("IDENT").value)
                    if self.at("PUNCT", ","): self.advance(); continue
                    break
        else:
            while True:
                fields.append(self.expect("IDENT").value)
                if self.at("PUNCT", ","): self.advance(); continue
                break
        scope = "ALL"
        if self.at_kw("ALL"): self.advance()
        to = None
        if self.at_kw("TO"):
            self.advance()
            to = self.expect("IDENT").value
        if kind == "SUM": return DbSum(fields, scope, to)
        if kind == "AVERAGE": return DbAverage(fields, scope, to)
        return DbCount(scope, to)

    def parse_total(self):
        self.expect("KW", "TOTAL")
        self.expect("KW", "ON")
        key = self.expect("IDENT").value
        fields = []
        if self.at_kw("FIELDS"):
            self.advance()
            while True:
                fields.append(self.expect("IDENT").value)
                if self.at("PUNCT", ","): self.advance(); continue
                break
        self.expect("KW", "TO")
        to = self.expect("IDENT").value
        return DbTotal(key, fields, to)

    def parse_accept(self):
        self.expect("KW", "ACCEPT")
        prompt = None
        if self.cur().kind == "STRING":
            prompt = Literal(self.advance().value)
        self.expect("KW", "TO")
        target = self.expect("IDENT").value
        return Accept(prompt, target)

    def parse_input(self):
        self.expect("KW", "INPUT")
        prompt = None
        if self.cur().kind == "STRING":
            prompt = Literal(self.advance().value)
        self.expect("KW", "TO")
        target = self.expect("IDENT").value
        return InputStmt(prompt, target)

    def parse_wait(self):
        self.expect("KW", "WAIT")
        prompt = None
        if self.cur().kind == "STRING":
            prompt = Literal(self.advance().value)
        return Wait(prompt)

    def parse_clear(self):
        self.expect("KW", "CLEAR")
        if self.at_kw("TO"):
            self.advance()
            r = self.parse_expr(); self.expect("PUNCT", ","); c = self.parse_expr()
            return SetCmd("CLEAR TO", [r, c])
        return Clear()

    def parse_set(self):
        self.expect("KW", "SET")
        if self.cur().kind == "KW" and self.cur().value == "FILTER":
            self.advance()
            if self.at_kw("TO"): self.advance()
            cond = None
            if not self.at("NEWLINE") and not self.at("EOF"):
                cond = self.parse_expr()
            return DbSetFilter(cond)
        name = self.advance().value.upper()
        args = []
        while not self.at("NEWLINE") and not self.at("EOF"):
            t = self.cur()
            if t.kind == "KW" and t.value in ("ON","OFF"):
                args.append(Literal(self.advance().value)); continue
            if t.kind == "KW" and t.value == "TO":
                self.advance(); continue
            if t.kind == "IDENT" and t.value.upper() in ("ON","OFF","AMERICAN","BRITISH","GERMAN","FRENCH","ITALIAN"):
                args.append(Literal(self.advance().value)); continue
            args.append(self.parse_expr())
            if self.at("PUNCT", ","): self.advance()
        return SetCmd(name, args)

    def parse_use(self):
        self.expect("KW", "USE")
        name = None; alias = None; new = False
        while not self.at("NEWLINE") and not self.at("EOF"):
            if self.at_kw("NEW"): self.advance(); new = True; continue
            if self.at_kw("ALIAS"):
                self.advance(); alias = self._parse_name_literal(); continue
            if self.at_kw("IN"):
                self.advance(); self.parse_expr(); continue
            if name is None:
                name = self._parse_name_literal(); continue
            self.advance()
        return DbUse(name, alias, new)

    def _parse_name_literal(self):
        # PATCH-v7: USE NAME => literal; USE (expr) => expression
        if self.cur().kind == "STRING":
            return Literal(self.advance().value)
        if self.cur().kind == "IDENT":
            nxt = self.peek(1)
            if nxt.kind in ("NEWLINE", "EOF") or (nxt.kind == "KW" and nxt.value in ("ALIAS","NEW","IN")):
                return Literal(self.advance().value)
        return self.parse_expr()

    def parse_select(self):
        self.expect("KW", "SELECT")
        return DbSelect(self.parse_expr())

    def parse_close(self):
        self.expect("KW", "CLOSE")
        what = self.advance().value.upper() if self.cur().kind in ("KW","IDENT") else "ALL"
        return DbClose(what)

    def parse_go(self):
        self.advance()
        if self.at_kw("TOP") or self.at("IDENT", "TOP"): self.advance(); return DbGo("TOP", None)
        if self.at_kw("BOTTOM") or self.at("IDENT", "BOTTOM"): self.advance(); return DbGo("BOTTOM", None)
        return DbGo("RECNO", self.parse_expr())

    def parse_skip(self):
        self.expect("KW", "SKIP")
        amount = Literal(1)
        t = self.cur()
        if t.kind == "NUMBER" or (t.kind == "OP" and t.value in ("+","-")):
            amount = self.parse_expr()
        return DbSkip(amount)

    def parse_append(self):
        self.expect("KW", "APPEND")
        if self.at_kw("BLANK"):
            self.advance(); return DbAppendBlank()
        return DbAppend()

    def parse_replace(self):
        self.expect("KW", "REPLACE")
        assigns = []
        scope = "CURRENT"
        while True:
            field = self.parse_field_or_var()
            self.expect("KW", "WITH")
            expr = self.parse_expr()
            assigns.append((field, expr))
            if self.at("PUNCT", ","): self.advance(); continue
            break
        if self.at_kw("ALL"):
            self.advance(); scope = "ALL"
        elif self.at_kw("REST"):
            self.advance(); scope = "REST"
        return DbReplace(assigns, scope)

    def parse_field_or_var(self):
        name = self.expect("IDENT").value
        if self.at("OP", "->"):
            self.advance()
            return FieldRef(name, self.expect("IDENT").value)
        return FieldRef(None, name)

    def parse_seek(self):
        self.expect("KW", "SEEK")
        expr = self.parse_expr()
        return DbSeek(expr, False)

    def parse_locate(self):
        self.expect("KW", "LOCATE")
        self.expect("KW", "FOR")
        return DbLocate(self.parse_expr())

    def parse_index(self):
        self.expect("KW", "INDEX")
        self.expect("KW", "ON")
        expr = self.parse_expr()
        tag = "DEFAULT"
        if self.at_kw("TAG"):
            self.advance(); tag = self.expect("IDENT").value
        return DbIndex(expr, tag)

    def parse_print(self):
        tok = self.advance()
        newline = (tok.value == "?")
        exprs = []
        if not (self.at("NEWLINE") or self.at("EOF")):
            while True:
                exprs.append(self.parse_expr())
                if self.at("PUNCT", ","): self.advance(); continue
                break
        return Print(exprs, newline)

    def parse_expr_statement(self):
        expr = self.parse_expr()
        if self.at("OP", ":="):
            self.advance()
            rhs = self.parse_expr()
            return Assign(expr, rhs)
        return ExprStmt(expr)

    def parse_at(self):
        self.expect("PUNCT", "@")
        row = self.parse_expr()
        self.expect("PUNCT", ",")
        col = self.parse_expr()
        if self.at_kw("SAY"):
            self.advance(); return AtSay(row, col, self.parse_expr())
        if self.at_kw("GET"):
            self.advance(); target = self.expect("IDENT").value
            picture = length = None
            if self.at_kw("PICTURE"):
                self.advance()
                # accept string or @ format
                if self.at("PUNCT","@"):
                    self.advance()
                if self.cur().kind == "STRING":
                    picture = self.advance().value
                else:
                    picture = self.expect("IDENT").value
            return AtGet(row, col, target, picture, length)
        raise ParseError("Expected SAY or GET", self.cur().line)

    # expressions
    def parse_expr(self, min_prec=0):
        left = self.parse_unary()
        while True:
            t = self.cur()
            if t.kind == "OP" and t.value in PRECEDENCE:
                op = t.value; prec = PRECEDENCE[op]
                if prec < min_prec: break
                self.advance()
                right = self.parse_expr(prec + 1)
                left = Binary(op, left, right)
            elif t.kind == "KW" and t.value in PRECEDENCE:
                op = t.value; prec = PRECEDENCE[op]
                if prec < min_prec: break
                self.advance()
                right = self.parse_expr(prec + 1)
                left = Binary(op, left, right)
            else:
                break
        return left

    def parse_unary(self):
        t = self.cur()
        if t.kind == "OP" and t.value in ("-","+"):
            self.advance(); return Unary(t.value, self.parse_unary())
        if t.kind == "KW" and t.value in (".NOT.","NOT"):
            self.advance(); return Unary(".NOT.", self.parse_unary())
        # PATCH-v2: '!' prefix-not
        if t.kind == "OP" and t.value == "!":
            self.advance(); return Unary(".NOT.", self.parse_unary())
        if t.kind == "OP" and t.value == "&":
            self.advance(); return Macro(self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self):
        node = self.parse_primary()
        while True:
            if self.at("PUNCT", "["):
                self.advance()
                idx = self.parse_expr()
                self.expect("PUNCT", "]")
                node = Index(node, idx)
            elif self.at("OP", "->"):
                self.advance()
                fname = self.expect("IDENT").value
                if isinstance(node, VarRef): node = FieldRef(node.name, fname)
                else: raise ParseError("Invalid -> usage", self.cur().line)
            elif self.at("PUNCT", "("):
                if not isinstance(node, VarRef): break
                self.advance()
                args = []
                if not self.at("PUNCT", ")"):
                    while True:
                        args.append(self.parse_expr())
                        if self.at("PUNCT", ","): self.advance(); continue
                        break
                self.expect("PUNCT", ")")
                node = Call(node.name, args)
            else:
                break
        return node

    def parse_primary(self):
        t = self.cur()
        if t.kind == "NUMBER": self.advance(); return Literal(t.value)
        if t.kind == "STRING": self.advance(); return Literal(t.value)
        if t.kind == "KW":
            up = t.value
            if up == "NIL": self.advance(); return NilLit()
            if up in (".T.","TRUE"): self.advance(); return BoolLit(True)
            if up in (".F.","FALSE"): self.advance(); return BoolLit(False)
            raise ParseError(f"Unexpected keyword {up}", t.line)
        if t.kind == "IDENT":
            self.advance(); return VarRef(t.value)
        if t.kind == "PUNCT":
            if t.value == "(":
                self.advance(); e = self.parse_expr(); self.expect("PUNCT", ")"); return e
            if t.value == "{":
                return self.parse_brace()
        raise ParseError(f"Unexpected token {t}", t.line)

    def parse_brace(self):
        self.expect("PUNCT", "{")
        if self.at("PUNCT", "|"):
            params = []
            self.advance()
            while not self.at("PUNCT", "|"):
                params.append(self.expect("IDENT").value)
                if self.at("PUNCT", ","): self.advance()
            self.expect("PUNCT", "|")
            body = self.parse_expr()
            self.expect("PUNCT", "}")
            return CodeBlock(params, body)
        items = []
        if not self.at("PUNCT", "}"):
            while True:
                items.append(self.parse_expr())
                if self.at("PUNCT", ","): self.advance(); continue
                break
        self.expect("PUNCT", "}")
        return ArrayLit(items)

# ============================================================
# values
# ============================================================
class NilType:
    def __repr__(self): return "NIL"
    def __bool__(self): return False
NIL = NilType()

class ClipDate:
    def __init__(self, y, m, d): self.y, self.m, self.d = y, m, d
    def __repr__(self): return f"{self.m:02d}/{self.d:02d}/{self.y:04d}"
    def __eq__(self, o): return isinstance(o, ClipDate) and (self.y,self.m,self.d)==(o.y,o.m,o.d)
    def __hash__(self): return hash((self.y,self.m,self.d))

class ClipArray:
    def __init__(self, items=None): self.items = list(items) if items else []
    def get(self, idx):
        if not isinstance(idx, int): raise RuntimeErr(f"Array index not integer: {idx!r}")
        if idx < 1 or idx > len(self.items):
            raise RuntimeErr(f"Array index {idx} out of range (1..{len(self.items)})")
        return self.items[idx-1]
    def set(self, idx, value):
        if idx < 1: raise RuntimeErr("Array index must be >= 1")
        while len(self.items) < idx: self.items.append(NIL)
        self.items[idx-1] = value
    def __len__(self): return len(self.items)
    def __repr__(self): return f"ClipArray({self.items})"

class CodeBlockVal:
    def __init__(self, params, body, env): self.params, self.body, self.env = params, body, env

class Scope:
    def __init__(self, parent=None, kind="LOCAL"):
        self.vars = {}; self.parent = parent; self.kind = kind

# ============================================================
# TUI (screen manager)
# ============================================================
class TUI:
    """Character-based terminal UI with ANSI escapes."""
    def __init__(self):
        self.rows, self.cols = self._term_size()
        self.buffer = [[" "]*self.cols for _ in range(self.rows)]
        self.fg = 7      # default
        self.bg = 0
        self.clear()
        self.hide_cursor()
        self._saved = False

    def _term_size(self):
        try:
            sz = shutil.get_terminal_size()
            return (sz.lines, sz.columns)
        except Exception:
            return (25, 80)

    def clear(self):
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()
        self.buffer = [[" "]*self.cols for _ in range(self.rows)]

    def hide_cursor(self):
        sys.stdout.write("\033[?25l"); sys.stdout.flush()
    def show_cursor(self):
        sys.stdout.write("\033[?25h"); sys.stdout.flush()

    def goto(self, row, col):
        # row/col are 1-based; ANSI 1-based
        sys.stdout.write(f"\033[{row};{col}H")

    def put(self, row, col, text, fg=None, bg=None):
        if row < 1 or row > self.rows: return
        # write text, wrapping/truncating at cols
        f = self.fg if fg is None else fg
        b = self.bg if bg is None else bg
        sgr = f"\033[{self._color_code(f,b)}m"
        r = row
        c = col
        out = []
        for ch in text:
            if ch == "\n":
                r += 1; c = col; continue
            if c < 1: c += 1; continue
            if c > self.cols:
                r += 1; c = 1
                if r > self.rows: break
            out.append(f"\033[{r};{c}H{sgr}{ch}\033[0m")
            self.buffer[r-1][c-1] = ch
            c += 1
        sys.stdout.write("".join(out))
        sys.stdout.flush()

    def _color_code(self, fg, bg):
        # fg/bg: 0-7
        return f"{30+fg};{40+bg}"

    def set_color(self, fg=None, bg=None):
        if fg is not None: self.fg = fg
        if bg is not None: self.bg = bg

    def box(self, top, left, bottom, right, double=True):
        if double:
            ch = {"h":"═","v":"║","tl":"╔","tr":"╗","bl":"╚","br":"╝"}
        else:
            ch = {"h":"─","v":"│","tl":"┌","tr":"┐","bl":"└","br":"┘"}
        # top line
        self.put(top, left, ch["tl"] + ch["h"]*(right-left-1) + ch["tr"])
        for r in range(top+1, bottom):
            self.put(r, left, ch["v"])
            self.put(r, right, ch["v"])
        self.put(bottom, left, ch["bl"] + ch["h"]*(right-left-1) + ch["br"])

    def scroll(self, top, left, bottom, right, count):
        # scroll region up/down
        if count < 0:
            # scroll up (content moves up, blank at bottom)
            for r in range(top, bottom+abs(count)+1):
                src = r + abs(count)
                if src <= bottom:
                    for c in range(left, right+1):
                        self.buffer[r-1][c-1] = self.buffer[src-1][c-1]
                else:
                    for c in range(left, right+1):
                        self.buffer[r-1][c-1] = " "
        else:
            # scroll down
            for r in range(bottom, top+count-1, -1):
                src = r - count
                if src >= top:
                    for c in range(left, right+1):
                        self.buffer[r-1][c-1] = self.buffer[src-1][c-1]
                else:
                    for c in range(left, right+1):
                        self.buffer[r-1][c-1] = " "
        self._redraw()

    def _redraw(self):
        for r in range(self.rows):
            self.goto(r+1, 1)
            sys.stdout.write("".join(self.buffer[r]))
        sys.stdout.flush()

    def getch(self):
        """Read one keypress. Returns a string ('UP','DOWN','LEFT','RIGHT','ENTER','BACKSPACE','ESC', or char)."""
        if os.name == "nt":
            import msvcrt
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                ch2 = msvcrt.getwch()
                return {"H":"UP","P":"DOWN","K":"LEFT","M":"RIGHT"}.get(ch2, "ESC")
            if ch in ("\r", "\n"): return "ENTER"
            if ch in ("\x08", "\x7f"): return "BACKSPACE"
            if ch == "\t": return "TAB"
            if ch == "\x1b": return "ESC"
            return ch
        import tty, termios
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                # escape sequence
                import select
                ch2 = None
                if select.select([sys.stdin], [], [], 0.01)[0]:
                    ch2 = sys.stdin.read(1)
                if ch2 == "[":
                    ch3 = sys.stdin.read(1)
                    return {"A":"UP","B":"DOWN","C":"RIGHT","D":"LEFT"}.get(ch3, "ESC")
                return "ESC"
            if ch in ("\r","\n"): return "ENTER"
            if ch in ("\x7f","\b"): return "BACKSPACE"
            if ch == "\t": return "TAB"
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    def read_field(self, row, col, current, maxlen=None, picture=None):
        """Edit a single field. Returns the new text."""
        text = str(current) if current is not None and current is not NIL else ""
        if picture:
            # extract length hint from picture like "999" or "!!!!!!!!"
            maxlen = maxlen or len(picture)
        pos = len(text)
        self.goto(row, col)
        sys.stdout.write("\033[K")
        sys.stdout.write(text)
        sys.stdout.flush()
        self.goto(row, col + pos)
        while True:
            k = self.getch()
            if k == "ENTER": break
            if k == "ESC": 
                text = ""; break
            if k == "BACKSPACE":
                if pos > 0:
                    text = text[:pos-1] + text[pos:]
                    pos -= 1
                    self.goto(row, col)
                    sys.stdout.write("\033[K" + text)
                    self.goto(row, col + pos)
                    sys.stdout.flush()
            elif k in ("LEFT",):
                if pos > 0: pos -= 1; self.goto(row, col+pos)
            elif k in ("RIGHT",):
                if pos < len(text): pos += 1; self.goto(row, col+pos)
            elif k in ("UP","DOWN","TAB"):
                pass
            elif len(k) == 1:
                if maxlen is not None and len(text) >= maxlen:
                    continue
                text = text[:pos] + k + text[pos:]
                pos += 1
                self.goto(row, col)
                sys.stdout.write("\033[K" + text)
                self.goto(row, col + pos)
                sys.stdout.flush()
        return text

    def wait_key(self):
        return self.getch()

    def restore(self):
        self.show_cursor()
        sys.stdout.write("\033[0m")
        sys.stdout.flush()

# ============================================================
# Database
# ============================================================
SCHEMA_META = "miniclip_meta"
class WorkArea:
    def __init__(self, conn, table, alias, deleted_filter=False):
        self.conn = conn; self.table = table; self.alias = alias.upper()
        self.recno = 0
        self.deleted_filter = deleted_filter
        self.order_tag = None
        self.fields = self._load_fields()
        self.recno = 0
        self.filter_fn = None
        self.relation = None
        self._locate_cond = None

    def _load_fields(self):
        cur = self.conn.execute(f"PRAGMA table_info({self.table})")
        return [(r[1], r[2]) for r in cur.fetchall() if r[1] not in ("_recno","_deleted")]

    def _row_ids(self):
        if self.order_tag:
            sql = f"SELECT _recno FROM {self.table} ORDER BY {self.order_tag}, _recno"
        else:
            sql = f"SELECT _recno FROM {self.table} ORDER BY _recno"
        cur = self.conn.execute(sql)
        ids = [r[0] for r in cur.fetchall()]
        if self.deleted_filter:
            cur = self.conn.execute(f"SELECT _recno FROM {self.table} WHERE _deleted=1")
            deleted = {r[0] for r in cur.fetchall()}
            ids = [i for i in ids if i not in deleted]
        # PATCH-v1: filter support
        if getattr(self, "filter_fn", None) is not None:
            keep = []
            saved = self.recno
            for i in ids:
                self.recno = i
                try:
                    if self.filter_fn(): keep.append(i)
                except Exception:
                    pass
            self.recno = saved
            ids = keep
        return ids

    def top(self):
        ids = self._row_ids(); self.recno = ids[0] if ids else 0
    def bottom(self):
        ids = self._row_ids(); self.recno = ids[-1] if ids else 0
    def skip(self, n):
        ids = self._row_ids()
        if not ids: self.recno = 0; return
        try: cur = ids.index(self.recno)
        except ValueError: cur = 0
        new = cur + n
        if new < 0: new = 0
        if new >= len(ids): new = len(ids)
        self.recno = ids[new] if new < len(ids) else (ids[-1] + 1)
    def eof(self):
        ids = self._row_ids()
        if not ids: return True
        return self.recno > ids[-1] or self.recno not in ids and self.recno > ids[-1]
    def bof(self):
        ids = self._row_ids()
        if not ids: return True
        return self.recno <= ids[0]
    def field(self, name):
        key = name.upper()
        fnames = [f[0].upper() for f in self.fields]
        if key not in fnames:
            raise RuntimeErr(f"Field {name} not found in {self.alias}")
        cur = self.conn.execute(f"SELECT {key} FROM {self.table} WHERE _recno=?", (self.recno,))
        row = cur.fetchone()
        if row is None: return NIL
        return _decode_value(row[0])
    def set_field(self, name, value):
        key = name.upper()
        enc = _encode_value(value)
        self.conn.execute(f"UPDATE {self.table} SET {key}=? WHERE _recno=?", (enc, self.recno))
        self.conn.commit()
    def append_blank(self):
        cur = self.conn.execute(f"SELECT IFNULL(MAX(_recno),0)+1 FROM {self.table}")
        newid = cur.fetchone()[0]
        cols = ", ".join(f[0] for f in self.fields)
        ph = ", ".join("?" for _ in self.fields)
        if cols:
            self.conn.execute(f"INSERT INTO {self.table} (_recno,_deleted,{cols}) VALUES (?,0,{ph})",
                              (newid, *[None for _ in self.fields]))
        else:
            self.conn.execute(f"INSERT INTO {self.table} (_recno,_deleted) VALUES (?,0)", (newid,))
        self.conn.commit(); self.recno = newid
    def delete(self):
        self.conn.execute(f"UPDATE {self.table} SET _deleted=1 WHERE _recno=?", (self.recno,))
        self.conn.commit()
    def recall(self):
        self.conn.execute(f"UPDATE {self.table} SET _deleted=0 WHERE _recno=?", (self.recno,))
        self.conn.commit()
    def pack(self):
        self.conn.execute(f"DELETE FROM {self.table} WHERE _deleted=1"); self.conn.commit()
    def zap(self):
        self.conn.execute(f"DELETE FROM {self.table}"); self.conn.commit(); self.recno = 0
    def reccount(self):
        return self.conn.execute(f"SELECT COUNT(*) FROM {self.table}").fetchone()[0]
    def seek(self, value, exact=False):
        if not self.order_tag: raise RuntimeErr("No index set")
        enc = _encode_value(value)
        ids = self._row_ids()
        for i in ids:
            cur = self.conn.execute(f"SELECT {self.order_tag} FROM {self.table} WHERE _recno=?", (i,))
            v = _decode_value(cur.fetchone()[0])
            if exact and v == value: self.recno = i; return True
            if not exact and str(v) >= str(value): self.recno = i; return True
        self.recno = (ids[-1] + 1) if ids else 0
        return False
    def locate(self, fn):
        ids = self._row_ids()
        for i in ids:
            self.recno = i
            if fn(): return True
        return False
    def iterate(self, scope="ALL"):
        ids = self._row_ids()
        if scope == "REST":
            ids = [i for i in ids if i >= self.recno]
        for i in ids:
            self.recno = i
            yield i

def _encode_value(v):
    if isinstance(v, ClipDate): return v.y*10000 + v.m*100 + v.d
    if isinstance(v, bool): return 1 if v else 0
    if v is None or v is NIL: return None
    if isinstance(v, (int, float, str)): return v
    return str(v)
def _decode_value(v): return v

class DatabaseManager:
    def __init__(self):
        self.conn = None
        self.path = None
        self.areas = {}
        self.current = None

    def set_default(self, path): self.path = path

    def _ensure_conn(self):
        if self.conn is None:
            if not self.path: self.path = "miniclip.db"
            d = os.path.dirname(os.path.abspath(self.path))
            if d: os.makedirs(d, exist_ok=True)
            self.conn = sqlite3.connect(self.path)

    def table_exists(self, name):
        self._ensure_conn()
        cur = self.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name.upper(),))
        return cur.fetchone() is not None

    def create_table(self, name, fields):
        """fields: list of (fieldname, cliptype, width, dec)"""
        self._ensure_conn()
        tname = name.upper()
        if self.table_exists(tname):
            raise RuntimeErr(f"Table {tname} already exists")
        cols = ["_recno INTEGER PRIMARY KEY", "_deleted INTEGER DEFAULT 0"]
        for fn, ct, w, d in fields:
            ct = ct.upper()
            if ct in ("C","M"):
                cols.append(f"{fn.upper()} TEXT")
            elif ct == "N":
                if d and int(d) > 0:
                    cols.append(f"{fn.upper()} REAL")
                else:
                    cols.append(f"{fn.upper()} INTEGER")
            elif ct == "D":
                cols.append(f"{fn.upper()} INTEGER")
            elif ct == "L":
                cols.append(f"{fn.upper()} INTEGER")
            else:
                cols.append(f"{fn.upper()} TEXT")
        sql = f"CREATE TABLE {tname} (" + ", ".join(cols) + ")"
        self.conn.execute(sql)
        # store metadata
        self.conn.execute("CREATE TABLE IF NOT EXISTS miniclip_meta (tbl TEXT, field TEXT, type TEXT, width INTEGER, dec INTEGER)")
        for fn, ct, w, d in fields:
            self.conn.execute("INSERT INTO miniclip_meta VALUES (?,?,?,?,?)",
                              (tname, fn.upper(), ct.upper(), int(w) if w else 0, int(d) if d else 0))
        self.conn.commit()

    def open(self, name, alias=None, new=False):
        self._ensure_conn()
        table = name.upper()
        if not self.table_exists(table):
            raise RuntimeErr(f"Table '{table}' not found in {self.path}. Use CREATE TABLE first.")
        if not alias: alias = table
        alias = alias.upper()
        wa = WorkArea(self.conn, table, alias)
        self.areas[alias] = wa
        self.current = alias
        wa.top()
        return wa

    def select(self, arg):
        if isinstance(arg, int):
            raise RuntimeErr("SELECT by numeric work area not implemented")
        alias = str(arg).upper()
        if alias not in self.areas: raise RuntimeErr(f"Work area not open: {alias}")
        self.current = alias
        return self.areas[alias]

    def get_current(self):
        if not self.current: raise RuntimeErr("No work area selected")
        return self.areas[self.current]


    # ---- PATCH-v1: extra database ops ----
    def drop_table(self, name, ignore_missing=False):
        self._ensure_conn()
        t = name.upper()
        if not self.table_exists(t):
            if ignore_missing: return
            raise RuntimeErr(f"Table {t} not found")
        self.conn.execute(f"DROP TABLE {t}")
        try: self.conn.execute("DELETE FROM miniclip_meta WHERE tbl=?", (t,))
        except Exception: pass
        self.conn.commit()
        for alias in list(self.areas):
            if self.areas[alias].table == t:
                del self.areas[alias]
                if self.current == alias: self.current = None

    def copy_to(self, name, scope="ALL", delimiter=","):
        wa = self.get_current()
        path = _str(name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(delimiter.join(wa.fields[i][0] for i in range(len(wa.fields))) + "\n")
            ids = wa._row_ids()
            if scope == "REST": ids = [i for i in ids if i >= wa.recno]
            for i in ids:
                wa.recno = i
                row = [_str(wa.field(wa.fields[j][0])) for j in range(len(wa.fields))]
                f.write(delimiter.join(row) + "\n")

    def append_from(self, name, delimiter=","):
        wa = self.get_current()
        path = _str(name)
        if not os.path.exists(path):
            raise RuntimeErr(f"File not found: {path}")
        with open(path, "r", encoding="utf-8", newline="") as f:
            lines = f.read().splitlines()
        if not lines: return
        header = lines[0].split(delimiter)
        fnames = [f[0].upper() for f in wa.fields]
        colmap = []
        for h in header:
            hu = h.strip().upper()
            colmap.append(hu if hu in fnames else None)
        for line in lines[1:]:
            parts = line.split(delimiter)
            wa.append_blank()
            for j, val in enumerate(parts):
                if j < len(colmap) and colmap[j]:
                    wa.set_field(colmap[j], val)

    def close(self, what):
        if what in ("ALL","DATABASES"):
            self.areas.clear(); self.current = None
            if self.conn: self.conn.close(); self.conn = None

# ============================================================
# Built-in functions
# ============================================================
def _num(v):
    if isinstance(v, bool): return 1 if v else 0
    if isinstance(v, (int, float)): return v
    if v is NIL: return 0
    try: return float(v)
    except Exception: raise RuntimeErr(f"Not a number: {v!r}")

def _str(v):
    if v is NIL: return ""
    if isinstance(v, bool): return ".T." if v else ".F."
    if isinstance(v, ClipDate): return f"{v.m:02d}/{v.d:02d}/{v.y:04d}"
    return str(v)

def _date(v):
    if isinstance(v, ClipDate): return v
    if isinstance(v, str):
        for sep in ("/","-"):
            parts = v.split(sep)
            if len(parts) == 3:
                try: return ClipDate(int(parts[2]), int(parts[0]), int(parts[1]))
                except Exception: pass
    raise RuntimeErr(f"Invalid date: {v!r}")

def make_functions(interp):
    f = {}
    f["LEN"] = lambda s: len(s.items) if isinstance(s, ClipArray) else len(_str(s))
    f["UPPER"] = lambda s: _str(s).upper()
    f["LOWER"] = lambda s: _str(s).lower()
    f["TRIM"] = lambda s: _str(s).rstrip()
    f["LTRIM"] = lambda s: _str(s).lstrip()
    f["ALLTRIM"] = lambda s: _str(s).strip()
    f["LEFT"] = lambda s, n: _str(s)[:int(_num(n))]
    f["RIGHT"] = lambda s, n: _str(s)[-int(_num(n)):] if int(_num(n)) > 0 else ""
    def substr(s, start, n=None):
        s = _str(s); start = max(1, int(_num(start)))
        if n is None: return s[start-1:]
        return s[start-1:start-1+int(_num(n))]
    f["SUBSTR"] = substr
    f["AT"] = lambda needle, hay: _str(hay).find(_str(needle)) + 1
    f["SPACE"] = lambda n: " " * int(_num(n))
    f["REPLICATE"] = lambda s, n: _str(s) * int(_num(n))
    def _str_fn(n, length=10, dec=0):
        return f"{_num(n):.{int(dec)}f}".rjust(int(length))
    f["STR"] = _str_fn
    f["VAL"] = lambda s: float((_str(s).strip() or "0"))
    f["CHR"] = lambda n: chr(int(_num(n)))
    f["ASC"] = lambda s: ord(_str(s)[0]) if _str(s) else 0
    def stuff(s, start, length, repl):
        s = _str(s); start = int(_num(start)); length = int(_num(length))
        return s[:start-1] + _str(repl) + s[start-1+length:]
    f["STUFF"] = stuff
    f["PADL"] = lambda s, n, p=" ": _str(s).rjust(int(_num(n)), _str(p)[:1] or " ")
    f["PADR"] = lambda s, n, p=" ": _str(s).ljust(int(_num(n)), _str(p)[:1] or " ")
    f["PADC"] = lambda s, n, p=" ": _str(s).center(int(_num(n)), _str(p)[:1] or " ")
    f["ABS"] = lambda n: abs(_num(n))
    f["INT"] = lambda n: int(_num(n))
    f["ROUND"] = lambda n, d=0: round(_num(n), int(_num(d)))
    f["MOD"] = lambda a, b: _num(a) % _num(b)
    f["MAX"] = lambda *a: max(_num(x) for x in a)
    f["MIN"] = lambda *a: min(_num(x) for x in a)
    f["SQRT"] = lambda n: math.sqrt(_num(n))
    f["LOG"] = lambda n: math.log(_num(n))
    f["EXP"] = lambda n: math.exp(_num(n))
    def _date_fn():
        t = datetime.date.today(); return ClipDate(t.year, t.month, t.day)
    f["DATE"] = _date_fn
    f["DAY"] = lambda d: _date(d).d
    f["MONTH"] = lambda d: _date(d).m
    f["YEAR"] = lambda d: _date(d).y
    f["DOW"] = lambda d: datetime.date(_date(d).y, _date(d).m, _date(d).d).isoweekday() % 7 + 1
    f["DTOC"] = lambda d: f"{_date(d).m:02d}/{_date(d).d:02d}/{_date(d).y:04d}"
    f["CTOD"] = lambda s: _date(_str(s))
    f["DTOS"] = lambda d: f"{_date(d).y:04d}{_date(d).m:02d}{_date(d).d:02d}"
    _DOWNAMES = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]
    _MONNAMES = ["","January","February","March","April","May","June","July","August","September","October","November","December"]
    f["CDOW"] = lambda d: _DOWNAMES[datetime.date(_date(d).y,_date(d).m,_date(d).d).weekday()]
    f["CMONTH"] = lambda d: _MONNAMES[_date(d).m]
    def array(*dims):
        n = int(_num(dims[0])) if dims else 0
        return ClipArray([NIL]*n)
    f["ARRAY"] = array
    def aadd(arr, *vals):
        for v in vals: arr.items.append(v)
        return arr
    f["AADD"] = aadd
    def asize(arr, n):
        n = int(_num(n))
        while len(arr.items) < n: arr.items.append(NIL)
        arr.items = arr.items[:n]; return arr
    f["ASIZE"] = asize
    def adel(arr, i):
        i = int(_num(i))-1
        if 0 <= i < len(arr.items): arr.items.pop(i)
        return arr
    f["ADEL"] = adel
    def ains(arr, i):
        i = max(0, int(_num(i))-1); arr.items.insert(i, NIL); return arr
    f["AINS"] = ains
    f["ASCAN"] = lambda arr, v, start=1: next((i+1 for i in range(int(_num(start))-1, len(arr.items)) if arr.items[i]==v), 0)
    def asort(arr, start=1, n=None):
        start = int(_num(start)) - 1
        seg = arr.items[start:] if n is None else arr.items[start:start+int(_num(n))]
        seg.sort(); arr.items[start:start+len(seg)] = seg; return arr
    f["ASORT"] = asort
    def acopy(src, dst):
        dst.items = list(src.items); return dst
    f["ACOPY"] = acopy
    f["EVAL"] = lambda block, *a: interp.call_codeblock(block, list(a))
    def aeval(arr, block):
        for i, v in enumerate(arr.items):
            r = interp.call_codeblock(block, [v, i+1])
            arr.items[i] = r if r is not NIL else v
        return arr
    f["AEVAL"] = aeval
    f["RECNO"] = lambda: interp.db.get_current().recno
    f["RECCOUNT"] = lambda: interp.db.get_current().reccount()
    f["EOF"] = lambda: interp.db.get_current().eof()
    f["BOF"] = lambda: interp.db.get_current().bof()
    f["FOUND"] = lambda: interp.last_found
    f["FIELDCOUNT"] = lambda: len(interp.db.get_current().fields)
    f["FCOUNT"] = f["FIELDCOUNT"]
    def fieldname(n):
        wa = interp.db.get_current()
        i = int(_num(n)) - 1
        if i < 0 or i >= len(wa.fields): return ""
        return wa.fields[i][0]
    f["FIELDNAME"] = fieldname
    f["QOUT"] = lambda *a: interp.tui_print(*a, newline=True)
    f["QQOUT"] = lambda *a: interp.tui_print(*a, newline=False)
    def inkey(timeout=0):
        interp.tui.show_cursor()
        k = interp.tui.wait_key()
        interp.tui.hide_cursor()
        val = 0
        if isinstance(k, int): val = k
        elif len(k) == 1: val = ord(k[0])
        elif k == "ENTER": val = 13
        elif k == "ESC": val = 27
        elif k == "UP": val = 5
        elif k == "DOWN": val = 24
        elif k == "LEFT": val = 19
        elif k == "RIGHT": val = 4
        interp.last_inkey_val = val
        return val
    f["INKEY"] = inkey

    # ---- PATCH-v1: extra functions ----
    f["EMPTY"] = lambda v: v is NIL or v == "" or v == 0 or v is False or v == "        "
    f["ISDIGIT"] = lambda s: bool(_str(s)) and all(c.isdigit() for c in _str(s))
    f["ISALPHA"] = lambda s: bool(_str(s)) and all(c.isalpha() for c in _str(s))
    f["ISLOWER"] = lambda s: _str(s) == _str(s).lower() and _str(s) != _str(s).upper()
    f["ISUPPER"] = lambda s: _str(s) == _str(s).upper() and _str(s) != _str(s).lower()
    f["UPPER"] = lambda s: _str(s).upper()
    f["LOWER"] = lambda s: _str(s).lower()
    def vartype(v):
        if v is NIL: return "U"
        if isinstance(v, bool): return "L"
        if isinstance(v, (int, float)): return "N"
        if isinstance(v, ClipDate): return "D"
        if isinstance(v, ClipArray): return "A"
        if isinstance(v, CodeBlockVal): return "B"
        if isinstance(v, str): return "C"
        return "U"
    f["VARTYPE"] = vartype
    f["TYPE"] = lambda s, v=None: vartype(s)
    f["LASTKEY"] = lambda: getattr(interp, "last_inkey_val", 0)
    f["NUMTOWORD"] = lambda n: _num_to_word(int(_num(n)))
    f["TONE"] = lambda *a: sys.stdout.write("\a") or sys.stdout.flush()
    f["ALIAS"] = lambda: interp.db.current or ""
    f["SELECT"] = lambda: interp.db.current or ""
    f["DBF"] = lambda: interp.db.get_current().table if interp.db.current else ""
    f["DELETE"] = lambda: interp.db.get_current().eof  # dummy, keyword used elsewhere
    f["FERROR"] = lambda: 0
    # File I/O
    def fcreate(path, attr=0):
        try:
            fh = open(_str(path), "wb")
            interp._fhandles[getattr(interp, "_fnext", 1)] = fh
            h = getattr(interp, "_fnext", 1); interp._fnext = h + 1
            return h
        except Exception: return -1
    def fopen(path, mode=0):
        try:
            fh = open(_str(path), "rb")
            interp._fhandles[getattr(interp, "_fnext", 1)] = fh
            h = getattr(interp, "_fnext", 1); interp._fnext = h + 1
            return h
        except Exception: return -1
    def fread(h, n=1024):
        fh = interp._fhandles.get(int(_num(h)))
        if not fh: return ""
        try: return fh.read(int(_num(n))).decode("utf-8", errors="replace")
        except Exception: return ""
    def fwrite(h, data):
        fh = interp._fhandles.get(int(_num(h)))
        if not fh: return 0
        b = _str(data).encode("utf-8")
        fh.write(b); return len(b)
    def fclose(h):
        fh = interp._fhandles.pop(int(_num(h)), None)
        if fh: fh.close(); return 0
        return -1
    def fseek(h, offset, origin=0):
        fh = interp._fhandles.get(int(_num(h)))
        if not fh: return -1
        fh.seek(int(_num(offset)), int(_num(origin))); return 0
    def ferase(path):
        try: os.remove(_str(path)); return 0
        except Exception: return -1
    def frename(a, b):
        try: os.rename(_str(a), _str(b)); return 0
        except Exception: return -1
    f["FCREATE"] = fcreate
    f["FOPEN"] = fopen
    f["FREAD"] = fread
    f["FWRITE"] = fwrite
    f["FCLOSE"] = fclose
    f["FSEEK"] = fseek
    f["FERASE"] = ferase
    f["FRENAME"] = frename
    # directory
    def directory(pattern="*.*"):
        import glob
        return ClipArray([os.path.basename(p) for p in glob.glob(_str(pattern))])
    f["DIRECTORY"] = directory

    return f

# ============================================================
# Interpreter
# ============================================================
class ReturnSignal(Exception):
    def __init__(self, value): self.value = value
class ExitSignal(Exception): pass
class LoopSignal(Exception): pass

class Interpreter:
    def __init__(self, use_tui=True):
        self.globals = {}
        self.statics = {}
        self.db = DatabaseManager()
        self.settings = {
            "EXACT": False, "DELETED": False, "CENTURY": True,
            "DATE": "AMERICAN", "DECIMALS": 2, "TALK": False,
            "SAFETY": True, "COLOR": "W/N",
        }
        self.functions = make_functions(self)
        self.programs = {}
        self.current_env = None
        self.last_found = False
        self.use_tui = use_tui
        self._fhandles = {}
        self._fnext = 1
        self.last_inkey_val = 0
        self._saved_screen = None
        self.tui = TUI() if use_tui else None
        # track pending GETs
        self._pending_gets = []

    def cleanup(self):
        if self.tui: self.tui.restore()

    # ---- entry ----
    def run_file(self, path, script=None):
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        from_pp = self.preprocess(src, path)
        toks = tokenize(from_pp)
        p = Parser(toks)
        prog = p.parse_program()
        return self.run_program(prog, script)

    def preprocess(self, src, base_path):
        """PATCH-v1: full #command/#translate support."""
        lines = src.split("\n")
        macros = {}
        includes_done = set()
        commands = []  # list of (pattern_tokens, replacement)
        out = []
        i = 0
        def expand_directive(m, s, kind):
            # m: matched <...>; replacement uses \\1..\\9
            patt = m.group(1) if m.lastindex else ""
            repl = m.group(2) if (m.lastindex or 0) >= 2 else ""
            if kind == "define": macros[patt] = repl; return
            tokens = patt.split()
            slot = 1
            regex_parts = ["^"]
            for tok in tokens:
                if tok.startswith("<") and tok.endswith(">"):
                    regex_parts.append("(\\S+)")
                    slot += 1
                else:
                    regex_parts.append(re.escape(tok) + r"\\s+")
            if regex_parts[-1].endswith(r"\\s+"):
                regex_parts[-1] = regex_parts[-1][:-3]
            regex_parts.append("$")
            pattern = "".join(regex_parts)
            # convert replacement <n> to \g<n>
            repl2 = re.sub(r"<(\\d+)>", lambda mm: "\\g<" + mm.group(1) + ">", repl)
            commands.append((re.compile(pattern, re.IGNORECASE), repl2))
        while i < len(lines):
            raw = lines[i]
            stripped = raw.strip()
            # include
            if stripped.lower().startswith("#include"):
                m = re.match(r'#include\s+"([^"]+)"', stripped, re.IGNORECASE)
                if m:
                    inc_path = os.path.join(os.path.dirname(base_path), m.group(1))
                    if inc_path not in includes_done and os.path.exists(inc_path):
                        includes_done.add(inc_path)
                        with open(inc_path, "r", encoding="utf-8") as f:
                            out.extend(self.preprocess(f.read(), inc_path).split("\n"))
                i += 1; continue
            # define
            if stripped.lower().startswith("#define"):
                m = re.match(r'#define\s+(\\w+)\\s+(.*)', stripped, re.IGNORECASE)
                if m: macros[m.group(1)] = m.group(2)
                i += 1; continue
            if stripped.lower().startswith("#undef"):
                m = re.match(r'#undef\s+(\\w+)', stripped, re.IGNORECASE)
                if m and m.group(1) in macros: del macros[m.group(1)]
                i += 1; continue
            # command / translate
            if stripped.lower().startswith("#command") or stripped.lower().startswith("#translate"):
                m = re.match(r'#(?:command|translate)\s+(.+?)\s*=>\s*(.*)', stripped, re.IGNORECASE)
                if m:
                    patt, repl = m.group(1).strip(), m.group(2).strip()
                    tokens = patt.split()
                    regex_parts = ["^"]
                    for tok in tokens:
                        if tok.startswith("<") and tok.endswith(">"):
                            regex_parts.append("(\\S+)")
                        else:
                            regex_parts.append(re.escape(tok) + r"\\s+")
                    if len(regex_parts) > 1 and regex_parts[-1].endswith(r"\\s+"):
                        regex_parts[-1] = regex_parts[-1][:-3]
                    regex_parts.append("$")
                    pattern = "".join(regex_parts)
                    # numbered replacements: <1> .. or \
                    repl2 = repl
                    for k in range(9, 0, -1):
                        repl2 = repl2.replace(f"<{k}>", f"\\g<{k}>")
                    commands.append((re.compile(pattern, re.IGNORECASE), repl2))
                i += 1; continue
            # ifdef / ifndef
            if stripped.lower().startswith("#ifdef"):
                m = re.match(r'#ifdef\s+(\\w+)', stripped, re.IGNORECASE)
                if m and m.group(1) not in macros:
                    depth = 1; i += 1
                    while i < len(lines) and depth > 0:
                        s2 = lines[i].strip()
                        if s2.lower().startswith(("#ifdef","#ifndef")): depth += 1
                        if s2.lower().startswith("#endif"): depth -= 1
                        i += 1
                    continue
                i += 1; continue
            if stripped.lower().startswith("#ifndef"):
                m = re.match(r'#ifndef\s+(\\w+)', stripped, re.IGNORECASE)
                if m and m.group(1) in macros:
                    depth = 1; i += 1
                    while i < len(lines) and depth > 0:
                        s2 = lines[i].strip()
                        if s2.lower().startswith(("#ifdef","#ifndef")): depth += 1
                        if s2.lower().startswith("#endif"): depth -= 1
                        i += 1
                    continue
                i += 1; continue
            if stripped.lower().startswith("#endif"):
                i += 1; continue
            out.append(raw); i += 1
        text = "\n".join(out)
        # apply #command translations line by line
        if commands:
            new_lines = []
            for ln in text.split("\n"):
                s = ln
                for rx, repl in commands:
                    s2 = rx.sub(repl, s)
                    if s2 != s:
                        s = s2
                new_lines.append(s)
            text = "\n".join(new_lines)
        for k, v in macros.items():
            text = re.sub(r"\\b" + re.escape(k) + r"\\b", v, text)
        return text

    def run_program(self, prog, script=None):
        env = Scope(kind="MAIN")
        self.current_env = env
        for stmt in prog.body:
            if isinstance(stmt, VarDecl) and stmt.kind == "STATIC":
                self.exec(stmt, env)
        for stmt in prog.body:
            if isinstance(stmt, FuncDef):
                self.programs[stmt.name.upper()] = stmt
        # if no Main procedure, run top-level statements
        if "MAIN" in self.programs:
            try:
                self.call_procedure(self.programs["MAIN"], [])
            except ReturnSignal:
                pass
        else:
            try:
                for stmt in prog.body:
                    if isinstance(stmt, FuncDef): continue
                    self.exec(stmt, env)
            except ReturnSignal:
                pass
        return NIL

    # ---- variable resolution ----
    def get_var(self, name):
        key = name.upper()
        s = self.current_env
        while s:
            if key in s.vars: return s.vars[key]
            s = s.parent
        if key in self.globals: return self.globals[key]
        if key in self.statics: return self.statics[key]
        raise RuntimeErr(f"Variable not found: {name}")

    def set_var(self, name, value):
        key = name.upper()
        s = self.current_env
        while s:
            if key in s.vars: s.vars[key] = value; return
            s = s.parent
        if key in self.globals: self.globals[key] = value; return
        if key in self.statics: self.statics[key] = value; return
        self.current_env.vars[key] = value

    # ---- statement exec ----
    def exec(self, node, env):
        prev = self.current_env
        self.current_env = env
        try:
            return self._exec(node, env)
        finally:
            self.current_env = prev

    def _exec(self, node, env):
        if isinstance(node, VarDecl):
            for name, init in node.names:
                val = self.eval(init, env) if init else NIL
                if node.kind == "LOCAL":
                    env.vars[name.upper()] = val
                elif node.kind == "PRIVATE":
                    if not self._defined_in_chain(name):
                        env.vars[name.upper()] = val
                elif node.kind == "PUBLIC":
                    self.globals[name.upper()] = val
                elif node.kind == "STATIC":
                    if name.upper() not in self.statics:
                        self.statics[name.upper()] = val
            return NIL
        if isinstance(node, Assign):
            val = self.eval(node.expr, env)
            self._assign(node.target, val, env)
            return NIL
        if isinstance(node, ExprStmt):
            self.eval(node.expr, env); return NIL
        if isinstance(node, Print):
            parts = [self._display(self.eval(e, env)) for e in node.exprs]
            self.tui_print(*parts, newline=node.newline)
            return NIL
        if isinstance(node, If):
            if self._truthy(self.eval(node.cond, env)):
                for s in node.then_body: self.exec(s, env)
            else:
                for s in node.else_body: self.exec(s, env)
            return NIL
        if isinstance(node, DoCase):
            for cond, body in node.cases:
                if self._truthy(self.eval(cond, env)):
                    for s in body: self.exec(s, env)
                    break
            else:
                for s in node.otherwise: self.exec(s, env)
            return NIL
        if isinstance(node, For):
            start = self.eval(node.start, env)
            end = self.eval(node.end, env)
            step = self.eval(node.step, env) if node.step else 1
            i = start
            while (step > 0 and i <= end) or (step < 0 and i >= end):
                self.set_var(node.var, i)
                try:
                    for s in node.body: self.exec(s, env)
                except ExitSignal: break
                except LoopSignal: pass
                i = self.get_var(node.var) + step
                self.set_var(node.var, i)
            return NIL
        if isinstance(node, DoWhile):
            while self._truthy(self.eval(node.cond, env)):
                try:
                    for s in node.body: self.exec(s, env)
                except ExitSignal: break
                except LoopSignal: continue
            return NIL
        if isinstance(node, Exit): raise ExitSignal()
        if isinstance(node, Loop): raise LoopSignal()
        if isinstance(node, Return): raise ReturnSignal(self.eval(node.expr, env) if node.expr else NIL)

        if isinstance(node, Accept):
            prompt = self._display(self.eval(node.prompt, env)) if node.prompt else ""
            line = self._input_line(prompt)
            self.set_var(node.target, line)
            return NIL
        if isinstance(node, InputStmt):
            prompt = self._display(self.eval(node.prompt, env)) if node.prompt else ""
            line = self._input_line(prompt).strip()
            if not line:
                self.set_var(node.target, NIL)
            else:
                try: self.set_var(node.target, int(line))
                except ValueError:
                    try: self.set_var(node.target, float(line))
                    except ValueError: self.set_var(node.target, line)
            return NIL
        if isinstance(node, Wait):
            prompt = self._display(self.eval(node.prompt, env)) if node.prompt else ""
            if prompt:
                self.tui_print(prompt, newline=False)
            if self.tui:
                self.tui.show_cursor()
                self.tui.wait_key()
                self.tui.hide_cursor()
            return NIL
        if isinstance(node, Clear):
            if self.tui: self.tui.clear()
            return NIL
        if isinstance(node, SetCmd):
            self._apply_set(node); return NIL
        if isinstance(node, ColorTo):
            self._apply_color(node.spec); return NIL

        # screen
        if isinstance(node, AtSay):
            row = int(_num(self.eval(node.row, env)))
            col = int(_num(self.eval(node.col, env)))
            text = self._display(self.eval(node.expr, env))
            if self.tui: self.tui.put(row, col, text)
            else: print(text)
            return NIL
        if isinstance(node, AtGet):
            row = int(_num(self.eval(node.row, env)))
            col = int(_num(self.eval(node.col, env)))
            self._pending_gets.append((row, col, node.target, node.picture))
            # display current value
            try:
                cur = self.get_var(node.target)
            except RuntimeErr:
                cur = ""
            if self.tui:
                self.tui.put(row, col, self._display(cur))
                # draw underscores based on picture length or current length
                plen = len(node.picture) if node.picture else max(10, len(self._display(cur)))
                self.tui.put(row, col, self._display(cur).ljust(plen)[:plen])
            return NIL
        if isinstance(node, Read):
            self._do_read()
            return NIL
        if isinstance(node, DispBox):
            if self.tui:
                top = int(_num(self.eval(node.top, env)))
                left = int(_num(self.eval(node.left, env)))
                bottom = int(_num(self.eval(node.bottom, env)))
                right = int(_num(self.eval(node.right, env)))
                double = (node.frame is None) or (isinstance(node.frame, str) and "DOUBLE" in node.frame.upper())
                self.tui.box(top, left, bottom, right, double=double)
            return NIL
        if isinstance(node, Scroll):
            if self.tui:
                top = int(_num(self.eval(node.top, env)))
                left = int(_num(self.eval(node.left, env)))
                bottom = int(_num(self.eval(node.bottom, env)))
                right = int(_num(self.eval(node.right, env)))
                count = int(_num(self.eval(node.count, env))) if node.count else -1
                self.tui.scroll(top, left, bottom, right, count)
            return NIL
        if isinstance(node, Inkey):
            if self.tui:
                self.tui.show_cursor()
                k = self.tui.wait_key()
                self.tui.hide_cursor()
                self.last_inkey = k
            return NIL

        # database
        if isinstance(node, DbUse):
            name = self._display(self.eval(node.name, env)) if node.name else ""
            if not name:
                if self.db.current:
                    self.db.areas.pop(self.db.current, None)
                    self.db.current = None
                return NIL
            alias = self._display(self.eval(node.alias, env)) if node.alias else None
            wa = self.db.open(name, alias, node.new)
            wa.deleted_filter = self.settings["DELETED"]
            return NIL
        if isinstance(node, DbSelect):
            self.db.select(self.eval(node.arg, env)); return NIL
        if isinstance(node, DbClose):
            self.db.close(node.what); return NIL
        if isinstance(node, DbGo):
            wa = self.db.get_current()
            if node.mode == "TOP": wa.top()
            elif node.mode == "BOTTOM": wa.bottom()
            else: wa.recno = int(_num(self.eval(node.target, env)))
            return NIL
        if isinstance(node, DbSkip):
            self.db.get_current().skip(int(_num(self.eval(node.amount, env)))); return NIL
        if isinstance(node, DbAppendBlank):
            self.db.get_current().append_blank(); return NIL
        if isinstance(node, DbAppend):
            self.db.get_current().append_blank(); return NIL
        if isinstance(node, DbReplace):
            wa = self.db.get_current()
            if node.scope == "ALL":
                ids = wa._row_ids()
                cur = wa.recno
                for i in ids:
                    wa.recno = i
                    for field, expr in node.assigns:
                        wa.set_field(field.name, self.eval(expr, env))
                wa.recno = cur
            elif node.scope == "REST":
                ids = [i for i in wa._row_ids() if i >= wa.recno]
                cur = wa.recno
                for i in ids:
                    wa.recno = i
                    for field, expr in node.assigns:
                        wa.set_field(field.name, self.eval(expr, env))
                wa.recno = cur
            else:
                for field, expr in node.assigns:
                    wa.set_field(field.name, self.eval(expr, env))
            return NIL
        if isinstance(node, DbDelete):
            wa = self.db.get_current()
            if node.scope == "ALL":
                for i in wa._row_ids(): wa.recno = i; wa.delete()
            elif node.scope == "REST":
                for i in [i for i in wa._row_ids() if i >= wa.recno]:
                    wa.recno = i; wa.delete()
            else: wa.delete()
            return NIL
        if isinstance(node, DbRecall):
            wa = self.db.get_current()
            if node.scope == "ALL":
                for i in wa._row_ids(): wa.recno = i; wa.recall()
            elif node.scope == "REST":
                for i in [i for i in wa._row_ids() if i >= wa.recno]:
                    wa.recno = i; wa.recall()
            else: wa.recall()
            return NIL
        if isinstance(node, DbPack):
            self.db.get_current().pack(); return NIL
        if isinstance(node, DbZap):
            self.db.get_current().zap(); return NIL
        if isinstance(node, DbSeek):
            wa = self.db.get_current()
            self.last_found = wa.seek(self.eval(node.expr, env), exact=self.settings["EXACT"])
            return NIL
        if isinstance(node, DbLocate):
            wa = self.db.get_current()
            cond = node.cond
            wa._locate_cond = (lambda: self._truthy(self.eval(cond, env)))
            self.last_found = wa.locate(wa._locate_cond)
            return NIL
        if isinstance(node, DbIndex):
            wa = self.db.get_current()
            tag = node.tag.upper()
            if tag == "DEFAULT":
                if isinstance(node.expr, FieldRef): tag = node.expr.name.upper()
                elif isinstance(node.expr, VarRef): tag = node.expr.name.upper()
                else: raise RuntimeErr("INDEX ON requires simple field name")
            if tag not in [f[0].upper() for f in wa.fields]:
                raise RuntimeErr(f"INDEX field {tag} not found")
            wa.order_tag = tag
            return NIL
        if isinstance(node, DbSetOrder):
            wa = self.db.get_current()
            tag = self._display(self.eval(node.tag, env)).upper()
            wa.order_tag = None if tag in ("", "0") else tag
            return NIL
        if isinstance(node, DbCreateTable):
            fields = []
            for spec in node.fields:
                fields.append(spec)
            name = node.name.upper()
            self.db.create_table(name, fields)
            return NIL


        # ---- PATCH-v1: extended statement handlers ----
        if isinstance(node, DbDropTable):
            # PATCH-v4: tolerate missing tables
            name = node.name
            if not isinstance(name, str):
                name = _str(self.eval(name, env))
            self.db.drop_table(name, ignore_missing=True)
            return NIL
        if isinstance(node, DbListStructure):
            wa = self.db.get_current()
            for i, (fn, ft) in enumerate(wa.fields, 1):
                self.tui_print(f"{i:3d}  {fn:<12} {ft}")
            return NIL
        if isinstance(node, DbCopyTo):
            self.db.copy_to(node.name, node.scope, node.delimiter)
            return NIL
        if isinstance(node, DbAppendFrom):
            self.db.append_from(node.name, node.delimiter)
            return NIL
        if isinstance(node, DbSetFilter):
            wa = self.db.get_current()
            cond = node.cond
            wa.filter_fn = (lambda: self._truthy(self.eval(cond, env))) if cond is not None else None
            return NIL
        if isinstance(node, DbSetRelation):
            wa = self.db.get_current()
            target = self.db.areas.get(node.target_alias.upper())
            if not target: raise RuntimeErr(f"Unknown alias {node.target_alias}")
            wa.relation = (node.target_alias.upper(), node.expr)
            return NIL
        if isinstance(node, DbSetRelationOff):
            self.db.get_current().relation = None
            return NIL
        if isinstance(node, DbContinue):
            wa = self.db.get_current()
            if not hasattr(wa, "_locate_cond") or wa._locate_cond is None:
                raise RuntimeErr("CONTINUE without LOCATE")
            ids = [i for i in wa._row_ids() if i > wa.recno]
            for i in ids:
                wa.recno = i
                if wa._locate_cond():
                    self.last_found = True
                    return NIL
            self.last_found = False
            return NIL
        if isinstance(node, DbSum):
            wa = self.db.get_current()
            totals = {f: 0 for f in node.fields}
            for i in wa._row_ids():
                wa.recno = i
                for f in node.fields:
                    totals[f] = totals[f] + _num(wa.field(f))
            if node.to:
                for f, v in totals.items():
                    self.set_var(node.to, v) if len(totals) == 1 else self.set_var(node.to + "_" + f, v)
            else:
                for f, v in totals.items():
                    self.tui_print(f"{f}: {v}")
            return NIL
        if isinstance(node, DbAverage):
            wa = self.db.get_current()
            totals = {f: 0 for f in node.fields}
            n = 0
            for i in wa._row_ids():
                wa.recno = i; n += 1
                for f in node.fields:
                    totals[f] = totals[f] + _num(wa.field(f))
            for f in node.fields:
                avg = (totals[f] / n) if n else 0
                if node.to: self.set_var(node.to, avg)
                else: self.tui_print(f"{f}: {avg}")
            return NIL
        if isinstance(node, DbCount):
            wa = self.db.get_current()
            n = len(wa._row_ids())
            if node.to: self.set_var(node.to, n)
            else: self.tui_print(f"Count: {n}")
            return NIL
        if isinstance(node, DbTotal):
            # simplified: writes a new table TOTALS with grouped sums
            wa = self.db.get_current()
            key = node.key_field.upper()
            groups = {}
            for i in wa._row_ids():
                wa.recno = i
                k = _str(wa.field(key))
                if k not in groups: groups[k] = {f: 0 for f in node.fields}
                for f in node.fields:
                    groups[k][f] = groups[k][f] + _num(wa.field(f))
            out = node.to.upper()
            spec = [(node.key_field, "C", 40, 0)] + [(f, "N", 12, 2) for f in node.fields]
            self.db.drop_table(out, ignore_missing=True)
            self.db.create_table(out, spec)
            conn = self.db.conn
            for k, sums in groups.items():
                cur = conn.execute(f"SELECT IFNULL(MAX(_recno),0)+1 FROM {out}")
                newid = cur.fetchone()[0]
                cols = ", ".join([key] + node.fields)
                ph = ", ".join("?" for _ in range(1+len(node.fields)))
                conn.execute(f"INSERT INTO {out} (_recno,_deleted,{cols}) VALUES (?,0,{ph})",
                             (newid, k, *[sums[f] for f in node.fields]))
            conn.commit()
            self.tui_print(f"TOTAL written to {out}")
            return NIL
        if isinstance(node, AtSayPicture):
            row = int(_num(self.eval(node.row, env)))
            col = int(_num(self.eval(node.col, env)))
            val = self.eval(node.expr, env)
            text = self._format_picture(val, node.picture)
            if self.tui: self.tui.put(row, col, text)
            else: print(text)
            return NIL
        if isinstance(node, SaveScreen):
            if self.tui: self._saved_screen = [row[:] for row in self.tui.buffer]
            return NIL
        if isinstance(node, RestoreScreen):
            if self.tui and hasattr(self, "_saved_screen"):
                self.tui.buffer = [row[:] for row in self._saved_screen]
                self.tui._redraw()
            return NIL
        raise RuntimeErr(f"Unsupported statement: {type(node).__name__}")

    # ---- TUI helpers ----
    def tui_print(self, *parts, newline=True):
        text = " ".join(str(p) for p in parts)
        if self.tui:
            # append at current row+1
            sys.stdout.write(text + ("\n" if newline else ""))
            sys.stdout.flush()
        else:
            print(text if newline else text, end="\n" if newline else "")

    def _input_line(self, prompt):
        if self.tui:
            # write prompt at bottom, read a line
            self.tui.show_cursor()
            sys.stdout.write(prompt); sys.stdout.flush()
            line = input()
            return line
        else:
            return input(prompt) if prompt else input()

    def _do_read(self):
        """Process all pending GETs."""
        for row, col, target, picture in self._pending_gets:
            try: cur = self.get_var(target)
            except RuntimeErr: cur = ""
            if self.tui:
                new = self.tui.read_field(row, col, self._display(cur),
                                          maxlen=(len(picture) if picture else None))
                self.set_var(target, new)
            else:
                line = input()
                self.set_var(target, line)
        self._pending_gets.clear()

    def _apply_color(self, spec):
        # map Clipper color spec to fg/bg; very simplified
        # spec looks like "W+/B" etc.
        if not self.tui: return
        parts = str(spec).split("/")
        fg = self._clipper_color(parts[0]) if parts else 7
        bg = self._clipper_color(parts[1]) if len(parts) > 1 else 0
        self.tui.set_color(fg, bg)

    def _clipper_color(self, code):
        m = {"N":0,"B":1,"G":2,"BG":3,"R":4,"RB":5,"GR":6,"W":7}
        code = code.upper().rstrip("+")
        return m.get(code, 7)

    # ---- expression eval ----
    def eval(self, node, env):
        if node is None: return NIL
        if isinstance(node, Literal): return node.value
        if isinstance(node, NilLit): return NIL
        if isinstance(node, BoolLit): return node.value
        if isinstance(node, VarRef):
            try:
                return self.get_var(node.name)
            except RuntimeErr:
                if self.db.current:
                    try:
                        return self.db.areas[self.db.current].field(node.name)
                    except RuntimeErr:
                        pass
                raise
        if isinstance(node, FieldRef):
            if node.alias:
                if node.alias.upper() not in self.db.areas:
                    raise RuntimeErr(f"Unknown alias {node.alias}")
                wa = self.db.areas[node.alias.upper()]
            else:
                wa = self.db.get_current()
            return wa.field(node.name)
        if isinstance(node, ArrayLit):
            return ClipArray([self.eval(x, env) for x in node.items])
        if isinstance(node, CodeBlock):
            return CodeBlockVal(node.params, node.body, env)
        if isinstance(node, Unary):
            v = self.eval(node.expr, env)
            if node.op == "-": return -_num(v)
            if node.op == "+": return _num(v)
            if node.op == ".NOT.": return not self._truthy(v)
        if isinstance(node, Binary):
            op = node.op
            if op in (".AND.","AND"):
                if not self._truthy(self.eval(node.left, env)): return False
                return self._truthy(self.eval(node.right, env))
            if op in (".OR.","OR"):
                if self._truthy(self.eval(node.left, env)): return True
                return self._truthy(self.eval(node.right, env))
            l = self.eval(node.left, env); r = self.eval(node.right, env)
            if op == "+":
                if isinstance(l, str) or isinstance(r, str): return _str(l) + _str(r)
                return _num(l) + _num(r)
            if op == "-": return _num(l) - _num(r)
            if op == "*": return _num(l) * _num(r)
            if op == "/":
                if _num(r) == 0: raise RuntimeErr("Division by zero")
                return _num(l) / _num(r)
            if op in ("^","**"): return _num(l) ** _num(r)
            if op == "%": return _num(l) % _num(r)
            if op == "=": return self._compare_equal(l, r)
            if op == "==": return _str(l) == _str(r)
            if op in ("<>","#","!="): return not self._compare_equal(l, r)
            if op == "<": return _str(l) < _str(r) if isinstance(l,str) or isinstance(r,str) else _num(l) < _num(r)
            if op == ">": return _str(l) > _str(r) if isinstance(l,str) or isinstance(r,str) else _num(l) > _num(r)
            if op == "<=": return not (self._compare_greater(l, r))
            if op == ">=": return not (self._compare_less(l, r))
            if op == "$": return _str(l) in _str(r)
        if isinstance(node, Call):
            return self.call_function(node.name, [self.eval(a, env) for a in node.args])
        if isinstance(node, Index):
            t = self.eval(node.target, env); i = self.eval(node.index, env)
            if isinstance(t, ClipArray): return t.get(int(_num(i)))
            raise RuntimeErr(f"Cannot index {type(t).__name__}")
        if isinstance(node, Macro):
            return self.get_var(_str(self.eval(node.expr, env)))
        raise RuntimeErr(f"Cannot evaluate {type(node).__name__}")

    def _assign(self, target, value, env):
        if isinstance(target, VarRef):
            self.set_var(target.name, value)
        elif isinstance(target, Index):
            arr = self.eval(target.target, env)
            idx = int(_num(self.eval(target.index, env)))
            arr.set(idx, value)
        elif isinstance(target, FieldRef):
            wa = self.db.areas[target.alias.upper()] if target.alias else self.db.get_current()
            wa.set_field(target.name, value)
        else:
            raise RuntimeErr("Invalid assignment target")

    def _defined_in_chain(self, name):
        key = name.upper()
        s = self.current_env
        while s:
            if key in s.vars: return True
            s = s.parent
        return key in self.globals or key in self.statics

    def _truthy(self, v):
        if isinstance(v, bool): return v
        if v is NIL: return False
        if isinstance(v, (int, float)): return v != 0
        if isinstance(v, str): return len(v) > 0
        return bool(v)

    def _display(self, v):
        if v is NIL: return ""
        if isinstance(v, bool): return ".T." if v else ".F."
        if isinstance(v, ClipDate): return f"{v.m:02d}/{v.d:02d}/{v.y:04d}"
        if isinstance(v, float):
            d = self.settings.get("DECIMALS", 2)
            return f"{v:.{d}f}"
        return str(v)

    def _compare_equal(self, l, r):
        if isinstance(l, str) and isinstance(r, str):
            if self.settings.get("EXACT"):
                return l.rstrip() == r.rstrip()
            return (l.rstrip() == r.rstrip()
                    or l.rstrip().startswith(r.rstrip())
                    or r.rstrip().startswith(l.rstrip()))
        if isinstance(l, (int, float)) and isinstance(r, (int, float)):
            return float(l) == float(r)
        return _str(l) == _str(r)

    def _compare_greater(self, l, r):
        if isinstance(l, str) or isinstance(r, str): return _str(l) > _str(r)
        return _num(l) > _num(r)

    def _compare_less(self, l, r):
        if isinstance(l, str) or isinstance(r, str): return _str(l) < _str(r)
        return _num(l) < _num(r)

    def _apply_set(self, node):
        name = node.name.upper()
        args = [self.eval(a, self.current_env) for a in node.args]
        vals = [_str(a).upper() for a in args]
        if name == "EXACT":
            self.settings["EXACT"] = bool(vals) and vals[0] == "ON"
        elif name == "DELETED":
            self.settings["DELETED"] = bool(vals) and vals[0] == "ON"
            for wa in self.db.areas.values(): wa.deleted_filter = self.settings["DELETED"]
        elif name == "CENTURY":
            self.settings["CENTURY"] = bool(vals) and vals[0] == "ON"
        elif name == "DATE":
            self.settings["DATE"] = vals[0] if vals else "AMERICAN"
        elif name == "DECIMALS":
            self.settings["DECIMALS"] = int(_num(args[0])) if args else 2
        elif name == "TALK":
            self.settings["TALK"] = bool(vals) and vals[0] == "ON"
        elif name == "DEFAULT":
            self.db.set_default(_str(args[0]) if args else "")
        elif name == "COLOR":
            self.settings["COLOR"] = vals[0] if vals else ""
            self._apply_color(self.settings["COLOR"])
        elif name == "ORDER":
            wa = self.db.get_current()
            wa.order_tag = None if (not vals or vals[0] in ("","0")) else vals[0]
        else:
            self.settings[name] = vals


    # ---- PATCH-v1: helpers ----
    def _format_picture(self, val, picture):
        if not picture:
            return self._display(val)
        pic = str(picture).lstrip("@")
        text = self._display(val)
        out = []
        for i, ch in enumerate(pic):
            c = text[i] if i < len(text) else ""
            if ch == "!":
                out.append(c.upper())
            elif ch == "9" or ch == "9":
                out.append(c if c.isdigit() else " ")
            elif ch in ("X","A"):
                out.append(c.upper() if ch == "A" else c)
            elif ch == "L":
                out.append("T" if self._truthy(val) else "F")
            else:
                out.append(ch)
        return "".join(out)

    def _resolve_related(self, wa, expr):
        """If wa has relation, move target to matching record."""
        if not getattr(wa, "relation", None): return
        target_alias, expr = wa.relation
        target = self.db.areas.get(target_alias)
        if not target: return
        key = self.eval(expr, self.current_env)
        # find first record whose first field equals key
        first_field = target.fields[0][0] if target.fields else None
        if not first_field: return
        cur = target.recno
        for i in target._row_ids():
            target.recno = i
            if _str(target.field(first_field)) == _str(key):
                return
        target.recno = cur

    def call_function(self, name, args):
        key = name.upper()
        if key in self.functions:
            try:
                return self.functions[key](*args)
            except TypeError as e:
                raise RuntimeErr(f"Bad arguments to {name}: {e}")
        if key in self.programs:
            return self.call_procedure(self.programs[key], args)
        raise RuntimeErr(f"Unknown function: {name}")

    def call_procedure(self, fdef, args):
        if len(args) != len(fdef.params):
            raise RuntimeErr(f"{fdef.name}: expected {len(fdef.params)} args, got {len(args)}")
        env = Scope(parent=None, kind="FUNC")
        for p, v in zip(fdef.params, args):
            env.vars[p.upper()] = v
        try:
            for s in fdef.body:
                self.exec(s, env)
        except ReturnSignal as r:
            return r.value
        return NIL

    def call_codeblock(self, block, args):
        env = Scope(parent=block.env, kind="BLOCK")
        for p, v in zip(block.params, args):
            env.vars[p.upper()] = v
        prev = self.current_env
        self.current_env = env
        try:
            return self.eval(block.body, env)
        finally:
            self.current_env = prev

# ============================================================
# CLI
# ============================================================
def main():
    ap = argparse.ArgumentParser(prog="miniclip")
    ap.add_argument("program", help=".PRG source file")
    ap.add_argument("--db", default="miniclip.db", help="SQLite database file")
    ap.add_argument("--no-tui", action="store_true", help="Disable TUI (plain I/O)")
    args = ap.parse_args()

    interp = Interpreter(use_tui=not args.no_tui)
    interp.db.set_default(args.db)
    try:
        interp.run_file(args.program)
    except MiniClipError as e:
        interp.cleanup()
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        pass
    finally:
        interp.cleanup()

if __name__ == "__main__":
    main()