"""Console entry point for the model-side research commands.

This is a thin command registry only. The artifact-producing implementations
remain in their own modules so `python -m habeas_model.<module>` invocation
stays byte-for-byte explicit in the Makefile and reproduction docs. Importing
this group does not import torch or transformers; training and model-loading
imports stay inside the functions that need them.
"""

from __future__ import annotations

import click

from . import baselines, corrected_analysis, dataset_builder, domain_study
from . import funsd_kv, i9_image, open_model, page_ocr, r0_corrected_analysis
from . import robustness
from .claims import cli as claims_command
from .eval_cli import main as eval_local_command
from .providers import provider_specs
from .rlvr_cli import main as rlvr_command
from .train_cli import main as train_command


@click.group()
def cli() -> None:
    """Habeas model research commands."""


@cli.command()
def providers() -> None:
    """List the process-local provider registry."""
    for spec in provider_specs():
        suffix = f" — {spec.description}" if spec.description else ""
        click.echo(f"{spec.name}{suffix}")


cli.add_command(dataset_builder.cli, "dataset")
cli.add_command(baselines.cli, "baselines")
cli.add_command(robustness.cli, "robustness")
cli.add_command(domain_study.cli, "domain-study")
cli.add_command(funsd_kv.cli, "funsd")
cli.add_command(i9_image.cli, "i9-image")
cli.add_command(open_model.cli, "open-model")
cli.add_command(page_ocr.cli, "page-ocr")
cli.add_command(corrected_analysis.cli, "corrected-analysis")
cli.add_command(r0_corrected_analysis.cli, "r0-corrected-analysis")
cli.add_command(claims_command, "claims")
cli.add_command(eval_local_command, "eval-local")
cli.add_command(train_command, "train-sft")
cli.add_command(rlvr_command, "train-rlvr")


if __name__ == "__main__":
    cli()
