#!/usr/bin/env python3
"""验收一个 run 的落盘规格与尝试收据。"""

import argparse
import hashlib
import json
import sys
from pathlib import Path


def read_object(raw: bytes) -> dict:
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("应为 JSON 对象")
    return value


def verify(run: Path) -> int:
    spec_path = run / "spec.json"
    raw = spec_path.read_bytes()
    spec = read_object(raw)
    if spec.get("kind") not in ("train", "collect", "eval"):
        raise ValueError(f"{spec_path} 的 kind 应为 train、collect 或 eval")
    for field in ("component", "id"):
        value = spec.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{spec_path} 缺少有效的 {field}")
    if not isinstance(spec.get("settings"), dict):
        raise ValueError(f"{spec_path} 的 settings 应为 JSON 对象")

    digest = hashlib.sha256(raw).hexdigest()
    attempts = sorted(path for path in (run / "attempts").glob("*") if path.is_dir())
    if not attempts:
        raise ValueError(f"{run} 缺少尝试收据")
    for attempt in attempts:
        receipt_path = attempt / "receipt.json"
        try:
            receipt = read_object(receipt_path.read_bytes())
        except (OSError, ValueError) as error:
            raise ValueError(f"{receipt_path} 无法读取，{error}") from error
        if receipt.get("attempt_id") != attempt.name:
            raise ValueError(f"{receipt_path} 的 attempt_id 与目录名不符")
        if receipt.get("spec_sha256") != digest:
            raise ValueError(f"{receipt_path} 的 spec_sha256 与规格文件不符")
        if receipt.get("status") not in ("submitted", "running", "completed", "failed", "cancelled"):
            raise ValueError(f"{receipt_path} 的 status 无效")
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
    print(f"通过，{count} 份收据与规格一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
