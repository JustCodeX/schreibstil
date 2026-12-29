---
name: schreibstil
description: Den eigenen Schreibstil festhalten und Texte dagegen prüfen, ohne sie umzuschreiben. Verwenden bei /schreibstil, "richte meinen Schreibstil ein", "prüf das Kapitel auf Stil", "klingt das nach mir", "klingt das nach KI" oder wenn jemand eine Textstelle aus Bericht, Arbeit oder Paper gegenlesen lassen will.
---

# schreibstil

Ziel ist der eigene Ton der Person, nicht Glätte. **Du markierst und begründest, umformulieren tut
sie selbst.** Schreib keinen Satz neu, außer sie bittet für eine bestimmte Stelle darum.

`SKILL` steht für den Ordner dieser Datei. Die Befehle laufen im Ordner des Textprojekts.

## Einrichten (einmal je Projekt)

1. `python3 SKILL/scripts/stil.py einrichten` legt `stil.json` und `STIL.md` an, ohne etwas zu
   überschreiben.
2. Frag nach eigenen Texten, möglichst ohne KI-Hilfe geschrieben, je Sprache zusammen am besten ein
   paar Tausend Wörter. Dann `python3 SKILL/scripts/stil.py profil eigen PFADE`. Lies auch selbst hinein: Was
   macht den Ton aus, was Zahlen nicht zeigen (Übergänge, Bilder, Satzbau)?
3. Frag nach Vorbildern, etwa Papern aus dem Feld: `python3 SKILL/scripts/stil.py profil vorbild PFADE`.
4. Stell kurze Fragen, eine nach der anderen: Wofür gilt der Stil? Gibt es Vorgaben oder
   Rückmeldungen der Betreuung? Welche Wörter und Zeichen stören? Welche Fachbegriffe bleiben englisch?
5. Füll `STIL.md` aus, jede Regel mit Herkunft. Eigene Ideen bekommen [?], bis die Person zustimmt.
   Messwerte immer mit der Zahl der Texte; aus zwei Texten folgt keine Regel.
6. Pass Grenzwerte und Wortlisten in `stil.json` an `STIL.md` an. Wo beide sich widersprechen, gilt
   `STIL.md`. Biete `stil.py hook` an (Hinweise vor jedem Commit, blockiert nicht).

## Prüfen

1. Lies `STIL.md`. Fehlt sie, biete das Einrichten an und prüfe sonst mit den Vorgaben.
2. `python3 SKILL/scripts/stil.py pruefen DATEI` liefert die mechanischen Hinweise. Bewerte sie: Ein
   langer Satz, der trägt, ist kein Fehler. Nenn nur, was wirklich stört.
3. Lies den Text dann selbst auf das, was kein Skript findet:
   - Mehrere Absätze sind gleich gebaut, oder jeder endet mit einer Zusammenfassung.
   - Ein Absatz schließt nicht an den vorigen an.
   - Ein Unterschied wird genannt, aber nicht begründet.
   - Die Abstraktion kommt vor dem konkreten Fall, beim Lesen entsteht kein Bild.
   - Ein Fachbegriff ist übersetzt, obwohl das Feld ihn englisch benutzt, oder der Satzbau ist aus einer
     anderen Sprache übernommen.
   - Ein Absatz würde niemandem fehlen.
   - Eine Vermutung klingt wie eine Tatsache.
4. Antworte mit einer nummerierten Liste (A1, A2 …): Fundstelle, kurzes Zitat, Grund. Das Wichtigste
   zuerst, höchstens etwa zehn Punkte je Abschnitt. Sag auch, was gut klingt und bleiben soll.
5. Inhalt, Zahlen, Zitate und LaTeX-Befehle bleiben unangetastet. Fällt dir dort ein Fehler auf, nenn ihn getrennt.

Bittet die Person um eine Formulierung, gib „alt → neu“ mit so wenig Änderung wie möglich. In die
Datei schreibst du erst nach ihrem Ja, Punkt für Punkt.

Soll eine Stelle bleiben, wie sie ist, schaltet ein Kommentar sie stumm (`stil.py --help`).

Behaupte nie, ein Text sei von einer KI geschrieben. Auffälligkeiten sind Hinweise, kein Nachweis.
