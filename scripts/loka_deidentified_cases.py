#!/usr/bin/env python3
"""
LOKA: find Deidentified Referrals report folder, search existing cases, link Jira requirements,
create net-new BDD cases for LOKA-725 / LOKA-629 when gaps exist.

Reads AIO_TOKEN from environment (non-empty) or from repo-root .env (AIO_TOKEN=...).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE = "https://tcms.aiojiraapps.com/aio-tcms/api/v1/project/LOKA"

JIRA_LOKA_629 = "63636"  # LOKA-629
JIRA_LOKA_725 = "64703"  # LOKA-725


def load_token() -> str:
    t = (os.environ.get("AIO_TOKEN") or "").strip()
    if t:
        return t
    env_path = REPO_ROOT / ".env"
    if env_path.is_file():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("AIO_TOKEN="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    print(
        "Missing AIO_TOKEN. Add it to aio-tests-cursor-skills/.env (see .env.example). "
        "Do not commit .env.",
        file=sys.stderr,
    )
    sys.exit(2)


def curl_json(method: str, path: str, data: dict | None = None) -> Any:
    token = load_token()
    url = BASE + path
    cmd = [
        "curl",
        "-sS",
        "-X",
        method,
        url,
        "-H",
        f"Authorization: AioAuth {token}",
        "-H",
        "Content-Type: application/json",
    ]
    if data is not None:
        cmd.extend(["-d", json.dumps(data)])
    out = subprocess.check_output(cmd)
    if not out:
        return None
    text = out.decode()
    if text.startswith("Resource Not Found") or text.startswith("Cannot"):
        raise RuntimeError(text[:500])
    return json.loads(text)


def walk_folders(nodes: list, trail: tuple[str, ...] = ()) -> list[tuple[int, str, str]]:
    rows: list[tuple[int, str, str]] = []
    for n in nodes:
        name = n.get("name") or ""
        tid = int(n["ID"])
        full = "/".join(trail + (name,)) if trail else name
        rows.append((tid, name, full))
        children = n.get("children") or []
        rows.extend(walk_folders(children, trail + (name,)))
    return rows


def pick_folder(rows: list[tuple[int, str, str]]) -> tuple[int, str]:
    """Prefer folder whose name matches Deidentified referrals report."""
    best: tuple[int, str] | None = None
    for tid, name, full in rows:
        low = name.lower()
        if "deidentified" in low and "referral" in low:
            if "report" in low or "referrals" in low:
                return tid, full
            best = best or (tid, full)
    if best:
        return best
    for tid, name, full in rows:
        if "deidentified" in name.lower():
            return tid, full
    raise SystemExit("No folder found matching Deidentified / referrals. Check LOKA folder tree.")


def search_cases(query: str, max_results: int = 50) -> list[dict]:
    r = curl_json(
        "POST",
        "/testcase/search",
        {"queryString": query, "maxResults": max_results},
    )
    return r.get("items") or []


def merge_jira(existing: list[str] | None, add: list[str]) -> list[str]:
    merged = list(existing or [])
    for a in add:
        if a not in merged:
            merged.append(a)
    return merged


def link_case(case_id: int, key: str, title: str, jira_ids: list[str]) -> None:
    detail = curl_json("GET", f"/testcase/{key}/detail")
    current = detail.get("jiraRequirementIDs") or []
    new_ids = merge_jira(current, jira_ids)
    if new_ids == current:
        print(f"  Link skip (already linked) {key}: {title[:60]}")
        return
    st = detail.get("status") or {}
    payload = {
        "ID": case_id,
        "title": detail.get("title") or title,
        "statusID": st.get("ID") or 1,
        "folder": detail.get("folder"),
        "scriptType": detail.get("scriptType") or {"ID": 2},
        "jiraRequirementIDs": new_ids,
        "steps": detail.get("steps") or [],
    }
    curl_json("PUT", f"/testcase/{case_id}/detail", payload)
    added = [x for x in jira_ids if x not in current]
    print(f"  Linked Jira → {key}: + {added}")


def create_bdd(
    folder_id: int,
    title: str,
    steps: list[tuple[str, str]],
    jira_ids: list[str],
) -> dict:
    meta = curl_json(
        "POST",
        "/testcase",
        {
            "title": title,
            "statusID": 1,
            "folderID": folder_id,
            "scriptType": {"ID": 2},
        },
    )
    cid = meta["ID"]
    key = meta["key"]
    payload = {
        "ID": cid,
        "title": title,
        "statusID": 1,
        "folder": {"ID": folder_id},
        "scriptType": {"ID": 2},
        "jiraRequirementIDs": jira_ids,
        "steps": [{"stepType": t, "bddStep": s} for t, s in steps],
    }
    out = curl_json("PUT", f"/testcase/{cid}/detail", payload)
    print(f"  Created {out.get('key')}: {title}")
    return out


def has_pattern(titles: list[str], need: list[str]) -> bool:
    """True if any single title contains every substring in need (case-insensitive)."""
    needed = [n.lower() for n in need]
    for title in titles:
        tl = title.lower()
        if all(n in tl for n in needed):
            return True
    return False


def main() -> None:
    raw = curl_json("GET", "/testcase/folder", None)
    rows = walk_folders(raw)
    fid, fpath = pick_folder(rows)
    print(f"Using folder ID={fid} path={fpath!r}")

    # Collect existing titles (dedupe keys)
    seen: dict[str, dict] = {}
    for q in ("Deidentified", "referrals", "Metabase", "recruitment analytics"):
        for item in search_cases(q):
            k = item.get("key")
            if k:
                seen[k] = item

    titles = [v.get("title") or "" for v in seen.values()]
    print(f"Search aggregation: {len(seen)} distinct case keys")

    # Link Jira on relevant existing cases (avoid unrelated titles)
    for item in seen.values():
        title_raw = item.get("title") or ""
        t = title_raw.lower()
        if "deidentified" not in t and "referral" not in t:
            continue
        key = item.get("key")
        cid = item.get("ID")
        if not key or not cid:
            continue
        folder = item.get("folder") or {}
        folder_id = folder.get("ID")
        if folder_id != fid and not ("deidentified" in t and "referral" in t):
            continue
        add: list[str] = []
        if any(x in t for x in ("recruitment", "analytics", "export", "dropdown")):
            add.append(JIRA_LOKA_725)
        if any(x in t for x in ("sponsor", "portal")):
            add.append(JIRA_LOKA_629)
        if not add:
            add = [JIRA_LOKA_629, JIRA_LOKA_725]
        try:
            link_case(int(cid), key, title_raw, add)
        except Exception as e:
            print(f"  Link failed {key}: {e}", file=sys.stderr)

    # Gap detection for net-new (UI-focused, non-duplicative)
    need_725 = not (
        has_pattern(titles, ["recruitment", "deidentified"])
        or has_pattern(titles, ["LOKA-725", "deidentified"])
        or has_pattern(titles, ["analytics", "deidentified"])
    )
    need_629 = not (
        has_pattern(titles, ["sponsor", "deidentified"])
        or has_pattern(titles, ["LOKA-629", "deidentified"])
        or has_pattern(titles, ["portal", "deidentified", "referral"])
    )

    if need_725:
        create_bdd(
            fid,
            "LOKA-725 — Recruitment analytics: Deidentified Referrals export (Go, not Metabase)",
            [
                (
                    "BDD_GIVEN",
                    "a sponsor user is logged in with access to Study Recruitment Analytics v2 for a study that lists Deidentified Referrals in Export reports",
                ),
                (
                    "BDD_WHEN",
                    "the user opens Export reports and runs Deidentified Referrals to download",
                ),
                (
                    "BDD_THEN",
                    "the download completes successfully and the file opens",
                ),
                (
                    "BDD_AND",
                    "DevTools Network shows the file is not served via the deprecated Metabase export path (team checklist)",
                ),
            ],
            [JIRA_LOKA_725],
        )
    else:
        print("  Skip create LOKA-725 case (matching title found)")

    if need_629:
        create_bdd(
            fid,
            "LOKA-629 — Sponsor portal: Deidentified Referrals export — baseline layout and actual age",
            [
                (
                    "BDD_GIVEN",
                    "a sponsor user can export Deidentified Referrals from the sponsor portal and QA has a baseline file plus known participants with expected actual age",
                ),
                (
                    "BDD_WHEN",
                    "the user downloads the Deidentified Referrals report",
                ),
                (
                    "BDD_THEN",
                    "column headers and sheet structure match the approved baseline for that study",
                ),
                (
                    "BDD_AND",
                    "the age field for a known participant matches actual age per LOKA-629 (not the legacy calculated approach)",
                ),
            ],
            [JIRA_LOKA_629],
        )
    else:
        print("  Skip create LOKA-629 case (matching title found)")

    print("Done.")


if __name__ == "__main__":
    main()
