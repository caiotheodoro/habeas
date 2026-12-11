"""The README claims table, generated from results/*.json.

Until 2026-12-02 the table was typed, and the test only asked that each of
its numbers occur somewhere under results/. Changing 0.828 to another value
that happened to occur in some file passed. Now every measured row is built
from a named key, the README block is compared byte for byte, and a
three-decimal figure anywhere else in the README must be one this table
prints (model/tests/test_claims.py). The byte gate covers marked blocks, the
generated stakes context, and selected prose figures; it does not prove
semantic correctness of unmarked surrounding prose.

    python -m habeas_model.claims            # print the block
    python -m habeas_model.claims --check    # compare README.md with it
"""

from __future__ import annotations

import re
from pathlib import Path

import click

from .claims_fkv2 import FUNSD_KV2, KIE_H2H, headline  # noqa: F401
from .claims_related import PRIOR_OVERLAP  # noqa: F401
from .claims_rows import ADVERSARIAL_SUITE, CONTAM, DOMAIN, FLOORS, FUNSD_KV, FUNSD_PRIVACY, I9_BOUNDARY, I9_CORRECTED, I9_IMG, I9_UNTESTED, MANIFEST, R0_CORRECTED, RECALL, ROBUST, UNMEASURED, _f, _load, adversarial_rows, boundary_rows, corrected_rows, domain_rows, funsd_privacy_rows, funsd_rows, i9_rows, rows, unmeasured  # noqa: F401
from .claims_stakes import STAKES  # noqa: F401

ROOT = Path(__file__).resolve().parents[3]


# Rows with no measurement behind them. They are text, and they say so.




















def benchmark_blocks(root: Path = ROOT) -> dict[str, str]:
    """Every generated block of docs/BENCHMARK.md, by marker name."""
    from . import baselines, claims_fkv2, corrected_analysis, domain_study, funsd_kv, i9_image, robustness
    fl, rob, dom, kv = (_load(root, p) for p in (FLOORS, ROBUST, DOMAIN, FUNSD_KV))
    i9 = {}
    if (root / I9_IMG).exists():
        r = _load(root, I9_IMG)
        i9 = {"i9-image": i9_image.render_tables(r),
              "i9-image-predictions": i9_image.render_predictions(r)}
    if (root / I9_CORRECTED).exists():
        i9["corrected-analysis"] = corrected_analysis.render_tables(_load(root, I9_CORRECTED))
    if (root / R0_CORRECTED).exists():
        from . import r0_corrected_analysis
        i9["r0-corrected-analysis"] = r0_corrected_analysis.render_tables(_load(root, R0_CORRECTED))
    blocks = {**i9, "claims-qualifiers": qualifiers_block(root),
              "floors": baselines.render_table(fl),
              "harness": baselines.render_harness_table(fl),
              "robustness": robustness.render_tables(rob),
              "robustness-predictions": robustness.render_predictions(rob),
              "domain-image": domain_study.render_tables(dom),
              "domain-image-predictions": domain_study.render_predictions(dom),
              "funsd-kv": funsd_kv.render_tables(kv),
              "funsd-kv-predictions": funsd_kv.render_predictions(kv)}
    if (root / FUNSD_KV2).exists():
        blocks["funsd-kv2"] = claims_fkv2.render_tables(_load(root, FUNSD_KV2))
    return blocks


def _replace_block(text: str, name: str, block: str) -> str:
    """Replace the one marked generated block, and refuse ambiguous markup.

    The byte binding is only as strong as marker uniqueness: if a stale
    duplicate block were allowed after the first pair, replacing/comparing
    the first pair would never see it. This gate therefore requires exactly
    one begin marker and exactly one end marker, in order.
    """
    begin, end = f"<!-- {name}:begin -->\n", f"<!-- {name}:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise SystemExit(f"docs/BENCHMARK.md must have exactly one {name} marker pair")
    head, rest = text.split(begin, 1)
    if end not in rest:
        raise SystemExit(f"docs/BENCHMARK.md has an unterminated {name} block")
    return head + begin + block + "\n" + end + rest.split(end, 1)[1]


def render(root: Path = ROOT) -> str:
    lines = ["| Claim | Status | Evidence |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c, _ in rows(root)]
    return "\n".join(lines)


def qualifiers_block(root: Path = ROOT) -> str:
    """The generated per-row qualifiers of docs/BENCHMARK.md.

    Row numbers are assigned only here, from the final ordered claims rows,
    so they cannot drift when rows are inserted or removed.
    """
    return "\n".join(f"{i}. {q}" for i, (_, _, _, q) in enumerate(rows(root), 1) if q)


_COUNT = re.compile(r"(?<![\w.])(\d[\d,]*) of (?:its |the |all )?(\d[\d,]*)(?![\w.]*\d)")


def prose_counts_absent(text: str, block: str) -> list[str]:
    """Every "N of M" count in README prose outside the generated block must
    be printed, as the same pair, inside the block, which is generated from
    results/. A count with no artifact behind it has to go in the table (and
    so in results/) or be reworded. This catches a changed count; it cannot
    catch a false sentence that carries no figure."""
    known = {m.groups() for m in _COUNT.finditer(block)}
    return [f"{m.group(1)} of {m.group(2)}" for m in _COUNT.finditer(text.replace(block, ""))
            if m.groups() not in known]


def readme_block(text: str) -> str:
    begin, end = "<!-- claims:begin -->", "<!-- claims:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise SystemExit("README.md must have exactly one claims marker pair")
    m = re.search(r"<!-- claims:begin -->\n(.*?)\n<!-- claims:end -->", text, re.DOTALL)
    if not m:
        raise SystemExit("README.md has no claims block")
    return m.group(1)


@click.command()
@click.option("--check", is_flag=True)
@click.option("--write", is_flag=True, help="Replace the block in README.md.")
def cli(check, write):
    block = render()
    readme = ROOT / "README.md"
    text = readme.read_text()
    if write:
        text = _replace_block(text, "claims", block)
        text = _replace_block(text, "headline", headline())
        readme.write_text(text)
        bench = ROOT / "docs" / "BENCHMARK.md"
        btext = bench.read_text()
        for name, b in benchmark_blocks().items():
            btext = _replace_block(btext, name, b)
        bench.write_text(btext)
        click.echo("wrote the claims block in README.md and the generated blocks in "
                   "docs/BENCHMARK.md")
    elif check:
        expected = _replace_block(text, "claims", block)
        expected = _replace_block(expected, "headline", headline())
        if expected != text:
            raise SystemExit("README.md claims or headline block differs from results/; "
                             "run `python -m habeas_model.claims --write`")
        stray = prose_counts_absent(text, block)
        if stray:
            raise SystemExit(f"README.md prose counts not in the generated claims block: {stray}")
        btext = (ROOT / "docs" / "BENCHMARK.md").read_text()
        for name, b in benchmark_blocks().items():
            if _replace_block(btext, name, b) != btext:
                raise SystemExit(f"docs/BENCHMARK.md block {name} differs from results/; "
                                 "run `python -m habeas_model.claims --write`")
        from . import stakes
        stakes_errors = stakes.generated_stakes_block_errors(_load(ROOT, STAKES), ROOT)
        if stakes_errors:
            raise SystemExit("generated stakes blocks differ from results/stakes.json; "
                             "run `make stakes`: " + "; ".join(stakes_errors))
        click.echo("ok: unique README.md claims block, unique marked docs/BENCHMARK.md "
                   "blocks, and generated stakes blocks are byte-identical to generated "
                   "output from results/ (unmarked surrounding prose is not byte-generated)")
    else:
        click.echo(block)


if __name__ == "__main__":
    cli()
