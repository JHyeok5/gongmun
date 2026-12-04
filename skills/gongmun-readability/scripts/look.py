# -*- coding: utf-8 -*-
"""gongmun-readability — 가독성 루프의 손발. 판단은 하지 않는다.

    python look.py render <문서.hwpx> [쪽 ...] [--all]      렌더(사본만) → 쪽 이미지 경로
    python look.py pair   <전.hwpx> <후.hwpx> <쪽>           같은 쪽 전·후를 나란히 한 장으로
    python look.py learn  <빌드본.hwpx> <손질본.hwpx>        사용자가 고친 자리 + 사라진 관찰

★ 본체 `gongmun` 의 scripts(preview.py · readmap.py)를 스스로 찾아 쓴다. 찾는 자리 —
  1. 환경변수 GONGMUN_DIR   2·3. 형제 스킬 폴더 ../gongmun 과 알려진 스킬 뿌리 중 **가장 새 판**
★ 렌더는 본체 preview.py 가 한다 — 원본을 넘기지 않고 사본만 변환한 뒤 원본 해시를 다시 잰다.
"""
import os, sys, io, re, subprocess, difflib, tempfile, html, zipfile
from collections import Counter

if hasattr(sys.stdout, "buffer") and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def _ver(c):
    try:
        with open(os.path.join(c, "VERSION"), encoding="utf-8") as f:
            return tuple(int(x) for x in f.read().strip().split("."))
    except (OSError, ValueError):
        return ()


def find_gongmun():
    """본체 scripts 폴더. GONGMUN_DIR 을 주면 그대로 쓰고, 아니면 **가장 새 판**을 쓴다.

    ★ 2026-09-27 — 전에는 Aside 사본을 먼저 찾아 그대로 썼다. 이 PC 의 Aside 사본이 2.21.0 이고
      나머지가 2.22.1 일 때 옛 판으로 렌더·학습했다(도면 6 §2-⑥). 판이 같으면 형제 폴더 → 목록 순.
    """
    home = os.path.expanduser("~")
    env = os.environ.get("GONGMUN_DIR", "")
    if env and os.path.isfile(os.path.join(env, "scripts", "readmap.py")):
        return os.path.join(env, "scripts")
    cands = [os.path.join(os.path.dirname(SKILL), "gongmun"),
             os.path.join(home, ".claude", "skills", "gongmun"),
             os.path.join(home, ".agents", "skills", "gongmun"),
             os.path.join(home, ".codex", "skills", "gongmun"),
             os.path.join(home, ".aside", "u", "0", "skills", "user", "gongmun")]
    ok = [c for c in cands if os.path.isfile(os.path.join(c, "scripts", "readmap.py"))]
    if not ok:
        sys.exit("gongmun 본체(scripts/readmap.py)를 못 찾았다 — GONGMUN_DIR 을 지정한다")
    # ★ 플러그인 안이면 같은 상자의 형제 본체를 쓴다 — 같은 판으로 함께 깔렸다. 다른 자리의 더 새 판을 집으면
    #   플러그인 판과 어긋난다 (2.33 · 플러그인 `gongmun` 은 skills/gongmun · skills/gongmun-readability 를 함께 싣는다)
    plug = os.path.dirname(os.path.dirname(os.path.dirname(SKILL)))
    if cands[0] in ok and os.path.isfile(os.path.join(plug, ".claude-plugin", "plugin.json")):
        return os.path.join(cands[0], "scripts")
    best = max(ok, key=lambda c: (_ver(c), -ok.index(c)))
    return os.path.join(best, "scripts")


GS = find_gongmun()
sys.path.insert(0, GS)


def render(doc, pages, all_pages=False, outdir=None):
    """본체 preview.py 로 렌더. {쪽: png 경로}"""
    args = [sys.executable, os.path.join(GS, "preview.py"), doc]
    args += ["--all"] if all_pages else [str(p) for p in pages]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    got = {}
    for line in (r.stdout or "").splitlines():
        m = re.search(r"이미지 (.*_p(\d+)\.png)", line)
        if m:
            got[int(m.group(2))] = m.group(1).strip()
    if not got:
        print((r.stdout or "") + (r.stderr or ""))
    if outdir and got:
        os.makedirs(outdir, exist_ok=True)
        import shutil
        stem = os.path.splitext(os.path.basename(doc))[0][:20]
        for k, v in list(got.items()):
            dst = os.path.join(outdir, f"{stem}_p{k}.png")
            shutil.copyfile(v, dst); got[k] = dst
    return got


def pair(before, after, page, out=None):
    """같은 쪽의 전·후를 나란히. 고친 쪽만 보면 나아졌다고 믿게 된다(⑥ §5-⑦)."""
    from PIL import Image, ImageDraw
    a = render(before, [page]).get(page)
    b = render(after, [page]).get(page)
    if not a or not b:
        sys.exit("렌더 실패 — 한글이 열려 있으면 닫고 다시")
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    h = max(ia.height, ib.height); gap = 24; top = 40
    im = Image.new("RGB", (ia.width + ib.width + gap, h + top), "white")
    im.paste(ia, (0, top)); im.paste(ib, (ia.width + gap, top))
    d = ImageDraw.Draw(im)
    d.text((10, 10), f"전 · {page}쪽", fill="black"); d.text((ia.width + gap + 10, 10), f"후 · {page}쪽", fill="black")
    d.line([(ia.width + gap // 2, 0), (ia.width + gap // 2, h + top)], fill=(200, 0, 0), width=2)
    out = out or os.path.join(tempfile.gettempdir(), f"pair_p{page}.png")
    im.save(out)
    return out


def _paras(path):
    s = zipfile.ZipFile(path).read("Contents/section0.xml").decode("utf-8")
    out = []
    for m in re.finditer(r"<hp:p [^>]*>(.*?)</hp:p>", s, re.S):
        body = re.sub(r"<hp:tbl.*", "", m.group(1), flags=re.S)
        body = body.replace("<hp:lineBreak/>", "⏎")
        t = "".join(re.findall(r"<hp:t(?: [^>]*)?>(.*?)</hp:t>", body, re.S))
        t = html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
        if t:
            out.append(t)
    return out


def learn(build, hand):
    """사용자가 고친 자리를 찾고, 읽기 지도 관찰이 무엇이 사라졌는지 센다.
    ★ 고친 **내용**이 아니라 **이유**를 추론하는 재료다. 이유는 AI 가 적는다(⑥ §5-⑨)."""
    import readmap as R
    A, B = _paras(build), _paras(hand)
    print(f"== 고친 자리 — 문단 {len(A)} → {len(B)}")
    n = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        n += 1
        print(f"  [{op}]")
        for x in A[i1:i2][:6]: print("     - " + x[:110])
        for x in B[j1:j2][:6]: print("     + " + x[:110])
        if n >= 60:
            print("  … 60곳에서 끊는다"); break
    kind = lambda k: re.sub(r"표 [\d,]+에 같은 칸 \d+개", "여러 표에 같은 칸", k)
    oa = Counter(kind(o[1]) for o in R.build(build)[2])
    ob = Counter(kind(o[1]) for o in R.build(hand)[2])
    print("\n== 읽기 지도 관찰 — 빌드본 → 손질본")
    for k in sorted(set(oa) | set(ob), key=lambda k: -(oa[k] - ob[k])):
        print(f"  {oa[k]:>3} → {ob[k]:<3} {k}")
    print("\n※ 사라진 관찰은 사용자가 신경 쓴 방향의 흔적이다. 늘어난 「손으로 나눈 줄」은 사람의 판단이 들어간 자리다.")


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    cmd = argv[0]
    if cmd == "render":
        pages = [int(x) for x in argv[2:] if x.isdigit()]
        got = render(argv[1], pages, "--all" in argv)
        for k in sorted(got): print(f"{k}쪽 {got[k]}")
    elif cmd == "pair" and len(argv) >= 4:
        print(pair(argv[1], argv[2], int(argv[3])))
    elif cmd == "learn" and len(argv) >= 3:
        learn(argv[1], argv[2])
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
