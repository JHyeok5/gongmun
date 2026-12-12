# -*- coding: utf-8 -*-
"""끝내기 전 점검 — Claude Code·Cowork 의 Stop 훅 (3.1 · 현장 사용 보고 「단계를 건너뛴다」).

산출물(공문·붙임)을 고친 뒤 검사를 안 돌리고 대화를 끝내려 하면 **한 번** 멈춰 세운다.

    python3 stophook.py < 훅 입력(JSON)

★ 왜 — 게이트는 코드가 판정하지만, 게이트를 **부르는 것**은 모델의 몫이었다. 산출물을 고치고 검사·게이트 없이
  「됐습니다」로 끝내는 일이 있었다(단계 건너뛰기). 이 훅은 끝나는 자리에서 그것 하나만 본다.
★ 막는 조건 — 작업 폴더 안에서, 최근 3시간 안에 산출물이 바뀐 미결재 과업이 있고, 그 산출물을 `3-검사.txt` 가
  지금 지문으로 보지 않았다(검사를 안 돌렸거나 검사 뒤에 바뀜).
★ 절대 일을 망치지 않는다 — 이미 한 번 멈춰 세운 뒤(`stop_hook_active`)·작업 폴더가 아님·오류·시간 초과면 조용히 통과한다.
  출력은 JSON 하나(`{"decision": "block", "reason": …}`)이고 늘 exit 0 이다.
"""
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOW = 3 * 3600                 # 최근 이만큼 안에 바뀐 산출물만 본다 — 며칠 전 하다 만 과업으로 잔소리하지 않는다
BUDGET = 8.0                      # 이보다 오래 걸리면 그만두고 통과
MAX_TASKS = 3


def _read_input():
    try:
        raw = sys.stdin.buffer.read() if hasattr(sys.stdin, "buffer") else sys.stdin.read()
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        return json.loads(raw) if raw.strip() else {}
    except Exception:             # noqa: BLE001
        return {}


def _outputs(task, filing):
    c = filing.count_docs(task)
    fs = [os.path.join(task, f) for f in c["공문"]]
    fs += [os.path.join(task, filing.ATTACH, f) for f in c["붙임"] if f.lower().endswith((".hwpx", ".pdf", ".xlsx"))]
    return [f for f in fs if os.path.isfile(f)]


def check(cwd, now=None, budget=BUDGET):
    """막을 과업 → [(과업 상대 경로, 까닭)…]. 작업 폴더가 아니면 빈 목록."""
    t0 = time.time()
    now = now or time.time()
    sys.path.insert(0, HERE)
    import filing
    import baton
    root = filing.find_root(cwd or ".")
    if not root or not filing.is_root(root):
        return []
    hits = []
    for task, lab in filing.walk_tasks(root, only_approvable=True):
        if time.time() - t0 > budget:
            break
        if (lab or {}).get("state") == "기결재" or not os.path.isdir(os.path.join(task, baton.WORK)):
            continue
        outs = _outputs(task, filing)
        if not outs:
            continue
        newest = max(os.path.getmtime(f) for f in outs)
        if now - newest > WINDOW:
            continue
        rel = os.path.relpath(task, root).replace(os.sep, "/")
        ck = baton.path(task, "3-검사.txt")
        if not os.path.isfile(ck):
            hits.append((rel, "산출물이 있는데 ③ 검사를 안 돌렸다"))
        else:
            import proof
            try:
                fp = bool(proof.FP_RE.search(io.open(ck, encoding="utf-8", errors="replace").read()))
            except Exception:     # noqa: BLE001
                fp = False
            if fp:                # 지문이 있으면 게이트와 같은 판정 — 안 본 산출물 · 검사 뒤에 바뀐 산출물
                try:
                    bad, _w = filing._cover(task, "3-검사.txt", "검사", "check <과업>")
                except Exception:  # noqa: BLE001
                    bad = []
                if bad:
                    hits.append((rel, bad[0]))
            elif newest > os.path.getmtime(ck) + 1:
                hits.append((rel, "③ 검사 뒤에 산출물이 바뀌었다"))
        if len(hits) >= MAX_TASKS:
            break
    return hits


def main():
    data = _read_input()
    if data.get("stop_hook_active"):
        return 0
    try:
        hits = check(data.get("cwd") or os.getcwd())
    except Exception:             # noqa: BLE001
        return 0
    if not hits:
        return 0
    cli = os.path.join(HERE, "cli.py")
    lines = ["산출물을 고친 뒤 검사·게이트를 돌리지 않았다 — 끝내기 전에 (gongmun · 3.1):"]
    for rel, why in hits:
        q = rel.split("/")[-1][:40]
        lines.append("- %s — %s" % (rel, why))
        lines.append('  python3 "%s" check "%s"  →  python3 "%s" gate "%s"' % (cli, q, cli, q))
    lines.append("게이트 영수증 한 줄(❌ 건수 그대로)을 사용자에게 보이고 끝낸다. 사용자가 검사를 미루라고 했으면 그 말을 전하고 끝낸다.")
    sys.stdout.write(json.dumps({"decision": "block", "reason": "\n".join(lines)}, ensure_ascii=True))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:             # noqa: BLE001
        sys.exit(0)
