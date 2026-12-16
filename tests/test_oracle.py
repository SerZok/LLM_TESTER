import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dcmf.oracle import load_oracle


def test_threshold_oracle():
    oracle = load_oracle(Path(__file__).parents[1] / "benchmarks" / "threshold" / "oracle.py")
    assert oracle("59\n") == "FAIL"
    assert oracle("60\n") == "PASS"
