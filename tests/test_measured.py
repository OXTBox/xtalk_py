#!/usr/bin/env python3
"""LiveCode answers measured by hand (lcmcp, 25 Nov 2026, Phase 3), kept as a test in all three run modes:
interpreted, translated, fast-translated. Each case is a script whose function t() returns one text; the
answer is what LiveCode 9.6.3 gave for the same script (LIVECODE_FACTS has the story of each).

    python3 -I tests/test_measured.py [-v]

Cases that depend on today's date or the clock compare only what does not change.
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from xtalk import XtError                                     # noqa: E402
from xtalk.interp import Interp                               # noqa: E402
from xtalk.parser import parse_script                         # noqa: E402
from xtalk.pyrt import Runtime                                # noqa: E402
from xtalk.transpile import translate_script                  # noqa: E402

CASES = [
    ('script locals / constants declared below a handler are not its own (ISSUES 0037, measured 22 Dec)', '''
function t
   setIt
   return eA() && eB() && lA() && lB() && eD() && lD() && eV() && lV() && eW() && lD() && eK()
end t
function eA
   return kAx
end eA
function eB
   return sQq
end eB
command setIt
   put 42 into sQq
end setIt
function eD
   put 9 into sQq
   do "put sQq into tXx"
   return tXx
end eD
function eV
   return value("sQq")
end eV
function eW
   do "put 77 into sQq"
   return sQq
end eW
function eK
   put 3 into sArr["a"]
   add 1 to sNum
   return sArr["a"] & sNum
end eK
constant kAx = 7
local sQq = 5
local sArr, sNum = 10
function lA
   return kAx
end lA
function lB
   return sQq
end lB
function lD
   do "put sQq into tXx"
   return tXx
end lD
function lV
   return value("sQq")
end lV''', 'kAx sQq 7 5 9 5 5 5 77 5 31'),
    ('the cursor names and infinity are constants (ISSUES 0035, measured 22 Dec)', '''
function t
   put arrow && busy && clock && cross && done && down && (end = numToChar(4)) && (endoffile = eof) && hand && help into tR
   put cr & ibeam && infinity && left && none && plus && right && scrollbarfactor && up && watch after tR
   put cr & (0 - infinity) && (infinity+1) && (infinity>5) && (iBeam&1) && (infinity is a number) after tR
   put cr & ("inf" is a number) && ("INFINITY"+1) && ("inf">5) && (infinity>"abc") && (infinity=infinity) && (infinity is an integer) after tR
   put cr & trunc(5/infinity) && max(1,infinity) && min(1,infinity) && (infinity<1) && ("infx" is a number) && round(infinity) && ("nan" is a number) after tR
   return tR
end t''', '29 6 14 7 done down true true 28 15\n9 inf left 0 13 right 65535 up 14\n-inf inf true 91 true\n'
          'true inf true true true true\n0 inf 1 false false inf true'),
    ('put 1 before of item 2 of L: LiveCode skips the stray of (measured 28 Nov, x1-19)', '''
function t
   local L
   put "a,b" into L
   put 1 before of item 2 of L
   put 2 into of item 1 of L
   return L
end t''', '2,1b'),
    ('newline is a plain variable, crlf / linefeed / eof are constants (ISSUES 0031, measured 28 Nov)', '''
function t
   local tA
   put newline into tA
   return tA & "|" & charToNum(eof) & "|" & the number of chars of crlf & "|" & (linefeed is lf) & "|" & up & left
end t''', 'newline|4|2|true|upleft'),
    ('filter with regex pattern / wildcard pattern: regex found anywhere, both follow the caseSensitive (x1-04, measured 27 Nov)', '''
function t
local t, u, r
put "abc" & cr & "ABD" & cr & "xbz" & cr & "b" into t
put t into u
filter u with regex pattern "b"
put u & "|" into r
put t into u
filter u with regex pattern "^b$"
put u & "|" after r
put t into u
filter u without regex pattern "B"
put u & "|" after r
put t into u
filter lines of u with pattern "*b*"
put u & "|" after r
put t into u
filter u with wildcard pattern "?B?"
put u & "|" after r
put "a,Bb,c" into u
filter items of u with regex pattern "b"
put u & "|" after r
put t into u
filter u with regex pattern "(?i)^ab"
put u after r
replace cr with "/" in r
set the caseSensitive to true
put "abc" & cr & "ABD" into u
filter u with regex pattern "b"
put "|" & u after r
put "abc" & cr & "ABD" into u
filter u with pattern "*b*"
put "|" & u after r
return r
end t''', 'abc/ABD/xbz/b|b||abc/ABD/xbz/b|abc/ABD/xbz|Bb|abc/ABD|abc|abc'),
    ('set empties the result; put, get and add keep it (x1-04, measured 27 Nov)', '''
function t
   tCmd
   put 1 into x
   get 2
   add 1 to x
   put the result & "|" into tR
   set the itemDel to comma
   return tR & the result
end t
on tCmd
   return "x"
end tCmd''', 'x|'),
    ('the caseSensitive true: text operators count case (g1-08, measured 27 Nov); false again in a called function', '''
function t
   put ("x" is in "X") & ("AbC" begins with "a") & ("AbC" ends with "c") & ("a" = "A") into tR
   put "," & ("a" is among the items of "A,B") & "," & offset("b", "ABC") & "," & ("ABC" contains "b") after tR
   set the caseSensitive to true
   put "|" & ("x" is in "X") & ("AbC" begins with "a") & ("AbC" ends with "c") & ("a" = "A") after tR
   put "," & ("a" is among the items of "A,B") & "," & offset("b", "ABC") & "," & ("ABC" contains "b") after tR
   put "," & ("A" is among the items of "A,B") & ("Ab" is in "xAby") & offset("B", "ABC") after tR
   put "|" & tCalled() after tR
   return tR
end t
function tCalled
   return ("a" = "A") & ("x" is in "X")
end tCalled''', 'truetruetruetrue,true,2,true|falsefalsefalsefalse,false,0,false,truetrue2|truetrue'),
    ('a missing function (a library not in use) is caught, and the error names it', '''
function t
   try
      put Nope.Driver() into tR
      put "no error" into tR
   catch tErr
      put "caught" && matchText(tErr, "Nope\\.Driver") into tR   -- regex: case counts
   end try
   return tR
end t''', 'caught true'),
    ('comment after a continuing backslash', '''
function t
   put 1 & \\   -- c
      2 into a
   put 3 & \\ # c
      4 into b
   put 5 & \\ // c
      6 into c
   put 7 & \\ /* c */
      8 into d
   return a && b && c && d
end t''', '12 34 56 78'),
    ('there is no / there is not a', '''
function t
   return (there is no button "zzq") && (there is not a button "zzq") && (there is a button "zzq")
end t''', 'true true false'),
    ('then on the next line', '''
function t
   put empty into tA
   if tA is empty
   then put 1 into x
   else
     put 2 into x
   end if
   if tA is not empty
   then put 3 into y
   else put 4 into y
   return x & y
end t''', '14'),
    ('two constants on one line', '''
constant kA = 24, kB = 16
function t
   return kA + kB
end t''', '40'),
    ('itemDel, lineDel, numberFormat, caseSensitive belong to the handler', '''
function t
   set the itemDel to "/"
   put tB() into tR
   put tR && the itemDel into tR
   tC
   put tR && the itemDel && tD() into tR
   put tR & "|" & tE() & "|" & tG() & "|" & tCS() into tR
   return tR
end t
function tB
   put the itemDel into tX
   set the itemDel to ":"
   return tX
end tB
command tC
   set the itemDel to ";"
end tC
function tD
   return the itemDel
end tD
function tE
   tF
   return the itemDel
end tE
command tF
   set the itemDel to "/"
end tF
function tG
  set the lineDel to "|"
  set the numberFormat to "0.00"
  return tH()
end tG
function tH
  return (the lineDel is return) && the numberFormat
end tH
function tCS
   set the caseSensitive to true
   return tCS2() & "," & the caseSensitive
end tCS
function tCS2
   return the caseSensitive
end tCS2''', ', / / ,|,|true 0.######|false,true'),
    ('array keys ignore case unless caseSensitive', '''
function t
   put 5 into a["X"]
   put 7 into a["Name"]
   put 9 into a["name"]
   put a["x"] & "|" & the number of elements of a & "|" & the keys of a & "|" & a["NAME"] into r
   set the caseSensitive to true
   put "|" & a["x"] & "|" & a["X"] after r
   put 1 into b["k"]
   put 2 into b["K"]
   put "|" & the number of elements of b after r
   return r
end t''', '5|2|X\nName|9||5|2'),
    ('delete item takes the delimiter after it', '''
function t
   put "3," into a
   delete item 1 of a
   put "a,b," into b
   delete item 1 of b
   put "," into c
   delete item 1 of c
   put "5" into d
   delete item 1 of d
   put "a,b" into e
   delete item 2 of e
   put "x" & return & "y" & return into f
   delete line 1 of f
   return "[" & a & "][" & b & "][" & c & "][" & d & "][" & e & "][" & f & "]"
end t''', '[][b,][][][a][y\n]'),
    ('convert', '''
function t
   put "11/25/26" into a
   convert a to dateItems
   put "2026,11,40,25,0,0,1" into b
   convert b to long date
   put "bogus" into e
   convert e to dateItems
   put the result into r
   put "2026,11,40,25,0,0,1" into h
   convert h to dateItems
   put "Wednesday, November 25, 2026" into d
   convert d to dateItems
   return a & "|" & b & "|" & e & "/" & r & "|" & h & "|" & d
end t''', '2026,11,25,0,0,0,4|Friday, December 11, 2026|bogus/invalid date|2026,12,11,1,0,0,6|2026,11,25,0,0,0,4'),
    ('textEncode / textDecode', '''
function t
   put textEncode("h" & numToCodepoint(233), "UTF-8") into tE
   put textDecode(tE & "llo", "UTF-8") into tT
   return length(tE) && length(tT) && charToNum(char 2 of tE) && (tT = "h" & numToCodepoint(233) & "llo")
end t''', '3 5 195 true'),
    ('the system date: Windows short date, year in full (25 Nov eve: 11/25/2026 vs the date 11/25/26)', '''
function t
   set the itemDel to "/"
   return the number of chars of item 3 of the system date && the number of chars of item 3 of the date
end t''', '4 2'),
]


def run(src, mode):
    if mode == 'interp':
        it = Interp(src)
        return it.invoke('t', [])
    rt = Runtime()
    py, _ = translate_script(src, 'case', fast=(mode == 'fast'))
    rt.install(py)
    return rt.call('t')


# Cases that need a stack (objects to dispatch to, a stack file): function t is the card's script of the test
# stack tests/stacks/mini; the button "T" gets the script DSP_T. A stack runs interpreted or translated (fast);
# the plain translated mode is not a stack mode, so these run twice.
DSP_T = '''on foo
end foo
on bar
   pass bar
end bar
on baz
   pass baz
end baz
on ret
   return 42
end ret
function fn
   return 7
end fn
on setit
   put 99 into it
end setit
on sendp
   send "bar" to me
end sendp'''

STACK_CASES = [
    ('it after dispatch: handled / passed (the last handler passed) / unhandled; send leaves it; an engine message with no handler: unhandled (measured 27 Nov)', '''
function t
   put "x" into it
   dispatch "foo" to button "T"
   put "foo=" & it into tR
   dispatch "bar" to button "T"
   put " bar=" & it after tR
   dispatch "baz" to button "T"
   put " baz=" & it after tR
   dispatch "nope" to button "T"
   put " nope=" & it after tR
   dispatch "ret" to button "T"
   put " ret=" & it & "/" & the result after tR
   dispatch function "fn" to button "T"
   put " fnf=" & it & "/" & the result after tR
   dispatch "setit" to button "T"
   put " setit=" & it after tR
   dispatch "sendp" to button "T"
   put " sendp=" & it after tR
   put "x" into it
   send "foo" to button "T"
   put " sendit=" & it after tR
   dispatch "mouseDoubleUp" to button "T"
   put " mouseDoubleUp=" & it after tR
   return tR
end t
on baz
end baz''', 'foo=handled bar=passed baz=handled nope=unhandled ret=handled/42 fnf=handled/7 setit=handled sendp=handled sendit=x '
            'mouseDoubleUp=unhandled'),
    ('the long id of a script-only stack loaded from a file is its path (its long name and card too; measured 27 Nov)', '''
function t
   global gSO
   put the long id of stack gSO into tA
   put (tA = "stack " & quote & the filename of stack "LidSO" & quote) into tR
   put "," & (the long id of stack "LidSO" = tA) after tR
   put "," & (the long name of stack "LidSO" = tA) after tR
   put "," & the name of stack "LidSO" & "," & the short name of stack tA after tR
   put "," & (the long id of card 1 of stack "LidSO" ends with " of " & tA) after tR
   return tR
end t''', 'true,true,true,stack "LidSO",LidSO,true'),
    ('typing: textChanged, the selectedLine / Chunk / Field; the target is the object (measured 23 Dec, tg-09)', '''
global gP, gQ
function t
   local tR
   create stack "TcT"
   set the defaultStack to "TcT"
   create field "F"
   set the text of field "F" to "one" & cr & "two"
   set the script of field "F" to "on textChanged" & cr & "global gP" & cr & "put the selectedLine & slash after gP" & cr & "end textChanged"
   put empty into gP
   set the text of field "F" to "one" & cr & "two" & cr & "thr"
   go stack "TcT"
   select after char 1 of line 2 of field "F"
   put gP & the selectedLine & "," & the selectedChunk & "," & the selectedField into tR
   type "Q"
   wait 50 milliseconds with messages
   put "|" & gP & line 2 of field "F" after tR
   create button "B"
   create button "B"
   set the script of button 2 to "on T2" & cr & "global gQ" & cr & "put the target & comma & the number of the target into gQ" & cr & "put the target into tX" & cr & "put comma & the number of tX after gQ" & cr & "end T2"
   dispatch "T2" to button 2
   put "|" & gQ & "|" & the long owner of button 1 & "|" & the long owner of card 1 after tR
   return tR
end t''', 'line 2 of field 1,char 6 to 5 of field 1,field 1|line 2 of field 1/tQwo|button "B",2,1|card id 1002 of stack "TcT"|stack "TcT"'),
    ('set the menuHistory: menuPick new, old at once; none when locked; new text = line 1 (measured 23 Dec, tg-09)', '''
global gP
function t
   local tR, tM
   create stack "MhT"
   set the defaultStack to "MhT"
   repeat for each item tM in "tabbed,option,pulldown,combobox,popup"
      create button tM
      set the style of button tM to "menu"
      set the menuMode of button tM to tM
      set the text of button tM to "Game" & cr & "Menu" & cr & "Script"
      set the script of button tM to "on menuPick a, b" & cr & "global gP" & cr & "put a & comma & b & slash after gP" & cr & "end menuPick"
      put empty into gP
      set the menuHistory of button tM to 3
      put tM && gP after tR
      put empty into gP
      lock messages
      set the menuHistory of button tM to 2
      unlock messages
      put "|" & gP & the menuHistory of button tM after tR
      set the menuHistory of button tM to 9
      put "|" & gP & the menuHistory of button tM after tR
      put empty into gP
      set the menuHistory of button tM to 3
      set the text of button tM to "A" & cr & "B"
      put "|" & gP & the menuHistory of button tM & cr after tR
   end repeat
   return tR
end t''', '''tabbed Script,Game/|2|Script,Menu/3|1
option Script,Game/|2|Script,Menu/3|1
pulldown Script,/|2|Script,/3|1
combobox Script,Game/|2|Script,Menu/3|1
popup Script,/|2|Script,/3|1
'''),
    ('group / ungroup / save, both engines the same (measured 23 Dec, tg-09, ISSUES 0086)', '''
function t
   local tR, tG, tErr
   create stack "GrpT"
   set the defaultStack to "GrpT"
   set the rect of stack "GrpT" to 100,100,700,600
   create button "A"
   set the rect of button "A" to 10,10,60,40
   create field "B"
   set the rect of field "B" to 100,50,200,90
   create graphic "C"
   set the rect of graphic "C" to 20,200,80,260
   create button "D"
   set the rect of button "D" to 300,10,360,40
   create button "E"
   set the rect of button "E" to 5,5,20,20
   do "group" && "button" && quote & "D" & quote && "and" && "button" && quote & "A" & quote && "and graphic" && quote & "C" & quote
   put the owner of button "A" into tG
   set the name of tG to "G1"
   put lst() into tR
   group group "G1" and field "B"
   put it into tG
   set the name of tG to "G2"
   put lst() & the rect of group "G2" && the margins of group "G2" & cr after tR
   group button "E"
   put lst() after tR
   try
      group button "A" and button "E"
   catch tErr
      put "refused " after tR
   end try
   ungroup group "G2"
   put lst() after tR
   save stack "GrpT"
   put the result after tR
   delete stack "GrpT"
   return tR
end t
function lst
   local i, tL
   repeat with i = 1 to the number of controls of this card
      put char 1 to 2 of the short name of control i & "/" & char 1 of the owner of control i && the rect of control i & ";" after tL
   end repeat
   return tL & cr
end lst''', """B/c 100,50,200,90;E/c 5,5,20,20;G1/c 6,6,364,264;D/g 300,10,360,40;A/g 10,10,60,40;C/g 20,200,80,260;
E/c 5,5,20,20;G2/c 2,2,368,268;G1/g 6,6,364,264;D/g 300,10,360,40;A/g 10,10,60,40;C/g 20,200,80,260;B/g 100,50,200,90;
2,2,368,268 4
gr/c 1,1,24,24;E/g 5,5,20,20;G2/c 2,2,368,268;G1/g 6,6,364,264;D/g 300,10,360,40;A/g 10,10,60,40;C/g 20,200,80,260;B/g 100,50,200,90;
refused gr/c 1,1,24,24;E/g 5,5,20,20;G1/c 6,6,364,264;D/g 300,10,360,40;A/g 10,10,60,40;C/g 20,200,80,260;B/c 100,50,200,90;
stack does not have a filename"""),
]


def run_stack(src, fast):
    from xtalk.stack.runtime import StackRuntime
    files = os.path.join(ROOT, 'run_files', 'test')
    os.makedirs(files, exist_ok=True)
    so = os.path.join(files, 'LidSO.livecodescript')
    with open(so, 'w') as f:
        f.write('script "LidSO"\non hi\nend hi\n')
    r = StackRuntime(os.path.join(ROOT, 'tests/stacks/mini'), files_dir=files, fast=fast)
    r.open()
    r.G['gs'], r.G['gso'] = DSP_T, so
    r.run('global gS\ncreate button "T"\nset the script of button "T" to gS')
    r.G['gs'] = src
    r.run('global gS\nset the script of this card to gS')
    return r.eval('t()')


bad, n = [], 0
for label, src, want in CASES:
    for mode in ('interp', 'translated', 'fast'):
        n += 1
        try:
            got = str(run(src, mode))
        except XtError as e:
            got = 'ERROR %s' % e
        if got != want:
            bad.append((mode, label, want, got))
        elif '-v' in sys.argv:
            print('ok   %-10s %s' % (mode, label))
for label, src, want in STACK_CASES:
    for mode in ('interp', 'fast'):
        n += 1
        try:
            got = str(run_stack(src, mode == 'fast'))
        except XtError as e:
            got = 'ERROR %s' % e
        if got != want:
            bad.append(('stack ' + mode, label, want, got))
        elif '-v' in sys.argv:
            print('ok   stack %-4s %s' % (mode, label))
# A constant cannot name a variable: LiveCode 9.6.3 refuses the script (ISSUES 0031, measured 28 Nov); the parser
# lists the handler under #errors with LiveCode's error number. The last one must parse (a key, newline, a property).
REFUSED = [('on t pI\nend t', 170), ('function f a,pi\nreturn 1\nend f', 170), ('on t\nlocal Empty\nend t', 219),
           ('global cr\non t\nend t', 148), ('local up\non t\nend t', 219), ('on t\nput 1 into pI\nend t', 44),
           ('on t\nrepeat with pi = 1 to 2\nend repeat\nend t', 330),
           ('on t\nrepeat for each item Pi in 1\nend repeat\nend t', 330), ('on t\nadd 1 to left\nend t', 44),
           ('on t\ndelete local pi\nend t', 78), ('on t\nmultiply eof by 2\nend t', 44),
           ('on t sQ, tB\nput 1 into tA[pi]\nput 1 into newline\nput the left of me into tX\ndelete char 1 of tX\nend t', None)]
# x1-19 (ISSUES 0029): object words, keywords and functions are refused too; repeat variables only take the
# constants' list, so `repeat with name` compiles (all measured 28 Nov in LiveCode 9.6.3 and OXT-Beyond).
REFUSED += [('local sB', 219), ('local btn', 219), ('on t fld\nend t', 170), ('on t\nlocal tO\nend t', 219),
            ('local sIn', 219), ('local tExt', 219), ('global pLayer', 148), ('constant kTo = 1, sb = 2', 219),
            ('on t\nput 1 into sin\nend t', 300), ('on t\nmultiply to by 2\nend t', 117),
            ('on t\nput 1 into sB[1]\nend t', 117), ('on t\nput 1 into item 1 of sB\nend t', 114),
            ('on t\nput 1 into me[1]\nend t', 173), ('on t\nput 1 into char 1 of to\nend t', 114),
            ('on t\nrepeat with name = 1 to 2\nend repeat\nput 1 into width\nput 1 into me\nend t', None)]
for src, code in REFUSED:
    n += 1
    errs = parse_script(src).get('#errors', [])
    ok = (not errs) if code is None else (len(errs) == 1 and ('LiveCode error %d)' % code) in errs[0])
    if not ok:
        bad.append(('parse', 'refused name: ' + src.replace('\n', ' / '), code, errs))
# The whole measured table (data/lc_dictionary/reserved_words.tsv, 3719 words x 13 places): the parser refuses a
# word exactly where LiveCode 9.6.3 does. Known extra: `multiply file by 2` (and binfile) compiles in LiveCode only.
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from lc_reserved_words import SITES   # noqa: E402
_rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, 'data', 'lc_dictionary', 'reserved_words.tsv'))
         if not l.startswith('#')][1:]
_odd = 0
for _r in _rows:
    for _k, (_site, _form) in enumerate(SITES):
        if _r[0] in ('file', 'binfile') and _site in ('multiply', 'divide'):
            continue
        try:
            _ok = not parse_script(_form.replace('@', _r[0])).get('#errors')
        except Exception:
            _ok = False
        if _ok != (_r[2 + 2 * _k] == ''):
            _odd += 1
            if _odd <= 5:
                bad.append(('parse', 'reserved table: %s at %s' % (_r[0], _site), _r[2 + 2 * _k] or 'compiles', _ok))
n += 1
if _odd:
    bad.append(('parse', 'reserved table', 0, '%d words differ' % _odd))
for mode, label, want, got in bad:
    print('FAIL %-10s %s\n     want %r\n     got  %r' % (mode, label, want, got))
print('%d of %d measured cases match LiveCode 9.6.3' % (n - len(bad), n))
sys.exit(1 if bad else 0)
