# -*- coding: utf-8 -*-
"""손질본 흡수 — 사용자가 한글에서 고친 판을 정본으로 받는다 (2026-11-08 신설 · ⓔ).

    python3 "${SKILL_DIR}/scripts/cli.py" absorb "<과업>"            # 미리보기 — 무엇을 받을지·무엇이 어긋났는지
    python3 "${SKILL_DIR}/scripts/cli.py" absorb "<과업>" --apply    # 보관·장부 기록

★ 왜 — 2026-11-08 어느 행사 과업. 사용자가 한글에서 계획안·공문·과업지시서를 고치고 파일 이름까지 바꿨다.
  그 뒤 손으로 ① 손질본 보관 ② BUILDS 다시 지정 ③ 원고 고침 ④ 옛 파일 지움을 했는데 그 사이에
  · 과업지시서 표지는 「2026년 2차 ○○」, 본문 과업명은 옛 표기 「2026년 ○○ 2차」로 남았고
  · 공문 붙임에서 뺀 과업지시서가 `붙임문서/` 에 남았고
  · 붙임이 1건으로 줄었는데 「1.」 번호가 남았다.
  이 명령은 그 묶음을 한 번에 보이고, 받은 판을 **지문과 함께 장부에** 남겨 게이트가 「빌드 밖 산출물」로
  막지 않게 한다. **문서 내용은 고치지 않는다** — 어긋난 표기는 목록으로 보이고 사용자 승인 뒤 엔진으로 고친다.
"""
import _enc  # 한글 인코딩 고정
import datetime
import os
import re
import shutil
import subprocess

import proof


def hwp_running():
    """한글이 켜져 있나 — 윈도우만 안다. (True/False/None=모름)"""
    if os.name != "nt":
        return None
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Hwp.exe", "/NH"], capture_output=True,
                           text=True, encoding="cp949", errors="replace", timeout=15, env=_enc.env())
        return "hwp.exe" in (r.stdout or "").lower()
    except Exception:
        return None


def _log_rows(task):
    import placed
    p = os.path.join(task, "_작업", placed.LOG)
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        txt = f.read()
    return [(m.group(2).strip().replace("\\", "/"), m.group(4)) for m in placed.ROW.finditer(txt)]


def _toks(s):
    s = re.sub(r"\.hwpx?$", "", os.path.basename(s or ""))
    s = re.sub(r"^\d{6}(까지)?_", "", s)
    return set(t for t in re.split(r"[\s_「」『』()\[\]·,.\-]+", s) if len(t) >= 2)


def _sim(a, b):
    A, B = _toks(a), _toks(b)
    return len(A & B) / float(len(A | B) or 1)


def candidates(task):
    """[(상대 경로, 상태, 옛 이름)] — 상태: 「로그와 다름」 · 「로그에 없음」."""
    rows = _log_rows(task)
    logged = {n: sh for n, sh in rows}
    gone = [n for n in logged if not os.path.isfile(os.path.join(task, n))]
    out = []
    for r in proof.finals(task):
        p = os.path.join(task, r)
        sh = proof.sha16(p)
        if proof.absorbed(task, r, sh):
            continue
        if r in logged:
            if logged[r] != sh:
                out.append((r, "로그와 다름", None))
        else:
            best = max(gone, key=lambda g: _sim(g, r)) if gone else None
            out.append((r, "로그에 없음", best if best and _sim(best, r) >= 0.4 else None))
    return out


# ── 표기 맞대기 ─────────────────────────────────────────────────────
def _lines(p):
    import verify
    try:
        return verify.doc_lines(p)
    except Exception:
        return []


# ★ 2026-11-09 — 「1. 관련」의 앞 문서 인용은 **그 문서의 제목 그대로**가 맞다(옛 표기라도). 표기 맞대기에서 뺀다
_CITE = re.compile(r"(^\s*\d+\.\s*관련|[가-힣A-Za-z]+-\d{2,6}\s*\(\s*\d{4}\s*\.)")


def quoted_variants(paths):
    """「…」 안 이름이 낱말은 같은데 차례·띄어쓰기가 다른 것 — [(표기들, 어디)]. 문서번호 인용 줄은 뺀다."""
    seen = {}
    for p in paths:
        for i, l in enumerate(_lines(p)):
            if _CITE.search(l):
                continue                                   # 「1. 관련: ○○과-2210(2026. 9. 1.) 「…」」 — 인용 원제목
            for m in re.finditer(r"「([^」]{3,60})」", l):
                q = m.group(1).strip()
                key = tuple(sorted(t for t in re.split(r"\s+", q) if t))
                seen.setdefault(key, {}).setdefault(q, []).append("%s %d줄" % (os.path.basename(p)[:24], i + 1))
    out = []
    for key, forms in seen.items():
        if len(forms) > 1:
            out.append((sorted(forms), "; ".join("「%s」 %s" % (f, ", ".join(w[:2])) for f, w in forms.items())))
    return out


def _n(s):
    return re.sub(r"[\s「」『』()（）\[\]·,.\-_]+", "", s or "")


def gongmun_attach(task):
    """공문 붙임 줄 → 문서명 목록, 번호를 매겼나."""
    gs = [r for r in proof.finals(task) if r.startswith("공문 ")]
    if not gs:
        return None, [], False
    L = _lines(os.path.join(task, gs[0]))
    names, numbered, on = [], False, False
    for l in L:
        s = l.strip()
        if s.startswith("붙임"):
            on = True
            s = s[2:].strip()
        elif not on:
            continue
        if not s:
            continue
        m = re.match(r"^(\d+)\.\s*(.+)$", s)
        if m:
            numbered = True
            s = m.group(2)
        elif names and not re.search(r"\d+\s*부\.?\s*(끝\.?)?$", s):
            break
        s = re.sub(r"\s*\d+\s*부\.?\s*(끝\.?)?\s*$", "", s).strip()
        if s:
            names.append(s)
        if re.search(r"끝\.?\s*$", l):
            break
    return gs[0], names, numbered


def title_of(p):
    L = _lines(p)
    for i, l in enumerate(L):
        if l.strip().startswith("제목") or l.strip() == "제 목":
            rest = re.sub(r"^제\s*목\s*", "", l.strip())
            return rest or (L[i + 1].strip() if i + 1 < len(L) else "")
    return ""


def report(task, out=print):
    issues = 0
    fs = proof.finals(task)
    g, names, numbered = gongmun_attach(task)
    att = [r for r in fs if r.startswith("붙임문서/")]
    if g:
        stems = {_n(os.path.splitext(os.path.basename(a))[0]): a for a in att}
        for nm in names:
            if _n(nm) not in stems:
                out("  ✗ 공문 붙임 줄에 있는데 `붙임문서/` 에 같은 이름이 없다 — 「%s」" % nm); issues += 1
        named = {_n(nm) for nm in names}
        for k, a in stems.items():
            if k not in named:
                out("  ✗ `붙임문서/` 에 있는데 공문 붙임 줄에 없다 — %s → 제출용이면 `제출[수신처]/{마감}까지_…` 로, "
                    "아니면 `_작업/` 으로 (⓪ §2-1)" % a); issues += 1
        if len(names) == 1 and numbered:
            out("  ✗ 붙임이 1건인데 「1.」 번호가 붙었다 — 번호를 뗀다(검사 ⑤)"); issues += 1
        t = title_of(os.path.join(task, g))
        fn = re.sub(r"^공문\s+|\.hwpx$", "", g)
        if t and _n(t) != _n(fn):
            out("  ✗ 공문 파일명 ↔ 제목이 다르다 — 파일 「%s」 / 제목 「%s」" % (fn, t)); issues += 1
    for forms, where in quoted_variants([os.path.join(task, r) for r in fs]):
        out("  ✗ 같은 이름이 두 표기로 — %s" % where[:220]); issues += 1
    if not issues:
        out("  ✔ 붙임 줄 · 파일명 · 제목 · 「…」 표기가 서로 맞다")
    return issues


def run(task, root, apply=False, out=print):
    hr = hwp_running()
    if hr:
        out("❌ 한글이 켜져 있다 — 고치던 문서를 **저장하지 말고 닫은 뒤** 다시 돌린다 "
            "(열린 채로 받으면 뒤늦은 저장이 받은 판을 덮는다)")
        return 1
    if hr is None:
        out("ⓘ 이 환경에서는 한글이 켜져 있는지 알 수 없다 — 사용자에게 「한글을 닫았나」를 확인한다")
    cs = candidates(task)
    out("손질본 흡수 — %s%s" % (os.path.basename(task), "" if apply else "  (미리보기 — `--apply` 로 실행)"))
    if not cs:
        out("  받을 것이 없다 — 최종층 산출물이 모두 빌드 로그·흡수 기록과 같다")
    now = datetime.datetime.now()
    kept_dir = os.path.join(task, "_작업", "_복제원")
    for r, st, was in cs:
        p = os.path.join(task, r)
        name = "%s_복제원_사용자 손질본(%s) %s" % (now.strftime("%y%m%d"), now.strftime("%H%M"), os.path.basename(r))
        out("  · %s — %s%s" % (r, st, (" · 옛 이름 %s" % was) if was else ""))
        out("      보관 → `_작업/_복제원/%s`" % name)
        out("      ⓐ 손질 그대로 둔다(기본) — BUILDS 를 안 고쳐도 된다. check·verify·render 기본 대상에 들고 비교 원본은 이 보관본이다")
        out("      ⓑ 손질 위에 더 고친다 — BUILDS → dict(source=\"_작업/_복제원/%s\", output=\"%s\", edit=<더할 편집>)" % (name, r))
        out("         (edit=lambda E: None 도 save 자동 교정이 돌아 사용자 손질이 바뀔 수 있다 — 고칠 것이 있을 때만)")
        if apply:
            os.makedirs(kept_dir, exist_ok=True)
            dst = os.path.join(kept_dir, name)
            shutil.copy2(p, dst)
            proof.add(task, "absorb", {"file": r, "sha": proof.sha16(p), "kept": proof.rel(task, dst), "was": was})
    out("")
    out("표기 맞대기 — 고치지 않는다. 어긋난 곳을 사용자에게 보이고 승인받은 뒤 엔진으로 고친다")
    n = report(task, out)
    out("")
    out("할 일 — ① 위 ⓐ·ⓑ 중 하나 ② **원고의 해당 절을 손질본 본문에 맞춘다**(`textdiff \"<옛 산출물>\" \"<손질본>\"` 로"
        " 바뀐 줄만 — 안 하면 ⑤ 대조가 only_doc 으로 막는다) ③ 위 ✗ %d건을 사용자에게 보인다 ④ `check`·`verify`·`render`"
        "(파일을 따로 주지 않는다 — 기본 대상에 든다)" % n)
    if cs and not apply:
        out("→ 받으려면 `absorb \"<과업>\" --apply`")
    return 0
