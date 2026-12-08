# Brand

A form field under audit. Four corner brackets say where the field should sit. The field sits somewhere else.

## Palette

| Role | Light ground `#ffffff` | Dark ground `#0d1117` |
|---|---|---|
| Ink | `#111111` | `#fffff5` |
| Muted | `#666660` | `#9a9a90` |
| Cobalt (the field only) | `#1a4fd0` (6.83:1) | `#6b97ff` (6.76:1) |

Flat fills only. Cobalt appears on a field that is off its frame and nowhere else; the figure is ink and muted.

## Mark

`docs/assets/mark-light.svg`, `mark-dark.svg`. Drawn on a 64 grid, cropped to `viewBox="4 4 56 56"`:

- the frame: a square from 4 to 48 with a bracket in each corner, 6 thick, arms 16 long;
- the field: a cobalt square from 24 to 60, off the frame down and to the right;
- three brackets are ink. The fourth falls inside the field and is cut out of it.

It carries no letters. In one colour, fill the brackets and the field with ink.

## Hero

`docs/assets/hero-light.svg`, `hero-dark.svg`. A 900 x 300 box built from the
same two shapes. A form is drawn as four rows of framed fields, brackets 4
thick with arms 10 long. A field in its frame is a muted outline. Three
fields are off their frames by 14 down and to the right, in cobalt, with the
fourth bracket cut out as in the mark. A thin ink line runs from each of
them to a small framed slot in the right margin, where the rule would be
cited. Mark and hero are static files; edit the paths to change them.

## Figure

`docs/assets/fig-floors-*.svg` is drawn from `results/floors-golden-seed777.json`:

    python3 scripts/make_readme_figure.py            # write both themes
    python3 scripts/make_readme_figure.py --check    # fail if they are stale
