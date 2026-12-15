# -*- coding: utf-8 -*-
"""기준본 읽기 — 원고를 쓰기 **전에** 기준본의 구성·분량·쓰는 방식을 읽는다 (3.1).

    study <과업>            `_작업/1-기준본.md` 를 쓴다 — 뼈대 · 분량 · 구성 대조 틀 · 전문

★ 왜 — 3.0 까지는 원고(시작 구간)를 먼저 쓰고 기준본(제작 구간 `pick`)을 나중에 골랐다.
  문서도 「기준본은 형식의 표본」이라고만 가르쳤다. 그래서 서식은 결재본을 닮는데
  **장 구성·분량·무엇을 쓰고 안 쓰는지**는 모델이 제 식으로 지었다 — 결재본에 없는 「추진 배경」
  「기대효과」 장이 붙고, 한 줄이던 항목이 세 줄이 됐다(3.0.6 현장 사용 보고).
  이제 원고 전에 기준본을 읽고, 원고에 「구성 대조」를 적는다. 게이트 ① 과 `confirm` 이 그것을 본다.

★ 기준본에서 가져오는 것 — 장 구성과 순서 · 항목마다 쓰는 양 · 문장 끝 · 표로 쓸 것과 문단으로 쓸 것 ·
  **쓰지 않는 것**. 가져오지 않는 것 — 번호·날짜·수치·이름 같은 사실(그것은 이번 자료에서 뽑는다).

★ 재는 법은 검사 ⓛ(분량)와 같은 함수(`measure`)다 — 원고 때 본 수치와 검사 때 보는 수치가 갈리지 않게.
  서술 = **표 밖 문단**의 글자(빈칸 뺌). 표는 일정·명단처럼 자료에 따라 늘어나는 것이라 따로 센다.
"""
import io
import os
import re
import zipfile

HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": HP}
SPECIAL = {"fwSpace": "　", "nbSpace": " ", "tab": "\t", "lineBreak": "\n"}
NAME = "1-기준본.md"                       # 작업 파일 — 배턴(ORDER)이 아니다. 대시보드 단계를 바꾸지 않는다
VER = "3.2"

# 항목 기호 — 앞이 윗 단계다. 맨 위 단계는 앞 넷 중 문서에 나오는 가장 높은 것으로 잡는다
LEVELS = (
    ("Ⅰ.", re.compile(r"^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]\s*[.．]?\s*(?=\S)")),
    # 「1. 관련」 — 뒤가 날짜의 이음(「12. 25.」)이면 항목이 아니다. 「4. 1:다 컨설팅」「1. 1라운드」는 항목이다(실제 결재본으로 확인)
    ("1.", re.compile(r"^\d{1,2}\s*[.．]\s+(?!\d{1,2}\s*[.．](?:\s|\d|\(|$))")),
    ("□", re.compile(r"^□(?!□)\s*")),
    ("가.", re.compile(r"^[가나다라마바사아자차카타파하]\s*[.．]\s*(?=\S)")),
    # 「< 모집 개요 >」「【 추진 일정 】」 — 한 줄 전체가 괄호 제목. 앞 넷이 없을 때만 맨 위가 된다(표 이름 「< 세부 일정 >」과 갈리게)
    ("<>", re.compile(r"^[<〈《【\[]\s*[^<>〈〉《》【】\[\]]{1,30}\s*[>〉》】\]]\s*$")),
    ("◇", re.compile(r"^[◇◆](?![◇◆])\s*")),
    ("1)", re.compile(r"^\d{1,2}\s*\)\s*")),
    ("가)", re.compile(r"^[가나다라마바사아자차카타파하]\s*\)\s*")),
    ("(1)", re.compile(r"^[(（]\s*\d{1,2}\s*[)）]\s*")),
    ("○", re.compile("^[○❍◦◯\uf06d](?![○❍◦◯])\\s*")),
    ("-", re.compile(r"^[-‐–·ㆍ•]\s+")),
    ("※", re.compile(r"^※\s*")),
)
TOP_CAND = 5                                # 맨 위 단계가 될 수 있는 것 — Ⅰ. · 1. · □ · 가. · <괄호 제목>
ATTACH = re.compile(r"^붙\s*임(?![가-힣])")


def Q(t):
    return "{%s}%s" % (HP, t)


def _t(t):
    out = [t.text or ""]
    for c in t:
        tag = c.tag.split("}")[-1] if isinstance(c.tag, str) else ""
        out.append(SPECIAL.get(tag, ""))
        out.append(c.tail or "")
    return "".join(out)


def _ptext(p):
    """문단 **자기** 글자 — 문단에 안긴 표의 글자는 넣지 않는다."""
    return "".join(_t(y) for r in p.findall("hp:run", NS) for y in r.findall("hp:t", NS))


def _n(s):
    return len(re.sub(r"\s+", "", s or ""))


def _sections(path):
    from lxml import etree
    with zipfile.ZipFile(path) as z:
        names = sorted((n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)),
                       key=lambda n: int(re.findall(r"\d+", n)[-1]))
        return [etree.fromstring(z.read(n)) for n in names]


BARE = re.compile(r"^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]|\d{1,2}|[가나다라마바사아자차카타파하])\s*[.．)]?$")


def _head_table(t):
    """한 줄 상자 표(행 2개·칸 4개 이하)가 장 머리면 그 글 — 아니면 None.

    두 꼴을 읽는다 — ① 글 전체가 장 머리 기호로 시작(「Ⅰ. 개요」 · 「□ 추진 목적」)
    ② 첫 칸이 기호만이고 다음 칸이 한글 제목(「1 │ 사업 개요」 · 「Ⅱ │ │ 추진 내용」 — 색 칸 상자에 흔하다)
    """
    trs = t.findall("hp:tr", NS)
    tcs = [tc for tr in trs for tc in tr.findall("hp:tc", NS)]
    if not trs or len(trs) > 2 or len(tcs) > 4:
        return None
    cells = [re.sub(r"\s+", " ", "".join(_t(y) for y in tc.iter(Q("t")))).strip() for tc in tcs]
    full = [c for c in cells if c]
    tx = " ".join(full)
    if not tx or len(tx) > 100:
        return None
    i, _m = level_of(tx)
    if i is not None and i < TOP_CAND:
        return tx
    if len(full) >= 2 and BARE.match(full[0]) and re.search(r"[가-힣○]{2}", " ".join(full[1:])):
        return tx
    return None


def _frame(t, auto=None):
    """본문을 통째로 담은 틀 표(칸 둘 이하 · 칸 안 문단 넷 이상) → [(글, 안긴 표 수, 장 머리 상자인가, 자동 머리)…] — 아니면 None.

    ★ 공고·간이 기안·일부 보고서는 본문 전체를 테두리 표 한두 칸에 넣는다. 표 밖 문단만 세면 서술이 0 이 되고
      뼈대도 비어, 기준본을 읽었는데 아무것도 못 배운다(공개 공고문으로 실측).
    """
    tcs = [tc for tr in t.findall("hp:tr", NS) for tc in tr.findall("hp:tc", NS)]
    if not tcs or len(tcs) > 2:
        return None
    ps = [p for tc in tcs for sl in tc.findall("hp:subList", NS) for p in sl.findall("hp:p", NS)]
    if len([p for p in ps if _ptext(p).strip()]) < 4:
        return None
    out = []
    for p in ps:
        tx = _ptext(p).strip()
        inner = [x for r in p.findall("hp:run", NS) for x in r.findall("hp:tbl", NS)]
        nt = 0
        for x in inner:
            ht = _head_table(x)
            if ht:
                out.append((ht, 0, True, None))
            else:
                nt += 1
        if tx or nt:
            out.append((tx, nt, False, (auto or {}).get(p.get("paraPrIDRef"))))
    return out


AUTO_ORDER = {"OUTLINE": 0, "NUMBER": 1, "BULLET": 2}


def _auto_heads(path):
    """paraPr id → 자동 머리 열쇠 (단계, 종류 순) — 한글의 개요·문단 번호·글머리표. 없으면 빈 사전.

    ★ 「□ ○ 1. 가.」를 글자로 치지 않고 한글의 문단 머리로 다는 문서가 있다 — 기호가 본문 글자에 없어서
      글만 보면 뼈대가 비어 보인다(공개 시험 문서 39건에서 확인).
    """
    from lxml import etree
    HH = "http://www.hancom.co.kr/hwpml/2011/head"
    try:
        with zipfile.ZipFile(path) as z:
            h = etree.fromstring(z.read("Contents/header.xml"))
    except (KeyError, OSError, zipfile.BadZipFile, etree.XMLSyntaxError):
        return {}
    out = {}
    for pp in h.iter("{%s}paraPr" % HH):
        hd = pp.find("{%s}heading" % HH)
        if hd is None or hd.get("type") not in AUTO_ORDER:
            continue
        try:
            lv = int(hd.get("level") or 0)
        except ValueError:
            lv = 0
        out[pp.get("id")] = (lv, AUTO_ORDER[hd.get("type")])
    return out


def level_of(text):
    s = (text or "").strip()
    for i, (mark, rx) in enumerate(LEVELS):
        if rx.match(s):
            return i, mark
    return None, None


def measure(path):
    """한 문서 → {chars, paras, tables, table_chars, avg, longest, paras_list:[(글자, 글)], heads}.

    chars  서술 — 표 밖 문단 글자 수(빈칸 뺌)
    paras  글자가 있는 표 밖 문단 수
    heads  [{lv, mark, label, chars, paras, tables}] — 맨 위·둘째 단계 항목과 그 아래 양
    """
    secs = _sections(path)
    auto = _auto_heads(path)
    items = []                                  # (글, 그 문단에 안긴 표 수, 장 머리 상자인가, 자동 머리 열쇠)
    tables = tchars = 0
    for sec in secs:
        for p in sec.findall("hp:p", NS):
            tx = _ptext(p).strip()
            nt, heads_in = 0, []
            framed = []
            for t in (t for r in p.findall("hp:run", NS) for t in r.findall("hp:tbl", NS)):
                ht = _head_table(t)
                if ht:                          # 「Ⅰ │ ○○ 개요」 같은 한 줄 상자 — 표가 아니라 장 머리다
                    heads_in.append(ht)
                    continue
                fr = _frame(t, auto)
                if fr is not None:              # 본문을 통째로 담은 틀 표 — 표가 아니라 본문이다
                    framed += fr
                    continue
                nt += 1
                tables += 1
                tchars += _n("".join(_t(y) for y in t.iter(Q("t"))))
            if tx or nt:
                items.append((tx, nt, False, auto.get(p.get("paraPrIDRef"))))
            for ht in heads_in:
                items.append((ht, 0, True, None))
            for ftx, fnt, fhd, fak in framed:
                tables += fnt
                items.append((ftx, fnt, fhd, fak))
    paras = [(t, nt) for t, nt, hd, _ak in items if t and not hd]
    chars = sum(_n(t) for t, _ in paras)

    # 항목 갈래 — 글자 기호면 ("글", 순번), 한글 자동 머리면 ("자동", (단계, 종류)), 장 머리 상자면 ("상자", 0)
    def cls(t, hd, ak):
        if hd:
            return ("상자", 0)
        i, _m = level_of(t)
        if i is not None:
            return ("글", i)
        if ak is not None:
            return ("자동", ak)
        return None

    seen = {}
    for t, _, hd, ak in items:
        if t:
            c = cls(t, hd, ak)
            if c is not None:
                seen[c] = seen.get(c, 0) + 1
    # 맨 위 단계 — ① 장 머리 상자가 둘 이상이면 상자 ② 아니면 글자 기호 앞 다섯 중 문서에 둘 이상 나오는 가장 높은 것
    # ③ 글자 기호가 없으면 한글 자동 머리의 가장 높은 단계. 둘째 단계는 그 아래 가장 높은 갈래
    texts = sorted(k for k in seen if k[0] == "글" and k[1] < len(LEVELS) - 2)
    autos = sorted(k for k in seen if k[0] == "자동")
    if seen.get(("상자", 0), 0) >= 2:
        top = ("상자", 0)
        second = texts[0] if texts else (autos[0] if autos else None)
    else:
        tops = [k for k in texts if k[1] < TOP_CAND]
        if tops:
            top = next((k for k in tops if seen[k] >= 2), tops[0])
            below = [k for k in texts if k[1] > top[1]]
            second = below[0] if below else None
        elif autos:
            top = next((k for k in autos if seen[k] >= 2), autos[0])
            below = [k for k in autos if k > top]
            second = below[0] if below else None
        else:
            top = second = None
    heads, cur, attach = [], None, False
    for t, nt, hd, ak in items:
        if not t:
            if cur is not None:
                cur["tables"] += nt
            continue
        c = cls(t, hd, ak)
        if ATTACH.match(t):
            # ★ 「붙임 1. … 2. … 끝.」 — 붙임 목록의 번호는 장이 아니다. 여기부터는 한 덩어리 「붙임」
            cur = {"lv": 0, "mark": "붙임", "label": "붙임", "chars": 0, "paras": 0, "tables": 0}
            heads.append(cur)
            attach = True
        elif top is not None and c is not None and c in (top, second) and not attach:
            mark = (level_of(t)[1] or "상자") if c[0] == "상자" else (LEVELS[c[1]][0] if c[0] == "글" else "자동")
            lab = label(t) if c[0] != "자동" else "(자동) " + label(t)
            cur = {"lv": 0 if c == top else 1, "mark": mark, "label": lab, "chars": 0, "paras": 0, "tables": 0}
            heads.append(cur)
        if cur is not None and not hd:
            cur["chars"] += _n(t)
            cur["paras"] += 1
            cur["tables"] += nt
    # 둘째 단계 양은 그 위 장에도 들어간다 — 장 양은 다음 장 머리까지 전부
    for k, h in enumerate(heads):
        if h["lv"] == 0:
            j = k + 1
            while j < len(heads) and heads[j]["lv"] == 1:
                h["chars"] += heads[j]["chars"]
                h["paras"] += heads[j]["paras"]
                h["tables"] += heads[j]["tables"]
                j += 1
    lens = sorted((_n(t) for t, _ in paras), reverse=True)
    return {"chars": chars, "paras": len(paras), "tables": tables, "table_chars": tchars,
            "avg": (chars / len(paras)) if paras else 0.0, "longest": lens[0] if lens else 0,
            "paras_list": [(_n(t), t) for t, _ in paras], "heads": heads,
            "top": (None if top is None else "상자" if top[0] == "상자" else
                    LEVELS[top[1]][0] if top[0] == "글" else "자동")}


def label(text, width=16):
    """항목 머리 — 기호 + 앞 낱말. 사실(번호·날짜·괄호 안)은 떼어 낸다 — 원고 「구성 대조」에 옮겨 적는 글이다."""
    s = re.sub(r"\s+", " ", (text or "").strip())
    # 항목 이름 뒤 쌍점(「일시: …」 「관련:…」)에서 자른다 — 「1:다 컨설팅」 같은 비율 표기의 쌍점은 아니다
    head = re.split(r"(?<=[가-힣])\s*[:：]|[:：](?=\s|$)", s, 1)[0]
    # 소괄호부터는 뗀다 — 날짜·번호가 든다. 「」·[] 는 둔다 — 「5. [○○] 프로젝트 내 위치」처럼 장 이름이 괄호로 시작한다
    head = re.split(r"[(（]", head, 1)[0].strip() or head.strip()
    head = re.sub(r"\d{3,}", "…", head)
    if len(head) > width:
        head = head[:width].rstrip() + "…"
    return head or s[:width]


def key(s):
    """구성 대조 칸 맞대기 — 빈칸·문장부호를 뺀다."""
    return re.sub(r"[\s·.．:：,()（）\[\]「」『』…\-–—]+", "", s or "")


# ── 원고 쪽 판정 (게이트 ① · confirm · build) ───────────────────────────────
VERDICTS = {"같음": "같음", "그대로": "같음", "동일": "같음",
            "바꿈": "바꿈", "변경": "바꿈", "고침": "바꿈", "합침": "바꿈", "나눔": "바꿈",
            "더함": "더함", "추가": "더함", "신설": "더함",
            "뺌": "뺌", "삭제": "뺌", "생략": "뺌", "없앰": "뺌"}
KEYS_RE = re.compile(r"<!--\s*구성 대조 칸\s*:\s*(.*?)-->", re.S)
SIZE_RE = re.compile(r"<!--\s*분량\s*:\s*(.*?)-->", re.S)
NONE_RE = re.compile(r"<!--\s*기준본 없음")
STD_RE = re.compile(r"<!--\s*표준 구성 칸\s*:\s*필수=(.*?)\s*;\s*선택=(.*?)-->", re.S)


def study_std(sm):
    """`1-기준본.md` → (표준 구성 필수 칸, 선택 칸) — ②③단계 종류만. 없으면 (set(), set())."""
    m = STD_RE.search(sm or "")
    if not m:
        return set(), set()
    sp = lambda x: {k.strip() for k in x.split(" | ") if k.strip()}  # noqa: E731
    return sp(m.group(1)), sp(m.group(2))


def study_keys(sm):
    """`1-기준본.md` → 원고 「구성 대조」 에 빠짐없이 있어야 할 칸 이름들."""
    m = KEYS_RE.search(sm or "")
    if not m:
        return []
    return [x.strip() for x in m.group(1).split(" | ") if x.strip()]


def study_size(sm):
    """`1-기준본.md` → {"공문": 서술 글자, "붙임": 서술 글자}"""
    m = SIZE_RE.search(sm or "")
    out = {}
    for k, v in re.findall(r"(공문|붙임)\s*=\s*(\d+)", m.group(1) if m else ""):
        out[k] = int(v)
    return out


def _section(t, head):
    m = re.search(r"^##\s*[^\n]*%s[^\n]*$(.*?)(?=^##\s|\Z)" % re.escape(head), t or "", re.S | re.M)
    return m.group(1) if m else None


def table_rows(body):
    """md 표 → [[칸…]…] (머리줄·구분줄 뺌)."""
    rows, head = [], True
    for ln in (body or "").splitlines():
        s = ln.strip()
        if not (s.startswith("|") and s.endswith("|")):
            head = True
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        if head:
            head = False
            continue
        rows.append(cells)
    return rows


_PH = re.compile(r"^\s*([\{（(<\[].*[\}）)>\]]|…|\.\.\.|-|—)?\s*$")


def judge(md, sm):
    """원고 본문 md · `1-기준본.md` 본문 sm → (막을 것, 경고). sm 이 None 이면 기준본을 안 읽은 것이다."""
    bad, warn = [], []
    if sm is None:
        bad.append("원고 전에 기준본을 읽지 않았다 — `study <과업>` 이 `_작업/%s` 를 남긴다. "
                   "구성·분량·쓰는 방식을 거기서 읽고 원고를 쓴다 (① §0-3)" % NAME)
        return bad, warn
    none = bool(NONE_RE.search(sm))
    keys = study_keys(sm)
    learned = _section(md, "기준본에서 읽은 것")
    if not none:
        lines = [l for l in (learned or "").splitlines()
                 if re.match(r"^\s*([-*·•]|\d+[.)])\s+\S", l) and not _PH.match(re.sub(r"^\s*([-*·•]|\d+[.)])\s+", "", l))
                 and len(re.sub(r"\s", "", l)) >= 8]
        if learned is None:
            bad.append("원고에 「기준본에서 읽은 것」 절이 없다 — 장 구성·항목마다 쓰는 양·문장 끝·쓰지 않는 것을 "
                       "세 줄 이상 (① §0-3)")
        elif len(lines) < 3:
            bad.append("「기준본에서 읽은 것」이 %d줄 — 세 줄 이상. 무엇을 닮을지 적어야 원고가 그것을 따른다 (① §0-3)"
                       % len(lines))
    sec = _section(md, "구성 대조")
    if sec is None:
        if keys:
            bad.append("원고에 「구성 대조」 절이 없다 — 기준본 장마다 원고의 어느 장이 됐는지(같음·바꿈·더함·뺌)와 "
                       "사유. 틀은 `_작업/%s` 에 있다 (① §0-3)" % NAME)
        return bad, warn
    rows = [r for r in table_rows(sec) if any(c.strip() for c in r)]
    if keys and not rows:
        bad.append("「구성 대조」 표가 비었다 — 기준본 장 %d개를 한 줄씩 (① §0-3)" % len(keys))
        return bad, warn
    have = [key(r[0]) for r in rows]
    miss = [k for k in keys if not any(key(k) and key(k) in h for h in have)]
    if miss:
        bad.append("「구성 대조」에 기준본 장 %d개가 없다 — %s · 빼려면 「뺌」과 사유로 적는다 (① §0-3)"
                   % (len(miss), " · ".join(miss[:4]) + (" …" if len(miss) > 4 else "")))
    for r in rows:
        r = r + [""] * (4 - len(r))
        v = VERDICTS.get(re.sub(r"\s|\*", "", r[2]))
        name = r[0] if key(r[0]) else (r[1] or "?")
        if not v:
            bad.append("「구성 대조」 「%s」 판정 칸 — 같음·바꿈·더함·뺌 중 하나 (지금 %r)" % (name[:20], r[2][:10]))
        elif v != "같음" and (not r[3].strip() or _PH.match(r[3])):
            bad.append("「구성 대조」 「%s」 %s — 사유가 비었다. 기준본과 다르게 쓰는 까닭을 적는다" % (name[:20], v))
    n_add = sum(1 for r in rows if VERDICTS.get(re.sub(r"\s|\*", "", (r + ["", "", ""])[2])) == "더함")
    # ★ 더한 장이 기준본 장의 셋에 하나를 넘으면 알린다 — 공문·붙임 장을 함께 세므로 붙임만 보면 더 많이 는 것이다
    #   (현장 사례: 붙임 여섯 장에 셋을 더하고 하나를 뺐다)
    if keys and n_add >= 2 and n_add * 3 >= len(keys):
        warn.append("「구성 대조」에 더한 장이 %d개 — 기준본 장 %d개에 견주어 많이 늘었다. 늘린 만큼 길어진다 — 꼭 새 장이어야 하는지, "
                    "기존 장 안에 한 줄로 넣을 수 없는지 본다 (① §2 · §4-0)" % (n_add, len(keys)))
    # ★ 뺀 장은 하나하나 알린다 — 실제 세션 시험: 「기대 효과」를 「자료에 근거가 없다」며 빼고 확인 없이 지었다.
    #   취지·목적·기대 효과 같은 장은 자료가 아니라 사업의 목적에서 나온다. 빼는 것은 사용자의 방식을 바꾸는 일이다
    dropped = [(n, w) for v, n, w in changes(md) if v == "뺌"]
    # ★ 3.2 — 유형 표준 구성의 **선택 장**은 빼도 알리지 않는다. 필수 장은 「사용자의 결재본」이 아니라 「표준 구성의 필수 장」이다
    req, opt = study_std(sm)
    if req or opt:
        _std_req = [(n, w) for n, w in dropped if key(n) in {key(k) for k in req}]
        dropped = [(n, w) for n, w in dropped if key(n) not in {key(k) for k in req | opt}]
        if _std_req:
            warn.append("유형 표준 구성의 **필수 장** %d개를 뺐다 — %s (사유: %s) — 이 종류 문서에 흔히 있는 장이다. 자료가 없으면 수치·날짜만 "
                        "비우고 장은 둔다. 빼려면 원고와 함께 사용자에게 묻는다 (① §0-3)"
                        % (len(_std_req), " · ".join("「%s」" % n[:24] for n, _ in _std_req[:3]), _std_req[0][1][:40] or "—"))
    if dropped:
        warn.append("기준본 장 %d개를 뺐다 — %s (사유: %s) — 사용자의 결재본에 있던 장이다. 자료가 없어서라면 빼지 말고 "
                    "기준본의 쓰는 방식으로 쓴다(목적·기대 효과는 사업 목적에서 나온다 · 수치·날짜만 비운다). "
                    "빼려면 원고와 함께 사용자에게 묻는다 (① §0-3)"
                    % (len(dropped), " · ".join("「%s」" % n[:24] for n, _ in dropped[:3]) + (" …" if len(dropped) > 3 else ""),
                       dropped[0][1][:40] or "—"))
    return bad, warn


def changes(md):
    """원고 「구성 대조」에서 기준본 구성을 바꾼 줄 → [(뺌|더함, 기준본 장 또는 원고 장, 사유)…]."""
    sec = _section(md or "", "구성 대조")
    out = []
    for r in table_rows(sec or ""):
        r = r + [""] * (4 - len(r))
        v = VERDICTS.get(re.sub(r"\s|\*", "", r[2]))
        if v in ("뺌", "더함"):
            nm = r[0].strip() if key(r[0]) else r[1].strip()
            out.append((v, nm or "?", r[3].strip()))
    return out


def wonko_size(md):
    """원고의 공문 절 · 나머지 산출물 절 서술 글자 → {"공문": n, "붙임": n}. 표 줄·제목 줄·자리표는 뺀다."""
    out = {"공문": 0, "붙임": 0}
    skip = ("읽는 사람", "산출물 매핑", "빈칸", "확인 필요", "구성 대조", "기준본에서 읽은 것", "조사", "요지 판단")
    for m in re.finditer(r"^##\s*([^\n]*)$(.*?)(?=^##\s|\Z)", md or "", re.S | re.M):
        head, body = m.group(1), m.group(2)
        if any(s in head for s in skip):
            continue
        kind = "공문" if "공문" in head else "붙임"
        for ln in body.splitlines():
            s = ln.strip()
            if not s or s.startswith(("|", "#", ">", "<!--", "```")):
                continue
            s = re.sub(r"^[-*]\s+", "", s).replace("**", "")
            out[kind] += _n(s)
    return out


# ── 3.2 공문 요지 점검 — 판단 거리를 찾아 보인다(막지 않는다) ─────────────────────────────────
#   ★ 왜 — 「공문이 장황하다 · 관련을 너무 많이 잡는다」(현장 사용 보고). 기준본 대비 분량(size_warn · ⓛ)만으로는
#     기준본 자체가 길면 그만큼 길어도 통과했다.
#   ★★ 그러나 **기계식으로 줄이게 하면 안 된다** — 결재자가 판단에 쓰는 내용이 빠질 수 있다(사용자 지적). 그래서 이 점검은
#     막지 않고 **판단할 자리**를 찾아 보인다: 길다는 신호(관련 건수 · 조항 나열 · 긴 도입 · 두 줄 항목 · 해설 · 분량)와
#     **빠졌다는 신호**(붙임에 있는 소요예산·일시가 공문에 없다 · 소요예산에 표가 없다)를 함께 본다. 걸린 자리는 원고
#     「요지 판단」 표에 남김·붙임으로·뺌과 사유를 적고 사용자에게 보인다. 「붙임으로」 옮긴 것은 붙임 절에 있는지 대조한다.
#   선은 사용자 기관의 결재본 두 건에서 쟀다 — 요지가 바로 잡히는 결과보고(관련 1 · 도입 49폭 · 항목 최대 36폭 · 211자)와
#   장황하다고 지적받은 계획(안)(관련 6 · 도입 123폭 · 항목 최대 92폭 · 408자). 폭은 전각 1 · 반각 0.5 — 공문 한 줄이 47폭 안팎.
BRIEF_REL = 4                              # 「1. 관련」 이만큼부터 건마다 판단
BRIEF_LEAD_EM = 75                         # 도입 문장(「2. …합니다.」) 폭 — 두 줄을 넘기면
BRIEF_ITEM_EM = 47                         # 개요 항목(가.~) 한 줄 폭
BRIEF_ITEMS_MAX = 7                        # 개요 항목 수(가.~사.)
BRIEF_BODY_MAX = 350                       # 「2.」 이하 서술(빈칸 뺀 글자) — 표는 세지 않는다
BRIEF_ARTICLES = 3                         # 관련 한 줄의 조항 수(제N조) — 셋부터는 세부 근거일 수 있다
_BRIEF_EXPLAIN = re.compile(r"로\s*하며|하되|관련\s*[가-하]\s*[목호]|에\s*반영|확정하여|하는\s*경우|경우에는")
_META = ("읽는 사람", "산출물 매핑", "빈칸", "확인 필요", "구성 대조", "기준본에서 읽은 것", "조사", "요지 판단")
_BUDGET = re.compile(r"소요\s*예산|집행\s*(금액|예산|내역)|예산\s*(내역|편성)|사업비\s*(내역|편성)")
_MONEY = re.compile(r"금?\s*\d{1,3}(,\d{3})+\s*원|\d{4,}\s*원")
_DATE = re.compile(r"20\d\d\.\s*\d{1,2}\.\s*\d{1,2}\.")


def _em(s):
    return sum(0.5 if (ord(ch) < 0x1100 or ch == " ") else 1.0 for ch in s or "")


def _md_sections(md):
    """원고 → [(절 머리, 본문)] — `## ` 단위."""
    return [(m.group(1), m.group(2)) for m in re.finditer(r"^##\s*([^\n]*)$(.*?)(?=^##\s|\Z)", md or "", re.S | re.M)]


def _text_lines(body):
    out = []
    for ln in (body or "").splitlines():
        s = ln.strip()
        if not s or s.startswith(("#", ">", "<!--", "```")):
            continue
        out.append(re.sub(r"^[-*]\s+", "", s).replace("**", "").strip())
    return out


def _gongmun_lines(md):
    """원고의 공문 절 줄들 — 표 줄도 남긴다(「|」 로 시작). 앞 기호 `- `·`**` 를 벗긴다."""
    for head, body in _md_sections(md):
        if "공문" in head and not any(s in head for s in _META):
            return _text_lines(body)
    return None


def _attach_text(md):
    return "\n".join(body for head, body in _md_sections(md)
                     if "공문" not in head and not any(s in head for s in _META))


def _budget_table_gaps(lines):
    """소요예산 줄 뒤에 표가 없는 자리 → [그 줄]. 다음 같은 깊이 항목·장 머리 전까지 「|」 줄이 없으면 빠진 것이다.
    「소요예산: 없음」처럼 돈이 없는 줄은 뺀다."""
    gaps = []
    for i, s in enumerate(lines):
        if s.startswith("|") or not _BUDGET.search(s) or re.search(r"없음|해당\s*없", s):
            continue
        lv = level_of(s)[1]
        has = False
        for nx in lines[i + 1:]:
            if nx.startswith("|"):
                has = True
                break
            nlv = level_of(nx)[1]
            if nlv and (nlv == lv or nlv in ("Ⅰ.", "1.") and lv not in ("Ⅰ.",)) and not _BUDGET.search(nx):
                break
            if re.match(r"^붙\s*임", nx):
                break
        if not has:
            gaps.append(s)
    return gaps


def _judged(md):
    """원고 「요지 판단」 표 → [(자리, 판단, 사유)] — 판단은 남김 · 붙임으로 · 뺌."""
    for head, body in _md_sections(md):
        if "요지 판단" not in head:
            continue
        rows = []
        for ln in body.splitlines():
            c = [x.strip() for x in ln.strip().strip("|").split("|")] if ln.strip().startswith("|") else []
            if len(c) >= 2 and not re.match(r"^:?-{2,}", c[0]) and c[0] not in ("자리", "항목"):
                rows.append((c[0], re.sub(r"\s", "", c[1]), c[2] if len(c) > 2 else ""))
        return rows
    return None


def gongmun_brief(md):
    """원고 공문 절의 요지 점검 → (막을 것, 알릴 것). **막을 것은 늘 비어 있다** — 판단 거리만 찾는다(3.2).

    알릴 것: 판단할 자리(길다는 신호) · 빠진 요지(붙임에 있는데 공문에 없다) · 소요예산에 표가 없다 ·
    「요지 판단」 표가 없거나, 붙임으로 옮긴다 한 것이 붙임에 없거나, 아예 뺀 것."""
    L = _gongmun_lines(md)
    if not L:
        return [], []
    warn, spots = [], []
    rel, lead, items, body = [], "", [], 0
    state = None
    for s in L:
        if s.startswith("|"):
            continue
        if re.match(r"^제\s*목\s*[:：]", s) or re.match(r"^붙\s*임(?=[\s　:：]|$)", s):
            state = "붙임" if s.startswith("붙") else state
            continue
        m1 = re.match(r"^1\.\s*관련\s*[:：]?\s*(.*)$", s)
        if m1:
            state = "관련"
            if m1.group(1).strip():
                rel.append(m1.group(1).strip())
            continue
        m2 = re.match(r"^([2-9])\.\s*(.*)$", s)
        if m2:
            state = "본문"
            body += _n(m2.group(2))
            if m2.group(1) == "2":
                lead = m2.group(2).strip()
            continue
        mi = re.match(r"^([가-하])\.\s*(.*)$", s)
        if state == "관련" and mi:
            rel.append(mi.group(2).strip())
        elif state == "본문":
            body += _n(s)
            if mi:
                items.append(s)
            elif not items and lead and not re.match(r"^(\d+\)|[①-⑳]|※)", s):
                lead += " " + s                     # 도입 문장이 원고에서 두 줄로 쓰였다
    # ── 길다는 신호 — 줄이라는 뜻이 아니다. 자리마다 결재자에게 필요한지 판단한다
    if len(rel) >= BRIEF_REL:
        spots.append("「1. 관련」 %d건 — 건마다 이 결재를 낳은 문서인가(이 일을 하라고 정한 조항·요청 · 직접 상위 결재)" % len(rel))
    for r in rel:
        k = len(re.findall(r"제\s*\d+\s*조", r))
        if k >= BRIEF_ARTICLES:
            spots.append("관련 「%s」 조항 %d개 — 이 결재의 근거 조항인가, 안건별 근거(붙임 근거 칸)인가" % (r[:24], k))
    if lead:
        core = re.sub(r"^위\s*(호|와)\s*관련하여\s*,?\s*", "", lead)
        if _em(lead) > BRIEF_LEAD_EM:
            spots.append("도입 문장 %.0f폭(두 줄 넘음) — 문장 안에 늘어놓은 목적·안건이 아래 항목·제목과 겹치는가" % _em(lead))
        elif core.count(",") >= 2:
            spots.append("도입 문장에 쉼표 %d개 — 늘어놓은 것이 아래 항목과 겹치는가" % core.count(","))
    for x in items:
        lab = re.split(r"[:：]", x, 1)[0][:12]
        if _em(x) > BRIEF_ITEM_EM:
            spots.append("「%s」 %.0f폭(한 줄 넘음) — 결재자가 볼 값인가, 붙임에 둘 설명·조건인가" % (lab, _em(x)))
        mm = _BRIEF_EXPLAIN.search(x)
        if mm:
            spots.append("「%s」 「%s」 — 해설·상호참조가 결재에 필요한가" % (lab, mm.group(0)))
    if len(items) > BRIEF_ITEMS_MAX:
        spots.append("개요 항목 %d개 — 붙임에 있는 상세를 다시 풀었는가" % len(items))
    if body > BRIEF_BODY_MAX:
        spots.append("「2.」 이하 서술 %d자(요지가 바로 잡히는 공문은 300자 안쪽이었다)" % body)
    # ── 빠졌다는 신호 — 결재자가 공문에서 봐야 할 요지
    att = _attach_text(md)
    gm = "\n".join(L)
    miss = []
    if _MONEY.search(att) and not _MONEY.search(gm) and not re.search(r"소요\s*예산\s*[:：]?\s*없음", gm):
        miss.append("소요예산(금액)")
    if _DATE.search(att) and not _DATE.search(re.sub(r"^1\.\s*관련.*?(?=^2\.)", "", gm, flags=re.S | re.M)):
        miss.append("일시")
    if miss:
        warn.append("공문에 빠진 요지 — %s: 붙임에는 있는데 공문 본문에 없다. 결재자는 공문에서 무엇·언제·얼마를 본다 (① §4-0)"
                    % " · ".join(miss))
    for where, lines in (("공문", L), ("붙임", _text_lines(att))):
        for g in _budget_table_gaps(lines)[:1]:
            warn.append("%s 「%s」 아래 예산표가 없다 — 비목·산출 내역·금액·합계를 표로(기관 결재본은 소요예산 아래 늘 표다 · ① §5-3)"
                        % (where, g[:30]))
    # ── 판단 기록
    J = _judged(md)
    if spots:
        if J is None:
            warn.append("요지 판단할 자리 %d곳 — 원고 「## 요지 판단」 표(자리 | 남김·붙임으로·뺌 | 사유)에 적고 사용자에게 보인다. "
                        "줄이라는 뜻이 아니다 — 결재자가 판단에 쓰면 남긴다 (① §4-0): %s"
                        % (len(spots), " · ".join(spots[:6]) + (" …" if len(spots) > 6 else "")))
        else:
            warn.append("요지 판단할 자리 %d곳 · 「요지 판단」 표 %d행 — 표와 함께 사용자에게 보인다: %s"
                        % (len(spots), len(J), " · ".join(spots[:4]) + (" …" if len(spots) > 4 else "")))
    if J:
        atn = re.sub(r"\s", "", att)
        lost = []
        for where, how, why in J:
            if how.startswith("붙임"):
                toks = [w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", re.sub(r"^(관련\s*)?[가-하]\.\s*", "", where))
                        if w not in ("관련", "항목", "붙임", "내용")]
                if toks and sum(1 for w in toks if w in atn) < max(1, (len(toks) + 1) // 2):
                    lost.append(where[:24])
        if lost:
            warn.append("「붙임으로」 옮긴다 한 것이 붙임 절에 안 보인다 — %s · 옮기지 않고 지운 것이면 내용이 빠진다"
                        % " · ".join(lost[:4]))
        cut = [w[:24] for w, h, _y in J if h.startswith("뺌")]
        if cut:
            warn.append("공문·붙임 어디에도 두지 않고 뺀 것 %d건 — %s · 사용자에게 확인받는다" % (len(cut), " · ".join(cut[:4])))
    return [], warn


def size_warn(md, sm, over=1.3):
    """원고가 기준본보다 길면 ⚠ 한 줄씩 — 막지 않는다(원고는 마크다운이라 대략이다). 막는 것은 검사 ⓛ."""
    ref, got, warn = study_size(sm), wonko_size(md), []
    for k in ("공문", "붙임"):
        r, g = ref.get(k) or 0, got.get(k) or 0
        if r >= 80 and g > r * over and g - r >= 80:
            warn.append("원고 %s 절이 기준본 %s보다 %.1f배 길다(%d자 / %d자) — 덜어낸다. 산출물은 검사 ⓛ 가 막는다 (① §4-0)"
                        % (k, k, g / float(r), g, r))
    return warn


# ── 검사 ⓛ — 산출물 ↔ 복제원 ─────────────────────────────────────────────────
BLOCK_RATIO, BLOCK_DIFF = 1.5, 200
WARN_RATIO, WARN_DIFF = 1.2, 100
AVG_RATIO, AVG_DIFF = 1.3, 15
# ★ 공문은 더 짧게 본다 — 공문 본문은 몇백 자라 +200자면 이미 절반이 늘어난 것이다(「공문을 장황하게」 · 현장 사용 보고)
G_BLOCK_RATIO, G_BLOCK_DIFF = 1.4, 120
G_WARN_RATIO, G_WARN_DIFF = 1.15, 60
GONGMUN_SOFT_MAX = 600            # 기준본이 없을 때(기본 골격) 공문 서술의 알림 선 — 막지 않는다
ATTACH_SOFT_MAX = 2000            # 3.2 — 기준본 없이 짓는 붙임의 서술 알림 선(⚠). 사용자 결재본 붙임 서술 665~2,364자 실측


def limits(gongmun=False):
    """(막는 배율, 막는 글자, 알리는 배율, 알리는 글자)"""
    return ((G_BLOCK_RATIO, G_BLOCK_DIFF, G_WARN_RATIO, G_WARN_DIFF) if gongmun
            else (BLOCK_RATIO, BLOCK_DIFF, WARN_RATIO, WARN_DIFF))


def compare(out_path, ref_path, gongmun=False):
    """(줄들, 막을 것인가) — 검사기(check.py)가 찍는다. 기호는 ⓛ."""
    try:
        a = measure(out_path)
        b = measure(ref_path)
    except Exception as e:                       # noqa: BLE001
        return ["ⓛ 분량 — 재지 못했다 (%s)" % type(e).__name__], False
    lines = ["ⓛ 분량 — 서술 %s자 / 복제원 %s자 (%.2f배) · 문단 %d / %d · 문단 평균 %.0f자 / %.0f자 · 표 %d / %d"
             % (format(a["chars"], ","), format(b["chars"], ","), (a["chars"] / float(b["chars"])) if b["chars"] else 0,
                a["paras"], b["paras"], a["avg"], b["avg"], a["tables"], b["tables"])]
    if b["chars"] < 40:
        lines.append("ⓛ 복제원 서술이 거의 없다 — 맞대지 않는다")
        return lines, False
    ratio = a["chars"] / float(b["chars"])
    diff = a["chars"] - b["chars"]
    br, bd, wr, wd = limits(gongmun)
    block = ratio > br and diff >= bd
    longs = sorted((x for x in a["paras_list"] if x[0] > max(b["longest"], 40)), key=lambda x: -x[0])[:3]
    if block:
        lines.append("ⓛ ❌ 복제원보다 %.1f배(+%d자) 길다 — 결재본의 양을 넘는다. 원고 「구성 대조」·덜어내기(① §4-0)부터"
                     % (ratio, diff))
    elif ratio > wr and diff >= wd:
        lines.append("ⓛ ⚠ 복제원보다 %.1f배(+%d자) 길다 — 늘어난 곳이 꼭 필요한지 본다" % (ratio, diff))
    if b["avg"] and a["avg"] > b["avg"] * AVG_RATIO and a["avg"] - b["avg"] >= AVG_DIFF:
        lines.append("ⓛ ⚠ 문단이 길어졌다 — 평균 %.0f자 / 복제원 %.0f자. 한 항목에 한 가지만" % (a["avg"], b["avg"]))
    for n, t in longs:
        lines.append("ⓛ   긴 문단 %d자 (복제원 가장 긴 문단 %d자) — 「%s」" % (n, b["longest"], re.sub(r"\s+", " ", t)[:50]))
    return lines, block


# ── 3.2 유형 표준 구성 — 같은 종류 결재본이 없을 때(②③단계) 구성의 원천 ───────────────────────
#   (장, 필수인가) — 장 이름 뒤 괄호는 그 장에 쓸 항목의 길잡이다. 구성 대조 칸은 괄호 앞까지.
#   공공기관 내부결재의 흔한 짜임만 둔다 — 늘리는 쪽이 아니라 **이만큼이면 된다**는 선이다(장황 방지).
#   공문은 「1. 관련」(이 결재를 낳은 문서 1~3건) · 「2.」 한 문장 · 한 줄 항목 몇 개가 전부다 — 상세는 붙임 (3.2 · gongmun_brief).
OUTLINES = {
    "계획": {"공문": [("1. 관련", True), ("2. 시행 문장 한 줄과 개요(한 줄씩 — 가. 사업명 · 나. 일시 · 다. 장소 · 라. 대상 · 마. 소요 예산)", True)],
             "붙임": [("Ⅰ. 개요(목적 · 일시 · 장소 · 대상)", True), ("Ⅱ. 세부 운영 내용", True), ("Ⅲ. 소요 예산", True),
                    ("Ⅳ. 향후 일정", False)]},
    "결과보고": {"공문": [("1. 관련", True), ("2. 결과 보고 문장 한 줄과 개요(한 줄씩 — 가. 일시 · 나. 장소 · 다. 참여 · 라. 집행액)", True)],
             "붙임": [("Ⅰ. 개요", True), ("Ⅱ. 추진 결과(실적)", True), ("Ⅲ. 예산 집행", True), ("Ⅳ. 성과와 개선점", False)]},
    "변경": {"공문": [("1. 관련(원 결재)", True), ("2. 변경 문장과 변경 내용(가. 사유 · 나. 변경 전·후)", True)],
             "붙임": [("Ⅰ. 변경 개요(사유)", True), ("Ⅱ. 변경 내용(전·후 대비)", True), ("Ⅲ. 예산 변경", False)]},
    "협조 요청": {"공문": [("1. 관련", True), ("2. 요청 문장과 요청 내용(가. 내용 · 나. 기한 · 다. 담당)", True)],
              "붙임": [("Ⅰ. 요청 개요", True), ("Ⅱ. 세부 내용", True)]},
    "지급": {"공문": [("1. 관련", True), ("2. 지급 문장과 지급 내용(가. 대상 · 나. 금액 · 다. 근거)", True)],
             "붙임": [("지급 명세(표)", True), ("산출 근거", False)]},
    "사전 승인": {"공문": [("1. 관련", True), ("2. 승인 요청 문장과 내용(가. 항목 · 나. 금액 · 다. 사유)", True)],
              "붙임": [("Ⅰ. 개요", True), ("Ⅱ. 승인 요청 내용", True)]},
    "제출": {"공문": [("1. 관련", True), ("2. 제출 문장과 제출 내용", True)],
             "붙임": [("제출 서류", True)]},
    "계약": {"공문": [("1. 관련", True), ("2. 계약 문장과 개요(가. 계약명 · 나. 기간 · 다. 금액 · 라. 상대)", True)],
             "붙임": [("Ⅰ. 과업 개요", True), ("Ⅱ. 과업 내용", True), ("Ⅲ. 계약 조건", False)]},
    "채용": {"공문": [("1. 관련", True), ("2. 채용 문장과 개요(가. 분야 · 나. 인원 · 다. 일정)", True)],
             "붙임": [("Ⅰ. 채용 개요", True), ("Ⅱ. 전형 일정", True), ("Ⅲ. 자격 요건", False)]},
    "기타": {"공문": [("1. 관련", True), ("2. 요지 한 문장과 개요", True)],
             "붙임": [("Ⅰ. 개요", True), ("Ⅱ. 세부 내용", True)]},
}
OUTLINE_ORDER = ("변경", "결과보고", "지급", "계약", "채용", "사전 승인", "협조 요청", "제출", "계획", "기타")


def outline_for(types):
    """과업 유형들 → (유형, {공문: [(장, 필수)…], 붙임: […]}) — 여럿이면 더 좁은 것(변경 > 결과보고 > … > 계획)."""
    for t in OUTLINE_ORDER:
        if t in (types or ()):
            return t, OUTLINES[t]
    return "기타", OUTLINES["기타"]


def outline_key(kind, label):
    return "%s · %s" % (kind, re.split(r"\s*[(（]", label, 1)[0].strip())


def compose_plan(c, style, tr, out=print):
    """②③단계 종류의 구성·분량·서식 원천 → {"lines": [...], "keys": [...], "size": {종류: 글자}}."""
    import filing
    me = c["me"]
    typ, ol = outline_for(me.get("types"))
    L, keys, size = [], [], {}
    std_req, std_opt = [], []
    for kind in ("공문", "붙임"):
        if tr.get(kind) == 1:
            continue
        L += ["## %s — %s단계 서식 입히기 (같은 종류 결재본이 없다)" % (kind, filing.TIER_MARK[tr[kind]]), ""]
        if tr[kind] == 2:
            xs = style.get(kind) or []
            src = xs[0] if xs else None
            L += ["**서식원** — `%s` (기관의 다른 종류 결재본)" % (src["rel"] if src else "?"),
                  "- 서식 지문: %s" % ((src or {}).get("fp") or "?"),
                  "- 빌려 오는 것은 **겉모습**(쪽·글꼴·단계마다의 문단 모양과 들여쓰기·장 머리 상자·표 모양)뿐이다. 서식원의 글·장 구성·사실은 쓰지 않는다.",
                  "- 원고의 항목 기호는 **편람 위계** — 장 머리(Ⅰ.) 아래 1. → 가. → 1) → 가) → (1) → (가) (시행규칙 제2조). 서식원이 □ ○ - 로 썼어도 기호는 원고 것이고, "
                  "엔진은 깊이마다 서식원 단계의 모양만 입힌다(둘째 줄은 내용 첫 글자에 맞춘다). 기관 결재본이 □ ○ 를 쓰는 종류면 그 꼴로.",
                  "- BUILDS: `dict(source=\"%s\", output=\"…\", compose=\"<원고 절 머리>\")` (④ §2.1)" % ((src or {}).get("rel") or "<서식원>"),
                  ""]
            vals = []
            for x in xs[:6]:
                try:
                    vals.append(measure(x["path"])["chars"])
                except Exception:                # noqa: BLE001
                    pass
            vals = [v for v in vals if v >= 40]
            if vals:
                size[kind] = _median(vals)
                L += ["- **분량 기준** — 기관 %s %d건의 서술 %s~%s자 · 가운데 **%s자**. 같은 종류가 아니라 어림이다 — 이보다 크게 늘리지 않는다."
                      % (kind, len(vals), format(min(vals), ","), format(max(vals), ","), format(size[kind], ",")), ""]
            else:                                # ★ 기관 문서가 너무 짧거나 못 읽었다 — 기본 선으로(비워 두면 ⓛ 가 잴 잣대가 없다 · 실제 세션)
                size[kind] = GONGMUN_SOFT_MAX if kind == "공문" else ATTACH_SOFT_MAX
                L += ["- **분량 기준** — 기관 %s 서술을 잴 수 없어(짧거나 못 읽음) 기본 선 %s자 안팎으로 둔다."
                      % (kind, format(size[kind], ",")), ""]
            try:                                 # 기관이 장 이름을 어떻게 쓰나 — 같은 말투로(구성은 아래 표준 구성)
                m = measure(src["path"]) if src else None
                tops_ = [h["label"] for h in (m or {}).get("heads", []) if h["lv"] == 0][:8]
                if tops_:
                    L += ["- 서식원의 장 이름(말투 참고 — 구성은 따르지 않는다): %s" % " → ".join(tops_), ""]
            except Exception:                    # noqa: BLE001
                pass
        else:
            sk = filing.skeleton_dirs().get(kind)
            L += ["**서식원** — 기본 골격 `%s` (기관 결재본이 없다)" % (sk or "없음"),
                  "- 원고는 골격의 기호로 쓴다 — 붙임 「Ⅰ.(장 머리 상자) · 1. · 가. · ※」, 공문 「1. · 2. · 가. · 1)」.",
                  "- 받아 둔 결재본이 있으면 `bring` 으로 기결재 과업으로 들인다 — 그러면 ①·②단계가 된다(setup 「다른 곳의 결재본 들이기」).", ""]
            size[kind] = GONGMUN_SOFT_MAX if kind == "공문" else ATTACH_SOFT_MAX
            L += ["- **분량 기준** — %s 서술 %s자 안팎(기준본 없이 거는 선)." % (kind, format(size[kind], ",")), ""]
        L += ["**구성 — 유형 표준 구성(「%s」)** · 필수 장은 쓰고, 선택 장은 자료에 있을 때만:" % typ, ""]
        for lab, req in ol[kind]:
            L.append("- %s %s" % (lab, "" if req else "— 선택"))
            keys.append(outline_key(kind, lab))
            (std_req if req else std_opt).append(outline_key(kind, lab))
        L += ["", "표준 구성에 없는 장을 더하면 원고 「구성 대조」에 「더함」과 사유 — 늘린 만큼 길어진다 (① §4-0).", ""]
    if keys:
        L += ["<!-- 표준 구성 칸: 필수=%s ; 선택=%s -->" % (" | ".join(std_req), " | ".join(std_opt)), ""]
    return {"lines": L, "keys": keys, "size": size, "type": typ}


# ── study 명령 ──────────────────────────────────────────────────────────────
def _fmt_heads(heads):
    out = []
    for h in heads:
        ind = "  " * h["lv"]
        extra = (" · 표 %d" % h["tables"]) if h["tables"] else ""
        out.append("%s- %s — %d자 · 문단 %d%s" % (ind, h["label"], h["chars"], h["paras"], extra))
    return out


def _median(xs):
    xs = sorted(xs)
    if not xs:
        return 0
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) // 2


def _body_lines(path):
    """표 밖 본문 줄 — 고정 문구 비교용(쪽 표시·표 줄 뺌)."""
    import readmap
    _h, lines = readmap.fulltext(path)
    return [ln.strip() for ln in lines
            if ln.strip() and not ln.startswith(("── ", "[표", "|", "(쪽"))]


def fixed_lines(path, others, min_chars=8):
    """고른 기준본의 본문 줄 가운데 다른 같은 순위 결재본에도 **글자 그대로**(빈칸만 무시) 있는 줄 (3.1).

    장 머리만 있는 줄(「1. 관련」)·짧은 줄·「붙임」 줄·날짜와 숫자만 다른 줄은 뺀다 — 남는 것은 사용자가 건마다
    그대로 둔 문구다. 다른 결재본이 없으면 빈 목록.
    """
    if not others:
        return []
    try:
        mine = _body_lines(path)
    except Exception:                            # noqa: BLE001
        return []
    seen = set()
    for o in others:
        try:
            seen |= {re.sub(r"\s+", "", ln) for ln in _body_lines(o)}
        except Exception:                        # noqa: BLE001
            continue
    out = []
    for ln in mine:
        k = re.sub(r"\s+", "", ln)
        if k not in seen or ln in out:
            continue
        rest = re.sub(r"^\s*(?:\d{1,2}\s*[.．]|[가-하]\s*[.．]|\d\)|[□○◦\-·])\s*", "", ln)
        n = len(re.sub(r"\s", "", rest))
        if n < min_chars or rest.startswith("붙임") or (":" not in rest and "：" not in rest and n < 20):
            continue                             # 장 머리·짧은 줄·붙임 줄
        if re.search(r"\d[\d,]*\s*원", rest):
            continue                             # 금액 줄 — 건마다 바뀌는 값이 우연히 같았을 수 있다
        out.append(ln)
    return out


def pick_models(c):
    """`filing.candidates` 결과 → (공문 하나, 붙임 둘까지, 같은 순위 무리 {종류: [줄…]}). 고르는 순서는 `pick` 과 같다.

    ★ 0순위의 **상위 결재**(하위 결재 「1-2.」 의 「1.」)는 구성의 본보기에서 뺀다 — 결과보고의 상위는 계획(안)처럼
      종류가 다르다. 이 과업이 집행하는 문서라 사실의 근거로는 읽는다(`uppers`). 변경 결재의 원 결재는 그대로 본보기다.
    """
    rows = c["rows"]
    if not rows:
        return None, [], {}
    ups = {os.path.abspath(u) for u in (c.get("upper") or [])}
    if ups and "변경" not in (c.get("me") or {}).get("types", ()):
        rest = [x for x in rows if not (x["rank"] == 0 and os.path.abspath(x["task"]) in ups)]
        if rest:
            rows = rest
    top_task = rows[0]["task"]
    g = next((x for x in rows if x["kind"] == "공문" and x["task"] == top_task), None) \
        or next((x for x in rows if x["kind"] == "공문"), None)
    att = [x for x in rows if x["kind"] == "붙임" and x["task"] == (g or rows[0])["task"]
           and not x.get("foreign")][:2]
    if not att:
        a0 = next((x for x in rows if x["kind"] == "붙임" and not x.get("foreign")), None)
        att = [a0] if a0 else []
    peers = {}
    for kind in ("공문", "붙임"):
        xs = [x for x in rows if x["kind"] == kind and not x.get("foreign")]
        if xs:
            r0 = xs[0]["rank"]
            peers[kind] = [x for x in xs if x["rank"] == r0][:6]
    return g, att, peers


def _compare_frame(keys, none=False):
    """구성 대조 틀 — 기준본이 없을 때(②③만)."""
    L = ["## 구성 대조 — 원고에 옮겨 적는다", "",
         "원고(`1-원고.md`)에 `## 구성 대조` 절로 옮기고 칸을 채운다. 왼쪽 칸은 **유형 표준 구성**의 장이다 — 한 줄도 빼지 않는다.",
         "안 쓸 장(선택 장 포함)은 「뺌」과 사유. 판정은 같음 · 바꿈 · 더함 · 뺌 (게이트 ① · `confirm`).", "",
         "<!-- 구성 대조 칸: %s -->" % " | ".join(keys), "",
         "| 기준본 장 | 원고 장 | 판정 | 사유 |", "|---|---|---|---|"]
    L += ["| %s |  |  |  |" % k for k in keys]
    L.append("")
    if not none:
        L += ["그리고 원고에 `## 기준본에서 읽은 것` 절 — 세 줄 이상. 서식원(기관의 다른 결재본)에서 **쓰는 방식**만 읽는다:",
              "들여쓰기 · 한 항목의 길이 · 문장을 무엇으로 맺는가 · 표로 쓰는 것(숫자 칸 정렬 · 소요예산 표). 항목 기호는 편람 위계(1. 가. 1) 가)). "
              "장 구성·사실은 가져오지 않는다.", ""]
    return L


def write(task, root, out=print, full_lines=400):
    """`_작업/1-기준본.md` 를 쓴다 → (경로, 고른 문서 수)."""
    import datetime
    import filing
    import baton
    import readmap
    c = filing.candidates(task, root)
    style = filing.style_candidates(task, root, c)
    tr = filing.tiers(c, style)
    plan = compose_plan(c, style, tr, out=out)
    g, att, peers = pick_models(c)
    if tr["공문"] != 1:
        g = None
    if tr["붙임"] != 1:
        att = []
    ups = sorted({x["task_rel"] for x in c["rows"] if x["rank"] == 0
                  and os.path.abspath(x["task"]) in {os.path.abspath(u) for u in (c.get("upper") or [])}})
    me = c["me"]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    title = os.path.basename(os.path.abspath(task))
    L = ["<!-- study %s · %s · 판 %s -->" % (now, me.get("series") or "", VER), "",
         "# 기준본 읽기 — %s" % title, "",
         "원고를 쓰기 **전에** 읽는다. 가져오는 것은 **구성 · 분량 · 쓰는 방식**이다 —",
         "장 구성과 순서, 항목마다 쓰는 양, 문장 끝, 표로 쓸 것과 문단으로 쓸 것, 그리고 **쓰지 않는 것**.",
         "번호·날짜·수치·이름 같은 **사실은 가져오지 않는다** — 그것은 이번 자료에서 뽑는다 (① §0-3).", ""]
    docs = ([("공문", g)] if g else []) + [("붙임%s" % ("" if len(att) == 1 else str(i + 1)), x) for i, x in enumerate(att)]
    L.append("단계 — 공문 %s단계 · 붙임 %s단계 (① 복제 · ② 서식 입히기 — 기관의 다른 결재본 모양 · ③ 서식 입히기 — 기본 골격)"
             % (filing.TIER_MARK[tr["공문"]], filing.TIER_MARK[tr["붙임"]]))
    L.append("")
    if not docs:
        # ★ 3.2 — 같은 종류 결재본이 없다. 구성은 유형 표준 구성, 서식은 기관의 다른 결재본(②) 또는 기본 골격(③)
        if all(tr[k] == 3 for k in ("공문", "붙임")):
            L += ["<!-- 기준본 없음 · 기본 골격 -->", "",
                  "★ 받아 둔 결재본이 있는데 여기 안 잡혔다면 — 작업 폴더의 **기결재 과업**으로 들어와 있지 않은 것이다.",
                  "다운로드 폴더·임시 폴더에 둔 것은 읽지 않는다. `bring` 으로 기결재 과업으로 들인 뒤 `study` 를 다시 돌린다(setup 「다른 곳의 결재본 들이기」).", ""]
        L += ["<!-- 분량: 공문=%d · 붙임=%d -->" % (plan["size"].get("공문", 0), plan["size"].get("붙임", 0)), ""]
        L += plan["lines"]
        L += _compare_frame(plan["keys"], none=all(tr[k] == 3 for k in ("공문", "붙임")))
        p = baton.path(task, NAME)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        io.open(p, "w", encoding="utf-8", newline="\n").write("\n".join(L))
        return p, 0
    ms = {}
    for tag, x in docs:
        try:
            ms[tag] = measure(x["path"])
        except Exception as e:                   # noqa: BLE001
            ms[tag] = None
            out("⚠ %s 를 못 읽었다 — %s" % (x["rel"], type(e).__name__))
    L += ["## 고른 기준본", "",
          "| 종류 | 순위 | 문서 | 서술 | 문단 | 문단 평균 | 표 |", "|---|---:|---|---:|---:|---:|---:|"]
    for tag, x in docs:
        m = ms.get(tag)
        L.append("| %s | %d | `%s` | %s | %s | %s | %s |" % (
            tag, x["rank"], x["rel"], ("%s자" % format(m["chars"], ",")) if m else "?", m["paras"] if m else "?",
            ("%.0f자" % m["avg"]) if m else "?", m["tables"] if m else "?"))
    L += ["", "순위 — %s" % " · ".join("%d %s" % (k, v) for k, v in sorted(filing.RANK_NOTE.items())), ""]
    if ups and "변경" not in me.get("types", ()):
        L += ["**상위 결재** — 이 과업이 집행하는 문서다. 종류가 달라 구성의 본보기로는 쓰지 않고, **사실의 근거**(예산·일정·대상)로 읽는다:"]
        L += ["- `%s`" % u for u in ups] + [""]
    # 분량 — 고른 것 + 같은 순위 무리의 범위
    sz = {"공문": ms.get("공문")["chars"] if ms.get("공문") else 0,
          "붙임": sum(ms[t]["chars"] for t, _ in docs if t.startswith("붙임") and ms.get(t))}
    for _k, _v in plan["size"].items():          # 서식 입히기 종류 — 기관 분포 또는 기본 선
        if not sz.get(_k):
            sz[_k] = _v
    L += ["## 분량 — 원고는 이 안에서", "",
          "<!-- 분량: 공문=%d · 붙임=%d -->" % (sz["공문"], sz["붙임"])]
    for kind in ("공문", "붙임"):
        xs = peers.get(kind) or []
        vals = []
        for x in xs:
            try:
                vals.append(measure(x["path"])["chars"])
            except Exception:                    # noqa: BLE001
                pass
        if not sz[kind] and not vals:
            continue
        rng = ("같은 순위 결재본 %d건 — %s~%s자 · 가운데 %s자" % (len(vals), format(min(vals), ","), format(max(vals), ","),
                                                         format(_median(vals), ","))) if len(vals) >= 2 else ""
        L.append("- **%s** — 서술 %s자%s" % (kind, format(sz[kind], ","), (" (%s)" % rng) if rng else ""))
    L += ["- 늘려야 하면 원고 「구성 대조」 사유 칸에 까닭을 적는다. 산출물이 복제원보다 — 공문은 %.1f배(+%d자) · 붙임은 %.1f배(+%d자) — "
          "넘게 길면 검사 ⓛ 가 막는다" % (G_BLOCK_RATIO, G_BLOCK_DIFF, BLOCK_RATIO, BLOCK_DIFF), ""]
    # 뼈대
    L += ["## 뼈대 — 장 구성과 장마다 쓴 양", ""]
    keys = []
    for tag, x in docs:
        m = ms.get(tag)
        L.append("### %s — `%s`" % (tag, os.path.basename(x["path"])))
        L.append("")
        if not m:
            L += ["(못 읽었다)", ""]
            continue
        if not m["heads"]:
            L += ["번호 항목 없이 한 덩어리 — 문단 %d · 서술 %d자" % (m["paras"], m["chars"]), ""]
            continue
        L.append("맨 위 단계 `%s`" % m["top"])
        L += _fmt_heads(m["heads"])
        L.append("")
        _k = ["%s · %s" % (tag, h["label"]) for h in m["heads"] if h["lv"] == 0]
        if len(_k) > 20:                         # 장이 지나치게 많으면 뼈대가 잘게 잡힌 것이다 — 대조 칸은 앞 20개만
            L.append("(장이 %d개로 많다 — 구성 대조 칸은 앞 20개만 둔다. 나머지는 위 뼈대를 보고 원고에 반영한다)" % len(_k))
            L.append("")
            _k = _k[:20]
        keys += _k
    # 같은 순위 결재본들의 장 구성 — 한 건의 사정과 늘 하는 방식을 가른다
    rows_ = []
    chosen = {x["path"] for _t3, x in docs}
    for kind in ("공문", "붙임"):
        for x in (peers.get(kind) or []):
            if x["path"] in chosen:
                continue
            try:
                m = measure(x["path"])
            except Exception:                    # noqa: BLE001
                continue
            tops_ = [h["label"] for h in m["heads"] if h["lv"] == 0]
            rows_.append("- %s `%s` — %s · 서술 %s자" % (kind, os.path.basename(x["path"]),
                                                    " → ".join(tops_) if tops_ else "번호 항목 없음", format(m["chars"], ",")))
            if len(rows_) >= 6:
                break
    if rows_:
        L += ["## 같은 순위 결재본들의 장 구성 — 늘 하는 방식인가", "",
              "여러 건에 공통인 장·순서·분량이 이 사람의 방식이다. 고른 기준본에만 있는 것은 그 건의 사정일 수 있다.", ""]
        L += rows_ + [""]
    # ★ 고정 문구 — 같은 순위 결재본들에서 글자 그대로 되풀이된 줄. 실제 결재본 시험: 회차마다 같던
    #   「강의내용」 한 줄에 메모의 참고(수업 흐름)를 덧붙였다(판 넷 모두). 사용자가 건마다 그대로 둔 문구는 그 사람의 방식이다
    fx = []
    for tag, x in docs:
        kind = "공문" if tag == "공문" else "붙임"
        others = [y["path"] for y in (peers.get(kind) or []) if y["path"] != x["path"]]
        for ln in fixed_lines(x["path"], others):
            if ln not in fx:
                fx.append(ln)
    if fx:
        L += ["## 고정 문구 — 같은 순위 결재본에서 글자 그대로 되풀이된 줄", "",
              "사용자가 건마다 **그대로 둔** 문구다. 이번 자료에 이 줄을 바꿀 사실이 없으면 **글자 그대로 둔다** —",
              "꾸미거나, 자료의 참고 사항(소개·배경·진행 순서)을 덧붙이지 않는다. 바꾸면 원고 「구성 대조」 사유 칸에 까닭을 적는다.", ""]
        L += ["- %s" % ln for ln in fx[:20]] + [""]
    if plan["lines"]:                            # 3.2 — 같은 종류가 없는 종류는 서식 입히기 · 유형 표준 구성
        L += plan["lines"]
        keys += plan["keys"]
    # 구성 대조 틀
    L += ["## 구성 대조 — 원고에 옮겨 적는다", "",
          "원고(`1-원고.md`)에 `## 구성 대조` 절로 옮기고 칸을 채운다. **기준본 장은 한 줄도 빼지 않는다** — 안 쓸 장은 「뺌」과 사유.",
          "판정은 같음 · 바꿈 · 더함 · 뺌. 같음이 아니면 사유가 있어야 한다(게이트 ① · `confirm`).", "",
          "<!-- 구성 대조 칸: %s -->" % " | ".join(keys), "",
          "| 기준본 장 | 원고 장 | 판정 | 사유 |", "|---|---|---|---|"]
    L += ["| %s |  |  |  |" % k for k in keys]
    L += ["", "그리고 원고에 `## 기준본에서 읽은 것` 절 — 세 줄 이상. 예) 장은 몇 개이고 무엇인가 · 항목마다 몇 줄인가 ·",
          "문장을 무엇으로 맺는가 · 무엇을 표로 쓰는가 · **무엇을 쓰지 않는가**(배경·필요성·기대효과 장이 있나).", ""]
    # 전문
    L += ["## 전문 — 읽는다", ""]
    for tag, x in docs:
        L.append("### %s — `%s`" % (tag, os.path.basename(x["path"])))
        L.append("")
        try:
            head, lines = readmap.fulltext(x["path"])
            L.append("> " + head.splitlines()[0])
            L.append("")
            L.append("```")
            L += lines[:full_lines]
            if len(lines) > full_lines:
                L.append("… (뒤 %d줄은 `struct`·한글로 본다)" % (len(lines) - full_lines))
            L.append("```")
        except Exception as e:                   # noqa: BLE001
            L.append("(전문을 못 뽑았다 — %s)" % type(e).__name__)
        L.append("")
    p = baton.path(task, NAME)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, "w", encoding="utf-8", newline="\n").write("\n".join(L))
    return p, len(docs)
