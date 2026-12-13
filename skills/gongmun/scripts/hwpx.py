# -*- coding: utf-8 -*-
"""HWPX 편집 엔진 — unpack된 디렉토리에 대해 동작.

`gongmun-ref-engine` 스킬 본문의 engine.py 를 **그대로** 옮긴 것이다.
함수 이름·인자·동작을 바꾸지 않았다 — ④의 편집 레시피가 그대로 돈다.

바꾼 것은 초기화 하나뿐 —

    옛     BASE="work" 를 파일에서 고치고 `import engine as E` (한 프로세스에 한 번)
    지금   import hwpx as E ; E.load("work")      ← 문서를 바꿔 끼울 수 있다

`load()` 가 파생 스타일 캐시를 비우므로 **한 프로세스에서 문서를 여러 번 열어도 안전하다.**
(옛 `_bold_id(cache={})` 는 기본 인자 캐시라 두 번째 문서에 첫 문서의 charPr id 를 물려줬다.)

    import sys; sys.path.insert(0, "_gongmun")
    import hwpx as E
    E.load("work")
    E.put(0, 1, {0: "일시", 1: "2026. 9. 2.(수)"})
    E.save()

★ 조각 코드를 새로 짜지 않는다. 여기 있는 함수를 쓴다 (④ R1).
  새로 짜면 `settext` 의 자식 제거(R10)나 `strip_fields`(R11)를 반드시 빠뜨린다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import copy
import os
import re
import unicodedata
from collections import Counter

from lxml import etree


# ── 엔진 사본 판 대조 (회차 0 · 2026-09-27 · 도면 6 §2-⑥) ──────────────────────
#   과업 스크립트가 `sys.path` 로 **다른 호스트의 사본**을 박아 불러 쓴다 — 실측 현행 27개가
#   Aside 사본(`~/.aside/…/gongmun/scripts`)을 부른다. 그 사본이 늦으면 어느 호스트로
#   작업했느냐에 따라 **다른 판의 서식 로직**이 돈다(09-27: Aside 2.21.0 · 나머지 2.22.1).
#   불러온 엔진보다 새 판이 다른 사본에 있으면 **한 번 알린다**(stderr). 고치지는 않는다 —
#   사본은 세트 폴더에서 `skills --apply` 가 맞춘다. 끄려면 GONGMUN_QUIET_ENGINE=1.
ENGINE_HOSTS = (
    ("Claude", (".claude", "skills", "gongmun")),
    ("공용 .agents", (".agents", "skills", "gongmun")),
    ("Codex", (".codex", "skills", "gongmun")),
    ("Aside", (".aside", "u", "0", "skills", "user", "gongmun")),
)


def vtuple(s):
    """「2.22.1」 → (2, 22, 1). 못 읽으면 ()"""
    try:
        return tuple(int(x) for x in str(s).strip().split("."))
    except ValueError:
        return ()


def engine_copies():
    """(이 엔진의 스킬 폴더, [(이름, 폴더, 판), …]) — 설치된 호스트 사본만"""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    home = os.path.expanduser("~")
    got = []
    for label, parts in ENGINE_HOSTS:
        d = os.path.join(home, *parts)
        vp = os.path.join(d, "VERSION")
        if os.path.isfile(vp):
            try:
                with open(vp, encoding="utf-8") as f:
                    got.append((label, d, f.read().strip()))
            except OSError:
                pass
    return here, got


def _warn_stale_engine():
    if os.environ.get("GONGMUN_QUIET_ENGINE"):
        return
    try:
        here, copies = engine_copies()      # ★ `cps` 는 모듈 전역(charPr 목록)이라 이름을 피한다
        with open(os.path.join(here, "VERSION"), encoding="utf-8") as f:
            mine = f.read().strip()
        newer = [(l, d, v) for l, d, v in copies if vtuple(v) > vtuple(mine)]
        if newer:
            import sys as _sys
            l, d, v = max(newer, key=lambda x: vtuple(x[2]))
            _sys.stderr.write("⚠ 엔진 사본 판이 갈렸다 — 지금 불러온 엔진 %s (%s) · 더 새 판 %s (%s 사본). "
                              "세트 폴더에서 `cli.py skills --apply` 로 사본을 맞춘다\n"
                              % (mine, here, v, l))
    except Exception:
        pass            # 알림이 엔진을 죽이면 안 된다


_warn_stale_engine()

HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HH = "http://www.hancom.co.kr/hwpml/2011/head"
NS = {"hp": HP}
Q = lambda t: "{%s}%s" % (HP, t)      # noqa: E731
QH = lambda t: "{%s}%s" % (HH, t)     # noqa: E731

BASE = SEC = HDR = None
stree = sroot = htree = hroot = cps = pps = None
_pid = [3300000000]
_BOLD = {}
_PLAIN = {}


_bfcache = {}


_BATON = [("1-원고.md", "① 원고"), ("2-판단.md", "② 복제원 판단"), ("3-진단.txt", "③ 편집 전 진단")]


def _guard_baton(base):
    """④ 로 편집을 시작하기 전에 ①②③ 배턴이 있는가 — **건너뛴 단계를 소리 내어 알린다.**

    2026-08-17 — 사용자의 "계속 진행" 을 게이트까지 건너뛰라는 뜻으로 오해해
    ②③⑤ 없이 ④ 만 돌렸고, 한 건에서 결함이 다섯 개 나왔다. 전부 검사 한 번이면 잡혔다.
    산문 규칙은 건너뛰어진다 — **파일을 여는 순간 출력이 나오게 한다.**
    """
    import sys
    d = os.path.abspath(base)
    for _ in range(6):                                    # 상위로 올라가며 과업 폴더를 찾는다
        w = os.path.join(d, "_작업")
        if os.path.isdir(w):
            miss = [n for f, n in _BATON if not os.path.exists(os.path.join(w, f))]
            if miss:
                print("\n" + "-" * 68, file=sys.stderr)
                print("-- 배턴이 없는 단계: %s" % " · ".join(miss), file=sys.stderr)
                print("--   %s" % w, file=sys.stderr)
                print("-- ④ 편집을 시작하기 전에 그 단계를 먼저 끝내라 (라우터 · 한 세션 한 구간)",
                      file=sys.stderr)
                print("-" * 68 + "\n", file=sys.stderr)
            return
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd


def load(base, sec="Contents/section0.xml"):
    """unpack 디렉토리를 연다. 문서를 바꿀 때마다 다시 부른다.

    ★ `sec` — **구역이 여럿인 문서**가 있다 (외부 기관 배포 양식이 대표: 참석자 명단 ·
      지급 서식 · 개인정보동의서가 각각 `section0/1/2`). 기본값은 예전 그대로다.
      다른 구역을 열면 `save()` 가 그 구역에 되쓴다 —
      **`pack.repack(..., also=("Contents/section1.xml",))` 로 함께 실어야 산출물에 남는다.**
    """
    global BASE, SEC, HDR, stree, sroot, htree, hroot, cps, pps, LOADED_FILE
    # ★ 2026-11-08 — `.hwpx` 파일 경로도 받는다(읽기·점검용). 임시 폴더에 풀고 그 폴더를 연다.
    #   save() 는 그 임시 폴더에 쓴다 — 산출물로 내려면 `pack.repack(원본, 새파일, BASE)` (빌드는 이 길을 안 쓴다)
    LOADED_FILE = None
    if os.path.isfile(base) and base.lower().endswith(".hwpx"):
        import tempfile
        import pack as _pack
        LOADED_FILE = os.path.abspath(base)
        tmpd = tempfile.mkdtemp(prefix="gongmun_load_")
        _pack.unpack(base, tmpd)
        base = tmpd
    BASE = base
    SEC, HDR = base + "/" + sec, base + "/Contents/header.xml"
    stree = etree.parse(SEC); sroot = stree.getroot()
    htree = etree.parse(HDR); hroot = htree.getroot()
    cps = hroot.find(".//" + QH("charProperties"))
    pps = hroot.find(".//" + QH("paraProperties"))
    _pid[0] = 3300000000
    _BOLD.clear()          # ★ 문서가 바뀌면 파생 스타일 캐시도 버린다
    _PLAIN.clear()         # 평문 쌍둥이 캐시 (_plain_id) — 볼드 캐시와 같은 이유로 비운다
    _bfcache.clear()       # borderFill 파생 캐시 (bf_mix)
    return base


open_doc = load


def _need():
    if sroot is None:
        raise RuntimeError("먼저 E.load('<unpack 디렉토리>') 를 부른다")


def live_cp(): _need(); return {c.get("id"): c for c in cps.findall(QH("charPr"))}
def live_pp(): _need(); return {p.get("id"): p for p in pps.findall(QH("paraPr"))}
def tables():  _need(); return list(sroot.iter(Q("tbl")))
def tops():    _need(); return [c for c in sroot if c.tag == Q("p")]


# ── hp:t 텍스트 입출력 (R10 · ④ §4.5) ───────────────────────
SPECIAL = {"fwSpace": "　", "nbSpace": " ", "tab": "\t", "lineBreak": "\n"}


def txt(t):
    """hp:t 안 fwSpace·tab·lineBreak를 문자로 되살려 전문을 반환.
       t.text 만 읽으면 첫 자식 앞에서 잘린다 — 공문 날짜·목차 번호가 여기 걸린다"""
    o = [t.text or ""]
    for c in t:
        o.append(SPECIAL.get(etree.QName(c).localname, ""))
        o.append(c.tail or "")
    return "".join(o)


def settext(t, s):
    """hp:t 내용 통째 교체. 자식을 지우지 않으면 옛 tail이 새 텍스트 뒤에 남는다"""
    for c in list(t): t.remove(c)
    t.text = s or None


def settext_fw(t, s):
    """settext 와 같되 U+3000 을 hp:fwSpace(**고정폭 빈칸**, Alt+Space) 요소로 되살린다 (④ §4.5).
       원본이 고정폭 빈칸을 쓰던 자리를 일반 공백으로 바꾸면 정렬이 깨진다.

       ★ 이름에 속지 않는다 — U+3000 의 이름은 「전각 공백」이지만 한글의 고정폭 빈칸은 **전각(1em)이 아니다.**
         렌더 실측(2026-11-08, 12pt): 고정폭 빈칸 ≈ 4px(0.25em) · 일반 빈칸 ≈ 8px(0.5em).
         그래서 일반 빈칸 1개 간격은 고정폭 빈칸 **2개**다. 양쪽 정렬에서 늘어나지 않는 것이 고정폭의 쓸모다"""
    # 2026-09-24: "\n" 도 <hp:lineBreak/> (Shift+Enter) 로 되살린다. txt() 가 lineBreak 를 "\n" 으로 읽으므로
    #   읽고 다시 쓸 때 손으로 나눈 줄이 raw 개행으로 깨지지 않는다 (② §4 규칙 3, ⑥ §6-9).
    # \u2605 3.2: "\t" \ub3c4 <hp:tab/> \ub85c \ub418\uc0b4\ub9b0\ub2e4. txt() \uac00 \ud0ed\uc744 "\t" \ub85c \uc77d\ub294\ub370 \uc4f8 \ub54c \uae00\uc790 \uadf8\ub300\ub85c \ub0a8\uaca8
    #   \uc77d\uace0 \ub2e4\uc2dc \uc4f0\ub294 \ubb38\ub2e8(autofix\u00b7set_para)\ub9c8\ub2e4 \ud0ed\uc774 \ub0a0 \uae00\uc790\uac00 \ub418\uc5b4 \uc904\ub9de\ucda4\uc774 \uae68\uc84c\ub2e4. \uc6d0\ub798 \ud0ed\uc758 \uc18d\uc131(\ub108\ube44\u00b7\ucc44\uc6c0\u00b7\uc885\ub958)\uc744 \uc787\ub294\ub2e4
    tab_attr = next((dict(c.attrib) for c in t if etree.QName(c).localname == "tab"), None)
    for c in list(t): t.remove(c)
    parts = re.split("([\u3000\n\t])", s or "")
    t.text = parts[0] or None
    for i in range(1, len(parts), 2):
        tag = {"\u3000": "fwSpace", "\n": "lineBreak", "\t": "tab"}[parts[i]]
        e = etree.SubElement(t, Q(tag), **(tab_attr or {}) if tag == "tab" else {}); e.tail = parts[i + 1] or None


def raw(p):
    """문단의 **직속** 텍스트. p.iter() 로 읽으면 표 셀 텍스트까지 섞여
       '표 + 직속 텍스트' 문단을 구분할 수 없다 (③ §1)"""
    return "".join(txt(t) for r in p.findall("hp:run", NS)
                   for t in r.findall("hp:t", NS))


def raw_all(p): return "".join(txt(t) for t in p.iter(Q("t")))   # 표 안까지


# ── 누름틀 표식 제거 (R11 · ④ §4.6) ────────────────────────
def strip_fields(el):
    """복제본에서 hp:fieldBegin / hp:fieldEnd 를 제거한다.
       ★ 이 둘은 문서에서 짝이 맞아야 한다. 문단·행을 deepcopy 하면 끝 표식이
         함께 복제돼 짝이 어긋나고, XML은 유효한데 **한글이 파일을 열지 못한다.**
         공문의 붙임 문단에 'CLICK_HERE 본문' 누름틀의 끝 표식이 든 것이 전형."""
    n = 0
    for ctrl in list(el.iter(Q("ctrl"))):
        for f in list(ctrl):
            if etree.QName(f).localname in ("fieldBegin", "fieldEnd"):
                ctrl.remove(f); n += 1
        if len(ctrl) == 0:
            par = ctrl.getparent()
            if par is not None: par.remove(ctrl)
    return n



def _swap(tmp, path):
    """임시 파일을 제자리에 앉힌다.

    ★ 지우기가 막힌 마운트(클라우드↔기기 다리)에서는 `os.replace` 가
      **덮어쓸 대상을 지우지 못해** PermissionError 로 죽는다. 그때는 **원본 파일에 바로 쓴다** —
      내용은 이미 메모리에 다 있고, 대장은 실행 전에 백업을 뜬다.
    """
    try:
        os.replace(tmp, path)
        return "replace"
    except (PermissionError, OSError):
        with open(tmp, "rb") as r, open(path, "wb") as w:
            w.write(r.read())
        try:
            os.remove(tmp)
        except OSError:
            pass
        return "inplace"

SECTION_RE = re.compile(r"Contents/section\d+\.xml$")


def defield_file(path):
    """파일 하나에서 누름틀을 걷어낸다 — **본문 구역만 갈아끼우는 수술** (2026-08-22).

    ★ 왜 통째로 unpack 하지 않나 — 레퍼런스에는 사진이 든 30MB 짜리가 섞여 있다.
      풀었다 다시 묶으면 엔트리 구성·압축방식이 조용히 달라지고(R13-2) 시간도 오래 걸린다.
      누름틀은 `Contents/section*.xml` 안에만 있으므로 **그 엔트리만** 다시 쓴다.

    돌려주는 것은 걷어낸 표식 수. 0 이면 파일을 건드리지 않는다.
    """
    import zipfile
    src = zipfile.ZipFile(path)
    infos = src.infolist()
    data = {i.filename: src.read(i.filename) for i in infos}
    src.close()
    n = 0
    for name in list(data):
        if not SECTION_RE.match(name):
            continue
        root = etree.fromstring(data[name])
        k = strip_fields(root)
        if k:
            n += k
            data[name] = etree.tostring(root, xml_declaration=True,
                                        encoding="UTF-8", standalone=True)
    if not n:
        return 0
    tmp = path + ".defield.tmp"
    with zipfile.ZipFile(tmp, "w") as z:
        for i in infos:
            zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            zi.compress_type = i.compress_type        # ★ mimetype 은 STORED — OPC 규약
            zi.external_attr = i.external_attr
            z.writestr(zi, data[i.filename])
    _swap(tmp, path)
    return n


def has_field(el):
    """이 문단·행에 누름틀 표식이 있는가 — 삭제·복제 전에 확인"""
    return el.find(".//hp:fieldBegin", NS) is not None or el.find(".//hp:fieldEnd", NS) is not None


BODY_FIELD = "본문"      # ★ 짝 검사에서 제외한다 — 아래 field_pairs 주석


def field_pairs(x=None):
    """(begin 수, end 수). 짝이 맞아야 하는 것만 센다.
       ★ 여는 태그만 센다 — </hp:fieldBegin> 를 함께 세면 정상 문서가 불일치로 잡힌다
       ★ name="본문" 은 제외한다. 한글이 fieldEnd 없이 저장하는 형태다.
         실측 35개 파일 — name="" 40:40 ✅ · name="_top" 4:4 ✅ · name="본문" **65:14**.
         사람이 한글로 만들어 정상 개방되는 문서도 전부 이 모양이다.
         포함해서 세면 정상 문서가 불일치로 잡혀 save() 가 막힌다"""
    if x is None: _need(); x = etree.tostring(sroot, encoding="unicode")
    at = lambda t: dict(re.findall(r'([\w:]+)="([^"]*)"', t))   # noqa: E731
    bg = [at(m.group(0)) for m in re.finditer(r'<\w+:fieldBegin\b[^>]*?>', x)]
    nm = {a.get("id"): a.get("name", "") for a in bg}
    b = sum(1 for a in bg if a.get("name", "") != BODY_FIELD)
    e = sum(1 for a in (at(m.group(0)) for m in re.finditer(r'<\w+:fieldEnd\b[^>]*?>', x))
            if nm.get(a.get("beginIDRef"), "") != BODY_FIELD)
    return b, e


def check_fields():
    """저장 직전 짝 검증. 불일치면 파일이 열리지 않는다 (R11).
       ★ 레퍼런스 자체가 이미 안 맞는 경우가 있다 — 그때는 절대 일치가 아니라
         '원본 대비 불변'을 기준으로 삼고 이 함수를 우회한다"""
    b, e = field_pairs()
    if b != e: raise SystemExit("❌ 누름틀 짝 불일치 begin=%d end=%d — R11" % (b, e))
    return b


def newid():
    _pid[0] += 1; return str(_pid[0])


def strip_ls(el):
    for ls in list(el.iter(Q("linesegarray"))): ls.getparent().remove(ls)


# ── 문단·셀 쓰기 ────────────────────────────────────────────
def set_para(p, text):
    """문단 텍스트 교체 — 첫 run 서식 유지. 선행 공백은 호출부에서 붙인다.
       누름틀 표식이 든 run 은 지우지 않는다 — 지우면 짝이 깨진다 (R11)"""
    strip_ls(p)
    runs = p.findall("hp:run", NS)
    if not runs: return p
    for x in runs[1:]:
        if has_field(x): continue
        p.remove(x)
    r = runs[0]
    for t in r.findall("hp:t", NS)[1:]: r.remove(t)
    t = r.find("hp:t", NS)
    if t is None: t = etree.SubElement(r, Q("t"))
    # ★ 2026-11-08 — 엔진이 **쓰는** 글만: 기호 글머리 바로 뒤 일반 빈칸 → 고정폭 빈칸 2개 (bullet_gap · B-1).
    #   양쪽 정렬에서 「❍ 」 뒤 빈칸이 줄마다 늘어났다. 손대지 않은 문단은 save() 가 바꾸지 않는다
    settext_fw(t, bullet_gap(text) if BULLET_GAP else text)   # ★ 자식 제거 포함 (R10) · U+3000 → <hp:fwSpace/>
    p.set("id", newid()); return p


def set_para_all(p, text, fw=True):
    """문단 안의 hp:t 를 전부 훑어 첫 것에 쓰고 나머지는 지운다.
       ★ 공문 첫 문단처럼 '표 + 누름틀 run + 직속 텍스트'가 한 문단에 있을 때,
         set_para 는 누름틀 run 을 보존하느라 그 run 의 옛 텍스트를 남긴다 —
         결과적으로 새 문장 뒤에 옛 문장이 그대로 따라붙는다."""
    strip_ls(p); tgt = None
    for r in p.findall("hp:run", NS):
        for t in r.findall("hp:t", NS):
            if tgt is None: tgt = t
            else: r.remove(t)
    if tgt is None: return p
    (settext_fw if fw else settext)(tgt, text)
    return p


def set_cell_text(tc, text, fw=True):
    """셀의 hp:t 텍스트만 교체 — ctrl(누름틀)을 건드리지 않는다 (④ §4.6).
       set_cell 은 문단을 다시 만들므로 셀에 걸린 누름틀이 사라진다"""
    ts = [t for t in tc.iter(Q("t"))]
    if not ts: raise KeyError("셀에 hp:t 가 없다")
    (settext_fw if fw else settext)(ts[0], text)
    for t in ts[1:]: t.getparent().remove(t)
    for p in tc.find("hp:subList", NS).findall("hp:p", NS): strip_ls(p)


def replace_text(old, new, count=None):
    """문서 전체(본문·표 칸)에서 `old` 글을 `new` 로 — 글 조각(hp:t) 하나 안에 있는 것만.

    ★ 3.2 — 서식 입히기 뒤 남은 틀 칸(기관명 자리 · 표지 날짜)을 표 번호 없이 고칠 때 쓴다.
      한 군데도 못 찾으면 멈춘다(R2 — 조용한 헛손질을 막는다). 돌려주는 값: 바꾼 조각 수
    """
    _need()
    n = 0
    for t in list(sroot.iter(Q("t"))):
        s = txt(t)
        if old in s:
            settext_fw(t, s.replace(old, new))
            n += 1
            if count and n >= count:
                break
    if not n:
        raise KeyError("replace_text — %r 를 못 찾았다 (글 조각 하나 안에 통째로 있어야 한다)" % old)
    return n


def clone_para(tpl, text=None):
    """문단 복제. ★ deepcopy 직후 반드시 strip_fields (R11)"""
    p = copy.deepcopy(tpl); strip_ls(p); strip_fields(p); p.set("id", newid())
    if text is not None: set_para(p, text)
    return p


def clone_row(tr):
    """표 행 복제. 셀 안에 누름틀이 걸린 양식 표가 흔하다 (R11)"""
    n = copy.deepcopy(tr); strip_ls(n); strip_fields(n); return n


def set_cell(tc, lines, ppr=None, cpr=None):
    """셀 내용 교체. lines는 줄바꿈이 아니라 문단 분할 — SQUEEZE 셀에서 줄 수를 정하는
       유일한 수단이다(ref-spec §4). 첫 문단을 틀로 복제하고 그림은 제거.
       ★ 셀에 누름틀이 걸려 있으면 사라진다 — 그런 셀은 set_cell_text 를 쓴다"""
    sub = tc.find("hp:subList", NS); ps = sub.findall("hp:p", NS)
    tpl = copy.deepcopy(ps[0]); strip_ls(tpl); strip_fields(tpl)      # ★ R11
    for x in tpl.findall("hp:run", NS)[1:]: tpl.remove(x)
    run = tpl.find("hp:run", NS)
    for t in run.findall("hp:t", NS)[1:]: run.remove(t)
    if run.find("hp:t", NS) is None: etree.SubElement(run, Q("t"))
    for pic in list(run.iter(Q("pic"))): pic.getparent().remove(pic)
    for p in ps: sub.remove(p)
    sub.set("vertAlign", sub.get("vertAlign") or "CENTER")
    for ln in (lines if lines else [""]):
        np = copy.deepcopy(tpl); np.set("id", newid())
        if ppr: np.set("paraPrIDRef", str(ppr))
        if cpr: np.find("hp:run", NS).set("charPrIDRef", str(cpr))
        settext(np.find("hp:run", NS).find("hp:t", NS), ln)      # ★ R10
        sub.append(np)


def rows(ti): return tables()[ti].findall("hp:tr", NS)


def cell_at(ti, row, col_addr):
    rs = rows(ti)
    if row >= len(rs): raise IndexError("T%d 행 %d 없음 (총 %d행)" % (ti, row, len(rs)))
    for tc in rs[row].findall("hp:tc", NS):
        if int(tc.find("hp:cellAddr", NS).get("colAddr")) == col_addr: return tc
    have = [tc.find("hp:cellAddr", NS).get("colAddr") for tc in rs[row].findall("hp:tc", NS)]
    raise KeyError("T%d r%d colAddr=%d 없음 (있는 것: %s)" % (ti, row, col_addr, have))


def put(ti, row, spec):
    """spec: {colAddr: 값}. 없는 주소면 예외 → 조용한 오작동 방지 (R2)"""
    rs = rows(ti)
    if row >= len(rs): raise IndexError("T%d 행 %d 없음 (총 %d행)" % (ti, row, len(rs)))
    found = set()
    for tc in rs[row].findall("hp:tc", NS):
        ca = int(tc.find("hp:cellAddr", NS).get("colAddr"))
        if ca in spec:
            v = spec[ca]; set_cell(tc, v if isinstance(v, list) else [v]); found.add(ca)
    miss = set(spec) - found
    if miss:
        have = [tc.find("hp:cellAddr", NS).get("colAddr") for tc in rs[row].findall("hp:tc", NS)]
        raise KeyError("T%d r%d — 없는 colAddr %s (있는 것: %s)" % (ti, row, sorted(miss), have))


def drop(idxs):
    """최상위 문단 일괄 삭제. 모든 교체가 끝난 뒤 한 번만 (④ §4.2).
       ★ 누름틀 표식이 든 문단은 지우지 않는다 (R11) — 텍스트만 비운다"""
    ps = tops()
    for i in sorted(idxs, reverse=True):
        if has_field(ps[i]):
            raise SystemExit("❌ p%d 에 누름틀 표식이 있다 — 지우면 짝이 깨진다 (R11)" % i)
        sroot.remove(ps[i])


# ── 셀 폭 계산 (ref-spec §1·§4) ─────────────────────────────
def ems(t):
    """전각 1.0 / 반각 0.5 — 실측 확정. 전부 1.0으로 세면 숫자 셀에서 과검출된다.
       ★ 3.2 — U+3000 은 엔진에서 고정폭 빈칸(fwSpace)이다: 0.25 (em_of·settext_fw 실측과 같게). 1.0 으로 세면
         「일\u3000\u3000시」 같은 이름표 폭을 네 배로 잡아 칸 넘침을 거짓으로 잡았다"""
    return sum(0.25 if c == "\u3000" else 1.0 if unicodedata.east_asian_width(c) in ("W", "F") else 0.5 for c in t)


def fitcheck(tc, text, cpr=None):
    """이 텍스트가 셀 한 줄에 들어가는가. 1.0 초과면 SQUEEZE에서 압축, 1.4 초과면 겹침"""
    mg = tc.find("hp:cellMargin", NS)
    avail = int(tc.find("hp:cellSz", NS).get("width")) - int(mg.get("left")) - int(mg.get("right"))
    run = tc.find(".//hp:run", NS)
    c = live_cp().get(str(cpr) if cpr else run.get("charPrIDRef"))
    if c is None: return None
    ra = c.find(QH("ratio")); sp = c.find(QH("spacing"))
    w = int(c.get("height")) * (int(ra.get("hangul")) / 100 if ra is not None else 1) \
        * (1 + (int(sp.get("hangul")) / 100 if sp is not None else 0))
    return ems(text) * w / avail


def set_linewrap(tbl, mode="BREAK"):
    """내가 텍스트를 채운 표에 한해 전환한다. 원본 그대로 두는 표는 건드리지 않는다"""
    n = 0
    for sub in tbl.iter(Q("subList")):
        if sub.get("lineWrap") != mode: sub.set("lineWrap", mode); n += 1
    return n


# ── 장 헤더바 · 글자 크기 · 강조 (R14 · ④ §4.7 · ref-spec §5·§6) ──
HDR_NUM, HDR_GAP, HDR_MIN, HDR_FILL = 2546, 637, 9940, 0.80


INHERIT = 4294967295          # 0xFFFFFFFF — 「표 기본값을 따른다」는 마커


def cell_margin(tc):
    """셀 안여백 (좌, 우). 0xFFFFFFFF 는 값이 아니라 **상속 마커**다.

    ★ 실측 2026-08-16 — 레퍼런스 1,358개 안에서 이 마커를 단 셀이 **38,990개**.
      숫자로 빼면 가용폭이 -42억이 되어 `fitcheck` 가 모든 셀을 넘침으로 잡는다.
      표의 `hp:inMargin` 으로 되돌리고, 그것도 없으면 관행값(510/510)을 쓴다.
    """
    mg = tc.find("hp:cellMargin", NS)
    ml = int(mg.get("left")) if mg is not None else INHERIT
    mr = int(mg.get("right")) if mg is not None else INHERIT
    if ml >= INHERIT or mr >= INHERIT:
        tb = next((a for a in tc.iterancestors() if a.tag == Q("tbl")), None)
        im = tb.find("hp:inMargin", NS) if tb is not None else None
        dl = int(im.get("left")) if im is not None else 510
        dr = int(im.get("right")) if im is not None else 510
        if ml >= INHERIT: ml = dl
        if mr >= INHERIT: mr = dr
    return ml, mr


def _cellw(tc, cpr=None):
    """(가용폭, 글자폭, 좌여백, 우여백)"""
    ml, mr = cell_margin(tc)
    run = tc.find(".//hp:run", NS)
    c = live_cp().get(str(cpr) if cpr else run.get("charPrIDRef"))
    ra = c.find(QH("ratio")); sp = c.find(QH("spacing"))
    w = int(c.get("height")) * (int(ra.get("hangul")) / 100 if ra is not None else 1) \
        * (1 + (int(sp.get("hangul")) / 100 if sp is not None else 0))
    return int(tc.find("hp:cellSz", NS).get("width")) - ml - mr, w, ml, mr


def set_section_header(tbl, num, title):
    """장 헤더바(1행 3열)의 번호·제목을 바꾸고 c2 폭과 표 폭을 다시 계산한다.
       제목만 갈아끼우고 폭을 두면 넘치거나 남는다 — R14"""
    tcs = tbl.findall("hp:tr", NS)[0].findall("hp:tc", NS)
    if len(tcs) < 3: raise ValueError("장 헤더바가 아니다 (1행 3열이어야 함)")
    set_cell(tcs[0], [num]); set_cell(tcs[2], [title])
    _, w, ml, mr = _cellw(tcs[2])
    c2 = max(HDR_MIN, round(ems(title) * w / HDR_FILL) + ml + mr)
    tcs[0].find("hp:cellSz", NS).set("width", str(HDR_NUM))
    tcs[1].find("hp:cellSz", NS).set("width", str(HDR_GAP))
    tcs[2].find("hp:cellSz", NS).set("width", str(c2))
    tbl.find("hp:sz", NS).set("width", str(HDR_NUM + HDR_GAP + c2))
    return c2


def body_height():
    """표 밖 본문의 최빈 글자 크기(1/100pt). 공문 표를 1pt 줄일 때의 기준

    ★ 2.32.2 — 표 안 run 을 `id()` 로 가렸는데, lxml 의 요소 객체는 붙잡지 않으면 그때그때 새로 생겨 id 가 다시 쓰인다.
      그래서 표 글자가 섞여 셌다(편집 보고 · 2.32.1 시험). 조상에 표가 있는지로 가린다."""
    _need()
    cnt = Counter(); cp = live_cp()
    for r in sroot.iter(Q("run")):
        if next(r.iterancestors(Q("tbl")), None) is not None: continue
        v = "".join(txt(t) for t in r.findall("hp:t", NS)).strip()
        c = cp.get(r.get("charPrIDRef"))
        if v and c is not None: cnt[int(c.get("height"))] += 1
    return cnt.most_common(1)[0][0] if cnt else None


def shrink_table_font(tbl, height=None):
    """공문 내용 표의 글자를 본문 −1pt로. 두문·결재란에는 쓰지 않는다 (ref-spec §6-1)"""
    h = height or (body_height() - 100)
    cp = live_cp(); seen = {}; n = 0
    for r in tbl.iter(Q("run")):
        cid = r.get("charPrIDRef"); c = cp.get(cid)
        if c is None or int(c.get("height")) == h: continue
        if cid not in seen: seen[cid] = derive_charpr(cid, height=h)
        r.set("charPrIDRef", seen[cid]); n += 1
    return n


def _bold_id(cid):
    """볼드 쌍둥이 charPr — 원본 정의를 고치지 않고 더한다 (R3).
       캐시는 모듈 전역이고 load() 가 비운다 — 옛 기본인자 캐시는 문서가 바뀌어도 남았다"""
    cid = str(cid)
    if cid in _BOLD: return _BOLD[cid]
    live = live_cp(); src = live.get(cid)
    if src is None: raise KeyError("charPr %s 없음" % cid)
    if src.find(QH("bold")) is not None: _BOLD[cid] = cid; return cid
    nc = copy.deepcopy(src); nid = str(max(int(k) for k in live) + 1); nc.set("id", nid)
    it = nc.find(QH("italic"))
    nc.insert(list(nc).index(it) if it is not None else len(nc), etree.Element(QH("bold")))
    cps.append(nc); cps.set("itemCnt", str(len(cps.findall(QH("charPr")))))
    _BOLD[cid] = nid; return nid


def bold_runs(el):
    """el 안 텍스트 run 을 전부 볼드로 (ref-spec §6-2)"""
    n = 0
    for r in el.iter(Q("run")):
        if not "".join(txt(t) for t in r.findall("hp:t", NS)).strip(): continue
        r.set("charPrIDRef", _bold_id(r.get("charPrIDRef"))); n += 1
    return n


def bold_header_row(tbl): return bold_runs(tbl.findall("hp:tr", NS)[0])


def _cpsig(c, drop_bold=False):
    """charPr 동일성 서명 — id 를 뺀 속성과 자식. 평문 쌍둥이 재사용 판정에 쓴다"""
    a = {k: v for k, v in c.attrib.items() if k != "id"}
    kids = [(etree.QName(k).localname, tuple(sorted(k.attrib.items()))) for k in c
            if not (drop_bold and etree.QName(k).localname == "bold")]
    return (tuple(sorted(a.items())), tuple(kids))


def _plain_id(cid):
    """평문 쌍둥이 charPr — `_bold_id` 의 역. 원본 정의를 고치지 않고 더한다 (R3).

    ★ 같은 정의의 평문이 이미 있으면 **그것을 재사용한다.** 볼드를 입힌 자리에는
      원래 평문 charPr 이 그대로 남아 있는 것이 보통이라 대개 여기서 걸린다.
      재사용이 없으면 교정을 돌릴 때마다 `header.xml` 의 charPr 이 늘어난다
      (`bf_mix` 가 borderFill 에서 같은 이유로 겪은 일이다).
    """
    cid = str(cid)
    if cid in _PLAIN: return _PLAIN[cid]
    live = live_cp(); src = live.get(cid)
    if src is None: raise KeyError("charPr %s 없음" % cid)
    if src.find(QH("bold")) is None: _PLAIN[cid] = cid; return cid
    want = _cpsig(src, drop_bold=True)
    for k, c in live.items():
        if c.find(QH("bold")) is None and _cpsig(c) == want:
            _PLAIN[cid] = k; return k
    nid = derive_charpr(cid)                       # 복제 — header 의 기존 정의는 그대로
    nc = live_cp()[nid]
    b = nc.find(QH("bold"))
    if b is not None: nc.remove(b)
    _PLAIN[cid] = nid; return nid


def plain_runs(el):
    """el 안 텍스트 run 의 볼드를 벗긴다 — `bold_runs` 의 역 (중첩표 안은 제 차례에 따로 본다)"""
    n = 0
    for r in _own_runs(el):
        old = r.get("charPrIDRef"); new = _plain_id(old)
        if new != old: r.set("charPrIDRef", new); n += 1
    return n


INDEX_HDR = ("연번", "번호", "순번", "No", "no", "NO", "번호순")


def is_label_column(tbl, col_addr=0):
    """첫 열이 라벨인가, 일련번호인가. 명단·목록표의 연번 열은 볼드 대상이 아니다"""
    tcs = tbl.findall("hp:tr", NS)[0].findall("hp:tc", NS)
    for tc in tcs:
        if int(tc.find("hp:cellAddr", NS).get("colAddr")) != col_addr: continue
        v = "".join(txt(y) for y in tc.iter(Q("t"))).strip()
        return v not in INDEX_HDR
    return False


def bold_column(tbl, col_addr=0, only_label=True):
    """라벨 열만 볼드. only_label=True 면 머리행이 '연번'류인 표는 건너뛴다 (ref-spec §6-2)"""
    if only_label and not is_label_column(tbl, col_addr): return 0
    n = 0
    for tr in tbl.findall("hp:tr", NS)[1:]:
        for tc in tr.findall("hp:tc", NS):
            if int(tc.find("hp:cellAddr", NS).get("colAddr")) == col_addr: n += bold_runs(tc)
    return n


def set_para_bold_label(p, label, rest, lead=""):
    """'1. 검토주체: 수행기관…' 에서 라벨만 볼드. run 을 둘로 나눈다.
       lead 는 마커·선행 공백('  1. ') — 볼드에서 뺀다"""
    strip_ls(p)
    runs = [r for r in p.findall("hp:run", NS) if r.find("hp:tbl", NS) is None]
    if not runs: return p
    for x in runs[1:]: p.remove(x)
    r0 = runs[0]
    plain = r0.get("charPrIDRef")      # ★ 볼드로 바꾸기 전에 원래 id 를 잡아둔다.
                                       #   runs[0] 은 r0 그 자체라, 뒤에서 다시 읽으면 볼드 id 가 나온다
    for t in r0.findall("hp:t", NS)[1:]: r0.remove(t)
    t0 = r0.find("hp:t", NS)
    if t0 is None: t0 = etree.SubElement(r0, Q("t"))
    # ★ 3.2 — lead(글머리·앞 빈칸)는 **보통 글씨**로 따로 둔다. 전에는 lead + label 을 한 run 에 써 □ 까지 굵었다.
    #   글은 settext_fw 로 — 고정폭 빈칸·탭·줄바꿈을 요소로 되살린다(settext 는 글자 그대로 남겼다)
    bare = copy.deepcopy(r0)
    for c in list(bare):
        if etree.QName(c).localname != "t":
            bare.remove(c)                               # 뒤 run 에 secPr·ctrl 이 복제되지 않게
    segs = ([(lead, plain)] if lead else []) + [(label, _bold_id(plain)), (rest, plain)]
    settext_fw(t0, segs[0][0]); r0.set("charPrIDRef", segs[0][1])
    prev = r0
    for text_, cp in segs[1:]:
        rn = copy.deepcopy(bare); rn.set("charPrIDRef", cp)
        settext_fw(rn.find("hp:t", NS), text_)
        prev.addnext(rn); prev = rn
    p.set("id", newid()); return p


# ── 스타일 파생 (header를 고치지 않고 더한다) ───────────────
def derive_charpr(src_id, height=None, ratio=None, spacing=None, black=False, bold=None):
    """기존 charPr을 복제해 일부만 바꾼 쌍둥이. 위계용 크기·축소·예시서식 제거에 공용
    bold — None 그대로 · False 굵게 뺌 · True 굵게 넣음 (2026-11-09)"""
    live = live_cp(); src = live.get(str(src_id))
    if src is None: raise KeyError("charPr %s 없음 — 현재 값을 읽어서 넘길 것 (R3)" % src_id)
    nc = copy.deepcopy(src); nid = str(max(int(k) for k in live) + 1); nc.set("id", nid)
    if bold is False:
        for b in nc.findall(QH("bold")):
            nc.remove(b)
    elif bold is True and nc.find(QH("bold")) is None:
        etree.SubElement(nc, QH("bold"))
    if height: nc.set("height", str(int(height)))
    if black:
        nc.set("textColor", "#000000")
        it = nc.find(QH("italic"))
        if it is not None: nc.remove(it)
    for tag, val in ((QH("ratio"), ratio), (QH("spacing"), spacing)):
        if val is None: continue
        e = nc.find(tag)
        if e is not None:
            for k in ("hangul", "latin", "hanja", "japanese", "other", "symbol", "user"): e.set(k, str(val))
    cps.append(nc); cps.set("itemCnt", str(len(cps.findall(QH("charPr")))))
    return nid


def unitchar_switch(sw):
    """이 `hp:switch` 가 2016 HwpUnitChar 단위계 분기인가 — 그때만 `hp:default` 가 두 배다.

    실측 2026-08-16 (폴더 안 hwpx 1,464개 · HwpUnitChar switch 든 paraPr 70,293개) —
    `hp:default` 의 margin 값 = `hp:case` 값 × 2 가 **61,638건 중 61,638건(100%)**.
    예외는 case 0 → default 1 (반올림) 712건뿐. lineSpacing 은 양쪽이 늘 같다.
    """
    if sw is None or sw.tag != Q("switch"):
        return False
    for ca in sw.findall(Q("case")):
        if "HwpUnitChar" in (ca.get("{%s}required-namespace" % HP) or ""):
            return True
    return False


def derive_parapr(src_id, left=None, intent=None, align=None, keep_next=None):
    """paraPr 쌍둥이. margin은 hp:switch 안에 두 벌 있으므로 iter로 전부 고친다"""
    live = live_pp(); src = live.get(str(src_id))
    if src is None: raise KeyError("paraPr %s 없음" % src_id)
    np = copy.deepcopy(src); nid = str(max(int(k) for k in live) + 1); np.set("id", nid)
    if left is not None or intent is not None:
        if not list(np.iter(QH("margin"))):
            raise ValueError(
                "paraPr %s 에 margin 이 없다 — 값을 넣어도 반영되지 않는다. "
                "복제원의 문단모양을 확인하라 (조용한 실패 방지 · 2026-08-17)" % src_id)
        # ★★ 양쪽에 같은 값을 쓰면 안 된다 (unitchar_switch 참고).
        #    한글 2024 는 case 를, 2020 초기 빌드(형식 1.2)는 default 를 읽는다 — 어긋나면
        #    판(2020·2024)마다 들여쓰기가 다르게 보인다 (hwp/references/1-hwpx.md §15-2).
        # ★★ switch 없는 **직속 margin**(형식 1.2 문서)도 ×2 단위다 — 교차 렌더 E
        #    (직속 7200 = 반 인치, 두 판 공통). 2.23.0 까지 ×1 로 써서 1.2 복제원이면
        #    행잉 인덴트·여백이 절반으로 들어갔다 (2026-10-11 정정).
        for mg in np.iter(QH("margin")):
            par = mg.getparent()
            mul = 2 if (par is not None and (par.tag == QH("paraPr") or (
                        par.tag == Q("default") and unitchar_switch(par.getparent())))) else 1
            for ch in mg:
                tag = ch.tag.split("}")[-1]
                if   tag == "left"   and left   is not None: ch.set("value", str(int(left) * mul))
                elif tag == "intent" and intent is not None: ch.set("value", str(int(intent) * mul))
    if align is not None:
        a = np.find(QH("align"))
        if a is not None: a.set("horizontal", align)
    if keep_next is not None:
        bs = np.find(QH("breakSetting"))
        if bs is not None: bs.set("keepWithNext", "1" if keep_next else "0")
    pps.append(np); pps.set("itemCnt", str(len(pps.findall(QH("paraPr")))))
    return nid


#   ★ 2026-11-08 — 기호 글꼴 글머리(❍ = U+F06D 등 사용자 영역 U+F000~F0FF)가 빠져 있어 hang()·자동 교정이
#     기결재 과업지시서의 ❍ 문단을 통째로 못 봤다. 흔한 기호 글머리를 함께 넣는다
BULLETS = "-·※○◦□▪●◎■◆◇❍•▫\uf06c\uf06d\uf06e\uf06f\uf070\uf071\uf075\uf0a7\uf0a8\uf0d8\uf0fc"
_NUM_HEAD = r'(?:[가-힣]\.|[0-9]+\)|[0-9]+\.|\([0-9]+\)|[가-힣]\))'
_HANG_HEAD = re.compile(r'^([ \u3000]*)((?:' + _NUM_HEAD[3:-1] + r'|[' + re.escape(BULLETS) +
                        r'\uf000-\uf0ff])[ \u3000]*)')
_SYM_BULLET = re.compile("[\uf000-\uf0ff❍○◦□▪●◎■◆◇•▫]")


def glyph_w(s, pt=1200):
    """문자열의 글자폭(HWPUNIT). 한글·전각 = pt, 영숫자·반각 = pt/2 (③ 실측)"""
    return sum(pt if ord(c) > 0x2000 or '\uac00' <= c <= '\ud7a3' else pt // 2 for c in s)


# ── 글머리 폭 — 렌더 실측 모형 (2026-11-08) ────────────────────────────────
#   em = 글자 크기 × 한글 장평. 폭 = Σ(글자별 em 계수) × em × (1 + 자간/100) × (굵게면 1.02)
#   계수는 두 판 렌더로 잰 값이다 (references/ref-engine.md · hwp/references/0-pitfalls.md).
#     일반 빈칸 0.5 · 고정폭 빈칸 0.25 · 기호 글머리(❍ 등) 0.98 · 한글·전각 1.0 · 영숫자·반각 0.5
#   실측 맞춤(기결재 과업지시서 복제원, 96dpi · 오차 1px=75 HU 안):
#     12pt 자간 0  앞 빈칸 3 + ❍ + 고정폭 2 = 3555   ·  12pt 자간 −6 = 3333   ·  12pt 굵게 = 3630
#     10pt 표      ❍ + 고정폭 1 = 1280                ·  ❍ + 고정폭 2 = 1510
#   번호 글머리(2026-11-08 두 판 재측정 · 한글 2020 11.0.0.2129 · 2024 13.0.0.711, 12pt 자간 0):
#     넘어간 줄 x = 문단 왼쪽 + |intent| — **앞 빈칸까지 넣어야 맞는다**(빼면 「  가. 」 −10px · 「    1) 」 −28px)
#     숫자 0.55 · 마침표·쉼표 0.25 · 괄호 0.33. 고정폭 빈칸 뒤면 9벌 모두 ±2px 안
#     (「1.」 −2 · 「  가.」 +1 · 「    1)」 +1 · 「      (1)」 −1 · 「    가)」 0 · 「12.」 −1).
#     **일반 빈칸 뒤면 양쪽 정렬이 그 빈칸을 줄여(최소 공백 25%) +2~3px 남는다** — align_hangs(numbered=True)
EM = {" ": 0.5, "\u3000": 0.25, ".": 0.25, ",": 0.25, ")": 0.33, "(": 0.33}
EM_SYM, EM_FULL, EM_HALF, EM_DIGIT, BOLD_K = 0.98, 1.0, 0.5, 0.55, 1.02


def em_of(c):
    if c in EM:
        return EM[c]
    if _SYM_BULLET.match(c):
        return EM_SYM
    if c.isdigit():
        return EM_DIGIT
    if ord(c) > 0x2000 or '\uac00' <= c <= '\ud7a3':
        return EM_FULL
    return EM_HALF


def run_metrics(p, default=1200):
    """(em HU, 자간 %, 굵게) — 문단 첫 텍스트 run 의 글자 모양.
    ★ 2026-11-09 — **글자가 든** 첫 run 이다. 빈 `hp:t` 만 든 run(자간 0)이 앞에 있는 문단에서 본문 run(자간 −3)
      대신 그것을 읽어 내어쓰기가 128 HU(약 2px) 커졌다(과업지시서 실측 +3px)."""
    r = next((x for x in p.findall("hp:run", NS) if any(txt(t) for t in x.findall("hp:t", NS))), None)
    cp = live_cp().get(r.get("charPrIDRef")) if r is not None else None
    if cp is None:
        return default, 0, False
    h = int(cp.get("height") or default)
    ra = cp.find(QH("ratio"))
    em = h * int(ra.get("hangul", 100)) // 100 if ra is not None else h
    sp = cp.find(QH("spacing"))
    return em, (int(sp.get("hangul", 0)) if sp is not None else 0), cp.find(QH("bold")) is not None


def head_w(head, p=None, em=None, spacing=0, bold=False):
    """글머리 묶음(앞 빈칸 + 글머리 + 뒤 빈칸)의 폭(HU) — 실측 모형."""
    if p is not None and em is None:
        em, spacing, bold = run_metrics(p)
    em = em or 1200
    w = sum(em_of(c) for c in head) * em * (1 + spacing / 100.0)
    return int(round(w * (BOLD_K if bold else 1.0)))


def run_pt(p, default=1200):
    """문단 첫 글자의 전각 폭(HWPUNIT) — 글자 크기 × 한글 장평. charPr 를 못 읽으면 12pt.

    ★ 2026-10-11 — `hang()` 이 늘 12pt 로 재서, 10pt 줄(※ 주석·표 밖 작은 글씨)에서는 둘째 줄이
      본문보다 6px 오른쪽으로 밀렸다(두 판 렌더 실측). 12pt·장평 100 문단은 값이 같다.
    """
    r = p.find("hp:run", NS)
    cp = live_cp().get(r.get("charPrIDRef")) if r is not None else None
    if cp is None:
        return default
    h = int(cp.get("height") or default)
    ra = cp.find(QH("ratio"))
    return h * int(ra.get("hangul", 100)) // 100 if ra is not None else h


def hang(p, pt=None, min_len=40):
    """항목 문단에 **행잉 인덴트**를 준다 — 둘째 줄부터 첫 줄 본문 시작점에 맞춘다.

    ★ 왜 필요한가 — 이 기관 결재본은 글머리를 문단모양이 아니라 **텍스트 앞 공백**으로 만든다.
      그래서 `left=intent=0` 이고, 한 줄로 끝나는 문단만 있던 탓에 결함이 드러나지 않았다.
      두 줄로 넘어가는 순간 둘째 줄이 왼쪽 끝으로 튀어나온다 (2026-08-17 사람이 잡은 결함).

    ★★ 값 — `left = 0` · `intent = -(앞 빈칸 + 글머리 + 뒤 빈칸 폭)` — **2026-11-08 두 판 재측정으로 바뀌었다.**
      한글은 넘어간 줄을 「문단 왼쪽 + |intent|」에 놓는다(한글 2020·2024 같다). 첫 줄 본문은 앞 빈칸 뒤에서
      시작하므로 앞 빈칸을 빼면 그만큼 왼쪽으로 나간다 — 「  가. 」 −10px · 「    1) 」 −28px · ❍ 문단 −24px.
      폭은 `head_w()` 의 실측 모형(글자별 em 계수). 아래 옛 기록은 경위로 남긴다.

    ── 옛 기록 (2026-08-24 · 앞 공백 제외 규칙 — 2026-11-08 폐기) ──

      2026-08-24 정정 — 그 전까지 `left = 앞공백+글머리` · `intent = -left` 를 주었다.
      「첫 줄 = left + intent = 0」이라는 계산이었는데 **화면이 그렇게 안 나왔다**
      (사용자가 한글로 잡았다). 한글은 첫 줄을 `left` 에 두고 넘어간 줄을 `left+|intent|`
      에 두므로 **문단 전체가 밀리고 둘째 줄은 두 배로 밀렸다.**

      기결재 레퍼런스 실측이 정답이다 — 셋 다 `left = 0` 이고 `intent` 만 음수다.
        「1. 운영 목표: …」    left 0 · intent −1825  (「1. 」 폭)
        「  가. 1라운드 …」    left 0 · intent −2408  (「가. 」 폭)
        「    1) 접수방법: …」  left 0 · intent −4513
      위계는 **텍스트 앞 공백**이 이미 만들고 있다(복제원 방식 · ③진단 ⑫).
      여기서 할 일은 넘어간 줄을 첫 줄 본문 시작점에 맞추는 것 하나뿐이다.

    ★ switch 이중 저장·직속 margin 단위는 `derive_parapr` 가 처리한다 — 여기서 margin 을
      직접 만들지 않는다. switch 가 있는 문서에 직속 margin 을 덧붙이면 판마다 읽는 쪽이
      달라진다(2024 는 case, 2020 초기는 default) — hwp/references/1-hwpx.md §15-2.
    """
    t = raw(p)
    g = _HANG_HEAD.match(t)
    if not g or len(t.strip()) < min_len:
        return None
    # ★ 2026-11-08 — 모든 글머리(❍·가.·1.·1)·(1)·가))에 **앞 빈칸까지** 넣는다 (두 판 재측정 · ref-engine §내어쓰기)
    head = g.group(1) + g.group(2)
    marker = head_w(head, p) if pt is None else head_w(head, em=pt)
    if not marker:
        return None
    nid = derive_parapr(p.get("paraPrIDRef"), left=0, intent=-marker)
    p.set("paraPrIDRef", nid)
    return marker


def bullet_gap(text, k=2):
    """기호 글머리 바로 뒤 빈칸을 고정폭 빈칸 k 개로 — 양쪽 정렬에서 늘어나지 않게 (2026-11-08 · B-1).

    「❍ 착수계획서는」의 일반 빈칸은 JUSTIFY 에서 줄마다 늘어나 어떤 내어쓰기로도 넘어간 줄을 못 맞춘다.
    고정폭 빈칸 2개 = 일반 빈칸 1개 간격(12pt 렌더 실측). 앞 빈칸은 늘어나지 않으므로 그대로 둔다.
    """
    m = re.match(r'^([ \u3000]*)(' + _SYM_BULLET.pattern + r')([ \u3000]+)(?=\S)', text or "")
    if not m:
        return text
    return m.group(1) + m.group(2) + "\u3000" * k + text[m.end():]


def _replace_span(ts, start, end, new):
    """hp:t 조각들에 걸친 문단 글자 [start, end) 를 new 로 바꾼다 — **바뀌는 조각만** 다시 쓴다.

    ★ 2026-11-08 — 첫 조각이 앞 빈칸뿐(「   」 + 「❍ 계약상대자는…」)인 문단에서 옛 코드가 첫 조각을
      「글머리가 든 조각」으로 잘못 보고 앞 빈칸 셋을 고정폭 둘로 바꿨다 → 글머리가 왼쪽으로 붙고
      일반 빈칸은 그대로 남아 넘어간 줄이 4px 어긋났다(과업지시서 렌더 실측). 위치로 바꾼다.
    """
    pos, placed = 0, False
    for t in ts:
        s0 = txt(t)
        a, b = pos, pos + len(s0)
        pos = b
        here = not placed and a <= start < b
        lo, hi = max(a, start), min(b, end)
        if not here and lo >= hi:
            continue
        if here:
            placed = True
            s1 = s0[:start - a] + new + s0[max(hi, start) - a:]
        else:
            s1 = s0[:lo - a] + s0[hi - a:]
        if s1 != s0:
            settext_fw(t, s1)


def _head_run(pa, n_chars, spacing=0, bold=None, _cache={}):
    """문단 머리 n_chars 글자(앞 빈칸 + 글머리 + 뒤 빈칸)를 **제 run** 으로 떼어 자간 spacing 의 글자 모양을 준다.

    ★ 2026-11-09 — 같은 단계 ❍ 문단인데 굵은 문단(자간 0)과 보통 문단(자간 −6)의 글머리가 3px, 본문이 3~4px
      어긋났다(복제원 글자 모양이 문단마다 달랐다). 내어쓰기는 문단마다 맞아도 문단 **사이**가 어긋난다.
      머리만 같은 자간으로 두면 글머리 시작과 본문 시작이 같은 단계끼리 같아진다. 본문 글자 모양은 그대로다.
    머리가 첫 글자 run 의 첫 hp:t 안에 다 들어 있을 때만 뗀다. 돌려주는 값: 머리 run 의 charPr id (못 떼면 None).
    """
    runs = [r for r in pa.findall("hp:run", NS) if any(txt(t) for t in r.findall("hp:t", NS))]
    if not runs:
        return None
    r0 = runs[0]
    t0 = next(t for t in r0.findall("hp:t", NS) if txt(t))
    if r0.findall("hp:t", NS)[0] is not t0:
        return None                                        # 빈 t 뒤에 글자가 있다 — 모양이 엇갈릴 수 있어 건드리지 않는다
    if any(c.tag != Q("fwSpace") for c in t0):
        return None                                        # 탭·누름틀 같은 안쪽 요소가 있으면 건드리지 않는다
    s0 = txt(t0)
    if len(s0) < n_chars:
        return None
    src = r0.get("charPrIDRef")
    cp = live_cp().get(src)
    if cp is None:
        return None
    sp = cp.find(QH("spacing"))
    cur = int(sp.get("hangul", 0)) if sp is not None else 0
    want_bold = (cp.find(QH("bold")) is not None) if bold is None else bold
    if cur == spacing and (bold is None or want_bold == (cp.find(QH("bold")) is not None)):
        return src                                         # 이미 그 모양 — 뗄 것 없다
    key = (id(sroot), src, spacing, bold)
    nid = _cache.get(key)
    if nid is None or live_cp().get(nid) is None:
        nid = derive_charpr(src, spacing=spacing, bold=bold)
        _cache[key] = nid
    if len(s0) == n_chars and len([t for t in r0.findall("hp:t", NS)]) == 1 and len(r0) == 1:
        r0.set("charPrIDRef", nid)                         # run 이 통째로 머리다
        return nid
    head = etree.Element(Q("run")); head.set("charPrIDRef", nid)
    ht = etree.SubElement(head, Q("t"))
    settext_fw(ht, s0[:n_chars])
    settext_fw(t0, s0[n_chars:])
    r0.addprevious(head)
    return nid


def align_hangs(scope="all", k=2, min_len=0, numbered=False, uniform=True, head_spacing=0, head_bold=None):
    """기호 글머리 문단을 **한 번에** 맞춘다 — 뒤 빈칸을 고정폭으로, 내어쓰기를 실측 모형으로 (2026-11-08 · A·B).

    save() 의 자동 교정은 이미 음수 내어쓰기가 있으면 손대지 않는다(사람 값 존중). 복제원에서 딸려 온
    제각각 값(−3331·−3750·−8108·−14296 …)을 바로잡으려면 편집 코드에서 이것을 **명시적으로** 부른다.
    scope — "all" · "body"(표 밖) · "table"(표 안). 돌려주는 값: 고친 문단 수.
    numbered — True 면 번호 글머리(가. 1. 1) (1) 가))도 같이 — 뒤 일반 빈칸이 양쪽 정렬에서 줄어
      +2~3px 남는 것을 고정폭 빈칸으로 없앤다. 기결재 관행(번호 뒤 일반 빈칸)을 바꾸므로 기본은 끈다.
    실측(기결재 과업지시서 · 두 판) — 이것 하나로 ❍ 문단 43개, 넘어간 줄 17줄이 모두 2px 안(최대 2px).
    uniform — True(기본)면 머리(앞 빈칸 + 글머리 + 뒤 빈칸)를 제 run 으로 떼어 자간 head_spacing(0)으로 —
      같은 단계 문단끼리 글머리·본문 시작이 같아진다(자간이 문단마다 다른 복제원 · 2026-11-09). head_bold 는
      None(문단 그대로)·False(머리는 보통)·True.
    """
    n = 0
    for pa in sroot.iter(Q("p")):
        in_tbl = any(a.tag == Q("tbl") for a in pa.iterancestors())
        if (scope == "body" and in_tbl) or (scope == "table" and not in_tbl):
            continue
        if pa.find(".//hp:tbl", NS) is not None:
            continue
        ts = [t for r in pa.findall("hp:run", NS) for t in r.findall("hp:t", NS)]
        if not ts:
            continue
        whole = "".join(txt(t) for t in ts)
        # ★ 3.2 — 「-」·「·」·「※」 도 맞춘다(전에는 기호 글머리만 — 넘어간 줄이 왼쪽 끝으로 나간 채 남았다).
        #   이들 뒤 빈칸은 기관 관행 그대로 두고(고정폭으로 바꾸지 않는다) 내어쓰기 값만 실측 모형으로 맞춘다
        hd = _SYM_BULLET.pattern + "|[-·※]" + ("|" + _NUM_HEAD if numbered else "")
        if not re.match(r'^[ \u3000]*(?:' + hd + ')', whole) or len(whole.strip()) < min_len:
            continue
        m = re.match(r'^([ \u3000]*)(' + hd + r')([ \u3000]+)(?=\S)', whole)
        if m and _SYM_BULLET.match(m.group(2)) is None and not (numbered and re.match(_NUM_HEAD, m.group(2))):
            m = None                                  # 「-」·「·」·「※」 뒤 빈칸은 손대지 않는다
        if m and m.group(3) != "\u3000" * k:
            _replace_span(ts, m.start(3), m.end(3), "\u3000" * k)   # 글머리 뒤 빈칸만 — 조각이 몇으로 갈렸든
        g = _HANG_HEAD.match("".join(txt(t) for t in ts))
        if not g:
            continue
        head = g.group(1) + g.group(2)
        w = None
        if uniform and _SYM_BULLET.search(g.group(2)):
            hid = _head_run(pa, len(head), spacing=head_spacing, bold=head_bold)
            if hid is not None:
                hc = live_cp().get(hid)
                em, _sp, _b = run_metrics(pa)
                w = head_w(head, em=em, spacing=head_spacing, bold=hc is not None and hc.find(QH("bold")) is not None)
        if w is None:
            w = head_w(head, pa)
        nid = derive_parapr(pa.get("paraPrIDRef"), left=0, intent=-w)
        pa.set("paraPrIDRef", nid)
        n += 1
    return n


def margin_of(pp_id):
    """paraPr 의 실효 여백 — **`hp:switch` 안의 `hp:case` 를 읽는다.**
       `paraPr` 직속 margin 만 보면 늘 0 이 나온다 (검증 코드가 여기서 두 번 속았다)"""
    live = live_pp(); pp = live.get(str(pp_id))
    if pp is None: return {}
    sw = pp.find(Q("switch"))
    mg = None
    if sw is not None:
        ca = sw.find(Q("case"))
        if ca is not None: mg = ca.find(QH("margin"))
        if mg is None:
            df = sw.find(Q("default"))
            if df is not None: mg = df.find(QH("margin"))
    if mg is None: mg = pp.find(QH("margin"))
    if mg is None: return {}
    return {c.tag.split("}")[-1]: int(c.get("value") or 0) for c in mg}


def right_twin(src_id):
    """정렬만 RIGHT 로 바꾼 paraPr 쌍둥이 — 예산표 금액 열용 (② §4-4).
       ★ 문서에 이미 있는 RIGHT id 를 그대로 쓰면 여백·줄간격이 딸려와 셀 간격이 틀어진다"""
    live = live_pp(); src = live.get(str(src_id))
    if src is None: raise KeyError("paraPr %s 없음" % src_id)
    a = src.find(QH("align"))
    if a is not None and a.get("horizontal") == "RIGHT": return str(src_id)
    return derive_parapr(src_id, align="RIGHT")


def derive_borderfill(src_id, face="#E5E5E5", hatch="#999999"):
    """borderFill 쌍둥이 + 채우기. 머리행 음영용.
       기존 정의를 고치지 않고 더하므로 다른 셀에 영향이 없다"""
    HC = "http://www.hancom.co.kr/hwpml/2011/core"
    QC = lambda t: "{%s}%s" % (HC, t)   # noqa: E731
    bfs = hroot.find(".//" + QH("borderFills"))
    src = [b for b in bfs if b.get("id") == str(src_id)]
    if not src: raise KeyError("borderFill %s 없음" % src_id)
    nb = copy.deepcopy(src[0])
    nid = str(max(int(b.get("id")) for b in bfs) + 1); nb.set("id", nid)
    fb = etree.SubElement(nb, QC("fillBrush"))
    wb = etree.SubElement(fb, QC("winBrush"))
    wb.set("faceColor", face); wb.set("hatchColor", hatch); wb.set("alpha", "0")
    bfs.append(nb); bfs.set("itemCnt", str(len(list(bfs))))
    return nid


def bf_mix(base, left=None, right=None, top=None, bottom=None):
    """borderFill 을 복제해 **지정한 변만** 다른 bf 의 것으로 갈아끼운 새 id 를 준다.

    ★ 왜 필요한가 — **3선표라고 세로선이 없는 것이 아니다.** 실측 복제원은
      첫 열만 왼쪽 NONE, 끝 열만 오른쪽 NONE 이고 **안쪽 세로선은 SOLID 0.15** 다.
      가로 병합을 하면 남는 셀이 「가운데 열」 역할이라 **표 바깥 오른쪽에 세로선이 그려진다.**
      밴드행·병합 셀·끝행 병합 해제가 전부 이 사고를 낸다 (② §5-2).

    인자는 **가져올 쪽 bf 의 id** 다 — `bf_mix(c1_bf, right=c_last_bf)` 처럼 쓴다.
    같은 조합은 한 빌드 안에서 재사용한다 (멱등 — 두 번 돌려도 같은 바이트).
    """
    _need()
    bfs = hroot.find(".//" + QH("borderFills"))
    idx = {b.get("id"): b for b in bfs}
    if str(base) not in idx:
        raise KeyError("borderFill %s 없음" % base)
    key = (str(base), str(left), str(right), str(top), str(bottom))
    if key in _bfcache:
        return _bfcache[key]
    nb = copy.deepcopy(idx[str(base)])
    for side, src in (("leftBorder", left), ("rightBorder", right),
                      ("topBorder", top), ("bottomBorder", bottom)):
        if src is None:
            continue
        donor = idx.get(str(src))
        if donor is None:
            raise KeyError("borderFill %s 없음" % src)
        old = nb.find(QH(side)); new = copy.deepcopy(donor.find(QH(side)))
        if old is not None and new is not None:
            old.getparent().replace(old, new)
    nid = str(max(int(b.get("id")) for b in bfs) + 1)
    nb.set("id", nid)
    bfs.append(nb); bfs.set("itemCnt", str(len(list(bfs))))
    _bfcache[key] = nid
    return nid


def merge_cells(tbl, tr, keep=0):
    """한 행에서 `keep` 열부터 끝까지를 **가로 병합**한다 — 테두리 역할까지 맞춘다.

    ★ 세로 병합은 만들지 않는다(② §5). 가로 병합만 안전하다.
    ★ 남는 셀의 `borderFillIDRef` 는 **왼쪽=첫 셀 · 오른쪽=마지막 셀**로 섞는다.
      이걸 빠뜨리면 표 바깥에 세로선이 남는다 — `bf_mix` 의 존재 이유다.

    `keep=0` 이면 행 전체가 한 칸이 되는 **밴드행**이다.
    """
    tcs = _tcs(tr)
    tail = [tc for tc in tcs
            if int(tc.find("hp:cellAddr", NS).get("colAddr")) >= keep]
    if len(tail) < 2:
        return tail[0] if tail else None
    first, last = tail[0], tail[-1]
    span = sum(int(tc.find("hp:cellSpan", NS).get("colSpan")) for tc in tail)
    wid = sum(int(tc.find("hp:cellSz", NS).get("width")) for tc in tail)
    first.set("borderFillIDRef",
              bf_mix(first.get("borderFillIDRef"), right=last.get("borderFillIDRef")))
    first.find("hp:cellSpan", NS).set("colSpan", str(span))
    first.find("hp:cellSz", NS).set("width", str(wid))
    for tc in tail[1:]:
        tr.remove(tc)
    return first


def set_linespacing(pp_id, value):
    """줄간격도 hp:switch 안에 두 벌 있다 — 둘 다 고친다"""
    for ls in live_pp()[str(pp_id)].iter(QH("lineSpacing")):
        ls.set("type", "PERCENT"); ls.set("value", str(int(value)))


# ── 라벨 공백 패딩·가운뎃점 제거 (① §4-6 · ③ 검사 ⑫) ───────
#   ★ 갈라진 양쪽을 1~3글자로 잡는다. 한 글자씩만 잡으면 '교육　장소:' 처럼
#     두 글자+두 글자로 갈라진 라벨을 통째로 놓친다
PADLAB = re.compile(r'((?:^|[가-힣]\.|\d+[.)]|[□◦▪-])\s*)([가-힣]{1,3})(?:\s{2,}|　+)([가-힣]{1,3})(\s*:)')
MIDLAB = re.compile(r'((?:^|\s)(?:[가-힣]\.|\d+[.)]|[□◦▪-])\s*)([가-힣]{1,4})·([가-힣]{1,4})(\s*:)')


def unpad_labels(skip_forms=True):
    """'일    시:' '교육　장소:' → 붙여쓰기 · '주최·주관:' → '주최주관:'.
       배포 양식의 '성 명 :'은 건드리지 않는다.
       본문 내용 속 가운뎃점(○○기관·△△기관)은 마커·콜론 조건 때문에 안 걸린다"""
    n = 0
    for t in sroot.iter(Q("t")):
        s = txt(t)
        if skip_forms and re.search(r'(성\s+명|소\s+속|생년월일)\s*:', s): continue
        ns = MIDLAB.sub(r'\1\2\3\4', PADLAB.sub(r'\1\2\3\4', s))
        if ns != s: settext_fw(t, ns); n += 1     # ★ 3.2 — 고정폭 빈칸·탭을 요소로 되살린다(settext 는 글자로 남겼다)
    print("라벨 정리 %d" % n); return n


# ── 위계 들여쓰기 ───────────────────────────────────────────
MARKERS = [(r'^\s*\d+\.\s', 1), (r'^\s*[가-힣]\.\s', 2), (r'^\s*\d+\)\s', 3),
           (r'^\s*[-‣•◦]\s', 4), (r'^\s*[·]\s', 5), (r'^\s*[□▪❶-❿]\s', 1)]


def level_of(t):
    for pat, lv in MARKERS:
        if re.match(pat, t): return lv
    return None


def detect_mode(ps):
    """위계 방식 판별. ★ 레벨2 이상 문단만 본다 — 레벨1(1.)은 어느 방식이든 공백 0칸이고,
       빈 문단까지 세면 비율이 희석돼 space 문서를 margin으로 오판한다"""
    deep = [p for p in ps if (level_of(raw(p)) or 0) >= 2]
    if not deep: return "margin"
    sp = sum(1 for p in deep if raw(p)[:1] == " ")
    return "space" if sp > len(deep) * 0.5 else "margin"


def apply_hanging(unit=2000, mode=None):
    """위계 들여쓰기. mode=None이면 원본 방식을 자동 판별.
       'space'=선행 공백 2칸씩 / 'margin'=paraPr left=레벨×unit
       ★ 기호 글머리만이 아니라 1. 가. 1) 까지 정규식으로 잡는다"""
    ps = [p for p in tops() if p.find(".//hp:tbl", NS) is None]
    if mode is None: mode = detect_mode(ps)
    n = 0
    for p in ps:
        r = p.find("hp:run", NS)
        if r is None: continue
        t = r.find("hp:t", NS)
        if t is None: continue
        s = txt(t)                                 # ★ R10
        if not s.strip(): continue
        lv = level_of(s)
        if lv is None: continue
        if mode == "space":
            if len(t):                             # 자식이 있으면 선두 텍스트만 손댄다
                t.text = " " * ((lv - 1) * 2) + (t.text or "").lstrip()
            else:
                settext(t, " " * ((lv - 1) * 2) + s.lstrip())
        else:
            cp = live_cp().get(r.get("charPrIDRef"))
            h = int(cp.get("height", "1000")) if cp is not None else 1000
            p.set("paraPrIDRef", derive_parapr(p.get("paraPrIDRef"),
                  left=(lv - 1) * unit + int(h * 1.5), intent=-int(h * 1.5)))
        strip_ls(p); n += 1
    print("위계 적용 %d (%s)" % (n, mode)); return n


# ── 그림 ────────────────────────────────────────────────────
def fix_pics():
    """다른 문서에서 복사한 그림은 offset이 따라온다 → 0으로"""
    n = 0
    for pic in sroot.iter(Q("pic")):
        pos = pic.find(Q("pos"))
        if pos is not None:
            for k, v in [("treatAsChar", "1"), ("flowWithText", "1"), ("allowOverlap", "0"),
                         ("affectLSpacing", "0"), ("vertRelTo", "PARA"), ("horzRelTo", "PARA"),
                         ("vertAlign", "TOP"), ("horzAlign", "CENTER"),
                         ("vertOffset", "0"), ("horzOffset", "0")]: pos.set(k, v)
        off = pic.find(Q("offset"))
        if off is not None: off.set("x", "0"); off.set("y", "0")
        for tag in ("outMargin", "inMargin"):
            e = pic.find(Q(tag))
            if e is not None:
                for k in ("left", "right", "top", "bottom"): e.set(k, "0")
        n += 1
    print("그림 %d장 정리" % n); return n


def drop_pics(base=None):
    """사진을 빼고 틀만 남길 때 — pic 요소 + 참조 없는 BinData + manifest 항목을
       함께 지운다 (④ §4.4). base 를 주면 파일까지 지운다 (기본값은 load 한 디렉토리).
       ★ 안 지우면 참조가 끊긴 이미지가 남아 20KB짜리 문서가 6.5MB가 된다"""
    import os
    if base is None: base = BASE
    n = 0
    for pic in list(sroot.iter(Q("pic"))):
        par = pic.getparent()
        if par is not None: par.remove(pic); n += 1
    if base:
        sec = etree.tostring(sroot, encoding="unicode")
        used = set(re.findall(r'binaryItemIDRef="([^"]+)"', sec))
        hpf_p = os.path.join(base, "Contents", "content.hpf")
        hpf = open(hpf_p, encoding="utf-8").read()
        for m in list(re.finditer(r'<opf:item[^>]*id="([^"]+)"[^>]*href="(BinData/[^"]+)"[^>]*/>', hpf)):
            if m.group(1) in used: continue
            hpf = hpf.replace(m.group(0), "")
            f = os.path.join(base, *m.group(2).split("/"))
            if os.path.exists(f): os.remove(f)
        open(hpf_p, "w", encoding="utf-8").write(hpf)
    print("그림 %d장 제거" % n); return n


def drop_fields():
    """문서 전체에서 누름틀(`fieldBegin`/`fieldEnd`)을 걷어낸다 (2026-08-22 · R11 개정).

    ★ 왜 통째로 없애나 — 누름틀은 한글에서 **글자를 넣게 도와주는 입력 보조**일 뿐이라
      인쇄·결재 모양이 달라지지 않는다. 그런데 이 세트에서는 사고의 절반이 여기서 났다:
      문단·행을 복제하면 끝 표식이 따라와 짝이 깨지고, **XML 은 멀쩡한데 한글이 파일을
      아예 열지 못한다.** 짝을 세는 검사(⑭)로 막아 왔지만, 없는 것을 셀 필요는 없다.

      그래서 **만드는 문서에는 누름틀을 남기지 않는다.** `save()` 가 저장 직전에 부른다.
      레퍼런스도 편입할 때 걷어낸다 — 복제원에 없으면 산출물에도 생기지 않는다.

    돌려주는 것은 걷어낸 표식 수.
    """
    _need()
    return strip_fields(sroot)


# ── 저장 직전 자동 교정 (2026-08-29 신설) ──────────────────────────────────
#   ★ 왜 자동인가 — 이 둘은 **사람이 매번 기억해야 하는 종류의 일**이라 계속 재발했다.
#     ⓐ 항목명 4자 벌림(「사 업 명:」) — 원고를 쓸 때 습관으로 들어온다. 규약에 적어도
#        다음 회차에 또 들어왔다(2026-08-28 사용자 지적 · 2026-08-29 재지적).
#     ⓑ 행잉 인덴트 — 검사 ㊶ 가 잡아 주는데도 편집 스크립트에서 `hang()` 호출을 빠뜨린다.
#        잡히면 고치면 되지만, 잡히기 전에 상신되면 늦다.
#     규약과 검사는 「잊지 마라」고 말할 뿐이다. **저장이 알아서 고치면 잊을 수가 없다.**
#   ★ 범위 — 본문 최상위 문단(`tops()`)만. 표 안 셀은 건드리지 않는다
#     (「행 사 명」·「교 육 명」처럼 표 서식 라벨의 벌림은 이 기관 양식의 정당한 관행이다).
#   ★ 끄려면 — `E.AUTOFIX = False` (복제원 원문을 글자 그대로 떠야 할 때만)
AUTOFIX = True
#   ★ 2026-11-08 — set_para 가 쓰는 글의 기호 글머리 뒤 빈칸을 고정폭으로(bullet_gap). 끄려면 False
BULLET_GAP = True

#   벌림 = 한 글자씩 띄운 2~4자 낱말 + (선택 공백) + 콜론. 콜론이 있어야 항목명으로 본다.
#   ★ 2026-11-08 — 앞이 숫자·영문이면 벌림이 아니라 두 낱말이다(「2부 짝:」을 「2부짝:」으로 붙였다 — 어느 행사 과업).
#     한 글자씩 띄운 라벨(「일 시:」「행 사 명:」)만 붙인다
_SPREAD = re.compile(r'(?<![가-힣0-9A-Za-z])((?:[가-힣] ){1,3}[가-힣])(\s*[::])')


def _unspread(s):
    return _SPREAD.sub(lambda m: m.group(1).replace(" ", "") + m.group(2), s)


#   ⓒ **공문** 날짜의 빈칸은 고정폭 빈칸(Alt+Space = `<hp:fwSpace/>` 요소 · 모델 U+3000)으로 쓴다 (사용자 확정 2026-08-29).
#     ★★ 2026-09-05 원인 규명 — HWPX 에서 Alt+Space 는 **문자가 아니라 요소 `<hp:fwSpace/>`** 다.
#       엔진 모델(txt/settext_fw)은 그 요소를 U+3000 으로 나타낸다 — 그래서 여기가 U+3000 을
#       쓰는 것은 맞다. 문제는 `set_para` 가 `settext`(요소 복원 없음)로 써서 **U+3000 이 글자
#       그대로 남은 것**이었다. 전각 문자는 폭이 두 배라 「날짜 앞이 넓다」로 보인다.
#       8/29 정비가 공문 레퍼런스 5종에 전각 문자를 남겼고(원본은 fwSpace 요소·일반 공백),
#       그 복제본(타 부서 ○○사업 용역 계획안 → 9번·17번)에서 사용자가 화면으로 잡았다.
#       9/5: `set_para` 를 settext_fw 로 바꾸고, 리터럴 전각·U+00A0 도 fwSpace 로 정규화한다.
#     ★ 범위는 공문뿐이다 — 붙임문서는 일반 공백이 관행이고 검사 ㉜ 도 공문만 본다.
#       2026-08-29 실측: 기결재 붙임 437개 날짜 중 고정폭 0개(0%) · 레퍼런스 붙임도 100% 일반.
#       (그날 오전 자동 교정이 붙임까지 바꿔 한 문서 안에 두 방식이 섞였다 — 되돌렸다.)
#     ★ 공문 판정은 **파일명이 아니라 내용**으로 한다 — 머리표의 「수신자」·「경유」 칸.
#       파일명 규약(「공문 …」)에 기대면 이름이 다른 결재본에서 조용히 빗나간다.
#     ★ 모델 문자는 U+3000 이 맞다 — 기결재 공문 57개 실측에서 고정폭 12회가 전부 fwSpace 요소(txt→U+3000)였다.
#       (요소를 되살리는 것은 settext_fw 의 몫 — set_para 가 settext 를 쓰던 8/29~9/5 사이엔 글자로 남았다)
#     2자리 연도(’26. 8. 20.)도 잡는다 — 4자리만 잡으면 한 문서 안에서 표기가 갈린다.
#     ★ 빈칸이 **한쪽만 있는** 표기도 정규화한다 — 「2026. 4.17.」 처럼 한 곳만 띄운 것이
#       남으면 한 문서 안에서 표기가 갈린다(2026-08-29 실측 1건). 편람 4-가-2)는 마침표
#       뒤에 한 타 띄우라고 하므로, 공백이 없거나 하나뿐이어도 「YYYY.　M.　D.」로 맞춘다.
#     ★ 연도는 19xx·20xx 로 한정한다 — 「11.2.3」 같은 조문·판번호를 날짜로 오인하지 않게.
#       2자리 연도는 앞에 따옴표(’26.)가 있을 때만 날짜로 본다.
#     ★ 빈칸 후보는 일반 공백·U+3000(요소든 글자든)·U+00A0 글자 셋 다 잡는다 — 이미 요소인 것은
#       그대로(멱등), 글자로 남은 것과 일반 공백은 요소로 바뀐다.
_SP = "[ \u3000\u00a0]"
_DATE_SP = re.compile(r'((?:19|20)\d{2}\.|[’‘\']\d{2}\.)' + _SP + r'*(\d{1,2}\.)' + _SP + r'*(\d{1,2}\.)')
_DATE_SP2 = re.compile(r'(\d{1,2}\.)' + _SP + r'+(\d{1,2}\.)(?=\s*\()')      # 「9. 17.(목)」 꼴
_NB = "\u3000"   # 모델의 고정폭 빈칸 — 저장 시 settext_fw 가 <hp:fwSpace/> 로 되살린다


def _fixdate(s):
    s = _DATE_SP.sub(lambda m: m.group(1) + _NB + m.group(2) + _NB + m.group(3), s)
    return _DATE_SP2.sub(lambda m: m.group(1) + _NB + m.group(2), s)


#   ★ 판정 기준은 **검사 ㉜ 과 같아야 한다** — 검사는 파일명이 「공문 」으로 시작하는지 본다.
#     기준이 갈리면 「검사는 잡는데 자동 교정은 안 하는」 어긋남이 난다.
#     그래서 파일명을 1순위로 두고, 모를 때만 내용으로 본다.
#     ※ 내용 판정만 쓰면 **내부결재 계획(안)** 을 놓친다 — 시행문 머리표가 없어
#       「수신자」·「경유」가 아예 없다(2026-08-29 실측 — 용역 추진 계획(안) 유형).
DOCNAME = None          # 편집 스크립트가 `E.DOCNAME = os.path.basename(DOC)` 로 알려 준다


# ── 문서 관행 (3.0) — 자동 교정이 고정값 대신 **그 작업 폴더의 값**을 읽는다 ─────────────────────
#   2.x 는 「줄 나눔 어절 · 최소 공백 25% · 항목명 붙여 씀 · 공문 날짜 고정폭」을 모든 문서에 걸었다.
#   그 기관에서는 맞지만 다른 기관의 문서를 고쳐 버린다. 이제 `_설정.md` 「문서 관행」 절에 값이 있을 때만 맞추고,
#   「자유」면 기준본(복제원)의 모양을 그대로 둔다.
_PRAC = [None, None]


def practice_of():
    """이 문서가 속한 작업 폴더의 문서 관행 — 푼 원본 경로 → 연 자리 → 지금 자리 순으로 `_설정.md` 를 찾는다."""
    key = (DOCNAME, globals().get("LOADED_FILE"), globals().get("BASE"), os.environ.get("GONGMUN_PRACTICE"))
    if _PRAC[0] != key:
        import practice
        prof = None
        for cand in (DOCNAME, globals().get("LOADED_FILE"), globals().get("BASE"), os.getcwd()):
            if cand:
                prof = practice.for_file(cand)
                if prof.path or prof.legacy:
                    break
        _PRAC[0], _PRAC[1] = key, (prof if prof is not None else practice.Profile())
    return _PRAC[1]


def is_gongmun():
    """이 문서가 공문인가 — ① 파일명 「공문 …」 ② 폴더 「공문 레퍼런스」 ③ 시행문 머리표

    ★ ② 가 필요한 이유 — **레퍼런스는 파일명 규약이 다르다.** 「[결과보고·내부결재] …」 꼴이라
      ① 로는 전부 붙임으로 잡힌다(2026-08-29 실측: 공문 레퍼런스 26종이 통째로 빗나갔다).
      그래서 `pack.unpack` 은 파일명이 아니라 **경로**를 넘긴다.
    """
    if DOCNAME:
        base = os.path.basename(DOCNAME)
        if base.startswith("공문"):
            return True
        parent = os.path.basename(os.path.dirname(DOCNAME))
        if parent.startswith("공문"):        # 「공문 레퍼런스」·「공문」 폴더
            return True
        if parent.startswith("붙임"):        # 「붙임문서」·「붙임문서 레퍼런스」
            return False
    _need()
    t = "".join(txt(x) for x in sroot.iter(Q("t")))
    return ("수신자" in t and "경유" in t) or "수신자" in t[:400]


def _fix_in_place(p, fn):
    """문단의 글 조각(hp:t)마다 fn 을 적용해 그 조각만 바꾼다 — run·표·조판 부호·글자 모양은 그대로. 바꿨으면 True.

    조각 둘에 걸친 글(드물다)은 고치지 못한다 — 검사가 그 자리를 잡는다."""
    changed = False
    for r in p.findall("hp:run", NS):
        for t in r.findall("hp:t", NS):
            a = txt(t)
            b = fn(a)
            if b != a:
                settext_fw(t, b)
                changed = True
    if changed:
        strip_ls(p)
    return changed


def autofix_body():
    """저장 직전 본문 문단을 훑어 ⓐ 항목명 벌림을 붙이고 ⓑ 행잉 인덴트를 채운다."""
    _need()
    n_sp = n_hang = n_dt = 0
    _pr = practice_of()
    _join = _pr.value("항목명 벌림") == "붙여 씀"            # 3.0 — 이 기관이 붙여 쓸 때만 붙인다
    _gm = is_gongmun() and _pr.value("공문 날짜 빈칸") == "고정폭"   # 날짜 고정폭은 공문에만 · 이 기관이 고정폭일 때만
    # ★ 순회 범위는 **검사 ㊶·㊻ 과 같아야 한다** — `tops()`(최상위)만 보면 검사가 잡는 것을
    #   자동 교정이 못 고치는 어긋남이 생긴다(공문의 「1. 관련…」 줄이 그랬다).
    #   표 안 문단은 제외한다 — 표 라벨의 벌림은 이 기관 양식의 정당한 서식이다.
    for p in sroot.iter(Q("p")):
        if any(a.tag == Q("tbl") for a in p.iterancestors()):
            continue
        t = raw(p)
        if not t.strip():
            continue
        # ⓐ 벌림 — 「사 업 명:」 → 「사업명:」   ⓒ 날짜 빈칸 → 고정폭
        #   ★ 3.2 — 글 조각(hp:t) 안에서 그 자리만 고친다. 전에는 set_para 로 문단을 통째로 다시 써,
        #     첫 run 만 남기고 나머지를 지웠다 — 공문 첫 문단의 **머리표(기관명·수신·제목)가 든 run 이 통째로 사라졌고**
        #     (「1. 관련 …(2026. 5. 2.)」 의 날짜를 고칠 때), 굵은 이름표도 한 모양으로 뭉개졌다
        if _join and _fix_in_place(p, _unspread):
            n_sp += 1
        if _gm and _fix_in_place(p, _fixdate):
            n_dt += 1
        t = raw(p)
        # ⓑ 행잉 인덴트 — 이미 음수 intent 면 손대지 않는다(사람이 잡아 둔 값 존중)
        if _HANG_HEAD.match(t) and len(t.strip()) >= 40:
            if margin_of(p.get("paraPrIDRef")).get("intent", 0) >= 0:
                if hang(p):
                    n_hang += 1
    if n_sp:
        print("  ⚙ 자동 교정 — 항목명 벌림 %d곳 붙임 (「사 업 명」→「사업명」)" % n_sp)
    # ⓒ-2 **표 안 날짜도 같은 규칙이다** (2026-08-29) — 벌림·행잉은 표 밖만 보지만,
    #     날짜는 표 안이든 밖이든 공문이면 고정폭이다. 표 밖만 고치면 한 문서 안에서
    #     시행일자·머리표 날짜만 일반 공백으로 남아 표기가 갈린다(실측: 공문 10개 중 7개).
    if _gm:
        for tc in sroot.iter(Q("tc")):
            for p in tc.iter(Q("p")):
                t = raw(p)
                if not t.strip():
                    continue
                if _fix_in_place(p, _fixdate):       # ★ 3.2 — 칸 안 굵은 이름표·여러 run 을 지킨다
                    n_dt += 1
    if n_dt:
        print("  ⚙ 자동 교정 — 공문 날짜 빈칸 %d문단 고정폭으로 (검사 ㉜ · 붙임은 일반 공백)" % n_dt)
    if n_hang:
        print("  ⚙ 자동 교정 — 행잉 인덴트 %d문단 (둘째 줄을 첫 줄 본문에 맞춤)" % n_hang)
    return n_sp, n_dt, n_hang


def autofix_break():
    """줄 나눔 한글 단위 · 최소 공백을 **그 작업 폴더의 문서 관행**에 맞춘다 (2.x 는 「어절 · 25%」 고정이었다).

    ★ header.xml 의 **기존 정의를 고치는** 유일한 자동 교정이다. paraPr 만 건드린다 (⓪ §0-5).
      (표 테두리 교정 등은 새 정의를 **추가**할 뿐 기존 정의를 바꾸지 않는다.)
    ★ 2026-09-05 까지 이 규칙은 SKILL.md 설명에만 있고 **어디서도 실행되지 않았다** —
      산출물 4건 실측: breakNonLatinWord KEEP_WORD 16/BREAK_WORD 13 섞임 · condense 전부 0.
      쓰이지 않는 paraPr 까지 전부 맞춘다 — 나중에 쓰여도 규칙 안에 있게.
    """
    # ★ 3.0 — 고정값이 아니라 그 작업 폴더의 「문서 관행」을 읽는다. 「자유」면 손대지 않는다(기준본 값 유지).
    _pr = practice_of()
    _bk = {"어절": "BREAK_WORD", "글자": "KEEP_WORD"}.get(_pr.value("줄 나눔"))
    _mv = _pr.value("최소 공백")
    _cd = str(100 - int(_mv[:-1])) if _mv.endswith("%") else None
    n = 0
    if _bk is None and _cd is None:
        return 0
    for pp in hroot.iter(QH("paraPr")):
        if _cd is not None and pp.get("condense") != _cd:
            pp.set("condense", _cd); n += 1
        if _bk is None:
            continue
        bs = pp.find(QH("breakSetting"))
        if bs is None:
            # ★ 2026-09-24 — breakSetting 이 없는 paraPr 은 교정을 건너뛰어 검사 ㊿ 가 재저장으로도
            #   안 풀렸다. 한글 저장본의 기본 모양(실측 1,783개 전부 같은 속성)으로 만들어 넣는다.
            #   자리는 align·heading 뒤 (한글 저장 순서).
            bs = etree.Element(QH("breakSetting"), {
                "breakLatinWord": "KEEP_WORD", "breakNonLatinWord": _bk,
                "widowOrphan": "0", "keepWithNext": "0", "keepLines": "0",
                "pageBreakBefore": "0", "lineWrap": "BREAK"})
            at = 0
            for i, ch in enumerate(pp):
                if isinstance(ch.tag, str) and ch.tag in (QH("align"), QH("heading")):
                    at = i + 1
            pp.insert(at, bs); n += 1
        elif bs.get("breakNonLatinWord") != _bk:
            bs.set("breakNonLatinWord", _bk); n += 1
    return n


# ── 표 정합성 — 「한글에서 직접 고칠 때 먹히는가」 (④ R19 · 2026-09-19) ─────
#   ★ 규격을 강제하지 않는다. **그 문서가 실제로 쓰는 선 모양을 배워서** 셀 위치에 맞게
#     다시 배정한다. 3선표든 격자표든 그 문서의 관행이 그대로 남는다 — 바뀌는 것은
#     「어느 셀에 어느 정의가 붙어 있는가」뿐이다.
#   ★ 왜 필요한가 — 이웃한 두 셀이 맞닿은 변을 서로 다르게 갖고 있으면, 사용자가 한쪽
#     테두리를 「없음」으로 바꿔도 이웃 셀이 계속 그린다. 한글에서 「테두리 수정이 반영되지
#     않는다」의 정체가 이것이다. 2026-09-19 실측 — 10번 붙임 경계 어긋남 219건 · 25번 110건.
#   ★ 복제원을 기준선으로 삼지 않는다. 복제원 자체가 어긋나 있으면 검사가 그 어긋남을
#     정상으로 배운다 — 실제로 그래서 차단 검사 ⑩ 이 82건을 0건으로 보고했다.


def _bfidx():
    return {b.get("id"): b for b in hroot.find(".//" + QH("borderFills"))}


def _bsig(bid, side, idx):
    b = idx.get(bid)
    if b is None:
        return None
    x = b.find(QH(side))
    return tuple(sorted(x.attrib.items())) if x is not None else None


def _rowcells(tr):
    return sorted(_tcs(tr), key=lambda c: int(c.find("hp:cellAddr", NS).get("colAddr")))


def _cspan(tc):
    return (int(tc.find("hp:cellAddr", NS).get("colAddr")),
            int(tc.find("hp:cellSpan", NS).get("colSpan")))


def _data_tbl(ti, tbl):
    """머리표(첫 표)·1열·1행짜리·세로합침 표 · **그림용 표(네 변 없는 칸 2개 이상)** 는 뺀다.

    ★ 세로합침(rowSpan>1) 표를 빼는 이유 — 위 행의 셀이 아래 행의 첫 칸을 덮고 있어
      아래 행의 `colAddr` 가 0부터 시작하지 않는다. 그 행의 첫 셀을 「첫 열」로 보면
      **바깥 왼쪽 선을 넣어 표 안에 세로선이 그어진다.** 2026-09-19 실측 —
      추진절차 표(세로합침)에서 좌우 비대칭 3건이 거짓으로 잡혔다.
      `renumber` 가 같은 이유로 높이 재계산을 건너뛴다.
    """
    if ti == 0 or len(_trs(tbl)) < 2 or int(tbl.get("colCnt")) < 2:
        return False
    for sp in tbl.iter(Q("cellSpan")):
        if sp.get("rowSpan") and int(sp.get("rowSpan")) > 1:
            return False
    if _blank_cells(tbl) >= 2:
        return False
    return True


_SIDES = ("leftBorder", "rightBorder", "topBorder", "bottomBorder")


def _blank_cells(tbl):
    """네 변이 모두 NONE 인 칸 수 — **그림용 표**(조직도·도식)를 가린다 (2026-11-25 조직도·도식).

    ★ 조직도는 상자 사이에 선 없는 빈 칸을 여럿 두고 연결선을 그린다. 그런 표를 자료 표로 보면
      `autofix_table_borders` 가 빈 칸에 안쪽 세로선을 긋고 상자 바깥선을 바꾼다(2.33.2 PC 실측 —
      조직도 칸 20개가 바뀌었다). 자료 표의 칸은 가로선만 쓰는 표라도 한두 변은 선이 있다.
      그래서 **네 변 모두 없는 칸이 2개 이상**이면 그림용으로 보고 자동 교정 · 표 검사에서 뺀다.
      모르는 테두리(정의 없음 · 변 요소 없음)는 빈 칸으로 세지 않는다 — 자료 표를 잘못 빼지 않게.
    """
    idx = _bfidx()
    n = 0
    for tr in _trs(tbl):
        for tc in _tcs(tr):
            b = idx.get(tc.get("borderFillIDRef"))
            if b is None:
                continue
            xs = [b.find(QH(sd)) for sd in _SIDES]
            if all(x is not None and x.get("type") == "NONE" for x in xs):
                n += 1
    return n


def table_audit():
    """(경계 어긋남, 좌우 비대칭, 역할 내 좌우 혼재) — 값이 아니라 **어긋남만** 센다."""
    idx = _bfidx()
    seam = asym = 0
    byrole = {}
    for ti, tbl in enumerate(tables()):
        if not _data_tbl(ti, tbl):
            continue
        ncol = int(tbl.get("colCnt"))
        trs = _trs(tbl)
        for ri, tr in enumerate(trs):
            cs = _rowcells(tr)
            if len(cs) < 2:
                continue
            for tc in cs:
                a, n = _cspan(tc)
                bid = tc.get("borderFillIDRef")
                cr = ("단독" if (a == 0 and a + n == ncol) else
                      "첫열" if a == 0 else
                      "끝열" if a + n == ncol else "가운데")
                rr = "머리" if ri == 0 else ("끝행" if ri == len(trs) - 1 else "중간")
                # 좌우 정의만 본다 — 상·하는 행 유형마다 달라야 정상이다
                byrole.setdefault((rr, cr), set()).add(
                    (_bsig(bid, "leftBorder", idx), _bsig(bid, "rightBorder", idx)))
            for i in range(len(cs) - 1):
                if _bsig(cs[i].get("borderFillIDRef"), "rightBorder", idx) != \
                   _bsig(cs[i + 1].get("borderFillIDRef"), "leftBorder", idx):
                    seam += 1
            L = dict(_bsig(cs[0].get("borderFillIDRef"), "leftBorder", idx) or ()).get("type")
            R = dict(_bsig(cs[-1].get("borderFillIDRef"), "rightBorder", idx) or ()).get("type")
            if (L == "NONE") != (R == "NONE"):
                asym += 1
    mixed = sum(1 for v in byrole.values() if len(v) > 1)
    return seam, asym, mixed


def _learn_borders(idx):
    """그 문서가 쓰는 바깥 왼쪽·바깥 오른쪽·내부 세로선 정의를 읽어낸다.

    ★ 동점 처리 — 바깥 좌우가 **한쪽만** NONE 인 표는 한글 2024 표마당 79종에 **0건**이다
      (64종이 좌우 모두 선 있음 · 15종이 좌우 모두 없음 · 섞인 것 없음 · 2026-09-19 실측).
      그러므로 비대칭은 그 문서의 관행이 아니라 결함이다. 다수결만 쓰면 결함이 다수인
      문서에서 결함을 배운다 — 실측에서 비대칭이 46건→52건으로 늘었다.
    """
    outL, outR, inner = Counter(), Counter(), Counter()
    for ti, tbl in enumerate(tables()):
        if not _data_tbl(ti, tbl):
            continue
        ncol = int(tbl.get("colCnt"))
        for tr in _trs(tbl):
            cs = _rowcells(tr)
            if len(cs) < 2:
                continue
            for tc in cs:
                a, n = _cspan(tc)
                bid = tc.get("borderFillIDRef")
                (outL if a == 0 else inner)[_bsig(bid, "leftBorder", idx)] += 1
                (outR if a + n == ncol else inner)[_bsig(bid, "rightBorder", idx)] += 1
    pick = lambda c: c.most_common(1)[0][0] if c else None                     # noqa: E731
    L, R, I = pick(outL), pick(outR), pick(inner)
    ln = dict(L or ()).get("type") == "NONE"
    rn = dict(R or ()).get("type") == "NONE"
    if ln != rn:
        if ln:
            R = next((s for s in outR if dict(s or ()).get("type") == "NONE"), R)
        else:
            L = next((s for s in outL if dict(s or ()).get("type") == "NONE"), L)
    return L, R, I


def _bdonor(idx, side, sig):
    for bid, b in idx.items():
        x = b.find(QH(side))
        if x is not None and tuple(sorted(x.attrib.items())) == sig:
            return bid
    return None


def autofix_table_borders():
    """표 좌우 테두리를 셀 위치에 맞게 재배정한다 — **멱등**.

    상·하 테두리·이중선·머리행 음영·글자서식은 건드리지 않는다.
    이미 목표와 같은 셀은 건너뛴다 — 이 가드가 없으면 빌드마다 borderFill 이 늘어난다
    (실측: 가드 전 1,730칸 재배정 → 가드 후 374칸, 2회차 0칸).
    """
    idx = _bfidx()
    L, R, I = _learn_borders(idx)
    if L is None or R is None or I is None:
        return 0
    dL, dR = _bdonor(idx, "leftBorder", L), _bdonor(idx, "rightBorder", R)
    dIL, dIR = _bdonor(idx, "leftBorder", I), _bdonor(idx, "rightBorder", I)
    if not all((dL, dR, dIL, dIR)):
        return 0
    n = 0
    for ti, tbl in enumerate(tables()):
        if not _data_tbl(ti, tbl):
            continue
        ncol = int(tbl.get("colCnt"))
        for tr in _trs(tbl):
            for tc in _tcs(tr):
                a, sp = _cspan(tc)
                base = tc.get("borderFillIDRef")
                want_l = L if a == 0 else I
                want_r = R if a + sp == ncol else I
                if _bsig(base, "leftBorder", idx) == want_l and \
                   _bsig(base, "rightBorder", idx) == want_r:
                    continue
                new = bf_mix(base, left=dL if a == 0 else dIL,
                                   right=dR if a + sp == ncol else dIR)
                if new != base:
                    tc.set("borderFillIDRef", new)
                    idx = _bfidx()
                    n += 1
    return n


# ── 표 볼드 정합 (2026-09-19 신설 · 검사 ⑱ 위치 기반) ─────────────────────────
#   ★★ 무엇을 결함으로 보는가 — **볼드 자체가 아니라 표 안의 불일치**다.
#     볼드는 도면 0 §4 가 「자유」로 갈라 놓은 것이고, `ref-spec` §6-2 는 표 라벨 열을
#     자율 항목으로 허용한다. **그 자유는 그대로 둔다.** 잡는 것은 하나뿐 —
#     같은 표 같은 열의 본문 셀들 중 **어느 한 행만 뜬금없이 볼드**인 것.
#   ★ 실측 2026-09-19 — 25번 붙임 T10 은 10개 행 중 `기타` 행만 내용 셀(c1·c2)까지
#     볼드였고, T11 은 3개 행 중 `결과보고서 제출` 행만 행 전체가 볼드였다.
#     10번 붙임 T20 은 **빈 표**의 연번 1·2·3·4 가 볼드였다 — 연번 열은 볼드 자리가
#     아니다(`is_label_column` 이 이미 그렇게 적혀 있었는데 코드로 내려오지 않았다).
#   ★ 빼는 것 셋 —
#     ⑴ **합계행**. 의미 있는 강조다. **낱말로** 판정한다. 레퍼런스 27개 문서 실측에서
#        「마지막 행 && 행 전체 볼드」(위치 기준)로 잡으면 31행 중 12행(38.7%)이
#        합계행이 아니었고(`분과구분`·`이메일`·`시작시간`·`본심사`), 표 **중간**의
#        소계 38행을 통째로 놓쳤다(`서울 소계`·`수도권 합계`). 소계는 정의상 끝행이 아니다.
#     ⑵ **병합 셀**(colSpan>1). 어느 열의 관행을 따라야 하는지 모호하다.
#     ⑶ 셀 **안**에서 일부 run 만 볼드인 것. `20명`·`부적정` 같은 수치 강조는 자율이다.
#   ★ **볼드를 더하지는 않는다.** 평문이 소수인 열은 세기만 한다 — 강조를 늘리는 쪽은
#     사람이 내용을 읽고 정할 일이다(ref-spec §6-2 「결재자가 3초에 집어야 할 것」).
#   ★ `save()` 에서 자동으로 돌리지 않는다. 테두리(⑩)는 「먹히느냐」의 문제라 자동이지만
#     볼드는 자유라, 매 빌드마다 조용히 되돌리면 `bold_column` 으로 칠한 편집 의도를 지운다.

_SUM_EXACT = {"계", "합", "전체", "총계", "합계", "소계", "누계", "평균", "총합", "총액"}
_SUM_SUFF = ("합계", "소계", "총계", "누계", "평균", "총합", "총액")
#   열 이름으로만 쓰이는 낱말 — 데이터 값으로 첫 칸에 오지 않는다 (내부 머리행 판정 ⑶)
_HEAD_WORD = {"구분", "항목", "분류", "연번", "번호", "순번", "구분내용"}


def _cellstr(tc):
    return "".join(txt(y) for y in tc.iter(Q("t"))).strip()


def is_sum_row(tr):
    """합계·소계 행인가 — 낱말로 본다 (근거는 위 ⑴)

    ★ 첫 칸만 보지 않는다 — 「지원분야|인원|지원분야|인원」처럼 열쌍을 나란히 둔 표는
      `계` 가 둘째 쌍의 첫 칸에 온다(실측 2026-09-19: 표11 T7 r5 `임팩트 / 2 / 계 / 20`).
      단독 낱말(`계`·`합계`·`소계`)은 어느 칸에 있어도 집계다. 접미형(`서울 소계`)은
      라벨 자리인 **첫 칸에서만** 본다 — 본문 문장에 우연히 걸리지 않게.
    """
    cs = _rowcells(tr)
    if not cs:
        return False
    for tc in cs:
        if "".join(_cellstr(tc).split()) in _SUM_EXACT:
            return True
    n = "".join(_cellstr(cs[0]).split())
    return 2 <= len(n) <= 12 and n.endswith(_SUM_SUFF)


def _boldset():
    return {c.get("id") for c in cps.findall(QH("charPr"))
            if c.find(QH("bold")) is not None}


def _own_runs(el):
    """el 자신의 텍스트 run — 중첩표 안은 뺀다 (그 표는 제 차례에 따로 본다)"""
    out = []
    for r in el.iter(Q("run")):
        if not "".join(txt(t) for t in r.findall("hp:t", NS)).strip():
            continue
        nested = False
        p = r.getparent()
        while p is not None and p is not el:
            if p.tag == Q("tbl"):
                nested = True
                break
            p = p.getparent()
        if not nested:
            out.append(r)
    return out


def _cellbold(tc, B):
    """셀의 볼드 상태 — True(전부) · False(전무) · "혼합"(일부 run) · None(빈 셀)"""
    rs = _own_runs(tc)
    if not rs:
        return None
    nb = sum(1 for r in rs if r.get("charPrIDRef") in B)
    return True if nb == len(rs) else (False if nb == 0 else "혼합")


def _index_cols(tbl):
    """머리행이 `연번`·`번호`류인 열 — 볼드 자리가 아니다 (`is_label_column` 과 같은 교리)"""
    out = set()
    for tc in _rowcells(_trs(tbl)[0]):
        if _cellstr(tc) in INDEX_HDR:
            a, n = _cspan(tc)
            out.update(range(a, a + n))
    return out


def _rowallbold(tr, B):
    rs = _own_runs(tr)
    return bool(rs) and all(r.get("charPrIDRef") in B for r in rs)


def _subhead_rows(tbl, B):
    """내부(반복·2단) 머리행 — 볼드가 관행인 자리이므로 열 다수결에서 뺀다.

    ★ 왜 자리와 문구로 가리나 — **서식으로는 못 가린다.** 실측 2026-09-19: 잡힌 행
      41개가 전부 「행 전체 볼드」였고, 셀 음영(`fillBrush`)은 이 문서군이 아예 쓰지
      않아 머리행과 본문이 똑같이 없었다. 테두리 서명도 40건 중 1건만 머리행과 같았다.
    ⑴ 머리행 **바로 다음 행**이 행 전체 볼드 — 2단 머리행이다. 병합 머리행 아래
      세부 머리행이 오는 꼴(실측 3건: 회의록 T1 r1 `소속|직위|성명` · 평가43 T31 r1
      `관리번호|이름|점수1` · 표96 T65 r1 `권역|지역|순번`).
    ⑵ 첫 칸 문구가 머리행 첫 칸과 **같고** 행 전체 볼드 — 머리행을 되풀이한 것
      (실측: 25번 T15 r3 `구분 | 9. 7.(월) …`, r0 도 `구분 | 9. 2.(수) …`).
    ⑶ 첫 칸이 **머리 낱말**(`구분`·`항목`·`분류` …)이고 행 전체 볼드 — 큰 표에 소표를
      여러 개 담은 꼴. 머리행 첫 칸과는 다를 수 있다(실측: 계획8 T3 r18·r21, 머리행은
      `사전훈련`). 이 낱말들은 데이터 값으로 첫 칸에 오지 않는다 — 열 이름이다.
    ⑷ 테두리 서명이 머리행과 **같고** 행 전체 볼드 — 서식상 머리행이다.
      실측에서 이 신호는 잡힌 행 40개 중 1개(표96 T72 r4 화살표 흐름도)에만 걸렸다.
    ★ 그래도 완전하지 않다 — 그래서 `autofix_table_bold()` 를 `save()` 에 넣지 않는다.
      사람이 `check.py` ⑱ 출력을 보고 돌린다.
    """
    trs = _trs(tbl)
    out = set()
    if len(trs) > 1 and _rowallbold(trs[1], B):
        out.add(1)
    h0 = _rowcells(trs[0])
    hw = _cellstr(h0[0]) if h0 else ""
    hsig = tuple(sorted(c.get("borderFillIDRef") for c in h0))
    for ri, tr in enumerate(trs):
        if ri == 0 or ri in out:
            continue
        cs = _rowcells(tr)
        if not cs or not _rowallbold(tr, B):
            continue
        c0 = _cellstr(cs[0])
        if (hw and c0 == hw) or "".join(c0.split()) in _HEAD_WORD \
           or tuple(sorted(c.get("borderFillIDRef") for c in cs)) == hsig:
            out.add(ri)
    return out


def _bold_targets(tbl, B):
    """(내릴 셀, 혼재 열 수, 셀 안 부분볼드 수, 연번열 볼드 셀 수)"""
    cols, part, idxb = {}, 0, []
    idxcols = _index_cols(tbl)
    subs = _subhead_rows(tbl, B)
    for ri, tr in enumerate(_trs(tbl)):
        if ri == 0 or is_sum_row(tr):
            continue
        for tc in _rowcells(tr):
            a, n = _cspan(tc)
            st = _cellbold(tc, B)
            if st is None:
                continue
            if st == "혼합":
                part += 1
                continue
            if n > 1:
                continue
            if st is True and a in idxcols:
                idxb.append(tc)          # 연번 열은 자리 자체가 틀렸다 — 머리행 판정과 무관
            if ri in subs:
                continue                 # 내부 머리행 — 열 다수결에서 뺀다
            cols.setdefault(a, {True: [], False: []})[st].append(tc)
    out, seen, mixed = [], set(), 0
    for tc in idxb:
        if id(tc) not in seen:
            seen.add(id(tc)); out.append(tc)
    for a in sorted(cols):
        nb, npl = len(cols[a][True]), len(cols[a][False])
        if nb and npl:
            mixed += 1
            if nb < npl:                       # 동점은 건드리지 않는다 — 관행을 못 고른다
                for tc in cols[a][True]:
                    if id(tc) not in seen:
                        seen.add(id(tc)); out.append(tc)
    return out, mixed, part, len(idxb)


def _all_bold_tbl(tbl, B):
    """본문 셀이 **전부** 볼드인 데이터표 — 강조가 아니라 본문이 된 것.

    ★ 열 다수결로는 안 잡힌다(혼재가 없으니 「일관」이다). 그런데 실측 2026-09-19 의
      25번 T13 활동사진 틀 7행이 바로 이 꼴이었다 — 복제원에서 통째로 딸려온다.
      교정하지 않고 **세기만** 한다. 작은 라벨표는 전부 볼드가 정상일 수 있다.
    """
    n = 0
    for ri, tr in enumerate(_trs(tbl)):
        if ri == 0:
            continue
        for tc in _rowcells(tr):
            st = _cellbold(tc, B)
            if st is None:
                continue
            if st is not True:
                return False
            n += 1
    return n >= 4


def _tbl_pick(ti, skip, only):
    """표를 지정해 빼거나 고른다 — 낱말 목록을 늘리는 대신 여기서 가린다.

    ★★ 왜 낱말을 안 늘리나 (사용자 확정 2026-09-19) — 남겨야 하는 볼드의 기준은
      **「다른 행에서 도출되는 행이면 남기고, 단순 나열이면 내린다」** 다.
      합계·소계는 낱말로 잡히지만 **결산 성격의 행은 낱말이 제각각**이다 —
      실측: 10번 붙임 T4 는 `목표 / 접수 / 달성률` 구조이고 `달성률` 행(200%·133%·
      196%·229%·212%)은 앞 두 행에서 계산돼 나오는 결산 행이라 합계행과 성격이 같다.
      `달성률`·`증감`·`비율` 을 낱말 목록에 넣으면 경계가 흐려져 `증감 내역` 같은
      나열 행까지 걸린다. **그래서 낱말은 합계 계열로 좁혀 두고, 이런 표는 명시 호출
      때 `skip=` 으로 뺀다.** 판단이 코드에 숨지 않고 호출 자리에 남는다.

        E.autofix_table_bold(skip=(4,))      # T4 결산 행은 그대로 둔다
        E.table_bold_audit(only=(10, 11))    # 그 두 표만 센다
    """
    return not (ti in skip or (only is not None and ti not in only))


def table_bold_audit(skip=(), only=None):
    """(혼재 열, 내릴 볼드 셀, 연번열 볼드 셀, 셀 안 부분볼드, 전부볼드 표) — 세기만 한다"""
    B = _boldset()
    mx = cell = idx = part = allb = 0
    for ti, tbl in enumerate(tables()):
        if not _data_tbl(ti, tbl) or not _tbl_pick(ti, skip, only):
            continue
        tg, m, p, ib = _bold_targets(tbl, B)
        mx += m; cell += len(tg); part += p; idx += ib
        if _all_bold_tbl(tbl, B):
            allb += 1
    return mx, cell, idx, part, allb


def autofix_table_bold(skip=(), only=None):
    """열 안에서 **소수**인 볼드 셀과 연번 열 볼드를 평문으로 내린다 — **멱등**.

    `header.xml` 의 기존 charPr 정의는 고치지 않는다 — `_plain_id` 가 같은 정의의
    평문을 재사용하거나 `derive_charpr` 로 쌍둥이를 파생한다 (R3).
    교정 뒤 그 열에는 볼드 셀이 남지 않으므로 2회차는 0칸이다.

    `skip` · `only` — **결산 행이 있는 표를 여기서 뺀다.** 근거는 `_tbl_pick` 주석.
    돌리기 전에 `table_bold_audit()` 과 ③ 검사 ⑱ 으로 **어느 표의 어느 행인지 먼저 본다.**
    """
    B = _boldset()
    n = 0
    for ti, tbl in enumerate(tables()):
        if not _data_tbl(ti, tbl) or not _tbl_pick(ti, skip, only):
            continue
        for tc in _bold_targets(tbl, B)[0]:
            n += plain_runs(tc)
    return n


def save():
    drop_fields()                                                             # ★ R11 개정
    check_fields()                                                            # 남은 짝이 있으면 여전히 막는다
    if AUTOFIX: autofix_body()                                                # ★ 2026-08-29
    autofix_break()                                                           # ★ 2026-09-05 어절·25% — 항상
    n_tb = autofix_table_borders()                                            # ★ 2026-09-19 표 정합성
    if n_tb:
        print("  ⚙ 자동 교정 — 표 좌우 테두리 %d칸 (셀 위치에 맞게 재배정)" % n_tb)
    for ls in list(sroot.iter(Q("linesegarray"))): ls.getparent().remove(ls)   # R6
    stree.write(SEC, encoding="UTF-8", xml_declaration=True, pretty_print=False)
    htree.write(HDR, encoding="UTF-8", xml_declaration=True, pretty_print=False)
    print("저장 완료")


# ── 복제원 자격 — 열리는가 · 변경추적이 남았는가 (검사 ㊴ · 도면 1 §4) ─────────
#   2026-08-16 회차 A-4. 그동안 스킬 산문으로만 막혀 있던 것을 코드로 내린다.
#   `check.py`(산출물) 와 `doctor.py`(레퍼런스 폴더) 가 같은 함수를 쓴다 — 두 벌이 되면 갈린다.
_TRACK_TAG = re.compile(r'<\w+:(trackChange\w*|trackchange\w*)\b', re.I)


def qualify(path):
    """복제원으로 쓸 수 있는 파일인가. `(ok, 막는 이유들, 참고, 못읽음)` 을 준다.

    ★ `못읽음` 을 따로 주는 이유 — 「읽을 수 없다」와 「읽히지만 자격이 없다」는 다르다.
      잠긴 문서는 나머지 검사를 돌릴 수 없어 멈춰야 하지만, 변경추적이 남은 문서는
      읽히므로 **검사를 끝까지 돌리고** 그 결함만 보고해야 한다.

    ★ 잠긴 문서는 읽기조차 안 된다. 암호·배포용으로 저장한 hwpx 는 zip 엔트리가
      암호화돼 `zipfile` 이 죽는다. 사용자가 「왜 안 되지」로 만나는 자리다.
    ★ 변경추적 **기록**이 남은 문서를 복제하면 그 기록이 결재본까지 따라간다.
      실측 1,458건 중 1건 — 드물지만 한 번 나면 사람이 못 알아챈다.
      `hh:trackchageConfig` **설정 태그는 모든 문서에 있다** — 이것만으로는 판정하지 않는다.
    """
    import zipfile as _zip
    bad, note = [], []
    try:
        z = _zip.ZipFile(path)
    except Exception as e:
        return False, ["zip 으로 안 열린다 (%s) — 손상이거나 hwpx 가 아니다" % type(e).__name__], [], True
    enc = [i.filename for i in z.infolist() if i.flag_bits & 0x1]
    if enc:
        return False, ["암호·배포용으로 잠겨 있다 — 엔트리 %d개가 암호화됐다. "
                       "한글에서 암호를 풀어 다시 저장해야 복제원이 된다" % len(enc)], [], True
    names = set(z.namelist())
    for need in ("Contents/section0.xml", "Contents/header.xml"):
        if need not in names:
            bad.append("%s 가 없다 — hwpx 구조가 아니다" % need)
    if bad:
        return False, bad, [], True
    try:
        sec = z.read("Contents/section0.xml").decode("utf-8", errors="replace")
        hdr = z.read("Contents/header.xml").decode("utf-8", errors="replace")
    except Exception as e:
        return False, ["본문을 못 읽는다 (%s) — 암호·배포용 문서일 수 있다" % type(e).__name__], [], True
    rec = [t for t in _TRACK_TAG.findall(sec + hdr) if "config" not in t.lower()]
    if rec:
        bad.append("변경추적 기록이 %d개 남아 있다 — 복제하면 결재본까지 따라간다. "
                   "한글에서 「검토 → 변경 내용 적용/취소」 후 저장한다" % len(rec))
    m = re.search(r'trackchageConfig flags="(\d+)"', hdr)
    if m:
        note.append("변경추적 설정 flags=%s" % m.group(1))
    return (not bad), bad, note, False


# ══════════════════════════════════════════════════════════════════════
#  표 수술 — 과업 스크립트가 매번 다시 타이핑하던 것들 (2026-08-16 회차 D)
#
#  ④ R1 이 「엔진을 재타이핑하지 않는다」고 선언해 놓고, 정작 우리 작업 방식이
#  과업마다 `_renumber`·`_add_mid_row`·`_del_mid_row`·`_put`·`_add_cols` 를 다시 적었다.
#  과업이 하나 늘 때마다 오타가 들어올 자리가 생겼고, 실제로 `_add_cols` 가
#  「2열→4열」로 굳어 있어 Ⅳ 표를 3열로 못 늘렸다 (도면 2 §1-2).
#
#  ★ 여기 올린 함수들은 그 지역본과 **글자 그대로 같은 동작**을 하도록 옮겼다.
#    모집 계획을 다시 빌드해 sha 가 같은지로 확인한다 (도면 2 §6 회귀).
# ══════════════════════════════════════════════════════════════════════
def _trs(tbl): return tbl.findall("hp:tr", NS)
def _tcs(tr):  return tr.findall("hp:tc", NS)


def renumber(tbl):
    """행을 넣거나 뺀 뒤 `rowAddr`·`rowCnt`·`sz.height` 를 다시 맞춘다 (④ R16).

    ★ `clone_row` 는 있는데 **그 뒤가 없었다.** 검사 ①(행번호 연속)과 ㉓(높이합)이
      걸리는 사고는 거의 전부 이 재부여를 빠뜨려서 난다.

    ★★ **세로합침(rowSpan>1) 표에서는 높이를 건드리지 않는다** — 합쳐진 셀의 height 가
       여러 행 몫이라 행별 max 합이 과산정된다. 실측: 공문 두문표에서 15832→20725 로
       부풀었다 (2026-08-16 회차 D 리뷰). ㉓ 이 병합표 판정을 보류하는 것과 같은 이유다.
       그런 표는 rowAddr·rowCnt 만 다시 매기고 알린다.
    """
    trs = _trs(tbl)
    for ri, tr in enumerate(trs):
        for tc in _tcs(tr):
            tc.find("hp:cellAddr", NS).set("rowAddr", str(ri))
    tbl.set("rowCnt", str(len(trs)))
    merged = any(int(sp.get("rowSpan")) > 1
                 for sp in tbl.iter(Q("cellSpan")) if sp.get("rowSpan"))
    if merged:
        print("renumber — 세로합침 표라 sz.height 는 그대로 둔다 (행별 합산이 과산정된다)")
    else:
        tot = sum(max(int(tc.find("hp:cellSz", NS).get("height")) for tc in _tcs(tr))
                  for tr in trs)
        tbl.find("hp:sz", NS).set("height", str(tot))
    return len(trs)


def add_row(tbl, src=-2, after=None):
    """`src` 행을 복제해 `after` 뒤에 넣는다. 기본은 **끝행 바로 앞의 중간행**을
    복제해 같은 자리에 넣는 것 — 테두리 역할이 그대로 유지된다.

    돌려주는 것은 새 행. 채우는 것은 `put_row` 가 한다.
    """
    trs = _trs(tbl)
    ref = trs[src]
    new = clone_row(ref)
    (trs[after] if after is not None else ref).addnext(new)
    renumber(tbl)
    return new


def del_row(tbl, ri=-2):
    """행 하나를 지운다. 기본은 중간행 — 머리·첫행·끝행은 건드리지 않는다."""
    trs = _trs(tbl)
    tbl.remove(trs[ri])
    renumber(tbl)


def put_row(tbl, ri, spec, ppr=None, cpr=None):
    """표를 **인덱스가 아니라 참조로** 채운다.

    ★ `E.tables()[i]` 는 표를 복제하거나 지우면 밀린다. 표 요소를 직접 들고 다닌다.
      `spec` 은 `{colAddr: "값"}` 또는 `{colAddr: ["줄1","줄2"]}`.
    """
    tr = _trs(tbl)[ri]
    for tc in _tcs(tr):
        ca = int(tc.find("hp:cellAddr", NS).get("colAddr"))
        if ca in spec:
            v = spec[ca]
            set_cell(tc, v if isinstance(v, list) else [v], ppr, cpr)


def add_cols(tbl, widths, at=0, n=None, roles=None, bf=None):
    """열을 늘린다 — `at` 열을 `n` 번 복제해 그 뒤에 넣고 폭을 다시 나눈다.

    ★ 폭 총합을 보존한다 — 첫행 폭합 = `sz.width` 가 실측 99% 다.
      `widths` 의 길이가 최종 열 수이므로 **몇 열이든** 된다
      (지역본은 「2열→4열」이 박혀 있어 3열로 못 늘렸다 — 도면 2 §1-2).
    ★ `roles` 를 주면 행별 위치 역할(머리/첫/중간/끝)로 새 셀의 `borderFillIDRef` 를
      `bf[role][1]`(가운데 열) 로 맞춘다. `bf` 는 `border_roles()` 가 읽어낸 지도다.
    """
    trs = _trs(tbl)
    if n is None:
        n = len(widths) - len(_tcs(trs[0]))
    if n < 1:
        raise ValueError("늘릴 열이 없다 — widths %d개, 지금 %d열"
                         % (len(widths), len(_tcs(trs[0]))))
    for ri, tr in enumerate(trs):
        src = _tcs(tr)[at]
        mid_bf = bf[roles[ri]][1] if (roles and bf) else None
        anchor = src
        for _ in range(n):
            new = copy.deepcopy(src)
            strip_ls(new); strip_fields(new)
            if mid_bf is not None:
                new.set("borderFillIDRef", mid_bf)
            anchor.addnext(new)
            anchor = new
        for ci, tc in enumerate(_tcs(tr)):
            tc.find("hp:cellAddr", NS).set("colAddr", str(ci))
            tc.find("hp:cellSz", NS).set("width", str(widths[ci]))
    tbl.set("colCnt", str(len(widths)))
    tbl.find("hp:sz", NS).set("width", str(sum(widths)))


def donors(tbl, col_addr, keep=None):
    """그 열에서 **1×1 셀만** 모은다 — 복제해 쓸 수 있는 셀.

    ★ 병합 셀(`colSpan`·`rowSpan` > 1)을 복제하면 **한글이 강제 종료된다.**
      복제할 셀을 고를 때는 반드시 이걸로 거른다 (② §5).
    """
    out = []
    for tr in _trs(tbl):
        for tc in _tcs(tr):
            if int(tc.find("hp:cellAddr", NS).get("colAddr")) != col_addr:
                continue
            sp = tc.find("hp:cellSpan", NS)
            if sp is None or (int(sp.get("colSpan")) == 1 and int(sp.get("rowSpan")) == 1):
                if keep is None or keep(tc):
                    out.append(tc)
    return out


def border_roles(tbl):
    """복제원에서 **테두리 역할 지도를 읽어낸다** — 머리/첫/중간/끝 × 첫/가운데/끝 열.

    ★ `borderFill` id 는 **문서마다 다르다.** 상수로 박으면 다른 복제원에서 어긋난다
      (지역본의 `BF` 가 그 상수였다). 그래서 **읽어내고, 사람이 확인하게 찍는다.**
      자동 추론이 틀릴 수 있다는 것이 이 함수의 전제다 (도면 2 §2-B).

        {"머리": (첫열, 가운데, 끝열), "첫": …, "중간": …, "끝": …}

    ★★ **2열 표에는 가운데 열이 없다.** 그런 표에서 가운데를 물으면 `None` 을 준다 —
       첫 판이 `tcs[len//2]` 로 끝열 id 를 가운데라고 내놨다. 조용히 틀린 답이었고,
       그대로 썼으면 새 열의 테두리가 통째로 어긋났을 것이다 (2026-08-16 회차 D).
       가운데가 필요하면 `border_roles_scan()` 으로 **3열 이상인 표**에서 읽는다.
    """
    trs = _trs(tbl)
    if len(trs) < 3:
        return {}
    def _row(tr):
        tcs = _tcs(tr)
        if not tcs:
            return None
        g = lambda tc: tc.get("borderFillIDRef")
        return (g(tcs[0]), g(tcs[len(tcs) // 2]) if len(tcs) >= 3 else None, g(tcs[-1]))
    out = {"머리": _row(trs[0]), "첫": _row(trs[1]),
           "중간": _row(trs[len(trs) // 2]), "끝": _row(trs[-1])}
    return {k: v for k, v in out.items() if v}


def border_roles_scan(root_el=None, quiet=False):
    """문서에서 **가장 넉넉한 표**(열 많고 행 많은)를 골라 테두리 역할 지도를 읽는다.

    새 복제원을 처음 다룰 때 `BF` 상수를 손으로 채우는 대신 여기서 읽고 **눈으로 확인한다.**
    돌려주는 것은 `(지도, 읽어낸 표 요소)`.
    """
    _need()
    src = root_el if root_el is not None else sroot
    best, bmap, bkey = None, {}, (0, 0)
    for tb in src.iter(Q("tbl")):
        trs = _trs(tb)
        if len(trs) < 3:
            continue
        key = (len(_tcs(trs[0])), len(trs))
        if key[0] >= 3 and key > bkey:
            m = border_roles(tb)
            # ★ 머리행이 3열이어도 **다른 행이 병합돼 2칸뿐**이면 그 행의 가운데는 없다.
            #   None 이 하나라도 있으면 이 표는 지도로 쓸 수 없다 — 넘어간다.
            #   (공문 두문표가 정확히 그 꼴이라 첫 판이 「가운데 None」을 내놨다 · 회차 D)
            if len(m) == 4 and not any(v[1] is None for v in m.values()):
                best, bmap, bkey = tb, m, key
    if not quiet:
        if best is None:
            print("테두리 역할 — 쓸 만한 표가 없다 (3열·3행 이상이면서 병합으로 끊기지 않은 표)")
        else:
            print("테두리 역할 (%d열 × %d행 표에서 읽음) — **눈으로 확인한다**" % bkey)
            for k in ("머리", "첫", "중간", "끝"):
                if k in bmap:
                    print("   %-3s 첫열 %-3s 가운데 %-3s 끝열 %s" % ((k,) + bmap[k]))
    return bmap, best


def inline_table(tbl):
    """떠 있는 표를 글자처럼(인라인) 만든다 (④ §4.3).

    ★ 실측 표의 10% 가 떠 있다. 떠 있는 표는 쪽을 넘길 때 본문과 따로 논다.
      엔진에 대응이 없던 유일한 인라인 조작이었다.
    """
    n = 0
    if tbl.get("treatAsChar") != "1":
        tbl.set("treatAsChar", "1"); n += 1
    for k, v in (("textWrap", "TOP_AND_BOTTOM"), ("textFlow", "BOTH_SIDES")):
        if tbl.get(k) is not None and tbl.get(k) != v:
            tbl.set(k, v); n += 1
    pos = tbl.find("hp:pos", NS)
    if pos is not None:
        for k, v in (("treatAsChar", "1"), ("affectLSpacing", "0"),
                     ("vertRelTo", "PARA"), ("horzRelTo", "COLUMN")):
            if pos.get(k) is not None and pos.get(k) != v:
                pos.set(k, v); n += 1
    return n


def find_tbl(root_el, *head, **kw):
    """머리행 텍스트로 표를 찾는다 — `colCnt` 로 고르면 안 된다.

    ★ 두문표(수신자·발신 칸)가 `colCnt` 로는 예산표와 구별되지 않아
      **비목이 수신자 칸에 들어간 사고**가 있었다 (ref-pack §3-2).
      `head` 에 준 낱말이 **전부** 머리행에 있어야 그 표다.
    """
    want = [re.sub(r"[\s\u3000]+", "", h) for h in head]
    hits = []
    for tb in root_el.iter(Q("tbl")):
        trs = _trs(tb)
        if not trs:
            continue
        htxt = re.sub(r"[\s\u3000]+", "",
                      "".join(txt(y) for y in trs[0].iter(Q("t"))))
        if all(w in htxt for w in want):
            hits.append(tb)
    if kw.get("all"):
        return hits
    if not hits:
        raise LookupError("머리행에 %s 가 다 있는 표가 없다" % " · ".join(head))
    if len(hits) > 1:
        raise LookupError("머리행 %s 인 표가 %d개다 — 낱말을 더 준다"
                          % (" · ".join(head), len(hits)))
    return hits[0]
