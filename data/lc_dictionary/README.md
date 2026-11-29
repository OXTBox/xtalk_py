# lc_dictionary: what LiveCode's own Dictionary and compiler say about words (x1-19, 28 Nov 2026)

| File | What |
|---|---|
| `reserved_words.tsv` | 3719 words x 13 places a variable is named: LiveCode's error code (empty = compiles), 9.6.3 and OXT-Beyond side by side. Made by `tools/lc_reserved_words.py`. |
| `lextable_words.txt` | the 1665 words of LiveCode 9.6.3's token table (`engine/src/lextable.cpp`, livecode/livecode on GitHub, tag 9.6.3): candidates only |
| `decoded/` | (git-ignored, local) the whole Dictionary as JSON, from `tools/lc_dictionary_decode.py` |

`xtalk/reserved_names.py` is generated from `reserved_words.tsv`; the parser refuses a name where LiveCode does.
Findings: `docs/LIVECODE_FACTS.md`, "Reserved words".
