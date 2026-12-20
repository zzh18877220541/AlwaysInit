"""Regression tests for verify_run.py contract validation."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from verify_run import verify


def _write_run(
    root: Path,
    spec: dict,
    attempts: dict[str, dict],
    *,
    override_sha: str | None = None,
) -> Path:
    run_dir = root / "run"
    run_dir.mkdir(parents=True, exist_ok=True)
    raw_spec = json.dumps(spec).encode("utf-8")
    (run_dir / "spec.json").write_bytes(raw_spec)
    digest = override_sha if override_sha is not None else hashlib.sha256(raw_spec).hexdigest()
    for name, receipt in attempts.items():
        att_dir = run_dir / "attempts" / name
        att_dir.mkdir(parents=True, exist_ok=True)
        payload = {"attempt_id": name, "spec_sha256": digest, **receipt}
        (att_dir / "receipt.json").write_text(json.dumps(payload), encoding="utf-8")
    return run_dir


class VerifyRunTests(unittest.TestCase):
    def test_valid_train_and_eval_runs_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train_run = _write_run(
                root / "t",
                {"kind": "train", "component": "robo-vlm", "id": "exp_01", "settings": {}},
                {
                    "att-01": {
                        "status": "completed",
                        "started_at": "2026-12-14T10:00:00Z",
                        "exit_code": 0,
                    }
                },
            )
            self.assertEqual(verify(train_run), 1)

            eval_run = _write_run(
                root / "e",
                {
                    "kind": "eval",
                    "component": "robo-vlm",
                    "id": "eval_01",
                    "training_run": "robo-vlm/exp_01",
                    "settings": {},
                },
                {
                    "att-01": {
                        "status": "failed",
                        "timestamp": "2026-12-14T10:05:00Z",
                        "error": "oom",
                    },
                    "att-02": {
                        "status": "running",
                        "started_at": "2026-12-14T10:10:00Z",
                    },
                },
            )
            self.assertEqual(verify(eval_run), 2)

    def test_rejects_missing_timestamp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _write_run(
                Path(tmp),
                {"kind": "train", "component": "comp", "id": "run1", "settings": {}},
                {"att1": {"status": "running"}},
            )
            with self.assertRaisesRegex(ValueError, "时间字段"):
                verify(run_dir)

    def test_rejects_completed_without_exit_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _write_run(
                Path(tmp),
                {"kind": "train", "component": "comp", "id": "run1", "settings": {}},
                {"att1": {"status": "completed", "started_at": "2026-12-14T10:00:00Z"}},
            )
            with self.assertRaisesRegex(ValueError, "退出证据"):
                verify(run_dir)

    def test_rejects_completed_with_nonzero_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _write_run(
                Path(tmp),
                {"kind": "train", "component": "comp", "id": "run1", "settings": {}},
                {
                    "att1": {
                        "status": "completed",
                        "started_at": "2026-12-14T10:00:00Z",
                        "exit_code": 1,
                    }
                },
            )
            with self.assertRaisesRegex(ValueError, "exit_code 非 0"):
                verify(run_dir)

    def test_rejects_multiple_active_attempts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _write_run(
                Path(tmp),
                {"kind": "collect", "component": "comp", "id": "run1", "settings": {}},
                {
                    "att1": {"status": "running", "started_at": "2026-12-14T10:00:00Z"},
                    "att2": {"status": "submitted", "started_at": "2026-12-14T10:01:00Z"},
                },
            )
            with self.assertRaisesRegex(ValueError, "多个活跃尝试"):
                verify(run_dir)

    def test_rejects_invalid_names_and_dotdot(self) -> None:
        for bad_id in ("BadUpper", "../escape", "a..b", "-leading"):
            with self.subTest(bad_id=bad_id), tempfile.TemporaryDirectory() as tmp:
                run_dir = _write_run(
                    Path(tmp),
                    {"kind": "train", "component": "comp", "id": bad_id, "settings": {}},
                    {"att1": {"status": "running", "started_at": "2026-12-14T10:00:00Z"}},
                )
                with self.assertRaises(ValueError):
                    verify(run_dir)

    def test_rejects_eval_without_valid_training_run(self) -> None:
        for bad_tr in (None, "no-slash", "comp/BadUpper", "a/b/c"):
            with self.subTest(bad_tr=bad_tr), tempfile.TemporaryDirectory() as tmp:
                spec = {"kind": "eval", "component": "comp", "id": "ev1", "settings": {}}
                if bad_tr is not None:
                    spec["training_run"] = bad_tr
                run_dir = _write_run(
                    Path(tmp),
                    spec,
                    {"att1": {"status": "running", "started_at": "2026-12-14T10:00:00Z"}},
                )
                with self.assertRaises(ValueError):
                    verify(run_dir)

    def test_rejects_wrong_spec_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _write_run(
                Path(tmp),
                {"kind": "train", "component": "comp", "id": "run1", "settings": {}},
                {"att1": {"status": "running", "started_at": "2026-12-14T10:00:00Z"}},
                override_sha="0" * 64,
            )
            with self.assertRaisesRegex(ValueError, "spec_sha256"):
                verify(run_dir)


if __name__ == "__main__":
    unittest.main()
