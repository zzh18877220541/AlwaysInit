#!/usr/bin/env python3
"""验收一个 run 的落盘规格与尝试收据（仅做结构与契约校验，不授予操作权限）。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
ACTIVE_STATUSES = ("submitted", "running")
TERMINAL_STATUSES = ("completed", "failed", "cancelled")
VALID_STATUSES = ACTIVE_STATUSES + TERMINAL_STATUSES
TIME_FIELDS = ("started_at", "created_at", "timestamp")
REASON_FIELDS = ("error", "reason", "failure_reason")


def read_object(raw: bytes) -> dict:
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("应为 JSON 对象")
    return value


def validate_name(value: object, label: str) -> str:
    if not isinstance(value, str) or not NAME_RE.fullmatch(value) or ".." in value:
        raise ValueError(f"{label} 须匹配 ^[a-z0-9][a-z0-9_.-]*$ 且不得包含 '..'")
    return value


def has_non_empty_str(obj: dict, fields: tuple[str, ...]) -> bool:
    return any(isinstance(obj.get(k), str) and bool(obj.get(k).strip()) for k in fields)


def validate_receipt(receipt: dict, attempt_name: str, digest: str, receipt_path: Path) -> str:
    validate_name(attempt_name, f"{receipt_path} 所在目录名")
    if receipt.get("attempt_id") != attempt_name:
        raise ValueError(f"{receipt_path} 的 attempt_id 与目录名不符")
    if receipt.get("spec_sha256") != digest:
        raise ValueError(f"{receipt_path} 的 spec_sha256 与规格文件不符")
    status = receipt.get("status")
    if status not in VALID_STATUSES:
        raise ValueError(f"{receipt_path} 的 status 无效")
    if not has_non_empty_str(receipt, TIME_FIELDS):
        raise ValueError(f"{receipt_path} 缺少有效时间字段（{', '.join(TIME_FIELDS)}）")

    exit_code = receipt.get("exit_code")
    if exit_code is not None and (isinstance(exit_code, bool) or not isinstance(exit_code, int)):
        raise ValueError(f"{receipt_path} 的 exit_code 必须为整数")

    if status == "completed":
        if exit_code is not None:
            if exit_code != 0:
                raise ValueError(f"{receipt_path} 为 completed 但 exit_code 非 0")
        elif not has_non_empty_str(receipt, ("finished_at",)):
            raise ValueError(f"{receipt_path} 为 completed，缺少 exit_code=0 或 finished_at 退出证据")
    elif status in ("failed", "cancelled"):
        has_nonzero_exit = exit_code is not None and exit_code != 0
        if not has_nonzero_exit and not has_non_empty_str(receipt, REASON_FIELDS):
            raise ValueError(
                f"{receipt_path} 为 {status}，缺少非零 exit_code 或失败原因（{', '.join(REASON_FIELDS)}）"
            )
    return status


def verify(run: Path) -> int:
    spec_path = run / "spec.json"
    raw = spec_path.read_bytes()
    spec = read_object(raw)
    kind = spec.get("kind")
    if kind not in ("train", "collect", "eval"):
        raise ValueError(f"{spec_path} 的 kind 应为 train、collect 或 eval")
    for field in ("component", "id"):
        validate_name(spec.get(field), f"{spec_path} 的 {field}")
    if not isinstance(spec.get("settings"), dict):
        raise ValueError(f"{spec_path} 的 settings 应为 JSON 对象")
    if kind == "eval":
        training_run = spec.get("training_run")
        if not isinstance(training_run, str) or training_run.count("/") != 1:
            raise ValueError(f"{spec_path} 为 eval，须提供格式为 '<组件>/<run-id>' 的 training_run")
        tr_component, tr_id = training_run.split("/")
        validate_name(tr_component, f"{spec_path} 的 training_run 组件名")
        validate_name(tr_id, f"{spec_path} 的 training_run run-id")

    digest = hashlib.sha256(raw).hexdigest()
    attempts = sorted(path for path in (run / "attempts").glob("*") if path.is_dir())
    if not attempts:
        raise ValueError(f"{run} 缺少尝试收据")

    active_attempts: list[str] = []
    for attempt in attempts:
        receipt_path = attempt / "receipt.json"
        try:
            receipt = read_object(receipt_path.read_bytes())
        except (OSError, ValueError) as error:
            raise ValueError(f"{receipt_path} 无法读取，{error}") from error
        status = validate_receipt(receipt, attempt.name, digest, receipt_path)
        if status in ACTIVE_STATUSES:
            active_attempts.append(attempt.name)

    if len(active_attempts) > 1:
        raise ValueError(f"{run} 同时存在多个活跃尝试: {', '.join(active_attempts)}")
    return len(attempts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    try:
        count = verify(args.run_dir)
    except (OSError, ValueError) as error:
        print(f"验收失败，{error}", file=sys.stderr)
        return 1
    print(f"通过，{count} 份收据与规格一致（仅结构与契约校验）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
