# -*- coding: utf-8 -*-
"""지문 · 장부 — 단계를 **건너뛰지 못하게** (2026-11-08 신설).

★ 왜 — 산문 규칙은 건너뛰어진다. 2026-11-08 어느 행사 과업에서 실제로 이랬다.
  · 렌더·검사가 BUILDS 산출물(과업지시서 2·공문)만 돌았다 — 정작 **붙임 계획(안)은 검사도 렌더도 안 됐다**.
    게이트는 배턴이 「있나」만 보고 「무엇을 봤나」는 안 봤다
  · 복제원을 다른 기결재본·사용자 손질본으로 바꿨는데 ② 판단·③ 진단은 11/6 판 그대로였다
  · 「렌더 이미지를 눈으로 본다」는 기록이 어디에도 없었다
  · 사용자 지시(왼쪽 정렬)와 검사 ⑩ 이 부딪히자 ❌ 를 그대로 둔 채 넘어갔다
  그래서 「했다」를 말이 아니라 **지문으로** 남긴다.

## 지문 — 배턴이 「무엇을」 봤나

`check`·`verify`·`render`·`diag` 가 배턴에 대상마다 한 줄을 남긴다.

    지문 <sha256 앞 16자> <과업 기준 상대 경로>

게이트는 과업 폴더의 **최종층 산출물 전부**(과업 루트의 `공문 *.hwpx` · `붙임문서/*.hwpx` ·
`제출[…]/*.hwpx`)를 직접 세고, 배턴의 지문과 맞댄다.
  · 지문이 없는 산출물 → 그 단계를 **안 돌린 것** — 차단
  · 지문이 다른 산출물 → 그 단계 **뒤에 바뀐 것** — 차단 (다시 돌린다)
복제원도 같다 — `BUILDS` 의 복제원마다 ③ 진단 지문과 ② 판단 기록이 있어야 한다.

## 장부 — 사람만 할 수 있는 일을 했다는 기록 (`_작업/_장부.json`)

| 종류 | 명령 | 무엇 |
|---|---|---|
| 원고 확인 | `confirm <과업> "<사용자 말 그대로>"` | 원고를 보였고 사용자가 진행을 말했다 — 원고 지문과 함께 |
| 렌더 소견 | `seen <과업> "<산출물>" "1쪽: …" "2쪽: …"` | 쪽 이미지를 **열어 본 것** — 쪽마다 한 줄. 산출물 지문과 함께 |
| 사용자 예외 | `allow <과업> <검사기호> "<사용자 말>" [--file <산출물>]` | 사용자가 지시해 차단 검사를 넘긴다 — 게이트는 ❌ 대신 ⚠ 로 보인다 |
| 손질본 흡수 | `absorb <과업>` | 사용자가 한글에서 고친 판을 정본으로 받는다 — 지문·보관 자리와 함께 |
| 생략 | `build … --unconfirmed "<사용자 말>"` | 원고 확인 없이 지은 것 — 게이트가 「건너뛴 것」으로 보인다 |
| 지시 (2.30) | `dispatch <과업> editor·reader` | 에이전트에게 넘긴 지시문 — 역할 · 회차 · 지시문 지문 · 그때 산출물 지문 |
| 받음 (2.30) | `ack <과업> editor·reader` | 에이전트가 지시문을 **그대로** 받았다 — 지시문 지문이 dispatch 때와 같은가 |
| 독자 답 옮김 (2.30) | `answer <과업>` | 서브에이전트가 없어 새 세션 독자의 답을 사용자가 옮겨 왔다 |
| 영수증 (2.30) | `gate <과업>` | 「서식 통과」·「통과」 영수증이 나온 때와 산출물 지문 — 2.31 의 재빌드 셈이 본다 |

**말은 사용자 말 그대로 적는다.** 모델이 지어낸 승인은 승인이 아니다. 게이트는 장부를 「건너뛴 것 · 예외」로
사용자에게 그대로 보인다 — 숨은 생략이 없게.
"""
import _enc  # 한글 인코딩 고정
import datetime
import hashlib
import io
import json
import os
import re

LEDGER = "_장부.json"
FP_RE = re.compile(r"^지문 ([0-9a-f]{16}) (.+?)\s*$", re.M)
SKIP_DIRS = {"_작업", "_구", "_to_delete", "_보관"}


def sha16(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def cfp(p):
    """산출물 지문 — `.hwpx` 는 **압축을 푼 엔트리(이름·내용)를 차례로** 잰다. 그 밖은 sha16 (2.32.2).

    ★ 2.32.1 시험 — 같은 `4-편집.py` 를 두 PC 에서 지으니 바이트가 달라 ③~⑦ 이 다 낡은 판이 됐다
      (같은 PC 두 번은 같다). zip 압축기(파이썬·zlib 판)가 다르면 같은 내용도 압축 바이트가 다르다 — 지문은 내용을 잰다.
    """
    if not str(p).lower().endswith(".hwpx"):
        return sha16(p)
    import zipfile
    try:
        h = hashlib.sha256()
        with zipfile.ZipFile(p) as z:
            for i in z.infolist():
                h.update(i.filename.encode("utf-8") + b"\0")
                h.update(z.read(i.filename))
                h.update(b"\0")
        return h.hexdigest()[:16]
    except (zipfile.BadZipFile, OSError, KeyError):
        return sha16(p)


def same(p, recorded):
    """적힌 지문이 지금 파일의 것인가 — 내용 지문(cfp) 또는 옛 판이 적은 바이트 지문(sha16) 어느 쪽이든."""
    if not recorded or not os.path.isfile(p):
        return False
    return recorded == sha16(p) or recorded == cfp(p)


def skill_version():
    """이 스킬의 판(`VERSION`) — 읽지 못하면 "?"."""
    try:
        with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VERSION"), encoding="utf-8") as f:
            return f.read().strip() or "?"
    except OSError:
        return "?"


def build_env():
    """빌드한 자리 — 스킬 판 · 파이썬·zlib·lxml 판. 같은 스크립트인데 내용이 다를 때 무엇이 달랐는지 보인다.

    ★ 3.5.1 — 스킬 판을 넣는다. 3.1.1 → 3.2.0 으로 올린 PC 에서 기존 과업을 다시 지으니 붙임 미리보기 그림이 바뀌었는데
      (3.2 부터 모든 빌드가 복제원 미리보기를 흰 그림으로 둔다), 기록에 스킬 판이 없어 경고가 「파이썬 3.13→3.14」만 짚었다.
      지문(cfp)은 압축을 푼 내용을 재므로 파이썬·zlib 판만으로는 달라지지 않는다 — 판이 바뀐 스킬이 먼저 의심할 곳이다."""
    import platform
    import zlib
    try:
        from lxml import etree as _et
        lx = ".".join(map(str, _et.LXML_VERSION))
    except Exception:                         # noqa: BLE001
        lx = "?"
    return {"skill": skill_version(), "py": platform.python_version(),
            "zlib": getattr(zlib, "ZLIB_RUNTIME_VERSION", zlib.ZLIB_VERSION), "lxml": lx, "os": platform.system()}


ENV_NAMES = (("skill", "gongmun"), ("py", "파이썬"), ("zlib", "zlib"), ("lxml", "lxml"), ("os", "OS"))


def env_changes(prev, cur):
    """두 빌드 자리의 차이 → (줄 목록, 스킬 판이 바뀌었나). 옛 기록(3.5.1 전)에는 스킬 판이 없다 — 「기록 없음」으로 적는다."""
    prev, cur = prev or {}, cur or {}
    out, skill = [], False
    for k, name in ENV_NAMES:
        a, b = prev.get(k), cur.get(k)
        if a == b:
            continue
        if k == "skill":
            skill = True
            out.append("%s %s→%s" % (name, a or "?(기록 없음 — 3.5.1 전 빌드)", b))
        else:
            out.append("%s %s→%s" % (name, a or "?", b))
    return out, skill


def rel(task, p):
    return os.path.relpath(os.path.abspath(p), os.path.abspath(task)).replace("\\", "/")


def finals(task):
    """최종층 산출물(.hwpx) — 과업 기준 상대 경로 목록.

    과업 루트의 `공문 *.hwpx` · `붙임문서/*.hwpx` · `제출[…]/*.hwpx`(결재건 안에서 만든 제출본).
    붙임 PDF(증빙형)·구형 .hwp 는 검사 대상이 아니다.
    """
    out = []
    try:
        names = sorted(os.listdir(task))
    except OSError:
        return out
    for n in names:
        p = os.path.join(task, n)
        if os.path.isfile(p) and n.startswith("공문 ") and n.lower().endswith(".hwpx"):
            out.append(n)
    for n in names:
        p = os.path.join(task, n)
        if not os.path.isdir(p) or n in SKIP_DIRS:
            continue
        if n == "붙임문서" or n.startswith("제출["):
            for m in sorted(os.listdir(p)):
                if m.lower().endswith(".hwpx") and not m.startswith("~$") and os.path.isfile(os.path.join(p, m)):
                    out.append(n + "/" + m)
    return out


def fp_lines(task, paths):
    seen, out = set(), []
    for p in paths:
        if not p or not str(p).lower().endswith(".hwpx") or not os.path.isfile(p):
            continue
        r = rel(task, p)
        if r in seen:
            continue
        seen.add(r)
        out.append("지문 %s %s" % (cfp(p), r))
    return "\n".join(out)


def fps(text):
    """배턴 본문의 지문 → {상대 경로: sha16} (뒤에 나온 것이 이긴다)."""
    return {m.group(2).replace("\\", "/"): m.group(1) for m in FP_RE.finditer(text or "")}


RECEIVED = "수신 사본"


def received(task):
    """수신 사본 — 빌드 로그에 「수신 사본」으로 남았고 **지금 파일이 그 지문 그대로**인 최종층 산출물 (2.30.2).

    받은 문서를 바이트 그대로 붙인 것이라 우리가 쓴 문서의 판정(②③⑤⑥⑦)을 받지 않는다.
    한 글자라도 바뀌면 여기서 빠져 보통 산출물이 된다.
    """
    w = os.path.join(task, "_작업")
    p = os.path.join(w, "4-편집로그.md")
    logs = [p] if os.path.isfile(p) else []
    if not logs:
        # ★ 2.32.4 — 복귀(`baton revert`)가 편집로그를 `_구/` 로 밀어내면 수신 사본을 못 알아봐 ⑦ 이 판정 대상으로 셌다
        #   (2.32.3 시험). 빌드하기 전까지는 밀려난 가장 새 편집로그와 장부의 빌드 기록으로 본다
        old = os.path.join(w, "_구")
        try:
            logs = sorted((os.path.join(old, f) for f in os.listdir(old) if f.startswith("4-편집로그")),
                          key=os.path.getmtime, reverse=True)[:1]
        except OSError:
            logs = []
    out = set()
    for lp in logs:
        for line in io.open(lp, encoding="utf-8", errors="replace").read().splitlines():
            s_ = line.strip()
            if not (s_.startswith("|") and RECEIVED in s_):
                continue
            cells = [c.strip() for c in s_.strip("|").split("|")]
            if len(cells) < 5:
                continue
            rel_, sha_ = cells[1].replace("\\", "/"), cells[3].strip("` ")
            f_ = os.path.join(task, rel_)
            if os.path.isfile(f_) and sha16(f_) == sha_:
                out.add(rel_)
    if not os.path.isfile(p):
        try:
            for b_ in reversed(load(task).get("build", [])):
                if b_.get("received") is not None:
                    for rel_, sha_ in b_["received"].items():
                        f_ = os.path.join(task, rel_)
                        if os.path.isfile(f_) and sha16(f_) == sha_:
                            out.add(rel_)
                    break
        except Exception:                      # noqa: BLE001
            pass
    return out


def judged(task):
    """판정 대상 최종층 — 최종층에서 수신 사본을 뺀 것 (③⑤⑥⑦ 이 이것을 본다)."""
    rc = received(task)
    return [r for r in finals(task) if r not in rc]


def coverage(task, text, files=None):
    """(빠진 것, 바뀐 것) — files 를 안 주면 판정 대상 최종층 전부(수신 사본은 뺀다 · 2.30.2)."""
    got = fps(text)
    miss, changed = [], []
    for r in (files if files is not None else judged(task)):
        p = os.path.join(task, r)
        if r not in got:
            miss.append(r)
        elif os.path.isfile(p) and not same(p, got[r]):
            changed.append(r)
    return miss, changed


# ── 장부 ──────────────────────────────────────────────────────────
def _lp(task):
    return os.path.join(task, "_작업", LEDGER)


KINDS = ("confirm", "seen", "allow", "absorb", "skip", "dispatch", "ack", "answer", "receipt", "fix", "build")
FIX_LAYERS = ("문구", "서식", "판단")            # 2.31 — 지적의 층. 메인이 고른다 (도면 9 §7-1)
FIX_ESCALATE = 3                              # 같은 산출물 문구·서식 지적이 이 번째면 판단 층으로 올린다
BUILD_CAP = 3                                 # 서식 통과 뒤 같은 판단으로 이 번째 빌드면 멈춘다 (D17)


def load(task):
    p = _lp(task)
    if not os.path.isfile(p):
        return {k: [] for k in KINDS}
    try:
        with io.open(p, encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        j = {}
    for k in KINDS:
        j.setdefault(k, [])
    return j


def add(task, kind, rec):
    j = load(task)
    _now = datetime.datetime.now().astimezone()
    # ★ `ts` (초까지) — 2.30 의 지시·받음·답의 앞뒤를 가린다. `at`(분)은 사람이 읽는 칸이라 그대로 둔다
    # ★ 2.30.2 — `tz`(UTC 와의 차)·`os` 도 적는다. 코워크 가상머신(UTC · Linux)에서 돈 ack 가 PC(+0900 · Windows)
    #   기록 사이에 섞여 시각이 9시간 어긋나 보였다(2.30.1 시험). 앞뒤 판정은 회차(n)와 적은 차례로 한다
    import platform
    rec = dict(rec, at=_now.strftime("%Y-%m-%d %H:%M"), ts=_now.strftime("%Y-%m-%d %H:%M:%S.%f"),
               tz=_now.strftime("%z"), os=platform.system())
    j.setdefault(kind, []).append(rec)
    os.makedirs(os.path.dirname(_lp(task)), exist_ok=True)
    with io.open(_lp(task), "w", encoding="utf-8", newline="\n") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    return rec


def wonko_sha(task):
    p = os.path.join(task, "_작업", "1-원고.md")
    return sha16(p) if os.path.isfile(p) else None


def confirm_state(task):
    """원고 확인 — ("확인", rec) · ("확인 뒤 바뀜", rec) · ("생략", rec) · ("없음", None)."""
    j = load(task)
    cur = wonko_sha(task)
    recs = [r for r in j["confirm"] if r.get("what") == "원고"]
    if recs:
        last = recs[-1]
        return ("확인" if last.get("sha") == cur else "확인 뒤 바뀜"), last
    sk = [r for r in j["skip"] if r.get("step") == "원고 확인"]
    if sk:
        return "생략", sk[-1]
    return "없음", None


def seen_for(task, r, sha):
    """그 산출물·그 지문에 대한 마지막 렌더 소견 — sha 는 지문 하나 또는 같은 파일의 지문들(바이트·내용)."""
    shas = set(sha) if isinstance(sha, (set, list, tuple)) else {sha}
    recs = [x for x in load(task)["seen"] if x.get("file") == r and x.get("sha") in shas]
    return recs[-1] if recs else None


def allowed(task, mark, file_rel=None):
    for x in reversed(load(task)["allow"]):
        if x.get("mark") == mark and (not x.get("file") or not file_rel or x["file"] == file_rel):
            return x
    return None


def absorbed(task, r, sha):
    for x in reversed(load(task)["absorb"]):
        if x.get("file") == r and x.get("sha") == sha:
            return x
    return None


def pages_in_render(text, r):
    """6-렌더.txt 에서 그 산출물의 쪽 수(판 중 큰 값). 못 읽으면 None."""
    name = os.path.basename(r)
    best = None
    blocks = re.split(r"(?m)^══ ", text or "")
    for b in blocks:
        if name not in b:
            continue
        for m in re.finditer(r"열림\s*(\d+)\s*쪽", b):
            best = max(best or 0, int(m.group(1)))
    return best


def receipt(task, ok, n_bad=None, form_only=False):
    """게이트 영수증 한 줄 — 「통과」(①~⑦) · 「서식 통과」(①~⑥ · 독자 확인 남음) · 「막힘」 (2.30 · 도면 9 §6-5).

    ★ 「됐습니다」에는 **「통과」만** 붙인다. 「서식 통과」는 편집이 끝났다는 보고이지 결재 건이 준비됐다는 말이 아니다 —
      영수증 하나가 완료 증명처럼 쓰여 「내용은 판정하지 않았다」가 그 윗줄에 묻히던 자리다(도면 9 §3-1 #4).
    """
    fs = finals(task)
    h = hashlib.sha256("|".join("%s:%s" % (r, cfp(os.path.join(task, r))) for r in fs).encode("utf-8")).hexdigest()[:12]
    if ok:
        st = "통과"
    elif form_only:
        st = "서식 통과 · 독자 확인 남음 ❌ %d" % (n_bad or 0)
    else:
        st = "막힘 ❌ %d" % n_bad if n_bad else "막힘"
    return "게이트 영수증 — %s · 산출물 %d개 · 지문 %s · %s" % (
        st, len(fs), h, datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))


def last(task, kind, role=None):
    """그 종류(와 역할)의 마지막 기록 — 없으면 None."""
    xs = [x for x in load(task).get(kind, []) if role is None or x.get("role") == role]
    return xs[-1] if xs else None


def where_differs(d, a):
    """dispatch 와 ack 가 다른 자리(운영체제·시간대)에서 적혔으면 그 설명, 아니면 None (2.30.2)."""
    if not d or not a:
        return None
    pairs = [("os", "운영체제"), ("tz", "시간대")]
    diff = ["%s %s→%s" % (lab, d.get(k), a.get(k)) for k, lab in pairs if d.get(k) and a.get(k) and d.get(k) != a.get(k)]
    return " · ".join(diff) or None


def ack_state(task, role):
    """(상태, dispatch 기록, ack 기록) — 「맞음」·「다름」·「안 받음」·「맡기지 않음」 (2.30 · 도면 9 §6-3).

    맞음 — 마지막 dispatch 뒤에 그 회차의 ack 가 있고 지시문 지문이 같다
    다름 — ack 는 있는데 지시문이 dispatch 때와 다르다(누가 고쳐서 넘겼다)
    안 받음 — dispatch 는 있는데 그 회차 ack 가 없다
    맡기지 않음 — 그 역할로 dispatch 한 적이 없다(서브에이전트가 없는 길 · 옛 과업)
    """
    j = load(task)
    ds = [x for x in j.get("dispatch", []) if x.get("role") == role]
    if not ds:
        return "맡기지 않음", None, None
    d = ds[-1]
    acks = [x for x in j.get("ack", []) if x.get("role") == role and x.get("n") == d.get("n")]
    if not acks:
        return "안 받음", d, None
    a = acks[-1]
    return ("맞음" if a.get("ok") else "다름"), d, a


# ── 지적과 재빌드 셈 (2.31 · 도면 9 §7) — 장부 사전을 받는 순수 함수라 자기 테스트가 직접 먹인다 ──
def judge_key(task):
    """판단 지문 — `2-판단.md` 본문에서 「복제 지도」 절을 뺀 것의 지문 (2.32.2).

    ★ 2.32.1 시험 — 셋째 지적 승격과 재빌드 제한이 `2-판단.md` **rev** 에 묶여 있었는데, 편집이 복제 지도를 쓸 때마다
      rev 가 올라 셈이 0 으로 돌아갔다(두 장치가 실제로는 한 번도 안 걸린다). 판단(기준본·구성·「기준」 표)이 바뀔 때만
      새 판단이다 — 편집이 쓰는 복제 지도 절과 rev 주석·빈칸은 지문에 넣지 않는다.
    """
    import re
    import baton
    t = baton.read(task, "2-판단.md")
    if t is None:
        return None
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)                     # 배턴 주석(rev · 사람이 쓰는 자리 표시)은 판단이 아니다
    t = re.sub(r"^##\s*복제\s*지도[^\n]*$.*?(?=^##\s|\Z)", "", t, flags=re.S | re.M)
    t = re.sub(r"\s+", " ", t).strip()
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]


def _same_judge(x, key, rev=None):
    """장부 줄이 지금 판단의 것인가 — 판단 지문이 있으면 그것으로, 옛 줄(2.31 · 2.32.1)은 rev 로."""
    if x.get("judge_key"):
        return x["judge_key"] == key
    return rev is not None and x.get("judge_rev") == rev


def _round_of(j, x):
    """지적이 든 회차 — 그 지적 앞에 편집에 맡긴(`dispatch … editor`) 수. 한 번 말한 여러 지적은 한 회차다."""
    ts = x.get("ts") or x.get("at") or ""
    return sum(1 for d in j.get("dispatch", []) if d.get("role") == "editor" and (d.get("ts") or d.get("at") or "") < ts)


def fix_repeats(j, file, key, rev=None):
    """같은 산출물(file · None 이면 과업 전체)·같은 판단의 문구·서식 지적이 든 **회차** 수 (2.32.2 — 줄 수가 아니다).

    ★ 2.32.1 시험 — 한 말에 같은 파일 지적 셋이면 첫 회차에 바로 「판단 층으로」가 떴다. 셋째는 「세 번 되돌아왔다」는 뜻이다.
    """
    return len({_round_of(j, x) for x in j.get("fix", [])
                if x.get("layer") in ("문구", "서식") and x.get("file") == file and _same_judge(x, key, rev)})


def build_gate(j, key, script, rev=None):
    """이번 빌드를 셀지·막을지 — (서식 통과 뒤인가, 셀 빌드인가, 지금까지 센 수, 막나).

    ★ 세는 것은 그 판단(판단 지문)에서 「서식 통과」·「통과」 영수증을 받은 **뒤**의 빌드, 그중 `4-편집.py` 가 바뀐 것뿐이다.
      편집 중 재빌드(검사 실패 → 고침 → 다시)와 같은 스크립트를 다시 돌린 멱등 빌드는 세지 않는다 (D17 · R17).
    """
    after = any(_same_judge(x, key, rev) and x.get("kind") in ("서식 통과", "통과") for x in j.get("receipt", []))
    bs = [x for x in j.get("build", []) if _same_judge(x, key, rev)]
    n = sum(1 for x in bs if x.get("counted"))
    same = bool(j.get("build")) and j["build"][-1].get("script") == script
    counted = after and not same
    return after, counted, n, counted and n + 1 >= BUILD_CAP


def disclosures(task):
    """사용자에게 보일 「건너뛴 것 · 예외」 줄."""
    j = load(task)
    out = []
    st, rec = confirm_state(task)
    if st == "생략":
        out.append("원고 확인 없이 지었다 — 사용자 말: 「%s」 (%s)" % (rec.get("words", ""), rec.get("at", "")))
    elif st == "확인 뒤 바뀜":
        out.append("원고가 확인(%s) 뒤에 바뀌었다 — 바뀐 곳을 보였는지 확인" % rec.get("at", ""))
    for x in j["allow"]:
        out.append("사용자 예외 %s%s — 「%s」 (%s · 출처 %s)" % (x.get("mark"), (" · " + x["file"]) if x.get("file") else "",
                                                       x.get("words", ""), x.get("at", ""), x.get("src") or "미기재"))
    for x in j["confirm"][-1:]:
        out.append("원고 확인 — 「%s」 (%s · 출처 %s)" % (x.get("words", ""), x.get("at", ""), x.get("src") or "미기재"))
    for x in j["absorb"][-5:]:
        out.append("손질본 흡수 %s — 보관 `%s` (%s)" % (x.get("file"), x.get("kept", ""), x.get("at", "")))
    for role, label in (("editor", "편집"), ("reader", "독자")):
        st, d, a = ack_state(task, role)
        if st == "맡기지 않음":
            continue
        out.append("%s 에이전트 — 지시 %s-%s (%s) · %s" % (label, role, d.get("n"), d.get("at", ""),
                   {"맞음": "받음 ✔ 지시문 그대로", "다름": "받음 ❌ 지시문이 바뀌어 넘어갔다",
                    "안 받음": "받았다는 기록 없음"}[st]))
    for x in j.get("answer", [])[-1:]:
        out.append("독자 답 옮김 — reader-%s · %s (%s)" % (x.get("n"), x.get("src", ""), x.get("at", "")))
    for x in j.get("fix", [])[-5:]:
        out.append("사용자 지적 — %s 층%s · 「%s」 (%s · 출처 %s)" % (
            x.get("layer"), (" · " + x["file"]) if x.get("file") else "", x.get("words", ""), x.get("at", ""),
            x.get("src") or "미기재"))
    for x in j.get("build", []):
        if x.get("again"):
            out.append("서식 통과 뒤 %s번째 빌드 — 사용자 말 「%s」 (%s)" % (x.get("n"), x.get("again"), x.get("at", "")))
    # ★ 3.2 — 서식 입히기로 지은 산출물은 밝힌다: 같은 종류 결재본이 없어 다른 문서(또는 기본 골격)의 모양만 빌렸다
    last = (j.get("build") or [{}])[-1]
    for o, src in sorted((last.get("compose") or {}).items()):
        out.append("서식 입히기 — `%s` 는 같은 종류 결재본이 없어 `%s` 의 모양에 원고를 얹어 지었다(구성은 유형 표준 구성)"
                   % (o, src))
    return out
