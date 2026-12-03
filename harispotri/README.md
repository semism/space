# Haris Potri

## Adding a chapter

1. Create `chapters/13.md` (next number, two digits) starting with:

   ```
   # Kapitulli i trembëdhjetë

   ## Subtitle
   ```

2. From this folder, run `python3 build.py`.
3. Commit and push `index.html`, `haris_potri.epub` and the new `.md`.

`build.py` puts the chapter into `index.html`, adds its number to the Kapitujt links and rebuilds the epub. It stops without changing anything if a file is misnumbered or missing its heading or subtitle.

## Extras beyond plain Markdown

- A paragraph that is only `\` is an empty line of space.
- `{.center}` at the end of a paragraph centres it.
- Scene break: a paragraph that is just `* * *` (centred automatically). The SOS `**. . . _ _ _ . . .** {.center}` belongs to chapter 9 only.
- `{lang=en}` at the end of a paragraph marks it as English (for epigraphs/quotes).
- Links open in a new tab.

## Don't

- Don't edit chapter text or the chapter links in `index.html`; they sit between `<!-- chapters -->` / `<!-- chapter links -->` markers and are rewritten on every build. Edit the `.md` instead.
- Don't delete `haris_potri.epub`; the build takes the cover, fonts and author from it.
