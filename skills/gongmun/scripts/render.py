# -*- coding: utf-8 -*-
"""render — 산출물을 **설치된 한글로 실제로 열어** 쪽 이미지를 뜬다 (⑥ 렌더 · ⑤ §5).

    python render.py <산출물.hwpx>        → 표준출력 (cli.py render 가 `_작업/6-렌더.txt` 로 남긴다)

  · 판 — 바닥 판(한글 2020 = 주 버전 11)과 깔린 가장 새 판, 둘 다 있으면 둘 다 연다.
          판이 하나뿐이면(2020 만 등) 그 판으로만 연다.
  · 원본은 건드리지 않는다 — ASCII 임시 경로에 사본을 떠서 연다(대괄호 라벨 폴더·한글 경로 회피).
  · 한글 COM 이 없는 곳(코워크·클라우드·맥)은 「환경상 불가」 한 줄을 남긴다 — 게이트는 경고로 본다.
  · 이미지는 `<과업>/_작업/렌더/<문서 앞 48자>_<이름 해시 6자>_<판>_p<쪽>.png` — **눈으로 본다**(Read 로 연다).
    (3.0 — 폴더를 더 파지 않고 파일 이름으로 편다. 2.x 에서 렌더해 둔 `<문서>/<판>/p<쪽>.png` 도 읽는다)
    (2026-11-08 — 앞 40자만 쓰던 때는 이름이 길고 앞이 같은 두 문서가 한 폴더를 덮어썼다 · G-3)
  · 쪽마다 **내어쓰기 정합**을 잰다(hangcheck.py) — 글머리(❍·○·-·· …) 문단의 넘어간 줄이 첫 줄 본문과
    2px 넘게 어긋나면 ⚠ 로 찍고 요약의 「내어쓰기 어긋남」에 센다. 판 사이 비교로는 한 판 안의 어긋남을 못 본다 (A).
판정(게이트 ⑥)은 맨 끝 「렌더 요약」 줄의 수치로 한다 — filing.judge_6_렌더.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HWPCHECK = os.path.join(os.path.dirname(HERE), "hwp", "scripts", "hwpcheck.ps1")
HWPCOM = os.path.join(os.path.dirname(HERE), "hwp", "scripts", "hwpcom.ps1")
FP_FILE = "_지문.txt"  # 판 폴더마다 — 그 이미지를 그린 산출물의 내용 지문 (2.32.3)
FLOOR = 11          # 한글 2020 — 이 세트가 지원하는 가장 낮은 판 (SKILL.md 0-2)
EDGE_PX = 4         # 판 사이 줄 왼쪽 끝 차이 문턱 — 정상 문서 실측 0px, 여백 두 벌 어긋남 13px (2026-10-11)
HANG_TOL = 2        # 내어쓰기 문턱 — 맞춘 문서 실측 0~2px(안티에일리어싱 ±1), 어긋난 문서 5px 이상 (2026-11-08)


def to_png(folder):
    """쪽 이미지 BMP → PNG (2026-11-08 · G-2). hwpcheck.ps1 안의 변환이 조용히 실패해 BMP 만 남는 PC 가 있었다
    (한 쪽 2.6MB · Read 로 못 연다). 같은 파이썬에서 다시 한다 — PIL 먼저, 없으면 pymupdf. 못 바꾸면 BMP 그대로."""
    n = 0
    for f in sorted(os.listdir(folder)):
        if not re.match(r"p\d+\.bmp$", f):
            continue
        b = os.path.join(folder, f)
        png = b[:-4] + ".png"
        try:
            try:
                from PIL import Image
                Image.open(b).save(png)
            except ImportError:
                import pymupdf
                pymupdf.Pixmap(b).save(png)
        except Exception:  # noqa: BLE001
            continue
        try:
            os.remove(b)
        except OSError:
            pass
        n += 1
    return n


def hang_report(pngs, label):
    """그 판 쪽 이미지들의 내어쓰기 어긋남 줄 수 — 못 재면 None."""
    try:
        import hangcheck
        rows = []
        for pg in pngs:
            rows += hangcheck.analyze(pg, HANG_TOL)
    except Exception as e:  # noqa: BLE001
        print("    내어쓰기(%s) — 재지 못했다 (%s)" % (label, type(e).__name__))
        return None
    bad = [r for r in rows if r["bad"]]
    _c = [r for r in rows if r.get("head") != "level"]
    print("    내어쓰기(%s) — 글머리 문단 넘어간 줄 %d줄 · 최대 %dpx · %dpx 넘는 줄 %d · 같은 단계 글머리 어긋남 %d" % (
        label, len(_c), max([abs(r["dx"]) for r in _c] or [0]), HANG_TOL, len([r for r in _c if r["bad"]]),
        len([r for r in rows if r.get("head") == "level"])))
    for r in bad[:8]:
        print("      ⚠ " + hangcheck.line_of(r))
    return len(bad)


def _ps():
    for n in ("pwsh", "powershell"):
        p = shutil.which(n)
        if p:
            return p
    return None


def installs(ps):
    """깔린 한글 [{Name, Major, Ver, Com}] — hwpcom.Get-HwpInstalls"""
    cmd = ". '%s'; @(Get-HwpInstalls) | ConvertTo-Json -Compress" % HWPCOM.replace("'", "''")
    r = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], env=_enc.env(), timeout=60, **_enc.RUN)
    t = _enc.text(r.stdout).strip()
    if not t:
        return []
    v = json.loads(t)
    return v if isinstance(v, list) else [v]


def unavailable():
    """한글을 열 수 없는 이유 — 열 수 있으면 None"""
    if os.name != "nt":
        return "윈도우가 아니다(코워크·클라우드 가상머신 등)", None, []
    ps = _ps()
    if not ps:
        return "PowerShell 이 없다", None, []
    if not os.path.isfile(HWPCHECK):
        return "hwp/scripts/hwpcheck.ps1 이 없다", None, []
    try:
        ins = installs(ps)
    except Exception as e:  # noqa: BLE001
        return "깔린 한글을 못 읽었다 (%s)" % type(e).__name__, ps, []
    if not ins:
        return "한글이 깔려 있지 않다", ps, []
    return None, ps, ins


def pick(ins):
    """열 판 — 바닥 판(2020 이상 가장 낮은 것)과 가장 새 판"""
    majors = sorted({int(i["Major"]) for i in ins})
    low = next((m for m in majors if m >= FLOOR), majors[0])
    return sorted({low, majors[-1]})


def lines_left(img):
    """쪽 이미지의 글줄마다 [위 y, 아래 y, 왼쪽 끝 x] — 어두운 점(<120)이 있는 가로줄 띠"""
    try:
        from PIL import Image
        im = Image.open(img).convert("L")
        w, h = im.size
        px = im.load()
        dark = lambda x, y: px[x, y] < 120
    except ImportError:
        import pymupdf
        p = pymupdf.Pixmap(img)
        w, h, s, n = p.width, p.height, p.samples, p.n
        dark = lambda x, y: s[(y * w + x) * n] < 120
    # ★ 2026-11-08 — 쪽 테두리(세로로 쪽 절반 넘게 이어진 선)는 뺀다. 테두리가 있는 문서는 모든 가로줄이
    #   그 선에서 시작해 쪽 전체가 띠 하나가 됐다 → 판 사이 비교가 쪽마다 1줄뿐이었다(테두리 있는 과업지시서 실측 「비교 5줄」)
    border = set(x for x in range(w) if sum(1 for y in range(0, h, 4) if dark(x, y)) > h / 8.0)
    bands, cur = [], None
    for y in range(h):
        x0 = next((x for x in range(w) if x not in border and dark(x, y)), None)
        if x0 is None:
            if cur:
                bands.append(cur); cur = None
        else:
            cur = [y, y, x0] if cur is None else [cur[0], y, min(cur[2], x0)]
    if cur:
        bands.append(cur)
    return [b for b in bands if b[1] - b[0] >= 6]


def stem_of(name):
    """쪽 이미지 이름의 앞머리 — `<문서 앞 48자>_<이름 해시 6자>` (`_작업/렌더/<이것>_<판>_p<쪽>.png`).

    ★ 2.30 — 독자 확인(`dispatch reader`)이 같은 자리에서 쪽 이미지를 찾는다. 이름 규칙을 한 곳에 둔다.
    ★ 3.0 — 폴더를 두 층(`<문서>/<판>/`) 더 파지 않고 **파일 이름 앞머리**로 편다. 작업 폴더를 1단계로 세어
      7단계 안에 들게 하려는 것이다(하위 결재 건의 `_작업/렌더/` 가 7단계) — 경로가 길면 윈도가 못 연다.
    """
    return re.sub(r"[^\w가-힣.-]+", "_", os.path.splitext(name)[0])[:48] + "_" + \
        hashlib.sha1(name.encode("utf-8")).hexdigest()[:6]


JUNK = ("desktop.ini", "thumbs.db", ".ds_store")      # 드라이브·탐색기가 폴더마다 만드는 것 — 내용이 아니다


def _unlock(p):
    """읽기 전용 속성을 푼다 — 윈도는 읽기 전용 폴더·파일을 지우지 못한다(동기화 드라이브가 `desktop.ini` 를 둔 폴더가 그렇다)."""
    try:
        import stat
        os.chmod(p, os.stat(p).st_mode | stat.S_IWRITE)
    except OSError:
        pass


def rm_tree(d):
    """폴더를 통째로 지운다 — 읽기 전용을 풀어 가며. 못 지운 것은 그대로 두고 넘어간다(예외를 내지 않는다).

    ★ `shutil.rmtree(ignore_errors=True)` 는 읽기 전용 폴더에서 **말없이** 실패했다(PC 3.0.1 시험 — 폴더 속성 0x11).
    """
    if not os.path.isdir(d):
        return
    for r, ds, fs in os.walk(d, topdown=False):
        for f in fs:
            p = os.path.join(r, f)
            try:
                _unlock(p)
                os.remove(p)
            except OSError:
                pass
        try:
            _unlock(r)
            os.rmdir(r)
        except OSError:
            pass


def prune_empty(d, tries=3):
    """옛 꼴 렌더 폴더(`<stem>/<판>/`)를 비운 뒤 남은 **빈 폴더**를 지운다 — 쪽 이미지가 하나라도 있으면 그대로 둔다 (3.0.1 · 3.0.2).

    ★ 윈도는 파일 지우기가 조금 늦게 끝나(백신·동기화) 바로 뒤의 `rmdir` 이 「비어 있지 않다」로 실패한다 — 잠깐 쉬고 다시 해 본다.
    ★ 3.0.2 — `desktop.ini`·`Thumbs.db` 만 남은 폴더는 빈 폴더다(그 파일은 함께 지운다). 읽기 전용 속성은 풀고 지운다.
    """
    import time
    for i in range(tries):
        if not os.path.isdir(d):
            return True
        left = False
        for r, ds, fs in os.walk(d, topdown=False):
            try:
                now = os.listdir(r)
            except OSError:
                left = True
                continue
            if any(os.path.isdir(os.path.join(r, x)) or x.lower() not in JUNK for x in now):
                continue                          # 하위 폴더나 진짜 파일(다른 판의 옛 렌더)이 남아 있다 — 건드리지 않는다
            try:
                for x in now:
                    _unlock(os.path.join(r, x))
                    os.remove(os.path.join(r, x))
                _unlock(r)
                os.rmdir(r)
            except OSError:
                left = True
        if not left:
            break
        time.sleep(0.3 * (i + 1))
    return not os.path.isdir(d)


def render_dir(task):
    return os.path.join(task, "_작업", "렌더")


def _flat(d, stem):
    """{판: [쪽 이미지 경로…]} — `<stem>_<판>_p<쪽>.png` (3.0 꼴)"""
    got = {}
    if not os.path.isdir(d):
        return got
    rx = re.compile(r"^" + re.escape(stem) + r"_([^_]+)_p(\d+)\.(png|bmp)$")
    for f in os.listdir(d):
        m = rx.match(f)
        if m:
            got.setdefault(m.group(1), []).append((int(m.group(2)), os.path.join(d, f)))
    return {lab: [p for _n, p in sorted(v)] for lab, v in got.items()}


def _nested(d, stem):
    """{판: [쪽 이미지 경로…]} — 옛 꼴 `<stem>/<판>/p<쪽>.png` (2.x 에서 렌더해 둔 과업)"""
    got, root = {}, os.path.join(d, stem)
    if not os.path.isdir(root):
        return got
    for lab in os.listdir(root):
        dd = os.path.join(root, lab)
        if not os.path.isdir(dd):
            continue
        ps = [os.path.join(dd, f) for f in os.listdir(dd) if re.match(r"p\d+\.(png|bmp)$", f)]
        if ps:
            got[lab] = sorted(ps, key=lambda p: int(re.search(r"p(\d+)", os.path.basename(p)).group(1)))
    return got


def page_images(task, name):
    """(판, [쪽 이미지 경로…]) — 바닥 판(2020)을 먼저, 없으면 있는 판. 렌더한 적 없으면 (None, [])."""
    d, stem = render_dir(task), stem_of(name)
    got = _flat(d, stem) or _nested(d, stem)
    for lab in sorted(got, key=lambda x: (x != "2020", x)):
        if got[lab]:
            return lab, got[lab]
    return None, []


def task_of(path):
    d = os.path.dirname(os.path.abspath(path))
    for cand in (d, os.path.dirname(d)):
        if os.path.isdir(os.path.join(cand, "_작업")):
            return cand
    return None


def _fp_path(img_root, stem, label):
    return os.path.join(img_root, "%s_%s%s" % (stem, label, FP_FILE))


def kept_renders(img_root, done, cur_fp, stem=None):
    """이번에 못 연 판의 앞 렌더 — 그 판의 지문 파일이 지금 산출물의 내용 지문과 같을 때만 [(판, 쪽 이미지들, 자리)].

    3.0 꼴(`<stem>_<판>_지문.txt` 옆의 `<stem>_<판>_p<쪽>.png`)을 먼저 보고, 옛 꼴(`<stem>/<판>/_지문.txt`)도 읽는다.
    """
    out = []
    if not cur_fp or not os.path.isdir(img_root):
        return out
    seen = set(done)
    if stem:
        for lb_, pngs in sorted(_flat(img_root, stem).items()):
            if lb_ in seen:
                continue
            try:
                kept = open(_fp_path(img_root, stem, lb_), encoding="utf-8").read().strip()
            except OSError:
                continue
            if kept == cur_fp and pngs:
                out.append((lb_, pngs, img_root))
                seen.add(lb_)
    old = os.path.join(img_root, stem) if stem else img_root
    for lb_ in (sorted(os.listdir(old)) if os.path.isdir(old) else ()):
        d_ = os.path.join(old, lb_)
        if lb_ in seen or not os.path.isdir(d_):
            continue
        try:
            kept = open(os.path.join(d_, FP_FILE), encoding="utf-8").read().strip()
        except OSError:
            continue
        if kept != cur_fp:
            continue
        pngs = sorted([os.path.join(d_, f) for f in os.listdir(d_) if re.match(r"p\d+\.(png|bmp)$", f)],
                      key=lambda p: int(re.search(r"p(\d+)", os.path.basename(p)).group(1)))
        if pngs:
            out.append((lb_, pngs, d_))
    return out


def render(path):
    src = os.path.abspath(path)
    name = os.path.basename(src)
    print("렌더 — %s" % name)
    if not os.path.isfile(src):
        print("  ❌ 파일이 없다")
        print("렌더 요약 — 열림 실패 1 · 쪽 수 다름 0 · 왼쪽 끝 어긋남 0 · 확인 못 함 0")
        return 1
    with open(src, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    print("  sha256 %s" % sha[:16])
    why, ps, ins = unavailable()
    if not why:
        try:                                                   # 2.34.1 — 「접근 허용」 창을 미리 알린다
            import hwpsec as _hs
            _st = _hs.status()
            if _st["applies"] and not _st["ok"]:
                print("  ⓘ 한글 보안 모듈이 없어 쪽마다 「접근 허용」 창이 뜰 수 있다 — 한 번 `cli.py hwpsec` 로 등록하면 사라진다")
        except Exception:                                      # noqa: BLE001
            pass
    if why:
        print("  ⚠ 환경상 불가 — %s. 사용자에게 한글(2020 이상)로 열어 확인을 **구체적으로** 청한다 (③ §3-2)" % why)
        if os.name != "nt":
            # ★ 2026-11-08 — 클라우드 세션이 사용자 PC 에 연결돼 있으면 **그 PC 의 한글로** 렌더할 수 있다.
            #   실측 — 원격 PowerShell 로 같은 명령을 돌려 한글 2020·2024 두 판에서 열고 쪽 이미지를 받아 봤다.
            #   여기서 「환경상 불가」로 끝내면 할 수 있는 확인을 사용자에게 떠넘기게 된다.
            print("    ↳ 이 세션에 사용자 PC(윈도우·한글)가 연결돼 있으면 거기서 돌린다 — SKILL.md §0-2 「넷째 경우」")
            print("      ① 산출물을 PC 의 과업 폴더로 먼저 되돌려 쓴다  ② PC 에서 작업 루트를 현재 폴더로:")
            print("         python -X utf8 \"<세트>\\gongmun\\scripts\\cli.py\" render \"<과업>\"")
            print("      ③ `_작업/6-렌더.txt` 와 `_작업/렌더/…/p*.png` 를 가져와 **눈으로 본다**")
        print("렌더 요약 — 환경상 불가")
        return 0
    task = task_of(src)
    stem = stem_of(name)
    img_root = render_dir(task) if task else tempfile.mkdtemp(prefix="render_")
    tmp = tempfile.mkdtemp(prefix="gmrender_")
    copy = os.path.join(tmp, "doc.hwpx")              # ASCII 경로 — 대괄호·한글 경로를 한글 COM 에 넘기지 않는다
    shutil.copyfile(src, copy)
    res = {}
    fail = pages_diff = edge_bad = unknown = hang_bad = 0
    try:                                               # 렌더한 내용의 지문 — 판 폴더마다 남겨 다음 렌더가 같은 내용인지 본다
        import proof as _pf
        cur_fp = _pf.cfp(src)
    except Exception:                                  # noqa: BLE001
        cur_fp = None
    try:
        for major in pick(ins):
            label = {11: "2020", 12: "2022", 13: "2024"}.get(major, str(major))
            #   3.0 — 이 문서·이 판의 앞 렌더를 치운다: 편 꼴의 파일들 + 옛 꼴의 폴더(`<stem>/<판>/`)
            if os.path.isdir(img_root):
                for _f in os.listdir(img_root):
                    if _f.startswith("%s_%s_p" % (stem, label)) or _f == os.path.basename(_fp_path(img_root, stem, label)):
                        try:
                            os.remove(os.path.join(img_root, _f))
                        except OSError:
                            pass
            rm_tree(os.path.join(img_root, stem, label))
            try:
                if os.path.isdir(os.path.join(img_root, stem)) and not os.listdir(os.path.join(img_root, stem)):
                    os.rmdir(os.path.join(img_root, stem))
            except OSError:
                pass
            # ★ 한글은 ASCII 임시 폴더에만 쓰게 하고 이미지는 파이썬이 옮긴다 (2026-10-11) — 과업 폴더(H: · 한글 · [ ] 경로)에
            #   쪽 이미지를 직접 쓰게 하자 쪽마다 「접근 허용」 창이 떴다. 임시 사본을 여는 것은 창이 뜨지 않았다 (B7)
            tout = os.path.join(tmp, label)
            # ★ 판마다 60초 · 호출 전체 5분 — 막히면 오래 기다리지 않고 「확인 못 함」으로 빨리 끝낸다.
            #   정상 렌더는 한 판 6~10초다. 2.24.0 초판은 120초·15분이라 어사이드 동시 실행에서 한 번에 15분을 묶였다
            try:
                r = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", HWPCHECK, copy, "-Out", tout,
                                    "-Version", str(major), "-Timeout", "60"], env=_enc.env(), timeout=300, **_enc.RUN)
            except subprocess.TimeoutExpired:
                unknown += 1
                print("  ⚠ 한글 %s: 5분 안에 안 끝났다 — 확인 못 함 (한글을 내리지 말고 잠시 뒤 다시)" % label)
                continue
            t = _enc.text(r.stdout) + _enc.text(r.stderr)
            for _ln in t.splitlines():                     # 끊긴 렌더가 남긴 한글을 정리했으면 그대로 보인다 (2026-11-09)
                if "정리" in _ln and "자동화 한글" in _ln:
                    print("  ⓘ " + _ln.strip().strip("()"))
            m = re.search(r"쪽 수: (\d+)", t)
            vm = re.search(r"^한글 (\d[\d., ]*)", t, re.M)     # hwpcheck 가 한글을 띄운 뒤에만 찍는 줄
            ver = re.sub(r"[ ,]+", ".", vm.group(1).strip()) if vm else "?"
            if r.returncode == 2:
                unknown += 1
                why = "다른 렌더가 돌고 있다" if "다른 렌더" in t else "대화상자(보안 승인·판 경고)에 걸렸을 수 있다"
                print("  ⚠ 한글 %s: 확인 못 함 — %s. 한글을 내리지 말고 잠시 뒤 다시 돌린다" % (label, why))
                if "다른 렌더" in t:
                    break                       # 다음 판도 같은 이유로 1분을 또 기다린다 — 여기서 끝낸다
            elif r.returncode == 3:
                fail += 1
                print("  ❌ 한글 %s: 원본이 바뀌었다 — 즉시 멈춘다" % label)
            elif not m:
                if not vm:                # 한글을 띄우지도 못했다 — 문서 탓이 아니라 환경 탓
                    unknown += 1
                    print("  ⚠ 한글 %s: 띄우지 못했다 — %s" % (label, t.strip().splitlines()[-1][:120] if t.strip() else "출력 없음"))
                else:
                    fail += 1
                    print("  ❌ 한글 %s(%s): 열리지 않는다 — %s" % (label, ver, t.strip().splitlines()[-1][:120]))
            else:
                if not os.path.isdir(img_root):
                    os.makedirs(img_root)
                to_png(tout)                               # 임시 폴더에서 PNG 로 바꾼 뒤 이름을 붙여 옮긴다
                if any(re.match(r"p\d+\.bmp$", f) for f in os.listdir(tout)):
                    # ★ 3.2 — PNG 로 못 바꿨다(Pillow·pymupdf 없음). BMP 는 Read 로 못 열어 「봤다」가 지어내진다
                    print("  ⚠ 한글 %s: 쪽 이미지가 BMP 로 남았다 — Read 로 열 수 없다. `pip install pillow` 뒤 다시 render "
                          "(doctor 의 「그림 다루기」 줄)" % label)
                for f in os.listdir(tout):
                    if re.match(r"p\d+\.(png|bmp)$", f):
                        if f.endswith(".bmp") and os.path.isfile(os.path.join(tout, f[:-4] + ".png")):
                            continue
                        shutil.move(os.path.join(tout, f), os.path.join(img_root, "%s_%s_%s" % (stem, label, f)))
                pngs = _flat(img_root, stem).get(label, [])
                res[label] = pngs
                print("  ✅ 한글 %s(%s): 열림 %s쪽 · 이미지 %s" % (
                    label, ver, m.group(1), os.path.join(img_root, "%s_%s_p*.png" % (stem, label))))
                if cur_fp:
                    with open(_fp_path(img_root, stem, label), "w", encoding="utf-8") as f:
                        f.write(cur_fp + "\n")
                hb = hang_report(pngs, label)
                hang_bad += hb or 0
        # ★ 판 하나만 깔린 PC(2020 만) — 앞서 다른 판으로 렌더한 이미지가 **같은 내용**의 것이면 그 기록을 둔다.
        #   새 판으로 덮어쓰면 6-렌더.txt 에서 2024 기록이 사라졌다 (2.32.2 시험)
        if task:
            for lb_, pngs, d_ in kept_renders(img_root, res, cur_fp, stem=stem):
                res[lb_] = pngs
                print("  ✅ 한글 %s(앞 렌더 — 같은 내용이라 둔다): 열림 %d쪽 · 이미지 %s" % (lb_, len(pngs), d_))
        if len(res) == 2:
            (la, a), (lb, b) = sorted(res.items())
            if len(a) != len(b):
                pages_diff += 1
                print("  ❌ 판 사이 쪽 수가 다르다 — 한글 %s %d쪽 · 한글 %s %d쪽 (쪽 경계가 판마다 다르다)" % (la, len(a), lb, len(b)))
            else:
                worst, n_bad, n_cmp, lone = 0, 0, 0, 0
                for pa, pb in zip(a, b):
                    eb = lines_left(pb)
                    for y0, y1, x in lines_left(pa):
                        # 순번이 아니라 **세로 위치**로 짝짓는다 — 색 가로줄 같은 띠가 판마다 갈라지거나 붙어도 안 밀린다
                        c = (y0 + y1) / 2.0
                        hit = min(eb, key=lambda e: abs((e[0] + e[1]) / 2.0 - c), default=None)
                        if hit is None or abs((hit[0] + hit[1]) / 2.0 - c) > 3:
                            lone += 1
                            continue
                        d = abs(x - hit[2])
                        n_cmp += 1
                        worst = max(worst, d)
                        n_bad += d > EDGE_PX
                edge_bad += n_bad
                print("  판 사이 줄 왼쪽 끝 — 비교 %d줄 · 최대 %dpx · %dpx 넘는 줄 %d%s" % (
                    n_cmp, worst, EDGE_PX, n_bad, (" · 짝 없는 줄 %d" % lone) if lone else ""))
                if n_bad:
                    print("    ⚠ 판마다 들여쓰기가 다르게 그려진다 — 검사 ㉛(여백 두 벌)을 보고, 두 판 이미지를 나란히 연다")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    prune_empty(os.path.join(img_root, stem))
    print("렌더 요약 — 열림 실패 %d · 쪽 수 다름 %d · 왼쪽 끝 어긋남 %d · 내어쓰기 어긋남 %d · 확인 못 함 %d" % (
        fail, pages_diff, edge_bad, hang_bad, unknown))
    return 1 if (fail or pages_diff) else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__.strip()); sys.exit(2)
    sys.exit(max(render(p) for p in sys.argv[1:]))
