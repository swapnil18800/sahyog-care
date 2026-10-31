"""Format source code without traversing datasets, secrets, or generated files."""

import argparse
import subprocess
import sys
from pathlib import Path

import sqlparse

ROOT = Path(__file__).resolve().parents[1]


def sql_tokens(source):
    """Retain literals, comments, identifiers, and statement order for comparison."""
    return [
        token.value.rstrip()
        for statement in sqlparse.parse(source)
        for token in statement.flatten()
        if not token.is_whitespace
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Check without writing files"
    )
    args = parser.parse_args()
    failed = False

    # Explicit source directories prevent formatters from inspecting private files.
    python_files = sorted(
        str(path.relative_to(ROOT))
        for directory in ("api/app", "api/tests", "scripts", "docker")
        for path in (ROOT / directory).rglob("*.py")
    )
    black = [sys.executable, "-m", "black", "--config", str(ROOT / "pyproject.toml")]
    if args.check:
        black.append("--check")
    failed |= subprocess.run(black + python_files, cwd=ROOT).returncode != 0

    prettier_files = sorted(
        str(path.relative_to(ROOT))
        for directory in ("web/app", "web/components", "web/lib")
        for path in (ROOT / directory).rglob("*")
        if path.suffix in (".ts", ".tsx", ".css") and path.name != "api-schema.d.ts"
    )
    prettier_files += [
        "web/next.config.ts",
        "web/proxy.ts",
        "web/package.json",
        "web/tsconfig.json",
        "api/vercel.json",
        "compose.yaml",
        "docker/fresh-check.yaml",
        ".prettierrc.json",
        ".sql-formatter.json",
    ]
    prettier = ROOT / "web/node_modules/.bin/prettier"
    if not prettier.is_file():
        parser.error("Install frontend dependencies first: npm --prefix web ci")
    failed |= (
        subprocess.run(
            [str(prettier), "--check" if args.check else "--write", *prettier_files],
            cwd=ROOT,
        ).returncode
        != 0
    )

    for path in sorted((ROOT / "api/migrations").glob("*.sql")):
        original = path.read_text()
        formatted = (
            subprocess.run(
                [
                    str(ROOT / "web/node_modules/.bin/sql-formatter"),
                    "--config",
                    str(ROOT / ".sql-formatter.json"),
                ],
                input=original,
                text=True,
                capture_output=True,
                check=True,
                cwd=ROOT,
            ).stdout.rstrip()
            + "\n"
        )
        if sql_tokens(original) != sql_tokens(formatted):
            raise RuntimeError(f"SQL token change refused: {path.relative_to(ROOT)}")
        if original != formatted:
            if args.check:
                print(f"Would reformat {path.relative_to(ROOT)}")
                failed = True
            else:
                path.write_text(formatted)
                print(f"Formatted {path.relative_to(ROOT)}")

    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
