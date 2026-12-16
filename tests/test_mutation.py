import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dcmf.mutation import mutate_source, MUTATIONS


def test_mutation_changes_one_supported_operator():
    source = 'if (score >= 60) return 1; // score >= 60\n'
    mutants = mutate_source(source, "threshold")
    assert len(mutants) == 1
    assert mutants[0].source_code.count(">") >= 1
    assert mutants[0].original_operator == ">="
    assert mutants[0].mutated_operator == ">"
    assert "//" not in mutants[0].source_code or mutants[0].source_code.endswith("// score >= 60\n")


def test_mutation_does_not_modify_string_literal():
    source = 'std::cout << "a >= b";\nif (x > 0) return 1;\n'
    mutants = mutate_source(source, "example")
    assert len(mutants) == 1
    assert mutants[0].original_operator == ">"


def test_mutation_does_not_modify_include_directive():
    source = '#include <iostream>\nint main() { return 0; }\n'
    mutants = mutate_source(source, "include")
    assert mutants == []


def test_mutation_records_parenthesized_expression():
    source = 'int main() {\n    if (score >= 60) {\n        return 1;\n    }\n}\n'
    mutants = mutate_source(source, "threshold")
    assert mutants[0].original_expression == "score >= 60"
    assert mutants[0].mutated_expression == "score > 60"
