#!/usr/bin/env python3
"""lc_reserved_words.py - which words LiveCode refuses as variable names, measured (x1-19, ISSUES 0029).

    python3 -I tools/lc_reserved_words.py            # measure again: reserved_words.tsv + xtalk/reserved_names.py
    python3 -I tools/lc_reserved_words.py --module   # only remake xtalk/reserved_names.py from the table

1. Candidates: every one-word name, synonym and Syntax word of the LiveCode Script dictionary
   (api.sqlite of LiveCode 9.6.3 and of OXT-Beyond, decoded by lc_dictionary_decode.py) plus every
   word of the engine's token table (data/lc_dictionary/lextable_words.txt, from livecode/livecode
   tag 9.6.3, engine/src/lextable.cpp).
2. Each candidate is compiled at every place the Python parser names a variable (SITES below), on
   the LiveCode 9.6.3 server and on OXT-Beyond's engine (no window either way).
3. Output, one row a word: word, sources, then the first error code of each site per engine
   (empty = compiles). xtalk/reserved.py reads it.
"""
import os, re, sqlite3, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from lc_dictionary_decode import decode  # noqa: E402

DATA = os.path.join(ROOT, 'data', 'lc_dictionary')
DICTS = {
    'lc963': '/mnt/c/Program Files/RunRev/LiveCode Community 9.6.3/Documentation/html_viewer/resources/data/api/api.sqlite',
    'oxt': '/mnt/v/APPS/OXT-Beyond-0.2.7/Documentation/html_viewer/resources/data/api/api.sqlite',
}
LC963 = os.path.expanduser('~/projects/LIB_BIN/livecode-server/9.6.3-linux-x64/livecode-community-server')
OXT_RUNNER = os.path.expanduser('~/projects/OXT-BEYOND/tests/oxt_headless.py')

# site name -> script text; @ is the word. Each is the place the parser calls var_name / var_target.
SITES = [
    ('local', 'local @'),
    ('global', 'global @'),
    ('constant', 'constant @ = 1'),
    ('param', 'on t @\nend t'),
    ('param2', 'on t pA, @\nend t'),
    ('local2', 'local sQ, @'),
    ('function_param', 'function f @\nend f'),
    ('repeat_with', 'on t\nrepeat with @ = 1 to 2\nend repeat\nend t'),
    ('repeat_each', 'on t\nrepeat for each line @ in "a"\nend repeat\nend t'),
    ('put_into', 'on t\nput 1 into @\nend t'),
    ('put_after', 'on t\nput 1 after @\nend t'),
    ('put_key', 'on t\nput 1 into @[1]\nend t'),
    ('put_chunk', 'on t\nput 1 into item 1 of @\nend t'),
    ('add', 'on t\nadd 1 to @\nend t'),
    ('subtract', 'on t\nsubtract 1 from @\nend t'),
    ('multiply', 'on t\nmultiply @ by 2\nend t'),
    ('divide', 'on t\ndivide @ by 2\nend t'),
]
WORD = re.compile(r'[A-Za-z_][A-Za-z0-9_]*$')


def candidates():
    src = {}

    def add(w, tag):
        if isinstance(w, str) and WORD.match(w):
            src.setdefault(w.lower(), set()).add(tag)
    for tag, path in DICTS.items():
        c = sqlite3.connect(path)
        c.text_factory = bytes
        q = ('select entry_name, entry_type, entry_data from dictionary_data d join apis a using(api_id) '
             "where a.api_name = 'livecode_script'")
        for name, typ, data in c.execute(q):
            v = decode(data)[0]
            add(name.decode(), tag)
            for s in v.get('Synonyms') or []:
                add(s, tag)
            if typ != b'glossary':
                for line in v.get('Syntax') or []:
                    if isinstance(line, str):
                        for w in re.findall(r'[A-Za-z_][A-Za-z0-9_]*', re.sub(r'<[^>]*>', ' ', line)):
                            add(w, tag + '_syntax')
    for w in open(os.path.join(DATA, 'lextable_words.txt')).read().split():
        add(w, 'lextable')
    return src


def body(words_file, sites_file, out_file):
    """message-box xTalk shared by both engines: compile every site for every word"""
    return ('put url ("file:%s") into tWords\n' % words_file
            + 'put url ("file:%s") into tSites\n' % sites_file
            + 'create stack "m_reserved"\n'
            + 'repeat for each line w in tWords\n'
            + '  if w is empty then next repeat\n'
            + '  put w into tRow\n'
            + '  repeat for each line tSite in tSites\n'
            + '    replace "\\n" with cr in tSite\n'
            + '    replace "@" with w in tSite\n'
            + '    set the script of stack "m_reserved" to tSite\n'
            + '    put the result into tR\n'
            + '    put tab & item 1 of line 1 of tR after tRow\n'
            + '  end repeat\n'
            + '  put tRow & cr after tLog\n'
            + 'end repeat\n'
            + 'put tLog into url ("file:%s")\n' % out_file
            + 'return the number of lines of tLog\n')


def run_lc963(b):
    with tempfile.TemporaryDirectory() as tmp:
        bf, rf = os.path.join(tmp, 'b.txt'), os.path.join(tmp, 'r.lc')
        open(bf, 'w').write(b)
        open(rf, 'w').write('<?lc\nput url ("file:%s") into tB\n'
                            % bf + 'create stack "runner"\n'
                            'set the script of stack "runner" to "function RunTest" & cr & "local tLog" & cr & tB & cr & "end RunTest"\n'
                            'if the result is not empty then put "COMPILE ERROR " & the result\n'
                            'else put value("RunTest()", stack "runner")\n?>\n')
        return subprocess.run([LC963, rf], capture_output=True, text=True, timeout=900).stdout


def run_oxt(b):
    with tempfile.TemporaryDirectory() as tmp:
        bf = os.path.join(tmp, 't_reserved.txt')
        open(bf, 'w').write(b)
        return subprocess.run([sys.executable, '-I', OXT_RUNNER, '--engine', 'beyond', bf],
                              capture_output=True, text=True, timeout=900).stdout


def main():
    src = candidates()
    words = sorted(src)
    tmp = tempfile.mkdtemp()
    wf = os.path.join(tmp, 'words.txt')
    open(wf, 'w').write('\n'.join(words) + '\n')
    sf = os.path.join(tmp, 'sites.txt')
    open(sf, 'w').write('\n'.join(t.replace('\n', '\\n') for _, t in SITES) + '\n')
    res = {}
    for eng, runner in (('lc963', run_lc963), ('oxt', run_oxt)):
        of = os.path.join(tmp, eng + '.tsv')
        print(eng, runner(body(wf, sf, of)).strip()[-200:], file=sys.stderr)
        rows = {}
        for line in open(of):
            p = line.rstrip('\n').split('\t')
            if len(p) != len(SITES) + 1:
                sys.exit('%s: bad row %r' % (eng, line))
            rows[p[0]] = p[1:]
        if len(rows) != len(words):
            sys.exit('%s: %d rows for %d words' % (eng, len(rows), len(words)))
        res[eng] = rows
    out = os.path.join(DATA, 'reserved_words.tsv')
    with open(out, 'w') as f:
        f.write('# Measured by tools/lc_reserved_words.py: LiveCode error code (first line of the compile result)\n'
                '# when the word names a variable at each site; empty = compiles. Columns per site: lc963, oxt.\n')
        f.write('word\tsources\t' + '\t'.join('%s_%s' % (s, e) for s, _ in SITES for e in ('lc963', 'oxt')) + '\n')
        for w in words:
            cells = []
            for i in range(len(SITES)):
                cells += [res['lc963'][w][i], res['oxt'][w][i]]
            f.write(w + '\t' + ','.join(sorted(src[w])) + '\t' + '\t'.join(cells) + '\n')
    n = sum(1 for w in words if any(res['lc963'][w]))
    print('%d words, %d refused somewhere by 9.6.3 -> %s' % (len(words), n, out))
    write_module()


# parser site -> the measured site whose 9.6.3 codes it uses (sites with identical sets share one)
MODULE_SITES = [('LOCAL', 'local'), ('DECLARE', 'global'), ('REPEAT', 'repeat_with'),
                ('TARGET', 'put_into'), ('TARGET_MULDIV', 'multiply'), ('TARGET_KEY', 'put_key'),
                ('TARGET_CHUNK', 'put_chunk')]


def write_module():
    """xtalk/reserved_names.py from the measured table (9.6.3 columns): {word: LiveCode error code} per site"""
    lines = [l.rstrip('\n').split('\t') for l in open(os.path.join(DATA, 'reserved_words.tsv'))
             if not l.startswith('#')]
    head, rows = lines[0], lines[1:]
    out = ['"""GENERATED by tools/lc_reserved_words.py from data/lc_dictionary/reserved_words.tsv: do not edit.',
           '',
           'Words LiveCode 9.6.3 refuses as a variable name (any case), with the error code it gives, per place:',
           'LOCAL = `local w`; DECLARE = `global w`, `constant w = 1` and a handler parameter (the same set);',
           'REPEAT = `repeat with w =` / `repeat for each line w in`; TARGET = `put/add/subtract ... into/to/from w`;',
           'TARGET_MULDIV = `multiply/divide w by`; TARGET_KEY = `put 1 into w[1]`; TARGET_CHUNK = `put 1 into item 1',
           'of w` (measured for put; the parser uses them for every target with a key or a chunk). Measured with every dictionary word and every token of the',
           'engine (x1-19, ISSUES 0029). OXT-Beyond 0.2.7 refuses the same, plus 3 words (see OXT_EXTRA)."""', '']
    for name, site in MODULE_SITES:
        i = head.index(site + '_lc963')
        d = {r[0]: int(r[i]) for r in rows if r[i]}
        out.append('%s = {' % name)
        items = ['%r: %d' % (w, c) for w, c in sorted(d.items())]
        for k in range(0, len(items), 8):
            out.append('    ' + ', '.join(items[k:k + 8]) + ',')
        out.append('}')
    i, j = head.index('local_lc963'), head.index('local_oxt')
    out.append('OXT_EXTRA = %r' % sorted(r[0] for r in rows if r[j] and not r[i]))
    path = os.path.join(ROOT, 'xtalk', 'reserved_names.py')
    open(path, 'w').write('\n'.join(out) + '\n')
    print('wrote', path)


if __name__ == '__main__':
    if sys.argv[1:] == ['--module']:
        write_module()
    else:
        main()
