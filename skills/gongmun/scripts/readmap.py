# -*- coding: utf-8 -*-
"""읽기 지도 — 렌더 없이 문서의 쪽·줄 배치를 글로 그려 AI 가 가독성을 판단하게 한다.

    python3 "${SKILL_DIR}/scripts/readmap.py" "<문서>.hwpx"            # 지도 + 관찰
    python3 "${SKILL_DIR}/scripts/readmap.py" "<문서>.hwpx" --page 6   # 그 쪽만 자세히
    python3 "${SKILL_DIR}/scripts/readmap.py" "<문서>.hwpx" --full     # 독자용 전문 — 글을 자르지 않고 표 칸까지 (2.30.2)

★ `--full` 은 ⑦ 독자 확인에서 쪽 이미지가 없을 때 독자에게 주는 글이다(`dispatch … reader`).
  지도(배치 요약)는 문단을 44자에서 자르고 표는 머리 칸만 보여 독자가 「괄호가 안 닫혔다」「표가 비었다」처럼
  **없는 멈칫**을 냈다(2.30.1 실폴더 시험). 전문은 문단을 통째로, 표는 행마다 칸 글자를 다 싣는다.

★ 판정하지 않는다. 「무엇이 어디에 있고 어떻게 꺾이는가」와 「눈여겨볼 자리」만 낸다.
  고칠지 말지는 이 출력을 읽은 AI 가 ⑥ 의 여섯 눈으로 판단한다(원칙 2).

★ 배치의 출처는 둘이다.
  실측 — 한글에서 저장한 파일은 문단마다 `linesegarray` 를 들고 있다. 한글이 계산한
         줄 시작 위치(textpos)·세로 위치(vertpos)라 렌더와 같다. 비용 0.
  추정 — 우리 빌드는 `linesegarray` 를 지운다(검사 ㉒). 그때는 셀 폭과 글자 폭(ems)으로
         어절 단위 줄바꿈을 흉내 낸다. 쪽 경계는 모른다.
  읽기 전용. 문서를 고치지 않는다.
"""
import _enc  # noqa: F401  한글 인코딩 고정
import sys, re, zipfile, unicodedata
from collections import Counter, defaultdict
from lxml import etree


def L(el):
    return etree.QName(el).localname


def kids(el, name):
    return [c for c in el if L(c) == name]


def ems(t):
    # ★ 3.2 — U+3000 은 고정폭 빈칸(fwSpace) — 실측 0.25em (hwpx.em_of 와 같게)
    return sum(0.25 if c == "\u3000" else 1.0 if unicodedata.east_asian_width(c) in ("W", "F") else 0.5 for c in t)


class Doc:
    def __init__(self, path):
        z = zipfile.ZipFile(path)
        self.sec = etree.fromstring(z.read("Contents/section0.xml"))
        hdr = etree.fromstring(z.read("Contents/header.xml"))
        self.cw = {}
        for c in hdr.iter():
            if L(c) != "charPr":
                continue
            h = int(c.get("height", 1000))
            ra = next((x for x in c if L(x) == "ratio"), None)
            sp = next((x for x in c if L(x) == "spacing"), None)
            r = int(ra.get("hangul")) / 100 if ra is not None else 1
            s = int(sp.get("hangul")) / 100 if sp is not None else 0
            self.cw[c.get("id")] = h * r * (1 + s)
        pp = next((x for x in self.sec.iter() if L(x) == "pagePr"), None)
        mg = next((x for x in pp if L(x) == "margin"), None) if pp is not None else None
        self.body_w = (int(pp.get("width")) - int(mg.get("left")) - int(mg.get("right"))) if mg is not None else 42520
        self.actual = any(L(x) == "linesegarray" for x in self.sec.iter())


def ptext(p):
    """문단 글자 — 안긴 표는 뺀다. 탭은 한 칸."""
    out = []
    for run in kids(p, "run"):
        for t in run:
            if L(t) != "t":
                continue
            out.append(t.text or "")
            for c in t:
                # ★ 한글 textpos 는 강제 줄바꿈·탭을 한 글자로 센다. 빼면 뒤 줄이 전부 밀린다
                #   (실측 2026-09-23 — 사용자가 Shift+Enter 로 나눈 셀에서 줄이 한 글자씩 어긋났다)
                # ★ 묶음 빈칸(nbSpace)·고정폭 빈칸(fwSpace, Alt+Space)도 한 글자다 (3.1.2). 버리면 공문 날짜
                #   「2026.<fw/>1.<fw/>9.」가 「2026.1.9.」로 붙어 보이고, 그 뒤 줄 시작이 날짜마다 두 글자씩 밀린다
                #   (실측: 공개 문서 194개 문단 — 버리면 62곳에서 마지막 줄 시작이 글 길이를 넘었다 · 한 글자로 세면 3곳)
                out.append({"tab": "\t", "lineBreak": "\n", "nbSpace": " ", "fwSpace": "　"}.get(L(c), ""))
                out.append(c.tail or "")
    return "".join(out)


def charw(doc, p):
    run = next(iter(kids(p, "run")), None)
    return doc.cw.get(run.get("charPrIDRef") if run is not None else None, 1000)


def segs(p):
    la = next(iter(kids(p, "linesegarray")), None)
    if la is None:
        return []
    return [(int(s.get("textpos")), int(s.get("vertpos"))) for s in la if L(s) == "lineseg"]


# ★ 추정 보정 — 한글은 어절 사이 공백을 줄여(최소 공백 25%) 한 줄에 조금 더 넣는다.
#   2026-09-23 실측: 한글 저장 문서 40개 · 셀 문단 5,878개를 반씩 나눠 맞춘 값.
#   1.00 → 처음 보는 문서 95.9% · 1.06 → 97.7% (틀린 쪽은 대부분 한 줄 더 잡는 쪽 — 놓치지 않는 방향)
CAL = 1.06


def wrap_est(text, avail, cw):
    """어절 단위 탐욕 줄바꿈 추정. 어절 하나가 한 줄보다 길면 글자 단위로 자른다."""
    if avail <= 0 or not text:
        return [text]
    cap = avail / cw
    lines, cur = [], ""
    for w in re.split(r"(\s+)", text):
        if not w:
            continue
        if ems(cur + w) <= cap or not cur.strip():
            cur += w
            while ems(cur) > cap:
                k = 1
                while ems(cur[:k + 1]) <= cap:
                    k += 1
                lines.append(cur[:k]); cur = cur[k:]
        else:
            lines.append(cur.rstrip()); cur = w.lstrip()
    if cur:
        lines.append(cur)
    return lines


def lines_of(doc, p, avail):
    t = ptext(p)
    sg = segs(p)
    if sg and doc.actual:
        pos = [a for a, _ in sg if a <= len(t)] or [0]
        return [t[a:b] for a, b in zip(pos, pos[1:] + [len(t)])], True
    return wrap_est(t, avail * CAL, charw(doc, p)), False


def cell_info(tc):
    addr = next((x for x in tc if L(x) == "cellAddr"), None)
    sz = next((x for x in tc if L(x) == "cellSz"), None)
    mg = next((x for x in tc if L(x) == "cellMargin"), None)
    w = int(sz.get("width")) if sz is not None else 0
    ml = int(mg.get("left")) if mg is not None else 510
    mr = int(mg.get("right")) if mg is not None else 510
    if ml >= 4294967295: ml = 510
    if mr >= 4294967295: mr = 510
    r = int(addr.get("rowAddr")) if addr is not None else 0
    c = int(addr.get("colAddr")) if addr is not None else 0
    return r, c, w - ml - mr


def cell_paras(tc):
    sub = next((x for x in tc if L(x) == "subList"), None)
    return kids(sub, "p") if sub is not None else []


# ── 관찰 ─────────────────────────────────────────────────────────────
HANGEUL_OR_DIGIT = re.compile(r"[가-힣A-Za-z0-9]")
TERM = re.compile(r"[가-힣A-Za-z0-9]+(?:[/·&][가-힣A-Za-z0-9]+)+")


def line_obs(lines, where, obs, head=False):
    joined = "".join(lines).replace("\n", " ")
    if any("\n" in x for x in lines):
        obs.append((where, "손으로 나눈 줄(Shift+Enter) — 사람의 판단이 있는 자리", joined[:70]))
    for i in range(1, len(lines)):
        a, b = lines[i - 1], lines[i]
        if a.endswith("\n"):
            continue
        if a and b and HANGEUL_OR_DIGIT.match(a[-1]) and HANGEUL_OR_DIGIT.match(b[0]):
            obs.append((where, "어절이 줄에서 쪼개짐", f"…{a[-6:]}|{b[:6]}…"))
    if len(lines) >= 2 and 0 < ems(lines[-1].strip()) <= 2:
        obs.append((where, "마지막 줄에 한두 글자만 남음", f"…|{lines[-1].strip()}"))
    if head and len(lines) >= 2:
        obs.append((where, "머리글이 두 줄로 꺾임", " | ".join(x.strip() for x in lines)))
    if joined.count("•") >= 2:
        obs.append((where, "한 문단에 글머리 여러 개", joined[:70]))
    if " · " in joined and re.search(r"[가-힣]·[가-힣]", joined.replace(" · ", " | ")):
        obs.append((where, "' · '가 항목 사이와 이름 안에 함께 쓰임", joined[:70]))
    if " / " in joined and re.search(r"[가-힣A-Za-z]/[가-힣A-Za-z]", joined.replace(" / ", " | ")):
        obs.append((where, "' / '가 항목 사이와 이름 안에 함께 쓰임", joined[:70]))


def build(path):
    doc = Doc(path)
    page, last_v = 1, -1
    pages = defaultdict(list)       # 쪽 → [(종류, 요약)]
    obs = []                        # (자리, 무엇, 발췌)
    terms = defaultdict(lambda: defaultdict(set))   # 정규화 → 표기 → 쪽
    table_vals = defaultdict(set)   # 셀 글자 → 표 번호
    ti = 0
    prev_kind, prev_text = None, ""
    for p in kids(doc.sec, "p"):
        if p.get("pageBreak") == "1" and pages[page]:
            page += 1; last_v = -1
        sg = segs(p)
        if sg and doc.actual:
            v = sg[0][1]
            if last_v >= 0 and v < last_v:
                # 쪽이 바뀌기 직전 블록이 짧은 소제목이면 쪽 끝 외톨이
                if prev_kind == "문단" and 0 < len(prev_text.strip()) <= 30 and re.match(r"^\s*([0-9]+\.|[가-하]\.|[Ⅰ-Ⅹ])", prev_text):
                    obs.append((f"{page}쪽 끝", "소제목이 쪽 끝에 홀로 남음", prev_text.strip()[:40]))
                page += 1
            last_v = v
        tbls = [x for x in p.iter() if L(x) == "tbl"]
        top_tbls = [t for t in tbls if not any(L(a) == "tbl" for a in t.iterancestors() if a is not p and a in tbls)]
        if top_tbls:
            for tbl in top_tbls:
                ti += 1
                rows = int(tbl.get("rowCnt", 0)); cols = int(tbl.get("colCnt", 0))
                grid = defaultdict(dict)
                tall = 0
                for tc in tbl.iter():
                    if L(tc) != "tc" or next((a for a in tc.iterancestors() if L(a) == "tbl"), None) is not tbl:
                        continue
                    r, c, avail = cell_info(tc)
                    all_lines, texts = [], []
                    for cp in cell_paras(tc):
                        ln, _ = lines_of(doc, cp, avail)
                        all_lines.append(ln); texts.append(ptext(cp).strip())
                        line_obs(ln, f"{page}쪽 표{ti} r{r}c{c}", obs, head=(r == 0 and rows > 2))
                    txt = " ".join(t for t in texts if t)
                    grid[r][c] = txt
                    tall = max(tall, sum(len(x) for x in all_lines))
                    if len(txt) >= 6 and r > 0:
                        table_vals[txt].add(ti)
                    for m in TERM.finditer(txt):
                        terms[re.sub(r"[/·&]", "|", m.group(0))][m.group(0)].add(page)
                # 모든 행이 같은 값인 열
                if rows >= 4:
                    for c in range(cols):
                        vals = [grid[r].get(c) for r in range(1, rows) if grid[r].get(c)]
                        if len(vals) >= 3 and len(set(vals)) == 1:
                            obs.append((f"{page}쪽 표{ti} c{c}", "모든 행이 같은 값", vals[0][:30]))
                head = " | ".join((grid[0].get(c) or "")[:10] for c in range(cols))
                pages[page].append(("표", f"표{ti} {rows}×{cols} [{head}] 가장 긴 칸 {tall}줄"))
            prev_kind, prev_text = "표", ""
        else:
            ln, real = lines_of(doc, p, doc.body_w)
            t = "".join(ln).strip()
            if t:
                line_obs(ln, f"{page}쪽 본문", obs)
                pages[page].append(("문단", f"{len(ln)}줄 {t[:44]}"))
                for m in TERM.finditer(t):
                    terms[re.sub(r"[/·&]", "|", m.group(0))][m.group(0)].add(page)
                prev_kind, prev_text = "문단", t
    # 같은 말 다른 표기
    for k, forms in terms.items():
        if len(forms) >= 2:
            desc = " / ".join(f"「{f}」 {','.join(map(str, sorted(pg)))}쪽" for f, pg in forms.items())
            obs.append(("문서 전체", "같은 말이 다르게 적힘", desc))
    # 다른 표에서 되풀이
    rep = defaultdict(list)
    for v, t in table_vals.items():
        if len(t) >= 2:
            rep[tuple(sorted(t))].append(v)
    for t, vs in rep.items():
        obs.append(("문서 전체", f"표 {','.join(map(str, t))}에 같은 칸 {len(vs)}개",
                    " · ".join(v[:16] for v in vs[:4]) + (" …" if len(vs) > 4 else "")))
    return doc, pages, obs


# ── 독자용 전문 (2.30.2) ─────────────────────────────────────────────
_SIGN_WORDS = re.compile(r"결\s*재|기\s*안|검\s*토|협\s*조|전\s*결|담\s*당|팀\s*장|단\s*장|과\s*장")


def _cell_text(tc):
    """칸 글자 — 칸 안 문단은 「 / 」 로 잇고, 안긴 표는 [안긴 표: …] 로 펼친다."""
    parts = []
    for cp in cell_paras(tc):
        t = ptext(cp).replace("\n", " / ").strip()
        if t:
            parts.append(t)
        for run in kids(cp, "run"):
            for inner in kids(run, "tbl"):
                rows = _table_rows(inner)
                if rows:
                    parts.append("[안긴 표: " + " ; ".join(" | ".join(c for c in r if c) for r in rows if any(r)) + "]")
    return " / ".join(parts)


def _table_rows(tbl):
    """표 → [[칸 글자…]…] — 칸 주소(rowAddr·colAddr) 자리에. 합친 칸은 첫 자리에만."""
    grid = defaultdict(dict)
    for tr in kids(tbl, "tr"):
        for tc in kids(tr, "tc"):
            r, c, _w = cell_info(tc)
            grid[r][c] = _cell_text(tc)
    if not grid:
        return []
    ncol = max(max(cs) for cs in grid.values()) + 1
    return [[grid[r].get(c, "") for c in range(ncol)] for r in sorted(grid)]


def fulltext(path):
    """독자용 전문 — (머리 줄, [줄…]). 쪽 경계는 한글이 저장한 배치가 있을 때만 안다."""
    doc = Doc(path)
    page, last_v, ti = 1, -1, 0
    out = ["── 1쪽"] if doc.actual else []
    for p in kids(doc.sec, "p"):
        sg = segs(p)
        newpage = p.get("pageBreak") == "1" and len(out) > 1
        if sg and doc.actual:
            v = sg[0][1]
            if last_v >= 0 and v < last_v:
                newpage = True
            last_v = v
        if newpage and doc.actual:
            page += 1
            out += ["", "── %d쪽" % page]
        t = ptext(p).replace("\n", " / ").strip()
        if t:
            out.append(t)
        for run in kids(p, "run"):
            for tbl in kids(run, "tbl"):
                ti += 1
                rows = _table_rows(tbl)
                cells = [c for r in rows for c in r]
                empty = sum(1 for c in cells if not c)
                # 결재란 — 빈 칸이 많고, 짧은 직책 칸(기안·검토·결재·전결…)이 둘 이상. 두문 표의 「내부결재」 한 칸으로는 아니다
                roles = {c for c in cells if c and len(c) <= 8 and _SIGN_WORDS.search(c)}
                sign = bool(cells) and empty * 5 >= len(cells) * 2 and len(roles) >= 2
                head = "[표 %d · %d행 %d열%s]" % (ti, len(rows), len(rows[0]) if rows else 0,
                                              " · 결재란 — 서명·날인은 그림이라 글로 안 보인다" if sign else "")
                out.append(head)
                for r in rows:
                    out.append("| " + " | ".join(c if c else " " for c in r) + " |")
    mode = "쪽 경계는 한글이 저장한 배치(실측)" if doc.actual else "쪽 경계 모름(한글에서 저장한 배치가 없다)"
    head = ("문서 글 — %s · 표 %d개 · %s\n"
            "(쪽 이미지 대신 글로 옮겼다 · 문단은 자르지 않았다 · 표는 행마다 「|」로 칸을 나눴고 칸 안 줄바꿈은 「 / 」)"
            % (path.replace("\\", "/").split("/")[-1], ti, mode))
    return head, out


def main(argv):
    if not argv:
        print(__doc__); return 2
    if "--full" in argv:
        head, lines = fulltext([a for a in argv if a != "--full"][0])
        print(head)
        print()
        print("\n".join(lines))
        return 0
    only = None
    if "--page" in argv:
        only = int(argv[argv.index("--page") + 1])
    doc, pages, obs = build(argv[0])
    mode = "실측(한글 저장 배치)" if doc.actual else "추정(글자 폭 계산 · 쪽 경계 모름)"
    print(f"읽기 지도 — 배치 {mode} · {len(pages)}쪽 · 관찰 {len(obs)}건")
    print("※ 관찰은 판정이 아니다. 고칠지는 ⑥ 여섯 눈으로 판단한다.\n")
    for pg in sorted(pages):
        if only and pg != only:
            continue
        blocks = pages[pg]
        n_lines = sum(int(re.match(r"(\d+)줄", b).group(1)) for k, b in blocks if k == "문단")
        print(f"── {pg}쪽 · 블록 {len(blocks)} · 본문 {n_lines}줄")
        for k, b in (blocks if only else blocks[:14]):
            print(f"   {k:<2} {b}")
        if not only and len(blocks) > 14:
            print(f"   … {len(blocks) - 14}개 더")
    print("\n── 관찰")
    kinds = Counter(o[1] for o in obs)
    for k, n in kinds.most_common():
        print(f"   {n:>3}  {k}")
    print()
    for w, k, x in obs:
        if only and not (w.startswith(f"{only}쪽") or w == "문서 전체"):
            continue
        print(f"   [{w}] {k} — {x}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
