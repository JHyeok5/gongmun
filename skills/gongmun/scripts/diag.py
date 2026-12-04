# -*- coding: utf-8 -*-
"""진단 — 편집 전 원본을 계량한다 (③ §1).

`gongmun-3-inspect` 스킬 본문의 코드를 **그대로** 옮긴 것이다. 출력 문구를 바꾸지 않았다 —
`cli.py gate` 가 이 출력을 읽어 통과를 판정하기 때문이다 (개선안 §8-2).

    python3 "${SKILL_DIR}/scripts/diag.py" ./work/ | tee "<과업>/_작업/3-진단.txt"
"""

# diag.py — python3 diag.py ./work/   → 출력을 _작업/3-진단.txt 로 남긴다
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import atexit, os, shutil, sys, re
from collections import Counter
from lxml import etree
HP="http://www.hancom.co.kr/hwpml/2011/paragraph"; HH="http://www.hancom.co.kr/hwpml/2011/head"
Q=lambda t:"{%s}%s"%(HP,t); QH=lambda t:"{%s}%s"%(HH,t); NS={"hp":HP}
SPECIAL={"fwSpace":"　","nbSpace":" ","tab":"\t","lineBreak":"\n"}
def txt(t):                                   # ★ §0-1
    o=[t.text or ""]
    for c in t:
        o.append(SPECIAL.get(etree.QName(c).localname,"")); o.append(c.tail or "")
    return "".join(o)
B=sys.argv[1].rstrip("/")
if os.path.isfile(B):                         # ★ .hwpx 를 그대로 줘도 된다 — 임시로 풀어 잰다
    import tempfile, zipfile                  #   예전에는 lxml 스택만 뱉고 그게 배턴에 남았다
    _tmp=tempfile.mkdtemp(prefix="gongmun_diag_")
    with zipfile.ZipFile(B) as _z: _z.extractall(_tmp)
    atexit.register(shutil.rmtree, _tmp, True)
    B=_tmp
if not os.path.isfile(B+"/Contents/section0.xml"):
    print("❌ 진단 대상이 아니다: %r — unpack 디렉토리나 .hwpx 를 준다"%sys.argv[1]); sys.exit(2)
s=etree.parse(B+"/Contents/section0.xml").getroot()
h=etree.parse(B+"/Contents/header.xml").getroot()
CP={c.get("id"):c for c in h.iter(QH("charPr"))}; PP={p.get("id"):p for p in h.iter(QH("paraPr"))}
def cnt(it): return dict(Counter(it))
print("① lineWrap :", cnt(x.get("lineWrap")  for x in s.iter(Q("subList"))))
print("② vertAlign:", cnt(x.get("vertAlign") for x in s.iter(Q("subList"))))
print("③ 줄간격   :", cnt((x.get("type"),x.get("value")) for x in h.iter(QH("lineSpacing"))))
print("④ 문단정렬 :", cnt(x.get("horizontal") for x in h.iter(QH("align"))))
print("⑤ 자동번호 :", cnt(x.get("type") for x in h.iter(QH("heading"))))
print("⑥ 테두리   :", Counter((b.get("type"),b.get("width"))
      for bf in h.iter(QH("borderFill")) for b in bf if b.tag.endswith("Border")).most_common(8))
print("⑦ 셀여백   :", cnt((m.get("left"),m.get("top")) for m in s.iter(Q("cellMargin"))))
def leftv(pid):
    pp=PP.get(pid)
    if pp is None: return 0
    for m in pp.iter(QH("margin")):
        for c in m:
            if c.tag.endswith("left"): return int(c.get("value") or 0)
    return 0
MK=((r'^\d+\.\s','1.',1),(r'^[가-힣]\.\s','가.',2),(r'^\d+\)\s','1)',3),
    (r'^[-‣•◦]\s','-',4),(r'^※','※',0),(r'^[□▪]\s','□',1))
sp=Counter(); lf=Counter(); st=Counter(); lv=Counter(); deep=[0,0]
for p in [c for c in s if c.tag==Q("p")]:
    # ★ "표가 있으면 건너뛴다"가 아니라 "직속 텍스트가 없으면 건너뛴다".
    #   "표 + 직속 텍스트" 문단(공문 머리표 뒤 '1. 관련')의 텍스트는 살아남는다
    r=p.find("hp:run",NS); t=r.find("hp:t",NS) if r is not None else None
    if t is None: continue
    v=txt(t)
    if not v.strip(): continue
    pad=len(v)-len(v.lstrip())
    sp[pad]+=1; lf[leftv(p.get("paraPrIDRef"))]+=1; st[p.get("styleIDRef")]+=1
    for pat,nm,d in MK:
        if re.match(pat,v.strip()):
            c=CP.get(r.get("charPrIDRef"))
            lv[(nm,int(c.get("height"))//100 if c is not None else 0,pad)]+=1
            if d>=2: deep[0]+=1; deep[1]+= (1 if pad else 0)
            break
print("⑧ 선행공백 :", dict(sp), "\n⑨ paraPr left:", dict(lf), "\n⑩ styleIDRef:", dict(st.most_common(5)))
print("⑪ 마커(마커,pt,공백):", dict(sorted(lv.items())))
print("⑫ 위계방식 : 레벨2+ %d개 중 선행공백 %d개 → %s"%(deep[0],deep[1],
      "선행 공백(space)" if deep[1]>deep[0]*0.5 else "paraPr 여백/스타일(margin)"))
rh=Counter()
for tb in s.iter(Q("tbl")):
    for tr in tb.findall("hp:tr",NS):
        tcs=tr.findall("hp:tc",NS)
        n=max(len(tc.find("hp:subList",NS).findall("hp:p",NS)) for tc in tcs)
        rh[(n,int(tcs[0].find("hp:cellSz",NS).get("height")))]+=1
print("⑬ 행높이(줄수,높이):", dict(sorted(rh.items())[:12]))
print("⑭ 표 폭    :", cnt(t.find("hp:sz",NS).get("width") for t in s.iter(Q("tbl"))))
ts=list(s.iter(Q("t"))); kid=[t for t in ts if len(t)]
print("⑮ hp:t 자식:", len(kid),"/",len(ts),
      dict(Counter(etree.QName(c).localname for t in kid for c in t)))
x=etree.tostring(s,encoding="unicode")
print("⑯ 누름틀   :", len(re.findall(r'<\w+:fieldBegin\b',x)),"/",len(re.findall(r'<\w+:fieldEnd\b',x)))
print("⑰ 표 목록  :", [(t.get("rowCnt"),t.get("colCnt")) for t in s.iter(Q("tbl"))])

# ── ⑱⑲⑳ (2026-11-08 · F) — 복제원에서 딸려 오는 「같은 단계인데 다른 모양」을 편집 전에 본다 ─────────
#    기결재 과업지시서 복제원 — 같은 ❍ 문단인데 내어쓰기가 −3331·−3750·−8108·−10004 로 제각각이었고,
#    앞 빈칸·굵게·정렬도 섞였다. 편집 뒤에야 렌더로 보였다. 진단에서 목록으로 먼저 보인다.
def mg(pid):
    """(left, intent) — hp:switch 의 case → default → 직속 순."""
    pp = PP.get(pid)
    if pp is None: return (0, 0)
    m = None
    for sw in pp.iter(Q("switch")):
        for br in ("case", "default"):
            b = sw.find("hp:" + br, NS)
            if b is not None and b.find(QH("margin")) is not None:
                m = b.find(QH("margin")); break
        if m is not None: break
    if m is None: m = pp.find(QH("margin"))
    if m is None: return (0, 0)
    d = {c.tag.split("}")[-1]: int(c.get("value") or 0) for c in m}
    return (d.get("left", 0), d.get("intent", 0))
def alg(pid):
    pp = PP.get(pid); a = pp.find(QH("align")) if pp is not None else None
    return a.get("horizontal") if a is not None else "?"
HEADS = ((r'[-❍○◦●◎■◆◇•▫□▪]', '기호'), (r'\d+\.(?=[ 　])(?![ 　]*\d+\s*\.)', '1.'), (r'[가-힣]\.(?=[ 　])', '가.'),
         (r'\d+\)(?=[ 　])', '1)'), (r'\(\d+\)', '(1)'), (r'-(?=[ 　])', '-'), (r'※', '※'))
grp = {}
_TBLS = list(s.iter(Q("tbl")))                 # 목록이 요소를 붙잡아 둬야 id() 가 안 바뀐다(lxml 대리 객체)
_TBLI = {id(t): i for i, t in enumerate(_TBLS)}
def _show(mark):
    """사람이 읽을 글머리 — 기호 글꼴 영역(U+F000~F0FF)은 화면에 빈칸으로 찍힌다. ❍ 등으로 바꿔 보인다"""
    return "".join(("❍" if c == "\uf06d" else "U+%04X" % ord(c)) if "\uf000" <= c <= "\uf0ff" else c for c in mark)
for p in s.iter(Q("p")):
    _anc = [a for a in p.iterancestors() if a.tag in (Q("tbl"), Q("tc"))]
    in_tbl = bool(_anc)
    v = "".join(txt(t) for r in p.findall("hp:run", NS) for t in r.findall("hp:t", NS))
    if not v.strip(): continue
    lead = re.match(r'^[ 　]*', v).group(0)
    rest = v[len(lead):]
    for pat, nm in HEADS:
        m = re.match(pat, rest)
        if not m: continue
        mark = m.group(0) if nm == '기호' else nm
        r0 = next((r for r in p.findall("hp:run", NS) if r.find("hp:t", NS) is not None), None)
        c = CP.get(r0.get("charPrIDRef")) if r0 is not None else None
        # ★ 2026-11-09 — 표 안은 **같은 표·같은 열**끼리만 견준다. 표마다·열마다 모양이 다른 것은 정상이다
        _where = "본문"
        if in_tbl:
            _tc = next((a for a in _anc if a.tag == Q("tc")), None)
            _tb = next((a for a in _anc if a.tag == Q("tbl")), None)
            _ad = _tc.find("hp:cellAddr", NS) if _tc is not None else None
            _where = "표%s 열%s" % (_TBLI.get(id(_tb), "?"), _ad.get("colAddr") if _ad is not None else "?")
        key = (_where, _show(mark), len(lead))
        grp.setdefault(key, []).append((mg(p.get("paraPrIDRef"))[1], alg(p.get("paraPrIDRef")),
                                        c is not None and c.find(QH("bold")) is not None, rest[:24]))
        break
odd = 0
for key in sorted(grp, key=str):
    rows = grp[key]
    kinds = Counter((it, al, b) for it, al, b, _ in rows)
    if len(kinds) < 2: continue
    odd += 1
    top = kinds.most_common(1)[0][0]
    print("⑱ 같은 단계 다른 모양 — %s 「%s」 앞 빈칸 %d · %d문단 · 다수(내어쓰기 %d·%s·%s)" % (
        key[0], key[1], key[2], len(rows), top[0], top[1], "굵게" if top[2] else "보통"))
    diff = [x for x in rows if (x[0], x[1], x[2]) != top]
    for it, al, b, t in diff[:10]:
        print("     · 내어쓰기 %d · %s · %s — %s" % (it, al, "굵게" if b else "보통", t))
    if len(diff) > 10:
        print("     · … 외 %d문단" % (len(diff) - 10))
print("⑱ 같은 단계인데 내어쓰기·정렬·굵기가 갈린 묶음 %d (편집 뒤 E.align_hangs()·정렬 통일로 맞춘다)" % odd)
# ⑲ 빈 칸의 문단 모양 — 같은 열 다수와 정렬이 다르면 나중에 채운 글이 엉뚱하게 선다
n19 = 0
for ti, tb in enumerate(s.iter(Q("tbl"))):
    col = {}
    for tc in tb.iter(Q("tc")):
        if tc.getparent() is None or tc.getparent().getparent() is not tb: continue
        ad = tc.find("hp:cellAddr", NS); ci = ad.get("colAddr") if ad is not None else "?"
        ps = tc.findall("hp:subList/hp:p", NS)
        val = "".join(txt(t) for p in ps for t in p.iter(Q("t"))).strip()
        col.setdefault(ci, []).append((val, alg(ps[0].get("paraPrIDRef")) if ps else "?", tc))
    # ★ 2026-11-09 — 표지·머리표 같은 **장식 표**(3행 미만)는 뺀다. 열 다수 정렬이 뜻을 갖는 것은 자료 표다 —
    #   열에 채운 칸이 둘 이상이고 칸이 셋 이상인 열만, 그리고 머리행(0행)의 빈 칸은 재지 않는다(왼쪽 위 빈 머리칸은 흔하다)
    try:
        if int(tb.get("rowCnt") or 0) < 3: continue
    except ValueError:
        continue
    for ci, cells in col.items():
        full = Counter(a for v, a, _ in cells if v)
        if sum(full.values()) < 2 or len(cells) < 3: continue
        maj = full.most_common(1)[0][0]
        for v, a, tc in cells:
            ad = tc.find("hp:cellAddr", NS)
            if not v and a != maj and (ad is None or ad.get("rowAddr") != "0"):
                n19 += 1
                print("⑲ 빈 칸 정렬 — 표%d (%s,%s) %s · 같은 열 다수 %s" % (ti, ad.get("rowAddr"), ci, a, maj))
print("⑲ 빈 칸인데 같은 열과 정렬이 다른 칸 %d" % n19)
# ⑳ 결재·시행란 표 — 붙임 문서에 남으면 지운다(공문만 둔다)
#   ★ 2026-11-09 — **공문에는 있는 것이 정상**이다(머리표 8×8 을 잡았다). 공문이면 재지 않는다.
#     붙임에서도 결재 낱말이 **둘 이상** 함께 있어야 결재란으로 본다(「시행」 한 낱말은 본문에도 흔하다)
_all = "".join(txt(t) for t in s.iter(Q("t")))
_is_gm = os.path.basename(sys.argv[1]).startswith("공문") or bool("수신" in _all[:400] and re.search(r"제\s*목", _all[:800]))
if _is_gm:
    print("⑳ 결재·시행란 표 : 공문이라 재지 않는다 (공문에는 있는 것이 정상)")
else:
    appr = []
    _W = (r'결\s*재\s*권?\s*자|결\s*재\s*일', r'기\s*안\s*자', r'시\s*행\s*(일|자|번호)', r'협\s*조\s*자', r'검\s*토\s*자',
          r'접\s*수\s*(일|번호)', r'생산\s*등록\s*번호', r'공개\s*구분')
    for ti, tb in enumerate(s.iter(Q("tbl"))):
        v = "".join(txt(t) for t in tb.iter(Q("t")))
        hits = sum(1 for w in _W if re.search(w, v))
        if hits >= 2:
            appr.append("표%d(%sx%s · 결재 낱말 %d)" % (ti, tb.get("rowCnt"), tb.get("colCnt"), hits))
    print("⑳ 결재·시행란 표 :", appr if appr else "없음")
