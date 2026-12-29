#!/usr/bin/env python3
"""Misst Schreibstil und markiert auffällige Stellen. Ändert nie einen Text.

  stil.py einrichten                      stil.json und STIL.md im aktuellen Ordner anlegen
  stil.py profil eigen DATEI/ORDNER...    eigenen Ton messen (nach stil-profil.json)
  stil.py profil vorbild DATEI/ORDNER...  Vorbilder messen, z. B. Paper als PDF
  stil.py pruefen DATEI... [--json]       Hinweise mit Zeilennummer (.tex, .md, .txt)
  stil.py hook                            Prüfung vor jedem Git-Commit, blockiert nicht

Stummschalten in LaTeX (in Markdown dasselbe als <!-- stil: aus -->):
  % stil: zeile-aus    nächste Zeile      % stil: aus … % stil: an    Bereich
  % stil: datei-aus    ganze Datei

Nur Standardbibliothek; für PDFs zusätzlich pdftotext.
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

HIER = pathlib.Path(__file__).resolve().parent
VORLAGEN = HIER.parent / "vorlagen"
ENDUNGEN = (".tex", ".md", ".txt", ".pdf")
GRENZE = "\x00"  # trennt Überschriften, Listenpunkte und Umgebungen vom Fließtext
MIN_WOERTER = 300

WEG = ("figure", "table", "tabular", "tabularx", "longtable", "equation", "align", "gather", "verbatim",
       "lstlisting", "minted", "tikzpicture", "thebibliography", "algorithm")
OHNE_TEXT = ("cite", "citep", "citet", "parencite", "textcite", "autocite", "ref", "eqref", "autoref", "cref",
             "Cref", "pageref", "label", "input", "include", "includegraphics", "url", "bibliography",
             "bibliographystyle", "usepackage", "vspace", "hspace", "setlength", "gls", "acrshort", "nocite")
KOPF = ("part", "chapter", "section", "subsection", "subsubsection", "paragraph", "title", "author", "date", "caption")
ABK = re.compile(r"(?:\b(?:z|d|u|o|s|i|e|v|a|S|Nr|Abb|Tab|Kap|Abschn|Gl|vgl|Vgl|bzw|ca|etc|usw|al|Dr|Prof|Fig|Figs|Eq|Sec|vs|cf|"
                 r"resp|approx|inkl|ggf|evtl|sog|Bd|Hrsg|B|h|g|U)|(?<!\d)\d{1,2})\.$")


def ende(text):
    sys.exit("Fehler: " + text)


def lies_json(pfad):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        ende(f"{pfad.name} ist kein gültiges JSON: {e}")


def wurzel():
    for ordner in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents]:
        if (ordner / "stil.json").is_file():
            return ordner
    return None


def konfig():
    werte = lies_json(VORLAGEN / "stil.json")
    if wurzel():
        werte.update(lies_json(wurzel() / "stil.json"))
    return werte


# ---------- Text aus Dateien ----------

def leer(m):
    """Treffer durch Leerzeichen ersetzen; Länge und Zeilen bleiben, damit Zeilennummern stimmen."""
    return re.sub(r"[^\n]", " ", m[0])


def block(m):
    return GRENZE + leer(m)[1:]


def aus_tex(t):
    t = re.sub(r"(?<!\\)%[^\n]*", leer, t)
    anfang = t.find(r"\begin{document}")
    if anfang >= 0:
        t = re.sub(r"[^\n]", " ", t[:anfang]) + t[anfang:]
    for u in WEG:
        t = re.sub(r"\\begin\{%s\*?\}.*?\\end\{%s\*?\}" % (u, u), block, t, flags=re.S)
    t = re.sub(r"\$\$.*?\$\$|\\\[.*?\\\]", block, t, flags=re.S)
    t = re.sub(r"(?<!\\)\$[^$]*\$", lambda m: "x" + leer(m)[1:], t)
    t = re.sub(r"\\(?:%s)\*?(?:\[[^\]]*\])?\{(?:[^{}]|\{[^{}]*\})*\}" % "|".join(KOPF), block, t)
    t = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?|\\item\b(?:\[[^\]]*\])?", block, t)
    t = re.sub(r"\\(?:%s)\*?(?:\[[^\]]*\])*\{[^{}]*\}" % "|".join(OHNE_TEXT), leer, t)
    t = re.sub(r"\\[,;:! ]|~", leer, t)
    t = re.sub(r"\\([%&_#$])", r" \1", t)
    t = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?|[{}]|\\\\", leer, t)
    return re.sub(r"\"[`'=~-]", leer, t)


def aus_md(t):
    t = re.sub(r"\A---\n.*?\n---\n", block, t, flags=re.S)
    t = re.sub(r"^(```|~~~).*?^\1[^\n]*", block, t, flags=re.S | re.M)
    t = re.sub(r"<!--.*?-->", leer, t, flags=re.S)
    t = re.sub(r"^(?:#{1,6} |\|)[^\n]*", block, t, flags=re.M)
    t = re.sub(r"^[ \t]*(?:[-*+]|\d+\.) ", block, t, flags=re.M)
    t = re.sub(r"`[^`\n]*`", lambda m: "x" + leer(m)[1:], t)
    t = re.sub(r"\]\([^)\n]*\)", leer, t)
    return re.sub(r"[*\[\]]|^>", leer, t, flags=re.M)


def aus_pdf(pfad):
    try:
        lauf = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pfad), "-"], capture_output=True)
    except FileNotFoundError:
        ende("pdftotext fehlt (macOS: brew install poppler)")
    t = lauf.stdout.decode("utf-8", "replace")
    for m in re.finditer(r"\n\s*(References|REFERENCES|Bibliography|Literatur|Literaturverzeichnis)\s*\n", t):
        if m.start() > len(t) * 0.25:
            t = t[:m.start()]
            break
    t = re.sub(r"-\n(?=[a-zäöüß])", "", t)
    return re.sub(r"\n\s*\n|\f", " ", t)  # Absätze sind im PDF nicht verlässlich


def fliesstext(pfad):
    if pfad.suffix == ".pdf":
        return "", aus_pdf(pfad)
    roh = pfad.read_text(encoding="utf-8", errors="replace")
    return roh, {".tex": aus_tex, ".md": aus_md}.get(pfad.suffix, str)(roh)


def woerter(t):
    return re.findall(r"[^\W\d_](?:[\w'’-]*\w)?", t)


def sprache(t):
    w = [x.lower() for x in woerter(t)]
    de = sum(x in ("und", "der", "die", "das", "nicht", "ist", "ein", "eine") for x in w)
    en = sum(x in ("and", "the", "of", "is", "not", "a", "to", "in") for x in w)
    return "de" if de >= en else "en"


def absaetze(t):
    """Liste von Absätzen, jeder eine Liste von (Position, Satz)."""
    alle = []
    grenzen = [0] + [x for m in re.finditer(r"\n[ \t]*\n|\x00", t) for x in (m.start(), m.end())] + [len(t)]
    for von, bis in zip(grenzen[::2], grenzen[1::2]):
        saetze, start = [], 0
        teil = t[von:bis]
        for e in re.finditer(r"[.!?][\"“”»)']*(?=\s+[\"„“«»(]*[A-ZÄÖÜ])", teil):
            if ABK.search(teil[start:e.start() + 1]):
                continue
            saetze.append((start, teil[start:e.end()]))
            start = e.end()
        saetze.append((start, teil[start:]))
        fertig = []
        for s, satz in saetze:
            if len(woerter(satz)) >= 2:
                fertig.append((von + s + len(satz) - len(satz.lstrip()), satz.strip()))
        if fertig:
            alle.append(fertig)
    return alle


# ---------- Messen ----------

def messen(t):
    ab = absaetze(t)
    laengen = [len(woerter(s)) for a in ab for _, s in a]
    laengen = [x for x in laengen if x <= 80]  # darüber sind es fast immer Tabellenreste aus PDFs
    n = len(woerter(t))
    if n < MIN_WOERTER or len(laengen) < 2:
        return None
    je = 1000 / n
    ohne_zitat = re.sub(r"\([^()]*\d{4}[^()]*\)", "", t)
    return {
        "Wörter je Satz": statistics.mean(laengen),
        "Streuung der Satzlänge": statistics.stdev(laengen),
        "Anteil Sätze über 35 Wörter (%)": 100 * sum(x > 35 for x in laengen) / len(laengen),
        "Anteil Sätze bis 10 Wörter (%)": 100 * sum(x <= 10 for x in laengen) / len(laengen),
        "Kommas je 1.000 Wörter": t.count(",") * je,
        "Doppelpunkte je 1.000 Wörter": len(re.findall(r":(?=\s)", t)) * je,
        "Semikolons je 1.000 Wörter": ohne_zitat.count(";") * je,
        "Gedankenstriche je 1.000 Wörter": len(re.findall(r"—| – |(?<=\s)---?(?=\s)", t)) * je,
        "Klammern je 1.000 Wörter": t.count("(") * je,
    }


def anfaenge(t):
    return [woerter(s)[0].lower() for a in absaetze(t) for _, s in a]


def sammeln(pfade):
    dateien = []
    for p in map(pathlib.Path, pfade):
        if p.is_dir():
            dateien += sorted(x for x in p.rglob("*") if x.suffix in ENDUNGEN)
        elif p.is_file() and p.suffix in ENDUNGEN:
            dateien.append(p)
        else:
            ende(f"nicht gefunden oder falsches Format: {p}")
    return dateien


def profil(a):
    ziel = (wurzel() or pathlib.Path.cwd()) / "stil-profil.json"
    muster = lies_json(VORLAGEN / "muster.json")
    gruppen = {}
    dateien = sammeln(a.pfade)
    with ThreadPoolExecutor(max_workers=4) as pool:  # pdftotext läuft als eigener Prozess
        texte = [(d.name, t) for d, (_, t) in zip(dateien, pool.map(fliesstext, dateien))]
    if a.art == "eigen":  # Kapitel einer Arbeit sind oft kurz: je Sprache zusammen auswerten, wenn nötig
        lang = {}
        for name, t in texte:
            if len(woerter(t)) < MIN_WOERTER and len(woerter(t)) > 20:
                lang.setdefault(sprache(t), []).append(t)
        texte = [x for x in texte if len(woerter(x[1])) >= MIN_WOERTER]
        texte += [(f"kurze Texte ({s})", (GRENZE + "\n").join(ts)) for s, ts in lang.items()]
    for name, t in texte:
        w = messen(t)
        if not w:
            print(f"übersprungen (unter {MIN_WOERTER} Wörter oder kein Text): {name}", file=sys.stderr)
            continue
        gruppen.setdefault(sprache(t), []).append((t, w))
    if not gruppen:
        ende("kein auswertbarer Text")
    daten = lies_json(ziel) if ziel.exists() else {}
    daten[a.art] = {}
    for spr, eintraege in gruppen.items():
        n = len(eintraege)
        werte = {}
        print(f"\n{a.art}, {spr}: {n} Texte, {sum(len(woerter(t)) for t, _ in eintraege)} Wörter")
        for k in eintraege[0][1]:
            v = [w[k] for _, w in eintraege]
            q = statistics.quantiles(v, n=4, method="inclusive") if n > 1 else [v[0]] * 3
            werte[k] = [round(x, 1) for x in q]
            print(f"  {k:34} {q[1]:6.1f}" + (f"   ({q[0]:.1f} bis {q[2]:.1f})" if n > 1 else ""))
        zahl = {}
        alle = [x for t, _ in eintraege for x in anfaenge(t)]
        for x in alle:
            zahl[x] = zahl.get(x, 0) + 1
        top = sorted(zahl.items(), key=lambda x: -x[1])[:12]
        print("  häufigste Satzanfänge: " + ", ".join(f"{x} {100 * c / len(alle):.0f} %" for x, c in top))
        if a.art == "vorbild" and muster.get(spr):
            print("  Formulierungen (Anteil der Texte):")
            for name, regel in muster[spr].items():
                c = sum(bool(re.search(regel, re.sub(r"\s+", " ", t).lower())) for t, _ in eintraege)
                print(f"    {100 * c / n:3.0f} %  {name}")
        daten[a.art][spr] = {"texte": n, "werte": werte}
    ziel.write_text(json.dumps(daten, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\ngespeichert (nur Zahlen, kein Text): {ziel.name}")


# ---------- Prüfen ----------

def stumm(roh):
    """Menge stummgeschalteter Zeilen, oder None für die ganze Datei."""
    zeilen, aus = set(), False
    for nr, z in enumerate(roh.split("\n"), 1):
        m = re.search(r"(?:%|<!--)\s*stil:\s*(zeile-aus|datei-aus|aus|an)\b", z)
        if m and m[1] == "datei-aus":
            return None
        if m and m[1] == "zeile-aus":
            zeilen.add(nr + 1)
        elif m:
            aus = m[1] == "aus"
        if aus:
            zeilen.add(nr)
    return zeilen


def hinweise(t, k, spr):
    r = k["regeln"]
    listen = k["woerter"].get(spr, {})
    for ab in absaetze(t):
        kurz, ketten = [], []
        for i, (pos, s) in enumerate(ab):
            n = len(woerter(s))
            if r["max_woerter_je_satz"] and n > r["max_woerter_je_satz"]:
                yield pos, "langer-satz", f"{n} Wörter", s
            kurz = kurz + [pos] if n <= r["stakkato_woerter"] else []
            if r["stakkato_saetze"] and len(kurz) == r["stakkato_saetze"]:
                yield kurz[0], "stakkato", f"{len(kurz)} Sätze mit höchstens {r['stakkato_woerter']} Wörtern hintereinander", s
            if any(re.match(re.escape(x) + r"\b", s, re.I) for x in listen.get("ketten", [])):
                ketten.append(pos)
                if len(ketten) == 2:
                    yield pos, "satzkette", "zweiter Satz im Absatz, der mit Zudem/Darüber hinaus o. Ä. anfängt", s
            if i >= 2 and len({woerter(x)[0].lower() for _, x in ab[i - 2:i + 1]}) == 1:
                yield pos, "satzanfang", f"dritter Satz in Folge mit „{woerter(s)[0]}“", s
    for art in ("glanz", "floskeln", "fuellwoerter"):
        for x in listen.get(art, []):
            for m in re.finditer(r"(?<!\w)" + r"\s+".join(map(re.escape, x.split())).replace(r"\*", r"\w*") + r"(?!\w)", t, re.I):
                yield m.start(), {"glanz": "glanzwort", "floskeln": "floskel", "fuellwoerter": "füllwort"}[art], f"„{' '.join(m[0].split())}“", None
    if not r["gedankenstriche_erlaubt"]:
        for m in re.finditer(r"—| – |(?<=\s)---?(?=\s)", t):
            yield m.start(), "gedankenstrich", "Kommasatz oder eigener Satz?", None


def pruefen(a):
    k = konfig()
    pdatei = (wurzel() or pathlib.Path.cwd()) / "stil-profil.json"
    prof = lies_json(pdatei) if pdatei.exists() else {}
    ergebnis, offen, still = [], 0, 0
    for d in sammeln(a.dateien):
        if d.suffix == ".pdf":
            ende("pruefen braucht .tex, .md oder .txt, PDFs gehen nur für profil")
        roh, t = fliesstext(d)
        weg = stumm(roh)
        if weg is None:
            continue
        spr = sprache(t)
        zeilen = [i for i, c in enumerate(t) if c == "\n"]
        treffer = []
        for pos, regel, grund, satz in hinweise(t, k, spr):
            nr = bisect.bisect_left(zeilen, pos) + 1
            treffer.append({"datei": str(d), "zeile": nr, "regel": regel, "grund": grund,
                            "text": " ".join(satz.split())[:90] if satz else "", "stumm": nr in weg})
        treffer.sort(key=lambda x: x["zeile"])
        ergebnis += treffer
        still += sum(x["stumm"] for x in treffer)
        aktiv = [x for x in treffer if not x["stumm"]]
        offen += len(aktiv)
        if a.json:
            continue
        for x in aktiv:
            print(f"{x['datei']}:{x['zeile']}: {x['regel']}: {x['grund']}" + (f" | {x['text']}" if x["text"] else ""))
        eigen = prof.get("eigen", {}).get(spr)
        werte = messen(t)
        if eigen and werte:
            print(f"\n{d.name} gegen deinen Ton ({eigen['texte']} Texte):")
            for name, v in werte.items():
                if name in eigen["werte"]:
                    print(f"  {name:34} {v:6.1f}   sonst {eigen['werte'][name][1]:.1f}")
            print()
    if a.json:
        print(json.dumps(ergebnis, indent=2, ensure_ascii=False))
    else:
        print(f"{offen} Hinweise, {still} stummgeschaltet")
    sys.exit(1 if offen else 0)


def einrichten(_):
    for name in ("stil.json", "STIL.md"):
        ziel = pathlib.Path.cwd() / name
        if ziel.exists():
            print("bleibt:", name)
        else:
            ziel.write_text((VORLAGEN / name).read_text(encoding="utf-8"), encoding="utf-8")
            print("angelegt:", name)


def hook(_):
    lauf = subprocess.run(["git", "rev-parse", "--git-path", "hooks/pre-commit"], capture_output=True, text=True)
    if lauf.returncode:
        ende("kein Git-Repo")
    ziel = pathlib.Path(lauf.stdout.strip())
    if ziel.exists():
        ende(f"es gibt schon einen Hook: {ziel}")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text("#!/bin/sh\n# schreibstil: zeigt Hinweise, hält den Commit nicht auf\n"
                    "git diff --cached --name-only -z --diff-filter=ACM -- '*.tex' '*.md' |\n"
                    f"  xargs -0 sh -c '[ $# -eq 0 ] || python3 \"$0\" pruefen \"$@\"' {shlex.quote(str(HIER / 'stil.py'))}\n"
                    "exit 0\n", encoding="utf-8")
    ziel.chmod(0o755)
    print("eingerichtet:", ziel)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    u = p.add_subparsers(dest="befehl", required=True)
    u.add_parser("einrichten").set_defaults(f=einrichten)
    q = u.add_parser("profil")
    q.add_argument("art", choices=["eigen", "vorbild"])
    q.add_argument("pfade", nargs="+")
    q.set_defaults(f=profil)
    q = u.add_parser("pruefen")
    q.add_argument("dateien", nargs="+")
    q.add_argument("--json", action="store_true")
    q.set_defaults(f=pruefen)
    u.add_parser("hook").set_defaults(f=hook)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
