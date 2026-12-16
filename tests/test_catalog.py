import itertools
import json
import os
from pathlib import Path

import pytest
import yaml

from dcmf.config import load_config
from dcmf.domains import boundaries, normalize, sample
from dcmf.mutation import extended_mutants, mutate_file
from dcmf.oracle import load_oracle
from dcmf.sandbox import CppSandbox

ROOT = Path(__file__).parents[1]
TASKS = sorted((ROOT / "benchmarks").iterdir())
NEW = [p for p in TASKS if (p / "verification.json").exists()]


@pytest.mark.parametrize("path", TASKS, ids=lambda p: p.name)
def test_domains(path):
    oracle = load_oracle(path / "oracle.py")
    meta = yaml.safe_load((path / "metadata.yaml").read_text())
    inputs = list(sample(meta, 42, 100))
    assert inputs == list(sample(meta, 42, 100))
    inputs += list(
        itertools.islice(boundaries(meta, (path / "program.cpp").read_text()), 30)
    )
    inputs.extend(
        t["input"] for t in json.loads((path / "initial_tests.json").read_text())
    )
    for text in inputs:
        assert isinstance(oracle(normalize(meta, text)), str)
    if path in NEW:
        initial = {
            normalize(meta, x["input"])
            for x in json.loads((path / "initial_tests.json").read_text())
        }
        for check in json.loads((path / "verification.json").read_text()):
            assert normalize(meta, check["input"]) not in initial
            assert oracle(check["input"]) == check["expected"]
        manifest = json.loads((path / "mutations.json").read_text())
        assert manifest["automatic"] == [
            dict(
                line=m.source_line,
                position=m.position,
                before=m.original_operator,
                after=m.mutated_operator,
            )
            for m in mutate_file(path / "program.cpp")
        ]
        assert extended_mutants(path / "program.cpp")


@pytest.mark.skipif("DCMF_DOCKER_CONFIG" not in os.environ, reason="requires Docker")
def test_catalog_compiles():
    assert len(NEW) == 15
    with CppSandbox(load_config(os.environ["DCMF_DOCKER_CONFIG"]).sandbox) as box:
        for path in NEW:
            source = (path / "program.cpp").read_text()
            for check in json.loads((path / "verification.json").read_text()):
                result = box.compile_and_run(source, check["input"])
                assert (
                    result.status == "ok" and result.stdout.strip() == check["expected"]
                ), (path, check, result)
            initial = json.loads((path / "initial_tests.json").read_text())
            for m in extended_mutants(path / "program.cpp"):
                result = box.compile_and_run(m.source_code, initial[0]["input"])
                assert result.status == "ok", (m.mutant_id, result)
