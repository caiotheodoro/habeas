# Brand

A form field under audit. Corner brackets say where the field should sit. The field sits somewhere else.

## Palette

| Role | Light ground `#ffffff` | Dark ground `#0d1117` |
|---|---|---|
| Loud: brackets, the audited field's caption, the oracle's row | `#111111` | `#fffff5` |
| Mass: field bodies | `#ecebe0` | `#212830` |
| Mass, second step: bar tracks in the figure | `#d9d8cb` | `#2f3742` |
| Mid: the line a value is written on | `#b9b8ab` | `#4d5662` |
| Muted: captions of fields in place, the citation and its rule, other rows of the figure | `#666660` | `#9a9a90` |
| Cobalt: the field off its frame | `#1a4fd0` (6.83:1) | `#6b97ff` (6.76:1) |

Flat fills and square strokes only, no background rectangle. Cobalt is the field in the mark and the edge of one field in the hero, nowhere else.

## Mark

`docs/assets/mark-light.svg`, `mark-dark.svg`. No letters; in one colour, fill the brackets and the field with ink. Drawn on a 64 grid, cropped to `viewBox="4 4 56 56"`:

- the frame: a square from 4 to 48 with a bracket in each corner, 6 thick, arms 16 long;
- the field: a cobalt square from 24 to 60, off the frame down and to the right;
- three brackets are ink. The fourth falls inside the field and is cut out of it.

## Hero

`docs/assets/hero-light.svg`, `hero-dark.svg`. Canvas `0 0 880 260`. Both files share every path; only the tones differ. Strokes are 5 and 2 in light, 4.5 and 1.8 in dark. An illustration, not a plot of a result. No build step: mark and hero are static files; edit the paths to change them.

- One row of three Form I-9 fields, each 254 wide and 96 tall, 23 apart, frames from x 26. Each holds a caption (Satoshi Medium at 28, outlined to a path) and a line for its value. Left and right margins are both 26.
- `hire date` and `document title` are in place: mass bodies, muted captions, no brackets.
- `expiration date` is the field being audited. Three loud brackets with arms 16 long mark its frame. Its body sits 20 down and to the right of the frame, with a cobalt edge, as the field does in the mark.
- A thin muted rule runs under the whole row from its left edge and ends in `cited to 8 CFR 274a.2`, right-aligned under the audited field: what the oracle does with an expired document. The citation keeps the README's capitals.

## Figure

`docs/assets/fig-floors-*.svg` is drawn from `results/floors-golden-seed777.json`. The regex arm is the loud row.

    python3 scripts/make_readme_figure.py            # write both themes
    python3 scripts/make_readme_figure.py --check    # fail if they are stale
