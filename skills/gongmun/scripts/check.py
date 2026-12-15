# -*- coding: utf-8 -*-
"""서식 검사 — 편집 후 (③ §3). **번호와 심각도의 정본은 `filing.py` 의 `CHECKS` 표.**

★ 게이트가 차단하는 기호는 `filing.gate_3_검사` 가 정한다. 여기 목록을 손으로 옮겨 적지 않는다 —
  두 벌이 되면 산문 쪽이 먼저 낡는다 (도면 0 규약 1). 자기 테스트가 매번 둘을 맞대어 본다.

`gongmun-3-inspect` 스킬 본문의 코드를 **그대로** 옮긴 것이다. 출력 문구를 바꾸지 않았다 —
`cli.py gate` 가 이 출력을 읽어 통과를 판정하기 때문이다 (개선안 §8-2).

    python3 "${SKILL_DIR}/scripts/check.py" 결과.hwpx 원본.hwpx | tee "<과업>/_작업/3-검사.txt"
"""

import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import sys, os, zipfile, unicodedata, re, datetime
from collections import Counter
from lxml import etree
HP="http://www.hancom.co.kr/hwpml/2011/paragraph"; HH="http://www.hancom.co.kr/hwpml/2011/head"
Q=lambda t:"{%s}%s"%(HP,t); QH=lambda t:"{%s}%s"%(HH,t); NS={"hp":HP}
SPECIAL={"fwSpace":"　","nbSpace":" ","tab":"\t","lineBreak":"\n"}
def txt(t):
    o=[t.text or ""]
    for c in t:
        o.append(SPECIAL.get(etree.QName(c).localname,"")); o.append(c.tail or "")
    return "".join(o)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── `--list` — 검사 대장을 **코드가 뱉는다** (2026-08-16 회차 C) ──────────────
#    문서에 목록을 베껴 적을 이유를 없앤다. 도면 1 도 이 출력과 맞대어 본다.
if "--list" in sys.argv[1:] or (len(sys.argv) > 1 and sys.argv[1] in ("-l", "list")):
    import filing as _F
    _rows = _F.checks_table()
    _w = max(len(r["이름"]) for r in _rows)
    print("검사 대장 — `filing.CHECKS` 가 정본이다. 스킬 문서는 이 표를 가리킨다.\n")
    print("기호  %-*s  심각도  복귀        읽는 법" % (_w, "이름"))
    print("─" * (_w + 42))
    for r in _rows:
        print("%-3s  %-*s  %-6s  %-10s  %s"
              % (r["기호"], _w, r["이름"], r["심각도"], r["복귀"], r["읽는법"] or "—"))
    print("─" * (_w + 42))
    from collections import Counter as _C
    _c = _C(r["심각도"] for r in _rows)
    print("차단 %d · 경고 %d · 미구현 %d · 모두 %d"
          % (_c["차단"], _c["경고"], _c["미구현"], len(_rows)))
    print("\n게이트가 막는 것 — " + " ".join(c[0] for c in _F.BLOCKING))
    sys.exit(0)

if len(sys.argv) < 2:
    print(__doc__.strip()); sys.exit(2)
OUT=sys.argv[1]                      # 결과물
REF=sys.argv[2] if len(sys.argv)>2 else None   # 원본·복제군 (㉔·⑧ 대조용)
# ★ 3.2 — 서식 입히기(compose)로 지은 산출물인가. 그러면 REF 는 **서식원**(다른 문서)이다 — 글·구성·분량을 맞대지 않고
#   모양 유래(테두리·표 꼴)만 본다. 분량은 `_작업/1-기준본.md` 의 기준(기관 분포·기본 선)으로 잰다
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import compose as _CMP
    _COMP = _CMP.info(OUT) if len(sys.argv) > 1 else None
except Exception:
    _CMP, _COMP = None, None

# ㊴ 열리는가 · 변경추적이 남았는가 — **가장 먼저**. 여기서 걸리면 아래가 전부 무의미하다.
#    잠긴 문서는 zip 읽기에서 죽어 traceback 만 남았다. 이유를 말하고 멈춘다 (회차 A-4).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwpx as _E
# ── 문서 관행 (3.0) — 서식 관행 검사는 고정값이 아니라 **이 작업 폴더의 값**으로 판정한다 ──────────
#   `_설정.md` 「문서 관행」 절의 확정 항목만 막고(❌), 잠정·기본값은 알리기만 한다(⚠).
#   값이 「자유」인데 복제원에서 읽히면 그 모양을 잠정 근거로 삼아 알린다(막지 않는다) — 자기 결재본을 복제한
#   문서는 새 설정 없이도 막히지 않고, 복제원과 달라진 자리는 보인다.
#   ★ 알리는 줄은 수치로 끝내지 않는다 — 게이트가 줄 끝 수치를 막는 건수로 읽는다.
import practice as _PRA
import measure as _MEA
_PR = _PRA.for_file(OUT)
try:
    _MR = _MEA.doc(REF) if REF else {}
except Exception:
    _MR = {}
def _rule(key):
    v, lv = _PR.rule(key)
    if v == _PRA.FREE and _MR.get(key):
        return _MR[key], "복제원"
    return v, lv
def _blk(key):
    v, lv = _rule(key)
    return lv == "확정" and v != _PRA.FREE
def _mk(key):
    return "❌" if _blk(key) else "⚠"
def _tag(key):
    v, lv = _rule(key)
    if lv == "복제원":
        return "복제원이 「%s」다 · 알리기만" % v
    if lv == "확정":
        return "문서 관행 「%s」 확정" % key
    return "문서 관행 「%s」 %s · 알리기만" % (key, lv)
_ok, _why, _note, _dead = _E.qualify(OUT)
for _w in _why: print("㊴ ❌ 산출물 — %s"%_w)
_rwhy = []
if REF:
    _rok, _rwhy, _, _rdead = _E.qualify(REF)
    for _w in _rwhy: print("㊴ ❌ 복제원 — %s (이 문서는 복제원으로 쓰면 안 된다)"%_w)
    _ok = _ok and _rok
print("㊴ 복제원 자격 — 열림·변경추적 어긋남 %d건"%(len(_why)+len(_rwhy)))
# ★ 「못 읽는다」일 때만 멈춘다. 변경추적처럼 **읽히는** 결함은 나머지 검사를 다 돌리고 보고한다
if _dead:
    print("\n★ 산출물을 읽을 수 없어 나머지 검사를 돌리지 못했다."); sys.exit(1)

z=zipfile.ZipFile(OUT)
x=z.read("Contents/section0.xml").decode("utf-8")
s=etree.fromstring(x.encode()); h=etree.fromstring(z.read("Contents/header.xml"))

# ㊺ 지문 — 이 판이 무엇인지 한 줄로 남긴다 (2026-08-29 신설)
#
# ★ 왜 — 그날 공문이 rev6 에서 rev2 상태로 되돌아가 있었는데, 「언제 어느 판으로 바뀌었나」를
#   댈 근거가 없어 원인을 못 밝혔다. 검사를 돌릴 때마다 이 줄이 `3-검사.txt` 에 쌓이면
#   다음에 어긋났을 때 어느 회차 산출물로 돌아갔는지 바로 판별된다.
#
# ★ 계통 판별 — 한글이 저장한 파일은 `Preview/` 를 넣고 BinData 를 재번호매김한다.
#   복제원부터 스크립트로만 만든 파일에는 Preview 가 아예 없다.
#   ★★ 「이 파일을 누가 만들었나」가 아니라 **「계통에 한글 저장이 한 번이라도 있었나」**다 —
#      `pack.repack` 은 원본의 엔트리 구성을 물려주므로 한글 저장본을 다시 repack 해도
#      Preview 는 남는다 (2026-08-29 실측). 그래도 그날 되돌아간 파일이 Preview 없음이었고
#      그 앞뒤 판은 있음이었기에, 어느 계통에서 온 것인지 이 한 줄로 갈렸다.
import hashlib as _hl
_names=z.namelist()
_prev=[n for n in _names if n.startswith("Preview/")]
_sha=_hl.sha256(open(OUT,"rb").read()).hexdigest()[:16]
print("㊺ 지문 — sha %s · %s bytes · zip 엔트리 %d · 계통 %s"
      %(_sha, "{:,}".format(os.path.getsize(OUT)), len(_names),
        "한글 저장 계통(Preview 있음)" if _prev else "스크립트 전용 계통(Preview 없음)"))

# ⑭ 누름틀 짝 — 가장 먼저. 여기서 걸리면 파일이 열리지 않는다
#    ★ 여는 태그만 센다 — </hp:fieldBegin> 를 함께 세면 정상 문서가 불일치로 잡힌다
#    ★ name="본문" 은 제외한다 — 한글이 fieldEnd 없이 저장하는 형태다 (아래 ★)
at=lambda t: dict(re.findall(r'([\w:]+)="([^"]*)"', t))
bg=[at(m.group(0)) for m in re.finditer(r'<\w+:fieldBegin\b[^>]*?>', x)]
nm={a.get("id"):a.get("name","") for a in bg}
fb=[a for a in bg if a.get("name","")!="본문"]
fe=[a for a in (at(m.group(0)) for m in re.finditer(r'<\w+:fieldEnd\b[^>]*?>', x))
    if nm.get(a.get("beginIDRef"),"")!="본문"]
if len(fb)!=len(fe):
    print("⑭ ❌ 누름틀 짝 불일치 begin=%d end=%d — 한글이 열지 못한다 (④ R11)"%(len(fb),len(fe)))

# ⑮ 미리보기 불일치 — Preview 자체는 정상이다. 본문과 어긋난 것만 잡는다 (④ R13)
def nrm(t): return re.sub(r'[\s　<>]+','',t)
if "Preview/PrvText.txt" in z.namelist():
    pv=nrm(z.read("Preview/PrvText.txt").decode("utf-8",errors="replace"))[:40]
    bd=nrm("".join(txt(y) for y in s.iter(Q("t"))))[:200]
    if pv and pv not in bd:
        print("⑮ ❌ Preview 불일치 — 탐색기·미리보기에 다른 문서가 보인다\n     Prv : %s\n     본문: %s"%(pv,bd[:40]))
# ⑮-2 미리보기 그림 — 복제원의 그림이 그대로면 탐색기·한글 미리보기에 옛 결재본이 보인다 (3.2).
#   빌드는 흰 그림으로 바꾼다(pack.blank_png). 본문이 바뀌었는데 그림이 복제원과 같으면 알린다
if REF and os.path.isfile(REF) and "Preview/PrvImage.png" in z.namelist():
    try:
        _rz=zipfile.ZipFile(REF)
        if ("Preview/PrvImage.png" in _rz.namelist() and _rz.read("Preview/PrvImage.png")==z.read("Preview/PrvImage.png")
                and _rz.read("Contents/section0.xml")!=z.read("Contents/section0.xml")):
            print("⑮ ⚠ 미리보기 그림이 복제원 것 그대로 — 탐색기·한글 미리보기에 옛 결재본이 보인다. build 로 다시 짓는다(흰 그림으로 바뀐다)")
    except Exception:
        pass

# ① 표 무결성 — REF(복제원)가 있으면 같은 결함이 원본에도 있는지 대조한다.
#   기결재 복제원의 머리표가 폭합 불일치를 품은 채 저장되는 일이 실제로 있다 (모집 계획 실측).
#   원본과 똑같으면 문서 탓이 아니다 — ⚠ 원본 유래로 강등한다
def _tbl_issues(root_el):
    out=[]
    for tb in root_el.iter(Q("tbl")):
        cc=int(tb.get("colCnt")); rc=int(tb.get("rowCnt"))
        W=int(tb.find("hp:sz",NS).get("width")); rs=tb.findall("hp:tr",NS); m=[]
        if len(rs)!=rc: m.append("행수≠rowCnt")
        for ri,tr in enumerate(rs):
            tcs=tr.findall("hp:tc",NS)
            occ=sum(int(tc.find("hp:cellSpan",NS).get("colSpan")) for tc in tcs)
            if occ>cc: m.append("r%d colSpan합>colCnt"%ri)
            for tc in tcs:
                if ri+int(tc.find("hp:cellSpan",NS).get("rowSpan"))>rc:
                    m.append("r%d rowSpan 범위초과"%ri)      # ← 강제 종료 원인
            ws=sum(int(tc.find("hp:cellSz",NS).get("width")) for tc in tcs)
            if occ==cc and ws!=W: m.append("r%d 폭합≠표폭(원본 대조 필요)"%ri)
        out.append(sorted(set(m)))
    return out
_iss=_tbl_issues(s); _ref_s=None
if REF:
    try: _ref_s=etree.fromstring(zipfile.ZipFile(REF).read("Contents/section0.xml"))
    except Exception: _ref_s=None
_ref_iss=_tbl_issues(_ref_s) if _ref_s is not None else None
for ti,m in enumerate(_iss):
    if not m: continue
    if _ref_iss is not None and ti<len(_ref_iss) and m==_ref_iss[ti]:
        print("① T%-2d ⚠ %s — 복제원도 동일 (원본 유래)"%(ti,"; ".join(m[:4])))
    else:
        print("① T%-2d ❌ %s"%(ti,"; ".join(m[:4])))

# ⑨ SQUEEZE 압축 초과 (ref-spec §4)
CP={c.get("id"):c for c in h.iter(QH("charPr"))}
def ems(t): return sum(0.25 if c=="\u3000" else 1.0 if unicodedata.east_asian_width(c) in ("W","F") else 0.5 for c in t)   # ★ 3.2 — 고정폭 빈칸 0.25(실측)
err=warn=0
for tc in s.iter(Q("tc")):
    sub=tc.find("hp:subList",NS)
    if sub.get("lineWrap")!="SQUEEZE": continue
    mg=tc.find("hp:cellMargin",NS)
    avail=int(tc.find("hp:cellSz",NS).get("width"))-int(mg.get("left"))-int(mg.get("right"))
    for p in sub.findall("hp:p",NS):
        run=p.find("hp:run",NS)
        v="".join(txt(y) for y in p.iter(Q("t")))
        if run is None or "Clickhere" in v or not v.strip(): continue
        c=CP.get(run.get("charPrIDRef"))
        if c is None: continue
        ra=c.find(QH("ratio")); sp=c.find(QH("spacing"))
        w=int(c.get("height"))*(int(ra.get("hangul"))/100 if ra is not None else 1) \
          *(1+(int(sp.get("hangul"))/100 if sp is not None else 0))
        r=ems(v)*w/avail
        if   r>1.4: err+=1;  print("⑨ ❌ %.2f배 겹침위험 %r"%(r,v[:46]))
        elif r>1.0: warn+=1
print("⑨ 겹침위험 %d · 압축 %d"%(err,warn))

# ⑩ 표 열 정렬 — 머리행 텍스트로 열을 찾는다 (colCnt 로 표를 고르면 머리표까지 걸린다, gongmun-ref-pack §3-2)
PP={p.get("id"):p for p in h.iter(QH("paraPr"))}
def align_of(tc):
    p=tc.find("hp:subList",NS).find("hp:p",NS)
    pp=PP.get(p.get("paraPrIDRef")) if p is not None else None
    a=pp.find(QH("align")) if pp is not None else None
    return a.get("horizontal") if a is not None else None
#    ★ 실측 2026-08-16 (레퍼런스 1,358개 표 12,824개) — **부분 일치는 오탐이다.**
#      「내용」으로 부분 일치를 걸면 「세부내용」(CENTER 96%)·「지원내용」(CENTER 100%)까지 잡힌다.
#      머리행 이름을 **정확히** 맞춘다. 실측 우세 정렬:
#        RIGHT   금액 75% · 금액(원) 75% · 예산금액(원) 84% · 집행금액 100% · 가입금액 100%
#                (「예산액(원)」·「단가」는 CENTER 100% 라 뺀다)
#        JUSTIFY 산출내역 58% · 내용 62% · 주요내용 65% · 주요훈련내용 100% · 주요운영내용 100% · 산출내용 75%
#        그 밖은 CENTER 관행이지만 **강제하지 않는다** — 문서마다 갈린다
MONEY_HEAD=("금액","금액(원)","금액(단위:원)","예산금액(원)","집행금액","집행금액(원)",
            "가입금액","집행액","소요액")
TEXT_HEAD=("산출내역","산출내용","내용","주요내용","주요훈련내용","주요운영내용")
def _norm_head(t):
    return re.sub(r'[\s　]+','',t)
#    ★ 열은 색인이 아니라 colAddr 로 찾는다 — 합계 행처럼 셀이 합쳐진 행에서 색인으로
#      세면 옆 열(금액)을 그 열로 착각한다. 기결재 복제원도 걸리는 오탐이었다 (실측)
_n10a=0; _w10a=0
_AL10={"오른쪽":"RIGHT","가운데":"CENTER","양쪽":"JUSTIFY","왼쪽":"LEFT"}
for ti,tb in enumerate(s.iter(Q("tbl"))):
    trs=tb.findall("hp:tr",NS)
    if not trs: continue
    for hc in trs[0].findall("hp:tc",NS):
        hd=_norm_head("".join(txt(y) for y in hc.iter(Q("t"))))
        _k10 = "금액 열 정렬" if hd in MONEY_HEAD else ("내용 열 정렬" if hd in TEXT_HEAD else None)
        want = _AL10.get(_rule(_k10)[0]) if _k10 else None      # 3.0 — 문서 관행 값 (2.x: 금액 RIGHT · 내용 JUSTIFY 고정)
        if want is None: continue
        ca=int(hc.find("hp:cellAddr",NS).get("colAddr"))
        _cells=[]
        for tr in trs[1:]:
            tc=next((c for c in tr.findall("hp:tc",NS)
                     if int(c.find("hp:cellAddr",NS).get("colAddr"))==ca), None)
            if tc is None: continue                      # 합쳐져서 그 열 셀이 없는 행
            v="".join(txt(y) for y in tc.iter(Q("t"))).strip()
            if not v: continue
            try:
                _cw=int(tc.find("hp:cellSz",NS).get("width"))
            except (AttributeError, TypeError, ValueError):
                _cw=0
            _cells.append((tc, v, align_of(tc), (len(v)*1000.0/_cw) if _cw else 0))   # 10pt 글자 ≈ 1000 HU — 줄 수 어림
        _bad=[c for c in _cells if c[2]!=want]
        if not _bad: continue
        # ★ 2026-11-08 — 좁은 서술 칸의 양쪽 정렬은 어절이 안 들어갈 때 앞줄 빈칸을 크게 벌린다
        #   (어느 행사 과업 과업일정 「주요내용」·예산 「산출 내역」). 사용자가 왼쪽 정렬을 지시했다.
        # ★ 2026-11-09 — **열 단위로** 판정한다. 칸 단위로 「여러 줄 칸만 허용」하니 같은 열의 한 줄 칸이 막혀
        #   「한 열 한 정렬」(⑩-2)과 부딪혔다. 서술 열(JUSTIFY 기대)이 **열 전체 LEFT** 이고
        #   (표 폭의 40% 이하 열이거나 여러 줄로 넘어가는 칸이 하나라도 있으면) 그 열을 통째로 허용한다.
        #   한 줄 칸은 양쪽 정렬이나 왼쪽 정렬이나 똑같이 보인다 — 열을 하나로 맞추는 것이 중요하다
        if want=="JUSTIFY":
            try:
                _tw=int(tb.find("hp:sz",NS).get("width")); _hw=int(hc.find("hp:cellSz",NS).get("width"))
            except (AttributeError, TypeError, ValueError):
                _tw=_hw=0
            _narrow=bool(_tw) and _hw<=0.4*_tw
            _multi=sum(1 for c in _cells if c[3]>=1.6)
            if all(c[2]=="LEFT" for c in _cells) and (_narrow or _multi):
                print("⑩ ⚠ T%d 열 '%s' 열 전체 LEFT 허용 — %s (양쪽 정렬이면 빈칸이 벌어진다) · %d칸"
                      %(ti,hd[:8],("좁은 열 %d%%"%(100*_hw//_tw)) if _narrow else "여러 줄 칸 %d"%_multi,len(_cells)))
                continue
        for tc,v,got,_ln in _bad:
            _hint=""
            if want=="JUSTIFY" and got=="LEFT":
                _hint=" · 왼쪽 정렬을 쓰려면 **열 전체**를 LEFT 로 맞춘다(여러 줄 칸이 있거나 좁은 열이면 허용)"
            if _blk(_k10):
                _n10a+=1
                print("⑩ ❌ T%d 열 '%s' → %s이어야 하는데 %s — %r%s (문서 관행 확정)"%(ti,hd[:8],want,got,v[:20],_hint))
            else:
                _w10a+=1
                if _w10a<=5: print("⑩ ⚠ T%d 열 '%s' → %s인데 %s — %r (%s)"%(ti,hd[:8],want,got,v[:20],_tag(_k10)))
print("⑩ 머리행 정렬 어긋남 %d건"%_n10a)

# ⑩-2 열 안 정렬·들여쓰기 통일 — **한 열에 2종이면 줄이 어긋난다**
#      2026-08-17 실사고 — 예산표를 복제원으로 신설 표를 만들자
#      ⑴ 원래 금액 열(RIGHT)이 열 확장으로 마지막 열에 밀려 「비고」가 우측정렬되고
#      ⑵ 복제원 **첫 본문행에만** 걸린 행잉 인덴트(intent 1600)가 따라와
#         첫 행만 들여쓰기돼 행마다 시작점이 달랐다. 검사 ⑩ 은 머리행 이름으로만
#         보니 둘 다 못 잡았다 — 이름과 무관하게 **열 안 통일**을 본다.
#      ★ 2026-08-21 — **복제원 대조를 붙인다** (⑩-3·㉗·㉘ 과 같은 규칙).
#        회의록·양식처럼 한 열에 **머리 셀(CENTER)과 자유 서술(JUSTIFY)이 함께 오는 서식 표**는
#        복제원부터 여러 종이라 어떻게 편집해도 통과할 수 없었다 — 고칠 길이 없는 차단은
#        검사가 아니라 벽이다 (③ §3-0 「빠져나갈 길을 함께 준다」). 원본 유래는 ⚠ 로 낮춘다.
def _pinfo_in(pid, pmap):
    pp=pmap.get(pid)
    if pp is None: return None
    a=pp.find(QH("align")); al=a.get("horizontal") if a is not None else "?"
    for m in pp.iter(QH("margin")):
        d={etree.QName(c).localname:int(c.get("value") or 0) for c in m}
        return (al, d.get("intent",0))
    return (al,0)
def _pinfo(pid): return _pinfo_in(pid, PP)
def _colkinds(_sec, pmap):
    """표마다 {열: {(정렬, 들여쓰기), …}} — 인덱스는 표 순서 그대로 (건너뛴 표는 None)"""
    out=[]
    for tb in _sec.iter(Q("tbl")):
        trs=tb.findall("hp:tr",NS)
        if len(trs)<3: out.append(None); continue
        cc=int(tb.get("colCnt") or 1); cols={}
        for tr in trs[1:]:
            for tc in tr.findall("hp:tc",NS):
                ca=int(tc.find("hp:cellAddr",NS).get("colAddr"))
                sp=int(tc.find("hp:cellSpan",NS).get("colSpan"))
                if ca==0 and sp>=cc: continue                 # 밴드행
                for pp_ in tc.find("hp:subList",NS).findall("hp:p",NS):
                    if not "".join(txt(y) for y in pp_.iter(Q("t"))).strip(): continue
                    k=_pinfo_in(pp_.get("paraPrIDRef"), pmap)
                    if k: cols.setdefault(ca,set()).add(k)
        out.append(cols)
    return out
_c10=_colkinds(s, PP)
_r10=None
if REF and _ref_s is not None:
    try:
        _r10=_colkinds(_ref_s, {x.get("id"):x for x in
              etree.fromstring(zipfile.ZipFile(REF).read("Contents/header.xml")).iter(QH("paraPr"))})
    except Exception:
        _r10=None
_n10b=0
for ti,cols in enumerate(_c10):
    if not cols: continue
    for ca,v in sorted(cols.items()):
        if len(v)<=1: continue
        _same=bool(_r10 and ti<len(_r10) and _r10[ti] and len(_r10[ti].get(ca,()))>1)
        if not _same: _n10b+=1
        print("⑩ %s T%d c%d 열 안에 정렬·들여쓰기 %d종 %s — 한 열은 하나여야 한다%s"
              %("⚠" if _same else "❌",ti,ca,len(v),sorted(v),
                " · 복제원도 동일 (원본 유래)" if _same else ""))
print("⑩ 열 안 정렬 불일치 %d건"%_n10b)

# ⑩-3 표 바깥 세로선 좌우 비대칭 — 병합 뒤에 흔하다
#      가로 병합을 하면 남는 셀이 「가운데 열」 역할이라 **오른쪽 세로선이 표 바깥에** 남는다.
#      3선표라고 세로선이 없는 것이 아니다 — 실측 복제원은 안쪽 SOLID 0.15, 바깥만 NONE 이다.
#      좌우가 **둘 다 있거나 둘 다 없으면** 정상(격자표/3선표). **한쪽만 있으면** 결함이다.
BFI={b.get("id"):b for b in h.iter(QH("borderFill"))}
def _edge(bid,name):
    b=BFI.get(bid)
    if b is None: return None
    e=b.find(QH(name)); return (e.get("type") or "?") if e is not None else None
# ★ 복제원 대조로 강등한다 (_개선 #195) — 장 헤더바(왼쪽 SOLID·오른쪽 NONE)는 기관 붙임문서의
#   **설계**다. 복제원에 이미 있던 자리는 이번 편집이 만든 결함이 아니므로 ⚠ 로 내린다.
#   ① 이 하는 것과 같은 방식이다. 그 전에는 결재본마다 4~51건씩 ❌ 로 잡혀 게이트가 막혔고,
#   사람이 매번 복제원을 손으로 재서 「원본 유래」라고 판정해 배턴에 적어야 했다 (8/18·8/19 실측).
def _asym(sec_el, bfi):
    """(표, 행) → (왼쪽, 오른쪽). 바깥 세로선이 한쪽만 NONE 인 자리."""
    def edge(bid, name):
        b = bfi.get(bid)
        if b is None: return None
        e = b.find(QH(name)); return (e.get("type") or "?") if e is not None else None
    out = {}
    if sec_el is None: return out
    for ti, tb in enumerate(sec_el.iter(Q("tbl"))):
        for ri, tr in enumerate(tb.findall("hp:tr", NS)):
            tcs = tr.findall("hp:tc", NS)
            if not tcs: continue
            L = edge(tcs[0].get("borderFillIDRef"), "leftBorder")
            R = edge(tcs[-1].get("borderFillIDRef"), "rightBorder")
            if L is None or R is None: continue
            if (L == "NONE") != (R == "NONE"):
                # ★ bfid 쌍을 함께 담는다 — 인덱스가 밀려도 「어느 표에서 온 모양인가」를 잡는다
                out[(ti, ri)] = (L, R, tcs[0].get("borderFillIDRef"), tcs[-1].get("borderFillIDRef"))
    return out

_a10 = _asym(s, BFI)
_ref_a10 = {}
if REF and _ref_s is not None:
    try:
        _ref_h = etree.fromstring(zipfile.ZipFile(REF).read("Contents/header.xml"))
        _ref_a10 = _asym(_ref_s, {b.get("id"): b for b in _ref_h.iter(QH("borderFill"))})
    except Exception:
        _ref_a10 = {}
# ★★ 2026-08-24 — **복제해서 만든 표**를 오탐하던 것을 고쳤다.
#   그 전까지 같은 `(표, 행)` 인덱스만 복제원과 맞댔다. 원본 표를 `clone_para` 로 복제해
#   새 표를 넣으면 뒤 인덱스가 밀려 대응이 끊기고, 복제원에 짝이 없으니 ❌ 가 됐다.
#   실측(어느 계획(안) 붙임) — 「복제원 유래 5건 제외 · 6건」이고 남은 6건 전부
#   원본 T1·T2 를 복제한 장 헤더바(T3·T5·T7·T9·T11·T13)였다. `borderFillIDRef` 가
#   원본과 같아 **화면에서 원본과 똑같이 보인다.** 고치면 오히려 계보에서 벗어난다(④ R8).
#   이제 인덱스가 아니라 **테두리 모양 + bfid 쌍**으로 유래를 판정한다.
_ref_shapes = {v for v in _ref_a10.values()}
_n10c = 0; _n10ref = 0; _n10clone = 0
for (ti, ri), v in sorted(_a10.items()):
    L, R = v[0], v[1]
    if (ti, ri) in _ref_a10:
        _n10ref += 1
        print("⑩ T%d r%d ⚠ 바깥 세로선 비대칭 왼쪽=%s 오른쪽=%s — 복제원도 동일 (원본 유래)"%(ti,ri,L,R))
    elif v in _ref_shapes:
        _n10clone += 1
        print("⑩ T%d r%d ⚠ 바깥 세로선 비대칭 왼쪽=%s 오른쪽=%s"
              " — 복제원의 다른 표와 **같은 borderFill**이다 (복제 유래 · 화면은 원본과 같다)"%(ti,ri,L,R))
    else:
        _n10c += 1
        print("⑩ ❌ T%d r%d 바깥 세로선 비대칭 왼쪽=%s 오른쪽=%s"
              " — 가로 병합 뒤 borderFill 을 안 섞었는지 본다 (E.merge_cells)"%(ti,ri,L,R))
_skip = []
if _n10ref:   _skip.append("원본 유래 %d건" % _n10ref)
if _n10clone: _skip.append("복제 유래 %d건" % _n10clone)
print("⑩ 바깥 세로선 비대칭(복제원 대조·참고)%s %d건"
      % ((" — %s 제외 ·" % " · ".join(_skip)) if _skip else "", _n10c))

# ⑩-4 표 정합성 — 「한글에서 직접 고칠 때 먹히는가」 (2026-09-19 신설)
#   ★★ 왜 ⑩-3 만으로는 못 잡았나 — ⑩-3 은 **복제원을 기준선으로** 삼는다(④ R8).
#     복제원 자체가 어긋나 있으면 그 어긋남이 「원본 유래」로 강등돼 0건이 된다.
#     실측 2026-09-19 — 같은 문서를 복제원 없이 재면 82건 ❌, 복제원과 대조하면
#     「원본 유래 24 · 복제 유래 18 제외 · 0건」. 차단 검사가 스스로 꺼졌다.
#   ★ 그래서 여기는 **복제원을 보지 않는다.** 규격도 강제하지 않는다.
#     보는 것은 셋뿐 — 이웃 셀이 맞닿은 변을 같게 보는가(경계), 행의 바깥 좌우가
#     같은 유형인가(대칭), 같은 역할의 셀이 같은 좌우 정의를 쓰는가(역할).
#   ★ 어긋나면 사용자가 한글에서 테두리를 바꿔도 이웃 셀이 계속 그린다 —
#     「수정이 반영되지 않는다」의 정체다. 교정은 hwpx.autofix_table_borders() 가 한다.
def _tc_side(bid, side):
    b = BFI.get(bid)
    if b is None: return None
    x = b.find(QH(side))
    return tuple(sorted(x.attrib.items())) if x is not None else None

_seam = _asym = _mixed = 0; _badtbl = []
for _ti, _tb in enumerate(s.iter(Q("tbl"))):
    _trs2 = _tb.findall("hp:tr", NS)
    if _ti == 0 or len(_trs2) < 2 or int(_tb.get("colCnt") or 1) < 2: continue
    # ★ 세로합침 표는 건너뛴다 — 아래 행의 colAddr 가 0부터 시작하지 않아 거짓 비대칭이 잡힌다
    if any(int(_s.get("rowSpan") or 1) > 1 for _s in _tb.iter(Q("cellSpan"))): continue
    _ncol = int(_tb.get("colCnt")); _role = {}; _s0 = _a0 = 0
    for _ri, _tr in enumerate(_trs2):
        _cs = sorted(_tr.findall("hp:tc", NS),
                     key=lambda c: int(c.find("hp:cellAddr", NS).get("colAddr")))
        if len(_cs) < 2: continue
        for _tc in _cs:
            _a = int(_tc.find("hp:cellAddr", NS).get("colAddr"))
            _n = int(_tc.find("hp:cellSpan", NS).get("colSpan"))
            _bid = _tc.get("borderFillIDRef")
            _cr = ("단독" if (_a == 0 and _a + _n == _ncol) else
                   "첫열" if _a == 0 else "끝열" if _a + _n == _ncol else "가운데")
            _rr = "머리" if _ri == 0 else ("끝행" if _ri == len(_trs2) - 1 else "중간")
            _role.setdefault((_rr, _cr), set()).add(
                (_tc_side(_bid, "leftBorder"), _tc_side(_bid, "rightBorder")))
        for _i in range(len(_cs) - 1):
            if _tc_side(_cs[_i].get("borderFillIDRef"), "rightBorder") != \
               _tc_side(_cs[_i + 1].get("borderFillIDRef"), "leftBorder"): _s0 += 1
        _L = dict(_tc_side(_cs[0].get("borderFillIDRef"), "leftBorder") or ()).get("type")
        _R = dict(_tc_side(_cs[-1].get("borderFillIDRef"), "rightBorder") or ()).get("type")
        if (_L == "NONE") != (_R == "NONE"): _a0 += 1
    _m0 = sum(1 for _v in _role.values() if len(_v) > 1)
    _seam += _s0; _asym += _a0; _mixed += _m0
    if _s0 or _a0 or _m0: _badtbl.append((_ti, _s0, _a0, _m0))
for _ti, _s0, _a0, _m0 in _badtbl[:6]:
    print("⑩ ❌ T%d 표 정합성 — 경계 어긋남 %d · 좌우 비대칭 %d · 역할 혼재 %d"
          % (_ti, _s0, _a0, _m0))
if _badtbl:
    print("      한글에서 테두리를 고쳐도 이웃 셀이 계속 그린다 — E.autofix_table_borders() 로 교정")
print("⑩ 표 정합성 어긋난 표 %d개" % len(_badtbl))

# ㊸ 제목 칸이 복제원 그대로 ─────────────────────────────────────────────────
#   ★★ 2026-08-24 신설. 이 검사가 없어서 「5. 모집 계획(안)」의 `edit_공문` 이
#   **머리표 제목 셀과 본문 문단을 아예 건드리지 않고 여섯 회차를 통과했다.**
#   복제원 제목이 우리 제목과 **글자까지 같아서** 맞는 값이 우연히 들어 있었고,
#   ③ 검사도 ⑤ⓑ 대조도 「틀린 값」이 아니라 「아무 값도 안 넣은 것」은 못 잡았다.
#   흔적이 없으니 사업명·연도·회차가 바뀌는 날 여러 문서에서 한꺼번에 터진다.
#   제목은 **반드시 바뀌는 자리**다. 복제원과 같으면 그것만으로 의심할 근거가 된다.
def _headline(sec_el):
    """머리표에서 「제목」 라벨 칸 오른쪽의 제목 문자열. 못 찾으면 None."""
    if sec_el is None: return None
    for tb in list(sec_el.iter(Q("tbl")))[:2]:          # 머리표는 앞 두 표 안에 있다
        for tr in tb.findall("hp:tr", NS):
            tcs = tr.findall("hp:tc", NS)
            cells = []
            for tc in tcs:
                ca = tc.find("hp:cellAddr", NS)
                body = "".join(txt(t) for t in tc.iter(Q("t"))).strip()
                cells.append((int(ca.get("colAddr")) if ca is not None else 0, body))
            for i, (col, body) in enumerate(cells):
                if body.replace(" ", "").replace("　", "") == "제목":
                    later = [b for c, b in cells[i + 1:] if b]
                    if later: return later[0]
    return None
_h_out = _headline(s)
_h_ref = _headline(_ref_s) if (REF and _ref_s is not None) else None
#   ★ 2026-11-08 — 복제원이 **사용자 손질본**이면(제목까지 사용자가 고친 최종본) 같은 것이 정상이다.
#     이름에 「손질본」이 있거나 같은 과업 `_작업/` 안의 이전 산출물이면 이 검사를 건너뛴다 (_개선 08-30·10-12)
_self_clone = bool(REF) and ("손질본" in os.path.basename(REF) or
                             (os.sep + "_작업" + os.sep) in os.path.abspath(REF) and
                             os.path.abspath(REF).split(os.sep + "_작업" + os.sep)[0] ==
                             os.path.dirname(os.path.abspath(OUT)).split(os.sep + "붙임문서")[0].split(os.sep + "제출[")[0])
if _self_clone and _h_out and _h_ref and _h_out == _h_ref:
    print("㊸ 제목 칸 — 복제원이 사용자 손질본(같은 과업)이라 같은 것이 정상 (검사 건너뜀)")
    _h_ref = None
if _h_out and _h_ref and _h_out == _h_ref:
    print("㊸ ❌ 제목 칸이 복제원과 글자까지 같다 — 「%s」" % _h_out[:70])
    print("     편집 스크립트가 제목 셀을 **명시로 쓰고 있는지** 본다."
          " 복제원 값이 우연히 맞아 통과한 자리일 수 있다 (2026-08-24 실측: 여섯 회차 통과).")
elif _h_out:
    print("㊸ 제목 칸 — 「%s」%s" % (_h_out[:60], " (복제원과 다르다)" if _h_ref else ""))
else:
    print("㊸ 제목 칸을 못 찾았다 — 머리표에 「제목」 라벨이 없는 양식이다 (검사 건너뜀)")
# ★ 2026-09-24 게이트 누락 수정. 위 줄들은 끝에 건수가 없어 「끝수」 판정이 0 으로 읽었고,
#   ㊸ 은 차단으로 등록돼 있는데도 경고로만 새어 나갔다. 요약 줄을 따로 찍어 끝수 계약을 지킨다.
if _h_out:
    print("㊸ 제목 칸이 복제원 그대로 %d건" % (1 if (_h_ref and _h_out == _h_ref) else 0))

# ★ ⑪·㊹ 는 **우리가 기안하는 문서**에만 건다 (2026-08-29).
#   기결재본은 전자결재를 거쳐 내려받은 것이라 결재란·생산등록번호 표와 그 그림이 **있는 것이 정상**이다.
#   전수 실측 — 공문 98건에 돌렸더니 ⑪ 이 28건 걸렸는데 그중 21건이 기결재본이었다.
#   폴더 라벨 `N. 문서명[사업명 기결재]` 로 가른다. 라벨이 없으면(레퍼런스·낱파일) 검사한다.
#   ★★ 「수신」도 뺀다 — 다른 기관이 시행해 우리에게 보낸 공문이다. 그쪽 결재란이 찍혀
#      있는 것이 당연하고, 우리가 지울 문서가 아니다 (2026-08-29 2차 실측 — 수신 공문 1건).
_state = _kind = None
try:
    import filing as _fl
    _p = os.path.abspath(OUT)
    for _ in range(3):                       # 결재 건 폴더가 한두 단계 위에 있다
        _p = os.path.dirname(_p)
        _lb = _fl.parse_label(os.path.basename(_p))
        if _lb and (_lb.get("state") or _lb.get("kind")):
            _state, _kind = _lb.get("state"), _lb.get("kind"); break
except Exception:
    pass
_is_draft = (_state != "기결재") and (_kind != "수신")

# ⑪ 기안 공문 결재란 잔존 — 결재란은 열이 매우 많은 부유 표다
#
# ★ 2026-08-29 — 「접수」를 표지로 쓰면 안 된다. 결재란을 걷어내고 **시행문 하단만**
#   남긴 공문(시 행 / 접 수 / 우 63243 / 전화번호)이 그대로 다시 걸렸다. 시행·접수·주소·
#   전화 줄은 시행문의 필수 구성이라 남기는 것이 맞다 — 지워야 하는 것은 결재선이다.
#   그래서 표지에서 「접수」를 뺀다. 결재란에는 「협조자」가 거의 항상 따라온다.
APPR=("협조자","생산등록번호","결재일","등록일","공개구분")
if _is_draft:
    for ti,tb in enumerate(s.iter(Q("tbl"))):
        v="".join(txt(y) for y in tb.iter(Q("t"))).replace("　","").replace(" ","")
        if int(tb.get("colCnt"))>=20 and any(m in v for m in APPR):
            print("⑪ ❌ 결재·시행란 표 잔존 T%d (%sx%s) — 기안 공문에서 제거 (② §2)"
                  %(ti,tb.get("rowCnt"),tb.get("colCnt")))
else:
    print("⑪ %s — 결재란이 있는 것이 정상이라 건너뛴다"
          % ("수신 문서" if _kind == "수신" else "기결재본"))

# ㊹ 두문 밖 그림 — 직인·서명 잔재를 본다 (2026-08-29 신설)
#
# ★ 실측 — 1651 기결재 시행문을 복제해 만든 공문의 하단 문단에 「직인생략」 비트맵과
#   서명 자리 wmf 두 개가 그대로 앵커돼 있었다. ⑪ 은 표만 보므로 이것을 못 잡았다.
#   기관 로고·상징은 두문(첫 문단)에 붙고, 하단 슬로건 배너가 서식인 경우도 있으므로
#   **경고급**이다 — 지우기 전에 무엇인지 확인한다 (② §11 「참조가 살아 있는 그림은 지우지 않는다」).
# ★ **최상위** 문단으로 센다. s.iter(p) 는 표 안 문단까지 세어 머리표 로고 세 개가
#   서로 다른 문단으로 잡혔다 (2026-08-29 첫 판의 오탐). 머리표는 첫 최상위 문단이다.
# ★ 두문 = **머리표 표를 품은 문단들**이다. 첫 문단 하나로 자르면 안 된다 — 양식에 따라
#   기관 상징이 문단0, 생산등록번호 표가 문단1 로 갈린다 (2026-08-29 실측, 기결재본 2건).
_tops=s.findall(Q("p"))
_head_last=-1
for pi,pa in enumerate(_tops):
    if list(pa.iter(Q("tbl"))):
        _head_last=pi
    elif pi-_head_last>1:                      # 표 없는 문단이 연달아 나오면 본문이 시작된 것
        break
_pic_out=[]
for pi,pa in enumerate(_tops):
    for pic in pa.iter(Q("pic")):
        _img=[c for c in pic.iter() if etree.QName(c).localname=="img"]
        _pic_out.append((pi,_img[0].get("binaryItemIDRef") if _img else "?"))
_tail=[(p,b) for p,b in _pic_out if p>_head_last]
if _tail and _is_draft:
    print("㊹ ⚠ 두문 밖 그림 %d개 — %s · 직인·서명 잔재인지 본다 (② §2·§11)"
          %(len(_tail)," · ".join("문단%d:%s"%(p,b) for p,b in _tail[:6])))

# ③⑫⑬
#   ⑫ ★ 갈라진 양쪽을 1~3글자로 잡는다. 한 글자씩만 잡으면 `교육　장소:` 처럼
#      두 글자+두 글자로 갈라진 라벨을 통째로 놓친다 (아래 ★)
PAD=re.compile(r'(?:^|[가-힣]\.|\d+[.)]|[□◦▪-])\s*([가-힣]{1,3})(?:\s{2,}|　+)([가-힣]{1,3})\s*:')
MID=re.compile(r'(?:^|\s)(?:[가-힣]\.|\d+[.)]|[□◦▪-])\s*([가-힣]{1,4})·([가-힣]{1,4})\s*:')
DOC=re.compile(r'([가-힣]{2,}[가-힣\s]*)-[\s　]*(\d*)[\s　]*\([\s　]*(\d{4})[\s　]*\.[\s　]*(\d*)[\s　]*\.[\s　]*(\d*)[\s　]*\.?[\s　]*\)')
for p in s.iter(Q("p")):
    v="".join(txt(y) for y in p.iter(Q("t")))
    if not v.strip(): continue
    if "⬜" in v or "○○○" in v: print("③ ❌ 표식 문자 %r"%v.strip()[:50])
    for m in PAD.finditer(v):
        print("⑫ ❌ 라벨 패딩 %r  → %r"%(m.group(0), m.group(1)+m.group(2)+":"))
    for m in MID.finditer(v):
        print("⑫ ❌ 라벨 가운뎃점 %r  → %r"%(m.group(0).strip(), m.group(1)+m.group(2)+":"))
    for m in DOC.finditer(v):
        if not m.group(2) or not m.group(4) or not m.group(5):
            print("⑬ ⚠ 결재번호/시행일 빈칸 %r"%re.sub(r'[\s　]+',' ',v.strip())[:70])

# ㉞ 골격 자리표 — 레퍼런스가 없어 **스킬의 기본 골격**(assets/skeleton/)으로 만든 산출물은
#    ○○○ 가 하나라도 남으면 막는다. 레퍼런스 복제원의 ③ 은 잔재일 수 있어 경고지만,
#    골격의 ○○○ 는 「채우라」는 자리라 남으면 그대로 미완성이다 (2.24.0 · 2026-10-11).
#    ★ 경로로 가리면 안 된다 — 에이전트는 복제원을 `_작업/_구/` 로 떠서 검사하므로 「골격」 폴더가
#      경로에서 사라진다(2026-10-11 시험 12회 실측: ㉞ 이 한 번도 안 켜졌다). **복제원 내용**으로 가린다 —
#      ○○○ 가 다섯 곳 넘는 복제원은 골격이다(기결재 레퍼런스에는 자리표가 없다).
def _skel_ref(p):
    try:
        import zipfile as _zf
        with _zf.ZipFile(p) as _z:
            return _z.read("Contents/section0.xml").decode("utf-8", "replace").count("○○○") >= 5
    except Exception:
        return False
_skel = bool(REF) and ("skeleton" in os.path.abspath(REF).replace("\\", "/").split("/") or _skel_ref(REF))
_n34 = 0
if _skel:
    for y in s.iter(Q("t")):                    # 표 안 셀(머리표 제목 등)까지 — 글 조각마다 센다
        if "○○○" in txt(y):
            _n34 += 1
            print("㉞ ❌ 골격 자리표가 남았다 %r" % txt(y).strip()[:50])
print("㉞ 골격 자리표 잔존 %d건" % _n34)

# ⑳ 「1. 관련」 단건/복수 형식 (① §5-2)
lines=[]
for p in s.iter(Q("p")):
    v="".join(txt(y) for y in p.iter(Q("t")))
    for ln in v.split("\n"):
        if ln.strip(): lines.append(ln)
ki=next((i for i,l in enumerate(lines) if re.search(r'1\.\s*관련', l)), None)
if ki is not None:
    colon = bool(re.search(r'1\.\s*관련\s*:', lines[ki]))
    n=0
    for l in lines[ki+1:]:
        if re.match(r'^\s*2\.\s', l): break
        if re.match(r'^\s*[가나다라마바]\.\s*\S', l): n+=1
    if colon and n>=1:
        print("⑳ ❌ 「1. 관련」 콜론형인데 근거가 %d건 — 항목형(가./나.)으로 (① §5-2)"%(n+1))
    elif not colon and n==1:
        print("⑳ ❌ 「1. 관련」 항목형인데 근거가 1건 — 콜론형으로 (① §5-2)")
    else:
        print("⑳ 관련 근거 %d건 · %s ✅"%(n if n else 1,"콜론형" if colon else "항목형"))
    # ★ 3.2 — 관련을 너무 많이 잡는다(현장 사용 보고). 건마다 이 결재를 낳은 문서인지 판단하게 알린다 — 막지 않는다(원고 단계 ⑤ⓐ 「공문 요지」)
    if n >= 4:
        print("⑳ ⚠ 「1. 관련」 %d건 — 건마다 이 결재를 낳은 문서인지 판단했는가(원고 「요지 판단」). 안건별 근거는 붙임 근거 칸에 둘 수 있다 (⓪ §6-4)"%n)

# ㉑ 날짜 표기 일관성 · 요일 정합 (① §5-2 · ⑤ §1-5)
W="월화수목금토일"
alltxt="\n".join(lines)
sep=Counter()
for m in re.finditer(r'\d{4}\.([\s　]*)\d{1,2}\.([\s　]*)\d{1,2}\.', alltxt):
    for g in m.groups():
        sep["전각" if "　" in g else ("반각" if " " in g else "붙임")]+=1
if len(sep)>1:
    print("㉑ ⚠ 날짜 구분자가 %d종 섞임 %s — 한 문서 안에서 통일 (① §5-2)"%(len(sep),dict(sep)))
bad=0; tot=0
for y,mo,d,w in re.findall(r'(\d{4})\.[\s　]*(\d{1,2})\.[\s　]*(\d{1,2})\.?\s*\(([월화수목금토일])\)', alltxt):
    tot+=1
    try: real=W[datetime.date(int(y),int(mo),int(d)).weekday()]
    except ValueError:
        bad+=1; print("㉑ ❌ %s. %s. %s.(%s) — 없는 날짜"%(y,mo,d,w)); continue
    if real!=w:
        bad+=1; print("㉑ ❌ %s. %s. %s.(%s) — 실제 %s요일. 요일이 아니라 날짜·연도를 의심한다"%(y,mo,d,w,real))
print("㉑ 요일 %d건 중 불일치 %d건"%(tot,bad))

# ㉒ linesegarray 잔존 (④ R15)
ls = s.findall(".//hp:linesegarray", NS)
#   ★ 2026-11-09 — 산출물이 **사용자 손질본 보관본과 바이트까지 같으면**(흡수만 하고 짓지 않은 붙임) 그 줄나눔은
#     한글이 방금 저장하며 쓴 것이라 맞다. R15 는 「우리가 글자를 바꾼 뒤 옛 줄나눔이 남는 것」이다 — 경고로 낮춘다
def _same_bytes(a, b):
    try:
        import hashlib
        return hashlib.sha256(open(a, "rb").read()).digest() == hashlib.sha256(open(b, "rb").read()).digest()
    except (OSError, TypeError):
        return False
if ls and _self_clone and _same_bytes(OUT, REF):
    print("㉒ ⚠ linesegarray %d개 — 사용자 손질본(보관본)과 같은 파일이라 한글이 저장한 줄나눔 그대로다."
          " 이 파일을 엔진으로 고치면 그때 지운다 (④ R15)" % len(ls))
else:
    print("㉒ %s linesegarray %d개"%("✔" if not ls else "❌", len(ls)),
          "" if not ls else "— 편집했으면 전량 제거한다. 글자가 겹친다 (④ R15)")

# ㉓ 표 sz.height vs 행 높이 합 (④ R16) — 복제원과 수치까지 같으면 원본 유래라 넘어간다
#   (세로합침 셀 높이 탓에 합산이 과산정되는 표가 있다 — 원본도 같은 값이면 문서 탓이 아니다)
#   ★ 실측 2026-08-16 (레퍼런스 1,358개 · 표 12,824개) — 이 항등식이 성립하는 표는 **72%** 뿐이다.
#     세로합침이 있는 표 21% 는 구조상 성립하지 않고, 공문 두문표처럼 특수 배치된 표 7% 도 어긋난다.
#     그래서 **병합이 있는 표는 판정을 보류**한다. 우리가 행을 넣고 빼는 것은 평범한 격자표이고,
#     거기서만 이 검사가 뜻이 있다.
def _hmis(root_el):
    out=[]
    for tb in root_el.iter(Q("tbl")):
        sz=tb.find("hp:sz",NS); span=False
        for tr in tb.findall("hp:tr",NS):
            for tc in tr.findall("hp:tc",NS):
                sp=tc.find("hp:cellSpan",NS)
                if sp is not None and (sp.get("rowSpan","1")!="1" or sp.get("colSpan","1")!="1"):
                    span=True
        rows=[max([int(tc.find("hp:cellSz",NS).get("height")) for tc in tr.findall("hp:tc",NS)] or [0])
              for tr in tb.findall("hp:tr",NS)]
        out.append((int(sz.get("height")) if sz is not None else None, sum(rows), span))
    return out
_hm=_hmis(s)
_rhm=_hmis(_ref_s) if _ref_s is not None else None
_n23=_h23=0
for ti,(hh,tot,span) in enumerate(_hm):
    if hh is None or hh==tot: continue
    if span: _h23+=1; continue                                                 # 병합 표 — 판정 보류
    if _rhm is not None and ti<len(_rhm) and _rhm[ti][:2]==(hh,tot): continue   # 원본 유래
    _n23+=1
    print("㉓ ❌ T%d sz.height %s ≠ 행높이합 %d — 행을 넣고 빼고 다시 안 재었다 (④ R16)"%(ti,hh,tot))
# ★ 게이트는 이 줄 **끝의 수치**를 읽는다 — 차단 대상 수를 마지막에 둔다 (2026-08-16 오판)
print("㉓ 병합표 판정 보류 %d개 · 행높이합 어긋남 %d건"%(_h23,_n23))

# ㉔ 산출물 ↔ 복제원 zip 엔트리 (④ R13·R13-2)   ※ REF 에 복제원 경로를 넣고 돌린다
try:
    if not REF: raise ValueError("REF 없음")
    A, B = zipfile.ZipFile(REF), zipfile.ZipFile(OUT)
    only = {i.filename for i in A.infolist()} ^ {i.filename for i in B.infolist()}
    _24skip = ()
    if _COMP:
        # 서식 입히기는 첫 구역만 짓고 둘째 구역부터 뺀다 · 문서 정보(content.hpf)를 비운다 — 그 둘은 차이가 정상이다
        _gone = {n for n in only if re.match(r"Contents/section[1-9]\d*\.xml$", n) and n in A.namelist()}
        if _gone: print("㉔ 서식 입히기 — 서식원의 둘째 구역부터 뺐다 (%s)" % " · ".join(sorted(_gone)))
        only -= _gone
        _24skip = ("Contents/content.hpf",)
    if only: print("㉔ ❌ 엔트리 차이:", only)
    for n in ("META-INF/container.xml","Contents/content.hpf","META-INF/manifest.xml",
              "version.xml","settings.xml"):
        if n in _24skip: continue
        try:
            if A.read(n) != B.read(n):
                print("㉔ ❌ 본문 외 파일이 다르다: %s (%d → %d바이트)"%(n,len(A.read(n)),len(B.read(n))))
        except KeyError: pass
    if not only: print("㉔ ✔ 엔트리·부수 파일 동일")
except (NameError, TypeError, ValueError, AttributeError, OSError):
    print("㉔ — REF(원본 경로) 미지정, 건너뜀 — `check.py 결과.hwpx 원본.hwpx` 로 돌린다")

# ⑧ 복제원 대조 — 개수가 설명되는가 (도면 1 §3의 빈 번호. ③ §5 복귀 판정표가
#   수치를 낼 코드도 없이 ⑧ 행을 가리키고 있었다 — 2026-08-16 회차 A-3에서 채운다)
#
#   ★ 판정의 근거는 실측이 아니라 **이 세트의 전제**다 — 우리는 복제원을 골라
#     내용만 갈아끼운다. 표·문단·글자는 마음껏 늘고 주는 것이 정상이다.
#
#   ★★ 차단은 **`BinData` 하나뿐**이다. 처음엔 그림·누름틀도 함께 막았다가 리뷰에서
#      뒤집었다 — `clone_row` 로 그림이 든 행을 복제하면 `binaryItemIDRef` 참조가
#      정당하게 늘어난다(`strip_fields` 는 누름틀만 벗기고 그림은 안 벗긴다).
#      정당한 편집을 막아 놓고 빠져나갈 길을 안 주는 검사는 만들면 안 된다.
#      반면 **zip 의 `BinData/` 엔트리는 참조를 복제한다고 늘지 않는다** — 늘었다면
#      파일을 실제로 집어넣은 것이고, 20KB→6.5MB 사고가 정확히 그것이다.
#     그 밖의 수치는 **찍기만 하고 판정하지 않는다** — 표본 없이 규칙을 만들지 않는다 (도면 0 §1).
def _shape(zf, sec_el):
    c = Counter()
    for tb in sec_el.iter(Q("tbl")): c["표"] += 1
    for _ in sec_el.iter(Q("p")):    c["문단"] += 1
    for t in sec_el.iter(Q("t")):
        for ch in t:
            n = etree.QName(ch).localname
            if n in SPECIAL: c["특수문자·" + n] += 1
    c["그림"] = len(sec_el.findall(".//*[@binaryItemIDRef]"))
    c["누름틀"] = len(sec_el.findall(".//" + Q("fieldBegin")))
    c["BinData"] = sum(1 for n in zf.namelist() if n.startswith("BinData/"))
    return c
_n8 = 0
if _ref_s is not None:
    _a, _b = _shape(zipfile.ZipFile(REF), _ref_s), _shape(z, s)
    _rows = []
    for k in sorted(set(_a) | set(_b)):
        va, vb = _a.get(k, 0), _b.get(k, 0)
        if va == vb: continue
        if k == "BinData" and vb > va:
            _n8 += 1
            print("⑧ ❌ zip 의 BinData 엔트리가 늘었다 %d → %d — 참조를 복제한다고 늘지 않는다. "
                  "그림 파일이 실제로 들어갔다 (20KB→6.5MB 사고)" % (va, vb))
        elif k in ("그림", "누름틀") and vb > va:
            print("⑧ ⚠ %s 가 복제원보다 늘었다 %d → %d — 행 복제로 늘 수 있다. "
                  "의도한 것인지 ④ 편집로그로 확인한다" % (k, va, vb))
        else:
            _rows.append("%s %d→%d" % (k, va, vb))
    if _rows: print("⑧ 복제원 대비 · " + " · ".join(_rows))
    print("⑧ 복제원 대조 — BinData 가 늘어난 항목 %d개" % _n8)
else:
    print("⑧ — REF 미지정, 건너뜀")

#   ★ 공문 판정은 한 곳에서만 한다 (2026-08-29) — 예전엔 네 자리가 각자
#     `basename.startswith("공문 ")` 를 썼다. **레퍼런스는 파일명 규약이 다르다**
#     (「[결과보고·내부결재] …」) — 그래서 레퍼런스를 검사하면 공문 항목(⑯·㉜ 등)이
#     통째로 안 돌았다. 자동 교정(`hwpx.is_gongmun`)과 같은 기준을 쓴다:
#     파일명 「공문 …」 → 상위 폴더 「공문…」 → 상위 폴더 「붙임…」 순.
def _is_gongmun(path):
    base = os.path.basename(path)
    if base.startswith("공문 "):
        return True
    parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
    if parent.startswith("공문"):
        return True
    if parent.startswith("붙임"):
        return False
    return False

GONGMUN = _is_gongmun(sys.argv[1])


def cw(c):                                            # 글자폭 (ref-spec §1)
    ra=c.find(QH("ratio")); sp=c.find(QH("spacing"))
    return int(c.get("height"))*(int(ra.get("hangul"))/100 if ra is not None else 1) \
           *(1+(int(sp.get("hangul"))/100 if sp is not None else 0))
def rtxt(r): return "".join(txt(y) for y in r.findall("hp:t",NS)).strip()

# ⑯ 공문 표 글자 크기 — 본문 −1pt (ref-spec §6-1). 두문·결재란(colCnt≥20)은 제외
#   ★ 2026-09-06 원인 규명 — 예전엔 `id(run)` 집합으로 표 안 run 을 걸렀다. lxml 프록시는
#     GC 뒤 다시 만들어져 id 가 달라진다 → 표 안 run 이 본문으로 새어 들어가 「본문 10pt」
#     로 오판했다(○○사업 회차 계획안: 본문 11pt run 11개 < 표 10pt run 13개). 표 안 여부는
#     조상 tbl 로 보고, 최빈값은 run 수가 아니라 **글자 수**로 잰다(set_para 가 run 을 합치면
#     run 수가 줄어 최빈이 뒤집힌다).
def _in_tbl(el): return any(a.tag==Q("tbl") for a in el.iterancestors())
_v16=_rule("공문 표 글자 크기")[0]                 # 3.0 — 본문 −1pt / 본문과 같음 / 자유(안 본다)
if GONGMUN and _v16!=_PRA.FREE:
    body=Counter()
    for r in s.iter(Q("run")):
        c=CP.get(r.get("charPrIDRef")); v=rtxt(r)
        if v and c is not None and not _in_tbl(r): body[int(c.get("height"))]+=len(v)
    if body:
        base=body.most_common(1)[0][0]
        HEAD=("수신자","경유","제목")               # 두문 — 기관명 20pt·제목 12pt는 서식의 일부
        for ti,tb in enumerate(s.iter(Q("tbl"))):
            if int(tb.get("colCnt"))>=20: continue                       # 결재·시행란
            tv="".join(txt(y) for y in tb.iter(Q("t"))).replace("　","").replace(" ","")
            if sum(k in tv for k in HEAD)>=2: continue                   # 두문
            for r in tb.iter(Q("run")):
                c=CP.get(r.get("charPrIDRef")); v=rtxt(r)
                if not v or c is None: continue
                _w16=base-100 if _v16=="본문 −1pt" else base
                if (int(c.get("height"))>_w16) if _v16=="본문 −1pt" else (int(c.get("height"))!=_w16):
                    print("⑯ %s T%d 표 글자 %dpt — 본문 %dpt이므로 %dpt %r%s"
                          %(_mk("공문 표 글자 크기"),ti,int(c.get("height"))//100,base//100,_w16//100,v[:24],
                            " (%s)"%_tag("공문 표 글자 크기"))); break

# ⑰ 장 헤더바 폭 (ref-spec §5)
ROMAN=re.compile(r'^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]$')
for tb in s.iter(Q("tbl")):
    if tb.get("rowCnt")!="1" or tb.get("colCnt")!="3": continue
    tcs=tb.findall("hp:tr",NS)[0].findall("hp:tc",NS)
    if len(tcs)<3: continue
    if not ROMAN.match("".join(txt(y) for y in tcs[0].iter(Q("t"))).strip()): continue
    tc=tcs[2]; title="".join(txt(y) for y in tc.iter(Q("t"))).strip()
    mg=tc.find("hp:cellMargin",NS); ml=int(mg.get("left")); mr=int(mg.get("right"))
    avail=int(tc.find("hp:cellSz",NS).get("width"))-ml-mr
    r0=tc.find("hp:subList",NS).find("hp:p",NS).find("hp:run",NS)
    c=CP.get(r0.get("charPrIDRef"))
    if c is None or not title: continue
    f=ems(title)*cw(c)/avail
    if   f>0.95: print("⑰ ❌ 헤더바 %.0f%% 넘침 %r — c2를 %d로"
                       %(f*100,title,max(9940,round(ems(title)*cw(c)/0.80)+ml+mr)))
    elif f<0.50 and int(tc.find("hp:cellSz",NS).get("width"))>9940:
        print("⑰ ⚠ 헤더바 %.0f%% 과대 %r"%(f*100,title))    # 최소폭 9940은 정상

# ⑱ 강조 비율 (ref-spec §6-2) — 판정 기준을 붙인다 (2026-08-16 회차 B-1)
#
#   ★ 볼드는 도면 0 §4가 **「자유」**로 갈라 놓은 것이다 — 「결재자가 3초 훑을 때 눈으로
#     집어야 할 것」이라는 기준만 주고 답은 주지 않는다. 그래서 여기서 ❌ 로 막지 않는다.
#     검사가 하는 일은 **하한·상한을 지켜 사람에게 보이는 것**까지다.
#
#   ★ 목표와 경보 한계는 다르다. 목표(공문 3~8% · 붙임 20~30%)는 실측 최빈 구간이고,
#     경보는 그보다 훨씬 넓다(공문 0~15% · 붙임 10~40%). 목표를 벗어났다고 곧장
#     울리면 문서마다 다른 것을 틀렸다고 우기게 된다.
BOLD={c.get("id") for c in h.iter(QH("charPr")) if c.find(QH("bold")) is not None}
nb=tot=0
for r in s.iter(Q("run")):
    if not rtxt(r): continue
    tot+=1; nb+= (1 if r.get("charPrIDRef") in BOLD else 0)
_n18=_over=0
if tot:
    att = not GONGMUN
    r=nb/tot; lo,hi=(0.10,0.40) if att else (0.0,0.15)
    msg=""
    if   r<lo: msg=" ⚠ 강조 소실 — 고정 두 자리(표 머리행·장 제목)부터 채운다"; _n18=1
    elif r>hi: msg=" ⚠ 과다 — 명단표 첫 열까지 칠했는지 확인"; _n18=1
    print("⑱ 볼드 %d/%d (%.0f%%) 목표 %s · 경보 %.0f~%.0f%%%s"
          %(nb,tot,100*r,"20~30%" if att else "3~8%",100*lo,100*hi,msg))
    for pp in s.iter(Q("p")):
        rs=[x for x in pp.findall("hp:run",NS) if rtxt(x)]
        if len(rs)<2: continue
        if sum(1 for x in rs if x.get("charPrIDRef") in BOLD)/len(rs)>0.5: _over+=1
    if _over: print("⑱ ⚠ 절반 초과 볼드 문단 %d개 — 라벨만 남긴다"%_over)
else:
    print("⑱ — 글자가 없어 재지 않음")
#   요약 줄 — 게이트가 읽는다. 둘 다 **경고**다 (차단이 아니다)
print("⑱ 강조 판정 — 절반 초과 문단 %d개 · 비율 경보 %d건"%(_over,_n18))

# ⑱-2 볼드 **위치** 정합 — 비율이 아니라 어디에 붙었는가 (2026-09-19 신설)
#   ★ 볼드 자체는 자유다(도면 0 §4) — 여기서도 막지 않는다. 보는 것은 하나뿐:
#     같은 표 같은 열의 본문 셀들 중 **어느 한 행만 뜬금없이 볼드**인가.
#     실측 2026-09-19 — 25번 붙임 T10 은 10개 행 중 `기타` 행만 내용 셀(c1·c2)까지,
#     T11 은 3개 행 중 `결과보고서 제출` 행만 행 전체가 볼드였다. 10번 T20 은
#     **빈 표**의 연번 1·2·3·4 가 볼드였다 — 연번 열은 볼드 자리가 아니다.
#   ★ 빼는 것 — 합계행(낱말)·병합 셀·셀 안 부분볼드·내부(반복·2단) 머리행.
#     판정 근거는 `hwpx.py` 의 같은 이름 함수 주석에 적었다. 교정은 E.autofix_table_bold().
#   ★ 두 벌이 되면 갈린다 — 여기를 고치면 `hwpx.py` 의 `_bold_targets` 도 같이 고친다.
_bSX={"계","합","전체","총계","합계","소계","누계","평균","총합","총액"}
_bSF=("합계","소계","총계","누계","평균","총합","총액")
_bHW={"구분","항목","분류","연번","번호","순번","구분내용"}
_bIX=("연번","번호","순번","No","no","NO","번호순")
def _bcs(tc): return "".join(txt(y) for y in tc.iter(Q("t"))).strip()
def _brc(tr): return sorted(tr.findall("hp:tc",NS),
                            key=lambda c:int(c.find("hp:cellAddr",NS).get("colAddr")))
def _bnm(x): return "".join(x.split())
def _bsum(tr):
    cs=_brc(tr)
    if not cs: return False
    if any(_bnm(_bcs(c)) in _bSX for c in cs): return True
    n=_bnm(_bcs(cs[0])); return 2<=len(n)<=12 and n.endswith(_bSF)
def _bown(el):
    o=[]
    for r in el.iter(Q("run")):
        if not rtxt(r): continue
        p=r.getparent(); nest=False
        while p is not None and p is not el:
            if p.tag==Q("tbl"): nest=True; break
            p=p.getparent()
        if not nest: o.append(r)
    return o
def _ball(tr):
    rs=_bown(tr); return bool(rs) and all(x.get("charPrIDRef") in BOLD for x in rs)
def _bsub(trs):
    out=set()
    if len(trs)>1 and _ball(trs[1]): out.add(1)            # 2단 머리행
    h0=_brc(trs[0]); hw=_bcs(h0[0]) if h0 else ""
    hsig=tuple(sorted(c.get("borderFillIDRef") for c in h0))
    for ri,tr in enumerate(trs):
        if ri==0 or ri in out: continue
        cs=_brc(tr)
        if not cs or not _ball(tr): continue
        c0=_bcs(cs[0])
        if (hw and c0==hw) or _bnm(c0) in _bHW or \
           tuple(sorted(c.get("borderFillIDRef") for c in cs))==hsig: out.add(ri)
    return out
_n18b=_n18c=_n18p=_n18a=0; _bad18=[]
for _ti,_tb in enumerate(s.iter(Q("tbl"))):
    _tr3=_tb.findall("hp:tr",NS)
    if _ti==0 or len(_tr3)<2 or int(_tb.get("colCnt") or 1)<2: continue
    _ic=set()
    for _tc in _brc(_tr3[0]):
        if _bcs(_tc) in _bIX:
            _a=int(_tc.find("hp:cellAddr",NS).get("colAddr"))
            _n=int(_tc.find("hp:cellSpan",NS).get("colSpan")); _ic.update(range(_a,_a+_n))
    _sub=_bsub(_tr3); _cl={}; _ib=0; _abn=0; _abok=True
    for _ri,_tr in enumerate(_tr3):
        if _ri==0: continue
        for _tc in _brc(_tr):                              # 전부볼드 표 세기 (합계행 포함)
            _rs=_bown(_tc)
            if not _rs: continue
            if sum(1 for _r in _rs if _r.get("charPrIDRef") in BOLD)==len(_rs): _abn+=1
            else: _abok=False
        if _bsum(_tr): continue
        for _tc in _brc(_tr):
            _a=int(_tc.find("hp:cellAddr",NS).get("colAddr"))
            _n=int(_tc.find("hp:cellSpan",NS).get("colSpan"))
            _rs=_bown(_tc)
            if not _rs: continue
            _nb=sum(1 for _r in _rs if _r.get("charPrIDRef") in BOLD)
            if 0<_nb<len(_rs): _n18p+=1; continue
            if _n>1: continue
            _st=(_nb==len(_rs))
            if _st and _a in _ic: _ib+=1
            if _ri in _sub: continue
            _cl.setdefault(_a,[0,0])[0 if _st else 1]+=1
    _m=_c=0
    for _a,(_nbn,_npn) in _cl.items():
        if _nbn and _npn:
            _m+=1
            if _nbn<_npn: _c+=_nbn                         # 동점은 건드리지 않는다
    if _abok and _abn>=4: _n18a+=1
    _n18b+=_m; _n18c+=_c+_ib
    if _m or _ib: _bad18.append((_ti,_m,_c,_ib))
for _ti,_m,_c,_ib in _bad18[:6]:
    print("⑱ ⚠ T%d 볼드가 열 안에서 갈린다 — 혼재 열 %d · 소수 볼드 셀 %d · 연번열 볼드 %d"
          %(_ti,_m,_c,_ib))
if _bad18:
    print("      같은 열인데 어느 한 행만 굵다 — E.autofix_table_bold() 로 내린다")
    print("      단 **다른 행에서 도출되는 결산 행**(달성률·증감 등)은 남긴다 — "
          "그 표는 skip=(T번호,) 로 뺀다 (① §5-3)")
if _n18a:
    print("⑱ ⚠ 본문이 전부 볼드인 표 %d개 — 강조가 아니라 본문이 된 것 (복제원에서 딸려온다)"%_n18a)
if _n18p:
    print("⑱ 참고 — 셀 안에서 일부만 볼드인 칸 %d개 (수치·기한 강조는 자율이다)"%_n18p)
#   요약 줄 — 게이트가 읽는다. **경고**다
print("⑱ 볼드 위치 — 혼재 열 %d개 · 내릴 셀 %d개"%(_n18b,_n18c))

# ㉖ 문체 — 본문 종결은 **단어·어절**로 끝낸다 (사용자 확정 2026-09-19)
#    ★★ 2026-09-19 개정 이유 — 지침과 검사가 서로 다른 말을 하고 있었다.
#      ① §5-5 는 「서술은 명사형이 아니라 서술형으로」라고 적혀 있는데, 바로 아래 예시는
#      `집행분까지의`(명사 압축) → `까지 집행한`(관형형)이고 **양쪽 다 명사로 끝난다.**
#      그 규칙이 금지한 것은 명사 압축이지 명사 종결이 아니다. 그런데 문장만 읽으면
#      「…하였다」로 끝내라는 말로 읽힌다. 여기 ㉖ 은 반대로 「관행은 명사형」이라고 적었다.
#      작업자가 어느 쪽을 따를지 매번 갈렸고, 결과보고 두 건에 서술형이 28건 쌓였다.
#    ★ 옛 판의 구멍 셋을 함께 막는다 —
#      ⑴ `if not GONGMUN` 으로 공문을 통째로 뺐다 → 「보고합니다」가 한 번도 안 걸렸다
#      ⑵ 등급이 경고라 게이트를 못 막았다 → filing.CHECKS 에서 차단으로 올린다
#      ⑶ 80% 지배 임계값 → 10번 붙임은 51/55=92.7% 라 서술형 3건이 있는데도 ✔ 로 통과했다
#    ★ 예외 하나 — 공문 2항 도입부의 「…합니다.」는 결재본 실측 관행이다(① §5-5 표). 빼지 않는다.
_v26=_rule("본문 종결")[0]                         # 3.0 — 단어·어절일 때만 서술형 종결을 잡는다
if _v26!="단어·어절":
    print("㉖ 본문 종결 — 판정하지 않는다 (문서 관행 「본문 종결」 = %s)"%_v26)
    print("㉖ 서술형 종결 0건")
else:
    _k={}
    for _p in s.iter(Q("p")):
        if any(_a.tag==Q("tbl") for _a in _p.iterancestors()): continue
        _t=re.sub(r'[\s　]+',' ',"".join(txt(y) for _r in _p.findall("hp:run",NS)
                                          for y in _r.findall("hp:t",NS))).strip().rstrip(".")
        if len(_t)<12: continue
        if re.search(r"(합니다|습니다)$",_t):
            # 공문 2항 도입부는 결재본 관행 — 「아래와 같이 …합니다」 꼴 한 문장만 봐준다
            if GONGMUN and re.search(r"(아래와 같이|위와 관련하여)",_t): continue
            # ★ 2026-11-08 — 대외 시행문의 인사·요청 문장도 결재본 관행이다(기결재 2130·642, 받은 공문도 같다).
            #   「…주시기 바랍니다」「…요청합니다」「…기원합니다」「…부탁드립니다」 (_개선 2026-10-26)
            if GONGMUN and re.search(r"(주시기\s*바랍니다|요청합니다|요청드립니다|기원합니다|부탁드립니다|알려\s*드립니다|안내합니다|드립니다)$",_t): continue
            _c="경어 서술"
        elif re.search(r"(하였|되었|[였았었])다$",_t): _c="과거 서술"
        elif _t.endswith("다"): _c="현재 서술"          # …한다·…이다·명사+다(축약 이다) 전부
        elif re.search(r"(함|음|임|됨)$",_t): _c="개조식(…함)"
        elif re.search(r"[가-힣)]$",_t): _c="명사형"
        else: continue
        _k.setdefault(_c,[]).append(_t[-24:])
    _tot=sum(len(v) for v in _k.values())
    # ★ 서술형은 비율과 무관하게 **한 건도** 남기지 않는다. 임계값을 두면 소수가 통과한다.
    _narr=[(c,v) for c,v in _k.items() if c in ("경어 서술","과거 서술","현재 서술")]
    _nn=sum(len(v) for c,v in _narr)
    _b26=_blk("본문 종결")
    if _nn:
        if _b26:
            print("㉖ ❌ 서술형 종결 %d건 — 본문은 단어·어절로 끝낸다 (문서 관행 확정 · ① §5-5)"%_nn)
        else:
            print("㉖ ⚠ 서술형 종결이 %d곳 있다 — 이 기관은 단어·어절로 끝낸다 (%s)"%(_nn,_tag("본문 종결")))
        for _c,_v in sorted(_narr,key=lambda x:-len(x[1]))[:3]:
            print("      %s %d곳 예: %s"%(_c,len(_v)," / ".join(_v[:2])))
        print("      보고합니다→보고함 · 운영하였다→운영 · 해당한다→해당 · 없다→없음")
    elif _tot>=5:
        print("㉖ 종결 %s ✔"%(" · ".join("%s %d"%(c,len(v)) for c,v in sorted(_k.items(),key=lambda x:-len(x[1])))))
    print("㉖ 서술형 종결 %d건"%(_nn if _b26 else 0))


# ㉗ 셀 세로정렬 — 손댄 표에 위쪽 정렬이 섞였는가 (④ R16 · 2026-08-15 사람이 잡은 결함)
#    ★ 복제원과 대조한다. 복제원부터 CENTER 가 아니면 원본 유래라 ⚠ 로 낮춘다.
def _valign(root_el):
    out={}
    for ti,tb in enumerate(root_el.iter(Q("tbl"))):
        c=Counter()
        for sl in tb.iter(Q("subList")):
            c[sl.get("vertAlign") or "?"]+=1
        out[ti]=c
    return out
_va, _va_ref = _valign(s), (_valign(_ref_s) if _ref_s is not None else None)
_n27=0
_v27=_rule("셀 세로 정렬")[0]                      # 3.0 — 가운데 / 위 / 자유(안 본다)
_w27={"가운데":"CENTER","위":"TOP"}.get(_v27)
for _ti,_c in (_va.items() if _w27 else ()):
    _bad=sum(v for k,v in _c.items() if k!=_w27)
    if not _bad: continue
    _rb=sum(v for k,v in (_va_ref or {}).get(_ti,Counter()).items() if k!=_w27) if _va_ref else None
    _same = _rb is not None and _rb==_bad
    _b27 = _blk("셀 세로 정렬") and not _same
    print("㉗ %s T%d 세로정렬 %s — 손댄 표는 %s 로 맞춘다 (④ R16)%s%s"
          %("❌" if _b27 else "⚠", _ti, dict(_c), _w27, " · 복제원도 동일 (원본 유래)" if _same else "",
            "" if _same else " (%s)"%_tag("셀 세로 정렬")))
    if _b27: _n27+=1
print("㉗ 세로정렬 어긋난 표 %d개"%_n27)

# ㉘ 테두리 역할 — 행을 복제·삭제하고 borderFill 을 안 고쳤는가 (④ R16)
#    머리행 아래 두 줄 · 첫 데이터행 위 두 줄 · 중간 얇게 · 마지막행 아래 굵게.
#    역할이 섞이면 표 한가운데 두 줄이 그어진다. 2026-08-15 사용자가 이미지로 잡은 결함.
#    ★ 밴드행(전 열 가로 병합)은 제외한다 — 밴드행은 좌우가 다 표 바깥이라
#      borderFill 이 다를 수밖에 없다. 세지 않으면 정상 문서가 오탐으로 잡힌다
#      (2026-08-17 세부일정 표 「1일차/2일차/3일차」 밴드행).
def _bfmap(root_el):
    out={}
    for ti,tb in enumerate(root_el.iter(Q("tbl"))):
        cc=int(tb.get("colCnt") or 1); rows=[]
        for tr in tb.findall("hp:tr",NS):
            tcs=tr.findall("hp:tc",NS)
            if not tcs: continue
            sp=tcs[0].find("hp:cellSpan",NS)
            if len(tcs)==1 and sp is not None and int(sp.get("colSpan"))>=cc:
                continue                      # 밴드행
            rows.append(tcs[0].get("borderFillIDRef"))
        out[ti]=rows
    return out
_bf, _bf_ref = _bfmap(s), (_bfmap(_ref_s) if _ref_s is not None else None)
_n28=0
for _ti,_rows in _bf.items():
    _body=_rows[2:-1]                      # 머리·첫데이터·마지막을 뺀 중간행
    if len(_body)<2: continue
    _k=set(_body)
    if len(_k)<=1: continue
    _rr=(_bf_ref or {}).get(_ti)
    _same = _rr is not None and len(set(_rr[2:-1]))==len(_k)
    print("㉘ %s T%d 중간행 테두리 %d종 섞임 %s — 복제한 행의 borderFill 을 안 고쳤는지 본다 (④ R16)%s"
          %("⚠" if _same else "❌", _ti, len(_k), sorted(_k), " · 복제원도 동일" if _same else ""))
    if not _same: _n28+=1
print("㉘ 테두리 역할 어긋난 표 %d개"%_n28)

# ㉙ 같은 비목이 여러 행으로 갈렸는가 (_설정.md §7 · 2026-08-15 사용자 규칙)
#    「같은 비목은 한 행으로 가고, 산출내역만 여러 줄이 된다」
#
# ★★ 2026-08-24 — **`_설정.md` 가 이 규칙을 개정했으면 그 절이 위다.**
#   §7 「예산표에서 행을 나누는 기준(2026-08-22 개정)」이 «계약 단위가 다르면 같은 비목·세목이라도
#   행을 나눈다» 로 바꿌는데, 코드는 옛 규칙(2026-08-15)을 들고 ❌ 를 냈다. 그 절 자체가
#   «㉙ 이 ❌ 를 내면 편집로그에 사유를 적고 넘어간다» 고 적어 두었다 — 즉 **사람이 매번 손으로
#   넘기던 ❌** 였고, 게이트는 그동안 막혀 있었다. 코드가 정본을 읽지 않으면 정본이 아니다.
#   개정 절이 있으면 ❌ 를 ⚠ 로 내린다. 계약 단위가 실제로 다른지는 사람이 판정한다.
_row_rule_relaxed = False
try:
    import io as _io29
    import filing as _F29
    _sp29 = _F29.settings_for(OUT).get("path")
    if _sp29:
        _st29 = _io29.open(_sp29, encoding="utf-8").read()
        _row_rule_relaxed = ("행을 나누는 기준" in _st29) and ("계약 단위가 다르면" in _st29)
except Exception:
    _row_rule_relaxed = False
_n29=0
for _ti,_tb in enumerate(s.iter(Q("tbl"))):
    _trs=_tb.findall("hp:tr",NS)
    if len(_trs)<3: continue
    _head=[re.sub(r'[\s　]+','',"".join(txt(y) for y in hc.iter(Q("t")))) for hc in _trs[0].findall("hp:tc",NS)]
    if not any(k in "".join(_head) for k in ("비목","세목")): continue
    def _col(_want):
        """머리행 이름으로 그 열의 행별 값 목록"""
        if _want not in _head: return None
        _ca=int(_trs[0].findall("hp:tc",NS)[_head.index(_want)].find("hp:cellAddr",NS).get("colAddr"))
        _vals=[]
        for _tr in _trs[1:]:
            _tc=next((c for c in _tr.findall("hp:tc",NS)
                      if int(c.find("hp:cellAddr",NS).get("colAddr"))==_ca), None)
            _v="" if _tc is None else re.sub(r'[\s　]+','',"".join(txt(y) for y in _tc.iter(Q("t")))).strip()
            _vals.append("" if _v in ("계","합계","소계") else _v)
        return _vals
    _bm, _sm = _col("비목"), _col("세목")
    #    세목이 같은데 행이 갈린 것은 ❌ — 붙일 수 있는데 안 붙인 것이다.
    #    비목만 같고 세목이 다르면 ⚠ — 비목은 상위 분류라 되풀이되는 것이 관행이다.
    for _want,_vals,_other in (("세목",_sm,None),("비목",_bm,_sm)):
        if not _vals: continue
        _dup=[k for k,n in Counter(v for v in _vals if v).items() if n>1]
        if not _dup: continue
        _hard = _other is None or any(
            len({_other[i] for i,v in enumerate(_vals) if v==d})==1 for d in _dup)
        if _hard and _row_rule_relaxed:
            _hard = False
            _why = " · `_설정.md` §7 이 「계약 단위가 다르면 나눈다」로 개정됐다 — 계약 상대방·증빙 계통이 실제로 다른지 편집로그에 적는다"
        elif _hard:
            _why = ""
        else:
            _why = " · 세목이 갈리므로 상위 분류 되풀이"
        _n29 += 1 if _hard else 0
        print("㉙ %s T%d '%s' 이 여러 행에 갈림 %s — 같은 %s은 한 행, 산출내역만 줄을 나눈다 (_설정 §7)%s"
              %("❌" if _hard else "⚠", _ti, _want, _dup, _want, _why))
# ★ 끝수 계약 — 부연은 앞으로, 수치는 맨 끝 (㊵ 와 같은 이유 · 2026-08-26)
print("㉙%s 비목·세목 분리 %d건"
      % (" (개정 규칙 적용 — 나눈 행은 ⚠ 로 내렸다)" if _row_rule_relaxed else "", _n29))

# ㊳ 비목이 `_설정.md` §7 목록 안인가 (회차 A-5)
#    ★ 근거는 실측이 아니라 **규정 문서**다 — 사업비 집행 가이드에 없는 비목으로 잡으면 반려된다.
#      어느 참가 계획(안)이 정확히 이걸로 반려됐다(총액은 맞았고 비목이 틀렸다).
#    ★ `_설정.md` 가 없거나 §7 이 비면 **판정하지 않는다** — 다른 기관에서 ○○대 비목이
#      조용히 규칙이 되면 안 된다 (도면 0 §1 근거 위계).
import filing as _F
_ST = _F.settings_for(OUT)
_n38 = 0
if not _ST["비목_전체"]:
    print("㊳ — `_설정.md` §7 비목 목록이 없어 판정하지 않음 (예산표를 지을 때 그 사업의 비목을 받거나 묻는다)")
else:
    #    폴더 라벨의 사업명으로 그 사업 절을 고른다. 못 고르면 전체 합집합으로만 본다.
    _label = ""
    _cur = os.path.abspath(OUT)
    for _ in range(4):
        _cur = os.path.dirname(_cur)
        _m = re.search(r'\[([^\]\s]+)', os.path.basename(_cur))
        if _m: _label = _m.group(1); break
    _mine = None
    if _label:
        _key = re.sub(r'[\s　]+', '', _label)
        for _sec, _vals in _ST["비목"].items():
            if _key and _key in re.sub(r'[\s　]+', '', _sec):
                _mine = (_sec.split(" (")[0], _vals); break
    _seen = []
    for _ti, _tb in enumerate(s.iter(Q("tbl"))):
        _trs = _tb.findall("hp:tr", NS)
        if len(_trs) < 3: continue
        _head = [re.sub(r'[\s　]+', '', "".join(txt(y) for y in hc.iter(Q("t"))))
                 for hc in _trs[0].findall("hp:tc", NS)]
        if "비목" not in _head: continue
        _ca = int(_trs[0].findall("hp:tc", NS)[_head.index("비목")].find("hp:cellAddr", NS).get("colAddr"))
        for _tr in _trs[1:]:
            _tc = next((c for c in _tr.findall("hp:tc", NS)
                        if int(c.find("hp:cellAddr", NS).get("colAddr")) == _ca), None)
            if _tc is None: continue
            _v = re.sub(r'[\s　]+', '', "".join(txt(y) for y in _tc.iter(Q("t")))).strip()
            if not _v or _v in ("계", "합계", "소계", "비목"): continue
            _seen.append((_ti, _v))
    _norm = {re.sub(r'[\s　]+', '', x) for x in _ST["비목_전체"]}
    _mset = {re.sub(r'[\s　]+', '', x) for x in (_mine[1] if _mine else set())}
    for _ti, _v in _seen:
        if _v not in _norm:
            _n38 += 1
            print("㊳ ❌ T%d 비목 '%s' 이 `_설정.md` §7 어디에도 없다 — 규정에 없는 비목은 반려된다" % (_ti, _v))
        elif _mine and _v not in _mset:
            print("㊳ ⚠ T%d 비목 '%s' 이 「%s」 절에 없다 — 다른 사업의 비목이다"
                  % (_ti, _v, _mine[0][:24]))
    print("㊳ 비목 %d건 대조 (%s) · 규정에 없는 비목 %d건"
          % (len(_seen), _mine[0][:20] if _mine else "전체 합집합", _n38))

# ㉚ 한글 세대 정합 — 이 파일은 어느 한글이 쓴 것으로 선언돼 있고, 그 선언과 내용이 맞는가
#    ★ 실측(2026-08-16, 폴더 안 hwpx 1,464개) —
#      한글 2018(10.x)·2020(11.x) = xmlVersion 1.4(옛 패치는 1.2) · 2024(13.x) = 1.5
#      엔트리 구성은 세 세대가 완전히 같다 → repack 으로 section0/header 만 갈아끼우는 것은 세대 무관
#      `metaTag`·`textDir` 는 1.5 에서만 나온다 (2024 가 저장할 때 넣는다)
#    ★ 위험은 「낮은 버전에서 안 열림」이 아니라 **세대 혼합**이다 —
#      1.5 문서에서 복제한 조각을 1.4 선언 파일에 붙이면 선언과 내용이 어긋난다.
#      (한글 2020 이 1.5 산출물을 경고 없이 정상 렌더하는 것은 실측으로 확인했다)
V15_ONLY = ("metaTag=", "textDir=")
def _ver(zf):
    try: v = zf.read("version.xml").decode("utf-8", "replace")
    except Exception: return None
    a = re.search(r'appVersion="(\d+), \d+, \d+, (\d+)', v)
    x = re.search(r'xmlVersion="([^"]*)"', v)
    return ("%s.%s" % a.groups() if a else "?", x.group(1) if x else "?")
_v = _ver(z)
if _v:
    try: _body = x + z.read("Contents/header.xml").decode("utf-8", "replace")
    except Exception: _body = x        # textDir 은 header.xml 쪽에 있다 (실측)
    _mix = [a for a in V15_ONLY if a in _body]
    _n30 = 0
    if _v[1] < "1.5" and _mix:
        print("㉚ ❌ 세대 혼합 — xmlVersion %s 인데 1.5 전용 속성이 있다 %s (다른 세대 문서에서 조각을 붙였는가)"
              % (_v[1], _mix)); _n30 += 1
    _rv = _ver(zipfile.ZipFile(REF)) if REF else None
    if _rv and _rv != _v:
        print("㉚ ❌ 복제원과 세대가 다르다 — 복제원 한글 %s/xml%s · 산출물 한글 %s/xml%s "
              "(repack 이면 같아야 한다)" % (_rv[0], _rv[1], _v[0], _v[1])); _n30 += 1
    print("㉚ 한글 %s · xmlVersion %s%s · 세대 어긋남 %d건"
          % (_v[0], _v[1], (" · 1.5 전용 %s" % ",".join(x_[:-1] for x_ in _mix)) if _mix else "", _n30))

# ㉛ hp:switch 이중 저장 정합 — `hp:case`(2016 HwpUnitChar) ↔ `hp:default` 의 margin 은 **2배 관계**。
#    실측 2026-08-16 — hwpx 1,464개 · HwpUnitChar switch 든 paraPr 70,293개 중
#    default = case × 2 가 61,638/61,638 (100%). 예외는 case 0 → default 1 (반올림) 712건.
#    한글 2024 는 case 를, 2020 초기 빌드(형식 1.2)는 default 를 읽는다(2026-10-11 교차 렌더) —
#    어긋나면 2024 와 2020 의 들여쓰기가 다르게 보인다. ⑥ 렌더가 두 판을 그려 대 본다.
_n31 = 0
for _pp in h.iter(QH("paraPr")):
    _sw = _pp.find("hp:switch", {"hp": HP})
    if _sw is None:
        continue
    _ca = _sw.find("hp:case", {"hp": HP}); _df = _sw.find("hp:default", {"hp": HP})
    if _ca is None or _df is None:
        continue
    if "HwpUnitChar" not in (_ca.get("{%s}required-namespace" % HP) or ""):
        continue
    _m1 = _ca.find("hh:margin", {"hh": HH}); _m2 = _df.find("hh:margin", {"hh": HH})
    if _m1 is None or _m2 is None:
        continue
    for _side in ("intent", "left", "right", "prev", "next"):
        _a = _m1.find("hc:%s" % _side, {"hc": "http://www.hancom.co.kr/hwpml/2011/core"})
        _b = _m2.find("hc:%s" % _side, {"hc": "http://www.hancom.co.kr/hwpml/2011/core"})
        if _a is None or _b is None:
            continue
        _x, _y = int(_a.get("value")), int(_b.get("value"))
        if _x == 0 and _y in (0, 1):
            continue
        if _y != _x * 2:
            _n31 += 1
            if _n31 <= 4:
                print("㉛ ❌ paraPr %s '%s' case %s → default %s — default 는 case 의 2배여야 한다 (hp:switch 이중 저장)"
                      % (_pp.get("id"), _side, _x, _y))
print("㉛ hp:switch 이중 저장 어긋남 %d건" % _n31)

# ㉜ 행정업무운영 편람 표기 — 금액 한글 병기 · 공문 날짜의 고정폭 빈칸
#   ★ 근거 위계 — **레퍼런스 관행이 먼저**, 편람은 관행이 애매하거나 없을 때 참고한다.
#   근거 ① 관행 실측 2026-08-16 — 결재본 금액 표기 124건 중 **123건이 한글 병기(99%)**
#   근거 ①-2 날짜 빈칸 — **9/5 규명으로 재정의.** 고정폭 빈칸(Alt+Space)은 HWPX 요소 `<hp:fwSpace/>`
#          이고 엔진 모델(txt)에서는 U+3000 으로 보인다. 9/1 「재실측」은 글자 U+00A0 을 고정폭으로
#          센 것이라 폐기한다 — 결재본 공문에 U+00A0 글자는 0건이고, 고정폭은 전부 fwSpace 요소다.
#          8/29 실측(기결재 공문 57개 · 고정폭 12회 전부 fwSpace)이 맞았다.
#          관행은 일반 공백 쪽이 많다 → **고정폭은 관행이 아니라 사용자 확정 규칙**(2026-08-29).
#          글자 U+3000(전각 문자)·U+00A0 은 어느 결재본에도 없다 — 나오면 편집 도구가 넣은 결함이다.
#   근거 ② 편람(2025) 「4-가-4) 금액」이 같은 것을 규정한다 — 관행과 일치하므로 규칙이 굳는다
#          "아라비아 숫자로 쓰되, 숫자 다음에 괄호를 하고 한글로 기재"  금113,560원(금일십일만삼천오백육십원)
#          날짜 4-가-2) "마침표를 찍어 표시 · 한 타 띄우고 · '0'은 표기하지 않는다"
#          ※ 날짜의 **어떤 공백이냐**는 편람이 정하지 않는다 — 고정폭 빈칸은 **사용자가 정한 것**이다
#            (근거 ①-2 대로 관행은 일반 공백 쪽이다. 관행보다 사용자 확정이 앞선다는 뜻)
_KO = {"영":0,"일":1,"이":2,"삼":3,"사":4,"오":5,"육":6,"칠":7,"팔":8,"구":9}
_UNIT = {"십":10,"백":100,"천":1000}
_BIG = {"만":10**4,"억":10**8,"조":10**12}
def _ko2num(t):
    """한글 금액 → 숫자. 못 읽으면 None"""
    t = t.strip().lstrip("금").rstrip("원")
    if not t or any(c not in "".join(list(_KO)+list(_UNIT)+list(_BIG)) for c in t):
        return None
    total = 0; sec = 0; cur = 0
    for c in t:
        if c in _KO: cur = _KO[c]
        elif c in _UNIT: sec += (cur or 1) * _UNIT[c]; cur = 0
        else: sec += cur; total += sec * _BIG[c]; sec = 0; cur = 0
    return total + sec + cur
_n32 = 0
_gm = GONGMUN
#   ★ 2026-08-21 — **문단 단위로 잇는다.** `hp:t` 마다 개행으로 이으면, 금액의 숫자만
#     다른 글자모양으로 쓴 관행(`금`|`59,500`|`원(금`|`오만구천오백`|`원)` — 복제원부터 그렇다)이
#     `금\n59,500\n원(...` 이 되어 **한글 병기가 있는데도 없다고 잡혔다.**
def _ptxt(_p):
    return "".join(txt(_y) for _r in _p.findall("hp:run", NS) for _y in _r.findall("hp:t", NS))
_body = "\n".join(_ptxt(_p) for _p in s.iter(Q("p")))
for _m in re.finditer(r'금\s?([\d,]+)\s?원\s*(?:\(([^)]{0,40})\))?', _body):
    _val = int(_m.group(1).replace(",", "")); _par = _m.group(2)
    if _par is None or not re.fullmatch(r'금?[일이삼사오육칠팔구십백천만억조]+원?', _par.strip()):
        if _rule("금액 한글 병기")[0] == "병기":          # 3.0 — 편람 기본값. 확정일 때만 막는다
            if _blk("금액 한글 병기"):
                _n32 += 1
                print("㉜ ❌ 금액에 한글 병기가 없다 — %r → 금%s원(금%s원) 꼴로 (편람 4-가-4 · 문서 관행 확정)"
                      % (_m.group(0)[:34], _m.group(1), "…"))
            else:
                print("㉜ ⚠ 금액에 한글 병기가 없다 — %r → 금%s원(금%s원) 꼴로 (편람 4-가-4 · %s)"
                      % (_m.group(0)[:34], _m.group(1), "…", _tag("금액 한글 병기")))
        continue
    _k = _ko2num(_par)
    if _k is not None and _k != _val:
        _n32 += 1
        print("㉜ ❌ 금액과 한글이 다르다 — 숫자 %s ↔ 한글 %s (%r)" % (_val, _k, _par))
if _gm:
    #   ★ 고정폭 빈칸(Alt+Space)은 HWPX 에서 **문자가 아니라 요소 `<hp:fwSpace/>`** 다 (2026-09-05 규명).
    #     `txt()` 는 그 요소를 U+3000 으로 되살리므로, 문자열만 보면 「요소」와 「전각 문자」를
    #     가를 수 없다. 그래서 여기서는 hp:t 의 text·tail 에 **글자로 든** U+3000·U+00A0 을
    #     먼저 표식으로 바꾼 뒤 잇는다 — U+3000 이 남으면 요소(정상), 표식이면 문자(결함).
    #   ★ 내력 — 8/29 엔진 `set_para` 가 settext(요소 복원 없음)로 써서 공문 레퍼런스 5종에
    #     전각 **문자**가 남았고, 9/1 검사는 그 반대로 U+3000 을 통째로 잡아 정상 fwSpace 20종까지
    #     결함으로 몰았다(9/5 재감사 25/26). 문자와 요소를 가르니 둘 다 바로 보인다.
    #   ★ 2자리 연도(’26. 7. 23.)도 본다 — 4자리만 보면 엔진(`_fixdate`)과 범위가 갈린다.
    _FW, _NBC = "\ue000", "\ue001"                      # 전각 문자 · U+00A0 문자 표식
    def _ptxt_mark(_p):
        _o = []
        for _r in _p.findall("hp:run", NS):
            for _y in _r.findall("hp:t", NS):
                _o.append((_y.text or "").replace("\u3000", _FW).replace("\u00a0", _NBC))
                for _c in _y:
                    _o.append(SPECIAL.get(etree.QName(_c).localname, ""))
                    _o.append((_c.tail or "").replace("\u3000", _FW).replace("\u00a0", _NBC))
        return "".join(_o)
    #   ★ 기결재본 머리표(생산등록번호·등록일·결재일)는 전자결재 시스템이 찍은 것 — 「08.」 0 붙임도
    #     시스템 표기라 여기서 보지 않는다. 복제 편집 단계에서 어차피 지운다(② §2).
    #   ★ 2.32.2 — 가릴 문단을 `id()` 로 모았는데 lxml 요소 객체는 붙잡지 않으면 id 가 다시 쓰여 어긋난다 — 조상 표를 본다
    def _in_reg(_p):
        return any("생산등록번호" in "".join(_tb.itertext()) for _tb in _p.iterancestors(Q("tbl")))
    _bodym = "\n".join(_ptxt_mark(_p) for _p in s.iter(Q("p")) if not _in_reg(_p))
    _SPC = "[ \u3000" + _FW + _NBC + "]"
    for _m in re.finditer(r'(?:\d{4}|[’‘\']\d{2})\.' + _SPC + r'*\d{1,2}\.' + _SPC + r'*\d{1,2}\.', _bodym):
        _d = _m.group(0)
        _show = _d.replace(_FW, "\u3000").replace(_NBC, "\u00a0")
        #   ★ 하나라도 섞이면 잡는다 — 「2026.　7. 2.」 처럼 한쪽만 고정폭인 섞임도 결함이다.
        #   3.0 — 전각 **문자**·U+00A0 문자는 편집 도구가 넣은 결함이라 늘 막는다. 「일반 공백이냐 고정폭이냐」는
        #   이 기관의 관행이다 — 문서 관행 「공문 날짜 빈칸」 값으로 보고, 확정일 때만 막는다.
        for _nm, _ch in (("전각 **문자**(U+3000)", _FW), ("U+00A0 문자", _NBC)):
            if _ch in _d:
                _n32 += 1
                print("㉜ ❌ 공문 날짜에 %s — %r · 편집 도구가 넣은 글자다. 빈칸으로 바꾼다" % (_nm, _show))
        _v32 = _rule("공문 날짜 빈칸")[0]
        if _v32 == "고정폭" and " " in _d:
            if _blk("공문 날짜 빈칸"):
                _n32 += 1
                print("㉜ ❌ 공문 날짜에 일반 공백 — %r · 고정폭 빈칸(Alt+Space = <hp:fwSpace/>)으로 (문서 관행 확정)" % _show)
            else:
                print("㉜ ⚠ 공문 날짜에 일반 공백 — %r · 이 기관은 고정폭 빈칸이다 (%s)" % (_show, _tag("공문 날짜 빈칸")))
        elif _v32 == "일반" and "\u3000" in _d:
            if _blk("공문 날짜 빈칸"):
                _n32 += 1
                print("㉜ ❌ 공문 날짜에 고정폭 빈칸 — %r · 일반 공백으로 (문서 관행 확정)" % _show)
            else:
                print("㉜ ⚠ 공문 날짜에 고정폭 빈칸 — %r · 이 기관은 일반 공백이다 (%s)" % (_show, _tag("공문 날짜 빈칸")))
        if re.search(r'\.' + _SPC + r'*0\d', _d) and _rule("날짜 0 표기")[0] == "안 붙임":
            if _blk("날짜 0 표기"):
                _n32 += 1
                print("㉜ ❌ 날짜에 0 을 붙였다 — %r (편람 4-가-2 · 문서 관행 확정)" % _show)
            else:
                print("㉜ ⚠ 날짜에 0 을 붙였다 — %r (편람 4-가-2 · %s)" % (_show, _tag("날짜 0 표기")))
print("㉜ 편람 표기 어긋남 %d건" % _n32)

# ㊼ 절 최상위 기호 통일 · 절 제목 중복
#   근거 실측 2026-09-05 — 공문 117건 중 **절이 2개 이상인 6건**에서 5건(83%)이 한 기호로 통일.
#          유일한 섞임 1건이 타 부서 기결재본(○○사업 용역 계획(안) — Ⅰ=○ Ⅱ=○ Ⅲ=□ Ⅳ=○)이고,
#          그것을 복제원으로 쓴 두 건이 같은 섞임을 물려받았다. 표본이 6건이라 **경고**로 둔다.
#   ★ 절 표시는 **표 안**에 있다(장 헤더바 1행 표) — 표 밖 문단만 보면 절을 하나도 못 찾는다.
_MARKS = "□○◦▪‣￭·-"
_SECRE = re.compile(r'^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]$')
_n47 = 0
if _gm:
    _cur, _first, _sectitle = None, {}, {}
    for _el in s.iter():
        _ln = etree.QName(_el).localname
        if _ln == "tbl":
            _s = "".join(txt(_y) for _y in _el.iter(Q("t"))).strip()
            if _SECRE.match(_s[:1]) and len(_s) < 14:
                _cur = _s[:1]
                _sectitle[_cur] = _s[1:].strip()
        elif _ln == "p" and _el.getparent() is not None \
                and etree.QName(_el.getparent()).localname == "sec":
            _t = "".join(txt(_y) for _r in _el.findall("hp:run", NS)
                         for _y in _r.findall("hp:t", NS))
            _b = _t.lstrip("  ")
            if not _b.strip():
                continue
            if _cur and _b[:1] in _MARKS and (len(_b) < 2 or _b[1] in "  "):
                _first.setdefault(_cur, _b[:1])
                #   절 제목과 같은 소제목이 본문에 또 나오는가 (Ⅲ「개요」 아래 「□ 개요」)
                if _sectitle.get(_cur) and _b[1:].strip() == _sectitle[_cur]:
                    _n47 += 1
                    print("㊼ ⚠ 절 %s 의 제목과 같은 소제목이 본문에 또 있다 — %r (절 표시가 이미 그 역할을 한다)"
                          % (_cur, _b.strip()[:30]))
    if len(_first) >= 2 and len(set(_first.values())) > 1:
        _n47 += 1
        print("㊼ ⚠ 절마다 첫 항목 기호가 다르다 — %s (실측 83%%가 한 기호로 통일)"
              % " ".join("%s=%s" % (k, v) for k, v in sorted(_first.items())))
print("㊼ 절 최상위 기호 어긋남 %d건" % _n47)

# ㊽ 편람 밖 항목 기호
#   근거 실측 2026-09-05 — `￭` 72건이 전부 한 계열의 복제본이고 들여쓰기도 6칸 고정이다.
#          편람의 기호식 위계는 `□ ○ - ·` 이고 `￭ ▪ ‣ ◦ ◇` 는 거기 없다.
#   ※ 들여쓰기 **절대값**은 검사하지 않는다 — 실측상 `○` 2칸39%/1칸36%/0칸25%,
#     `-` 8칸33%/4칸23%/3칸22%/2칸17% 로 **관행이 없다**(도면 1 §5 규칙 6 「가변은 검사하지 않는다」).
#     한 문서 안에서 같은 기호의 들여쓰기는 이미 1종 100% 로 일관한다.
#   ★ 대상은 **`￭` 하나뿐이고 표 밖 최상위 문단만** 본다.
#     첫 판은 `▪ ‣ ◦ ◇` 까지 넣고 표 안 문단도 세었다가 **기결재 공문 53/53(100%) 이 걸렸다** —
#     실측하지 않은 기호를 넣었고(근거는 `￭` 72건뿐이었다), 표 안은 서식 라벨이라 대상이 아니다.
#     표 밖 기준으로 다시 재면 `▪ ‣ ◦ ◇` 는 0건이다 (도면 1 §5 규칙 2·5·7).
_OUT = "￭"
_n48 = 0
_seen48 = Counter()
for _p in s.iter(Q("p")):
    if _p.getparent() is None or etree.QName(_p.getparent()).localname != "sec":
        continue
    _t = "".join(txt(_y) for _r in _p.findall("hp:run", NS) for _y in _r.findall("hp:t", NS))
    _b = _t.lstrip("  ")
    #   ★ `_b[:1]` 이 빈 문자열이면 `"" in _OUT` 이 **True** 다 — 빈 문단이 전부 걸렸다(53/53).
    #     문자 검사에 `in` 을 쓸 때는 빈 문자열을 먼저 막는다.
    if _rule("항목 기호")[0] == "편람" and _b and _b[0] in _OUT and (len(_b) < 2 or _b[1] in "  "):
        _seen48[_b[0]] += 1
for _ch, _c in _seen48.items():
    _n48 += _c
    #   ★ 상세 줄은 수치로 끝내지 않는다 — 게이트가 줄 끝 수치를 읽는다 (도면 1 §5 규칙 1)
    print("㊽ ⚠ 편람 밖 항목 기호 %r — 편람의 항목 기호는 `1. 가. 1) 가) (1) (가)` · 필요하면 `□ ○ - ㆍ` 다 (쓰인 곳은 아래 요약)" % _ch)
print("㊽ 편람 밖 항목 기호 %d건" % _n48)

# ㊾ 표 배경 ↔ 글자색 대비
#   배경만 바꾸고 글자색을 그대로 두면 글자가 묻힌다 — 2026-09-05 예산표 스타일 교체 때
#   남색 `#005B88` + 흰 글씨를 연하늘 `#DFE6F7` 로 바꾸며 실제로 그럴 뻔했다(글자색을 함께 검정으로 돌렸다).
#   명도 = 0.299R + 0.587G + 0.114B. 차이가 50 미만이면 읽기 어렵다고 본다.
def _lum(_hex):                      # ★ 인자를 h 로 두면 전역 h(header root)를 가린다
    _hx = (_hex or "").lstrip("#")
    if len(_hx) != 6:
        return None
    try:
        _r, _g, _b = int(_hx[0:2], 16), int(_hx[2:4], 16), int(_hx[4:6], 16)
    except ValueError:
        return None
    return 0.299 * _r + 0.587 * _g + 0.114 * _b
#   ★ borderFill 은 `BFI`(270행), charPr 은 `CP`(145행) 를 그대로 쓴다 — 새로 만들지 않는다.
_n49 = 0
for _tc in s.iter(Q("tc")):
    _b = BFI.get(_tc.get("borderFillIDRef"))
    if _b is None:
        continue
    _face = None
    for _e in _b.iter():
        if etree.QName(_e).localname == "winBrush":      # ★ hc 네임스페이스다 — hh 로 찾으면 조용히 못 찾는다
            _face = _e.get("faceColor")
    _lb = _lum(_face)
    if _lb is None:
        continue
    for _r in _tc.iter(Q("run")):
        _c = CP.get(_r.get("charPrIDRef"))
        if _c is None:
            continue
        _lt = _lum(_c.get("textColor"))
        if _lt is None:
            continue
        if abs(_lb - _lt) < 50:
            _tx = "".join(txt(_y) for _y in _r.findall("hp:t", NS)).strip()
            if not _tx:
                continue
            _n49 += 1
            if _n49 <= 6:
                print("㊾ ⚠ 배경 %s ↔ 글자 %s 명도차 %.0f — 글자가 묻힌다 %r"
                      % (_face, _c.get("textColor"), abs(_lb - _lt), _tx[:22]))
print("㊾ 표 배경↔글자색 대비 부족 %d건" % _n49)

# ㊿ 줄 나눔 한글 단위 「어절」 · 최소 공백 25% — 모든 산출물 공통 (사용자 확정 · ⓪ §0-5)
#   breakNonLatinWord=BREAK_WORD(어절) · condense=75(최소 공백 25%). **쓰이는** paraPr 만 잰다.
#   ★ 2026-09-05 까지 이 규칙은 SKILL.md 설명에만 있고 엔진·검사 어디에도 없었다 —
#     산출물 4건 실측 KEEP_WORD 16/BREAK_WORD 13 · condense 0 이 전부. `hwpx.autofix_break()` 가 이제 맞춘다.
#   ★ `condense` 는 paraPr **자체의 속성**이고 `breakNonLatinWord` 는 자식 `breakSetting` 의 속성이다.
_used50 = set(re.findall(r'paraPrIDRef="(\d+)"', x))
_n50 = 0; _w50 = 0
#   3.0 — 고정값(어절 · 25%)이 아니라 문서 관행 값으로 본다. 「자유」면 안 본다(기준본 값 유지).
_v50a = _rule("줄 나눔")[0]; _v50b = _rule("최소 공백")[0]
_bk50 = {"어절": "BREAK_WORD", "글자": "KEEP_WORD"}.get(_v50a)
_cd50 = str(100 - int(_v50b[:-1])) if _v50b.endswith("%") else None
for _pp in (h.iter(QH("paraPr")) if (_bk50 or _cd50) else ()):
    if _pp.get("id") not in _used50:
        continue
    _bs = _pp.find(QH("breakSetting"))
    _bk = _bs.get("breakNonLatinWord") if _bs is not None else None
    _cd = _pp.get("condense")
    _bad_a = _bk50 is not None and _bk != _bk50
    _bad_b = _cd50 is not None and _cd != _cd50
    if not (_bad_a or _bad_b):
        continue
    if (_bad_a and _blk("줄 나눔")) or (_bad_b and _blk("최소 공백")):
        _n50 += 1
        if _n50 <= 5:
            print("㊿ ❌ paraPr %s — 줄 나눔 %s · 최소 공백 condense=%s (%s=%s · %s=%s 여야 한다 · 문서 관행 확정)"
                  % (_pp.get("id"), _bk, _cd, _v50a, _bk50 or "—", _v50b, _cd50 or "—"))
    else:
        _w50 += 1
        if _w50 <= 3:
            print("㊿ ⚠ paraPr %s — 줄 나눔 %s · 최소 공백 condense=%s (%s)"
                  % (_pp.get("id"), _bk, _cd, _tag("줄 나눔" if _bad_a else "최소 공백")))
print("㊿ 줄 나눔·최소 공백 어긋난 paraPr %d건" % _n50)

# ── ㉕ 반려 되먹임 — 지난 반려 사유를 검사 항목으로 (개선안 §9-3) ──────────
#    `<작업 폴더>/반려사례.yaml` 을 읽는다 (없으면 스킬 안 빈 틀). PyYAML 없이 필요한 만큼만 파싱한다 —
#    이 세트는 표준 라이브러리만 쓴다.
def _rule_paths():
    """규칙 파일을 찾는 자리 — **작업 폴더가 먼저다.**

    ★ 코드가 스킬로 옮겨 가면서 생긴 문제 — 스킬 안은 갱신본이 덮는다. 그런데 반려 되먹임(개선안 §9-3)은 **쓸 수 있는 파일**이 있어야 성립한다.
      그래서 규칙은 작업 폴더에 쌓이고, 스킬 안 것은 문법만 적힌 빈 틀이다.
    """
    import os
    got = []
    env = os.environ.get("GONGMUN_RULES")
    if env: got.append(env)
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import filing
        roots = [filing.find_root(os.getcwd())] + list(filing.root_candidates())
        for r in roots:
            got.append(os.path.join(r, "반려사례.yaml"))
            got.append(os.path.join(r, filing.SET_DIR, "반려사례.yaml"))
    except Exception:                      # noqa: BLE001 — 규칙 찾기가 검사를 죽이면 안 된다
        pass
    got.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules", "rejections.yaml"))   # 스킬 안 빈 틀 — 패키지 경로는 영문만
    seen, uniq = set(), []
    for p in got:
        rp = os.path.abspath(p)
        if rp not in seen and os.path.isfile(rp):
            seen.add(rp); uniq.append(rp)
    return uniq


def _rules(path=None):
    import os
    if path is None:
        out = []
        for p in _rule_paths():
            out.extend(_rules(p))
        return out
    if not os.path.isfile(path): return []
    out=[]; cur=None
    for raw in open(path, encoding="utf-8"):
        l=raw.rstrip("\n")
        if l.lstrip().startswith("#") or not l.strip(): continue
        ind=len(l)-len(l.lstrip())
        s=l.strip()
        if s.startswith("- id:"):
            cur={"id": s.split(":",1)[1].strip().strip("'\"")}; out.append(cur); continue
        if cur is not None and ind>=6 and ":" in s and not s.startswith("-"):
            k,v=s.split(":",1); cur[k.strip()]=v.strip().strip("'\"")
        elif ind<6 and not s.startswith("-"):
            cur=None
    return [r for r in out if r.get("금지")]

_R=_rules()
if _R:
    # ★ 단위가 중요하다 — 「산출내역에 '학생'이 있는 **행**」이므로 표는 행(hp:tr) 단위로 본다.
    #   문단 단위로 뭉뚱그리면 표 하나가 통째로 한 줄이 돼 어느 행인지 못 가린다
    _lines=[]
    for _tb in s.iter(Q("tbl")):
        for _tr in _tb.findall("hp:tr",NS):
            _v=re.sub(r'[\s　]+',' ',"".join(txt(y) for y in _tr.iter(Q("t")))).strip()
            if _v: _lines.append(_v)
    # ★ 표 안 문단은 조상 검사로 가린다 — id() 집합은 lxml 프락시라 새 순회에서 안 맞는다.
    #   표 밖 문단은 직속 run 텍스트만 읽는다 — 표를 품은 문단을 p.iter()로 읽으면
    #   표 전체가 한 줄로 뭉쳐 행 단위 원칙이 깨진다 (실측 — 행 나눈 비목이 오탐)
    for _p in s.iter(Q("p")):
        if any(_a.tag==Q("tbl") for _a in _p.iterancestors()): continue
        _v=re.sub(r'[\s　]+',' ',"".join(txt(y) for _r in _p.findall("hp:run",NS)
                                          for y in _r.findall("hp:t",NS))).strip()
        if _v: _lines.append(_v)
    _n=0
    for _r in _R:
        try: _ban=re.compile(_r["금지"])
        except re.error: continue
        _cond=_r.get("조건")
        for _l in _lines:
            if _cond and _cond not in _l: continue
            if _ban.search(_l):
                _n+=1
                print("㉕ %s [%s] %s"%(_r.get("수준","⚠"), _r["id"], _l[:60]))
                if _r.get("설명"): print("      %s"%_r["설명"])
    print("㉕ 반려사례 규칙 %d개 적용 · 걸린 것 %d건"%(len(_R),_n))
else:
    # ★ 없는 것이 정상이다 — 반려를 겪지 않은 사람이 대부분이다.
    #   「만들면 된다」로 적으면 안 만든 것이 미비처럼 읽힌다 (260820 사용자 지적).
    print("㉕ 반려사례 규칙 0개 — 볼 것이 없다")

# ㊵ 본문 글자 크기 이상치 — 한 줄만 다른 크기로 튀는가 (2026-08-17 사람이 잡은 결함)
#    실제 사고 — 공문 본문이 전부 12pt 인데 「2. 위 호와 관련하여…」 한 줄만 **6pt**(정확히 절반)로
#    편집돼 나갔다. 표 글자(⑯)는 보면서 본문은 아무도 보지 않아 그대로 통과했다.
#    판정 — 표 밖 문단의 글자 높이 최빈값을 본문 크기로 잡고, 그와 다른 문단을 세운다.
#           제목·머리표는 원래 크므로 **최빈값보다 작은 것만** 잡는다.
_sizes, _by = Counter(), {}
_notes = []          # ※ 주석 런 — (높이, 글자)
for _p in s.iter(Q("p")):
    if any(_a.tag == Q("tbl") for _a in _p.iterancestors()):
        continue
    #   ★ 2026-11-08 — 「※ 근거」 주석은 본문보다 1~2pt 작게 쓰는 것이 결재본 관행이다
    #     (기결재 표본 본문 ※ 11pt · 본문 13pt — 이 검사가 9건으로 막았다). 최빈값 계산에서 빼고,
    #     본문보다 **3pt 넘게** 작을 때만 이상치로 센다 — 6pt(절반) 사고는 그대로 잡힌다.
    _pt = "".join(txt(_y) for _r0 in _p.findall("hp:run", NS) for _y in _r0.findall("hp:t", NS)).lstrip(" \u3000")
    _is_note = _pt.startswith("※")
    for _r in _p.findall("hp:run", NS):
        _t = "".join(txt(_y) for _y in _r.findall("hp:t", NS)).strip()
        if not _t:
            continue
        _cp = CP.get(_r.get("charPrIDRef"))
        _h = _cp.get("height") if _cp is not None else None
        if not _h:
            continue
        if _is_note:
            _notes.append((_h, _t[:44]))
            continue
        _sizes[_h] += 1
        _by.setdefault(_h, []).append(_t[:44])
_n40 = 0
#    ★ 2026-08-21 — **최빈값이 과반이 아니면 판정하지 않는다.** 참석자 명단처럼 표 밖 문단이
#      제목·부제·꼬리 셋뿐인 문서는 최빈값이 「본문 크기」가 아니라 그냥 제목 크기라,
#      부제·꼬리가 통째로 이상치로 잡혔다 (③ §3-0 — 표본이 1~2건이면 규칙이 아니다).
_maj = _sizes.most_common(1)[0][1] * 2 > sum(_sizes.values()) if _sizes else False
if _sizes and not _maj:
    print("㊵ — 표 밖 런 %d개 중 최빈이 과반이 아니다 · 본문 크기를 정할 수 없어 판정 보류"
          % sum(_sizes.values()))
if _sizes and _maj:
    _base = int(_sizes.most_common(1)[0][0])
    for _h, _c in sorted(_sizes.items(), key=lambda x: int(x[0])):
        if int(_h) >= _base:
            continue
        _n40 += _c
        print("㊵ ❌ 본문 %dpt 인데 %dpt 인 런 %d개 — %s"
              % (_base // 100, int(_h) // 100, _c, " / ".join(_by[_h][:2])))
    _nb = Counter(_h for _h, _ in _notes if int(_h) < _base - 300)
    for _h, _c in sorted(_nb.items(), key=lambda x: int(x[0])):
        _n40 += _c
        print("㊵ ❌ 본문 %dpt 인데 ※ 주석이 %dpt 인 런 %d개 (3pt 넘게 작다) — %s"
              % (_base // 100, int(_h) // 100, _c,
                 " / ".join([t for h, t in _notes if h == _h][:2])))
    if _notes and not _nb:
        print("㊵ ※ 주석 %d런은 본문보다 3pt 이내로 작다 — 결재본 관행(통과)" % len(_notes))
# ★ 끝수 계약 — 수치는 **줄 맨 끝**이어야 한다 (`filing.CHECKS` how="끝수").
#   2026-08-26 실측 — 「이상치 1건 (최빈 12pt)」처럼 괄호가 뒤에 붙어 있어
#   게이트가 수치를 못 읽고 **차단을 통과시켰다.** 부연은 앞으로 뺀다.
print("㊵ 최빈 %dpt%s · 본문 글자 크기 이상치 %d건"
      % ((int(_sizes.most_common(1)[0][0]) // 100) if _sizes else 0,
         "" if _maj else " · 판정 보류", _n40))

# ㊶ 행잉 인덴트 — 두 줄로 넘어가는 항목 문단의 둘째 줄이 왼쪽 끝으로 튀어나오는가
#    (2026-08-17 사람이 잡은 결함 · `hwpx.hang()` 이 고친다)
#    ★ 복제원 대조를 하지 않는다 — 기결재본은 문장이 짧아 두 줄로 안 넘어갔을 뿐이라
#      「복제원도 0 이니 정상」으로 판정하면 결함을 영원히 못 잡는다.
#    ★ 여백은 **`hp:switch` 안**에 있다. `paraPr` 직속만 보면 늘 0 이 나온다.
_HANGRE = _E._HANG_HEAD          # 2026-11-08 — 엔진과 같은 정규식(❍=U+F06D 등 기호 글꼴 글머리 · (1) · 가) 포함)
_HC = "http://www.hancom.co.kr/hwpml/2011/core"


def _margin_sw(_ppid):
    _pp = {x.get("id"): x for x in h.iter(QH("paraPr"))}.get(str(_ppid))
    if _pp is None:
        return {}
    _mg = None
    _sw = _pp.find("hp:switch", {"hp": HP})
    if _sw is not None:
        for _br in ("hp:case", "hp:default"):
            _b = _sw.find(_br, {"hp": HP})
            if _b is not None and _b.find("hh:margin", {"hh": HH}) is not None:
                _mg = _b.find("hh:margin", {"hh": HH}); break
    if _mg is None:
        _mg = _pp.find(QH("margin"))
    if _mg is None:
        return {}
    return {_c.tag.split("}")[-1]: int(_c.get("value") or 0) for _c in _mg}


_n41 = _n41w = 0
for _p in s.iter(Q("p")):
    if any(_a.tag == Q("tbl") for _a in _p.iterancestors()):
        continue
    _v = "".join(txt(_y) for _r in _p.findall("hp:run", NS) for _y in _r.findall("hp:t", NS))
    _g = _HANGRE.match(_v)
    if not _g or len(_v.strip()) < 40:          # 한 줄로 끝나는 문단은 대상이 아니다
        continue
    _m = _margin_sw(_p.get("paraPrIDRef"))
    if _m.get("intent", 0) >= 0:
        _n41 += 1
        print("㊶ ❌ 행잉 인덴트 없음 — 둘째 줄이 왼쪽 끝으로 나간다 · '%s'" % _v.strip()[:48])
        continue
    # ㊶-2 (2026-11-08 · A) 내어쓰기 **값**이 글머리 폭과 맞나 — 기호 글머리만(번호 뒤 일반 빈칸은 양쪽 정렬이
    #   줄여 모형으로 못 잰다). 복제원에서 딸려 온 −8108·−10004 같은 값을 렌더 없이 잡는다. 경고 — 렌더 「내어쓰기」가 판정
    if _E._SYM_BULLET.search(_g.group(2)) and _g.group(1) + _g.group(2) == _v[:len(_g.group(0))]:
        _r0 = next((_r for _r in _p.findall("hp:run", NS) if _r.find("hp:t", NS) is not None), None)
        _c0 = CP.get(_r0.get("charPrIDRef")) if _r0 is not None else None
        if _c0 is not None:
            _ra, _sp = _c0.find(QH("ratio")), _c0.find(QH("spacing"))
            _em = int(_c0.get("height") or 1200) * (int(_ra.get("hangul", 100)) if _ra is not None else 100) // 100
            _want = _E.head_w(_g.group(1) + _g.group(2), em=_em,
                              spacing=int(_sp.get("hangul", 0)) if _sp is not None else 0,
                              bold=_c0.find(QH("bold")) is not None)
            _d = abs(-_m.get("intent", 0) - _want)
            if _d > 150:                                   # 2px(=150 HU) 넘게 다르면
                _n41w += 1
                print("㊶ ⚠ 내어쓰기 값 %d — 글머리 폭 %d 와 %dpx 다르다(두 줄로 넘어가면 그만큼 어긋난다) · '%s' → E.align_hangs()"
                      % (_m.get("intent", 0), -_want, round(_d / 75.0), _v.strip()[:40]))
if _n41w:
    print("㊶ ⚠ 내어쓰기 값이 글머리 폭과 다른 문단 %d — 편집 코드에 `E.align_hangs()` (ref-engine §내어쓰기)" % _n41w)
print("㊶ 행잉 인덴트 빠진 항목 문단 %d건" % _n41)

# ㊻ 항목명 벌림 — 「사 업 명:」처럼 글자 사이를 띄워 4자로 맞춘 항목명 (2026-08-29 신설)
#    사용자 확정(2026-08-28) — **이 관행은 따르지 않는다.** 항목명 길이가 달라도 붙여 쓴다.
#    ★ 본문 문단만 본다. 표 안 라벨(「행 사 명」·「교 육 명」·「참 석 자」)은 이 기관
#      양식의 정당한 서식이라 대상이 아니다 — 레퍼런스 816건 실측에서 본문 벌림은 0건이었다.
#    ★ `hwpx.save()` 의 자동 교정(2026-08-29)이 본문에서는 이미 붙여 준다. 이 검사는
#      **자동 교정을 끄고 돌렸거나, 한글에서 손으로 넣었을 때** 남는 것을 잡는다.
_SPREAD_RE = re.compile(r'(?<![가-힣])(?:[가-힣] ){1,3}[가-힣]\s*[::]')
_n46 = 0
_v46 = _rule("항목명 벌림")[0]                    # 3.0 — 이 기관이 붙여 쓸 때만 벌림을 잡는다
for _p in (_tops if _v46 == "붙여 씀" else ()):   # 최상위 문단 = 표 밖 본문
    _v = "".join(txt(_y) for _r in _p.findall("hp:run", NS) for _y in _r.findall("hp:t", NS))
    for _hit in _SPREAD_RE.finditer(_v):
        if _blk("항목명 벌림"):
            _n46 += 1
            print("㊻ ❌ 항목명 벌림 — 붙여 쓴다 · '%s' (문서 관행 확정)" % _hit.group(0).strip())
        else:
            print("㊻ ⚠ 항목명 벌림 — 이 기관은 붙여 쓴다 · '%s' (%s)" % (_hit.group(0).strip(), _tag("항목명 벌림")))
print("㊻ 항목명 벌림 %d건" % _n46)

# ㊷ 항목 번호가 문서 안에서 두 번 시작하는가 (2026-08-17 사람이 잡은 결함)
#    실제 사고 — 복제원의 자동번호(hh:heading type=NUMBER)를 그대로 물려받아
#    「1. 관련 / 2. 위 호와… / **1.** 참가자 명단 / 2. 활동 계획」 이 됐다.
#    자동번호는 XML 에 번호 텍스트가 남지 않아 본문만 읽어서는 보이지 않는다.
#    ★ 실측한 결재본(844건)은 본문 항목을 **자동번호 없이 「가. 나. 다.」 텍스트로** 쓴다.
#      「1. 관련 / 2. …」 다음에 오는 항목은 한 단계 아래이므로 「가.」로 간다.
_auto = [_p for _p in s.iter(Q("p"))
         if not any(_a.tag == Q("tbl") for _a in _p.iterancestors())
         and (lambda _h: _h is not None and _h.get("type") == "NUMBER")(
             (lambda _e: (_e if _e is not None else etree.Element("x")))(   # lxml 요소의 참거짓 판정 경고 제거
                 _PPX.get(_p.get("paraPrIDRef"))).find(QH("heading"))
             if (_PPX := {x.get("id"): x for x in h.iter(QH("paraPr"))}) else None)]
_txt_num = [re.match(r'^\s*(\d+)\.', "".join(txt(_y) for _r in _p.findall("hp:run", NS)
                                             for _y in _r.findall("hp:t", NS)))
            for _p in s.iter(Q("p"))
            if not any(_a.tag == Q("tbl") for _a in _p.iterancestors())]
_starts = sum(1 for _m in _txt_num if _m and _m.group(1) == "1")
_n42 = 0
if _auto and _starts:
    _n42 = 1
    print("㊷ ❌ 본문에 「1.」 텍스트 항목이 %d개인데 자동번호 문단도 %d개 — 번호가 두 번 시작한다. "
          "자동번호와 텍스트 번호 중 하나로 맞춘다 — 기준본이 어느 쪽인지 본다"
          % (_starts, len(_auto)))
    for _p in _auto[:3]:
        print("      자동번호 문단 · %s"
              % "".join(txt(_y) for _r in _p.findall("hp:run", NS)
                        for _y in _r.findall("hp:t", NS)).strip()[:44])

#   ★★ 2026-09-19 확장 — **텍스트 번호끼리 되풀이되는 것**도 잡는다.
#     위 판정은 자동번호와 텍스트 번호가 **섞인** 경우만 본다. 실제 사고는 그게 아니었다 —
#     어느 평가 계획(안) 붙임 Ⅱ장에 `5. 6. 7. 8.` 을 새로 넣었는데 아래에 기존
#     `5. 평가 대상 / 6. 평가 방법 / 7. 평가자료 / 8. 평가의견 / 9. 평가 분량` 이
#     그대로 남아 **`8.` 이 두 번, `5.` 가 두 번** 나왔다. 자동번호가 없으니 ㊷ 는 0건이었다.
#     사람 눈으로 찾았다 — 원고를 안 고치고 산출물만 편집해 ⑤ 대조도 무력했다.
#   ★ **절 단위로 센다** — 절이 다르면 번호는 다시 시작하는 것이 정상이다.
#     절 표시는 **표 안**에 있다(장 헤더바 1행 표) — ㊼ 와 같은 방법으로 찾는다.
#     표 안 문단은 제외한다(위 판정과 같다 — 표 안 번호는 데이터다).
#   ★ 날짜를 항목으로 오인하지 않게 **한두 자리 수 + `.` + 공백**만 항목 번호로 본다.
#     `2026. 9. 19.` 은 네 자리라 걸리지 않고, `1.1.` 은 점 뒤가 공백이 아니라 걸리지 않는다.
#   ★★ 「붙임」 줄 **이후는 세지 않는다** — 공문의 첨부 목록이지 본문 항목이 아니다.
#     첫 판에서 이걸 안 막아 공문 레퍼런스 26개 중 **13개가 오탐**으로 걸렸다
#     (본문 `2. 위 호와 관련하여…` ↔ 붙임 목록의 `2. …참석자 명단 1부.`).
#   ★★ 장 헤더바 판정은 **1행 표 + 로마숫자**로 본다 — ㊼ 의 `len < 14` 를 쓰면 안 된다.
#     실측 — `Ⅱ 평가 분과 구성 및 평가 방법`(18자)이 길이에 걸려 인식되지 않아 Ⅱ장 항목이
#     Ⅰ장 버킷에 합쳐지고 1~9 가 두 번씩 나타났다(오탐 9건). ㊼ 는 기호 통일만 보므로
#     그 문서에서 절을 몇 개 놓쳐도 결론이 같지만, 여기는 절이 곧 번호의 범위다.
#   ★ 공문 「1. 관련 / 2. 위와 관련하여」 구조는 각 번호가 한 번씩이라 걸리지 않는다.
_ITEM42 = re.compile(r'^(\s*)(\d{1,2})\.\s')
_HDR42 = re.compile(r'^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ][\s  .]')
_sec42, _cur42, _stop42 = {}, "머리", False
for _el in s.iter():
    if _stop42:
        break
    _ln42 = etree.QName(_el).localname
    if _ln42 == "tbl":
        _s42 = "".join(txt(_y) for _y in _el.iter(Q("t"))).strip()
        if len(_el.findall("hp:tr", NS)) == 1 and _HDR42.match(_s42) and len(_s42) <= 40:
            _cur42 = _s42[:1] + "장"
    elif _ln42 == "p" and _el.getparent() is not None \
            and etree.QName(_el.getparent()).localname == "sec":
        _t42 = "".join(txt(_y) for _r in _el.findall("hp:run", NS)
                       for _y in _r.findall("hp:t", NS))
        if _t42.replace("　", " ").strip().startswith("붙임"):
            _stop42 = True
            continue
        _m42 = _ITEM42.match(_t42.replace("　", " "))
        if _m42:
            _sec42.setdefault(_cur42, []).append((int(_m42.group(2)), _t42.strip()[:34]))
#   ★★ 판정은 「같은 번호가 두 번」이 아니라 **「1 이 아닌 값으로 되돌아가는가」** 다.
#     실측 2026-09-19 이 갈라 준다 —
#       · `1.` 로 **다시 시작**하는 것은 기결재 관행이다. 장 헤더바가 없는 1장 문서는
#         묶음마다 번호를 다시 센다(`[검토계획안·1장·표8]` 은 1~8 → 1 → 4·5 → 1~3,
#         `[결과보고·중편·표11]` 은 1·2 → 1·2). 첫 판은 이것을 오탐으로 잡았다.
#       · 결함은 **되돌아감**이다. 그 평가 계획(안) Ⅱ장은 1~6 뒤에 다시 `5.` 가
#         온다 — 새로 넣은 항목 아래에 기존 항목이 그대로 남은 자리다. 1 이 아니므로
#         「다시 시작」이 아니고, 읽는 사람은 같은 번호를 두 번 만난다.
#     되돌아간 자리에서 한 번만 찍는다 — 뒤따르는 6·7·8·9 는 다시 오름차순이라 조용하다.
for _sc42 in _sec42:
    _prev42, _seen42 = 0, {}
    for _num42, _tx42 in _sec42[_sc42]:
        if _num42 == 1:
            _prev42, _seen42 = 1, {1: _tx42}      # 새 묶음 — 관행이다
            continue
        if _num42 <= _prev42:
            _n42 += 1
            #   ★ 상세 줄은 수치로 끝내지 않는다 — 게이트가 줄 끝 수치를 읽는다 (도면 1 §5 규칙 1)
            print("㊷ ❌ %s에 「%d.」이 두 번 나온다 — %r / %r (번호가 「%d.」 뒤에서 되돌아갔다)"
                  % (_sc42, _num42, _seen42.get(_num42, "(앞선 항목)"), _tx42, _prev42))
        _seen42.setdefault(_num42, _tx42)
        _prev42 = _num42
print("㊷ 항목 번호 중복 시작 %d건" % _n42)

# ㉝ 표 머리글 넘침 — 머리행 글자가 열 폭을 넘겨 두 줄로 쪼개진다 (2026-09-19 신설)
#   ★★ 왜 새로 필요한가 — ⑨ 는 `SQUEEZE` 셀만 본다. 우리 표는 `BREAK` 라 대상이 아니었고,
#     엔진에 `hwpx.fitcheck(tc, text)` 가 있는데 **검사로 내려오지 않았다.** 그래서
#     어느 평가 계획(안)의 머리글이 `신청 기 / 관 수` · `담당 신청기관 / 수` ·
#     `자격요 / 건` 처럼 쪼개진 채 통과했다. 사람 눈으로 찾았다.
#   ★ **머리행만** 본다 — 본문 셀은 여러 줄이 정상이다. 머리글은 한 줄에 들어가야 읽힌다.
#   ★ **경고**다. 차단으로 두면 기결재본 재빌드가 막힌다(기결재본에도 있다).
#   ★ 판정식은 엔진 `fitcheck` 와 같다 — 쓸 폭 = 셀 폭 − 좌우 여백,
#     글자 폭 = height × ratio × (1 + spacing), 글자 수는 전각 1.0 / 반각 0.5(`ems`).
#     두 벌이 되면 갈린다 — 여기를 고치면 `hwpx.fitcheck` 도 같이 본다.
_CPX33 = {_x.get("id"): _x for _x in h.iter(QH("charPr"))}


def _fit33(tc, text):
    """(넘침 배율, 쓸 폭, 글자 폭) — 못 재면 None"""
    _mg = tc.find("hp:cellMargin", NS); _sz = tc.find("hp:cellSz", NS)
    if _mg is None or _sz is None:
        return None
    _avail = int(_sz.get("width")) - int(_mg.get("left")) - int(_mg.get("right"))
    _run = tc.find(".//hp:run", NS)
    if _run is None or _avail <= 0:
        return None
    _c = _CPX33.get(_run.get("charPrIDRef"))
    if _c is None:
        return None
    _ra = _c.find(QH("ratio")); _sp = _c.find(QH("spacing"))
    _w = int(_c.get("height")) * (int(_ra.get("hangul")) / 100 if _ra is not None else 1) \
        * (1 + (int(_sp.get("hangul")) / 100 if _sp is not None else 0))
    return ems(text) * _w / _avail, _avail, _w


_n33 = 0
for _ti, _tb in enumerate(s.iter(Q("tbl"))):
    _trs5 = _tb.findall("hp:tr", NS)
    if _ti == 0 or len(_trs5) < 2 or int(_tb.get("colCnt") or 1) < 2:
        continue
    for _tc in _trs5[0].findall("hp:tc", NS):
        _s33 = "".join(txt(_y) for _y in _tc.iter(Q("t"))).strip()
        #   줄바꿈을 일부러 넣은 머리글은 대상이 아니다 — 두 줄이 의도다
        if not _s33 or "\n" in _s33:
            continue
        _r33 = _fit33(_tc, _s33)
        if not _r33:
            continue
        _f33, _av33, _w33 = _r33
        #   ★ 1.02 부터 본다 — 1.00 경계는 반올림 오차라 「'연번' 넘침 1.00배」 같은 잡음이 난다
        if _f33 < 1.02:
            continue
        _n33 += 1
        _mg33 = _tc.find("hp:cellMargin", NS)
        _need = int((ems(_s33) * _w33 + int(_mg33.get("left")) + int(_mg33.get("right")))
                    / 100 + 1) * 100
        print("㉝ ⚠ T%d 머리 %r 넘침 %.2f배 — 폭 %s → %d 권장"
              % (_ti, _s33[:20], _f33, _tc.find("hp:cellSz", NS).get("width"), _need))
print("㉝ 머리글 넘침 %d건" % _n33)

# ⓛ 분량 — 복제원(결재본)보다 길어졌나 (3.1 · 현장 사용 보고 「자꾸 장황하게 만든다」)
#   ★ 서식은 다 맞는데 한 줄이던 항목이 세 줄이 되고 결재본에 없던 장이 붙었다 — 검사가 그것을 못 봤다.
#   ★ 재는 법은 `study.measure` 하나다 — 원고 때 `study` 가 보인 수치와 여기 수치가 갈리지 않는다.
#     서술 = 표 밖 문단 글자(빈칸 뺌). 표는 일정·명단처럼 자료에 따라 늘어나니 세지 않는다.
#   ★ 차단은 1.5배 넘고 +200자 이상 — 짧은 공문 몇 글자에 막히지 않게. 1.2배부터 ⚠.
#   ★ 기본 골격(자리표뿐)이 복제원이면 맞대지 않는다.
import study as _STU
_n_l = 0
#   ★ 3.2 — 골격은 **내용으로**도 알아본다(㉞ 의 `_skel` 과 같은 판정). 에이전트가 골격을 `_작업/_구/` 로 떠 오면
#     경로로는 못 알아봐, 자리표뿐인 골격과 맞대 거짓 ❌ 를 내고 `allow ⓛ` 로 검사가 꺼졌다
if _COMP:
    # ★ 3.2 서식 입히기 — 서식원은 다른 문서라 맞대지 않는다. 1-기준본.md 의 분량 기준으로 잰다
    try:
        _m_l = _STU.measure(OUT)
        _base = (_COMP.get("size") or {}).get(_COMP["kind"]) or 0
        _br, _bd, _wr, _wd = _CMP.SIZE_LIMITS[_COMP["kind"]]
        if _base >= 80:
            _rt, _df = _m_l["chars"] / float(_base), _m_l["chars"] - _base
            print("ⓛ 분량 — 서식 입히기 · 서술 %s자 / 기준 %s자 (`1-기준본.md` · %.2f배) · 문단 %d · 문단 평균 %.0f자"
                  % (format(_m_l["chars"], ","), format(_base, ","), _rt, _m_l["paras"], _m_l["avg"]))
            if _rt > _br and _df >= _bd:
                _n_l = 1
                print("ⓛ ❌ 기준보다 %.1f배(+%d자) 길다 — 같은 종류 결재본이 없어 어림 기준이지만 크게 넘는다. 원고 덜어내기(① §4-0)부터"
                      % (_rt, _df))
            elif _rt > _wr and _df >= _wd:
                print("ⓛ ⚠ 기준보다 %.1f배(+%d자) 길다 — 늘어난 곳이 꼭 필요한지 본다" % (_rt, _df))
        else:
            print("ⓛ 분량 — 서식 입히기 · 서술 %s자 · `1-기준본.md` 에 분량 기준이 없다(`study` 를 다시 돌린다)"
                  % format(_m_l["chars"], ","))
    except Exception as _e:
        print("ⓛ 분량 — 재지 못했다 (%s)" % type(_e).__name__)
elif REF and os.path.isfile(REF) and not _skel:
    _ll, _bl = _STU.compare(OUT, REF, gongmun=GONGMUN)
    for _x in _ll:
        print(_x)
    _n_l = 1 if _bl else 0
elif _skel:
    print("ⓛ 분량 — 복제원이 기본 골격(자리표)이라 맞대지 않는다")
    # ★ 기준본이 없어도 공문은 짧아야 한다 — 기준본 없이 걸 수 있는 선 하나(알리기만)
    #   3.2 — 붙임에도 선을 둔다(전에는 공문만 · 붙임은 상한이 없었다)
    try:
        _m_l = _STU.measure(OUT)
        if GONGMUN and _m_l["chars"] > _STU.GONGMUN_SOFT_MAX:
            print("ⓛ ⚠ 공문 본문 서술이 %d자 — 기준본이 없어도 공문은 %d자 안팎이면 충분하다. 붙임에 둘 것을 공문에 풀지 않았나"
                  % (_m_l["chars"], _STU.GONGMUN_SOFT_MAX))
        elif not GONGMUN and _m_l["chars"] > _STU.ATTACH_SOFT_MAX:
            print("ⓛ ⚠ 붙임 서술(표 밖)이 %d자 — 기준본이 없어도 붙임 서술은 %d자 안팎이면 충분하다. 한 줄이면 될 항목을 풀어 쓰지 않았나"
                  % (_m_l["chars"], _STU.ATTACH_SOFT_MAX))
    except Exception:
        pass
else:
    print("ⓛ 분량 — 복제원이 없어 맞대지 않는다")
print("ⓛ 분량 — 복제원보다 %.1f배 넘게 긴 산출물 %d개" % (_STU.limits(GONGMUN)[0], _n_l))
