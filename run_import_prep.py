from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

def _normalize_help_args(argv: list[str]) -> list[str]:
    if len(argv) == 1:
        return [argv[0], "help"]

    if len(argv) >= 2 and argv[1].lower() == "help":
        return argv

    return argv


def _print_top_level_help() -> None:
    print(
        "Orbit Import Prep\n"
        "\n"
        "Usage:\n"
        "  python .\\run_import_prep.py\n"
        "  python .\\run_import_prep.py <path-to-orb>\n"
        "  python .\\run_import_prep.py <path-to-orb> --artifact-type report\n"
        "  python .\\run_import_prep.py <path-to-orb> --artifact-type domain\n"
        "  python .\\run_import_prep.py <path-to-orb> --replace-domain\n"
        "  python .\\run_import_prep.py help\n"
        "\n"
        "You will be prompted for:\n"
        "  - Oracle hostname\n"
        "  - Oracle port\n"
        "  - service name or SID\n"
        "  - Oracle username\n"
        "  - Oracle password\n"
        "  - schema containing orb_meta_object\n"
        "  - Oracle Client library directory, if thick mode is needed\n"
        "\n"
        "More details:\n"
        "  See USER_GUIDE.md in the project root.\n"
    )


if __name__ == "__main__":
    sys.argv = _normalize_help_args(sys.argv)
    if len(sys.argv) >= 2 and sys.argv[1].lower() == "help":
        _print_top_level_help()
        raise SystemExit(0)

    from orbit_import_prep.cli import app

    if len(sys.argv) >= 2 and sys.argv[1] in {"--help", "-h"}:
        _print_top_level_help()
        raise SystemExit(0)

    app()
