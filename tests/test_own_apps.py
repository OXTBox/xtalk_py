#!/usr/bin/env python3
"""Our own six apps in the Python window (tg-09), hidden.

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
    for b in ('File', 'Edit', 'Bit', 'Grid', 'Mesh', 'Scene', 'Tiles', 'View'):
        k = len(s.rt.menus)
        s.rt.menu_choices = []
        s.step('click button "%s"%s' % (b, S))
        ck('BitEditor: the %s menu opens' % b, len(s.rt.menus) > k and len(s.rt.menus[-1][1]) > 1)
    clean(s, 'BitEditor')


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
    PARTS = {'maker': maker, 'comfy': comfy, 'bit': bit, 'boards': boards, 'library': library}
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
