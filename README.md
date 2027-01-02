# schreibstil

Captures your own writing style and checks texts against it. It marks and explains, but rewrites nothing:
the text should sound like you, not like an AI. ("Schreibstil" is German for writing style.)

Consists of a skill for [Claude Code](https://claude.com/claude-code) and a script that also runs on
its own (Python 3.9 or newer, for PDFs also `pdftotext`: `brew install poppler`).

## Setup

```sh
git clone https://github.com/JustCodeX/schreibstil.git
mkdir -p ~/.claude/skills
ln -s "$PWD/schreibstil/skills/schreibstil" ~/.claude/skills/schreibstil
```

Then run `/schreibstil setup` in your text project. Claude measures your own texts and role models, asks a
few questions and writes your `STYLE.md` from them. Every rule shows where it comes from.

## Usage

`/schreibstil chapters/results.tex` gives you a numbered list with location and reason.

Without Claude, only the quick checks (LaTeX, Markdown, plain text; English and German):

```sh
python3 skills/schreibstil/scripts/style.py check example/text.tex
```

`style.py hook` shows the hints before every Git commit. `% style: off` and `% style: on` mute
passages. Everything else is in `style.py --help`.

## Good to know

- The script works locally. With the skill, Claude reads your text, so it goes to Anthropic.
- The hints are not an AI detector.

## Thanks

The idea of combining quick checks with a language model and muting hits in the LaTeX source comes from
[CLaRA](https://github.com/ChipCracker/CLaRA) by Christopher Witzel. No code was copied. If you are looking
for grammar checking and automatic corrections, that is the right place.

## License

[MIT](LICENSE)
