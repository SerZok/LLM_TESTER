import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dcmf.reporting import generate_report


def test_report_is_written_as_utf8(tmp_path):
    pd.DataFrame(
        [
            {
                "program_id": "threshold",
                "strategy": "S0",
                "repeat": 1,
                "complete": True,
                "prompt_eval_count": 10,
                "eval_count": 5,
                "missing_usage": 0,
                "initial_mutation_score": 0.0,
                "final_mutation_score": 1.0,
                "delta_mutation_score": 1.0,
                "total_seconds": 1.0,
            }
        ]
    ).to_csv(tmp_path / "metrics.csv", index=False)

    generate_report(tmp_path)

    report = (tmp_path / "report.md").read_bytes().decode("utf-8")
    assert "Δ" in report
