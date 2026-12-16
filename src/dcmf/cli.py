from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .config import load_config
from .experiment import ExperimentRunner
from .mutation import mutate_file
from .oracle import load_oracle
from .reporting import generate_report


def _doctor() -> int:
    checks = {
        "python": sys.version.split()[0],
        "docker": shutil.which("docker"),
        "ollama": shutil.which("ollama"),
        "g++": shutil.which("g++"),
        "clang++": shutil.which("clang++"),
    }
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    return 0


def _validate(workspace: Path) -> int:
    errors = []
    benchmarks = workspace / "benchmarks"
    required = (
        "program.cpp",
        "oracle.py",
        "specification.md",
        "initial_tests.json",
        "metadata.yaml",
    )
    for benchmark in sorted(path for path in benchmarks.iterdir() if path.is_dir()):
        missing = [name for name in required if not (benchmark / name).exists()]
        if missing:
            errors.append(f"{benchmark.name}: missing {', '.join(missing)}")
            continue
        try:
            json.loads((benchmark / "initial_tests.json").read_text(encoding="utf-8"))
            load_oracle(benchmark / "oracle.py")
            mutants = mutate_file(benchmark / "program.cpp", benchmark.name)
            if not mutants:
                errors.append(f"{benchmark.name}: no mutants generated")
        except Exception as exc:
            errors.append(f"{benchmark.name}: {exc}")
    if errors:
        print("Validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("Validation passed.")
    return 0


def _mutate(workspace: Path, program_id: str) -> int:
    path = workspace / "benchmarks" / program_id / "program.cpp"
    if not path.exists():
        print(f"Unknown benchmark: {program_id}")
        return 1
    mutants = mutate_file(path, program_id)
    print(
        json.dumps(
            [mutant.model_dump() for mutant in mutants], ensure_ascii=False, indent=2
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dcmf")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("doctor")
    subcommands.add_parser("validate")
    mutate_parser = subcommands.add_parser("mutate")
    mutate_parser.add_argument("program")
    experiment_parser = subcommands.add_parser("experiment")
    experiment_parser.add_argument("--config", required=True)
    experiment_parser.add_argument(
        "--resume", help="resume an existing results/<run_id> directory"
    )
    report_parser = subcommands.add_parser("report")
    report_parser.add_argument("--run", required=True)
    args = parser.parse_args(argv)

    workspace = Path.cwd()
    if args.command == "doctor":
        return _doctor()
    if args.command == "validate":
        return _validate(workspace)
    if args.command == "mutate":
        return _mutate(workspace, args.program)
    if args.command == "experiment":
        config = load_config(args.config)
        runner = ExperimentRunner(config, workspace, resume_dir=args.resume)
        run_dir = runner.run()
        print(run_dir)
        return 0
    if args.command == "report":
        generate_report(args.run)
        print(args.run)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
