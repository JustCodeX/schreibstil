#!/usr/bin/env python3
"""Measures writing style and marks conspicuous passages. Never changes a text.

  style.py setup                          create style.json and STYLE.md in the current folder
  style.py profile own FILE/FOLDER...     measure your own tone (into style-profile.json)
  style.py profile model FILE/FOLDER...   measure role models, e.g. papers as PDF
  style.py check FILE... [--json]         hints with line numbers (.tex, .md, .txt)
  style.py hook                           check before every Git commit, does not block

Checks German and English texts. The language is detected per text.

Muting in LaTeX (in Markdown the same as <!-- style: off -->):
  % style: line-off    next line          % style: off … % style: on    range
  % style: file-off    whole file

Standard library only; PDFs also need pdftotext.
"""
import argparse
import bisect
import json
import pathlib
import re
import shlex
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
SUFFIXES = (".tex", ".md", ".txt", ".pdf")
BREAK = "\x00"  # separates headings, list items and environments from running text
MIN_WORDS = 300

SKIPPED = ("figure", "table", "tabular", "tabularx", "longtable", "equation", "align", "gather", "verbatim",
       "lstlisting", "minted", "tikzpicture", "thebibliography", "algorithm")
WITHOUT_TEXT = ("cite", "citep", "citet", "parencite", "textcite", "autocite", "ref", "eqref", "autoref", "cref",
             "Cref", "pageref", "label", "input", "include", "includegraphics", "url", "bibliography",
             "bibliographystyle", "usepackage", "vspace", "hspace", "setlength", "gls", "acrshort", "nocite")
HEADINGS = ("part", "chapter", "section", "subsection", "subsubsection", "paragraph", "title", "author", "date", "caption")
ABBREVIATION = re.compile(r"(?:\b(?:z|d|u|o|s|i|e|v|a|S|Nr|Abb|Tab|Kap|Abschn|Gl|vgl|Vgl|bzw|ca|etc|usw|al|Dr|Prof|Fig|Figs|Eq|Sec|vs|cf|"
                 r"resp|approx|inkl|ggf|evtl|sog|Bd|Hrsg|B|h|g|U)|(?<!\d)\d{1,2})\.$")


def fail(text):
    sys.exit("Error: " + text)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        fail(f"{path.name} is not valid JSON: {e}")


def root():
    for folder in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents]:
        if (folder / "style.json").is_file():
            return folder
    return None


def config():
    values = read_json(TEMPLATES / "style.json")
    if root():
        values.update(read_json(root() / "style.json"))
    return values


# ---------- Text from files ----------

def blank(m):
    """Replace a match with spaces; length and lines stay, so that line numbers are right."""
    return re.sub(r"[^\n]", " ", m[0])


def block(m):
    return BREAK + blank(m)[1:]


def from_tex(t):
    t = re.sub(r"(?<!\\)%[^\n]*", blank, t)
    start = t.find(r"\begin{document}")
    if start >= 0:
        t = re.sub(r"[^\n]", " ", t[:start]) + t[start:]
    for u in SKIPPED:
        t = re.sub(r"\\begin\{%s\*?\}.*?\\end\{%s\*?\}" % (u, u), block, t, flags=re.S)
    t = re.sub(r"\$\$.*?\$\$|\\\[.*?\\\]", block, t, flags=re.S)
    t = re.sub(r"(?<!\\)\$[^$]*\$", lambda m: "x" + blank(m)[1:], t)
    t = re.sub(r"\\(?:%s)\*?(?:\[[^\]]*\])?\{(?:[^{}]|\{[^{}]*\})*\}" % "|".join(HEADINGS), block, t)
    t = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?|\\item\b(?:\[[^\]]*\])?", block, t)
    t = re.sub(r"\\(?:%s)\*?(?:\[[^\]]*\])*\{[^{}]*\}" % "|".join(WITHOUT_TEXT), blank, t)
    t = re.sub(r"\\[,;:! ]|~", blank, t)
    t = re.sub(r"\\([%&_#$])", r" \1", t)
    t = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?|[{}]|\\\\", blank, t)
    return re.sub(r"\"[`'=~-]", blank, t)


def from_md(t):
    t = re.sub(r"\A---\n.*?\n---\n", block, t, flags=re.S)
    t = re.sub(r"^(```|~~~).*?^\1[^\n]*", block, t, flags=re.S | re.M)
    t = re.sub(r"<!--.*?-->", blank, t, flags=re.S)
    t = re.sub(r"^(?:#{1,6} |\|)[^\n]*", block, t, flags=re.M)
    t = re.sub(r"^[ \t]*(?:[-*+]|\d+\.) ", block, t, flags=re.M)
    t = re.sub(r"`[^`\n]*`", lambda m: "x" + blank(m)[1:], t)
    t = re.sub(r"\]\([^)\n]*\)", blank, t)
    return re.sub(r"[*\[\]]|^>", blank, t, flags=re.M)


def from_pdf(path):
    try:
        result = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True)
    except FileNotFoundError:
        fail("pdftotext is missing (macOS: brew install poppler)")
    t = result.stdout.decode("utf-8", "replace")
    for m in re.finditer(r"\n\s*(References|REFERENCES|Bibliography|Literatur|Literaturverzeichnis)\s*\n", t):
        if m.start() > len(t) * 0.25:
            t = t[:m.start()]
            break
    t = re.sub(r"-\n(?=[a-zäöüß])", "", t)
    return re.sub(r"\n\s*\n|\f", " ", t)  # paragraphs are not reliable in PDFs


def running_text(path):
    if path.suffix == ".pdf":
        return "", from_pdf(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    return raw, {".tex": from_tex, ".md": from_md}.get(path.suffix, str)(raw)


def words(t):
    return re.findall(r"[^\W\d_](?:[\w'’-]*\w)?", t)


def language(t):
    w = [x.lower() for x in words(t)]
    de = sum(x in ("und", "der", "die", "das", "nicht", "ist", "ein", "eine") for x in w)
    en = sum(x in ("and", "the", "of", "is", "not", "a", "to", "in") for x in w)
    return "de" if de >= en else "en"


def paragraphs(t):
    """List of paragraphs, each a list of (position, sentence)."""
    found = []
    bounds = [0] + [x for m in re.finditer(r"\n[ \t]*\n|\x00", t) for x in (m.start(), m.end())] + [len(t)]
    for begin, end in zip(bounds[::2], bounds[1::2]):
        sentences, start = [], 0
        part = t[begin:end]
        for e in re.finditer(r"[.!?][\"“”»)']*(?=\s+[\"„“«»(]*[A-ZÄÖÜ])", part):
            if ABBREVIATION.search(part[start:e.start() + 1]):
                continue
            sentences.append((start, part[start:e.end()]))
            start = e.end()
        sentences.append((start, part[start:]))
        done = []
        for s, sentence in sentences:
            if len(words(sentence)) >= 2:
                done.append((begin + s + len(sentence) - len(sentence.lstrip()), sentence.strip()))
        if done:
            found.append(done)
    return found


# ---------- Measuring ----------

def measure(t):
    ab = paragraphs(t)
    lengths = [len(words(s)) for a in ab for _, s in a]
    lengths = [x for x in lengths if x <= 80]  # longer ones are almost always table remains from PDFs
    n = len(words(t))
    if n < MIN_WORDS or len(lengths) < 2:
        return None
    per = 1000 / n
    without_citations = re.sub(r"\([^()]*\d{4}[^()]*\)", "", t)
    return {
        "Words per sentence": statistics.mean(lengths),
        "Spread of sentence length": statistics.stdev(lengths),
        "Sentences over 35 words (%)": 100 * sum(x > 35 for x in lengths) / len(lengths),
        "Sentences up to 10 words (%)": 100 * sum(x <= 10 for x in lengths) / len(lengths),
        "Commas per 1,000 words": t.count(",") * per,
        "Colons per 1,000 words": len(re.findall(r":(?=\s)", t)) * per,
        "Semicolons per 1,000 words": without_citations.count(";") * per,
        "Dashes per 1,000 words": len(re.findall(r"—| – |(?<=\s)---?(?=\s)", t)) * per,
        "Parentheses per 1,000 words": t.count("(") * per,
    }


def sentence_starts(t):
    return [words(s)[0].lower() for a in paragraphs(t) for _, s in a]


def collect(paths):
    files = []
    for p in map(pathlib.Path, paths):
        if p.is_dir():
            files += sorted(x for x in p.rglob("*") if x.suffix in SUFFIXES)
        elif p.is_file() and p.suffix in SUFFIXES:
            files.append(p)
        else:
            fail(f"not found or wrong format: {p}")
    return files


def profile(a):
    target = (root() or pathlib.Path.cwd()) / "style-profile.json"
    phrases = read_json(TEMPLATES / "phrases.json")
    groups = {}
    files = collect(a.paths)
    with ThreadPoolExecutor(max_workers=4) as pool:  # pdftotext runs as its own process
        texts = [(d.name, t) for d, (_, t) in zip(files, pool.map(running_text, files))]
    if a.kind == "own":  # thesis chapters are often short: combine them per language if necessary
        lang = {}
        for name, t in texts:
            if len(words(t)) < MIN_WORDS and len(words(t)) > 20:
                lang.setdefault(language(t), []).append(t)
        texts = [x for x in texts if len(words(x[1])) >= MIN_WORDS]
        texts += [(f"short texts ({s})", (BREAK + "\n").join(ts)) for s, ts in lang.items()]
    for name, t in texts:
        w = measure(t)
        if not w:
            print(f"skipped (under {MIN_WORDS} words or no text): {name}", file=sys.stderr)
            continue
        groups.setdefault(language(t), []).append((t, w))
    if not groups:
        fail("no usable text")
    data = read_json(target) if target.exists() else {}
    data[a.kind] = {}
    for lang, entries in groups.items():
        n = len(entries)
        values = {}
        print(f"\n{a.kind}, {lang}: {n} texts, {sum(len(words(t)) for t, _ in entries)} words")
        for k in entries[0][1]:
            v = [w[k] for _, w in entries]
            q = statistics.quantiles(v, n=4, method="inclusive") if n > 1 else [v[0]] * 3
            values[k] = [round(x, 1) for x in q]
            print(f"  {k:34} {q[1]:6.1f}" + (f"   ({q[0]:.1f} to {q[2]:.1f})" if n > 1 else ""))
        counts = {}
        found = [x for t, _ in entries for x in sentence_starts(t)]
        for x in found:
            counts[x] = counts.get(x, 0) + 1
        top = sorted(counts.items(), key=lambda x: -x[1])[:12]
        print("  most frequent sentence starts: " + ", ".join(f"{x} {100 * c / len(found):.0f}%" for x, c in top))
        if a.kind == "model" and phrases.get(lang):
            print("  Phrases (share of texts):")
            for name, rule in phrases[lang].items():
                c = sum(bool(re.search(rule, re.sub(r"\s+", " ", t).lower())) for t, _ in entries)
                print(f"    {100 * c / n:3.0f}%  {name}")
        data[a.kind][lang] = {"texts": n, "values": values}
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nsaved (numbers only, no text): {target.name}")


# ---------- Checking ----------

def muted_lines(raw):
    """Set of muted lines, or None for the whole file."""
    lines, off = set(), False
    for nr, z in enumerate(raw.split("\n"), 1):
        m = re.search(r"(?:%|<!--)\s*style:\s*(line-off|file-off|off|on)\b", z)
        if m and m[1] == "file-off":
            return None
        if m and m[1] == "line-off":
            lines.add(nr + 1)
        elif m:
            off = m[1] == "off"
        if off:
            lines.add(nr)
    return lines


def hints(t, k, lang):
    r = k["rules"]
    lists = k["words"].get(lang, {})
    for ab in paragraphs(t):
        short, chains = [], []
        for i, (pos, s) in enumerate(ab):
            n = len(words(s))
            if r["max_words_per_sentence"] and n > r["max_words_per_sentence"]:
                yield pos, "long-sentence", f"{n} words", s
            short = short + [pos] if n <= r["staccato_words"] else []
            if r["staccato_sentences"] and len(short) == r["staccato_sentences"]:
                yield short[0], "staccato", f"{len(short)} sentences in a row with at most {r['staccato_words']} words", s
            if any(re.match(re.escape(x) + r"\b", s, re.I) for x in lists.get("chains", [])):
                chains.append(pos)
                if len(chains) == 2:
                    yield pos, "sentence-chain", "second sentence in the paragraph that starts with Moreover, Zudem or similar", s
            if i >= 2 and len({words(x)[0].lower() for _, x in ab[i - 2:i + 1]}) == 1:
                yield pos, "sentence-start", f"third sentence in a row starting with \"{words(s)[0]}\"", s
    for kind in ("showy", "cliches", "fillers"):
        for x in lists.get(kind, []):
            for m in re.finditer(r"(?<!\w)" + r"\s+".join(map(re.escape, x.split())).replace(r"\*", r"\w*") + r"(?!\w)", t, re.I):
                yield m.start(), {"showy": "showy-word", "cliches": "cliche", "fillers": "filler"}[kind], f"\"{' '.join(m[0].split())}\"", None
    if not r["dashes_allowed"]:
        for m in re.finditer(r"—| – |(?<=\s)---?(?=\s)", t):
            yield m.start(), "dash", "use commas or a separate sentence?", None


def check(a):
    k = config()
    profile_file = (root() or pathlib.Path.cwd()) / "style-profile.json"
    prof = read_json(profile_file) if profile_file.exists() else {}
    results, open_hints, muted = [], 0, 0
    for d in collect(a.files):
        if d.suffix == ".pdf":
            fail("check needs .tex, .md or .txt; PDFs only work for profile")
        raw, t = running_text(d)
        muted_here = muted_lines(raw)
        if muted_here is None:
            continue
        lang = language(t)
        lines = [i for i, c in enumerate(t) if c == "\n"]
        matches = []
        for pos, rule, reason, sentence in hints(t, k, lang):
            nr = bisect.bisect_left(lines, pos) + 1
            matches.append({"file": str(d), "line": nr, "rule": rule, "reason": reason,
                            "text": " ".join(sentence.split())[:90] if sentence else "", "muted": nr in muted_here})
        matches.sort(key=lambda x: x["line"])
        results += matches
        muted += sum(x["muted"] for x in matches)
        active = [x for x in matches if not x["muted"]]
        open_hints += len(active)
        if a.json:
            continue
        for x in active:
            print(f"{x['file']}:{x['line']}: {x['rule']}: {x['reason']}" + (f" | {x['text']}" if x["text"] else ""))
        own = prof.get("own", {}).get(lang)
        values = measure(t)
        if own and values:
            print(f"\n{d.name} against your tone ({own['texts']} texts):")
            for name, v in values.items():
                if name in own['values']:
                    print(f"  {name:34} {v:6.1f}   usually {own['values'][name][1]:.1f}")
            print()
    if a.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print(f"{open_hints} hints, {muted} muted")
    sys.exit(1 if open_hints else 0)


def setup(_):
    for name in ("style.json", "STYLE.md"):
        target = pathlib.Path.cwd() / name
        if target.exists():
            print("kept:", name)
        else:
            target.write_text((TEMPLATES / name).read_text(encoding="utf-8"), encoding="utf-8")
            print("created:", name)


def hook(_):
    result = subprocess.run(["git", "rev-parse", "--git-path", "hooks/pre-commit"], capture_output=True, text=True)
    if result.returncode:
        fail("not a Git repository")
    target = pathlib.Path(result.stdout.strip())
    if target.exists():
        fail(f"there already is a hook: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("#!/bin/sh\n# schreibstil: shows hints, does not stop the commit\n"
                    "git diff --cached --name-only -z --diff-filter=ACM -- '*.tex' '*.md' |\n"
                    f"  xargs -0 sh -c '[ $# -eq 0 ] || python3 \"$0\" check \"$@\"' {shlex.quote(str(HERE / 'style.py'))}\n"
                    "exit 0\n", encoding="utf-8")
    target.chmod(0o755)
    print("installed:", target)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    u = p.add_subparsers(dest="command", required=True)
    u.add_parser("setup").set_defaults(f=setup)
    q = u.add_parser("profile")
    q.add_argument("kind", choices=["own", "model"])
    q.add_argument("paths", nargs="+")
    q.set_defaults(f=profile)
    q = u.add_parser("check")
    q.add_argument("files", nargs="+")
    q.add_argument("--json", action="store_true")
    q.set_defaults(f=check)
    u.add_parser("hook").set_defaults(f=hook)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
