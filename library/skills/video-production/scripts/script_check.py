#!/usr/bin/env python3
"""Measure a script or story: does it fit the clock, where is it vague, and where does it sound machine-made?

  script_check.py script.md --seconds 45                a reel: every row against its own time slot
  script_check.py script.md --seconds 600 --wpm 150     a long video
  script_check.py story.md --story                      prose or a narrative outline

Reads the spoken column of a Markdown table if there is one, otherwise the whole text without headings and [directions]. The time check
works in any language written with spaces (set --wpm). The wording checks know English only. It finds habits, not quality: fix a line
because it is weak, never to please this script. Standard library only.
"""
import argparse
import re
import statistics as st
import sys

STOCK = ["in today's video", "in this video", "welcome back", "hey guys", "hi guys", "without further ado", "let's dive in", "dive into", "deep dive", "buckle up",
         "little did", "but here's the thing", "here's the thing", "here's the kicker", "but wait, there's more", "the best part", "spoiler alert", "plot twist", "game changer",
         "game-changer", "in a world where", "ever wondered", "have you ever", "imagine this", "picture this", "what if i told you", "let that sink in", "at the end of the day",
         "in today's fast-paced", "fast-paced world", "the power of", "unlock", "unleash", "elevate", "seamless", "testament to", "tapestry", "delve", "embark", "journey of",
         "navigate the", "realm of", "ever-evolving", "cutting-edge", "revolutioni", "harness the", "it's important to note", "needless to say", "more than just", "changed everything",
         "changes everything", "nothing would ever be the same", "couldn't help but", "a mix of", "sent shivers", "breath she didn't know", "breath he didn't know",
         "breath they didn't know", "eyes sparkl", "heart pounding", "heart raced", "voice barely above a whisper", "hung in the air", "the weight of", "a sense of", "stood as a",
         "whispered secrets", "danced in the", "smash that", "like and subscribe", "don't forget to subscribe"]
GREETING = re.compile(r"^\W*(hi|hey|hello|welcome|good (morning|evening)|what'?s up|so,? today|today,? (we|i)|in this video|my name is|i'?m \w+ and)\b", re.I)
NOT_BUT = re.compile(r"\b(?:not|isn't|wasn't|aren't|weren't|never|no longer) (?:just |only |simply |merely |about )?[^.?!;]{2,60}?[,.;:\u2014-]+ ?(?:but|it's|it is|it was|they're|this is|that's)\b", re.I)
ASKED = re.compile(r"(?:^|[.!?] )(?:The |And the |So |But )?[\w' ]{2,30}\? [A-Z][^.?!]{1,60}[.!]")
TRIPLE = re.compile(r"\b[\w'-]+(?: [\w'-]+)?, [\w'-]+(?: [\w'-]+)?,? and [\w'-]+", re.I)
FILTER = re.compile(r"\b(?:he|she|they|i|we|[A-Z][a-z]+) (?:could )?(?:saw|see|heard|hear|felt|feel|noticed|realised|realized|watched|wondered|knew|thought|seemed)\b")
NAMED = re.compile(r"\b(?:was|were|felt|feeling|with|in) (?:so |very |deeply |a mix of )?(sad(?:ness)?|happy|happiness|joy|angry|anger|afraid|fear|scared|lonely|loneliness|proud|pride|hopeful|hope|nervous|excited|grief|despair|love|determination|regret)\b", re.I)
MORAL = re.compile(r"\b(realised|realized|understood|learned|learnt|knew) that\b|\bin that moment\b|\band (that|so),? (was|is) (how|why|when)\b|\breminds? us\b|\bsometimes,", re.I)


def clock(x):
    """'0:05-0:12', '5–12s' or '3s' as (start, end) in seconds"""
    got = [sum(float(p) * 60 ** i for i, p in enumerate(reversed(t.split(":")))) for t in re.findall(r"\d+(?::\d\d){0,2}(?:\.\d+)?", x)]
    return (got[0], got[1]) if len(got) > 1 and got[1] > got[0] else None


def bare(t):
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    return re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]|<[^>]+>|[*_`#>|]", " ", t)).strip(" \"\u201c\u201d")


def read(path):
    """[(line, slot or None, text)]"""
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().replace("\u2019", "'").split("\n")
    rows, out, col, when, used = [], [], None, None, False
    for n, l in enumerate(lines, 1):
        if l.lstrip().startswith("|"):
            cells = [c.strip() for c in l.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
                continue
            low = [c.lower() for c in cells]
            said = [i for i, c in enumerate(low) if re.search(r"spoken|voice|says|narrat|dialogue|words said|\bvo\b|audio \(", c) and len(c) < 40]
            if said and col is None:
                col, when = said[0], next((i for i, c in enumerate(low) if re.search(r"time|sec|clock", c)), None)
                continue
            if col is not None and len(cells) > col:
                used = True
                text = bare(cells[col])
                if text.strip("-\u2013\u2014 ") and text.lower() not in ("none", "(none)", "silence", "no words"):
                    rows.append((n, clock(cells[when]) if when is not None else None, text))
        else:
            col = None if not l.strip() else col
            if l.strip() and not l.lstrip().startswith("#") and not re.match(r"\s*(---|```|!\[)", l) and bare(l):
                out.append((n, None, bare(re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", l))))
    return (rows, True) if used and rows else (out, False)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--wpm", type=float, default=150, help="speaking pace in words a minute")
    ap.add_argument("--story", action="store_true")
    a = ap.parse_args(argv)
    rows, table = read(a.file)
    if not rows:
        print("no text found")
        return 1
    text, notes = " ".join(t if re.search(r"[.!?:,;\u2014-][\"')\u201d]*$", t) else t + "." for _, _, t in rows), []
    words = re.findall(r"[\w'-]+", text)
    print("%d words%s, %d:%02d at %d words a minute" % (len(words), " in the spoken column" if table else "", *divmod(round(60 * len(words) / a.wpm), 60), a.wpm))
    if a.seconds:
        share = 60 * len(words) / a.wpm / a.seconds
        if share > 1.03:
            notes.append("TOO LONG: %d words over. Cut whole lines, not syllables" % round(len(words) - a.seconds * a.wpm / 60))
        elif share < 0.6:
            notes.append("words fill %d%% of the time. Good if pictures carry the rest, thin if not" % (100 * share))
    for n, slot, t in rows:
        if slot:
            count, room = len(re.findall(r"[\w'-]+", t)), (slot[1] - slot[0]) * a.wpm / 60
            if count > room * 1.2 + 1:
                notes.append("line %d: %d words in %g seconds, room for %d" % (n, count, slot[1] - slot[0], room))
    sent = [s for s in re.split(r"(?<=[.!?])[\"')]* +", text) if re.search(r"\w", s)]
    size = [len(re.findall(r"[\w'-]+", s)) for s in sent]
    print("opens: %s" % " ".join(text.split()[:25]))
    if not a.story and GREETING.match(text):
        notes.append("the opening is a greeting or an announcement. Start with the thing itself")
    for n, _, t in rows:
        low = t.lower()
        for p in STOCK:
            if re.search(r"\b" + re.escape(p), low):
                notes.append("line %d: stock phrase %r" % (n, p))
    if len(sent) > 7:
        spread = st.pstdev(size) / st.fmean(size)
        if spread < 0.45:
            notes.append("sentences are all about the same length (%.0f words, spread %.2f). Vary them: real speech runs from 2 to 25" % (st.fmean(size), spread))
        per = len(words) / 1000
        for name, rx, most in (("'not this, but that' turns", NOT_BUT, 2), ("questions answered by the next sentence", ASKED, 2), ("lists of exactly three", TRIPLE, 5), ("long dashes", re.compile("\u2014"), 4)):
            k = len(rx.findall(text))
            if k > max(2, most * per):
                notes.append("%d %s. Keep the one that earns it" % (k, name))
    if not a.story:
        for s, k in zip(sent, size):
            if k > 28:
                notes.append("hard to say in one breath (%d words): %s..." % (k, " ".join(s.split()[:9])))
    first = [re.sub(r"\W", "", s.split()[0]).lower() for s in sent]
    for i in range(len(first) - 3):
        if len(set(first[i:i + 4])) == 1 and (i == 0 or first[i - 1] != first[i]):
            notes.append("four sentences in a row start with %r: %s..." % (first[i], " ".join(sent[i].split()[:6])))
    # a stretch with no name, number, quote or question is usually a claim without a scene
    solid = [bool(re.search(r"\d|[\"\u201c?]| [A-Z][a-z]+|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|hundred|thousand)\b", s)) for s in sent]
    run = start = 0
    for s, k, ok in list(zip(sent, size, solid)) + [("", 0, True)]:
        if ok:
            if run >= (80 if not a.story else 150):
                notes.append("%d words without a name, number, quote or question, from: %s..." % (run, " ".join(start.split()[:8])))
            run = 0
        else:
            start, run = (s if not run else start), run + k
    if a.story:
        per = max(1, len(words) / 1000)
        for name, rx, most in (("'she saw / he felt' filters between reader and event", FILTER, 5), ("feelings named instead of shown", NAMED, 3)):
            k = [m[0] for m in rx.finditer(text)]
            if len(k) > most * per:
                notes.append("%d %s: %s" % (len(k), name, ", ".join(dict.fromkeys(k[:5]))))
        tail = " ".join(sent[-3:])
        if MORAL.search(tail):
            notes.append("the ending explains its own meaning: ...%s" % " ".join(tail.split()[-18:]))
        talk = sum(len(m.split()) for m in re.findall(r"[\"\u201c]([^\"\u201d]+)[\"\u201d]", text))
        print("dialogue %d%% of the words" % (100 * talk / len(words)))
    for x in notes:
        print("- " + x)
    if not notes:
        print("no habits found. Now read it aloud.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
