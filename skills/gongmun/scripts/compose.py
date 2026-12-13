# -*- coding: utf-8 -*-
"""서식 입히기(compose) — 같은 종류의 결재본이 없을 때, **다른 결재본의 서식**에 원고를 얹어 짓는다 (3.2).

    BUILDS = [
        dict(source="<서식원>.hwpx", output="붙임문서/<문서명>.hwpx", compose="B. 붙임문서"),
        dict(source="<서식원>.hwpx", output="붙임문서/<문서명>.hwpx", compose="B. 붙임문서",
             edit=edit_붙임, keep=("<서식원 글 중 그대로 둘 것>",)),
    ]

## 왜

복제(clone)는 같은 종류의 결재본이 있을 때 가장 좋다 — 구성·분량·말투까지 같이 온다. 같은 종류가 없으면
복제할 것이 없다. 그때 다른 종류 결재본의 **겉모습**(쪽·글꼴·단계마다 들여쓰기·장 머리 상자·표 모양·빈 줄 자리)만
빌리고, **글과 구성은 전부 원고에서** 가져와 새로 짓는다. 서식원(서식을 빌려 온 문서)의 글은 한 줄도 남기지 않는다.

## 무엇을 하나

1. 서식원의 최상위 문단을 갈래로 나눈다 — 제목 · 장 머리 상자 · 단계 기호(Ⅰ. 1. □ 가. 1) ○ - ※ …) · 글 ·
   붙임 줄 · 빈 줄 · 표. 갈래마다 **본(원형)** 문단을 하나 이상 잡는다
2. 원고 절(`## B. …`)을 줄마다 갈래로 나눈다 — 같은 규칙(`study.LEVELS`)이다
3. 줄마다 같은 갈래의 본을 복제해 글을 쓴다. 본에 없는 갈래는 **같은 깊이의 갈래**로 대신하고 알린다
   - 앞 빈칸·기호 뒤 빈칸은 본의 것을 쓴다(들여쓰기·내어쓰기 값이 본에 맞춰져 있다). 기호 자체는 원고 그대로
   - 글자 모양은 본에서 자리별로 뽑는다 — 기호 · 이름표(「목적:」의 「목적」) · 쌍점 · 나머지
4. 빈 줄은 서식원이 그 갈래 앞에 두던 만큼만 둔다 — 원고의 빈 줄은 쓰지 않는다
5. 표는 서식원 표를 본떠 머리행·본문행·끝행을 다시 짓는다. 칸 폭은 표 폭을 지키며 글 양에 맞춰 나눈다
6. 첫 문단(쪽 설정이 든 문단)과 끝 덩어리(공문의 「끝.」 뒤)는 그 자리에 둔다
7. 다 지은 뒤 **서식원 글이 남았는지** 본다 — 남으면 빌드를 멈춘다(`leaks`)

## 하지 않는 것

- 말을 고치거나 줄이지 않는다 — 글은 원고 그대로다. 분량은 ① 원고에서 정한다
- 기호를 바꾸지 않는다 — 원고가 「1)」 이면 서식원이 「○」 이어도 글은 「1)」 이다(모양만 빌린다)
"""
import _enc  # noqa: F401  한글 인코딩 고정
import copy
import io
import os
import re
import sys
import zipfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import study as S  # noqa: E402

HANGUL_ORD = "가나다라마바사아자차카타파하"
ROMAN = "ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ"
# 한 줄의 머리 — (앞 빈칸)(기호)(뒤 빈칸). 갈래는 study.LEVELS 가 정하고, 여기서는 자리만 자른다
HEAD = re.compile(
    r"^([ 　\t]*)("
    r"[" + ROMAN + r"]\s*[.．]?"
    r"|\d{1,2}\s*[.．)]"
    r"|[" + HANGUL_ORD + r"]\s*[.．)]"
    r"|[(（]\s*(?:\d{1,2}|[" + HANGUL_ORD + r"])\s*[)）]"
    r"|붙\s*임"
    r"|[□○❍◦◯◇◆\-‐–·ㆍ•※▪■●◎◈▫-]"
    r")([ 　\t]*)")
COLON = re.compile(r"^([^:：\s][^:：]{0,14}?)(\s*[:：][ 　]*)(.*)$", re.S)
HEADFIELD = re.compile(r"^(제\s*목|수\s*신\s*자?|\(?경\s*유\)?)\s*[:：]\s*(.+)$")
NOTE = {"※", "<>"}                       # 깊이가 없는 갈래 — 깊이 대신하기에 끼지 않는다
FLAT = NOTE | {"붙임", "붙임+", "글", "제목", "빈", "표", "표지", "머리", "표0"}
APPR_MARKS = ("협조자", "생산등록번호", "결재일", "등록일", "공개구분")     # 검사 ⑪ 과 같은 표지
SUM_WORDS = ("합계", "소계", "총계", "누계", "총액", "계", "합")


class ComposeError(ValueError):
    """서식 입히기를 멈춘 까닭 — 빌드가 「❌ …」 로 알리고 산출물을 쓰지 않는다."""


def _norm(s):
    return re.sub(r"[\s　·•\-–—]+", "", s or "")


# ── 원고 읽기 ────────────────────────────────────────────────
def manuscript(md_path, head):
    """원고에서 `## <head>` 절을 읽어 [(종류, 값)] — ("줄", 글) · ("표", [[칸…]…]).

    인용(>) · 주석(<!-- -->) · 가로줄 · 빈 줄은 건너뛴다. 제목 표식(`### `)과 `**`·`` ` `` 는 벗긴다.
    표의 `<br>` 은 칸 안 줄바꿈 — 칸 안에서 문단을 나눈다.
    """
    with io.open(md_path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    s = next((i for i, l in enumerate(lines) if l.startswith("## ") and head in l), None)
    if s is None:
        raise ComposeError("원고에 「%s」 절이 없다 — BUILDS 의 compose= 에는 원고 `## ` 제목 글자를 쓴다" % head)
    e = next((i for i in range(s + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    items, tbl, in_cmt = [], None, False

    def flush():
        nonlocal tbl
        if tbl:
            items.append(("표", tbl))
        tbl = None

    for l in lines[s + 1:e]:
        st = l.strip()
        if in_cmt:
            if "-->" in st:
                in_cmt = False
            continue
        if st.startswith("<!--"):
            if "-->" not in st:
                in_cmt = True
            continue
        if not st or st.startswith(">") or re.match(r"^(-{3,}|\*{3,}|_{3,})$", st):
            flush()
            continue
        if st.startswith("|"):
            cells = [c.strip() for c in st.strip().strip("|").split("|")]
            if cells and all(re.match(r"^:?-{2,}:?$", c) for c in cells if c) and any(cells):
                continue
            cells = [re.sub(r"\*\*|`", "", c) for c in cells]
            tbl = (tbl or []) + [[re.split(r"<br\s*/?>", c) for c in cells]]
            continue
        flush()
        st = re.sub(r"^#{1,6}\s+", "", st)
        st = re.sub(r"\*\*|`", "", st)
        st = re.sub(r"<br\s*/?>", "\n", st)
        items.append(("줄", st))
    flush()
    if not items:
        raise ComposeError("원고 「%s」 절이 비었다 — 지을 글이 없다" % head)
    return items


def kind_of(text, prev=None):
    """한 줄의 갈래 — study.LEVELS 의 기호 · 「붙임」 · 「붙임+」(붙임 다음 번호 줄) · 「글」."""
    s = (text or "").strip()
    if S.ATTACH.match(s):
        return "붙임"
    if prev in ("붙임", "붙임+") and re.match(r"^\d{1,2}\s*[.．]", s):
        return "붙임+"
    _i, m = S.level_of(s)
    return m or "글"


def _rank_order(kinds):
    """깊이 있는 갈래를 처음 나온 차례로 — 맨 위 단계가 먼저 나온다."""
    seen = []
    for k in kinds:
        base = k[2:] if k.startswith("상자") else k
        if base in FLAT or k in seen:
            continue
        seen.append(k)
    return seen


# ── 서식원 읽기 ──────────────────────────────────────────────
def _charmap(E, p):
    out = []
    for r in p.findall("hp:run", E.NS):
        cp = r.get("charPrIDRef")
        for t in r.findall("hp:t", E.NS):
            for c in E.txt(t):
                out.append((c, cp))
    return out


def _cp_at(cm, i, default=None):
    if not cm:
        return default
    return cm[max(0, min(i, len(cm) - 1))][1]


class Proto(object):
    """갈래 하나의 본 — 문단 사본과 자리별 글자 모양."""

    def __init__(self, E, p, kind, auto=False):
        self.E, self.kind, self.auto = E, kind, auto
        self.para = p
        self.tables = [t for r in p.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)]
        text = E.raw(p)
        cm = _charmap(E, p)
        self.text = text
        m = HEAD.match(text) if (kind not in ("글", "제목", "<>", "빈", "표") and not kind.startswith("상자")) else None
        if m is None:
            m0 = re.match(r"^([ 　\t]*)", text)
            self.lead, self.marker, self.gap = m0.group(1), "", ""
            b = m0.end()
        else:
            self.lead, self.marker, self.gap = m.group(1), m.group(2), m.group(3)
            b = m.end()
        first = _cp_at(cm, len(self.lead), p.findall("hp:run", E.NS)[0].get("charPrIDRef")
                       if p.findall("hp:run", E.NS) else "0")
        self.cp_head = first
        self.cp_body = _cp_at(cm, b, first)
        body = text[b:]
        c = COLON.match(body)
        self.colon = bool(c) and len(c.group(1)) <= 15
        if self.colon:
            ci = b + c.start(2) + c.group(2).find(":") if ":" in c.group(2) else b + c.start(2)
            self.cp_label = _cp_at(cm, b, first)
            self.cp_colon = _cp_at(cm, ci, self.cp_label)
            self.cp_rest = _cp_at(cm, b + c.start(3), self.cp_colon)
        else:
            self.cp_label = self.cp_colon = self.cp_rest = self.cp_body

    # 이름표를 굵게 쓰는 본에 이름표 없는 줄을 쓰면 보통 글씨(나머지 자리)로 쓴다
    def plain_cp(self):
        return self.cp_rest if self.colon else self.cp_body


def _squeezed(E, cid):
    c = E.live_cp().get(str(cid))
    if c is None:
        return False
    ra, sp = c.find(E.QH("ratio")), c.find(E.QH("spacing"))
    r = int(ra.get("hangul") or 100) if ra is not None else 100
    g = int(sp.get("hangul") or 0) if sp is not None else 0
    return g < -8 or r < 95


def _ew(t):
    """글 폭(글자 단위) — 한글 글꼴에서 ○·※·「」 같은 모호 폭 글자는 온 글자다(ems 는 반 글자로 센다)."""
    import unicodedata
    return sum(0.25 if ch == "\u3000" else 1.0 if unicodedata.east_asian_width(ch) in ("W", "F", "A") else 0.55 for ch in t)


def _margins(E, pp_id):
    """(왼쪽 여백, 들여쓰기, 직속 margin 인가) — `derive_parapr` 에 넘기는 단위로(hp:case 값). 직속 margin(형식 1.2)은 ×2 단위다."""
    pp = E.live_pp().get(str(pp_id))
    if pp is None:
        return 0, 0, False
    case = next((c for c in pp.iter(E.Q("case"))), None)
    mg = case.find(E.QH("margin")) if case is not None else None
    direct = mg is None
    if mg is None:
        mg = pp.find(E.QH("margin"))
    if mg is None:
        return 0, 0, False
    vals = {c.tag.split("}")[-1]: int(c.get("value") or 0) for c in mg}
    return vals.get("left", 0), vals.get("intent", 0), direct


def _align_p(E, pr):
    pp = E.live_pp().get(pr.para.get("paraPrIDRef"))
    a = pp.find(E.QH("align")) if pp is not None else None
    return a.get("horizontal") if a is not None else None


def title_cell(E, tbl):
    """표지 표에서 제목 칸 — 글자가 가장 큰 칸, 같으면 글이 긴 칸. 빈 칸은 고르지 않는다."""
    cps = E.live_cp()
    best, key = None, None
    for tc in tbl.iter(E.Q("tc")):
        tx = "".join(E.txt(y) for y in tc.iter(E.Q("t"))).strip()
        if not tx:
            continue
        r = tc.find(".//hp:run", E.NS)
        c = cps.get(r.get("charPrIDRef")) if r is not None else None
        h = int(c.get("height") or 0) if c is not None else 0
        k = (h, len(tx))
        if key is None or k > key:
            best, key = tc, k
    return best


class Style(object):
    """서식원 한 벌의 갈래별 본 · 빈 줄 규칙 · 첫 문단 · 끝 덩어리."""

    def __init__(self, E):
        self.E = E
        ps = E.tops()
        if not ps:
            raise ComposeError("서식원에 문단이 없다")
        self.p0 = ps[0]
        try:
            auto = S._auto_heads(E.LOADED_FILE) if E.LOADED_FILE else {}
        except Exception:
            auto = {}
        if not auto:
            auto = self._auto_from_header()
        self.auto = auto
        seq = []                                    # [(갈래, 문단)]
        prev = None
        end_i = None
        for i, p in enumerate(ps):
            k = self._kind(p, prev, first=(i == 0 or all(kk == "빈" for kk, _ in seq[1:])))
            seq.append((k, p))
            if k != "빈":
                prev = k
            if re.search(r"끝\s*\.\s*$", E.raw(p).strip()):
                end_i = i
        self.seq = seq
        # 끝 덩어리 — 「끝.」 뒤 전부(공문의 발신·결재 자리). 「끝.」이 없으면 쪽 설정·조판 부호를 품은 끝 문단만
        if end_i is not None:
            self.tail = [p for _k, p in seq[end_i + 1:]]
            self.body = seq[1:end_i + 1]
        else:
            j = len(seq)
            while j > 1 and self._structural(seq[j - 1][1]):
                j -= 1
            self.tail = [p for _k, p in seq[j:]]
            self.body = seq[1:j]
        self.protos = {}
        self.blank_any = None
        self.p0_strip = seq[0][0] == "표0"
        p0_tbls = [t for r in self.p0.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)]
        # 첫 문단이 쪽 설정과 **자료 표**를 함께 품었다 — 그 표는 본으로만 쓰고 그 자리에서 뺀다.
        #   표지·공문 머리표 뒤에 표가 더 있으면 그것도 자료 표다
        self.p0_data = p0_tbls if self.p0_strip else [t for t in p0_tbls[1:] if not S._head_table(t)]
        for keep_t in self.p0_data:
            q = copy.deepcopy(self.p0)
            keep_q = [t for r in q.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)][p0_tbls.index(keep_t)]
            for r in list(q.findall("hp:run", E.NS)):
                for c in list(r):
                    if c is not keep_q:
                        r.remove(c)
                if len(r) == 0:
                    q.remove(r)
            self.protos.setdefault("표", []).append(Proto(E, q, "표"))
        for k, p in [seq[0]] + self.body:
            if k == "빈":
                if self.blank_any is None:
                    self.blank_any = p
                continue
            if k in ("머리", "표지", "표0"):
                continue
            self.protos.setdefault(k, []).append(Proto(E, p, k, auto=k.startswith("자동")))
        self.rank = _rank_order([k for k, _p in seq])
        self._plain = None
        self._learn_blanks()
        self._frame_check()
        # 본문 글자·문단 모양 — 표를 빌려 지을 때 쓴다(가장 흔한 것)
        cps, pps = Counter(), Counter()
        for prs in self.protos.values():
            for pr in prs:
                if pr.tables or not pr.text.strip():
                    continue
                cps[pr.plain_cp()] += len(pr.text)
                pps[pr.para.get("paraPrIDRef")] += 1
        self.body_cp = cps.most_common(1)[0][0] if cps else _first_cp(E, self.p0)
        self.body_pp = pps.most_common(1)[0][0] if pps else self.p0.get("paraPrIDRef")
        if not any(k != "표" for k in self.protos):
            # 본문 문단이 하나도 없다(표·양식뿐) — 첫 문단 모양 하나로 짓는다. 서식원으로는 알맞지 않다
            self.protos["글"] = [Proto(E, _bare(E, self.p0), "글")]
            self.thin = True
        else:
            self.thin = False

    def _frame_check(self):
        """본문을 통째로 표 칸에 담은 서식원(공고 꼴)이면 멈춘다 — 표 밖 문단만 다시 지으면 틀 안 글이 그대로 남는다."""
        E = self.E
        tot = sum(len(_norm(E.raw_all(p))) for _k, p in self.seq) or 1
        for _k, p in self.seq:
            for t in (t for r in p.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)):
                if S._frame(t) is not None:
                    inner = len(_norm("".join(E.txt(y) for y in t.iter(E.Q("t")))))
                    if inner >= 0.5 * tot:
                        raise ComposeError("서식원이 본문을 표 틀 한두 칸 안에 담는 꼴이다(공고문 꼴) — 서식 입히기에 맞지 않다. "
                                           "본문이 표 밖 문단인 다른 서식원을 고르거나 기본 골격을 쓴다")

    def _auto_from_header(self):
        E = self.E
        out = {}
        for pp in E.pps.findall(E.QH("paraPr")):
            hd = pp.find(E.QH("heading"))
            if hd is not None and hd.get("type") in S.AUTO_ORDER:
                try:
                    lv = int(hd.get("level") or 0)
                except ValueError:
                    lv = 0
                out[pp.get("id")] = (lv, S.AUTO_ORDER[hd.get("type")])
        return out

    def _structural(self, p):
        E = self.E
        if E.raw(p).strip():
            return False
        for r in p.findall("hp:run", E.NS):
            for c in r:
                ln = c.tag.split("}")[-1]
                if ln in ("secPr", "ctrl"):
                    return True
        return False

    def _kind(self, p, prev, first=False):
        E = self.E
        tbls = [t for r in p.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)]
        text = E.raw(p).strip()
        if tbls:
            ht = S._head_table(tbls[0])
            if ht and not text:
                _i, m = S.level_of(ht)
                if m is None:
                    bare = S.BARE.match(re.sub(r"\s+", " ", ht).split(" ")[0])
                    num = bare.group(1) if bare else ""
                    m = "Ⅰ." if num and num in ROMAN else "1." if num.isdigit() else "가." if num else "Ⅰ."
                return "상자" + m
            if p is self.p0:
                if self._is_gongmun_head(tbls[0]):
                    return "머리"
                return "표지" if self._is_cover(tbls[0]) else "표0"
            if not text:
                return "표"
        if not text:
            return "빈"
        k = kind_of(text, prev)
        if k == "글" and p.get("paraPrIDRef") in getattr(self, "auto", {}):
            lv, ty = self.auto[p.get("paraPrIDRef")]
            return "자동%d-%d" % (lv, ty)
        if k == "글" and first:
            return "제목"
        return k

    def _is_cover(self, tbl):
        """첫 문단의 표가 표지(제목 상자)인가 — 제목 칸 글자가 둘레 글보다 크거나, 행이 둘 이하인 작은 상자."""
        E = self.E
        tc = title_cell(E, tbl)
        if tc is None:
            return False
        cps = E.live_cp()
        r = tc.find(".//hp:run", E.NS)
        c = cps.get(r.get("charPrIDRef")) if r is not None else None
        th = int(c.get("height") or 0) if c is not None else 0
        hs = []
        for p in E.tops()[1:40]:
            for rr in p.findall("hp:run", E.NS):
                cc = cps.get(rr.get("charPrIDRef"))
                if cc is not None and E.raw(p).strip():
                    hs.append(int(cc.get("height") or 0))
        body = Counter(hs).most_common(1)[0][0] if hs else 1000
        if th > body + 50 or len(tbl.findall("hp:tr", E.NS)) <= 2:
            return True
        # 제목 칸이 표 폭 전체를 차지하고 글 든 칸이 몇 안 되는 작은 상자 — 제목 상자다(장 머리 글자가 제목보다 큰 문서가 있다)
        sp = tc.find("hp:cellSpan", E.NS)
        full = sp is not None and sp.get("colSpan") == tbl.get("colCnt")
        filled = sum(1 for c in tbl.iter(E.Q("tc")) if "".join(E.txt(y) for y in c.iter(E.Q("t"))).strip())
        return full and len(tbl.findall("hp:tr", E.NS)) <= 6 and filled <= 4

    def _is_gongmun_head(self, tbl):
        cells = [_norm("".join(self.E.txt(y) for y in tc.iter(self.E.Q("t"))))
                 for tc in tbl.iter(self.E.Q("tc"))]
        return any(c in ("제목", "수신", "수신자") for c in cells)

    def _learn_blanks(self):
        """갈래마다 앞에 두는 빈 줄 수(가장 흔한 값)와 그 빈 줄의 본."""
        cnt, pair, proto = {}, {}, {}
        after_tbl = Counter()
        run = []
        prev = None
        for k, p in self.seq[1:]:
            if k == "빈":
                run.append(p)
                continue
            cnt.setdefault(k, Counter())[len(run)] += 1
            if prev is not None:
                pair.setdefault((prev, k), Counter())[len(run)] += 1
            if prev == "표":
                after_tbl[len(run)] += 1
            if run and k not in proto:
                proto[k] = run[0]
            run = []
            prev = k
        self.before = {k: c.most_common(1)[0][0] for k, c in cnt.items()}
        # ★ 앞 갈래에 따라 — 서식원에서 「□」 앞 빈 줄은 「○」 무리 뒤에서만 나왔다. 원고에 「□」 가 잇달아 오면
        #   줄마다 빈 줄이 들어가 쪽이 늘었다(실제 결재본 시험 6쪽 → 8쪽). 같은 갈래가 잇달 때는 서식원에서 본 만큼만
        self.pair = {k: c.most_common(1)[0][0] for k, c in pair.items()}
        # 표 바로 뒤 — 서식원에서 표 뒤에 무엇이 오든 둔 빈 줄(가장 흔한 값). 서식원에 없던 갈래(본문 이어쓰기 등)가
        #   표 뒤에 오면 짝 규칙이 없어 0 이 되어 글이 표 밑선에 붙었다(실제 결재본 렌더)
        self.after_table = after_tbl.most_common(1)[0][0] if after_tbl else None
        # 장 머리(상자) 앞 빈 줄 — 서식원에서 한 번이라도 빈 줄을 두었으면 그 수(가장 흔한 양수)를 늘 둔다.
        #   표 뒤 등 몇 자리에서 0 이었다고 「□ 뒤 상자」에 빈 줄이 빠져 장이 붙어 보였다(실제 결재본 렌더)
        self.chapter_gap = {}
        for k, c in cnt.items():
            pos = Counter({n: v for n, v in c.items() if n > 0})
            if k.startswith("상자") and pos:
                self.chapter_gap[k] = pos.most_common(1)[0][0]
        self.blank_proto = proto
        # 제목 바로 뒤 — 따로 센다(첫 장 앞 빈 줄이 다른 장 앞보다 많은 문서가 흔하다)
        self.after_title = 0
        if self.seq and self.seq[0][0] in ("제목", "표지"):
            n = 0
            for k, _p in self.seq[1:]:
                if k != "빈":
                    break
                n += 1
            self.after_title = n

    # ── 갈래 고르기 ──
    def resolve(self, k, ms_rank):
        """원고 갈래 k → (서식원 갈래, 대신했는가)."""
        P = self.protos
        if k in P:
            return k, False
        if ("상자" + k) in P:
            return "상자" + k, False
        if k == "붙임+" and "붙임" in P:
            return "붙임", True
        if k in FLAT:
            # 「글」이 가운데 맞춘 꼴(그림 설명·표 이름)이면 본문 글로 쓰지 않는다 — 가장 깊은 단계 모양이 낫다
            plain_ok = "글" in P and _align_p(self.E, self.pick("글", "가")) != "CENTER"
            order = (("글",) if plain_ok else ()) + tuple(self.rank[-1:]) + tuple(self.rank[1:2]) + tuple(self.rank[:1])
            for alt in order + ("글",):
                if alt in P:
                    return alt, True
            if not P:
                raise ComposeError("서식원에서 본뜰 문단을 하나도 못 찾았다")
            return next(iter(P)), True
        if self.rank:
            r = ms_rank.index(k) if k in ms_rank else len(ms_rank) - 1
            alt = self.rank[min(r, len(self.rank) - 1)]
            if alt in P:
                return alt, True
        for alt in ("글",):
            if alt in P:
                return alt, True
        if not P:
            raise ComposeError("서식원에서 본뜰 문단을 하나도 못 찾았다")
        return next(iter(P)), True

    def pick(self, sk, line):
        """갈래 sk 의 본 가운데 — 이름표(「목적:」) 있고 없음이 원고 줄과 같은 것, 그 안에서 **가장 흔한 꼴**.

        첫 본을 그냥 쓰면 드문 꼴(가운데 맞춘 그림 설명 같은 글)이 문서 전체 모양이 된다(공개 문서 렌더 실측)."""
        cands = self.protos[sk]
        body = HEAD.sub("", line, count=1) if sk not in ("글", "제목") else line
        want = bool(COLON.match(body))
        # ★ 같은 갈래는 **한 꼴**로 — 문단 모양(들여쓰기·글꼴)은 가장 흔한 본에서 고정하고, 이름표(「목적:」)가 있는 줄만
        #   같은 문단 모양의 이름표 본에서 글자 모양을 빌린다. 전에는 쌍점 유무로 본을 따로 골라 같은 ○ 인데 들여쓰기·장평이
        #   줄마다 달랐다(실제 결재본 렌더)
        sig = Counter((pr.para.get("paraPrIDRef"), pr.cp_body) for pr in cands)
        # 줄마다 자간을 크게 좁혀 한 줄에 맞춘 꼴(자간 −8% 아래·장평 95% 아래)은 그 줄의 사정이다 — 대표로 덜 고른다.
        #   실제 결재본: ○ 줄 셋 중 둘이 −13~−18% 로 좁혀져 있었고, 그것이 대표가 되어 새 문서의 ○ 줄이 모두 빽빽했다
        wt = {k: n * (0.3 if _squeezed(self.E, k[1]) else 1.0) for k, n in sig.items()}
        base = sorted(cands, key=lambda pr: -wt[(pr.para.get("paraPrIDRef"), pr.cp_body)])[0]
        if want and not base.colon:
            twin = next((pr for pr in cands if pr.colon and pr.para.get("paraPrIDRef") == base.para.get("paraPrIDRef")
                         and pr.lead == base.lead), None)
            if twin is not None:
                return twin
        return base

    def plain_proto(self):
        """기호 없는 줄(「글」)을 쓸 꼴 — 서식원에 「글」 본이 없을 때. 가장 많이 쓰인 단계의 문단을 빌리되 **기호 없이**,
        왼쪽 여백을 그 단계의 글 시작 자리에 맞춘다(본문 이어쓰기). 전에는 가장 깊은 단계(「-」) 모양을 빌려 좁은 글꼴·
        어색한 들여쓰기로 나왔다(실제 결재본 렌더)."""
        if self._plain is not None:
            return self._plain or None
        E = self.E
        cnt = {k: len(v) for k, v in self.protos.items() if k in self.rank and not k.startswith("상자")}
        if not cnt:
            self._plain = False
            return None
        base = self.pick(max(cnt, key=cnt.get), "가")
        v = copy.copy(base)
        v.para = copy.deepcopy(base.para)
        pp = base.para.get("paraPrIDRef")
        left, intent, direct = _margins(E, pp)
        if intent < 0:
            col = left - intent
        else:
            c = E.live_cp().get(base.cp_body)
            em = int(c.get("height")) if c is not None else 1000
            col = left + intent + int(E.ems(base.lead + base.marker + base.gap) * em * (2 if direct else 1))
        try:
            v.para.set("paraPrIDRef", E.derive_parapr(pp, left=col // (2 if direct else 1), intent=0))
        except (KeyError, ValueError):
            pass
        v.kind, v.lead, v.marker, v.gap, v.colon, v.auto = "글", "", "", "", False, False
        v.cp_head = v.cp_body = v.cp_label = v.cp_colon = v.cp_rest = base.plain_cp()
        self._plain = v
        return v

    def title_target(self):
        """제목이 갈 자리 — ("문단", p) · ("칸", tc) · None."""
        E = self.E
        k0 = self.seq[0][0]
        if k0 == "제목":
            return ("문단", self.p0)
        if k0 == "표지":
            t = next(t for r in self.p0.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS))
            tc = title_cell(E, t)
            return ("칸", tc) if tc is not None else None
        for k, p in self.body[:3]:
            if k == "제목":
                return ("문단", p)
        return None

    def summary(self):
        names = []
        for k in self.rank:
            names.append(("상자 " + k[2:]) if k.startswith("상자") else ("자동 머리" if k.startswith("자동") else k))
        extra = [k for k in ("※", "<>", "글", "붙임") if k in self.protos]
        nt = len(self.protos.get("표", []))
        k0 = self.seq[0][0]
        head = {"머리": "공문 머리표", "표지": "표지 표", "제목": "제목 줄"}.get(k0, "제목 없음")
        return "%s · 단계 %s%s · 표 %d" % (head, " / ".join(names) or "없음",
                                       (" · " + " ".join(extra)) if extra else "", nt)


# ── 쓰기 ─────────────────────────────────────────────────────
def _bare(E, p, keep_struct=False):
    """문단 사본 — 글 run 을 비우고 id 를 새로. keep_struct 면 쪽 설정·표 run 을 남긴다."""
    q = copy.deepcopy(p)
    E.strip_ls(q)
    E.strip_fields(q)
    q.set("id", E.newid())
    for r in list(q.findall("hp:run", E.NS)):
        for c in list(r):
            ln = c.tag.split("}")[-1]
            if ln == "t":
                r.remove(c)
            elif not keep_struct:
                r.remove(c)
        if not keep_struct and len(r) == 0:
            q.remove(r)
    return q



def _write_runs(E, p, segs):
    """segs [(글, 글자모양 id)] 를 run 으로 덧붙인다. 같은 모양 이웃은 합친다."""
    from lxml import etree
    merged = []
    for tx, cp in segs:
        if not tx:
            continue
        if merged and merged[-1][1] == cp:
            merged[-1] = (merged[-1][0] + tx, cp)
        else:
            merged.append((tx, cp))
    if not merged:
        merged = [("", segs[0][1] if segs else "0")]
    for tx, cp in merged:
        r = etree.SubElement(p, E.Q("run"))
        r.set("charPrIDRef", str(cp))
        t = etree.SubElement(r, E.Q("t"))
        E.settext_fw(t, tx)
    return p


def segments(pr, line, strip_marker=False):
    """원고 한 줄 → [(글, 글자모양)] — 앞 빈칸·기호 뒤 빈칸은 본의 것, 기호와 글은 원고의 것."""
    text = line.strip()
    m = HEAD.match(text) if pr.kind not in ("글", "제목", "<>") else None
    if m and (pr.marker or pr.kind.startswith("상자") or pr.auto or strip_marker):
        marker, gap, body = m.group(2), m.group(3), text[m.end():]
    elif m:
        marker, gap, body = m.group(2), m.group(3), text[m.end():]
    else:
        marker, gap, body = "", "", text
    if pr.auto or strip_marker:
        marker, gap = "", ""
    elif marker and pr.marker:
        gap = pr.gap if pr.gap else gap
    segs = []
    head = pr.lead + marker + gap
    if head:
        segs.append((head, pr.cp_head if marker else pr.cp_body))
    c = COLON.match(body)
    if pr.colon and c and len(c.group(1)) <= 15:
        segs += [(c.group(1), pr.cp_label), (c.group(2), pr.cp_colon), (c.group(3), pr.cp_rest)]
    else:
        segs.append((body, pr.plain_cp() if pr.colon else pr.cp_body))
    return segs


def variant_proto(E, pr, way, n):
    """본의 변형 — 「위」 n 단계: 글자를 굵게·2pt 크게(다음 문단과 함께) · 「아래」 n 단계: 왼쪽 여백 2n 글자 더."""
    v = copy.copy(pr)
    v.para = copy.deepcopy(pr.para)
    pp = pr.para.get("paraPrIDRef")
    if way == "위":
        memo = {}

        def up(cid):
            if cid not in memo:
                c = E.live_cp().get(cid)
                h = int(c.get("height")) if c is not None else 1000
                memo[cid] = E.derive_charpr(cid, height=h + 200 * min(n, 2), bold=True)
            return memo[cid]
        for a in ("cp_head", "cp_body", "cp_label", "cp_colon", "cp_rest"):
            setattr(v, a, up(getattr(pr, a)))
        v.para.set("paraPrIDRef", E.derive_parapr(pp, keep_next=True))
    else:
        c = E.live_cp().get(pr.cp_body)
        em = int(c.get("height")) if c is not None else 1000
        left = (E.margin_of(pp) or {}).get("left", 0)
        try:
            v.para.set("paraPrIDRef", E.derive_parapr(pp, left=left + 2 * em * n))
        except ValueError:
            pass                                   # 여백 칸이 없는 문단 모양 — 들이지 못하면 그대로
    return v


_FIT = {}


def fit_marker(E, pr, line):
    """원고 기호가 본의 기호와 폭이 다르면 내어쓰기를 다시 잰 본 — 둘째 줄이 **내용 첫 글자**에 맞게(편람 「항목이 한 줄
    이상이면 항목 내용의 첫 글자에 맞추어 정렬」).

    기호는 원고의 것이다(편람 위계 1. 가. 1) 가) (1) (가)). 서식원이 「□」 로 쓴 단계에 원고가 「가.」 를 쓰면 기호 폭이 달라
    둘째 줄이 어긋난다. 기호가 놓이는 자리(첫 줄 시작 = 왼쪽 여백 + 내어쓰기)는 그 단계 그대로 두고, 왼쪽 여백과 내어쓰기를
    새 기호 폭만큼 고친다. 서식원의 기호 폭 대비 비율로 재므로 글꼴 차이는 서식원의 값이 흡수한다."""
    if not pr.marker or pr.auto or pr.kind in FLAT or pr.kind.startswith("상자"):
        return pr
    m = HEAD.match((line or "").strip())
    if not m or not m.group(2).strip():
        return pr
    old = pr.lead + pr.marker + pr.gap
    new = pr.lead + m.group(2) + (pr.gap or m.group(3))
    if abs(_ew(new) - _ew(old)) < 0.2:
        return pr
    pp = pr.para.get("paraPrIDRef")
    key = (pp, round(_ew(new), 2), round(_ew(old), 2))
    if key not in _FIT:
        left, intent, direct = _margins(E, pp)
        if intent >= 0 or _ew(old) <= 0:              # 내어쓰기가 없는 꼴 — 그대로 둔다
            _FIT[key] = None
        else:
            start = left + intent                       # 기호가 놓이는 자리
            ni = int(round(intent * _ew(new) / _ew(old)))
            mul = 2 if direct else 1
            try:
                _FIT[key] = E.derive_parapr(pp, left=int((start - ni) / mul), intent=int(ni / mul))
            except (KeyError, ValueError):
                _FIT[key] = None
    if _FIT[key] is None:
        return pr
    v = copy.copy(pr)
    v.para = copy.deepcopy(pr.para)
    v.para.set("paraPrIDRef", _FIT[key])
    return v


def write_para(E, pr, line):
    q = _bare(E, pr.para)
    return _write_runs(E, q, segments(pr, line))


def write_into(E, p, pr, line):
    """쪽 설정을 품은 첫 문단에 그 자리에서 쓴다 — 표·조판 부호 run 은 두고 글만 바꾼다."""
    E.strip_ls(p)
    for r in p.findall("hp:run", E.NS):
        for t in r.findall("hp:t", E.NS):
            r.remove(t)
    for r in list(p.findall("hp:run", E.NS)):
        if len(r) == 0:
            p.remove(r)
    return _write_runs(E, p, segments(pr, line))


def _set_cell_keep(E, tc, text):
    """셀 글 교체 — 첫 문단의 모양을 두고 글만. 줄바꿈은 문단 나눔."""
    lines = text if isinstance(text, list) else [text]
    lines = [l for part in lines for l in str(part).split("\n")]
    sub = tc.find("hp:subList", E.NS)
    first = sub.find("hp:p", E.NS) if sub is not None else None
    if first is not None:                      # 칸 안 표·그림·도형은 본으로 옮겨 오지 않는다(서식원 글이 딸려 온다)
        for r in first.findall("hp:run", E.NS):
            for c in list(r):
                if c.tag.split("}")[-1] != "t":
                    r.remove(c)
        if first.find("hp:run", E.NS) is None:  # 빈 칸 문단에 run 이 아예 없는 꼴 — 칸 안 다른 run 의 모양으로 하나 둔다
            from lxml import etree
            any_r = tc.find(".//hp:run", E.NS)
            r = etree.SubElement(first, E.Q("run"))
            r.set("charPrIDRef", any_r.get("charPrIDRef") if any_r is not None else "0")
    E.set_cell(tc, lines)


def _set_title_cell(E, tc, title):
    """표지 제목 칸 — 칸 안 글 줄(문단)마다 모양이 다르면(사업명 한 줄 + 문서 제목 한 줄) 줄마다 제 모양으로.

    원고 제목을 `<br>` 로 나누면 그 줄 수만큼 칸의 글 줄에 차례로 쓴다. 한 줄이면 글자가 가장 큰 줄에 쓰고 나머지
    글 줄은 지운다(서식원의 사업명이 남지 않게 — 남기려면 원고 제목에 그 줄을 함께 적는다). 빈 줄은 간격이라 둔다."""
    sub = tc.find("hp:subList", E.NS)
    ps = sub.findall("hp:p", E.NS) if sub is not None else []
    full = [p for p in ps if E.raw(p).strip()]
    lines = [l for l in str(title).split("\n") if l.strip()] or [""]
    if len(full) <= 1:
        _set_cell_keep(E, tc, lines)
        return
    cps = E.live_cp()

    def height(p):
        r = p.find("hp:run", E.NS)
        c = cps.get(r.get("charPrIDRef")) if r is not None else None
        return int(c.get("height") or 0) if c is not None else 0
    if len(lines) == 1:
        keep = max(full, key=height)
        targets = [keep]
    else:
        targets = full[:len(lines)]
        while len(targets) < len(lines):                 # 줄이 더 많으면 끝 줄 모양을 이어 쓴다
            q = copy.deepcopy(targets[-1])
            targets[-1].addnext(q)
            targets.append(q)
    for p, l in zip(targets, lines):
        q = _bare(E, p, keep_struct=True)
        for r in list(q.findall("hp:run", E.NS)):
            q.remove(r)
        _write_runs(E, q, [(l, _first_cp(E, p))])
        p.getparent().replace(p, q)
    for p in full:
        if p not in targets and p.getparent() is not None:
            p.getparent().remove(p)


_KEEP = {}


def write_box(E, pr, line):
    """장 머리 상자 — 번호 칸과 제목 칸에 원고 글을 쓴다. 상자 폭·색은 서식원 그대로.

    상자 문단은 **다음 문단과 함께** 둔다 — 쪽 끝에 상자만 남고 내용이 다음 쪽으로 넘어가지 않게(실제 세션 렌더)."""
    q = copy.deepcopy(pr.para)
    E.strip_ls(q)
    E.strip_fields(q)
    q.set("id", E.newid())
    pp = q.get("paraPrIDRef")
    key = pp
    if key not in _KEEP:
        try:
            _KEEP[key] = E.derive_parapr(pp, keep_next=True)
        except (KeyError, ValueError):
            _KEEP[key] = pp
    q.set("paraPrIDRef", _KEEP[key])
    tbl = next(t for r in q.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS))
    # ★ 상자 표만 남긴다 — 서식원 첫 장 머리 문단에 든 「새 쪽 번호로 시작」(newNum) 같은 조판 부호가 복제마다 따라와
    #   장마다 쪽 번호가 1 로 돌아갔다(실제 결재본 렌더: 2·3·4·7쪽이 모두 「- 1 -」)
    for r in list(q.findall("hp:run", E.NS)):
        for c in list(r):
            if c is not tbl:
                r.remove(c)
        if len(r) == 0:
            q.remove(r)
    tcs = list(tbl.iter(E.Q("tc")))
    texts = ["".join(E.txt(y) for y in tc.iter(E.Q("t"))) for tc in tcs]
    text = line.strip()
    m = re.match(r"^([" + ROMAN + r"]|\d{1,2}|[" + HANGUL_ORD + r"])\s*([.．)]?)\s*(.*)$", text)
    num_i = next((i for i, x in enumerate(texts) if S.BARE.match(x.strip() or "-")), None)
    if m and num_i is not None:
        old = texts[num_i].strip()
        num = m.group(1) + (old[-1] if old and old[-1] in ".．)" else "")
        title = m.group(3)
        ti = max((i for i in range(len(tcs)) if i != num_i), key=lambda i: len(texts[i].strip()), default=None)
        _set_cell_keep(E, tcs[num_i], num)
        if ti is not None:
            lead = re.match(r"^([ 　]*)", texts[ti]).group(1)
            _set_cell_keep(E, tcs[ti], lead + title)
            _widen(E, tbl, tcs[ti], lead + title)
    else:
        ti = max(range(len(tcs)), key=lambda i: len(texts[i].strip()))
        lead = re.match(r"^([ 　]*)", texts[ti]).group(1)
        _set_cell_keep(E, tcs[ti], lead + text)
        _widen(E, tbl, tcs[ti], lead + text)
    return q


def text_width(E):
    """쪽의 글 폭(HWPUNIT) — 용지 폭에서 좌우 여백을 뺀 값. 못 읽으면 None."""
    sp = E.sroot.find(".//hp:secPr", E.NS)
    pp = sp.find("hp:pagePr", E.NS) if sp is not None else None
    mg = pp.find("hp:margin", E.NS) if pp is not None else None
    if pp is None or mg is None:
        return None
    w = int(pp.get("width"))
    if pp.get("landscape") == "NARROWLY":
        w = int(pp.get("height"))
    return w - int(mg.get("left")) - int(mg.get("right")) - int(mg.get("gutter") or 0)


def _widen(E, tbl, tc, text):
    """장 머리 상자의 제목이 한 줄에 안 들어가면 제목 칸을 넓힌다 — 쪽 글 폭을 넘지 않게.

    서식원 상자는 그 문서의 제목 길이에 맞춰 그려졌다. 새 제목이 길면 두 줄로 꺾이고 양쪽 정렬로 띄어 보인다
    (렌더 실측: 「세부 운영 내용」이 「세부    운영 / 내용」). 넓히기만 하고 좁히지는 않는다(서식원 모양을 지킨다).
    """
    if len(tbl.findall("hp:tr", E.NS)) != 1:
        return
    try:
        avail, cw, ml, mr = E._cellw(tc)
    except Exception:
        return
    need = int(E.ems(text) * cw / 0.92) + ml + mr
    cur = int(tc.find("hp:cellSz", E.NS).get("width"))
    if need <= cur:
        return
    tw = int(tbl.find("hp:sz", E.NS).get("width"))
    cap = text_width(E) or (tw + need - cur)
    add = min(need - cur, max(0, cap - tw))
    if add <= 0:
        return
    tc.find("hp:cellSz", E.NS).set("width", str(cur + add))
    tbl.find("hp:sz", E.NS).set("width", str(tw + add))


# ── 표 ───────────────────────────────────────────────────────
def _spans(E, tr):
    out = []
    for tc in tr.findall("hp:tc", E.NS):
        sp = tc.find("hp:cellSpan", E.NS)
        out.append((int(sp.get("rowSpan", "1")), int(sp.get("colSpan", "1"))) if sp is not None else (1, 1))
    return out


def _simple_rows(E, tbl):
    return [tr for tr in tbl.findall("hp:tr", E.NS) if all(s == (1, 1) for s in _spans(E, tr))]


NUMCELL = re.compile(r"^[\s\d,.\-+%]*\d[\s\d,.\-+%]*(원|천원|백만원|만원|명|회|개|건|%|시간)?$")


LONG_HEAD = re.compile(r"내용|내역|비고|세부|설명|근거|주제|사항|계획|방법")
SHORT_HEAD = re.compile(r"^(구분|비목|세목|항목|성명|이름|소속|직위|직급|분야|방식|대상|재원|단계|회차|연번|번호|일시|장소|기간|형태)")


AMOUNT = re.compile(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?\s*(원|천원|만원|백만원)?$|^[-+]?\d{4,}(\.\d+)?\s*(원|천원|만원|백만원)?$"
                    r"|^[-+]?[\d,]+(\.\d+)?\s*(원|천원|만원|백만원)$")


COUNT = re.compile(r"^[-+]?[\d,]+(\.\d+)?\s*(명|인|회|차|개|건|시간|일|%|쪽|식|부|팀|개소|권|곳|대|종|매|석|박|분|주|개월|년)$")


def _col_role(cells, head=""):
    """열의 쓰임 — 「수」(금액) · 「수량」(인원·건수 같은 단위 붙은 수) · 「짧은 글」 · 「긴 글」.
    cells 는 머리행을 뺀 칸들(줄 목록), head 는 머리 칸 글.

    「—」·「-」 같은 빈 표시는 세지 않는다. 머리가 내용·내역·비고 … 이면 긴 글로 본다(「산출 내역」을 짧은 글로 보고
    가운데 세워 에이전트가 손으로 고쳤다 — 실제 세션). 금액은 늘 오른쪽이고, 수량의 정렬은 서식원 결재본을 따른다
    (`_count_align` — 기관 결재본 8건에서 금액은 모두 오른쪽, 「16명」「4건」은 대부분 가운데였다)."""
    vals = [" ".join(c).strip() for c in cells]
    vals = [v for v in vals if v and not re.match(r"^[\-—–·]+$", v)]
    if vals and all(AMOUNT.match(v) or COUNT.match(v) for v in vals):
        return "수" if any(AMOUNT.match(v) for v in vals) else "수량"
    if LONG_HEAD.search(_norm(head)):
        return "긴 글"
    avg = sum(len(v) for v in vals) / len(vals) if vals else 0
    if SHORT_HEAD.search(_norm(head)) and avg <= 20:
        return "짧은 글"                             # 분류 칸(구분·비목·세목·성명 …)은 가운데 — 기관 결재본의 예산표
    if avg > 10:
        return "긴 글"
    return "짧은 글"


def _count_align(E, protos):
    """서식원 표에서 수량 칸(「16명」「4건」)을 어떻게 세웠나 → 가장 흔한 정렬. 본 적이 없으면 None(→ 오른쪽)."""
    seen = Counter()
    for pr in protos:
        for t in pr.tables:
            for tc in t.iter(E.Q("tc")):
                v = "".join(E.txt(y) for y in tc.iter(E.Q("t"))).strip()
                if v and COUNT.match(v) and not AMOUNT.match(v):
                    a = _align(E, tc)
                    seen["LEFT" if a == "JUSTIFY" else a] += 1
    return seen.most_common(1)[0][0] if seen else None


def _align(E, tc):
    p = tc.find(".//hp:p", E.NS)
    pp = E.live_pp().get(p.get("paraPrIDRef")) if p is not None else None
    a = pp.find(E.QH("align")) if pp is not None else None
    return a.get("horizontal") if a is not None else None


def _pick_col(E, tcs, role, ci, ncol):
    """새 표 ci 열에 쓸 서식원 칸 — 쓰임이 맞는 정렬의 칸, 없으면 같은 자리(끝 열은 끝 칸)."""
    want = {"수": ("RIGHT",), "짧은 글": ("CENTER",), "긴 글": ("LEFT",)}[role]
    al = [_align(E, tc) for tc in tcs]
    hits = [i for i, a in enumerate(al) if a in want]
    if hits:
        return min(hits, key=lambda i: abs(i - min(ci, len(tcs) - 1)))
    if role == "수":                          # 오른쪽 칸이 없으면 가운데 칸을 쓰고, 뒤에서 오른쪽 정렬로 바꾼다
        hits = [i for i, a in enumerate(al) if a == "CENTER"]
        if hits:
            return hits[0]
    return len(tcs) - 1 if ci == ncol - 1 else min(ci, len(tcs) - 1)


def _col_widths(E, new_rows, rows, total_w):
    """칸 폭(HWPUNIT) — 표 폭을 지키되 **짧은 칸은 한 줄에** 들게 바닥을 먼저 주고, 남는 폭을 글 양대로 나눈다.

    전에는 글 양의 비율로만 나눠, 글이 긴 칸이 폭을 다 가져가고 「구분」「제1호」「가○나」 같은 짧은 칸이
    두 줄로 꺾였다(실제 결재본 렌더)."""
    ncol = len(rows[0])
    try:
        sample = new_rows[1].findall("hp:tc", E.NS)[0] if len(new_rows) > 1 else new_rows[0].findall("hp:tc", E.NS)[0]
        _a, cw, ml, mr = E._cellw(sample)
    except Exception:                              # noqa: BLE001
        cw, ml, mr = 1000, 510, 510
    pad = ml + mr + int(cw * 1.2)
    mins, wants = [], []
    for ci in range(ncol):
        lines = [l for r in rows for l in r[ci] if l.strip()]
        head = " ".join(rows[0][ci]).strip()
        short = [_ew(l) for l in lines if _ew(l) <= 8]                     # 짧은 칸은 통째로 한 줄
        words = [_ew(w) for l in lines for w in re.split(r"\s+", l) if w]  # 긴 칸은 가장 긴 낱말이 한 줄
        m = max([min(_ew(head), 8)] + short + [min(x, 8) for x in words] + [1])
        mins.append(int(m * cw) + pad)
        wants.append(int(min(max(max([_ew(l) for l in lines] or [1]), m), 24) * cw) + pad)
    wants = [max(w, m) for m, w in zip(mins, wants)]
    if sum(mins) >= total_w:                        # 바닥만으로도 넘친다 — 바닥 비율로
        widths = [int(total_w * m / sum(mins)) for m in mins]
    elif sum(wants) <= total_w:                     # 다 한 줄에 든다 — 남는 폭은 원하는 폭 비율로
        extra = total_w - sum(wants)
        widths = [w + int(extra * w / sum(wants)) for w in wants]
    else:
        # ★ 모자란 폭은 **모자란 만큼** 나눈다. 원하는 폭 비율로 나누면 머리글이 긴 금액 칸(「카드 잔액(12. 7.)」)이
        #   숫자보다 훨씬 넓어지고 글 칸(「부적정 내용」)이 두 줄로 꺾였다(실제 결재본 렌더)
        extra = total_w - sum(mins)
        need = [w - m for m, w in zip(mins, wants)]
        widths = [m + int(extra * n / sum(need)) for m, n in zip(mins, need)]
    widths[-1] += total_w - sum(widths)
    return widths


def _is_sum(cells):
    first = _norm(" ".join(cells[:1]) if cells else "")
    return first in SUM_WORDS or any(first.endswith(w) for w in SUM_WORDS[:5])


SKELETON_ATTACH = os.path.join(HERE, "..", "assets", "skeleton", "attach", "plan-chapters.hwpx")


def borrowed_table(E, st):
    """서식원에 표가 없을 때 — 기본 골격의 표(선·머리행 음영)를 가져와 **서식원의 글꼴·문단 모양**으로 바꾼 본.

    선·채우기(borderFill)는 서식원 header 에 새 번호로 더한다. 글자 모양은 서식원 본문 글자에서 파생한다
    (머리행은 굵게, 표 글은 본문보다 1pt 작게 — 공문서 표의 흔한 꼴). 칸 글 정렬은 build_table 이 쓰임으로 정한다.
    """
    from lxml import etree
    with zipfile.ZipFile(SKELETON_ATTACH) as z:
        sec = etree.fromstring(z.read("Contents/section0.xml"))
        hdr = etree.fromstring(z.read("Contents/header.xml"))
    best, bs = None, -1
    for p in sec.findall("hp:p", E.NS):
        for t in (t for r in p.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)):
            if S._head_table(t) or p is sec.find("hp:p", E.NS):
                continue
            n = len(_simple_rows(E, t))
            if n > bs:
                best, bs = (p, t), n
    if best is None:
        raise ComposeError("기본 골격에서 표 본을 못 찾았다")
    p, t = best
    q = copy.deepcopy(p)
    tbl = next(x for r in q.findall("hp:run", E.NS) for x in r.findall("hp:tbl", E.NS))
    for r in q.findall("hp:run", E.NS):
        for c in list(r):
            if c is not tbl:
                r.remove(c)
    E.strip_ls(q)
    # 선·채우기 가져오기
    sk_bf = {b.get("id"): b for b in hdr.iter(E.QH("borderFill"))}
    bfs = E.hroot.find(".//" + E.QH("borderFills"))
    remap = {}
    for el in [tbl] + list(tbl.iter(E.Q("tc"))):
        old = el.get("borderFillIDRef")
        if old is None or old in remap or old not in sk_bf:
            continue
        nb = copy.deepcopy(sk_bf[old])
        nid = str(max(int(b.get("id")) for b in bfs) + 1)
        nb.set("id", nid)
        bfs.append(nb)
        bfs.set("itemCnt", str(len(list(bfs))))
        remap[old] = nid
    for el in [tbl] + list(tbl.iter(E.Q("tc"))):
        if el.get("borderFillIDRef") in remap:
            el.set("borderFillIDRef", remap[el.get("borderFillIDRef")])
    # 글자·문단 모양 — 서식원 본문에서
    c = E.live_cp().get(st.body_cp)
    h = int(c.get("height")) if c is not None else 1000
    th = h - 100 if h >= 1100 else h
    body_c = E.derive_charpr(st.body_cp, height=th, bold=False)
    head_c = E.derive_charpr(st.body_cp, height=th, bold=True)
    try:
        cell_p = E.derive_parapr(st.body_pp, left=0, intent=0, align="CENTER")
    except (KeyError, ValueError):
        cell_p = E.derive_parapr(st.body_pp, align="CENTER")
    trs = tbl.findall("hp:tr", E.NS)
    for ri, tr in enumerate(trs):
        for p_ in tr.iter(E.Q("p")):
            p_.set("paraPrIDRef", cell_p)
            p_.set("styleIDRef", "0")
            for r in p_.findall("hp:run", E.NS):
                r.set("charPrIDRef", head_c if ri == 0 else body_c)
    try:
        outer_p = E.derive_parapr(st.body_pp, left=0, intent=0)
    except (KeyError, ValueError):
        outer_p = st.body_pp
    q.set("paraPrIDRef", outer_p)
    q.set("styleIDRef", "0")
    for r in q.findall("hp:run", E.NS):
        r.set("charPrIDRef", st.body_cp)
    tw = text_width(E)
    if tw:
        tbl.find("hp:sz", E.NS).set("width", str(tw))
    return Proto(E, q, "표")


def build_table(E, protos, rows):
    """원고 표 rows([[칸 줄들]…]) → 서식원 표를 본뜬 새 표 문단."""
    ncol = max(len(r) for r in rows)
    # 칸이 모자란 줄은 끝을 채운다 — 다만 합계 줄(「합 계 | 3,670,000」)은 **가운데**를 채워 금액이 끝 칸(금액 열)에 가게.
    #   끝을 채우면 합계 금액이 둘째 칸(세목)으로 밀렸다(실제 결재본 시험 — 병합 칸을 마크다운이 못 적는다)
    rows = [(r[:1] + [[""]] * (ncol - len(r)) + r[1:]) if (len(r) < ncol and len(r) >= 2 and _is_sum([" ".join(c) for c in r]))
            else r + [[""]] * (ncol - len(r)) for r in rows]

    def score(pr):
        t = pr.tables[0]
        simple = _simple_rows(E, t)
        cols = len(t.findall("hp:tr", E.NS)[0].findall("hp:tc", E.NS))
        nested = sum(1 for _ in t.iter(E.Q("tbl"))) - 1
        return (0 if len(simple) >= 2 else 1, 1 if (nested or len(pr.tables) > 1) else 0, abs(cols - ncol), -len(simple))

    cands = sorted([pr for pr in protos if pr.tables], key=score)
    if not cands:
        raise ComposeError("서식원에 본뜰 표가 없다 — 표가 있는 서식원을 고르거나 edit(E) 에서 표를 짓는다")
    pr = cands[0]
    q = copy.deepcopy(pr.para)
    E.strip_ls(q)
    E.strip_fields(q)
    q.set("id", E.newid())
    tbl = next(t for r in q.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS))
    for r in q.findall("hp:run", E.NS):         # 한 문단에 표가 여럿이면 하나만 — 나머지는 서식원 글째로 남는다
        for c in list(r):
            if c is not tbl:
                r.remove(c)
    for cap in list(tbl.findall("hp:caption", E.NS)):   # 표 이름(캡션)은 서식원의 글이다 — 원고 「< … >」 줄이 따로 온다
        tbl.remove(cap)
    trs = tbl.findall("hp:tr", E.NS)
    simple = _simple_rows(E, tbl) or trs
    head_t = trs[0] if all(s == (1, 1) for s in _spans(E, trs[0])) else simple[0]
    body_t = [tr for tr in simple if tr is not head_t] or [head_t]
    first_t, last_t = body_t[0], body_t[-1]
    mid_t = body_t[len(body_t) // 2] if len(body_t) > 2 else body_t[0]
    sum_t = last_t if (len(trs) > 2 and _is_sum(["".join(E.txt(y) for y in tc.iter(E.Q("t")))
                                                   for tc in last_t.findall("hp:tc", E.NS)])) else None
    total_w = int(tbl.find("hp:sz", E.NS).get("width"))
    n = len(rows)
    roles = [_col_role([r[ci] for r in rows[1:]], " ".join(rows[0][ci])) for ci in range(ncol)]
    # 수량 칸 — 서식원이 가운데로 세웠으면 짧은 글처럼, 오른쪽이거나 본 적이 없으면 수처럼(숫자는 오른쪽이 기본)
    _qa = _count_align(E, protos)
    roles = [("짧은 글" if _qa == "CENTER" else "수") if r == "수량" else r for r in roles]
    for tr in trs:
        tbl.remove(tr)
    new_rows = []
    for i, cells in enumerate(rows):
        if i == 0:
            tpl = head_t
        elif sum_t is not None and i == n - 1 and _is_sum([" ".join(c) for c in cells]):
            tpl = sum_t
        elif i == 1:
            tpl = first_t
        elif i == n - 1:
            tpl = last_t if sum_t is None else mid_t
        else:
            tpl = mid_t
        tr = E.clone_row(tpl)
        src_tcs = tr.findall("hp:tc", E.NS)
        # 칸 고르기 — 자리 순서가 아니라 **칸의 쓰임**으로: 수(오른쪽 정렬) · 짧은 글(가운데) · 긴 글(왼쪽·양쪽).
        #   자리로 고르면 서식원 금액 칸의 오른쪽 정렬이 새 표의 「내용」 칸에 붙는다(렌더 실측)
        for tc in src_tcs:
            tr.remove(tc)
        for ci in range(ncol):
            tr.append(copy.deepcopy(src_tcs[_pick_col(E, src_tcs, roles[ci], ci, ncol)]))
        tcs = tr.findall("hp:tc", E.NS)
        for ci, tc in enumerate(tcs):
            tc.find("hp:cellAddr", E.NS).set("colAddr", str(ci))
            sp = tc.find("hp:cellSpan", E.NS)
            if sp is not None:
                sp.set("colSpan", "1")
                sp.set("rowSpan", "1")
            _set_cell_keep(E, tc, cells[ci])
            want_al = {"수": ("RIGHT",), "긴 글": ("LEFT",)}.get(roles[ci]) if i > 0 else None
            if want_al and _align(E, tc) not in want_al:
                # 서식원에 그 정렬의 칸이 없다 — 수는 오른쪽, 긴 글은 왼쪽으로. 양쪽 정렬은 좁은 칸에서 끊을 수 없는 낱말 앞 줄을
                #   벌려 「세 부 관 리 기 준」처럼 됐다(실제 결재본 렌더)
                for cp_ in tc.iter(E.Q("p")):
                    cp_.set("paraPrIDRef", E.derive_parapr(cp_.get("paraPrIDRef"), align=want_al[-1]))
        tbl.append(tr)
        new_rows.append(tr)
    widths = _col_widths(E, new_rows, rows, total_w)
    for tr in new_rows:
        for ci, tc in enumerate(tr.findall("hp:tc", E.NS)):
            tc.find("hp:cellSz", E.NS).set("width", str(widths[ci]))
    tbl.set("colCnt", str(ncol))
    tbl.find("hp:sz", E.NS).set("width", str(total_w))
    _inline(E, tbl)
    E.renumber(tbl)
    return q


def _inline(E, tbl):
    """지은 표는 글자처럼 문단에 붙인다 — 쪽에 떠 있는 서식원 표를 본뜨면 여러 벌이 같은 자리에 겹친다(렌더 실측)."""
    pos = tbl.find("hp:pos", E.NS)
    if pos is None:
        return
    if pos.get("treatAsChar") != "1" or pos.get("vertRelTo") not in (None, "PARA"):
        pos.set("treatAsChar", "1")
        pos.set("vertRelTo", "PARA")
        pos.set("horzRelTo", "PARA")
        pos.set("vertOffset", "0")
        pos.set("horzOffset", "0")
        pos.set("flowWithText", "1")
        pos.set("allowOverlap", "0")
        tbl.set("textWrap", "TOP_AND_BOTTOM")


# ── 짓기 ─────────────────────────────────────────────────────
def compose(E, md_path, head, out=print):
    """이미 load 된 서식원(E)의 본문을 원고 절로 다시 짓는다. 돌려주는 것: 보고 줄 목록."""
    _KEEP.clear()                               # 문서마다 문단 모양 번호가 다르다 — 지난 문서의 파생 번호를 쓰지 않게
    _FIT.clear()
    st = Style(E)
    items = manuscript(md_path, head)
    report = ["서식원 — " + st.summary()]
    if st.thin:
        report.append("서식원에 본문 문단이 없다(표·양식뿐) — 첫 문단 모양 하나로 지었다. 다른 서식원이 낫다")

    # 줄마다 갈래
    seq, prev = [], None
    for typ, x in items:
        if typ == "표":
            seq.append(("표", x))
            prev = "표"
            continue
        k = kind_of(x, prev)
        seq.append((k, x))
        prev = k

    # 공문 머리 칸(제목·수신·경유) — 절 맨 앞의 「제목: …」 줄
    if st.seq[0][0] == "머리":
        while seq and seq[0][0] != "표" and HEADFIELD.match(seq[0][1]):
            lab, val = HEADFIELD.match(seq[0][1]).groups()
            if _set_head_field(E, st.p0, _norm(lab), val.strip()):
                report.append("공문 머리 「%s」 칸 — 원고 글로" % _norm(lab))
            seq.pop(0)

    # 제목
    tt = st.title_target()
    title = None
    if tt is not None:
        if seq and seq[0][0] == "글":
            title = seq.pop(0)[1]
            if tt[0] == "칸":
                _set_title_cell(E, tt[1], title)
            else:
                pr = Proto(E, tt[1], "제목")
                if tt[1] is st.p0:
                    write_into(E, st.p0, pr, title)
                else:
                    tt = ("새 문단", write_para(E, pr, title))
        else:
            raise ComposeError("서식원에는 제목 자리가 있는데 원고 절 첫 줄이 제목이 아니다 — "
                               "절 맨 앞에 기호 없는 한 줄로 문서 제목을 둔다")

    ms_rank = _rank_order([k for k, _x in seq])
    # 깊이 겹침 — 원고의 두 단계가 서식원의 한 모양으로 모이면 위계가 사라진다. 대신한 쪽을 변형한다
    #   (윗 단계면 굵고 2pt 크게 · 아랫 단계면 2글자 더 들여)
    targets = {k: st.resolve(k, ms_rank) for k in ms_rank}
    by_sk = {}
    for k in ms_rank:
        by_sk.setdefault(targets[k][0], []).append(k)
    variant = {}
    for sk_, ks in by_sk.items():
        if len(ks) < 2:
            continue
        exact = [k for k in ks if not targets[k][1]]
        if exact:
            anchor = exact[0]
        else:                                       # 맞는 갈래가 없다 — 맨 윗 단계는 굵고 크게, 다음 단계를 바탕으로
            variant[ks[0]] = ("위", 1)
            anchor = ks[1]
        for k in ks:
            if k != anchor and k not in variant:
                d = ks.index(k) - ks.index(anchor)
                variant[k] = ("위", -d) if d < 0 else ("아래", d)
    vcache = {}
    built = []                      # [(서식원 갈래, 문단)]
    fallbacks = Counter()
    first_into_p0 = st.seq[0][0] not in ("제목", "표지", "빈") and bool(E.raw(st.p0).strip())
    for k, x in seq:
        if k == "표":
            if not any(pr.tables for pr in st.protos.get("표", [])):
                st.protos["표"] = [borrowed_table(E, st)]
                report.append("서식원에 표가 없어 기본 골격의 표 모양을 서식원 글꼴로 지었다")
            built.append(("표", build_table(E, st.protos["표"], x)))
            continue
        sk, alt = st.resolve(k, ms_rank)
        if k == "글" and sk != "글" and st.plain_proto() is not None:
            fallbacks[(k, "본문 이어쓰기")] += 1
            built.append(("글*", write_para(E, st.plain_proto(), x)))
            continue
        if alt:
            fallbacks[(k, sk)] += 1
        pr = st.pick(sk, x)
        if k in variant:
            key = (id(pr), variant[k])
            if key not in vcache:
                vcache[key] = variant_proto(E, pr, *variant[k])
            pr = vcache[key]
        if first_into_p0:
            write_into(E, st.p0, pr if pr.para is st.p0 else Proto(E, st.p0, st.seq[0][0]), x)
            first_into_p0 = False
            continue
        if sk.startswith("상자"):
            built.append((sk, write_box(E, pr, x)))
        else:
            built.append((sk, write_para(E, fit_marker(E, pr, x), x)))
    if first_into_p0:
        raise ComposeError("원고 절에 쓸 줄이 없다")

    # 표 바로 앞 줄(「□ 위원 명단」 같은 표 이름 줄)은 표와 함께 — 쪽 끝에 이름만 남지 않게
    keep_cache = {}
    for i in range(len(built) - 1):
        if built[i + 1][0] == "표" and built[i][0] != "표":
            q = built[i][1]
            pp = q.get("paraPrIDRef")
            if pp not in keep_cache:
                try:
                    keep_cache[pp] = E.derive_parapr(pp, keep_next=True)
                except (KeyError, ValueError):
                    keep_cache[pp] = pp
            q.set("paraPrIDRef", keep_cache[pp])
    # 본문 비우고 새로 놓기
    for t in st.p0_data:
        if t.getparent() is not None:
            t.getparent().remove(t)
    for _k, p in st.body:
        if p.getparent() is not None:
            p.getparent().remove(p)
    anchor = st.p0
    if tt and tt[0] == "새 문단":
        anchor.addnext(tt[1])
        anchor = tt[1]
    prev_sk = None
    for i, (sk, p) in enumerate(built):
        if i == 0 and title is not None:
            nb = st.after_title
        elif sk in st.chapter_gap:
            nb = max(st.pair.get((prev_sk, sk), 0), st.chapter_gap[sk])
        elif (prev_sk, sk) in st.pair:
            nb = st.pair[(prev_sk, sk)]
        elif prev_sk == "표" and st.after_table is not None:
            nb = st.after_table
        elif prev_sk == sk:
            nb = 0                                  # 같은 갈래가 잇따르는 꼴은 서식원에 없었다 — 빈 줄 없이
        else:
            nb = st.before.get(sk, 0)
        prev_sk = sk
        bp = st.blank_proto.get(sk)
        if bp is None:
            bp = st.blank_any
        if bp is not None:
            for _ in range(min(nb, 3)):
                b = _bare(E, bp)
                _write_runs(E, b, [("", _first_cp(E, bp))])
                anchor.addnext(b)
                anchor = b
        anchor.addnext(p)
        anchor = p
    for (k, sk), n in sorted(fallbacks.items()):
        how = ""
        if k in variant:
            how = " — 굵고 크게(더 윗 단계가 서식원에 없다)" if variant[k][0] == "위" else " — 더 들여(더 아랫 단계가 서식원에 없다)"
        report.append("원고 「%s」 %d줄 → 서식원 「%s」 모양으로%s (서식원에 그 갈래가 없다)"
                      % (k, n, ("상자 " + sk[2:]) if sk.startswith("상자") else sk, how))
    # 「끝.」 뒤 덩어리의 결재선 표(결재란)는 뺀다 — 기안 문서에 남으면 안 된다(검사 ⑪). 시행·접수·주소 줄은 둔다
    n_appr = 0
    for p in st.tail:
        for r in p.findall("hp:run", E.NS):
            for t in r.findall("hp:tbl", E.NS):
                v = _norm("".join(E.txt(y) for y in t.iter(E.Q("t"))))
                if int(t.get("colCnt") or 0) >= 20 and any(m in v for m in APPR_MARKS):
                    r.remove(t)
                    n_appr += 1
    if n_appr:
        report.append("서식원의 결재란 표 %d개를 뺐다 (기안 문서 · 검사 ⑪)" % n_appr)
    hf = header_footer_texts(E)
    if hf:
        report.append("머리말·꼬리말에 서식원 글이 있다 — 이 문서에 맞는지 본다: " + " · ".join(hf[:4]))
    report.append("지은 문단 %d (표 %d)" % (len(built), sum(1 for k, _ in built if k == "표")))
    for r in report:
        out("  · " + r)
    return report


def _first_cp(E, p):
    r = p.find("hp:run", E.NS)
    return r.get("charPrIDRef") if r is not None else "0"


def _set_head_field(E, p0, label, value):
    tbl = next((t for r in p0.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)), None)
    if tbl is None:
        return False
    want = {"제목": ("제목",), "수신": ("수신", "수신자"), "수신자": ("수신", "수신자"),
            "경유": ("경유", "(경유)"), "(경유)": ("경유", "(경유)")}.get(label, (label,))
    for tr in tbl.findall("hp:tr", E.NS):
        tcs = tr.findall("hp:tc", E.NS)
        for i, tc in enumerate(tcs[:-1]):
            if _norm("".join(E.txt(y) for y in tc.iter(E.Q("t")))) in want:
                _set_cell_keep(E, tcs[i + 1], value)
                if label == "제목":
                    _fit_one_line(E, tcs[i + 1])
                return True
    return False


def _fit_one_line(E, tc, limit=0.12):
    """칸 글이 한 줄을 조금(12% 안) 넘으면 자간을 좁혀 한 줄에 — 공문 제목이 「… 계획 / (안)」 으로 꺾였다(실제 결재본 렌더).
    많이 넘으면 손대지 않는다(두 줄이 낫다)."""
    tx = "".join(E.txt(y) for y in tc.iter(E.Q("t")))
    try:
        r = E.fitcheck(tc, tx)
    except Exception:                               # noqa: BLE001
        return False
    if r is None or r <= 1.0 or r > 1 + limit:
        return False
    run = tc.find(".//hp:run", E.NS)
    cid = run.get("charPrIDRef")
    c = E.live_cp().get(cid)
    sp = c.find(E.QH("spacing")) if c is not None else None
    cur = int(sp.get("hangul") or 0) if sp is not None else 0
    new = max(int(((1 + cur / 100.0) / (r * 1.02) - 1) * 100) - 1, cur - 12)
    nid = E.derive_charpr(cid, spacing=new)
    for rr in tc.iter(E.Q("run")):
        rr.set("charPrIDRef", nid)
    return True


def header_footer_texts(E):
    out = []
    for tag in ("header", "footer"):
        for h in E.sroot.iter(E.Q(tag)):
            tx = " ".join(E.txt(y) for y in h.iter(E.Q("t"))).strip()
            if _norm(tx):
                out.append(tx[:30])
    return out


# ── 서식원 글이 남았나 ───────────────────────────────────────

def _texts_of(E, root):
    hf = set()
    for tag in ("header", "footer"):
        for h in root.iter(E.Q(tag)):
            hf.update(h.iter(E.Q("p")))
    out = []
    for p in root.iter(E.Q("p")):
        if p in hf:
            continue
        out.append("".join(E.txt(t) for r in p.findall("hp:run", E.NS) for t in r.findall("hp:t", E.NS)))
    return out


STD_WORDS = {_norm(w) for w in ("수신", "수신자", "(경유)", "경유", "제목", "내부결재", "붙임", "끝", "협조자",
                                  "기안자", "검토자", "결재권자", "시행", "접수", "우", "전화", "전송", "공개")}
DATE = re.compile(r"(?:19|20)\d{2}\s*[.．]\s*\d{1,2}\s*[.．]\s*\d{1,2}|(?:19|20)\d{2}\s*년\s*\d{1,2}\s*월\s*\d{1,2}\s*일")
PLACEHOLDER = re.compile(r"○○|\[\s*\]|ⓧ|XX|xx|\d\.\s*\(\s+\)")   # 날짜 뒤 빈 요일 괄호도 자리표


def source_sets(E):
    """지금 load 된 **서식원**(아직 고치기 전)의 글 — {"body": 본문 글, "frame": 틀 글, "raw": 원래 글}.

    본문 글 — 제목 · 본문 문단 · 본문 표 칸. 산출물에 남으면 막는다(다른 문서의 글이다)
    틀 글   — 공문 머리표(제목 칸 빼고) · 표지 표(제목 칸 빼고) · 「끝.」 뒤 덩어리 · 머리말·꼬리말.
              기관마다 같은 글(기관명·주소·결재란)이라 알리기만 한다
    """
    st = Style(E)
    body, frame, raw = set(), set(), {}

    def add(bucket, tx):
        n = _norm(tx)
        if n:
            bucket.add(n)
            raw.setdefault(n, tx.strip())

    def own(p):
        return "".join(E.txt(t) for r in p.findall("hp:run", E.NS) for t in r.findall("hp:t", E.NS))

    hf = set()
    for tag in ("header", "footer"):
        for h in E.sroot.iter(E.Q(tag)):
            for p in h.iter(E.Q("p")):
                hf.add(p)
                add(frame, own(p))
    tt = st.title_target()
    title_el = tt[1] if tt else None
    p0 = st.p0
    add(body, own(p0))
    for t in (t for r in p0.findall("hp:run", E.NS) for t in r.findall("hp:tbl", E.NS)):
        tcs = list(t.iter(E.Q("tc")))
        for i, tc in enumerate(tcs):
            tx = "".join(E.txt(y) for y in tc.iter(E.Q("t")))
            prev = _norm("".join(E.txt(y) for y in tcs[i - 1].iter(E.Q("t")))) if i else ""
            data = any(tc in set(x.iter(E.Q("tc"))) for x in st.p0_data)
            add(body if (data or tc is title_el or prev == "제목") else frame, tx)
    for _k, p in st.body:
        for q in p.iter(E.Q("p")):
            if q not in hf:
                add(body, own(q))
    for p in st.tail:
        for q in p.iter(E.Q("p")):
            if q not in hf:
                add(frame, own(q))
    return dict(body=body, frame=frame - body, raw=raw)


def leaks(E, sets, md_path, keep=()):
    """지금 load 된 산출물(E)에 서식원 글이 남았는가 → (막을 것, 알릴 것).

    원고에 있는 글 · keep 에 적은 글 · 공문 틀 낱말(수신·제목·내부결재 …)은 뺀다.
    자리표(○○ · [ ])는 어디에 있든 막는다 — 기본 골격의 빈자리다.
    """
    with io.open(md_path, encoding="utf-8") as f:
        md = _norm(re.sub(r"\*\*|`|<br\s*/?>|\|", " ", f.read()))
    keepn = [_norm(k) for k in keep if _norm(k)]
    block, notice = [], []
    for t in _texts_of(E, E.sroot):
        n = _norm(t)
        if not n or n in STD_WORDS:
            continue
        ph = bool(PLACEHOLDER.search(t))
        if not ph and (len(n) < 4 or not re.search(r"[가-힣A-Za-z]", n)):
            continue
        if n in md:
            continue
        if not ph and any(n in k or k in n for k in keepn):   # 자리표는 keep 으로 넘기지 못한다 — 값을 채운다
            continue
        if ph or n in sets["body"]:
            block.append(t.strip())
        elif n in sets["frame"]:
            # 틀 글이라도 **날짜**가 든 것은 그 문서의 것이다(표지 작성일 · 시행일) — 막는다
            (block if DATE.search(t) else notice).append(t.strip())
    dedup = lambda xs: list(dict.fromkeys(xs))  # noqa: E731
    return dedup(block), dedup(notice)


# ── 꾸러미 손질 — 구역 하나만 · 서식원의 문서 정보 지우기 ─────────
def trim_package(path):
    """compose 산출물 zip 손질 — 둘째 구역부터 빼고(첫 구역만 지었다), 문서 정보(제목·설명·키워드)를 비운다."""
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        data = {i.filename: z.read(i.filename) for i in infos}
    extra = [n for n in data if re.match(r"Contents/section([1-9]\d*)\.xml$", n)]
    hpf = data.get("Contents/content.hpf")
    if hpf is not None:
        from lxml import etree
        s = hpf.decode("utf-8")
        for n in extra:
            m = re.search(r'<opf:item\b[^>]*\bid="([^"]+)"[^>]*\bhref="%s"[^>]*/>' % re.escape(n), s)
            if m:
                s = s.replace(m.group(0), "")
                s = re.sub(r'<opf:itemref\b[^>]*\bidref="%s"[^>]*/>' % re.escape(m.group(1)), "", s)
        s = re.sub(r"<opf:title>[^<]*</opf:title>", "<opf:title/>", s)
        for nm in ("subject", "description", "keyword"):
            # ★ 닫는 꼴(<…/>)은 건드리지 않는다 — 전에 그 꼴을 여는 태그로 잡아 다음 </opf:meta> 까지 삼켜 XML 이 깨졌다
            s = re.sub(r'(<opf:meta name="%s"[^>]*?[^/>]>)[^<]*(</opf:meta>)' % nm, r"\1\2", s)
        try:
            etree.fromstring(s.encode("utf-8"))
            data["Contents/content.hpf"] = s.encode("utf-8")
        except etree.XMLSyntaxError:
            pass                                    # 손질이 XML 을 깨면 원래 것을 둔다
    if extra and "Contents/header.xml" in data:
        h = data["Contents/header.xml"].decode("utf-8")
        h = re.sub(r'(<hh:head\b[^>]*\bsecCnt=")\d+(")', r"\g<1>1\2", h, count=1)
        data["Contents/header.xml"] = h.encode("utf-8")
    tmp = path + ".trim"
    with zipfile.ZipFile(tmp, "w") as z:
        for i in infos:
            if i.filename in extra:
                continue
            zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            zi.compress_type = i.compress_type
            zi.external_attr = i.external_attr
            z.writestr(zi, data[i.filename])
    os.replace(tmp, path)
    return extra


# ── 검사·게이트가 쓰는 것 ──────────────────────────────────────
def info(out_path):
    """산출물이 서식 입히기로 지은 것이면 {"head", "source", "task", "kind", "size", "keep"} — 아니면 None.

    과업 폴더(산출물 옆 또는 `붙임문서/` 위)의 `_작업/4-편집.py` BUILDS 에서 찾는다. 분량 기준은 `_작업/1-기준본.md`
    의 `<!-- 분량 -->` (②단계는 기관 분포 · ③단계는 기본 선).
    """
    out_abs = os.path.abspath(out_path)
    d = os.path.dirname(out_abs)
    task = next((t for t in (d, os.path.dirname(d)) if os.path.isfile(os.path.join(t, "_작업", "4-편집.py"))), None)
    if task is None:
        return None
    try:
        import build as _B
        specs = _B._load_specs(task)
    except Exception:                           # noqa: BLE001
        return None
    for sp in specs:
        if not sp.get("compose") or sp.get("copy"):
            continue
        if os.path.abspath(os.path.join(task, sp["output"])) != out_abs:
            continue
        size = {}
        try:
            with io.open(os.path.join(task, "_작업", S.NAME), encoding="utf-8") as f:
                size = S.study_size(f.read())
        except OSError:
            pass
        rel = sp["output"].replace("\\", "/")
        return {"head": sp["compose"], "source": sp["source"], "task": task, "size": size,
                "kind": "붙임" if rel.startswith("붙임문서/") or "/붙임문서/" in rel else "공문",
                "keep": tuple(sp.get("keep", ()))}
    return None


# 서식 입히기 산출물의 분량 선 — 기준이 같은 종류 결재본이 아니라 어림(기관 분포·기본 선)이라 복제보다 너그럽다
SIZE_LIMITS = {"공문": (1.6, 150, 1.2, 60), "붙임": (1.8, 300, 1.3, 150)}   # (막는 배율, 막는 글자, 알리는 배율, 알리는 글자)


# ── 서식 지문(후보 고르기용) ─────────────────────────────────
def fingerprint(path):
    """서식원 한 벌을 한 줄로 — 「표지 표 · 단계 상자 Ⅰ. / 1. / 가. · ※ · 표 2」. 못 읽으면 None."""
    import tempfile
    import shutil
    import pack
    import hwpx as E
    tmp = tempfile.mkdtemp(prefix="gongmun_fp_")
    try:
        pack.unpack(path, tmp)
        E.load(tmp)
        E.LOADED_FILE = os.path.abspath(path)
        return Style(E).summary()
    except Exception:
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__.strip())
        sys.exit(2)
    for p in sys.argv[1:]:
        print("%s — %s" % (os.path.basename(p), fingerprint(p)))
