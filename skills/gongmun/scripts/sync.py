# -*- coding: utf-8 -*-
"""연동 대조 — 「한 값을 고쳤는데 따라와야 할 파일이 안 따라왔는가」를 본다.

    python3 "${SKILL_DIR}/scripts/cli.py" sync <과업 질의>

★ 왜 있는가 — 2026-08-29 실측. 사업비를 한 번 고쳤더니 같은 과업 안에서
  `2-판단.md` 는 지정 45,800/자율 104,200, `5-대조.md` 와 hwpx 는 43,610/106,390,
  사업 상태판은 그보다 더 옛날 값이었다. 셋 다 「최신」이라고 적혀 있었다.
  대장 셋(폴더·마일스톤·결재 목록)은 `milestone` 이 맞대지만 **값**은 아무도 안 봤다.

★ 값(금액·수치)만 본다. **이름**(같은 금액 행의 비목·세목)은 `verify` 의 ⓓ 가 공문 ↔ 붙임 예산표로 맞댄다
  (2026-11-09 — 「전문가활용비」 ↔ 「멘토수당」처럼 금액이 같고 이름만 다른 것은 여기서 안 보였다).

★ 고치지 않는다. 어긋난 자리만 짚는다.
  같은 날 `verify` 가 배턴을 자동 재작성해 사람이 쓴 본문 120줄을 지웠다.
  어느 쪽이 정본인지는 코드가 모른다 — 사람이 판단할 일이다.

## 두 모드

**① 선언 모드** — `_작업/0-공간.md` 에 `## 연동` 절이 있으면 그 표대로 잰다.

    ## 연동
    | 값 이름 | 지금 값 | 구본 값 | 대상 |
    |---|---|---|---|
    | 사업비 총액 | 185,000,000 | | |
    | 지정 프로그램 소계 | 43,610 | 45,800 | 계획서 · 2-판단 · 5-대조 |
    | 자율 프로그램 소계 | 106,390 | 104,200 | 계획서 · 2-판단 · 5-대조 |

    - **지금 값** — 대상 파일 몇 곳에 있는지 센다. **어디에도 없으면 ❌**
      (선언이 낡았거나 값이 지워졌다). 일부에만 있는 것은 정상일 수 있다 —
      공문에는 총액만 있고 세부는 계획서에만 있는 것이 보통이다.
    - **구본 값** — **어디에 남아 있어도 ⚠**. 좁히지 않고 전 대상을 본다.
      비워도 된다. 여러 개면 `·` 로 나눈다(쉼표는 값 안에 있으므로 구분자로 못 쓴다).
    - **대상** — 파일 이름의 일부를 `·` 로 나눠 적는다. 비우면 전 대상.

    배턴에 「구본 45,800 → 정본 43,610」 같은 **대조표를 남기는 것은 정상**이다.
    그것까지 구본 잔존으로 잡히면 신호가 죽으므로, 그 구간을 감싸 둔다:

        <!-- sync:ignore -->
        | 구본 | 정본 |
        | 45,800 | 43,610 |
        <!-- /sync:ignore -->

**② 탐색 모드** — 선언이 없으면 재지 않는다. 대신 **무엇을 선언하면 좋을지**
   후보를 뽑아 보여준다 — 둘 이상 파일에 걸쳐 나오는 큰 금액이 후보다.
   값의 뜻은 코드가 모르므로, 표를 채우는 것은 사람이 한다.

## 어디를 대조하나 — 세 층위

    결재 건  공문 *.hwpx · 붙임문서/*.hwpx · _작업/1-원고.md · 2-판단.md · 5-대조.md
    시트     _작업/_시트/*.csv — 구글 시트를 커넥터로 읽어 뜬 스냅숏 (⓪ §6-7 · 2026-11-08)
    사업     ../00_*.md (상태판) — 과업의 두 단계 위까지 훑는다
    세트     _마일스톤_*.xlsx 는 `milestone` 소관 — 여기서는 건드리지 않는다

`## 연동` 절에 `- 경로` 줄을 두면 대상을 더 넣을 수 있다(과업 기준 상대경로).
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import io
import os
import re
import sys
import zipfile

import verify

_NUM = re.compile(r'\d{1,3}(?:,\d{3})+')      # 43,610 · 185,000,000
SNAP = "_시트"                                 # 구글 시트 스냅숏 자리 — `_작업/_시트/`
_MIN_HIT = 2                                   # 탐색 모드 — 몇 개 파일에 걸쳐야 후보인가

# ★ 「이 값은 설명하려고 적은 것이지 쓰고 있는 값이 아니다」를 표시하는 자리.
#   배턴에는 「구본 45,800 → 정본 43,610」 같은 대조표를 남기는 것이 정상인데,
#   그것까지 구본 잔존으로 잡으면 신호가 죽는다 (2026-08-29 실측 — 6건 중 4건이 그랬다).
_IGNORE = re.compile(r'<!--\s*sync:ignore\s*-->.*?<!--\s*/\s*sync:ignore\s*-->',
                     re.S | re.I)


def _text(path):
    """마크다운은 그대로, hwpx 는 문단 텍스트로, xlsx 는 공유문자열로 읽는다."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".hwpx":
        try:
            return "\n".join(verify.doc_lines(path))
        except Exception:
            return ""
    if ext in (".xlsx", ".xlsm"):
        try:
            s = zipfile.ZipFile(path).read("xl/sharedStrings.xml").decode("utf-8", "ignore")
            return re.sub(r'<[^>]+>', " ", s)
        except Exception:
            return ""
    try:
        with io.open(path, encoding="utf-8", errors="ignore") as f:
            return _IGNORE.sub(" ", f.read())      # 대조·기록 목적의 옛 값은 뺀다
    except Exception:
        return ""


def _norm(v):
    """비교용 정규화 — 쉼표·공백·「원」을 털어 숫자만 남긴다."""
    return re.sub(r'[^\d]', '', v or "")


def _has(text, v):
    """값 v 가 본문에 있는가 — 쉼표 표기 그대로도, 숫자만으로도 찾는다."""
    v = (v or "").strip()
    if not v:
        return False
    if v in text:
        return True
    n = _norm(v)
    return bool(n) and n in re.sub(r'[,\s　]', '', text)


def _targets(task, root, extra):
    """대조할 파일 — (표시이름, 절대경로). 정본이 맨 앞이다."""
    hit = []
    for n in sorted(os.listdir(task)):
        if n.startswith("공문 ") and n.lower().endswith(".hwpx"):
            hit.append((n, os.path.join(task, n)))
    ann = os.path.join(task, "붙임문서")
    if os.path.isdir(ann):
        for n in sorted(os.listdir(ann)):
            if n.lower().endswith((".hwpx", ".xlsx")):
                hit.append(("붙임문서/" + n, os.path.join(ann, n)))
    work = os.path.join(task, "_작업")
    if os.path.isdir(work):
        for n in ("1-원고.md", "2-판단.md", "5-대조.md"):
            p = os.path.join(work, n)
            if os.path.isfile(p):
                hit.append(("_작업/" + n, p))
        # ★ 구글 시트 스냅숏 (2026-11-08) — 운영 시트(「○○사업 운영」 같은 공유 시트)는 커넥터로만
        #   읽힌다. 코드는 커넥터를 못 부르므로 AI 가 읽은 범위를 `_작업/_시트/<탭>.csv` 로 떠 두면
        #   여기서 같은 값 대조에 넣는다. 첫 줄 `# 출처: <시트>!<범위> · 읽은 시각: …` 을 지킨다 (⓪ §6-7).
        snap = os.path.join(work, SNAP)
        if os.path.isdir(snap):
            for n in sorted(os.listdir(snap)):
                if n.lower().endswith((".csv", ".tsv", ".md")):
                    hit.append(("_작업/%s/%s" % (SNAP, n), os.path.join(snap, n)))
    up = task
    for _ in range(2):
        up = os.path.dirname(up)
        if not up or os.path.abspath(up) == os.path.abspath(root):
            break
        try:
            names = sorted(os.listdir(up))
        except OSError:
            break
        for n in names:
            if n.startswith("00_") and n.endswith(".md"):
                hit.append((os.path.relpath(os.path.join(up, n), task), os.path.join(up, n)))
    for e in extra:
        p = os.path.normpath(os.path.join(task, e))
        if os.path.isfile(p) and all(os.path.abspath(p) != os.path.abspath(q) for _, q in hit):
            hit.append((e, p))
    return hit


def _declared(task):
    """`_작업/0-공간.md` 의 `## 연동` 절 → (행 목록, 추가 대상 목록).

    행 = (값 이름, 지금 값, [구본 값…])
    """
    p = os.path.join(task, "_작업", "0-공간.md")
    if not os.path.isfile(p):
        return [], []
    with io.open(p, encoding="utf-8", errors="ignore") as f:
        body = f.read()
    m = re.search(r'^##\s*연동\s*$(.*?)(?=^##\s|\Z)', body, re.M | re.S)
    if not m:
        return [], []
    seg = m.group(1)
    rows = []
    for ln in seg.split("\n"):
        if not ln.strip().startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        if set(cells[0]) <= set("-: ") or cells[0] in ("값 이름", "값이름", "값"):
            continue
        old = []
        if len(cells) > 2 and cells[2]:
            # 구본 값은 쉼표가 값 안에 들어가므로 「·」 로만 나눈다
            old = [x.strip() for x in cells[2].split("·") if x.strip()]
        scope = []
        if len(cells) > 3 and cells[3]:
            scope = [x.strip() for x in cells[3].split("·") if x.strip()]
        rows.append((cells[0], cells[1], old, scope))
    extra = [x.strip() for x in re.findall(r'^\s*[-*]\s*(.+)$', seg, re.M)]
    return rows, extra


def _explore(targets, out):
    """선언이 없을 때 — 무엇을 선언하면 좋을지 후보만 뽑는다."""
    seen = {}
    for name, path in targets:
        t = _text(path)
        for v in set(_NUM.findall(t)):
            if len(_norm(v)) >= 4:                       # 1,000 이상만
                seen.setdefault(v, set()).add(name)
    cand = sorted(((len(f), _norm(v), v, f) for v, f in seen.items() if len(f) >= _MIN_HIT),
                  key=lambda x: (-x[0], -len(x[1])))
    out("   `## 연동` 선언이 없다 — 재지 않고 **후보만** 보여준다.")
    out("   값의 뜻은 코드가 모른다. 아래에서 골라 `_작업/0-공간.md` 에 표로 적어 두면")
    out("   다음부터 그 값만 정확히 재고, 구본 값이 남았는지도 함께 본다.")
    out("")
    out("   | 값 | 나오는 파일 수 | 어디에 |")
    out("   |---|---:|---|")
    for n, _, v, f in cand[:15]:
        out("   | %s | %d | %s |" % (v, n, " · ".join(sorted(f))[:70]))
    if not cand:
        out("   (둘 이상 파일에 걸쳐 나오는 값이 없다)")
    out("")
    out("   적는 법 — `_작업/0-공간.md` 에")
    out("     ## 연동")
    out("     | 값 이름 | 지금 값 | 구본 값 | 대상 |")
    out("     |---|---|---|---|")
    out("     | 사업비 총액 | 185,000,000 | | |")
    out("     | 지정 프로그램 소계 | 43,610 | 45,800 | 계획서 · 2-판단 · 5-대조 |")
    out("   구본 값 칸이 핵심이다 — 값을 고칠 때 옛 값을 여기 적어 두면")
    out("   어느 문서에 그것이 남았는지 다음 `sync` 가 짚는다.")
    return 0


def run(task, root, out=print):
    task = os.path.abspath(task)
    rows, extra = _declared(task)
    targets = _targets(task, root, extra)

    out("── 연동 대조 — %s" % os.path.basename(task))
    if not targets:
        out("대조할 파일이 없다 — 공문·붙임·배턴 어느 것도 못 찾았다")
        return 2
    out("   대상 %d — %s" % (len(targets), " · ".join(n for n, _ in targets)[:110]))
    for n, p in targets:
        if ("/%s/" % SNAP) in n:
            try:
                with io.open(p, encoding="utf-8", errors="ignore") as f:
                    first = f.readline().strip()
            except OSError:
                first = ""
            out("   시트 스냅숏 %s — %s" % (n.split("/")[-1], first.lstrip("# ")[:90] or
                                        "⚠ 첫 줄에 출처·읽은 시각이 없다 — 언제 값인지 모른다"))
    out("")

    if not rows:
        return _explore(targets, out)

    texts = [(n, _text(p)) for n, p in targets]
    gone_n = stale_n = 0
    for label, now, olds, scope in rows:
        # ★ 「지금 값」은 대상을 좁힐 수 있다 — 공문에는 총액만 있고 세부는 계획서에만 있다.
        #   좁히지 않으면 「공문에 43,610 이 없다」 같은 오탐이 난다.
        pool = [(n, t) for n, t in texts
                if not scope or any(s in n for s in scope)]
        here = [n for n, t in pool if _has(t, now)]
        # ★ 구본 값은 **어디에 남아도** 위험하다 — 좁히지 않고 전부 본다.
        left = ["%s←%s" % (n, o) for o in olds for n, t in texts if _has(t, o)]

        if not here:
            mark = "❌"          # 값 자체가 어디에도 없다 — 선언이 낡았거나 값이 사라졌다
        elif left:
            mark = "⚠"
        else:
            mark = "✔"
        out("   %s %s = %s   (%d/%d 파일)" % (mark, label, now, len(here), len(pool)))
        if not here:
            gone_n += 1
            out("       어느 파일에도 없다 — 선언이 낡았는지, 값이 지워졌는지 본다")
        if left:
            stale_n += 1
            out("       구본 값 잔존 %d — %s" % (len(left), " · ".join(left)[:100]))
    out("")
    out("연동 대조 — 선언 %d건 · 값 실종 %d · 구본 잔존 %d" % (len(rows), gone_n, stale_n))
    if gone_n or stale_n:
        out("※ 고치지 않는다. 구본이면 그 문서 머리에 「구본」이라 적고, 신본이면 정본을 고친다.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__.strip()); sys.exit(2)
    sys.exit(run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.getcwd()))
