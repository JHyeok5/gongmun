# -*- coding: utf-8 -*-
"""내어쓰기 정합 — 렌더 이미지로 잰다 (2026-11-08 신설 · A).

    python3 "${SKILL_DIR}/scripts/hangcheck.py" <쪽 이미지 폴더 또는 파일…> [--tol 2] [--json]

★ 왜 — 어느 행사 과업지시서(기결재 과업지시서를 복제원으로)의 ❍ 문단은 넘어간 줄이 첫 줄 본문과 안 맞았는데
  check·render·gate 가 전부 통과했다. 렌더의 「왼쪽 끝 어긋남」은 **판과 판 사이**의 줄 왼쪽 끝만 견주므로
  한 판 안에서 넘어간 줄이 어긋난 것은 못 본다.

## 어떻게 재나 (96dpi · A4 794×1123px 쪽 이미지)

1. **표 세로선**을 세로 범위와 함께 찾는다 → 같은 세로선이 걸친 줄끼리 구역으로 묶어 구역마다 칸을 나눈다
   (한 쪽에 칸 나눔이 다른 표가 둘 있어도 섞이지 않는다). 표 가로선은 문단 경계로 본다
2. 칸마다 글줄 띠를 찾고, 줄마다 **첫 글자**(이어진 잉크 열 묶음)와 그 뒤 첫 잉크 x(= 첫 줄 본문 시작)를 뽑는다
3. **글머리 줄** — 첫 글자 모양이 기호(❍○◎□◇ 속 빈 고리 · ●■◆ 꽉 찬 · · 점 · - 줄표)이고 뒤 빈칸이
   글자 높이의 0.4 이상(자모 사이 1~3px 와 가른다)이며, 같은 쪽 줄머리에 같은 모양이 또 나오거나
   상하좌우가 대칭이다(한글 「마」의 ㅁ, 영문 Q 를 거른다)
4. 그 아래 줄이 같은 문단이면(새 글머리·※ 같은 대칭 기호·번호(1. 가. 1))로 시작하지 않고, 줄 간격 안이고,
   가로선을 안 넘고, x 가 글머리 x−2 ~ 본문 x+8 안) → **넘어간 줄**. 첫 x 를 첫 줄 본문 시작과 견준다.
   그 창 밖이라도 **앞 줄이 칸 오른쪽 끝까지 찼으면**(= 문단이 줄을 넘겼다) 넘어간 줄로 본다 —
   복제원 값을 물려받아 **더 들어간** 줄(+22·+29·+90px, 2026-11-09 사용자 원본 실측)을 옛 창은 놓쳤다
5. ±tol px(기본 2)를 넘으면 어긋남 — 렌더 요약의 「내어쓰기 어긋남」. 경고다(판정은 눈으로)
6. **같은 단계 글머리끼리**(2026-11-09) — 같은 칸에서 글머리 x 가 0.6L 안에 모인 줄을 한 단계로 보고, 글머리
   시작·본문 시작이 그 묶음의 가장 흔한 x 와 tol 넘게 다르면 센다. 굵은 ❍ 문단(자간 0)이 보통 ❍ 문단(자간 −6)보다
   3~4px 오른쪽에서 시작한 것을 문단 안 검사는 못 봤다 → 엔진 `E.align_hangs()` 가 머리를 같은 자간으로 뗀다

실측(2026-11-08~09 행사 과업 렌더 24벌, 2020·2024) — 맞춘 문서 0~2px(안티에일리어싱 ±1), 오탐 0.
사용자 원본(복제원 값 그대로) — 더 들어간 줄 +90 · +29 · +22px 을 잡는다.
번호 글머리(1. 가. 1))는 재지 않는다 — 계산 규칙이 다르다(엔진 hang()).
"""
import _enc  # 한글 인코딩 고정
import json
import os
import re
import sys

DARK = 140


def _open(path):
    try:
        from PIL import Image
        im = Image.open(path).convert("L")
        w, h = im.size
        data = im.tobytes()
        return w, h, data
    except ImportError:
        import pymupdf
        pm = pymupdf.Pixmap(path)
        if pm.n != 1:
            pm = pymupdf.Pixmap(pymupdf.csGRAY, pm)
        return pm.width, pm.height, bytes(pm.samples)


def _rules(w, h, d, x_lo, x_hi):
    """표 세로선 — [x0, x1, y0, y1]. 세로로 길게(쪽 높이 3% 이상) 이어진 어두운 열을 이웃끼리 묶는다.
    선마다 **세로 범위**를 갖는다 — 한 쪽에 칸 나눔이 다른 표가 둘 있으면 표마다 따로 자른다."""
    need = max(20, h // 33)
    rules = []
    for x in range(x_lo, x_hi):
        st = None
        for y in range(h + 1):
            on = y < h and d[y * w + x] < DARK
            if on and st is None:
                st = y
            elif not on and st is not None:
                if y - st >= need:
                    for r in rules:
                        if 0 <= x - r[1] <= 2 and st <= r[3] and y - 1 >= r[2]:
                            r[1] = x; r[2] = min(r[2], st); r[3] = max(r[3], y - 1)
                            break
                    else:
                        rules.append([x, x, st, y - 1])
                st = None
    return rules


def _zones(h, rules):
    """같은 세로선 묶음이 걸친 줄끼리 — [(y0, y1, [선…])]."""
    out, cur, key = [], None, None
    for y in range(h):
        k = tuple(i for i, r in enumerate(rules) if r[2] <= y <= r[3])
        if k != key:
            if cur:
                out.append(cur)
            cur, key = [y, y, [rules[i] for i in k]], k
        else:
            cur[1] = y
    if cur:
        out.append(cur)
    return out


def _glyph(d, w, x0, x1, y0, y1):
    """[x0,x1]×[y0,y1] 안 잉크의 꼭 맞는 상자와 모양 값."""
    pts = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if d[y * w + x] < DARK]
    if not pts:
        return None
    gx0, gx1 = min(p[0] for p in pts), max(p[0] for p in pts)
    gy0, gy1 = min(p[1] for p in pts), max(p[1] for p in pts)
    gw, gh = gx1 - gx0 + 1, gy1 - gy0 + 1
    prof = [sum(1 for y in range(gy0, gy1 + 1) if d[y * w + x] < DARK) for x in range(gx0, gx1 + 1)]
    rprof = [sum(1 for x in range(gx0, gx1 + 1) if d[y * w + x] < DARK) for y in range(gy0, gy1 + 1)]

    def runs(seq):
        n, on = 0, False
        for v in seq:
            if v and not on:
                n += 1
            on = v
        return n
    mx, my = (gx0 + gx1) // 2, (gy0 + gy1) // 2
    ix0, ix1, iy0, iy1 = gx0 + gw // 3, gx1 - gw // 3, gy0 + gh // 3, gy1 - gh // 3   # 가운데 1/3 상자
    inner = sum(1 for x, y in pts if ix0 <= x <= ix1 and iy0 <= y <= iy1)
    # ★ 2.32.2 — 줄마다 잉크의 세로 가운데가 얼마나 오르내리나. 줄표(-)는 곧고 물결표(~)는 오르내린다
    cys = []
    for x in range(gx0, gx1 + 1):
        ys = [y for y in range(gy0, gy1 + 1) if d[y * w + x] < DARK]
        if ys:
            cys.append(sum(ys) / float(len(ys)))
    wave = (max(cys) - min(cys)) if cys else 0
    return {"x0": gx0, "y0": gy0, "w": gw, "h": gh, "n": len(pts), "prof": prof, "inner": inner, "wave": wave,
            "symv": sum(abs(rprof[i] - rprof[-1 - i]) for i in range(len(rprof))) / float(sum(rprof) or 1),
            "vr": runs([d[y * w + mx] < DARK for y in range(gy0, gy1 + 1)]),
            "hr": runs([d[my * w + x] < DARK for x in range(gx0, gx1 + 1)]),
            "hole": not (d[my * w + mx] < DARK)}


def _shape(g, L, band_y0, band_y1):
    """첫 글자 모양 — "ring"(속 빈 고리·네모 ❍○◎□◇) · "solid"(●■◆▪•) · "dot"(·) · "dash"(-) · None.
    「sym」은 좌우 대칭 정도(0 이 완전 대칭). ❍ 는 오른쪽 아래 그림자가 있어 0.4~0.6 이다."""
    if not g:
        return None, 9
    w_, h_ = g["w"], g["h"]
    p = g["prof"]
    sym = sum(abs(p[i] - p[-1 - i]) for i in range(len(p))) / float(sum(p) or 1)
    cy = (g["y0"] + h_ / 2.0 - band_y0) / float(max(1, band_y1 - band_y0 + 1))
    sq = abs(w_ - h_) <= 0.35 * max(w_, h_)
    if 0.3 * L <= w_ <= 1.0 * L and 0.3 * L <= h_ <= 1.0 * L and sq:
        mid = p[len(p) // 3: len(p) - len(p) // 3] or p
        if g["inner"] <= 1 and g["vr"] >= 2 and g["hr"] >= 2 and max(mid) <= 0.5 * h_:
            return "ring", sym                            # 속(가로세로 가운데 1/3)이 비었다 — 한글은 속에 획이 있다
        if g["n"] >= 0.6 * w_ * h_ and w_ <= 0.8 * L:
            return "solid", sym
    if 0.12 * L <= w_ <= 0.45 * L and 0.12 * L <= h_ <= 0.45 * L and sq and g["n"] >= 0.5 * w_ * h_ and 0.25 <= cy <= 0.75:
        return "dot", sym
    if h_ <= max(2, 0.15 * L) and 0.25 * L <= w_ <= 1.0 * L and 0.3 <= cy <= 0.75 and g.get("wave", 0) < max(1.5, 0.08 * L):
        return "dash", 0                                  # 물결표(~ — 기간 「3일 ~ 5일」)는 오르내려 줄표가 아니다 (2.32.1 시험)
    return None, sym


def _same_glyph(g1, g2):
    if abs(g1["w"] - g2["w"]) > 1 or abs(g1["h"] - g2["h"]) > 1:
        return False
    p, q = g1["prof"], g2["prof"]
    n = min(len(p), len(q))
    return sum(abs(p[i] - q[i]) for i in range(n)) <= 0.25 * (sum(p) or 1)


def _numbered(d, w, cnt, x0, y0, y1, L):
    """줄머리가 번호 글머리(1. 가. 1) 가) (1))인가 — 첫 낱말(빈칸 0.4L 전까지)이 짧고 마지막 글자가 마침표·닫는 괄호 모양.
    번호 줄은 새 문단 머리다 — 글머리 문단의 넘어간 줄로 세지 않는다."""
    n = len(cnt)
    i = 0
    while i < n and not cnt[i]:
        i += 1
    if i >= n:
        return False
    j, gap, end = i, 0, None
    while j < n:
        if cnt[j]:
            gap = 0
            end = j
        else:
            gap += 1
            if gap >= 0.4 * L:
                break
        j += 1
    if end is None or j >= n or end - i + 1 > 2.6 * L:
        return False
    k = end
    while k > i and cnt[k - 1]:
        k -= 1                                          # 마지막 글자 [k, end]
    g = _glyph(d, w, x0 + k, x0 + end, y0, y1)
    if not g:
        return False
    if g["w"] <= 0.3 * L and g["h"] <= 0.3 * L and (g["y0"] + g["h"]) >= y0 + 0.65 * L:
        return True                                     # 마침표 — 작고 아래에 붙었다
    if g["w"] <= 0.4 * L and g["h"] >= 0.7 * L and k > i:
        return True                                     # 닫는 괄호 — 좁고 길다(앞에 글자가 있다)
    return False


def _first_glyph(cnt, x0):
    """첫 잉크 열 묶음 [g0, g1] 과 그 뒤 첫 잉크 x (없으면 None)."""
    i = 0
    while i < len(cnt) and not cnt[i]:
        i += 1
    if i >= len(cnt):
        return None
    j = i
    while j + 1 < len(cnt) and cnt[j + 1]:
        j += 1
    k = j + 1
    while k < len(cnt) and not cnt[k]:
        k += 1
    return x0 + i, x0 + j, (x0 + k if k < len(cnt) else None)


def analyze(path, tol=2):
    """[{page, y, bullet_x, text_x, next_x, dx, bad}] — 기호 글머리 문단의 넘어간 줄마다 한 줄."""
    w, h, d = _open(path)
    x_lo, x_hi = int(w * 0.07), int(w * 0.93)          # 쪽 테두리·여백 밖은 뺀다
    rules = _rules(w, h, d, x_lo, x_hi)
    out, segs_lines = [], []
    for zy0, zy1, zr in _zones(h, rules):
        if zy1 - zy0 < 10:
            continue
        cuts = sorted(zr, key=lambda r: r[0])
        bx = set(x for r in cuts for x in range(r[0] - 1, r[1] + 2))
        edges = [x_lo] + [v for r in cuts for v in (r[0], r[1])] + [x_hi]
        segs = [(edges[i] + 2, edges[i + 1] - 2) for i in range(0, len(edges) - 1, 2) if edges[i + 1] - edges[i] > 30]
        for sx0, sx1 in segs:
            sw = sx1 - sx0
            # ① 글줄 띠 — 가로선(칸 폭의 60% 이상 어두운 줄)은 뺀다
            bands, cur, hrule = [], None, []
            for y in range(zy0, zy1 + 1):
                n = 0
                for x in range(sx0, sx1):
                    if x not in bx and d[y * w + x] < DARK:
                        n += 1
                if n >= 0.6 * sw:
                    hrule.append(y)                        # 표 가로선 — 이 선을 넘어서는 같은 문단이 아니다
                on = 0 < n < 0.6 * sw
                if on and cur is None:
                    cur = [y, y]
                elif on:
                    cur[1] = y
                elif cur is not None:
                    if cur[1] - cur[0] >= 6:
                        bands.append(cur)
                    cur = None
            if cur and cur[1] - cur[0] >= 6:
                bands.append(cur)
            if len(bands) < 2:
                continue
            lines = []
            for y0, y1 in bands:
                cnt = [0 if x in bx else sum(1 for y in range(y0, y1 + 1) if d[y * w + x] < DARK) for x in range(sx0, sx1)]
                fg = _first_glyph(cnt, sx0)
                if not fg:
                    continue
                L = y1 - y0 + 1
                g = _glyph(d, w, fg[0], fg[1], y0, y1)
                kind, sym = _shape(g, L, y0, y1)
                spaced = fg[2] is not None and fg[2] - fg[1] - 1 >= 0.4 * L   # 글머리 뒤 빈칸 — 한 글자 안 자모 사이(1~3px)와 가른다
                opener = spaced and g is not None and abs(g["w"] - g["h"]) <= 0.35 * max(g["w"], g["h"]) \
                    and sym <= 0.3 and g["symv"] <= 0.3                      # ※·①·◇ 처럼 상하좌우가 대칭인 기호 — 새 문단 머리
                last = sx0 + max(i for i, c in enumerate(cnt) if c)
                # ★ 2.32.2 — 칸 가운데에 놓인 줄(왼쪽·오른쪽 빈 곳이 비슷하고 왼쪽이 넉넉하다)은 글머리 문단이 아니다
                centered = (fg[0] - sx0) > 2 * L and abs((fg[0] - sx0) - (sx1 - last)) <= max(4, 0.6 * L)
                lines.append({"y0": y0, "y1": y1, "L": L, "first": fg[0], "after": fg[2], "g": g, "bullet": False,
                              "last": last, "kind": kind if (spaced and not centered) else None, "sym": sym,
                              "opener": bool(kind and spaced) or opener or _numbered(d, w, cnt, sx0, y0, y1, L)})
            segs_lines.append(((sx0, sx1), lines, hrule))
    # ② 글머리 판정 — 모양이 맞고, **같은 쪽에서 줄머리에 두 번 이상** 나오거나 좌우 대칭이 뚜렷해야 한다.
    #    글머리는 문서 안에서 되풀이되고 줄머리 한글은 그때그때 다르다 — 「으」 같은 글자가 고리로 잘못 잡히는 것을 막는다.
    pool = [l for _, ls, _h in segs_lines for l in ls if l["kind"]]
    for l in pool:
        again = sum(1 for m in pool if m is not l and _same_glyph(l["g"], m["g"])) >= 1
        l["bullet"] = again or (l["kind"] == "ring" and l["sym"] <= 0.3 and l["g"]["symv"] <= 0.3) or \
            (l["kind"] == "solid" and l["sym"] <= 0.3)
    # ③ 같은 단계 글머리끼리 — 시작 x·본문 x 가 문단마다 같은가 (2026-11-09 · 문단 **사이**)
    #    굵은 ❍ 문단(자간 0)이 보통 ❍ 문단(자간 −6)보다 본문이 3~4px 오른쪽에서 시작했다. 넘어간 줄 검사는
    #    한 문단 안만 봐서 못 잡았다. 같은 칸에서 글머리 x 가 0.6L 안에 모인 줄을 한 단계로 보고, 그 묶음의
    #    가장 흔한 x 와 tol 넘게 다른 줄을 센다(글머리 시작 · 본문 시작 따로)
    for (sx0, sx1), lines, hrule in segs_lines:
        bl = sorted([l for l in lines if l["bullet"] and l["after"] is not None], key=lambda l: l["first"])
        groups = []
        for l in bl:
            if groups and l["first"] - groups[-1][0]["first"] <= 0.6 * l["L"]:
                groups[-1].append(l)
            else:
                groups.append([l])
        for gp in groups:
            if len(gp) < 2:
                continue
            for what, keyf in (("글머리 시작", lambda l: l["first"]), ("본문 시작", lambda l: l["after"])):
                xs = [keyf(l) for l in gp]
                ref = max(set(xs), key=lambda v: (sum(1 for x in xs if abs(x - v) <= 1), -abs(v - sorted(xs)[len(xs) // 2])))
                for l in gp:
                    dx = keyf(l) - ref
                    if abs(dx) > tol and abs(dx) <= 0.6 * l["L"]:
                        out.append({"page": os.path.basename(path), "y": l["y0"], "seg": [sx0, sx1], "head_y": l["y0"],
                                    "head": "level", "what": what, "bullet_x": l["first"], "text_x": ref,
                                    "next_x": keyf(l), "dx": dx, "bad": True})
    for (sx0, sx1), lines, hrule in segs_lines:
        gaps = sorted(lines[i + 1]["y0"] - lines[i]["y1"] for i in range(len(lines) - 1))
        lg = gaps[len(gaps) // 2] if gaps else 0
        for i, a in enumerate(lines):
            if not a["bullet"]:
                continue
            prev = a
            for b in lines[i + 1:]:
                if b["opener"] or b["y0"] - prev["y1"] > max(lg * 1.5, 0.9 * a["L"]) or \
                        any(prev["y1"] < y < b["y0"] for y in hrule):
                    break                              # 새 항목·새 문단 · 표의 다른 칸
                near = a["first"] - 2 <= b["first"] <= a["after"] + max(8, 0.6 * a["L"])
                # ★ 2026-11-09 — 본문보다 **더 들어간** 줄·글머리보다 **덜 들어간** 줄도 넘어간 줄일 수 있다
                #   (복제원 값 −10004 를 물려받은 「홍보 대상 행사 : …」 +90px · 12pt 값 −3331 을 받은 10pt 표 칸 +22px —
                #   옛 창은 본문 +8px 까지만 봐서 놓쳤다). 창 밖이면 **앞 줄이 칸 오른쪽 끝까지 찼을 때만**
                #   (= 그 문단이 줄을 넘겼다) 넘어간 줄로 본다. 안 찼으면 다른 문단이다(이름 : 값 줄·다른 들여쓰기)
                full = prev["last"] >= sx1 - max(6 * a["L"], 0.15 * (sx1 - sx0))
                far = full and sx0 <= b["first"] <= sx1 - 2 * a["L"] and b["y0"] - prev["y1"] <= max(lg * 1.2, 0.8 * a["L"])
                if not (near or far):
                    break                              # 이 글머리 문단의 줄이 아니다(다른 들여쓰기·가운데 정렬)
                dx = b["first"] - a["after"]
                out.append({"page": os.path.basename(path), "y": b["y0"], "seg": [sx0, sx1], "head_y": a["y0"],
                            "head": "%s/%.2f" % (a["kind"], a["sym"]),
                            "bullet_x": a["first"], "text_x": a["after"], "next_x": b["first"],
                            "dx": dx, "bad": abs(dx) > tol})
                prev = b
    return out


def line_of(r):
    """사람이 읽을 한 줄 — 넘어간 줄 어긋남 · 같은 단계 글머리 어긋남."""
    if r.get("head") == "level":
        return "%s y=%d — 같은 단계 글머리 문단의 %s %dpx · 이 문단 %dpx (%+dpx)" % (
            r["page"], r["y"], r["what"], r["text_x"], r["next_x"], r["dx"])
    return "%s y=%d — 첫 줄 본문 %dpx · 넘어간 줄 %dpx (%+dpx)" % (r["page"], r["y"], r["text_x"], r["next_x"], r["dx"])


def run(paths, tol=2, out=print):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted([os.path.join(p, f) for f in os.listdir(p) if re.match(r"p\d+\.(png|bmp)$", f)],
                            key=lambda f: int(re.search(r"p(\d+)", os.path.basename(f)).group(1)))
        elif os.path.isfile(p):
            files.append(p)
    rows = []
    for f in files:
        rows += analyze(f, tol)
    bad = [r for r in rows if r["bad"]]
    worst = max([abs(r["dx"]) for r in rows] or [0])
    for r in bad[:12]:
        out("  ⚠ " + line_of(r))
    cont = [r for r in rows if r.get("head") != "level"]
    out("내어쓰기 — 넘어간 줄 %d줄 · 최대 %dpx · %dpx 넘는 줄 %d · 같은 단계 글머리 어긋남 %d" % (
        len(cont), max([abs(r["dx"]) for r in cont] or [0]), tol, len([r for r in cont if r["bad"]]),
        len([r for r in rows if r.get("head") == "level"])))
    return rows


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    tol = 2
    if "--tol" in sys.argv:
        tol = int(sys.argv[sys.argv.index("--tol") + 1])
        a = [x for x in a if x != str(tol)]
    if not a:
        print(__doc__.strip()); sys.exit(2)
    rows = run(a, tol)
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    sys.exit(0)
