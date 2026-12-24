"""Tokenizer and parser: xTalk text -> tuples (a small AST).

Expressions   ('str',s) ('num',s) ('var',name) ('const',name) ('call',name,args) ('bin',op,l,r)
              ('un',op,e) ('chunk',kind,a,b,inner) ('count',kind,e) ('prop',name) ('propkey',name,key) ('idx',base,keys)
Statements    see Parser.statement
"""
import re
from .values import XtError

CHUNKS = {'char': 'char', 'chars': 'char', 'character': 'char', 'characters': 'char',
          'byte': 'char', 'bytes': 'char', 'codepoint': 'char', 'codepoints': 'char',   # chars are code points here
          'word': 'word', 'words': 'word', 'item': 'item', 'items': 'item', 'line': 'line', 'lines': 'line'}
ORDINALS = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6, 'seventh': 7,
            'eighth': 8, 'ninth': 9, 'tenth': 10, 'last': -1, 'middle': 0, 'any': 0}
OBJTYPES = {'button', 'btn', 'field', 'fld', 'graphic', 'grc', 'image', 'img', 'group', 'grp', 'card', 'cd',
            'stack', 'background', 'bkgnd', 'bg', 'player', 'scrollbar', 'widget', 'control', 'audioclip',
            'videoclip', 'menu', 'sprite', 'window', 'wd'}     # this wd = this window = this stack (measured)
OBJPLURAL = {'buttons', 'fields', 'graphics', 'images', 'groups', 'cards', 'controls', 'players', 'stacks',
             'scrollbars', 'widgets', 'backgrounds'}
PREPS = {'to', 'in', 'of', 'with', 'into', 'from', 'by', 'at', 'for', 'after', 'before', 'as', 'on', 'without',
         'using', 'where', 'and', 'or', 'seconds', 'second', 'milliseconds', 'millisecond', 'ticks', 'tick'}
KNOWN_PROPS = {'width', 'height', 'left', 'right', 'top', 'bottom', 'loc', 'location', 'rect', 'name', 'id', 'label',
               'text', 'visible', 'style', 'topleft', 'bottomright', 'script', 'hilite', 'enabled', 'number',
               'foregroundcolor', 'backgroundcolor', 'selectedline', 'imagedata', 'rotation', 'opaque'}
PROP_ADJ = {'short', 'long', 'abbreviated', 'abbrev', 'effective', 'default', 'system', 'internet', 'detailed'}
CONSTANTS = {'empty', 'true', 'false', 'space', 'comma', 'return', 'cr', 'lf', 'quote', 'tab', 'pi',
             'colon', 'slash', 'backslash', 'null', 'zero', 'one', 'two', 'three', 'four',
             'five', 'six', 'seven', 'eight', 'nine', 'ten', 'formfeed', 'crlf', 'linefeed', 'eof',
             # the cursor names read as their cursor's number (ISSUES 0035, measured 22 Dec; done, down, left, right
             # and up, refused as names too, read as their own word: plain words here)
             'arrow', 'busy', 'clock', 'cross', 'end', 'endoffile', 'hand', 'help', 'ibeam', 'infinity', 'none',
             'plus', 'scrollbarfactor', 'watch'}
# `newline` is NOT a constant in LiveCode 9.6.3: it is a plain variable (unset, it reads "newline"). Measured 28 Nov.
# Names LiveCode 9.6.3 refuses as a variable: measured per place for every dictionary word and engine token
# (x1-19, ISSUES 0029/0031), generated into reserved_names.py. REFUSED_NAMES = the words refused everywhere,
# repeat variables included (the constants, plus words whose value is their own name).
from .reserved_names import LOCAL, DECLARE, REPEAT, TARGET, TARGET_MULDIV, TARGET_KEY, TARGET_CHUNK   # noqa: E402
REFUSED_NAMES = frozenset(REPEAT)
TOKEN = re.compile(r'''
    (?P<ws>[ \t\r]+)
  | (?P<cont>\\[ \t\r]*(?:(?:--|\#|//)[^\n]*|/\*[^\n]*?\*/[ \t\r]*)?\n)   # a comment may follow \ (measured)
  | (?P<block>/\*.*?\*/)
  | (?P<comment>(--|\#|//)[^\n]*)
  | (?P<nl>\n)
  | (?P<str>"[^"\n]*")
  | (?P<num>(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)
  | (?P<env>\$([A-Za-z_][A-Za-z0-9_]*|\d+|\#))      # $HOME, $1 (a command-line argument), $# (how many)
  | (?P<id>[A-Za-z_][A-Za-z0-9_']*(\.[A-Za-z0-9_]+)*)
  | (?P<op><=|>=|<>|&&|[&+\-*/^=<>(),\[\]])
  | (?P<other>.)
''', re.X | re.S)

def tokenize(text):
    toks, pos, line = [], 0, 1
    text = text.replace('\r\n', '\n')
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise XtError('line %d: unexpected character %r' % (line, text[pos]))
        k = m.lastgroup
        s = m.group(k)
        if k in ('cont', 'block'):
            line += s.count('\n')
        elif k == 'nl':
            toks.append(('nl', '\n', line))
            line += 1
        elif k == 'str':
            toks.append(('str', s[1:-1], line))
        elif k == 'other':
            toks.append(('op', s, line))
        elif k not in ('ws', 'comment'):
            toks.append((k, s, line))
        pos = m.end()
    toks.append(('nl', '\n', line))
    toks.append(('eof', '', line))
    return toks


class Parser:
    def __init__(self, text):
        self.t = tokenize(text)
        self.i = 0
        self.more_consts = []
        self.no_prop = 0

    # ---- token helpers
    def peek(self, o=0):
        return self.t[min(self.i + o, len(self.t) - 1)]

    def is_word(self, w, o=0):
        k, s, _ = self.peek(o)
        return k == 'id' and s.lower() == w

    def is_op(self, op, o=0):
        k, s, _ = self.peek(o)
        return k == 'op' and s == op

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def accept_word(self, *ws):
        for w in ws:
            if self.is_word(w):
                self.i += 1
                return w
        return None

    def expect_word(self, w):
        if not self.accept_word(w):
            self.err('expected "%s"' % w)

    def accept_op(self, op):
        if self.is_op(op):
            self.i += 1
            return True
        return False

    def expect_op(self, op):
        if not self.accept_op(op):
            self.err('expected "%s"' % op)

    def err(self, msg):
        k, s, line = self.peek()
        raise XtError('line %d: %s (at %r)' % (line, msg, s))

    def var_name(self, name, code, table):
        """a name about to become a variable: refused where LiveCode 9.6.3 refuses it (table from reserved_names,
        measured per place: x1-19); code = LiveCode's error number there, None = the table's own"""
        c = table.get(name.lower())
        if c is not None:
            what = 'a constant' if name.lower() in CONSTANTS else 'a LiveCode word'
            raise XtError('line %d: "%s" is %s and cannot name a variable here (LiveCode error %d)'
                          % (self.peek()[2], name, what, code or c))
        return name

    def var_target(self, e, table=TARGET, code=None):
        """the container of put/add/...: a bare reserved word there is refused, as LiveCode does"""
        t = e
        while t[0] == 'chunk':                 # item 1 of w: LiveCode refuses more words under a chunk (measured)
            t, table = t[4], TARGET_CHUNK
        if t[0] == 'idx':                      # w[1]: and more again as an array (measured: me, target, msg...)
            self.var_name(t[1], code, TARGET_KEY)
        elif t[0] in ('const', 'var'):
            self.var_name(t[1], code, table)
        return e

    def skip_nl(self):
        while self.peek()[0] == 'nl':
            self.i += 1

    def end_stmt(self):
        if self.peek()[0] not in ('nl', 'eof'):
            self.err('unexpected word')
        self.skip_nl()

    # ---- script
    def script(self):
        handlers, top, errors = {}, [], []
        self.sglobals, self.sg_of = [], {}    # script-level globals so far; each handler's list
        spans = {}                            # handler -> (its first token, the one after it, items of top above it)
        self.skip_nl()
        while self.peek()[0] != 'eof':
            start = self.i
            try:
                key = self.one_item(handlers, top)
                if key:
                    spans[key] = (start, self.i, len(top))
            except XtError as e:                  # a handler that doesn't parse costs that handler only
                errors.append(str(e))
                self.i = max(self.i, start + 1)
                while self.peek()[0] != 'eof' and not (self.peek()[0] == 'nl' and self.peek(1)[0] == 'id'
                                                       and self.peek(1)[1].lower() in ('on', 'command', 'function', 'private', 'getprop', 'setprop')):
                    self.i += 1
                self.skip_nl()
        if top:
            handlers['#top'] = top
        if errors:
            handlers['#errors'] = errors
        if self.sg_of:
            handlers['#sglobals'] = self.sg_of
        below = self.declared_below(top, spans)
        if below:
            handlers['#sbelow'] = below
        return handlers

    def declared_below(self, top, spans):
        """{handler: the script locals / constants declared below it that it names}: there they are variables of its
        own, not the script's (ISSUES 0037, measured 30 Nov and 22 Dec in 9.6.3 and OXT-Beyond)"""
        first = {}
        for k, st in enumerate(top):
            if st[0] in ('local', 'constant'):
                for n in st[1] if st[0] == 'local' else [st[1]]:
                    first.setdefault(n.lower(), k)
        out = {}
        for key, (a, b, above) in spans.items():
            late = {n for n, k in first.items() if k >= above}
            if late:
                named = {s.lower() for k, s, _ in self.t[a:b] if k == 'id'}
                if late & named and 'constant' not in named:
                    out[key] = frozenset(late & named)
        return out

    def one_item(self, handlers, top):
        if True:
            if self.is_word('script') and self.peek(1)[0] == 'str':
                while self.peek()[0] != 'nl':
                    self.i += 1
                self.skip_nl()
                return
            if self.is_word('global') or self.is_word('local') or self.is_word('constant'):
                st = self.statement()
                top.append(st)
                top.extend(self.more_consts)          # constant kA = 1, kB = 2 (measured: compiles)
                self.more_consts = []
                if st[0] == 'global':
                    self.sglobals.extend(n.lower() for n in st[1] if n.lower() not in self.sglobals)
                self.skip_nl()
                return
            private = self.accept_word('private')
            kind = (self.accept_word('on', 'command', 'function', 'getprop', 'setprop'))
            if not kind and not private:       # a line outside any handler: LiveCode ignores it (measured 25 Nov)
                while self.peek()[0] not in ('nl', 'eof'):
                    self.i += 1
                self.skip_nl()
                return
            if not kind:
                self.err('expected a handler (on, command, function)')
            name = self.next()[1]
            params, byref = [], []
            while self.peek()[0] != 'nl':
                k, s, _ = self.next()
                if k == 'op' and s == '@':
                    byref.append(len(params))        # the next name is passed by reference
                elif k == 'id':
                    params.append(self.var_name(s, 170, DECLARE))
            self.skip_nl()
            body = self.block(('end',))
            self.expect_word('end')
            self.next()                        # the handler name
            self.skip_nl()
            kind = 'function' if kind == 'function' else 'command'
            handlers[name.lower()] = (kind, name, params, body, byref)
            key = name.lower()
            if self.sglobals:                 # a script-level global reaches only the handlers below it (measured)
                self.sg_of[key] = tuple(self.sglobals)
            return key

    def block(self, stops):
        """statements until a line starting with one of the stop words"""
        out = []
        self.skip_nl()
        while not (self.peek()[0] == 'id' and self.peek()[1].lower() in stops) and self.peek()[0] != 'eof':
            out.append(self.statement())
            self.skip_nl()
        return out

    def statements(self, text_stmt=None):
        out = self.block(())
        return out

    # ---- statements
    def statement(self):
        k, s, line = self.peek()
        if k != 'id':
            self.err('expected a command')
        w = s.lower()
        m = getattr(self, 'st_' + w, None)
        if m and w not in ('end',):
            self.i += 1
            r = m()
            if w not in ('if', 'repeat', 'switch', 'try'):
                self.end_stmt()
            return r
        self.i += 1
        r = ('cmd', w, self.file_parts(w, self.cmd_parts()))
        self.end_stmt()
        return r

    def cmd_parts(self):
        """the rest of a line as words and expressions: used for the script's own commands and the
        engine's (go, send, show, lock...). ('w', word) or ('e', expr)"""
        parts = []
        if self.is_word('function') and self.i and str(self.peek(-1)[1]).lower() == 'dispatch':
            self.i += 1                # dispatch function (<expression>) to X: the word, not a call of "function"
            parts.append(('e', ('str', 'function')))
        while self.peek()[0] not in ('nl', 'eof') and not self.is_word('else'):
            k, s, _ = self.peek()
            if k == 'id' and s.lower() in PREPS:
                parts.append(('w', s.lower()))
                self.i += 1
            elif k == 'op' and s == ',':
                parts.append(('w', ','))
                self.i += 1
            elif self.starts_expr():
                parts.append(('e', self.expr()))
            else:
                parts.append(('w', s.lower()))
                self.i += 1
        return parts

    def one_stmt(self):
        """a single statement on the same line (after then / else)"""
        r = self.statement_noend()
        return r

    def statement_noend(self):
        k, s, line = self.peek()
        w = s.lower()
        m = getattr(self, 'st_' + w, None)
        if m and k == 'id':
            self.i += 1
            return m()
        self.i += 1
        return ('cmd', w, self.file_parts(w, self.cmd_parts()))

    # send "X ..." where X is one of these runs the text as a statement; any other X is a message with parameters
    SEND_STATEMENTS = frozenset("""add answer ask beep call cancel choose click close combine convert copy create cut delete
        disable dispatch divide do drag edit enable exit export filter find flush focus get global go grab hide hilite if import
        insert intersect launch load local lock mark move multiply open paste pass play pop post print push put quit read remove
        rename repeat replace request reset return revert rotate save select send set show sort split start stop subtract switch
        throw try type undo union unload unlock unmark visual wait write""".split())

    def send_parts(self, parts):
        """send "Name a, b" to X: a and b are worked out by the SENDER, with its own variables, when it sends (measured
        20 Dec in both engines: a menu's `send "Screens.Pick pItem" to me in 0 milliseconds`). Only for text written in
        the script; a message put together with & carries its values already. The parameters go between two marks"""
        if not parts or parts[0][0] != 'e' or parts[0][1][0] != 'str':
            return parts
        name, _, rest = parts[0][1][1].strip().partition(' ')
        if not rest.strip() or name.lower() in self.SEND_STATEMENTS or not name.replace('.', '').replace('_', '').isalnum():
            return parts
        rest = rest.strip()
        try:
            st = parse_statements('dispatch "x" to y with ' + rest)
            args = [p for p in st[0][2][4:] if p != ('w', ',')] if len(st) == 1 and st[0][0] == 'cmd' else []
        except XtError:
            args = []
        if not args or any(p[0] != 'e' for p in args):
            if len(rest.split()) != 1 or ',' in rest or '"' in rest:
                return parts
            args = [('e', ('str', rest))]      # send "arrowKey down", send "keyDown `": no value, so the word itself (measured 24 Dec)
        return [('e', ('str', name)), ('w', self.SEND_ARGS)] + args + [('w', self.SEND_END)] + parts[1:]

    SEND_ARGS, SEND_END = '#args', '#end'

    FILE_CMDS = ('open', 'close', 'write', 'read')
    FILE_WORDS = ('read', 'write', 'append', 'update', 'text', 'binary', 'until', 'eof')

    def file_parts(self, w, parts):
        """open / close / write / read with `file X` (x1-04, the xt3d bench's check log): the file's NAME goes to
        the command, not its contents (`file X` alone reads like URL "file:" & X). The name comes as a text
        starting with NUL + "file:" (or "binfile:"), and the mode words (for append, until EOF) as words."""
        if w == 'send':
            return self.send_parts(parts)
        def is_call(p):                    # open file (p & ".txt"): read as a call of a function `file`
            return p[0] == 'e' and p[1][0] == 'call' and p[1][1].lower() in ('file', 'binfile') and len(p[1][2]) == 1
        if w not in self.FILE_CMDS or not any(p[0] == 'e' and p[1][0] == 'url' or is_call(p) for p in parts):
            return parts
        out = []
        for p in parts:
            if is_call(p):
                p = ('e', ('url', p[1][1].lower(), p[1][2][0]))
            if p[0] == 'e' and p[1][0] == 'url' and p[1][1] in ('file', 'binfile'):
                p = ('e', ('bin', '&', ('str', '\x00%s:' % p[1][1]), p[1][2]))
            elif p[0] == 'e' and p[1][0] in ('var', 'const') and p[1][1].lower() in self.FILE_WORDS:   # eof is a constant (ISSUES 0031)
                p = ('w', p[1][1].lower())
            out.append(p)
        return out

    def list_expr(self):
        e = self.expr()
        if self.is_op(','):
            es = [e]
            while self.accept_op(','):
                es.append(self.expr())
            return ('join', es)
        return e

    def st_put(self):
        e = self.list_expr()
        for w in ('into', 'after', 'before'):
            if self.accept_word(w):
                if self.is_word('of') and self.peek(1)[0] not in ('nl', 'eof'):
                    self.i += 1      # put 1 before of item 2 of L: LiveCode skips the stray `of` (measured 28 Nov)
                return ('put', e, w, self.var_target(self.expr()))
        return ('print', e)

    def st_get(self):
        return ('put', self.expr(), 'into', ('var', 'it'))

    def st_add(self):
        e = self.expr()
        self.expect_word('to')
        return ('arith', 'add', e, self.var_target(self.expr()))

    def st_subtract(self):
        e = self.expr()
        self.expect_word('from')
        return ('arith', 'subtract', e, self.var_target(self.expr()))

    def st_multiply(self):
        t = self.var_target(self.expr(), TARGET_MULDIV)
        self.expect_word('by')
        return ('arith', 'multiply', self.expr(), t)

    def st_divide(self):
        t = self.var_target(self.expr(), TARGET_MULDIV)
        self.expect_word('by')
        return ('arith', 'divide', self.expr(), t)

    CREATE_TYPES = {'graphic': 'graphic', 'grc': 'graphic', 'button': 'button', 'btn': 'button', 'field': 'field',
                    'fld': 'field', 'image': 'image', 'img': 'image', 'scrollbar': 'scrollbar', 'scroll': 'scrollbar',
                    'group': 'group', 'grp': 'group', 'player': 'player', 'card': 'card', 'cd': 'card',
                    'stack': 'stack'}

    def st_create(self):
        """create [invisible] <type> [name] [in group ...] -> ('create', type, invisible, name, group)"""
        start = self.i
        invisible = bool(self.accept_word('invisible'))
        k, s, _ = self.peek()
        typ = self.CREATE_TYPES.get(s.lower()) if k == 'id' else None
        if typ is None and self.is_word('folder') and not invisible:
            self.i += 1                        # create folder <path>: the word, then the path
            return ('cmd', 'create', [('w', 'folder'), ('e', self.expr())])
        if typ is None:                        # create stack / alias...: a command for the host
            self.i = start
            return ('cmd', 'create', self.cmd_parts())
        self.i += 1
        name = group = None
        if self.peek()[0] not in ('nl', 'eof') and not self.is_word('in'):
            name = self.p_un()
        if self.accept_word('in'):
            group = self.p_un()
        return ('create', typ, invisible, name, group)

    def st_group(self):
        """group <object> and <object>...: the `and` joins the objects here (a comma is refused, measured 23 Dec)"""
        parts = []
        if self.peek()[0] not in ('nl', 'eof') and not self.is_word('else'):
            parts.append(('e', self.p_un()))
            while self.accept_word('and'):
                parts.append(('e', self.p_un()))
        return ('cmd', 'group', parts)

    def st_save(self):
        """save <stack> [as <path>]"""
        parts = [('e', self.p_un())]
        if self.accept_word('as'):
            parts += [('w', 'as'), ('e', self.expr())]
        return ('cmd', 'save', parts)

    def st_convert(self):
        """convert tD to dateItems / to short date and long time: the format stays words"""
        target = self.expr()
        parts = [('e', target)]
        if self.accept_word('from'):          # convert x from english date to short system date
            ws = []
            while self.peek()[0] not in ('nl', 'eof') and not self.is_word('to'):
                ws.append(self.next()[1])
            parts += [('w', 'from'), ('w', ' '.join(ws))]
        if self.accept_word('to'):
            parts.append(('w', 'to'))
            ws = []
            while self.peek()[0] not in ('nl', 'eof') and not self.is_word('else'):
                ws.append(self.next()[1])
            parts.append(('w', ' '.join(ws)))
        return ('cmd', 'convert', parts)

    def st_delete(self):
        if self.accept_word('variable', 'local', 'global'):    # delete local sA (measured: empties it)
            return ('delete', self.var_target(self.expr(), LOCAL, 78))
        t = self.expr()
        if t[0] == 'call' and t[1].lower() in ('file', 'binfile') and len(t[2]) == 1:     # delete file (a & "/b")
            t = ('url', t[1].lower(), t[2][0])
        if t[0] == 'var':              # delete it / delete tButton: the object its text names (measured 20 Dec)
            return ('cmd', 'delete', [('e', t)])
        return ('delete', t)

    def st_replace(self):
        a = self.expr()
        self.expect_word('with')
        b = self.expr()
        self.expect_word('in')
        return ('replace', a, b, self.expr())

    def st_set(self):
        self.accept_word('the')
        words = []
        while self.peek()[0] == 'id' and not self.is_word('of') and not self.is_word('to') and len(words) < 3 \
                and not (words and self.obj_no_of()):
            words.append(self.next()[1].lower())
        if not words:
            self.err('expected a property name')
        key = None
        if self.is_op('['):
            self.i += 1
            key = self.expr()
            self.expect_op(']')
        obj = None
        if self.accept_word('of'):
            self.accept_word('of')                       # LiveCode lets a doubled "of of" through
            obj = self.p_un()
        elif self.obj_no_of():                           # set the top field "P" to ...: "of" left out (measured)
            obj = self.p_un()
        self.expect_word('to')
        return ('setprop', ' '.join(words), obj, key, self.list_expr())

    DIALOG_ICONS = ('information', 'question', 'error', 'warning')
    DIALOG_KINDS = ('file', 'files', 'folder', 'folders', 'color', 'colour', 'printer', 'page', 'effect', 'record', 'password')

    def st_answer(self):
        return self.dialog('answer')

    def st_ask(self):
        return self.dialog('ask')

    def dialog(self, kind):
        """answer [icon] prompt [with b1 or b2 ...] [titled t] [as sheet];
        ask [icon] prompt [with default] [titled t]; answer file/folder ..., ask password/file ...
        -> ('dialog', kind, sub, icon, prompt, [buttons or default], title)"""
        sub = icon = ''
        if self.peek()[0] == 'id' and self.peek()[1].lower() in self.DIALOG_KINDS:
            sub = self.next()[1].lower()
            if sub == 'password':
                self.accept_word('clear')
        if self.peek()[0] == 'id' and self.peek()[1].lower() in self.DIALOG_ICONS \
                and self.peek(1)[0] not in ('nl', 'eof'):
            icon = self.next()[1].lower()
        prompt = ('str', '')
        if self.peek()[0] not in ('nl', 'eof') and not self.is_word('with') and not self.is_word('titled'):
            prompt = self.expr()
        extra = []
        title = ('str', '')
        while self.peek()[0] not in ('nl', 'eof'):
            if self.accept_word('with'):
                if sub in ('file', 'files', 'folder', 'folders', 'color', 'colour'):
                    self.accept_word('type', 'filter')       # answer file p with type "...": kept as a default
                if kind == 'answer' and not sub:
                    extra.append(self.p_and())
                    while self.accept_word('or'):
                        extra.append(self.p_and())
                else:
                    extra.append(self.expr())
            elif self.accept_word('titled'):
                title = self.expr()
            elif self.accept_word('as'):
                self.accept_word('sheet')
            else:
                self.i += 1                            # anything else on the line: not used here
        return ('dialog', kind, sub, icon, prompt, extra, title)

    def st_return(self):
        if self.peek()[0] in ('nl', 'eof'):
            return ('return', ('str', ''))
        e = self.list_expr()
        if self.accept_word('into'):            # return 5 into q: LiveCode returns 5, the "into q" does nothing (measured)
            self.expr()
        return ('return', e)

    def st_global(self):
        names = [self.var_name(self.next()[1], 148, DECLARE)]
        while self.accept_op(','):
            names.append(self.var_name(self.next()[1], 148, DECLARE))
        return ('global', names)

    def st_local(self):
        names, inits = [], []
        while True:
            names.append(self.var_name(self.next()[1], None, LOCAL))
            inits.append(self.expr() if self.accept_op('=') else None)
            if not self.accept_op(','):
                break
        return ('local', names, inits)

    def st_constant(self):
        name = self.var_name(self.next()[1], 219, DECLARE)
        self.expect_op('=')
        st = ('constant', name, self.expr())
        self.more_consts = []
        while self.is_op(','):                 # constant kA = 1, kB = 2: the rest go in after (script level)
            self.i += 1
            n2 = self.var_name(self.next()[1], 219, DECLARE)
            self.expect_op('=')
            self.more_consts.append(('constant', n2, self.expr()))
        return st

    def st_exit(self):
        w = self.next()[1].lower()
        if w == 'to':
            self.next()
        return ('exit', w)

    def st_next(self):
        self.expect_word('repeat')
        return ('next',)

    def st_pass(self):
        return ('pass', self.next()[1])

    def st_break(self):
        return ('break',)

    def st_throw(self):
        return ('throw', self.expr())

    def st_sort(self):
        kind = 'line'
        if self.peek()[0] == 'id' and self.peek()[1].lower() in CHUNKS:
            kind = CHUNKS[self.next()[1].lower()]
            self.accept_word('of')
        target = self.expr()
        desc, mode, by = False, 'text', None
        while True:
            if self.accept_word('descending'):
                desc = True
            elif self.accept_word('ascending'):
                desc = False
            elif self.accept_word('numeric'):
                mode = 'numeric'
            elif self.accept_word('text', 'international'):
                mode = 'text'
            elif self.accept_word('by'):
                by = self.expr()
            else:
                break
        return ('sort', kind, target, desc, mode, by)

    def st_if(self):
        cond = self.expr()
        self.accept_then()
        return self.if_rest(cond)

    def accept_then(self):
        """`then` ends the condition's line, or starts the next one (HyperCard style, measured 25 Nov:
        `if x is empty` / `then put 1 into y` / `else put 2 into y`)"""
        if self.accept_word('then'):
            return
        j = self.i
        while self.t[j][0] == 'nl':
            j += 1
        if j > self.i and self.t[j][0] == 'id' and self.t[j][1].lower() == 'then':
            self.i = j + 1

    def if_rest(self, cond):
        if self.peek()[0] == 'nl':                         # block form
            then = self.block(('else', 'end'))
            els = []
            if self.accept_word('else'):
                if self.is_word('if'):
                    self.i += 1
                    c2 = self.expr()
                    self.accept_then()
                    els = [self.if_rest(c2)]
                    return ('if', cond, then, els)
                if self.peek()[0] == 'nl':
                    els = self.block(('end',))
                else:                                   # `else stmt` on one line ends the if: no end if
                    return ('if', cond, then, [self.one_stmt()])
            self.expect_word('end')
            self.expect_word('if')
            return ('if', cond, then, els)
        then = [self.one_stmt()]                            # one-line form
        save = self.i
        self.skip_nl()
        if self.accept_word('else'):
            if self.peek()[0] == 'nl':
                els = self.block(('end',))
                self.expect_word('end')
                self.expect_word('if')
            else:
                els = [self.one_stmt()]
            return ('if', cond, then, els)
        self.i = save
        return ('if', cond, then, [])

    def st_repeat(self):
        kind, params = 'forever', None
        if self.accept_word('forever') or self.peek()[0] == 'nl':
            pass
        elif self.accept_word('while'):
            kind, params = 'while', self.expr()
        elif self.accept_word('until'):
            kind, params = 'until', self.expr()
        elif self.accept_word('with'):
            v = self.var_name(self.next()[1], 330, REPEAT)
            self.expect_op('=')
            a = self.expr()
            down = False
            if self.accept_word('down'):
                down = True
            self.expect_word('to')
            b = self.expr()
            step = None
            if self.accept_word('step'):
                step = self.expr()
            kind, params = 'with', (v, a, b, step, down)
        elif self.accept_word('for'):
            if self.accept_word('each'):
                ck = self.next()[1].lower()
                v = self.var_name(self.next()[1], 330, REPEAT)
                self.expect_word('in')
                kind, params = 'each', (ck, v, self.expr())
            else:
                kind, params = 'times', self.expr()
                self.accept_word('times')
        else:
            kind, params = 'times', self.expr()
            self.accept_word('times')
        body = self.block(('end',))
        self.expect_word('end')
        self.expect_word('repeat')
        return ('repeat', kind, params, body)

    def st_switch(self):
        subject = None if self.peek()[0] == 'nl' else self.expr()
        self.skip_nl()
        cases, default, dpos = [], None, 0
        while self.is_word('case') or self.is_word('default'):
            if self.accept_word('case'):
                vals = [self.expr()]
                while self.accept_op(','):
                    vals.append(self.expr())
                cases.append((vals, self.block(('case', 'default', 'end'))))
            else:
                self.i += 1
                dpos = len(cases)                  # where the default sits: cases fall through into it
                default = self.block(('case', 'default', 'end'))
        self.expect_word('end')
        self.expect_word('switch')
        return ('switch', subject, cases, default, dpos)

    def st_try(self):
        body = self.block(('catch', 'finally', 'end'))
        var, catch, fin = None, [], []
        if self.accept_word('catch'):
            var = self.next()[1]
            catch = self.block(('finally', 'end'))
        if self.accept_word('finally'):
            fin = self.block(('end',))
        self.expect_word('end')
        self.expect_word('try')
        return ('try', body, var, catch, fin)

    # ---- expressions (precedence, lowest first)
    def expr(self):
        return self.p_or()

    def p_or(self):
        l = self.p_and()
        while self.accept_word('or'):
            l = ('bin', 'or', l, self.p_and())
        return l

    def p_and(self):
        l = self.p_bitor()
        while self.accept_word('and'):
            l = ('bin', 'and', l, self.p_bitor())
        return l

    # bitAnd binds tighter than bitXor, bitXor than bitOr; all looser than = and tighter than and (measured 26 Nov)
    def p_bitor(self):
        l = self.p_bitxor()
        while self.accept_word('bitor'):
            l = ('bin', 'bitor', l, self.p_bitxor())
        return l

    def p_bitxor(self):
        l = self.p_bitand()
        while self.accept_word('bitxor'):
            l = ('bin', 'bitxor', l, self.p_bitand())
        return l

    def p_bitand(self):
        l = self.p_eq()
        while self.accept_word('bitand'):
            l = ('bin', 'bitand', l, self.p_eq())
        return l

    def p_eq(self):
        l = self.p_rel()
        while True:
            if self.accept_op('='):
                l = ('bin', '=', l, self.p_rel())
            elif self.accept_op('<>'):
                l = ('bin', '<>', l, self.p_rel())
            elif self.is_word('is') and not (self.is_word('in', 1) or self.is_word('among', 1) or self.is_word('within', 1)
                                             or (self.is_word('not', 1) and self.is_word('within', 2))
                                             or self.is_word('a', 1) or self.is_word('an', 1)
                                             or (self.is_word('not', 1) and (self.is_word('in', 2) or self.is_word('among', 2)
                                                                             or self.is_word('a', 2) or self.is_word('an', 2)))):
                self.i += 1
                op = '<>' if self.accept_word('not') else '='
                l = ('bin', op, l, self.p_rel())
            else:
                return l

    def p_rel(self):
        l = self.p_cat()
        while True:
            for op in ('<=', '>=', '<', '>'):
                if self.accept_op(op):
                    l = ('bin', op, l, self.p_cat())
                    break
            else:
                if self.accept_word('contains'):
                    l = ('bin', 'contains', l, self.p_cat())
                elif self.is_word('begins') and self.is_word('with', 1):
                    self.i += 2
                    l = ('bin', 'begins', l, self.p_cat())
                elif self.is_word('ends') and self.is_word('with', 1):
                    self.i += 2
                    l = ('bin', 'ends', l, self.p_cat())
                elif self.is_word('is') and (self.is_word('within', 1) or (self.is_word('not', 1) and self.is_word('within', 2))):
                    self.i += 1
                    neg = bool(self.accept_word('not'))
                    self.i += 1
                    e = ('bin', 'within', l, self.p_cat())
                    l = ('un', 'not', e) if neg else e
                elif self.is_word('is') and (self.is_word('in', 1) or self.is_word('among', 1)
                                             or self.is_word('a', 1) or self.is_word('an', 1)
                                             or (self.is_word('not', 1) and (self.is_word('in', 2) or self.is_word('among', 2)
                                                                             or self.is_word('a', 2) or self.is_word('an', 2)))):
                    self.i += 1
                    neg = bool(self.accept_word('not'))
                    w = self.next()[1].lower()
                    if w == 'in':
                        e = ('bin', 'in', l, self.p_cat())
                    elif w == 'among':
                        self.accept_word('the')
                        which = self.accept_word('items', 'lines', 'words', 'chars') or \
                            ('lines' if self.is_word('keys') else 'items')   # `is among the keys of a`: lines (measured 26 Nov)
                        self.accept_word('of')
                        e = ('bin', 'among' if which == 'items' else 'among_' + which, l, self.p_cat())
                    else:                                    # is a number / integer / ...
                        e = ('isa', l, self.next()[1].lower())
                    l = ('un', 'not', e) if neg else e
                else:
                    return l

    def p_cat(self):
        l = self.p_add()
        while True:
            if self.accept_op('&&'):
                l = ('bin', '&&', l, self.p_add())
            elif self.accept_op('&'):
                l = ('bin', '&', l, self.p_add())
            else:
                return l

    def p_add(self):
        l = self.p_mul()
        while True:
            if self.accept_op('+'):
                l = ('bin', '+', l, self.p_mul())
            elif self.accept_op('-'):
                l = ('bin', '-', l, self.p_mul())
            else:
                return l

    def p_mul(self):
        l = self.p_un()
        while True:
            if self.accept_op('*'):
                l = ('bin', '*', l, self.p_un())
            elif self.accept_op('/'):
                l = ('bin', '/', l, self.p_un())
            elif self.accept_word('div'):
                l = ('bin', 'div', l, self.p_un())
            elif self.accept_word('mod'):
                l = ('bin', 'mod', l, self.p_un())
            else:
                return l

    def p_un(self):
        if self.accept_word('not'):
            return ('un', 'not', self.p_un())
        if self.accept_word('bitnot'):
            return ('un', 'bitnot', self.p_un())
        return self.p_pow()

    def p_of(self):
        """The operand after "of" (chunks, functions, properties, counts): like p_un, but "^" stays outside.
        LiveCode 9.6.3 (measured 28 Nov): item 1 of "3,4" ^ 2 = 9, char 1 of "25" ^ 2 = 4,
        the number of items of "a,b" ^ 2 = 4, the abs of -3 ^ 2 = 9."""
        if self.accept_word('not'):
            return ('un', 'not', self.p_of())
        if self.accept_word('bitnot'):
            return ('un', 'bitnot', self.p_of())
        sign = None
        if self.is_op('-') or self.is_op('+'):
            sign = self.next()[1]
        l = self.primary()
        return ('un', sign, l) if sign else l

    def p_pow(self):
        sign = None
        if self.is_op('-') or self.is_op('+'):
            sign = self.next()[1]
        l = self.primary()
        if sign:
            l = ('un', sign, l)
        if self.accept_op('^'):
            return ('bin', '^', l, self.p_pow())
        return l

    def starts_expr(self, o=0):
        k, s, _ = self.peek(o)
        if k in ('num', 'str', 'env'):          # env: $HOME & "/a" as an argument (tg-06)
            return True
        if k == 'op':
            return s in ('(', '-', '+')
        if k == 'id':
            return s.lower() not in ('to', 'of', 'into', 'after', 'before', 'then', 'else', 'with', 'by',
                                     'from', 'in', 'and', 'or', 'is', 'step', 'times', 'for', 'down', 'mod', 'div')
        return False

    def primary(self):
        k, s, line = self.next()
        if k == 'env':                         # $HOME: an environment variable (read only here)
            return ('call', '$env', [('str', s[1:])])
        if k == 'num':
            return self.postfix(('num', s))
        if k == 'str':
            return ('str', s)
        if k == 'op' and s == '(':
            e = self.expr()
            if self.is_op(','):
                es = [e]
                while self.accept_op(','):
                    es.append(self.expr())
                e = ('join', es)
            self.expect_op(')')
            return e
        if k != 'id':
            self.i -= 1
            self.err('expected a value')
        w = s.lower()
        if w == 'the':
            return self.the_form()
        if w == 'number' and self.is_word('of'):
            self.i -= 1
            return self.the_form()
        if w in PROP_ADJ and self.peek()[0] == 'id' and self.is_word('of', 1):
            name = w + ' ' + self.next()[1].lower()
            self.i += 1
            return ('propof', name, self.p_of(), None)
        if w in ('url', 'file', 'binfile') and (self.peek()[0] == 'str' or (w == 'url' and self.is_op('('))
                                                 or (self.peek()[0] == 'id' and not self.is_word('into') and not self.is_word('is') and not self.is_word('and'))):
            return ('url', w, self.primary())
        if w == 'there' and self.is_word('is'):
            self.i += 1
            neg = bool(self.accept_word('not', 'no'))    # there is no image "x" (measured: = there is not a)
            self.accept_word('a', 'an')
            return ('exists', self.obj_ref(), neg)
        if (w in OBJTYPES or (w == 'this' and self.peek()[0] == 'id' and self.peek()[1].lower() in OBJTYPES)) \
                and self.obj_follows(w):
            self.i -= 1
            return self.obj_ref()
        if w in ('keys', 'length', 'abs', 'sqrt', 'trunc', 'round', 'toupper', 'tolower', 'average', 'sum') \
                and self.is_word('of'):
            self.i += 1
            return ('call', w, [self.p_of()])
        if self.is_word('of') and w not in CHUNKS and w not in ORDINALS and w not in CONSTANTS \
                and not self.no_prop and (self.obj_starts(1) or w in KNOWN_PROPS):
            self.i += 1                                    # a property named without "the": width of this stack
            return ('propof', w, self.p_of(), None)
        if w in ORDINALS and self.peek()[0] == 'id' and self.peek()[1].lower() in CHUNKS:
            return self.chunk_rest(CHUNKS[self.next()[1].lower()], ('num', str(ORDINALS[w])) if ORDINALS[w] else ('ord', w), None)
        if w in CHUNKS and self.starts_expr() and not self.is_op('('):
            kind = CHUNKS[w]
            self.no_prop += 1
            a = self.p_add_nochunk_end()
            self.no_prop -= 1
            b = None
            if self.accept_word('to'):
                self.no_prop += 1
                b = self.p_add_nochunk_end()
                self.no_prop -= 1
            return self.chunk_rest(kind, a, b)
        if w in CHUNKS and self.is_op('('):
            kind = CHUNKS[w]
            a = self.p_add_nochunk_end()
            b = None
            if self.accept_word('to'):
                b = self.p_add_nochunk_end()
            return self.chunk_rest(kind, a, b)
        if self.is_op('('):
            self.i += 1
            args = []
            if not self.is_op(')'):
                args.append(('str', '') if self.is_op(',') else self.expr())
                while self.accept_op(','):
                    args.append(('str', '') if (self.is_op(',') or self.is_op(')')) else self.expr())
            self.expect_op(')')
            return ('call', s, args)
        if w in CONSTANTS:
            return ('const', w)
        if w in ('msg', 'message') and self.is_word('box'):
            self.i += 1                                    # put k into msg box: the same container as msg
            return ('var', 'msg')
        return self.postfix(('var', s))

    def p_add_nochunk_end(self):
        return self.p_add()

    def chunk_rest(self, kind, a, b):
        if not self.accept_word('of'):        # "of" may be left out: item 2 "p,q", line N field "F" (measured 25 Nov)
            if not (self.is_word('the') or (self.peek()[0] == 'id' and self.is_word('of', 1))
                    or self.peek()[0] == 'str' or self.is_op('(')
                    or (self.peek()[0] == 'id' and self.peek(1)[0] == 'op' and self.peek(1)[1] == '(')   # item 2 mouseloc()
                    or (self.obj_starts() and self.peek(1)[0] in ('str', 'num', 'id'))):
                self.err('expected "of"')
        inner = self.p_of()
        return ('chunk', kind, a, b, inner)

    def obj_follows(self, w):
        """is the word just read the start of an object reference (button "x", this card)?"""
        if w == 'this':
            return True
        k, s, _ = self.peek()
        return k in ('num', 'str') or (k == 'op' and s == '(') or (k == 'id' and s.lower() not in PREPS
                                                                   and s.lower() not in ('then', 'else', 'is', 'mod', 'div'))

    def obj_no_of(self, o=0):
        """an object reference starts here with a name or number after its type (button "x", field 3)"""
        k, s, _ = self.peek(o)
        return k == 'id' and s.lower() in OBJTYPES and self.peek(o + 1)[0] in ('str', 'num')

    def obj_starts(self, o=0):
        k, s, _ = self.peek(o)
        if k != 'id':
            return False
        w = s.lower()
        return w in OBJTYPES or w == 'me' or (w == 'this' and self.peek(o + 1)[0] == 'id' and self.peek(o + 1)[1].lower() in OBJTYPES)

    def obj_ref(self):
        k, s, _ = self.next()
        w = s.lower()
        if w == 'this':
            typ = self.next()[1].lower()
            ref = ('this',)
        else:
            typ = w
            self.no_prop += 1                # graphic i of this stack: i is the number, not "the i of this stack"
            try:
                if self.accept_word('id'):
                    ref = ('id', self.primary())
                else:
                    ref = self.primary()
            finally:
                self.no_prop -= 1
        if typ in ('window', 'wd'):                  # this wd = this window = this stack (measured)
            typ = 'stack'
        parent = None
        if self.is_word('of'):
            if self.is_word('this', 1) or (self.peek(1)[0] == 'id' and self.peek(1)[1].lower() in OBJTYPES):
                self.i += 1
                parent = self.obj_ref()
            elif self.peek(1)[0] in ('id', 'str') and not self.is_word('the', 1) \
                    and self.peek(1)[1].lower() not in CHUNKS and self.peek(1)[1].lower() not in ORDINALS:
                self.i += 1                                  # control J of tCardID: the card is a value
                parent = ('expr', self.primary())
        return ('obj', typ, ref, parent)

    def postfix(self, base):
        if self.is_op('[') and base[0] == 'var':
            keys = []
            while self.accept_op('['):
                keys.append(self.expr())
                while self.accept_op(','):
                    keys.append(('str', ','))
                    keys.append(self.expr())
                self.expect_op(']')
            return ('idx', base[1], keys)
        return base

    def the_form(self):
        while self.is_word('the'):             # the the keys of A (measured: one "the")
            self.i += 1
        k, s, _ = self.peek()
        if k == 'str':                                   # `the "abc"` is just "abc" (LIVECODE_FACTS)
            self.i += 1
            return ('str', s)
        w = s.lower() if k == 'id' else ''
        if w in OBJTYPES and w not in ('menu', 'window', 'wd'):   # the graphic ID x: "the" before an object (measured)
            self.i += 1
            if self.obj_follows(w):
                self.i -= 1
                return self.obj_ref()
            self.i -= 1
        if w == 'current' and self.peek(1)[0] == 'id' and self.peek(1)[1].lower() in OBJTYPES:
            self.i += 1
            return ('obj', self.next()[1].lower(), ('this',), None)
        if w in PROP_ADJ and self.peek(1)[0] == 'id' and not self.is_word('of', 1) and not self.is_word('of', 2):
            self.i += 2
            return ('prop', w + ' ' + self.t[self.i - 1][1].lower())
        if w == 'number' and self.is_word('of', 1):
            self.i += 2
            ck = self.peek()[1].lower()
            if not (ck in CHUNKS or ck in ('elements', 'keys', 'bytes', 'byte') or ck in OBJPLURAL):
                return ('propof', 'number', self.p_of(), None)
            self.i += 1
            if ck in CHUNKS:
                self.expect_word_in('in', 'of')
                return ('count', CHUNKS[ck], self.p_of())
            if ck in ('elements', 'keys'):
                self.expect_word_in('in', 'of')
                return ('call', 'the number of elements', [self.p_of()])
            if ck in ('bytes', 'byte'):
                self.expect_word_in('in', 'of')
                return ('count', 'char', self.p_of())
            if ck in OBJPLURAL:
                if not (self.is_word('in') or self.is_word('of')):
                    return ('countobj', ck, ('str', ''))     # the number of buttons: this card
                self.expect_word_in('in', 'of')
                return ('countobj', ck, self.p_of())
            self.err('unknown "the number of"')
        if w in ORDINALS and self.peek(1)[0] == 'id' and self.peek(1)[1].lower() in OBJTYPES:
            self.i += 1
            return ('obj', self.next()[1].lower(), ('ord', w), None)
        if w in ORDINALS and self.peek(1)[0] == 'id' and self.peek(1)[1].lower() in CHUNKS:
            self.i += 1
            kind = CHUNKS[self.next()[1].lower()]
            return self.chunk_rest(kind, ('num', str(ORDINALS[w])) if ORDINALS[w] else ('ord', w), None)
        # the [short|long|effective ...] <property> [of <object or value>]
        j = 0
        while self.peek(j)[0] == 'id' and self.peek(j)[1].lower() in PROP_ADJ and self.peek(j + 1)[0] == 'id':
            j += 1
        if self.peek(j)[0] == 'id' and not self.is_word('of', j):
            j += 1
        else:
            j = 0
        if j and self.is_word('of', j):
            words = [self.peek(n)[1].lower() for n in range(j)]
            self.i += j + 1
            self.accept_word('of')
            if words == ['value']:                # the value of x = value(x): the value of the clickLine (measured 24 Dec)
                return ('call', 'value', [self.p_of()])
            return ('propof', ' '.join(words), self.p_of(), None)
        if self.peek()[0] == 'id' and self.obj_no_of(1):  # the width button "x": "of" left out (measured)
            w2 = self.next()[1].lower()
            return ('propof', w2, self.p_of(), None)
        self.i += 1
        key = None
        if self.is_op('['):
            self.i += 1
            key = self.expr()
            self.expect_op(']')
            if self.accept_word('of'):
                return ('propof', w, self.p_of(), key)
            return ('propkey', w, key)              # the clipboardData["text"]
        return ('prop', w)

    def expect_word_in(self, *ws):
        if not self.accept_word(*ws):
            self.err('expected in/of')


def parse_script(text):
    return Parser(text).script()

# `do` and value() hand the same short texts over and over (the engine's SetObjectPosition does
# `do "put px is empty into tBool"` three times a call): a text is parsed once, then remembered.
_PARSED = {}
_PARSED_MAX = 4000

def _remember(key, tree):
    if len(_PARSED) >= _PARSED_MAX:
        _PARSED.clear()
    _PARSED[key] = tree
    return tree

def parse_expr(text):
    key = ('e', text)
    e = _PARSED.get(key)
    if e is not None:
        return e
    p = Parser(text)
    e = p.expr()
    if p.peek()[0] not in ('nl', 'eof'):
        p.err('extra words after the expression')
    return _remember(key, e)

def parse_statements(text):
    key = ('s', text)
    b = _PARSED.get(key)
    if b is not None:
        return b
    p = Parser(text)
    return _remember(key, p.block(()))
