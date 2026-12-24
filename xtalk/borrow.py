"""borrow: which array parameters a handler may read without a copy of its own (ISSUES 0094).

An array handed to a handler is the handler's own: xTalk's engines copy it when one side changes something, this runtime copied
it at every call. A handler that only looks into the array, and during which nobody can change the caller's, needs no copy:

    borrowed(handlers) -> {handler name: (parameter numbers, gives)}      (handlers: name -> (kind, name, params, body, byref))

gives: it returns an element of an array (`return pV[pR][pC]`): that answer is copied, should it be an array itself.

A parameter is on the list only when its handler
- never writes into it (put into p[..], add to, delete ...) and never returns it as it is;
- is QUIET, and so is every handler it calls, all the way down: nothing but the statements and expressions named below,
  arrays written only in the handler's own declared variables, calls only to handlers of the same script without @ parameters
  or to plain built-in functions. No wait, send, do, value(), set, field or object: nothing through which other code could run.
Whatever is not named here is not quiet: an unknown thing costs a copy, not a wrong answer. (`put p into x` copies as ever. One
thing is taken for granted: that nobody names a library handler like a built-in function and changes a global array in it.)
"""
from .interp import BUILTINS

STATEMENTS = {'put', 'arith', 'delete', 'replace', 'local', 'constant', 'return', 'exit', 'next', 'break', 'throw', 'if', 'repeat', 'switch', 'try'}
VALUES = {'str', 'num', 'const', 'var', 'idx', 'chunk', 'count', 'un', 'bin', 'isa', 'prop', 'ord', 'join'}
NOT_PLAIN = {'value', 'param', 'params', 'paramcount', 'the params', 'merge', 'shell'}      # read the frame by name, or run something
OWN_PROPS = {'itemdel', 'itemdelim', 'itemdelimiter', 'linedel', 'linedelim', 'linedelimiter', 'casesensitive', 'numberformat', 'wholematches'}


class _Loud(Exception):
    """something not known to be quiet"""


class _Look:
    """one handler read once: what it calls, which of its parameters it writes into or gives away"""

    def __init__(self, handlers, h):
        self.handlers = handlers
        _, _, params, body, byref = h[:5]
        if byref or body is None:
            raise _Loud
        self.params = [p.lower() for p in params]
        self.own = set(self.params)
        self.calls, self.spoilt, self.gives = set(), set(), False
        self.locals_of(body)
        self.block(body)

    def locals_of(self, x):
        if isinstance(x, (tuple, list)):
            if isinstance(x, tuple) and len(x) == 3 and x[0] == 'local' and isinstance(x[1], list):
                self.own.update(n.lower() for n in x[1])
            for y in x:
                self.locals_of(y)

    def block(self, body):
        for st in body or ():
            self.statement(st)

    def target(self, t):
        """what a statement writes to: a variable (its old value, an array maybe, stays as it is for whoever else
        holds it), or an element of an array of the handler's own"""
        if t[0] == 'chunk':
            self.values(t[2:4])
            return self.target(t[4])
        if t[0] == 'idx':
            n = t[1].lower()
            if n not in self.own:
                raise _Loud
            self.spoilt.add(n)
            return self.values(t[2])
        if t[0] != 'var' or t[1].lower() == 'me':
            raise _Loud

    def statement(self, st):
        k = st[0]
        if k == 'setprop' and st[2] is None and st[3] is None and st[1].lower() in OWN_PROPS:
            return self.values(st[4])
        if k == 'cmd':
            if st[1].lower() not in self.handlers:
                raise _Loud
            self.calls.add(st[1].lower())
            return self.values([p[1] for p in st[2] if p[0] == 'e'])
        if k not in STATEMENTS:
            raise _Loud
        if k == 'put':
            self.values(st[1])
            self.target(st[3])
        elif k == 'arith':
            self.values(st[2])
            self.target(st[3])
        elif k == 'delete':
            self.target(st[1])
        elif k == 'replace':
            self.values(st[1:3])
            self.target(st[3])
        elif k in ('local', 'constant'):
            self.values(st[2])
        elif k == 'return':
            if st[1][0] == 'var':
                self.spoilt.add(st[1][1].lower())
            self.gives = self.gives or st[1][0] == 'idx'
            self.values(st[1])
        elif k == 'throw':
            self.values(st[1])
        elif k == 'if':
            self.values(st[1])
            self.block(st[2])
            self.block(st[3])
        elif k == 'repeat':
            p = st[2]
            if st[1] == 'with':
                self.values([x for x in p[1:4] if x is not None])
            elif st[1] == 'each':
                self.values(p[2])
            elif p is not None:
                self.values(p)
            self.block(st[3])
        elif k == 'switch':
            self.values(st[1])
            for vals, body in st[2]:
                self.values(vals)
                self.block(body)
            self.block(st[3])
        elif k == 'try':
            self.block(st[1])
            self.block(st[3])
            self.block(st[4])

    def values(self, e):
        """an expression, a list of them, or None"""
        if e is None or isinstance(e, (str, int, float, bool)):
            return
        if isinstance(e, list) or (isinstance(e, tuple) and (not e or not isinstance(e[0], str))):
            for x in e:
                self.values(x)
            return
        k = e[0]
        if k == 'call':
            n = e[1].lower()
            if n in self.handlers:
                self.calls.add(n)
            elif n not in BUILTINS or n in NOT_PLAIN:
                raise _Loud
            return self.values(e[2])
        if k == 'propof':                                  # the keys of a, the abs of x: a built-in function; else an object's
            if e[1].lower() not in BUILTINS or e[1].lower() in NOT_PLAIN or e[2][0] == 'obj' or e[3] is not None:
                raise _Loud
            return self.values(e[2])
        if k not in VALUES:
            raise _Loud
        if k == 'var' and e[1].lower() == 'me':
            raise _Loud
        self.values([x for x in e[1:] if isinstance(x, (tuple, list))])


def borrowed(handlers):
    looks = {}
    for n, h in handlers.items():
        try:
            looks[n] = _Look(handlers, h)
        except _Loud:
            pass
    quiet = set(looks)
    while True:                                            # a handler that calls a loud one is loud
        loud = {n for n in quiet if not looks[n].calls <= quiet}
        if not loud:
            break
        quiet -= loud
    out = {}
    for n in quiet:
        k = looks[n]
        free = sorted(i for i, p in enumerate(k.params) if p not in k.spoilt)
        if free:
            out[n] = (free, k.gives)
    return out
