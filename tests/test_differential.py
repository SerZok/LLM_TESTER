import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dcmf.differential import get_distinguishing_condition


def test_relational_boundary_truth_tables():
    for original, mutated in ((">=", ">"), (">", ">="), ("<=", "<"), ("<", "<=")):
        left, right = "score", "60"
        condition, variables, status = get_distinguishing_condition(
            f"{left} {original} {right}", f"{left} {mutated} {right}"
        )
        assert status == "supported"
        assert condition == "score == 60"
        assert variables == ["score"]
        for score in range(55, 66):
            values = {
                ">=": score >= 60,
                ">": score > 60,
                "<=": score <= 60,
                "<": score < 60,
            }
            assert (values[original] != values[mutated]) == (score == 60)


def test_equality_mutation_condition_is_true():
    condition, _, status = get_distinguishing_condition("x == y", "x != y")
    assert status == "supported"
    assert condition == "true"


def test_compound_mutation_is_supported():
    condition, _, status = get_distinguishing_condition("A && B", "A || B")
    assert status == "supported"
    assert condition == "A XOR B"
