#!/usr/bin/env python
"""保存仓维护内核：盯 CI、诊断衰减、已知类自动修，未知类开票待拍板。

零第三方依赖，仅用 GITHUB_TOKEN（Actions 默认令牌）。
诊断口径（已坐实的衰减类）：
- runner-pin:   setup-python 报 "was not found for Ubuntu <ver>"（运行镜像升级淘汰旧 Python）
- abi-numpy:    "numpy.dtype size changed"（老轮子与 numpy 2.x 二进制不兼容）
- lint-config:  flake8 "Error code '#' supplied to 'ignore'"（配置行内注释被新版拒绝）
- hf-redirect:  requests "MissingSchema: Invalid URL '/api/resolve-cache/..."
                （老 transformers 跟不上 Hugging Face 新跳转格式）
已知类附带建议修法；runner-pin 类由工作流自动开修复 PR，其余开票待拍板。
"""

import json
import os
import sys
import urllib.request
from typing import List

REPO = "tanbopiao/wenxin"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = f"https://api.github.com/repos/{REPO}"


def api(path: str) -> dict:
    req = urllib.request.Request(
        f"{API}{path}",
        headers={
            "Authorization": f"token {TOKEN}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def job_logs(job_id: int) -> str:
    req = urllib.request.Request(
        f"{API}/actions/jobs/{job_id}/logs",
        headers={
            "Authorization": f"token {TOKEN}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read().decode("utf-8", "replace")
    except Exception:
        return ""


def classify(log_text: str) -> List[str]:
    classes = []
    if "was not found for Ubuntu" in log_text:
        classes.append("runner-pin")
    if "numpy.dtype size changed" in log_text:
        classes.append("abi-numpy")
    if "Error code '#' supplied to 'ignore'" in log_text:
        classes.append("lint-config")
    if "MissingSchema: Invalid URL '/api/resolve-cache/" in log_text:
        classes.append("hf-redirect")
    return classes


def main() -> int:
    try:
        runs = api("/actions/runs?per_page=5").get("workflow_runs", [])
    except Exception as exc:  # noqa: BLE001 - 凭据缺失或网络故障时降级报告，不裸崩
        print(json.dumps({"status": "unavailable", "detail": f"{type(exc).__name__}"}))
        return 0
    latest = next((r for r in runs if r["name"] == "CI" and r["head_branch"] == "main"), None)
    if not latest:
        print(json.dumps({"status": "no-run-found"}))
        return 0
    if latest["conclusion"] == "success":
        print(json.dumps({"status": "green", "run": latest["id"]}))
        return 0

    jobs = api(f"/actions/runs/{latest['id']}/jobs").get("jobs", [])
    diagnoses = []
    for job in jobs:
        if job["conclusion"] not in ("failure", "cancelled"):
            continue
        classes = classify(job_logs(job["id"])[:200000])
        diagnoses.append(
            {
                "job": job["name"],
                "conclusion": job["conclusion"],
                "classes": classes or ["unknown"],
            }
        )

    summary = {
        "status": "failed",
        "run": latest["id"],
        "url": latest["html_url"],
        "diagnoses": diagnoses,
        "known": all(d["classes"] != ["unknown"] for d in diagnoses) if diagnoses else False,
        "runner_pin_fix": any("runner-pin" in d["classes"] for d in diagnoses),
    }
    out = os.environ.get("MAINTENANCE_SUMMARY", "")
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
