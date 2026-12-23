#!/usr/bin/env python3
"""harvest_own_apps.py - our own apps as harvests the Python window can open, read from today's stack files (tg-09).

    python3 -I tools/harvest_own_apps.py [KEY ...]     harvest these (default: all six), at the same time, no window
    python3 -I tools/harvest_own_apps.py --check       which harvests are older than their stack or script (exit 1: some)

Each goes to run_files/own_apps/<KEY>/ (not in git; made again whenever its stack changes). The harvester is LIB_XTJSON's own,
run on OXT-Beyond's Linux engine without a screen (OXT-BEYOND/tests/oxt_headless.py); the stack file is only read, with its
messages locked, from a copy, so nothing of the app runs and nothing is written beside it.
"""
import concurrent.futures, json, os, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.dirname(ROOT)
OUT = os.path.join(ROOT, 'run_files', 'own_apps')
HARVESTER = os.path.join(P, 'LIB_XTJSON', 'livecode', 'LCHarvest2_livecodescript.txt')

# KEY: (stack file, the script file its stack script is a copy of, or None)
APPS = {
    'library': ('LIB_PUBLIC/launcher/Vibecode3D_Launcher.livecode', 'LIB_PUBLIC/launcher/vibe_launcher.livecodescript'),
    'menu_maker': ('LIB_SCREENS/menu_maker/Menu_Screen_Maker.livecode', 'LIB_SCREENS/menu_maker/maker_script.livecodescript'),
    'project_map': ('LIB_DEV/ProjectMap/ProjectMap.oxtstack', None),
    'priority_tube': ('LIB_DEV/PriorityTube/PriorityTube.oxtstack', 'LIB_DEV/PriorityTube/priority_tube.livecodescript'),
    'comfy_games': ('LIB_COMFY/Player/ComfyGames.livecode', 'LIB_COMFY/Player/comfy_games.livecodescript'),
    'bit_editor': ('LIB_BIT/editor/BitEditor.livecode', 'LIB_BIT/editor/livecode/editor_stack.livecodescript'),
}

BODY = '''local tName, tSum
lock messages
create invisible stack "XT_HarvestLib"
set the script of stack "XT_HarvestLib" to textDecode(url "binfile:%(lib)s", "UTF-8")
if the result is not empty then return "FAILED harvester does not compile: " & the result
start using stack "XT_HarvestLib"
put the short name of stack "%(src)s" into tName
if tName is empty then return "FAILED could not load the stack"
harvestStack tName, "%(out)s"
put the result into tSum
return tSum & return & harvestErrors()
'''


def harvest(key):
    sys.path.insert(0, os.path.join(P, 'OXT-BEYOND', 'tests'))
    import oxt_headless
    stack = os.path.join(P, APPS[key][0])
    dest = os.path.join(OUT, key)
    with tempfile.TemporaryDirectory() as tmp:
        src, new = os.path.join(tmp, os.path.basename(stack)), os.path.join(tmp, 'harvest')
        shutil.copy2(stack, src)
        os.makedirs(new)
        body = os.path.join(tmp, 'body.txt')
        with open(body, 'w', encoding='utf-8') as f:
            f.write(BODY % {'lib': HARVESTER, 'src': src, 'out': new})
        text = oxt_headless.run('beyond', oxt_headless.build_script(body), tmp)
        man = os.path.join(new, 'manifest.json')
        if not text.startswith('harvested') or not os.path.isfile(man):
            return key, False, text
        m = json.load(open(man, encoding='utf-8'))
        m['sourceFile'] = '//wsl$/Ubuntu' + stack       # the app's real file, as his Windows names it (not the copy)
        m['sourceTime'] = os.stat(stack).st_mtime
        script = APPS[key][1] and os.path.join(P, APPS[key][1])
        if script and norm(script_of(new)) != norm(open(script, encoding='utf-8').read()):
            node = next(s['file'] for s in m['stacks'] if s.get('role') == 'main')
            j = json.load(open(os.path.join(new, node), encoding='utf-8'))
            j['script'] = {'text': open(script, encoding='utf-8').read()}
            json.dump(j, open(os.path.join(new, node), 'w', encoding='utf-8'), indent=1)
            m['scriptFrom'] = APPS[key][1]
            text += '\nthe saved stack holds an OLDER script: this harvest has today\'s %s' % APPS[key][1]
        with open(man, 'w', encoding='utf-8') as f:
            json.dump(m, f, indent=1)
        shutil.rmtree(dest, ignore_errors=True)
        os.makedirs(OUT, exist_ok=True)
        shutil.move(new, dest)
    return key, True, text.replace(new, dest)


def norm(t):
    """a script without its first `script "Name"` line, comments on their own lines and line-end spaces"""
    return [l.rstrip() for l in t.replace('\r\n', '\n').replace('\r', '\n').split('\n')
            if l.strip() and not l.lstrip().startswith(('--', '#', 'script "'))]


def script_of(d):
    """the script of the main stack of the harvest in folder d"""
    m = json.load(open(os.path.join(d, 'manifest.json'), encoding='utf-8'))
    node = json.load(open(os.path.join(d, next(s['file'] for s in m['stacks'] if s.get('role') == 'main')), encoding='utf-8'))
    sc = node.get('script') or {}
    return sc['text'] if 'text' in sc else open(os.path.join(d, sc['file']), encoding='utf-8').read() if sc.get('file') else ''


def stale(key):
    """'' when the harvest is of today's stack, and the stack holds today's script; else why not"""
    man = os.path.join(OUT, key, 'manifest.json')
    if not os.path.isfile(man):
        return 'no harvest'
    stack, script = APPS[key]
    if abs(json.load(open(man, encoding='utf-8')).get('sourceTime', 0) - os.stat(os.path.join(P, stack)).st_mtime) > 1:
        return 'the stack changed since: harvest it again'
    if script:
        if norm(script_of(os.path.join(OUT, key))) != norm(open(os.path.join(P, script), encoding='utf-8').read()):
            return '%s changed since: harvest it again' % os.path.basename(script)
    return ''


def main(a):
    if '--check' in a:
        old = {k: stale(k) for k in APPS}
        for k, why in old.items():
            print('%-14s %s' % (k, why or 'up to date'))
        return 1 if any(old.values()) else 0
    keys = [k for k in a if k in APPS] or list(APPS)
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(len(keys)) as ex:
        for key, ok, text in ex.map(harvest, keys):
            bad += not ok
            print('%s %-14s %s' % ('ok ' if ok else 'BAD', key, text[:600]))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
