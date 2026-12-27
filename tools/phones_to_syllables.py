#!/usr/bin/env python3
"""Turn phone labels into (onset, nucleus, coda) in PROP-9 pack keys.

english:  split_english(["AE1", "V", "AH0", "N", "UW2"]) -> three syllables.
          One syllable per vowel. Between two vowels, the longest run of
          consonants that can start an English word goes to the later one
          (maximal onset); the rest closes the earlier one.
mandarin: mandarin_parts("x", "iang") -> (("x", "y"), "a", "ng"), and
          mandarin_labels() back. Finals are named as GTSinger names them:
          pinyin with iou, uei, uen written out and v for ü.

Not part of the wire format: a client may split words another way. Stdlib only.
Run:  python3 tools/phones_to_syllables.py      (self-test against the packs)
"""
import json, os

ENG_VOWELS = set("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split())
# Two- and three-consonant word onsets. Every single consonant but NG can start
# a syllable.
ENG_ONSETS = {tuple(o.split()) for o in (
    "P L,P R,P Y,B L,B R,B Y,T R,T W,D R,D W,K L,K R,K W,K Y,G L,G R,G W,G Y,"
    "F L,F R,F Y,V Y,TH R,TH W,SH R,HH W,HH Y,M Y,S P,S T,S K,S M,S N,S L,S W,S F,"
    "S P L,S P R,S P Y,S T R,S K R,S K W,S K Y").split(",")}


def _starts_syllable(run):
    return len(run) == 0 or (len(run) == 1 and run[0] != "NG") or tuple(run) in ENG_ONSETS


def split_english(phones):
    """[(first, last+1, onset, nucleus, coda)], indices into `phones`. Stress
    digits are dropped. Phones with no vowel among them give []."""
    p = [x.rstrip("012") for x in phones]
    v = [i for i, x in enumerate(p) if x in ENG_VOWELS]
    if not v:
        return []
    cuts = [0]
    for a, b in zip(v, v[1:]):
        c = a + 1
        while not _starts_syllable(p[c:b]):
            c += 1
        cuts.append(c)
    cuts.append(len(p))
    return [(s, e, tuple(p[s:n]), p[n], tuple(p[n + 1:e])) for s, e, n in zip(cuts, cuts[1:], v)]


# final label -> (glide, nucleus, coda)
MAN_FINALS = {
    "a": ("", "a", ""), "o": ("", "o", ""), "e": ("", "e", ""), "i": ("", "i", ""), "u": ("", "u", ""), "v": ("", "ü", ""),
    "ai": ("", "a", "i"), "ei": ("", "e", "i"), "ao": ("", "a", "u"), "ou": ("", "o", "u"), "er": ("", "e", "r"),
    "an": ("", "a", "n"), "en": ("", "e", "n"), "in": ("", "i", "n"), "vn": ("", "ü", "n"),
    "ang": ("", "a", "ng"), "eng": ("", "e", "ng"), "ing": ("", "i", "ng"), "ong": ("", "o", "ng"),
    "ia": ("y", "a", ""), "ie": ("y", "ê", ""), "iao": ("y", "a", "u"), "iou": ("y", "o", "u"),
    "ian": ("y", "ê", "n"), "iang": ("y", "a", "ng"), "iong": ("y", "o", "ng"),
    "ua": ("w", "a", ""), "uo": ("w", "o", ""), "uai": ("w", "a", "i"), "uei": ("w", "e", "i"),
    "uan": ("w", "a", "n"), "uen": ("w", "e", "n"), "uang": ("w", "a", "ng"), "ueng": ("w", "e", "ng"),
    "ve": ("yu", "ê", ""), "van": ("yu", "ê", "n"),
}
_BACK = {v: k for k, v in MAN_FINALS.items()}


def mandarin_parts(initial, final):
    """(onset keys, nucleus, coda or ''). `initial` is '' when there is none."""
    glide, nucleus, coda = MAN_FINALS[final]
    return tuple(x for x in (initial, glide) if x), nucleus, coda


def mandarin_labels(onset, nucleus, coda):
    """Inverse of mandarin_parts: (initial, final)."""
    onset = list(onset)
    glide = onset.pop() if onset and onset[-1] in ("y", "w", "yu") else ""
    return (onset[0] if onset else ""), _BACK[glide, nucleus, coda]


def self_test():
    packs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packs")
    eng, man = (json.load(open(os.path.join(packs, n + ".json"), encoding="utf-8")) for n in ("english", "mandarin"))
    assert ENG_VOWELS == set(eng["vowels"])
    assert all(c in eng["consonants"] for o in ENG_ONSETS for c in o)
    for word, want in {
        "HH AA1 R T": "HH-AA-R T", "B Y UW1 T AH0 F AH0 L": "B Y-UW- T-AH- F-AH-L",
        "S T R EH1 NG K TH S": "S T R-EH-NG K TH S", "S IH1 NG IH0 NG": "S-IH-NG -IH-NG",
        "EH1 K S T R AH0": "-EH-K S T R-AH-", "K AH1 L ER0 Z": "K-AH- L-ER-Z",
        "AH0 N D": "-AH-N D", "P R AA1 M AH0 S AH0 Z": "P R-AA- M-AH- S-AH-Z", "S": "",
    }.items():
        phones = word.split()
        syls = split_english(phones)
        got = " ".join(f"{' '.join(o)}-{n}-{' '.join(c)}" for _, _, o, n, c in syls)
        assert got == want, (word, got, want)
        if syls:  # every phone is in exactly one syllable
            assert [x for a, b, *_ in syls for x in phones[a:b]] == phones
    initials = [""] + [k for k in man["consonants"] if k not in ("y", "w", "yu")]
    seen = set()
    for f in MAN_FINALS:
        for i in initials:
            o, n, c = mandarin_parts(i, f)
            assert all(k in man["consonants"] for k in o) and n + c in man["finals"], (i, f)
            assert mandarin_labels(o, n, c) == (i, f)
            seen.add((o, n, c))
    assert len(seen) == len(MAN_FINALS) * len(initials)
    print(f"ok: english splits; {len(MAN_FINALS)} mandarin finals x {len(initials)} initials round-trip")


if __name__ == "__main__":
    self_test()
