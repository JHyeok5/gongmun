# -*- coding: utf-8 -*-
"""대조 — 내용 검사 (⑤).

`gongmun-5-verify` 스킬 본문의 코드를 **그대로** 옮긴 것이다. 출력 문구를 바꾸지 않았다 —
`cli.py gate` 가 `only_doc` 수치를 읽어 통과를 판정하기 때문이다 (개선안 §8-2).

    python3 "${SKILL_DIR}/scripts/verify.py" annex   "<과업>/_작업/1-원고.md" "<과업>/붙임문서"
    python3 "${SKILL_DIR}/scripts/verify.py" weekday "<과업>/_작업/1-원고.md"
    python3 "${SKILL_DIR}/scripts/verify.py" compare "<과업>/_작업/1-원고.md" 산출물.hwpx [절이름]
    python3 "${SKILL_DIR}/scripts/verify.py" uniq    "<과업>/_작업/1-원고.md"
    python3 "${SKILL_DIR}/scripts/verify.py" brief   "<과업>/_작업/1-원고.md"   # 공문 요지 점검(판단할 자리·빠진 요지·소요예산 표)
    python3 "${SKILL_DIR}/scripts/verify.py" cite    "<과업>"          # ⓒ 근거 대조 → _작업/5-근거.md

`compare` 가 ⓑ의 핵심이다 — **원고에 없는데 문서에 있는 줄(`only_doc`)이 0이어야 한다.**
복제원의 제목·발의란이 남는 사고는 여기서만 잡힌다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import os
import re
import sys
import unicodedata
import zipfile

from lxml import etree

HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
Q = lambda t: "{%s}%s" % (HP, t)   # noqa: E731
SP = {"fwSpace": "　", "nbSpace": " ", "tab": "\t", "lineBreak": "\n"}


def txt(t):                                   # ③ §0-1 — t.text 만 읽으면 잘린다
    o = [t.text or ""]
    for c in t:
        o.append(SP.get(etree.QName(c).localname, "")); o.append(c.tail or "")
    return "".join(o)


W = "월화수목금토일"


# ── §1-2 고유값을 하나씩 찍는다 ─────────────────────────────
def uniques(md):
    return {
      "문서번호": re.findall(r'[가-힣]+-\s*\d*\s*\([^)]*\)', md),
      "날짜":     re.findall(r'\d{4}\.[\s　]*\d{1,2}\.[\s　]*\d{1,2}\.?\([월화수목금토일]\)', md),
      "금액":     re.findall(r'[\d,]{4,}\s*원', md),
      "인원":     re.findall(r'\d+\s*[명팀개인]', md),
      "인용문서": re.findall(r'「[^」]+」', md),
    }

# ── §1-4 ★ 붙임 줄 ↔ `붙임문서/` 폴더 대조 ──────────────────
def norm_name(s):
    s = unicodedata.normalize("NFC", s)
    return re.sub(r'[\s　·:：\-–—_]+', '', s)

def _junk(f):
    """숨김·잠금·시스템 파일(desktop.ini 등) — 붙임이 아니다 (2.32.2 · filing.is_junk 와 같다)."""
    return f.startswith((".", "~$")) or f.lower() in ("desktop.ini", "thumbs.db", "ehthumbs.db", ".ds_store")


def check_annex(md_or_lines, annex_dir):
    """붙임 줄의 문서명과 붙임문서 폴더의 파일명을 맞대어 본다.

    ★ 마지막 줄이 게이트가 읽는 요약이다 — **차단 대상 수를 맨 끝에** 둔다
      (도면 1 §5-1. 「보류 1개 · 어긋남 0건」을 게이트가 1로 오판한 적이 있다).
    """
    text = md_or_lines if isinstance(md_or_lines, str) else "\n".join(md_or_lines)
    files = [os.path.splitext(f)[0] for f in os.listdir(annex_dir)
             if not _junk(f)] if os.path.isdir(annex_dir) else []
    # ★ 「붙임」은 **줄머리**의 것만 붙임 줄이다. 아무 데나 있는 「붙임」에서 시작하면
    #   블록이 통째로 어긋난다 — 실측: 원고 9줄의 `(붙임) 안내문.hwp` 에서 시작해
    #   47줄까지 38줄을 삼켰고, 붙임 항목에 「붙임」이 섞여 들어왔다 (2026-08-16).
    #   표 칸(`| B. 붙임 |`)·문장 속 인용은 줄머리가 아니므로 자연히 걸러진다.
    m = None
    for mm in re.finditer(r'^[ \t　]*붙임(?=[\s　])', text, re.M):
        seg = text[mm.end():]
        e = seg.find("끝.")
        if e >= 0:
            m = re.match(r'(?s)(.*)', seg[:e])
            break
    if not m:
        # 폴더에 붙임이 있는데 원고에 붙임 줄이 없다 — 공문에 붙임 표기가 빠진 것이다
        print("붙임 줄 0건 · 폴더 파일 %d건" % len(files))
        for f in files:
            print("   ❌없음  원고에 붙임 줄이 없다: %s" % f[:56])
        print("붙임 대조 — 폴더에만 %d건 · 표기 다름 0건 · 어긋남 %d건"
              % (0, len(files)))
        return len(files)
    blk = m.group(1)
    # '1. …1부.' 또는 번호 없는 '…1부.'
    # ★ 앞머리의 번호·구분자는 **뽑은 뒤에** 벗긴다. 정규식 앞에 `(?:\d+\.\s*)?` 를 두면
    #   `.+?` 가 공백부터 삼켜 그 선택지가 영영 안 쓰인다 — 「1. 가」·「, 나」가 그대로 남았다
    #   (2026-08-16 회차 A 리뷰에서 가장자리 시험으로 발견).
    items = [re.sub(r'^[\s　,·]*(?:\d+\.[\s　]*)?', '', x).strip()
             for x in re.findall(r'(.+?)\s*\d*부\.', blk)]
    items = [x for x in items if x]
    fmap = {norm_name(f): f for f in files}

    print("붙임 줄 %d건 · 폴더 파일 %d건" % (len(items), len(files)))
    used, miss, part = set(), 0, 0
    for it in items:
        k = norm_name(it)
        hit = fmap.get(k) or next((v for kk, v in fmap.items()
                                   if k in kk or kk in k), None)
        if hit:
            used.add(hit)
            same = norm_name(hit) == k
            part += 0 if same else 1
            print("   %-6s %s" % ("일치" if same else "★부분일치 — 표기 확인", it[:56]))
            if not same:
                print("            폴더: %s" % hit[:56])
        else:
            miss += 1
            print("   ❌없음  %s" % it[:56])
    only_dir = [f for f in files if f not in used]
    for f in only_dir:
        print("   ⚠누락  폴더에만 있음: %s" % f[:56])

    # 번호 규칙 — 1건이면 번호 없음, 2건 이상이면 번호 (① §5-4)
    numbered = bool(re.search(r'붙임[\s　]*1\.', text))
    if len(items) == 1 and numbered:
        miss += 1; print("   ❌ 붙임 1건인데 번호를 매겼다")
    if len(items) >= 2 and not numbered:
        miss += 1; print("   ❌ 붙임 2건 이상인데 번호가 없다")

    print("붙임 대조 — 폴더에만 %d건 · 표기 다름 %d건 · 어긋남 %d건"
          % (len(only_dir), part, miss))
    return miss

# ── §1-5 ★ 요일 정합성 ────────────────────────────────────
def check_weekday(text):
    pat = re.compile(r'(\d{4})\.[\s　]*(\d{1,2})\.[\s　]*(\d{1,2})\.?\s*\(([월화수목금토일])\)')
    bad = []
    for y, m, d, w in pat.findall(text):
        try: real = W[datetime.date(int(y), int(m), int(d)).weekday()]
        except ValueError:
            bad.append((y, m, d, w, "없는 날짜")); continue
        if real != w: bad.append((y, m, d, w, "실제 " + real))
    for y, m, d, w, why in bad:
        print("   ❌ %s. %s. %s.(%s) — %s" % (y, m, d, w, why))
    print("   요일 검사: %d건 중 %d건 불일치" % (len(pat.findall(text)), len(bad)))
    return bad

# ── §2 ⓑ 산출물 대조 ──────────────────────────────────────
# ★ HP·Q·SP·txt·W 는 이 파일 머리에 한 번만 둔다. 2026-08-16 까지 여기서 **두 번째로**
#   정의돼 뒤엣것이 앞엣것을 덮고 있었다 — 두 벌이 갈리면 조용히 다르게 돈다.
#   (도면 4 회차 A-1)
def doc_lines(p):
    s=etree.fromstring(zipfile.ZipFile(p).read("Contents/section0.xml"))
    out=[]; NS={"hp":HP}
    # ★ 문단의 직속 run 텍스트만 — 표를 품은 문단을 iter()로 읽으면 표 전체가
    #   한 줄로 뭉쳐 원고와 절대 안 맞는다. 셀 문단은 어차피 각자 잡힌다 (실측)
    for pa in s.iter(Q("p")):
        v="".join(txt(t) for r in pa.findall("hp:run",NS) for t in r.findall("hp:t",NS)).strip()
        if v: out.append(re.sub(r'[\s　]+',' ',v))
    return out

# ★ 2026-11-08 — 기호 글꼴 글머리(❍ U+F06D 등 사용자 영역)·따옴표(‘’“”)는 원고(md)에 손으로 넣기 어렵다.
#   글머리 계열·따옴표 계열을 같은 것으로 보고 비교한다 (어느 행사 과업 — 대조가 자주 어긋났다)
_BUL = re.compile("[\uf000-\uf0ff❍○◦●◎□■▪▫◇◆◈•∙]")
_QT = str.maketrans({"‘": "'", "’": "'", "‛": "'", "“": '"', "”": '"', "‟": '"', "＇": "'", "＂": '"'})


def unify(s):
    return _BUL.sub("○", (s or "").translate(_QT))


def norm(s): return re.sub(r'[\s　·•\-–—]+','',unify(s))

# ★ 2026-09-24 — norm() 은 구분 기호(· • - – —)를 지우고 비교하므로, 사용자가 `·` 를 `-` 로
#   바꾸는 식의 **기호만 바뀐 줄**은 대조에서 보이지 않았다 (평가계획안 9. 22. 손질을
#   「4줄 차이」로만 보고한 사고, _개선 2026-09-23). 공백만 지우고 기호는 남긴 채 한 번 더
#   맞대어 「기호만 다름」으로 따로 센다. 차단하지 않는다 (only_doc 판정은 그대로).
def norm_sym(s): return re.sub(r'[\s　]+','',unify(s))

def symbol_only(md, dl):
    """문서 줄 중 norm() 으로는 원고와 맞는데 기호까지 보면 원고 어디에도 없는 줄."""
    mdl = {norm(l) for l in md if len(norm(l)) >= 6}
    mds = {norm_sym(l) for l in md if len(norm(l)) >= 6}
    out = []
    for l in dl:
        n = norm(l)
        if len(n) < 6 or not any(n in m or m in n for m in mdl):
            continue                                  # only_doc 쪽에서 이미 센다
        k = norm_sym(l)
        if not any(k in m or m in k for m in mds):
            out.append(l)
    return out

def compare(md_path, hwpx_path, section=None):
    """section 을 주면 1-원고.md 의 그 절(## A. …)만 잘라 대조한다"""
    lines=[l.rstrip("\n") for l in open(md_path,encoding="utf-8")]
    # ★ 「전체」·「아래 전체」 = 원고 전체 대조 — 구형 매핑표 호환 (260817 실측:
    #   회차 A 이전 원고의 매핑표가 이 표기를 쓴다. 모르면 SystemExit 로 only_doc 없이
    #   5-대조가 남아 게이트 ⑤가 영영 막힌다)
    if section and re.sub(r'[\s　]', '', section) in ("전체", "아래전체"):
        section = None
    if section:
        s=next((i for i,l in enumerate(lines) if l.startswith("## ") and section in l), None)
        if s is None: raise SystemExit("원고에 '%s' 절이 없다 — 매핑표 확인"%section)
        e=next((i for i in range(s+1,len(lines)) if lines[i].startswith("## ")), len(lines))
        lines=lines[s:e]
    # ★ 인용(>)·주석(<!-- -->)은 **원고의 메모**다 — 문서에 실릴 문장이 아니므로
    #   「원고에 있는데 문서에 없음」에서 뺀다. 안 그러면 회차마다 같은 줄이 노이즈로 뜬다
    #   (모집 계획에서 매 회차 2줄 — 2026-08-15 실측).
    # ★ 2026-11-08 — 원고의 절 머리(`## C. 붙임문서(과업지시서 1)`)는 원고의 차례이지 문서의 문장이 아니다.
    #   「원고에 있는데 문서에 없음」이 회차마다 1줄씩 떴다(어느 행사 과업). 메모와 같이 뺀다
    memo=[bool(re.match(r'^\s*(>|<!--|#{1,3}\s)', l)) for l in lines]
    md=[re.sub(r'^[#>\-*|\s]+','',l).strip() for l in lines]
    # ★ 원고의 마크다운 표식(**볼드**·`코드`·<br>)을 벗긴다 — 문서 쪽엔 없는 문자라
    #   남겨두면 그 자리에서 부분일치가 끊긴다 (실측 — 행 나눈 비목이 오탐)
    md=[re.sub(r'\*\*|`|<br\s*/?>', '', l) for l in md]
    mdset={norm(l) for l in md if len(norm(l))>=6}
    dl=doc_lines(hwpx_path)
    only_doc=[l for l in dl
              if len(norm(l))>=6 and not any(norm(l) in m or m in norm(l) for m in mdset)]
    # ★ 2026-11-09 — 「원고에 있는데 문서에 없음」이 산출물 넷 모두 0줄이었다(사용자가 지운 행·문구를 못 봤다).
    #   문서 쪽 **짧은 줄**(「,」「Ⅰ」「구분」, 기호만 있어 norm 하면 빈 문자열인 「·」)이 「원고 줄 안에 들어 있다」로
    #   잡혀 원고 줄을 모두 「문서에 있음」으로 만들었다 — 빈 문자열은 어느 문자열에나 들어 있다.
    #   이제 원고 줄은 ① 문서의 한 줄 안에 통째로 들어 있거나 ② 4자 넘는 문서 줄들이 그 글자의 80% 이상을 덮을 때만
    #   「문서에 있음」이다. 원고의 표 행은 칸 사이 `|` 를 빼고 잰다(문서에서는 칸이 따로 줄이 된다).
    docset=[d for d in {norm(l) for l in dl} if d]
    doc_long=[d for d in docset if len(d)>=4]
    def _present(n):
        if any(n in d for d in docset):
            return True
        cov=[False]*len(n)
        for d in doc_long:
            if len(d) > len(n):
                continue
            st=n.find(d)
            while st>=0:
                for k in range(st, st+len(d)):
                    cov[k]=True
                st=n.find(d, st+1)
        return sum(cov) >= 0.8*len(n)
    def _key(l):
        return norm(l.replace("|", " "))
    _exact=set(docset)
    def _row_present(l):
        # 원고 표 행 — 칸마다 잰다. 짧은 칸(3자 이하: 「구분」「대상」)은 문서에 **그 칸 그대로** 있어야 하고,
        #   긴 칸은 문서 줄 안에 있거나 덮이면 된다. 글자 수로 가중해 80% 이상이면 행이 있다
        cells=[norm(c) for c in l.split("|")]
        cells=[c for c in cells if c]
        if not cells:
            return True
        tot=sum(len(c) for c in cells)
        got=sum(len(c) for c in cells if (c in _exact) or (len(c) >= 4 and _present(c)))
        return got >= 0.8*tot
    only_md=[l for i,l in enumerate(md) if len(_key(l))>=10 and not memo[i]
             and not re.match(r'^[\s|:\-]+$', l)
             and not (_row_present(l) if "|" in l else _present(_key(l)))]
    print("★ 원고에 없는데 문서에 있음 %d줄"%len(only_doc))
    for l in only_doc: print("   + %s"%l[:88])
    print("· 원고에 있는데 문서에 없음 %d줄"%len(only_md))
    for l in only_md[:20]: print("   - %s"%l[:88])
    sym=symbol_only(md, dl)
    print("· 기호만 다름 %d줄 (차단 아님, 구분 기호가 원고와 다른 문서 줄)"%len(sym))
    for l in sym[:20]: print("   ~ %s"%l[:88])
    return only_doc, only_md


# ── ⓓ 공문 ↔ 붙임 예산표 (2026-11-09 신설) ─────────────────────────────────────
#   ★ 왜 — 공문 소요예산 표는 「전문가활용비·시제품 제작비」, 붙임 계획안 Ⅴ 예산표는 「멘토수당·시제품 재료비」였다
#     (사용자가 붙임만 한글에서 고쳤다). 금액은 같아 `sync`(값 대조)는 못 봤고, 원고 대조(ⓑ)는 원고와 다른
#     줄로만 띄워 「어느 문서끼리 다른가」가 안 보였다. 같은 금액 행의 비목·세목 이름을 두 문서 사이에서 맞댄다.
def _cell_text(tc):
    return re.sub(r'[\s　]+', ' ', "".join(txt(t) for t in tc.iter(Q("t")))).strip()


def budget_rows(p):
    """예산표 행 — [dict(비목, 세목, 금액, 내역)]. 머리행에 「세목」과 「금액」이 든 표만 본다."""
    NS = {"hp": HP}
    z = zipfile.ZipFile(p)
    rows = []
    for nm in sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)):
        sx = etree.fromstring(z.read(nm))
        for tb in sx.iter(Q("tbl")):
            trs = tb.findall("hp:tr", NS)
            if len(trs) < 2:
                continue

            def cells(tr):
                out = {}
                for tc in tr.findall("hp:tc", NS):
                    ad = tc.find("hp:cellAddr", NS)
                    if ad is not None:
                        out[int(ad.get("colAddr"))] = _cell_text(tc)
                return out
            hd = cells(trs[0])
            col = lambda w: next((c for c, t in sorted(hd.items()) if w in t.replace(" ", "")), None)
            c_se, c_amt, c_bi, c_calc = col("세목"), col("금액"), col("비목"), col("산출")
            if c_se is None or c_amt is None:
                continue
            last_bi = ""
            for tr in trs[1:]:
                d = cells(tr)
                if c_bi is not None and d.get(c_bi):
                    last_bi = d[c_bi]
                a = re.sub(r"[^\d]", "", d.get(c_amt, ""))
                lab = (d.get(c_se) or "") + (d.get(c_bi) or "")
                if not a or re.sub(r"\s", "", lab) in ("합계", "계", "소계", "총계"):
                    continue
                rows.append({"비목": last_bi, "세목": d.get(c_se, ""), "금액": int(a), "내역": d.get(c_calc, "")})
    return rows


def budget_compare(task, out=print):
    """공문 예산표 ↔ 붙임(붙임문서/) 예산표 — 같은 금액 행의 비목·세목 이름이 같은가. 다른 건수를 돌려준다."""
    tops = sorted(n for n in os.listdir(task) if n.startswith("공문 ") and n.lower().endswith(".hwpx"))
    ad = os.path.join(task, "붙임문서")
    atts = sorted(os.path.join(ad, n) for n in os.listdir(ad) if n.lower().endswith(".hwpx")) if os.path.isdir(ad) else []
    if not tops or not atts:
        out("예산표 대조 — 공문·붙임 중 하나가 없다 · 비교 0행 · 세목 다름 0건 · 비목 다름 0건")
        return 0
    g = budget_rows(os.path.join(task, tops[0]))
    if not g:
        out("예산표 대조 — 공문에 예산표(머리행 「세목」·「금액」)가 없다 · 비교 0행 · 세목 다름 0건 · 비목 다름 0건")
        return 0
    n_cmp = n_se = n_bi = 0
    k = lambda v: re.sub(r"[\s　·]", "", v or "")
    for a in atts:
        b = budget_rows(a)
        if not b:
            continue
        out("   공문 %d행 ↔ %s %d행" % (len(g), os.path.basename(a)[:40], len(b)))
        for r in g:
            m = [x for x in b if x["금액"] == r["금액"]]
            if len(m) != 1:
                continue
            m = m[0]
            n_cmp += 1
            if k(r["세목"]) != k(m["세목"]):
                n_se += 1
                out("   ✗ %s원 — 세목 공문 「%s」 · 붙임 「%s」" % (format(r["금액"], ","), r["세목"], m["세목"]))
            if r["비목"] and m["비목"] and k(r["비목"]) != k(m["비목"]):
                n_bi += 1
                out("   ✗ %s원 — 비목 공문 「%s」 · 붙임 「%s」" % (format(r["금액"], ","), r["비목"], m["비목"]))
    out("예산표 대조 — 비교 %d행 · 세목 다름 %d건 · 비목 다름 %d건%s" % (
        n_cmp, n_se, n_bi, "" if not (n_se or n_bi) else " — 어느 쪽이 맞는지 사용자에게 묻고 두 문서를 맞춘다"))
    return n_se + n_bi


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__.strip()); sys.exit(2)
    cmd = sys.argv[1]
    if cmd == "annex":
        n = check_annex(open(sys.argv[2], encoding="utf-8").read(), sys.argv[3])
        sys.exit(1 if n else 0)
    elif cmd == "weekday":
        bad = check_weekday(open(sys.argv[2], encoding="utf-8").read())
        sys.exit(1 if bad else 0)
    elif cmd == "compare":
        od, om = compare(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
        sys.exit(1 if od else 0)
    elif cmd == "uniq":
        for k, v in uniques(open(sys.argv[2], encoding="utf-8").read()).items():
            print("%-6s %d건  %s" % (k, len(v), v[:8]))
    elif cmd == "cite":                       # ⑤ⓒ 근거 대조 — 본체는 cite.py (2026-11-08)
        import cite
        sys.exit(cite.run(sys.argv[2]))
    elif cmd == "budget":                     # ⑤ⓓ 공문 ↔ 붙임 예산표 (2026-11-09)
        sys.exit(1 if budget_compare(sys.argv[2]) else 0)
    elif cmd == "brief":                      # ⑤ⓐ 공문 요지 점검 (3.2) — 본체는 study.gongmun_brief. 막지 않는다
        import study
        _b, w = study.gongmun_brief(open(sys.argv[2], encoding="utf-8").read())
        for x in w:
            print("   ⚠ %s" % x)
        print("공문 요지 — 알림 %d건%s (막지 않는다 · 걸린 자리는 원고와 함께 사용자에게 보인다)" % (len(w), "" if w else " ✅"))
        sys.exit(0)
    else:
        print("모르는 명령: %s — annex|weekday|compare|uniq|cite|budget|brief" % cmd); sys.exit(2)
