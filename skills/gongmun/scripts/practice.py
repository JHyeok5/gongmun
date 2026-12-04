# -*- coding: utf-8 -*-
"""문서 관행 — 이 기관이 공문을 쓰는 방식을 **작업 폴더에서** 읽는다 (3.0).

    cli.py profile                         지금 값 — 항목 · 값 · 확정도 · 근거
    cli.py profile seed  [--apply]         「문서 관행」 절을 기본값(편람)으로 넣는다 — 새 작업 폴더
    cli.py profile adopt [--apply]         2.x 에서 쓰던 고정값을 「확정」으로 적는다 — 쓰던 작업 폴더의 3.0 이사
    cli.py profile set <항목> <값> [--why "<근거>"] [--apply]        값을 적는다(잠정)
    cli.py profile confirm <항목> [<값>] "<사용자 말>" [--apply]     사용자가 확인했다 → 확정(이때부터 어긋나면 막는다)
    cli.py profile build [--apply]         결재본을 재어 초안을 낸다 (measure.py)
    cli.py profile update                  결재가 난 뒤 다시 센다 — 승격 제안 · 관행이 바뀐 것 같은 자리

★ 왜 — 2.x 까지 검사는 한 기관의 값을 고정으로 들고 있었다(본문은 단어·어절로 끝낸다 · 줄 나눔은 어절 · 공문 날짜는
  고정폭 빈칸 · 칸은 세로 가운데 …). 그 기관에서는 맞지만, 다른 기관의 정상 문서를 막는다.
  3.0 부터 값은 **작업 폴더 `_설정.md` 의 「문서 관행」 절**에 있고, 스킬은 틀(`rules/practices.md` — 편람 기본값과
  쓸 수 있는 낱말)만 든다. 스킬을 갱신해도 그 절은 바뀌지 않는다.
★ 확정도가 검사의 세기를 정한다 — 확정(사용자가 확인)만 막고, 잠정(결재본 일부에서 읽음)·기본값(편람)은 알리기만 한다.
  확실하지 않은 관행으로 문서를 막지 않는다.
★ 엔진은 이 절을 읽기만 한다. 쓰는 것은 `profile` 명령뿐이고, 미리보기 → `--apply` 를 거친다.
  **확정으로 올리는 것은 사용자 말이 있어야 한다**(`confirm "<사용자 말>"`) — 결재가 났다고 칸 정렬까지 결재권자가 본 것은 아니다.
"""
import _enc  # noqa: F401  — 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import io
import os
import re

FORMAT = 1                     # 「문서 관행」 절의 형식 번호 — 절 제목의 「(형식 N)」
SEC = 14                       # `_설정.md` 절 번호
SEC_TITLE = "문서 관행"
LEVELS = ("확정", "잠정", "기본값")
FREE = "자유"                   # 판정하지 않는다 — 기준본(복제원)의 모양을 따른다
RULES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules", "practices.md")

# ── 2.x 가 고정으로 들고 있던 값 — **이사용**이다 ────────────────────────────────
#   3.0 전에 쓰던 작업 폴더는 「문서 관행」 절이 없다. 그 폴더의 검사가 조용히 느슨해지면 안 되므로,
#   절이 없고 과업이 이미 있는 폴더는 이 값을 「확정」으로 읽는다(전과 같게 막는다). `profile adopt` 가 이 값을
#   그 폴더의 `_설정.md` 에 적으면 이 표는 더 쓰이지 않는다. 새 폴더에는 적용하지 않는다.
LEGACY = {
    "줄 나눔": "어절", "최소 공백": "25%", "본문 종결": "단어·어절", "공문 날짜 빈칸": "고정폭",
    "날짜 0 표기": "안 붙임", "금액 한글 병기": "병기", "항목명 벌림": "붙여 씀", "셀 세로 정렬": "가운데",
    "금액 열 정렬": "오른쪽", "내용 열 정렬": "양쪽", "공문 표 글자 크기": "본문 −1pt", "항목 기호": "편람",
}
LEGACY_BASIS = "2.x 에서 쓰던 값"


def norm(v):
    """글을 견줄 꼴로 — 꾸밈(** `) 빼고 · 빈칸 하나로 · 전각 % 를 반각으로."""
    v = re.sub(r"\*\*|`|<br\s*/?>", "", str(v or ""))
    v = v.replace("\u3000", " ").replace("％", "%")
    v = re.sub(r"\s+", " ", v).strip()
    return re.sub(r"(\d)\s+%", r"\1%", v)


def note_text(v):
    """글로 적는 관행의 값 — **적은 그대로** 둔다: 줄바꿈만 빈칸으로, `|` 만 `/` 로. 겹친 빈칸·백틱을 건드리지 않는다 (3.0.3).

    ★ `norm` 은 값 낱말을 견주려고 빈칸을 하나로 줄인다. 글 관행에 그것을 쓰자 「붙임  ○○ 1부.  끝.」의 두 칸이 한 칸이 됐다
      (PC 이사 — 같은 줄의 「공백 2칸」 설명과 예시가 어긋났다).
    """
    return re.sub(r"[\r\n]+", " ", str(v or "")).replace("|", "/").strip()


def _vkey(v):
    """값 낱말의 열쇠 — 빼기표(- – — −)를 하나로 본다. 「본문 -1pt」 와 「본문 −1pt」 는 같은 값이다."""
    return norm(v).replace("-", "−").replace("–", "−").replace("—", "−")


def _table(text):
    """마크다운 표의 줄들 → [칸 목록] (머리줄·구분줄 포함 · 코드 울타리 안은 뺀다)."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    rows = []
    for ln in text.splitlines():
        ln = ln.strip()
        if ln.startswith("|") and ln.endswith("|") and len(ln) > 2:
            rows.append([c.strip() for c in ln[1:-1].split("|")])
    return rows


def _data_rows(text, head):
    """머리줄의 첫 칸이 head 인 표의 값 줄들."""
    out, on = [], False
    for c in _table(text):
        if norm(c[0]) == head:
            on = True
            continue
        if not on or re.match(r"^[-: ]+$", c[0] or "-"):
            continue
        out.append(c)
    return out


_CATALOG = None


def catalog():
    """`rules/practices.md` → {항목: {"default", "vocab": [낱말], "range": (lo, hi)|None, "basis", "what"}} (적힌 순서)."""
    global _CATALOG
    if _CATALOG is None:
        cat = {}
        text = io.open(RULES, encoding="utf-8").read()
        for c in _data_rows(text, "항목"):
            if len(c) < 5:
                continue
            vocab, rng = [], None
            for tok in norm(c[2]).split(" / "):
                m = re.match(r"^(\d+)%\s*~\s*(\d+)%$", tok)
                if m:
                    rng = (int(m.group(1)), int(m.group(2)))
                elif tok:
                    vocab.append(tok)
            cat[norm(c[0])] = {"default": norm(c[1]), "vocab": vocab, "range": rng,
                               "basis": "" if norm(c[3]) in ("−", "—", "-", "") else norm(c[3]), "what": norm(c[4])}
        _CATALOG = cat
    return _CATALOG


def valid(key, value):
    """그 항목에 쓸 수 있는 값이면 견줄 꼴로, 아니면 None."""
    it = catalog().get(norm(key))
    v = norm(value)
    if it is None or not v:
        return None
    for tok in it["vocab"]:
        if _vkey(tok) == _vkey(v):
            return tok
    m = re.match(r"^(\d+)%$", v)
    if m and it["range"] and it["range"][0] <= int(m.group(1)) <= it["range"][1]:
        return v
    return None


def vocab_text(key):
    it = catalog().get(norm(key))
    if not it:
        return ""
    return " / ".join((["%d%% ~ %d%%" % it["range"]] if it["range"] else []) + it["vocab"])


# ── 읽기 ───────────────────────────────────────────────────────────────────
def _section(text):
    """(절 전체, 시작, 끝) — `## 14. 문서 관행 …` 부터 다음 `## ` 앞까지. 없으면 (None, -1, -1)."""
    m = re.search(r"^##\s*%d\.[^\n]*\n(.*?)(?=^##\s|\Z)" % SEC, text, re.S | re.M)
    if not m:
        return None, -1, -1
    return m.group(0), m.start(), m.end()


class Profile(object):
    """한 작업 폴더의 문서 관행. `rule(항목)` → (값, 확정도)."""

    def __init__(self):
        self.path = None           # `_설정.md` (없으면 None)
        self.present = False       # 「문서 관행」 절이 있나
        self.format = None         # 절의 형식 번호
        self.rows = {}             # 표의 항목 → {"값", "확정도", "근거"}   (틀에 있는 항목 · 읽힌 값)
        self.notes = {}            # 틀에 없는 항목 — 글로 적는 관행 (코드가 판정하지 않는다)
        self.bad = []              # [(항목, 적힌 값, 까닭)] — 못 읽은 줄
        self.legacy = False        # 절이 없는 2.x 폴더 — LEGACY 를 확정으로 읽는다
        self.newer = False         # 이 엔진이 모르는 새 형식 — 읽지 않고 알린다

    def rule(self, key):
        key = norm(key)
        it = catalog().get(key)
        if it is None:
            return FREE, "기본값"
        r = self.rows.get(key)
        if r is not None:
            return r["값"], r["확정도"]
        if self.legacy and key in LEGACY:
            return valid(key, LEGACY[key]) or norm(LEGACY[key]), "확정"
        return it["default"], "기본값"

    def value(self, key):
        return self.rule(key)[0]

    def blocks(self, key):
        """어긋나면 막는가 — 확정이고 값이 「자유」가 아닐 때만."""
        v, lv = self.rule(key)
        return lv == "확정" and v != FREE

    def judged(self, key):
        """판정하는가 — 값이 「자유」가 아니면 본다(막든 알리든)."""
        return self.value(key) != FREE

    def tag(self, key):
        """검사 줄 끝에 붙일 말 — 「(문서 관행 · 확정)」"""
        v, lv = self.rule(key)
        if self.legacy and norm(key) not in self.rows:
            return "(2.x 값 · 이사 전)"
        return "(문서 관행 「%s」 · %s)" % (norm(key), lv)

    def table(self):
        """[(항목, 값, 확정도, 근거)] — 틀의 순서 · 틀에 없는 글 관행은 뒤에."""
        out = []
        for k, it in catalog().items():
            v, lv = self.rule(k)
            r = self.rows.get(k)
            basis = r["근거"] if r else (LEGACY_BASIS + " — 아직 이 폴더에 적지 않았다" if (self.legacy and k in LEGACY)
                                       else (it["basis"] or "편람이 정하지 않는다"))
            out.append((k, v, lv, basis))
        for k, r in self.notes.items():
            out.append((k, r["값"], r["확정도"], r["근거"]))
        return out


def load(root=None, path=None, has_tasks=None):
    """작업 폴더의 문서 관행을 읽는다. 파일이 없거나 절이 없어도 Profile 을 준다(기본값).

    has_tasks — 절이 없는 폴더가 「쓰던 폴더」인지 가르는 데 쓴다(없으면 filing 으로 본다). 과업이 이미 있으면
    2.x 에서 쓰던 폴더다 → LEGACY 를 확정으로 읽어 전과 같게 막는다.
    """
    p = Profile()
    if path is None and root:
        import filing
        path = filing.settings_path(root)
    if not path or not os.path.isfile(path):
        return p
    p.path = path
    try:
        text = io.open(path, encoding="utf-8").read()
    except OSError:
        return p
    sec, _a, _b = _section(text)
    if sec is None:
        if has_tasks is None:
            has_tasks = _has_tasks(root or os.path.dirname(path))
        p.legacy = bool(has_tasks)
        return p
    p.present = True
    m = re.search(r"\(\s*형식\s*(\d+)\s*\)", sec.split("\n", 1)[0])
    p.format = int(m.group(1)) if m else 1
    if p.format > FORMAT:
        p.newer = True             # 모르는 새 형식 — 값을 지어내지 않는다. 기본값으로 돌고 doctor 가 알린다
        return p
    for c in _data_rows(sec, "항목"):
        if len(c) < 2:
            continue
        k, raw_v = norm(c[0]), c[1]
        lv = norm(c[2]) if len(c) > 2 else ""
        basis = norm(c[3]) if len(c) > 3 else ""
        if not k:
            continue
        if lv not in LEVELS:
            lv_bad = lv
            lv = "잠정"            # 확정도를 못 읽으면 막지 않는 쪽으로
            if lv_bad:
                p.bad.append((k, lv_bad, "확정도는 %s 중 하나다 — 「잠정」으로 읽었다" % " · ".join(LEVELS)))
        if k not in catalog():
            p.notes[k] = {"값": note_text(raw_v), "확정도": lv, "근거": basis}
            continue
        v = valid(k, raw_v)
        if v is None:
            p.bad.append((k, norm(raw_v), "쓸 수 있는 값이 아니다 — %s" % vocab_text(k)))
            continue               # 못 읽은 항목은 틀의 기본값으로 돈다(막지 않는다)
        p.rows[k] = {"값": v, "확정도": lv, "근거": basis}
    return p


def _has_tasks(root):
    """이 폴더에 과업(결재 건)이 이미 있나 — 있으면 3.0 전에 쓰던 폴더다. 하나 찾으면 바로 멈춘다."""
    try:
        import baton
        import filing
        stores = filing.store_names(root)
        top = os.path.abspath(root)
        for r, ds, _fs in os.walk(root):
            ds[:] = [d for d in ds if not filing.is_ref_dir(d) and d not in (baton.WORK, filing.ATTACH)
                     and d not in filing.SKIP_DIRS and not d.startswith(".")
                     and not (d in stores and os.path.abspath(r) == top)]
            for d in ds:
                if filing.parse_label(d) is not None:
                    return True
    except Exception:                                        # noqa: BLE001
        pass
    return False


def legacy_profile():
    """2.x 고정값을 확정으로 읽는 Profile — 절이 없는 쓰던 폴더와 같다(시험 · 이사 전)."""
    p = Profile()
    p.legacy = True
    return p


def for_file(path):
    """산출물(또는 그 폴더) 경로에서 위로 올라가며 `_설정.md` 를 찾아 그 관행을 읽는다(검사·엔진용). 못 찾으면 기본값.

    ★ `GONGMUN_PRACTICE` — 시험용 덮어쓰기. `2x` 면 2.x 고정값을 확정으로, `free` 면 빈 사용자 층(기본값)으로 읽는다.
    """
    ov = os.environ.get("GONGMUN_PRACTICE")
    if ov == "2x":
        return legacy_profile()
    if ov == "free":
        return Profile()
    try:
        import filing
        cur = os.path.abspath(path)
        if not os.path.isdir(cur):
            cur = os.path.dirname(cur)
        for _ in range(10):
            for cand in (os.path.join(cur, filing.SET_DIR, "_설정.md"), os.path.join(cur, "_설정.md")):
                if os.path.isfile(cand):
                    root = cur if os.path.basename(cur) != filing.SET_DIR else os.path.dirname(cur)
                    return load(root, path=cand)
            nxt = os.path.dirname(cur)
            if not nxt or nxt == cur:
                break
            cur = nxt
    except Exception:                                        # noqa: BLE001
        pass
    return Profile()


# ── 쓰기 — `profile` 명령만 부른다 ──────────────────────────────────────────
SEC_HEAD = (
    "이 기관이 공문을 쓰는 방식이다. **스킬이 아니라 이 폴더의 것**이라 스킬을 갱신해도 바뀌지 않는다.\n"
    "값은 항목마다 정해진 낱말 중 하나여야 한다(`cli.py profile` 이 쓸 수 있는 값을 보여 준다). 「자유」는 판정하지 않는다는 뜻이다.\n"
    "확정도 — **확정**(사용자가 확인했다 · 어긋나면 막는다) · **잠정**(결재본 일부에서 읽었다 · 알리기만) · **기본값**(편람 · 알리기만).\n"
    "고칠 때는 `cli.py profile set` · `profile confirm` 을 쓴다. 손으로 고쳐도 되지만 값 낱말을 지킨다.\n")


def _nl(raw):
    return "\r\n" if raw.count("\r\n") > raw.count("\n") / 2 else "\n"


def section_text(rows, notes=None):
    """[(항목, 값, 확정도, 근거)] → 절 글."""
    out = ["## %d. %s (형식 %d)" % (SEC, SEC_TITLE, FORMAT), "", SEC_HEAD.rstrip("\n"), "",
           "| 항목 | 값 | 확정도 | 근거 |", "|---|---|---|---|"]
    cell = lambda x: str(x).replace("|", "/").replace("\n", " ").strip()
    for k, v, lv, basis in rows:
        out.append("| %s | %s | %s | %s |" % (cell(k), cell(v), cell(lv), cell(basis)))
    for k, r in (notes or {}).items():
        out.append("| %s | %s | %s | %s |" % (cell(k), cell(r["값"]), cell(r["확정도"]), cell(r["근거"])))
    return "\n".join(out) + "\n"


def _log_change(text, what, basis, day):
    """§9 변경 기록 표 끝에 한 줄 — 절이 없으면 그대로 둔다."""
    m = re.search(r"^##\s*9\.[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if not m:
        return text
    body = m.group(1)
    lines = body.rstrip("\n").split("\n")
    last = max((i for i, l in enumerate(lines) if l.strip().startswith("|")), default=None)
    if last is None:
        return text
    lines.insert(last + 1, "| %s | %s | %s |" % (day, what.replace("|", "/"), basis.replace("|", "/")))
    tail = body[len(body.rstrip("\n")):]
    return text[:m.start(1)] + "\n".join(lines) + tail + text[m.end(1):]


def write(root, updates, note, day=None, path=None, drop=()):
    """`_설정.md` 의 「문서 관행」 절을 고친다 → (경로, [바뀐 줄 설명]).

    updates — {항목: (값, 확정도, 근거)}. 절이 없으면 틀의 모든 항목을 세워 넣는다(적지 않은 항목은 지금 읽히는 값 그대로).
    note    — §9 변경 기록에 남길 말.
    """
    if path is None:
        import filing
        path = filing.settings_path(root)
    if not path or not os.path.isfile(path):
        raise IOError("`_설정.md` 가 없다 — 작업 폴더를 먼저 세운다(`setup --check`)")
    day = day or datetime.date.today().isoformat()
    raw = io.open(path, encoding="utf-8", newline="").read()
    nl = _nl(raw)
    text = raw.replace("\r\n", "\n")
    prof = load(root, path=path)
    rows, changed = [], []
    ups = {norm(k): v for k, v in updates.items()}
    for k, v, lv, basis in prof.table()[:len(catalog())]:
        cur = prof.rows.get(k)
        if k in ups:
            nv, nlv, nb = ups[k]
            nv2 = valid(k, nv)
            if nv2 is None:
                raise ValueError("「%s」에 쓸 수 없는 값이다: %r — %s" % (k, nv, vocab_text(k)))
            if nlv not in LEVELS:
                raise ValueError("확정도는 %s 중 하나다: %r" % (" · ".join(LEVELS), nlv))
            if (cur is None) or (cur["값"], cur["확정도"]) != (nv2, nlv):
                changed.append("%s — %s(%s) → %s(%s)" % (k, v, lv if cur else lv + "·안 적힘", nv2, nlv))
            rows.append((k, nv2, nlv, nb or basis))
        else:
            rows.append((k, v, lv, basis if cur else (catalog()[k]["basis"] or "편람이 정하지 않는다") if not prof.legacy else basis))
    notes = dict(prof.notes)
    for k in list(ups):
        if k not in catalog():                               # 글로 적는 관행 — 값 낱말을 따지지 않는다
            nv, nlv, nb = ups[k]
            if nlv not in LEVELS:
                raise ValueError("확정도는 %s 중 하나다: %r" % (" · ".join(LEVELS), nlv))
            if notes.get(k, {}).get("값") != note_text(nv) or notes.get(k, {}).get("확정도") != nlv:
                changed.append("%s — %s(%s)" % (k, note_text(nv), nlv))
            notes[k] = {"값": note_text(nv), "확정도": nlv, "근거": nb}
    for k in drop:
        if notes.pop(norm(k), None) is not None:
            changed.append("%s — 지움" % norm(k))
    sec_new = section_text(rows, notes)
    sec, a, b = _section(text)
    if sec is None:
        text = text.rstrip("\n") + "\n\n" + sec_new
        if not changed:
            changed.append("「문서 관행」 절을 세웠다")
    else:
        text = text[:a] + sec_new + ("\n" if text[b:].strip() else "") + text[b:].lstrip("\n")
    if changed:
        keys = [c.split(" — ")[0] for c in changed]
        text = _log_change(text, note, "`profile` · " + (" · ".join(keys) if len(keys) <= 3 else "%d개 항목" % len(keys)), day)
        with io.open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("\n", nl))
    return path, changed


def seed_rows():
    """새 작업 폴더의 첫 값 — 틀의 기본값."""
    return {k: (it["default"], "기본값", it["basis"] or "편람이 정하지 않는다") for k, it in catalog().items()}


def adopt_rows(day):
    """쓰던 작업 폴더의 3.0 이사 — 2.x 고정값을 확정으로."""
    return {k: (v, "확정", "%s · 3.0 이사 %s" % (LEGACY_BASIS, day)) for k, v in LEGACY.items()}


def ensure(root):
    """과업이 아직 없는 새 작업 폴더면 「문서 관행」 절을 기본값으로 세워 둔다(조용히). 쓰던 폴더는 건드리지 않는다.

    첫 과업을 만들기 전에 부른다 — 절이 없는 채로 과업이 생기면 「쓰던 폴더」로 읽혀 2.x 값이 걸린다.
    """
    try:
        prof = load(root)
        if prof.path and not prof.present and not prof.legacy:
            write(root, seed_rows(), "문서 관행 — 기본값으로 세움(새 작업 폴더)")
            return True
    except Exception:                                        # noqa: BLE001
        pass
    return False


# ── 명령 ───────────────────────────────────────────────────────────────────
def _show(prof, out):
    if not prof.path:
        out("`_설정.md` 가 없다 — 문서 관행은 기본값(편람)으로 돈다. 작업 폴더를 세우면 절이 생긴다")
    elif prof.newer:
        out("⚠ 「문서 관행」 절이 형식 %s 이다 — 이 스킬은 형식 %d 까지 읽는다. 스킬을 갱신한다(그때까지 기본값으로 돈다 · 절은 건드리지 않는다)"
            % (prof.format, FORMAT))
    elif prof.legacy:
        out("★ 3.0 전에 쓰던 작업 폴더다 — 「문서 관행」 절이 아직 없다. 지금은 2.x 고정값을 확정으로 읽어 **전과 같게** 막는다")
        out("  `profile adopt` 로 그 값을 이 폴더의 `_설정.md` 에 적는다 → 그 뒤로는 이 폴더에서 고친다")
    elif not prof.present:
        out("「문서 관행」 절이 아직 없다 — 기본값(편람)으로 돈다. `profile seed --apply` 로 세운다")
    out("")
    out("| 항목 | 값 | 확정도 | 근거 |")
    out("|---|---|---|---|")
    for k, v, lv, basis in prof.table():
        out("| %s | %s | %s | %s |" % (k, v, lv, basis))
    n_block = sum(1 for k in catalog() if prof.blocks(k))
    out("")
    out("막는 항목 %d개(확정 · 자유 아님) · 알리기만 %d개 · 판정 안 함 %d개" % (
        n_block, sum(1 for k in catalog() if prof.judged(k) and not prof.blocks(k)),
        sum(1 for k in catalog() if not prof.judged(k))))
    for k, v, why in prof.bad:
        out("⚠ 못 읽은 줄 — %s = %r · %s" % (k, v, why))


def run(root, args, out=print):
    a = list(args)
    apply = "--apply" in a
    a = [x for x in a if x != "--apply"]
    why = None
    if "--why" in a:
        i = a.index("--why")
        why = a[i + 1] if i + 1 < len(a) else ""
        del a[i:i + 2]
    sub = a[0] if a else ""
    day = datetime.date.today().isoformat()
    prof = load(root)
    if sub in ("", "show"):
        _show(prof, out)
        return 0
    if sub in ("build", "update"):
        import measure
        return measure.run(root, sub, a[1:], apply, out)
    if not prof.path:
        out("`_설정.md` 가 없다 — 작업 폴더를 먼저 세운다(`setup --check`)")
        return 1
    if prof.newer:
        out("「문서 관행」 절이 이 스킬이 모르는 형식(%s)이다 — 쓰지 않는다. 스킬을 갱신한다" % prof.format)
        return 1
    if sub == "seed":
        if prof.present:
            out("「문서 관행」 절이 이미 있다 — 그대로 둔다"); return 0
        if prof.legacy:
            out("3.0 전에 쓰던 작업 폴더다 — `profile adopt` 를 쓴다(기본값으로 세우면 지금 막던 검사가 알리기만 하게 된다)")
            return 1
        ups, note = seed_rows(), "문서 관행 — 기본값으로 세움"
    elif sub == "adopt":
        ups = {k: v for k, v in adopt_rows(day).items() if k not in prof.rows}
        if not ups:
            out("이미 다 적혀 있다 — 할 일이 없다"); return 0
        note = "문서 관행 — 2.x 고정값을 확정으로 적음(3.0 이사)"
    elif sub == "set":
        if len(a) < 3:
            out("사용 — profile set <항목> <값> [--why \"<근거>\"] [--apply]"); return 2
        k = norm(a[1])
        if k in catalog() and valid(k, a[2]) is None:
            out("「%s」에 쓸 수 없는 값이다: %r" % (k, a[2])); out("  쓸 수 있는 값 — %s" % vocab_text(k)); return 2
        ups = {k: (a[2], "잠정", why or "손으로 적음 %s" % day)}
        note = "문서 관행 — %s = %s (잠정)" % (k, norm(a[2]) if k in catalog() else note_text(a[2]))
    elif sub == "confirm":
        if len(a) < 3:
            out("사용 — profile confirm <항목> [<값>] \"<사용자 말>\" [--apply]")
            out("  확정은 사용자 말이 있어야 한다 — 확정된 항목은 어긋나면 막는다"); return 2
        k = norm(a[1])
        val, words = (a[2], a[3]) if len(a) > 3 else (prof.value(k), a[2])
        if not words.strip():
            out("사용자 말이 비었다 — 확정하지 않는다"); return 2
        if k in catalog() and valid(k, val) is None:
            out("「%s」에 쓸 수 없는 값이다: %r" % (k, val)); out("  쓸 수 있는 값 — %s" % vocab_text(k)); return 2
        ups = {k: (val, "확정", "사용자 확인 %s — 「%s」" % (day, words.strip()[:60]))}
        note = "문서 관행 — %s = %s 확정" % (k, norm(val) if k in catalog() else note_text(val))
    elif sub == "drop":
        if len(a) < 2 or norm(a[1]) in catalog():
            out("사용 — profile drop <글로 적은 항목> [--apply] (틀에 있는 항목은 지우지 않는다 — 값을 「자유」로 둔다)"); return 2
        if not apply:
            out("미리보기 — 「%s」 줄을 지운다. 지우려면 `--apply`" % norm(a[1])); return 0
        path, ch = write(root, {}, "문서 관행 — %s 지움" % norm(a[1]), drop=[a[1]])
        out("\n".join("  " + c for c in ch) or "그런 줄이 없다"); return 0
    else:
        out(__doc__.split("★")[0].rstrip()); return 2
    # 미리보기 · 적용
    for k, (v, lv, basis) in ups.items():
        cv, clv = prof.rule(k)
        out("  %s — %s(%s) → %s(%s)%s" % (norm(k), cv, clv, norm(v) if norm(k) in catalog() else note_text(v), lv,
                                          "  ← 이때부터 어긋나면 막는다" if lv == "확정" and norm(v) != FREE and not prof.blocks(k) else ""))
    if not apply:
        out("\n미리보기다 — 적으려면 같은 명령에 `--apply`")
        return 0
    try:
        path, ch = write(root, ups, note, day=day)
    except (ValueError, IOError) as e:
        out("❌ %s" % e); return 2
    out("✔ `%s` 의 「문서 관행」 절에 적었다 — %d줄" % (os.path.basename(path), len(ch)))
    return 0
