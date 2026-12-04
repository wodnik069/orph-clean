"""Entry point for Orph Clean (lazy imports for fast boot)."""

import sys


def main() -> int:
    args = sys.argv[1:]
    if "--version" in args or "-V" in args:
        from cleaner import __version__
        print(f"Orph Clean {__version__}")
        return 0
    cli_flags = {"--cli", "--scan", "--clean", "--json", "--help", "-h"}
    if any(arg in cli_flags for arg in args):
        from cleaner.cli import run_cli
        return run_cli(args)
    from cleaner.gui import run_gui
    run_gui(force_tk=("--tk" in args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
