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
VER = "3.1"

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
    skip = ("읽는 사람", "산출물 매핑", "빈칸", "확인 필요", "구성 대조", "기준본에서 읽은 것", "조사")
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


def write(task, root, out=print, full_lines=400):
    """`_작업/1-기준본.md` 를 쓴다 → (경로, 고른 문서 수)."""
    import datetime
    import filing
    import baton
    import readmap
    c = filing.candidates(task, root)
    g, att, peers = pick_models(c)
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
    if not docs:
        sk = filing.skeleton_dirs()
        L += ["<!-- 기준본 없음 · 기본 골격 -->", "",
              "## 기준본 없음", "",
              "작업 폴더의 기결재 과업 어디에도 후보가 없다 — **기본 골격**으로 짓는다(② §1-2):",
              "공문 `%s` · 붙임 `%s`. 기관 서식·구성과 다를 수 있다 — 원고를 보일 때 그 한 줄을 알린다." % (sk.get("공문"), sk.get("붙임")),
              "", "★ 받아 둔 결재본이 있는데 여기 안 잡혔다면 — 작업 폴더의 **기결재 과업**으로 들어와 있지 않은 것이다.",
              "다운로드 폴더·임시 폴더에 둔 것은 읽지 않는다. `bring` 으로 기결재 과업으로 들인 뒤 `study` 를 다시 돌린다(setup ③).",
              "", "원고에는 「구성 대조」 대신 `구성 대조: 기준본 없음 — 기본 골격` 한 줄을 둔다.", ""]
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
