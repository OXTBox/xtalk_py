"""fxgrid.py: the effect probe grid. Writes the xTalk that builds batch N in stack fxprobe and snapshots it,
and holds the specs (shared with the Python-side comparison)."""
import json, sys
CELL, SHAPE, COLS = 240, 60, 4
W = dict(color="255,255,255", opacity=255)
SPECS = [  # name, effect, keys, shape blendLevel
 ("og_s1", "outerGlow", dict(size=1)), ("og_s3", "outerGlow", dict(size=3)), ("og_s5", "outerGlow", dict(size=5)),
 ("og_s10", "outerGlow", dict(size=10)), ("og_s15", "outerGlow", dict(size=15)), ("og_s25", "outerGlow", dict(size=25)),
 ("og_s47", "outerGlow", dict(size=47)), ("og_g10", "outerGlow", dict(size=10, filter="gaussian")),
 ("og_g25", "outerGlow", dict(size=25, filter="gaussian")), ("og_g1", "outerGlow", dict(size=1, filter="gaussian")),
 ("og_sp128", "outerGlow", dict(size=10, spread=128)), ("og_sp25", "outerGlow", dict(size=25, spread=25)),
 ("og_sp48", "outerGlow", dict(size=25, spread=48)), ("og_sp255", "outerGlow", dict(size=10, spread=255)),
 ("og_op160", "outerGlow", dict(size=10, opacity=160)), ("og_r128", "outerGlow", dict(size=10, range=128)),
 ("ig_16", "innerGlow", dict(size=16, spread=16)), ("ig_ctr", "innerGlow", dict(size=10, source="center")),
 ("ds_a0", "dropShadow", dict(size=0, distance=20, angle=0)), ("ds_a90", "dropShadow", dict(size=0, distance=20, angle=90)),
 ("ds_his", "dropShadow", dict(size=22, distance=3, angle=0)), ("ds_ko0", "dropShadow", dict(size=0, distance=20, angle=0, knockout="false"), 50),
 ("ds_ko1", "dropShadow", dict(size=0, distance=20, angle=0, knockout="true"), 50),
 ("is_a0", "innerShadow", dict(size=0, distance=10, angle=0)), ("is_his", "innerShadow", dict(size=3, distance=3, angle=0)),
 ("co_his", "colorOverlay", dict(color="0,255,0", opacity=46)),
 # batch 3 (28 Nov, after the review): inner glow with a spread (NeonArcade's paddles), lineSize 0 on a filled oval
 ("ig_20_27", "innerGlow", dict(size=20, spread=27)), ("ig_67_47", "innerGlow", dict(size=67, spread=47)),
 ("ls0_oval", None, {}, 0, "oval"),
]
BATCH = 12
def batches():
    """batches 0-2: the first 26 cells (12, 12, 2); batch 3: the cells added after the review"""
    first = SPECS[:26]
    return [first[i:i + BATCH] for i in range(0, len(first), BATCH)] + [SPECS[26:]]
def cell_rect(i):
    c, r = i % COLS, i // COLS
    x0, y0 = c * CELL + (CELL - SHAPE) // 2, r * CELL + (CELL - SHAPE) // 2
    return (x0, y0, x0 + SHAPE, y0 + SHAPE)
def xtalk(n):
    b = batches()[n]
    rows = (len(b) + COLS - 1) // COLS
    L = ['local tOld', 'put the defaultStack into tOld', 'set the defaultStack to "fxprobe"', 'lock messages',
         'repeat with i = the number of graphics of card 1 of stack "fxprobe" down to 1',
         '   delete graphic i of card 1 of stack "fxprobe"', 'end repeat',
         f'set the rect of stack "fxprobe" to 220,40,{220 + COLS * CELL},{40 + rows * CELL}', 'reset the templateGraphic']
    for i, s in enumerate(b):
        name, eff, keys = s[0], s[1], dict(s[2]); bl = s[3] if len(s) > 3 else 0
        style = s[4] if len(s) > 4 else "rectangle"
        if eff not in ("colorOverlay", None): keys = {**W, **keys}
        x0, y0, x1, y1 = cell_rect(i)
        L += [f'create graphic "{name}"', f'set the style of graphic "{name}" to "{style}"',
              f'set the opaque of graphic "{name}" to true', f'set the lineSize of graphic "{name}" to 0',
              f'set the backgroundColor of graphic "{name}" to 255,0,0', f'set the rect of graphic "{name}" to {x0},{y0},{x1},{y1}',
              f'set the blendLevel of graphic "{name}" to {bl}']
        for k, v in keys.items():
            L.append(f'set the {eff}["{k}"] of graphic "{name}" to "{v}"')
    L += ['unlock messages', f'export snapshot from card 1 of stack "fxprobe" to file "C:/LIB_MCP/fx_batch{n}.png" as PNG',
          'put the result into tR',
          f'save stack "fxprobe" as "C:/LIB_MCP/fxprobe_b{n}.livecode"', 'put the result after tR', 'set the defaultStack to tOld', 'return "done" && tR']
    return "\n".join(L)
if __name__ == "__main__":
    print(xtalk(int(sys.argv[1])))
