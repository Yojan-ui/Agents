"""Split a shell command into simple commands. Good enough for guard rails, not a full shell parser."""
import re
import shlex

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n[ \t]*\2(?=\s|$)", re.S)
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "xargs", "exec", "builtin", "nice", "then", "do", "else", "!", "{", "("}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
OPERATORS = set(";&|()\n")


def drop_heredocs(cmd):
    """Remove heredoc bodies, unless a program that would run them reads them."""
    def sub(m):
        line = cmd[cmd.rfind("\n", 0, m.start()) + 1:m.start()]
        if re.search(r"\b(bash|sh|zsh)\b", line):
            return " " + m.group(3) + "\n" + m.group(4) + "\n"
        if re.search(r"\b(psql|mysql|mariadb|sqlite3|mongosh?|python3?|node|ruby|perl|ssh)\b", line):
            return " " + shlex.quote(m.group(4)) + m.group(3) + "\n"
        return " " + m.group(3) + "\n"
    return HEREDOC.sub(sub, cmd)


def tokens(cmd):
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def segments(cmd, depth=0):
    """Yield (words, redirect_targets, piped_from) for each simple command, following sh -c and $(...)."""
    cmd = drop_heredocs(cmd.replace("\\\n", " "))
    try:
        toks = tokens(cmd)
    except ValueError:
        toks = [t for t in re.split(r"([;&|\n]+)|\s+", cmd) if t]
    out, words, redirs, prev, i = [], [], [], None, 0

    def flush(op):
        nonlocal words, redirs, prev
        if words or redirs:
            out.append((words, redirs, prev))
        prev = words[0] if words and op == "|" else None
        words, redirs = [], []

    while i < len(toks):
        t = toks[i]
        if t and set(t) <= set("<>&") and ("<" in t or ">" in t):
            if i + 1 < len(toks):
                redirs.append((t, toks[i + 1]))
            i += 2
            continue
        if t and set(t) <= OPERATORS:
            flush(t)
        elif not (t.isdigit() and i + 1 < len(toks) and toks[i + 1][:1] in "<>" and toks[i + 1][:1]):
            words.append(t)
        i += 1
    flush(";")
    for w, r, p in out:
        w = unwrap(w)
        yield w, r, p
        if depth < 3:
            if w and w[0].rsplit("/", 1)[-1] in SHELLS and "-c" in " ".join(w[1:3]):
                for j, x in enumerate(w[1:], 1):
                    if x.startswith("-") and x.endswith("c") and j + 1 < len(w):
                        yield from segments(w[j + 1], depth + 1)
                        break
            elif w and w[0] == "eval":
                yield from segments(" ".join(w[1:]), depth + 1)
            for x in w:
                for inner in re.findall(r"\$\(([^()]+)\)|`([^`]+)`", x):
                    yield from segments(inner[0] or inner[1], depth + 1)


def script_arg(words):
    """Index of the word that is a pattern or program text for sed, awk or grep, so it is not a path. None if unsure."""
    prog = words[0].rsplit("/", 1)[-1] if words else ""
    if prog not in ("sed", "gsed", "awk", "gawk", "grep", "egrep", "fgrep", "rg"):
        return None
    i = 1
    while i < len(words):
        w = words[i]
        if w in ("-e", "--regexp", "--expression") or prog in ("sed", "gsed") and re.match(r"-[nErsu]*e$", w):
            return i + 1 if i + 1 < len(words) else None
        if w.startswith(("--regexp", "--expression", "--file")) or re.match(r"-[a-zA-Z]*f$", w):
            return None  # the text is elsewhere, so every other word may be a path
        if prog in ("awk", "gawk") and w in ("-F", "-v"):
            i += 1
        elif w and not w.startswith("-"):
            return i
        i += 1
    return None


def unwrap(w):
    w = list(w)
    while w:
        if re.match(r"^[A-Za-z_]\w*=", w[0]):
            w.pop(0)
        elif w[0] in WRAPPERS:
            first = w.pop(0)
            if first == "command" and w and w[0] in ("-v", "-V"):  # only looks a program up
                return ["type"] + w[1:]
            if first in ("sudo", "env", "xargs", "nice", "time"):
                while w and w[0].startswith("-"):
                    flag = w.pop(0)
                    if flag in ("-u", "-n", "-I", "-P", "-L", "-g") and w:
                        w.pop(0)
        else:
            break
    return w
