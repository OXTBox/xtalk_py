#!/usr/bin/env python3
"""Our own eight apps in the Python window (tg-09), hidden.

    .venv/bin/python -I tests/test_own_apps.py

1. tools/own_apps_check.py: every app opened from today's stack, its main buttons pressed, every control compared with the
   real engine after each step.
2. What the engine without a screen can not do, in Python alone: menus picked, tabs clicked, Play, and signs like the stars drawn.
"""
import concurrent.futures, os, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import own_apps_check as O                                    # noqa: E402

bad, n = [], 0


def ck(what, got, want=True):
    global n
    n += 1
    if got != want:
        bad.append(what)
        print('FAIL %s: got %r, want %r' % (what, got, want))


def ev(s, expr):
    ok, ans = s.step('eval ' + expr)
    return ans if ok else 'ERROR ' + ans


def clean(s, app):
    ck(app + ': no script errors', s.step('errors')[1], 'none')
    s.close()


def maker():
    s = O.open_python('menu_maker')
    S = ' of stack "Menu_Screen_Maker"'
    s.step('frames 20')
    o = s.rt.host.resolve('button "Layers Tab Menu"' + S)
    for i, (word, group) in enumerate((('Game', 'Game_Properties_Group'), ('Menu', 'Menu_Properties_Group'),
                                       ('Overlay', 'Overlay_Properties_Group'), ('Script', 'Script_Properties_Group'))):
        _, a, b = s.rt.tab_boxes(o)[0][i]
        s.step('click %d,%d' % ((a + b) // 2, o.rect[1] + 8))
        s.step('frames 3')
        ck('Maker: a click on the tab %s shows its controls' % word, ev(s, 'the visible of group "%s" of card "Maker"%s' % (group, S)), 'true')
    _, a, b = s.rt.tab_boxes(o)[0][1]
    s.step('click %d,%d' % ((a + b) // 2, o.rect[1] + 8))
    # the owner's four of 23 Dec: the list picks, a right click makes it a field, what is typed is the menu's
    li = s.rt.host.resolve('field "List" of card "Maker"' + S)
    x, y = li.rect[0] + 20, li.rect[1] + 46
    s.step('click %d,%d' % (x, y))
    ck('Maker: a click on the list picks its line', ev(s, 'the text of field "LineNow" of card "Maker"' + S), '3 of 6')
    s.rt.mouse_up(x, y, 3, down_on=s.rt.mouse_down(x, y, 3))
    ck('Maker: a right click makes the list a field', ev(s, 'the lockText of field "List" of card "Maker"' + S), 'false')
    s.step('click %d,%d' % (x, y))
    s.step('type Q')
    ck("Maker: what is typed is the menu's", 'Q' in ev(s, 'Screens.MenuList(value("Mk.Menu()", stack "Menu_Screen_Maker"))').split('\n')[2])
    s.rt.mouse_up(x, y, 3, down_on=s.rt.mouse_down(x, y, 3))
    ck('Maker: and a right click back', ev(s, 'the listBehavior of field "List" of card "Maker"' + S), 'true')
    # an overlay's line has the same name as the menu's: the click is the overlay's
    here = os.path.join(s.rt.host.folders['home'], 'Overlay_example.txt')
    shutil.copy(os.path.expanduser('~/projects/LIB_SCREENS/Data/Default/MyGame/Screens/Overlay_example.txt'), here)
    s.rt.dialog_answers = [here]
    _, a, b = s.rt.tab_boxes(o)[0][2]
    s.step('click %d,%d' % ((a + b) // 2, o.rect[1] + 8))
    s.step('click button "OverlayLoad"' + S)
    s.step('frames 5')
    g = next(c for c in s.rt.default_stack.current.children if c.name == 'ScreensOverlay')
    r = next(c for c in g.flat() if c.name == 'ScreensMenu_1').rect
    s.step('click %d,%d' % ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2))
    s.step('frames 20')
    ck("Maker: a click on the overlay is the overlay's", 'put 6 * 7 -> 42' in ev(s, 'value("sSay", stack "Menu_Screen_Maker")'))
    # games picked one after the other: no error (the target and the long owner, while a game is the defaultStack)
    _, a, b = s.rt.tab_boxes(o)[0][0]
    s.step('click %d,%d' % ((a + b) // 2, o.rect[1] + 8))
    gl = s.rt.host.resolve('field "GameList" of card "Maker"' + S).rect
    for dy in (60, 100):
        s.step('click %d,%d' % (gl[0] + 40, gl[1] + dy))
        s.step('frames 20')
    ck('Maker: a picked game plays, no script errors', s.step('errors')[1], 'none')
    _, a, b = s.rt.tab_boxes(o)[0][1]
    s.step('click %d,%d' % ((a + b) // 2, o.rect[1] + 8))
    for button, pick, field in (('Anchor', 'Top Left', 'Anchor'), ('Frame', None, None), ('Effects', None, None), ('Pictures', None, None),
                                ('Does', None, None), ('Needs', None, None), ('Each', None, None), ('FileMenu', 'About', None)):
        k = len(s.rt.menus)
        s.rt.menu_choices = [pick] if pick else []
        s.step('click button "%s"%s' % (button, S))
        s.step('frames 4')
        ck('Maker: %s opens its menu' % button, len(s.rt.menus) > k and len(s.rt.menus[-1][1]) > 1)
        if field:
            ck('Maker: %s takes the pick' % button, pick in ev(s, 'the label of button "%s" of card "Maker"%s' % (field, S)))
    s.step('run create button "HandPick"')
    s.step('run global gHP;;set the style of button "HandPick" to "menu";;set the menuMode of button "HandPick" to "option";;'
           'set the text of button "HandPick" to "One" & cr & "Two";;set the script of button "HandPick" to "on menuPick a, b" & cr & '
           '"global gHP" & cr & "put a & comma & b & slash after gHP" & cr & "end menuPick"')
    s.rt.menu_choices = ['Two']
    s.step('click button "HandPick"')
    ck('a pick from an option menu: one menuPick, new and old', ev(s, 'gHP'), 'Two,One/')
    s.step('run delete button "HandPick"')
    ck('Maker: File > About shows the About card', ev(s, 'the short name of this card' + S), 'About')
    clean(s, 'Maker')


def second_copy(key, args, app):
    """what PLAY starts: the app again with -game and the game, which must be playing after a few seconds"""
    import time
    import xtalk.interp as I
    was = list(I.ARGS)
    I.ARGS[:] = args
    try:
        s = O.open_python(key)
        t = time.time()
        while time.time() - t < 6:
            s.step('frames 10')
        up = [x.name for x in s.rt.harvest.stacks if x.name.startswith('Play ')]
        ck(app + ': the second copy has the game open', len(up), 1)
        ck(app + ': the second copy, no script errors', s.step('errors')[1], 'none')
        s.close()
    finally:
        I.ARGS[:] = was


def press_play(s, stack):
    """PLAY as in his window (the platform is Win32 there) -> what the second copy is started with"""
    sent = []
    s.rt.host.platform = 'Win32'
    s.rt.on_self_launch = lambda args: sent.append([str(x) for x in args]) or ''
    s.rt.start_programs = True
    s.step('click button "Play" of stack "%s"' % stack)
    s.rt.start_programs = False
    return sent[0] if sent else []


def comfy():
    s = O.open_python('comfy_games')
    s.step('frames 20')
    v = s.view
    if v is not None:
        f = v.symbols('\u2726\u2727', 14)
        if f is not None:                      # None: no symbol font on this computer
            from pyray import get_glyph_index
            ck('Comfy: the stars have signs of their own', len({get_glyph_index(f, ord(c)) for c in '?\u2726\u2727'}), 3)
    args = press_play(s, 'ComfyGames')
    ck('Comfy: PLAY starts the picked game', args[:1] == ['-game'] and 'Vibecode3D_Play_Comfy' in args[1])
    clean(s, 'Comfy')
    if args:
        second_copy('comfy_games', args, 'Comfy')


def bit():
    s = O.open_python('bit_editor')
    S = ' of stack "BitEditor"'
    s.step('frames 5')
    for b in ('File', 'Edit', 'Bit', 'Grid', 'Mesh', 'Scene', 'Tiles', 'View', 'Help'):
        k = len(s.rt.menus)
        s.rt.menu_choices = []
        s.step('click button "%s"%s' % (b, S))
        ck('BitEditor: the %s menu opens' % b, len(s.rt.menus) > k and len(s.rt.menus[-1][1]) > 1)
    # the list and its Filter (24 Dec, ISSUES 0102): a click shows its glyph, also scrolled and filtered
    info = lambda: ' '.join(ev(s, 'line 1 of field "Info"' + S).split()[:2])
    lines = lambda: ev(s, 'the number of lines of field "Glyphs"' + S)
    top = lambda: ev(s, 'the vScroll of field "Glyphs"' + S)
    ck('BitEditor: it opens with the chosen glyph in sight', top(), str(32 * 19))
    s.step('run set the vScroll of field "Glyphs"%s to 0' % S)
    s.step('frames 3')
    s.step('click 78,458')
    ck('BitEditor: a click in the list shows that glyph', info(), 'GLYPH 5')
    s.step('run set the vScroll of field "Glyphs"%s to 1200' % S)
    s.step('frames 3')
    s.step('click 78,458')
    ck('BitEditor: also in a scrolled list', info(), 'GLYPH 68')
    s.step('click field "Filter"' + S)
    s.step('type 65')
    ck('BitEditor: the Filter shows two lines, from the top', (lines(), top()), ('2', '0'))
    s.step('click 78,367')
    ck('BitEditor: a click in the filtered list', info(), 'GLYPH 65')
    s.step('click field "Filter"' + S)
    s.step('key backspace')
    s.step('key backspace')
    n = int(float(top()))
    ck('BitEditor: the Filter emptied: every line, the chosen glyph in sight', (lines(), 65 * 19 - 200 < n <= 65 * 19), ('256', True))
    # Help and the Pack window: floating windows over the editor (24 Dec, ISSUES 0103)
    rt, H = s.rt, ' of stack "Help BitEditor"'
    names = lambda: [f.name for f in rt.floats]
    page = lambda: ev(s, 'line 1 of field "HelpPage"' + H)

    def on(f, d, dx, dy):
        r = rt.host.resolve(d + ' of stack "%s"' % f.name).rect
        s.step('click %d,%d' % (f.float_at[0] + r[0] + dx, f.float_at[1] + r[1] + dy))
        s.step('frames 3')
    rt.menu_choices = ['What Is a Pack?']
    s.step('click button "Help"' + S)
    s.step('frames 3')
    ck('BitEditor: Help > What Is a Pack? opens the page', (names(), page()), (['Help BitEditor'], 'Open Pack'))
    ck('BitEditor: and the editor stays the stack in front', rt.default_stack.name, 'BitEditor')
    f = rt.floats[-1]
    on(f, 'field "HelpFind"', 20, 8)
    s.step('type ladder')
    s.step('frames 3')
    ck('BitEditor: Help finds pages by a word', ev(s, 'field "HelpIndex"' + H), 'Doors\nOpen Pack')
    on(f, 'field "HelpIndex"', 30, 10)
    ck('BitEditor: a click in the index', page(), 'Doors')
    on(f, 'button "Back"', 20, 8)
    ck('BitEditor: Back', page(), 'Open Pack')
    x, y = f.float_at
    rt.mouse_down(x + 100, y - 10)
    rt.mouse_move(200, 300)
    rt.mouse_up(200, 300, down_on=None)
    ck('BitEditor: the help window moves by its bar', (f.float_at[0], f.float_at[1]) != (x, y))
    s.step('run dispatch "Ed.OpenPack" to stack "BitEditor" with "%s/LIB_BIT/editor/maps/two_rooms/two_rooms.cellpack"' % os.path.dirname(ROOT))
    s.step('frames 3')
    ck('BitEditor: Open Pack shows the Pack window', names(), ['Help BitEditor', 'BitEditorPack'])
    f = rt.floats[-1]
    s.step('click %d,%d' % (f.float_at[0] + f.width - 10, f.float_at[1] - 10))
    ck('BitEditor: its close box closes it', names(), ['Help BitEditor'])
    rt.dialog_answers, rt.menu_choices = ['Turn on'], ['AI port']
    s.step('click button "Help"' + S)
    s.step('frames 3')
    ck('BitEditor: the AI port says it needs OXT-Beyond', 'open BitEditor in OXT-Beyond' in ev(s, 'field "Status"' + S))
    clean(s, 'BitEditor')


def energy():
    """the Energy Editor as a person uses it: the mouse and the keys through the window (em-01, 24 Dec)"""
    s = O.open_python('energy_editor')
    rt = s.rt
    S = ' of stack "energy_editor"'
    s.step('frames 20')
    V = lambda e: ev(s, 'value("%s", stack "energy_editor")' % e)
    text = lambda n: ev(s, 'the text of field "%s" of card "Editor"%s' % (n, S))
    rect = lambda d: rt.host.resolve(d + ' of card "Editor"' + S).rect
    mid = lambda r: ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)

    def list_line(n):
        r = rect('field "PowerList"')
        s.step('click %d,%d' % (r[0] + 30, r[1] + 3 + 14 * n - 7))

    # powers: keys, the list, the arrows in it; picking one changes nothing in it
    s.step('key 3')
    ck('Energy: key 3 picks the third power', V('sPower'), 'fire ball')
    before = ev(s, 'Power.Text("heat wave")')
    list_line(7)
    ck('Energy: a click in the list picks', V('sPower'), 'heat wave')
    ck('Energy: picking changes nothing in the power', ev(s, 'Power.Text("heat wave")'), before)
    s.step('key down')
    s.step('frames 4')
    ck('Energy: the arrow down in the list picks the next', V('sPower'), 'lightning strike')
    for _ in range(3):
        s.step('key up')
    s.step('frames 4')
    ck('Energy: three times up', V('sPower'), 'fire burst')
    s.step('key 3')
    ck('Energy: the number keys still pick after the list had a click', V('sPower'), 'fire ball')
    # Space: a tap fires; held, a beam lasts and a ball charges until it is let go
    s.step('key space')
    s.step('frames 25')
    ck('Energy: Space fires', int(ev(s, 'item 1 of Emit.Counts()')) > 0)
    s.step('frames 200')
    ck('Energy: and it ends', ev(s, 'item 1 of Emit.Counts()'), '0')
    s.step('key 4')
    ck('Energy: key 4 is the beam', V('sPower'), 'fire beam')
    rt.test_keys = [32]
    rt.type_char(' ')
    s.step('frames 120')
    ck('Energy: Space held, the beam lasts', V('sHeld') != '')
    rt.test_keys = []
    s.step('frames 90')
    ck('Energy: let go, it ends', (V('sHeld'), ev(s, 'item 1 of Emit.Counts()')), ('', '0'))
    s.step('click 600,200')
    s.step('frames 12')
    ck('Energy: a click on the stage fires there', V('sCastTo'), '600,200')
    s.step('click button "Btn_Clear"' + S)
    for k, n in (('h', 'true'), ('h', 'false')):
        s.step('key ' + k)
        ck('Energy: H, the help is there: ' + n, ev(s, 'the visible of field "Help"' + S), n)
    # sliders and typed numbers
    s.step('key 3')
    s.step('click graphic "TabBtn_MOTION"' + S)
    ck('Energy: a tab shows its rows', (ev(s, 'the visible of group "Tab_MOTION"' + S), ev(s, 'the visible of group "Tab_LOOK"' + S)), ('true', 'false'))
    r = rect('scrollbar "S_speed"')
    rt.drag(mid(r), (r[2] - 2, mid(r)[1]))
    ck('Energy: a slider dragged to its end', (ev(s, 'Power.Get("fire ball", "speed")'), text('N_speed')), ('2000', '2000'))
    s.step('click field "N_speed"' + S)
    rt.sel = (0, len(rt.focused.text)) if rt.focused is not None else rt.sel
    s.step('type 3')
    s.step('type 45\\n')
    ck('Energy: a typed number, and the digits picked no power', (ev(s, 'Power.Get("fire ball", "speed")'), V('sPower')), ('345', 'fire ball'))
    s.step('click field "R_speed"' + S)
    ck("Energy: a click on the row's name undoes it", ev(s, 'Power.Get("fire ball", "speed")') != '345')
    s.step('click field "CostTable"' + S)
    f = rt.focused
    at = f.text.index('\t15\t') + 1
    rt.sel = (at, at + 2)
    s.step('type 77')
    s.step('click button "Btn_Clear"' + S)
    rt.set_focus(None)
    s.step('frames 3')
    ck('Energy: a cost typed in the table', ev(s, 'Power.Get("ball lightning", "cost")'), '77')
    ck('Energy: the slider SPEED slows it', (rt.drag(mid(rect('scrollbar "Slow"')), (rect('scrollbar "Slow"')[0] + 1, mid(rect('scrollbar "Slow"'))[1])), V('sSlow'))[1], '0.1')
    rt.drag((rect('scrollbar "Slow"')[0] + 6, mid(rect('scrollbar "Slow"'))[1]), (rect('scrollbar "Slow"')[2] - 1, mid(rect('scrollbar "Slow"'))[1]))
    ck('Energy: and back', V('sSlow'), '1')
    s.step('key escape')
    ck('Energy: Escape pauses', (V('sPaused'), ev(s, 'the visible of field "PauseNote"' + S)), ('true', 'true'))
    s.step('frames 25')
    s.step('key escape')
    ck('Energy: and goes on', V('sPaused'), 'false')
    s.step('frames 25')
    # menus and their check marks
    for m in ('Power', 'Element', 'Form', 'View', 'Help'):
        k = len(rt.menus)
        rt.menu_choices = []
        s.step('click graphic "Menu_%s"%s' % (m, S))
        ck('Energy: the menu %s opens' % m, len(rt.menus) > k and len(rt.menus[-1][1]) > 1)
    rt.menu_choices = ['plasma']
    s.step('click graphic "Menu_Element"' + S)
    ck('Energy: an element picked', ev(s, 'Power.Get("fire ball", "element")'), 'plasma')
    rt.menu_choices = ['Grid']
    s.step('click graphic "Menu_View"' + S)
    ck('Energy: View > Grid', ev(s, 'the visible of graphic "Grid"' + S), 'false')
    # the console: F4, a word filled in, a line run, dragged by its bar with all that is in it, Escape gives the keys back
    s.step('key f4')
    s.step('frames 3')
    ck('Energy: F4 shows the console and gives it the keys', (ev(s, 'the visible of group "Console"' + S), rt.focused is not None and rt.focused.name), ('true', 'ConIn'))
    s.step('type put 6 * 7\\n')
    ck('Energy: a line runs', text('ConOut').split('\n')[-1], '42')
    s.step('type Ed.Select "sound wave"\\n')
    ck("Energy: the editor's own handlers run", V('sPower'), 'sound wave')
    r, i = rect('graphic "ConBar"'), rect('field "ConIn"')
    rt.drag((r[0] + 100, r[1] + 9), (r[0] + 40, r[1] - 191))
    r2, i2 = rect('graphic "ConBar"'), rect('field "ConIn"')
    ck('Energy: the console is dragged by its bar, its line with it', (r2[0] - r[0], r2[1] - r[1], i2[0] - i[0], i2[1] - i[1]), (-60, -200, -60, -200))
    s.step('click field "ConIn"' + S)
    s.step('key escape')
    s.step('frames 25')
    s.step('key 1')
    ck('Energy: Escape gives the keys back, no pause', (V('sPower'), V('sPaused is true')), ('ball lightning', 'false'))
    s.step('click button "ConClose"' + S)
    ck('Energy: X hides the console', ev(s, 'the visible of group "Console"' + S), 'false')
    # save, the duel and back
    s.step('click button "Btn_Copy"' + S)
    s.step('click button "Btn_Save"' + S)
    ck('Energy: Save says where', text('Status').startswith('Saved ball lightning 2 to '))
    ck('Energy: a file is there', [x for d in os.walk(os.path.join(s.folder, 'files')) for x in d[2] if x.endswith('.power.txt')], ['ball_lightning_2.power.txt'])
    s.step('click button "Btn_Duel"' + S)
    s.step('frames 120')
    ck('Energy: the duel runs', ('error' in ev(s, 'the text of field "Du_Info" of card "Duel"' + S), ev(s, 'the short name of this card' + S)), (False, 'Duel'))
    s.step('run go card "Editor"' + S)
    s.step('frames 5')
    s.step('click button "Btn_Fire"' + S)
    s.step('frames 25')
    ck('Energy: back from the duel it fires again', int(ev(s, 'item 1 of Emit.Counts()')) > 0)
    ck('Energy: no error in a frame', 'error' in text('Status'), False)
    # the AI port: on or a reason in the status line, never an error window
    rt.menu_choices, rt.dialog_answers = ['AI port'], ['Turn on']
    s.step('click graphic "Menu_Help"' + S)
    s.step('frames 5')
    ck('Energy: AI port: the reason it can not, in the status line', 'no sockets in the Python runtime' in text('Status'))
    clean(s, 'Energy')


def face():
    """the Face Studio as a person uses it: the mouse and the keys through the window (fa-01, 24 Dec)"""
    s = O.open_python('face_studio')
    rt = s.rt
    S = ' of stack "face_studio"'
    s.step('frames 20')
    V = lambda e: ev(s, 'value("%s", stack "face_studio")' % e)
    text = lambda n: ev(s, 'the text of field "%s"%s' % (n, S))
    pts = lambda n='FaceLines': ev(s, 'the points of graphic "%s"%s' % (n, S))
    rect = lambda d: rt.host.resolve(d + S).rect
    mid = lambda r: ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
    click = lambda d: (s.step('click ' + d + S), s.step('frames 12'))

    def list_line(name, n):
        r = rect('field "%s"' % name)
        h = (float(ev(s, 'the formattedHeight of field "%s"%s' % (name, S))) - 6) / len(text(name).split('\n'))
        s.step('click %d,%d' % (r[0] + 30, r[1] + 3 + h * n - h / 2))
        s.step('frames 12')

    ck('Face: it opens with a face and every look drawn', (pts().count('\n') > 100, pts('Thumb_joins').count('\n') > 20), (True, True))
    list_line('LibList', 7)
    ck('Face: a click in the library shows that face', V('sName'), 'faces/ttrpg_wren.txt')
    list_line('LookList', 3)
    ck('Face: a click in the list of looks', (V('sLook'), text('StageInfo').split()[1]), ('lean', 'lean'))
    ck('Face: only its own settings show', (ev(s, 'the visible of scrollbar "Opt_level"' + S), ev(s, 'the visible of scrollbar "Opt_rings"' + S)), ('true', 'false'))
    s.step('click %d,%d' % mid(rect('graphic "ThumbBg_ridges"')))
    ck('Face: a click in the strip takes that look', V('sLook'), 'ridges')
    s.step('key 1')
    ck('Face: key 1', V('sLook'), 'mesh')
    s.step('key 0')
    ck('Face: key 0', V('sLook'), V('item 10 of FaceKit.Looks()'))
    s.step('key 1')
    # the maker
    click('button "Src_Maker"')
    ck('Face: the maker shows, the library goes', (ev(s, 'the visible of group "P_Maker"' + S), ev(s, 'the visible of group "P_Library"' + S)), ('true', 'false'))
    was = V('sExpr')
    s.step('key right')
    s.step('frames 4')
    ck('Face: the arrow right, another expression', V('sExpr') != was)
    s.step('key left')
    s.step('frames 4')
    ck('Face: and back', V('sExpr'), was)
    seed = V('sSeed')
    s.step('key r')
    ck('Face: R, a new face', V('sSeed') != seed and text('Seed') == V('sSeed'))
    s.step('click field "Seed"' + S)
    rt.sel = (0, len(rt.focused.text))
    s.step('type 12r3\\n')
    s.step('frames 4')
    ck('Face: a typed seed counts at Return, its letters are no keys', (V('sSeed'), V('sLook')), ('12r3', 'mesh'))
    rt.set_focus(None)
    before = pts()
    r = rect('scrollbar "R_slant"')
    rt.drag(mid(r), (r[2] - 1, mid(r)[1]))
    s.step('frames 12')
    ck('Face: a face slider dragged to its end', (text('RL_slant'), pts() != before), ('slant 2', True))
    r = rect('scrollbar "Opt_bulge"')
    rt.drag(mid(r), (r[0] + 1, mid(r)[1]))
    s.step('frames 12')
    ck('Face: a setting of the look dragged to its start', text('OptL_bulge'), 'bulge 0.00')
    click('button "Glow"')
    ck('Face: Glow off', ev(s, 'the visible of graphic "FaceGlow"' + S), 'false')
    click('button "Glow"')
    click('button "Colour"')
    ck('Face: Colour', ev(s, 'the foregroundColor of graphic "FaceLines"' + S), '64,224,255')
    # copy, save, a preset of one's own and back to it
    click('button "CopyLines"')
    ck('Face: Copy lines, the clipboard holds them', ev(s, 'the number of items of line 1 of the clipboardData["text"]'), '4')
    click('button "SaveFace"')
    ck('Face: Save says where', text('Status').startswith('Saved ') and 'maker_12r3' in text('Status'))
    rt.dialog_answers = ['my test face']
    click('button "SavePreset"')
    ck('Face: Preset + says so', text('Status'), 'Preset saved: mine/my_test_face')
    files = sorted(x for d in os.walk(os.path.join(s.folder, 'files')) for x in d[2] if 'maker_12r3' in x or 'preset' in x)
    ck('Face: four files are there', len(files), 4)
    mine, info = pts(), text('StageInfo').split()[:2]
    click('button "Src_Things"')
    list_line('ThingList', 2)
    ck('Face: a moon', V('sThing'), 'moon')
    s.step('key r')
    ck('Face: R in the things', V('sThingSeed') != '1')
    s.step('key 4')
    click('button "Src_Presets"')
    list_line('PresetList', len(text('PresetList').split('\n')))
    ck('Face: my own preset brings the very same face back', (text('StageInfo').split()[:2], pts() == mine), (info, True))
    click('button "Src_Depth"')
    ck('Face: the depth face', (V('sHasDepth'), pts().count('\n') > 100), ('true', True))
    clean(s, 'Face')


def boards():
    s = O.open_python('priority_tube')
    s.step('frames 20')
    first = ev(s, 'line 2 of value("sIdsNow()", stack "PriorityTube")')
    s.step('click field "B:%s" of stack "PriorityTube"' % first)
    ck('Tube: a click picks the bubble', ev(s, 'value("sSel", stack "PriorityTube")'), first)
    clean(s, 'Tube')
    s = O.open_python('project_map')
    s.step('frames 20')
    s.rt.menu_choices = []
    k = len(s.rt.menus)
    s.step('click field "P:LIB_GAMES" of stack "ProjectMap"')
    ck('Map: a click on a box opens its menu', len(s.rt.menus) > k)
    clean(s, 'Map')


def library():
    s = O.open_python('library')
    s.step('frames 10')
    n0 = s.rt.harvest.main
    if not os.path.isdir('/mnt/v/Program Files (x86)/Vibecode3D/vibeapps') and not os.path.isdir('V:/Program Files (x86)/Vibecode3D/vibeapps'):
        print('Library: no install on V: here, its games are not tried')
    else:
        args = press_play(s, n0.name)
        ck('Library: Play starts the picked game', args[:1], ['-game'])
        clean(s, 'Library')
        if args:
            second_copy('library', args, 'Library')
        return
    clean(s, 'Library')


if __name__ == '__main__':
    PARTS = {'maker': maker, 'comfy': comfy, 'bit': bit, 'boards': boards, 'energy': energy, 'face': face, 'library': library}
    if sys.argv[1:2] and sys.argv[1] in PARTS:
        PARTS[sys.argv[1]]()
        print('%d of %d' % (n - len(bad), n))
        sys.exit(1 if bad else 0)
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'own_apps_check.py')], capture_output=True, text=True)
    print(r.stdout.strip() + r.stderr[-600:])
    rc = r.returncode
    with concurrent.futures.ThreadPoolExecutor(3) as ex:     # each its own process: one window library a process
        for name, q in zip(PARTS, ex.map(lambda k: subprocess.run([sys.executable, '-I', os.path.abspath(__file__), k], capture_output=True, text=True), PARTS)):
            said = [l for l in q.stdout.split('\n') if l.startswith(('FAIL', 'Library:')) or ' of ' in l[:12]]
            print(name + ': ' + '\n   '.join(said) + (q.stderr[-500:] if 'Traceback' in q.stderr else ''))
            rc = rc or q.returncode
    print('FAIL our own apps' if rc else 'test_own_apps: ALL OK')
    sys.exit(1 if rc else 0)
