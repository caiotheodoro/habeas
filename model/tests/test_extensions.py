"""The registered-backend extension path drives the real eval loop:
a backend plugged in through habeas_forge.ext is consumed by
habeas_model.benchmark_eval.run_eval with no core code edited."""

import json
import random

from habeas_forge import generate
from habeas_forge.ext import clear_registry, register_backend

from habeas_model.benchmark_eval import run_eval
from habeas_model.dataset_builder import _user_content, build_record


class OracleEchoBackend:
    """Extension backend: answers with the oracle's verdict. Stands in for
    any user-written provider (local weights, an API client, a mock)."""

    def __init__(self, by_content):
        self._by_content = by_content

    def complete(self, system: str, user: str, image_b64: str) -> str:
        return self._by_content[user]


def test_registered_backend_drives_run_eval(tmp_path):
    clear_registry()
    try:
        rng = random.Random(11)
        tasks = [generate.task(rng, seed=11, n_violations=1) for _ in range(2)]
        tasks_path = tmp_path / "tasks.jsonl"
        with open(tasks_path, "w") as f:
            for t in tasks:
                f.write(t.model_dump_json() + "\n")

        by_content = {}
        for t in tasks:
            img = build_record(t)["image_b64"]
            by_content[_user_content(t, img)] = json.dumps({
                "verdict": t.expected.verdict,
                "violations": [
                    {"type": v.type.value, "severity": v.severity.value, "field": v.field,
                     "observed": v.observed, "expected": v.expected, "cfr": v.cfr,
                     "correction": v.correction}
                    for v in t.expected.violations
                ],
            })

        register_backend("oracle-echo", OracleEchoBackend(by_content))
        from habeas_forge.ext import BACKENDS

        summary = run_eval(str(tasks_path), BACKENDS["oracle-echo"],
                           str(tmp_path / "out.jsonl"))
        assert summary["parse_rate"] == 1.0
        assert summary["severity_weighted_recall"] == 1.0
    finally:
        clear_registry()
