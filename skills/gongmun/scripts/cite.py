# -*- coding: utf-8 -*-
"""⑤ⓒ 근거 대조 — 문서에 적힌 법령·규정·지침 인용이 **원문과 맞는가** (문서 기준).

    python3 "${SKILL_DIR}/scripts/cli.py" verify "<과업>"     # ⓐⓑ 와 함께 돈다 (권장)
    python3 "${SKILL_DIR}/scripts/cli.py" cite   "<과업>"     # 근거 대조만
    python3 "${SKILL_DIR}/scripts/cite.py" "<과업 폴더>" [--json]

## 무엇을 보나 — 문서 위의 것만

공문과 붙임 **전체**에서 근거 인용을 뽑는다. 「1. 관련」만이 아니다.

    「○○사업 세부관리기준」(2026. 10. 11. 개정) 제9조제2항
    「○○ 집행지침」 별표 2 · 「△△ 사업비 집행 및 관리 지침」(4차)
    소득세법 시행령 제87조 · ○○과-1234 (선행 결재 번호)

인용마다 ① 원문 파일이 있나 ② 그 판(개정일·차수)이 문서에 적은 판과 같나 ③ 그 조·항·호·별표가
원문에 있나 ④ **그 근거가 받치는 문장의 수치**(금액·인원·기간)가 원문 발췌에 있나를 잰다.
받치는 문장 — 「※ 근거」 줄은 바로 위 항목들(앞 ※ 줄이나 「1.」 머리까지), 문장 안 인용은 그 줄.

**실무는 보지 않는다.** 집행이 규정에 맞는지·계획이 타당한지는 이 검사의 일이 아니다.
「문서가 『근거가 이렇게 말한다』고 적은 것이 근거 원문과 같은가」만 본다 (2026-11-08 사용자 지정).

## 판정은 사람(AI)이 — 코드는 재고 발췌를 붙인다

코드가 다 맞으면 `자동 ✅` 다. 나머지(확인 필요·자료 없음)는 `_작업/5-근거.md` 의 **판정 칸**에
`일치` · `불일치` · `확인 불가` 를 적는다. 판정할 때 볼 원문 발췌가 같은 파일 아래에 붙는다.
원문이 작업 폴더에 없는 법령은 법제처(국가법령정보센터)에서 확인한다 — 연결돼 있으면 법령 도구,
없으면 웹으로 `https://www.law.go.kr/법령/<법령명>/제N조` 를 연다 (⑤ §2-1).

**다시 돌려도 판정은 남는다.** 줄마다 키(근거·조항·판·수치의 지문)가 있고 같은 키의 판정을 옮긴다.
수치가 바뀌면 키가 바뀌어 판정이 비므로 — 고친 문장은 다시 판정하게 된다. 그게 의도다.

## 게이트

`gate` 의 ⑤ 대조가 이 파일의 표를 읽는다 — 요약 줄이 아니라 **표 자체**를 센다(손으로 판정을
적은 뒤 다시 돌리지 않아도 맞게). 차단: 파일 없음 · 판정 `불일치` · 미판정(자동 ✅ 아닌데 판정 빈칸).
경고: `확인 불가`(사용자에게 넘긴다) · 근거 대조 뒤에 산출물이 바뀜.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import hashlib
import io
import json
import os
import re
import sys

import verify

NAME = "5-근거.md"

# ── 인용 찾기 ──────────────────────────────────────────────────────
# 이름이 이 낱말로 **끝나야** 근거 문서로 본다. 「○○사업」 같은 사업명은 거른다.
RULE_END = re.compile(
    r"(법률|법|시행령|시행규칙|규정|규칙|지침|기준|요령|고시|훈령|예규|조례|매뉴얼|"
    r"가이드라인|가이드|안내문|안내서|공고문|공고|협약서|추진계획|운영계획|기본계획|편람|수칙|세칙)$")
LAW_END = re.compile(r"(법률|법|시행령|시행규칙)$")
# 「…」 뒤에 붙는 꼬리 낱말 — 「○○사업」 2기 운영기관 안내문
TAIL = re.compile(r"^\s*([가-힣A-Za-z0-9·]+(?:\s+[가-힣A-Za-z0-9·]+){0,3})")
QUOTE = re.compile(r"「([^」]{2,80})」")
# 따옴표 없는 법령 — 「소득세법 시행령 제87조」처럼 조문이 붙어 있을 때만 잡는다(오탐 방지)
BARE_LAW = re.compile(r"((?:[가-힣]{2,}\s?){0,3}[가-힣]*(?:법률|법|시행령|시행규칙))\s*(?=제\s*\d+\s*조)")
ART = re.compile(
    r"(제\s*\d+\s*조(?:\s*의\s*\d+)?(?:\s*제\s*\d+\s*항)?(?:\s*제\s*\d+\s*호)?"
    r"|별\s*표\s*\d+(?:\s*의\s*\d+)?"
    r"|별\s*지\s*(?:제\s*)?\d+\s*호(?:\s*서식)?)")
REV_DATE = re.compile(r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*(일부개정|전부개정|개정|제정|시행)?")
REV_ORD = re.compile(r"(\d+)\s*차(?:\s*개정)?")
# ★ 2.29 — 번호는 해마다 1부터 다시 매긴다. 한두 자리 번호는 **바로 뒤에 날짜 괄호**가 올 때만 문서번호로 본다
#   (「1. 관련」은 늘 「○○과-40(2027. 1. 6.)」 꼴 · ⓪ §6-2). 그래야 「서식-1」 같은 것을 번호로 오인하지 않는다.
DOCNO = re.compile(r"(?<![가-힣A-Za-z0-9○])([가-힣A-Za-z○][가-힣A-Za-z0-9○]{1,15}-(?:\d{3,5}(?!\d)|\d{1,2}(?=\s*[\(（]\s*\d{4}\.)))")
ISSUER_END = re.compile(r"(원|단|부|청|처|센터|대학교|대학|재단|위원회|공단|협회|진흥원|산학협력단|본부|국)$")

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _nrm(s):
    return re.sub(r"[\s　·ㆍ‧・「」『』\"'()（）\[\]<>〈〉_\-–—.,:;]+", "", s or "").lower()


def _toks(s):
    s = re.sub(r"[「」『』()（）\[\]]", " ", s or "")
    return [t for t in re.split(r"[\s·ㆍ‧・_\-]+", s) if len(t) >= 2]


def _rev_of(text):
    """괄호 안의 판 표시 → ('date', 'YYYY-MM-DD') | ('ord', 'N차') | None."""
    m = REV_DATE.search(text or "")
    if m:
        return ("date", "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    m = REV_ORD.search(text or "")
    if m:
        return ("ord", "%s차" % m.group(1))
    return None


def _rev_show(r):
    if not r:
        return "—"
    if r[0] == "date":
        y, mo, d = r[1].split("-")
        return "%d. %d. %d." % (int(y), int(mo), int(d))
    return r[1]


def _file_rev(name):
    """파일 이름에 적힌 판 — `(개정 2026.09.08.)` `(261011 개정)` `(4차 개정)` `_261009_`."""
    s = name
    m = re.search(r"(20\d{2})[.\-_ ]\s*(\d{1,2})[.\-_ ]\s*(\d{1,2})", s)
    if m:
        return ("date", "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    m = re.search(r"(?<!\d)(\d{2})(\d{2})(\d{2})(?!\d)", s)
    if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31:
        return ("date", "20%s-%s-%s" % (m.group(1), m.group(2), m.group(3)))
    m = re.search(r"(\d+)\s*차", s)
    if m:
        return ("ord", "%s차" % m.group(1))
    return None


def _norm_art(a):
    return re.sub(r"\s+", "", a or "")


def find_cites(line):
    """한 줄 → 인용 목록 [{name, issuer, rev, arts, docno, law, raw}]."""
    out = []
    spans = []
    for m in QUOTE.finditer(line):
        inner = m.group(1).strip()
        after = line[m.end():]
        name = inner
        tail_used = ""
        if not RULE_END.search(re.sub(r"\(안\)$", "", inner)):
            t = TAIL.match(after)
            if t:
                words = t.group(1).split()
                for k in range(len(words), 0, -1):
                    cand = inner + " " + " ".join(words[:k])
                    if RULE_END.search(cand):
                        name, tail_used = cand, " ".join(words[:k])
                        break
        start_after = m.end() + (after.find(tail_used) + len(tail_used) if tail_used else 0)
        spans.append((m.start(), start_after, name, inner))
    for m in BARE_LAW.finditer(line):
        if any(a <= m.start() < b for a, b, _, _ in spans):
            continue
        nm = m.group(1).strip()
        if len(_nrm(nm)) >= 3:
            spans.append((m.start(), m.end(), nm, nm))
    spans.sort()
    for i, (a, b, name, inner) in enumerate(spans):
        nxt = spans[i + 1][0] if i + 1 < len(spans) else len(line)
        seg = line[b:nxt]
        # 판 — 바로 뒤 괄호
        rev = None
        pm = re.match(r"\s*[\(（]([^)）]{1,30})[\)）]", seg)
        if pm:
            rev = _rev_of(pm.group(1))
        arts = [_norm_art(x) for x in ART.findall(seg)]
        # 제9조, 별지 제8호 처럼 앞 조문에 딸린 「제n항」만 따로 적힌 경우는 그대로 둔다
        docno = None
        dm = DOCNO.search(seg)
        if dm:
            docno = dm.group(1)
        # 발행처 — 따옴표 앞 두 낱말 안
        pre = line[:a].split()
        issuer = ""
        for k in (2, 1):
            cand = " ".join(pre[-k:]) if len(pre) >= k else ""
            cand = re.sub(r"^(※\s*)?(근거\s*:?\s*)?([가-하]\.|\d+\.|\d+\))?\s*", "", cand).strip()
            if cand and ISSUER_END.search(cand):
                issuer = cand
                break
        is_rule = bool(RULE_END.search(re.sub(r"\(안\)$", "", name)))
        if not is_rule and not docno:
            continue
        if not is_rule:                           # 선행 결재 — 이름은 번호 앞까지의 제목
            name = re.sub(r"\s+", " ", inner + " " + seg[:dm.start()]).strip(" (（:") if dm else name
        out.append({"name": name, "issuer": issuer, "rev": rev, "arts": arts,
                    "docno": docno if not is_rule else None,
                    "law": bool(LAW_END.search(name)), "rule": is_rule,
                    "raw": line[a:nxt].strip()[:120]})
    # 따옴표 없이 번호만 적힌 선행 결재 — 「…발급(○○과-1234)」의 꼬리가 아니라 줄 안 아무 데나
    if not out:
        for dm in DOCNO.finditer(line):
            head = line[:dm.start()]
            head = re.sub(r"^\s*(※\s*근거\s*:?|[가-하]\.|\d+\.)\s*", "", head).strip(" (（:")
            out.append({"name": head[-60:] or dm.group(1), "issuer": "", "rev": None, "arts": [],
                        "docno": dm.group(1), "law": False, "rule": False,
                        "raw": line.strip()[:120]})
    return out


# ── 받치는 문장과 수치 ─────────────────────────────────────────────
HEAD1 = re.compile(r"^\s*(\d+)\.\s")
ROMAN = re.compile(r"^\s*[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]")
NOTE = re.compile(r"^\s*※")
DATE_ANY = re.compile(r"\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.?")
FIG = re.compile(
    r"(\d[\d,]*(?:\.\d+)?\s*(?:억|천만|백만|만|천)?\s*원"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:명|인|개월|개|건|회|호|일|년|시간|%|퍼센트|세|급)"
    r"(?![가-힣]{0,0}조))")


def scope(lines, i):
    """i 줄의 인용이 받치는 줄 번호들. ※ 근거 줄이면 위 항목들, 아니면 그 줄."""
    l = lines[i]
    if not NOTE.match(l):
        return [i]
    got = []
    j = i - 1
    while j >= 0 and len(got) < 30:
        s = lines[j]
        if NOTE.match(s):
            break
        if HEAD1.match(s) or ROMAN.match(s):
            if ":" in s:                       # 「1. 운영목적: …」 — 머리이자 내용
                got.append(j)
            break
        got.append(j)
        j -= 1
    return sorted(got)


def figures(text):
    t = DATE_ANY.sub(" ", text)
    t = ART.sub(" ", t)
    t = DOCNO.sub(" ", t)
    t = re.sub(r"[\(（]\s*\d+\s*차(?:\s*개정)?\s*[\)）]", " ", t)
    t = re.sub(r"\d+\)", " ", t)                  # 1)~6) 항목 번호
    out = []
    for m in FIG.finditer(t):
        f = re.sub(r"\s+", "", m.group(1))
        if f in ("1부",) or f in out:
            continue
        out.append(f)
    return out


def _won(f):
    """금액 → 원 단위 정수 (못 바꾸면 None)."""
    m = re.match(r"^([\d,\.]+)(억|천만|백만|만|천)?원$", f)
    if not m:
        return None
    try:
        v = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    mul = {"억": 10 ** 8, "천만": 10 ** 7, "백만": 10 ** 6, "만": 10 ** 4, "천": 10 ** 3, None: 1}[m.group(2)]
    return int(round(v * mul))


def fig_variants(f):
    """원문에서 찾을 모양들 — 30만원 ↔ 300,000원 ↔ 300천원."""
    v = {f, f.replace(",", "")}
    m = re.match(r"^(\d+(?:\.\d+)?)(?:%|퍼센트)$", f)
    if m:                                         # 법령은 백분율을 「100분의 60」으로 쓴다
        v |= {"100분의%s" % m.group(1), "%s퍼센트" % m.group(1), "%s%%" % m.group(1)}
    w = _won(f)
    if w is not None:
        v |= {"{:,}원".format(w), "%d원" % w}
        if w % 10000 == 0:
            v.add("%d만원" % (w // 10000))
            v.add("%d만" % (w // 10000))
        if w % 1000 == 0:
            v.add("%d천원" % (w // 1000))
    return v


def fig_in(f, text_n):
    return any(x.replace(",", "") in text_n for x in fig_variants(f))


# ── 원문 찾기 ──────────────────────────────────────────────────────
READ_EXT = (".hwpx", ".md", ".txt", ".pdf")
LIST_EXT = READ_EXT + (".hwp",)
SKIP = {"_작업", "_보관", "_to_delete", "렌더", "_배포", "__pycache__", "gongmun"}
DEMOTE = ("신구", "대비", "요약", "정리", "비교", "질의", "FAQ", "faq", "안내사항")


def source_dirs(root, task):
    """원문을 찾을 자리 — 세트 `_규정/` · 작업 루트의 규정 폴더 · 이 과업의 사업 폴더."""
    import filing
    cand = [os.path.join(filing.set_dir(root), "_규정")]
    try:
        for n in sorted(os.listdir(root)):
            p = os.path.join(root, n)
            if os.path.isdir(p) and ("규정" in n or "지침" in n) and not n.startswith("."):
                cand.append(p)
    except OSError:
        pass
    rel = os.path.relpath(os.path.abspath(task), os.path.abspath(root))
    if not rel.startswith(".."):
        first = rel.split(os.sep)[0]
        cand.append(os.path.join(root, first))
    seen, out = set(), []
    for p in cand:
        if not os.path.isdir(p):
            continue
        rp = os.path.realpath(p)
        if rp in seen:
            continue
        seen.add(rp)
        out.append(p)
    return out


def index_files(dirs, depth=6):
    files, seen = [], set()
    for d in dirs:
        base = d.rstrip(os.sep).count(os.sep)
        for cur, subs, names in os.walk(d):
            if cur.count(os.sep) - base >= depth:
                subs[:] = []
            subs[:] = [s for s in subs if s not in SKIP and not s.startswith(".")]
            for n in names:
                if not n.lower().endswith(LIST_EXT) or n.startswith("~$"):
                    continue
                p = os.path.join(cur, n)
                key = os.path.realpath(p)
                if key in seen:
                    continue
                seen.add(key)
                files.append(p)
    return files


def match_files(name, rev, files):
    """이름이 맞는 원문 후보 — (점수, 경로, 판) 내림차순."""
    toks = [_nrm(t) for t in _toks(name)]
    toks = [t for t in toks if t]
    if not toks:
        return []
    core = next((t for t in reversed(toks) if RULE_END.search(t)), toks[-1])
    head = toks[0]
    hits = []
    for p in files:
        stem = os.path.splitext(os.path.basename(p))[0]
        sn, pn = _nrm(stem), _nrm(p)
        # 핵심 낱말(맨 끝 규정어가 든 낱말)이 파일 이름에 있어야 한다
        if core not in sn:
            if not (len(core) > 3 and core[:-2] in sn and RULE_END.search(sn)):
                continue
        # ★ 첫 낱말(주어 — 사업명·재원명)이 경로 어딘가에 있어야 한다. 「지침」「기준」은
        #   흔한 끝말이라 끝말만으로 고르면 「△△ 사업비 … 지침」에 「○○ 집행지침」이 붙는다 (2026-11-08 실측)
        if len(toks) > 1 and head not in pn:
            continue
        score = sum(1 for t in toks if t in pn) / float(len(toks))
        if _nrm(name) in sn:
            score += 0.5
        if any(w in stem for w in DEMOTE):
            score -= 0.4
        fr = _file_rev(stem)
        if rev and fr:
            score += 0.3 if fr == rev else -0.1
        ext = os.path.splitext(p)[1].lower()
        score += {".hwpx": 0.05, ".md": 0.03, ".txt": 0.02, ".pdf": 0.01, ".hwp": -0.2}.get(ext, 0)
        if score >= 0.55:
            hits.append((round(score, 2), p, fr))
    hits.sort(key=lambda x: (-x[0], len(x[1])))
    return hits


_TEXT_CACHE = {}


def file_lines(p):
    if p in _TEXT_CACHE:
        return _TEXT_CACHE[p]
    ext = os.path.splitext(p)[1].lower()
    lines = None
    try:
        if ext == ".hwpx":
            lines = verify.doc_lines(p)
        elif ext in (".md", ".txt"):
            with io.open(p, encoding="utf-8", errors="ignore") as f:
                lines = [l.rstrip("\n") for l in f]
        elif ext == ".pdf":
            try:
                from pypdf import PdfReader          # 있으면 쓴다 — 없으면 못 읽는다고 말한다
                lines = []
                for pg in PdfReader(p).pages:
                    lines.extend((pg.extract_text() or "").splitlines())
            except Exception:
                lines = None
    except Exception:
        lines = None
    _TEXT_CACHE[p] = lines
    return lines


def _art_parts(a):
    m = re.match(r"제(\d+)조(?:의(\d+))?(?:제(\d+)항)?(?:제(\d+)호)?$", a)
    if m:
        return ("조",) + tuple(int(x) if x else None for x in m.groups())
    m = re.match(r"별표(\d+)(?:의(\d+))?$", a)
    if m:
        return ("별표", int(m.group(1)), int(m.group(2)) if m.group(2) else None, None, None)
    m = re.match(r"별지(?:제)?(\d+)호", a)
    if m:
        return ("별지", int(m.group(1)), None, None, None)
    return None


ART_HEAD = re.compile(r"^\s*제\s*(\d+)\s*조(?:\s*의\s*(\d+))?\s*[\(（]")
ANNEX_HEAD = re.compile(r"^\s*[\[<〔【(（]?\s*별\s*([표지])\s*(?:제\s*)?(\d+)")


def snippet(lines, a):
    """조·항·호·별표 → (찾았나, 발췌 줄 목록, 설명)."""
    pp = _art_parts(a)
    if not pp or not lines:
        return False, [], "조항 형식을 못 읽었다"
    kind = pp[0]
    if kind == "조":
        jo, ui, hang, ho = pp[1], pp[2], pp[3], pp[4]
        heads = [i for i, l in enumerate(lines)
                 if ART_HEAD.match(l) and int(ART_HEAD.match(l).group(1)) == jo
                 and (int(ART_HEAD.match(l).group(2) or 0) == (ui or 0))]
        if not heads:
            return False, [], "제%d조 머리를 못 찾았다" % jo
        i0 = heads[0]
        i1 = i0 + 1
        while i1 < len(lines) and i1 - i0 < 120:
            if ART_HEAD.match(lines[i1]) or ANNEX_HEAD.match(lines[i1]) or re.match(r"^\s*제\s*\d+\s*장", lines[i1]):
                break
            i1 += 1
        body = lines[i0:i1]
        note = "제%d조%s" % (jo, ("의%d" % ui) if ui else "") + (" (같은 조 머리 %d곳 — 첫째)" % len(heads) if len(heads) > 1 else "")
        if hang:
            mark = CIRCLED[hang - 1] if hang <= len(CIRCLED) else None
            nxt = CIRCLED[hang] if hang < len(CIRCLED) else None
            s = None
            for k, l in enumerate(body):
                if mark and mark in l:
                    s = k
                    break
            if s is None:
                return False, body[:12], note + " — 제%d항(%s)을 못 찾았다" % (hang, mark)
            e = len(body)
            for k in range(s + 1, len(body)):
                if nxt and body[k].lstrip().startswith(nxt):
                    e = k
                    break
            sub = body[s:e]
            if sub and mark in sub[0] and not sub[0].lstrip().startswith(mark):
                sub[0] = sub[0][sub[0].index(mark):]
            body, note = sub, note + " 제%d항" % hang
            if ho:
                s2 = next((k for k, l in enumerate(body) if re.match(r"^\s*%d\.\s" % ho, l)), None)
                if s2 is None:
                    return False, body[:12], note + " — 제%d호를 못 찾았다" % ho
                e2 = next((k for k in range(s2 + 1, len(body)) if re.match(r"^\s*%d\.\s" % (ho + 1), body[k])), len(body))
                body, note = body[s2:e2], note + " 제%d호" % ho
        return True, body, note
    want = "표" if kind == "별표" else "지"
    n = pp[1]
    heads = [i for i, l in enumerate(lines)
             if ANNEX_HEAD.match(l) and ANNEX_HEAD.match(l).group(1) == want
             and int(ANNEX_HEAD.match(l).group(2)) == n]
    if not heads:
        return False, [], "%s %d 머리를 못 찾았다(본문의 언급은 머리로 안 본다)" % (kind, n)
    i0 = heads[0]
    i1 = i0 + 1
    while i1 < len(lines) and i1 - i0 < 120 and not ANNEX_HEAD.match(lines[i1]):
        i1 += 1
    return True, lines[i0:i1], "%s %d" % (kind, n)


# ── 법제처 — 작업 폴더에 원문이 없는 법령·행정규칙 (ref-sources §2) ──────────────
LAWISH = re.compile(r"(법률|법|시행령|시행규칙|규정|고시|훈령|예규|규칙|요령|지침|기준)$")


def from_law(r):
    """법령 조회 서버에서 원문을 찾아 r 을 채운다. 찾아 판정까지 했으면 True.

    닿지 못하면(클라우드 허용 목록·서버 장애) 메모를 남기고 False — 「자료 없음」으로 이어진다.
    """
    if not LAWISH.search(r["name"]):
        return False
    try:
        import opendata
        hit = opendata.law_find(r["name"])
    except Exception as e:                        # opendata.Unavailable 포함
        r["notes"].append("법제처 조회 못 함 — %s" % str(e)[:70])
        return False
    if not hit:
        return False
    import opendata
    r["src_label"] = "법제처 %s「%s」(%s %s%s)" % (
        "행정규칙 " if hit["admin"] else "", hit["name"], hit["kind"] or "",
        "공포 " + opendata.ymd(hit["promul"]) if hit["promul"] else "",
        " · 시행 " + opendata.ymd(hit["effect"]) if hit["effect"] else "")
    ok = True
    if r["rev"] and r["rev"][0] == "date":
        want = r["rev"][1].replace("-", "")
        if want not in (hit["promul"], hit["effect"]):
            r["notes"].append("문서는 %s, 현행은 공포 %s·시행 %s — 판이 다르다(개정됐거나 문서의 날짜가 틀렸다)"
                              % (_rev_show(r["rev"]), opendata.ymd(hit["promul"]), opendata.ymd(hit["effect"])))
            ok = False
    if hit["admin"] or not hit["mst"]:
        # 행정규칙 본문은 조회 도구가 따로다(get_admin_rule) — 있다는 것까지만 코드가 확인한다
        r["notes"].append("법제처 행정규칙에 있다(%s) — 조문은 법령 도구로 확인 (execute_tool · get_admin_rule, id %s)"
                          % (hit["ministry"] or "소관부처 미상", hit["admin_id"]))
        r["auto"] = "확인 필요" if (r["arts"] or r["figs"] or not ok) else "✅"
        r["ok_src"] = ok and not r["arts"]
        return True
    pool = []
    for a in r["arts"]:
        try:
            pp = _art_parts(a)
            if pp and pp[0] == "조":
                jo = "제%d조%s" % (pp[1], ("의%d" % pp[2]) if pp[2] else "")
                lines = opendata.law_article(hit["mst"], jo)
                # 법제처 본문은 항 없는 조의 머리를 「제87조 기타소득의 필요경비계산」(괄호 없이)로 준다
                for k, l in enumerate(lines):
                    mm = re.match(r"^\s*(제\s*\d+\s*조(?:\s*의\s*\d+)?)\s+([^(（\s].*)$", l)
                    if ART_HEAD.match(l):
                        break
                    if mm:
                        lines[k] = "%s(%s)" % (mm.group(1), mm.group(2))
                        break
            elif pp and pp[0] == "별표":
                lines = opendata.law_annex(hit["name"], pp[1])
            else:
                lines = []
        except Exception as e:
            r["notes"].append("✗ %s 조회 못 함 — %s" % (a, str(e)[:60]))
            ok = False
            continue
        got, ex, why = snippet(lines, a) if lines else (False, [], "%s 를 받지 못했다" % a)
        if not got and lines and pp and pp[0] == "별표":
            got, ex, why = True, [l for l in lines if l.strip()][:60], "별표 %d (법제처 추출본)" % pp[1]
        r["notes"].append(("✔ " if got else "✗ ") + why + " · 법제처 현행")
        if got:
            pool.extend(ex)
            r["excerpt"].append((why + " · 법제처 현행", ex[:40]))
        else:
            ok = False
    text_n = _nrm("".join(pool))
    for f in r["figs"]:
        (r["found"] if (pool and fig_in(f, text_n)) else r["miss"]).append(f)
    if r["figs"] and not r["arts"]:
        r["notes"].append("조항 없이 인용한 법령 — 수치는 법령 도구로 확인")
    r["ok_src"] = ok
    r["auto"] = "✅" if ok and not r["miss"] and (pool or not r["figs"]) else "확인 필요"
    return True


# ── 선행 결재 번호 — 결재 목록과 쌍으로 ────────────────────────────
def docno_check(root, docno, title_hint):
    """「1. 관련」의 선행 결재 번호 ↔ 결재 목록 제목.

    ★ 2.29 — 번호는 해마다 다시 매기므로 **같은 번호가 여러 해에 있다.** 번호 하나로 줄을 집지 않고
      (`registry.load` 는 번호가 열쇠라 뒤 해가 앞 해를 덮는다) 그 번호의 줄을 다 보고 제목이 맞는 것을 찾는다.
    """
    try:
        import registry
        rows, src = registry.rows(root)
    except Exception as e:                        # noqa: BLE001
        rows, src = [], str(e)
    if not rows:                                  # 목록이 없으면 추측하지 않는다
        return None, "결재 목록을 못 읽었다 — %s" % str(src)[:60]
    m = re.search(r"(\d{1,5})$", docno)
    recs = [r for r in rows if m and r["번호"] == int(m.group(1))]
    if not recs:
        return False, "결재 목록에 %s 이 없다" % docno
    hint = _nrm(re.sub(r"[「」]", "", title_hint))

    def _ok(t):
        tn = _nrm(t)
        return bool(hint) and (hint[-12:] in tn or tn[-12:] in hint or
                               sum(1 for x in _toks(title_hint) if _nrm(x) in tn) >= max(2, len(_toks(title_hint)) // 2))
    good = [r for r in recs if _ok(r.get("제목", ""))]
    rec = (good or recs)[-1]
    more = " · 같은 번호 %d해" % len(recs) if len(recs) > 1 else ""
    return bool(good), "결재 목록 「%s」(%s)%s" % (rec.get("제목", "")[:50],
                                                registry.day_of(rec.get("결재완료일자") or rec.get("기안일자")), more)


# ── 한 과업 ────────────────────────────────────────────────────────
def targets(task):
    """대상 문서 — 산출물이 있으면 공문·붙임, 없으면 원고 (「시작」 구간 ⓐ)."""
    docs = []
    for n in sorted(os.listdir(task)):
        if n.startswith("공문 ") and n.lower().endswith(".hwpx"):
            docs.append(("공문", os.path.join(task, n)))
    ad = os.path.join(task, "붙임문서")
    try:                                   # ★ 수신 사본(받은 그대로 붙인 것)은 우리가 쓴 근거가 아니다 — ③⑤⑥⑦ 처럼 뺀다 (2.32.2)
        import proof as _pf
        rc = {os.path.basename(r) for r in _pf.received(task)}
    except Exception:                      # noqa: BLE001
        rc = set()
    if os.path.isdir(ad):
        hw = [n for n in sorted(os.listdir(ad)) if n.lower().endswith(".hwpx") and not n.startswith("~$")]
        for k, n in enumerate(hw):
            if n in rc:
                continue
            docs.append(("붙임" + (str(k + 1) if len(hw) > 1 else ""), os.path.join(ad, n)))
    if docs:
        return docs, "산출물"
    md = os.path.join(task, "_작업", "1-원고.md")
    if os.path.isfile(md):
        return [("원고", md)], "원고"
    return [], "없음"


def _lines_of(p):
    if p.lower().endswith(".hwpx"):
        return verify.doc_lines(p)
    with io.open(p, encoding="utf-8", errors="ignore") as f:
        raw = f.read()
    raw = re.sub(r"<!--.*?-->", " ", raw, flags=re.S)
    out = []
    for l in raw.splitlines():
        l = l.strip()
        if l.startswith("|"):
            out.extend(c.strip() for c in l.strip("|").split("|") if c.strip() and not set(c.strip()) <= set("-: "))
        else:
            out.append(re.sub(r"^#+\s*|^[-*]\s+|\*\*", "", l))
    return out


def _key(c, figs):
    base = "|".join([_nrm(c["name"]), ",".join(c["arts"]), (c["rev"] or ("", ""))[1],
                     c.get("docno") or "", ",".join(sorted(figs))])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:8]


def collect(task, root):
    docs, mode = targets(task)
    files = None
    rows, by_key = [], {}
    title_n = _nrm(re.sub(r"\[.*?\]$", "", os.path.basename(task)))
    for short, p in docs:
        lines = _lines_of(p)
        in_rel = False
        for i, l in enumerate(lines):
            if re.match(r"^\s*1\.\s*관련", l):
                in_rel = True
            elif re.match(r"^\s*2\.\s", l):
                in_rel = False
            cites = find_cites(l)
            if not cites:
                continue
            sc = scope(lines, i)
            figs_all = []
            for j in sc:
                for f in figures(lines[j]):
                    if f not in figs_all:
                        figs_all.append(f)
            for c in cites:
                if c["rule"] and _nrm(re.sub(r"^\d+\.\s*", "", c["name"])) and \
                        _nrm(c["name"]) in title_n and not c["arts"]:
                    continue                      # 자기 제목(「…운영 계획(안)」)은 근거가 아니다
                where = "%s %d줄" % (short, i + 1)
                if in_rel:
                    where = "%s 「1. 관련」" % short
                    figs = []                     # 문서 전체의 근거 — 받치는 수치를 따로 두지 않는다
                elif NOTE.match(l):
                    figs = figs_all               # ※ 근거 — 위 항목들의 수치
                else:
                    figs = figures(l)             # 문장 안 인용 — 그 줄의 수치
                k = _key(c, figs)
                if k in by_key:
                    by_key[k]["where"].append(where)
                    continue
                row = dict(c, key=k, where=[where], figs=figs,
                           scope=[(j + 1, lines[j]) for j in sc] if NOTE.match(l) else [(i + 1, l)],
                           doc=short)
                by_key[k] = row
                rows.append(row)
    # 원문 대조
    if rows:
        files = index_files(source_dirs(root, task))
    for r in rows:
        r["src"], r["src_rev"], r["alts"], r["found"], r["miss"], r["notes"], r["excerpt"] = \
            None, None, [], [], [], [], []
        if r.get("docno") and not r["rule"]:
            ok, why = docno_check(root, r["docno"], r["name"])
            r["auto"] = "✅" if ok else ("확인 필요" if ok is not None else "자료 없음")
            r["notes"].append(why)
            continue
        hits = match_files(r["name"], r["rev"], files or [])
        if not hits:
            # ★ 작업 폴더에 없으면 법제처(법령 조회 서버)에서 찾는다 (2026-11-08 · ref-sources §2).
            #   법령(법·시행령·시행규칙)과 정부 행정규칙(규정·고시·훈령·예규·지침)이 대상이다.
            #   기관 자체 규정은 거기 없다 — 이름이 정확히 같은 것만 받아 엉뚱한 규정을 붙이지 않는다.
            if from_law(r):
                continue
            r["auto"] = "자료 없음"
            if r["law"]:
                r["notes"].append("작업 폴더에 원문 없음 — 법령 도구(search_law → get_law_text) 또는 "
                                  "https://www.law.go.kr/법령/%s%s 에서 확인"
                                  % (r["name"].replace(" ", ""), ("/" + re.sub(r"(제\d+조(?:의\d+)?).*", r"\1", r["arts"][0]))
                                     if r["arts"] and r["arts"][0].startswith("제") else ""))
            else:
                r["notes"].append("작업 폴더(`_규정/`·규정 폴더·사업 폴더)에 원문 없음 — 사용자에게 원문을 청해 `_규정/` 에 둔다")
            continue
        best = hits[0]
        r["src"], r["src_rev"] = best[1], best[2]
        r["alts"] = [h[1] for h in hits[1:3]]
        ok = True
        if r["rev"]:
            if best[2] is None:
                r["notes"].append("파일 이름에 판 표시가 없다 — 판을 눈으로 확인")
                ok = False
            elif best[2] != r["rev"]:
                r["notes"].append("문서는 %s, 보유 원문은 %s — 판이 다르다" % (_rev_show(r["rev"]), _rev_show(best[2])))
                ok = False
        lines = file_lines(best[1])
        if lines is None:
            r["notes"].append("원문을 읽지 못했다(%s) — hwpx 변환본을 두거나 눈으로 확인"
                              % os.path.splitext(best[1])[1])
            r["auto"] = "확인 필요"
            continue
        pool = []
        for a in r["arts"]:
            got, ex, why = snippet(lines, a)
            r["notes"].append(("✔ " if got else "✗ ") + why)
            if got:
                pool.extend(ex)
                r["excerpt"].append((why, ex[:40]))
            else:
                ok = False
        text_n = _nrm("".join(pool if pool else lines))
        for f in r["figs"]:
            (r["found"] if fig_in(f, text_n) else r["miss"]).append(f)
        if not r["arts"] and r["figs"]:
            r["notes"].append("조항 없이 인용 — 수치는 원문 전체에서 찾았다")
        r["ok_src"] = ok                          # 원문·판·조항까지는 맞았나 (수치 빼고)
        r["auto"] = "✅" if ok and not r["miss"] else "확인 필요"
    # ★ 한 ※ 줄에 근거가 여럿이면 수치는 **그 줄의 근거 중 어디에든** 있으면 된다.
    #   지급 기준 표처럼 행마다 다른 근거가 받치는 것을 한 ※ 줄로 묶는 것이 결재본 관행이다 —
    #   1일 상한 금액은 사업 관리기준에, 전문가 활용비는 기관 집행지침 별표에 있다.
    groups = {}
    for r in rows:
        if r["figs"] and len(r["scope"]) > 1:
            groups.setdefault((r["doc"], r["where"][0]), []).append(r)
    for g in groups.values():
        if len(g) < 2:
            continue
        got = set(f for r in g for f in r["found"])
        lost = [f for f in g[0]["figs"] if f not in got]
        for r in g:
            if r.get("auto") in ("자료 없음",) or "ok_src" not in r:
                continue
            r["sib"] = [f for f in r["figs"] if f in got and f not in r["found"]]
            r["miss"] = lost
            if lost:
                r["notes"].append("이 ※ 줄의 어느 근거에서도 못 찾은 수치 — %s" % " ".join(lost))
            r["auto"] = "✅" if r["ok_src"] and not lost else "확인 필요"
    return rows, mode, docs


# ── 5-근거.md 쓰기·읽기 ────────────────────────────────────────────
COLS = ["#", "키", "위치", "근거", "조항", "판", "받치는 수치", "원문", "자동", "판정", "출처·메모"]
VERDICTS = ("일치", "불일치", "확인 불가")


def read_table(text):
    """5-근거.md 의 표 → [{열: 값}]. 머리줄로 열을 찾는다."""
    rows, head = [], None
    for l in (text or "").splitlines():
        if not l.strip().startswith("|"):
            if head and rows:
                break
            continue
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if head is None:
            if "키" in cells and "판정" in cells:
                head = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if len(cells) < len(head):
            cells += [""] * (len(head) - len(cells))
        rows.append(dict(zip(head, cells)))
    return rows


def _cell(s):
    return (s or "").replace("|", "／").replace("\n", " ").strip()


def render_md(task, root, rows, mode, docs, old):
    keep = {r.get("키"): r for r in read_table(old)}
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    body, det = [], []
    n_auto = n_need = n_none = n_bad = n_cant = n_open = 0
    for i, r in enumerate(rows, 1):
        k = keep.get(r["key"], {})
        verdict, memo = k.get("판정", ""), k.get("출처·메모", "")
        src = "`%s`" % os.path.relpath(r["src"], root) if r["src"] else (r.get("src_label") or "—")
        if r["src"] and r["src_rev"]:
            src += " (판 %s)" % _rev_show(r["src_rev"])
        figs = " ".join(["%s ✔" % f for f in r["found"]] + ["%s ↗" % f for f in r.get("sib", [])]
                        + ["%s ✗" % f for f in r["miss"]])
        if not r["figs"]:
            figs = "—"
        elif not r["found"] and not r["miss"] and not r.get("sib"):
            figs = " ".join(r["figs"]) + " (못 잼)"
        nm = ("%s 「%s」" % (r["issuer"], r["name"]) if r["issuer"] else "「%s」" % r["name"]) \
            if r["rule"] else (r["name"][:40] + " " + (r.get("docno") or ""))
        auto = r["auto"]
        if auto == "✅":
            n_auto += 1
        elif auto == "자료 없음":
            n_none += 1
        else:
            n_need += 1
        if "불일치" in verdict:
            n_bad += 1
        elif "확인 불가" in verdict:
            n_cant += 1
        elif auto != "✅" and not any(v in verdict for v in VERDICTS):
            n_open += 1
        body.append("| %s |" % " | ".join(_cell(x) for x in [
            str(i), r["key"], " · ".join(r["where"]), nm, " ".join(r["arts"]) or "—",
            _rev_show(r["rev"]), figs, src, auto, verdict, memo or " / ".join(r["notes"])[:160]]))
        # 발췌
        det.append("### %d · %s %s — %s" % (i, nm, " ".join(r["arts"]), " · ".join(r["where"])))
        det.append("")
        if r["figs"] or len(r["scope"]) > 1:
            det.append("받치는 문장")
            for ln, s in r["scope"][:12]:
                det.append("> %d: %s" % (ln, s[:150]))
            det.append("")
        for why, ex in r["excerpt"]:
            det.append("원문 — %s (%s)" % (why, ("`%s`" % os.path.basename(r["src"])) if r["src"] else r.get("src_label", "")))
            for s in ex[:25]:
                if s.strip():
                    det.append("> " + s[:160])
            det.append("")
        if r["notes"]:
            det.append("메모 — " + " / ".join(r["notes"]))
        if r["alts"]:
            det.append("다른 후보 — " + " · ".join("`%s`" % os.path.basename(a) for a in r["alts"]))
        det.append("")
    summary = ("근거 대조 — 인용 %d건 · 자동 확인 %d건 · 확인 필요 %d건 · 자료 없음 %d건 · "
               "판정 불일치 %d건 · 확인 불가 %d건 · 미판정 %d건" %
               (len(rows), n_auto, n_need, n_none, n_bad, n_cant, n_open))
    head = [
        "<!-- 5-근거 · cite.py 자동 · %s · 대상 %s(%s) — 판정·출처·메모 칸만 손으로 채운다. 다시 돌려도 키가 같으면 남는다 -->"
        % (now, mode, ", ".join(s for s, _ in docs) or "없음"),
        "# 5-근거 — 법령·규정 근거 대조 (문서 기준)",
        "",
        "범위 — 문서가 「근거가 이렇게 말한다」고 적은 것이 원문과 같은가만 본다. "
        "실무가 규정에 맞는지(집행 적정성·타당성)는 보지 않는다.",
        "",
        summary,
        "",
        "| %s |" % " | ".join(COLS),
        "|%s|" % "|".join("---" for _ in COLS),
    ]
    tail = [
        "",
        "수치 표시 — ✔ 이 근거의 발췌에 있다 · ↗ 같은 ※ 줄의 다른 근거에 있다 · ✗ 어디에도 글자 그대로는 없다(뜻으로 맞는지 판정한다).",
        "판정 칸 — `일치` · `불일치` · `확인 불가` 중 하나. 자동 ✅ 줄은 비워도 된다.",
        "불일치면 출처·메모에 원문 문구를 적고 ① 원고로 돌아가 고친다(⑤ §3). "
        "확인 불가는 원문을 구할 수 없을 때만 — 사용자에게 무엇을 확인해 달라고 할지 메모에 적는다.",
        "",
        "## 원문 발췌 — 판정할 때 본다",
        "",
    ]
    return "\n".join(head + body + tail + det).rstrip() + "\n", summary, n_bad, n_open


def judge(text):
    """5-근거.md 본문 → (막을 것, 경고). 표를 직접 센다 — 손으로 판정을 적은 뒤에도 맞게."""
    bad, warn = [], []
    if not text or "근거 대조" not in text:
        return ["근거 대조를 안 돌렸다 — `verify` 를 다시 돌린다 (v2.25 신설 · ⑤ §2-1)"], []
    rows = read_table(text)
    nb = [r for r in rows if "불일치" in r.get("판정", "")]
    nc = [r for r in rows if "확인 불가" in r.get("판정", "")]
    no = [r for r in rows if r.get("자동", "") != "✅" and not any(v in r.get("판정", "") for v in VERDICTS)]
    if nb:
        bad.append("근거와 다르게 적은 곳 %d건 — %s (① 원고로)" % (len(nb), " · ".join(r.get("근거", "")[:24] for r in nb[:3])))
    if no:
        bad.append("근거 %d건을 아직 판정하지 않았다 — `_작업/5-근거.md` 판정 칸 (⑤ §2-1)" % len(no))
    if nc:
        warn.append("원문으로 확인하지 못한 근거 %d건 — 사용자에게 구체적으로 확인을 청한다" % len(nc))
    return bad, warn


def run(task, root=None, out=print, write=True):
    import filing
    task = os.path.abspath(task)
    root = root or filing.find_root(task)
    rows, mode, docs = collect(task, root)
    p = os.path.join(task, "_작업", NAME)
    old = ""
    if os.path.isfile(p):
        with io.open(p, encoding="utf-8") as f:
            old = f.read()
    md, summary, n_bad, n_open = render_md(task, root, rows, mode, docs, old)
    try:                                   # ★ 잰 대상의 내용 지문 — 게이트가 파일 시각이 아니라 이것으로 낡음을 본다 (2.32.3)
        import proof as _pf
        _fp = _pf.fp_lines(task, [x for _, x in docs if str(x).lower().endswith(".hwpx")])
        if _fp:
            md = md.rstrip("\n") + "\n\n<!-- 잰 대상 -->\n" + _fp + "\n"
    except Exception:                      # noqa: BLE001
        pass
    if write:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(md)
    out("대상 — %s: %s" % (mode, " · ".join(os.path.basename(x) for _, x in docs) or "없음"))
    out(summary)
    for i, r in enumerate(rows, 1):
        out("  %2d %-6s %s %s %s — %s" % (
            i, r["auto"], ("「%s」" % r["name"]) if r["rule"] else (r.get("docno") or ""),
            " ".join(r["arts"]), _rev_show(r["rev"]) if r["rev"] else "", " · ".join(r["where"])[:40]))
        for nt in r["notes"][:3]:
            out("        %s" % nt[:110])
        if r["miss"]:
            out("        원문 발췌에 없는 수치 — %s" % " ".join(r["miss"]))
    if write:
        out("→ `_작업/%s` — 자동 ✅ 가 아닌 줄의 판정 칸을 채운다 (원문 발췌가 같은 파일 아래에 있다)" % NAME)
    return 1 if (n_bad or n_open) else 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a:
        print(__doc__.strip()); sys.exit(2)
    if "--json" in sys.argv:
        import filing
        rows, mode, docs = collect(a[0], filing.find_root(a[0]))
        print(json.dumps({"mode": mode, "rows": [{k: v for k, v in r.items() if k != "excerpt"} for r in rows]},
                         ensure_ascii=False, indent=1, default=str))
        sys.exit(0)
    sys.exit(run(a[0], a[1] if len(a) > 1 else None))
