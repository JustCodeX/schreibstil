# schreibstil

Hält deinen eigenen Schreibstil fest und prüft Texte dagegen. Es markiert und begründet, schreibt
aber nichts um: Der Text soll nach dir klingen, nicht nach einer KI.

Besteht aus einem Skill für [Claude Code](https://claude.com/claude-code) und einem Skript, das auch
allein läuft (Python ab 3.9, für PDFs zusätzlich `pdftotext`: `brew install poppler`).

## Einrichten

```sh
git clone https://github.com/JustCodeX/schreibstil.git
mkdir -p ~/.claude/skills
ln -s "$PWD/schreibstil/skills/schreibstil" ~/.claude/skills/schreibstil
```

Dann im Textprojekt `/schreibstil einrichten` aufrufen. Claude misst eigene Texte und Vorbilder,
stellt ein paar Fragen und schreibt daraus deine `STIL.md`. Jede Regel zeigt, woher sie kommt.

## Benutzen

`/schreibstil kapitel/ergebnisse.tex` liefert eine nummerierte Liste mit Fundstelle und Grund.

Ohne Claude, nur die schnellen Prüfungen (LaTeX, Markdown, Text; Deutsch und Englisch):

```sh
python3 skills/schreibstil/scripts/stil.py pruefen beispiel/text.tex
```

`stil.py hook` zeigt die Hinweise vor jedem Git-Commit. `% stil: aus` und `% stil: an` schalten
Stellen stumm. Alles Weitere steht in `stil.py --help`.

## Gut zu wissen

- Das Skript arbeitet lokal. Mit dem Skill liest Claude deinen Text, er geht also an Anthropic.
- Die Hinweise sind kein KI-Detektor.

## Dank

Die Idee, schnelle Prüfungen mit einem Sprachmodell zu verbinden und Treffer im LaTeX-Quelltext
stummzuschalten, stammt aus [CLaRA](https://github.com/ChipCracker/CLaRA) von Christopher Witzel. Code
wurde nicht übernommen. Wer Grammatikprüfung und automatische Korrekturen sucht, ist dort richtig.

## Lizenz

[MIT](LICENSE)
