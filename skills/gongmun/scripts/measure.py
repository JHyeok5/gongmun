# -*- coding: utf-8 -*-
"""결재본을 재서 문서 관행을 센다 (3.0).

    cli.py profile build [--apply]     기결재 과업의 결재본을 재어 「문서 관행」 초안을 낸다 (적는 것은 잠정까지)
    cli.py profile update [--apply]    다시 센다 — 확정으로 올릴 만한 항목 · 관행이 바뀐 것 같은 항목

★ 배우는 방식은 학습이 아니라 **세기**다. 결재본 한 건마다 항목의 값을 하나 읽고(`doc`), 최근 결재본에서
  같은 값이 몇 건인지 센다(`tally`). 세는 단위는 「항목 × 문서 종류(공문 · 붙임)」 하나뿐이다.
★ 세어서 적는 것은 **잠정**까지다. 확정(어긋나면 막는다)으로 올리는 것은 사용자에게 묻고
  `profile confirm` 으로 한다 — 결재가 났다고 칸 정렬까지 결재권자가 본 것은 아니다.
★ 확정된 값과 최근 결재본이 어긋나면 「관행이 바뀐 것 같다」고 **알리기만** 한다. 혼자 바꾸지 않는다.
★ 잰 값은 `%LOCALAPPDATA%\\gongmun\\cache\\` 에 둔다 — 작업 폴더 밖이고, 지워도 결재본에서 다시 잰다.
  사용자 층이 아니다(검사는 `_설정.md` 만 본다).
"""
import _enc  # noqa: F401  — 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import hashlib
import io
import json
import os
import re
import zipfile
from collections import Counter

VER = 1                        # 재는 법이 바뀌면 올린다 — 캐시가 버려진다
RECENT = 10                    # 종류마다 최근 몇 건을 세나
PROMOTE_N = 3                  # 이만큼 모이고
PROMOTE_SHARE = 0.8            # 이 비율이 같으면 확정을 제안한다
KINDS = ("공문", "붙임")
ONLY = {"공문 날짜 빈칸": ("공문",), "날짜 0 표기": ("공문",), "공문 표 글자 크기": ("공문",)}

_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
_HH = "http://www.hancom.co.kr/hwpml/2011/head"
NS = {"hp": _HP, "hh": _HH}
SPECIAL = {"fwSpace": "　", "nbSpace": " ", "tab": "\t", "lineBreak": "\n"}


def Q(t):
    return "{%s}%s" % (_HP, t)


def QH(t):
    return "{%s}%s" % (_HH, t)


def _txt(t):
    out = [t.text or ""]
    for c in t:
        tag = c.tag.split("}")[-1] if isinstance(c.tag, str) else ""
        out.append(SPECIAL.get(tag, ""))
        out.append(c.tail or "")
    return "".join(out)


def _ptext(p):
    return "".join(_txt(y) for r in p.findall("hp:run", NS) for y in r.findall("hp:t", NS))


def _in_tbl(el):
    return any(a.tag == Q("tbl") for a in el.iterancestors())


def is_gongmun(path, text=""):
    base = os.path.basename(path)
    parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
    if base.startswith("공문") or parent.startswith("공문"):
        return True
    if parent.startswith("붙임"):
        return False
    return ("수신자" in text and "경유" in text) or "수신자" in text[:400]


MONEY_HEAD = ("금액", "금액(원)", "금액(단위:원)", "예산금액(원)", "집행금액", "집행금액(원)", "가입금액", "집행액", "소요액")
TEXT_HEAD = ("산출내역", "산출내용", "내용", "주요내용", "주요훈련내용", "주요운영내용")
_ALIGN = {"RIGHT": "오른쪽", "CENTER": "가운데", "JUSTIFY": "양쪽", "LEFT": "왼쪽", "DISTRIBUTE": "양쪽"}
_SPREAD_RE = re.compile(r"(?<![가-힣])(?:[가-힣] ){1,3}[가-힣]\s*[:：]")
_LABEL_RE = re.compile(r"^\s*(?:[가-힣]\.|\d+[.)]|[□○◦▪\-·])?\s*[가-힣]{2,6}\s*[:：]")
_ODD_MARK = re.compile(r"^\s*[￭▪‣◦◇]")
_STD_MARK = re.compile(r"^\s*[□○\-·]")
_GREET = re.compile(r"(주시기\s*바랍니다|요청합니다|요청드립니다|기원합니다|부탁드립니다|알려\s*드립니다|안내합니다|드립니다)$")


def _top(counter, share):
    """가장 많은 값이 share 이상이면 그 값, 아니면 None."""
    tot = sum(counter.values())
    if not tot:
        return None
    v, n = counter.most_common(1)[0]
    return v if n / float(tot) >= share else None


def doc(path):
    """결재본 한 건 → {"종류": 공문|붙임, 항목: 값} — 읽히지 않은 항목은 없다(None 을 넣지 않는다). 못 열면 {}."""
    try:
        from lxml import etree
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            secs = sorted(n for n in names if re.match(r"Contents/section\d+\.xml$", n))
            s_all = [etree.fromstring(z.read(n)) for n in secs]
            h = etree.fromstring(z.read("Contents/header.xml"))
    except Exception:                                        # noqa: BLE001 — 잠긴 파일 · 구형 · 깨진 zip
        return {}
    if not s_all:
        return {}
    paras = [p for s in s_all for p in s.iter(Q("p"))]
    body = [p for p in paras if not _in_tbl(p)]
    all_text = "".join(_ptext(p) for p in paras)
    gm = is_gongmun(path, all_text)
    got = {"종류": "공문" if gm else "붙임"}

    # 줄 나눔 · 최소 공백 — 쓰이는 paraPr 을 문단 수로 센다
    pp = {x.get("id"): x for x in h.iter(QH("paraPr"))}
    brk, cond = Counter(), Counter()
    for p in paras:
        d = pp.get(p.get("paraPrIDRef"))
        if d is None:
            continue
        bs = d.find(QH("breakSetting"))
        if bs is not None and bs.get("breakNonLatinWord"):
            brk[bs.get("breakNonLatinWord")] += 1
        if d.get("condense") is not None:
            cond[d.get("condense")] += 1
    v = _top(brk, 0.9)
    if v in ("BREAK_WORD", "KEEP_WORD"):
        got["줄 나눔"] = "어절" if v == "BREAK_WORD" else "글자"
    v = _top(cond, 0.9)
    if v is not None and v.isdigit() and 25 <= 100 - int(v) <= 100:
        got["최소 공백"] = "%d%%" % (100 - int(v))

    # 본문 종결 — 검사 ㉖ 과 같은 가름
    narr = nominal = 0
    for p in body:
        t = re.sub(r"[\s　]+", " ", _ptext(p)).strip().rstrip(".")
        if len(t) < 12:
            continue
        if re.search(r"(합니다|습니다)$", t):
            if gm and (re.search(r"(아래와 같이|위와 관련하여)", t) or _GREET.search(t)):
                continue
            narr += 1
        elif re.search(r"(하였|되었|[였았었])다$", t) or t.endswith("다"):
            narr += 1
        elif re.search(r"[가-힣)]$", t):
            nominal += 1
    if narr + nominal >= 5:
        if narr == 0:
            got["본문 종결"] = "단어·어절"
        elif narr / float(narr + nominal) >= 0.6:
            got["본문 종결"] = "서술형"

    # 공문 날짜 빈칸 · 날짜 0 표기 — 고정폭 빈칸은 글자가 아니라 요소 <hp:fwSpace/> 다
    if gm:
        FW, CH, NB = "", "", ""            # 요소 고정폭 · 전각 문자 · U+00A0 문자

        def mark(p):
            o = []
            for r in p.findall("hp:run", NS):
                for y in r.findall("hp:t", NS):
                    o.append((y.text or "").replace("　", CH).replace(" ", NB))
                    for c in y:
                        tag = c.tag.split("}")[-1] if isinstance(c.tag, str) else ""
                        o.append(FW if tag == "fwSpace" else SPECIAL.get(tag, ""))
                        o.append((c.tail or "").replace("　", CH).replace(" ", NB))
            return "".join(o)

        def in_reg(p):
            return any("생산등록번호" in "".join(tb.itertext()) for tb in p.iterancestors(Q("tbl")))

        txt = "\n".join(mark(p) for p in paras if not in_reg(p))
        sp = "[ " + FW + CH + NB + "]"
        gaps, zero, nd = Counter(), 0, 0
        for m in re.finditer(r"(?:(?:19|20)\d{2}|[’‘']\d{2})\." + sp + r"*\d{1,2}\." + sp + r"*\d{1,2}\.", txt):
            d = m.group(0)
            nd += 1
            kinds = set(c for c in d if c in (" ", FW, CH, NB))
            gaps["고정폭" if kinds == {FW} else "일반" if kinds == {" "} else "섞임"] += 1
            if re.search(r"\." + sp + r"*0\d", d):
                zero += 1
        v = _top(gaps, 0.9)
        if v in ("고정폭", "일반"):
            got["공문 날짜 빈칸"] = v
        if nd and not zero:
            got["날짜 0 표기"] = "안 붙임"

    # 금액 한글 병기
    with_, without = 0, 0
    for m in re.finditer(r"금\s?([\d,]+)\s?원\s*(?:\(([^)]{0,40})\))?", "\n".join(_ptext(p) for p in paras)):
        par = m.group(2)
        if par is not None and re.fullmatch(r"금?[일이삼사오육칠팔구십백천만억조]+원?", par.strip()):
            with_ += 1
        else:
            without += 1
    if with_ and not without:
        got["금액 한글 병기"] = "병기"

    # 항목명 벌림 — 표 밖 본문만 (표 안 라벨의 벌림은 서식일 수 있다)
    spread = sum(1 for p in body if _SPREAD_RE.search(_ptext(p)))
    labels = sum(1 for p in body if _LABEL_RE.match(_ptext(p)))
    if spread:
        got["항목명 벌림"] = "벌려 씀"
    elif labels >= 2:
        got["항목명 벌림"] = "붙여 씀"

    # 셀 세로 정렬 — 결재·시행란(열 20개 이상)은 뺀다
    va = Counter()
    tbls = [tb for s in s_all for tb in s.iter(Q("tbl"))]
    for tb in tbls:
        if int(tb.get("colCnt") or 0) >= 20:
            continue
        for sl in tb.iter(Q("subList")):
            va[sl.get("vertAlign") or "?"] += 1
    v = _top(va, 0.9)
    if v in ("CENTER", "TOP"):
        got["셀 세로 정렬"] = "가운데" if v == "CENTER" else "위"

    # 금액 열 · 내용 열 정렬 — 머리행 이름을 정확히 맞춘다(검사 ⑩)
    def align_of(tc):
        sl = tc.find("hp:subList", NS)
        p = sl.find("hp:p", NS) if sl is not None else None
        d = pp.get(p.get("paraPrIDRef")) if p is not None else None
        a = d.find(QH("align")) if d is not None else None
        return a.get("horizontal") if a is not None else None

    cols = {"금액 열 정렬": Counter(), "내용 열 정렬": Counter()}
    for tb in tbls:
        trs = tb.findall("hp:tr", NS)
        if len(trs) < 2:
            continue
        for hc in trs[0].findall("hp:tc", NS):
            hd = re.sub(r"[\s　]+", "", "".join(_txt(y) for y in hc.iter(Q("t"))))
            key = "금액 열 정렬" if hd in MONEY_HEAD else "내용 열 정렬" if hd in TEXT_HEAD else None
            ca = hc.find("hp:cellAddr", NS)
            if key is None or ca is None:
                continue
            for tr in trs[1:]:
                for tc in tr.findall("hp:tc", NS):
                    a2 = tc.find("hp:cellAddr", NS)
                    sp2 = tc.find("hp:cellSpan", NS)
                    if a2 is not None and a2.get("colAddr") == ca.get("colAddr") and (sp2 is None or sp2.get("colSpan") == "1"):
                        al = align_of(tc)
                        if al:
                            cols[key][al] += 1
    for key, c in cols.items():
        v = _top(c, 0.7)
        if v in _ALIGN:
            got[key] = _ALIGN[v]

    # 공문 표 글자 크기 — 본문 최빈 크기(글자 수로)와 표 글자
    if gm:
        cp = {c.get("id"): c for c in h.iter(QH("charPr"))}

        def size_of(runs):
            c = Counter()
            for r in runs:
                d = cp.get(r.get("charPrIDRef"))
                t = "".join(_txt(y) for y in r.findall("hp:t", NS)).strip()
                if d is not None and t and (d.get("height") or "").isdigit():
                    c[int(d.get("height"))] += len(t)
            return c.most_common(1)[0][0] if c else None

        base = size_of([r for s in s_all for r in s.iter(Q("run")) if not _in_tbl(r)])
        rel = Counter()
        for tb in tbls:
            if int(tb.get("colCnt") or 0) >= 20:
                continue
            tv = "".join(_txt(y) for y in tb.iter(Q("t"))).replace("　", "").replace(" ", "")
            if sum(k in tv for k in ("수신자", "경유", "제목")) >= 2 or "생산등록번호" in tv:
                continue                                     # 두문 · 등록 표
            sz = size_of(list(tb.iter(Q("run"))))
            if base and sz:
                rel["본문 −1pt" if sz == base - 100 else "본문과 같음" if sz == base else "그 밖"] += 1
        v = _top(rel, 0.9)
        if v in ("본문 −1pt", "본문과 같음"):
            got["공문 표 글자 크기"] = v

    # 항목 기호 — 편람 밖 기호가 하나도 없고 편람 기호를 쓴다
    odd = sum(1 for p in paras if _ODD_MARK.match(_ptext(p)))
    std = sum(1 for p in paras if _STD_MARK.match(_ptext(p)))
    if std and not odd:
        got["항목 기호"] = "편람"
    return got


# ── 캐시 — 작업 폴더 밖 · 지워도 다시 잰다 ─────────────────────────────────────
def cache_dir():
    base = os.environ.get("GONGMUN_CACHE_HOME") or os.environ.get("LOCALAPPDATA")
    if base:
        return os.path.join(base, "gongmun", "cache") if not os.environ.get("GONGMUN_CACHE_HOME") else base
    return os.path.join(os.path.expanduser("~"), ".cache", "gongmun")


def _cache_path(root):
    key = hashlib.sha1(os.path.normcase(os.path.abspath(root)).encode("utf-8")).hexdigest()[:12]
    return os.path.join(cache_dir(), "measure-%s.json" % key)


def _cache_load(root):
    try:
        d = json.load(io.open(_cache_path(root), encoding="utf-8"))
        return d.get("files", {}) if d.get("ver") == VER else {}
    except Exception:                                        # noqa: BLE001
        return {}


def _cache_save(root, files):
    try:
        os.makedirs(cache_dir(), exist_ok=True)
        with io.open(_cache_path(root), "w", encoding="utf-8") as f:
            json.dump({"ver": VER, "files": files}, f, ensure_ascii=False)
    except Exception:                                        # noqa: BLE001 — 캐시는 없어도 된다
        pass


# ── 세기 ───────────────────────────────────────────────────────────────────
def samples(root, recent=RECENT):
    """기결재 과업의 결재본을 종류마다 최근 recent 건 재어 준다 → [{"path","종류","mtime", 항목: 값…}]"""
    import filing
    import proof
    files = []
    for task, info in filing.walk_tasks(root):
        if info.get("kind") != "결재건" or info.get("state") != "기결재":
            continue
        for rel in proof.finals(task):
            p = os.path.join(task, *rel.split("/"))
            try:
                st = os.stat(p)
            except OSError:
                continue
            files.append((st.st_mtime, st.st_size, p))
    files.sort(reverse=True)
    cache, new_cache, out, taken = _cache_load(root), {}, [], Counter()
    for mt, size, p in files:
        if all(taken[k] >= recent for k in KINDS):
            break
        key = os.path.relpath(p, root).replace(os.sep, "/")
        c = cache.get(key)
        if c and c.get("mt") == int(mt) and c.get("size") == size:
            vals = c["vals"]
        else:
            vals = doc(p)
        if not vals:
            continue
        new_cache[key] = {"mt": int(mt), "size": size, "vals": vals}
        kind = vals.get("종류")
        if taken[kind] >= recent:
            continue
        taken[kind] += 1
        out.append(dict(vals, path=p, mtime=mt))
    _cache_save(root, dict(cache, **new_cache))
    return out


def tally(samps):
    """{항목: {"n", "top", "m", "share", "by": {종류: Counter}, "split": 종류마다 다수가 다른가}}"""
    import practice
    out = {}
    for k in practice.catalog():
        kinds = ONLY.get(k, KINDS)
        by = {kd: Counter(s[k] for s in samps if s.get("종류") == kd and s.get(k)) for kd in kinds}
        allc = Counter()
        for c in by.values():
            allc.update(c)
        n = sum(allc.values())
        top, m = allc.most_common(1)[0] if n else (None, 0)
        tops = set(c.most_common(1)[0][0] for c in by.values() if c)
        out[k] = {"n": n, "top": top, "m": m, "share": (m / float(n)) if n else 0.0, "by": by, "split": len(tops) > 1}
    return out


def verdict(t):
    """한 항목의 센 결과 → 「확정 후보」·「잠정」·「갈림」·「없음」"""
    if not t["n"]:
        return "없음"
    if t["share"] < PROMOTE_SHARE:
        return "갈림"
    return "확정 후보" if t["n"] >= PROMOTE_N else "잠정"


def _basis(t, day):
    return "결재본 %d건 중 %d건 · %s 셈" % (t["n"], t["m"], day)


def run(root, sub, args, apply, out=print):
    import practice
    day = datetime.date.today().isoformat()
    prof = practice.load(root)
    if not prof.path:
        out("`_설정.md` 가 없다 — 작업 폴더를 먼저 세운다(`setup --check`)")
        return 1
    if prof.newer:
        out("「문서 관행」 절이 이 스킬이 모르는 형식(%s)이다 — 스킬을 갱신한다" % prof.format)
        return 1
    samps = samples(root)
    nk = Counter(s["종류"] for s in samps)
    if not samps:
        out("잴 결재본이 없다 — 기결재 과업이 아직 없다. 결재본을 `bring` 으로 들이면 잰다(종류마다 3건 이상이면 확정을 제안할 수 있다)")
        return 0
    out("결재본 %d건을 쟀다 — 공문 %d · 붙임 %d (종류마다 최근 %d건까지)" % (len(samps), nk["공문"], nk["붙임"], RECENT))
    if min(nk["공문"], nk["붙임"]) < PROMOTE_N:
        out("  ⓘ 종류마다 %d건 이상이어야 확정을 제안한다 — 지금은 대부분 「잠정」에 머문다(결재본 10건 안팎을 권한다)" % PROMOTE_N)
    ta = tally(samps)
    ups, ask, drift = {}, [], []
    out("")
    out("| 항목 | 결재본에서 읽은 값 | 건수 | 지금 값 | 판정 |")
    out("|---|---|---|---|---|")
    for k in practice.catalog():
        t = ta[k]
        cv, clv = prof.rule(k)
        vd = verdict(t)
        if vd == "없음":
            line = "읽히지 않음"
        elif vd == "갈림":
            line = "갈림 — %s" % " · ".join("%s %d" % (v, n) for v, n in sum((Counter(c) for c in t["by"].values()), Counter()).most_common(3))
            ask.append("%s — %s. 어느 쪽이 이 기관의 방식인가" % (k, line[5:]))
        else:
            line = vd
            if t["split"]:
                line += " (공문과 붙임이 다르다 — %s)" % " / ".join("%s %s" % (kd, c.most_common(1)[0][0]) for kd, c in t["by"].items() if c)
                ask.append("%s — 공문과 붙임이 다르게 읽힌다. 하나로 정할지 묻는다" % k)
        out("| %s | %s | %s | %s(%s) | %s |" % (k, t["top"] or "—", ("%d/%d" % (t["m"], t["n"])) if t["n"] else "—", cv, clv, line))
        if vd in ("확정 후보", "잠정") and not t["split"]:
            if clv == "확정":
                if t["top"] != cv and vd == "확정 후보":
                    drift.append("%s — 확정 값은 「%s」인데 최근 결재본 %d건 중 %d건이 「%s」로 읽힌다" % (k, cv, t["n"], t["m"], t["top"]))
            elif sub == "build" or (k in prof.rows and prof.rows[k]["확정도"] == "잠정") or t["top"] != cv:
                if (t["top"], "잠정") != (cv, clv) or sub == "update":
                    ups[k] = (t["top"], "잠정", _basis(t, day))
    promote = [k for k in ups if verdict(ta[k]) == "확정 후보"]
    out("")
    if drift:
        out("★ 관행이 바뀐 것 같다 — 혼자 바꾸지 않는다. 사용자에게 묻는다:")
        for d in drift:
            out("   · %s" % d)
        out("   바뀐 것이 맞으면 `profile confirm <항목> <새 값> \"<사용자 말>\" --apply`")
    if promote:
        out("★ 확정으로 올릴 만한 항목 %d개 — **사용자에게 묻고** 올린다(확정된 항목은 어긋나면 막는다):" % len(promote))
        for k in promote:
            out("   · %s = %s (%s)" % (k, ups[k][0], ups[k][2]))
        out("   맞다고 하면 `profile confirm <항목> \"<사용자 말>\" --apply`")
    if ask:
        out("? 물어볼 것 %d개 — 모아서 한 번에 묻는다:" % len(ask))
        for a_ in ask:
            out("   · %s" % a_)
    if not ups:
        out("적을 것이 없다 — 「문서 관행」 절은 그대로다")
        return 0
    out("")
    out("%s 줄 %d개 — %s" % ("적을" if not apply else "적는", len(ups), " · ".join("%s=%s" % (k, v[0]) for k, v in ups.items())))
    if not apply:
        out("미리보기다 — 「잠정」으로 적으려면 같은 명령에 `--apply` (잠정은 알리기만 한다)")
        return 0
    path, ch = practice.write(root, ups, "문서 관행 — 결재본 %d건을 재어 잠정으로 적음" % len(samps), day=day)
    out("✔ `%s` 의 「문서 관행」 절에 적었다 — %d줄 바뀜" % (os.path.basename(path), len(ch)))
    return 0


# ── 기관 값 후보 읽기 (3.0 · 설치 — 「파일에서 못 얻은 것만 묻는다」) ─────────────────────
#   결재본·결재 목록에서 기관명 · 부서 · 결재번호 앞부분의 **후보**를 센다. 적지 않는다 — 보여 주고 확인받는다.
_ORG_NO = re.compile(r"(?<![가-힣A-Za-z0-9])([가-힣A-Za-z][가-힣A-Za-z0-9·]{1,19})-(\d{1,6})(?!\d)")
_ORG_DATE = re.compile(r"^\s*\(?\s*(?:20)?\d{2}\s*\.")
_ORG_SIGN = ("총장", "학장", "교장", "원장", "이사장", "센터장", "단장", "관장", "소장", "본부장", "시장", "군수", "구청장",
             "도지사", "장관", "청장", "처장", "교육감", "교육장", "사장", "회장", "위원장", "대표이사", "대표")


def _org_hwpx(path):
    """공문 한 건 → {"접두": {…}, "머리": 기관명 후보, "명의": 발신명의 후보} — 못 열면 None."""
    try:
        from lxml import etree
        with zipfile.ZipFile(path) as z:
            secs = sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n))
            roots = [etree.fromstring(z.read(n)) for n in secs]
    except Exception:                                        # noqa: BLE001
        return None
    texts = [_ptext(p).replace("\u3000", " ").strip() for r in roots for p in r.iter(Q("p"))]
    texts = [t for t in texts if t]
    got = {"접두": set(), "머리": None, "명의": None}
    for t in texts:
        for m in _ORG_NO.finditer(t):
            tail = t[m.end():]
            if _ORG_DATE.match(tail) or re.search(r"(시행|접수|문서번호)\s*$", t[:m.start()]):
                got["접두"].add(m.group(1) + "-")
    for t in texts[:12]:                                     # 머리 — 맨 앞의 짧은 줄(행정기관명)
        if "○" in t and len(t) <= 30:
            break                                            # 자리표가 남은 문서(골격) — 머리를 읽지 않는다
        if len(t) <= 30 and not re.search(r"[\d:：]|수신|경유|제목|내부결재|참조", t):
            got["머리"] = t
            break
    for t in reversed(texts[-40:]):                          # 발신명의 — 뒤쪽의 「…장」 한 줄
        u = t.replace(" ", "")
        if 4 <= len(u) <= 30 and u.endswith(_ORG_SIGN) and not re.search(r"[\d:：○]", u):
            got["명의"] = t
            break
    return got


def _org_xls(path):
    """결재 목록(.xls) → 문서번호 앞부분 Counter — xlrd 가 없거나 형식이 다르면 None."""
    try:
        import xlrd
        sh = xlrd.open_workbook(path).sheet_by_index(0)
    except Exception:                                        # noqa: BLE001
        return None
    col = None
    for r in range(min(20, sh.nrows)):
        vals = [str(sh.cell_value(r, c)).strip() for c in range(sh.ncols)]
        if "문서번호" in vals:
            col, top = vals.index("문서번호"), r
            break
    if col is None:
        return None
    c = Counter()
    for r in range(top + 1, sh.nrows):
        m = re.match(r"^(.+?-)\d{1,6}\s*$", str(sh.cell_value(r, col)).strip())
        if m:
            c[m.group(1)] += 1
    return c


def org(paths):
    """결재본(.hwpx)·결재 목록(.xls) 여럿 → 기관 값 후보.

    {"파일": n, "못 읽음": [...], "접두": Counter(문서 수), "대장": Counter(줄 수), "머리": Counter, "명의": Counter}
    """
    r = {"파일": 0, "못 읽음": [], "접두": Counter(), "대장": Counter(), "머리": Counter(), "명의": Counter()}
    for p in paths:
        low = p.lower()
        if low.endswith(".xls"):
            c = _org_xls(p)
            if c is None:
                r["못 읽음"].append(os.path.basename(p) + " (xlrd 가 없거나 「문서번호」 열을 못 찾았다)")
            else:
                r["파일"] += 1
                r["대장"].update(c)
        elif low.endswith(".hwpx"):
            g = _org_hwpx(p)
            if g is None:
                r["못 읽음"].append(os.path.basename(p))
                continue
            r["파일"] += 1
            for k in g["접두"]:
                r["접두"][k] += 1
            for k in ("머리", "명의"):
                if g[k]:
                    r[k][g[k]] += 1
        else:
            r["못 읽음"].append(os.path.basename(p) + " (`.hwpx` · `.xls` 만 읽는다)")
    return r


def org_values(paths):
    """`org()` 의 후보에서 값 하나씩을 고른다 — 가장 많이 나온 것. 묻지 않는 첫 준비(`setup.py --init`)가 쓴다.

    {"파일": n, "못 읽음": [...], 이름: (값 또는 None, [다른 후보…])} — 이름은 기관명 · 부서 · 결재번호 앞부분 · 발신명의.
    결재번호 앞부분은 결재 목록(.xls)이 있으면 그것이 먼저다. 부서는 그 앞부분에서 읽는다(`org_report` 와 같은 규칙).
    """
    r = org(paths)

    def pick(c):
        tops = [k for k, _ in c.most_common()]
        return (tops[0], tops[1:4]) if tops else (None, [])
    pre = pick(r["대장"] if r["대장"] else r["접두"])
    return {"파일": r["파일"], "못 읽음": r["못 읽음"],
            "기관명": pick(r["머리"]), "결재번호 앞부분": pre,
            "부서": (pre[0].rstrip("-"), []) if pre[0] else (None, []),
            "발신명의": pick(r["명의"])}


def org_report(paths, out=print):
    """`setup.py --read <파일>…` — 기관 값 후보를 찍는다. 적지 않는다."""
    r = org(paths)
    out("기관 값 후보 — 읽은 파일 %d건 · 적지 않는다. 사용자에게 보여 주고 맞는지 확인받는다" % r["파일"])
    for x in r["못 읽음"]:
        out("  ⚠ 못 읽음 — %s" % x)

    def line(name, c, unit):
        if not c:
            out("  %s — 파일에서 못 읽었다 → 묻는다" % name)
            return None
        tops = c.most_common(3)
        out("  %s — %s" % (name, " · ".join("`%s` (%d%s)" % (k, n, unit) for k, n in tops)))
        return tops[0][0]
    pre = line("결재번호 앞부분", r["대장"], "줄 · 결재 목록") if r["대장"] else line("결재번호 앞부분", r["접두"], "건")
    if r["대장"] and r["접두"]:
        out("    (공문 본문에서는 — %s)" % " · ".join("`%s` %d건" % kv for kv in r["접두"].most_common(3)))
    if pre:
        out("  부서 — `%s` (결재번호 앞부분에서 · 처리과 이름이 다르면 사용자가 고친다)" % pre.rstrip("-"))
    else:
        out("  부서 — 파일에서 못 읽었다 → 묻는다")
    line("기관명 (공문 머리)", r["머리"], "건")
    if r["명의"]:
        out("  발신명의 — %s" % " · ".join("`%s` (%d건)" % kv for kv in r["명의"].most_common(3)))
    out("다음 — 위 값이 맞는지 한 번에 묻고 `_설정.md` §1 에 적는다. 사업명 줄임말(§2)은 파일에 없다 — 묻는다")
    if r["접두"] and len(r["접두"]) > 1 and not r["대장"]:
        out("  ⓘ 앞부분이 여럿이다 — 「1. 관련」에 인용한 다른 부서·기관의 번호가 섞였을 수 있다. 이 부서의 것을 묻는다")
    return 0 if r["파일"] else 1


def after_approve(root, out=print):
    """결재 전환 뒤 — 올릴 만한 항목·바뀐 것 같은 항목이 있을 때만 한두 줄 알린다(쓰지 않는다)."""
    try:
        import practice
        prof = practice.load(root)
        if not prof.path or prof.newer:
            return
        ta = tally(samples(root))
        up, dr = [], []
        for k in practice.catalog():
            t = ta[k]
            if verdict(t) != "확정 후보" or t["split"]:
                continue
            cv, clv = prof.rule(k)
            if clv == "확정":
                if t["top"] != cv:
                    dr.append("%s(확정 %s ↔ 결재본 %s %d/%d)" % (k, cv, t["top"], t["m"], t["n"]))
            elif not (prof.legacy and k not in prof.rows):
                up.append("%s=%s(%d/%d)" % (k, t["top"], t["m"], t["n"]))
        if up:
            out("ⓘ 문서 관행 — 확정으로 올릴 만한 항목: %s · `profile update` 로 보고 사용자에게 묻는다" % " · ".join(up[:4]))
        if dr:
            out("★ 문서 관행 — 관행이 바뀐 것 같다: %s · `profile update`" % " · ".join(dr[:3]))
    except Exception:                                        # noqa: BLE001 — 결재 전환을 막지 않는다
        pass
