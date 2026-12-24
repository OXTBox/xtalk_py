# LiveCode 9.6.3 behaviour, measured

Answers taken from the real engine (through LIB_MCP), for the interpreter to reproduce
exactly. Each line was checked in LiveCode 9.6.3; add the date and how.

## Values
- `"1.0" = 1` is true (2026-11-11, IDE).

## Chunks
- `word 1 to -1 of char 1 to 5 of x` is a compile error, "Chunk: bad chunk order (must be small to large)" (2026-11-11, compile check).

## Loops
- `repeat with x = a to b step s` (s not 1) runs one extra pass past `b` unless the steps land on `b` exactly: `1 to 8 step 4` gives 1, 5, 9; `1 to 10 step 4` gives 1, 5, 9, 13; `10 down to 1 step -4` gives 10, 6, 2, -2. In effect it continues while x < b + s. Use `repeat while` when the end matters. (2026-11-11, standalone)

## Handlers and do
- Code run with `do` inside a handler shares that handler's locals: declaring `local tErr` again in the done code is a compile error (2026-11-11).

## Measured 2026-11-21 (tests/golden.json, made by tools/golden.py; LiveCode 9.6.3 standalone)
- Numbers print with the `numberFormat` default `0.######`: `1/3` is `0.333333`, `pi` is `3.141593`, `sqrt(2)` is `1.414214`. Whole numbers print plain. All arithmetic is double precision: `2^53 + 1` is `9007199254740992`; `100000000000000 + 0.5` is `100000000000000.5`.
- `-2^2` is `4` (unary minus binds tighter than `^`); `- - 3` is an error.
- `true and "x"` is `false`, no error (and/or treat anything but "true" as false).
- `switch` compares as text, ignoring case unless `the caseSensitive` is true (re-measured 25 Nov; an older
  line here said case-sensitive, which was wrong and broke LightCycles3): `switch "right"` takes `case "Right"`;
  `switch "1.0"` does not take `case 1` (no number compare); `switch " b "` does not take `case "b"` (no trim).
- `switch` falls through (measured 24 Nov, standalone): the first case that matches (cases are tried in order,
  also those below the default), else the default, is where it starts; from there every body runs, through the
  `case` lines and the `default` line, until a `break`. `case "a"` / `case "b"` / body is one body for both.
  Tests: the last three blocks of tests/script_cases.txt ("AB", "CDyz", "1/DE!F/E/").
- A chunk given to an `@` (by reference) parameter of a command is an error: `T.Bump2 item 2 of tC` (measured 24 Nov).
  A variable and an array element (`tK["n"]`) are fine.
- `repeat for each element tE in tArray` walks the values of an array (measured 24 Nov: 5 + 7 = 12).
- `return` inside `try` still runs `finally`; `throw` goes to `catch` with the thrown text (tests/wrap_translator.txt).
- `repeat with i = 10 down to 1 step 4` (positive step with `down to`) runs zero times. `repeat with i = 1 to 10 step 4` gives 1, 5, 9, 13 and leaves `i` at 13.
- `word`, `char` and the like, written bare, are errors (reserved words), not variables.
- `cr` is a newline (ASCII 10), the same as `return`; not a carriage return.
- QUIRK, unexplained: LCHarvest2's `jArray` (recursive, with `exit repeat` then `sort lines of tKeys` then a second `repeat for each line tKey`) printed the key `""` for a nested array's second key in 9.6.3, though the value was found under the right key. Small recursive loops with `exit repeat` did not reproduce it. The case is left out of tests/lib_cases.txt.
- After a library test run, always `stop using stack` / `delete stack` the test stack: a leftover test library in the long-lived standalone made later expression runs hang (tools/golden.py now cleans up).
- (SOLVED 22 Nov, see below) `Hunter.GemInfo("Ruby")` (LIB_GAMES Hunter card script loaded on the engine) never returned in 9.6.3's standalone and left it busy. The same shape of code in a small test (return from inside `repeat for each line ... in f()`) returned at once, so the cause is still unknown.
- OPEN: `asin(...)` differs from Python's in the 6th decimal for some inputs (Antack.Euler(0.5, 0.3): LiveCode 0.475758, ours 0.475759). Compare `atan2(x, sqrt(1-x*x))` once LiveCode answers again.

## (WRONG, see 22 Nov correction) A second game library in one standalone session hangs it (21 Nov 2026)
Loading engine+game (stack script, `start using stack`) works in a fresh standalone (~10 s). Loading a second one in the same
session never returns (measured with Antack, Face, Hunter; the cases themselves pass in a fresh session). Use a fresh
standalone per library group.

## 22 Nov 2026 (golden run, 319 cases)
- A variable keeps the full number: `put (x+680)/170 into fx` does not round to numberFormat (6 decimals) until it is
  shown as text. Rounding at every `put` gave wrong last digits (HeightAt, Antack.Euler).
- `eval` of an expression that returns an array (a mesh) gives empty, not an error.
- CORRECTION (22 Nov): a second engine+game library in one copy does NOT hang. Antack, Face, Antack again in one copy all
  answered; the first load took 10 s, later ones 32 s. The 21 Nov hangs were most likely the launcher bug (LIB_MCP `Client.standalone`
  held pipes), not LiveCode. `golden.py` still uses a fresh copy per group (faster and safe).
- `Hunter.GemInfo` was never a runaway loop: same cause. Its cases are now in lib_cases.txt (322 of 322 match).
- Script locals (`local sH`) are shared by all handlers, arrays included: `put x into sH[i]` writes the script local.

## Objects and messages (measured 24 Nov, standalone; Phase 2)
- `set the width of graphic G to 50` keeps the centre: rect 10,10,110,60 -> 35,10,85,60. Height 50 -> 21 with
  centre y 85 (after loc 100,100: rect 75,75,125,125) -> 75,89,125,110: new top = centre - trunc(h/2)... measured
  89 = trunc(100 - 10.5); bottom = top + 21.
- `the loc` = trunc((left+right)/2), trunc((top+bottom)/2): rect 75,89,125,110 -> 100,99.
- `set the left` moves, keeps the width: 35,10,85,60 -> 0,10,50,60. `set the loc` centres the rect.
- `the long id of button "B"` = `button id 1004 of card id 1002 of stack "xtM1"`; `the name` = `button "B"`;
  an unnamed card's name = `card id 1002`. `the short name of me` = B.
- `pass mouseUp` in a button goes on to the card, then the stack; `the target` stays the button.
- `send "hello 7" to button "B"`: the words after the message name are its parameters. `dispatch "hello" to
  button "B" with 8` the same. Both follow the message path (and pass).
- `the "abc"` is just abc (the card reader stack uses `put the "Entrance, Obstacle..." into tItems`).
- A custom property reads as `the uFoo of stack "x"` and `the uFoo of this stack`.
- preOpenStack/openCard order: measured later, see "26 Nov 2026" and "lock messages" (12 Dec 2026).

## 25 Nov 2026 (nine-ball stack; standalone, `lcmcp run` and `lcmcp compile`)
- **Trailing delimiter:** one delimiter at the end starts no new item or line. `the number of items of "a,b,"` = 2,
  of `","` = 1, of `",,"` = 2, of `"a,,"` = 2; lines of `"a" & cr & "b" & cr` = 2, of `cr` = 1.
  `item 3 of "a,b,"` is empty, `item -1 of "a,b,"` = b. Writing past the end counts the trailing comma as there:
  put X into item 3 / item 4 / item -1 of `a,b,` gives `a,b,X` / `a,b,,X` / `a,X,`; `delete item 2` gives `a,`;
  `put X after item 2` gives `a,bX,`. `repeat for each item` in `",,"` runs 2 times.
  (Our interpreter said 3: the nine-ball pocket list `pocket1,...,pocket6,` then had a 7th, empty pocket.)
- **Booleans:** only "true" (any case, no spaces) is true. Empty, "x", " true", "true ", "1", "yes" are false, with
  NO error, in `if`, `not`, `and`, `or` (`if s then` with s empty takes the else). Our "bad boolean" error was wrong.
- **One-line else:** `else put 2 into x` ends a multi-line `if` by itself. An `end if` after it is a compile error
  ("end doesn't match handler name") unless it closes an outer `if`.
- **Names may contain an apostrophe:** `put 3 into xx'` works (Scott Rossi's `resetVel xx,yy,xx',yy'`).
- **Lines outside handlers are ignored**, even nonsense: the script compiles, the result of `set the script` is empty,
  and the handlers before and after still run.
- `the number of buttons` with no "of" counts on the current card (0 there); `the number of cards` = 1.
- The standalone has no message box: `put "k" into msg box` fails at run time there, but compiles in scripts.
- From the Dictionary (mouse events cannot be measured without a hand on the mouse):
  `grab` returns at once, the control follows the mouse until release, then gets mouseUp; nothing happens if the
  mouse is not inside it. mouseMove goes to the control under the mouse (or the card); while the button is held, to
  the object clicked. mouseEnter/mouseLeave wait while the button is held and come after the release.
  `within(graphic, point)`: the inside counts only if the graphic is filled.
- **A card's rect is 0,0,<stack width>,<stack height>**; its loc is the middle (stack 400x300: `0,0,400,300`, loc
  `200,150`). We had 0,0,0,0, so nine-ball's scratched cue ball went back to -205,0, off the window.
- **"of" may be left out** (TKInter-izer compiles with these): `item 2 "p,q,r"` = q, `word 2 "aa bb cc"` = bb,
  `item 1 the loc of this stack`; `set the width button "x" to 50` and `the width button "x"` both work.
- `the the keys of A` = the keys (a doubled "the" is one). `return 5 into q` returns 5; the `into q` does nothing.
- `mouseLoc()` = the mouseLoc; `the mouse` and `mouse(1)` = up/down (a "the" function can be called with brackets).
- From the Dictionary: `popup button [at point]` pauses the handler while the menu shows; a pick sends menuPick to
  the button. NOT measured (needs a hand on the mouse): whether an option menu also gets mouseUp after a pick
  (we send none), and menuPick's order against the rest of the handler (we send it before the handler goes on).
- **A field used as a value is its text:** `field "F"`, `word 2 of field "F"`, `line 1 to -1 of field "F"` give
  `one two` / `two` / `one two` (measured 25 Nov). We gave the field's name, so TKInter-izer's Run wrote the words
  `field "Program"` into its .py file. Commands (hide, send to, popup...) still get the object itself.
- `shell()` (not LiveCode's general version, by the owner's word 25 Nov): only starts a .py file from the stack's
  files folder, with a Python that has Tkinter (Windows Python 3.14 + Tk 8.6 today; WSL's has no Tkinter).
  Windows Python started from WSL waits forever on its input unless the input is closed (stdin = nothing).
- List fields (listBehavior): the owner's TKInter-izer reads `the selectedLine of me` in mouseDown, so the click
  hilites the line BEFORE mouseDown runs. `the selectedLine` = `line N of field K`. A double click: the second press
  and release send mouseDoubleDown / mouseDoubleUp instead of mouseDown / mouseUp (common LiveCode knowledge, NOT
  measured: needs a hand on the mouse). Line height for clicks = the window's drawing rule (size*4/3+2), not
  measured against LiveCode either.
- `answer` / `ask` (Dictionary; dialogs cannot be measured in the windowless standalone): answer puts the clicked
  button into `it` (no buttons: OK; the last one named is the default, Return picks it); ask puts the typed text into
  `it`, Cancel gives `it` empty and the result "cancel". `answer file "p"` is a file dialog (was read as URL file).
- **create** (measured 25 Nov, a 400x300 stack): `create graphic` -> it = `graphic id 1003 of card id 1002 of stack
  "zzCreate"` (the long id), no name (`the name` = `graphic id 1003`), rect `136,134,264,166` (128x32 centred on the
  card), style rectangle, on top, visible. Buttons and fields the same rect. Ids go on from the stack's highest.
  The templateGraphic: its colour is copied; its rect starts at -1,-1,127,31 (width 40 gave `43,-1,83,31`), and a
  changed template rect is used as it is. `reset the templateGraphic` clears it. `create card "C2"`: it = the long
  id, and C2 becomes this card. `delete graphic "Red"`: gone, the result empty.
- **customPropertySet** (measured): with a set active, `the customKeys` lists that set's keys and plain reads/writes
  use it (`the plain of stack` reads empty under set "Vec"); `the Vec["a1"]` reads the set directly.
  **`the tProp of x` with tProp a variable reads the property named by its value** (tProp = "a1" gave a1's value).
  We do this only when the name is not one of LiveCode's own properties (width, loc...).
- `set the style of it to "Line"` is stored as `line`; "RadioButton" as `radiobutton` (measured).
- Typing (Dictionary; keys cannot be measured in the windowless standalone): an unlocked field (lockText false,
  not a list) gets the focus on a click: openField; leaving it: closeField if its text changed, else exitField.
  Keys go to the focused field (keyDown, backspaceKey, deleteKey, returnInField, enterInField, arrowKey, tabKey) and
  along the path; when no handler takes one (or it is passed past the last handler) the field types / deletes /
  moves the caret. NOT done: arrow keys with no field focused would change cards in LiveCode (we only send arrowKey).

## 26 Nov 2026 (rounding off Phase 2; standalone, `lcmcp run --server`)
- **Open messages** (a saved stack opened with `go stack`, handlers in the stack and both card scripts): order
  preOpenStack, preOpenCard, openStack, openCard, and **all four go to the current card** (`the target` = the card;
  the card's handler runs first, then the stack's). We used to send the stack messages to the stack, so a card's
  `on openStack` never ran. No preOpenBackground/openBackground/resumeStack were sent (no groups on that card).
  `go next card`: closeCard (old card), preOpenCard, openCard (new card). **`go` to the card already shown sends
  nothing.** `close stack`: closeCard, then closeStack, both to the card. `the lockMessages` was false.
  **`go stack "Sub"` (a substack) the first time: the same four open messages to its card**; going back to the
  mainstack, or to the substack again, sends nothing (both stay open).
- **`angle` of a regular graphic** (`the effective points`): vertex k sits at angle + k*360/polySides degrees,
  turning clockwise on screen (y down), angle 0 = the first vertex straight right of the centre. Centre =
  (left+right) div 2, (top+bottom) div 2; x radius = width div 2 - 1, y radius = height div 2 - 1 (60x40 gave
  29 and 19: an ellipse, not a circle); each offset from the centre rounded half toward the centre
  (110.5 -> 111, 129.5 -> 129); the first point is repeated at the end. Rect 100,100,
  140,140, 3 sides: `139,120 111,136 111,104 139,120`; angle 30: `136,129 104,129 120,101 136,129`.
  Setting the angle does not change the rect. 390 reads back 30, -30 reads 330. A rectangle or oval keeps its
  angle (reads back 45), its rect and style unchanged (that it is not drawn turned: from memory, not checked).
- **htmlText** (field "F"): a plain field gives `<p>line</p>` per line, joined by return. `&` `<` `>` as `&amp;`
  `&lt;` `&gt;`, tab as `&#9;`, a quote stays `"`, é `&eacute;`, € `&euro;`, ” `&rdquo;`, あ `&#12354;`.
  Styles of a run nest as `<i><b><strike><u><font face=".." size=".." color="#RRGGBB" bgcolor="#RRGGBB">`
  (outer to inner, attributes in that order); the style tags stay open across runs whose font tags differ; runs
  of the same style merge (`<b>a</b><b>b</b>` -> `<b>ab</b>`). Setting it: text outside `<p>` is one paragraph,
  returns between `</p>` and `<p>` are ignored, `<p></p>` = an empty line, `<br>` = a new line, `<span>` is
  ignored, `<font color="red">` reads back `#FF0000`, `&#65;` = A, `<sub>`/`<sup>` come back with
  `shift="4"`/`shift="-4"`, `<img src>` is a space char. The field's own textStyle (`set the textStyle of field`)
  is NOT in its htmlText.
- **Chunk styles:** `set the textStyle of word 2 of field "F" to "bold"`; `the textStyle of line 1` = `mixed` when
  its characters differ; a chunk with no style of its own reads empty (`the textSize of line 1`, `the textFont of
  word 2`; `the effective textFont` gives the field's). `set the textColor of word 1 to "blue"` reads back `0,0,255`.
- **Putting text into a styled field:** `put x into field` clears all styles. A chunk put (`into char 1`, `after
  word 1`, `before word 2`) and `put after/before field` keep the other styles; the new text takes the style of the
  character just before it, or of the first character when it goes at the very start (`put "y" before` a field
  starting bold: y is bold; `put "X" into word 2` after a plain space: X is plain, though word 2 was bold).
- **set the layer** (graphics A, B, C on a card, layers read back as A B C): `to top` 312, then `to 1` 123,
  C `to bottom` 231, C `to 2` 132, A `to 99` 321 (past the top = top; the others close up). Nine-ball's Help menu
  uses `set the layer of field "instructions" to top`; we ignored it, so the balls drew over the text.
- **A stack is found by its name, not its title**: title "Zz T" on stack "zzT": `exists(stack "Zz T")` false,
  `exists(stack "zzT")` true. So nine-ball's Preferences scripts (`card 1 of stack "nine ball"`; the stack is named
  nineball, titled "Nine Ball") stop with an error in LiveCode too.
- A new field: `dontWrap` false (it wraps). `the navigationArrows` = true.
- A new button (any style, checkbox and option menu too): `showName` true, label empty (an option menu's label = its
  first line once its text is set, menuHistory 1). Measured 28 Nov. Every harvest's typeDefaults (all 14 the same)
  are LiveCode's own: `xtalk/stack/type_defaults.json`, used when a harvest has none.
- **clipboardData:** `set the clipboardData["text"] to "hi there"` reads back; `the clipboard` = `text`; keys
  text, unicode, styles, rtf, html. `set the clipboardData to empty`: `the clipboard` = `empty`.
- NOT measured and NOT yet checked in the Dictionary (OXT-Beyond was closed 26 Nov): with navigationArrows true
  and no field focused, an arrowKey nobody takes goes to the previous / next card (left/right) and, as we do it,
  first / last card (up/down; this may instead be back/forth through recent cards). Also from memory only:
  angle turns only regular polygons and images (not rectangles/ovals), and commandKeyDown goes first for
  Control + a key (Ctrl+C/X/V/A copy, cut, paste, select all when no handler takes it).

## Phase 2 thorough, harvests to 100% (standalone, `lcmcp run --server`)
- **A script-level `global` line reaches only the handlers BELOW it.** A handler above it reads the name as an
  unset variable (its own name: `gSgT`). Our interpreter had ignored script-level globals altogether; that was the
  900 "bad operand" errors in the survey (tests/lib_sglobals.txt).
- **A number keeps its full value** through array elements, parameters, return values, `the result` and copies
  of arrays, not only plain variables: `put sin(pi) into a[1]`, then `1/a[1]` = 8165619676597685; `a[1] = 0` is
  true; only text made from it shows 0 (tests/lib_fullnum.txt).
- `this wd` = `this window` = this stack (same height). `delete local sA` / `delete global gZ` empty the variable
  (not an array, 0 elements). `the graphic ID x`: a `the` before an object reference is allowed.
- **the pendingMessages**: one line each, soonest first: `id,due time in long seconds,message name,long id of
  target` (`107,1795638528.773,zzTick,stack "xtPM"`; parameters left out; a button shows
  `button id 1003 of card id 1002 of stack "xtPM"`). `the result` after `send ... in` = that id; `cancel id`
  removes it; `cancel` of an unknown id does nothing (the result unchanged).
- **set the points** to `"10,20,30,40,50,60"` (one line): pairs, read back one point a line. `"1,2,3"`: `1,2` and an
  empty line (the odd number left over makes a break). `"1,2" & cr & "3,4,5,6"`: three points.
- **angle of a rectangle / oval graphic**: stored and read back (30), but the rect and the effective points do
  not change (the corners are not turned). Our runtime already did this.
- **angle of an image** turns it COUNTERclockwise about its centre (a pixel at top-right of a 4x2 image is at
  top-left after 90). The rect becomes the box around the turned picture: width ceil(w|cos a| + h|sin a|),
  height ceil(w|sin a| + h|cos a|), left/top = floor(centre - size/2): 60x40 at 100,100: 45 -> 94,84,165,155;
  30 -> 94,87,166,152; 90 -> 109,90,150,150 (41 wide: cos 90 is not exactly 0). Angle 0 gives the first rect
  back. formattedWidth/Height stay 60x40. An image with no pixels behaves differently (not used).
- **Styled field, delete and sort** (htmlText `<p><b>zz</b> bb</p><p><i>cc</i> yy</p><p>aa <font color=red>rr</font></p>`):
  `delete word 1 of line 1` -> `<p>bb</p>` (the rest keeps its styles); `delete line 2` -> lines 1 and 3 with their
  styles; `sort lines of field` and `... descending` -> each line moves with its own styles.
- **Background messages** (group with backgroundBehavior, card 1 and card 2 share it, card 3 has none):
  1->2 `closeCard,preOpenCard,openCard` (no background messages); 2->3 `closeCard,closeBackground,preOpenCard,openCard`;
  3->1 `closeCard,preOpenBackground,preOpenCard,openBackground,openCard`. The group's handler ran with `me` = the
  group (a card's path: card, its background groups, stack). Not measured: several background groups at once,
  and whether a card's own handler sees them first (we send them to the card).
- **A turned image moved** (`set the loc` at angle 30): the picture goes along (angle 0 then gives a 60x40 rect around
  the new place: 270,281,330,321). `set the width` while turned is ignored (rect and formattedWidth unchanged).
- **set the loc with an odd size**: left = x - (width div 2): 71 wide at 300 -> 265,265,336,336; 72x65 at 300,300 ->
  264,268,336,333 (graphics and images alike). `the loc` = trunc of the middle.
- `choose browse tool` / `choose "pointer tool"`: written from memory (not measured): we note the tool and
  `the tool` reads it back; nothing else changes.
- **A stack with a background on its card** (all to the card; `the target` = the card): close/delete
  `closeCard,closeBackground,closeStack`; open (`go stack`) `preOpenStack,preOpenBackground,preOpenCard,openStack,
  openBackground,openCard`.
- `the keysDown`: the codes of the keys held now, comma separated (letters lower-case ASCII, arrows 65361-65364,
  shift 65505...). From memory, not measured (needs a real keyboard).
- A filled (opaque) polygon graphic is drawn filled; graphics a script creates with no colour take the stack's
  colours (Raycasting_101: black floor/roof, grey walls). The fill rule we use is even-odd (not measured).
- **Line height** (Segoe UI, margins 8, 4 lines): fixedLineHeight true: the effective textHeight = floor(textSize * 4/3)
  (10->13, 12->16, 14->18, 18->24, 24->32) and formattedHeight = lines x textHeight + 8; a line with bigger text
  (size 24 in a size-12 field) stays 16. fixedLineHeight false: each line its font's own height: 10->15, 12->18,
  14->18, 18->26, 24->36; a size-24 line in a size-12 field makes that line 36 (we do not do this yet: one height a
  field).
- **formattedHeight of a field** (measured 26 Nov, Segoe UI, sizes 11-14, 1-4 lines, margins 0 / 4 / 12 / "4,6,8,10"):
  rows x line height - 8 + top margin + bottom margin (margins: one number for all four, or left,top,right,bottom).
  Free line heights also measured: 11->15, 13->18. A size-11 line in a size-13 fixed field stays 17 high.
  formattedWidth: the widest row + left + right margins (approximate; can exceed the field's width).
- **roundRadius** (measured 26 Nov, pixels of an exported snapshot, antialiased false): it is the corner's DIAMETER;
  each corner is an ellipse of min(r/2, width/2) x min(r/2, height/2). Default 15. Priority Tube sets it to the
  bubble's height for a pill.
- **Links** (measured 26 Nov): htmlText `<a href="x">` = textStyle link + linkText x; `<a>` = link, no linkText;
  linkText alone (no link style) reads back as `<a name="x">`; the a tag is written outside font:
  `<a href="remove"><font color="#FF8C8C">Remove it</font></a>`. A link draws in its own text colour if it has one,
  else the effective linkColor (0,0,239 in a new stack), underlined (underlineLinks true). A click on a link in a
  LOCKED field: mouseDown, then linkClicked (the linkText, else the link's own words) IN PLACE of mouseUp; plain
  text: mouseDown, mouseUp; an unlocked field: neither (it takes the focus).
- **Text widths** (measured 26 Nov, Segoe UI, dontWrap, "The quick brown fox jumps over the lazy dog", sizes
  10-24): formattedWidth = the font's exact (unrounded) advances at textSize x 4/3 pixels: bold within 1 px
  (213 at 10, 276 at 13, 509 at 24); plain a steady 1.033 x wider (205, 266, 491). Python's window is narrower
  (raylib truncates each advance to whole pixels at the loaded size: plain 13 = 246 instead of 266), so its text
  wraps later than LiveCode's (a Priority Tube bubble: 3 rows where LiveCode makes 4). Not fixed yet.
  LiveCode's own rows for that bubble: "Matrix Lock: camera control, / shifting and turning blocks, jump, /
  climb (bottom of the list, your / word)" at width 220, margins 4, size 13 bold; border on or off the same.
- A handler parameter named like a script-level global is the parameter (the global is not read or changed:
  `ARG-`, global still `G`). `local g` in a handler below `global g` does not compile.
- From memory (not measured): `rawKeyDown` gets the key code before keyDown (Esc 65307, backtick 96); `set the cursor
  to none` hides the pointer; `set the screenMouseLoc` moves the real mouse; `globalLoc` / `localLoc` add / take
  the window's place. Our window: rawKeyDown is sent but does not yet stop keyDown when not passed; a hidden
  (test) window never moves the mouse.
  27 Nov night (x1-11): a taken (not passed) rawKeyDown now stops keyDown for letters/digits/space/` in the View
  and in `type_char`. OPEN, to measure in LiveCode: does a taken rawKeyDown 65288/65293/65289/arrows also stop
  backspaceKey / returnInField / tabKey / arrowKey? The View still sends them (it only drops characters); `type_char` and xtpy's
  `key left` (hidden tests) do not. Whichever LiveCode does, make both agree.
- nine-ball's Instructions field (the real stack, a scratch copy): fixedLineHeight true, effective textSize 12,
  textHeight 16, so its lines are 16 apart (we drew 18 before; the text runs are size 11).
- **Dictionary (OXT-Beyond, 25 Nov)** settles the old "NOT checked" note: with navigationArrows true and no text
  selection, Left/Right = previous/next card, Up/Down = back/forward through the recent cards (not first/last; fixed).
  commandKeyDown: sent with the key's character to the focused control, else the card; on Windows/Unix whenever
  Control is held; not sent with Return/Tab/Backspace/Delete/Enter/arrows/function keys (as we did).
- **me as a value in a field / button script is its text**: `return line 2 of me` -> the field's line 2;
  `put "XX" into line 1 of me` changes the field; in a button script `me` is the button's text (empty).
  `the short name of me`, `send ... to me`, `hide me`, `within(me, ...)` still mean the object.
- files() / folders(): the names in the defaultFolder; folders() starts with `..` (Simple_image_viewer filters it).

## Comparing numbers (measured 25 Nov 2026, standalone 9.6.3)
- `=` `<` `>` compare numbers at their FULL value, not the numberFormat text: `(1/3) = 0.333333` is false,
  `(1/3) > 0.333333` true; a variable holding 1/3 compares the same way.
- With a tolerance of about 10 steps of a double, relative to the bigger number: `0.1+0.2 = 0.3` true,
  `1+2e-15 = 1` true, `1+5e-15 = 1` false, `1e6+1e-9 = 1e6` true, `1e6+1e-8 = 1e6` false, `1e20+1e5 = 1e20` true;
  near zero about 2.2e-16: `1e-16 = 0` true, `1e-14 = 0` false. Equal within it is not greater: `1+1e-15 > 1` false.
  Ours: values.num_cmp (2.22e-15 relative, 2.22e-16 absolute) fits every point measured.
- An unset variable is its own name, and a copy of it is plain text: `put foo into y; put "bar" after y` -> foobar;
  `add 1 to y` then fails. A `local y` line AFTER y was used is a compile error in LiveCode (we accept it: open).
- A `constant kN = 5` line inside a handler works there: `put kN + 1` -> 6.
- (25 Nov, Phase 3) A comment may follow the `\` that continues a line: `put 1 & \   -- c`, `\ # c`, `\ // c` and
  `\ /* c */` all compile and give 12 / 34 / 56 / 78 (the xt3d view demo has `& \   -- lint-ok: ...`).
- (25 Nov, Phase 3, the real xt3d bridge: tests/xt3d_golden.json) An LCB handler's number parameter cuts a fraction
  toward zero (2.7 -> 2, -2.7 -> -2); an empty argument is an error (899); a negative number for an unsigned one is
  an error (863); a CInt result is signed (`xt3d_ColorToInt(255,0,0,255)` = -16776961). As a command, its value
  goes into the result.
- (25 Nov) The itemDelimiter, lineDelimiter and numberFormat belong to the handler: each handler starts with
  comma / return / 0.######, and a change never reaches its caller or the handlers it calls (tA sets "/", calls
  tB: tB sees ","; tB sets ":", tA still has "/"; a command tF setting "/" leaves its caller at ","). Found
  because the xt3d testbench's xbFindAbove leaves the itemDel at "/".
- (25 Nov) Array keys ignore case while the caseSensitive is false: `a["x"]` finds what was put into `a["X"]`;
  `put 9 into a["name"]` after `a["Name"]` changes that element and the keys still say `Name`; with the
  caseSensitive true, `a["x"]` is empty and `b["k"]`, `b["K"]` are two elements. `split` arrays too.
  The caseSensitive belongs to the handler like the itemDel (a called function sees false).
  Ours: values.XtArray. (The engine's SetObjectPosition stores ["X"], GetObjectPosition reads ["x"].)
- (25 Nov) `the topStack` is `stack "Name"`; in the standalone `the defaultStack` also gave `stack "LIB_MCP"`.
  (25 Nov eve, measured again) `the short name of the defaultStack` = LIB_MCP; `the short name of "LIB_MCP"` (a bare
  name) is an ERROR; `there is a stack t` with t = `stack "LIB_MCP"` is true. Ours now gives `stack "Name"` and
  `stack t` accepts `stack "X"` (GameNotes' `this card of stack (the short name of the defaultStack)` needed it).
- (25 Nov eve) `the system date` = 11/25/2026 (Windows' short date, the year in full) while `the date` = 11/25/26;
  long / abbr system date and system time / long system time = the plain forms. (GameNotes stamps notes with it.)
  Ours: the system date done; `the long system date` / `the abbr system date` do not PARSE yet (open, rare).
- (25 Nov eve, the Dictionary, not measured) front scripts get engine messages before the object's path; back scripts
  after the libraries. Ours: `insert script of X into front/back`, `remove script`, the frontScripts/backScripts.
- (25 Nov) the date forms (US English Windows): 11/25/26 | Wednesday, November 25, 2026 | Wed, Nov 25, 2026 |
  5:35 PM | 5:35:01 PM | internet date Wed, 25 Nov 2026 17:35:01 -0800. `convert`: dateItems =
  y,m,d,h,min,s,weekday (1 = Sunday), overflow normalised (2026,11,40,25,0,0 -> 2026,12,11,1,0,0,6); a date alone
  is midnight, a time alone today; bad input leaves the variable and the result is "invalid date";
  `to short date and long time` joins with a space. `binfile:` is one char a byte; textDecode(...,"UTF-8").
- (25 Nov) `delete item 1 of "3,"` -> empty (the delimiter after the item goes with it, a trailing one too);
  `delete item 1 of ","` -> empty; `delete item 2 of "a,b"` -> a. Ours left "," (the testbench's xbGameFill
  queue then never emptied: uDead hung in hiding mode 1).
- (25 Nov night) `set the randomSeed to 12345.7` -> `the randomSeed` = 12346 (rounded), and it reads back the
  same after random() calls; the same seed gives the same random() numbers (12345: 226, 920). Ours did NOTHING
  with the randomSeed until 25 Nov night; now it rounds, reads back and seeds Python's random (same seed = same
  numbers every run, but not LiveCode's numbers: a run in Python and one in LiveCode never match draw for draw).

## split / combine and `is among the keys` (measured 26 Nov 2026, LiveCode 9.6.3 standalone)
- `split t by comma`: keys 1..n; ONE delimiter at the very end makes no empty last element ("a,b,," -> 3 elements,
  the 3rd empty); "a,,b" -> 3. Empty text stays empty and is not an array. One piece ("x") -> an array of 1.
- `split t by comma and "="`: key = the text before the first "=", value = the rest ("m=a=b" -> m: "a=b"); no "="
  -> the key with an empty value; a key seen again takes the later value. ("A=1,a=2" gives 2 elements in LiveCode,
  keys A and a, t["a"] = 1: not copied, our arrays fold case.)
- `with` and `using` = `by`. `by row` = by return; `by column` = columns of tab-separated rows (t[2] = "y" & cr & "w").
  `by comma as set`: each piece a key, the value true.
- `combine a with comma`: elements in the KEYS' TEXT ORDER, any case: keys 1,2,10 -> 1,10,2; Alpha, beta, zeta.
  `combine a by cr and "="`: key=value lines. Not an array -> empty. An element that is an array -> empty.
- `x is among the keys of a` is true for a key (the keys are lines). `is among` with no chunk type (`is among "a,b"`,
  `is among (the keys of a)`) does not compile in LiveCode.
- An array used as text is EMPTY, never an error: `a & "x"` = "x", `the length of a` = 0. But in a comparison an array
  with elements equals no text: `a is empty` false, `a = empty` false, `a is "x"` false, `a <> empty` true; an array
  whose elements were all deleted is empty (measured 26 Nov; before, the runtime stopped with "can't treat an array
  as text": 5 games hit it, NineBall at `if sDot is empty`).
- bitAnd / bitXor / bitOr / bitNot (measured 26 Nov): bitAnd binds tighter than bitXor, bitXor than bitOr; all looser
  than = (`6 bitAnd 2 = 2` is an error: 2 = 2 first) and tighter than `and`. Operands: rounded half away from zero
  (2.5 -> 3, 5.7 -> 6), below 0 -> 0, then the low 32 bits (4294967297 -> 1); empty -> 0. bitNot: 32 bits
  (bitNot 0 = 4294967295). Before: not in the parser (lib_cellmap's 5 handlers, Amazing_Couple's maze).
- `send X to card 1` when nothing handles X is an ERROR in LiveCode too (573 can't find handler; measured 26 Nov):
  the Vibecode3D Launcher's `send setStackScript to card 1` in preOpenStack fails the same way there.
- `the stacksInUse` is empty (not an error) with no libraries in use. `$#` = how many command-line arguments, `$1`... each
  one (empty when missing), `$NAME` an environment variable.


## Behaviors (measured 2026-11-26, LiveCode 9.6.3 standalone, `lcmcp --standalone run --server`)
Test stack "BhvTest" made and deleted in the run; scripts set with `set the script`, calls by `dispatch` / `send`.

| What | LiveCode 9.6.3 |
|---|---|
| `dispatch "foo" to btn T` (T, its behavior B, card all have foo, each passes) | T, then B (me = T, the target = T), then card, then stack |
| T has no foo, B has it | B runs (me = T2 for button T2 using the same B) |
| behavior of a behavior (T -> B -> BB) | T, B, BB, card, stack; me = T in all three |
| group G with behavior GB, button Inner in G | Inner (none), G, GB (me = G, target = Inner), card, stack |
| a handler call from B's script (`helper`; T and B both have helper) | T's helper runs: a call starts at me's own script, then me's behavior, then the path |
| B calls `onlyT` (T and card have it) | T's; B calls `cardH` (only the card) -> card's |
| script locals in B | one copy per object: T 1,2,3; T2 1; B itself (dispatched to B) its own 1 |
| `set the behavior` of T to the same B again | locals kept (2 -> 3) |
| `set the script of B` again | every user's locals start empty (-> 1) |
| T switched to B2, back to B, or to empty and back | locals start empty each time (1) |
| `value("bump()", btn T)` | runs B's bump with T's locals |
| `the behavior of btn T` (B on card 1002) | `button id 1003 of stack "BhvTest"` (no card, no group even for a grouped button) |
| behavior a script-only stack loaded by path | `set the behavior of U to the long id of stack tPath`; the behavior of U = `stack "BhvSO"` (its name); `the long id of stack tPath` = `stack "<the path>"` |
| two buttons on one script-only stack | own locals each (U 1,2; U2 1); path U, SO, card, stack |
| no behavior | `the behavior` = empty; set to empty removes it (path goes straight to the card) |
| set to `btn "B"` (the button's contents, empty) | behavior empty, no error |
| set to the text `button "B"` | resolved: `button id 1003 of stack "BhvTest"` |
| set to a missing object / a field / itself (loop) | error (`parentScript: loop in hierarchy` for the loop) |
| card behavior | settable, reads back the same `button id N of stack "S"` form |
| `dispatch` result in `it` | handled / unhandled (no handler anywhere, behaviors included) / passed (the last one passed) |
| send a function name as a command | error (can't find handler) |

Harvests: LIB_XTJSON's harvester writes `node["behavior"]` = `the behavior of X` (the form above). None of the
harvests in ~/projects/XTJSON has one (26 Nov): their "behavior" keys are listBehavior / backgroundBehavior /
radioBehavior / sharedBehavior / tabGroupBehavior flags, not script behaviors.

## `it` after dispatch; the long id of a stack with a file (27 Nov, x1-05)

Measured with `lcmcp --standalone run --server` (LiveCode 9.6.3 on Windows); test stacks made and deleted in the run.
Button T: `foo` (handles), `bar` (passes), `baz` (passes; the card has baz), `ret` (return 42), function `fn` (return 7),
`setit` (put 99 into it).

| What | `it` / the result |
|---|---|
| `dispatch "foo"` | handled / empty |
| `dispatch "bar"` (T passes, no one after) | passed |
| `dispatch "baz"` (T passes, the card handles) | handled |
| `dispatch "nope"` (no handler anywhere) | unhandled |
| `dispatch "ret"` | handled / 42 |
| `dispatch function "fn"` | handled / 7 |
| `dispatch "fn"` (a function dispatched as a command) | unhandled (not built here: we run it, handled) |
| `dispatch "setit"` (the handler puts 99 into its own it) | handled (the caller's it) |
| `send "foo"` | it unchanged |
| `dispatch "sendp"` (sendp does `send "bar" to me`; bar passes off the end) | handled |
| a handler calling `bar` by name, bar passing off the end | error: can't find handler |
| `dispatch "mouseUp"` to a button with no mouseUp anywhere | unhandled |

| What | LiveCode |
|---|---|
| `the long id of stack tPath` (a script-only stack file) | `stack "C:/Users/.../Temp/lidSO.livecodescript"` (the filename) |
| `the long id of stack "LidSO"` (by name), `the long name` | the same path form |
| `the name` / `the short name` / `the abbreviated id` | `stack "LidSO"` / `LidSO` / `stack id 1001` |
| `the long id of card 1` of that stack | `card id 0 of stack "<path>"` (card id 0: here it stays 1002) |
| a new stack, not saved | `stack "LidNorm"` |
| the same stack after `set the filename` + `save` | `stack "C:/.../lidN.livecode"`; a button on it: `button id 1003 of card id 1002 of stack "<path>"` |

Built: script-only stacks loaded from a file (host.stack_ref). Not built: the same for the harvest's own stack when it has
a file (real_app gives it one: every long id in Project Map would change); substacks of a stack with a file not measured.

## A library that is not in use; specialFolderPath("support"); caseSensitive and text operators (27 Nov, g1-06)

Measured with `lcmcp --standalone` (LiveCode 9.6.3 on Windows):

| What | LiveCode |
|---|---|
| `put Nope.Driver() into x` (no such handler anywhere, no library in use) | runtime error 219 (`219,311,7,Nope.Driver`): can't find handler; a `try` catches it and the error names the function |
| `value("Nope.Driver()")` | the same error 219 |
| the same function once its stack is `start using`-ed | runs (42) |
| `the Zq.Fn` for a custom function Zq.Fn (in a script) | compile error: `the X` is only for properties and built-in functions, never a custom function |
| `value("the Zq.Fn")` | error 618 |
| `specialFolderPath("support")` | `C:/Users/<name>/AppData/Roaming` (documents, home, desktop: `C:/Users/<name>/...`) |
| caseSensitive true: `"x" is in "X"`, `"AbC" begins with "a"`, `ends with "c"`, `"a" = "A"`, `"a" is among the items of "A,B"`, `offset("b","ABC")` | false, false, false, false, false, 0 (all case-sensitive) |

Ours since 27 Nov (g1-08): `values.fold` / `compare` and pyrt `among_items` follow the caseSensitive in all three
modes (tests/test_measured.py); a new runtime or stack starts it at false, an object's context made mid-handler keeps it.

So `unknown property "the users.driver"` in the Python play logs was only Python's wording for
`Users.Driver()` with LIB_USERS not in use: no `the` form is involved. In LiveCode the same call fails the same
way, because neither the xt3d test bench (xt3d_testBench_lib_mcp) nor LIB_DEV's game_player starts using
LIB_USERS; game_player starts LIB_DATA only for a game with an `.input.txt`, PhotonBall/VectorToss start it
themselves. lib_loading's Loading.User and GameNotes' Notes.DataRoot catch the error on purpose and fall back
($XT_USER / "OWNER"; the install's data_root.txt, `<support>/Vibecode3D/data_root.txt`, Documents/Data).
Python now says `can't find function Users.Driver` (same as LiveCode's meaning), and has the support folder.

Not fixed yet (Python, found while measuring): `is in`, `begins with`, `ends with`, `=`, `among`,
`offset` ignore caseSensitive true in the Python runtime (they always ignore case).

## Keys and focus in the play window (27 Nov, g1-02; NOT measured: the standalone server has no window or focus)

Asked of the standalone (`focus on field`, `click at`, `the focusedObject`): every answer came back empty, so
these follow the Dictionary and the owner's scripts, not a measurement. Measure them in the IDE when it is free.

| Question | What the runtime does now | Source |
|---|---|---|
| a rawKeyDown handler that does not pass | no keyDown follows (the key is not typed) | Dictionary (rawKeyDown); GameNotes relies on it ("the engine never sees this Escape") |
| order of rawKeyDown | front scripts, then the focused field or the card, its path | Dictionary |
| a click on the card or an image while a field has the focus | the field loses the focus (runtime, unchanged) | not checked |
| a card keyDown handler that never passes (Thrmnlra while playing) | a focused field gets no typing | message path: field, card, stack |

## create stack (measured 27 Nov, 9.6.3 standalone; for the Library's Play, x1-02 step 2)

`lock messages` / `create invisible stack "ProbeXY"` / `unlock messages`, then:

| asked | answer |
|---|---|
| `it` | `stack "ProbeXY"` |
| the defaultStack | unchanged (the stack that ran the create) |
| in the openStacks / the mainStacks | true / true (open at once, a main stack of its own) |
| the mainStack of it | ProbeXY |
| visible, cards, rect | false, 1, `32,32,288,288` |
| card 1's short name, the filename | `card id 1002` (no name), empty |
| set its script to text that does not compile | the result = `114,2,5` (error line), the script text is kept |
| set its script to good text | the result = empty |
| `show stack` then `go stack` | no open messages (it was already open); the defaultStack becomes it after go |
| `close stack` | closeCard, closeStack (to the card); the stack is still there (destroyStack false) |

## Stack window limits and resizeStack (measured 27 Nov, 9.6.3 standalone, `create invisible stack`; x1-08)

| asked | answer |
|---|---|
| a new stack's minWidth, minHeight, maxWidth, maxHeight, resizable | 32, 32, 65535, 65535, true |
| `set the width of stack` (rect 100,100,500,500 -> width 200) | 200,100,400,500: the centre is kept, as for controls; height the same |
| set the minWidth to 300, then the width to 200 | width 200: minWidth does not hold a script's size (the window system holds the owner's drag) |
| set the width to 200, then the minWidth to 300 | width stays 200 |
| set the maxHeight to 250, then the height to 400 | 250: maxHeight does clip a script's size (maxHeight 1000, height 1200 -> 1000) |
| resizable false, then set the width | the width changes (resizable is only about the owner's drag) |
| resizeStack after `set the rect/width/height of stack` | sent at once, every time the size changes, params newW,newH,oldW,oldH (default 256x256 -> rect 100,100,500,500: `400,400,256,256`; width 200: `200,400,400,400`; height 300: `200,300,200,400`) |
| resizeStack after `set the loc of stack` | none (only the size counts) |

Not measured (no window on the server): closeStackRequest on a close-box click. Used as LiveCode documents it: to the
stack's current card; passed (or no handler) = the stack closes; not passed = it stays open (LIB_ALPHA rule 12b
handlers set destroyStack and close the mainStack themselves).

## x1-04, the xt3d bench (measured 27 Nov evening, 9.6.3 standalone, helper C)

- `filter X with regex pattern P`: P is found ANYWHERE in the line (a search, not a whole-line match) and follows
  the caseSensitive: false (the default) = `"b"` keeps `abc`, `ABD`, `xbz`, `b`; true = only `abc`. `without regex
  pattern "B"` with caseSensitive false drops all four. `filter items of X with regex pattern` works on items.
  `with wildcard pattern "?B?"` and `with pattern "*b*"` match the whole line and follow the caseSensitive too
  (true: `"*b*"` keeps `abc`, not `ABD`). Before x1-04 Python read `regex` and `pattern` as variables (empty), so
  the bench's model list (`filter tFiles with regex pattern kModelTypes`) came out empty.
- `set` (any property: `set the itemDel`, `set the defaultFolder`, `set the cXx of me`) empties the result
  (built for global and object properties; `set the script of X` gives its compile errors as the result);
  `put`, `get`, `add` keep it (a failed `open file` = "can't open that file" stays through them).
  `set the defaultFolder to "Q:/nope"` (no such folder): the result is "can't open directory".
- `the screenLoc` = 768,432 and `the screenRect` = 0,0,1536,864 on his laptop (the middle of the screenRect).
- File commands (for the bench's check log, C:/xt3d/bench_checks.txt): `write "zz" to file p` with p not open = the
  result "file is not open for write"; `close file p` not open = "file is not open"; `open file p for append` adds
  at the end; `for write` empties the file first; `open file p` (no mode = update) writes over the start ("w" then
  "U" = "U"); a folder that is not there = "can't open that file". (`read from file` is not built in Python yet.)
- An option menu button (style menu, menuMode option): a new one's label is empty; `set the text` makes the label
  line 1 and the menuHistory 1; `set the menuHistory to 2` makes the label line 2.

## Graphic effects (x1-09; the arrays measured 28 Nov, the pixels measured 28 Nov evening)

The one probe (`create invisible stack`, a graphic with an outerGlow, `export snapshot from graphic ... with effects
to tVar as PNG`) never answered, and the standalone server (port 8767) stayed silent afterwards (lead told).
Wanted when it answers, no snapshot first: each effect's array after setting one key on a bare graphic (its
defaults: effects.DEFAULTS is LiveCode's DOCUMENTED meaning, from memory, until then); then, with the 26 Nov
roundRadius recipe (export snapshot to a file), the pixel profile of an outerGlow (size 10, spread 0 / 128) and
the direction of a dropShadow's angle. Harvested from his stacks (read, not measured): effects are arrays with keys
color, blendMode, opacity (0-255), filter (box3pass / gaussian), size, spread (0-255), range; shadows add distance,
angle, knockout; innerGlow adds source (edge); colorOverlay has color, blendMode, opacity.

**Measured 28 Nov** (standalone, `lcmcp --standalone --server run`, invisible test stack deleted after; no snapshot;
tests/test_effects.py checks every line below):
- Setting ONE key on an object with no such effect fills in the whole array. Defaults: size 5, color `0,0,0`,
  filter box3pass, opacity 191, spread 0, blendMode normal, range 255, angle 60, distance 5, knockout true,
  source edge. Keys per effect: outerGlow size color filter opacity spread blendmode range; innerGlow the same +
  source; innerShadow size color filter opacity spread blendmode angle distance; dropShadow the same + knockout;
  colorOverlay color opacity blendmode (the same keys his harvests carry: all 198 harvested effects are complete).
- A key the effect does not have (`outerGlow["angle"]`) stops with "can't set property". So do a non-number size,
  an unknown blendMode / filter / source, a bad colour, knockout "maybe". (After the bad colour the colour read
  `230,2,0`: not copied, it is an error anyway.)
- Numbers round half up (2.4 -> 2, 2.5 -> 3, 3.5 -> 4); below 0 -> 0; size, opacity, spread, range at most 255
  (999 -> 255); distance has no top (5000 stays). angle: rounded, below 0 -> 0 (-30, -400 -> 0), then mod 360
  (400 -> 40, 360 / 720 / 359.6 -> 0).
- Colour reads back as r,g,b (`red` -> `255,0,0`, `#00FF80` -> `0,255,128`); blendMode / filter read lower case
  (Multiply -> multiply, GAUSSIAN -> gaussian); keys in any case (`outerGlow["SIZE"]`).
- `set the outerGlow of X to tA` (tA: size 9, bogus 50): unknown keys dropped, the rest filled with the defaults.
  `set ... to empty` removes it (keys empty). `the outerGlow of X` alone reads empty (an array).
- xTalk trap: `the keys of the outerGlow of graphic "G"` does not compile in LiveCode ("error in source
  expression"); write `the keys of (the outerGlow of graphic "G")`. (Our runtime takes both.)
- **The pixels, measured 28 Nov evening** in LiveCode 9.6.3 WITH a window (the xt3d bench standalone, LIB_MCP port
  8766; `export snapshot from card 1 of stack "fxprobe" to file ... as PNG` answered at once and the picture is the
  card's own size, not stretched by the screen's 1.25). 26 probe cells (tests/effects_ref: red 60 x 60 squares on
  black, white effects, values from his stacks plus one-key sweeps; fxgrid.py lists them; 3 more cells after a review):
  - filter: box3pass and gaussian draw the SAME (size 1, 10, 25: identical to the last pixel). range 128 = 255: no effect.
  - outerGlow = a gaussian blur of the shape, sigma about max(1, 0.95 * (size / 3 + 0.4)) pixels (fitted; reach about
    0.7 * size: size 10 lights 8 pixels, 110 just outside the edge with opacity 255, 2 at the 8th).
  - spread grows the shape solid first, then blurs less: grow 1.1 * size * spread - 2 pixels (spread as 0..1),
    sigma times (1 - spread) ^ 0.75; spread 255 = a solid band (size 10: 9 pixels) with HARD round corners.
  - opacity scales the alpha straight (160: 110 -> 69).
  - dropShadow / innerShadow: angle runs CLOCKWISE from the right (0 = shadow to the right, 90 = below), distance in
    pixels; size 0 = a hard copy. Under a translucent object (blendLevel 50) the object and its effects are ONE layer:
    no shadow under the object, the shadow itself at half (255 -> 127); knockout true and false draw the same.
  - innerGlow source edge glows in from the edge (size 16 spread 16: 123 at the edge); source center glows from the
    middle out (size 10: 135 at the edge, 249 in the middle). Spread GROWS the shape for the inner effects too, so a
    big spread makes an inner glow thinner, not more solid (size 67 spread 47, NeonArcade's paddle: 80 at the edge).
  - colorOverlay: normal blend ((255,0,0) under (0,255,0) at 46 -> (209,46,0)).
  - lineSize 0 on a filled graphic (rectangle and oval measured): no border at all (the Python window drew a
    1-pixel black one: fixed).
  The Python window follows these (xtalk/stack/effects.py fx_size; tests/test_effects.py compares all 29 cells with
  LiveCode's pictures: mean 0.13, worst 0.44 of 255). Checked at scale 1 only (his windows run at 1.25: the sizes
  are scaled the same way, not compared with LiveCode at 1.25). Not measured: blendModes other than normal (all of his are
  normal), shapes other than a rectangle (the same shape texture is used for all).

## Object words cannot name variables (measured 28 Nov, 9.6.3 server in WSL)
- `local sb` (any case: sB, SB), `local btn`, `local fld` do not compile: error 219 then 172 at the name.
  `sb` = scrollbar, `btn` = button, `fld` = field. `local sQ`, `tB`, `kb`, `gb` compile.
- The Python parser accepts them (ISSUES 0029). Other object words not yet measured.

## Constants cannot name variables (measured 28 Nov, 9.6.3 standalone, `set the script` of a new stack; ISSUES 0031)
- Refused in any case (`pI` = `pi`) as a parameter (error 170), handler local (219), script local (219), global (148),
  `put/add/multiply ... into/to` target (44), `repeat with` / `repeat for each` variable (330), `delete local` (78):
  empty true false space comma return cr lf quote tab pi colon slash backslash null zero..ten formfeed crlf linefeed
  eof, and end up down left right (these four read as their own name).
- `newline` is NOT a constant: it compiles as a variable and, unset, reads "newline".
- `eof` is numToChar(4); `crlf` two chars; `linefeed` = lf. `put 1 into tA[pi]` compiles (pi as a key).
- The Python parser now refuses the same names (handler goes to #errors with LiveCode's number); tests/test_measured.py.

## `^` after `of` (measured 28 Nov, 9.6.3 standalone; found by the raylib example core_3d_camera_fps)

The operand after `of` (chunks, counts, `the abs of`, properties) is one factor: `^` stays outside it.

| expression | LiveCode | the Python parser before |
|---|---|---|
| `item 1 of "3,4" ^ 2` | 9 | error (item 1 of "3,4"^2) |
| `char 1 of "25" ^ 2` | 4 | 6 (char 1 of 625) |
| `the number of items of "a,b" ^ 2` | 4 | error |
| `the length of "abc" ^ 2` | 9 | |
| `word 2 of "1 5" ^ 2` | 25 | error |
| `the abs of -3 ^ 2` | 9 | |
| `item 1 of -3 ^ 2` | 9 | |
| `2 ^ 3 ^ 2` | 512 (right to left, as before) | 512 |

Fixed in `xtalk/parser.py` (`p_of`); the cases are in tests/expr_cases.txt and golden.json (answers put in by
hand from these lcmcp runs: tools/golden.py could not start its second LiveCode copy, slot 1, that day).

## Reserved words: every word LiveCode refuses as a variable name (measured 28 Nov, x1-19; ISSUES 0029)

How: every one-word name, synonym and Syntax word of the LiveCode Script dictionary (9.6.3 and OXT-Beyond 0.2.7)
plus every token of the engine's table (`engine/src/lextable.cpp`, livecode/livecode tag 9.6.3): 3719 words, each
compiled at 13 places with `set the script` of a new stack, on the 9.6.3 server AND OXT-Beyond's engine
(`tools/lc_reserved_words.py`; table `data/lc_dictionary/reserved_words.tsv`; parser table `xtalk/reserved_names.py`).

| place | refused | error |
|---|---|---|
| `local w` | 1269 | 219 (220 for `each`, `msg`) |
| `global w`, `constant w = 1`, a parameter (1st or later) | 1267 (same set: `each`, `msg` pass) | 148 / 219 / 170 |
| `repeat with w =`, `repeat for each line w in` | 49: the constants + up down left right end, arrow busy clock cross done hand help ibeam none plus scrollbarfactor watch infinity | 330 |
| `put/add/subtract ... into/after/to/from w` | 466 | 300, 41, 114, ... (6 / 404 for add / subtract) |
| `multiply/divide w by` | 469 (the 466 + to, rel, relative) | 252 / 80, 117, 44 ... |

- Refused at a declaration: object words and short forms (button btn field fld sb grc img cd bg player...), keywords
  (to of in the by each...), built-in function names (sin abs length...), property names (name width text left...),
  plural forms from the token table (buttons cards...). `pLayer` = player, `tExt` = text, `sIn` = sin, `tO` = to,
  `sBs` = sbs (scrollbars).
- `repeat with name = 1 to 2` and `put 1 into width` COMPILE (the property words pass there). What they do when run
  is NOT measured; the Python parser only matches compiling.
- OXT-Beyond 0.2.7 refuses the same, plus 3 words 9.6.3 accepts everywhere: hypertalkcompatible,
  usedesktopappearance, usesystemwindowcolor (its own properties). The parser follows 9.6.3.
- `delete local w` / `delete variable w` need `w` declared first (error 78 otherwise, any name).
- `put 1 before of item 2 of L` compiles and skips the stray `of` ("a,b" -> "a,1b"); `put 2 into of item 1 of L`
  likewise. `put 1 into of` alone is error 41. Found in the owner's Edit_Trace card script; the parser skips it too.
- Not matched on purpose: `multiply file by 2` / `binfile` compile in LiveCode, the Python parser refuses them.

## The Dictionary's database (read 28 Nov, x1-19)

The IDE Dictionary reads `Documentation/html_viewer/resources/data/api/api.sqlite` (9.6.3: 3943 entries, OXT-Beyond
0.2.7: 3349). Each entry is a LiveCode array with every byte shifted by the entry's first byte; the format is in
`tools/lc_dictionary_decode.py`. The engine's part comes from `docs/dictionary/*.lcdoc` (2078 files, plain text) in
livecode/livecode; the rest from the IDE, libraries and extensions. Decoded copies stay local (git-ignored).

## scaleFactor, fullScreen, fullScreenMode (measured 29 Nov 2026, 9.6.3 server and OXT-Beyond 0.2.7, no window)
- `set the scaleFactor of stack S to 1.5`: the rect, the width and the card's width stay as they were (900 wide stays
  900); the scaleFactor reads back 1.5. A scaled window keeps the game's own units.
- `set the fullScreenMode of stack S to "letterbox"` then `set the fullScreen of S to true`: both read back as set; with
  no screen the rect does not change. The Dictionary's modes: empty (resize, the old way), exactFit, letterbox (scaled,
  3:2 kept, bars), noBorder, noScale, showAll.
- With no window the screenRects is empty. What a shown window does with these is not measured yet (LIB_SCREENS step 1).

## Script locals are shared only BELOW their `local` line (measured 30 Nov 2026, 9.6.3 server)
A script: `command setIt / put 42 into sShared / end setIt`, `function readEarly / return sShared / end`, then
`local sShared`, then `function readLate / return sShared / end`. After `send "setIt"`: readEarly answers `sShared`
(its own unset variable: the literal), readLate answers empty. So a handler above the declaration never sees the
script local; setIt's 42 went into its own handler variable. xtalk_py does the same since 22 Dec (see the end of this file).

## binaryEncode "f*" encodes ONE number (measured 2 Dec 2026, 9.6.3 server)
`length(binaryEncode("f*", 1, 2, 3))` is 4 (one float, not three, although the dictionary says `*` encodes the rest
of the dataStrings), and `binaryEncode("f*", "1,2,3")` is an error. So a list of samples cannot become float bytes
in one call: the xt3d bridge has `xt3d_SamplesToData` / `xt3d_DataToSamples` (round 11). xtalk_py has no
binaryEncode / binaryDecode yet.

## sha1Digest / md5Digest / binaryDecode "H" and "h" (measured 3 Dec 2026, 9.6.3 standalone through lcmcp)
`sha1Digest` gives 20 bytes, `md5Digest` 16 (binary, one char a byte). `binaryDecode("H*", sha1Digest(textEncode("abc",
"UTF-8")), tH)` returns 1 and tH = a9993e364706816aba3e25717850c26c9cd0d89d (lower case). `h*` puts the low half of
each byte first ("AB" -> 1424). `H2H*` of "ABC" -> 2 values, 41 and 4243. `H3` of "AB" -> 414 (3 digits). `H*` of
empty returns 0 and leaves the variable as it was. Built in xtalk_py (branch binary-digest): h and H only; other
binaryDecode letters stop with "not built yet". (Priority Tube's stamp needs them: without them every move failed.)

## the files / the detailed files, urlEncode / urlDecode (measured 3 Dec 2026, 9.6.3 standalone on Windows)
`the detailed files` of the defaultFolder: one line a file, `urlEncoded name,size,,creation,modified,accessed,,,,777,`
(resource size, backup, owner, group and file type empty; seconds). `the detailed folders`: `..` alone first, then
`name,0,,...`. Over \\wsl$ the creation date equals the modified date. Order: over \\wsl$ LiveCode gave Z.txt before
"a b.txt" (the share's own order); xtalk_py keeps its case-blind order (a Windows disk's). `urlEncode` keeps letters,
digits and . - _ * ; a space is +; the rest is %XX of its byte in upper case (é = %E9). `urlDecode` "%C3%A9" is 2
chars (bytes, not UTF-8 decoded). Built in xtalk_py (branch binary-digest): Comfy Games reads its games through them;
LIB_EMITTERS reads `the files`.

## codepoint chunks (measured 3 Dec 2026)
With t = "a" & numToCodepoint(50883) & "b": `codepoint 2 of t` = 웃, `the number of codepoints of t` = 3,
`codepoint 2 to 3 of t` = 웃b, `codepoint 1 of empty` = empty. xtalk_py's chars are code points already, so
codepoint(s) is the char chunk (LIB_UNICODE's Unicode.Code needs it). `the mouseStack` (not measured, Dictionary):
the stack under the mouse; xtalk_py: ours when the mouse is inside its window, else empty (BitEditor reads it).

## lock messages, and a card changed while the stack opens (measured 12 Dec 2026, 9.6.3 standalone; f1-12, ISSUES 0048)
**What `lock messages` stops**: what the engine sends by itself because a script did something: closeCard,
preOpenCard, openCard, newCard/newButton/newField/newGraphic/newGroup, deleteButton/deleteCard, resizeStack,
openField, focusOut, the open and close messages of a stack (`go stack`, `close stack`), libraryStack; and the
setProp / getProp handlers (the property itself is set and read). **What still arrives**: `send` and `dispatch`.

| asked | answer |
|---|---|
| locked twice, unlocked once | false: on or off, not counted |
| `set the lockMessages to true`, then `unlock messages` | true, then false: the same switch |
| after `wait 30 milliseconds [with messages]` | still true |
| inside a `send ... in` message that runs during that wait | false: it starts unlocked, the waiting handler has its lock back |
| left locked when the last handler ends | false at the next message |

**A handler that goes to another card while the stack opens** (preOpenStack, preOpenCard or openStack doing
`go card "B"`, locked or not, there and back: 21 cases, 18 of them in tests/test_stack.py). The rule that fits all:
- openStack goes to the card that is current by then.
- preOpenCard and openCard are sent only while the card the opening began on is still the current one. Gone to B
  unlocked: B had its own preOpenCard and openCard from the `go`. Gone to B **locked: B gets no openCard at all**
  (the energy editor starts its frames from preOpenStack for that reason).
- There and back unlocked: the first card gets its openCard twice.
- Left locked in preOpenStack: nothing more is sent, as long as the script that opened the stack still runs. NOT
  measured: the same when the person opens the stack (no script running); xtalk_py guesses the lock ends with each
  handler there.

`create card` unlocked: closeCard (old), preOpenCard, openCard, then newCard (new). xtalk_py sends no new... /
delete... messages, no focusOut and runs no setProp / getProp handlers yet.

## imageSource of a char in a field (measured 12 Dec 2026, 9.6.3 standalone, Consolas; f1-13, ISSUES 0049)
- The char takes the **picture's width**; the chars after it move. The text keeps the char (`*`), `the imageSource`
  reads the id back, htmlText shows `<img src="1003" char="*">`.
- **It moves with its char** (`put "x" before field`); `sort lines of field` takes each picture along with its line;
  `set the text of field` drops it. An id no image has is kept and
  read back, the char itself shows.
- **fixedLineHeight true**: the line height stays. The picture's foot is 5 px over the line's bottom (4 px in size 9;
  sizes 9, 10, 11, 12, 14; textHeight unset, 18 and 24); a taller picture runs up over the line above, cut off only at the field.
- **fixedLineHeight false**: the line grows to the picture's height + 7 (size 9) or + 8 (sizes 10 to 14). NOT done in
  xtalk_py (one line height for the whole field), nor the `<img>` in htmlText.

## What LIB_SCREENS' menus use (measured 20 Dec 2026, headless, 9.6.3 AND OXT-Beyond, the same in both unless said; tube s1-19)
- **delete stack "X"** (made by a script): `closeCard`, `closeStack`, then `deleteStack` to its card; its pending messages go. The
  defaultStack is the one before. `delete it` / `delete tVar`: the object the text names; words that name none: an error.
- **delete word** takes the space after the word; the last word takes the space before it and all after it.
- **repeat with i = 8 to 5 step -1** counts down, with `to` as well; a step the other way gives no pass.
- **sort** keeps a return at the end at the end. After a last comma there is one more, empty item: sorted with the others.
- **lineOffset, itemOffset, wordOffset**: the number of the chunk that CONTAINS the text; `the wholeMatches` true: that IS it. With a
  number to skip, the answer (and `offset`'s) counts from after the skipped ones. An empty text: 0.
- **dispatch / send**: an error in the handler reaches the caller. A dispatch nobody handles keeps `the result`. A command's
  returned array is `the result`, still an array.
- **set the script** with a mistake: the result's lines are `code,line,character[,token]` (the character: where the line's second word
  begins). Ours: the near code, then our own words on the next line. A run-time error caught by `try` is `code,line,character` lines in the
  engines; ours are words (not done: no line number).
- **put into url** in a folder that is not there: the result is `can't open file`, nothing is made.
- **An image given a GIF** (`put tBytes into image`): `the frameCount`, `the currentFrame` (kept within 1 and the count); a new GIF has
  repeatCount -1 and plays, 0 holds it, n ends on the last frame; hidden, it does not go on. Without lockLoc the image takes the picture's
  size about its middle. Emptied: frameCount 0, frame 1, the rect stays.
- **Optimized GIFs, 9.6.3** (110 frames of 14 of our small GIFs, reached with `set the currentFrame`): 101 came out as ours, 9 did not (Grid
  Sprint 8 to 12, 186, 372; Antack 106; Antack Fresh 167). In all but one of the pixels looked at, ours was nearer the whole-picture copy of the GIF, so
  ours stays. Why the engine differs is not known; frames playing by themselves were not compared.
- **measureText(text, object, "size")**: width, height. On Windows (the standalone, "Hello World RESUME" at 12, 24, 36): Segoe UI 114,18 228,36 343,53;
  Arial 116,18 232,31 349,48; Consolas 118,17 237,32 356,49; Verdana 123,16 247,33 370,49; Impact 97,19 194,33 291,51; Georgia 119,18 238,31 357,49;
  Book Antiqua 119,19 238,32 357,47. Ours is 1 to 8% narrower. The Linux engines have one fallback font for all: no use for this.
  A button's formattedWidth / Height: that and its margins.
- **destroyStack true, then close**: inside one running handler, headless, both engines still find the stack. What a shown window does was not
  measured; here it goes at once.
- **the fontNames**: every family on the computer. A font other than Segoe UI is drawn at its own height (raylib scales a font's whole box;
  LiveCode's textSize is the letters' own size), standing on the same line.
- **go to a hidden stack** (`go stack`, `go card 1 of stack`, `go invisible stack`): it becomes the defaultStack and stays hidden. Open messages
  go to it only when it was closed (`create stack` counts as open).
- **floor(-2.1)** is -3, **ceil(-2.1)** is -2.
- **the mode of a stack**: 1 while it is open, also hidden; 0 closed.
- **start player / stop player** (22 Dec, OXT-Beyond and 9.6.3 headless, a player with no media or a missing file): no error; the
  paused (OXT-Beyond false, 9.6.3 true) and the currentTime (0) stay as they were. Ours: accepted, nothing happens (no sound here).

## The fileName of a made stack; focus in a stack that is not shown; $NAME in arguments (22 Dec, tg-06)

Measured in OXT-Beyond and the 9.6.3 server (oxt_headless.py --engine both); the focus also in LiveCode 9.6.3 on Windows
(`lcmcp --standalone run --server`).

| What | The engines |
|---|---|
| `create invisible stack "S"`, `set the fileName of stack "S" to "/a/x.livecode"` (no such file) | accepted, the result empty; the fileName and the effective fileName give it back; the long id = `stack "/a/x.livecode"` (OXT-Beyond) |
| `focus on field "zf"` / `select after char 4 of field "zf"` in an invisible stack (mode 1) | the focusedObject stays empty; the selectedChunk = `char 5 to 4 of field 1` (here: empty) |
| `T.Show $HOME & "/a", 1`, `dispatch "X" to me with $HOME & "/b"` | `$HOME` starts an expression there as anywhere |
| `put "zz" into $NAME` (also after, add) | sets the environment variable, shell() sees it. Not built here: "can't put into that" |

## Measured for the open tickets (22 Dec 2026, tg-07)

9.6.3 server and OXT-Beyond (oxt_headless.py --engine both, the same answers in both) unless said; clicks and pixels in 9.6.3 on
Windows (`lcmcp --standalone run --server`, a small stack off the screen: `go stack` first, then `click at` works).

**Declared below a handler** (0037): a `constant` is hidden from the handlers above it too, like `local` and `global`. A handler
above that NAMES the word has a variable of its own (`do` in it uses that one); one that does not name it still reaches the
script local through `value("sX")`.

**Constants** (0035): arrow 29, busy 6, clock 14, cross 7, hand 28, help 15, ibeam 9, none 0, plus 13, watch 14, scrollbarfactor
65535, end and endoffile = eof (character 4), infinity `inf`. done, down, left, right, up read as their own word. The TEXTS inf,
infinity, nan (any case, + or - before them) are numbers too: `"inf" is a number` true, `"infinity"+1` = inf, infinity is an
integer true, infinity > 5 true, infinity = infinity true. `infinity*0` is a "not a number": `-nan(ind)` on Windows, ours `nan`.

**Where a click hits** (0058; controlAtLoc and within() agree): on a graphic `filled` and `opaque` are ONE setting. Filled: its
shape. Unfilled: only its line, lineSize wide, inside the rect (rectangle, roundrect: lineSize 0 = nowhere; oval: lineSize + 2
on the left and top); a polygon, curve or line within sqrt(15 + (lineSize div 2)^2) pixels of the line. A polygon without points:
its whole rect. A label, blendLevel 100, a transparent field, button or image: no difference. A disabled control is not there at
all: the click goes to what lies behind. Not copied: from lineSize 10 on, a big polygon is hit far from its line at some
places (looks like a number overflowing in the engine). Not measured: `regular` graphics (no answer without a screen).
A polygon's rect grows by its line (points 200..600, lineSize 1: 199,199,601,601; 4: 197,197,603,603). Ours does not yet (ISSUES 0086).

**selectionChanged** (0028, 9.6.3 on Windows): comes on the release, before mouseUp. List field: mouseDown, selectionChanged,
mouseUp, also for the line already chosen, also with traversalOn false; below the last line only mouseDown, mouseRelease, and the
hilite stays. Unlocked field: openField, selectionChanged, no mouseDown or mouseUp. Locked field: mouseDown, selectionChanged,
mouseUp; with traversalOn false no selectionChanged. A mouseDown that hides the field: mouseRelease, no selectionChanged. Set by a
script (`set the hilitedLine`, `select line 3`): none. `select line 3 of field` hilites it in a list field. Not copied: a drag over a
list field chose lines 1,2,3 without multipleHilites. Not measured: the arrow keys.

**Colours without a colour of their own** (0051, pixels): a field, its scrollbar and a standard button do NOT take the colour of
the stack, card or group (though `the effective backgroundColor` says so): 9.6.3 on Windows 255, 240, 225 grey; OXT-Beyond's dark
look 32, 23, 32. An opaque or menu button does take the stack's.

## 23 Dec 2026 (tg-09): group, save, menuHistory, line margins, lockLoc (OXT-Beyond and 9.6.3 without a screen, both the same)

- `group A and B...`: only `and` joins (a comma is an error). The controls must sit on one card and in no group, else error 796. They keep the
  order they are listed in; margins 4, rect = theirs and 4 all round; the templateGroup is NOT used. `it` = the new group's long id. It
  goes on top of the card; when the topmost thing there is a group with controls in it, just under that one. `ungroup G`: its controls take
  its place. (The engine gives the next new group the old id again; Python does not.)
- `save stack X`: without a file `the result` is "stack does not have a filename"; a file it can not write: "can't open stack file".
- The rect of a line, polygon or curve = its points and `lineSize div 2 + 1` on every side (lineSize 0: nothing). Setting the lineSize fits
  it again; setting the rect puts the points into the rect less that margin; relativePoints count from there too. An arrow reaches further.
- Setting the width or height keeps the centre, but the topLeft when the control's `lockLoc` is true (every kind of control).
- `set the menuHistory` of a menu button: past the last line = the last. When it changes: `menuPick new, old` at once (old only for tabbed, option
  and combobox; empty for pulldown and popup), none while messages are locked, none when it stays the same.
- `the enabled` = not the disabled, to read and to set.
- `the mouseLoc` without a screen: the screen's 0,0 counted from the window's corner (window at -10,89: 10,-89).
- `set the text` of a menu button (every menuMode): the menuHistory is 1 again, no menuPick.
- Typing, Backspace, Return, paste in a field: `textChanged` to the field a moment later, the caret already behind it; a script's own
  change sends none. With the caret in a field `the selectedLine` = "line 2 of field 1", `the selectedChunk` = "char 6 to 5 of field 1",
  `the selectedField` = "field 1"; all empty without one.
- `the target` in `the short name of the target` is the object itself, also when another control has its name or a script changed the
  defaultStack; put into a variable it is only its name.
- `the long owner`: of a control "card id 1002 of stack "S"", of a card "stack "S"". `the number of` a control counts its own kind (grouped ones too); `the layer` counts all.

## 24 Dec 2026 (em-01): text places, groups, points, send (OXT-Beyond and 9.6.3 without a screen, both the same)

- Text in a field starts at the left margin, and at the top margin less 4; right and bottom likewise. A shown border adds borderWidth - 2 on each side.
- `tabStops` are places counted from the text's start; after the last one they go on by the last step; none set = every 8 spaces.
- A group's rect fits its visible controls, its margins and its shown border, at every move, show, hide, create or delete; with lockLoc true it stays
  as it is and what lies outside is cut off. A script that moves a group moves its controls along.
- `set the points`: blank lines at the start are dropped, several blank lines count as one, negative halves round away from zero. The rect of a
  polygon is never thinner than 8 (a line and a curve may be).
- The rect of a graphic with markers: the markers' reach round the points and `markerLineSize div 2 + 1`.
- `send "arrowKey down"`, ``send "keyDown `"``: a word after the message's name that is no value arrives as that word.
- `select after char 3 of tField`, with the field's long id in tField, works like the field itself.
- `the controlAtLoc` gives `control N`, N counted among all controls of the card, not among its own kind.

## 24 Dec 2026 (fa-01): points and arrays (OXT-Beyond and 9.6.3 without a screen, both the same)

- `set the points`: an empty line at the END stays, once: "1,1 / 10,10 / (empty)" reads back as "1,1", "10,10" and a return; the number of its
  lines is still 2. One return at the end is no empty line.
- An array handed to a handler is that handler's own, whatever changes meanwhile (the script local or global it came from, a deeper handler):
  tests/borrow_cases.txt, 25 cases. Handed as a value AND as an @ parameter in the same call, the value stays as it was.

## Fields, clicks, floating windows (24 Dec 2026; OXT-Beyond and 9.6.3 agree)
- A whole new text (put into, set the text, set the htmlText, sort) scrolls the field to its top. `put after`, `put before` and changing one line keep the scroll,
  never past the end of the text.
- The clickLoc, clickLine, clickText, clickChunk and clickField hold the last mouse press. Right of a line's end: the line, but no word. Below the last line: nothing.
  In a list field the clickText is the whole line.
- `the hilitedText` is the text of the hilited lines.
- `the effective backgroundColor` (and the other colours and text properties) is the object's own, else its group's, its card's, its stack's.
- A message sent to an object in another stack runs with that stack as the defaultStack; afterwards the old one is back, unless the handler set it itself.
- `palette stack X` does not make an invisible stack visible. Its `mode` is 4 either way.
- `field i + 12` is field (i + 12), not the text of field i plus 12.
- `word 1 to -1 of char 3 to -1 of x` does not compile: put brackets round the inner chunk.
