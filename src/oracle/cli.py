import json
from datetime import date
from pathlib import Path
from subprocess import TimeoutExpired
from typing import Annotated

import httpx
import typer

from oracle.agent import AuditReport, run_audit
from oracle.context import AuditContext
from oracle.evaluate import TruthReplay, replay_truth
from oracle.graph.profiles import PROFILES, TAXONOMY_SOURCE, TAXONOMY_VERSION, TMF_TERMS, ProfileId, requirement_source
from oracle.llm import connect
from oracle.synth.dataset import SPLITS

app = typer.Typer(help="Clinical-trial site binder auditor.", add_completion=False, no_args_is_help=True)


@app.callback()
def main() -> None:
    pass


@app.command()
def audit(
    binder: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
    activation_date: Annotated[str, typer.Option(help="Planned site activation date (YYYY-MM-DD).")],
    as_of: Annotated[str | None, typer.Option(help="Audit date (YYYY-MM-DD). Defaults to today.")] = None,
    model: Annotated[str, typer.Option(help="Extraction model in provider:model format.")] = "claude:claude-haiku-5-5",
    workers: Annotated[int, typer.Option(min=1, help="Concurrent extraction workers.")] = 4,
    json_output: Annotated[bool, typer.Option("--json", help="Output a JSON report.")] = False,
    profile: Annotated[ProfileId | None, typer.Option(help="Run graph verification with a study profile.")] = None,
) -> None:
    """Audit a folder of PDFs and print ranked recommendations."""
    try:
        context = AuditContext(
            as_of=date.fromisoformat(as_of) if as_of is not None else date.today(),
            activation_date=date.fromisoformat(activation_date),
        )
        llm = connect(model)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error

    try:
        report = run_audit(binder, context, llm, workers=workers, profile=profile)
    except (httpx.HTTPError, OSError, RuntimeError, TimeoutExpired, ValueError) as error:
        typer.echo(f"Audit failed: {error}", err=True)
        raise typer.Exit(1) from error

    typer.echo(report.model_dump_json(indent=2) if json_output else render_report(report))


@app.command("graph-profiles")
def graph_profiles() -> None:
    """List supported graph profiles, their checks, and document taxonomy mappings."""
    typer.echo(
        json.dumps(
            {
                "taxonomy": {"version": TAXONOMY_VERSION, "source": TAXONOMY_SOURCE, "document_codes": TMF_TERMS},
                "profiles": [
                    {
                        **profile.model_dump(mode="json"),
                        "requirements": {rule.check: requirement_source(rule.check) for rule in profile.rules},
                    }
                    for profile in PROFILES.values()
                ],
            },
            indent=2,
        )
    )


@app.command("eval")
def evaluate(
    system: Annotated[str, typer.Option(help="Truth replay system. Use oracle or graph.")] = "oracle",
    split: Annotated[str, typer.Option(help="Dataset split. Use holdout only at a milestone.")] = "dev",
    binder: Annotated[list[str] | None, typer.Option(help="Binder ID. Repeat to select several.")] = None,
    data: Annotated[Path, typer.Option(file_okay=False, help="Dataset root.")] = Path("data"),
    json_output: Annotated[bool, typer.Option("--json", help="Output a JSON report.")] = False,
) -> None:
    """Compare the checker on ground-truth facts against the declared findings."""
    if system not in {"oracle", "graph"}:
        raise typer.BadParameter("choose oracle or graph", param_hint="--system")
    if split not in SPLITS:
        raise typer.BadParameter(f"choose {' or '.join(SPLITS)}", param_hint="--split")
    root = data / split
    if not root.is_dir():
        raise typer.BadParameter(f"Dataset split directory does not exist: {root}", param_hint="--data")
    cases = {path.name: path for path in root.iterdir() if path.is_dir()}
    selected = sorted(set(binder) if binder else cases)
    if not selected:
        raise typer.BadParameter(f"No binder directories found in {root}", param_hint="--data")
    if unknown := sorted(set(selected) - cases.keys()):
        raise typer.BadParameter(f"Unknown {split} binder IDs: {', '.join(unknown)}", param_hint="--binder")

    replays: list[TruthReplay] = []
    errors: dict[str, str] = {}
    for name in selected:
        try:
            replays.append(replay_truth(cases[name], graph=system == "graph"))
        except (OSError, ValueError) as error:
            errors[name] = str(error)

    expected = sum(len(replay.expected) for replay in replays)
    missing = sum(len(replay.missing) for replay in replays)
    unexpected = sum(len(replay.unexpected) for replay in replays)
    if json_output:
        report = {
            "system": system,
            "split": split,
            "data": str(data),
            "requested_binders": selected,
            "completed_binders": [replay.binder for replay in replays],
            "expected": expected,
            "missing": missing,
            "unexpected": unexpected,
            "errors": errors,
            "binders": [replay.model_dump(mode="json") for replay in replays],
        }
        typer.echo(json.dumps(report, indent=2))
    else:
        typer.echo(
            f"Truth replay ({split}{', graph' if system == 'graph' else ''}): "
            f"{len(replays)}/{len(selected)} binders, {expected} declared findings, "
            f"{missing} missing, {unexpected} unexpected"
        )
        for replay in replays:
            for item in replay.missing:
                typer.echo(f"- {replay.binder}: missing {item.check} @ {item.subject}")
            for item in replay.unexpected:
                typer.echo(f"- {replay.binder}: unexpected {item.check} @ {item.subject}")
        for name, error in errors.items():
            typer.echo(f"- {name}: {error}")
    if errors or missing or unexpected:
        raise typer.Exit(1)


def render_report(report: AuditReport) -> str:
    lines = [
        f"Binder audit for {report.context.as_of}, activation {report.context.activation_date}",
        f"Extraction model: {report.model} | PDFs extracted: "
        f"{report.documents_extracted}/{report.documents_extracted + len(report.extraction_errors)}",
    ]
    if report.graph:
        graph = report.graph
        if profile := graph.selection.profile:
            lines.append(f"Graph profile: {profile.id} v{profile.version}")
        if issue := graph.selection.issue or graph.issue:
            lines.append(f"Verification incomplete. {issue}")
    if report.extraction_errors:
        lines.extend(["", "Incomplete audit. Recommendations are provisional. Review the extraction errors and rerun."])
        lines.extend(f"- {path}: {reason}" for path, reason in report.extraction_errors.items())
    if report.recommendations:
        lines.extend(["", "Ranked recommendations"])
    elif report.status == "complete":
        lines.extend(["", "No findings from the implemented checks."])
    for recommendation in report.recommendations:
        status = " (provisional)" if recommendation.provisional else ""
        lines.extend(
            [
                f"- {recommendation.priority}{status} [{recommendation.check}] {recommendation.message}",
                f"  Next step: {recommendation.action}",
            ]
        )
        if recommendation.evidence:
            lines.append(f"  Evidence: {', '.join(recommendation.evidence)}")
        if recommendation.requirement_source:
            lines.append(f"  Requirement source: {recommendation.requirement_source}")
    return "\n".join(lines)


@app.command("backfill-graphs")
def backfill_graphs_command(
    run: Annotated[Path, typer.Argument(exists=True, file_okay=False, help="A saved run folder.")],
    data: Annotated[Path, typer.Option(file_okay=False, help="Dataset root the run was graded on.")] = Path("data"),
    cache: Annotated[Path, typer.Option(file_okay=False, help="Extraction cache.")] = Path(".cache/extract"),
    force: Annotated[bool, typer.Option(help="Rewrite graph traces that exist.")] = False,
) -> None:
    """Rebuild graph.json for a run's Oracle agent sessions from the extraction cache. Makes no model call."""
    from oracle.calibrate import backfill_graphs

    result = backfill_graphs(run, data, cache, force)
    for key, names in result.items():
        typer.echo(f"{key}: {len(names)}")
    for name in result["missed"]:
        typer.echo(f"not cached, skipped: {name}", err=True)


@app.command("export-static")
def export_static_command(
    out: Annotated[Path, typer.Argument(help="Folder to write the static site into; replaced if it exists")],
    data: Annotated[Path, typer.Option(help="Dataset root")] = Path("data"),
    runs: Annotated[Path | None, typer.Option(help="Runs root (default: <data>/../runs)")] = None,
) -> None:
    """Write a read-only static copy of the dashboard: page, scripts and every API response in compressed bundles."""
    from oracle.web.static_export import export_static

    stats = export_static(data, out, runs)
    typer.echo(
        f"{stats['files']} files, {stats['bytes'] / 2**20:.1f} MiB, largest {stats['largest'] / 2**20:.1f} MiB -> {out}"
    )
    for line in stats["missing"]:
        typer.echo(f"not exported: {line}")
