from pathlib import Path

import oracledb
import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from orbit_import_prep.models import ArtifactType, OracleConnectionInfo
from orbit_import_prep.repositories.oracle import OracleObjectRepository
from orbit_import_prep.services.object_key_extractor import ObjectKeyExtractor
from orbit_import_prep.services.orb_reader import OrbReader
from orbit_import_prep.services.validator import ImportValidator

app = typer.Typer(
    help="Validate Orbit import artifacts against the target database.",
    add_completion=False,
    invoke_without_command=True,
)
console = Console()


@app.callback()
def main(
    orb_file: Path | None = typer.Argument(None, exists=True, dir_okay=False, readable=True),
    artifact_type: ArtifactType | None = typer.Option(None, "--artifact-type", case_sensitive=False),
    replace_domain: bool = typer.Option(False, "--replace-domain", help="Allow same-root domain objects when replacing an existing domain."),
) -> None:
    if orb_file is None:
        orb_file = Path(typer.prompt("Enter the path to the .orb file")).expanduser()
        if not orb_file.exists() or not orb_file.is_file():
            raise typer.BadParameter(f"File does not exist: {orb_file}")

    connection_info = _prompt_connection_info()
    reader = OrbReader()
    extractor = ObjectKeyExtractor()
    repository = OracleObjectRepository(connection_info=connection_info)
    validator = ImportValidator(reader=reader, extractor=extractor, repository=repository)

    try:
        result = validator.validate_with_progress(
            orb_file=orb_file,
            artifact_type=artifact_type,
            progress_callback=_print_stage_status,
            replace_domain=replace_domain,
        )
    except oracledb.Error as exc:
        console.print(f"[red]Database connection/query failed:[/red] {_format_oracle_error(exc)}")
        raise typer.Exit(code=2)
    except ValueError as exc:
        console.print(f"[red]Validation setup failed:[/red] {exc}")
        raise typer.Exit(code=2)

    summary = Table(title="Validation Summary")
    summary.add_column("Metric")
    summary.add_column("Value", justify="right")
    summary.add_row("Artifact", str(orb_file))
    summary.add_row("Type", result.artifact_type.value)
    summary.add_row("Replace domain", "yes" if replace_domain else "no")
    summary.add_row("Object keys", str(result.total_object_keys))
    summary.add_row("Matched", str(len(result.matched_object_keys)))
    summary.add_row("Missing", str(len(result.missing_object_keys)))
    summary.add_row("Conflicts", str(len(result.conflicting_object_keys)))
    summary.add_row("Issues", str(len(result.issues)))
    console.print(summary)

    if result.ok:
        console.print(Text("All checks passed. The file is OK to import.", style="bold green"))
    else:
        console.print(Text("Import check failed. The file is not OK to import.", style="bold red"))

    if result.missing_object_keys:
        missing = Table(title="Missing Object Keys")
        missing.add_column("Type")
        missing.add_column("Name")
        missing.add_column("Description")
        missing.add_column("Object Key")
        missing.add_column("XML Hierarchy")
        for item in result.missing_object_keys:
            missing.add_row(
                item.object_type,
                item.object_name or "",
                item.description,
                item.raw_value or "",
                item.xml_hierarchy_display,
            )
        console.print(missing)

    if result.conflicting_object_keys:
        conflicts = Table(title="Conflicting Existing Object Keys")
        conflicts.add_column("Type")
        conflicts.add_column("Name")
        conflicts.add_column("Description")
        conflicts.add_column("Object Key")
        conflicts.add_column("DB Name")
        conflicts.add_column("XML Hierarchy")
        conflicts.add_column("DB Hierarchy")
        for item in result.conflicting_object_keys:
            conflicts.add_row(
                item.object_key.object_type,
                item.object_key.object_name or "",
                item.object_key.description,
                item.object_key.raw_value or "",
                item.database_name or "",
                item.object_key.xml_hierarchy_display,
                item.database_hierarchy_display,
            )
        console.print(conflicts)

    if result.issues:
        issue_table = Table(title="Issues")
        issue_table.add_column("Code")
        issue_table.add_column("Message")
        for issue in result.issues:
            issue_table.add_row(issue.code, issue.message)
        console.print(issue_table)
        raise typer.Exit(code=1)


def _prompt_connection_info() -> OracleConnectionInfo:
    host = typer.prompt("Oracle hostname").strip()
    port = int(typer.prompt("Oracle port", default="1521").strip())
    service_name = typer.prompt("Service name (leave blank if using SID)", default="").strip() or None
    sid = None
    if not service_name:
        sid = typer.prompt("SID").strip()
    username = typer.prompt("Oracle username").strip()
    password = typer.prompt("Oracle password", hide_input=True)
    schema_name = typer.prompt("Schema containing orb_meta_object").strip()
    oracle_client_lib_dir = typer.prompt(
        "Oracle Client library dir (leave blank for thin mode)",
        default="",
    ).strip() or None

    return OracleConnectionInfo(
        host=host,
        port=port,
        service_name=service_name,
        sid=sid,
        username=username,
        password=password,
        schema_name=schema_name,
        oracle_client_lib_dir=oracle_client_lib_dir,
    )


def _format_oracle_error(exc: oracledb.Error) -> str:
    message = str(exc)
    if "DPY-3015" in message:
        return (
            f"{message}. This database account requires python-oracledb thick mode. "
            "Install Oracle Instant Client and enter its library directory when prompted."
        )
    return message


def _print_stage_status(stage_number: int, total_stages: int, message: str, elapsed_seconds: float) -> None:
    console.print(
        f"[cyan][{stage_number}/{total_stages}][/cyan] {message} "
        f"[dim]({_format_elapsed(elapsed_seconds)})[/dim]"
    )


def _format_elapsed(elapsed_seconds: float) -> str:
    if elapsed_seconds < 1:
        return f"{round(elapsed_seconds * 1000)} ms"
    return f"{round(elapsed_seconds)} s"
