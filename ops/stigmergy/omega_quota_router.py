#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
from datetime import datetime, timezone

DEFAULT_LADDER = [
    "opencode/deepseek-v4.1-flash-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "ollama/qwen2.5-coder:7b-16k",
]

FORBIDDEN_PREFIXES = (".env", "/var/lib/omega/worm", "id_rsa", "id_ed25519")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_routing_env(env_path: pathlib.Path) -> dict:
    cfg = {
        "ladder": list(DEFAULT_LADDER),
        "cooldown_429_s": 3600,
        "cooldown_quota_s": 43200,
        "max_depth": 2,
        "max_open_wip": 8,
        "timeout_s": 120,
    }
    if not env_path.exists():
        return cfg
    raw = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        raw[k.strip()] = v.strip().strip('"').strip("'")
    ladder = []
    for key in ("OMEGA_PRIMARY_MODELS", "OMEGA_OFFLINE_FALLBACK"):
        if raw.get(key):
            for tok in raw[key].replace(",", " ").split():
                if tok and tok not in ladder:
                    ladder.append(tok)
    if ladder:
        cfg["ladder"] = ladder
    for k_src, k_dst in [
        ("OMEGA_MODEL_TIMEOUT_S", "timeout_s"),
        ("OMEGA_COOLDOWN_429_S", "cooldown_429_s"),
        ("OMEGA_COOLDOWN_QUOTA_S", "cooldown_quota_s"),
        ("OMEGA_MAX_DEPTH", "max_depth"),
        ("OMEGA_MAX_OPEN_WIP", "max_open_wip"),
    ]:
        if raw.get(k_src, "").isdigit():
            cfg[k_dst] = int(raw[k_src])
    return cfg


def worm_ok() -> bool:
    worm = pathlib.Path("/var/lib/omega/worm")
    if not worm.exists():
        return False
    for p in worm.rglob("*"):
        if p.is_file() and (p.stat().st_mode & 0o777) != 0o444:
            return False
    return True


def has_cycle(tasks_by_id: dict, task_id: str) -> bool:
    seen = set()
    cur = task_id
    while cur in tasks_by_id:
        if cur in seen:
            return True
        seen.add(cur)
        cur = tasks_by_id[cur].get("parent_id") or ""
    return False


def compute_dedup_hash(target_paths: list, verify_cmd: str) -> str:
    payload = json.dumps({"paths": sorted(target_paths), "verify": verify_cmd}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser(description="Bounded quota-fallback task router for Omega Manifold")
    ap.add_argument("--repo", default="/home/dante/Documents/OmegaManifold_Local")
    ap.add_argument("--backlog", default="/home/dante/Documents/OmegaManifold_Local/ops/stigmergy/backlog.jsonl")
    ap.add_argument("--routing-env", default="/home/dante/Documents/OmegaManifold_Local/ops/stigmergy/candidates/opencode_routing.env")
    ap.add_argument("--state-dir", default=os.path.expanduser("~/.local/state/omega"))
    ap.add_argument("--task-id", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not worm_ok():
        print("WORM_BAD", file=sys.stderr)
        return 1

    state_dir = pathlib.Path(args.state_dir)
    receipts_dir = state_dir / "receipts"
    receipts_dir.mkdir(parents=True, exist_ok=True)
    quota_file = state_dir / "model_quota_state.json"

    cfg = load_routing_env(pathlib.Path(args.routing_env))
    quota_state = {"models": {}}
    if quota_file.exists():
        quota_state = json.loads(quota_file.read_text(encoding="utf-8"))

    backlog_path = pathlib.Path(args.backlog)
    if not backlog_path.exists():
        print("BACKLOG_MISSING", file=sys.stderr)
        return 2

    tasks = [json.loads(line) for line in backlog_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    tasks_by_id = {t["id"]: t for t in tasks if "id" in t}
    done_hashes = {
        t.get("dedup_hash")
        for t in tasks
        if t.get("status") in ("DONE_VERIFIED", "RUNNING") and t.get("dedup_hash")
    }

    selected = None
    for t in tasks:
        if args.task_id and t.get("id") != args.task_id:
            continue
        if t.get("status") != "QUEUED":
            continue
        if int(t.get("depth", 1)) > cfg["max_depth"]:
            continue
        if int(t.get("attempts", 0)) >= int(t.get("max_attempts", 2)):
            continue
        if has_cycle(tasks_by_id, t["id"]):
            continue
        dh = t.get("dedup_hash") or compute_dedup_hash(t.get("target_paths", []), t.get("verify_cmd", ""))
        if not args.task_id and dh in done_hashes:
            continue
        selected = t
        break

    if not selected:
        print("NO_ELIGIBLE_TASK")
        return 0

    for rel in selected.get("target_paths", []):
        if any(rel.startswith(p) or f"/{p}" in rel for p in FORBIDDEN_PREFIXES):
            print(f"FORBIDDEN_TARGET:{rel}", file=sys.stderr)
            return 3

    now = int(time.time())
    chosen_model = None
    for m in cfg["ladder"]:
        entry = quota_state["models"].setdefault(
            m,
            {"status": "OK", "cooldown_until_epoch": 0, "consecutive_fails": 0, "pass_count": 0, "fail_count": 0, "last_error": ""},
        )
        if entry.get("cooldown_until_epoch", 0) > now:
            continue
        entry["status"] = "OK"
        chosen_model = m
        break

    if not chosen_model:
        receipt = {
            "timestamp_utc": utc_now_iso(),
            "task_id": selected["id"],
            "status": "BLOCKED_QUOTA",
            "bd4_state": "NEITHER",
            "worm": "0444_OK" if worm_ok() else "WORM_BAD",
        }
        (receipts_dir / f"{selected['id']}_blocked_quota.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt))
        return 0

    if args.dry_run:
        plan = {
            "timestamp_utc": utc_now_iso(),
            "task_id": selected["id"],
            "coord_hex": selected.get("coord_hex"),
            "chosen_model": chosen_model,
            "target_paths": selected.get("target_paths", []),
            "verify_cmd": selected.get("verify_cmd", ""),
            "dry_run": True,
        }
        print(json.dumps(plan))
        return 0

    repo = pathlib.Path(args.repo)
    branch = f"omega/fix/{selected['id'].lower()}"
    wt = pathlib.Path(f"/tmp/omega-wt-{selected['id'].lower()}")
    subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-B", branch, str(wt), "HEAD"], check=True)

    task_script = repo / "ops/stigmergy/opencode_task.sh"
    prompt = (
        f"Task {selected['id']} (coord={selected.get('coord_hex')}): scoped edit only on "
        f"{', '.join(selected.get('target_paths', []))}. Verify with: {selected.get('verify_cmd', '')}"
    )

    rc = 1
    used_model = chosen_model
    for m in cfg["ladder"]:
        m_state = quota_state["models"].setdefault(
            m,
            {"status": "OK", "cooldown_until_epoch": 0, "consecutive_fails": 0, "pass_count": 0, "fail_count": 0, "last_error": ""},
        )
        if m_state.get("cooldown_until_epoch", 0) > int(time.time()):
            continue
        used_model = m
        proc = subprocess.run(
            [str(task_script), prompt, f"router_{selected['id'].lower()}", m, str(cfg["timeout_s"])],
            cwd=str(wt),
            capture_output=True,
            text=True,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode == 0 and "429" not in out and "quota" not in out.lower():
            m_state["status"] = "OK"
            m_state["consecutive_fails"] = 0
            m_state["pass_count"] = int(m_state.get("pass_count", 0)) + 1
            rc = 0
            break
        m_state["consecutive_fails"] = int(m_state.get("consecutive_fails", 0)) + 1
        m_state["fail_count"] = int(m_state.get("fail_count", 0)) + 1
        m_state["last_error"] = out[-240:].strip()
        if "429" in out or "rate" in out.lower():
            m_state["status"] = "COOLDOWN_429"
            m_state["cooldown_until_epoch"] = int(time.time()) + cfg["cooldown_429_s"]
        elif "quota" in out.lower() or "exceeded" in out.lower():
            m_state["status"] = "COOLDOWN_QUOTA"
            m_state["cooldown_until_epoch"] = int(time.time()) + cfg["cooldown_quota_s"]
        else:
            m_state["status"] = "ERROR"

    verify_rc = 1
    if rc == 0 and selected.get("verify_cmd"):
        vproc = subprocess.run(["bash", "-lc", selected["verify_cmd"]], cwd=str(wt), capture_output=True, text=True)
        verify_rc = vproc.returncode

    final_worm = worm_ok()
    status = "DONE_VERIFIED" if (rc == 0 and verify_rc == 0 and final_worm) else "QUARANTINED"
    bd4_state = "TRUE" if status == "DONE_VERIFIED" else "NEITHER"

    receipt = {
        "timestamp_utc": utc_now_iso(),
        "task_id": selected["id"],
        "coord_hex": selected.get("coord_hex"),
        "branch": branch,
        "model": used_model,
        "task_rc": rc,
        "verify_rc": verify_rc,
        "status": status,
        "bd4_state": bd4_state,
        "worm": "0444_OK" if final_worm else "WORM_BAD",
    }
    receipt_file = receipts_dir / f"{selected['id']}_{status.lower()}.json"
    receipt_file.write_text(json.dumps(receipt, indent=2) + "\n")
    quota_file.write_text(json.dumps(quota_state, indent=2) + "\n")

    subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(json.dumps(receipt))
    return 0 if status == "DONE_VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
