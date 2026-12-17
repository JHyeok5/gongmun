# -*- coding: utf-8 -*-
"""배턴 — `_작업/` 폴더의 단계별 산출물을 기계가 관리한다.

정본 규약은 스킬 ⓪ `gongmun-0-filing` §8·§8-2.
이 모듈이 강제하는 것 넷 —

  1. 원자적 쓰기   — `.tmp` 로 쓰고 rename. 중간에 죽어도 반쪽 배턴이 남지 않는다
  2. rev 자동      — 사람이 세지 않는다. 고쳐 쓰면 올라간다
  3. 앞 단계 검증  — 의존하는 배턴의 rev 가 기록과 다르면 stale 로 잡힌다
  4. 무효화        — 복귀하면 뒤 단계 배턴이 `_구/` 로 밀려난다. 지우지 않는다

rev 의 정본은 `_작업/_배턴.json` 이다. 그 파일이 없으면 `.md` 첫 줄의
`<!-- rev: … -->` 주석에서 읽는다 (기존 폴더 호환).

표준 라이브러리만 쓴다. 임포트해서 쓰거나 `cli.py` 를 통해 쓴다.
"""

import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import hashlib
import io
import json
import os
import re
from datetime import datetime

# ── 배턴 8종 — 순서가 곧 단계다 (⓪ §8 · ⑥ 렌더는 2026-10-11 · 2.24.0) ──────────────────────────────
ORDER = [
    "0-공간.md",
    "1-원고.md",
    "2-판단.md",
    "3-진단.txt",
    "4-편집로그.md",
    "3-검사.txt",
    "5-대조.md",
    "6-렌더.txt",
]

# 배턴 → 쓰는 스킬
STAGE = {
    "0-공간.md": "⓪ gongmun-0-filing",
    "1-원고.md": "① gongmun-1-plan",
    "2-판단.md": "② gongmun-2-clone",
    "3-진단.txt": "③ gongmun-3-inspect (진단)",
    "4-편집로그.md": "④ gongmun-4-edit",
    "3-검사.txt": "③ gongmun-3-inspect (서식검사)",
    "5-대조.md": "⑤ gongmun-5-verify",
    "6-렌더.txt": "⑥ 렌더 — 한글로 열어 보기 (⑤ §5)",
}

# 배턴 → 앞 단계 (rev 를 검증할 대상)
DEPS = {
    "0-공간.md": [],
    "1-원고.md": ["0-공간.md"],
    "2-판단.md": ["1-원고.md"],
    "3-진단.txt": ["2-판단.md"],
    "4-편집로그.md": ["1-원고.md", "2-판단.md", "3-진단.txt"],
    "3-검사.txt": ["4-편집로그.md"],
    "5-대조.md": ["1-원고.md", "4-편집로그.md", "3-검사.txt"],
    "6-렌더.txt": ["4-편집로그.md"],
}

WORK = "_작업"
OLD = "_구"
INDEX = "_배턴.json"

# ★ 2026-08-24 — 콜론을 **선택**으로 바꿌다. `<!-- rev 7 · … -->` (콜론 없음) 을 못 읽고
#   조용히 rev 1 로 세던 결함. `1-원고.md` 이 6회차 내내 콜론 없이 적혀 있었고, 그동안
#   `gate` 의 「앞 단계 회차 어긋남」 검사가 무력했는데 아무도 몰랐다.
#   회차 정합은 「옛 원고로 편집한 것」을 잡는 유일한 장치다 — 꺼져 있으면 안 된다.
_HDR = re.compile(r"<!--\s*rev:?\s*(\d+)\s*(.*?)-->")
_HDR_LOOSE = re.compile(r"<!--\s*rev\b")   # rev 주석인데 위 꼴로 안 읽히면 경고한다
_DEP = re.compile(r"([0-9]-[^\s·]+\.(?:md|txt))\s*rev\s*(\d+)")


# ── 경로 ────────────────────────────────────────────────────────────
def work_dir(task):
    """과업 폴더 → `_작업/` 절대·상대 경로. 없으면 만들지 않고 경로만 준다."""
    return os.path.join(task, WORK)


def path(task, name):
    return os.path.join(task, WORK, name)


def ensure(task):
    d = work_dir(task)
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


# ── 헤더 ────────────────────────────────────────────────────────────
def parse_header(text):
    """`.md` 첫 줄의 rev 주석을 읽는다. 없으면 (None, '', {}, '')."""
    head = text.split("\n", 1)[0] if text else ""
    m = _HDR.search(head)
    if not m:
        # ★ rev 주석은 있는데 규격 밖이면 **조용히 넘기지 않는다.** 회차 정합이 꺼진다.
        if _HDR_LOOSE.search(head):
            import sys
            print("⚠ 회차 표기가 규격 밖이다 — `<!-- rev: N · … -->` 꼴로 적어야 읽힌다.\n"
                  "     읽은 줄: %s" % head.strip()[:110], file=sys.stderr)
        return None, "", {}, ""
    rev = int(m.group(1))
    rest = m.group(2)
    deps = {k: int(v) for k, v in _DEP.findall(rest)}
    date = ""
    dm = re.search(r"(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)", rest)
    if dm:
        date = dm.group(1)
    note = ""
    # ★ 머리 날짜는 **첫 날짜 조각 하나만** 뺀다 — 메모 안의 「(rev 8 · 2026-11-21 17:50)」 같은 날짜까지 빼서 괄호 짝이 깨졌다 (2.32.4 시험)
    #   「rev 4」 도 그 조각 전체가 rev 꼴일 때만 뺀다 — 낱말 안의 rev(「Preview」)까지 빼서 메모가 사라졌다 (2026-11-08)
    tail, date_seen = [], False
    for s in rest.split("·"):
        s = s.strip()
        if not s or s.startswith("앞 단계") or re.fullmatch(r"rev\s*:?\s*\d+", s) \
                or re.fullmatch(r"[0-9]-[^\s·]+\.(?:md|txt)\s*rev\s*\d+", s):   # 앞 단계의 둘째·셋째 배턴 조각
            continue
        if not date_seen and re.fullmatch(r"\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?", s):
            date_seen = True
            continue
        tail.append(s)
    if tail:
        note = " · ".join(tail)
    return rev, date, deps, note


def make_header(rev, date, deps, note=""):
    bits = ["rev: %d" % rev, date]
    if deps:
        bits.append("앞 단계: " + " · ".join("%s rev %d" % (k, v) for k, v in deps.items()))
    if note:
        bits.append(note)
    return "<!-- " + " · ".join(bits) + " -->"


# ── 색인 (rev 정본) ─────────────────────────────────────────────────
def load_index(task):
    p = path(task, INDEX)
    if not os.path.isfile(p):
        return {}
    try:
        with io.open(p, encoding="utf-8") as f:
            return json.load(f)
    except (ValueError, OSError):
        return {}


def save_index(task, idx):
    ensure(task)
    p = path(task, INDEX)
    _atomic_write(p, json.dumps(idx, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def _atomic_write(p, text):
    """`.tmp` 로 쓰고 rename. 단계가 중간에 죽어도 반쪽 파일이 남지 않는다 (개선안 §3-3)."""
    tmp = p + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(tmp, p)  # 원자적 — 윈도우에서도 덮어쓴다 (os.rename 은 안 된다)
    except OSError:
        # 지우기가 막힌 마운트(코워크 등)는 덮어쓸 대상을 못 지워 replace 가 죽는다 — hwpx._swap 과 같은 대비
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            os.remove(tmp)
        except OSError:
            pass


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ── 읽기 ────────────────────────────────────────────────────────────
def info(task, name):
    """배턴 하나의 상태.

    {name, exists, rev, date, deps, note, path, size, stage, source}
    source — 'index'(정본) / 'header'(md 첫 줄) / 'file'(파일만 있고 기록 없음)
    """
    p = path(task, name)
    exists = os.path.isfile(p)
    idx = load_index(task).get(name)
    out = {
        "name": name,
        "exists": exists,
        "path": p,
        "stage": STAGE.get(name, ""),
        "rev": None,
        "date": "",
        "deps": {},
        "dhash": {},
        "hash": None,
        "note": "",
        "size": os.path.getsize(p) if exists else 0,
        "source": None,
    }
    if idx:
        out.update(
            rev=idx.get("rev"),
            date=idx.get("date", ""),
            deps=idx.get("deps", {}),
            dhash=idx.get("dhash", {}),
            hash=idx.get("hash"),
            note=idx.get("note", ""),
            source="index",
        )
        return out
    if exists:
        mtime = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M")
        if name.endswith(".md"):
            rev, date, deps, note = parse_header(read_text(p))
            if rev is not None:
                out.update(rev=rev, date=date or mtime, deps=deps, note=note, source="header")
                return out
        out.update(rev=1, date=mtime, source="file")
    return out


def read_text(p):
    with io.open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def read(task, name):
    """배턴 본문. 없으면 None. `.md` 는 rev 주석 줄을 뺀 본문을 준다."""
    p = path(task, name)
    if not os.path.isfile(p):
        return None
    t = read_text(p)
    if name.endswith(".md"):
        first = t.split("\n", 1)
        if _HDR.search(first[0]):
            return first[1] if len(first) > 1 else ""
    return t


def survey(task):
    """배턴 전부(ORDER)의 상태를 순서대로."""
    return [info(task, n) for n in ORDER]


def have(task):
    return [n for n in ORDER if os.path.isfile(path(task, n))]


def last(task):
    h = have(task)
    return h[-1] if h else None


def nxt(task):
    """다음에 쓸 배턴. 전부 있으면 None."""
    for n in ORDER:
        if not os.path.isfile(path(task, n)):
            return n
    return None


# ── 쓰기 ────────────────────────────────────────────────────────────
def body_hash(task, name):
    """배턴 **내용**의 해시. `.md` 는 rev 머리줄을 빼고 센다 (머리줄엔 rev·날짜가 들어 있다).

    rev 는 돌릴 때마다 오르지만 내용은 그대로인 경우가 많다 — 그때까지 「어긋남」으로 잡으면
    게이트를 풀려고 뜻 없이 rev 를 올리게 된다. 2026-08-15 실측: 2-판단 rev 6 중 넷이 그랬다.
    """
    p = path(task, name)
    if not os.path.isfile(p):
        return None
    t = read_text(p)
    if name.endswith(".md"):
        first, _, rest = t.partition("\n")
        if _HDR.search(first):
            t = rest
        # ★ 2026-08-24 — 사람 구역은 해시에서 뺀다. 넣으면 판단을 덧붙일 때마다 dhash 가 바뀌어
        #   「앞 단계가 바뀌었다」로 잡히고, 뜻 없이 뒷 단계를 다시 돌리게 된다.
        #   자동 생성분이 그대로면 어긋남이 아니다 — 위 2026-08-15 실측과 같은 이유다.
        t = t.split(HUMAN_MARK, 1)[0]
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:12]


def _dep_snapshot(task, name):
    snap, hs = {}, {}
    for d in DEPS.get(name, []):
        i = info(task, d)
        if i["exists"]:
            snap[d] = i["rev"] or 1
            h = body_hash(task, d)
            if h:
                hs[d] = h
    return snap, hs


# ★★ 2026-08-24 — 사람 구역 보존.
#   ④ §7-1 과 ⑤ §★1 은 「판단은 그 위에 덧붙인다」고 지시하는데, `build`·`check`·`verify`
#   가 다음 실행에서 파일을 통째로 다시 써 **그 판단을 지우고 있었다.** 2026-08-24 하루에
#   다섯 번 났다 (`4-편집로그.md`·`5-대조.md`, 마지막에는 61줄). 스킬 지시를 따르면 잃는다.
#   이제 이 표식 아래는 자동 재작성이 건드리지 않는다.
HUMAN_MARK = "<!-- ↓↓ 여기부터는 사람이 쓴다 — 자동 재작성이 건드리지 않는다 ↓↓ -->"


def _carve_human(task, name):
    """기존 배턴에서 사람 구역을 떼어 낸다 → (사람구역, 표식없는_구판인가)."""
    p = path(task, name)
    if not name.endswith(".md") or not os.path.isfile(p):
        return "", False
    t = read_text(p)
    if HUMAN_MARK in t:
        return t.split(HUMAN_MARK, 1)[1].strip("\n"), False
    return "", bool(t.strip())


def write(task, name, body, note="", bump=True):
    """배턴을 쓴다. 원자적. rev 는 자동.

    bump=True  — 이미 있으면 rev+1 (기본. 고쳐 썼다는 뜻)
    bump=False — 있던 rev 유지 (같은 회차 안에서 덧붙일 때)

    ★ `HUMAN_MARK` 아래에 사람이 적은 것은 **그대로 옮겨 붙인다.** 표식이 없는 구판이면
      덮기 전에 `_작업/_구/<이름>.rev<N>.md` 로 떠 두고 그 사실을 알린다.
    """
    if name not in ORDER:
        raise ValueError("배턴 이름이 아니다: %r (%s 중 하나)" % (name, ", ".join(ORDER)))
    ensure(task)
    cur = info(task, name)
    rev = 1 if not cur["exists"] else ((cur["rev"] or 1) + 1 if bump else (cur["rev"] or 1))
    human, legacy = _carve_human(task, name)
    if legacy:
        # 표식이 없다 — 어디까지가 사람 것인지 코드가 가를 수 없다. 통째로 떠 둔다.
        import sys
        old = path(task, name)
        keep_dir = os.path.join(os.path.dirname(old), "_구")
        try:
            os.makedirs(keep_dir, exist_ok=True)
            keep = os.path.join(keep_dir, "%s.rev%s%s"
                                % (name.rsplit(".", 1)[0], cur["rev"] or 0, os.path.splitext(name)[1]))
            if not os.path.exists(keep):
                _atomic_write(keep, read_text(old))
                print("   ⓘ 표식 없는 배턴을 덮는다 — 옛 판을 `_작업/_구/%s` 에 떴다.\n"
                      "      덧붙인 판단이 있으면 새 파일 맨 아래(표식 아래)로 옮겨 두면 다음부터 보존된다."
                      % os.path.basename(keep), file=sys.stderr)
        except OSError:
            pass
    deps, dhash = _dep_snapshot(task, name)
    stamp = now()
    if name.endswith(".md"):
        text = (make_header(rev, stamp, deps, note) + "\n" + body.lstrip("\n").rstrip("\n")
                + "\n\n" + HUMAN_MARK + "\n"
                + (human + "\n" if human else ""))
    else:
        text = body  # `.txt` 는 도구 출력 원문 그대로 둔다 — rev 는 색인에만
    _atomic_write(path(task, name), text)
    idx = load_index(task)
    idx[name] = {"rev": rev, "date": stamp, "deps": deps, "dhash": dhash,
                 "hash": body_hash(task, name), "note": note}
    save_index(task, idx)
    return info(task, name)


def record(task, name, note="", bump=True):
    """`tee` 등 바깥 도구가 이미 써 놓은 배턴을 색인에 올린다.

    `python3 diag.py … | tee _작업/3-진단.txt` 뒤에 부른다.
    """
    if not os.path.isfile(path(task, name)):
        raise IOError("파일이 없다: %s" % path(task, name))
    cur = load_index(task).get(name)
    rev = 1 if not cur else ((cur.get("rev", 1) + 1) if bump else cur.get("rev", 1))
    # ★ 2026-11-08 — 파일 머리줄의 회차·메모를 버리지 않는다.
    #   색인에 처음 올리는 배턴은 무조건 rev 1 로 세고, 머리줄 뒤에 적어 둔 사유(「공문 복제원 교체 —
    #   …」)를 지웠다. 실측 — `2-판단.md` 를 rev 2 로 고쳐 쓰고 record 하자 rev 1 로 되돌아가
    #   뒤 배턴(3-진단·4-편집로그)이 「옛 정보」로 잡혔고, 고친 사유도 사라졌다.
    #   머리줄 회차가 더 크면 그것을 따르고, note 를 안 주면 머리줄의 메모를 그대로 옮긴다.
    h_rev, h_note = None, ""
    if name.endswith(".md"):
        h_rev, _hd, _hdeps, h_note = parse_header(read_text(path(task, name)))
    if h_rev is not None and h_rev > rev:
        rev = h_rev
    if not note and h_note:
        note = h_note
    stamp = now()
    deps, dhash = _dep_snapshot(task, name)
    # `.md` 면 첫 줄 헤더부터 맞춘 뒤에 해시를 센다 (머리줄은 해시에서 빠진다)
    if name.endswith(".md"):
        t = read_text(path(task, name))
        rest = t.split("\n", 1)
        body = rest[1] if (rest and _HDR.search(rest[0]) and len(rest) > 1) else t
        _atomic_write(path(task, name), make_header(rev, stamp, deps, note) + "\n" + body.lstrip("\n"))
    idx = load_index(task)
    idx[name] = {"rev": rev, "date": stamp, "deps": deps, "dhash": dhash,
                 "hash": body_hash(task, name), "note": note}
    save_index(task, idx)
    return info(task, name)


def sync(task):
    """폴더에 있는 배턴 전부를 색인에 올린다 (기존 폴더 이관용). 없던 것만 채운다."""
    idx = load_index(task)
    added = []
    for n in ORDER:
        if n in idx or not os.path.isfile(path(task, n)):
            continue
        i = info(task, n)  # 헤더에서 읽히면 그 값을 쓴다
        idx[n] = {
            "rev": i["rev"] or 1,
            "date": i["date"] or datetime.fromtimestamp(os.path.getmtime(i["path"])).strftime("%Y-%m-%d %H:%M"),
            "deps": i["deps"],
            "note": i["note"],
        }
        added.append(n)
    if added:
        save_index(task, idx)
    return added


# ── rev 검증 ────────────────────────────────────────────────────────
def _same_inputs(task, n, d):
    """앞 단계 `d` 가 다시 돌았지만 **잰 대상은 그대로**인가 (2026-11-09).

    ★ 왜 — 확인하려고 `diag` 를 다시 돌리기만 해도 `3-진단.txt` 의 rev 가 올라(스킬 판이 바뀌면 출력 글자도
      바뀐다) `4-편집로그.md` 가 「옛 정보」로 막혔고, 복제원이 그대로인데 다시 빌드해야 했다.
      `d` 에 지문 줄(잰 파일의 sha)이 있으면, 그 파일들이 **지금도 같은 sha** 이고 `n` 을 쓴 뒤에 안 바뀌었을 때
      「같은 대상을 다시 잰 것」으로 보고 막지 않는다. 지문이 없는 옛 배턴은 rev 로 판정한다(없는 근거로 풀지 않는다).
    """
    try:
        import proof
    except ImportError:
        return False
    pd, pn = path(task, d), path(task, n)
    if not (os.path.isfile(pd) and os.path.isfile(pn)):
        return False
    fps = proof.fps(read_text(pd))
    if not fps:
        return False
    tn = os.path.getmtime(pn)
    tx = read_text(pn)
    nfp = proof.fps(tx)
    for r, sh in fps.items():
        f = os.path.join(task, r)
        if not os.path.isfile(f) or not proof.same(f, sh) or os.path.getmtime(f) > tn + 2:
            return False
        # 뒤 배턴이 **그 파일을** 썼다는 흔적 — 지문이 같거나 이름이 적혀 있다(편집로그의 복제원 칸).
        #   복제원을 바꿔 골랐는데(②) 그 새 복제원이 오래된 파일이라 mtime 만으로 통과하는 것을 막는다
        if not proof.same(f, nfp.get(r)) and os.path.basename(r) not in tx:
            return False
    return True


def stale(task, errors_only=False):
    """앞 단계 rev 가 기록과 어긋난 배턴 목록.

    [{name, dep, recorded, actual, level}] — 비어 있으면 정상.
    level 'error' 앞 단계가 고쳐졌는데 이 배턴은 옛 것을 읽고 썼다 — 멈추고 그 단계부터 다시
          'warn'  앞 단계 배턴 자체가 없다 — 애초에 안 만들었거나 지워졌다
    기록된 dep 만 본다. 기록이 없으면(옛 배턴) 판정하지 않는다 — 없는 근거로 막지 않는다.
    """
    bad = []
    for n in ORDER:
        i = info(task, n)
        if not i["exists"] or not i["deps"]:
            continue
        for d, rec in i["deps"].items():
            j = info(task, d)
            if not j["exists"]:
                bad.append({"name": n, "dep": d, "recorded": rec, "actual": None, "level": "warn"})
                continue
            # ★ 내용 해시가 같으면 넘어간다 — rev 는 실행할 때마다 오르지만 내용은 그대로다.
            #   해시 기록이 없는 옛 배턴만 rev 로 판정한다 (없는 근거로 막지 않는다).
            h0 = i["dhash"].get(d)
            if h0 and h0 == body_hash(task, d):
                continue
            if (j["rev"] or 1) != rec and _same_inputs(task, n, d):
                continue
            if (j["rev"] or 1) != rec:
                bad.append({"name": n, "dep": d, "recorded": rec, "actual": j["rev"], "level": "error"})
    return [b for b in bad if b["level"] == "error"] if errors_only else bad


# ── 무효화·복귀 ─────────────────────────────────────────────────────
def invalidate(task, after, reason=""):
    """`after` 보다 뒤 단계의 배턴을 `_작업/_구/` 로 밀어낸다 (⓪ §8-2). 지우지 않는다.

    반환 — [(배턴, 옮긴 경로)]
    """
    if after not in ORDER:
        raise ValueError("배턴 이름이 아니다: %r" % after)
    i0 = ORDER.index(after)
    moved = []
    idx = load_index(task)
    old = os.path.join(work_dir(task), OLD)
    for n in ORDER[i0 + 1:]:
        p = path(task, n)
        if not os.path.isfile(p):
            continue
        if not os.path.isdir(old):
            os.makedirs(old)
        rev = (info(task, n)["rev"] or 1)
        stem, ext = os.path.splitext(n)
        dst = os.path.join(old, "%s.rev%d%s" % (stem, rev, ext))
        k = 2
        while os.path.exists(dst):
            dst = os.path.join(old, "%s.rev%d-%d%s" % (stem, rev, k, ext))
            k += 1
        os.rename(p, dst)
        idx.pop(n, None)
        moved.append((n, dst))
    if moved:
        log = idx.setdefault("_무효화", [])
        log.append({"때": now(), "기준": after, "사유": reason, "옮긴 것": [m[0] for m in moved]})
        save_index(task, idx)
    return moved


def revert(task, to, reason=""):
    """복귀 — `to` 단계의 rev 를 올리고 그 뒤 배턴을 전부 무효화한다.

    반려·검사 불통과로 되돌아갈 때 부른다. 반려 처리 절차 전체는 ⓪ §16-3.
    반환 — {'to', 'rev', 'moved'}
    """
    if to not in ORDER:
        raise ValueError("배턴 이름이 아니다: %r" % to)
    moved = invalidate(task, to, reason)
    i = info(task, to)
    if i["exists"]:
        idx = load_index(task)
        # ★ 2.32.4 — 색인 rev 와 머리줄 rev 중 **큰 쪽** + 1 (record 와 같다). 색인 rev(6)+1 로 머리줄(9)을 덮어
        #   rev 가 9→7 로 **내려갔고**, 머리줄에 적어 둔 결정 메모도 사라졌다 (2.32.3 시험). 옛 메모는 잇는다
        h_rev, h_note = None, ""
        if to.endswith(".md"):
            h_rev, _hd, _hdeps, h_note = parse_header(read_text(i["path"]))
        rev = max(i["rev"] or 1, h_rev or 0) + 1
        # ★ 앞 메모는 **한 겹** 잇는다 — 직전 복귀 사유(사용자 결정이 든)도 남긴다. 그 앞의 겹은 떼어 길이를 묶는다
        #   (전체 이력은 `_배턴.json` 「_무효화」에 있다 · 2.32.4 시험: 「복귀 — …」로 시작하는 메모를 건너뛰었다)
        old_note = (h_note or i.get("note") or "").strip().split(" · 앞 메모: ", 1)[0].strip()
        note = ("복귀 — " + reason) if reason else "복귀"
        if old_note:
            note += " · 앞 메모: " + old_note
        idx[to] = {
            "rev": rev,
            "date": now(),
            "deps": i["deps"],
            "note": note,
        }
        save_index(task, idx)
        if to.endswith(".md"):
            t = read_text(i["path"])
            rest = t.split("\n", 1)
            body = rest[1] if (rest and _HDR.search(rest[0]) and len(rest) > 1) else t
            _atomic_write(i["path"], make_header(rev, now(), i["deps"], note) + "\n" + body.lstrip("\n"))
    else:
        rev = None
    return {"to": to, "rev": rev, "moved": moved}
