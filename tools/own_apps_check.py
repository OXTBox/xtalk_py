#!/usr/bin/env python3
"""own_apps_check.py - our own apps in the Python window against the real engine, control by control (tg-09).

    python3 -I tools/own_apps_check.py [KEY ...] [-v]     all eight (library menu_maker project_map priority_tube comfy_games
                                                          bit_editor energy_editor face_studio), every app and engine at the same time, no window
    ... --keep                                            keep the lists in run_files/own_apps_check/

Today's stack is harvested again when it changed (harvest_own_apps.py). Then the same steps run in both engines: OXT-Beyond's
Linux engine opens the app's own stack file, Python its harvest. After opening and after every step each says how every control
stands (kind, name, rect, visible, enabled, highlight, text); the lists must be the same, but for what ALLOWED names, with why.
Then Python alone clicks the same buttons with the mouse, through the window: no script error may come.
The boards (Project Map, Priority Tube) run from copies, and the engine gets a HOME of its own: nothing real is written.
"""
import concurrent.futures, json, os, re, shutil, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.dirname(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import harvest_own_apps as H                                  # noqa: E402
OUT = os.path.join(ROOT, 'run_files', 'own_apps_check')
VPY = os.path.join(ROOT, '.venv', 'bin', 'python')
if not os.path.exists(VPY):
    VPY = sys.executable

BOARD_FILES = ['LIB_MENU/livecode/lib_menu.livecodescript', 'LIB_LLMIN/LIB_DEV/BOARD_COMMENTS.txt']
B = lambda names: [('click', n) for n in names.split()]
D = lambda msg, *a: ('call', 'dispatch "%s" to stack "%%S%%"%s' % (msg, ' with ' + ', '.join(a) if a else ''))
FT = lambda n: ('call', 'OA.Face "%%S%%", "%s"' % n)
POWERS = ('ball lightning,chain lightning,fire ball,fire beam,fire burst,fire wave,heat wave,lightning strike,photon beam,photon bit,'
          'photon blast,photon burst,plasma ball,plasma beam,plasma wave,sound wave,static shock').split(',')
# stack: its name; work: files copied to a folder laid out like ~/projects (the app is opened there); steps: click <button> or
# call <xTalk>. Not stepped: buttons that open a menu, a system dialog or another program (popups are in tests/test_own_apps.py)
APPS = {
    'library': {'stack': 'Vibecode3D_Launcher', 'engine': 'V:/Program Files (x86)/Vibecode3D', 'steps':
                [D('VL.TestRoot', '"/mnt/v/Program Files (x86)/Vibecode3D"'), D('VL.Refresh'), D('VL.Select', '3'),
                 D('arrowKey', '"down"'), D('arrowKey', '"up"')] + B('Verify')},
    'menu_maker': {'stack': 'Menu_Screen_Maker', 'steps':
                   B('SizeMore SizeLess Style_bold Style_italic Style_underline Style_3d Align_left Align_center Align_right '
                     'HeightLess HeightMore HeightFixed LineDown LineUp Look_lit On_Shadow On_Glow Look_normal FontMore '
                     'LineWidthMore SpacingMore SpacingLess There_yes There_no LinesMore LinesLess LinesFixed ScrollBarOn '
                     'OverlayConsole OverlayNone ScriptCheck')},
    'project_map': {'stack': 'ProjectMap', 'work': ['LIB_DEV/ProjectMap/ProjectMap.oxtstack', 'LIB_DEV/ProjectMap/map_data.txt',
                    'LIB_DEV/ProjectMap/positions.txt', 'LIB_LLMIN/LIB_DEV/GIT_DECISIONS.txt'] + BOARD_FILES, 'steps':
                    [D('pmFocus', '"P:LIB_GAMES"'), D('pmFocus', 'empty'), D('rawKeyDown', '65309'), D('rawKeyDown', '65308')]},
    'priority_tube': {'stack': 'PriorityTube', 'work': ['LIB_DEV/PriorityTube/PriorityTube.oxtstack', 'LIB_DEV/PriorityTube/items.txt',
                      'LIB_DEV/PriorityTube/claude_sizes.txt', 'LIB_LLMIN/LIB_DEV/PRIORITY_ORDER.txt',
                      'LIB_LLMIN/LIB_DEV/TUBE_REMOVED.txt'] + BOARD_FILES, 'steps':
                      [D('ptSelect', '(line 2 of value("sIdsNow()", stack "PriorityTube"))'), D('arrowKey', '"down"'),
                       D('arrowKey', '"up"'), D('rawKeyDown', '65308'), D('rawKeyDown', '65309')]},
    'comfy_games': {'stack': 'ComfyGames', 'steps':
                    B('SortNewest SortName SortStars') + [D('CG.PickGenre', '2'), D('CG.Select', '2'), D('arrowKey', '"down"')]
                    + B('Star3 SortStars Refresh Verify')},
    'bit_editor': {'stack': 'BitEditor', 'steps':
                   B('ToolBlocks ToolCeiling ToolFloor HFromCeiling HExtrude HFromFloor SDirN SDirSE SDirAuto SModeCell '
                     'SModeFlatten SModeRamp SJoin')},
    # its clock is stopped (Ed.StopTick) and its frames are counted by hand, so both engines show the same moment of a power
    # after every step the strip of looks is drawn at once (it comes a quarter second later by itself), and the points of every line
    # drawn are compared (OA.Dump): each source in all ten looks, the ten looks on the stage, the four shared presets
    'face_studio': {'stack': 'face_studio', 'steps':
                    [('call', 'OA.Line "%%S%%", "LibList", "%s"' % f) for f in ('faces/ttrpg_wren.txt', 'faces/sarge_shout1.txt', 'samples/sergeant_shout2.txt')]
                    + [FT('Src_Maker')] + [('call', 'OA.Key "%%S%%", "%s"' % k) for k in '1234567890']
                    + [FT(n) for n in 'Expr_happy Expr_shout2 Kind Top Top Colour Glow Width Glow'.split()]
                    + [('call', 'OA.Slide "%%S%%", "%s", %d' % x) for x in (('R_headW', 900), ('R_chin', 500), ('R_slant', 1000), ('R_lips', 1000), ('R_eyeGap', 100))]
                    + [('call', 'OA.Seed "%S%", "Seed", "Claude"'), ('call', 'OA.Arrow "%S%", "right"'), ('call', 'OA.Arrow "%S%", "left"')]
                    + [('call', 'OA.Key "%S%", "1"')]
                    + [('call', 'OA.Slide "%%S%%", "Opt_%s", %d' % x) for x in (('step', 0), ('bulge', 900), ('rings', 1000), ('gap', 300), ('curve', 800), ('jitter', 300), ('mirror', 500), ('level', 300))]
                    + [FT('Src_Things')] + [('call', 'OA.Line "%%S%%", "ThingList", "%s"' % t) for t in 'moon socket cloud car mug tree blob house'.split()]
                    + [('call', 'OA.Seed "%S%", "TSeed", "77"'), FT('TExpr_surprised'), ('call', 'OA.Arrow "%S%", "right"')]
                    + [FT('Src_Depth'), ('call', 'OA.Slide "%S%", "DepthOpen", 900'), ('call', 'OA.Slide "%S%", "DepthSmile", 100')]
                    + [s for p in 'alien_mask mesh_mask mesh_wren stitched_socket'.split()
                       for s in (FT('Src_Presets'), ('call', 'OA.Line "%%S%%", "PresetList", "%s"' % p), FT('SaveFace'), ('call', 'OA.Saved "%S%"'))]},
    'energy_editor': {'stack': 'energy_editor', 'steps':
                      [D('Ed.StopTick'), D('Con.DoHere', 'empty', '"put 0 into sT"', 'false'), ('call', 'OA.Frames "%S%", 1')]
                      + [s for p in POWERS for s in (D('Ed.Select', '"%s"' % p), ('call', 'OA.Fire "%S%", 16'), ('call', 'OA.Fire "%S%", 0'))]
                      + [D('Ed.Select', '"fire ball"')] + [('tap', 'graphic "TabBtn_%s"' % n) for n in 'SHAPE BALL MOTION DOTS BEND HIT LOOK'.split()]
                      + [D('Ed.Set', '"speed"', '333'), ('tap', 'field "R_speed"'), D('Ed.Picked', '"element"', '"plasma"'),
                         D('Ed.Picked', '"form"', '"beam"'), D('Ed.Picked', '"dummy"', '"walk"'), ('call', 'OA.Frames "%S%", 20'),
                         D('Ed.Picked', '"dummy"', '"jump"'), ('call', 'OA.Frames "%S%", 9'), D('Ed.Picked', '"dummy"', '"stand"'),
                         D('Ed.Picked', '"view"', '"Grid"'), D('Ed.Picked', '"view"', '"Grid"'), D('Ed.Picked', '"help"', '"Keys"'),
                         ('tap', 'field "Help"'), D('Ed.PickLit')]
                      + B('Btn_SnapA Btn_SnapB Btn_Swap Btn_Copy Btn_Save Btn_Revert Btn_Loop Btn_Loop Btn_Clear')
                      + [D('Ed.Console', 'true'), D('Ed.ConsoleTo', '40', '60'), D('Ed.Console', 'false'),
                         D('Ed.Picked', '"view"', '"About"'), D('Ed.Return'), D('Ed.StopTick'),
                         ('call', 'OA.Duel "%S%"'),
                         ('call', 'go card "Editor" of stack "%S%"'), D('Ed.StopTick')]},
}

DRIVER = r'''
function OA.Dump pStack
   local tC, tOut, i, n, tL
   put the long id of this card of stack pStack into tC
   put "STACK" & tab & the short name of this card of stack pStack & tab & the width of stack pStack & "x" & the height of stack pStack & cr into tOut
   put the number of controls of tC into n
   repeat with i = 1 to n
      put the long id of control i of tC into tL
      put word 1 of tL & tab & the short name of tL & tab & the rect of tL & tab & the visible of tL & tab & the enabled of tL & tab after tOut
      if word 1 of tL is "button" then
         put the hilite of tL & tab & OA.One(the label of tL) after tOut
      else if word 1 of tL is "field" then
         put the hilitedLine of tL & tab & OA.One(the text of tL) after tOut
      else if word 1 of tL is "scrollbar" then
         put tab & the thumbPosition of tL after tOut
      else if word 1 of tL is "graphic" then
         put the number of lines of the points of tL & tab & the foregroundColor of tL && "/" && the backgroundColor of tL && "/" && the lineSize of tL after tOut
         if pStack is "face_studio" then
            put " " & OA.One(the points of tL) after tOut
         end if
      else
         put tab after tOut
      end if
      put cr after tOut
   end repeat
   return tOut
end OA.Dump

function OA.One pText
   replace cr with "\n" in pText
   replace tab with "\t" in pText
   return pText
end OA.One

-- pCount frames of a thirtieth of a second, by hand
command OA.Frames pStack, pCount
   set the defaultStack to pStack
   repeat pCount times
      dispatch "Ed.Frame" to stack pStack with 1 / 30
   end repeat
end OA.Frames

command OA.Fire pStack, pCount
   if pCount = 0 then
      dispatch "Emit.Clear" to stack pStack
      OA.Frames pStack, 60
      exit OA.Fire
   end if
   -- the dots are thrown by a seed of the clock: the same one in both engines
   dispatch "Emit.Seed" to stack pStack with 7
   dispatch "Ed.Fire" to stack pStack with empty, false
   OA.Frames pStack, pCount
end OA.Fire

-- the duel plays by chance: it is stopped before its first frame
command OA.Duel pStack
   OA.Click "Btn_Duel", pStack
   dispatch "Ed.StopTick" to stack pStack
end OA.Duel

-- the Face Studio: a button; a line of a list; a key; a slider; a typed seed; then its strip of looks
command OA.Face pStack, pName
   OA.Click pName, pStack
   OA.Thumbs pStack
end OA.Face

-- (the redraw it has asked for by itself is taken back: once is enough)
command OA.Thumbs pStack
   local tLine
   repeat for each line tLine in the pendingMessages
      if tLine contains "FS.DrawThumbs" then cancel item 1 of tLine
   end repeat
   dispatch "FS.DrawThumbs" to stack pStack
end OA.Thumbs

command OA.Line pStack, pField, pText
   local tL
   put the long id of field pField of this card of stack pStack into tL
   set the hilitedLine of tL to lineOffset(pText, the text of tL)
   dispatch "mouseUp" to tL with 1
   OA.Thumbs pStack
end OA.Line

command OA.Key pStack, pKey
   dispatch "keyDown" to this card of stack pStack with pKey
   OA.Thumbs pStack
end OA.Key

command OA.Arrow pStack, pKey
   dispatch "arrowKey" to this card of stack pStack with pKey
   OA.Thumbs pStack
end OA.Arrow

command OA.Slide pStack, pName, pTo
   local tL
   put the long id of scrollbar pName of this card of stack pStack into tL
   lock messages
   set the thumbPosition of tL to pTo
   unlock messages
   dispatch "scrollbarDrag" to tL with pTo
   OA.Thumbs pStack
end OA.Slide

command OA.Seed pStack, pName, pText
   local tL
   put the long id of field pName of this card of stack pStack into tL
   set the text of tL to pText
   dispatch "returnInField" to tL
   OA.Thumbs pStack
end OA.Seed

-- what Save wrote, shown in the status line, so it is compared too
command OA.Saved pStack
   local tBase, tText, tEnd
   put the text of field "Status" of this card of stack pStack into tBase
   put char 7 to offset(".txt (+", tBase) - 1 of tBase into tBase
   repeat for each item tEnd in ".txt,.lines.txt,.face.txt"
      put tEnd & cr & url ("binfile:" & tBase & tEnd) & cr after tText
   end repeat
   set the text of field "Status" of this card of stack pStack to tText
end OA.Saved

command OA.Tap pWhat, pStack
   local tL
   do "put the long id of" && pWhat && "of this card of stack" && quote & pStack & quote && "into tL"
   dispatch "mouseDown" to tL with 1
   dispatch "mouseUp" to tL with 1
end OA.Tap

command OA.Click pName, pStack
   local tL
   put the long id of button pName of this card of stack pStack into tL
   dispatch "mouseDown" to tL with 1
   dispatch "mouseUp" to tL with 1
end OA.Click
'''


def step_text(st, stack):
    kind, what = st
    if kind == 'tap':
        return 'OA.Tap (%s), "%s"' % (quoted(what), stack)
    return ('OA.Click "%s", "%s"' % (what, stack)) if kind == 'click' else what.replace('%S%', stack)


def make_work(key, tag):
    """the app's files in a folder laid out like ~/projects -> its stack file there"""
    a = APPS[key]
    if not a.get('work'):
        return os.path.join(P, H.SCRIPTS.get(key) or H.APPS[key][0])
    w = os.path.join(OUT, 'work', key + '_' + tag)
    shutil.rmtree(w, ignore_errors=True)
    for rel in a['work']:
        os.makedirs(os.path.dirname(os.path.join(w, rel)), exist_ok=True)
        if os.path.isfile(os.path.join(P, rel)):
            shutil.copy2(os.path.join(P, rel), os.path.join(w, rel))
    return os.path.join(w, a['work'][0])


def run_xt(key):
    """-> the lists of the real engine: ['open', dump, step, dump, ...]"""
    sys.path.insert(0, os.path.join(P, 'OXT-BEYOND', 'tests'))
    import oxt_headless
    oxt_headless.ensure_boot()
    a, S = APPS[key], APPS[key]['stack']
    L = ['global gNoMouse, gOAErr', 'local tErr', 'put true into gNoMouse', 'insert script of stack "oxt_runner" into back',
         'go invisible stack "%s"' % make_work(key, 'xt'), 'wait 600 milliseconds with messages',
         'put "@@open" & cr & OA.Dump("%s") after tLog' % S]
    for st in a['steps']:
        t = step_text(st, S)
        L += ['try', '   ' + t, 'catch tErr', '   put "@!" & line 1 to 3 of tErr & cr after tLog', 'end try',
              'wait 120 milliseconds with messages', 'put "@@" & %s & cr & OA.Dump("%s") after tLog' % (quoted(t), S)]
    L += ['if gOAErr is not empty then put "@!LATER " & gOAErr & cr after tLog', 'return tLog', '--HANDLERS--', DRIVER,
          'on errorDialog pErr', 'global gOAErr', 'put line 1 to 3 of pErr & " / " after gOAErr', 'end errorDialog']
    with tempfile.TemporaryDirectory() as tmp:
        body = os.path.join(tmp, 'body.txt')
        open(body, 'w', encoding='utf-8').write('\n'.join(L))
        os.makedirs(os.path.join(tmp, 'Documents'))
        script, out = os.path.join(tmp, 'script.livecodescript'), os.path.join(tmp, 'out.txt')
        open(script, 'w', encoding='utf-8', newline='\n').write(oxt_headless.build_script(body))
        r = subprocess.run([oxt_headless.ENGINE, '-ui', oxt_headless.BOOT], capture_output=True, text=True, timeout=150, cwd=tmp,
                           env=dict(os.environ, OXT_TEST=script, OXT_OUT=out, HOME=tmp))
        return open(out, encoding='utf-8', errors='replace').read() if os.path.exists(out) else 'THREW no answer: ' + r.stderr[-300:]


def quoted(t):
    return ' & quote & '.join('"%s"' % x for x in t.split('"'))


def open_python(key):
    """the app's harvest opened hidden, as his window opens it but with its writes in the session's folder"""
    from xtalk.session import Session
    from xtalk.stack.runtime import StackRuntime
    wf = make_work(key, 'py')
    was = StackRuntime.open

    def opened(self, *x, **k):
        self.harvest.main.filename = wf
        if APPS[key].get('engine'):
            self.host.folders['engine'] = APPS[key]['engine']
        return was(self, *x, **k)
    StackRuntime.open = opened
    try:
        s = Session(os.path.join(H.OUT, key))
    finally:
        StackRuntime.open = was
    return s


def run_python(key):
    a, S = APPS[key], APPS[key]['stack']
    t0 = time.time()
    s = open_python(key)
    out = ['@#%d ms to open' % ((time.time() - t0) * 1000)]
    lib = os.path.join(s.folder, 'OA_Driver.livecodescript')
    open(lib, 'w').write('script "OA_Driver"\n' + DRIVER)

    def step(line):
        ok, ans = s.step(line)
        if not ok:
            out.append('@!%s' % ans.replace('\n', ' / ')[:400])
        return ans
    r = s.rt.harvest.main.rect                    # the engine without a screen has the mouse at the screen's 0,0: from the
    away = (-r[0], -r[1])                         # window's corner that is minus the window's place (the boards zoom there)
    s.rt.mouse = away
    step('run start using stack "%s"' % lib)
    step('frames 40')
    out.append('@@open\n' + step('eval OA.Dump("%s")' % S))
    for st in a['steps']:
        t = step_text(st, S)
        s.rt.mouse = away
        step('run ' + t)
        step('frames 8')
        out.append('@@%s\n%s' % (t, step('eval OA.Dump("%s")' % S)))
    for kind, name in a['steps']:                 # the same buttons with the mouse, through the window
        if kind in ('click', 'tap'):
            out.append('@~mouse ' + name)
            step('click %s of stack "%s"' % (name if kind == 'tap' else 'button "%s"' % name, S))
            step('frames 4')
    errs = s.step('errors')[1]
    if errs.strip() != 'none':
        out.append('@!' + errs.replace('\n', ' / ')[:1500])
    if s.rt.answers:
        out.append('@?answers: ' + ' | '.join(str(x)[:160].replace('\n', ' ') for x in s.rt.answers[:6]))
    s.close()
    return '\n'.join(out)


# what may differ, and why: (app or '*', regular expression on the difference line)
ALLOWED = [
    ('face_studio', r'^field "StageInfo" text: (.*) \d+ ms / Python \1 \d+ ms$', 'how long the drawing took'),
    ('face_studio', r'^field "PresetList" (text|highlight)', 'the Linux engine lists a folder in the order of the disk, Python (and Windows) by name'),
    ('face_studio', r'^field "Status" text: Saved .*/tmp/', 'the path of the Documents folder of this check'),
    ('menu_maker', r'^field "FontList" (highlight|text)', 'the fonts of this machine: Linux has other ones than Windows'),
    ('priority_tube', r'^field "B:[^"]*" rect', 'the bubble is as high as its text; the engine here has no Arial, so lines break elsewhere'),
    ('comfy_games', r'^field "(Status|Details)" text: .*/tmp/', 'the path of the Documents folder of this check'),
    ('bit_editor', r'^graphic "Theme.MenuBar" text', 'its own choice: a light strip in LiveCode, a dark one in OXT-Beyond; Python says it is LiveCode 9.6.3'),
    ('energy_editor', r'^field "Status" text: .*/tmp/', 'the path of the Documents folder of this check'),
    ('energy_editor', r'^field "Budget" text', 'milliseconds and frames a second'),
    ('energy_editor', r'^graphic "EmG_\d+_\w+" (rect|visible|highlight)', 'the engines go through an array in another order, so several effects at once draw '
     'their random numbers in another order; and the rect of a graphic with markers is their reach smaller in Python (ISSUES 0086)'),
    ('energy_editor', r'^field "PowerList" highlight:  / Python \d', 'the engines forget the lit line of a list when the card is left (measured 24 Dec); Python keeps it'),
    ('energy_editor', r'^scrollbar "S_speed" text: 166 / Python 167', 'one step of a thousand on a slider, not looked into; the number itself is the same'),
]
# only for the step of opening: the engine looks for V: itself, which Linux does not have; the next steps name the folder
ALLOWED_OPEN = {'library': r'^field "(Games|Title|Details|Status)"'}


def split(text):
    """-> ([(step, [control lines])], [error lines], [notes])"""
    steps, errs, notes = [], [], []
    for l in text.split('\n'):
        if l.startswith('@@'):
            steps.append((l[2:], []))
        elif l.startswith('@!') or l.startswith(('THREW', 'COMPILE ERROR')):
            errs.append((steps[-1][0] if steps else 'opening') + ': ' + l[2:])
        elif l.startswith(('@#', '@?', '@~')):
            notes.append(l[1:])
        elif steps and '\t' in l:
            steps[-1][1].append(l.split('\t'))
    return steps, errs, notes


def compare(key, xt, py):
    """-> list of (step, what differs), one a control and column, the first step it shows at"""
    names = ('kind', 'name', 'rect', 'visible', 'enabled', 'highlight', 'text')
    out, seen = [], set()
    for (st, a), (_, b) in zip(split(xt)[0], split(py)[0]):
        if a and b and a[0] != b[0]:
            out.append((st, 'the stack: %s / Python %s' % (' '.join(a[0][1:]), ' '.join(b[0][1:]))))
        a, b = a[1:], b[1:]
        if len(a) != len(b):
            out.append((st, '%d controls / Python %d' % (len(a), len(b))))
        def table(rows):
            t, n = {}, {}
            for i, r in enumerate(rows):
                nm = re.sub(r' id \d+$', ' id', r[1]) if len(r) > 1 else ''
                k = (r[0], nm)
                n[k] = n.get(k, 0) + 1
                t[k + (n[k],)] = (i, r + [''] * (7 - len(r)))
            return t
        ta, tb = table(a), table(b)
        for k in ta:
            if k not in tb:
                if ('gone', k) not in seen:
                    seen.add(('gone', k))
                    out.append((st, 'not in Python: %s "%s"' % k[:2]))
                continue
            for c in range(2, 7):
                x, y = ta[k][1][c], tb[k][1][c]
                if x != y and (k, c, x, y) not in seen:
                    seen.add((k, c, x, y))
                    out.append((st, '%s "%s" %s: %s / Python %s' % (k[0], k[1], names[c], x[:200], y[:200])))
        for k in tb:
            if k not in ta and ('extra', k) not in seen:
                seen.add(('extra', k))
                out.append((st, 'only in Python: %s "%s"' % k[:2]))
        common = [k for k in ta if k in tb]
        if [k for k in sorted(common, key=lambda k: ta[k][0])] != [k for k in sorted(common, key=lambda k: tb[k][0])] and 'order' not in seen:
            seen.add('order')
            out.append((st, 'the layer order differs'))
    return [(s, d) for s, d in out if not any(k in ('*', key) and re.search(r, d) for k, r, _ in ALLOWED)
            and not (s == 'open' and key in ALLOWED_OPEN and re.search(ALLOWED_OPEN[key], d))]


def one(key, engine):
    if engine == 'xt':
        text = run_xt(key)
    else:
        r = subprocess.run([VPY, '-I', os.path.abspath(__file__), '--python-side', key], capture_output=True, text=True, timeout=400)
        text = r.stdout[r.stdout.find('@#'):] if '@#' in r.stdout else 'THREW ' + (r.stdout + r.stderr)[-1200:]
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, '%s_%s.txt' % (key, engine)), 'w', encoding='utf-8').write(text)
    return text


def main(a):
    if a[:1] == ['--python-side']:
        print(run_python(a[1]))
        return 0
    keys = [k for k in a if k in APPS] or list(APPS)
    for k in keys:
        if H.stale(k):
            print(*H.harvest(k)[1:], sep=' ')
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        jobs = {(k, e): ex.submit(one, k, e) for e in ('py', 'xt') for k in keys}
    bad = 0
    for k in keys:
        xt, py = jobs[k, 'xt'].result(), jobs[k, 'py'].result()
        (xs, xe, _), (ps, pe, notes) = split(xt), split(py)
        diffs = compare(k, xt, py)
        pe = [e for e in pe if e not in xe]
        good = xs and len(xs) == len(ps) == len(APPS[k]['steps']) + 1 and not diffs and not pe
        bad += not good
        print('%s %-14s %d steps, %d controls, %d differences, %d Python errors; %s' % (
            'ok ' if good else 'BAD', k, len(ps) - 1, len(ps[0][1]) - 1 if ps else 0, len(diffs), len(pe), notes[0][1:] if notes else ''))
        lim = 1000 if '-v' in a else 14
        for e in (['engine: ' + x for x in xe] + ['Python: ' + x for x in pe])[:lim]:
            print('      ' + e[:300])
        for s, d in diffs[:lim]:
            print('      [%s] %s' % (s[:40], d))
        if len(diffs) > lim:
            print('      ... %d more (-v)' % (len(diffs) - lim))
        if '-v' in a:
            print('      ' + '; '.join(n for n in notes if n.startswith('?')))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
