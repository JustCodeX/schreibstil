---
name: schreibstil
description: Capture the user's own writing style and check texts against it without rewriting them. Works for German and English texts. Use for /schreibstil, "set up my writing style", "check this chapter for style", "does this sound like me", "does this sound like AI", or when someone wants a passage from a report, thesis or paper proofread for tone.
---

# schreibstil

The goal is the user's own tone, not polish. **You mark and explain, they do the rewriting.**
Do not rewrite any sentence unless they ask for it at a specific place. Answer in their language.

`SKILL` stands for the folder of this file. The commands run in the folder of the text project.

## Set up (once per project)

1. `python3 SKILL/scripts/style.py setup` creates `style.json` and `STYLE.md` without overwriting
   anything.
2. Ask for their own texts, written without AI help if possible, ideally a few thousand words in total
   per language. Then `python3 SKILL/scripts/style.py profile own PATHS`. Read some of it yourself: what
   makes the tone that numbers do not show (transitions, images, sentence structure)?
3. Ask for role models, such as papers from the field: `python3 SKILL/scripts/style.py profile model PATHS`.
4. Ask short questions, one at a time: What does the style apply to? Are there requirements or feedback
   from a supervisor? Which words and characters annoy them? Which technical terms stay in English?
5. Fill in `STYLE.md`, every rule with its origin. Your own ideas get [?] until the user agrees.
   Always give measured values with the number of texts; two texts do not make a rule.
6. Adjust limits and word lists in `style.json` to `STYLE.md`. Where the two contradict each other,
   `STYLE.md` wins. Offer `style.py hook` (hints before every commit, does not block).

## Check

1. Read `STYLE.md`. If it is missing, offer the setup, otherwise check with the defaults.
2. `python3 SKILL/scripts/style.py check FILE` gives the mechanical hints. Judge them: a long
   sentence that carries its weight is not a mistake. Only name what really disturbs.
3. Then read the text yourself for what no script finds:
   - Several paragraphs are built the same way, or each one ends with a summary.
   - A paragraph does not connect to the previous one.
   - A difference is stated but not explained.
   - The abstraction comes before the concrete case, and no picture forms while reading.
   - A technical term is translated although the field uses it in English, or the sentence structure is
     taken from another language.
   - Nobody would miss a paragraph.
   - A guess sounds like a fact.
4. Answer with a numbered list (A1, A2 …): location, short quote, reason. The most important
   first, at most about ten points per section. Also say what sounds good and should stay.
5. Content, numbers, citations and LaTeX commands stay untouched. If you notice a mistake there, name it separately.

If the user asks for a wording, give "old → new" with as little change as possible. Write into the
file only after their yes, point by point.

If a passage should stay as it is, a comment mutes it (`style.py --help`).

Never claim that a text was written by an AI. Conspicuous passages are hints, not proof.
