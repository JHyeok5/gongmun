# -*- coding: utf-8 -*-
"""편철 — 폴더 파싱·라우팅·진도판·레퍼런스 점검·게이트.

정본 규약은 스킬 ⓪ `gongmun-0-filing`. 이 모듈은 그 중 **기계가 할 수 있는 것**만 맡는다.
판단(관점 확정·복제원 선택·반려 사유 해석)은 스킬이 한다.

★ 라벨 폴더 경로에 `glob` 을 쓰지 않는다 (⓪ §9·§13).
  `[○○사업 미결재]` 의 대괄호가 문자 클래스로 해석돼 **공문이 있는데 0으로 센다.**
  이 모듈은 전부 `os.walk` / `os.listdir` 필터를 쓴다. `selftest()` 가 그 사실을 매번 확인한다.
"""

import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import io
import hashlib
import json
import datetime
import os

HERE_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
import sys
import re

try:  # 패키지로도, 낱개 파일로도 돌아간다
    from . import baton
except ImportError:  # pragma: no cover
    import baton

REF = ("공문 레퍼런스", "붙임문서 레퍼런스")
REF_OLD = ("문서 레퍼런스",)
ATTACH = "붙임문서"

# 세트 폴더 — 도구·설정·배포물이 사는 자리. 업무 데이터 정본인 작업 루트와 구분한다.
# 배포본은 특정 사용자의 절대경로를 품지 않는다. 설치 때 고른 작업 루트는
# 사용자별 연결 파일에 기록한다. 사용자 홈을 공유하지 않는 격리 환경은 각자 같은 업무 폴더를 고른다.
SET_DIR = "공문서 작업 세트"
SKIP_DIRS = {SET_DIR, "_보관", "_배포", "_규정", "_작업메모", "_to_delete"}
# ★ _to_delete — 지우기가 막힌 환경(Cowork 마운트)의 휴지통. tidy 가 이 안까지
#   걸어 들어가 회수 대상으로 잡았다 (260817). 휴지통은 폴더 구조가 아니다.


def _set_marker(path):
    """현재·옛 세트 표식. v2.7에서 `_gongmun/`을 보관한 뒤에도 찾을 수 있어야 한다."""
    return (os.path.isfile(os.path.join(path, "gongmun", "SKILL.md"))
            or os.path.isdir(os.path.join(path, "_배포"))
            or os.path.isdir(os.path.join(path, "_gongmun")))


def set_dir(root):
    """도구·설정이 사는 폴더 — 나눠 배치면 하위 세트, 아니면 root 자신."""
    cand = os.path.join(root, SET_DIR)
    # ★ 3.0 — 하위 세트 폴더는 `_설정.md` 만 있어도 세트다. 원본 소스(`gongmun/`)와 `_배포/` 가 작업 폴더에서 빠지면
    #   (정본은 플러그인 저장소) 세트 폴더에는 사용자 층만 남는다 — 표식이 소스뿐이면 그 안의 `_설정.md` 를 못 찾는다.
    #   (`_set_marker` 자체에 넣으면 `_설정.md` 가 맨 위에 있는 작업 폴더까지 세트 폴더로 읽힌다.)
    if os.path.isdir(cand) and (_set_marker(cand) or os.path.isfile(os.path.join(cand, "_설정.md"))):
        return cand
    return root


# ★ 꼬리 공백·꼬리 점 — Windows 가 지우지 못하는 이름 (2026-08-23 실측).
#   Win32 는 일반 경로의 꼬리 공백·점을 잘라내고 찾는다. 그래서 탐색기도 rmdir 도
#   「없다」고 하는데 폴더는 그대로 남는다. `\\?\` 확장 경로로만 지워진다.
#   실제로 `_to_delete/` 안에 두 곳이 그렇게 남아, 사용자가 「이 PC 문제」로 오해했다.
#   원인은 환경이 아니라 **이름**이었다. 그래서 짓지도 않고, 있으면 알린다.
_TAIL_BAD = " \t ."


def safe_name(name):
    """이름에서 꼬리 공백·꼬리 점을 떼어낸다 — 이름을 지을 때 늘 통과시킨다."""
    out = (name or "").rstrip(_TAIL_BAD)
    return out or "_"


# ★ 시스템이 만드는 파일 — 산출물·증빙이 아니다 (2.32.2). 드라이브(구글 드라이브 등)가 폴더마다 `desktop.ini` 를 만든다
#   (2.32.1 시험: 하룻밤에 3,595개) — verify·gate·tidy·migrate 가 그것을 붙임·증빙으로 셌다.
JUNK_NAMES = frozenset(("desktop.ini", "thumbs.db", "ehthumbs.db", ".ds_store", "icon\r"))


def is_junk(name):
    """숨김·잠금·시스템 파일인가 — `.…` · `~$…`(한글·오피스 잠금) · `.~lock…` · desktop.ini · Thumbs.db."""
    n = os.path.basename(name or "")
    return (not n) or n.startswith((".", "~$")) or n.lower() in JUNK_NAMES


def long_path(p):
    """Windows 확장 경로 — 꼬리 공백·점이 붙은 이름은 이걸로만 지우고 개명할 수 있다.

    ★ **마지막 조각은 정규화하지 않는다.** `os.path.abspath` 는 꼬리 공백·점을 잘라낸다 —
      그냥 abspath 를 쓰면 이 함수가 고치려던 문제를 스스로 다시 만든다
      (2026-08-23 — 회귀 시험이 잡았다. 만든 폴더에 꼬리 공백이 안 붙어 적발 0건이었다).
    """
    if os.name != "nt" or p.startswith("\\\\?\\"):
        return p
    head, tail = os.path.split(p)
    head = os.path.abspath(head or ".")
    return "\\\\?\\" + (os.path.join(head, tail) if tail else head)


def tail_bad_names(root):
    """지울 수 없는 이름을 찾는다 — [(경로, 성한 이름)].

    ★ `_to_delete/` 는 건너뛰지 않는다 — 사고가 난 자리가 바로 거기였다.
      휴지통이야말로 「지워지지 않는 이름」이 쌓이는 곳이다.
    """
    got = []
    skip = SKIP_DIRS - {"_to_delete"}
    for dp, dns, fs in os.walk(root):
        dns[:] = [d for d in dns if d not in skip and not d.startswith(".")]
        for n in list(dns) + list(fs):
            if n != safe_name(n):
                got.append((os.path.join(dp, n), safe_name(n)))
    return sorted(got)


def root_binding_path():
    """사용자별 작업 루트 연결 파일. 스킬 밖에 두어 업데이트에도 남긴다."""
    base = os.environ.get("GONGMUN_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".gongmun")
    return os.path.join(os.path.abspath(os.path.expanduser(base)), "root.json")


def root_bindings():
    """연결된 작업 루트 **후보 전부** — {roots:[...], source, path}

    ★ 하나가 아니라 여럿이다 (2026-08-26 개편).
      같은 사람이 **한 PC 에서는 로컬 디스크, 다른 PC 에서는 클라우드 마운트**로 같은 폴더를
      다른 경로로 본다. 경로를 하나만 저장하면 자리를 옮길 때마다 다시 연결해야 하고,
      옮기기 전까지는 죽은 경로가 저장돼 있어 `doctor` 가 ⚠ 를 문다
      (실측 — `C:\\...\\Downloads\\{작업폴더}` 가 이 PC엔 없어 cwd 폴백으로 우연히 맞았다).

      **실재하는 것만 후보로 삼되, 지금 없는 경로를 지우지는 않는다** — 그 경로는
      다른 자리의 것이고, 거기서는 살아 있다.
    """
    env = os.environ.get("GONGMUN_ROOT")
    if env:
        return {"roots": [os.path.abspath(os.path.expanduser(env))],
                "source": "환경변수", "path": None}
    p = root_binding_path()
    vals = []
    try:
        with io.open(p, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            raw = d.get("roots")
            if not isinstance(raw, list):                 # v1 호환 — `root` 단수
                raw = [d.get("root")] if d.get("root") else []
            for v in raw:
                if not v:
                    continue
                a = os.path.abspath(os.path.expanduser(v))
                if a not in vals:
                    vals.append(a)
    except (OSError, ValueError, TypeError):
        pass
    return {"roots": vals, "source": "사용자 연결" if vals else None, "path": p}


def bound_roots_live():
    """지금 이 자리에서 실재하는 연결 후보만."""
    return [r for r in root_bindings()["roots"] if os.path.isdir(r)]


def root_binding():
    """v1 호환 — 지금 쓸 수 있는 루트 하나. 실재하는 것이 없으면 저장값 첫째."""
    b = root_bindings()
    live = [r for r in b["roots"] if os.path.isdir(r)]
    pick = (live or b["roots"] or [None])[0]
    return {"root": pick, "source": b["source"] if pick else None, "path": b["path"]}


def bound_root(existing=True, start=None):
    """지금 자리에서 쓸 작업 루트. **실재하는 후보만** 본다.

    후보가 둘 이상이면 **시작점을 품은 것**을 고른다 (가장 깊은 것 우선).
    그래도 못 정하면 첫째를 쓴다 — 애매함 자체는 `bound_roots_live()` 로 드러난다.
    """
    cands = root_bindings()["roots"]
    live = [r for r in cands if os.path.isdir(r)] if existing else list(cands)
    if not live:
        return None
    if len(live) > 1 and start:
        sa = os.path.abspath(start)
        inside = [r for r in live if _inside(r, sa)]
        if inside:
            return max(inside, key=len)
    return live[0]


def save_bound_root(root, replace=False):
    """작업 루트를 사용자 영역에 원자적으로 기록한다. 폴더 생성은 호출자가 승인 뒤 한다.

    **기본은 후보에 「더하기」다.** 다른 자리(다른 PC)의 경로를 지우면 그 자리에서
    다시 연결해야 한다. 갈아치우려면 `replace=True`.
    """
    root = os.path.abspath(os.path.expanduser(root))
    if not os.path.isdir(root):
        raise ValueError("작업 루트 폴더가 없다: %s" % root)
    prev = [] if replace else [r for r in root_bindings()["roots"] if r != root]
    roots = [root] + prev
    p = root_binding_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"version": 2, "roots": roots, "root": root}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)
    return p


def settings_path(root):
    """`_설정.md` 위치 — 세트 폴더 우선, 루트 폴백."""
    for base in (set_dir(root), root):
        p = os.path.join(base, "_설정.md")
        if os.path.isfile(p):
            return p
    return os.path.join(set_dir(root), "_설정.md")


def _strip_md(s):
    return re.sub(r'\*\*|`|<br\s*/?>', '', s).strip()


def settings(root=None, path=None):
    """`_설정.md` 를 **코드가 읽는다.**

    2026-08-16 회차 A-5 이전까지 `settings_path()` 는 정의만 있고 부르는 곳이 없었다.
    「폴더를 배포하면 그 기관에 맞춰진다」는 약속이 **절반만 사실**이었다 — 스킬은 읽었지만
    코드는 한 줄도 안 읽어서, 비목·기관명·라벨 어휘가 검사에 닿지 않았다.

    돌려주는 것은 **파일에 실제로 적힌 것만**이다. 없으면 빈 값을 준다 —
    기본값을 지어내면 다른 기관에서 ○○대 값이 조용히 규칙이 된다.

        {"path", "기관": {...}, "사업명": [...], "비목": {절이름: {비목,...}},
         "비목_전체": {...}, "라벨_결재상태": [...]}
    """
    p = path or settings_path(root)
    d = {"path": p, "기관": {}, "사업명": [], "비목": {}, "비목_전체": set(), "비목_원문줄": 0,
         "라벨_결재상태": [], "관행": {}, "차수": [], "보관처": [], "접두": [], "새 접두": None,
         "라벨_형식": None, "라벨_낱말": None}
    # ★ `os.path.isfile` 로 먼저 거른다 — `/dev/null` 은 open 이 되고 빈 문자열을 준다.
    #   「열리면 있다」로 판정했다가 자기 테스트에 걸렸다 (2026-08-16 회차 A-5).
    if not p or not os.path.isfile(p):
        d["path"] = None
        return d
    try:
        t = io.open(p, encoding="utf-8").read()
    except OSError:
        d["path"] = None
        return d

    def _sec(num):
        m = re.search(r'^##\s*%s\.[^\n]*\n(.*?)(?=^##\s|\Z)' % num, t, re.S | re.M)
        return m.group(1) if m else ""

    for row in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|\s*$', _sec(1), re.M):
        k, v = _strip_md(row[0]), _strip_md(row[1])
        if k and k not in ("항목", "값") and not re.match(r'^[-: ]+$', k):
            d["기관"][k] = v
    m = re.search(r'```\s*\n([^\n]+)\n```', _sec(2))
    if m:
        d["사업명"] = [x.strip() for x in m.group(1).split("·") if x.strip()]
    d["라벨_결재상태"] = re.findall(r'`(미결재|기결재)`', _sec(3))
    # ★ 3.0 — 폴더 라벨의 **형식과 낱말도 사용자 층**이다(설계안 E1·E2). 개념(결재 건 · 결재 전/뒤)은 엔진이 들고,
    #   이름을 어떻게 짓는지는 이 폴더의 §3 이 정한다. 적지 않았으면 기본 형식(`{순번}. {문서명}[{사업명} {결재상태}]`)이다.
    #     형식   §3 코드 울타리에서 `{문서명}` 과 `{결재상태}` 가 든 첫 줄 (두 칸 넘게 띄운 뒤는 예시라 버린다)
    #     낱말   표의 「결재 전」·「결재 뒤」 줄의 `낱말` — 없으면 `미결재`·`기결재`
    d["라벨_형식"], d["라벨_낱말"] = None, None
    for blk in re.findall(r"```[^\n]*\n(.*?)```", _sec(3), re.S):
        for ln in blk.split("\n"):
            if "{문서명}" in ln and "{결재상태}" in ln:
                d["라벨_형식"] = re.split(r"\s{2,}", ln.strip())[0].strip()
                break
        if d["라벨_형식"]:
            break
    _w = {}
    for row in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|', _sec(3), re.M):
        k = _strip_md(row[0]).replace(" ", "")
        m = re.search(r"`([^`]+)`", row[1])
        if m and k in ("결재전", "결재뒤"):
            _w[k] = m.group(1).strip()
    if _w.get("결재전") and _w.get("결재뒤") and _w["결재전"] != _w["결재뒤"]:
        d["라벨_낱말"] = (_w["결재전"], _w["결재뒤"])

    # §10 편철 관행 — 이 기관이 **인정하는 예외**. 스킬이 아니라 설정이 정한다.
    #   판정을 통째로 지우면 다른 기관에서 못 쓴다. 끄고 켜는 자리를 기관 쪽에 둔다.
    # 표가 3열(항목·값·사유)이라 §1 용 2열 정규식으로는 안 잡힌다 — 앞 두 칸만 읽는다
    for row in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|', _sec(10), re.M):
        k, v = _strip_md(row[0]), _strip_md(row[1])
        if k and k not in ("항목", "값") and not re.match(r'^[-: ]+$', k):
            d["관행"][k] = v

    # §7 비목 — `### 절` 마다 표의 **둘째 칸**을 모은다. 사업별 절이 공통을 이긴다(§7 머리말).
    s7 = _sec(7)
    for m in re.finditer(r'^###\s*(.+?)\s*$(.*?)(?=^###\s|\Z)', s7, re.S | re.M):
        name = _strip_md(m.group(1))
        if name.startswith("(") or "{" in name:      # 「(사업별 절 — …)」 틀은 건너뛴다
            continue
        vals = set()
        for row in re.findall(r'^\|([^|\n]*)\|([^|\n]*)\|', m.group(2), re.M):
            v = _strip_md(row[1])
            if not v or v == "비목" or re.match(r'^[-: ]+$', v):
                continue
            vals.add(v)
            inner = re.match(r'^(.+?)\((.+?)\)$', v)      # 운영비(기타운영비) → 둘 다 인정
            if inner:
                vals.update({inner.group(1).strip(), inner.group(2).strip()})
        if vals:
            d["비목"][name] = vals
            d["비목_전체"] |= vals
    # §7 에 **값이 든 표 줄**이 몇 개인가 — 틀(```…```) 밖에서, 머리줄·구분줄 빼고 (2.33.3)
    #   0 이면 「비어 있다」(설치 직후 정상), 있는데 위에서 못 읽었으면 「표 모양이 바뀌었다」
    d["비목_원문줄"] = sum(
        1 for a, b in re.findall(r'^\|([^|\n]*)\|([^|\n]*)\|', re.sub(r'```.*?```', '', s7, flags=re.S), re.M)
        if _strip_md(b) and _strip_md(b) != "비목" and not re.match(r'^[-: ]+$', _strip_md(b)))

    # §13 사업 차수 패턴 (도면 9 §5-1 · 2.29) — `| 라벨 | 차수 패턴 | 예 |`. 없으면 기본 패턴만 쓴다
    for row in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|', _sec(13), re.M):
        k, v = _strip_md(row[0]), _strip_md(row[1])
        if not k or k in ("라벨",) or re.match(r'^[-: ]+$', k) or not v or v in ("차수 패턴",):
            continue
        try:
            re.compile(v)
        except re.error:
            d.setdefault("차수_오류", []).append("%s — %s" % (k, v))   # 자기 테스트가 경고로 보인다
            continue
        d["차수"].append((k, v))

    # §11 보관처 (도면 9 §8 · 2.32) — `| 보관처 | 대상 | 범위 |`. 대상에 「배포처」가 있으면 서식 보관처
    for row in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|\s*([^|\n]*?)\s*\|', _sec(11), re.M):
        k, who_, rng = _strip_md(row[0]), _strip_md(row[1]), _strip_md(row[2])
        if not k or k in ("보관처",) or re.match(r'^[-: ]+$', k):
            continue
        d["보관처"].append({"name": k, "대상": who_, "kind": "서식" if "배포처" in who_ else "증빙",
                          "범위": [x.strip() for x in re.split(r"[·,]", rng) if x.strip()]})
    # §12 경로 접두 — 바로가기 해석 · `| 접두 | 작업 루트로 |` + 「바로가기를 새로 만들 때 쓰는 접두: …」
    s12 = _sec(12)
    for row in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|', s12, re.M):
        k, v = _strip_md(row[0]), _strip_md(row[1])
        if not k or k in ("접두",) or re.match(r'^[-: ]+$', k):
            continue
        d["접두"].append((k, "PARENT" if "부모" in v else v))
    m = re.search(r'새로\s*만들\s*때\s*쓰는\s*접두\s*[:：]\s*([^\n(]+)', s12)
    if m:
        d["새 접두"] = _strip_md(m.group(1)).strip()
    return d


# ── 사용자 층의 값 — 스킬 폴더에 들어가면 안 되는 낱말 (2.35 · 설계안 「실명 검사 — 이름 목록 없이」) ─────────
#   기관·사업명 목록을 저장소에 두면 그 목록이 곧 유출이다. 그래서 목록을 두지 않고 **이 폴더의 `_설정.md`** 에서 읽는다.
#   「스킬 폴더 안에 사용자 값이 없다」를 직접 확인하는 검사가 된다 — `skillpack`(묶기 전)·`selftest --full` 이 부른다.
_UW_KEYS = re.compile(r"기관|부서|조직|대학|센터|재단|회사|법인|접두|담당|이름|성명")
_UW_GENERIC = {"대학교", "대학", "센터", "재단", "사업단", "본부", "지원단", "내부결재", "기안한문서", "사업", "지원사업"}
_UW_SKIP = re.compile(r"[○△□◇※{}<>]|^\(.*\)$")


def user_words(root=None, path=None):
    """`_설정.md` §1 의 기관·부서·접두어와 §2 의 사업명 → 낱말 목록(긴 것부터). 자리표(○○…)·흔한 낱말은 뺀다."""
    d = settings(root, path) if (root or path) else {"기관": {}, "사업명": []}
    got = set()

    def take(v):
        v = _strip_md(str(v)).strip().strip("-·: ")
        if not v or _UW_SKIP.search(v):
            return
        for w in [v] + re.split(r"[\s/·,()\[\]]+", v):
            w = w.strip("-·: ")
            if len(w) >= 3 and w not in _UW_GENERIC and not _UW_SKIP.search(w) and not re.match(r"^[\d.\-]+$", w):
                got.add(w)

    for k, v in (d.get("기관") or {}).items():
        if _UW_KEYS.search(k):
            take(v)
    for v in d.get("사업명") or []:
        take(v)
    return sorted(got, key=lambda w: (-len(w), w))


_STORE_CACHE = {}


def store_names(root):
    """`_설정.md` §11 의 보관처 {이름: {대상, kind, 범위}} — 파일 시각으로 캐시한다(walk_tasks 가 자주 부른다)."""
    p = settings_path(root) if root else None
    try:
        mt = os.path.getmtime(p) if p and os.path.isfile(p) else None
    except OSError:
        mt = None
    key = os.path.abspath(root or ".")
    hit = _STORE_CACHE.get(key)
    if hit and hit[0] == (p, mt):
        return hit[1]
    names = {x["name"]: x for x in (settings(root).get("보관처") or [])} if mt else {}
    _STORE_CACHE[key] = ((p, mt), names)
    return names


def store_kind(name, root):
    """작업 루트 층 폴더가 보관처면 「증빙」·「서식」, 아니면 None (도면 9 §8-6).

    ★ 보관처 아래 ② 병렬 트리는 공문 트리와 **이름이 글자까지 같다** — 그대로 두면 진도판이 보관처 안의
      `N. 문서명[사업 미결재]/` 를 과업으로 센다. 우연(라벨 없는 하위라 건너뛰던 것)에 기대지 않고 명시한다.
    """
    x = store_names(root).get(os.path.basename(os.path.normpath(name or "")))
    return x["kind"] if x else None


def win_rel(target_win, from_dir_win):
    """Windows 꼴 두 경로 사이의 상대 경로(`..\\…`) — 바로가기의 상대 경로 칸에 쓴다."""
    a = [x for x in target_win.split("\\") if x]
    b = [x for x in from_dir_win.split("\\") if x]
    i = 0
    while i < min(len(a), len(b)) and a[i].lower() == b[i].lower():
        i += 1
    return "\\".join([".."] * (len(b) - i) + a[i:]) or "."


def to_win(path, root):
    """작업 루트 아래 경로 → 바로가기에 쓸 Windows 경로(`_설정.md` §12 의 새 접두 + 작업 루트 부모 기준 상대)."""
    pre = settings(root).get("새 접두")
    parent = os.path.dirname(os.path.abspath(root))
    rel_ = os.path.relpath(os.path.abspath(path), parent)
    if not pre:
        return None
    return pre.rstrip("\\") + "\\" + rel_.replace(os.sep, "\\").replace("/", "\\")


def resolve(path, root=None):
    """바로가기(.lnk)면 대상의 지금 경로 — (경로 또는 None, {state, via, abs, rel}) (도면 9 §8-6).

    state — 「파일」(바로가기가 아님) · 「정상」 · 「끊김」(대상이 없다) · 「판독 불가」(바로가기가 깨졌다)
    순서 — ① 절대 경로를 `_설정.md` §12 접두 표로 이 환경의 경로로 바꿔 본다 ② 절대 경로 그대로(Windows)
           ③ 상대 경로(바로가기 자리 기준). 먼저 있는 것.
    """
    if not (path or "").lower().endswith(".lnk"):
        return path, {"state": "파일"}
    import lnk as _lnk
    try:
        info = _lnk.read(path)
    except (OSError, _lnk.LnkError) as e:
        return None, {"state": "판독 불가", "why": str(e)}
    abs_, rel_ = info.get("abs") or "", info.get("rel") or ""
    cands = []
    root = root or find_root(os.path.dirname(path))
    if abs_ and root:
        parent = os.path.dirname(os.path.abspath(root))
        for pre, to in settings(root).get("접두") or []:
            pre_ = pre.rstrip("\\")
            if abs_.lower().startswith(pre_.lower() + "\\"):
                base = parent if to == "PARENT" else to
                cands.append(("접두", os.path.join(base, *[x for x in abs_[len(pre_) + 1:].split("\\") if x])))
    if abs_:
        cands.append(("절대", abs_ if os.name == "nt" else abs_.replace("\\", "/")))
    if rel_:
        cands.append(("상대", os.path.normpath(os.path.join(os.path.dirname(path), *[x for x in rel_.split("\\") if x]))))
    for via, c in cands:
        if c and os.path.exists(c):
            return c, {"state": "정상", "via": via, "abs": abs_, "rel": rel_, "lnk": info.get("via")}
    return None, {"state": "끊김", "abs": abs_, "rel": rel_, "lnk": info.get("via")}


IMP_STATES = ("반영", "대기", "정정", "기록")
# ★ 2.35 — 「관행」을 더한다. 코드·스킬·문서 = **스킬(엔진·장치)의 결함** → 배포자에게 전한다.
#   관행 = **이 기관이 공문을 쓰는 방식** → 배포자에게 보내지 않고 이 폴더(`_설정.md`·`반려사례.yaml`·`_사례.md`)에 반영한다.
#   가르지 않으면 한 기관의 관행이 다음 판의 공통 규칙으로 올라간다(설계안 A3 — 학습 역류).
IMP_WHERE = ("코드", "스킬", "문서", "운용", "관행")
IMP_ENGINE = ("코드", "스킬", "문서")       # 배포자에게 전할 것


def improvements_path(root):
    for base in (set_dir(root), root):
        p = os.path.join(base, "_개선.md")
        if os.path.isfile(p):
            return p
    return None


def improvements(root=None, path=None):
    """`_개선.md` 를 읽어 성적을 센다 (회차 B-3).

    2026-08-16 까지 이 대장은 **손으로만 세어졌다.** 상태 칸에 낱말이 26종 섞여 있어서
    세는 규칙을 조금 바꿀 때마다 답이 달라졌고, 도면 4의 첫 성적이 그래서 틀렸다.
    낱말을 넷으로 고정하고(`IMP_STATES`) 세는 일을 여기로 내린다.

        {"path", "rows":[{일자,무엇,조치,상태,어디}], "count":{상태:수},
         "where":{(상태,어디):수}, "bad":[낱말 넷 밖인 줄]}
    """
    p = path or (improvements_path(root) if root else None)
    d = {"path": p, "rows": [], "count": dict.fromkeys(IMP_STATES, 0), "where": {}, "bad": []}
    if not p or not os.path.isfile(p):
        d["path"] = None
        return d
    seen_head = False
    for ln in io.open(p, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if not ln.startswith("|"):
            continue
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) < 4:
            continue
        if c[0] == "일자":                    # 머리행
            seen_head = True; continue
        if re.match(r'^[-: ]+$', c[0]):
            continue
        if not seen_head or not re.match(r'^\d{4}-\d{2}-\d{2}$', c[0]):
            continue                          # 다른 표(낱말 뜻풀이 등)는 세지 않는다
        st = c[3] if len(c) > 3 else ""
        wh = c[4] if len(c) > 4 else ""
        if st not in IMP_STATES or wh not in IMP_WHERE:
            d["bad"].append("%s | %s… → 상태 %r · 어디 %r" % (c[0], _strip_md(c[1])[:34], st, wh))
            continue
        d["rows"].append({"일자": c[0], "무엇": c[1], "조치": c[2], "상태": st, "어디": wh})
        d["count"][st] += 1
        d["where"][(st, wh)] = d["where"].get((st, wh), 0) + 1
    return d


IMP_TEMPLATE = """# _개선 — 쓸수록 나아지는 기록

**세트는 쓰일수록 이 폴더의 주인에게 맞춰진다.** 작업 중 마찰을 만나면 여기 한 줄을 남긴다 —
검사 오탐, 스킬 지시가 모호했던 곳, 같은 질문을 두 번 한 것, 사용자가 고쳐준 것.
한 줄이면 된다. 길게 쓰지 않는다 — 길면 안 쓰게 된다.

## ★ 상태 칸은 **넷** 뿐이다

```
상태   반영 · 대기 · 정정 · 기록            ← 이 넷 밖의 낱말을 쓰지 않는다
어디   코드 · 스킬 · 문서 · 운용 · 관행      ← 고칠 자리
세부   조치 칸에 자유롭게                    ← 세는 데 쓰지 않는다
```

**「어디」가 가는 길을 정한다.** 코드·스킬·문서는 스킬 자체의 결함이다 — 배포자에게 전한다.
**관행**은 이 기관이 공문을 쓰는 방식이다 — 배포자에게 보내지 않고 이 폴더의 `_설정.md` · `반려사례.yaml` · `_사례.md` 에 반영한다.

| 낱말 | 뜻 |
|---|---|
| **반영** | 고쳐서 지금 돌고 있다. **검사·코드로 내려온 것만** — 스킬 문구로만 적은 것은 대기다 |
| **대기** | 아직 안 했다. **반쪽(코드는 됐고 스킬만 남음)도 대기** |
| **정정** | 내가 틀리게 적었던 것을 바로잡은 기록 |
| **기록** | 고칠 것이 아니라 알아낸 것 — 실측·조사·판단 근거 |

`공문서 진도` 가 이 표를 세어 성적을 찍는다. 넷 밖의 낱말을 쓰면 자기 테스트가 잡는다.

## 기록

| 일자 | 무엇이 걸렸나 | 어디를 고치면 되나 | 상태 | 어디 |
|---|---|---|---|---|
"""


def improvements_ensure(root):
    """`_개선.md` 가 없으면 **틀을 만든다** (회차 B 리뷰).

    ★ 이 표의 모양이 어디에도 안 적혀 있었다 — 파일 자신의 머리말에만 있었다.
      새로 받은 폴더에는 그 파일이 없으니, 첫 줄을 쓰는 모델이 칸 수를 지어내고
      자기 테스트가 그 줄을 「낱말 밖」으로 잡는다. 틀을 **코드가** 준다 (규약 1).
    """
    p = improvements_path(root)
    if p:
        return None
    p = os.path.join(set_dir(root), "_개선.md")
    d = os.path.dirname(p)
    if not os.path.isdir(d):
        return None
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(IMP_TEMPLATE)
    return p


# ── `_사례.md` — 이 폴더에서 쌓이는 판단 (2.35 · 설계안 A1·A2) ─────────────────────────
#   가독성 사례(사용자가 한글에서 다시 고친 자리의 이유)와 판례(규칙이 답을 못 준 자리의 판정)는
#   **이 기관의 것**이다. 전에는 스킬 문서(⑥ §6 · ⓪)로 올라가 다음 판의 공통 규칙이 됐다 — 한 기관의
#   버릇이 다른 기관의 규칙이 되는 길이다. 이제 작업 폴더에 쌓고, 스킬은 형식만 든다.
CASE_KINDS = ("가독성", "판례")
CASE_HEAD = {"가독성": "## 가독성 사례", "판례": "## 판례"}
CASE_PROMOTE = 3                                  # 같은 꼬리표가 이만큼 쌓이면 이 폴더의 규칙으로 올릴 때다
CASES_TEMPLATE = """# _사례 — 이 폴더에서 쌓인 판단

**스킬이 아니라 이 폴더의 것이다.** 스킬을 갱신해도 남고, 다른 기관에는 가지 않는다.
사례는 규칙이 아니다 — 판단할 때 방향을 잡는 재료다. 같은 꼬리표가 세 번 쌓이면 그때 `_설정.md` 의 규칙으로 올린다.
덧붙이는 것은 `cli.py case` 가 한다 (손으로 적어도 된다 — 아래 꼴만 지킨다).

## 가독성 사례

사용자가 한글에서 다시 고친 자리에서 배운 것. **고친 내용이 아니라 이유**를 적는다.

## 판례

규칙이 답을 못 줘서 파일을 열어 판정한 자리.

| 언제 | 꼬리표 | 무엇을 만났나 | 어떻게 판정했나 | 근거 | 다음엔 |
|---|---|---|---|---|---|
"""


def cases_path(root):
    for base in (set_dir(root), root):
        p = os.path.join(base, "_사례.md")
        if os.path.isfile(p):
            return p
    return None


def cases_ensure(root):
    """`_사례.md` 가 없으면 틀을 만든다 → 경로 (세트 폴더가 없으면 None)."""
    p = cases_path(root)
    if p:
        return p
    p = os.path.join(set_dir(root), "_사례.md")
    if not os.path.isdir(os.path.dirname(p)):
        return None
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(CASES_TEMPLATE)
    return p


def cases(root=None, path=None):
    """{"path", "가독성": [{날짜, 꼬리표, 제목}], "판례": [{날짜, 꼬리표, 무엇}], "tags": {(종류, 꼬리표): 수}}"""
    p = path or (cases_path(root) if root else None)
    d = {"path": p if p and os.path.isfile(p) else None, "가독성": [], "판례": [], "tags": {}}
    if not d["path"]:
        return d
    sec = None
    for ln in io.open(p, encoding="utf-8"):
        ln = ln.rstrip("\r\n")
        if ln.startswith("## "):
            sec = {"## 가독성 사례": "가독성", "## 판례": "판례"}.get(ln.strip())
            continue
        if sec == "가독성":
            m = re.match(r'^###\s*(\d{4}-\d{2}-\d{2})\s*·\s*(?:\[([^\]]*)\]\s*)?(.+?)\s*$', ln)
            if m:
                d["가독성"].append({"날짜": m.group(1), "꼬리표": (m.group(2) or "").strip(), "제목": m.group(3)})
        elif sec == "판례" and ln.startswith("|"):
            c = [x.strip() for x in ln.strip().strip("|").split("|")]
            if len(c) >= 6 and re.match(r'^\d{4}-\d{2}-\d{2}$', c[0]):
                d["판례"].append({"날짜": c[0], "꼬리표": c[1], "무엇": c[2]})
    for k in CASE_KINDS:
        for r in d[k]:
            # ★ 3.0.3 — `[2.x]`·`[3.0]` 같은 판 번호는 **어디서 왔나**이지 주제가 아니다. 주제 꼬리표로 세면
            #   옮겨 온 사례 9건이 「같은 사례 9건 — 규칙으로 올릴 때다」가 된다(PC 이사).
            if r["꼬리표"] and not re.match(r"^\d+(\.[\dxX]+)*$", r["꼬리표"]):
                d["tags"][(k, r["꼬리표"])] = d["tags"].get((k, r["꼬리표"]), 0) + 1
    return d


def case_add(root, kind, fields, tag="", day=None):
    """`_사례.md` 의 그 절 끝에 한 건을 덧붙인다 → (경로, 덧붙인 글). 줄끝은 그 파일의 것을 따른다."""
    import datetime
    p = cases_ensure(root)
    if not p:
        return None, ""
    day = day or datetime.date.today().isoformat()
    raw = io.open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if raw.count("\r\n") > raw.count("\n") / 2 else "\n"
    lines = raw.replace("\r\n", "\n").split("\n")
    clean = lambda x: str(x).replace("|", "/").replace("\n", " ").strip()
    if kind == "가독성":
        title, what, why, way, limit = (list(fields) + [""] * 5)[:5]
        block = ["### %s · %s%s" % (day, ("[%s] " % clean(tag)) if tag else "", clean(title)), "",
                 "- 무엇 — %s" % clean(what), "- 왜(추론) — %s" % clean(why)]
        if way:
            block.append("- 가져갈 방향 — %s" % clean(way))
        if limit:
            block.append("- 넘치면 안 되는 곳 — %s" % clean(limit))
        block.append("")
    else:
        what, how, basis, nxt = (list(fields) + [""] * 4)[:4]
        block = ["| %s | %s | %s | %s | %s | %s |" % (day, clean(tag), clean(what), clean(how), clean(basis), clean(nxt))]
    head = CASE_HEAD[kind]
    try:
        i = next(k for k, l in enumerate(lines) if l.strip() == head)
    except StopIteration:                          # 절이 없으면(손으로 지웠으면) 끝에 다시 세운다
        lines += ["", head, ""] + (["| 언제 | 꼬리표 | 무엇을 만났나 | 어떻게 판정했나 | 근거 | 다음엔 |", "|---|---|---|---|---|---|"]
                                    if kind == "판례" else [])
        i = len(lines) - (3 if kind == "판례" else 1)
    j = next((k for k in range(i + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
    while j > i + 1 and not lines[j - 1].strip():   # 절 끝의 빈 줄 앞에 넣는다
        j -= 1
    lines[j:j] = ([""] + block) if kind == "가독성" else block
    out_, blank = [], False
    for l in lines:                                 # 빈 줄이 겹치면 하나로
        if not l.strip():
            if blank:
                continue
            blank = True
        else:
            blank = False
        out_.append(l)
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(nl.join(out_))
    return p, "\n".join(block)


def improvements_line(root=None, path=None):
    """진도판 한 줄 — 「개선 105건 · 반영 64 · 대기 25(스킬 23·문서 1·코드 1) · 정정 9 · 기록 7」"""
    d = improvements(root, path)
    if d["path"] is None:
        return "개선 대장 없음 — `_개선.md` 가 있어야 쓸수록 나아지는 고리가 돈다"
    c, n = d["count"], len(d["rows"])
    wait = " · ".join("%s %d" % (w, v) for (s, w), v in
                      sorted(d["where"].items(), key=lambda kv: -kv[1]) if s == "대기")
    s = "개선 %d건 · 반영 %d · 대기 %d%s · 정정 %d · 기록 %d" % (
        n, c["반영"], c["대기"], ("(%s)" % wait if wait else ""), c["정정"], c["기록"])
    if d["bad"]:
        s += "\n  ⚠ 상태 낱말이 넷(반영·대기·정정·기록) 밖인 줄 %d개 — 세기에서 빠졌다" % len(d["bad"])
        for b in d["bad"][:3]:
            s += "\n      %s" % b
    return s


def settings_for(any_path):
    """산출물 경로 하나만 알 때 — 위로 거슬러 올라가 `_설정.md` 를 찾아 읽는다."""
    cur = os.path.abspath(any_path)
    for _ in range(8):
        cur = os.path.dirname(cur)
        if not cur or cur == os.path.dirname(cur):
            break
        for cand in (os.path.join(cur, SET_DIR, "_설정.md"), os.path.join(cur, "_설정.md")):
            if os.path.isfile(cand):
                return settings(path=cand)
    return settings(path=os.devnull)


# ── 기결재 전환 ⑥ 의 `_구/` 정리 (2026-09-24 사용자 확정, ⓪ §14) ──
# 남기는 것: 복제원 · 사용자 손질본 · 상신판 (그리고 받은 원본). 이름에 아래 낱말이 들어 있으면
# 지나치게 보수적으로 남긴다. 에이전트 중간본(`YYMMDD_무엇전`·`…판`·배턴 rev)만 후보가 된다.
PRUNE_KEEP = ("복제원", "손질본", "사용자", "상신", "결재본", "수신", "원본",
              "내려받", "받음", "시행")
# 에이전트 중간본의 이름 꼴 (⓪ §14). 이 꼴이 아닌 파일은 받은 자료일 수 있어 손대지 않는다.
#   실측 2026-09-24: `_구/` 에 `…내려받음.hwp`·주관사 운영 계획(안)·원고 md 가 섞여 있었다.
_PRUNE_PAT = re.compile(r"^\d{6}_|^\(구\)|^(공문|붙임)_|[._]rev\d+|(전|판)(\([^()]*\))?\.\w+$")


def prune_candidates(work_dir, with_hold=False):
    """`_작업/` 하나에서 기결재 뒤 정리해도 되는 중간본 목록 (절대 경로).

    보는 자리는 둘뿐이다. ① `_구/` 아래 파일  ② `_근거/` 의 `_구_` 로 시작하는 파일.
    후보는 중간본 이름 꼴(_PRUNE_PAT)에 맞고 PRUNE_KEEP 낱말이 없는 것만이다.
    꼴에 안 맞는 `_구/` 파일은 「보류」(사람이 본다). 지우지 않는다, 목록만 낸다."""
    out, hold = [], []
    old = os.path.join(work_dir, "_구")
    if os.path.isdir(old):
        for r, _ds, fs in os.walk(old):
            for f in sorted(fs):
                if any(k in f for k in PRUNE_KEEP):
                    continue
                # 「교체전」은 결재본으로 갈기 전 판이다. 문서번호가 붙은 내려받은 판이 섞여 있고,
                # `.pme`(그룹웨어 DRM)는 받은 파일이다. 둘 다 이름 꼴과 상관없이 보류한다 (실측 2026-09-24).
                if "교체전" in f or f.lower().endswith(".pme"):
                    hold.append(os.path.join(r, f))
                    continue
                (out if _PRUNE_PAT.search(f) else hold).append(os.path.join(r, f))
    ev = os.path.join(work_dir, "_근거")
    if os.path.isdir(ev):
        for f in sorted(os.listdir(ev)):
            p = os.path.join(ev, f)
            if f.startswith("_구_") and os.path.isfile(p) and not any(k in f for k in PRUNE_KEEP):
                out.append(p)
    return (out, hold) if with_hold else out


def to_trash(paths):
    """파일을 휴지통으로 보낸다 (되살릴 수 있게). 실패한 것을 [(경로, 사유)] 로 돌려준다.
    윈도우는 SHFileOperationW(FOF_ALLOWUNDO). 그 밖의 환경은 지우지 않고 전부 실패로 돌려준다."""
    if os.name != "nt":
        return [(p, "휴지통을 쓸 수 없는 환경 — 지우지 않았다") for p in paths]
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
    FO_DELETE = 3
    FLAGS = 0x0040 | 0x0010 | 0x0004 | 0x0400   # ALLOWUNDO · NOCONFIRMATION · SILENT · NOERRORUI
    bad = []
    for p in paths:
        op = SHFILEOPSTRUCTW(None, FO_DELETE, os.path.abspath(p) + "\0\0", None, FLAGS, False, None, None)
        rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if rc != 0 or op.fAnyOperationsAborted or os.path.exists(p):
            bad.append((p, "휴지통 이동 실패(%s) — 잡은 프로그램을 닫고 다시" % rc))
    return bad


def baton_archive(task, root):
    """회수한 배턴이 사는 곳 — 세트 `_보관/배턴/<과업 상대경로>/_작업`.

    흐름이 끝나면(게이트 전부 통과) 과업 폴더엔 산출물만 남기고 `_작업/`을
    여기로 옮긴다 (`cli.py finish`). 지우지 않는다 — 4-편집.py 가 편집의 정본이고
    반려·수정 때 `reopen` 으로 되돌린다. 2026-08-15 사용자 요청."""
    rel = os.path.relpath(os.path.abspath(task), os.path.abspath(root))
    return os.path.join(set_dir(root), "_보관", "배턴", rel, baton.WORK)

# 라벨 — `{순번}. {문서명}[{사업명} {결재상태|출처}]`  (⓪ §3)
_LABEL = re.compile(r"^(?:(?P<seq>\d+(?:-\d+)*)\.\s*)?(?P<title>.*?)\s*\[(?P<label>[^\[\]]+)\]$")
STATES = ("기결재", "미결재")
SOURCES = ("수신", "제작")


# ── 깊이·경로 한도 (3.0) — 엔진의 공통 잠금이다(사용자마다 바꾸지 않는다) ─────────────────
#   작업 폴더를 1단계로 센다. 결재 건은 5단계까지 — 그 아래 `_작업/`(6) · `_작업/렌더`·`_구`·`_근거`(7) 가 온다.
#     1 작업 폴더 / 2 사업 / 3 분류(연도·차수) / 4 결재 건 / 5 하위 결재 건 / 6 _작업 / 7 렌더·_구·_근거
#   단계 수는 눈에 보이는 잣대이고, 윈도가 실제로 막는 것은 **경로 글자 수(260자)** 다 — 둘 다 잰다.
DEPTH_MAX = 7
TASK_DEPTH_MAX = 5
PATH_MAX = 260
PATH_WARN = 240


def depth_of(root, path):
    """작업 폴더를 1로 센 깊이."""
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(root))
    return 1 if rel in (".", "") else len(rel.split(os.sep)) + 1


def depth_report(root, limit=20000):
    """{"depth", "deep": [깊이 한도를 넘는 폴더], "maxlen", "long": [PATH_WARN 자를 넘는 경로], "partial"}

    보관·휴지통은 깊이 판정에서 뺀다. ★ 3.0.2 — 2.x 가 렌더해 둔 옛 꼴 폴더(`_작업/렌더/<문서>/<판>/`)도 뺀다: 다시 지으면 되는
    캐시이고 다음 렌더 때 펴진다. 그것 때문에 「한도를 넘었다」고 하면 사용자가 손댈 것이 없는 경고가 된다(PC 3.0.1 시험).
    경로 길이는 그 안의 파일도 그대로 잰다 — 윈도 260자는 캐시라고 봐주지 않는다.
    ★ 3.0.4 — 옛 렌더 폴더의 **목록**은 여기서 주지 않는다. 이 함수는 큰 폴더에서 훑다 멈춰 일부만 담겼다 — `old_render_dirs` 가 정본이다.
    """
    out = {"depth": 1, "deep": [], "maxlen": 0, "long": [], "partial": False}
    top = os.path.abspath(root)
    n = 0
    for r, ds, fs in os.walk(top):
        ds[:] = [d for d in ds if not d.startswith(".") and d not in ("__pycache__", "node_modules")]
        rel = os.path.relpath(r, top)
        parts = [] if rel == "." else rel.split(os.sep)
        archived = any(x in ("_보관", "_to_delete", "_배포", "gongmun", "gongmun-readability") for x in parts)
        for k in range(len(parts) - 2):
            if parts[k] == "_작업" and parts[k + 1] == "렌더":          # `…/_작업/렌더/<문서>[/<판>]` — 옛 꼴 렌더 캐시
                archived = True
                break
        d = len(parts) + 1
        if not archived:
            if d > out["depth"]:
                out["depth"] = d
            if d > DEPTH_MAX and len(out["deep"]) < 5:
                out["deep"].append(rel)
        for f in fs:
            ln = len(os.path.join(r, f))
            if ln > out["maxlen"]:
                out["maxlen"] = ln
            if ln >= PATH_WARN and len(out["long"]) < 5:
                out["long"].append(os.path.join(rel, f))
        n += 1 + len(fs)
        if n > limit:
            out["partial"] = True
            break
    return out


def old_render_dirs(root):
    """옛 꼴 렌더 폴더를 **전부** 모은다 — 과업마다 `_작업/렌더/` 바로 아래의 폴더 → [(경로, 종류)] (3.0.3).

    종류 — 「해시」: 2.30~2.35 가 만든 `<문서>_<해시 6자>/<판>/` · 그 문서를 다시 렌더하면 펴 꼴로 바뀌며 사라진다
           「옛」  : 2.30 전 판이 만든 `<문서>/<판>/`(해시 없음) · 지금 판은 이 폴더를 읽지도 치우지도 않는다 — 다시 렌더해도 남는다
    ★ `depth_report` 는 큰 작업 폴더에서 훑다 멈춘다(「일부만 훑었다」). 그 범위 안에서만 모으면 `doctor --fix` 가 못 보는 빈 폴더가 남는다
      (PC 3.0.2 시험 — 143곳만 봤고 실제는 279곳 이상). 과업 목록에서 `_작업/렌더` 만 따로 본다.
    """
    out = []
    for task, _lab in walk_tasks(root):
        d = os.path.join(task, "_작업", "렌더")
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for x in names:
            p = os.path.join(d, x)
            if os.path.isdir(p):
                out.append((p, "해시" if re.search(r"_[0-9a-f]{6}$", x) else "옛"))
    return out


# ── 라벨 형식 — 사용자 층 (3.0 · 설계안 E1·E2) ────────────────────────────────
#   엔진이 아는 것은 **개념**이다 — 결재 건 · 결재 전(미결재) · 결재 뒤(기결재) · 순번 · 문서명 · 사업.
#   그 개념을 폴더 이름에 **어떻게 적는지**(형식과 낱말)는 그 기관의 것이다. `_설정.md` §3 에서 읽는다.
#   코드 안에서는 상태를 늘 「미결재」·「기결재」로 부른다(개념의 이름) — 폴더에 적히는 낱말과 다를 수 있다.
#   ★ 기본 형식은 2.x 그대로다. §3 에 다른 형식이 없으면 아무것도 달라지지 않는다.
#   ★ 다른 형식을 쓰는 폴더에서도 기본 형식의 이름은 계속 읽는다(섞여 있어도 과업을 놓치지 않는다).
LABEL_DEFAULT = "{순번}. {문서명}[{사업명} {결재상태}]"
_LABEL_TOKENS = {
    "순번": r"(?P<seq>\d+(?:-\d+)*)",
    "문서명": r"(?P<title>.+?)",
    "사업명": r"(?P<project>[^\[\]()]+?)",
    "날짜": r"(?P<date>\d{8}|\d{6}|\d{4}[-.]\d{2}[-.]\d{2})",
}


class Labels(object):
    """한 작업 폴더의 폴더 라벨 형식. `parse` · `make` · `flip`."""

    def __init__(self, template=None, words=None):
        self.before, self.after = (words or ("미결재", "기결재"))
        self.template = (template or LABEL_DEFAULT).strip()
        self.custom = (self.template != LABEL_DEFAULT) or (self.before, self.after) != ("미결재", "기결재")
        self.error = None
        self._rx = None
        if self.custom:
            try:
                self._rx = self._compile()
            except ValueError as e:
                self.error = str(e)            # 형식을 못 읽으면 기본 형식으로 돈다 — doctor 가 알린다
                self.template, self.before, self.after, self.custom = LABEL_DEFAULT, "미결재", "기결재", False

    def _compile(self):
        t = self.template
        toks = re.findall(r"\{([^{}]+)\}", t)
        for need in ("문서명", "결재상태"):
            if need not in toks:
                raise ValueError("라벨 형식에 `{%s}` 가 없다" % need)
        bad = [x for x in toks if x not in _LABEL_TOKENS and x != "결재상태"]
        if bad or len(set(toks)) != len(toks):
            raise ValueError("라벨 형식에 모르는 자리가 있다 — %s (쓸 수 있는 자리: {순번} {문서명} {사업명} {결재상태} {날짜})" % " ".join("{%s}" % b for b in bad or toks))
        if any(c in t for c in '\\/:*?"<>|'):
            raise ValueError("라벨 형식에 폴더 이름으로 못 쓰는 글자가 있다")
        out, pos = [], 0
        for m in re.finditer(r"\{([^{}]+)\}", t):
            lit = t[pos:m.start()]
            out.append(re.sub(r"(?:\\ )+", r"\\s*", re.escape(lit)))
            name = m.group(1)
            out.append("(?P<state>%s|%s)" % (re.escape(self.before), re.escape(self.after))
                       if name == "결재상태" else _LABEL_TOKENS[name])
            pos = m.end()
        out.append(re.sub(r"(?:\\ )+", r"\\s*", re.escape(t[pos:])))
        return re.compile("^" + "".join(out) + "$")

    def word(self, state):
        return self.after if state == "기결재" else self.before

    def parse(self, name):
        """이 폴더의 형식으로 읽는다 → parse_label 과 같은 꼴(결재 건만) 또는 None."""
        if not self._rx:
            return None
        m = self._rx.match(name.strip())
        if not m:
            return None
        g = m.groupdict()
        state = "기결재" if g["state"] == self.after else "미결재"
        project = (g.get("project") or "").strip()
        return {"seq": g.get("seq"), "title": g["title"].strip(), "project": project,
                "label": ("%s %s" % (project, g["state"])).strip(), "state": state, "source": None,
                "kind": "결재건", "date": g.get("date")}

    def make(self, seq, title, project, state="미결재", date=None):
        """폴더 이름을 짓는다."""
        if not self.custom:
            return "%s. %s[%s %s]" % (seq, title, project, self.word(state))
        if date is None:
            date = datetime.date.today().strftime("%y%m%d")
        vals = {"순번": seq or "", "문서명": title, "사업명": project or "", "결재상태": self.word(state), "날짜": date}
        return re.sub(r"\{([^{}]+)\}", lambda m: str(vals.get(m.group(1), "")), self.template).strip()

    def flip(self, name, state):
        """결재 전환 — 같은 이름에서 상태 낱말만 바꾼다. 못 읽는 이름이면 None."""
        info = self.parse(name)
        if info is not None:
            m = self._rx.match(name.strip())
            a, b = m.span("state")
            return name.strip()[:a] + self.word(state) + name.strip()[b:]
        m = re.match(r"^(.*\[[^\[\]]*?)\s+(미결재|기결재)(\])$", name.strip())
        if m:                                             # 기본 형식 — 낱말은 늘 미결재·기결재
            return "%s %s%s" % (m.group(1), state, m.group(3))
        return None

    def rename(self, name, title):
        """문서명만 바꾼 이름. 못 읽으면 None."""
        info = self.parse(name)
        if info is not None:
            m = self._rx.match(name.strip())
            a, b = m.span("title")
            return name.strip()[:a] + title + name.strip()[b:]
        lab = parse_label(name)
        if lab and lab.get("kind") == "결재건":
            return "%s. %s[%s %s]" % (lab["seq"], title, lab["project"], lab["state"])
        return None


LABELS = Labels()


def use_labels(root):
    """이 작업 폴더의 라벨 형식을 켠다 — 명령마다 맨 앞에서 한 번 부른다(`cli.main`). 못 읽으면 기본 형식."""
    global LABELS
    try:
        st = settings(root)
        LABELS = Labels(st.get("라벨_형식"), st.get("라벨_낱말"))
    except Exception:                                        # noqa: BLE001
        LABELS = Labels()
    return LABELS

# ★ 결재 건이 아닌 라벨 폴더의 title 은 이 셋뿐이다 — ⓪ §2-1·§2-3.
#   그 전에는 `parse_label` 이 라벨의 *형태*(꼬리 낱말)만 봤기 때문에
#   `배포양식[재단 수신]`·`모집 홍보자료[○○사업 제작]` 같은 즉석 낱말이
#   검사를 그대로 통과했다 (2026-08-26 실측 3건). 형태가 맞아도 낱말이 틀리면
#   같은 것이 사업마다 다른 이름으로 쌓인다 — 그것이 "찾을 때 헤매는" 원인이다.
NONDOC_TITLES = ("제작자료", "수신자료", "증빙", "지출증빙", "제출", "부수자료", "서식")   # 서식 — 2.32 (받은 빈 양식 보관함)
# 2026-10-29 사용자 결정: `부수자료[…]` 대신 출처가 드러나는 낱말을 쓴다.
#   제작자료[○○사업] · 수신자료[주관사] · 지출증빙[업체] (증빙[… 수신] 은 수당·신분·계좌)
#   `부수자료` 는 아직 안 바뀜 사업 폴더를 위해 남겨 둔다(새로 만들지 않는다).
BOX_SOURCE = {"제작자료": "제작", "수신자료": "수신", "지출증빙": "수신"}
SUBMIT_TITLE = "제출"          # `제출[{수신처}]/` — 결재 없이 외부에 내는 것 (⓪ §2-3)
SUBMIT_DONE_DIR = "_완료"      # 낸 것은 여기로 내린다


def nondoc_title_violation(lb):
    """**순번 없는** 보관함 라벨의 낱말이 정본인가. 어긋나면 사유 문자열, 맞으면 None.

    ★ 2026-08-26 정정 — 처음 만들 때 §2-1(사업 층 허용 목록)만 보고 「결재 건이 아니면
      낱말 셋뿐」으로 잡았다. **§3 이 `1. 운영 계획(안)[△△사업단 수신]` 같은 순번 있는 수신
      폴더를 정상으로 명시**하는데 그것을 못 읽어 실측 15건을 오탐으로 잡았다.

      가르는 것은 「결재 건인가」가 아니라 **「순번이 있는가」**다.
        · 순번 있음 — 편철 순서를 갖는 문서다. 우리가 올렸든 남이 보냈든. 낱말 제한 없음
        · 순번 없음 — 자료 보관함이다. `부수자료`·`증빙`·`제출` 셋뿐
    """
    if not lb or lb.get("kind") not in SOURCES:
        return None
    if lb.get("seq"):                      # `N. 문서명[기관 수신]` — §3 이 드는 정상 형태
        return None
    t = (lb.get("title") or "").strip()
    if t in NONDOC_TITLES:
        return None
    return ("라벨 낱말이 정본 밖 — `%s[…]` 는 `제작자료[…]`·`수신자료[…]`·`증빙[…]`·"
            "`지출증빙[…]`·`제출[…]`·`서식[…]` 중 하나여야 한다 (⓪ §2-1·§2-3). 우리가 만든 자료면 "
            "`제작자료`, 받은 자료면 `수신자료`, 수당·신분·계좌면 `증빙`, "
            "견적·세금계산서·영수증이면 `지출증빙`, 결재 없이 낼 것이면 `제출`, 받은 빈 양식이면 `서식`" % t)

# 세션 구간 — 셋 (개선안 §4-B, 2026-08-15 재편)
#
# 처음엔 다섯이었다. 코드를 `_gongmun/` 으로 내려 스킬이 5,340 → 4,185줄로 줄면서
# **옛 「실행」 구간 하나(1,950줄)보다 적은 분량으로 두 구간을 합칠 수 있게** 됐다.
#   시작 1,934 · 제작 1,498 · 마무리 1,230
# 사용자가 세션을 다섯 번 여는 것이 실제 비용이었으므로 셋으로 줄인다.
# ★ docs — 그 구간에서 **읽어야 할 참조 문서**. 코드가 절대 경로로 찍어 준다.
#   기억으로 고르지 않게 하려는 것이다 (_개선 #183 — 코드의 출력은 건너뛰어지지 않는다).
# ★ 2.30 — 역할 셋 (도면 9 §6-3). 구간은 그대로 셋이고, 구간마다 **누가 무엇을 읽는가**를 나눈다.
#   main   — 메인(스킬을 쓰는 모델)이 읽는다: 원고·기준본 고르기·배치
#   editor — 편집 에이전트가 읽는다: `dispatch <과업> editor` 가 지시문에 절대 경로로 넣는다
#   docs   — 서브에이전트가 없는 길(옛 길): 이 세션이 다 읽는다 = main + editor (지시문 틀은 뺀다)
SECTIONS = [
    {"key": "시작", "skills": "⓪ + 기준본 읽기(`study`) + (①조사 — 필요할 때만) + ① + ⑤ⓐ",
     "main": ["0-filing.md", "0-cite.md", "1-plan.md", "5-verify.md"], "editor": [],
     "docs": ["0-filing.md", "0-cite.md", "1-plan.md", "5-verify.md"],
     "batons": ["0-공간.md", "1-원고.md"]},
    {"key": "제작", "skills": "②기준본(메인) → ②복제 지도 + ③진단 + ④ + ③검사(편집)",
     # ★ 6-readability 추가 (2.29 · 도면 9 §3-1 #1) — 어느 구간도 안 짚어 「건너뛴 것이 아니라 안내받지 못했다」
     # ★ 2.30 — 2-clone 은 둘로 갈렸다: 기준본 고르기(메인) · 2-map 복제 지도(편집)
     "main": ["2-clone.md"],
     "editor": ["agent-editor.md", "2-map.md", "3-inspect.md", "4-edit.md", "ref-engine.md", "6-readability.md"],
     "docs": ["2-clone.md", "2-map.md", "3-inspect.md", "4-edit.md", "ref-engine.md", "6-readability.md"],
     "batons": ["2-판단.md", "3-진단.txt", "4-편집로그.md", "3-검사.txt"]},
    {"key": "마무리", "skills": "⑤ⓑⓒ + ⑥렌더(편집) + ⓪배치(메인) → ⑦독자 확인",
     # 3.5 — ⑤ 의 마무리 절(ⓑⓒⓓ · ⑥ · ⑦)은 `5-close.md`. 메인도 읽는다 — 시작에 ⑤ 를 통째로 읽던 때의 ⑦ 절차를 여기서 받는다
     "main": ["0-filing.md", "5-close.md"],
     "editor": ["agent-editor.md", "5-verify.md", "5-close.md", "6-readability.md"],
     "docs": ["5-verify.md", "5-close.md", "0-filing.md", "6-readability.md"],
     "batons": ["5-대조.md", "6-렌더.txt"]},
]
READER_DOCS = ["agent-reader.md"]              # 독자 — 지시문 틀 하나만 (원고도 기준본도 안 본다)
STAGE_DOCS = {"⓪": "0-filing.md", "①": "1-plan.md", "⑤": "5-verify.md"}   # 「⓪ §N」의 기본 파일 — 머리의 절 지도가 가리키면 그 파일


def reading_budget(sd=None):
    """(SKILL 본문 글자, 시작 구간 묶음 글자) — 줄바꿈을 LF 로 맞춰 센다 (skill-documents).

    시작 구간 묶음 = `SKILL.md` 전체 + `SECTIONS` 시작 구간 `docs`(`main` 을 포함하는 가장 넓은 길)의 파일 전체.
    """
    sd = sd or skill_dir()
    rd = lambda p: io.open(p, encoding="utf-8").read().replace("\r\n", "\n")
    skill = rd(os.path.join(sd, "SKILL.md"))
    start = next(s for s in SECTIONS if s["key"] == "시작")
    return (len(skill.split("\n---\n", 1)[-1]),
            len(skill) + sum(len(rd(os.path.join(sd, "references", f))) for f in start["docs"]))


def section_refs(sd=None):
    """절 지도로 찾아지지 않는 「⓪·①·⑤ §N」 참조 → [(참조, 찾아본 파일, 참조가 있는 파일)] (skill-documents).

    기본 파일 머리의 절 지도(`> | 파일 | §N · §M |` 꼴 줄)가 절을 가리키면 그 파일, 아니면 기본 파일에서
    `#`~`####` 제목 「N.」 을 찾는다. 코드 펜스 안 제목은 세지 않는다.
    """
    sd = sd or skill_dir()
    R = os.path.join(sd, "references")
    rd = lambda p: io.open(p, encoding="utf-8").read()
    maps = {}
    for st, base in STAGE_DOCS.items():
        maps[st] = {}
        for line in rd(os.path.join(R, base)).split("\n")[:60]:
            g = re.match(r">\s*\|\s*`([\w.-]+\.md)`\s*\|(.*)\|", line)
            for s in re.findall(r"§\s*(\d+(?:-\d+)*[a-z]?)", g.group(2)) if g else ():
                maps[st][s] = g.group(1)
    heads = {}

    def _heads(f):
        if f not in heads:
            got, fence = set(), False
            for l in (rd(os.path.join(R, f)).split("\n") if os.path.isfile(os.path.join(R, f)) else ()):
                if l.lstrip().startswith("```"):
                    fence = not fence
                    continue
                g = not fence and re.match(r"#{1,4} (\d+(?:-\d+)*[a-z]?)\.", l)
                if g:
                    got.add(g.group(1))
            heads[f] = got
        return heads[f]
    srcs = [os.path.join(sd, "SKILL.md")] + sorted(os.path.join(R, f) for f in os.listdir(R) if f.endswith(".md")) \
        + sorted(os.path.join(sd, "scripts", f) for f in os.listdir(os.path.join(sd, "scripts")) if f.endswith(".py"))
    lost = []
    for p in srcs:
        for st, sec in re.findall(r"([⓪①⑤])\s?§\s?(\d+(?:-\d+)*[a-z]?)", rd(p)):
            f = maps[st].get(sec, STAGE_DOCS[st])
            if sec not in _heads(f) and ("%s §%s" % (st, sec), f, os.path.basename(p)) not in lost:
                lost.append(("%s §%s" % (st, sec), f, os.path.basename(p)))
    return lost


# ── 스킬 안에서 도는가 · 참조 문서는 어디에 ────────────────────────
def skill_dir():
    """이 코드가 스킬 안(`<스킬>/scripts/`)에 있으면 스킬 폴더, 아니면 None.

    ★ 판정은 **`SKILL.md` 가 한 층 위에 실재하는가**로 한다. 폴더 이름으로 하지 않는다 —
      설치 배치마다 이름이 다르다.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    up = os.path.dirname(here)
    if os.path.basename(here) == "scripts" and os.path.isfile(os.path.join(up, "SKILL.md")):
        return up
    return None


def is_source_skill(sd=None):
    """이 스킬 폴더가 **원본 소스**인가 — 세트(`공문서 작업 세트/`)의 `gongmun/` 이고 옆에 `_배포/` 가 있다.

    ★ SKILL §6 「스킬 안을 고치지 말 것」의 예외 자리다(2.29 · 도면 9 R9). 배포자가 원본을 고칠 때
      모델이 그 줄을 근거로 거부하지 않게, 말 대신 코드가 자리를 판정한다. 설치본은 여기에 걸리지 않는다.
    """
    sd = sd or skill_dir()
    if not sd:
        return False
    parent = os.path.dirname(os.path.abspath(sd))
    return os.path.isdir(os.path.join(parent, "_배포")) and os.path.isfile(os.path.join(sd, "SKILL.md"))


def plugin_agent(role, sd=None):
    """플러그인으로 깔렸고 그 역할의 에이전트 정의가 함께 왔으면 `<플러그인>:<역할>` — 아니면 None (2.33).

    플러그인 모양 — `<플러그인>/.claude-plugin/plugin.json` · `<플러그인>/agents/<역할>.md` · `<플러그인>/skills/gongmun/`.
    ★ 플러그인 에이전트는 Claude Code·Cowork 에서만 잡힌다(claude.ai 대화에서는 없다) — 부르는 쪽이 없다고 하면 일반 에이전트로.
    """
    sd = sd or skill_dir()
    if not sd:
        return None
    plug = os.path.dirname(os.path.dirname(os.path.abspath(sd)))
    man = os.path.join(plug, ".claude-plugin", "plugin.json")
    if not (os.path.isfile(man) and os.path.isfile(os.path.join(plug, "agents", "%s.md" % role))):
        return None
    try:
        import json as _json
        name = (_json.load(io.open(man, encoding="utf-8")).get("name") or "").strip()
    except (OSError, ValueError):
        return None
    return "%s:%s" % (name, role) if name else None


def doc_path(name):
    """참조 문서의 **절대 경로**. 스킬 밖에서 돌면 상대 표기로 돌려준다."""
    sd = skill_dir()
    if sd:
        return os.path.join(sd, "references", name)
    return os.path.join("references", name)


# ── 라벨·폴더 ───────────────────────────────────────────────────────
def parse_label(name):
    """폴더명 하나를 뜯는다. 결재 건이 아니면 None.

    {seq, title, project, state, source, label, kind}
    kind — '결재건' | '수신' | '제작'
    """
    if LABELS.custom:                          # 3.0 — 이 폴더의 형식이 먼저. 안 맞으면 기본 형식으로도 읽는다
        got = LABELS.parse(name)
        if got is not None:
            return got
    m = _LABEL.match(name.strip())
    if not m:
        return None
    label = m.group("label").strip()
    parts = label.split()
    tail = parts[-1] if parts else ""
    head = " ".join(parts[:-1]) if len(parts) > 1 else ""
    out = {
        "seq": m.group("seq"),
        "title": m.group("title").strip(),
        "project": head or label,
        "label": label,
        "state": None,
        "source": None,
        "kind": None,
    }
    if tail in STATES:
        out["state"] = tail
        out["kind"] = "결재건"
    elif tail in SOURCES:
        out["source"] = tail
        out["kind"] = tail
    elif (not out["seq"]) and out["title"] in BOX_SOURCE:
        # 2026-10-29 사용자 결정 — `제작자료[○○사업]`·`수신자료[주관사]`·`지출증빙[업체]`
        #   낱말이 출처를 말하므로 괄호에는 주체 이름만 둔다
        out["source"] = BOX_SOURCE[out["title"]]
        out["kind"] = out["source"]
        out["project"] = label
    else:
        # 어휘 밖의 라벨 — ⓪ §3 위반. 판정하지 않고 그대로 보고한다
        out["project"] = label
        out["kind"] = "미상"
    return out


def is_ref_dir(name):
    return name in REF or name in REF_OLD or "레퍼런스" in name


def is_task_dir(p):
    """결재 건·수신·제작 폴더인가. 레퍼런스 폴더는 아니다."""
    b = os.path.basename(os.path.normpath(p))
    return (not is_ref_dir(b)) and parse_label(b) is not None


def walk_tasks(root, only_approvable=False):
    """라벨 폴더를 전부 훑는다 (glob 금지). 중첩 결재 건(`1-1.`)도 포함한다."""
    out = []
    _stores = store_names(root)
    _top = os.path.abspath(root)
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not is_ref_dir(d) and d not in (baton.WORK, ATTACH)
                 and d not in SKIP_DIRS and not d.startswith(".")
                 and not (d in _stores and os.path.abspath(r) == _top)]      # 보관처 — ② 병렬 트리는 과업이 아니다 (2.32)
        b = os.path.basename(r)
        if is_ref_dir(b):
            continue
        info = parse_label(b)
        if info is None:
            continue
        if only_approvable and info["kind"] != "결재건":
            continue
        out.append((r, info))
    out.sort(key=lambda x: x[0])
    return out


def is_set_dir(p):
    """도구가 사는 세트 폴더인가 — **작업 폴더가 아니다.**

    ★ 세트 폴더에도 `_설정.md` 와 (빈) 레퍼런스 폴더가 있어서, 표식만 보면 작업 폴더로 읽힌다.
      스킬 밖에서 소스를 직접 부를 때 실제로 여기가 루트로 잡혔다 (260819).
    """
    return (os.path.basename(os.path.abspath(p)) == SET_DIR or _set_marker(p))


def is_root(p):
    """작업 폴더 최상위인가 — `_설정.md`·세트(직접/하위) 중 하나.

    ★ 레퍼런스 폴더는 루트 표식이 아니다. 정본은 각 사업 폴더 바로 아래에 있으므로,
      그 이름을 루트 표식으로 쓰면 사업 폴더를 작업 루트로 오인한다 (260822 실측).
      `_설정.md` 는 설치 ① 단계에서 가장 먼저 생기며, 사용자 연결값이 최우선 경계다.
    """
    if is_set_dir(p):
        return False
    return (os.path.isfile(os.path.join(p, "_설정.md"))
            or os.path.isfile(os.path.join(p, SET_DIR, "_설정.md"))      # 3.0 — 세트 폴더에 사용자 층만 남은 작업 폴더
            or os.path.isdir(os.path.join(p, "_gongmun"))
            or _set_marker(os.path.join(p, SET_DIR)))


def inside(root, path):
    """path 가 root 안(같은 자리 포함)인가 — 대소문자·구분자를 맞춰 본다."""
    return _inside(os.path.abspath(root), os.path.abspath(path))


def clean_title(filename):
    """쓰던 폴더의 파일 이름 → 문서명 제안 (2.34 · `bring`). 확신이 없으면 사용자가 `--title` 로 준다.

    `01_참가자 모집 계획(안)_최종.hwpx` → `참가자 모집 계획(안)` — 앞 순번 · 판 꼬리(최종·수정본·결재완료·v2·날짜) ·
    `공문 ` 머리 · 결재번호 꼬리 · 대괄호를 뗀다.
    """
    t = os.path.splitext(os.path.basename(filename))[0]
    t = re.sub(r"^\s*공문\s+", "", t)
    t = re.sub(r"^\s*\d{1,3}\s*[_.)\-]\s*", "", t)
    t = re.sub(r"^\s*붙임\s*\d*\s*[_.\-]\s*", "", t)
    t = t.replace("[", " ").replace("]", " ")
    tail = r"(?:[_\s\-]*(?:\(?\s*(?:최종|최종본|수정|수정본|결재완료|결재본|결재|사본|복사본)\s*\)?|v\d+|\(\d+\)|\d{6,8}))\s*$"
    for _ in range(4):
        n = re.sub(tail, "", t)
        if n == t:
            break
        t = n
    t = re.sub(r"\s+\d{1,5}\s*$", "", t)                # 결재번호 꼬리
    t = re.sub(r"[_\s]+", " ", t).strip(" -_.")
    return t or os.path.splitext(os.path.basename(filename))[0]


# 연결된 폴더가 마운트되는 자리들 — 앞의 것부터 본다.
MOUNTS = ("~/mnt", "/mnt/user-data/uploads", "/mnt/user-data", "~")


def connected_dirs():
    """연결된 폴더 목록 — **표식이 없어도 전부.**

    ★ 처음 받은 사람의 폴더는 **비어 있다.** 표식(레퍼런스·`_설정.md`)이 없으니
      `root_candidates()` 가 아무것도 못 찾고, 그러면 「폴더를 연결해 주세요」라고 말하게 된다 —
      **이미 연결한 사람에게.** 그래서 설치할 자리를 고를 때는 이 목록을 쓴다 (260820).
    """
    seen, got = set(), []
    for base in MOUNTS:
        b = os.path.expanduser(base)
        if not os.path.isdir(b):
            continue
        try:
            kids = sorted(os.listdir(b))
        except OSError:
            continue
        for k in kids:
            p = os.path.join(b, k)
            rp = os.path.realpath(p)
            if rp in seen or not os.path.isdir(p) or k.startswith("."):
                continue
            seen.add(rp)
            got.append(p)
        if got:
            break
    return got


def root_candidates():
    """연결된 폴더들 중 작업 폴더로 보이는 곳을 전부 모은다.

    ★ **표본이 든** 레퍼런스가 있는 곳을 먼저 돌려준다 — 배포 상태의 빈 폴더에 가리지 않게.
    """
    seen, hits = set(), []
    bound = bound_root()
    if bound:
        seen.add(os.path.realpath(bound))
        if is_root(bound):
            hits.append(bound)
    for base in MOUNTS:
        b = os.path.expanduser(base)
        if not os.path.isdir(b):
            continue
        try:
            kids = sorted(os.listdir(b))
        except OSError:
            continue
        for k in kids:
            p = os.path.join(b, k)
            rp = os.path.realpath(p)
            if rp in seen or not os.path.isdir(p) or k.startswith("."):
                continue
            seen.add(rp)
            if is_root(p):
                hits.append(p)
        if hits:
            break
    filled = [p for p in hits if _ref_filled(p)]
    return filled or hits


def _ref_filled(p):
    """이 작업 루트 아래 사업 마스터에 표본이 실제로 들어 있나.

    작업 루트 자체나 `공문서 작업 세트/`의 같은 이름 폴더는 세지 않는다.
    """
    for business in business_dirs(p):
        for x in REF:
            d = os.path.join(business, x)
            if not os.path.isdir(d):
                continue
            try:
                for f in os.listdir(d):
                    if f.lower().endswith((".hwpx", ".hwp")):
                        return True
            except OSError:
                pass
    return False


def find_root(start="."):
    """작업 폴더 최상위 (⓪ §7). 위로 올라가며 찾고, 못 찾으면 start.

    ★ 사용자 연결값이 있고 시작점이 그 안이면 그 경계를 바로 쓴다. 사업 폴더의
      레퍼런스를 루트 표식으로 해석하지 않는다. 연결값 밖에서는 `_설정.md`·세트 표식만 찾는다.
    """
    def climb(pred):
        p = os.path.abspath(start)
        while True:
            if pred(p):
                return p
            up = os.path.dirname(p)
            if up == p:
                return None
            p = up
    start_abs = os.path.abspath(start)
    bound = bound_root(start=start_abs)
    if bound and _inside(bound, start_abs):
        return bound
    hit = climb(is_root)
    if hit is None:
        hit = bound
    return hit if hit is not None else os.path.abspath(start)


def loose_docs(task):
    """`공문 …` 파일이 없는 결재 건(쓰던 폴더)의 `.hwpx` — 이름으로 공문·붙임을 가른다 → [(종류, 경로)]. 이름은 바꾸지 않는다."""
    import survey
    try:
        names = os.listdir(task)
    except OSError:
        return []
    if any(f.startswith("공문 ") for f in names):         # `공문 …`(.hwpx · 구형 .hwp)이 있으면 그 규칙대로
        return []
    fs = sorted(f for f in names if f.lower().endswith(".hwpx") and not f.startswith("~$")
                and os.path.isfile(os.path.join(task, f)))
    return [("공문" if survey._kind(f) == "공문" else "붙임", os.path.join(task, f)) for f in fs]


def count_docs(task):
    """과업 폴더의 공문·붙임 건수. ★ glob 대신 listdir 필터 (⓪ §9)."""
    try:
        fs = [f for f in os.listdir(task) if os.path.isfile(os.path.join(task, f))]
    except OSError:
        fs = []
    gm = [f for f in fs if f.startswith("공문 ") and f.lower().endswith(".hwpx")]
    gm_old = [f for f in fs if f.startswith("공문 ") and f.lower().endswith(".hwp")]
    ad = os.path.join(task, ATTACH)
    an = sorted(f for f in os.listdir(ad) if not is_junk(f)) if os.path.isdir(ad) else []   # desktop.ini 는 붙임이 아니다 (2.32.3)
    pdf = [f for f in fs if f.lower().endswith(".pdf")]
    return {"공문": gm, "공문_구형": gm_old, "붙임": an, "pdf": pdf}


def business_dirs(root):
    """작업 루트 바로 아래의 사업 폴더 후보. 레퍼런스·도구·보관 폴더는 제외한다."""
    root = os.path.abspath(root)
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return []
    return [os.path.join(root, name) for name in names
            if os.path.isdir(os.path.join(root, name))
            and name not in SKIP_DIRS and not is_ref_dir(name) and not name.startswith(".")]


def business_for(task, root):
    """과업이 속한 최상위 사업 폴더. 작업 루트 자체나 도구 영역은 사업이 아니다."""
    root = os.path.abspath(root)
    task = os.path.abspath(task)
    if task == root or not _inside(root, task):
        return None
    rel = os.path.relpath(task, root)
    first = rel.split(os.sep, 1)[0]
    if first in SKIP_DIRS or is_ref_dir(first) or first.startswith("."):
        return None
    business = os.path.join(root, first)
    return business if os.path.isdir(business) else None


SKELETON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "skeleton")
# ★ 패키지 안 경로는 영문만 — 한글·빈칸·괄호가 든 경로는 claude.ai 업로드가 거부한다(2026-10-11)
# ★ 2.29 — `reference_for`·`sibling_refs`·`skeleton_for`·`reference_kind` 은퇴. 기준본은 기결재 과업에서
#   `candidates()` 순위로 찾고, 골격은 `skeleton_dirs()` 가 그것도 없을 때만 내민다 (도면 9 §5-7).


# ── 기준본 찾기 — 기결재 과업에서 순위로 (도면 9 §5 · 2.29) ─────────────────────
#   레퍼런스 마스터는 손으로 채우는 표본이라 멈춘다 — 실측 9/5 에 멈춰, 다음 차수가 시작된 뒤에도
#   그 차수의 결재본이 0건이었고 규칙대로 골라도 옛 서식이 나왔다(도면 9 §3-7).
#   **이미 결재가 난 과업 폴더 자체**가 가장 최신의 표본이다. 후보를 거기서 모으고(그 자리에서 읽기만 —
#   잠금 5), 같은 사업(라벨 + 차수)의 최근 결재본을 위로 올린다.
#   ★ 판단은 하지 않는다 — 순위는 재료다. 1순위가 아닌 것을 고르면 「기준」 표 그 행에 사유를 적는다.

GATE_SINCE = {
    # 새 칸의 **차단** 시행일. 이 날 이후 rev 가 오른 배턴에만 ❌, 그 전 배턴은 ⚠ (도면 9 §5-8).
    # ★ 배포하는 날로 맞춘다 — 옛 판으로 쓴 배턴이 새 칸 때문에 막히지 않게.
    "2.29": "2026-11-22",        # 배포일 — 2.29 와 2.30 을 한 번에 올렸다(PC 원본 적용 2026-11-22)
    "2.30": "2026-11-22",        # 「읽는 사람」 절(게이트 ①) · 독자 확인(게이트 ⑦) · 편집 지시 받음(게이트 ④)
    "3.1": "2026-12-11",         # 기준본 읽기(`study`) · 원고 「기준본에서 읽은 것」·「구성 대조」(게이트 ① · confirm · build)
    "3.2": "2026-12-13",         # 같은 종류 결재본이 없으면 서식 입히기 — 다른 종류 문서 복제를 막는다(게이트 ②)
}

CANDS = "2-후보.txt"                                  # `pick` 이 남기는 작업 파일 — 배턴이 아니다
CHASU_COMMON = "공통"
# `_설정.md` §13 에 그 라벨의 패턴이 없을 때 — 「N차」 먼저, 그다음 연도(연도가 차수인 사업).
#   회차·라운드는 차수가 아니다: 「2회차」 는 숫자 바로 뒤가 「회」라 걸리지 않는다.
CHASU_DEFAULT = (r"(\d+)\s*차", r"(20\d\d)")

# 유형 — 과업 제목 낱말 (도면 9 §5-2). 여러 개가 걸리면 **모두** 그 과업의 유형이다.
#   ★ 2.30.2 — 실측 제목 107개(2.30.1 시험)에서 고쳤다: 「사업계획서」(제출할 서류) · 「집행계획 승인」(사전 승인)은 계획이 아니다 ·
#     「계약직원」은 계약이 아니다 · 「…운영(안)」「…개최」는 계획이다(결과보고가 아니면) · 「납부」는 지급이다.
DOC_TYPES = (
    ("계획", r"계획(?!서|\s*(?:변경\s*)?승인)|\(안\)|개최(?!.*결과)"),
    ("변경", r"변경"),
    ("결과보고", r"결과\s*보고"),
    ("협조 요청", r"협조\s*요청"),
    ("지급", r"지급|수당|인건비|납부"),
    ("사전 승인", r"사전\s*불?\s*승인|집행\s*계획\s*(?:변경\s*)?승인|사전\s*집행\s*계획"),   # 2.32.2 — 「사전 집행계획 변경 승인 안내」
    ("제출", r"제출"),
    ("계약", r"계약(?!직)|용역|협약\s*(?:진행|체결|해지|요청)"),          # 2.32.2 — 「2차(2기) 협약 진행 요청」이 기타로
    ("채용", r"채용|전형|심사\s*결과"),
)
OTHER_TYPE = "기타"
FORM_WORDS = re.compile(r"양식|서식|신청서|지원서|확인서")   # 붙임이 남의 양식을 채운 것일 수 있다

RANK_NOTE = {
    0: "상위 결재",
    1: "같은 사업 · 같은 계열",
    2: "같은 사업 · 같은 유형",
    3: "같은 라벨 차수 공통 · 같은 유형",
    4: "같은 라벨 다른 차수 · 같은 유형 — ⚠ 새 차수의 첫 문서일 때만",
    5: "다른 사업 · 같은 유형",
}
# 2-후보.txt 에 올리는 수 — 0~2순위는 전부, 3순위부터는 종류(공문·붙임)마다 이만큼
LIST_CAP = {3: 15, 4: 15, 5: 15}


def biz_label(project):
    """과업 라벨의 사업 낱말 — 복합 라벨(`○○·△△사업`)은 **앞 낱말** (도면 9 Q6 · 2026-11-19 사용자 확인)."""
    s = (project or "").strip()
    return re.split(r"\s*[·・]\s*", s, 1)[0].strip() if s else s


def chasu_of(biz_name, label=None, cfg=()):
    """사업 폴더 이름 → 차수. 어느 패턴도 안 걸리면 「공통」 (도면 9 §5-1).

    `_설정.md` §13 에서 그 라벨의 패턴이 먼저, 그다음 기본 패턴(「N차」 → 연도).
    """
    name = biz_name or ""
    mine = [p for k, p in (cfg or ()) if label and biz_label(k) == biz_label(label)]
    for p in mine:
        m = re.search(p, name)
        if m:
            return re.sub(r"\s+", "", m.group(0))   # 걸린 글자 전체 — 「2차」·「2026」 (기본 패턴과 같은 꼴)
    m = re.search(CHASU_DEFAULT[0], name)
    if m:
        return "%s차" % m.group(1)
    m = re.search(CHASU_DEFAULT[1], name)
    if m:
        return m.group(1)
    return CHASU_COMMON


def _chasu_n(c):
    m = re.search(r"\d+", c or "")
    return int(m.group(0)) if (m and c != CHASU_COMMON) else None


def doc_types(title):
    t = title or ""
    got = {name for name, rx in DOC_TYPES if re.search(rx, t)}
    return got or {OTHER_TYPE}


_SERIES_KEEP = {"안", "변경", "수정", "재공고", "연기", "취소", "추가", "보완", "정정", "재상신",
                "최종", "예정", "주관", "재단", "센터", "학교", "대학"}
_PAREN = re.compile(r"\(([^()]{1,30})\)")
_NAME_LIST = re.compile(r"[가-힣]{2,4}(?:\s*[·,]\s*[가-힣]{2,4})*(?:\s*외\s*\d+\s*[명인])?")


def series_key(title):
    """계열 열쇠 — 숫자(회차·라운드 번호)와 괄호 안 사람 이름을 지운 제목 (도면 9 §5-2).

    「16회차 운영 계획(안)」 = 「15회차 운영 계획(안)」 · 「집행 사전 승인(홍길동)」 = 「(김철수)」.
    (안)·(변경) 같은 꼬리는 남긴다.
    """
    def _p(m):
        inner = m.group(1).strip()
        if inner in _SERIES_KEEP:
            return m.group(0)
        return "" if _NAME_LIST.fullmatch(inner) else m.group(0)
    t = _PAREN.sub(_p, title or "")
    t = re.sub(r"\d+", "", t)
    return re.sub(r"[\s·,.\-]+", "", t)


def _approval_no(task, title, reg_rows):
    """기결재 과업 하나의 (연도, 번호, 출처) — 결재 목록이 정본, 없으면 파일명 끝 번호 (도면 9 D15).

    ★ 번호는 해마다 다시 매긴다 — 목록에 같은 번호가 둘이면 제목 꼬리로 가른다. 못 가르면 연도 미상.
    """
    nums = doc_nums(task)
    tn = _tnorm(title)
    if reg_rows:
        if nums:
            hit = [r for r in reg_rows if r["번호"] in nums]
            if len(hit) > 1 and tn:
                hit = [r for r in hit if _tnorm(r.get("제목")).endswith(tn)] or hit
            yrs = {r.get("연도") for r in hit}
            if hit and len(yrs) == 1 and None not in yrs:
                return yrs.pop(), max(r["번호"] for r in hit), "목록"
            return None, max(nums), ("파일명 — 목록에서 번호 겹침" if len(hit) > 1 else "파일명 — 목록에 없음")
        if tn:
            hit = [r for r in reg_rows if _tnorm(r.get("제목")).endswith(tn)]
            if len(hit) == 1:
                return hit[0].get("연도"), hit[0]["번호"], "목록 — 파일명에 번호 없음"
    if nums:
        return None, max(nums), "파일명"
    return None, None, ""


_DATE_SHAPE = re.compile(r"(20\d\d)\s*[.\-/년]\s*\d{1,2}\s*[.\-/월]")


def approval_year_hwpx(p):
    """결재란有 파일 — 생산등록번호 표 근처 첫 날짜(등록일·결재일)의 연도. 결재란이 없거나 못 읽으면 None."""
    import zipfile
    try:
        with zipfile.ZipFile(p) as z:
            s = z.read("Contents/section0.xml").decode("utf-8", "replace")
    except Exception:                              # noqa: BLE001 — 깨진 파일은 연도 미상
        return None
    i = s.find("생산등록번호")
    if i < 0:
        return None
    txt = re.sub(r"<[^>]+>", " ", s[i:i + 20000])
    m = _DATE_SHAPE.search(txt)
    return int(m.group(1)) if m else None


def hwpx_marks(p):
    """후보 표시 — 문단·표 수 · 결재란有 · 자동번호. 못 읽으면 None."""
    import zipfile
    try:
        with zipfile.ZipFile(p) as z:
            s = z.read("Contents/section0.xml").decode("utf-8", "replace")
            h = z.read("Contents/header.xml").decode("utf-8", "replace")
    except Exception:                              # noqa: BLE001
        return None
    return {"para": s.count("<hp:p "), "tbl": s.count("<hp:tbl "),
            "approved": "생산등록번호" in s, "autonum": 'type="NUMBER"' in h}


def _upper_tasks(task):
    """상위 결재 — 하위 결재(`{상위}-{하위}.`)의 원 결재. 중첩이면 부모 폴더, 나란히면 같은 층의 앞 순번."""
    me = parse_label(os.path.basename(os.path.normpath(task)))
    if not me or not me.get("seq") or "-" not in me["seq"]:
        return []
    want = me["seq"].rsplit("-", 1)[0]
    parent = os.path.dirname(os.path.normpath(task))
    pl = parse_label(os.path.basename(parent))
    out = []
    if pl and pl.get("kind") == "결재건" and pl.get("seq") == want:
        out.append(parent)
    try:
        for n in os.listdir(parent):
            p = os.path.join(parent, n)
            lab = parse_label(n) if os.path.isdir(p) else None
            if lab and lab.get("kind") == "결재건" and lab.get("seq") == want and p not in out:
                out.append(p)
    except OSError:
        pass
    return [p for p in out if (parse_label(os.path.basename(p)) or {}).get("state") == "기결재"]


def branch_of(biz_name, label, chasu):
    """사업 폴더의 갈래 이름 — 폴더 이름에서 라벨·차수·숫자를 뺀 것 (2.32.3).

    「○○ 2차 1라운드」 → 「라운드」 · 「○○ 2차 ◇◇ 캠프」 → 「◇◇캠프」 · 「○○ 2차」 → 「」.
    ★ 2.32.2 시험 — 폴더 제목에 사업 이름이 없어서 갈래가 다른 두 사업 폴더의 「운영 결과보고」가 같은 계열 열쇠였다.
      라운드 번호(1라운드·2라운드)는 숫자를 지워 같은 갈래로 둔다 — 회차가 달라도 같은 계열이라는 규칙과 같다.
    """
    n = re.sub(r"\s+", "", biz_name or "")
    for w in sorted({re.sub(r"\s+", "", x) for x in (label or "", re.sub(r"사업$", "", label or "")) if x}, key=len, reverse=True):
        n = n.replace(w, "", 1)
    if chasu and chasu != CHASU_COMMON:
        n = n.replace(re.sub(r"\s+", "", chasu), "", 1)
    return re.sub(r"[\d\s·,.\-_()\[\]]+", "", n)


def task_identity(task, root, cfg=None):
    """과업 하나의 {label, chasu, types, series, biz, title, seq, state} (도면 9 §5-1·§5-2).

    series — 「<사업 폴더 갈래>/<제목 열쇠>」. 같은 라벨·차수라도 갈래(라운드·캠프 …)가 다르면 다른 계열이다 (2.32.3).
    """
    lab = parse_label(os.path.basename(os.path.normpath(task))) or {}
    biz = business_for(task, root)
    label = biz_label(lab.get("project"))
    if cfg is None:
        cfg = settings(root).get("차수", [])
    bname = os.path.basename(biz) if biz else ""
    chasu = chasu_of(bname, label, cfg)
    br = branch_of(bname, label, chasu)
    return {"label": label, "chasu": chasu, "branch": br,
            "types": doc_types(lab.get("title")), "series": br + "/" + series_key(lab.get("title")),
            "biz": biz, "title": lab.get("title") or "", "seq": lab.get("seq"), "state": lab.get("state")}


def _rank(me, a):
    """같은 사업(라벨+차수)·계열·유형으로 1~5순위. 후보가 아니면 None (도면 9 §5-3)."""
    same_label = bool(me["label"]) and a["label"] == me["label"]
    # ★ 3.2 — 「기타」(제목에서 유형 낱말을 못 찾음)끼리는 같은 유형이 아니다. 전에는 무관한 두 「기타」가 5순위로
    #   맞붙어 종류가 다른 결재본을 복제했다. 같은 계열(1순위)이면 위에서 이미 걸린다 — 아니면 ②단계(서식 입히기)
    same_type = bool((me["types"] & a["types"]) - {OTHER_TYPE})
    if same_label and a["chasu"] == me["chasu"]:
        if a["series"] == me["series"]:
            return 1
        return 2 if same_type else None
    if not same_type:
        return None
    if same_label and a["chasu"] == CHASU_COMMON:
        return 3
    if same_label:
        return 4
    return 5


def candidates(task, root, reg_rows=None, reg_src=None, marks=10, year_zip=30, sha=True):
    """기준본 후보 순위표 — 작업 루트 전체의 **기결재 과업**에서 (도면 9 §5-3).

    후보 파일 — 그 과업의 `공문 *.hwpx` 와 `붙임문서/*.hwpx`. 레퍼런스 폴더와 보관처는 훑지 않는다.
    같은 순위 안에서는 (결재 연도, 문서번호) 큰 것부터 — 연도 미상은 연도가 있는 것 뒤, 번호도 없으면 맨 뒤.

    marks    — 종류마다 앞에서 이만큼만 zip 을 열어 표시(결재란有·문단·표·자동번호)를 붙인다(느린 일)
    year_zip — 결재 목록으로 연도를 못 얻은 과업 중, 가장 앞 순위 무리에서 이만큼만 결재란 결재일을 연다
    sha      — 2-후보.txt 에 올릴 줄의 지문(sha16)을 잰다

    돌려주는 것 {"me", "rows", "registry", "upper"} — 줄 {rank, kind, path, rel, task, task_rel, year, no,
    ysrc, form, listed, sha, marks}
    """
    root, task = os.path.abspath(root), os.path.abspath(task)
    cfg = settings(root).get("차수", [])
    me = task_identity(task, root, cfg)
    if reg_rows is None:
        try:
            import registry as _reg
            reg_rows, reg_src = _reg.rows(root)
        except Exception as e:                  # noqa: BLE001
            reg_rows, reg_src = [], str(e)
    by_rank = {}
    upper = _upper_tasks(task)
    for p in upper:
        by_rank.setdefault(p, 0)
    # 변경 결재 — 같은 사업에서 「변경」을 뺀 제목과 같은 계열이면 원 결재다
    s0 = (me["branch"] + "/" + series_key(me["title"].replace("변경", ""))) if "변경" in me["types"] else None
    for a_path, lab in walk_tasks(root, only_approvable=True):
        a_path = os.path.abspath(a_path)
        if lab.get("state") != "기결재" or a_path == task or _inside(task, a_path):
            continue
        a = task_identity(a_path, root, cfg)
        r = _rank(me, a)
        if s0 and a["label"] == me["label"] and a["chasu"] == me["chasu"] and a["series"] == s0:
            r = 0
        if r is None:
            continue
        by_rank[a_path] = min(r, by_rank.get(a_path, r))
    rows, no_cache = [], {}
    for a_path, r in by_rank.items():
        if a_path not in no_cache:
            lab = parse_label(os.path.basename(a_path)) or {}
            no_cache[a_path] = list(_approval_no(a_path, lab.get("title"), reg_rows))
        y, n, ysrc = no_cache[a_path]
        c = count_docs(a_path)
        files = [("공문", os.path.join(a_path, f)) for f in sorted(c["공문"])]
        files += [("붙임", os.path.join(a_path, ATTACH, f)) for f in sorted(c["붙임"])
                  if f.lower().endswith(".hwpx")]
        if not c["공문"]:
            files = loose_docs(a_path) + files
        for kind, fp in files:
            rows.append({"rank": r, "kind": kind, "path": fp,
                         "rel": os.path.relpath(fp, root).replace(os.sep, "/"),
                         "task": a_path, "task_rel": os.path.relpath(a_path, root).replace(os.sep, "/"),
                         "year": y, "no": n, "ysrc": ysrc,
                         "form": kind == "붙임" and bool(FORM_WORDS.search(os.path.basename(fp))),
                         "listed": False, "sha": None, "marks": None})

    def _key(x):
        return (x["rank"], 0 if x["year"] else 1, -(x["year"] or 0), 0 if x["no"] else 1, -(x["no"] or 0),
                _attach_tie(x), x["rel"])

    rows.sort(key=_key)
    _mark_foreign_forms(root, rows)
    # 결재 목록으로 연도를 못 얻었으면 — 가장 앞 순위 무리만 결재란 결재일을 연다 (느린 일 · R2)
    if year_zip and rows:
        first = rows[0]["rank"]
        todo = [x for x in rows if x["rank"] == first and not x["year"] and x["kind"] == "공문"]
        seen = set()
        for x in todo:
            if len(seen) >= year_zip or x["task"] in seen:
                continue
            seen.add(x["task"])
            yy = approval_year_hwpx(x["path"])
            if yy:
                no_cache[x["task"]][0], no_cache[x["task"]][2] = yy, "결재일"
        for x in rows:
            y, n, ysrc = no_cache[x["task"]]
            x["year"], x["ysrc"] = y, ysrc
        rows.sort(key=_key)
    count = {}
    for x in rows:
        k = (x["rank"], x["kind"])
        count[k] = count.get(k, 0) + 1
        cap = LIST_CAP.get(x["rank"])
        x["listed"] = cap is None or count[k] <= cap
    shown = {}
    for x in rows:
        shown[x["kind"]] = shown.get(x["kind"], 0) + 1
        if marks and shown[x["kind"]] <= marks:
            x["marks"] = hwpx_marks(x["path"])
        if sha and x["listed"]:
            try:
                import proof as _pf
                x["sha"] = _pf.sha16(x["path"])
            except (OSError, ImportError):
                x["sha"] = None
    return {"me": me, "rows": rows, "registry": reg_src if reg_rows else None,
            "registry_why": None if reg_rows else reg_src, "upper": upper, "_reg_rows": reg_rows}


# ── 3.2 단계 — 같은 종류 결재본이 없으면 기관의 다른 결재본에서 서식을 빌린다(서식 입히기) ──────────────
TIER_MARK = {1: "①", 2: "②", 3: "③"}
TIER_NOTE = {1: "복제 — 같은 종류 결재본이 구성·분량·서식의 표본",
             2: "서식 입히기 — 같은 종류 결재본이 없다. 구성은 유형 표준 구성, 서식은 기관의 다른 결재본(서식 후보)",
             3: "서식 입히기 — 기관 결재본이 없다. 구성은 유형 표준 구성, 서식은 기본 골격 · `bring` 으로 결재본을 들이면 ①②"}
STYLE_CAP = 6                    # 2-후보.txt 에 올리는 서식 후보 — 종류마다
STYLE_FP = 3                     # 그 가운데 서식 지문(갈래 요약)을 재는 수 — 파일을 연다(느린 일)


def tiers(c, style=None):
    """{공문: 1|2|3, 붙임: 1|2|3} — 같은 종류 후보(1~5순위)가 있으면 ①, 없고 서식 후보가 있으면 ②, 둘 다 없으면 ③.

    0순위(상위 결재)는 종류가 달라 본보기가 아니다 — 변경 결재의 원 결재만 ① 로 센다(pick_models 와 같은 규칙).
    """
    chg = "변경" in (c.get("me") or {}).get("types", ())
    out = {}
    for kind in ("공문", "붙임"):
        same = [x for x in c["rows"] if x["kind"] == kind and not x.get("foreign")
                and (x["rank"] >= 1 or (x["rank"] == 0 and chg))]
        out[kind] = 1 if same else (2 if (style or {}).get(kind) else 3)
    return out


def style_candidates(task, root, c, cap=STYLE_CAP, fp=STYLE_FP):
    """②단계 서식 후보 {종류: [줄…]} — 같은 종류 후보가 없는 종류만. 기관의 **다른 종류** 기결재 문서에서
    같은 사업(라벨+차수) > 같은 라벨 > 다른 사업, 그 안에서 결재 연도·번호 큰 것부터.

    받은 양식·안내서·지침(이름)은 뺀다 — 우리 문서의 서식이 아니다. 본문을 표 틀에 담은 공고 꼴(서식 입히기에
    맞지 않음)은 지문을 재다 걸러진다. 줄 {kind, path, rel, task_rel, year, no, sha, fp}
    """
    root, task = os.path.abspath(root), os.path.abspath(task)
    t0 = tiers(c)
    need = [k for k in ("공문", "붙임") if t0[k] != 1]
    if not need:
        return {}
    me = c["me"]
    cfg = settings(root).get("차수", [])
    reg_rows = c.get("_reg_rows") or []
    got = {k: [] for k in need}
    for a_path, lab in walk_tasks(root, only_approvable=True):
        a_path = os.path.abspath(a_path)
        if lab.get("state") != "기결재" or a_path == task or _inside(task, a_path):
            continue
        a = task_identity(a_path, root, cfg)
        near = 0 if (me["label"] and a["label"] == me["label"] and a["chasu"] == me["chasu"]) else \
            1 if (me["label"] and a["label"] == me["label"]) else 2
        y, n, _ys = _approval_no(a_path, lab.get("title"), reg_rows)
        cd = count_docs(a_path)
        loose = [] if cd["공문"] else loose_docs(a_path)
        for kind in need:
            paths = [os.path.join(a_path, f) if kind == "공문" else os.path.join(a_path, ATTACH, f)
                     for f in sorted(cd[kind])] + [p for k, p in loose if k == kind]
            if kind == "붙임":
                paths = [p for p in paths if p.lower().endswith(".hwpx")
                         and not FORM_WORDS.search(os.path.basename(p)) and not _GUIDE_WORDS.search(os.path.basename(p))]
            for fpth in paths[:2]:
                got[kind].append({"kind": kind, "path": fpth, "near": near,
                                  "rel": os.path.relpath(fpth, root).replace(os.sep, "/"),
                                  "task_rel": os.path.relpath(a_path, root).replace(os.sep, "/"),
                                  "year": y, "no": n, "sha": None, "fp": None})
    out = {}
    for kind, xs in got.items():
        xs.sort(key=lambda x: (x["near"], 0 if x["year"] else 1, -(x["year"] or 0), -(x["no"] or 0), x["rel"]))
        keep, tried = [], 0
        for x in xs:
            if len(keep) >= cap:
                break
            if tried < fp + 3 and len([k for k in keep if k["fp"]]) < fp:
                tried += 1
                try:
                    import compose as _cmp
                    x["fp"] = _cmp.fingerprint(x["path"])
                except Exception:               # noqa: BLE001
                    x["fp"] = None
                if not x["fp"]:
                    continue                    # 못 읽거나 맞지 않는 꼴(공고 틀) — 서식원으로 올리지 않는다
            try:
                import proof as _pf
                x["sha"] = _pf.sha16(x["path"])
            except (OSError, ImportError):
                x["sha"] = None
            keep.append(x)
        if keep:
            out[kind] = keep
    return out


def skeleton_shas():
    """기본 골격 파일들의 지문(sha16) — ③단계 서식원으로 쓴다."""
    out = set()
    try:
        import proof as _pf
    except ImportError:
        return out
    for d in skeleton_dirs().values():
        for f in os.listdir(d):
            if f.lower().endswith(".hwpx"):
                try:
                    out.add(_pf.sha16(os.path.join(d, f)))
                except OSError:
                    pass
    return out


def skeleton_dirs():
    """기본 골격 {종류: 폴더} — 작업 루트 어디에도 후보가 없을 때만 (② §1-2)."""
    return {k: os.path.join(SKELETON, v) for k, v in (("공문", "gongmun"), ("붙임", "attach"))
            if os.path.isdir(os.path.join(SKELETON, v))}


def any_approved(root):
    """작업 루트에 `.hwpx` 가 있는 기결재 과업이 **하나라도** 있나 — 찾는 즉시 멈춘다 (setup 관문 · 100 ms).
    `공문 …` 이 아닌 이름도 센다 — 쓰던 폴더의 결재본은 `loose_docs` 가 이름으로 가른다."""
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not is_ref_dir(d) and d not in (baton.WORK, ATTACH)
                 and d not in SKIP_DIRS and not d.startswith(".")]
        lab = parse_label(os.path.basename(r))
        if lab and lab.get("state") == "기결재" and (any(
                f.startswith("공문 ") and f.lower().endswith(".hwpx") for f in fs) or loose_docs(r)):
            return True
    return False


_GUIDE_WORDS = re.compile(r"가이드|안내서|매뉴얼|메뉴얼|지침|공고문|요강|설명서|FAQ", re.I)


def _attach_tie(x):
    """같은 결재건 안 붙임끼리의 동점 가르기 — 과업 제목과 낱말이 많이 겹치는 것 앞 · 받은 안내·지침·양식은 뒤 (2.32.2).

    ★ 2.32.1 시험 — 결재건 하나에 우리 붙임과 받은 가이드라인이 함께 있으면 이름 차례로 가이드라인이 1순위였다.
    """
    if x.get("kind") != "붙임":
        return (0, 0, 0)                                   # 공문이 먼저 — 붙임끼리만 가른다
    base = os.path.splitext(os.path.basename(x["path"]))[0]
    title = (parse_label(os.path.basename(x.get("task") or "")) or {}).get("title") or ""
    words = [w for w in re.split(r"[\s·,()\[\]「」_\-]+", title) if len(w) >= 2]
    hit = sum(1 for w in words if w in base)
    return (1, 1 if (_GUIDE_WORDS.search(base) or x.get("form")) else 0, -hit)


def _mark_foreign_forms(root, rows):
    """「양식?」 붙임 가운데 서식 보관처 대장(`_대장.csv`)에 같은 지문이 있는 것 → 「타기관 양식」 (2.32.1).

    ★ 지문은 「양식?」 붙임만 뜬다 — 모든 붙임을 열면 pick 이 느려진다. 서식 보관처가 없으면 아무것도 안 한다.
    """
    flagged = [x for x in rows if x.get("form")]
    if not flagged:
        return
    try:
        import store as _store
        known = {}
        for st in _store.stores(root):
            if st["kind"] != "서식":
                continue
            for r in _store.read_ledger(st):
                if r.get("sha256"):
                    one, two = r.get("①") or "", (r.get("②") or "").split("/")
                    who = one.split("/")[0] if one else (two[-2] if len(two) > 1 else "")
                    known.setdefault(r["sha256"], "%s · %s" % (st["name"], who) if who else st["name"])
    except Exception:                       # 대장이 깨졌어도 pick 은 돈다
        return
    if not known:
        return
    for x in flagged:
        try:
            h = hashlib.sha256(open(long_path(x["path"]), "rb").read()).hexdigest()
        except OSError:
            continue
        if h in known:
            x["foreign"] = known[h]


def cand_line(x):
    """순위표 한 줄의 앞머리 — 연도·번호와 표시."""
    yn = "%s·%s" % (x["year"] or "연도?", x["no"] if x["no"] else "번호 없음")
    m = x.get("marks") or {}
    tags = []
    if m:
        tags.append("결재란有" if m.get("approved") else "초안")
    if x.get("foreign"):
        tags.append("타기관 양식")
    elif x.get("form"):
        tags.append("양식?")
    if m.get("autonum"):
        tags.append("자동번호")
    size = ("%3d %2d" % (m["para"], m["tbl"])) if m else "  -  -"
    return yn, " ".join(tags), size


def write_candidates(task, root, c, style=None):
    """`_작업/2-후보.txt` — 머리에 원고 rev, 끝에 올린 후보마다 `지문 {sha16} {순위} {경로}` (도면 9 §5-4).

    ★ 3.2 — 종류마다 단계(①복제 · ②③서식 입히기)를 적고, ② 이면 「서식 후보」와 `서식지문 {sha16} {경로}` 를 남긴다.
    """
    if style is None:
        style = style_candidates(task, root, c)
    tr = tiers(c, style)
    rv = baton.info(task, "1-원고.md").get("rev")
    me = c["me"]
    L = ["<!-- pick · %s · %s · 1-원고.md rev %s -->" % (baton.now(), os.path.relpath(task, root).replace(os.sep, "/"),
                                                         rv if rv else "없음"),
         "",
         "사업 %s %s · 유형 %s · 계열 「%s」" % (me["label"] or "?", me["chasu"], " · ".join(sorted(me["types"])), me["series"]),
         "결재 목록 %s" % (c["registry"] or "없음 — 연도는 결재란 결재일, 그것도 없으면 파일명 번호만 (%s)" % (c.get("registry_why") or "")),
         "단계 — 공문 %s단계 · 붙임 %s단계" % (TIER_MARK[tr["공문"]], TIER_MARK[tr["붙임"]]),
         ""]
    for kind in ("공문", "붙임"):
        L.append("── %s — %s단계 %s" % (kind, TIER_MARK[tr[kind]], TIER_NOTE[tr[kind]]))
        for x in [y for y in c["rows"] if y["kind"] == kind and y["listed"]]:
            yn, tags, _ = cand_line(x)
            L.append("%d순위  %-14s %-10s %s" % (x["rank"], yn, tags, x["rel"]))
        if tr[kind] == 2:
            L.append("서식 후보 — 겉모습(쪽·글꼴·단계마다의 문단 모양·장 머리·표 모양)만 빌린다. 글·구성·항목 기호는 원고에서:")
            for x in style.get(kind, []):
                L.append("서식  %-14s %s  [%s]" % ("%s·%s" % (x["year"] or "연도?", x["no"] or "번호 없음"),
                                                 x["rel"], x["fp"] or "지문 안 잼"))
        elif tr[kind] == 3:
            sk = skeleton_dirs().get(kind)
            L.append("서식원 — 기본 골격 `%s`" % (os.path.relpath(sk, root).replace(os.sep, "/") if sk else "없음"))
        L.append("")
    L.append("기준본은 0순위(있으면)·1순위를 쓴다. 다른 것을 쓰면 2-판단.md 「기준」 표의 그 행 사유 칸에 적는다 (게이트 ②).")
    L.append("")
    for x in c["rows"]:
        if x["listed"] and x["sha"]:
            L.append("지문 %s %d %s" % (x["sha"], x["rank"], x["rel"]))
    for kind in ("공문", "붙임"):
        for x in style.get(kind, []):
            if x.get("sha"):
                L.append("서식지문 %s %s %s" % (x["sha"], kind, x["rel"]))
    baton.ensure(task)
    p = os.path.join(task, baton.WORK, CANDS)
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    return p


_CAND_HEAD = re.compile(r"<!--\s*pick\s*·\s*(?P<at>[^·]+?)\s*·.*?1-원고\.md\s*rev\s*(?P<rev>\d+|없음)")
_CAND_FP = re.compile(r"^지문\s+([0-9a-f]{16})\s+(\d)\s+(.+?)\s*$", re.M)
_CAND_STYLE = re.compile(r"^서식지문\s+([0-9a-f]{16})\s+(공문|붙임)\s+(.+?)\s*$", re.M)
_CAND_TIER = re.compile(r"^단계\s*—\s*공문\s*([①②③])단계\s*·\s*붙임\s*([①②③])단계", re.M)


def parse_candidates(t):
    """2-후보.txt 본문 → {"at", "rev"(int|None), "items":[{sha, rank, rel}]} · 머리가 없으면 None."""
    if not t:
        return None
    m = _CAND_HEAD.search(t)
    if not m:
        return None
    rv = m.group("rev")
    tm = _CAND_TIER.search(t)
    inv = {v: k for k, v in TIER_MARK.items()}
    return {"at": m.group("at").strip(), "rev": int(rv) if rv.isdigit() else None,
            "items": [{"sha": a, "rank": int(b), "rel": c.strip()} for a, b, c in _CAND_FP.findall(t)],
            "style": [{"sha": a, "kind": b, "rel": c.strip()} for a, b, c in _CAND_STYLE.findall(t)],
            "tiers": {"공문": inv[tm.group(1)], "붙임": inv[tm.group(2)]} if tm else {}}


def _inside(root, path):
    try:
        return os.path.commonpath((os.path.abspath(root), os.path.abspath(path))) == os.path.abspath(root)
    except ValueError:
        return False


def add_project(root, name, day=None):
    """`_설정.md` §2 의 사업명 울타리에 이름 하나를 더한다(§9 한 줄) → 경로. 이미 있으면 그대로."""
    import datetime
    import practice
    p = settings_path(root)
    if not os.path.isfile(p) or name in settings(root)["사업명"]:
        return p
    raw = io.open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if raw.count("\r\n") > raw.count("\n") / 2 else "\n"
    text = raw.replace("\r\n", "\n")
    m = re.search(r"^##\s*2\.[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if not m:
        return p
    body = m.group(1)
    f = re.search(r"```[^\n]*\n(.*?)```", body, re.S)
    if f:
        cur = [x.strip() for x in f.group(1).strip().split("·") if x.strip()]
        body = body[:f.start(1)] + " · ".join(cur + [name]) + "\n" + body[f.end(1):]
    else:
        body = "\n```\n%s\n```\n" % name + body
    text = text[:m.start(1)] + body + text[m.end(1):]
    text = practice._log_change(text, "사업명 `%s` 더함" % name, "첫 과업에서 받음",
                                day or datetime.date.today().isoformat())
    with io.open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(text.replace("\n", nl))
    return p


def _project_for(root, business, project=None):
    """`_설정.md`의 사업 라벨만 돌려준다. 폴더명과 다르더라도 정본 어휘를 쓴다.

    §2 가 **비어 있을 때만** 처음 받은 사업명을 그대로 쓴다 — `prepare_task` 가 과업 폴더를 만든 뒤 §2 에 적는다.
    §2 에 하나라도 있으면 거기 없는 이름은 거절한다(오타 방지).
    """
    choices = settings(root)["사업명"]
    if project and not choices:
        if "·" in project:
            raise ValueError("사업명에 가운뎃점(·)을 넣지 않는다 — `_설정.md` §2 는 · 로 사업명을 가른다: %s" % project)
        return project
    if project:
        exact = [x for x in choices if _norm(x) == _norm(project)]
        if len(exact) == 1:
            return exact[0]
        raise ValueError("사업 라벨이 `_설정.md` §2에 없다: %s (가능: %s)" %
                         (project, " · ".join(choices) or "없음"))
    hits = [x for x in choices if _norm(x) in _norm(os.path.relpath(business, root))]
    if len(hits) == 1:
        return hits[0]
    raise ValueError("사업 라벨을 하나로 정할 수 없다 — `--project`로 `_설정.md` §2 어휘를 준다"
                     + (" (가능: %s)" % " · ".join(choices) if choices else " (`_설정.md` §2가 비었다)"))


def prepare_task(root, business, title, project=None, seq=None, apply=False):
    """예상 과업을 미리 라벨링한다.

    ★ 2.29 — 새 사업에 빈 레퍼런스 마스터 두 곳을 **더 만들지 않는다.** 기준본은 기결재 과업에서
      `pick` 순위로 찾는다(도면 9 §5). 빈 마스터는 「표본이 없다」는 경고만 낳았다.
    """
    root = os.path.abspath(root)
    business = os.path.abspath(os.path.expanduser(business) if os.path.isabs(business)
                               else os.path.join(root, business))
    if business == root or not _inside(root, business):
        raise ValueError("사업 폴더는 작업 루트 아래의 상대경로여야 한다")
    rel_business = os.path.relpath(business, root)
    if any(part in SKIP_DIRS or is_ref_dir(part) for part in rel_business.split(os.sep)):
        raise ValueError("세트·보관·레퍼런스 폴더 안에는 과업을 준비하지 않는다: %s" % rel_business)
    title = title.strip()
    if not title or any(x in title for x in ("[", "]", "/", "\\")):
        raise ValueError("과업명에는 대괄호나 경로 구분자를 넣지 않는다")
    project = _project_for(root, business, project)

    existing = []
    if os.path.isdir(business):
        for name in os.listdir(business):
            p = os.path.join(business, name)
            info = parse_label(name) if os.path.isdir(p) else None
            if info and info.get("seq"):
                existing.append((info["seq"], name, info))
    if seq is None:
        first = [int(x[0].split("-")[0]) for x in existing if x[0].split("-")[0].isdigit()]
        seq = str(max(first) + 1 if first else 1)
        _pad = [len(x[0]) for x in existing if x[0].isdigit() and x[0].startswith("0")]
        if _pad:                                   # `01_` `02_` 처럼 자리를 맞춰 쓰는 폴더면 같은 자릿수로
            seq = seq.zfill(max(_pad))
    else:
        seq = str(seq).strip()
        if not re.match(r"^\d+(?:-\d+)*$", seq):
            raise ValueError("순번은 `3` 또는 `3-1` 모양이어야 한다")
    occupied = [name for old, name, _ in existing if old == seq]
    # ★ 3.0 — 깊이 한도. 결재 건은 작업 폴더를 1로 세어 5단계까지(그 아래 `_작업/렌더` 가 7단계)
    _dp = depth_of(root, business) + 1
    if _dp > TASK_DEPTH_MAX:
        raise ValueError("깊이 한도를 넘는다 — 결재 건이 %d단계가 된다(한도 %d단계 · 작업 폴더가 1단계). "
                         "사업 폴더 아래 분류는 한 층만 둔다. 더 나눌 것은 폴더 이름에 적는다" % (_dp, TASK_DEPTH_MAX))
    label = "%s %s" % (project, LABELS.word("미결재"))
    name = LABELS.make(seq, title, project, "미결재")          # 3.0 — 이 폴더의 라벨 형식으로
    target = os.path.join(business, name)
    if occupied and name not in occupied:
        raise ValueError("순번 %s가 이미 쓰였다: %s" % (seq, " · ".join(occupied)))

    created = []
    if apply:
        # ★ 3.0 — 첫 과업을 만들기 전에 「문서 관행」 절을 기본값으로 세워 둔다(새 작업 폴더일 때만).
        #   절이 없는 채로 과업이 생기면 그 폴더는 「2.x 에서 쓰던 폴더」로 읽혀 옛 고정값이 걸린다.
        try:
            import practice as _pr
            _pr.ensure(root)
        except Exception:                                    # noqa: BLE001
            pass
        for p in (business, target, os.path.join(target, ATTACH), os.path.join(target, baton.WORK)):
            if not os.path.isdir(p):
                os.makedirs(p, exist_ok=True)
                created.append(p)
        if not settings(root)["사업명"]:                   # 첫 과업 — 받은 사업명을 §2 에
            add_project(root, project)
    return {"root": root, "business": business, "target": target, "name": name,
            "project": project, "seq": seq, "created": created, "exists": os.path.isdir(target)}


# ── 진도판 (⓪ §9) ──────────────────────────────────────────────────
def progress(root, only_open=False):
    rows = []
    for task, lab in walk_tasks(root):
        c = count_docs(task)
        have = baton.have(task)
        step = have[-1] if have else "착수 전"
        if not have and os.path.isdir(baton_archive(task, root)):
            step = "회수 ✔"                 # 흐름 완료 — 배턴은 세트 _보관/배턴/ 에
        st = baton.stale(task)
        rel = os.path.relpath(task, root)
        row = {
            "path": task,
            "rel": rel,
            "label": lab["label"],
            "project": lab["project"],
            "state": lab["state"],
            "source": lab["source"],
            "kind": lab["kind"],
            "seq": lab["seq"],
            "title": lab["title"],
            "step": step,
            "batons": have,
            "공문": len(c["공문"]),
            "공문_구형": len(c["공문_구형"]),
            "붙임": len(c["붙임"]),
            "pdf": len(c["pdf"]),
            "stale": st,
            "flags": [],
        }
        if lab["kind"] == "결재건" and lab["state"] == "미결재":
            if row["공문"] == 0 and row["공문_구형"] == 0:
                row["flags"].append("공문 없음")
            if not have and step != "회수 ✔":
                row["flags"].append("배턴 0/%d" % len(baton.ORDER))
        errs = [s for s in st if s["level"] == "error"]
        if errs:
            row["flags"].append("rev 어긋남 %d건" % len(errs))
        if lab["kind"] == "미상":
            row["flags"].append("재라벨링 대상 — 공문서 어휘 밖 라벨")
        if only_open and lab["state"] == "기결재":
            continue
        rows.append(row)
    return rows


def orphan_work(root):
    """라벨 폴더 밖에 있는 `_작업/` — 진도판이 못 보는 배턴 (⓪ §8)."""
    out = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not is_ref_dir(d) and d not in SKIP_DIRS and not d.startswith(".")]
        if os.path.basename(r) != baton.WORK:
            continue
        parent = os.path.dirname(r)
        if is_task_dir(parent):
            continue
        got = [f for f in os.listdir(r) if f in baton.ORDER]
        if got:
            out.append({"path": r, "rel": os.path.relpath(parent, root), "batons": got})
    return out


# ── 옛 레퍼런스 폴더 점검 — 2.29 은퇴 (`cli refcheck` 는 안내만 찍는다 · ⓪ §7-3) ───────
#   부르는 곳이 없다. 옛 폴더 처분(도면 9 Q9)을 정할 때 다시 쓸 수 있게 남겨 둔다.
def refcheck(root):
    out = {"master": [], "copies": [], "warn": [], "error": []}
    businesses = business_dirs(root)
    for business in businesses:
        present = [name for name in REF if os.path.isdir(os.path.join(business, name))]
        if not present:
            continue
        if len(present) != len(REF):
            missing = [name for name in REF if name not in present]
            out["error"].append("사업 마스터 짝 불완전: %s — %s 없음" %
                                (os.path.relpath(business, root), " · ".join(missing)))
        for name in present:
            d = os.path.join(business, name)
            fs = sorted(f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f)))
            tot = sum(os.path.getsize(os.path.join(d, f)) for f in fs)
            out["master"].append({"name": name, "business": os.path.relpath(business, root),
                                  "path": os.path.relpath(d, root), "n": len(fs),
                                  "mb": tot / 1048576.0, "files": fs})

    if not out["master"]:
        out["error"].append("사업 폴더 안의 레퍼런스 마스터가 없다")

    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in {"_보관", "_배포", "_to_delete"} and not d.startswith(".")]
        b = os.path.basename(r)
        if b in REF:
            parent = os.path.dirname(os.path.abspath(r))
            is_master = parent in businesses
            if is_master:
                ds[:] = []
                continue
            tot = sum(os.path.getsize(os.path.join(r, f)) for f in fs
                      if os.path.isfile(os.path.join(r, f)))
            out["copies"].append({"path": os.path.relpath(r, root), "n": len(fs),
                                  "mb": tot / 1048576.0})
            ds[:] = []
        if b in REF_OLD:
            out["warn"].append("옛 이름: %s — `붙임문서 레퍼런스/`로 통일" % os.path.relpath(r, root))
    if out["copies"]:
        mb = sum(x["mb"] for x in out["copies"])
        out["warn"].append(
            "사업 마스터 밖 비정본 레퍼런스 %d곳(%.0f MB) — 참조하지 않는다. "
            "정본 대조 뒤 삭제·회수" % (len(out["copies"]), mb))
    return out


# ── 게이트 — 「끝났다」의 판정 (개선안 §8-2) ────────────────────────
_CIRCLE = {"①": 1, "⑨": 9, "⑭": 14}


JANJAE_ALLOW_DIRS = ("붙임문서", "_작업", "사진", "산출물", "주관사 파일", "증빙")

# 사업 폴더 층에서 허용하는 기록 두 자리 — ⓪ §2-2 (2026-08-18 신설)
BIZ_NOTE_FILE = "00_안내.md"      # 현재 상태 안내. 사업 하나에 한 장, 갈아 쓴다
BIZ_LOG_DIR = "_기록"             # 날짜 박힌 사업 단위 기록. 한 층, `YYMMDD_제목.md`
_BIZ_LOG_NAME = re.compile(r"^\d{6}_.+\.md$")

# 서명·스캔·확정 결과를 증명하는 붙임. 편집 가능한 양식 원본은 예외일 수 있으므로
# 차단하지 않고 경고해 사람이 역할을 확인한다 (260822 실측).
EVIDENCE_HINTS = (
    "평가표", "동의서", "영수증", "통장", "신분증", "확인서", "서명부", "명단",
    "견적서", "세금계산서", "거래명세", "수료증", "납품서", "증빙",
)


_PRACTICE = {}


def practice(start):
    """이 작업 루트의 §10 편철 관행. 과업 경로만 주면 루트를 찾아 읽는다 (캐시)."""
    try:
        root = find_root(start)
    except Exception:
        return {}
    # ★ 그 경로를 **실제로 품은** 루트여야 한다. `find_root` 는 못 찾으면 연결된
    #   루트로 떨어지는데, 그러면 무관한 폴더가 남의 관행을 물고 온다 —
    #   실제로 자기 테스트의 임시 fixture 가 사용자 `_설정.md` 를 읽어 판정이 꺼졌다.
    if not root or not _inside(root, os.path.abspath(start)):
        return {}
    key = os.path.abspath(root)
    if key not in _PRACTICE:
        try:
            _PRACTICE[key] = settings(root).get("관행") or {}
        except Exception:
            _PRACTICE[key] = {}
    return _PRACTICE[key]


def _allowed(start, 항목):
    v = (practice(start).get(항목) or "").strip()
    return v.startswith(("허용", "인정", "예", "yes", "Y"))


def attachment_format_scan(task):
    """최종 `붙임문서/`의 역할·형식 충돌. 보고만 하고 자동 이동·삭제하지 않는다.

    작성형 붙임의 정본은 HWPX가 보통이고, 서명·스캔·평가 결과 같은 증빙형 붙임의
    최종 정본은 PDF다. 같은 논리 문서의 PDF/HWPX를 최종층에 함께 두지 않는다.
    """
    ad = os.path.join(task, ATTACH)
    if not os.path.isdir(ad):
        return []
    try:
        names = sorted(f for f in os.listdir(ad) if os.path.isfile(os.path.join(ad, f))
                       and not is_junk(f))
    except OSError:
        return []
    found = []
    by_stem = {}
    for name in names:
        stem, ext = os.path.splitext(name)
        by_stem.setdefault(_norm(stem), []).append((name, ext.lower()))
        if ext.lower() in (".hwp", ".hwpx") and any(word in stem for word in EVIDENCE_HINTS):
            found.append((os.path.join(ATTACH, name),
                          "증빙성 붙임의 편집 문서 — 최종 증빙은 PDF, HWPX/HWP는 `_작업/_구/`의 "
                          "편집원으로 둔다. 배포용 빈 양식이면 예외임을 확인"))
    # ★ 병존 허용은 **기관 관행**이다 — `_설정.md` §10 이 정한다 (2026-08-27).
    #   판정을 코드에서 지우지 않는다. 지우면 다른 기관에서 못 쓰고,
    #   매번 뜨는 목록은 아무도 안 보게 되어 정작 봐야 할 것이 묻힌다.
    dual_ok = _allowed(task, "붙임 PDF·HWPX 병존")
    for rows in by_stem.values():
        exts = {ext for _name, ext in rows}
        if dual_ok:
            continue
        if ".pdf" in exts and exts.intersection((".hwp", ".hwpx")):
            found.append((" ↔ ".join(name for name, _ext in rows),
                          "같은 논리 붙임의 PDF와 HWPX/HWP가 최종층에 함께 있다 — "
                          "증빙이면 PDF, 작성형 붙임이면 HWPX 한 정본만 남긴다"))
    return found


def janjae_scan(task):
    """과업(결재 건) 폴더의 부산물 — 최종 상태에 남으면 안 되는 것 (2026-08-17 4번 문제).

    보고만 한다 — 옮기고 지우는 것은 사람이 정한다 (「막지 않고 알린다」 _개선 #183).
    최종 상태 = 공문 파일 · 시행문 pdf · `붙임문서/` · 선택적 하위 폴더(⓪ §3-2) · 하위 결재 건.
    """
    found = []
    try:
        names = sorted(os.listdir(task))
    except OSError:
        return found
    for n in names:
        if is_junk(n):
            continue
        p = os.path.join(task, n)
        if os.path.isdir(p):
            if n in JANJAE_ALLOW_DIRS or parse_label(n) is not None:
                continue
            if is_ref_dir(n):
                found.append((n + "/", "과업 안 비정본 레퍼런스 — 소속 사업 폴더 마스터만 쓴다 (⓪ §7)"))
            elif n == "작업본":
                found.append((n + "/", "폐기된 이름 — 중간본은 `_작업/_구/` 가 맡는다 (⓪ §3-2)"))
            else:
                found.append((n + "/", "허용 밖 폴더 — 검토·메모·참고는 `_작업/` 으로 (⓪ §3-2)"))
        else:
            low = n.lower()
            if low.endswith(".tmp"):
                found.append((n, "원자적 쓰기 잔재 — 지운다"))
            elif n.startswith("시험") or n.startswith("테스트"):
                found.append((n, "시험 파일 — 최종 상태에 남기지 않는다"))
            elif n.startswith("공문 "):
                continue
            elif low.endswith(".pdf"):
                found.append((n, "과업 루트의 PDF인데 `공문 ` 이름이 아니다 — 시행 공문이면 이름을 "
                                 "바로잡고, 공문의 붙임이면 `붙임문서/` 로"))
            elif low.endswith(".hwpx"):
                found.append((n, "공문이 아닌 hwpx 가 루트에 — 붙임이면 `붙임문서/` 로 (⓪ §4)"))
            else:
                found.append((n, "허용 밖 낱개 파일 — `붙임문서/`·`증빙/`·`부수자료[…]` 중 제 자리로"))
    found.extend(attachment_format_scan(task))
    found.extend(old_dir_scan(task))
    return found


def old_dir_scan(task):
    """산출물 폴더 **안**에 `_구/` 가 있는가 — 옛본의 자리는 `_작업/_구/` 하나다.

    ★ 2026-08-27 신설. `janjae_scan` 은 `os.listdir(task)` 로 **과업 루트만** 봤다.
      그래서 `붙임문서/_구/`·`증빙[…]/01. ○○○/_구/` 처럼 **한 층 아래**
      생긴 옛본 폴더가 통째로 시야 밖이었다 — 실측 5곳.
      자리가 어긋나면 두 가지가 깨진다:
        ① 산출물 폴더가 정본만 담는다는 규약(⓪ §7-2·§14)이 깨진다.
        ② `_작업/` 이 회수될 때 함께 딸려가지 못해 **영영 남는다** — 사용자가
           "스킬 쓰고 나면 왜 자꾸 구 폴더가 남느냐"고 물은 그 현상(⓪ §3-1-⑥ 주석).
      옮길 때는 과업 루트 기준 상대경로를 `_작업/_구/` 아래 그대로 재현한다 —
      어느 산출물의 옛본인지가 자리로 남는다.
    """
    found = []
    for dp, dns, _fs in os.walk(task):
        if baton.WORK in dp.split(os.sep):
            dns[:] = []                       # `_작업/` 안은 정상 — 더 들어가지 않는다
            continue
        for d in list(dns):
            if d != "_구":
                continue
            sub = os.path.relpath(dp, task)
            found.append((os.path.join(sub, d) + "/" if sub != "." else d + "/",
                          "옛본이 산출물 폴더 안에 — `_작업/_구/%s` 로 옮긴다. 여기 두면 "
                          "회수 때 딸려가지 못해 영영 남는다 (⓪ §14)"
                          % (sub if sub != "." else "")))
    return found


def _task_files(task):
    """과업 폴더의 산출물 목록 — `_작업/` 은 뺀다. `{상대경로: 크기}`."""
    out = {}
    for dp, dns, fs in os.walk(task):
        dns[:] = [d for d in dns if d != baton.WORK]
        for f in fs:
            if is_junk(f):
                continue
            fp = os.path.join(dp, f)
            try:
                out[os.path.relpath(fp, task)] = os.path.getsize(fp)
            except OSError:
                pass
    return out


def _md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


# 공문 파일명 끝의 결재번호 — `approve` ② 가 붙인 꼬리 (⓪ §3-1).
# ★ 2.29 — 한두 자리도 받는다. 번호는 해마다 1부터 다시 매겨(2026-11-19 사용자 확인) 1월 문서는
#   「공문 … 40.hwpx」처럼 짧다. 3~5자리만 보던 때는 1월 결재를 `approve` 가 거부했고 `approvals` 는
#   「번호 없음」으로 잡았다(2026-11-20 합성 시험). `approve`·`approvals`·`doc_nums` 가 이 하나를 쓴다.
# ★ 2.30.2 — 부서장별 발송본처럼 번호가 마지막 괄호 안 「기관-번호」로 붙은 이름도 받는다
#   (「공문 …(○○부서장 발송본, ○○실-3211).hwp」 · 2.30.1 실폴더 approvals 4건). 하이픈 바로 앞이 한글일 때만 —
#   「(1-2).hwpx」 같은 회차 표기를 번호로 읽지 않게.
DOCNO_TAIL = re.compile(r"(?:\s(\d{1,5})|[(（][^()（）]*[가-힣][-–](\d{1,5})\s*[)）])\.(?:hwpx?|pdf)$", re.I)


def docno_of(name):
    """파일명 끝의 결재번호(int) — 없으면 None. `DOCNO_TAIL` 의 두 꼴을 함께 본다."""
    m = DOCNO_TAIL.search(name or "")
    if not m:
        return None
    return int(m.group(1) or m.group(2))


def doc_nums(task):
    """과업 폴더 공문 파일명 끝의 결재번호 집합 — 이 폴더가 **어느 결재 건인가**의 신분증."""
    out = set()
    try:
        names = os.listdir(task)
    except OSError:
        return out
    for f in names:
        if not f.startswith("공문 "):
            continue
        n_ = docno_of(f)
        if n_ is not None:
            out.add(n_)
    return out


def pair_scan(root, deep=False, reg=None):
    """★ 한 자리에 과업 폴더가 둘 — 순번이 겹친 곳 (2026-08-19 실측 34곳).

    ⓪ §3-1 은 「새 폴더를 만들어 복사하지 않는다, 있는 폴더의 이름을 바꾼다」고 못박는다.
    그런데 **지우기가 막힌 폴더에서 「복사 → 원본 삭제」로 개명하면 삭제만 실패해
    두 벌이 남는다.** 2026-08-19 에 결재 제목으로 재라벨하다 34곳이 이렇게 갈라졌다.

    ★ 판정을 두 단계로 한다 — 첫 시안이 이 둘을 다 틀렸다 (2026-08-19 자체 검토):

      ① **같은 결재 건인가** — 공문 파일명의 결재번호로 가른다.
         번호가 다르면 순번만 겹친 **서로 다른 문서**다. 첫 시안은 파일 포함 관계만 보고
         「제3회 1. 운영 지출 계획(안)」(4파일)과 「1. 참가 계획(안)」(2파일)을 중복으로
         오판했다 — 붙임을 공유하면 부분집합이 성립해 버린다
      ② **어느 이름이 옳은가** — 코드는 모른다. **결재 목록(`registry`)이 안다.**
         첫 시안은 순회 순서대로 아무거나 `keep` 으로 골라 「행사 참가 결과보고」(정본)를
         지움 후보로 냈다. 이제 결재 제목에 맞는 쪽을 남긴다

    반환 `[{biz, seq, folders, verdict, keep, drop, nums}]`

      verdict "포함"      같은 결재 건 · 한쪽이 다른 쪽을 전부 갖고 있다 → `drop` 은 무손실
              "빈폴더"    한쪽이 비어 있다
              "다른 건"   결재번호가 달라 애초에 다른 문서다 — 순번 재부여가 필요할 수 있다
              "다름"      같은 건인데 양쪽에만 있는 파일이 있다 → 사람이 본다

    `keep` 이 `None` 이면 **어느 이름이 옳은지 코드가 못 정했다**는 뜻이다 (결재 목록에 없거나
    둘 다 안 맞는다). 그때는 지우자고 하지 않는다.

    `deep=False` 는 이름·크기로만 본다(빠름 — `tidy` 가 매번 부른다). `deep=True` 는 md5 까지.
    """
    found = []
    if reg is None:
        try:
            import registry
            reg = registry.load(root)
        except Exception:
            reg = {}
    try:
        tops = sorted(os.listdir(root))
    except OSError:
        return found
    for biz in tops:
        p = os.path.join(root, biz)
        if (not os.path.isdir(p)) or biz.startswith((".", "_")) or is_ref_dir(biz) \
                or biz in SKIP_DIRS or os.path.abspath(p) == os.path.abspath(set_dir(root)) \
                or store_kind(biz, root):                               # 보관처 (2.32)
            continue
        groups = {}
        try:
            names = sorted(os.listdir(p))
        except OSError:
            continue
        for t in names:
            lab = parse_label(t)
            if lab and lab.get("seq") and os.path.isdir(os.path.join(p, t)):
                groups.setdefault(lab["seq"], []).append((t, lab))
        for seq in sorted(groups):
            v = groups[seq]
            if len(v) < 2:
                continue
            sigs = {t: _task_files(os.path.join(p, t)) for t, _ in v}
            nums = {t: doc_nums(os.path.join(p, t)) for t, _ in v}
            folders = [{"name": t, "state": lab.get("state") or lab.get("source") or "",
                        "files": len(sigs[t]), "nums": sorted(nums[t])} for t, lab in v]
            rec = {"biz": biz, "seq": seq, "folders": folders, "deep": deep,
                   "verdict": "다름", "keep": None, "drop": None,
                   "nums": sorted(set().union(*nums.values())) if nums else []}
            # ① 같은 결재 건인가 — **확실할 때만** 같다고 한다
            #    양쪽에 번호가 있고 같다 → 같은 건
            #    양쪽에 번호가 없다   → 공문 파일명이 같으면 같은 건 (미결재 회차물)
            #    한쪽만 번호가 있다   → 모른다. 「제3회 1. 운영 지출 계획(안)(1542)」과
            #                          「1. 참가 계획(안)(번호 없음)」을 첫 시안이 중복으로
            #                          오판했다 — 붙임을 공유하면 부분집합이 성립해 버린다
            have = [nums[t] for t, _ in v]
            docs = {t: sorted(f for f in os.listdir(os.path.join(p, t))
                              if f.startswith("공문 ")) for t, _ in v}
            if all(have):
                same_case = all(x == have[0] for x in have)
            elif not any(have):
                same_case = all(docs[t] == docs[v[0][0]] for t, _ in v) and bool(docs[v[0][0]])
            else:
                same_case = False
            if not same_case:
                rec["verdict"] = "다른 건" if all(have) else "확인 필요"
                found.append(rec)
                continue
            empties = [t for t, _ in v if not sigs[t]]
            if empties:
                rec["verdict"] = "빈폴더"
                rec["drop"] = empties[0]
                rec["keep"] = next((t for t, _ in v if sigs[t]), None)
                found.append(rec)
                continue
            pair = None
            for a, _ in v:
                for b, _ in v:
                    if a == b or not set(sigs[b]) <= set(sigs[a]):
                        continue
                    if any(sigs[a][k] != sigs[b][k] for k in sigs[b]):
                        continue
                    if deep and any(_md5(os.path.join(p, a, k)) != _md5(os.path.join(p, b, k))
                                    for k in sigs[b]):
                        continue
                    pair = (a, b)
                    break
                if pair:
                    break
            if not pair:
                found.append(rec)
                continue
            rec["verdict"] = "포함"
            # ② 어느 이름이 옳은가 — 결재 목록 제목이 정한다
            good = [(len(_tnorm(parse_label(t).get("title") or "")), t)
                    for t, _ in v if _title_ok(t, nums[t], reg)]
            good.sort(reverse=True)
            if good and (len(good) == 1 or good[0][0] > good[1][0]):
                rec["keep"] = good[0][1]
                rec["drop"] = next(t for t, _ in v if t != rec["keep"])
            found.append(rec)
    return found


def _tnorm(x):
    """제목 대조용 정규화 — 공백·따옴표·가운뎃점을 지운다. `None` 도 받는다.

    ★ 기존 `_norm`(§검색 질의용)과 **다른 함수**다. 처음에 같은 이름으로 만들었다가
      뒤에 정의된 기존 `_norm` 이 이겨서 터졌다 — 모듈 하나에 같은 이름을 두 번 두지 않는다.
    """
    return re.sub(r"[\s「」‘’'\"·]+", "", x or "")


def _title_ok(folder, nums, reg):
    """폴더 문서명이 결재 제목의 **꼬리**와 맞는가.

    폴더 문서명은 「사업명·연도를 뺀 실질 제목」(⓪ §3)이니 결재 제목의 끝에 붙는다.
    ★ 부분 문자열이 아니라 **꼬리(endswith)** 로 본다 — 「행사 참가 결과보고」와
      「참가 결과보고」가 둘 다 부분 문자열이라 첫 시안이 못 갈랐다. 꼬리로 봐도 둘 다
      걸리므로, 부르는 쪽에서 **더 긴 쪽**을 고른다.
    """
    lab = parse_label(folder)
    if not lab or not nums:
        return False
    name = _tnorm(lab.get("title"))
    if not name:
        return False
    return any(_tnorm((reg.get(n) or {}).get("제목")).endswith(name) for n in nums)


def _biz_log_scan(bizdir, biz):
    """`_기록/` 안 — 한 층이고 `YYMMDD_제목.md` 만이다 (⓪ §2-2).

    자리를 열어 준 대신 잡동사니 서랍이 되는 것을 막는다.
    """
    out = []
    d = os.path.join(bizdir, BIZ_LOG_DIR)
    try:
        items = sorted(os.listdir(d))
    except OSError:
        return out
    for e in items:
        if is_junk(e):
            continue
        where = "%s/%s" % (BIZ_LOG_DIR, e)
        if os.path.isdir(os.path.join(d, e)):
            out.append((biz, where + "/", "`_기록/` 은 한 층이다 — 하위 폴더를 만들지 않는다 (⓪ §2-2)"))
        elif not _BIZ_LOG_NAME.match(e):
            out.append((biz, where, "이름은 `YYMMDD_제목.md` 다 — 자료면 `부수자료[…]` 로 (⓪ §2-2)"))
    return out


def janjae_biz(root):
    """사업 폴더 층의 자리 이탈 — 허용 목록은 ⓪ §2-1.

    레퍼런스 2종 · 결재 건 폴더 · `제작자료[…]/`·`수신자료[…]/` 등 보관함 · `00_안내.md` · `_기록/` — 끝이다.
    보고만 한다. 사용자가 직접 만든 폴더일 수 있어 지우자고 하지 않는다 —
    어디로 갈 자리인지만 함께 적는다 (2026-08-17 4번 문제 · 2026-08-18 §2-2 신설).
    """
    found = []
    try:
        tops = sorted(os.listdir(root))
    except OSError:
        return found
    for biz in tops:
        p = os.path.join(root, biz)
        if (not os.path.isdir(p)) or biz.startswith((".", "_")) or is_ref_dir(biz) \
                or biz in SKIP_DIRS or os.path.abspath(p) == os.path.abspath(set_dir(root)) \
                or store_kind(biz, root):                               # 보관처 (2.32)
            continue
        try:
            entries = sorted(os.listdir(p))
        except OSError:
            continue
        dirs = [e for e in entries if os.path.isdir(os.path.join(p, e))]
        if not (any(parse_label(e) for e in dirs) or any(is_ref_dir(e) for e in dirs)):
            continue                      # 공문서 트리가 아니다 — 오탐 방지 (⓪ §7-3)
        for e in entries:
            if is_junk(e) or e == "_레퍼런스 불필요.md":
                continue
            if os.path.isdir(os.path.join(p, e)):
                if is_ref_dir(e):
                    continue
                _lb = parse_label(e)
                if _lb is not None:
                    _bad = nondoc_title_violation(_lb)
                    if _bad:
                        found.append((biz, e + "/", _bad))
                    continue
                if e == BIZ_LOG_DIR:
                    found.extend(_biz_log_scan(p, biz))
                    continue
                found.append((biz, e + "/", "라벨 없는 폴더 — 결재 건이면 `N. 문서명[사업 상태]`, "
                                            "사업 기록이면 `_기록/`, 자료면 `제작자료[…]`·`수신자료[…]` 안으로 (⓪ §2-2)"))
            else:
                if e == BIZ_NOTE_FILE:
                    continue
                found.append((biz, e, "사업 층 낱개 파일 — 과업 것이면 그 과업 `_작업/`, "
                                      "사업 것이면 `_기록/YYMMDD_제목.md`, 자료면 `제작자료[…]`·`수신자료[…]` 로 (⓪ §2-2)"))
    return found


_SUBMIT_NAME = re.compile(r"^(?P<due>\d{6}|미정)까지_(?P<title>.+)$")
_SUBMIT_DONE = re.compile(r"^(?P<sent>\d{6})제출_(?P<title>.+)$")


def _dday(due, today=None):
    """`YYMMDD` → 남은 날. `미정` 이면 None."""
    if due == "미정":
        return None
    try:
        d = datetime.date(2000 + int(due[:2]), int(due[2:4]), int(due[4:6]))
    except ValueError:
        return None
    return (d - (today or datetime.date.today())).days


def submits(root, include_done=False):
    """`제출[{수신처}]/` 를 훑어 제출 대기·완료를 모은다 — ⓪ §2-3.

    결재를 거치지 않고 외부에 내는 것들이다. 결재 건이 아니라 `미결재/기결재` 가 없고,
    부수자료에 넣으면 마감이 사라져 급할 때 못 찾는다 — 그래서 자리를 따로 준다.
    **별도 대장을 만들지 않는다** (⓪ §6-4 와 같은 원칙). 파일명이 곧 상태다:
      대기 `{마감YYMMDD|미정}까지_{제출물명}.ext`  ·  완료 `_완료/{제출YYMMDD}제출_{…}.ext`
    """
    rows = []
    try:
        tops = sorted(os.listdir(root))
    except OSError:
        return rows
    for biz in tops:
        p = os.path.join(root, biz)
        if (not os.path.isdir(p)) or biz.startswith((".", "_")) or biz in SKIP_DIRS or store_kind(biz, root):
            continue
        try:
            entries = sorted(os.listdir(p))
        except OSError:
            continue
        # ★ 2026-11-08 — 결재 건 **안**의 `제출[…]/` 도 본다. 결재 건에서 함께 만든 제출본(과업지시서를
        #   구매 부서로 내는 것)은 그 결재 건 안에 두는데, 사업 폴더 바로 아래만 훑어 마감이 안 보였다.
        boxes = []
        for e in entries:
            lb = parse_label(e)
            if lb and (lb.get("title") or "").strip() == SUBMIT_TITLE:
                boxes.append((e, lb, os.path.join(p, e), None))
            elif os.path.isdir(os.path.join(p, e)) and not e.startswith((".", "_")) and lb and lb.get("seq"):
                try:
                    subs = sorted(os.listdir(os.path.join(p, e)))
                except OSError:
                    subs = []
                for s2 in subs:
                    lb2 = parse_label(s2)
                    if lb2 and (lb2.get("title") or "").strip() == SUBMIT_TITLE and os.path.isdir(os.path.join(p, e, s2)):
                        boxes.append((s2, lb2, os.path.join(p, e, s2), e))
        for e, lb, box, task_dir in boxes:
            to = lb.get("project") or lb.get("label") or ""
            try:
                names = sorted(os.listdir(box))
            except OSError:
                continue
            for n in names:
                fp = os.path.join(box, n)
                if os.path.isdir(fp):
                    continue
                if is_junk(n) or n == BIZ_NOTE_FILE:
                    continue
                m = _SUBMIT_NAME.match(n)
                if m:
                    rows.append({"biz": biz, "to": to, "task": task_dir, "due": m.group("due"),
                                 "dday": _dday(m.group("due")), "title": m.group("title"),
                                 "done": False, "path": fp, "raw": n})
                else:
                    rows.append({"biz": biz, "to": to, "task": task_dir, "due": "?", "dday": None,
                                 "title": n, "done": False, "path": fp, "raw": n,
                                 "note": "이름이 `{마감YYMMDD|미정}까지_{제출물명}` 이 아니다 (⓪ §2-3)"})
            done_box = os.path.join(box, SUBMIT_DONE_DIR)
            if include_done and os.path.isdir(done_box):
                for n in sorted(os.listdir(done_box)):
                    fp = os.path.join(done_box, n)
                    if os.path.isdir(fp):
                        continue
                    m = _SUBMIT_DONE.match(n)
                    rows.append({"biz": biz, "to": to, "task": task_dir,
                                 "due": m.group("sent") if m else "?",
                                 "dday": None, "title": m.group("title") if m else n,
                                 "done": True, "path": fp, "raw": n})
    rows.sort(key=lambda r: (r["done"], r["due"] == "미정", r["due"] == "?", r["due"]))
    return rows


def archive_scan(root):
    """`_보관/배턴/` 의 자리 이탈 — 회수한 자리도 규약을 지킨다 (2026-08-18 신설).

    회수 자리는 `_보관/배턴/{사업}/{과업}/_작업/` 한 꼴뿐이다. 셋을 짚는다 —
    ① 라벨 아닌 항목  ② 상태만 다른 두 벌(§3-1 전환 때 회수본을 안 고친 흔적)
    ③ 폐기된 이름 `작업본/`
    보고만 한다 (「막지 않고 알린다」 _개선 #183).
    """
    found = []
    base = os.path.join(set_dir(root), "_보관", "배턴")
    if not os.path.isdir(base):
        return found
    try:
        bizs = sorted(os.listdir(base))
    except OSError:
        return found
    for biz in bizs:
        p = os.path.join(base, biz)
        if biz.startswith(".") or not os.path.isdir(p):
            continue
        seen = {}
        try:
            items = sorted(os.listdir(p))
        except OSError:
            continue
        for t in items:
            if is_junk(t):
                continue
            tp = os.path.join(p, t)
            if (not os.path.isdir(tp)) or parse_label(t) is None:
                found.append((biz, t, "회수 자리는 `{과업}/_작업/` 뿐 — 사업 단위 기록은 "
                                      "사업 폴더 `_기록/` 으로 (⓪ §2-2)"))
                continue
            seen.setdefault(t.rsplit("[", 1)[0].strip(), []).append(t)
            try:
                inner = [x for x in os.listdir(tp) if not is_junk(x)]
            except OSError:
                inner = []
            if not inner:
                found.append((biz, t + "/", "빈 껍데기 — `reopen` 이 배턴만 꺼내고 남긴 자리다. 지워도 된다"))
            elif os.path.isdir(os.path.join(tp, "_작업")) \
                    and os.path.isdir(os.path.join(root, biz, t, "_작업")):
                # ★ 회수본에 `_작업/` 이 실제로 있을 때만 「두 벌」이다 —
                #   첫 시안은 껍데기까지 세어 5곳 중 3곳이 오탐이었다 (2026-08-18)
                found.append((biz, t, "배턴이 두 벌 — 회수본과 과업 폴더에 `_작업/` 이 둘 다 있다. "
                                      "회수는 **옮기기**지 복사가 아니다 — 새 쪽을 남기고 하나로 (⓪ §8-2)"))
            if os.path.isdir(os.path.join(tp, "작업본")):
                found.append((biz, t + "/작업본/",
                              "폐기된 이름 — 중간본은 `_작업/_구/` 가 맡는다 (⓪ §3-2)"))
        for k in sorted(seen):
            if len(seen[k]) > 1:
                found.append((biz, " | ".join(seen[k]),
                              "상태만 다른 두 벌 — §3-1 전환 때 회수본 이름도 함께 바꾼다"))
    return found


def _txt(task, name):
    p = baton.path(task, name)
    return baton.read_text(p) if os.path.isfile(p) else None


# ── 읽는 사람 · 독자 확인 (도면 9 §6 · 2.30) ─────────────────────────────────
#   ⑤ 대조는 원고 ↔ 산출물이 같은지만 본다 — 원고에 목적 문장이 없으면 둘 다 없어서 통과한다.
#   그래서 원고 머리에 「누가 읽고 무엇을 알아야 하는가」를 답안지로 먼저 적고(게이트 ①),
#   원고를 모르는 독자가 쪽 이미지만 보고 답을 쓰고(게이트 ⑦), 메인이 둘을 맞댄다.
READER = "7-독자.md"                    # 작업 파일 — 배턴(ORDER)이 아니다. 대시보드 단계 판정을 안 바꾼다 (도면 9 Q5)
READER_KEYS = ("무엇을", "왜", "언제", "얼마로", "누가")
WHO_KEYS = ("읽는 사람",) + READER_KEYS
NA = "해당 없음"
NOT_FOUND = "찾지 못함"
_PLACEHOLDER = re.compile(r"^\s*([\{\(（<\[].*[\}\)）>\]]|…|\.\.\.|-|—)?\s*$")


def section_kv(t, head):
    """`## {head}` 절의 `키: 값` 줄 → {키: 값}. 절이 없으면 None. 값의 자리표({…}·(…)·…)는 빈 값이다."""
    m = re.search(r"^##\s*%s(?![가-힣])[^\n]*$(.*?)(?=^##\s|\Z)" % re.escape(head), t or "", re.S | re.M)
    if not m:
        return None
    out = {}
    for ln in m.group(1).splitlines():
        mm = re.match(r"^\s*[-*]?\s*\**([가-힣 ]{1,8}?)\**\s*[:：]\s*(.*?)\s*$", ln)
        if not mm:
            continue
        k, v = mm.group(1).strip(), mm.group(2).strip()
        if k in out:
            continue
        out[k] = "" if _PLACEHOLDER.match(v) else v
    return out


def judge_who(t):
    """원고 「읽는 사람」 절 → (값 사전|None, 빈 칸 목록). 「해당 없음」은 값이다 (도면 9 §6-1)."""
    kv = section_kv(t, "읽는 사람")
    if kv is None:
        return None, list(WHO_KEYS)
    return kv, [k for k in WHO_KEYS if not kv.get(k)]


def gate_1_원고(task):
    t = _txt(task, "1-원고.md")
    if t is None:
        return False, ["`1-원고.md` 없음"], []
    bad, warn = [], []
    if "산출물 매핑" not in t:
        bad.append("산출물 매핑표 없음 — ① §7 필수. 붙임 줄이 틀어진다")
    if "빈칸" not in t:
        warn.append("「빈칸」 절 없음 — 기다리는 결재번호가 있으면 적는다 (① §5-2)")
    if "확인 필요" not in t and "확인필요" not in t:
        warn.append("「확인 필요」 절 없음")
    # ★ 내용 조사 (2026-11-08) — 조사했으면 출처와 원고 반영이 남아야 하고,
    #   새 계획(안)인데 판단 자체가 없으면 알린다(옛 과업을 막지 않으려 경고로 둔다).
    b2, w2, decided = judge_조사(t, _txt(task, RESEARCH))
    bad += b2
    warn += w2
    # ★ 원고 확인 (2026-11-08) — 원고를 사용자에게 보이고 진행 말을 받은 기록. 모델이 건너뛰기 가장 쉬운 단계다
    import proof
    st, rec = proof.confirm_state(task)
    if st == "없음":
        bad.append("원고를 사용자에게 확인받은 기록이 없다 — 원고를 보이고 사용자 말을 받아 "
                   "`confirm <과업> \"<사용자 말 그대로>\"` (① §7)")
    elif st == "확인 뒤 바뀜":
        warn.append("확인(%s) 뒤에 원고가 바뀌었다 — 바뀐 곳을 사용자에게 보였으면 `confirm` 한 줄" % rec.get("at", ""))
    if not decided:
        h = research_hint(task)
        if h["need"] == "권장":
            warn.append("새 계획(안)인데 내용 조사 판단이 원고에 없다 — 했으면 `research`, 안 하면 "
                        "「조사: 생략 — 사유」 한 줄 (① §0-1)")
    # ★ 「읽는 사람」 절 (2.30 · 도면 9 §6-1) — 독자 확인의 답안지. 시행일 전 원고는 ⚠ 로만
    kv, empty = judge_who(t)
    B = bad if _since(task, "1-원고.md", "2.30") else warn
    if kv is None:
        B.append("「읽는 사람」 절이 없다 — 읽는 사람·무엇을·왜·언제·얼마로·누가 여섯 줄. 없는 것은 「해당 없음」 (① §0-2)")
    elif empty:
        B.append("「읽는 사람」 절에 빈 줄 — %s. 지어내지 말고 없는 것은 「해당 없음」이라 쓴다 (① §0-2)" % " · ".join(empty))
    # ★ 기준본 읽기 · 구성 대조 (3.1) — 원고를 쓰기 전에 기준본의 구성·분량·쓰는 방식을 읽었나.
    #   서식만 닮고 구성·분량은 제 식으로 짓던 것을 막는다(현장 사용 보고). 시행일 전 원고는 ⚠ 로만
    b3, w3 = judge_구성(task, t)
    (bad if _since(task, "1-원고.md", "3.1") else warn).extend(b3)
    warn += w3
    # ★ 3.2 공문 요지 점검 — 막지 않고 판단 거리를 알린다
    warn += judge_간결(task, t)[1]
    return (not bad), bad, warn


STUDY = "1-기준본.md"                                  # `study` 가 남기는 작업 파일 — 배턴이 아니다


def verify_a_state(task):
    """⑤ⓐ 원고 검사를 **지금 원고**로 돌렸나 → "됨" · "옛 원고" · "없음" (3.1 · 실제 세션 시험에서 건너뛴 단계).

    `verify` 가 남기는 `5-대조.md` 는 머리에 앞 단계(`1-원고.md` rev)를 적는다. 그 rev 가 지금 원고와 같고,
    원고가 그 뒤에 고쳐지지 않았으면 「됨」이다.
    """
    p5 = baton.path(task, "5-대조.md")
    pw = baton.path(task, "1-원고.md")
    if not os.path.isfile(p5):
        return "없음"
    dep = (baton.info(task, "5-대조.md").get("deps") or {}).get("1-원고.md")
    cur = baton.info(task, "1-원고.md").get("rev")
    if dep is None or cur is None or dep != cur:
        return "옛 원고"
    if os.path.isfile(pw) and os.path.getmtime(pw) > os.path.getmtime(p5) + 1:
        return "옛 원고"
    return "됨"


def judge_구성(task, t=None):
    """원고의 「기준본에서 읽은 것」·「구성 대조」 → (막을 것, 경고). 시행일 판정은 부르는 쪽이 한다 (3.1)."""
    import study as _st
    if t is None:
        t = _txt(task, "1-원고.md")
    if t is None:
        return [], []
    sm = _txt(task, STUDY)
    bad, warn = _st.judge(t, sm)
    if sm is not None:
        warn += _st.size_warn(t, sm)
    return bad, warn


def judge_간결(task, t=None):
    """원고 공문 절의 요지 점검 → ([], 알릴 것) (3.2). **막지 않는다** — 기계식으로 줄이면 결재자에게 필요한 내용이
    빠질 수 있다(사용자 지적). 판단할 자리·빠진 요지·예산표 없음·판단 기록을 알리고, 사용자가 원고와 함께 본다."""
    import study as _st
    if t is None:
        t = _txt(task, "1-원고.md")
    if t is None:
        return [], []
    return [], _st.gongmun_brief(t)[1]


# ── ① 내용 조사 (2026-11-08 신설) ──────────────────────────────────────
#   서식 레퍼런스는 사업 폴더의 마스터(②)가 정본이다 — 이 단계는 **내용**만 다룬다.
#   새 결재건의 계획(안)처럼 설계가 필요한 문서에서, 필요할 때만 웹으로 조사해 인사이트를 원고에 반영한다.
#   `1-조사.md` 는 배턴이 아니라 작업 파일이다 — baton.ORDER 에 넣으면 대시보드의 단계 판정이 바뀐다(⓪ §16-7).
RESEARCH = "1-조사.md"
_RS_PLAN = re.compile(r"(계획|운영|추진|행사|프로그램|개최|모집|설계|방안|전략|구성|운영안|기획)")
_RS_SKIP = re.compile(r"(결과\s*보고|변경|지급|정산|제출|요청|협조|안내|통보|회신|알림|위촉|해촉|계약|구매|"
                      r"출장|복명|재협약|명단|수당|확인서|증빙)")
_RS_LINE = re.compile(r"^[\s>*-]*\**조사\**\s*[:：]\s*(함|생략|안\s*함|불필요)(.*)$", re.M)


def research_hint(task):
    """내용 조사가 필요한가 — {"need": 권장|생략 가능|판단|이미 함, "why": 근거 한 줄}.

    코드가 읽은 값만으로 판정한다 — 폴더에 문서가 이미 있나, 과업 이름이 무슨 종류인가.
    최종 판단은 ①이 한다(사용자가 「조사해서」라고 하면 무조건, 자료를 다 줬으면 생략).
    """
    if os.path.isfile(baton.path(task, RESEARCH)):
        return {"need": "이미 함", "why": "`_작업/%s` 이 있다" % RESEARCH}
    c = count_docs(task)
    if c["공문"] or c["공문_구형"] or c["붙임"]:
        return {"need": "생략 가능", "why": "결재건 폴더에 문서가 이미 있다(공문 %d · 붙임 %d) — 고치는 일이면 조사하지 않는다"
                % (len(c["공문"]) + len(c["공문_구형"]), len(c["붙임"]))}
    lab = parse_label(os.path.basename(os.path.abspath(task))) or {}
    title = lab.get("title") or os.path.basename(task)
    m = _RS_SKIP.search(title)
    if m:
        return {"need": "생략 가능", "why": "「%s」 — %s 류는 서식·사실 반복형이다" % (title, m.group(1))}
    m = _RS_PLAN.search(title)
    if m:
        return {"need": "권장", "why": "새 결재건 「%s」 — 내용 설계가 필요한 %s 문서" % (title, m.group(1))}
    return {"need": "판단", "why": "새 결재건 「%s」 — 원고 쓰기 전에 조사할지 정한다" % title}


def judge_조사(md, rs):
    """(막을 것, 경고, 판단했나). md = 1-원고.md 본문, rs = 1-조사.md 본문(없으면 None)."""
    bad, warn = [], []
    m = _RS_LINE.search(md or "")
    said = m.group(1) if m else None
    if rs is not None:
        urls = set(re.findall(r"https?://[^\s)>|\]]+", rs))
        if len(urls) < 2:
            bad.append("`1-조사.md` 출처 URL 이 %d건 — 조사했다면 출처를 남긴다(2건 이상)" % len(urls))
        sec = re.search(r"^##[^\n]*원고 반영[^\n]*$(.*?)(?=^## |\Z)", rs, re.S | re.M)
        rows = [l for l in (sec.group(1) if sec else "").splitlines()
                if l.strip().startswith("|") and not set(l.replace("|", "").strip()) <= set("-: ")]
        if len(rows) < 2:                         # 머리줄 + 한 줄 이상
            bad.append("`1-조사.md` 에 「원고 반영」 표가 비었다 — 어느 인사이트가 원고 어느 절로 갔는지 적는다")
        if said is None:
            warn.append("원고에 「조사: 함 (1-조사.md)」 한 줄이 없다 — ⑤ⓐ 가 반영을 대조할 근거")
        return bad, warn, True
    if said == "함":
        bad.append("원고는 「조사: 함」인데 `_작업/1-조사.md` 가 없다")
    return bad, warn, said is not None


def research_scaffold(task, root):
    """`1-조사.md` 틀 — 갈래 제안까지. 값은 하나도 지어 넣지 않는다."""
    lab = parse_label(os.path.basename(os.path.abspath(task))) or {}
    title = re.sub(r"\(안\)$", "", lab.get("title") or os.path.basename(task)).strip()
    proj = lab.get("project") or ""
    h = research_hint(task)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    return "\n".join([
        "<!-- 1-조사 · %s · research 틀 — 서식이 아니라 내용 조사다. 서식은 사업 폴더 레퍼런스(②) -->" % now,
        "# 1-조사 — %s" % title,
        "",
        "조사 판단 — %s · %s" % (h["need"], h["why"]),
        "",
        "## 질문 — 이 조사로 답할 것 (3~5개)",
        "",
        "1. ",
        "",
        "## 갈래 — 한 턴에 함께 보낸다(병렬)",
        "",
        "| 갈래 | 검색·도구 | 무엇을 얻나 |",
        "|---|---|---|",
        "| 유사 계획·사례 | 「%s」 대학·지원기관 운영계획·결과 (최근 2년) | 구성·규모·일정·운영 방식 |" % title,
        "| 상위 지침 | `_규정/` 의 %s 지침 최신판 먼저 · 법령은 `law`·법령 도구 | 따라야 할 요건·한도 |" % (proj or "해당 사업"),
        "| 공고 | `kstartup \"<낱말>\" --task \"<과업>\"` (키 없으면 k-startup.go.kr) | 같은 주제의 최근 공고 |",
        "| 성과·평가 | 「%s」 성과지표·만족도·우수사례 | 목표·지표 설계 |" % title,
        "",
        "## 출처 — 읽은 것만",
        "",
        "| # | 제목 | 기관 | 날짜 | URL | 얻은 것 |",
        "|---|---|---|---|---|---|",
        "",
        "## 인사이트",
        "",
        "- ",
        "",
        "## 원고 반영 — 어느 인사이트가 원고 어느 절로 갔나",
        "",
        "| 인사이트 | 원고 절 | 어떻게 | 출처 # |",
        "|---|---|---|---|",
        "",
        "## 반영하지 않은 것 — 왜",
        "",
        "- ",
        "",
    ])


# 복제원으로 정당한 출처 다섯 — 실측 배턴 7건에서 뽑았다 (2026-08-18)
CLONE_OK = [
    re.compile(r"레퍼런스"),                          # 사업 마스터 또는 마스터 밖 비정본
    re.compile(r"_구/|_작업/"),                       # 이 과업의 복제원 사본 (기존 문서 일부 수정)
    re.compile(r"현행|자체|이 과업"),                  # 이 과업의 현행 문서 (빈칸만 채우는 경우)
    re.compile(r"상위 결재|원 결재|원 계획"),          # 변경 결재의 원 결재
    re.compile(r"복제원 없음|복제하지 않|복제 안|해당 없음|복사"),  # 복제 자체를 안 하는 산출물
]


def _clone_sources(t):
    """`2-판단.md` 의 「산출물별 복제원」 표에서 복제원 칸만 뽑는다.

    ★ 「산출물」과 「복제원(레퍼런스 파일)」을 **둘 다** 가진 표만 읽는다 —
      같은 문서의 「표 복제원(문단 인덱스)」 표는 열 이름이 위치·크기·처리라 걸리지 않는다.
      (첫 시안이 그 표까지 읽어 오탐 6/7 을 냈다. 실측으로 잡았다)
    """
    out, col, inside = [], None, False
    for line in t.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            col, inside = None, False
            continue
        cells = [c.strip() for c in s[1:-1].split("|")]
        if not inside:
            hits = [i for i, c in enumerate(cells) if "복제원" in c or "레퍼런스 파일" in c]
            if any("산출물" in c for c in cells) and hits:
                col, inside = hits[0], True
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if col < len(cells) and cells[col]:
            out.append(cells[col])
    if not out:                                   # 표가 없는 옛 형식 — `## 복제원` 절
        m = re.search(r"^##\s*복제원\s*$(.+?)(?=^##|\Z)", t, re.S | re.M)
        if m:
            out.append(m.group(1))
    return out


# ── 건너뛰기 방지 (2026-11-08) — 「했다」를 말이 아니라 지문으로 본다 (proof.py) ──────────
def _compose_outputs(task):
    """{산출물 상대: 원고 절 머리} — BUILDS 에서 서식 입히기(compose)로 짓는 것만. 못 읽으면 빈 사전."""
    try:
        import build as _b
        return {s["output"].replace("\\", "/"): s["compose"] for s in _b._load_specs(task)
                if s.get("compose") and not s.get("copy")}
    except Exception:
        return {}


def _builds_sources(task):
    """(산출물 상대, 복제원 절대) 목록 — BUILDS 를 못 읽으면 빈 목록."""
    try:
        import build as _b
        root = find_root(task) or os.path.dirname(task)
        return [(os.path.relpath(o, task).replace("\\", "/"), src) for o, src in _b.pairs(task, root)]
    except Exception:
        return []


def _cover(task, name, what, again):
    """배턴 `name` 이 최종층 산출물 전부를 지금 지문으로 봤나 → (bad, warn)."""
    import proof
    t = _txt(task, name)
    if t is None:
        return [], []
    if not proof.FP_RE.search(t):
        return ["%s 에 지문이 없다 — 옛 판 배턴이다. `%s` 를 다시 돌린다 (지문 결속 2026-11-08)" % (name, again)], []
    miss, changed = proof.coverage(task, t)
    bad = []
    if miss:
        bad.append("%s 안 한 산출물 %d개 — %s · `%s` 를 다시 (최종층 전부가 대상이다)"
                   % (what, len(miss), " · ".join(miss[:3]), again))
    if changed:
        bad.append("%s 뒤에 바뀐 산출물 %d개 — %s · `%s` 를 다시" % (what, len(changed), " · ".join(changed[:3]), again))
    return bad, []


def _since(task, name, ver):
    """이 배턴이 판 `ver` 시행일 이후에 rev 가 올랐나 — 새 칸의 **차단**은 그때부터 (도면 9 §5-8)."""
    d = (baton.info(task, name).get("date") or "")[:10]
    return bool(d) and d >= GATE_SINCE[ver]


def judge_table(t):
    """`2-판단.md` 「기준」 절 → (행 목록, 절이 있었나, 표가 있었나).

    행 {산출물, 기준본, 순위, 복제원, 사유, 번호} — 열은 머리 낱말로 찾는다(순서는 자유).
    """
    m = re.search(r"^##\s*기준(?![가-힣])[^\n]*$(.*?)(?=^##\s|\Z)", t or "", re.S | re.M)
    if not m:
        return [], False, False
    rows, idx, seen_table = [], None, False
    for line in m.group(1).splitlines():
        s_ = line.strip()
        if not (s_.startswith("|") and s_.endswith("|")):
            idx = None                     # 표가 끝났다 — 다음 표는 머리를 다시 본다
            continue
        cells = [c.strip() for c in s_[1:-1].split("|")]
        if idx is None:
            col = {}
            for i, c in enumerate(cells):
                for key, word in (("산출물", "산출물"), ("기준본", "기준본"), ("순위", "순위"),
                                  ("복제원", "복제원"), ("사유", "사유"), ("번호", "번호")):
                    if word in c and key not in col:
                        col[key] = i
            if "산출물" in col and "기준본" in col:
                idx, seen_table = col, True
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        row = {k: (cells[i] if i < len(cells) else "") for k, i in idx.items()}
        for k in ("순위", "복제원", "사유", "번호"):
            row.setdefault(k, "")
        if any(v.strip() for v in row.values()):
            rows.append(row)
    return rows, True, seen_table


_ROLE_HEAD = re.compile(r"^\s*(?:공문|붙임(?:문서)?)\s*(?:\d+\s*[.)]?)?\s*(?=\S)")


def _out_row_score(cell, out_rel):
    """「기준」 표 산출물 칸 ↔ BUILDS 산출물 — 맞으면 얼마나 꼭 맞는지(1~4), 아니면 0 (2.32.2).

    4 — 칸(앞의 「공문 / 붙임 N.」 을 뗀 것)이 파일명·상대경로와 **글자가 같다**
    3 — 상대경로(`붙임문서/…`)를 순서대로 담았다
    2 — 「공문 …」·「붙임 …」처럼 역할을 밝히고 파일명을 순서대로 담았다
    1 — 역할 없이 파일명 일부만 — 「평가 계획(안).hwpx」는 「공문 평가 계획(안).hwpx」에도 들어 있다
    ★ 2-clone 예시대로 「붙임 …hwpx」 라고 쓰면 파일명(`평가 계획(안).hwpx`)에는 「붙임」이 없어 「행이 없다」로 막혔다(2.30.2).
    """
    c = (cell or "").strip()
    rel = out_rel.replace("\\", "/")
    base = os.path.basename(rel)
    is_gong = base.startswith("공문") and "붙임문서" not in rel
    if c.startswith("공문") and not is_gong:                 # 공문 칸은 공문에만
        return 0
    if c.startswith("붙임") and is_gong:                     # 붙임 칸은 붙임에만
        return 0
    bare = _ROLE_HEAD.sub("", c)
    nb, nc = _nrm_name(bare.replace("\\", "/")), _nrm_name(c.replace("\\", "/"))
    if nb in (_nrm_name(base), _nrm_name(rel)) or nc in (_nrm_name(base), _nrm_name(rel)):
        return 4
    if "/" in c.replace("\\", "/") and _fuzzy_in(c, rel):
        return 3
    role = c.startswith(("공문", "붙임"))
    if _fuzzy_in(c, rel) or _fuzzy_in(c, base) or (bare and bare != c and _fuzzy_in(bare, base)):
        return 2 if role else 1
    return 0


def _out_row_hit(cell, out_rel):
    return _out_row_score(cell, out_rel) > 0


def match_out_rows(rows, outs):
    """산출물마다 「기준」 표 행 하나 — **행 순서와 상관없이** 가장 꼭 맞는 짝부터 (2.32.2).

    ★ 2.32.1 시험 — 붙임 파일명만 적은 행이 공문 파일명에도 들어 있어, 행을 맞바꾸면 공문이 붙임 행을 집어 거짓 ❌ 였다.
      공문 행을 지우면 「행이 없다」 대신 엉뚱한 복제원 말이 나왔다.
    → 한 행은 한 산출물에 — 다른 산출물이 이미 더 꼭 맞게 가져간 행은, 그보다 덜 맞으면 넘보지 않는다
      (「붙임 …hwpx」 하나로 붙임 둘을 함께 적은 것처럼 똑같이 맞으면 함께 쓴다).
    → {산출물: (행 | None, 그 행을 가져간 다른 산출물 | None)}
    """
    pairs = sorted(((_out_row_score(r.get("산출물", ""), o), i, j) for i, r in enumerate(rows) for j, o in enumerate(outs)),
                   key=lambda x: (-x[0], x[1], x[2]))
    taken, got = {}, {}
    for sc, i, j in pairs:
        if sc <= 0 or j in got:
            continue
        if i in taken and taken[i][0] > sc:
            continue
        got[j] = i
        taken.setdefault(i, (sc, j))
    out = {}
    for j, o in enumerate(outs):
        if j in got:
            out[o] = (rows[got[j]], None)
        else:
            near = [(sc, i) for sc, i, jj in pairs if jj == j and sc > 0]
            out[o] = (None, outs[taken[near[0][1]][1]] if near else None)
    return out


def _fuzzy_in(cell, target):
    """칸 글이 대상 경로에 **순서대로** 들어 있나 — 「…」·「...」로 줄여 쓴 칸도 받는다."""
    c = _nrm_name((cell or "").replace("\\", "/"))
    tt = _nrm_name((target or "").replace("\\", "/"))
    parts = [x.strip("/") for x in re.split(r"…|\.\.\.", c)]
    parts = [x for x in parts if x]
    if not parts:
        return False
    pos = 0
    for x in parts:
        i = tt.find(x, pos)
        if i < 0:
            return False
        pos = i + len(x)
    return True


_NA = re.compile(r"^(해당\s*없음|없음|-|—|(?:유형\s*)?표준\s*구성.*|서식\s*입히기.*|없음\s*[—\-(（].*)$")
_SAME = re.compile(r"^=?\s*기준본$")
_NOCLONE = re.compile(r"복제\s*안\s*함|복제하지\s*않|해당\s*없음")


def judge_2_기준(t, cands, cur_rev, builds, strict=True, allow_out=False, since32=False):
    """게이트 ② 의 새 칸 판정 — 파일을 열지 않는 순수 함수 (도면 9 §5-5 · 자기 테스트가 직접 먹인다).

    t        — `2-판단.md` 본문
    cands    — `parse_candidates(2-후보.txt)` 또는 None
    cur_rev  — 지금 `1-원고.md` rev
    builds   — [(산출물 상대경로, 복제원 이름, 복제원 sha16|None[, 서식 입히기 절 머리|None])] (BUILDS · 없으면 빈 목록)
    strict   — False 면 ❌ 를 ⚠ 로 (시행일 전 배턴)
    allow_out — 사용자 예외 `allow ⓡ` 가 있다 → 후보 밖 기준본을 ⚠ 로
    since32  — 3.2 시행 뒤 배턴 → ②③단계 종류에서 다른 문서를 복제하면 ❌ (전이면 ⚠)
    """
    bad, warn = [], []
    B = bad if strict else warn
    rows, has_sec, has_tbl = judge_table(t)
    if cands is None:
        B.append("`_작업/2-후보.txt` 가 없다 — `pick` 을 돌려라")
    elif cands.get("rev") is not None and cur_rev and cands["rev"] < cur_rev:
        warn.append("`2-후보.txt` 는 원고 rev %s 로 골랐는데 지금 원고는 rev %s — 원고를 고친 뒤 다시 안 골랐다 (`pick`)"
                    % (cands["rev"], cur_rev))
    if not has_sec:
        B.append("「기준」 절이 없다 — 산출물마다 기준본·연도·번호·순위·복제원·사유를 표로 (② §2)")
        return bad, warn
    if not rows:
        B.append("「기준」 절에 읽히는 표 행이 0 — 머리에 「산출물」·「기준본」 칸이 있는 표인가 (조용히 넘어가지 않는다)")
        return bad, warn
    items = (cands or {}).get("items", [])
    for row in rows:
        name = (row.get("산출물") or "?").strip()[:30]
        ref, why, clone = row.get("기준본", "").strip(), row.get("사유", "").strip(), row.get("복제원", "").strip()
        row["_cand"] = None
        if _NOCLONE.search(clone) or _NA.match(ref):
            if not why:
                B.append("「%s」 — 기준본이 없거나 복제하지 않는데 사유 칸이 비었다 (무엇으로 짓는지)" % name)
            continue
        if not re.search(r"\.hwpx?", ref, re.I):
            B.append("「%s」 — 기준본 칸에 파일이 없다 (`pick` 표의 경로를 적는다)" % name)
            continue
        hit = [x for x in items if _fuzzy_in(ref, x["rel"])]
        if len({x["sha"] for x in hit}) > 1:
            B.append("「%s」 — 기준본 칸이 후보 %d개에 걸린다. 경로를 더 적는다 (%s …)"
                     % (name, len(hit), hit[0]["rel"][-40:]))
            continue
        if not hit:
            if cands is None:
                continue                           # 위에서 이미 막았다
            msg = ("「%s」 — 기준본이 `2-후보.txt` 후보 목록에 없다 — %s. 사유가 있어도 사용자 예외(`allow <과업> ⓡ \"<말>\"`)로만 넘긴다"
                   % (name, ref[-50:]))
            (warn if allow_out else B).append(msg + (" · 사용자 예외 있음" if allow_out else ""))
            continue
        c = min(hit, key=lambda x: x["rank"])
        row["_cand"] = c
        if c["rank"] not in (0, 1) and not why:
            B.append("「%s」 — 기준본이 %d순위인데 그 행의 사유 칸이 비었다 (0·1순위가 아니면 이유를 적는다)" % (name, c["rank"]))
        if c["rank"] == 4:
            warn.append("「%s」 — 다른 차수의 기준본(4순위) — 새 차수의 첫 문서인지 확인" % name)
    # BUILDS ↔ 「기준」 표 복제원 칸 — 행 순서와 상관없이 짝짓는다 (2.32.2)
    _pair = match_out_rows(rows, [b[0] for b in builds or []])
    for item in builds or []:
        out_rel, src_name, src_sha = item[:3]
        comp = item[3] if len(item) > 3 else None
        if comp:
            B.extend(_judge_compose(out_rel, src_name, src_sha, cands, allow_out, warn))
        else:
            _tr = (cands or {}).get("tiers") or {}
            _kind = "붙임" if ("/" + ATTACH + "/") in ("/" + out_rel.replace("\\", "/")) else "공문"
            if _tr.get(_kind) in (2, 3) and src_sha and src_sha not in skeleton_shas():
                msg = ("「%s」 — 같은 종류 %s 결재본이 없는데(%s단계) `%s` 를 복제해 고쳤다 — 다른 종류 문서를 복제하면 그 문서의 "
                       "구성·분량·글이 딸려 온다. 서식 입히기로 짓는다: BUILDS 항목에 compose=\"<원고 절 머리>\" (④ §2.1)"
                       % (os.path.basename(out_rel), _kind, TIER_MARK[_tr[_kind]], src_name))
                (warn if (allow_out or not since32) else bad).append(msg + (" · 사용자 예외 있음" if allow_out else ""))
            elif _tr.get(_kind) == 2 and src_sha in skeleton_shas():
                warn.append("「%s」 — 기관 결재본(서식 후보)이 있는데 기본 골격으로 지었다 — 서식 후보로 서식 입히기를 하면 "
                            "기관의 모양이 된다" % os.path.basename(out_rel))
        r, other = _pair.get(out_rel, (None, None))
        if r is None:
            B.append("「기준」 표에 이 산출물 행이 없다 — `%s` (BUILDS)%s" % (
                os.path.basename(out_rel),
                (" · 비슷한 행은 `%s` 의 것으로 읽었다 — 이 산출물 행을 따로 적는다" % os.path.basename(other)) if other else ""))
            continue
        clone, why = r.get("복제원", "").strip(), r.get("사유", "").strip()
        c = r.get("_cand")
        if _NOCLONE.search(clone):
            B.append("「%s」 — 복제원 칸은 「복제 안 함」인데 BUILDS 는 `%s` 에서 짓는다" % (r["산출물"][:30], src_name))
            continue
        if not clone or _SAME.match(clone):
            if c and src_sha and c["sha"] and src_sha != c["sha"]:
                B.append("「%s」 — 복제원 칸은 「= 기준본」인데 BUILDS 복제원 `%s` 의 지문이 기준본과 다르다 — 적은 것과 다른 파일을 지었다"
                         % (r["산출물"][:30], src_name))
            continue
        if _nrm_name(src_name) not in _nrm_name(clone):
            B.append("BUILDS 복제원이 「기준」 표 복제원 칸에 없다 — `%s` (→ %s). 복제원을 바꿨으면 ② 판단을 다시 쓴다"
                     % (src_name, os.path.basename(out_rel)))
            continue
        if c and src_sha and c["sha"] and src_sha != c["sha"] and not why:
            B.append("「%s」 — 복제원 `%s` 가 기준본 사본이 아닌데(지문 다름) 사유 칸이 비었다 — 반려 수정·손질본이면 그렇게 적는다"
                     % (r["산출물"][:30], src_name))
    return bad, warn


def _judge_compose(out_rel, src_name, src_sha, cands, allow_out, warn):
    """서식 입히기로 짓는 산출물 — ①단계(같은 종류 결재본 있음)면 막고, 서식원이 서식 후보·기본 골격이어야 한다 (3.2)."""
    bad = []
    kind = "붙임" if ("/" + ATTACH + "/") in ("/" + out_rel.replace("\\", "/")) else "공문"
    name = os.path.basename(out_rel)
    tr = (cands or {}).get("tiers") or {}
    if cands is not None and not tr:
        bad.append("「%s」 — 서식 입히기(compose)로 짓는데 `2-후보.txt` 에 단계·서식 후보가 없다(3.2 전 `pick`). "
                   "`pick` 을 다시 돌린다" % name)
        return bad
    if tr.get(kind) == 1:
        msg = ("「%s」 — 같은 종류 %s 결재본(①단계)이 후보에 있는데 서식 입히기로 지었다. 같은 종류가 있으면 **복제**한다 — "
               "구성·분량·말투가 함께 온다" % (name, kind))
        if allow_out:
            warn.append(msg + " · 사용자 예외 있음")
        else:
            bad.append(msg + ". 꼭 서식 입히기여야 하면 사용자 예외 `allow <과업> ⓡ \"<말>\"`")
        return bad
    ok = {x["sha"] for x in (cands or {}).get("style", []) if x.get("kind") == kind} | skeleton_shas()
    if src_sha and src_sha not in ok:
        msg = ("「%s」 — 서식원 `%s` 가 `2-후보.txt` 의 %s 서식 후보에도, 기본 골격에도 없다 — 서식 후보에서 고른다"
               % (name, src_name, kind))
        if allow_out:
            warn.append(msg + " · 사용자 예외 있음")
        else:
            bad.append(msg + " (다른 것을 써야 하면 사용자 예외 `allow <과업> ⓡ \"<말>\"`)")
    return bad


def gate_2_판단(task):
    t = _txt(task, "2-판단.md")
    if t is None:
        return False, ["`2-판단.md` 없음"], []
    bad, warn = [], []
    # ★ 2.30 — 인덱스·자동번호는 편집이 쓰는 「복제 지도」 절의 일이다(2-map). 절이 있으면 그 안에서만 본다
    _m = re.search(r"^##\s*복제\s*지도[^\n]*$(.*?)(?=^##\s|\Z)", t, re.S | re.M)
    _map = _m.group(1) if _m else t
    _where = "「복제 지도」 절에" if _m else ""
    if not re.search(r"\bp\d+|인덱스|TBL", _map):
        warn.append("문단·표 인덱스가 %s 안 보임 — ④가 무엇을 deepcopy 할지 모른다 (2-map)" % _where)
    if "자동번호" not in _map:
        warn.append("복제원의 자동번호 여부가 %s 없다 — 본문 항목이 자동번호인지 텍스트인지 적는다 (2-map)" % _where)
    strict = _since(task, "2-판단.md", "2.29")
    _rows, has_sec, _tbl = judge_table(t)
    if not has_sec and not strict:
        # ★ 2.29 전의 배턴 — 옛 판정을 그대로 돌리고(경고), 새 칸이 없다는 것만 알린다
        warn.append("「기준」 절이 없다 — 2.29 전 배턴이라 이것으로는 막지 않는다(옛 판정은 그대로 돈다). `2-판단.md` 의 rev 가 오르면 막는다")
        if not re.search(r"\.hwpx?", t):
            bad.append("복제원 파일 경로가 없음 — ② §2")
        for cell in _clone_sources(t):
            if not any(rx.search(cell) for rx in CLONE_OK):
                if not re.search(r"사유\s*[:：]", t):
                    warn.append("복제원 출처가 레퍼런스·`_구/` 사본·이 과업 문서 어디에도 안 보인다 "
                                "— 「%s」. 밖에서 골랐으면 「사유:」 줄을 남긴다 (② §4-5)" % cell[:40])
                break
        tn = _nrm_name(t)
        for o, src in _builds_sources(task):
            if _nrm_name(os.path.basename(src)) not in tn:
                bad.append("BUILDS 복제원이 `2-판단.md` 에 없다 — `%s` (→ %s). 복제원을 바꿨으면 ② 판단을 다시 쓴다"
                           % (os.path.basename(src), o))
        return (not bad), bad, warn
    cands = parse_candidates(_txt(task, CANDS))
    cur = baton.info(task, "1-원고.md").get("rev")
    builds = []
    comp = _compose_outputs(task)
    for o, src in _builds_sources(task):
        try:
            import proof as _pf
            sh = _pf.sha16(src)
        except (OSError, ImportError):
            sh = None
        builds.append((o, os.path.basename(src), sh, comp.get(o)))
    try:
        import proof as _pf
        allow_out = bool(_pf.allowed(task, "ⓡ"))
    except ImportError:
        allow_out = False
    b2, w2 = judge_2_기준(t, cands, cur, builds, strict=strict, allow_out=allow_out,
                          since32=_since(task, "2-판단.md", "3.2"))
    return (not (bad + b2)), bad + b2, warn + w2


def _nrm_name(s):
    return re.sub(r"[\s`*]+", "", s or "")


def gate_3_진단(task):
    t = _txt(task, "3-진단.txt")
    if t is None:
        return False, ["`3-진단.txt` 없음 — ③ 진단을 안 돌렸다"], []
    bad = [c + " 항목 없음" for c in ("①", "⑫", "⑮", "⑯") if c not in t]
    # ★ 건너뛰기 방지 — BUILDS 의 복제원마다 진단 지문이 있어야 한다 (복제원을 바꾸고 진단을 건너뛴 2026-11-08 실측)
    import proof
    got = proof.fps(t)
    for o, src in _builds_sources(task):
        if not os.path.isfile(src):
            continue
        r = proof.rel(task, src)
        if r not in got:
            if os.path.basename(src) in t:
                continue                              # 지문 이전 판 진단 — 이름은 있다(경고 없이 둔다)
            bad.append("진단 안 한 복제원 — `%s` (→ %s). `diag <과업>`" % (os.path.basename(src), o))
        elif not proof.same(src, got[r]):
            bad.append("진단 뒤에 복제원이 바뀌었다 — `%s`. `diag <과업>` 을 다시" % os.path.basename(src))
    return (not bad), bad, []


def gate_4_편집(task):
    t = _txt(task, "4-편집로그.md")
    bad, warn = [], []
    if t is None:
        bad.append("`4-편집로그.md` 없음")
    c = count_docs(task)
    if not c["공문"] and not c["붙임"]:
        bad.append("산출물이 없음 — 공문(.hwpx)도 붙임문서/도 비었다")
    if c["공문_구형"]:
        warn.append(".hwp(구형) 공문이 있다 — 편집 불가. 한글에서 .hwpx 로 저장 (⓪ §0)")

    # ★ 배치 대조 — 빌드가 만든 것이 **과업 폴더에 실제로 놓였는가** (2026-08-17 사고).
    #   그날 5. 모집 계획(안)은 빌드가 정상으로 끝나고 로그에 sha 까지 남았는데
    #   폴더에는 8/14 복제원이 그대로 있었다. 검사·대조·게이트가 전부
    #   「빌드가 만든 파일」만 보고 「폴더에 놓인 파일」은 아무도 안 봤다.
    #   막는 것은 **확실한 것 하나** — 폴더 파일이 `_구/` 복제원과 바이트까지 같은 경우.
    #   sha 만 다른 것은 한글에서 손질했을 수 있으므로 경고로 둔다.
    try:
        import placed
        _logged = set()
        for st, name, exp, got, clone in placed.check_task(task):
            _logged.add(name.replace("\\", "/"))
            if st == "파일없음":
                bad.append("배치 안 됨 — 로그에 있는 산출물이 폴더에 없다: %s" % name)
            elif st == "어긋남" and clone:
                bad.append("배치 안 됨 — 폴더 파일이 복제원 그대로다(내용이 안 갈렸다): %s" % name)
            elif st == "어긋남":
                # ★ 2026-11-08 — 경고였을 때 무시됐다(_개선 2026-09-19 · 어느 행사 과업). 손질본이면
                #   `absorb` 로 정본으로 받고(지문·보관), 아니면 빌드가 놓이지 않은 것이다 — 둘 다 말로 넘기지 않는다
                import proof
                _p = os.path.join(task, name) if not os.path.isabs(name) else name
                _r = proof.rel(task, _p)
                if os.path.isfile(_p) and proof.absorbed(task, _r, proof.sha16(_p)):
                    continue
                bad.append("폴더 파일이 빌드 로그와 다르다 (로그 %s B / 실제 %s B): %s — 사용자 손질본이면 "
                           "`absorb <과업>`, 아니면 `build` 로 다시 놓는다"
                           % (format(exp, ","), format(got, ","), name))
            elif st == "이름줄임":
                warn.append("빌드 로그에 파일명이 줄여 적혀 있어 배치 대조를 못 한다: %s" % name)
        import proof
        _rc = sorted(proof.received(task)) if t is not None else []
        if _rc:
            warn.append("수신 사본 %d개 — 받은 그대로 붙였다(서식·대조·렌더 소견·독자 판정 밖): %s"
                        % (len(_rc), " · ".join(_rc[:3])))
        # ★ 빌드 밖 산출물 (2026-11-08) — 최종층에 있는데 빌드 로그에도 흡수 기록에도 없는 파일.
        #   어느 행사 과업 붙임 계획(안)이 마지막 BUILDS 에서 빠진 채 남아 검사·렌더 어디에도 안 걸렸다
        import proof
        if t is not None:
            for r in proof.finals(task):
                if r in _logged:
                    continue
                _p = os.path.join(task, r)
                if proof.absorbed(task, r, proof.sha16(_p)):
                    continue
                bad.append("빌드 밖 산출물 — 빌드 로그에도 흡수 기록에도 없다: %s · 사용자 손질본이면 "
                           "`absorb <과업>`, 아니면 BUILDS 에 넣고 `build`" % r)
    except Exception as e:                                   # 대조가 흐름을 막지는 않는다
        warn.append("배치 대조를 못 돌렸다 — %s" % e)

    # ★ 편집 지시 받음 (2.30 · 도면 9 §6-3) — 메인은 편집의 보고를 믿지 않고 게이트를 직접 돌린다.
    #   맡겼으면 지시문 그대로 받았다는 기록(ack)이 있어야 한다. 안 맡겼으면(서브에이전트 없는 길) 알리기만 한다
    try:
        import proof
        st_, d_, _a = proof.ack_state(task, "editor")
        if st_ == "다름":
            bad.append("편집 지시문이 dispatch 뒤에 바뀌어 넘어갔다(ack 지문 다름) — `dispatch <과업> editor` 를 다시, "
                       "찍힌 한 줄을 고치지 않고 넘긴다")
        elif st_ == "안 받음":
            bad.append("편집 에이전트가 지시문을 받았다는 기록(ack)이 없다 — editor-%s. 에이전트의 첫 일은 "
                       "`ack <과업> editor` 다" % d_.get("n"))
        elif st_ == "맞음":
            pass                                           # 맡겼고 지시문 그대로 받았다 — 알릴 것 없다 (2.32.1 시험: 이 갈래가 없어 아래로 떨어졌다)
        elif t is not None and _since(task, "4-편집로그.md", "2.30"):
            warn.append("편집을 서브에이전트에 맡기지 않았다 — 같은 모델이 편집했다 (서브에이전트가 없는 환경이면 정상 · SKILL §2-3)")
        _wd = proof.where_differs(d_, _a)
        if _wd:
            warn.append("편집 에이전트가 메인과 다른 자리에서 받았다(%s) — 같은 컴퓨터에서 띄운다 · 장부 시각이 어긋나 보인다" % _wd)
    except Exception as e:                                   # noqa: BLE001
        warn.append("편집 지시 받음 판정을 못 돌렸다 — %s" % e)
    return (not bad), bad, warn


def clip(s, n=60):
    """긴 줄을 n 자 안에서 끊는다 — 낱말 중간이 아니라 「 — 」·「 · 」 자리에서, 끊었으면 「…」 를 붙인다 (3.0.1)."""
    s = str(s or "")
    if len(s) <= n:
        return s
    cut = s[:n]
    k = max(cut.rfind(" — "), cut.rfind(" · "))
    return (cut[:k] if k >= n // 3 else cut.rstrip()) + " …"


def gate_3_검사(task):
    t = _txt(task, "3-검사.txt")
    if t is None:
        return False, ["`3-검사.txt` 없음 — ③ 서식검사를 안 돌렸다"], []
    ok, bad, warn = judge_3_검사(t)
    # ★ 사용자 예외 — 사용자가 지시해 넘기는 차단 검사는 장부(`allow`)에 사용자 말과 함께 있어야 ⚠ 로 내려간다.
    #   ❌ 를 그대로 두고 「사용자 지시라 둔다」고 넘어가던 길을 막는다 (2026-11-08 ⑩ vs 왼쪽 정렬)
    import proof
    keep = []
    for b in bad:
        m = re.match(r"^\s*(\S)", b)
        x = proof.allowed(task, m.group(1)) if m else None
        if x:
            warn.append("사용자 예외로 넘김 — %s · 사용자: 「%s」" % (clip(b, 60), clip(x.get("words", ""), 40)))
        else:
            keep.append(b)
    b2, w2 = _cover(task, "3-검사.txt", "검사", "check <과업>")
    bad = keep + b2
    return (not bad), bad, warn + w2


# ════════════════════════════════════════════════════════════════════
#  검사 대장 — **이 표가 정본이다** (2026-08-16 회차 C)
#
#  그동안 목록이 네 군데에 흩어져 있었다 — ③ 스킬 §3 표, ③ 스킬 머리말,
#  ⑤ 스킬, 그리고 이 게이트. 검사를 하나 만들 때마다 문서 넷이 낡았고,
#  실제로 회차 A·B 리뷰에서 도면 1·도면 4를 손으로 고쳐야 했다.
#
#  이제 **번호·이름·심각도·복귀 단계·읽는 법**이 여기 한 벌만 있다.
#  게이트가 이 표를 돌고, `check.py --list` 가 이 표를 찍고,
#  자기 테스트가 **검사기는 찍는데 표에 없는 기호**를 잡는다.
#
#  읽는 법(how)
#    "표별❌"  `^① T3 ❌` 꼴의 줄 수 — 표마다 한 줄씩 나오는 검사
#    "❌"      그 기호 줄에 ❌ 가 있으면 1건
#    "끝수"    요약 줄 **맨 끝**의 개/건 수 (도면 1 §5-1 계약)
#    "겹침"    `⑨ 겹침위험 N` 전용
#    None     게이트가 읽지 않는다 (정보 · 아직 안 만든 번호)
# ════════════════════════════════════════════════════════════════════
CHECKS = [
    # 기호  이름                     심각도  복귀      읽는 법   걸리면 무슨 일이 나는가
    ("①", "표 무결성",              "차단", "④ 편집", "표별❌", "행번호·rowSpan 이 어긋나면 한글이 강제 종료된다 (③ §3)"),
    ("②", "글자색·기울임 이상",      "미구현", "④ 편집", None,  "복제원 대조형"),
    ("③", "표식 문자 잔존",          "경고", "② 복제", None,   "⬜ ○○○ 같은 복제원 잔재"),
    ("④", "셀 첫 문단 들여쓰기",      "미구현", "④ 편집", None,  "셀 폭의 25% 초과 — `cell_margin` 이 생겨 계산 가능"),
    ("⑤", "같은 마커 글자높이",       "미구현", "④ 편집", None,  "진단 ⑪이 이미 센다 — 판정만 붙이면 된다"),
    ("⑥", "lineWrap·vertAlign 분포", "미구현", "④ 편집", None,  "㉗ 이 절반을 한다"),
    ("⑦", "binaryItemIDRef ⊆ manifest", "미구현", "④ 편집", None, "고아 BinData — 20KB→6.5MB 사고"),
    ("⑧", "복제원 대비 BinData",      "차단", "④ 편집", "끝수",  "zip 의 BinData 엔트리가 복제원보다 늘었다 — 그림이 실제로 들어갔다"),
    ("⑨", "SQUEEZE 셀 압축",         "차단", "④ 편집", "겹침",  "글리프가 겹친다 — 1.4배 초과면 겹침 (실측 1.36배까지 정상, check.py `r>1.4`)"),
    ("⑩", "표 열 정렬·통일·바깥선",   "차단", "④ 편집", "끝수",
     "금액 RIGHT · 서술 JUSTIFY(머리행 정확 일치) · **한 열에 정렬/들여쓰기 2종 금지** · "
     "**바깥 세로선 좌우 비대칭 금지** — 셋 다 병합·열확장 뒤에 난다 (E.merge_cells)"),
    ("⑪", "결재·시행란 표 잔존",      "차단", "② 복제", "❌",   "기안 공문에 결재·시행란 표가 남았다 (② §2)"),
    ("⑫", "라벨 패딩·가운뎃점",       "경고", "① 원고", None,   "실무자가 직접 지적한 항목"),
    ("⑬", "결재번호·시행일 빈칸",      "경고", "① 원고", None,   "기다리는 값이면 정상"),
    ("⑭", "누름틀 짝",               "차단", "④ 편집", "❌",   "누름틀 짝 불일치 — 한글이 파일을 열지 못한다 (④ R11)"),
    ("⑮", "미리보기 ↔ 본문",         "차단", "④ 편집", "❌",   "미리보기가 본문과 다르다 — 탐색기에 다른 문서가 보인다 (④ R13)"),
    ("⑯", "공문 표 글자 크기",        "경고", "④ 편집", None,   "본문 −1pt (ref-spec §6-1)"),
    ("⑰", "장 헤더바 폭",            "경고", "④ 편집", None,   "실측 채움률 65~84%"),
    ("⑱", "강조(볼드)",              "경고", "① 원고", "이름수치",
     "목표 밖이면 보여 준다 — **막지 않는다**. 볼드는 정답이 없는 「자유」 항목이다. "
     "**위치 판정도 함께 본다** — 같은 열인데 어느 한 행만 굵은 것 (2026-09-19)"),
    ("⑲", "「1. 관련」 폴더 일관",     "경고", "⓪ 편철", None,   "파일 하나로는 못 잡는다 — `rel` 명령"),
    ("⑳", "「1. 관련」 형식",         "경고", "① 원고", None,   "단건 콜론형 / 2건+ 항목형"),
    ("㉑", "날짜 구분자·요일",        "경고", "① 원고", None,   "산출물 날짜는 복제원 유래일 수 있어 경고 (원고 요일은 ⑤ 에서 차단)"),
    ("㉒", "linesegarray 잔존",      "차단", "④ 편집", "❌",   "한글이 옛 줄나눔으로 그린다 (④ R15)"),
    ("㉓", "표 높이 = Σ 행높이",      "차단", "④ 편집", "끝수",  "행을 넣고 빼고 다시 안 재었다 — 병합표는 판정 보류 (④ R16)"),
    ("㉔", "복제원 ↔ zip 엔트리",     "차단", "④ 편집", "❌",   "복제원과 zip 엔트리·부수 파일이 다르다 (④ R13-2)"),
    ("㉕", "반려사례 규칙",           "경고", "규칙에 적힌 단계", None, "지난 반려가 있으면 검사가 된다 (없어도 된다)"),
    ("㉖", "문체 — 본문 종결",         "차단", "① 원고", "끝수",  "서술형 종결(…합니다/…하였다/…한다) — 문서 관행 「본문 종결」이 단어·어절로 **확정**일 때만 막는다(잠정·기본값은 알리기만 · 3.0)"),
    ("㉗", "셀 세로정렬",             "차단", "④ 편집", "끝수",  "셀 세로정렬이 문서 관행 「셀 세로 정렬」과 다른 표 (④ R16) — 확정일 때만 막는다 · 복제원도 같으면 ⚠ (3.0)"),
    ("㉘", "테두리 역할",             "차단", "④ 편집", "끝수",  "복제한 행의 테두리 역할이 섞인 표 (④ R16)"),
    ("㉙", "비목·세목 분리",          "차단", "① 원고", "끝수",  "같은 비목·세목이 여러 행으로 갈림 (_설정 §7)"),
    ("㉚", "한글 세대 정합",          "차단", "② 복제", "끝수",  "한글 세대 어긋남 — 선언과 내용, 또는 복제원과 산출물이 다르다"),
    ("㉛", "hp:switch 이중 저장",     "차단", "④ 편집", "끝수",  "hp:switch 이중 저장 어긋남 — default 는 case 의 2배여야 한다"),
    ("㉞", "골격 자리표 잔존",        "차단", "④ 편집", "끝수",  "기본 골격(레퍼런스 없음)으로 만든 산출물에 ○○○ 가 남았다 — 채우지 않은 자리다"),
    ("㉜", "편람 표기",               "차단", "① 원고", "끝수",  "편람 표기 — 금액 한글 병기 · 날짜 0 표기는 편람 기본값, 공문 날짜 빈칸(고정폭/일반)은 문서 관행 값. 확정일 때만 막는다 · 금액 숫자≠한글과 전각 문자는 늘 막는다 (3.0)"),
    ("㉝", "표 머리글 넘침",          "경고", "④ 편집", "끝수",
     "머리행 글자가 열 폭을 넘겨 **두 줄로 쪼개진다** — `아이디 / 어 수` 꼴. "
     "엔진 `fitcheck` 1.0 초과. ⑨ 는 SQUEEZE 셀만 보고 우리 표는 BREAK 라 새로 세운다 "
     "(2026-09-19). **경고다** — 기결재본에도 있어 차단하면 재빌드가 막힌다"),
    ("㊳", "비목 ↔ `_설정.md` §7",    "차단", "① 원고", "끝수",  "`_설정.md` §7 에 없는 비목 — 규정에 없는 비목은 반려된다"),
    ("㊴", "복제원 자격",             "차단", "② 복제", "끝수",  "파일이 안 열리거나 변경추적 기록이 남았다 — 복제원 자격 없음"),
    ("㊵", "본문 글자 크기 이상치",     "차단", "④ 편집", "끝수",  "본문 한 줄만 다른 크기로 튄다 — 표(⑯)만 보고 본문을 안 본 구멍 (2026-08-17). ※ 주석은 본문보다 3pt 이내로 작으면 결재본 관행으로 통과 (2026-11-08)"),
    ("㊶", "행잉 인덴트",              "차단", "④ 편집", "끝수",  "두 줄 넘는 항목의 둘째 줄이 왼쪽 끝으로 나간다 — `hwpx.hang()` 이 고친다 · "
                                                                      "기호 글머리의 내어쓰기 값이 글머리 폭과 2px 넘게 다르면 ⚠ (`E.align_hangs()`)"),
    ("㊷", "항목 번호 중복 시작",        "차단", "④ 편집", "끝수",  "복제원 자동번호를 물려받아 본문이 「1.」부터 다시 시작한다 — 본문 항목은 「가. 나. 다.」"),
    ("㊸", "제목 칸이 복제원 그대로",     "차단", "④ 편집", "끝수",  "머리표 「제목」 칸이 복제원과 글자까지 같다 — 편집 스크립트가 그 자리를 아예 안 쓴 것일 수 있다 (2026-08-24)"),
    ("㊹", "두문 밖 그림",              "경고", "② 복제", None,   "직인·서명 그림이 하단에 남았을 수 있다 — 기결재 시행문을 복제하면 「직인생략」 비트맵이 딸려온다. 하단 슬로건 배너가 서식인 경우도 있어 눈으로 본다 (2026-08-29)"),
    ("㊺", "지문",                     "기록", "③ 검사", None,   "판정이 아니라 기록이다 — sha·크기·zip 엔트리·출처(한글 저장본/스크립트 산출물). 산출물이 어느 판으로 바뀌었는지 추적하는 유일한 근거 (2026-08-29)"),
    ("㊻", "항목명 벌림",               "차단", "④ 편집", "끝수",  "「사 업 명:」처럼 글자를 띄워 맞춘 항목명 — 문서 관행 「항목명 벌림」이 붙여 씀으로 **확정**일 때만 막는다(3.0). 표 안 라벨은 서식이라 대상 아님. 붙여 쓰는 기관이면 `hwpx.save()` 가 본문을 붙인다"),
    ("㊼", "절 최상위 기호 통일",        "경고", "① 원고", "끝수",  "절마다 첫 항목 기호가 다르다 · 절 제목과 같은 소제목이 본문에 또 나온다. 실측 2026-09-05 — 절 2개 이상 공문 6건 중 5건(83%)이 한 기호로 통일, **유일한 섞임이 타 부서 기결재본**(Ⅰ=○ Ⅱ=○ Ⅲ=□ Ⅳ=○)이고 그것을 복제원으로 쓴 두 건이 그대로 물려받았다"),
    ("㊽", "편람 밖 항목 기호",          "경고", "① 원고", "끝수",  "`￭ ▪ ‣ ◦ ◇` 는 편람(시행규칙 제2조)의 항목 기호(1. 가. 1) 가) (1) (가) ① ㉮ · 필요하면 □ ○ - ㆍ)에 없다. 실측 2026-09-05 — `￭` 72건이 전부 한 계열 복제본이고 들여쓰기도 6칸으로 고정이다"),
    ("㊾", "표 배경 ↔ 글자색 대비",      "경고", "④ 편집", "끝수",  "셀 배경과 글자색의 명도차(0.299R+0.587G+0.114B)가 50 미만 — 글자가 묻힌다. 남색 배경+흰 글씨 표에서 **배경만** 바꾸면 바로 난다(2026-09-05 예산표 스타일 교체 때 그럴 뻔했다). 실측 — 기결재 공문 53건 중 4건(8%)이 걸리는데 넷 다 `#0C0C8E` 배경 ↔ 검정 글씨로 **같은 복제원 유래**라 차단하지 않고 경고로 둔다"),
    ("㊿", "줄 나눔 · 최소 공백", "차단", "④ 편집", "끝수",  "쓰이는 paraPr 이 문서 관행 「줄 나눔」·「최소 공백」과 다르다 — 확정일 때만 막는다. 값이 「자유」면 보지 않고 기준본 값을 둔다(3.0 · 2.x 는 어절·25% 고정). 값이 있으면 `hwpx.save()` 의 `autofix_break()` 가 맞춘다"),
]
CHECKS.append(
    ("ⓛ", "분량 — 복제원 대비",     "차단", "① 원고", "끝수",
     "표 밖 문단 글자가 복제원(결재본)보다 공문은 1.4배(+120자) · 붙임은 1.5배(+200자) 넘게 많다 — 결재본의 양을 넘겨 장황해졌다"
     "(3.1 · 현장 사용 보고). 공문 1.15배 · 붙임 1.2배부터는 ⚠. 늘린 까닭은 원고 「구성 대조」 사유 칸에 적고, "
     "그래도 둘 것이면 `allow <과업> ⓛ \"<사용자 말>\"`"))
CHECK_MARKS = {c[0] for c in CHECKS}
BLOCKING = [c for c in CHECKS if c[2] == "차단"]


def checks_table():
    """`check.py --list` 와 도면 1 이 함께 쓰는 대장. 코드가 정본이다."""
    return [dict(zip(("기호", "이름", "심각도", "복귀", "읽는법", "왜"), c)) for c in CHECKS]


def judge_3_검사(t):
    """`3-검사.txt` **본문만** 받아 `CHECKS` 표대로 판정한다.

    ★ 표를 돌기 전에는 여기 목록이 손으로 적혀 있었고, 검사를 만들 때마다
      게이트에 등록하는 것을 잊을 수 있었다. 이제 표 하나만 고치면 된다 (회차 C).
    """
    bad, warn = [], []
    # ★ 수치는 **모든 산출물 것을 합산**한다. 배턴이 합본(공문+붙임)이 된 뒤로
    #   re.search 는 첫 산출물 수치만 읽어 뒤엣것을 통째로 놓쳤다 (2026-08-15 실측).
    def _sum(pat):
        return sum(int(x) for x in re.findall(pat, t, re.M))

    for mark, name, level, back, how, why in CHECKS:
        if how is None or level == "미구현":
            continue
        if how == "표별❌":
            n = max(len(re.findall(r"^%s\s*T\d+\s*❌" % mark, t, re.M)),
                    _sum(r"%s[^\n]*?(\d+)\s*개" % mark))
            if n:
                bad.append("%s %s %d건 — %s" % (mark, name, n, why))
        elif how == "겹침":
            if mark not in t:
                warn.append("%s 항목이 출력에 없음 — 검사기를 축약해 돌린 것 아닌가" % mark)
            else:
                n = _sum(r"%s\s*겹침(?:위험)?\s*(\d+)" % mark)
                if n:
                    bad.append("%s SQUEEZE 겹침 %d건" % (mark, n))
        elif how == "❌":
            if re.search(mark + r"[^\n]*❌", t):
                bad.append("%s %s" % (mark, why))
        elif how == "끝수":
            n = _sum(mark + r"[^\n]*?(\d+)(?:개|건)\s*$")
            if n:
                (bad if level == "차단" else warn).append("%s %s — %d건" % (mark, why, n))
        elif how == "이름수치":
            # ⑱ 전용 — 두 수치를 이름으로 읽는다. **차단하지 않는다** (회차 B-1)
            n18 = _sum(r"⑱ 강조 판정 —[^\n]*?비율 경보\s*(\d+)\s*건")
            if n18:
                warn.append("⑱ 볼드 비율이 경보 범위 밖 %d건 — 결재자가 3초에 집어야 할 것만 남았는가" % n18)
            o18 = _sum(r"⑱ 강조 판정 — 절반 초과 문단\s*(\d+)\s*개")
            if o18:
                warn.append("⑱ 절반 넘게 볼드인 문단 %d개 — 라벨만 남기면 강조가 산다" % o18)
            # ★ 2026-09-19 — 위치 판정도 **경고**다. 볼드는 자유이고(도면 0 §4) 내부
            #   머리행을 완전히 가리지 못하므로, 차단으로 올리면 정상 표를 막는다.
            c18 = _sum(r"⑱ 볼드 위치 — 혼재 열 \d+개 · 내릴 셀\s*(\d+)\s*개")
            if c18:
                warn.append("⑱ 열 안에서 볼드가 갈린 셀 %d개 — 어느 한 행만 뜬금없이 굵다 "
                            "(E.autofix_table_bold 로 내린다)" % c18)
    for ln in t.splitlines():
        if "❌" in ln and not re.match(r"^\s*[①⑨⑭㉗㉘㉙ⓛ]", ln):
            warn.append("❌ " + ln.strip()[:70])
        elif re.match(r"^\s*ⓛ ⚠", ln):                  # 분량 경고 — 막지 않고 보인다 (3.1)
            warn.append(ln.strip()[:110])
    return (not bad), bad, warn


# 검사표(CHECKS) 밖이지만 사용자 예외(`allow`)로 넘길 수 있는 차단 — 기호: 뜻
EXTRA_ALLOW = {"ⓓ": "공문 ↔ 붙임 예산표 비목·세목 이름 (⑤ⓓ)",
               "ⓡ": "기준본이 `pick` 후보 목록 밖 (게이트 ②)",
               "ⓧ": "독자 대조에 ❌ 칸이 남았는데 사용자가 그대로 두라 했다 (게이트 ⑦)"}


def gate_5_대조(task):
    t = _txt(task, "5-대조.md")
    if t is None:
        return False, ["`5-대조.md` 없음 — ⑤ 대조를 안 돌렸다"], []
    ok, bad, warn = judge_5_대조(t)
    try:
        import proof
        _al = proof.allowed(task, "ⓓ")
    except Exception:
        _al = None
    if _al:
        warn += ["사용자 예외로 넘김 — %s · 사용자: 「%s」" % (b, _al.get("words", "")) for b in bad if b.startswith("ⓓ")]
        bad = [b for b in bad if not b.startswith("ⓓ")]
    # ★ 2026-11-09 — 흡수한 손질본이 있는데 only_doc 이 남았으면 「원고를 손질본에 맞추는」 할 일(absorb ②)을 건너뛴 것이다
    try:
        import proof
        if proof.load(task)["absorb"] and any(b.startswith("only_doc") for b in bad):
            bad = [b + " · 손질본을 흡수했다면 원고의 해당 절을 손질본에 맞춘다(`textdiff` · absorb 할 일 ②)"
                   if b.startswith("only_doc") else b for b in bad]
    except Exception:
        pass
    _b, _w = _cover(task, "5-대조.md", "대조", "verify <과업>")
    bad, warn = bad + _b, warn + _w
    # ★ ⓒ 근거 대조 (2026-11-08 신설) — 배턴이 아니라 판정을 담은 작업 파일이다.
    #   요약 줄이 아니라 **표를 센다** — 판정 칸을 손으로 채운 뒤 다시 돌리지 않아도 맞게.
    import cite
    ct = _txt(task, cite.NAME)
    b2, w2 = cite.judge(ct)
    bad, warn = bad + b2, warn + w2
    if ct is not None:
        try:
            cm = os.path.getmtime(baton.path(task, cite.NAME))
            # ★ 판정 대상 최종층만 — 수신 사본은 근거 대조가 재지 않으므로 「잰 대상에 없음」으로 세지 않는다 (2.32.3 시험)
            import proof as _pf0
            outs = [os.path.join(task, r) for r in _pf0.judged(task) if "/" not in r or r.startswith(ATTACH + "/")]
            import proof as _pf
            _got = _pf.fps(ct)
            if _got:                          # ★ 내용 지문으로 — 같은 내용을 다시 지은 것은 바뀐 것이 아니다 (2.32.3)
                _chg = [p for p in outs if proof_rel(task, p) in _got and not _pf.same(p, _got[proof_rel(task, p)])]
                _chg += [p for p in outs if proof_rel(task, p) not in _got]
            else:
                _chg = [p for p in outs if os.path.getmtime(p) > cm + 2]
            if _chg:
                warn.append("근거 대조 뒤에 산출물이 바뀌었다 — `verify` 를 다시 돌려 근거 표를 새로 잰다")
        except OSError:
            pass
    return (not bad), bad, warn


def proof_rel(task, p):
    return os.path.relpath(os.path.abspath(p), os.path.abspath(task)).replace(os.sep, "/")


def judge_5_대조(t):
    """`5-대조.md` **본문만** 받아 판정한다 — 파일에서 떼어 놓아야 자기 테스트가 먹인다.

    (도면 0 §3-①의 함정 — 「잴 수 있다」와 「재고 있다」는 다르다.
     판정 함수를 부를 수 없으면 그 판정이 도는지 아무도 증명하지 못한다.)
    """
    bad, warn = [], []
    hits = re.findall(r"원고에 없는데 문서에 있음\s*(\d+)", t) or \
        re.findall(r"only_doc\D{0,12}(\d+)", t)
    if not hits:
        bad.append("only_doc 수치가 없음 — ⑤ⓑ를 안 돌렸거나 결과를 안 적었다")
    else:                                     # ★ 산출물마다 한 줄 — 전부 더한다 (합본 배턴)
        n = sum(int(x) for x in hits)
        if n:
            bad.append("only_doc %d줄 — 원고에 없는 문장이 문서에 있다 (복제원 잔재는 ④)" % n)

    # ★ 2026-11-09 — 「원고에 있는데 문서에 없음」(지운 줄)도 보인다. 대조가 짧은 문서 줄에 속아 늘 0줄이었다
    #   (verify.compare 고침). 지운 것이 맞으면 원고에서도 지워 원고가 정본으로 남게 한다 — 메모 줄이 섞일 수 있어 경고
    om = re.findall(r"원고에 있는데 문서에 없음\s*(\d+)", t)
    if om and sum(int(x) for x in om):
        warn.append("원고에 있는데 문서에 없는 줄 %d — 지운 것이면 원고에서도 지운다(원고가 정본). 지울 것이 아니었으면 문서에 되살린다"
                    % sum(int(x) for x in om))

    # ── ⓐ 원고 자체 (2026-08-16 신설 · 도면 4 회차 A-2) ──────────────
    # 셋 다 `verify.py` 에 코드가 있는데 아무도 안 부르던 것들이다.
    # ★ 수치가 **없으면 막는다.** 경고로 두면 ⓐ 를 안 돌린 배턴이 exit 0 을 받는다 —
    #   실제로 `verify <과업> <파일>` 길에서 그렇게 새어 나갔다 (2026-08-16 회차 A 리뷰).
    #   옛 배턴이면 `verify` 를 한 번 다시 돌리면 된다. 값싼 일이다.
    an = re.findall(r"붙임 대조 —[^\n]*?어긋남\s*(\d+)\s*건", t)
    if not an:
        bad.append("붙임 줄 대조를 안 돌렸다 — `verify` 를 다시 돌린다 (옛 배턴이거나 ⓐ 를 건너뛰었다)")
    elif sum(int(x) for x in an):
        bad.append("붙임 줄 ↔ `붙임문서/` 어긋남 %d건 — ① 이 「가장 자주 틀린다」고 적은 자리다"
                   % sum(int(x) for x in an))
    od = re.findall(r"붙임 대조 —\s*폴더에만\s*(\d+)\s*건", t)
    if od and sum(int(x) for x in od):
        warn.append("붙임문서 폴더에만 있는 파일 %d건 — 일부러 안 붙인 것인지 본다"
                    % sum(int(x) for x in od))
    pt = re.findall(r"붙임 대조 —[^\n]*?표기 다름\s*(\d+)\s*건", t)
    if pt and sum(int(x) for x in pt):
        warn.append("붙임 줄과 파일명의 표기가 다른 것 %d건" % sum(int(x) for x in pt))

    # ★ ⓓ 공문 ↔ 붙임 예산표 (2026-11-09) — 같은 금액 행의 비목·세목 이름이 다르면 결재선에서 반려된다.
    #   어느 쪽이 맞는지는 코드가 모른다 — 차단하고 사용자에게 묻는다. 일부러 다르게 둔 것이면 `allow ⓓ`
    bd = re.findall(r"예산표 대조 —[^\n]*?세목 다름\s*(\d+)\s*건\s*·\s*비목 다름\s*(\d+)\s*건", t)
    if bd and sum(int(a) + int(b) for a, b in bd):
        bad.append("ⓓ 공문과 붙임의 예산표 이름이 다르다 — 세목 %d건 · 비목 %d건. 어느 쪽이 맞는지 사용자에게 묻고 맞춘다"
                   % (sum(int(a) for a, _ in bd), sum(int(b) for _, b in bd)))

    # ★ 요일은 **원고**의 것이라 차단한다 — 산출물의 요일(검사 ㉑)은 복제원에서
    #   물려받았을 수 있어 경고지만, 원고는 우리가 쓴 문장이라 오탐 여지가 없다.
    #   (도면 1 §2 「㉑을 차단으로 올릴까」의 망설임은 이렇게 갈린다)
    wd = re.findall(r"요일 검사:\s*\d+건 중\s*(\d+)건 불일치", t)
    if not wd:
        bad.append("원고 요일 검사를 안 돌렸다 — `verify` 를 다시 돌린다")
    elif sum(int(x) for x in wd):
        bad.append("원고의 요일이 실제와 다른 것 %d건 — 결재선에서 바로 보인다"
                   % sum(int(x) for x in wd))
    return (not bad), bad, warn


def gate_6_렌더(task):
    t = _txt(task, "6-렌더.txt")
    if t is None:
        return False, ["`6-렌더.txt` 없음 — `render <과업>` 으로 한글에서 열어 본다. "
                       "한글이 없는 환경이면 그 사실이 기록으로 남는다 (⑤ §5)"], []
    ok, bad, warn = judge_6_렌더(t)
    b2, w2 = _cover(task, "6-렌더.txt", "렌더", "render <과업>")
    bad, warn = bad + b2, warn + w2
    # ★ 「쪽 이미지를 눈으로 본다」를 기록으로 — 쪽마다 소견 한 줄이 장부에 있어야 한다 (2026-11-08)
    if "환경상 불가" not in t:
        import proof
        for r in proof.judged(task):                  # 수신 사본은 소견을 요구하지 않는다 (2.30.2)
            p = os.path.join(task, r)
            if not proof.same(p, proof.fps(t).get(r)):
                continue                              # 렌더가 안 됐거나 낡았다 — 위에서 이미 막았다
            sh = {proof.sha16(p), proof.cfp(p)}       # 옛 판은 바이트 지문, 2.32.2 는 내용 지문으로 적었다
            n = proof.pages_in_render(t, r)
            if not n:
                # ★ 3.2 — 렌더가 쪽 이미지를 하나도 못 만들었다(확인 못 함 등). 볼 그림이 없는데 소견을 요구하면
                #   있지도 않은 그림의 소견을 지어내게 된다 — 요구하지 않고 사용자 확인으로 넘긴다
                warn.append("쪽 이미지가 없어 눈으로 보지 못했다 — %s. `render` 를 다시 돌리거나 사용자에게 한글로 열어 "
                            "확인해 달라고 구체적으로 청한다(무엇을 볼지)" % r)
                continue
            rec = proof.seen_for(task, r, sh)
            if not rec:
                # ★ 2026-11-09 — 이름 앞 20자는 공문·붙임이 같은 제목을 쓰면 여럿에 걸렸다. 과업 기준 경로를 통째로 준다
                bad.append("렌더 이미지를 본 기록이 없다 — %s (%d쪽). 쪽 이미지를 Read 로 열고 "
                           "`seen <과업> \"%s\" \"1쪽: …\"` 로 쪽마다 한 줄" % (r, n, r))
            elif len(rec.get("notes", [])) < n:
                bad.append("렌더 소견이 %d쪽 중 %d쪽뿐 — %s" % (n, len(rec.get("notes", [])), r))
    return (not bad), bad, warn


def judge_6_렌더(t):
    """`6-렌더.txt` **본문만** 받아 판정한다 (judge_5_대조 와 같은 이유 — 자기 테스트가 먹인다).

    차단: 렌더 요약 줄 없음 · 열림 실패 · 판 사이 쪽 수 다름.
    경고: 환경상 불가(코워크 등) · 판 사이 줄 왼쪽 끝 어긋남 · 내어쓰기 어긋남(한 판 안) · 확인 못 함(시간 초과·한글 기동 실패).
    """
    bad, warn = [], []
    rows = re.findall(r"렌더 요약 — (.+)", t)
    if not rows:
        return False, ["렌더 요약 줄이 없다 — `render` 를 다시 돌린다"], []
    if any("환경상 불가" in r for r in rows):
        warn.append("이 환경에서는 한글로 열어 보지 못했다 — 사용자 PC 가 연결된 세션이면 PC 에서 `render` 를 "
                    "돌린다(ref-env.md §4). 아니면 사용자에게 한글(2020 이상)로 열어 "
                    "확인해 달라고 구체적으로 청한다 (③ §3-2)")
    n = lambda k: sum(int(x) for r in rows for x in re.findall(k + r"\s*(\d+)", r))
    if n("열림 실패"):
        bad.append("한글에서 열리지 않는 산출물 %d건" % n("열림 실패"))
    if n("쪽 수 다름"):
        bad.append("판(2020·최신)마다 쪽 수가 다른 산출물 %d건 — 쪽 경계가 판마다 다르다" % n("쪽 수 다름"))
    if n("왼쪽 끝 어긋남"):
        warn.append("판마다 들여쓰기가 다르게 그려진 줄 %d — 검사 ㉛ 을 보고 두 판 이미지를 나란히 연다"
                    % n("왼쪽 끝 어긋남"))
    if n("내어쓰기 어긋남"):
        warn.append("글머리 문단 내어쓰기 어긋남 %d — 넘어간 줄이 첫 줄 본문과, 또는 같은 단계 글머리끼리 시작이 2px 넘게 다르다. "
                    "6-렌더.txt 의 ⚠ 쪽을 열어 보고, 편집 코드에 `E.align_hangs()` 를 넣어 다시 짓는다 (ref-engine §내어쓰기)"
                    % n("내어쓰기 어긋남"))
    if n("확인 못 함"):
        warn.append("한글로 확인하지 못한 판 %d — 대화상자·기동 실패. 사용자 확인으로 넘긴다" % n("확인 못 함"))
    return (not bad), bad, warn


def reader_table(t):
    """`7-독자.md` 「대조」 표 → [{칸, 원고 답안, 판정, 다음}] (머리에 「칸」·「판정」이 있는 표)."""
    m = re.search(r"^##\s*대조[^\n]*$(.*?)(?=^##\s|\Z)", t or "", re.S | re.M)
    if not m:
        return None
    rows, idx = [], None
    for line in m.group(1).splitlines():
        s_ = line.strip()
        if not (s_.startswith("|") and s_.endswith("|")):
            idx = None
            continue
        cells = [c.strip() for c in s_[1:-1].split("|")]
        if idx is None:
            col = {}
            for i, c in enumerate(cells):
                for key in ("칸", "원고", "판정", "다음"):
                    if key in c and key not in col:
                        col[key] = i
            if "칸" in col and "판정" in col:
                idx = col
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append({k: (cells[i] if i < len(cells) else "") for k, i in idx.items()})
    return rows


def judge_7_독자(t, who, cov, ack, answered, strict=True, allow_x=False):
    """게이트 ⑦ — 파일을 열지 않는 순수 함수 (도면 9 §6-4 · 자기 테스트가 직접 먹인다).

    t        — `7-독자.md` 본문 또는 None
    who      — 원고 「읽는 사람」 사전(judge_who) 또는 None
    cov      — (빠진 산출물, 바뀐 산출물) — 7-독자.md 의 지문 ↔ 지금 최종층
    ack      — proof.ack_state(task, "reader")[0]
    answered — 새 세션 독자 답을 `answer` 로 옮긴 기록이 그 회차에 있다
    """
    bad, warn = [], []
    B = bad if strict else warn
    if t is None:
        B.append("`7-독자.md` 없음 — 산출물이 다 되면 독자 확인: `dispatch <과업> reader` (⑤ §6)")
        return bad, warn
    miss, changed = cov or ([], [])
    ans = reader_kv(t)
    if any(ans.get(k) for k in READER_KEYS):
        # ★ 독자 확인을 한 과업은 시행일 전이어도 ⑦ 을 다 엄격하게 — 대조 미판정·❌ 남음이 ⚠ 로 내려가
        #   「통과」 영수증이 나갔다 (2.32.2 시험). 시행일은 「독자 확인을 안 한 옛 과업」을 위한 것이다
        B = bad
    if miss or changed:
        # ★ 독자 확인을 이미 한 과업(독자 답이 있다)이면 시행일 전이어도 막는다 — 옛 판을 본 독자 확인으로 「통과」가 나갔다 (2.32.1 시험)
        B.append(
            "독자가 본 뒤 산출물이 바뀌었다 — %s. `dispatch <과업> reader` 를 다시 (지금 판을 본 독자 확인이 아니다)"
            % " · ".join((miss + changed)[:3]))
    empty = [k for k in READER_KEYS if not ans.get(k)]
    if empty:
        B.append("「독자 답」이 비었다 — %s. 독자 에이전트가 쪽 이미지만 보고 쓴다 (메인이 쓰지 않는다)" % " · ".join(empty))
    if ack == "맞음":
        pass
    elif answered:
        warn.append("독자 답은 새 세션에서 사용자가 옮겨 왔다(`answer`) — 서브에이전트가 없는 길")
    elif ack == "다름":
        B.append("독자 지시문이 dispatch 뒤에 바뀌어 넘어갔다(ack 지문 다름) — `dispatch <과업> reader` 를 다시")
    else:
        B.append("독자가 지시문을 받았다는 기록(ack)이 없다 — 독자의 첫 일은 `ack <과업> reader`, "
                 "서브에이전트가 없으면 `answer <과업>`")
    rows = reader_table(t)
    if rows is None:
        B.append("「대조」 표가 없다 — 칸마다 원고 답안 ↔ 독자 답을 메인이 판정한다")
        return bad, warn
    got = {r.get("칸", "").strip(): r for r in rows}
    left = []
    for k in READER_KEYS:
        r = got.get(k)
        mark = (r or {}).get("판정", "").strip()
        if not r or mark not in ("✅", "❌"):
            B.append("「대조」 미판정 — %s (✅ 또는 ❌)" % k)
            continue
        a = ans.get(k, "")
        # ★ 원고 답안 — 원고 「읽는 사람」 절이 정본이고, 그 절이 없는 옛 과업은 「대조」 표의 원고 답안 칸을 본다
        #   (2.32.3 시험: 「읽는 사람」 절 없는 기결재 과업이 대조 표의 「해당 없음」을 못 봐 ❌)
        w = (who or {}).get(k, "") or (r.get("원고") or "")
        # ★ 「찾지 못함」은 앞에 말이 붙어도 잡는다(「…는 찾지 못함」) — startswith 로는 놓쳤다 (2.30.1 시험)
        # ★ 그러나 찾은 자리(「있음 (2쪽)」)를 함께 적고 곁말로 「…는 찾지 못함」이면 찾은 것이다 (2.32.1 시험)
        if mark == "✅" and not_found(a) and NA not in w:
            B.append("「대조」 %s — 독자가 「찾지 못함」인데 ✅ — 원고 답안이 「해당 없음」일 때만 ✅ 다" % k)
        if mark == "❌":
            left.append(k)
    if left:
        msg = "독자 대조 ❌ %s — 서식이 아니라 원고·구성 층이다. 원고로 되돌리거나(`baton revert 1-원고.md`) 사용자가 그대로 두라 하면 `allow <과업> ⓧ \"<말>\"`" % " · ".join(left)
        (warn if allow_x else B).append(msg + (" · 사용자 예외 있음" if allow_x else ""))
    return bad, warn


_CLAUSE = re.compile(r"\s+[—–-]\s+|—|;|\s/\s|\n")


def not_found(a):
    """독자 답 한 칸이 「못 찾았다」인가 — **첫 마디**(— · ; · / · 줄바꿈 앞)에 「찾지 못함」이 있다 (2.32.3).

    「찾지 못함 — …만 적혀 있음 (근거 1쪽)」 = 못 찾음(본말) · 「있음 (1쪽) — …는 찾지 못함」 = 찾음(곁말).
    ★ 2.32.2 는 「있음」·「N쪽」이 칸 어디에든 있으면 찾음으로 봐서 본말 「찾지 못함」에 붙은 근거 쪽까지 통과시켰다.
    """
    a = (a or "").strip()
    if NOT_FOUND not in a:
        return False
    return NOT_FOUND in _CLAUSE.split(a, 1)[0]


def reader_kv(t, head="독자 답"):
    """「독자 답」 절 → {칸: 값} — 여러 줄 값을 받는다 (2.32.2).

    ★ 2.32.1 시험 — 독자가 멈칫을 두 줄로 썼는데 첫 줄만 `7-독자.md` 로 옮겨졌다. 다음 칸 줄이 오기 전까지의 줄
      (들여 쓴 줄 · `- ` 줄 · 같은 칸을 한 번 더 쓴 줄)은 앞 칸의 이어진 값이다.
    """
    m = re.search(r"^##\s*%s(?![가-힣])[^\n]*$(.*?)(?=^##\s|\Z)" % re.escape(head), t or "", re.S | re.M)
    if not m:
        return {}
    keys = READER_KEYS + ("멈칫",)
    out, cur = {}, None
    for ln in m.group(1).splitlines():
        mm = re.match(r"^\s*[-*]?\s*\**([가-힣 ]{1,8}?)\**\s*[:：]\s*(.*?)\s*$", ln)
        if mm and mm.group(1).strip() in keys:
            cur = mm.group(1).strip()
            v = "" if _PLACEHOLDER.match(mm.group(2).strip()) else mm.group(2).strip()
            out[cur] = (out[cur] + "\n" + v).strip("\n") if out.get(cur) and v else (out.get(cur) or v)
            continue
        v = ln.strip()
        if cur and v and not v.startswith("<!--"):
            out[cur] = (out.get(cur, "") + "\n" + v).strip("\n")
    return out


def fill(template, values):
    """지시문 틀의 `{{키}}` 를 채운다 — 못 채운 자리는 그대로 남겨 눈에 띄게."""
    out = template
    for k, v in values.items():
        out = out.replace("{{%s}}" % k, v)
    return out


def reader_skeleton(task, n, view, who):
    """`7-독자.md` 틀 — 「독자 답」 자리표 · 「대조」 표(원고 답안은 코드가 원고에서 옮겨 둔다) · 지금 산출물 지문."""
    import proof
    who = who or {}
    L = ["<!-- 독자 확인 · reader-%d · %s · 본 것: %s -->" % (n, baton.now(), view), "",
         "## 독자 답                              ← 독자가 쓴다 · 쪽 이미지만 보고 · 못 찾으면 「찾지 못함」"]
    L += ["%s: (독자가 쓴다)" % k for k in READER_KEYS]
    L += ["멈칫: (독자가 쓴다 — 어디서 왜, 한두 곳)", "",
          "## 대조                                 ← 메인이 쓴다 · 원고 「읽는 사람」 ↔ 독자 답",
          "| 칸 | 원고 답안 | 판정 | 근거·다음 |", "|---|---|:---:|---|"]
    L += ["| %s | %s |  |  |" % (k, (who.get(k) or "").replace("|", "/")) for k in READER_KEYS]
    L += ["", "판정 — ✅ 독자가 원고 답안과 같은 것을 찾았다 · ❌ 못 찾았거나 다르게 읽었다.",
          "원고 답안이 「해당 없음」이고 독자가 「찾지 못함」이면 ✅. ❌ 는 서식이 아니라 원고·구성 층이다.", "",
          proof.fp_lines(task, [os.path.join(task, r) for r in proof.judged(task)]), ""]
    return "\n".join(L)


def reader_answer_path(task, n):
    """독자가 쓰는 답 파일 — `_작업/_지시/reader-{n}-답.md`. 독자는 `7-독자.md`(원고 답안이 든)를 보지 않는다 (2.30.2)."""
    return os.path.join(task, baton.WORK, "_지시", "reader-%d-답.md" % n)


def reader_answer_skeleton(n):
    return "\n".join(["# 독자 답 — reader-%d" % n, "",
                      "## 독자 답                              ← 독자가 쓴다 · 받은 것만 보고 · 못 찾으면 「찾지 못함」"]
                     + ["%s: (독자가 쓴다)" % k for k in READER_KEYS]
                     + ["멈칫: (독자가 쓴다 — 어디서 왜, 한두 곳)", ""])


def sync_reader_answers(task):
    """독자 답 파일(그 회차) → `7-독자.md` 「독자 답」. 다섯 칸이 다 찼을 때만, 달라졌을 때만 쓴다. 옮겼으면 True.

    ★ `answer`(새 세션 · 사용자가 옮김)는 `7-독자.md` 에 바로 쓴다 — 그때 답 파일은 자리표라 건드리지 않는다.
    """
    import proof
    d = proof.last(task, "dispatch", "reader")
    rp = baton.path(task, READER)
    if not d or not os.path.isfile(rp):
        return False
    ap = reader_answer_path(task, d.get("n") or 1)
    if not os.path.isfile(ap):
        return False
    kv = reader_kv(io.open(ap, encoding="utf-8").read())
    if any(not kv.get(k) for k in READER_KEYS):
        return False
    t = io.open(rp, encoding="utf-8").read()
    cur = reader_kv(t)
    if all(cur.get(k) == kv.get(k) for k in READER_KEYS + ("멈칫",)):
        return False
    with io.open(rp, "w", encoding="utf-8", newline="\n") as f:
        f.write(set_reader_answers(t, kv))
    return True


def set_reader_answers(t, kv):
    """`7-독자.md` 「독자 답」 절을 kv 로 갈아 끼운다(없는 키는 자리표). 절이 없으면 맨 앞에 넣는다."""
    def _v(x):                                   # 여러 줄 값 — 둘째 줄부터 들여 쓴다(reader_kv 가 다시 읽는다)
        return "\n  ".join((x or "").splitlines())
    body = "\n".join(["%s: %s" % (k, _v(kv.get(k)) or "(독자가 쓴다)") for k in READER_KEYS] +
                     ["멈칫: %s" % (_v(kv.get("멈칫")) or "(독자가 쓴다 — 어디서 왜, 한두 곳)"), ""])
    m = re.search(r"^(##\s*독자 답[^\n]*\n)(.*?)(?=^##\s|\Z)", t, re.S | re.M)
    if not m:
        return "## 독자 답\n" + body + "\n" + t
    return t[:m.start(2)] + body + "\n" + t[m.end(2):]


def gate_7_독자(task):
    """게이트 ⑦ 독자 확인 (2.30) — 시행일 전 원고의 과업은 ⚠ 로만."""
    import proof
    try:
        sync_reader_answers(task)                # 독자 답 파일 → 7-독자.md (2.30.2)
    except Exception:                            # noqa: BLE001 — 게이트가 옮기기 때문에 죽으면 안 된다
        pass
    t = _txt(task, READER)
    kv, _e = judge_who(_txt(task, "1-원고.md") or "")
    cov = proof.coverage(task, t) if t is not None else None
    st_, d_, _a = proof.ack_state(task, "reader")
    answered = bool(d_) and any(x.get("n") == d_.get("n") for x in proof.load(task).get("answer", []))
    b, w = judge_7_독자(t, kv, cov, st_, answered, strict=_since(task, "1-원고.md", "2.30"),
                       allow_x=bool(proof.allowed(task, "ⓧ")))
    _wd = proof.where_differs(d_, _a)
    if _wd:
        w.append("독자 에이전트가 메인과 다른 자리에서 받았다(%s) — 같은 컴퓨터에서 띄운다" % _wd)
    return (not b), b, w


GATES = [
    ("① 원고", "1-원고.md", gate_1_원고),
    ("② 판단", "2-판단.md", gate_2_판단),
    ("③ 진단", "3-진단.txt", gate_3_진단),
    ("④ 편집", "4-편집로그.md", gate_4_편집),
    ("③ 검사", "3-검사.txt", gate_3_검사),
    ("⑤ 대조", "5-대조.md", gate_5_대조),
    ("⑥ 렌더", "6-렌더.txt", gate_6_렌더),
    ("⑦ 독자", READER, gate_7_독자),           # 2.30 — 작업 파일. 마지막 칸이라 앞 단계가 다 돼야 의미가 있다
]


def gate(task):
    """단계마다 통과 조건을 코드가 판정한다. 최종 확인은 사람 몫 (개선안 §8-2·§8-3)."""
    out = []
    for title, name, fn in GATES:
        exists = os.path.isfile(baton.path(task, name))
        ok, bad, warn = fn(task)
        out.append({"stage": title, "baton": name, "exists": exists, "ok": ok, "bad": bad, "warn": warn})
    info = parse_label(os.path.basename(os.path.abspath(task)))
    return {
        "task": task,
        "gates": out,
        "janjae": janjae_scan(task) if info and info.get("kind") == "결재건" else [],
        "stale": baton.stale(task),
        "human": (("서식·렌더와 독자 확인(⑦)을 통과했다 — 그래도 최종은 사용자가 한글에서 열어 확인한다 (⑤ §5·§6)")
                  if all(x["ok"] for x in out) and any(x["baton"] == READER and x["exists"] for x in out) else
                  ("서식·렌더까지는 코드가 판정한다. 읽히는지는 ⑦ 독자 확인이 본다 — 「됐습니다」는 「통과」 영수증에만 "
                   "붙이고, 최종은 사용자가 한글에서 확인한다 (③ §7 · ⑤ §5·§6)")),
    }


# ── 라우팅 (개선안 §4-A) ────────────────────────────────────────────
def _norm(s):
    return re.sub(r"[\s·,()\[\]「」'\"]+", "", s).lower()


def route(root, query="", open_only=True):
    """과업 이름 한 마디 → 후보 과업과 이번 세션에서 할 구간.

    표현은 자유다 — 「행사 참가 이어서」 「행사 참가 계획」 전부 같은 것을 가리킨다.
    """
    q = _norm(query)
    cands = []
    for row in progress(root):
        if open_only and row["state"] == "기결재":
            continue
        if row["kind"] not in ("결재건", None):
            continue
        hay = _norm(row["rel"])
        score = 0
        if q:
            if q in hay:
                score = 100
            else:
                # 두 글자씩 끊어 겹치는 정도
                grams = {q[i:i + 2] for i in range(len(q) - 1)} or {q}
                score = int(100.0 * sum(1 for g in grams if g in hay) / len(grams))
            if score < 40:
                continue
        cands.append((score, row))
    # 점수 → 진행 중인 것(배턴이 있는 쪽) → 경로 순. 「이어서」는 대개 진행 중인 것을 가리킨다
    cands.sort(key=lambda x: (-x[0], 0 if x[1]["batons"] else 1, x[1]["rel"]))
    return [dict(r, score=s) for s, r in cands]


def section_of(task):
    """이 과업이 지금 서 있는 구간과 다음 구간 (§4-B)."""
    have = set(baton.have(task))
    done, cur = [], None
    for sec in SECTIONS:
        if all(b in have for b in sec["batons"]):
            done.append(sec["key"])
        elif cur is None:
            cur = sec
    return {"done": done, "next": cur, "have": sorted(have)}


# ── 자기 테스트 (개선안 §4-A) ──────────────────────────────────────
# ── 바깥 계약 — 세트 밖 도구가 import 해서 쓰는 이름 (⓪ §16-7) ─────────────
#   작업 폴더의 `_대시보드/`(대시보드_갱신.py · 대시보드_서버.pyw)와 `_메일 접수/` 루틴이
#   이 이름들을 부른다. 바꾸거나 지우면 바깥 도구가 **조용히** 멈춘다 — 자기 테스트가 막는다.
#   progress() 한 줄의 열쇠(step·batons·state·rel …)와 「5-대조.md」를 상신 준비로 보는 것도 계약이다.
CONTRACT = {
    "filing": ["parse_label", "progress", "submits", "find_root", "set_dir"],
    "registry": ["load", "path", "status"],
    "milestone": ["scan"],
}
CONTRACT_BATONS = ["0-공간.md", "1-원고.md", "3-검사.txt", "5-대조.md"]
CONTRACT_CLI = ["approve", "status", "route", "gate"]
CONTRACT_ROW = ("path", "rel", "label", "project", "state", "kind", "seq", "title", "step", "batons", "flags")


def selftest(root, full=False):
    """실행 첫머리에 돌린다. 실폴더에서 파싱과 세기가 도는지 확인한다.

    full — 합성 작업 루트를 짓는 무거운 시험까지 (`selftest --full` · 도면 9 §9-3).
           모든 명령 앞의 조용한 자기 테스트에는 넣지 않는다 — 모든 명령이 느려진다.

    ok   통과 — 조용한 모드에서는 안 찍는다
    fail 실패 — 뒤 결과를 믿지 말라고 막는다
    warn ★ **막지는 않고 늘 찍는다.** 「고쳤는데 안 묶었다」 같은, 일을 막으면 안 되지만
         모르고 지나가서도 안 되는 것 (_개선 #183 — 코드의 출력은 건너뛰어지지 않는다)
    """
    ok, fail, warn = [], [], []

    cases = [
        ("2. 참가 계획(안)[○○사업 미결재]", dict(seq="2", title="참가 계획(안)", project="○○사업", state="미결재")),
        ("1-1. 1라운드 변경 운영계획(안)[△△사업 기결재]",
         dict(seq="1-1", title="1라운드 변경 운영계획(안)", project="△△사업", state="기결재")),
        ("6. 중간 평가위원회 구성·개최[△△사업 미결재]",
         dict(seq="6", title="중간 평가위원회 구성·개최", project="△△사업", state="미결재")),
        ("14-2. 14회차 운영 결과보고[○○사업 미결재]",
         dict(seq="14-2", title="14회차 운영 결과보고", project="○○사업", state="미결재")),
        ("부수자료[○○사업 제작]", dict(seq=None, title="부수자료", project="○○사업", source="제작")),
    ("제작자료[○○사업]", dict(seq=None, title="제작자료", project="○○사업", source="제작")),
    ("수신자료[주관사]", dict(seq=None, title="수신자료", project="주관사", source="수신")),
    ("지출증빙[업체]", dict(seq=None, title="지출증빙", project="업체", source="수신")),
        ("1. 운영 계획(안)[주관사 수신]", dict(seq="1", title="운영 계획(안)", project="주관사", source="수신")),
    ]
    for name, want in cases:
        got = parse_label(name)
        if got is None:
            fail.append("파싱 실패: %s" % name)
            continue
        diff = {k: (want[k], got.get(k)) for k in want if got.get(k) != want[k]}
        (fail if diff else ok).append("%s %s" % ("파싱" if not diff else "파싱 어긋남", name) + (" %s" % diff if diff else ""))
    for name in ("공문 레퍼런스", "붙임문서 레퍼런스", "그냥 폴더"):
        if parse_label(name) is not None and not is_ref_dir(name):
            fail.append("결재 건이 아닌 폴더를 결재 건으로 봄: %s" % name)
    ok.append("레퍼런스·무라벨 폴더 걸러짐")
    _date_label = parse_label("홍보물 시안[260820]")
    if _date_label and _date_label["kind"] == "미상":
        ok.append("날짜 등 어휘 밖 라벨은 오류 판정이 아니라 재라벨링 대상으로 잡는다")
    else:
        fail.append("날짜 라벨을 재라벨링 대상으로 잡지 못한다")

    # ★ 꼬리 공백·꼬리 점 — 지울 수 없는 이름을 짓지도, 놓치지도 않는가 (2026-08-23)
    #   실사고: `_to_delete/` 안 두 곳이 탐색기로 안 지워져 「이 PC 문제」로 오해했다.
    _tail_cases = [("빈작업_4. 서류 접수 ", "빈작업_4. 서류 접수"),
                   ("_작업메모_○○사업 ", "_작업메모_○○사업"),
                   ("보고서.", "보고서"),
                   ("1. 운영 계획(안)[○○사업 미결재]", "1. 운영 계획(안)[○○사업 미결재]")]
    _tail_off = [(a, safe_name(a)) for a, b in _tail_cases if safe_name(a) != b]
    if _tail_off:
        fail.append("꼬리 공백·점 정규화가 어긋난다: %s" % _tail_off)
    else:
        ok.append("꼬리 공백·꼬리 점을 떼어낸다 — Windows 가 못 지우는 이름을 안 만든다")
    try:
        import shutil as _tail_shutil
        import tempfile as _tail_tempfile
        _td = _tail_tempfile.mkdtemp(prefix="gongmun_tail_")
        os.mkdir(long_path(os.path.join(_td, "꼬리공백 ")))
        _hit = tail_bad_names(_td)
        if _hit:
            os.rename(long_path(_hit[0][0]),
                      long_path(os.path.join(_td, _hit[0][1])))
            if tail_bad_names(_td):
                fail.append("꼬리 공백 이름을 개명해도 그대로 남는다 — `long_path` 를 본다")
            else:
                ok.append("꼬리 공백 폴더를 실폴더에서 잡아내고 개명한다")
        else:
            fail.append("꼬리 공백 폴더를 못 잡는다 — doctor 가 놓친다 "
                        "(`long_path` 가 abspath 로 꼬리를 잘랐을 수 있다)")
        _tail_shutil.rmtree(long_path(_td), ignore_errors=True)
    except Exception as _e:                       # noqa: BLE001
        warn.append("꼬리 공백 실폴더 회귀를 못 돌렸다 — %s" % _e)

    # ★ 최종 편철 층 회귀 — 공문은 루트, 붙임은 붙임문서/, 증빙 붙임은 PDF 한 정본.
    try:
        import shutil as _layout_shutil
        import tempfile as _layout_tempfile
        _layout = _layout_tempfile.mkdtemp(prefix="gongmun_layout_")
        os.makedirs(os.path.join(_layout, ATTACH))
        io.open(os.path.join(_layout, "결과보고.pdf"), "w", encoding="utf-8").write("body")
        io.open(os.path.join(_layout, ATTACH, "종합평가표.hwpx"), "w", encoding="utf-8").write("edit")
        io.open(os.path.join(_layout, ATTACH, "종합평가표.pdf"), "w", encoding="utf-8").write("evidence")
        _issues = janjae_scan(_layout)
        _words = "\n".join("%s %s" % row for row in _issues)
        _layout_shutil.rmtree(_layout)
        if all(word in _words for word in ("과업 루트의 PDF", "증빙성 붙임", "최종층에 함께")):
            ok.append("최종 편철 — 공문 루트·붙임 폴더·증빙 PDF 한 정본을 점검한다")
        else:
            fail.append("공문/붙임/증빙 형식 충돌을 모두 잡지 못한다")
    except Exception as _e:
        fail.append("공문/붙임 최종 편철 회귀를 못 돌렸다 — %s" % _e)

    # ★ 실폴더 — 대괄호 라벨 안의 공문을 실제로 세는가 (glob 버그 재발 감시)
    import glob as _glob
    tasks = walk_tasks(root)
    if not tasks:
        # ★ 빈 폴더는 실패가 아니다 — 새로 받은 템플릿이 정확히 이 상태다.
        #   실패로 잡으면 첫 사용자의 모든 명령이 여기서 막힌다 (실측 발견).
        ok.append("라벨 폴더 0곳 — 새 작업 폴더다. 첫 과업을 만들면 여기부터 채워진다")
    bracket = [(t, i) for t, i in tasks if "[" in os.path.basename(t)]
    checked = 0
    for t, i in bracket:
        c = count_docs(t)
        if not c["공문"]:
            continue
        checked += 1
        g = _glob.glob(os.path.join(t, "공문 *.hwpx"))
        if not g:
            ok.append("glob 이 0으로 세는 폴더에서 %d건을 셈 — %s" % (len(c["공문"]), os.path.basename(t)))
        if checked >= 3:
            break
    if bracket and not checked:
        # 공문이 아직 하나도 없는 폴더(과업만 만든 새 폴더)에서는 이 검증을 돌릴 수 없다.
        # 검증 불가 ≠ 고장 — 실패로 잡으면 새 폴더의 모든 명령이 막힌다.
        ok.append("대괄호 폴더 %d곳에 아직 공문이 없어 세기 검증은 건너뜀" % len(bracket))
    ok.append("라벨 폴더 %d곳 순회 (대괄호 %d곳)" % (len(tasks), len(bracket)))

    # 배턴 헤더 왕복
    rev, date, deps, note = baton.parse_header(
        "<!-- rev: 2 · 2026-08-15 15:40 · 앞 단계: 1-원고.md rev 2 · 반려 후 수정 -->")
    if (rev, deps.get("1-원고.md")) != (2, 2):
        fail.append("배턴 헤더 파싱 어긋남: rev=%r deps=%r" % (rev, deps))
    else:
        ok.append("배턴 rev 헤더 파싱 (앞 단계 rev 포함)")
    if baton.parse_header("<!-- rev: 1 · 2026-08-15 -->")[0] != 1:
        fail.append("앞 단계 없는 헤더 파싱 어긋남")
    # ★ 메모 안의 낱말 「Preview」의 rev 때문에 메모가 통째로 사라졌다 (2026-11-08)
    if baton.parse_header("<!-- rev: 2 · 2026-11-08 · 앞 단계: 1-원고.md rev 4 · "
                          "공문 복제원 교체 — Preview 누락 -->")[3] != "공문 복제원 교체 — Preview 누락":
        fail.append("배턴 헤더 메모가 낱말 안 rev 때문에 사라진다")
    else:
        ok.append("배턴 헤더 메모 — 낱말 안 rev(Preview)를 회차로 오인하지 않는다")

    # ★ 게이트가 **실제로 막는가** — 합성 배턴을 판정 함수에 직접 먹인다.
    #   도면 0 §3-①의 함정: `vertAlign` 이 스킬 네 곳에 있는데 코드엔 0건이었다.
    #   여기 없는 판정은 「반영」이라고 부르지 않는다.
    _clean = ("★ 원고에 없는데 문서에 있음 0줄\n"
              "붙임 대조 — 폴더에만 0건 · 표기 다름 0건 · 어긋남 0건\n"
              "   요일 검사: 15건 중 0건 불일치\n")
    for why, txt_, want in (
        ("깨끗한 대조를 통과시킨다", _clean, True),
        ("only_doc 을 막는다", _clean.replace("있음 0줄", "있음 3줄"), False),
        ("붙임 어긋남을 막는다", _clean.replace("어긋남 0건", "어긋남 2건"), False),
        ("원고 요일 오류를 막는다", _clean.replace("중 0건 불일치", "중 1건 불일치"), False),
        ("합본(산출물 2개) 수치를 합산한다", _clean + _clean.replace("있음 0줄", "있음 1줄"), False),
        # ★ ⓐ 를 건너뛴 배턴은 **막는다** — 경고로 두면 우회로가 된다 (회차 A 리뷰에서 실제로 새어 나갔다)
        ("ⓐ 를 안 돌린 배턴을 막는다", "★ 원고에 없는데 문서에 있음 0줄\n", False),
        ("붙임만 돌리고 요일을 뺀 배턴도 막는다",
         "★ 원고에 없는데 문서에 있음 0줄\n붙임 대조 — 폴더에만 0건 · 표기 다름 0건 · 어긋남 0건\n", False),
    ):
        got = judge_5_대조(txt_)[0]
        (ok if got == want else fail).append("게이트 ⑤ %s" % why)

    # ★ ① 내용 조사 (2026-11-08) — 조사했다면 출처·반영이 남는가, 판단이 읽히는가
    _rs_ok = ("## 출처\n| 1 | a | b | 2026 | https://a.example/x | y |\n| 2 | c | d | 2026 | https://b.example/y | z |\n"
              "## 원고 반영 — 어느 인사이트가\n| 인사이트 | 원고 절 | 어떻게 | 출처 # |\n|---|---|---|---|\n| i | B. 붙임 2 | j | 1 |\n")
    for why, md_, rs_, want_bad, want_dec in (
        ("조사 파일과 반영 표가 있으면 통과", "조사: 함 (1-조사.md)", _rs_ok, False, True),
        ("출처 없는 조사를 막는다", "조사: 함", "## 원고 반영\n| a | b |\n|---|---|\n| c | d |\n", True, True),
        ("「조사: 함」인데 파일 없음을 막는다", "- 조사: 함", None, True, True),
        ("「조사: 생략 — 사유」를 판단으로 읽는다", "조사: 생략 — 반려 수정", None, False, True),
        ("판단 줄 없음은 판단 안 함", "# 원고", None, False, False),
    ):
        _b, _w, _d = judge_조사(md_, rs_)
        (ok if (bool(_b) == want_bad and _d == want_dec) else fail).append("게이트 ① 조사 %s" % why)

    # ★ ⓒ 근거 대조 (2026-11-08) — 표를 직접 세는 판정이 실제로 막는가, 인용을 실제로 뽑는가
    try:
        import cite as _cite
        _h = ("근거 대조 — 인용 2건\n\n| # | 키 | 위치 | 근거 | 조항 | 판 | 받치는 수치 | 원문 | 자동 | 판정 | 출처·메모 |\n"
              "|---|---|---|---|---|---|---|---|---|---|---|\n")
        _r1 = "| 1 | aaaa | 붙임 3줄 | 「가 지침」 | 제1조 | — | — | `x` | ✅ |  |  |\n"
        _r2 = "| 2 | bbbb | 붙임 9줄 | 「나 기준」 | 제2조 | — | 30만원 ✗ | `y` | 확인 필요 | %s |  |\n"
        for why, txt_, want in (
            ("근거 대조를 안 돌린 과업을 막는다", None, False),
            ("판정 안 한 근거를 막는다", _h + _r1 + _r2 % "", False),
            ("불일치 판정을 막는다", _h + _r1 + _r2 % "불일치", False),
            ("일치 판정이면 통과", _h + _r1 + _r2 % "일치", True),
            ("확인 불가는 경고로 통과", _h + _r1 + _r2 % "확인 불가", True),
        ):
            (ok if (not _cite.judge(txt_)[0]) == want else fail).append("게이트 ⑤ⓒ %s" % why)
        _c = _cite.find_cites("※ 근거: 「○○사업 세부관리기준」(2026. 10. 11. 개정) 제9조제2항, "
                              "△△재단 「△△ 집행지침」 별표 2")
        _want = [("○○사업 세부관리기준", ("date", "2026-10-11"), ["제9조제2항"]),
                 ("△△ 집행지침", None, ["별표2"])]
        if [(c["name"], c["rev"], c["arts"]) for c in _c] == _want:
            ok.append("근거 인용 뽑기 — 이름·판·조항 (※ 줄에 둘)")
        else:
            fail.append("근거 인용 뽑기 어긋남 — %r" % [(c["name"], c["rev"], c["arts"]) for c in _c])
        _d = _cite.find_cites("※ 근거: 「2026년 ○○사업」 1기 멘토 활동 확인서 발급(○○단-2227)")
        if not (_d and _d[0]["docno"] == "○○단-2227" and not _d[0]["rule"]):
            fail.append("선행 결재 번호 인용을 못 뽑는다 — %r" % _d)
        # ★ 법제처 결과 읽기 (2026-11-08) — 이름이 정확히 같은 것만 받는가 · 백분율 ↔ 「100분의 N」
        import opendata as _od
        _sr = ("📍 정확매칭 (1건):\n1. ○○법 [현행]\n   - 법령ID: 000001\n   - MST: 123456\n"
               "   - 공포일: 20260310 / 시행일: 20260911\n   - 구분: 법률\n")
        _fb = ("[FALLBACK] 0건 → 행정규칙으로 자동 폴백.\n\n행정규칙 검색 결과 (총 1건):\n\n1. 시험○○ 집행지침\n"
               "   - 행정규칙일련번호: 2100000000001 (get_admin_rule의 id)\n   - 발령일: 20250214\n   - 구분: 지침\n")
        _h1 = _od.parse_search(_sr, "○○법")
        if _h1 and _h1["mst"] == "123456" and _h1["effect"] == "20260911" and _od.parse_search(_fb, "○○ 집행지침") is None:
            ok.append("법제처 결과 읽기 — 정확히 같은 이름만 받고 비슷한 행정규칙 폴백은 버린다")
        else:
            fail.append("법제처 결과 읽기 어긋남 — %r" % (_h1,))
        if "100분의60" in _cite.fig_variants("60%"):
            ok.append("근거 수치 — 60% ↔ 「100분의 60」 같은 값으로 본다")
        else:
            fail.append("백분율 변환 어긋남")
        _keep = os.environ.pop(_od.KEY_ENV, None)
        try:
            try:
                if _od.service_key():
                    raise _od.Unavailable("레지스트리에 키가 있다 — 이 검사는 건너뛴다")
                _od.kstartup("시험")
                fail.append("인증키 없이 K-Startup 을 불렀다 — 키 없음을 먼저 알려야 한다")
            except _od.Unavailable as _e:
                ok.append("K-Startup — 키가 없으면 부르지 않고 알린다 (%s)" % str(_e)[:24])
        finally:
            if _keep is not None:
                os.environ[_od.KEY_ENV] = _keep
        if _cite.fig_variants("30만원") >= {"300,000원", "300000원"}:
            ok.append("근거 수치 — 30만원 ↔ 300,000원 같은 값으로 본다")
        else:
            fail.append("근거 수치 변환 어긋남")
    except Exception as _e:                   # noqa: BLE001
        fail.append("근거 대조 자기 테스트가 죽었다 (%s: %s)" % (type(_e).__name__, str(_e)[:80]))

    # ★ `_설정.md` 를 코드가 정말 읽는가 (회차 A-5). 없어도 죽지 않고, 있으면 §7 을 뽑는가.
    _s = settings(root)
    if _s["path"] is None:
        ok.append("`_설정.md` 없음 — 비목 판정을 건너뛴다 (지어내지 않는다)")
    elif not _s["비목_전체"] and not _s.get("비목_원문줄"):
        # 비어 있는 것이 정상이다(남의 기관 비목이 굳지 않게) — 예산표를 지을 때 묻는다. 매 명령 알리지 않는다
        ok.append("`_설정.md` §7 비목이 비어 있다 — 예산표를 지을 때 그 사업의 비목 규정을 받거나 묻는다")
    elif not _s["비목_전체"]:
        fail.append("`_설정.md` 는 있는데 §7 비목을 하나도 못 읽었다 — 표 모양이 바뀌었나 (값이 든 줄 %d)" % _s["비목_원문줄"])
    else:
        ok.append("`_설정.md` §7 비목 %d개 · 사업 절 %d개를 코드가 읽었다"
                  % (len(_s["비목_전체"]), len(_s["비목"])))
    if settings(path=os.devnull)["path"] is not None:
        fail.append("없는 `_설정.md` 를 있다고 한다")

    # ★ `_개선.md` 상태 낱말이 넷 안인가 (회차 B-3). 넷 밖이면 세기에서 조용히 빠진다 —
    #   그 조용함이 도면 4의 첫 성적을 틀리게 했다.
    _imp = improvements(root)
    if _imp["path"] is None:
        ok.append("`_개선.md` 없음 — 세트 진도는 세지 않는다")
    elif _imp["bad"]:
        fail.append("`_개선.md` 상태 낱말이 넷(반영·대기·정정·기록) 밖인 줄 %d개 — "
                    "%s" % (len(_imp["bad"]), _imp["bad"][0][:70]))
    else:
        ok.append("`_개선.md` %d건을 코드가 셌다 (반영 %d · 대기 %d)"
                  % (len(_imp["rows"]), _imp["count"]["반영"], _imp["count"]["대기"]))

    # ── 쓰기 명령의 후보 관문 회귀 (`cli._one`) ──
    #   ① 1등이 홀로 1등이면 그것으로 간다 — 안 그러면 「행사 참가 계획」(85 대 57)도 막힌다
    #   ② 동점이 둘 이상이면 **고르지 않는다** — 엉뚱한 과업에 빌드·회수하면 되돌리기 어렵다
    _cli = sys.modules.get("cli") or sys.modules.get("__main__")
    if _cli is not None and hasattr(_cli, "_one"):
        try:
            _said = []
            _keep = _cli.out
            _cli.out = lambda *a: _said.append(" ".join(str(x) for x in a))
            try:
                _uniq = _cli._one([{"score": 85, "rel": "가"}, {"score": 57, "rel": "나"}], "q", "시험")
                _tie = _cli._one([{"score": 100, "rel": "가"}, {"score": 100, "rel": "나"}], "q", "시험")
                _none = _cli._one([], "q", "시험")
                _sole = _cli._one([{"score": 40, "rel": "가"}], "q", "시험")
            finally:
                _cli.out = _keep
            _bad = []
            if not _uniq or _uniq.get("rel") != "가":
                _bad.append("1등이 홀로 1등인데 안 골랐다")
            if _tie is not None:
                _bad.append("동점인데 골랐다")
            if _none is not None or _sole is None:
                _bad.append("없음/하나 처리가 틀렸다")
            if _bad:
                fail.append("후보 관문이 틀린다 — %s (`cli._one`)" % " · ".join(_bad))
            else:
                ok.append("후보 관문 — 홀로 1등이면 통과 · 동점이면 사람에게 (쓰기 명령 7종)")
        except Exception as _e:
            fail.append("후보 관문 시험을 못 돌렸다 — %s" % _e)

    # ── 짝 판정 회귀 — `pair_scan` 이 2026-08-19 자체 검토에서 두 번 틀린 자리 ──
    #   ① 결재번호가 다른 두 폴더를 「포함」으로 오판했다 (붙임을 공유하면 부분집합이 성립한다)
    #   ② 어느 이름이 옳은지 순회 순서대로 임의로 골라, 정본을 지움 후보로 냈다
    try:
        import shutil as _sh
        import tempfile as _tf
        _t = _tf.mkdtemp()
        os.makedirs(os.path.join(_t, "공문서 작업 세트", "_gongmun"))
        _b = os.path.join(_t, "시험 사업")
        os.makedirs(os.path.join(_b, "공문 레퍼런스"))

        def _mk(name, docs, extra=()):
            d = os.path.join(_b, name)
            os.makedirs(os.path.join(d, "붙임문서"))
            for f in docs:
                io.open(os.path.join(d, f), "w", encoding="utf-8").write("x")
            for f in extra:
                io.open(os.path.join(d, "붙임문서", f), "w", encoding="utf-8").write("y")

        # ① 번호가 다르고 붙임을 공유하는 두 건 — 「다른 건」이어야 한다
        _mk("1. 지출 계획(안)[TEST 기결재]", ["공문 지출 계획(안) 111.hwpx"], ["같은 붙임.pdf"])
        _mk("1. 참가 계획(안)[TEST 기결재]", ["공문 참가 계획(안) 222.hwpx"], ["같은 붙임.pdf"])
        # ② 같은 번호 · 완전 포함 — 결재 제목에 맞는 이름을 남겨야 한다
        _mk("2. 참가 결과보고[TEST 기결재]", ["공문 결과보고 333.hwpx"], ["붙임.pdf"])
        _mk("2. 행사 참가 결과보고[TEST 기결재]", ["공문 결과보고 333.hwpx"], ["붙임.pdf"])
        _reg = {111: {"제목": "시험 지출 계획(안)"}, 222: {"제목": "시험 참가 계획(안)"},
                333: {"제목": "제3회 시험 행사 참가 결과보고"}}
        _rows = {(r["seq"]): r for r in pair_scan(_t, reg=_reg)}
        _bad = []
        if _rows.get("1", {}).get("verdict") != "다른 건":
            _bad.append("번호 다른 두 건을 「%s」로 봤다" % _rows.get("1", {}).get("verdict"))
        _two = _rows.get("2", {})
        if _two.get("verdict") != "포함":
            _bad.append("같은 건 완전 포함을 「%s」로 봤다" % _two.get("verdict"))
        elif _two.get("keep") != "2. 행사 참가 결과보고[TEST 기결재]":
            _bad.append("남길 쪽을 %r 로 골랐다 (결재 제목은 「행사 참가 결과보고」)" % _two.get("keep"))
        _sh.rmtree(_t)
        if _bad:
            fail.append("짝 판정이 틀린다 — %s (`filing.pair_scan`)" % " · ".join(_bad))
        else:
            ok.append("짝 판정 — 번호 다르면 다른 건 · 남길 쪽은 결재 제목이 정한다")
    except Exception as _e:
        fail.append("짝 판정 시험을 못 돌렸다 — %s" % _e)

    # ── 손질본 보호 — `placed.divergent` 회귀 (2026-08-18 두 번 뚫린 자리) ──
    #   ① 빌드 산출물 그대로 → 통과  ② `_구/` 복제원 그대로(미배치) → 통과
    #   ③ 사람이 손댄 판 → 멈춤     ④ ★ mtime 을 옛것으로 되돌려도 멈춤
    #   ④가 핵심이다 — 첫 시안은 시각으로 판정해 `cp -p` 복원 한 번에 뚫렸고
    #   손질본을 두 번째로 덮었다. 시각이 아니라 **정체**로 가른다.
    try:
        import hashlib
        import shutil
        import tempfile
        import placed as _pl
        _t = tempfile.mkdtemp()
        _task = os.path.join(_t, "1. 계획(안)[TEST 미결재]")
        os.makedirs(os.path.join(_task, "_작업", "_구"))
        _built, _clone, _hand = b"B" * 400, b"C" * 400, b"H" * 400
        io.open(os.path.join(_task, "_작업", "_구", "공문_복제원.hwpx"), "wb").write(_clone)
        io.open(os.path.join(_task, "_작업", "4-편집로그.md"), "w", encoding="utf-8").write(
            "| 복제원 | 산출물 | 크기 | sha256(16) | zip 엔트리 |\n|---|---|---:|---|---|\n"
            "| _작업/_구/공문_복제원.hwpx | 공문 시험.hwpx | 400 | `%s` | 동일 |\n"
            % hashlib.sha256(_built).hexdigest()[:16])
        _out = os.path.join(_task, "공문 시험.hwpx")
        _res = []
        for _name, _data, _stop in (("빌드 산출물", _built, False),
                                    ("복제원 그대로", _clone, False),
                                    ("사람이 손댄 판", _hand, True)):
            io.open(_out, "wb").write(_data)
            _res.append((bool(_pl.divergent(_task)) == _stop, _name))
        io.open(_out, "wb").write(_hand)
        os.utime(_out, (0, 0))
        _res.append((bool(_pl.divergent(_task)), "mtime 이 낡아도 막는다"))
        shutil.rmtree(_t)
        _bad = [n for good, n in _res if not good]
        if _bad:
            fail.append("손질본 보호가 뚫린다 — %s (`placed.divergent`)" % " · ".join(_bad))
        else:
            ok.append("손질본 보호 4가지 판정 (복제원은 통과 · 손질본은 멈춤 · mtime 무관)")
    except Exception as _e:
        fail.append("손질본 보호 시험을 못 돌렸다 — %s" % _e)

    # ★ ③ 검사 게이트 — 차단 기호가 **하나도 빠짐없이** 도는가.
    #   기호를 검사기에 새로 만들고 게이트에 등록하지 않는 것이 이 세트의 단골 사고다.
    _base = ("⑨ 겹침위험 0 · 압축 0\n㉒ ✔ linesegarray 0개\n㉔ ✔ 엔트리·부수 파일 동일\n")
    # ★ 표본 줄을 **`CHECKS` 표에서 만든다** — 목록을 여기 또 적으면 그것이 세 번째 정본이 된다.
    _SAMPLE = {"표별❌": "%s T3 ❌ 행수≠rowCnt", "겹침": "%s 겹침위험 2 · 압축 0",
               "❌": "%s ❌ 걸림", "끝수": "%s 어긋남 1건"}
    _blockers = [(c[0], _SAMPLE[c[4]] % c[0]) for c in CHECKS if c[2] == "차단"]
    if judge_3_검사(_base)[0]:
        ok.append("게이트 ③ 깨끗한 검사를 통과시킨다")
    else:
        fail.append("게이트 ③ 깨끗한 검사를 막는다 — 오탐")
    _miss = [m for m, ln in _blockers if judge_3_검사(_base + ln + "\n")[0]]
    if _miss:
        fail.append("게이트 ③ 가 안 막는 차단 기호 %s — `CHECKS` 표에 있는데 판정이 안 붙었다" % " ".join(_miss))
    else:
        ok.append("게이트 ③ 차단 기호 %d개가 전부 막는다 (`CHECKS` 표에서 뽑음)" % len(_blockers))

    # ★★ 이번 회차의 진짜 소득 — **검사기는 찍는데 표에 없는 기호**를 잡는다.
    #   새 검사를 만들고 표에 등록하는 것을 잊으면, 그 검사는 돌기만 하고 아무도 안 읽는다.
    #   ㉗㉘㉙㉚㉛㉜ 가 실제로 그렇게 스킬 어디에도 없이 몇 회차를 돌았다 (도면 3 §0-4).
    _seen, _unreg = set(), []
    for _t, _i in walk_tasks(root):
        _s = _txt(_t, "3-검사.txt")
        for _ln in (_s or "").splitlines():
            _m = re.match(r'^([①-⓿㉑-㊿])\s', _ln)
            if _m:
                _seen.add(_m.group(1))
    _unreg = sorted(_seen - CHECK_MARKS)
    if _unreg:
        fail.append("검사기가 찍는데 `CHECKS` 표에 없는 기호 %s — 등록하지 않으면 게이트도 문서도 모른다"
                    % " ".join(_unreg))
    elif _seen:
        ok.append("배턴에 나온 검사 기호 %d종이 전부 `CHECKS` 표에 있다" % len(_seen))
    # ★ ⑱ 은 **경고이되 보이기는 해야 한다** — 차단으로 올리면 자유를 틀로 누르는 것이고,
    #   출력만 하고 게이트가 안 읽으면 아무도 안 본다 (2026-08-16 회차 B-1).
    _r18 = judge_3_검사(_base + "⑱ 강조 판정 — 절반 초과 문단 3개 · 비율 경보 1건\n")
    if not _r18[0]:
        fail.append("게이트 ⑱ 이 차단한다 — 볼드는 자유다. 경고여야 한다")
    elif len([w for w in _r18[2] if w.startswith("⑱")]) != 2:
        fail.append("게이트 ⑱ 경고가 안 보인다 — 출력만 하고 아무도 안 읽는 검사가 된다")
    else:
        ok.append("게이트 ⑱ 강조는 막지 않고 보여 준다")

    # ★ 게이트는 요약 줄의 **맨 끝 수치**를 차단 수로 읽는다 — 이것이 계약이다.
    #   그래서 검사기는 차단 수를 맨 끝에 둬야 한다 (도면 1 §5-1).
    #   아래 두 줄은 그 계약이 살아 있음을 증명한다. 뒤집히면 2026-08-16 오판이 재발한다.
    #   (수치에 이름을 붙여 읽는 방식은 `check.py --list`+CHECKS 표가 생긴 뒤 — 회차 C)
    if judge_3_검사(_base + "㉓ 병합표 판정 보류 1개 · 행높이합 어긋남 0건\n")[0] and \
            not judge_3_검사(_base + "㉓ 행높이합 어긋남 0건 · 병합표 판정 보류 1개\n")[0]:
        ok.append("게이트 ③ 요약 줄 맨 끝 수치를 차단 수로 읽는다 (검사기는 끝에 둔다)")
    else:
        fail.append("게이트 ③ 줄 끝 수치 계약이 깨졌다 — 도면 1 §5-1 을 다시 본다")
    # 검사기가 그 계약을 지키는가 — 실제 배턴을 훑는다
    _TAIL_MARKS = {c[0] for c in CHECKS if c[4] == "끝수"}
    _badtail = []
    for _t, _i in walk_tasks(root):
        _s = _txt(_t, "3-검사.txt")
        if not _s:
            continue
        for _ln in _s.splitlines():
            # 게이트가 읽는 것은 **맨 끝 마디**의 수치다. 그 마디가 차단 대상이 아니면 오판한다.
            # ★ 감시 범위를 **`CHECKS` 표에서 뽑는다** — 유니코드 범위를 손으로 적으면
            #   나중에 추가한 기호가 조용히 감시 밖으로 빠진다.
            #   2026-08-26 실측 — `[①-⑳㉑-㉜]` 이라 ㊳㊴㊵㊶㊷㊸ 여섯이 안 보였고,
            #   그 사이 ㊵ 가 끝수 계약을 어긴 채 통과했다.
            _mk = _ln.strip().split()[0] if _ln.strip() else ""
            if _mk not in _TAIL_MARKS or not re.search(r"\d+\s*(?:개|건)\s*$", _ln):
                continue
            if re.search(r"(보류|압축|목표|적용|참고)[^·)]*\d+\s*(?:개|건)\s*$", _ln):
                _badtail.append(_ln.strip()[:60])
    # ★ 끝수 계약은 **검사기 소스**에 건다 — 배턴은 옛 검사기의 산물이라 고칠 수 없다.
    #   2026-08-26 실측 — `㊵ … 이상치 %d건 (최빈 %dpt)` 처럼 수치 뒤에 부연이 붙어
    #   게이트가 수치를 못 읽고 **차단을 통과시켰다.** 배턴을 훑는 검사로는 못 막는다
    #   (옛 배턴이 계속 실패를 내서 아무도 안 보게 된다). 원인은 emitter 다.
    _notail = []
    _sd0 = skill_dir()
    _cp = os.path.join(_sd0, "scripts", "check.py") if _sd0 else None
    if _cp and os.path.isfile(_cp):
        try:
            with io.open(_cp, encoding="utf-8") as _fh:
                _csrc = _fh.read()
        except OSError:
            _csrc = ""
        for _m in re.finditer(r'print\(\s*"((?:[^"\\]|\\.)*)"', _csrc):
            _fmt = _m.group(1)
            _mk = _fmt.strip().split()[0] if _fmt.strip() else ""
            _mk = _mk.split("%")[0]
            if _mk not in _TAIL_MARKS or "❌" in _fmt:
                continue
            # 「㊵ — …」 「⑧ — REF 미지정, 건너뜀」 꼴은 **이 검사를 못 돌렸다**는 안내다.
            # 요약 줄이 아니라 게이트도 읽지 않는다 — 계약 밖으로 둔다.
            if re.match(r"^\S+\s*—", _fmt.strip()):
                continue
            # ★ **수치 바로 뒤**의 건/개만 본다 — 「건너뜀」의 '건' 을 세면 오탐이다
            #   (2026-08-26 첫 판에서 ㊸ 「검사 건너뜀」 안내가 위반으로 잡혔다)
            _last = None
            for _q in re.finditer(r"(?:%[-\d.]*[dif]|\d+)\s*(?:건|개)", _fmt):
                _last = _q
            if _last is None:
                continue
            _rest = re.sub(r"%[-\d.]*[sdif]", "", _fmt[_last.end():]).strip()
            if _rest:                       # 수치 뒤에 글자가 더 있다
                _notail.append(_fmt[:58])
    if _notail:
        fail.append("검사기 끝수 계약 위반 %d곳 — 수치 뒤에 글자가 있어 게이트가 0으로 읽는다: %s"
                    % (len(_notail), _notail[0]))
    else:
        ok.append("검사기가 끝수 계약을 지킨다 (끝수 기호 %d종을 소스에서 확인)" % len(_TAIL_MARKS))
    if _badtail:
        fail.append("검사 요약 줄 끝이 차단 수가 아니다 %d줄 — 게이트가 오판한다: %s"
                    % (len(_badtail), _badtail[0]))
    else:
        ok.append("검사 요약 줄이 차단 수를 맨 끝에 두고 있다")

    # ── 코드가 스킬 안으로 옮겨 온 뒤 새로 생긴 세 가지 (260819) ─────────
    _sd = skill_dir()
    if _sd:
        _rf = os.path.join(_sd, "references")
        _n = len([f for f in os.listdir(_rf) if f.endswith(".md")]) if os.path.isdir(_rf) else 0
        _miss = [d for s in SECTIONS for d in s["docs"]
                 if not os.path.isfile(doc_path(d))]
        if _n >= 11 and not _miss:
            ok.append("스킬 자리 해석 — references %d벌, 구간이 지목하는 문서가 전부 실재한다" % _n)
        else:
            fail.append("구간이 지목하는 문서가 없다 %s (references %d벌)" % (_miss, _n))
    else:
        ok.append("스킬 밖에서 돈다 — 참조 문서 경로는 상대 표기로 나간다")

    # 세트 폴더(도구가 사는 곳)를 작업 폴더로 오인하지 않는가
    _set = os.path.join(root, SET_DIR)
    if not os.path.isdir(_set) or (is_set_dir(_set) and not is_root(_set)):
        ok.append("세트 폴더는 작업 폴더로 세지 않는다 (`_설정.md`·빈 레퍼런스에 안 속는다)")
    else:
        fail.append("세트 폴더가 작업 폴더로 잡힌다 — 과업을 하나도 못 찾게 된다: %s" % _set)

    # 연결된 폴더 훑기가 이 작업 폴더를 실제로 집어내는가
    _c = root_candidates()
    if any(os.path.realpath(x) == os.path.realpath(root) for x in _c):
        ok.append("연결된 폴더 훑기가 이 작업 폴더를 집어낸다 (후보 %d곳)" % len(_c))
    elif _c:
        warn.append("연결된 폴더 훑기가 다른 곳을 집는다 — `--root` 를 줘야 한다 (후보 %d곳)" % len(_c))

    # 배포 검사기가 살아 있고 **실제로 잡는가** — 안 잡는 검사기가 제일 위험하다
    try:
        import scrub as _sc
        # ★ 시험 문장에 **실제 낱말을 박지 않는다** — 그 순간 이 파일이 유출 경로가 된다.
        #   금지어 목록에서 꺼내 쓴다. 배포본에는 `scrub.py` 가 없어 이 검사 자체가 건너뛰어진다.
        if _sc._hits("우리는 %s 이다" % _sc.WORDS[0]) and not _sc._hits("우리는 ○○기관 ○○과다"):
            _sd2 = skill_dir()
            if _sd2:
                # ★ 2026-08-22 — 제외 목록을 **묶는 쪽과 같게** 쓴다.
                #   `{"scrub.py"}` 만 빼던 동안, 애초에 배포본에 안 실리는 파일
                #   (`_descs.json` 등)까지 「고유값 6건」으로 매번 경고했다.
                #   묶기는 통과하는데 자기 테스트만 우는 어긋남이라 사람이 무시하게 된다.
                try:
                    import skillpack as _skp
                    _skip = set(_skp.SKIP_FILE)
                except Exception:             # noqa: BLE001
                    _skip = {"scrub.py"}
                _n = sum(len(v) for v in _sc.scan(
                    _sd2, exempt=_sc.EXEMPT | _skip,
                    set_dir=os.path.dirname(_sd2)).values())
                (ok if _n == 0 else warn).append(
                    "배포 검사 — 기관 고유값 %d건" % _n)
            else:
                ok.append("배포 검사기는 살아 있다")
        else:
            fail.append("배포 검사기가 기관 고유값을 못 잡는다 — 배포하면 안 된다")
    except ImportError:
        pass                                  # 배포본에는 `scrub.py` 가 없다 — 정상
    except Exception as _e:                   # noqa: BLE001
        fail.append("배포 검사기가 죽는다 (%s)" % type(_e).__name__)

    # SKILL.md 머리말 정규화 (2.29 · 2.30.1 부터 설치본 대조만) — 앱이 다시 쓴 꼴들은 같게, 본문 변경은 다르게 보는가
    try:
        import skillpack as _skp
        _body = "\n# 본문\n줄 하나\n".encode("utf-8")
        _orig = ('---\nname: gongmun\ndescription: "공문서 작업 — 「편철」·결재"\n---').encode("utf-8") + _body
        _forms = (_orig.replace(b"name: gongmun", b'name: "gongmun"'),                       # claude.ai 계정 저장
                  _orig.replace(b'description: "', b'description: " \\"').replace("결재\"".encode("utf-8"), "결재\\\"\"".encode("utf-8")),  # Aside 두 겹
                  _orig.replace(b"---\nname", b"---\r\nname").replace(b'"\n---', b'"\r\n---'),  # 머리말 CRLF
                  _orig.replace("description: \"공문서 작업 — 「편철」·결재\"".encode("utf-8"),
                                "description: 공문서 작업 — 「편철」·결재".encode("utf-8")))     # 따옴표 없는 꼴
        _bad = [i for i, f_ in enumerate(_forms) if not _skp._same_install("SKILL.md", f_, _orig)]
        if _skp._same_install("SKILL.md", _orig + b"x", _orig):
            _bad.append("본문 변경을 못 잡는다")
        if _skp._same_install("README.md", _forms[0], _orig):
            _bad.append("SKILL.md 밖에서도 정규화한다")
        (fail if _bad else ok).append("설치본 대조 머리말 정규화 — %s" % (
            "어긋남 %r" % _bad if _bad else "앱이 다시 쓴 머리말(따옴표·두 겹·CRLF)은 같게, 본문 한 글자는 다르게"))
    except Exception as _e:                   # noqa: BLE001
        fail.append("설치본 대조가 죽는다 (%s)" % type(_e).__name__)

    # 지목·연결·예정 과업 준비 — 설치 첫 순간의 폴더는 **비어 있다**
    try:
        import shutil
        import tempfile

        import setup as _st
        _tmp = tempfile.mkdtemp(prefix="gongmun_root_")
        _old_cfg = os.environ.get("GONGMUN_CONFIG_HOME")
        try:
            _got = _st.probe(_tmp)["root"]
            if _got and os.path.realpath(_got) == os.path.realpath(_tmp):
                ok.append("빈 폴더를 `--root` 로 지목하면 그 폴더가 잡힌다 (설치 첫 순간)")
            else:
                fail.append("`--root` 로 빈 폴더를 줬는데 딴 데가 잡힌다 (%s) — 남의 폴더에 설치된다" % _got)
            os.environ["GONGMUN_CONFIG_HOME"] = os.path.join(_tmp, "사용자설정")
            io.open(os.path.join(_tmp, "_설정.md"), "w", encoding="utf-8").write(
                "## 2. 사업명\n\n```\n시험사업 · 다른사업\n```\n")
            save_bound_root(_tmp)
            if os.path.realpath(bound_root()) == os.path.realpath(_tmp):
                ok.append("사용자별 작업 루트 연결이 스킬 밖에서 왕복한다")
            else:
                fail.append("사용자별 작업 루트 연결을 다시 읽지 못한다")
            _preview = prepare_task(_tmp, "시험사업 1기", "운영 계획(안)",
                                    project="시험사업", apply=False)
            if os.path.exists(_preview["target"]):
                fail.append("예정 과업 미리보기가 폴더를 써 버렸다")
            _made = prepare_task(_tmp, "시험사업 1기", "운영 계획(안)",
                                 project="시험사업", apply=True)
            # ★ 2.29 — 레퍼런스 마스터를 더 만들지 않는다 (도면 9 §5-7). 기준본은 기결재 과업에서 `pick`
            if (os.path.isdir(os.path.join(_made["target"], ATTACH))
                    and os.path.isdir(os.path.join(_made["target"], baton.WORK))
                    and not any(os.path.isdir(os.path.join(_made["business"], x)) for x in REF)):
                ok.append("예정 과업은 라벨 구조만 만들고 레퍼런스 폴더는 만들지 않는다 (기준본은 `pick`)")
            else:
                fail.append("예정 과업 구조가 어긋나거나 레퍼런스 폴더를 아직 만든다")
            _skd = skeleton_dirs()
            if set(_skd) == {"공문", "붙임"}:
                ok.append("기본 골격 두 벌(공문·붙임)이 실재한다 — 기결재 과업이 하나도 없을 때 쓴다")
            else:
                fail.append("기본 골격이 없다 — %s" % sorted(_skd))
        finally:
            if _old_cfg is None:
                os.environ.pop("GONGMUN_CONFIG_HOME", None)
            else:
                os.environ["GONGMUN_CONFIG_HOME"] = _old_cfg
            shutil.rmtree(_tmp, ignore_errors=True)
    except Exception as _e:                       # noqa: BLE001
        warn.append("`--root` 규칙을 못 확인했다 (%s)" % type(_e).__name__)

    # 소스 ↔ 배포본 — **막지 않고 알린다.** 코드를 고치는 중에는 늘 어긋나 있다.
    try:
        import skillpack
        _sdir = set_dir(root)
        for _n in skillpack.names(_sdir):
            _st, _why = skillpack.diff(skillpack.collect(skillpack.src_dir(_sdir, _n)),
                                       skillpack.out_path(_sdir, _n))  # 기본 = jar 포함
            if _st != "같음":
                warn.append("`%s` 배포본이 소스와 다르다 (%s) — `skills --apply`" % (_n, _why))
    except Exception as _e:                   # noqa: BLE001 — 빌드 점검이 본 일을 막으면 안 된다
        warn.append("배포본 대조를 못 했다 (%s)" % type(_e).__name__)

    # ── 인코딩 회귀 (2026-08-22) ─────────────────────────────────────
    #   GPT(Work)·Codex 콘솔이 CP949 로 열리면 상태 기호와 한글 경로에서 죽거나 깨졌다.
    #   규칙으로는 못 막는다 — **호출부를 소스로 훑어** 새로 들어온 맨 subprocess 를 잡는다.
    try:
        import _enc
        import glob as _glob
        import re as _re
        _sym = "✅ ❌ ⚠ ★ ⓪①②③④⑤ ㉜ ㊳ 󰏚"
        _path = "공문서 작업 세트/○○사업 2기 중간 평가/6-1. 결과보고[○○사업 미결재]"
        _probe = _sym + " " + _path
        _probe.encode("utf-8").decode("utf-8")                      # ⑴ UTF-8 왕복
        _probe.encode("cp949", "replace")                            # ⑵ CP949 콘솔에서도 안 죽는다
        _e = _enc.env({})
        if _e.get("PYTHONUTF8") != "1" or _e.get("PYTHONIOENCODING") != "utf-8":
            fail.append("인코딩 — `_enc.env()` 가 하위 프로세스에 UTF-8 을 안 물린다")
        elif _enc.RUN.get("encoding") != "utf-8" or _enc.RUN.get("errors") != "replace":
            fail.append("인코딩 — `_enc.RUN` 에 encoding/errors 가 없다")
        elif _enc.text(None) != "" or _enc.text("x ") != "x ":
            fail.append("인코딩 — `_enc.text()` 가 None 을 방어하지 못한다")
        else:
            ok.append("인코딩 — UTF-8 왕복 · CP949 안전 · 하위 프로세스 환경 · None 방어")
        _bare, _noenc = [], []
        for _f in sorted(_glob.glob(os.path.join(HERE_SCRIPTS, "*.py"))):
            _b = os.path.basename(_f)
            if _b == "_enc.py":
                continue
            _src = io.open(_f, encoding="utf-8").read()
            for _m in _re.finditer(r"subprocess\.(?:run|Popen|check_output)\((.{0,400}?)\)\n",
                                   _src, _re.S):
                _arg = _m.group(1)
                if "_enc.RUN" not in _arg and "encoding=" not in _arg:
                    _bare.append(_b)
                elif "_enc.env(" not in _arg and "env=" not in _arg:
                    _noenc.append(_b)
        if _bare:
            fail.append("인코딩 — 맨 subprocess 호출 %s — `**_enc.RUN` 을 붙인다"
                        % " · ".join(sorted(set(_bare))))
        elif _noenc:
            warn.append("인코딩 — 하위 프로세스에 env 를 안 물린 곳 %s — `env=_enc.env()`"
                        % " · ".join(sorted(set(_noenc))))
        else:
            ok.append("인코딩 — 하위 프로세스 호출부 전부가 UTF-8 을 물린다")
    except Exception as _e2:                  # noqa: BLE001
        warn.append("인코딩 회귀를 못 돌렸다 (%s)" % type(_e2).__name__)


    # ── 바깥 계약 (2026-11-08) — 대시보드·메일 접수 루틴이 이 코드를 import 해서 쓴다.
    #   이름 하나 바꾸면 바깥 도구가 조용히 멈춘다. 정본 목록은 CONTRACT · 문서는 ⓪ §16-7.
    _miss = []
    for _mod, _names in CONTRACT.items():
        try:
            _m = __import__(_mod)
        except Exception:                     # noqa: BLE001
            _miss.append("%s(모듈)" % _mod)
            continue
        for _n in _names:
            if not hasattr(_m, _n):
                _miss.append("%s.%s" % (_mod, _n))
    for _b in CONTRACT_BATONS:
        if _b not in baton.ORDER:
            _miss.append("baton.ORDER 의 %s" % _b)
    try:                                      # progress() 한 줄의 열쇠 — 소스에서 센다(폴더를 다시 돌지 않는다)
        import inspect as _insp
        _ps = _insp.getsource(progress)
        _miss += ["progress 열쇠 %s" % k for k in CONTRACT_ROW if '"%s":' % k not in _ps]
    except (OSError, TypeError):
        pass
    _cli2 = sys.modules.get("cli") or sys.modules.get("__main__")
    if _cli2 is not None and hasattr(_cli2, "CMDS"):
        for _c in CONTRACT_CLI:
            if _c not in _cli2.CMDS:
                _miss.append("cli 명령 %s" % _c)
    if _miss:
        fail.append("바깥 계약이 깨졌다 — %s (대시보드·메일 루틴이 쓴다 · ⓪ §16-7)" % " · ".join(_miss))
    else:
        ok.append("바깥 계약 — 대시보드·메일 루틴이 쓰는 이름 %d개가 그대로다"
                  % (sum(len(v) for v in CONTRACT.values()) + len(CONTRACT_BATONS) + len(CONTRACT_CLI)))

    # ── 건너뛰기 방지·내어쓰기 (2026-11-08) — 지문·장부·글머리 폭·렌더 내어쓰기 검사 회귀 ──────────
    import shutil
    import tempfile
    try:
        import tempfile as _tf
        import proof as _pf
        _t = _tf.mkdtemp(prefix="gm_selftest_")
        try:
            os.makedirs(os.path.join(_t, "_작업"))
            os.makedirs(os.path.join(_t, "붙임문서"))
            for _rel, _b in (("공문 시험.hwpx", b"A"), ("붙임문서/붙임 시험.hwpx", b"B")):
                with open(os.path.join(_t, _rel), "wb") as _f:
                    _f.write(_b)
            with open(os.path.join(_t, "_작업", "1-원고.md"), "w", encoding="utf-8") as _f:
                _f.write("원고")
            _fp = _pf.fp_lines(_t, [os.path.join(_t, "공문 시험.hwpx")])
            _miss, _chg = _pf.coverage(_t, _fp)
            _bad = []
            if _miss != ["붙임문서/붙임 시험.hwpx"] or _chg:
                _bad.append("지문 대조(빠진 것 %r · 바뀐 것 %r)" % (_miss, _chg))
            with open(os.path.join(_t, "공문 시험.hwpx"), "wb") as _f:
                _f.write(b"A2")
            if _pf.coverage(_t, _fp)[1] != ["공문 시험.hwpx"]:
                _bad.append("검사 뒤 바뀐 산출물을 못 잡는다")
            if _pf.confirm_state(_t)[0] != "없음":
                _bad.append("원고 확인 없음을 못 잡는다")
            _pf.add(_t, "confirm", {"what": "원고", "sha": _pf.wonko_sha(_t), "words": "진행해"})
            if _pf.confirm_state(_t)[0] != "확인":
                _bad.append("원고 확인 기록을 못 읽는다")
            with open(os.path.join(_t, "_작업", "1-원고.md"), "a", encoding="utf-8") as _f:
                _f.write("\n고침")
            if _pf.confirm_state(_t)[0] != "확인 뒤 바뀜":
                _bad.append("확인 뒤 원고가 바뀐 것을 못 잡는다")
            _pf.add(_t, "allow", {"mark": "⑩", "words": "왼쪽 정렬로 둬"})
            if not _pf.allowed(_t, "⑩") or _pf.allowed(_t, "⑤"):
                _bad.append("사용자 예외(allow) 판정")
            if "게이트 영수증 — 통과 · 산출물 2개" not in _pf.receipt(_t, True):
                _bad.append("게이트 영수증 줄")
            if _bad:
                fail.append("지문·장부(proof) 회귀 — " + " · ".join(_bad))
            else:
                ok.append("지문·장부 — 빠진 산출물·검사 뒤 변경·원고 확인/변경·사용자 예외·영수증")
        finally:
            shutil.rmtree(_t, ignore_errors=True)
    except Exception as _e5:                  # noqa: BLE001
        fail.append("지문·장부 회귀를 못 돌렸다 (%s: %s)" % (type(_e5).__name__, _e5))
    try:
        import hwpx as _hx
        from lxml import etree as _et
        _bad = []
        for _head, _kw, _want in (("   \uf06d\u3000\u3000", dict(em=1200), 3555), ("   \uf06d\u3000\u3000", dict(em=1200, spacing=-6), 3333),
                                  ("   \uf06d\u3000\u3000", dict(em=1200, bold=True), 3630), ("\uf06d\u3000", dict(em=1000), 1280),
                                  ("\uf06d\u3000\u3000", dict(em=1000), 1510), ("  가.\u3000\u3000", dict(em=1200), 3263),
                                  ("    1)\u3000\u3000", dict(em=1200), 3975)):
            _got = _hx.head_w(_head, **_kw)        # 실측 = 두 판 렌더의 첫 줄 본문 시작(정수 px 라 ±1px 흔들린다)
            if abs(_got - _want) > 112:            # 1.5px (1px = 75 HU)
                _bad.append("%r %s → %d (실측 %d)" % (_head, _kw, _got, _want))
        # 글머리 뒤 빈칸 바꾸기 — 앞 빈칸만 든 첫 조각을 건드리면 안 된다(과업지시서 실측 사고)
        _T = "{%s}t" % _hx.HP
        _ts = [_et.Element(_T), _et.Element(_T)]
        _ts[0].text, _ts[1].text = "   ", "\uf06d 계약상대자는"
        _hx._replace_span(_ts, 4, 5, "\u3000\u3000")
        if _hx.txt(_ts[0]) != "   " or _hx.txt(_ts[1]) != "\uf06d\u3000\u3000계약상대자는":
            _bad.append("글머리 뒤 빈칸 바꾸기가 앞 빈칸을 건드렸다 — %r %r" % (_hx.txt(_ts[0]), _hx.txt(_ts[1])))
        if _bad:
            fail.append("글머리 폭 모형(hwpx.head_w·align_hangs) 회귀 — " + " · ".join(_bad))
        else:
            ok.append("글머리 폭 모형 — 실측 7벌 1.5px 안 · 글머리 뒤 빈칸 바꾸기가 앞 빈칸을 안 건드린다")
    except Exception as _e6:                  # noqa: BLE001
        fail.append("글머리 폭 회귀를 못 돌렸다 (%s: %s)" % (type(_e6).__name__, _e6))
    try:
        from PIL import Image as _Im, ImageDraw as _Dr
        import hangcheck as _hc
        _t = tempfile.mkdtemp(prefix="gm_hang_")
        try:
            _img = _Im.new("L", (794, 1123), 255)
            _d = _Dr.Draw(_img)

            def _line(y, x0, x1, ring=None):
                if ring is not None:
                    _d.ellipse((ring, y + 1, ring + 12, y + 13), outline=0, width=2)
                x, k = x0, 0                           # 글자 = 8px 덩어리 · 낱말 = 4글자(사이 4px) · 낱말 사이 8px
                while x + 8 <= x1:
                    _d.rectangle((x, y, x + 7, y + 14), fill=0)
                    k += 1
                    x += 12 if k % 4 else 16
            _line(200, 124, 724, ring=100); _line(230, 124, 400)      # 맞음 (앞 줄이 칸 끝까지 찼다)
            _line(290, 124, 724, ring=100); _line(320, 117, 400)      # 7px 왼쪽
            _line(380, 124, 724, ring=100); _line(410, 146, 400)      # 22px 더 들어감 — 옛 창(본문 +8px)이 놓쳤다
            _line(470, 124, 400, ring=100); _line(500, 210, 400)      # 앞 줄이 안 찼다 — 다른 문단(세지 않는다)
            _line(560, 127, 400, ring=103)                             # 같은 단계인데 글머리·본문이 3px 오른쪽(문단 사이)
            for _y in (650, 740):                                      # 칸 가운데 「- 기간」 줄 + 그 아래 가운데 줄 — 글머리 문단이 아니다 (2.32.2)
                _d.rectangle((300, _y + 6, 309, _y + 7), fill=0)
                _line(_y, 318, 500)
                _line(_y + 30, 315, 486)
            _p = os.path.join(_t, "p1.png")
            _img.save(_p)
            _rows = _hc.analyze(_p, 2)
            _dx = sorted(r["dx"] for r in _rows if r.get("head") != "level")
            _lv = sorted((r["what"], r["dx"]) for r in _rows if r.get("head") == "level")
            if _dx != [-7, 0, 22] or _lv != [("글머리 시작", 3), ("본문 시작", 3)]:
                fail.append("렌더 내어쓰기 검사(hangcheck) 회귀 — 합성 쪽에서 넘어간 줄 %r · 같은 단계 %r "
                            "(기대 [-7, 0, 22] · 글머리·본문 +3)" % (_dx, _lv))
            else:
                ok.append("렌더 내어쓰기 검사 — 합성 쪽에서 맞은 줄 0 · 덜 들어간 −7 · 더 들어간 +22 · 같은 단계 글머리 +3px 를 가린다 · 가운데 줄은 글머리 아님")
        finally:
            shutil.rmtree(_t, ignore_errors=True)
    except ImportError:
        warn.append("PIL 이 없어 렌더 내어쓰기 검사 회귀를 건너뛴다(렌더는 윈도우 PC 에서만 돈다)")
    except Exception as _e7:                  # noqa: BLE001
        fail.append("렌더 내어쓰기 회귀를 못 돌렸다 (%s: %s)" % (type(_e7).__name__, _e7))
    # ── 2026-11-09 — 흡수본 기본 대상·같은 파일 구획 갈아 끼우기·예산표 판정 ─────────────────────
    try:
        import cli as _cli
        import proof as _pf2
        _t = tempfile.mkdtemp(prefix="gm_absorb_")
        try:
            os.makedirs(os.path.join(_t, "_작업", "_복제원")); os.makedirs(os.path.join(_t, "붙임문서"))
            with open(os.path.join(_t, "_작업", "4-편집.py"), "w", encoding="utf-8") as _f:
                _f.write("BUILDS = []\n")
            for _rel in ("붙임문서/계획(안).hwpx", "_작업/_복제원/261109_복제원_사용자 손질본(1200) 계획(안).hwpx"):
                with open(os.path.join(_t, _rel), "wb") as _f:
                    _f.write(b"X")
            _pf2.add(_t, "absorb", {"file": "붙임문서/계획(안).hwpx", "sha": _pf2.sha16(os.path.join(_t, "붙임문서/계획(안).hwpx")),
                                    "kept": "_작업/_복제원/261109_복제원_사용자 손질본(1200) 계획(안).hwpx"})
            _r = _cli._runs_from_builds(os.path.dirname(_t), _t, "check")
            _bad = []
            if len(_r) != 1 or len(_r[0][1]) != 2 or "손질본" not in os.path.basename(_r[0][1][1]):
                _bad.append("흡수한 붙임이 기본 검사 대상에 보관본과 함께 들지 않는다 — %r" % (_r,))
            _old = "══ 산출물 1/2 붙임문서/계획(안).hwpx\n\n㉒ ❌ 옛것\n\n══ 산출물 2/2 공문 x.hwpx\n\n공문"
            _new = _cli._merge_sections(_old, "계획(안).hwpx", "㉒ ⚠ 새것", key="계획(안).hwpx")
            if "옛것" in _new or "새것" not in _new or "공문" not in _new:
                _bad.append("파일 하나만 다시 돈 결과가 옛 구획을 갈아 끼우지 않는다")
            if _bad:
                fail.append("흡수본·배턴 합본 회귀 — " + " · ".join(_bad))
            else:
                ok.append("흡수한 붙임이 보관본과 함께 기본 대상에 든다 · 파일 하나 다시 돌리면 그 구획만 갈아 끼운다")
        finally:
            shutil.rmtree(_t, ignore_errors=True)
    except Exception as _e8:                  # noqa: BLE001
        fail.append("흡수본·배턴 합본 회귀를 못 돌렸다 (%s: %s)" % (type(_e8).__name__, _e8))
    # 대조 ⓑ — 지운 줄(원고에 있는데 문서에 없음)을 문서의 짧은 줄(「,」「Ⅰ」)에 속지 않고 잡나 (2026-11-09)
    try:
        import verify as _vf
        import contextlib
        _sk = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "skeleton", "attach", "plan-chapters.hwpx")
        if os.path.isfile(_sk):
            _t = tempfile.mkdtemp(prefix="gm_cmp_")
            try:
                _md = os.path.join(_t, "1-원고.md")
                with io.open(_md, "w", encoding="utf-8") as _f:
                    _f.write("## 시험\n1. ○○○: ○○○\n지운 줄이다 — 문서에는 없는 문장, 쉼표와 Ⅰ 이 있다\n")
                with contextlib.redirect_stdout(io.StringIO()):
                    _od, _om = _vf.compare(_md, _sk, "시험")
                if len(_om) != 1 or "지운 줄" not in _om[0]:
                    fail.append("대조 ⓑ 가 지운 줄을 못 잡는다 — 원고에 있는데 문서에 없음 %r" % (_om,))
                else:
                    ok.append("대조 ⓑ — 문서의 짧은 줄(「,」「Ⅰ」)에 속지 않고 지운 줄을 잡는다")
            finally:
                shutil.rmtree(_t, ignore_errors=True)
    except Exception as _e9:                  # noqa: BLE001
        fail.append("대조 ⓑ 회귀를 못 돌렸다 (%s: %s)" % (type(_e9).__name__, _e9))
    _j5 = judge_5_대조("원고에 없는데 문서에 있음 0\n붙임 대조 — 폴더에만 0건 · 표기 다름 0건 · 어긋남 0건\n"
                      "요일 검사: 1건 중 0건 불일치\n예산표 대조 — 비교 5행 · 세목 다름 2건 · 비목 다름 0건")
    if _j5[0] or not any(b.startswith("ⓓ") for b in _j5[1]):
        fail.append("judge_5_대조 가 공문↔붙임 예산표 세목 다름을 차단하지 않는다")
    else:
        ok.append("공문↔붙임 예산표 세목이 다르면 ⑤ 가 막는다(사용자 예외 `allow ⓓ` 로만 넘긴다)")
    _j = judge_6_렌더("렌더 요약 — 열림 실패 0 · 쪽 수 다름 0 · 왼쪽 끝 어긋남 0 · 내어쓰기 어긋남 2 · 확인 못 함 0")
    if not (_j[0] and any("넘어간 줄" in w for w in _j[2])):
        fail.append("judge_6_렌더 가 「내어쓰기 어긋남」을 경고로 못 올린다")

    # ── 목차 ↔ 헤더 (2026-09-05) — 문서를 고치고 toc.py 를 안 돌리면 여기서 잡힌다 ──
    #   9개 문서의 목차가 낡은 채 여러 회차를 돌았고, 옛 생성기는 코드 펜스 안 `#` 를 헤더로 오인했다.
    try:
        import toc as _toc
        _sk = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        _docs = [os.path.join(_sk, "SKILL.md")] + sorted(
            os.path.join(_sk, "references", f)
            for f in os.listdir(os.path.join(_sk, "references")) if f.endswith(".md"))
        _stale = [os.path.relpath(p, _sk) for p in _docs if _toc.apply(p, check_only=True)]
        if _stale:
            fail.append("목차가 헤더와 어긋난 문서 %d — %s → `scripts/toc.py` 를 돌린다"
                        % (len(_stale), " · ".join(_stale)))
        else:
            ok.append("목차 ↔ 헤더 — 문서 %d건 일치 (toc.py --check)" % len(_docs))
    except Exception as _e3:                  # noqa: BLE001
        warn.append("목차 점검을 못 돌렸다 (%s)" % type(_e3).__name__)

    # ── 읽는 양 · 절 참조 (skill-documents) — 글자 상한을 넘거나 절 지도로 못 찾는 참조가 생기면 여기서 잡힌다 ──
    try:
        import shutil as _sh
        import tempfile as _tf
        import skillpack as _skp
        _sk = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        _b, _s = reading_budget(_sk)
        (fail if _b > _skp.BODY_CHARS_MAX or _s > _skp.START_CHARS_MAX else ok).append(
            "읽는 양 — SKILL 본문 %d자(상한 %d) · 시작 구간 묶음 %d자(상한 %d)"
            % (_b, _skp.BODY_CHARS_MAX, _s, _skp.START_CHARS_MAX))
        _lost = section_refs(_sk)
        if _lost:
            fail.append("절 지도로 못 찾는 참조 %d — %s" % (len(_lost), " · ".join("%s(%s ← %s)" % x for x in _lost[:5])))
        else:
            ok.append("절 참조 — 「⓪·①·⑤ §N」이 모두 절 지도(없으면 기본 파일)의 실제 절로 찾아진다")
        _t = _tf.mkdtemp(prefix="gongmun_budget_")
        try:                                  # 줄을 합쳐 줄 수만 맞춰도 · 시작 구간 문서가 불어나도 묶기가 멈춘다
            _g = os.path.join(_t, "gongmun")
            os.makedirs(os.path.join(_g, "references"))
            io.open(os.path.join(_g, "SKILL.md"), "w", encoding="utf-8").write(
                "---\nname: gongmun\n---\n" + "가" * (_skp.BODY_CHARS_MAX + 1) + "\n")
            for _d in next(s_ for s_ in SECTIONS if s_["key"] == "시작")["docs"]:
                io.open(os.path.join(_g, "references", _d), "w", encoding="utf-8").write(
                    "나" * (_skp.START_CHARS_MAX // 4))
            _bad = _skp.audit(_g, _skp.collect(_g))
            _hit = (any("본문이" in x and "자다" in x for x in _bad), any("시작 구간 묶음" in x for x in _bad))
            (ok if _hit == (True, True) else fail).append(
                "묶기 글자 상한 — 한 줄짜리 긴 본문 · 불어난 시작 구간 문서를 %s" % ("막는다" if _hit == (True, True) else "못 막는다 %r" % (_hit,)))
        finally:
            _sh.rmtree(_t, ignore_errors=True)
    except Exception as _e4:                  # noqa: BLE001
        fail.append("읽는 양·절 참조 점검이 죽는다 (%s)" % type(_e4).__name__)

    _selftest_basis(ok, fail, warn, root)
    _selftest_roles(ok, fail, warn)
    _selftest_fix(ok, fail, warn)
    _selftest_store(ok, fail, warn)
    if full:
        _selftest_basis_full(ok, fail, warn)
        _selftest_roles_full(ok, fail, warn)
        _selftest_fix_full(ok, fail, warn)
        _selftest_store_full(ok, fail, warn)
        _selftest_store_more(ok, fail, warn)
        _selftest_fp(ok, fail, warn)
        _selftest_2323(ok, fail, warn)
        _selftest_plugin(ok, fail, warn)
        _selftest_diagram_tbl(ok, fail, warn)
        _selftest_firstrun(ok, fail, warn)
        _selftest_hwpsec(ok, fail, warn)
        _selftest_cases(ok, fail, warn)
        _selftest_userwords(root, ok, fail, warn)
        _selftest_practice(root, ok, fail, warn)
        _selftest_layers(ok, fail, warn)
        _selftest_measure(ok, fail, warn)
        _selftest_labels(ok, fail, warn)
        _selftest_survey(ok, fail, warn)
        _selftest_orgread(ok, fail, warn)
        _selftest_301(ok, fail, warn)
        _selftest_31(ok, fail, warn)
        _selftest_32(ok, fail, warn)
        _selftest_32c(ok, fail, warn)
        _selftest_32w(ok, fail, warn)
    return {"ok": ok, "fail": fail, "warn": warn}


def _selftest_practice(root, ok, fail, warn):
    """3.0 — 문서 관행: 틀(`rules/practices.md`)·절 읽기·쓰기·확정도·옛 폴더 판정 · 이 폴더의 절이 읽히는가."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_practice_")
    try:
        import practice as P
        _bad = []
        cat = P.catalog()
        if not cat or any(P.valid(k, it["default"]) is None for k, it in cat.items()):
            _bad.append("틀의 기본값이 쓸 수 있는 값 밖이다")
        if set(P.LEGACY) - set(cat) or any(P.valid(k, v) is None for k, v in P.LEGACY.items()):
            _bad.append("이사용 값(LEGACY)이 틀과 어긋난다 %r" % sorted(set(P.LEGACY) - set(cat)))
        if (P.valid("최소 공백", "30 %"), P.valid("최소 공백", "10%"), P.valid("공문 표 글자 크기", "본문 -1pt"), P.valid("본문 종결", "아무거나")) \
                != ("30%", None, "본문 −1pt", None):
            _bad.append("값 낱말 판정")
        sp = os.path.join(_tmp, "_설정.md")
        base = "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n| 2026-01-01 | 최초 작성 | 사용자 입력 |\n"
        io.open(sp, "w", encoding="utf-8", newline="").write(base.replace("\n", "\r\n"))
        fresh, old_ = P.load(path=sp, has_tasks=False), P.load(path=sp, has_tasks=True)
        if fresh.legacy or fresh.blocks("본문 종결") or fresh.rule("금액 한글 병기") != ("병기", "기본값") or fresh.blocks("금액 한글 병기"):
            _bad.append("새 폴더(절 없음)가 기본값·알리기만이 아니다")
        if not old_.legacy or not old_.blocks("본문 종결") or old_.rule("셀 세로 정렬") != ("가운데", "확정"):
            _bad.append("쓰던 폴더(절 없음 · 과업 있음)가 2.x 값을 확정으로 안 읽는다")
        _q = []
        if P.run(_tmp, ["seed"], _q.append) != 0 or P.load(_tmp).present:
            _bad.append("seed 미리보기가 썼다")
        P.run(_tmp, ["seed", "--apply"], _q.append)
        P.run(_tmp, ["set", "셀 세로 정렬", "가운데", "--why", "결재본 4건 중 4건", "--apply"], _q.append)
        p1 = P.load(_tmp)
        if not p1.present or p1.rule("셀 세로 정렬") != ("가운데", "잠정") or p1.blocks("셀 세로 정렬") or not p1.judged("셀 세로 정렬"):
            _bad.append("set 은 잠정(알리기만)이어야 한다 %r" % (p1.rule("셀 세로 정렬"),))
        if P.run(_tmp, ["confirm", "셀 세로 정렬", "", "--apply"], _q.append) != 2:
            _bad.append("사용자 말 없이 확정된다")
        P.run(_tmp, ["confirm", "셀 세로 정렬", "네 가운데로 해주세요", "--apply"], _q.append)
        P.run(_tmp, ["set", "근거 순서", "법령 → 지침 → 계획", "--apply"], _q.append)
        p2 = P.load(_tmp)
        if not p2.blocks("셀 세로 정렬") or "근거 순서" not in p2.notes or p2.bad:
            _bad.append("confirm·글 관행 %r · %r" % (p2.rule("셀 세로 정렬"), p2.bad))
        if P.run(_tmp, ["set", "본문 종결", "아무거나", "--apply"], _q.append) != 2:
            _bad.append("틀 밖의 값을 받는다")
        raw = io.open(sp, encoding="utf-8", newline="").read()
        if raw.count("\r\n") != raw.count("\n") or raw.count("## %d." % P.SEC) != 1 or "네 가운데로" not in raw \
                or len([l for l in raw.split("\n") if l.startswith("| 2026-") and "문서 관행" in l]) < 3:
            _bad.append("절 쓰기 — 줄끝·절 하나·사용자 말·변경 기록")
        # 손으로 망가진 줄은 막지 않는 쪽으로 · 모르는 새 형식은 읽지도 쓰지도 않는다
        t = raw.replace("\r\n", "\n")
        io.open(sp, "w", encoding="utf-8").write(t.replace("| 본문 종결 | 자유 | 기본값 |", "| 본문 종결 | 명사로 | 확실 |"))
        p3 = P.load(_tmp)
        if len(p3.bad) != 2 or p3.blocks("본문 종결") or not p3.blocks("셀 세로 정렬"):
            _bad.append("못 읽는 줄 처리 %r" % (p3.bad,))
        io.open(sp, "w", encoding="utf-8").write(t.replace("(형식 %d)" % P.FORMAT, "(형식 %d)" % (P.FORMAT + 1)))
        p4 = P.load(_tmp)
        if not p4.newer or p4.blocks("셀 세로 정렬") or P.run(_tmp, ["set", "본문 종결", "서술형", "--apply"], _q.append) != 1 \
                or io.open(sp, encoding="utf-8").read().count("서술형"):
            _bad.append("모르는 새 형식을 읽거나 쓴다")
        # 쓰던 폴더의 이사 — adopt 가 2.x 값을 확정으로 적는다
        os.remove(sp)
        io.open(sp, "w", encoding="utf-8").write(base)
        os.makedirs(os.path.join(_tmp, "○○ 1차", "1. 운영 계획(안)[○○사업 기결재]"))
        if not P.load(_tmp).legacy or P.run(_tmp, ["seed", "--apply"], _q.append) != 1:
            _bad.append("쓰던 폴더에 seed 가 된다(막던 검사가 풀린다)")
        P.run(_tmp, ["adopt", "--apply"], _q.append)
        p5 = P.load(_tmp)
        if p5.legacy or not p5.present or any(not p5.blocks(k) for k in ("본문 종결", "줄 나눔", "공문 날짜 빈칸", "항목명 벌림", "셀 세로 정렬")):
            _bad.append("adopt 뒤 값 %r" % ([(k, p5.rule(k)) for k in ("본문 종결", "줄 나눔")],))
        # 이 폴더 — 절이 읽히는가
        if root:
            pr = P.load(root)
            for k, v, why in pr.bad:
                warn.append("`_설정.md` 「문서 관행」 — %s = %r · %s (그 항목은 막지 않는다)" % (k, v, why))
            if pr.newer:
                warn.append("`_설정.md` 「문서 관행」 절이 이 스킬이 모르는 형식(%s)이다 — 스킬을 갱신한다" % pr.format)
            elif pr.legacy:
                warn.append("3.0 전에 쓰던 작업 폴더다 — 「문서 관행」 절이 없다. 2.x 값을 확정으로 읽어 전과 같게 막는다 · `profile adopt` 로 이 폴더에 적는다")
        if _bad:
            fail.append("문서 관행 — " + " · ".join(_bad))
        else:
            ok.append("문서 관행 — 틀 %d항목 · 절 읽기/쓰기(줄끝 · 변경 기록) · set 은 잠정 · 확정은 사용자 말이 있어야 · 못 읽는 줄은 안 막음"
                      " · 새 형식은 안 건드림 · 새 폴더는 기본값 · 쓰던 폴더는 2.x 값을 확정으로(adopt)" % len(cat))
    except Exception as e:                                   # noqa: BLE001
        fail.append("문서 관행 자기 테스트가 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_layers(ok, fail, warn):
    """3.0 — 같은 문서를 **세 벌의 사용자 층**으로 검사한다: 빈 층(알리기만) · 2.x 층(전처럼 막음) · 다른 기관의 층(그 기관 방식이면 통과)."""
    import shutil
    import subprocess
    import tempfile
    import zipfile as _zf
    _tmp = tempfile.mkdtemp(prefix="gongmun_layers_")
    _env0 = os.environ.get("GONGMUN_PRACTICE")
    try:
        import practice as P
        here = os.path.dirname(os.path.abspath(__file__))
        src = os.path.join(SKELETON, "gongmun", "plan-internal.hwpx")
        base = "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n| 2026-01-01 | 최초 작성 | 사용자 입력 |\n"

        def make(root, keep_word=False):
            """서술형 종결 둘 · 항목명 벌림 하나 · 일반 공백 날짜 하나가 든 공문 (+ 줄 나눔을 글자로 바꾼 판)."""
            T = os.path.join(root, "○○ 1차", "1. 운영 계획(안)[○○사업 미결재]")
            os.makedirs(T, exist_ok=True)
            dst = os.path.join(T, "공문 운영 계획(안).hwpx")
            with _zf.ZipFile(src) as zi, _zf.ZipFile(dst, "w", _zf.ZIP_DEFLATED) as zo:
                for it in zi.infolist():
                    data = zi.read(it.filename)
                    if it.filename == "Contents/section0.xml":
                        x = data.decode("utf-8")
                        x = x.replace("가. ○○○명: ○○○", "가. 사 업 명: 2026. 3. 5. 시작하는 사업을 운영하였다", 1)
                        x = x.replace("나. 일시: ○○○", "나. 일시: 본 사업은 다음과 같이 추진하였다", 1)
                        # 「1. 관련」의 날짜는 고정폭 빈칸으로 — 골격은 편람 기본 모양(보통 빈칸)이다(3.0)
                        if "(0000. 0. 0.)" not in x:
                            raise AssertionError("골격 공문의 날짜 자리가 편람 기본 모양(0000. 0. 0.)이 아니다")
                        x = x.replace("(0000. 0. 0.)", "(0000.<hp:fwSpace/>0.<hp:fwSpace/>0.)", 1)
                        data = x.encode("utf-8")
                    elif it.filename == "Contents/header.xml" and keep_word:
                        data = data.replace(b'breakNonLatinWord="BREAK_WORD"', b'breakNonLatinWord="KEEP_WORD"')
                    zo.writestr(it, data)
            return dst

        def check(dst, ref=None, mode=None):
            e = dict(os.environ)
            e.pop("GONGMUN_PRACTICE", None)
            if mode:
                e["GONGMUN_PRACTICE"] = mode
            o = subprocess.run([sys.executable, os.path.join(here, "check.py"), dst] + ([ref] if ref else []),
                               env=e, **_enc.RUN).stdout
            ok_, bad_, warn_ = judge_3_검사(o)
            return o, [b[:1] for b in bad_]

        _bad = []
        # ① 빈 층 — 과업 밖 임시 파일: 서식 관행은 막지 않는다
        R1 = os.path.join(_tmp, "빈")
        os.makedirs(R1)
        d1 = make(R1)
        o, blk = check(d1, mode="free")
        if set(blk) & set("㉖㉜㊻㊿㉗⑩"):
            _bad.append("빈 층이 서식 관행으로 막는다 %r" % blk)
        if "㉖ 서술형 종결 0건" not in o or "㊻ 항목명 벌림 0건" not in o:
            _bad.append("빈 층의 요약 줄")
        # ② 2.x 층 — 전과 같게 막는다
        o, blk = check(d1, mode="2x")
        if not {"㉖", "㉜", "㊻"} <= set(blk):
            _bad.append("2.x 층이 전처럼 안 막는다 %r" % blk)
        # ②-2 `_설정.md` 는 있고 절이 없는데 과업이 있다 → 2.x 층으로 읽힌다(덮어쓰기 없이)
        io.open(os.path.join(R1, "_설정.md"), "w", encoding="utf-8").write(base)
        o, blk = check(d1)
        if not {"㉖", "㉜", "㊻"} <= set(blk):
            _bad.append("절 없는 쓰던 폴더가 2.x 값으로 안 읽힌다 %r" % blk)
        # ③ 다른 기관의 층 — 서술형 · 벌려 씀 · 일반 공백이 그 기관의 확정 관행이면 같은 문서가 통과한다
        R3 = os.path.join(_tmp, "타 부서")
        os.makedirs(R3)
        io.open(os.path.join(R3, "_설정.md"), "w", encoding="utf-8").write(base)
        _q = []
        P.run(R3, ["seed", "--apply"], _q.append)
        for k, v in (("본문 종결", "서술형"), ("항목명 벌림", "벌려 씀"), ("줄 나눔", "글자")):
            P.run(R3, ["confirm", k, v, "우리는 그렇게 씁니다", "--apply"], _q.append)
        d3 = make(R3, keep_word=True)
        o, blk = check(d3)
        if set(blk) & set("㉖㉜㊻㊿"):
            _bad.append("다른 기관의 확정 관행대로 쓴 문서를 막는다 %r" % blk)
        # ③-1 (3.0.1) 2.x 층에서 막는 관행 검사 줄은 전부 「문서 관행 확정」을 단다 — ㉖·㉜ 만 달고 ㊿·㊻ 은 빠져 있었다
        o2, blk2 = check(d3, mode="2x")
        _untag = [l for l in o2.splitlines() if re.match(r"^(㉖|㊻|㊿|㉗|⑩|⑯) ❌", l) and "문서 관행" not in l]
        if "㊿" not in blk2 or _untag:
            _bad.append("막는 관행 검사 줄에 꼬리표가 없다 %r" % _untag[:2])
        # ③-2 그 기관이 날짜를 일반 공백으로 쓰면, 문서에 든 고정폭 빈칸 날짜가 거꾸로 걸린다(값이 방향을 정한다)
        P.run(R3, ["confirm", "공문 날짜 빈칸", "일반", "일반 공백으로 씁니다", "--apply"], _q.append)
        o, blk = check(d3)
        if "㉜" not in blk or "공문 날짜에 고정폭 빈칸" not in o or "공문 날짜에 일반 공백" in o:
            _bad.append("「공문 날짜 빈칸 = 일반」이 고정폭을 안 잡는다")
        P.run(R3, ["set", "공문 날짜 빈칸", "자유", "--apply"], _q.append)
        # ④ 잠정은 알리기만 · 확정하면 막는다
        P.run(R3, ["set", "항목명 벌림", "붙여 씀", "--apply"], _q.append)
        o, blk = check(d3)
        if "㊻" in blk or "㊻ ⚠ 항목명 벌림" not in o or "㊻ 항목명 벌림 0건" not in o:
            _bad.append("잠정 항목이 막거나 알리지 않는다")
        P.run(R3, ["confirm", "항목명 벌림", "붙여 씀", "붙여 쓰는 게 맞아요", "--apply"], _q.append)
        o, blk = check(d3)
        if "㊻" not in blk:
            _bad.append("확정한 항목이 안 막는다")
        # ⑤ 값이 자유여도 복제원과 달라진 자리는 알린다(막지 않는다)
        R5 = os.path.join(_tmp, "복제원")
        os.makedirs(R5)
        d5 = make(R5, keep_word=True)
        o, blk = check(d5, ref=src, mode="free")
        if "㊿" in blk or "복제원이 「어절」다" not in o:
            _bad.append("복제원 대조(잠정 근거)가 없다")
        # ⑥ 저장할 때 맞춤도 층을 따른다 — 빈 층은 그대로 두고, 2.x 층은 어절로 맞춘다
        import hwpx as _E
        for mode, want in (("free", True), ("2x", False)):
            os.environ["GONGMUN_PRACTICE"] = mode
            _E.DOCNAME = None
            _E._PRAC[0] = None
            b = _E.load(d5)
            n0 = sum(1 for bs in _E.hroot.iter(_E.QH("breakSetting")) if bs.get("breakNonLatinWord") == "KEEP_WORD")
            with contextlib_redirect():
                _E.save()
            _E.load(b)
            n1 = sum(1 for bs in _E.hroot.iter(_E.QH("breakSetting")) if bs.get("breakNonLatinWord") == "KEEP_WORD")
            if not n0 or (n1 > 0) != want:
                _bad.append("저장할 때 맞춤(%s) — KEEP_WORD %d → %d" % (mode, n0, n1))
            shutil.rmtree(b, ignore_errors=True)
        if _bad:
            fail.append("사용자 층 세 벌 — " + " · ".join(_bad))
        else:
            ok.append("사용자 층 세 벌 — 빈 층은 서식 관행을 알리기만 · 2.x 층은 전처럼 막음 · 다른 기관의 확정 관행(서술형·벌려 씀·일반 공백·글자)이면 통과"
                      " · 잠정은 알리고 확정하면 막음 · 복제원과 달라진 자리 알림 · 저장할 때 맞춤도 층을 따른다")
    except Exception as e:                                   # noqa: BLE001
        fail.append("사용자 층 세 벌 시험이 죽는다 — %s" % e)
    finally:
        if _env0 is None:
            os.environ.pop("GONGMUN_PRACTICE", None)
        else:
            os.environ["GONGMUN_PRACTICE"] = _env0
        try:
            import hwpx as _E2
            _E2.DOCNAME = None
            _E2._PRAC[0] = None
        except Exception:                                    # noqa: BLE001
            pass
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_measure(ok, fail, warn):
    """3.0 — 결재본 세기: 재기 · 잠정까지만 적기 · 확정 후보 제안 · 확정 값과 어긋나면 알리기만 · 캐시는 작업 폴더 밖."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_measure_")
    _c0 = os.environ.get("GONGMUN_CACHE_HOME")
    os.environ["GONGMUN_CACHE_HOME"] = os.path.join(_tmp, "캐시")
    try:
        import measure as M
        import practice as P
        _bad, _q = [], []
        R = os.path.join(_tmp, "작업")
        os.makedirs(R)
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write(
            "## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n| 2026-01-01 | 최초 작성 | 사용자 입력 |\n")
        P.run(R, ["seed", "--apply"], _q.append)
        gm, at = os.path.join(SKELETON, "gongmun", "plan-internal.hwpx"), os.path.join(SKELETON, "attach", "plan-chapters.hwpx")
        v = M.doc(gm)
        if v.get("종류") != "공문" or v.get("줄 나눔") != "어절" or v.get("셀 세로 정렬") != "가운데" or M.doc(at).get("금액 열 정렬") != "오른쪽":
            _bad.append("재기 %r" % v)
        if M.doc(os.path.join(R, "_설정.md")) != {}:
            _bad.append("hwpx 가 아닌 파일을 쟀다")
        for i in range(2):                                   # 2건 — 아직 확정을 제안하지 않는다
            T = os.path.join(R, "○○ 1차", "%d. 운영 계획(안)[○○사업 기결재]" % (i + 1))
            os.makedirs(os.path.join(T, ATTACH))
            shutil.copy(gm, os.path.join(T, "공문 운영 계획(안) %d.hwpx" % (100 + i)))
        o = []
        M.run(R, "build", [], False, o.append)
        if any("확정으로 올릴 만한" in l for l in o) or P.load(R).rule("줄 나눔") != ("자유", "기본값"):
            _bad.append("2건으로 확정을 제안하거나 미리보기가 썼다")
        for i in range(2, 4):
            T = os.path.join(R, "○○ 1차", "%d. 운영 계획(안)[○○사업 기결재]" % (i + 1))
            os.makedirs(os.path.join(T, ATTACH))
            shutil.copy(gm, os.path.join(T, "공문 운영 계획(안) %d.hwpx" % (100 + i)))
            shutil.copy(at, os.path.join(T, ATTACH, "붙임1_운영 계획(안).hwpx"))
        o = []
        M.run(R, "build", [], True, o.append)
        p1 = P.load(R)
        if p1.rule("줄 나눔") != ("어절", "잠정") or p1.blocks("줄 나눔") or not any("확정으로 올릴 만한" in l for l in o):
            _bad.append("build — 잠정으로 적고 확정은 제안만 %r" % (p1.rule("줄 나눔"),))
        if not os.path.isdir(os.environ["GONGMUN_CACHE_HOME"]) or any("measure" in f for f in os.listdir(R)):
            _bad.append("캐시 자리")
        P.run(R, ["confirm", "줄 나눔", "글자", "글자 단위로 씁니다", "--apply"], _q.append)
        o = []
        M.run(R, "update", [], True, o.append)
        if P.load(R).rule("줄 나눔") != ("글자", "확정") or not any("관행이 바뀐 것 같다" in l for l in o):
            _bad.append("확정 값을 혼자 바꾸거나 어긋남을 안 알린다")
        o = []
        M.after_approve(R, o.append)
        if not any("바뀐 것 같다" in l for l in o) or not any("올릴 만한" in l for l in o):
            _bad.append("결재 전환 뒤 알림 %r" % o)
        if _bad:
            fail.append("문서 관행 세기 — " + " · ".join(_bad))
        else:
            ok.append("문서 관행 세기 — 결재본 재기 · 3건 미만은 제안 안 함 · 적는 것은 잠정까지 · 확정 후보 제안 · 확정 값과 어긋나면 알리기만 · 캐시는 작업 폴더 밖")
    except Exception as e:                                   # noqa: BLE001
        fail.append("문서 관행 세기 시험이 죽는다 — %s" % e)
    finally:
        if _c0 is None:
            os.environ.pop("GONGMUN_CACHE_HOME", None)
        else:
            os.environ["GONGMUN_CACHE_HOME"] = _c0
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_labels(ok, fail, warn):
    """3.0 — 폴더 라벨 형식도 사용자 층: `_설정.md` §3 의 형식·낱말로 읽고·짓고·결재 전환한다. 기본 형식은 그대로."""
    global LABELS
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_labels_")
    _keep = LABELS
    try:
        _bad = []
        d0 = Labels()
        if d0.custom or d0.make("3", "계획(안)", "○○사업") != "3. 계획(안)[○○사업 미결재]" \
                or d0.flip("3. 계획(안)[○○사업 미결재]", "기결재") != "3. 계획(안)[○○사업 기결재]":
            _bad.append("기본 형식이 달라졌다")
        L = Labels("{순번}_{문서명}_{날짜}[{결재상태}]", ("진행", "완료"))
        a = L.parse("03_운영 계획(안)_250312[완료]") or {}
        if L.error or (a.get("seq"), a.get("title"), a.get("state"), a.get("date")) != ("03", "운영 계획(안)", "기결재", "250312"):
            _bad.append("사용자 형식 읽기 %r" % (a,))
        if L.make("04", "평가 계획(안)", "○○사업", "미결재", date="261202") != "04_평가 계획(안)_261202[진행]" \
                or L.flip("04_평가 계획(안)_261202[진행]", "기결재") != "04_평가 계획(안)_261202[완료]" \
                or L.rename("04_평가 계획(안)_261202[진행]", "수정 평가 계획(안)") != "04_수정 평가 계획(안)_261202[진행]":
            _bad.append("사용자 형식 짓기·전환·개명")
        if not Labels("{문서명}[{상태}]").error or not Labels("{문서명}:{결재상태}").error or Labels("{문서명}[{상태}]").custom:
            _bad.append("못 읽는 형식을 받는다(기본 형식으로 돌아가야 한다)")
        # 작업 폴더에서 — §3 을 읽어 켠다 · 기본 형식 이름도 계속 읽는다 · prepare 가 그 형식으로 짓는다
        R = _tmp
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write(
            "## 2. 사업명\n\n```\n○○사업\n```\n\n## 3. 폴더 라벨\n\n```\n"
            "{순번}_{문서명}_{날짜}[{결재상태}]        03_운영 계획(안)_250312[완료]\n```\n\n"
            "| 어휘 | 값 |\n|---|---|\n| 결재 전 | `진행` |\n| 결재 뒤 | `완료` |\n\n## 4. 계층\n")
        st = settings(R)
        if st["라벨_형식"] != "{순번}_{문서명}_{날짜}[{결재상태}]" or st["라벨_낱말"] != ("진행", "완료"):
            _bad.append("§3 읽기 %r %r" % (st["라벨_형식"], st["라벨_낱말"]))
        use_labels(R)
        B = os.path.join(R, "○○사업")
        for n in ("01_운영 계획(안)_250301[완료]", "02_평가 계획(안)_250401[진행]", "9. 옛 꼴 계획(안)[○○사업 기결재]", "메모"):
            os.makedirs(os.path.join(B, n))
        got = sorted((os.path.basename(p), i["state"]) for p, i in walk_tasks(R))
        if got != [("01_운영 계획(안)_250301[완료]", "기결재"), ("02_평가 계획(안)_250401[진행]", "미결재"), ("9. 옛 꼴 계획(안)[○○사업 기결재]", "기결재")]:
            _bad.append("과업 훑기 %r" % (got,))
        r = prepare_task(R, "○○사업", "결과보고", project="○○사업", apply=True)
        nm = os.path.basename(r["target"])
        if not re.match(r"^10_결과보고_\d{6}\[진행\]$", nm) or not os.path.isdir(r["target"]):
            _bad.append("prepare 가 이 폴더의 형식으로 안 짓는다 %r" % nm)
        if _bad:
            fail.append("폴더 라벨 형식 — " + " · ".join(_bad))
        else:
            ok.append("폴더 라벨 형식 — `_설정.md` §3 의 형식·낱말로 읽기·짓기·결재 전환·개명 · 기본 형식은 그대로 · 섞여 있어도 둘 다 읽음 · 못 읽는 형식은 기본으로")
    except Exception as e:                                   # noqa: BLE001
        fail.append("폴더 라벨 형식 시험이 죽는다 — %s" % e)
    finally:
        LABELS = _keep
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_31(ok, fail, warn):
    """3.1 — 현장 사용 보고: 기준본의 구성·내용을 못 살림 · 장황함 · 단계 건너뜀.
    기준본 읽기(`study.measure`·뼈대) · 원고 「기준본에서 읽은 것」·「구성 대조」 판정 · 검사 ⓛ 분량 · 게이트 ③ 이 ⓛ 를 막는다."""
    import shutil
    import tempfile
    import zipfile
    import study as ST
    _tmp = tempfile.mkdtemp(prefix="gongmun_31_")
    _bad = []
    try:
        sk = skeleton_dirs()
        _att = sk.get("붙임") or ""
        _gm = sk.get("공문") or ""
        if os.path.isdir(_att):
            _att = next((os.path.join(_att, f) for f in sorted(os.listdir(_att)) if f.endswith(".hwpx")), "")
        if os.path.isdir(_gm):
            _gm = next((os.path.join(_gm, f) for f in sorted(os.listdir(_gm)) if f.endswith(".hwpx")), "")
        # ① 뼈대 — 한 줄 상자 장 머리(Ⅰ │ 개요)를 장으로 · 공문 「붙임」 목록 번호를 장으로 읽지 않는다
        ma = ST.measure(_att)
        tops = [h["label"] for h in ma["heads"] if h["lv"] == 0]
        if ma["top"] != "상자" or len(tops) != 5 or not tops[0].startswith("Ⅰ"):
            _bad.append("붙임 골격 뼈대 — 맨 위 %r · 장 %r" % (ma["top"], tops))
        mg = ST.measure(_gm)
        gt = [h["label"] for h in mg["heads"] if h["lv"] == 0]
        if gt[:1] != ["1. 관련"] or gt[-1:] != ["붙임"] or len(gt) != 3:
            _bad.append("공문 골격 뼈대 — %r (1. 관련 · 2. … · 붙임 셋이어야 한다)" % gt)
        if ST.level_of("2026. 8. 10. 시행")[0] is not None or ST.level_of("간. 이상")[0] is not None:
            _bad.append("날짜·낱말을 항목 기호로 읽었다")
        # 실제 결재본에서 놓친 꼴 (12-11 사용자 결재본 확인) — 번호 뒤 숫자로 시작하는 항목 · 비율 쌍점 · 괄호로 시작하는 장 이름
        for _t9, _want in (("4. 1:다 대면 컨설팅 운영", "4. 1:다 대면 컨설팅 운영"), ("1. 1라운드 진출자 멘토링", "1. 1라운드 진출자 멘토링"),
                           ("가. 일시: 2026. 12. 1.", "가. 일시"), ("가.일시:2026", "가.일시"), ("5. [○○] 프로젝트 내 위치", "5. [○○] 프로젝트 내 위…")):
            if ST.level_of(_t9)[0] is None or ST.label(_t9) != _want:
                _bad.append("항목 「%s」 — 기호 %r · 이름 %r (기대 %r)" % (_t9, ST.level_of(_t9)[1], ST.label(_t9), _want))
        if ST.level_of("12. 25.(목) 14:00")[0] is not None:
            _bad.append("날짜 줄 「12. 25.(목)」을 항목으로 읽었다")
        if ST.label("1. 관련: ○○과-1234(2026. 3. 4.)") != "1. 관련":
            _bad.append("장 머리에 사실(번호·날짜)이 묻어 나간다 — %r" % ST.label("1. 관련: ○○과-1234(2026. 3. 4.)"))
        # ② 원고 판정
        sm = ("<!-- 분량: 공문=200 · 붙임=300 -->\n<!-- 구성 대조 칸: 공문 · 1. 관련 | 붙임 · Ⅰ 개요 | 붙임 · Ⅱ 일정 -->\n")
        learned = "## 기준본에서 읽은 것\n- 공문은 관련·본문·붙임 세 덩어리\n- 개요 항목은 한 줄씩\n- 배경·기대효과 장이 없다\n\n"
        comp = ("## 구성 대조\n| 기준본 장 | 원고 장 | 판정 | 사유 |\n|---|---|---|---|\n"
                "| 공문 · 1. 관련 | 1. 관련 | 같음 | |\n| 붙임 · Ⅰ 개요 | Ⅰ 개요 | 같음 | |\n"
                "| 붙임 · Ⅱ 일정 | — | 뺌 | 하루 행사라 일정표가 필요 없다 |\n")
        cases = (("기준본을 안 읽음", learned + comp, None, True),
                 ("두 절 다 있음", learned + comp, sm, False),
                 ("읽은 것 없음", comp, sm, True),
                 ("읽은 것 두 줄", learned.replace("- 배경·기대효과 장이 없다\n", ""), sm, True),
                 ("구성 대조 없음", learned, sm, True),
                 ("기준본 장 빠짐", learned + comp.replace("| 붙임 · Ⅱ 일정 | — | 뺌 | 하루 행사라 일정표가 필요 없다 |\n", ""), sm, True),
                 ("뺌인데 사유 없음", learned + comp.replace("하루 행사라 일정표가 필요 없다", ""), sm, True),
                 ("더함인데 사유 자리표", learned + comp + "| — | Ⅲ 기대효과 | 더함 | {사유} |\n", sm, True),
                 ("판정 낱말이 아님", learned + comp.replace("| Ⅰ 개요 | 같음 |", "| Ⅰ 개요 | ✅ |"), sm, True),
                 ("기준본 없음 — 기본 골격", "", "<!-- 기준본 없음 · 기본 골격 -->\n", False))
        # 장을 많이 더하면 알린다 — 기준본 장 9개에 셋을 더한 실제 사례
        _sm9 = "<!-- 구성 대조 칸: %s -->\n" % " | ".join("붙임 · Ⅰ%d 장" % k for k in range(9))
        _cmp9 = ("## 구성 대조\n| 기준본 장 | 원고 장 | 판정 | 사유 |\n|---|---|---|---|\n"
                 + "".join("| 붙임 · Ⅰ%d 장 | 같은 장 | 같음 | |\n" % k for k in range(9))
                 + "".join("| — | 새 장 %d | 더함 | 공고문에 있어서 |\n" % k for k in range(3)))
        _b9, _w9 = ST.judge(learned + _cmp9, _sm9)
        if _b9 or not any("더한 장이 3개" in x for x in _w9):
            _bad.append("기준본 9장에 셋을 더했는데 경고가 없다 — %r %r" % (_b9, _w9))
        for name, md, sm_, want in cases:
            b, _w = ST.judge(md, sm_)
            if bool(b) != want:
                _bad.append("원고 판정 「%s」 — %s" % (name, "막아야 하는데 통과" if want else "통과해야 하는데 막음: %s" % b[:1]))
        # 뺀 장은 경고로 하나하나 보인다 · changes() 는 뺌·더함만 (확인 없이 지을 때 build 가 이것을 막는다)
        _bd, _wd = ST.judge(learned + comp, sm)
        _chd = ST.changes(learned + comp + "| — | Ⅲ 시상 | 더함 | 공고에 시상이 있다 |\n")
        if _bd or not any("기준본 장 1개를 뺐다" in x and "「붙임 · Ⅱ 일정」" in x for x in _wd) \
                or [c[0] for c in _chd] != ["뺌", "더함"] or _chd[1][1] != "Ⅲ 시상" or ST.changes(learned):
            _bad.append("뺀 장 경고 · 구성 바꿈 목록 — %r %r" % (_wd, _chd))
        # ①-2 표 없는 꼴 넷 · 점 없는 번호 상자 · 자리표 ○○ 는 항목 기호가 아니다
        _HEAD = ('<?xml version="1.0" encoding="UTF-8"?><hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
                 'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph">')

        def _doc(name, lines, pairs=None, autohead=False):
            dst = os.path.join(_tmp, name)
            zin, zout = zipfile.ZipFile(_att), zipfile.ZipFile(dst, "w")
            for it in zin.infolist():
                data = zin.read(it.filename)
                if it.filename == "Contents/header.xml" and autohead:
                    # 문단 모양 1·2 를 한글 개요 1·2단계로 — 「□ ○」를 글자로 치지 않고 문단 머리로 다는 문서
                    x = data.decode("utf-8")
                    for pid, lv in (("1", "0"), ("2", "1")):
                        x = re.sub(r'(<hh:paraPr id="%s"[^>]*>(?:(?!</hh:paraPr>).)*?)<hh:heading type="NONE" idRef="0" level="0"/>' % pid,
                                   r'\1<hh:heading type="OUTLINE" idRef="0" level="%s"/>' % lv, x, count=1, flags=re.S)
                    data = x.encode("utf-8")
                if it.filename == "Contents/section0.xml":
                    if lines is not None:
                        data = (_HEAD + "".join(('<hp:p paraPrIDRef="%s"><hp:run><hp:t>%s</hp:t></hp:run></hp:p>' % l)
                                                if isinstance(l, tuple) else
                                                "<hp:p><hp:run><hp:t>%s</hp:t></hp:run></hp:p>" % l for l in lines)
                                + "</hs:sec>").encode("utf-8")
                    else:
                        x = data.decode("utf-8")
                        for a_, b_ in pairs:
                            x = x.replace(a_, b_)
                        data = x.encode("utf-8")
                zout.writestr(it, data)
            zout.close()
            zin.close()
            return dst
        _lay = (("□ ○ -", ["□ 추진 목적", "○ 역량 강화", "□ 추진 개요", "○ 기간: 12월", "- 세부", "□ 소요 예산", "○ 총 1,000천원"],
                 "□", 3, "○"),
                ("1. 가.", ["1. 개요", "가. 목적", "2. 운영 결과", "가. 참여", "3. 향후 계획"], "1.", 3, "가."),
                ("Ⅰ. 1.", ["Ⅰ. 추진 개요", "1. 목적", "Ⅱ. 추진 결과", "1. 실적", "Ⅲ. 향후 계획"], "Ⅰ.", 3, "1."),
                ("공문 가.", ["○○과에서는 「○○」을 운영하고자 합니다.", "가. 일시: 12월", "나. 장소: 101호", "다. 내용: 멘토링",
                            "붙임  1. 운영 계획(안) 1부.", "2. 명단 1부.  끝."], "가.", 4, None))
        for nm, lines, want_top, want_n, want_second in _lay:
            m_ = ST.measure(_doc("lay.hwpx", lines))
            t0 = [h for h in m_["heads"] if h["lv"] == 0]
            t1 = [h for h in m_["heads"] if h["lv"] == 1]
            if m_["top"] != want_top or len(t0) != want_n or (want_second and (not t1 or t1[0]["mark"] != want_second)) \
                    or (want_second is None and t1):
                _bad.append("꼴 「%s」 — 맨 위 %r · 장 %r · 둘째 %r" % (nm, m_["top"], [h["label"] for h in t0], [h["label"] for h in t1][:2]))
        # 읽기 지도 — 고정폭 빈칸(Alt+Space)·묶음 빈칸도 한 글자다(3.1.2). 버리면 날짜가 붙고 뒤 줄 시작이 밀린다
        import readmap as _RM
        from lxml import etree as _ET
        _px = _ET.fromstring('<hp:p xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"><hp:run><hp:t>'
                             '관련: ○○과-1(2026.<hp:fwSpace/>1.<hp:fwSpace/>9.)<hp:nbSpace/>끝.</hp:t></hp:run></hp:p>')
        if _RM.ptext(_px) != "관련: ○○과-1(2026.　1.　9.) 끝.":
            _bad.append("읽기 지도가 빈칸 요소를 버린다 — %r" % _RM.ptext(_px))
        # 고정 문구 — 앞 결재본들에서 글자 그대로 되풀이된 줄만 · 날짜가 바뀐 줄 · 금액 줄 · 장 머리는 아니다
        _f1 = _doc("fx1.hwpx", ["1. 관련: ○○과-1(2026. 1. 2.)", "2. 다음과 같이 운영하고자 합니다.",
                                "  가. 교육명: 2026 창업 특강", "  나. 일시: 2026. 3. 4.(수)",
                                "  다. 강의내용: 청년 창업가의 실제 창업 사례 특강", "  라. 소요예산: 금100,000원"])
        _f2 = _doc("fx2.hwpx", ["1. 관련: ○○과-1(2026. 1. 2.)", "2. 다음과 같이 운영하고자 합니다.",
                                "  가. 교육명: 2026 창업 특강", "  나. 일시: 2026. 4. 8.(수)",
                                "  다. 강의내용: 청년 창업가의 실제 창업 사례 특강", "  라. 소요예산: 금100,000원"])
        _fx = ST.fixed_lines(_f1, [_f2])
        if not any("강의내용" in x for x in _fx) or any("일시" in x or "소요예산" in x for x in _fx) or ST.fixed_lines(_f1, []):
            _bad.append("고정 문구 — %r" % _fx)
        _bx = ST.measure(_doc("box.hwpx", None, [(">Ⅰ<", ">1<"), (">Ⅱ<", ">2<"), (">Ⅲ<", ">3<"), (">Ⅳ<", ">4<"), (">Ⅴ<", ">5<")]))
        _b0 = [h["label"] for h in _bx["heads"] if h["lv"] == 0]
        _b1 = [h["label"] for h in _bx["heads"] if h["lv"] == 1]
        if _bx["top"] != "상자" or len(_b0) != 5 or not _b0[0].startswith("1 ") or not _b1 or not _b1[0].startswith("1."):
            _bad.append("점 없는 번호 상자(「1 │ 개요」) — 맨 위 %r · 장 %r · 둘째 %r" % (_bx["top"], _b0, _b1[:2]))
        _ah = ST.measure(_doc("auto.hwpx", [("1", "추진 배경"), ("2", "역량 강화가 필요하다"), ("1", "추진 계획"),
                                            ("2", "12월에 운영한다"), ("2", "멘토 2명"), ("1", "소요 예산")], autohead=True))
        _a0 = [h["label"] for h in _ah["heads"] if h["lv"] == 0]
        if _ah["top"] != "자동" or len(_a0) != 3 or not _a0[0].endswith("추진 배경"):
            _bad.append("한글 자동 머리(개요 1·2단계) — 맨 위 %r · 장 %r" % (_ah["top"], _a0))
        # 본문을 통째로 담은 틀 표(2행 1열) — 표가 아니라 본문으로 읽는다(공개 공고문 꼴)
        _cell = lambda ls: ("<hp:tc><hp:subList>" + "".join("<hp:p><hp:run><hp:t>%s</hp:t></hp:run></hp:p>" % x for x in ls)
                            + "</hp:subList></hp:tc>")
        _frame_xml = ('<hp:p><hp:run><hp:tbl rowCnt="2" colCnt="1"><hp:tr>%s</hp:tr><hp:tr>%s</hp:tr></hp:tbl></hp:run></hp:p>'
                      % (_cell(["&lt; 모집 개요 &gt;", "◇ 모집대상 : 관심 있는 국민", "◇ 모집인원 : 50명", "◇ 모집기간 : 6월"]),
                         _cell(["&lt; 활동 개요 &gt;", "◇ 주요활동 : 의견 수렴", "◇ 활동기간 : 1년", "◇ 활동지원 : 위촉장"])))
        _fd = os.path.join(_tmp, "frame.hwpx")
        _zi, _zo = zipfile.ZipFile(_att), zipfile.ZipFile(_fd, "w")
        for _it in _zi.infolist():
            _data = _zi.read(_it.filename)
            if _it.filename == "Contents/section0.xml":
                _data = (_HEAD + "<hp:p><hp:run><hp:t>○○ 모집 공고</hp:t></hp:run></hp:p>" + _frame_xml + "</hs:sec>").encode("utf-8")
            _zo.writestr(_it, _data)
        _zo.close()
        _zi.close()
        _fr = ST.measure(_fd)
        _f0 = [h["label"] for h in _fr["heads"] if h["lv"] == 0]
        _f1 = [h["label"] for h in _fr["heads"] if h["lv"] == 1]
        if _fr["top"] != "<>" or len(_f0) != 2 or len(_f1) != 6 or _fr["tables"] != 0 or _fr["chars"] < 60:
            _bad.append("틀 표 안 본문 — 맨 위 %r · 장 %r · 둘째 %d · 표 %d · 서술 %d"
                        % (_fr["top"], _f0, len(_f1), _fr["tables"], _fr["chars"]))
        # 하위 결재 — 0순위 상위 결재(종류가 다르다)는 구성의 본보기에서 빼고, 변경 결재의 원 결재는 본보기로 둔다
        _row = lambda r, k, t: {"rank": r, "kind": k, "task": t, "path": t + "/" + k + ".hwpx", "foreign": None}
        _c = {"rows": [_row(0, "공문", "/w/1. 계획"), _row(0, "붙임", "/w/1. 계획"), _row(1, "공문", "/w/2-1. 결과보고"),
                       _row(1, "붙임", "/w/2-1. 결과보고")], "upper": ["/w/1. 계획"], "me": {"types": {"결과보고"}}}
        _g, _at2, _pe = ST.pick_models(_c)
        if not _g or "결과보고" not in _g["task"]:
            _bad.append("하위 결재의 본보기로 상위 결재(종류가 다름)를 골랐다 — %s" % (_g or {}).get("task"))
        _c["me"] = {"types": {"변경"}}
        _g, _at2, _pe = ST.pick_models(_c)
        if not _g or "계획" not in _g["task"]:
            _bad.append("변경 결재인데 원 결재를 본보기에서 뺐다")
        # 끝내기 전 점검(Stop 훅) — 검사 안 함 → 막음 · 검사 뒤 → 통과 · 검사 뒤에 바뀜 → 막음 · 작업 폴더 밖 → 조용
        import stophook as SH
        import time as _time
        _R = os.path.join(_tmp, "작업")
        _T = os.path.join(_R, "○○사업", "1. 운영 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(_T, baton.WORK))
        io.open(os.path.join(_R, "_설정.md"), "w", encoding="utf-8").write("## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n")
        _out = os.path.join(_T, "공문 운영 계획(안).hwpx")
        shutil.copy(_gm, _out)
        _h1 = SH.check(_T)
        _ck = baton.path(_T, "3-검사.txt")
        io.open(_ck, "w", encoding="utf-8").write("(검사)\n")
        os.utime(_out, (_time.time() - 60, _time.time() - 60))
        _h2 = SH.check(_T)
        os.utime(_out, None)
        os.utime(_ck, (_time.time() - 60, _time.time() - 60))
        _h3 = SH.check(_T)
        _h4 = SH.check(os.path.join(_tmp, "밖"))
        os.utime(_out, (_time.time() - 5 * 3600, _time.time() - 5 * 3600))
        _h5 = SH.check(_T)
        if not (_h1 and "안 돌렸다" in _h1[0][1] and not _h2 and _h3 and "바뀌었다" in _h3[0][1] and not _h4 and not _h5):
            _bad.append("끝내기 전 점검 — 검사 안 함 %r · 검사 뒤 %r · 바뀜 %r · 밖 %r · 오래된 것 %r" % (_h1, _h2, _h3, _h4, _h5))
        # 3.4.1 — 작업 폴더 밖에서 연 세션: 공문 작업을 한 대화만 · 세션이 시작된 뒤 바뀐 것만 막는다
        _tr = os.path.join(_tmp, "대화.jsonl")
        _ts = lambda t: _time.strftime("%Y-%m-%dT%H:%M:%S.000Z", _time.gmtime(t))
        _say = lambda start, body: io.open(_tr, "w", encoding="utf-8").write(
            '{"type":"user","timestamp":"%s"}\n{"content":"%s"}\n' % (_ts(start), body))
        _fr_saved = globals()["find_root"]
        globals()["find_root"] = lambda start=".": _R      # 연결값처럼 — 어디서 불러도 이 작업 폴더
        try:
            _now = _time.time()
            os.utime(_out, (_now - 60, _now - 60))
            os.utime(_ck, (_now - 600, _now - 600))
            _say(_now - 1800, "python3 C:\\\\skills\\\\gongmun\\\\scripts\\\\cli.py check")   # JSONL 안 윈도 경로 꼴
            _h6 = SH.check(os.path.join(_tmp, "밖"), transcript=_tr)
            _say(_now - 1800, "npm run build")
            _h7 = SH.check(os.path.join(_tmp, "밖"), transcript=_tr)
            _say(_now - 30, "python3 scripts/cli.py check")
            _h8 = SH.check(os.path.join(_tmp, "밖"), transcript=_tr)
        finally:
            globals()["find_root"] = _fr_saved
        if not (_h6 and "바뀌었다" in _h6[0][1] and not _h7 and not _h8):
            _bad.append("끝내기 전 점검(세션 범위) — 공문 작업 대화 %r · 다른 일 대화 %r · 세션 전에 바뀜 %r" % (_h6, _h7, _h8))
        # ⑤ⓐ 원고 검사를 지금 원고로 돌렸나 — 없음 · 됨 · 원고를 고친 뒤 → 옛 원고 · 다시 돌림 → 됨
        _va = [verify_a_state(_T)]
        baton.write(_T, "1-원고.md", "# 원고\n")
        _va.append(verify_a_state(_T))
        baton.write(_T, "5-대조.md", "# 대조\n")
        _va.append(verify_a_state(_T))
        baton.write(_T, "1-원고.md", "# 원고\n고침\n")
        _va.append(verify_a_state(_T))
        baton.write(_T, "5-대조.md", "# 대조\n")
        _va.append(verify_a_state(_T))
        if _va != ["없음", "없음", "됨", "옛 원고", "됨"]:
            _bad.append("⑤ⓐ 원고 검사 상태 — %r" % _va)
        if ST.level_of("○○과에서는")[0] is not None or ST.level_of("□□사업")[0] is not None:
            _bad.append("자리표 ○○ · □□ 를 항목 기호로 읽었다")
        if not ST.size_warn("## A. 공문\n" + "가나다라마바사아자차 " * 40 + "\n", sm):
            _bad.append("원고 공문 절이 기준본보다 두 배 넘게 긴데 ⚠ 가 없다")
        # ③ 검사 ⓛ — 짧은 기준본 · 같은 양 · 1.7배(⚠) · 4배(❌)
        def _mk(dst, fill):
            zin, zout = zipfile.ZipFile(_att), zipfile.ZipFile(dst, "w")
            for it in zin.infolist():
                data = zin.read(it.filename)
                if it.filename == "Contents/section0.xml":
                    data = data.decode("utf-8").replace("○○○", fill).encode("utf-8")
                zout.writestr(it, data)
            zout.close()
            zin.close()
        ref = os.path.join(_tmp, "ref.hwpx")
        _mk(ref, "멘토링 1회 운영")
        # 공문은 더 엄격하다 — 같은 1.5배라도 공문이면 막는다
        _o = os.path.join(_tmp, "g.hwpx")
        _mk(_o, "멘토링을 두 차례 나누어 운영하고 정리")          # 1.9배 · +144자 — 공문은 막고 붙임은 안 막는다
        if not ST.compare(_o, ref, gongmun=True)[1] or ST.compare(_o, ref, gongmun=False)[1]:
            _bad.append("검사 ⓛ — 공문(1.4배·+120자)과 붙임(1.5배·+200자)의 선이 다르지 않다")
        for name, fill, want_block, want_warn in (
                ("같은 양", "멘토링 2회 운영", False, False),
                ("1.7배", "멘토링을 두 차례 나누어 운영한다", False, True),
                ("4배", "참여 기업의 성장 단계에 맞춘 1:1 멘토링을 두 차례에 걸쳐 체계적으로 운영하여 실질적인 역량 강화를 도모함", True, True)):
            o = os.path.join(_tmp, "o.hwpx")
            _mk(o, fill)
            lines, blk = ST.compare(o, ref)
            warned = any(l.startswith("ⓛ ⚠") for l in lines)
            if blk != want_block or (warned or blk) != want_warn:
                _bad.append("검사 ⓛ 「%s」 — 막음 %s · 경고 %s" % (name, blk, warned))
            txt = "\n".join(lines) + "\nⓛ 분량 — 복제원보다 1.5배 넘게 긴 산출물 %d개\n" % (1 if blk else 0)
            okj, bj, wj = judge_3_검사("⑨ 겹침위험 0 · 압축 0\n" + txt)
            if any(x.startswith("ⓛ") for x in bj) != want_block:
                _bad.append("게이트 ③ 가 ⓛ 「%s」를 %s" % (name, "안 막는다" if want_block else "막는다"))
            if want_warn and not want_block and not any(x.startswith("ⓛ ⚠") for x in wj):
                _bad.append("게이트 ③ 가 ⓛ ⚠ 「%s」를 안 보인다" % name)
    except Exception as e:                          # noqa: BLE001
        _bad.append("시험을 못 돌렸다 — %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(_tmp, True)
    (fail if _bad else ok).append(
        "3.1 — 기준본 읽기(한 줄 상자 장 머리 · 붙임 목록은 장이 아니다 · 장 머리에 사실이 묻지 않는다) · 원고 「기준본에서 읽은 것」·"
        "「구성 대조」 판정 10가지 · 뺀 장 ⚠ · 표 없는 꼴 넷 · 점 없는 번호 상자 · 한글 자동 머리 · 틀 표 안 본문(〈괄호 제목〉·◇) · 자리표 ○○ · 고정 문구 · 읽기 지도의 빈칸 요소 · 상위 결재는 본보기가 아니다 · 끝내기 전 점검(Stop 훅) · ⑤ⓐ 원고 검사를 지금 원고로 돌렸나 · 원고 분량 ⚠ · 검사 ⓛ 분량(같음·⚠·❌ · 공문은 더 엄격)과 게이트 ③"
        + (" — " + " · ".join(_bad) if _bad else ""))


def _selftest_32(ok, fail, warn):
    """3.2 — 네 문제(미리보기·줄맞춤·단계 건너뛰기·장황)에 걸린 기존 결함과 서식 입히기."""
    import io as _io
    import struct as _st_
    import zipfile as _zf
    from lxml import etree as _ET
    _bad = []
    try:
        import pack as _PK
        import hwpx as _HX
        # 미리보기 — 흰 PNG 는 원래 그림과 같은 크기 · Pillow 없이 만든다
        _png = _PK.blank_png(_PK.blank_png(None))
        if _png[:8] != b"\x89PNG\r\n\x1a\n" or _st_.unpack(">II", _png[16:24]) != (210, 297):
            _bad.append("흰 미리보기 그림")
        # 줄맞춤 — 탭은 속성째 왕복 · 고정폭 빈칸 폭 0.25
        _NSP = 'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"'
        _t = _ET.fromstring('<hp:t %s>가.<hp:tab width="1200" leader="0" type="1"/>교육명<hp:fwSpace/>끝</hp:t>' % _NSP)
        _HX.settext_fw(_t, _HX.txt(_t).replace("교육명", "행사명"))
        _x = _ET.tostring(_t, encoding="unicode")
        if 'hp:tab width="1200"' not in _x or "\t" in (_t.text or "") or "fwSpace" not in _x:
            _bad.append("탭 왕복 %r" % _x)
        if abs(_HX.ems("일\u3000\u3000시") - 2.5) > 1e-9:
            _bad.append("고정폭 빈칸 폭 %r" % _HX.ems("일\u3000\u3000시"))
        # 줄맞춤 — 굵은 이름표: 앞 기호는 보통 글씨, 이름표만 굵게, 고정폭 빈칸 되살림
        _p = _ET.fromstring('<hp:p %s id="1"><hp:run charPrIDRef="0"><hp:t>x</hp:t></hp:run></hp:p>' % _NSP)
        _HX._bold_id = lambda cp: "B" + str(cp)          # 머리글 없이 시험 — 굵은 글자 모양 id 만 바꿔 끼운다
        _HX.newid = lambda: "9"
        _HX.set_para_bold_label(_p, "(목적)", " 창업\u3000역량 강화", lead="□ ")
        _rs = [(r.get("charPrIDRef"), _HX.txt(r.find("{http://www.hancom.co.kr/hwpml/2011/paragraph}t")))
               for r in _p.findall("{http://www.hancom.co.kr/hwpml/2011/paragraph}run")]
        if _rs != [("0", "□ "), ("B0", "(목적)"), ("0", " 창업\u3000역량 강화")]:
            _bad.append("굵은 이름표 %r" % _rs)
        # 단계 판정 — 「기타」끼리는 같은 유형이 아니다(같은 계열이면 1순위)
        _me = {"label": "A", "chasu": "1", "series": "s1", "types": {OTHER_TYPE}}
        _o = {"label": "B", "chasu": "1", "series": "s2", "types": {OTHER_TYPE}}
        if _rank(_me, _o) is not None or _rank(_me, dict(_o, label="A", series="s1")) != 1:
            _bad.append("기타끼리 순위")
        # 미리보기 — 쪽 이미지가 하나도 없으면 소견을 요구하지 않는다(지어내지 않게)
        import proof as _PF
        if _PF.pages_in_render("══ a.hwpx\n  ⚠ 한글 2020: 확인 못 함 — 대화상자\n", "a.hwpx") is not None:
            _bad.append("쪽 이미지 없는 렌더를 쪽 수로 읽었다")
    except Exception as e:                          # noqa: BLE001
        _bad.append("시험을 못 돌렸다 — %s: %s" % (type(e).__name__, e))
    finally:
        import importlib
        import hwpx as _HX2
        importlib.reload(_HX2)                       # 바꿔 끼운 _bold_id·newid 를 되돌린다
    (fail if _bad else ok).append(
        "3.2 — 미리보기 흰 그림 · 탭 왕복 · 고정폭 빈칸 폭 0.25 · 굵은 이름표(앞 기호 보통) · 기타끼리 같은 유형 아님 · "
        "쪽 이미지 없는 렌더" + (" — " + " · ".join(_bad) if _bad else ""))


def _selftest_32c(ok, fail, warn):
    """3.2 서식 입히기 — 기본 골격(붙임·공문)에 원고 절을 얹어 짓는다. 서식원 글이 남으면 멈추는가 ·
    제목이 표지 제목 칸에 가는가 · 장 머리 상자가 긴 제목에 넓어지는가 · 표 칸이 쓰임(수·짧은 글)으로 정렬되는가 ·
    같은 스크립트를 두 번 지으면 같은 바이트인가."""
    import shutil
    import tempfile
    import zipfile as _zf
    _tmp = tempfile.mkdtemp(prefix="gongmun_32c_")
    _bad = []
    try:
        import build as _B
        import compose as _C
        import hwpx as _HX
        import pack as _PK
        sk = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "skeleton")
        root = os.path.join(_tmp, "작업")
        task = os.path.join(root, "과업")
        os.makedirs(os.path.join(task, "_작업"))
        shutil.copyfile(os.path.join(sk, "attach", "plan-chapters.hwpx"), os.path.join(root, "붙임골격.hwpx"))
        shutil.copyfile(os.path.join(sk, "gongmun", "plan-internal.hwpx"), os.path.join(root, "공문골격.hwpx"))
        io.open(os.path.join(task, "_작업", "1-원고.md"), "w", encoding="utf-8").write(
            "# 원고\n\n## A. 공문\n제목: 시험 운영 계획(안)\n1. 관련: 운영과-1(2026. 1. 2.)\n"
            "2. 시험 운영 계획을 아래와 같이 수립하고자 합니다.\n  가. 기간: 2027. 1. 5.(화) ~ 1. 8.(금)\n"
            "붙임  시험 운영 계획(안) 1부.  끝.\n\n"
            "## B. 붙임문서\n시험 운영 계획(안)\n\nⅠ. 추진 개요와 세부 운영 내용\n1. 목적: 역량 강화\n"
            "| 구분 | 내용 | 금액(원) |\n|---|---|---|\n| 강사료 | 기초 과정 | 1,600,000 |\n| 합계 | | 1,600,000 |\n")
        io.open(os.path.join(task, "_작업", "4-편집.py"), "w", encoding="utf-8").write(
            "BUILDS = [\n"
            "    dict(source='공문골격.hwpx', output='공문 시험.hwpx', compose='A. 공문'),\n"
            "    dict(source='붙임골격.hwpx', output='붙임문서/시험 운영 계획(안).hwpx', compose='B. 붙임문서'),\n]\n")
        # ① 골격의 자리표(○○○ · 표지 날짜)가 남으면 멈춘다 — 산출물을 쓰지 않는다
        try:
            _B.run(task, root)
            _bad.append("자리표가 남았는데 빌드가 멈추지 않았다")
        except ValueError as e:
            if "서식원 글이" not in str(e) or "○○○" not in str(e):
                _bad.append("멈춘 까닭이 다르다 %r" % str(e)[:80])
        if os.path.exists(os.path.join(task, "공문 시험.hwpx")):
            _bad.append("멈췄는데 산출물을 썼다")
        # ② 틀 칸을 채우면 지어진다
        io.open(os.path.join(task, "_작업", "4-편집.py"), "w", encoding="utf-8").write(
            "def e1(E):\n    E.replace_text('○○○', '시험기관')\n"
            "def e2(E):\n    E.replace_text('<○○○', '<운영팀')\n    E.replace_text('○○○○. [  ]. [  ].(  )', '2026. 12. 12.(토)')\n"
            "BUILDS = [\n"
            "    dict(source='공문골격.hwpx', output='공문 시험.hwpx', compose='A. 공문', edit=e1),\n"
            "    dict(source='붙임골격.hwpx', output='붙임문서/시험 운영 계획(안).hwpx', compose='B. 붙임문서', edit=e2),\n]\n")
        r1 = _B.run(task, root)
        r2 = _B.run(task, root)
        if [r["sha"] for r in r1] != [r["sha"] for r in r2]:
            _bad.append("두 번 지은 바이트가 다르다")
        att = os.path.join(task, "붙임문서", "시험 운영 계획(안).hwpx")
        _HX.load(att)
        tops = _HX.tops()
        cover = tops[0].find(".//hp:tbl", _HX.NS)
        if _C.title_cell(_HX, cover) is None or "시험 운영 계획(안)" not in _HX.raw_all(tops[0]):
            _bad.append("제목이 표지 제목 칸에 없다")
        box = next((t for p in tops for t in p.iter(_HX.Q("tbl")) if "추진 개요와" in _HX.raw_all(p)), None)
        if box is None or int(box.find("hp:sz", _HX.NS).get("width")) <= 13465:
            _bad.append("긴 장 제목에 상자가 넓어지지 않았다")
        data = [t for p in tops[1:] for t in p.iter(_HX.Q("tbl")) if "강사료" in _HX.raw_all(p)]
        if not data:
            _bad.append("원고 표가 없다")
        else:
            rows = data[0].findall("hp:tr", _HX.NS)
            al = [_C._align(_HX, tc) for tc in rows[1].findall("hp:tc", _HX.NS)]
            if al[2] != "RIGHT" or al[0] != "CENTER":
                _bad.append("표 칸 정렬 %r" % al)
        with _zf.ZipFile(att) as z:
            if "○○○" in z.read("Preview/PrvText.txt").decode("utf-8", "replace"):
                _bad.append("미리보기 글에 서식원 글이 남았다")
        gm = os.path.join(task, "공문 시험.hwpx")
        _HX.load(gm)
        g0 = _HX.tops()[0]
        if "시험 운영 계획(안)" not in _HX.raw_all(g0) or not _HX.raw(g0).startswith("1. 관련"):
            _bad.append("공문 제목 칸·첫 줄")
        if not any("끝." in _HX.raw(p) for p in _HX.tops()):
            _bad.append("공문 붙임 줄")
        # ③ 서식원이 본문을 표 틀에 담는 꼴이면 멈춘다
        sec = (b'<hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
               b'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"><hp:p id="1"><hp:run charPrIDRef="0">'
               b'<hp:tbl><hp:tr><hp:tc><hp:subList>' + b"".join(
                   b'<hp:p id="%d"><hp:run charPrIDRef="0"><hp:t>' % i + ("공고 본문 %d번째 문단입니다" % i).encode("utf-8")
                   + b'</hp:t></hp:run></hp:p>' for i in range(2, 8)) + b'</hp:subList></hp:tc></hp:tr></hp:tbl>'
               b'</hp:run></hp:p></hs:sec>')
        w = os.path.join(_tmp, "frame")
        _PK.unpack(os.path.join(root, "붙임골격.hwpx"), w)
        io.open(os.path.join(w, "Contents", "section0.xml"), "wb").write(sec)
        _HX.load(w)
        try:
            _C.Style(_HX)
            _bad.append("틀 표 서식원을 멈추지 않았다")
        except _C.ComposeError as e:
            if "공고문 꼴" not in str(e):
                _bad.append("틀 표 멈춤 까닭 %r" % str(e)[:60])
    except Exception as e:                          # noqa: BLE001
        _bad.append("시험을 못 돌렸다 — %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)
    (fail if _bad else ok).append(
        "3.2 서식 입히기 — 서식원 글 남으면 멈춤 · 표지 제목 칸 · 긴 장 제목에 상자 넓힘 · 표 칸 쓰임별 정렬 · "
        "미리보기 글 새로 · 공문 제목 칸과 첫 줄 · 같은 바이트 · 틀 표 서식원 멈춤" + (" — " + " · ".join(_bad) if _bad else ""))


def _selftest_32w(ok, fail, warn):
    """3.2 연동 — 단계와 서식 입히기가 게이트 ②·원고 판정·자동 교정에 물렸는가 (파일 없이 순수 함수로)."""
    _bad = []
    try:
        import study as _S
        sk = next(iter(skeleton_shas()), None)
        T2 = ("## 기준\n| 산출물 | 기준본 | 연도·번호 | 순위 | 복제원 | 사유 |\n|---|---|---|:---:|---|---|\n"
              "| 붙임문서/계획.hwpx | 없음 — 서식 입히기 | — | — | `가/붙임문서/결과.hwpx` | 같은 종류 결재본이 없다 |\n")
        c2 = {"rev": 1, "items": [], "style": [{"sha": "a" * 16, "kind": "붙임", "rel": "가/붙임문서/결과.hwpx"}],
              "tiers": {"공문": 2, "붙임": 2}}
        ob = "붙임문서/계획.hwpx"
        # ② 단계 + 서식 후보에서 고른 서식원 → 통과
        b, _w = judge_2_기준(T2, c2, 1, [(ob, "결과.hwpx", "a" * 16, "B. 붙임문서")])
        if b:
            _bad.append("②단계 서식 입히기가 막혔다 %r" % b[:1])
        # 서식 후보·골격 밖 서식원 → 막음
        b, _w = judge_2_기준(T2.replace("결과.hwpx", "엉뚱.hwpx"), c2, 1, [(ob, "엉뚱.hwpx", "b" * 16, "B. 붙임문서")])
        if not any("서식 후보에도" in x for x in b):
            _bad.append("서식 후보 밖 서식원을 안 막는다")
        # ① 단계인데 서식 입히기 → 막음 · 사용자 예외면 ⚠
        c1 = dict(c2, tiers={"공문": 1, "붙임": 1})
        b, _w = judge_2_기준(T2, c1, 1, [(ob, "결과.hwpx", "a" * 16, "B. 붙임문서")])
        if not any("①단계" in x for x in b):
            _bad.append("①단계인데 서식 입히기를 안 막는다")
        b, _w = judge_2_기준(T2, c1, 1, [(ob, "결과.hwpx", "a" * 16, "B. 붙임문서")], allow_out=True)
        if any("①단계" in x for x in b) or not any("①단계" in x for x in _w):
            _bad.append("①단계 서식 입히기 — 사용자 예외면 ⚠")
        # 3.2 전 pick(단계 없음) + 서식 입히기 → 막음
        b, _w = judge_2_기준(T2, dict(c2, tiers={}, style=[]), 1, [(ob, "결과.hwpx", "a" * 16, "B. 붙임문서")])
        if not any("3.2 전" in x for x in b):
            _bad.append("옛 2-후보.txt 로 서식 입히기를 안 막는다")
        # ②단계에서 다른 종류 문서를 복제해 고침 → 3.2 시행 뒤 ❌ · 전 ⚠ · 기본 골격 복제는 ③에서 통과
        b, _w = judge_2_기준(T2, c2, 1, [(ob, "결과.hwpx", "a" * 16, None)], since32=True)
        if not any("서식 입히기로 짓는다" in x for x in b):
            _bad.append("②단계 다른 종류 복제를 안 막는다")
        b, _w = judge_2_기준(T2, c2, 1, [(ob, "결과.hwpx", "a" * 16, None)], since32=False)
        if any("서식 입히기로 짓는다" in x for x in b) or not any("서식 입히기로 짓는다" in x for x in _w):
            _bad.append("3.2 전 배턴의 다른 종류 복제는 ⚠")
        if sk:
            c3 = dict(c2, tiers={"공문": 3, "붙임": 3}, style=[])
            b, _w = judge_2_기준(T2.replace("`가/붙임문서/결과.hwpx`", "plan-chapters.hwpx"), c3, 1,
                                 [(ob, "plan-chapters.hwpx", sk, None)], since32=True)
            if any("서식 입히기로 짓는다" in x for x in b):
                _bad.append("③단계 기본 골격 복제가 막혔다")
        # 2-후보.txt 단계·서식지문 왕복
        pc = parse_candidates("<!-- pick · 2026-12-12 10:00 · 가 · 1-원고.md rev 2 -->\n단계 — 공문 ①단계 · 붙임 ②단계\n"
                              "서식지문 %s 붙임 가/붙임문서/결과.hwpx\n" % ("c" * 16))
        if not pc or pc["tiers"] != {"공문": 1, "붙임": 2} or pc["style"][0]["kind"] != "붙임":
            _bad.append("2-후보.txt 단계·서식지문 왕복 %r" % (pc and (pc.get("tiers"), pc.get("style"))))
        # 원고 판정 — 표준 구성 선택 장은 빼도 알리지 않고, 필수 장은 「표준 구성의 필수 장」으로 알린다
        sm = ("<!-- 구성 대조 칸: 붙임 · Ⅰ. 개요 | 붙임 · Ⅳ. 향후 일정 -->\n"
              "<!-- 표준 구성 칸: 필수=붙임 · Ⅰ. 개요 ; 선택=붙임 · Ⅳ. 향후 일정 -->\n<!-- 기준본 없음 · 기본 골격 -->\n")
        md = ("## 구성 대조\n| 기준본 장 | 원고 장 | 판정 | 사유 |\n|---|---|---|---|\n"
              "| 붙임 · Ⅰ. 개요 | Ⅰ. 개요 | 같음 | |\n| 붙임 · Ⅳ. 향후 일정 | — | 뺌 | 1회성 행사 |\n")
        b, w = _S.judge(md, sm)
        if b or any("뺐다" in x for x in w):
            _bad.append("선택 장을 빼면 알린다 %r" % (b + w)[:1])
        b, w = _S.judge(md.replace("| Ⅰ. 개요 | 같음 | |", "| — | 뺌 | 자료 없음 |"), sm)
        if not any("필수 장" in x for x in w):
            _bad.append("표준 구성 필수 장을 빼도 안 알린다")
        if _S.outline_for({"계획", "변경"})[0] != "변경" or _S.outline_for(set())[0] != "기타":
            _bad.append("유형 표준 구성 고르기")
        # 자동 교정 — 공문 첫 문단 날짜를 고정폭으로 고쳐도 머리표(run)가 남는다
        from lxml import etree as _ET
        import hwpx as _HX
        _p = _ET.fromstring('<hp:p xmlns:hp="%s" id="1"><hp:run charPrIDRef="1"><hp:secPr/></hp:run>'
                            '<hp:run charPrIDRef="1"><hp:tbl/><hp:t>1. 관련: 가과-1(2026. 5. 2.)</hp:t></hp:run></hp:p>'
                            % _HX.HP)
        if not _HX._fix_in_place(_p, _HX._fixdate) or _p.find(".//{%s}tbl" % _HX.HP) is None \
                or "2026.　5.　2." not in _HX.raw(_p):
            _bad.append("자동 교정이 머리표를 지우거나 날짜를 못 고친다 %r" % _HX.raw(_p))
    except Exception as e:                          # noqa: BLE001
        _bad.append("시험을 못 돌렸다 — %s: %s" % (type(e).__name__, e))
    (fail if _bad else ok).append(
        "3.2 연동 — 게이트 ② 서식 입히기(②통과·후보 밖·①단계·사용자 예외·옛 pick·다른 종류 복제 시행 전후·③ 골격) · "
        "2-후보.txt 단계 왕복 · 표준 구성 선택/필수 장 · 유형 고르기 · 자동 교정이 머리표를 지키나"
        + (" — " + " · ".join(_bad) if _bad else ""))
    _selftest_32b(ok, fail, warn)


def _selftest_32b(ok, fail, warn):
    """3.2 보완 — 공문 요지 점검(막지 않음 · 판단할 자리 · 빠진 요지 · 예산표 · 판단 표) · 표 칸(금액 오른쪽 · 수량은 서식원대로 ·
    모자란 폭은 모자란 칸에) · 원고 기호 폭에 맞춘 내어쓰기."""
    _bad = []
    try:
        import study as _S
        att = ("\n## B. 붙임문서\n시험 계획(안)\nⅠ. 개요\n1. 일시: 2026. 12. 9.(수) 13:00\nⅡ. 소요예산\n1. 소요예산: 금3,000,000원\n"
               "| 비목 | 산출 내역 | 금액(원) |\n|---|---|---|\n| 운영비 | 100,000원 × 5시간 × 6명 | 3,000,000 |\n")
        good = ("## A. 공문\n제목: 「○○ 2기」 평가위원회 개최 결과보고\n"
                "1. 관련: 가과-1874(2026.　8.　19.) 「○○ 2기」 평가위원회 개최 계획(안)\n"
                "2. 위 호와 관련하여, 「○○ 2기」 평가위원회 개최 결과를 다음과 같이 보고합니다.\n"
                "  가. 일시: 2026.　12.　9.(수) 13:00 ~ 18:00\n  나. 장소: ○○관 1층 회의실\n"
                "  다. 참석: 외부 평가위원 6명\n  라. 집행금액: 금3,000,000원(금삼백만원)\n"
                "| 비목 | 산출 내역 | 금액(원) |\n|---|---|---|\n| 운영비 | 100,000원 × 5시간 × 6명 | 3,000,000 |\n"
                "붙임  평가위원회 참석 명단 1부.  끝.\n") + att
        b, w = _S.gongmun_brief(good)
        if b or w:
            _bad.append("요지만 쓴 공문에 알림 %r" % (b + w)[:1])
        rel6 = "1. 관련\n" + "".join("  %s. 가과-%d(2026.　5.　2.) 「○○」 안내\n" % (k, i) for i, k in enumerate("가나다라마바"))
        long_ = good.replace("1. 관련: 가과-1874(2026.　8.　19.) 「○○ 2기」 평가위원회 개최 계획(안)\n", rel6) \
                    .replace("  다. 참석: 외부 평가위원 6명\n",
                             "  다. 안건: 참여자 제재 여부, 단계 평가 이의신청, 부적정 집행 처리로 하며, 안건별 대상과 내용은 회의 전날 확정하여 상정\n")
        b, w = _S.gongmun_brief(long_)
        if b:
            _bad.append("공문 요지 점검이 막았다 — 막지 않아야 한다 %r" % b[:1])
        if not any("판단할 자리" in x and "관련」 6건" in x and "로 하며" in x for x in w):
            _bad.append("관련 6건·해설을 판단할 자리로 안 알린다 %r" % w[:1])
        J = ("\n## 요지 판단\n| 자리 | 판단 | 사유 |\n|---|---|---|\n| 관련 다. 엉뚱한 근거 문서 | 붙임으로 | 안건 근거 |\n"
             "| 다. 안건 확정 절차 | 뺌 | 붙임에 있음 |\n")
        b, w = _S.gongmun_brief(long_ + J)
        if not any("붙임 절에 안 보인다" in x for x in w) or not any("뺀 것 1건" in x for x in w):
            _bad.append("판단 표의 「붙임으로」 대조·「뺌」 알림 %r" % w)
        b, w = _S.gongmun_brief(good.replace("  라. 집행금액: 금3,000,000원(금삼백만원)\n", "").replace(
            "| 운영비 | 100,000원 × 5시간 × 6명 | 3,000,000 |\n붙임", "붙임").replace(
            "| 비목 | 산출 내역 | 금액(원) |\n|---|---|---|\n붙임", "붙임"))
        if not any("빠진 요지" in x and "소요예산" in x for x in w):
            _bad.append("붙임에 있는 소요예산이 공문에 없는데 안 알린다 %r" % w)
        b, w = _S.gongmun_brief(good.replace("| 비목 | 산출 내역 | 금액(원) |\n|---|---|---|\n| 운영비 | 100,000원 × 5시간 × 6명 | 3,000,000 |\n붙임", "붙임"))
        if not any("예산표가 없다" in x and x.startswith("공문") for x in w):
            _bad.append("공문 소요예산 아래 표가 없는데 안 알린다 %r" % w)
        if _S.gongmun_brief(good.replace("  라. 집행금액: 금3,000,000원(금삼백만원)\n", "  라. 소요예산: 없음(외부 지원)\n")
                            .replace(att, ""))[1]:
            _bad.append("「소요예산: 없음」을 표 없음으로 잡았다")
        if _S.gongmun_brief("## B. 붙임문서\n□ 목적: 가\n") != ([], []):
            _bad.append("공문 절이 없는데 판정했다")
        if _S.wonko_size(long_ + J)["공문"] != _S.wonko_size(long_)["공문"]:
            _bad.append("「요지 판단」 표를 공문 분량으로 셌다")
        # 표 칸 — 금액은 수 · 수량은 「수량」 · 모자란 폭은 글 칸이 받는다
        import compose as _C
        if _C._col_role([["200,000"], ["3,000"]]) != "수" or _C._col_role([["16명"], ["4건"]]) != "수량" \
                or _C._col_role([["1"], ["2"]]) != "짧은 글":
            _bad.append("칸 쓰임 — 금액·수량·연번")

        class _E:
            NS = {}

            @staticmethod
            def _cellw(_s):
                raise ValueError
        rows = [[["성명"], ["부적정 내용"], ["카드 잔액(12. 7.)"]],
                [["가○나"], ["숙박 1박 한도(70,000원) 초과분 정산"], ["2,033"]]]
        ws = _C._col_widths(_E, [], rows, 30000)
        if sum(ws) != 30000 or not (ws[1] > ws[2] > ws[0]):
            _bad.append("표 폭 — 글 칸이 금액 칸보다 좁다 %r" % ws)
        # 3.5.1 — 빌드 기록에 스킬 판 · 판이 바뀌면 그것을 먼저 짚는다 · 옛 기록은 「기록 없음」
        import proof as _P
        _e = _P.build_env()
        if _e.get("skill") in (None, "", "?") or _e["skill"] != _P.skill_version():
            _bad.append("빌드 기록에 스킬 판이 없다 %r" % _e)
        _c, _s = _P.env_changes(dict(_e, skill="3.1.1"), _e)
        if not _s or not _c or not _c[0].startswith("gongmun 3.1.1→"):
            _bad.append("스킬 판 바뀜을 먼저 짚지 않는다 %r" % _c)
        _c, _s = _P.env_changes({k: v for k, v in _e.items() if k != "skill"}, _e)
        if not _s or "기록 없음" not in _c[0]:
            _bad.append("옛 빌드 기록(판 없음)을 「기록 없음」으로 적지 않는다 %r" % _c)
        if _P.env_changes(_e, _e) != ([], False):
            _bad.append("같은 자리인데 차이를 짚었다")
    except Exception as e:                          # noqa: BLE001
        _bad.append("시험을 못 돌렸다 — %s: %s" % (type(e).__name__, e))
    (fail if _bad else ok).append(
        "3.2 보완 — 빌드 기록의 스킬 판(판이 바뀌면 먼저 짚기 · 옛 기록 「기록 없음」) · 공문 요지(막지 않음 · 판단할 자리 · 판단 표 대조·뺌 · 빠진 소요예산 · 예산표 없음 · 「없음」은 뺌 · 판단 표는 분량 밖) · "
        "칸 쓰임(금액·수량·연번) · 표 폭은 모자란 칸에" + (" — " + " · ".join(_bad) if _bad else ""))


def _selftest_301(ok, fail, warn):
    """3.0.1 — PC 3.0.0 시험이 잡은 것: doctor 「폴더 깊이」 줄이 NameError 로 죽어 있었다 · 예외 줄이 낱말 중간에서 잘렸다 ·
    렌더가 빈 폴더를 남겼다 · 모듈이 없을 때 이름을 대지 않았다."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_301_")
    try:
        import doctor as D
        import render as RD
        _bad = []
        R = os.path.join(_tmp, "작업")
        T = os.path.join(R, "○○사업", "1. 운영 계획(안)[○○사업 미결재]")
        os.makedirs(T)
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write(
            "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n")
        r = D.check(R)
        ls_ = [l for l in r["lines"] if l.startswith("폴더 깊이")]
        if len(ls_) != 1 or "가장 깊은 곳 3단계" not in ls_[0] or "✅" not in ls_[0]:
            _bad.append("doctor 「폴더 깊이」 줄 %r" % ls_)
        # ★ 어느 줄이든 「— (NameError)」 꼴로 죽어 있으면 안 된다 — 글자만 보는 시험은 죽은 줄도 통과시킨다
        dead = [l for l in r["lines"] if re.search(r"— \((Name|Attribute|Type|Key|Index|UnboundLocal)Error\)\s*$", l)]
        if dead:
            _bad.append("doctor 에 죽은 줄이 있다 %r" % dead)
        deep = os.path.join(R, "○○사업", "가", "나", "다", "라", "마", "바")
        os.makedirs(deep)
        r = D.check(R)
        ls_ = [l for l in r["lines"] if l.startswith("폴더 깊이")]
        if not ls_ or "⚠" not in ls_[0] or not any("단계를 넘는 곳" in t for t in r["todo"]):
            _bad.append("깊이 한도를 넘는 폴더를 안 알린다 %r" % ls_)
        # 예외 줄 자르기 — 낱말 중간이 아니라 이음 자리에서 · 끊었으면 표시
        c = clip("㉖ 문체 — 본문 종결 1건 — 서술형 종결(…합니다) — 문서 관행 「본문 종결」이 단어·어절로 확정일 때만 막는다", 60)
        if not c.endswith(" …") or len(c) > 62 or "막" in c or clip("짧다", 60) != "짧다":
            _bad.append("clip %r" % c)
        # 렌더 — 비운 옛 꼴 폴더는 지우고, 다른 판의 이미지가 남은 폴더는 둔다
        d = os.path.join(_tmp, "렌더", "문서_abc123")
        os.makedirs(os.path.join(d, "2020"))
        os.makedirs(os.path.join(d, "2024"))
        io.open(os.path.join(d, "2024", "p1.png"), "w").write("x")
        if RD.prune_empty(d) or sorted(os.listdir(d)) != ["2024"]:
            _bad.append("prune_empty — 남은 판을 건드렸거나 빈 판을 못 지웠다")
        os.remove(os.path.join(d, "2024", "p1.png"))
        if not RD.prune_empty(d) or os.path.isdir(d) or not RD.prune_empty(d):
            _bad.append("prune_empty — 빈 폴더가 남았다")
        # 3.0.2 — 잔재 파일(desktop.ini)만 남은 폴더는 빈 폴더다 · 읽기 전용을 풀고 지운다 (PC 3.0.1 시험 — 폴더 속성 0x11)
        import stat as _st
        d2 = os.path.join(_tmp, "렌더2", "문서_def456")
        os.makedirs(os.path.join(d2, "2020"))
        io.open(os.path.join(d2, "desktop.ini"), "w").write("[.ShellClassInfo]")
        io.open(os.path.join(d2, "2020", "Thumbs.db"), "w").write("x")
        os.chmod(os.path.join(d2, "2020"), _st.S_IREAD | _st.S_IEXEC)
        os.chmod(d2, _st.S_IREAD | _st.S_IEXEC)
        if not RD.prune_empty(d2, tries=1) or os.path.isdir(d2):
            _bad.append("prune_empty — 잔재 파일·읽기 전용 폴더를 못 치웠다")
        d3 = os.path.join(_tmp, "렌더3", "문서_aaa111", "2020")
        os.makedirs(d3)
        io.open(os.path.join(d3, "p1.png"), "w").write("x")
        os.chmod(os.path.join(d3, "p1.png"), _st.S_IREAD)
        os.chmod(d3, _st.S_IREAD | _st.S_IEXEC)
        RD.rm_tree(d3)
        if os.path.isdir(d3):
            _bad.append("rm_tree — 읽기 전용 폴더를 못 지웠다")
        # 3.0.2 — 2.x 가 만든 옛 꼴 렌더 폴더는 깊이 판정에서 뺀다(캐시다) · 빈 것은 doctor --fix 가 치운다
        shutil.rmtree(deep)
        shutil.rmtree(os.path.join(R, "○○사업", "가"))
        old1 = os.path.join(T, "_작업", "렌더", "공문_abc123", "2020")          # 작업 폴더에서 7단계
        old2 = os.path.join(T, "1-1. 변경[○○사업 미결재]", "_작업", "렌더", "붙임_def456", "2020")   # 하위 결재 건 · 8단계 · 비어 있다
        os.makedirs(old1)
        os.makedirs(old2)
        io.open(os.path.join(old1, "p1.png"), "w").write("x")
        io.open(os.path.join(os.path.dirname(old2), "desktop.ini"), "w").write("x")
        dr = depth_report(R)
        if dr["deep"] or "old_render" in dr or len(old_render_dirs(R)) != 2 or dr["depth"] > DEPTH_MAX:
            _bad.append("옛 꼴 렌더 폴더를 깊이에 넣었다 %r" % ((dr["depth"], dr["deep"], len(old_render_dirs(R))),))
        old3 = os.path.join(T, "_작업", "렌더", "공문 운영 계획", "2020")        # 2.30 전 꼴 — 해시가 없다
        os.makedirs(old3)
        io.open(os.path.join(old3, "p1.bmp"), "w").write("x")
        kinds = sorted(k for _p, k in old_render_dirs(R))
        if kinds != ["옛", "해시", "해시"]:
            _bad.append("옛 꼴 렌더 폴더 종류 %r" % kinds)
        _keep_dr = depth_report
        try:                                  # 깊이 검사가 훑다 멈춰 하나도 못 모은 경우 — 그래도 전부 보고 빈 것을 치운다
            globals()["depth_report"] = lambda root, limit=20000: dict(_keep_dr(root, limit), partial=True)
            r = D.check(R, fix=True)
        finally:
            globals()["depth_report"] = _keep_dr
        ls_ = [l for l in r["lines"] if "렌더 폴더" in l or "가 만든 것" in l or "판이 만든 것" in l]
        if os.path.isdir(os.path.dirname(old2)) or not os.path.isfile(os.path.join(old1, "p1.png")) \
                or not os.path.isfile(os.path.join(old3, "p1.bmp")) \
                or not any("치웠다" in l for l in ls_) or not any("옛 꼴 렌더 폴더 2곳" in l for l in ls_) \
                or not any("2.30~2.35 가 만든 것 1곳" in l for l in ls_) or not any("다시 렌더해도 남는다" in l for l in ls_) \
                or any("단계를 넘는 곳" in t for t in r["todo"]):
            _bad.append("doctor --fix — 빈 옛 렌더 폴더 치우기 %r" % ls_)
        # 3.0.3 — 글 관행의 값은 적은 그대로(겹친 빈칸·백틱) · 판 번호 꼬리표는 주제로 세지 않는다
        import practice as _P3
        R3 = os.path.join(_tmp, "관행")
        os.makedirs(R3)
        io.open(os.path.join(R3, "_설정.md"), "w", encoding="utf-8").write(
            "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n| 2026-01-01 | 최초 작성 | 사용자 입력 |\n")
        _q3 = []
        _P3.run(R3, ["seed", "--apply"], _q3.append)
        _v3 = "1건이면 `붙임  ○○ 1부.  끝.` — 붙임 뒤와 끝 앞은 두 칸"
        _P3.run(R3, ["confirm", "붙임 줄", _v3, "네 그렇게 씁니다", "--apply"], _q3.append)
        if _P3.load(R3).notes.get("붙임 줄", {}).get("값") != _v3 or io.open(os.path.join(R3, "_설정.md"), encoding="utf-8").read().count(_v3) != 2:   # 표의 줄 + 변경 기록 줄
            _bad.append("글 관행의 값이 적은 그대로가 아니다 %r" % _P3.load(R3).notes.get("붙임 줄"))
        io.open(os.path.join(R3, "_사례.md"), "w", encoding="utf-8").write(
            "# _사례\n\n## 가독성 사례\n\n" + "".join("### 2026-09-2%d · [2.x] 옮겨 온 사례 %d\n\n- 무엇 — x\n\n" % (i, i) for i in range(3))
            + "".join("### 2026-10-0%d · [셀 줄바꿈] 사례 %d\n\n- 무엇 — x\n\n" % (i + 1, i) for i in range(3)) + "## 판례\n")
        _c3 = cases(R3)
        if len(_c3["가독성"]) != 6 or _c3["tags"] != {("가독성", "셀 줄바꿈"): 3}:
            _bad.append("판 번호 꼬리표를 주제로 셌다 %r" % (_c3["tags"],))
        if _bad:
            fail.append("3.0.1 — %s" % " · ".join(_bad))
        else:
            ok.append("3.0.1·3.0.2 — doctor 「폴더 깊이」 줄이 살아 있다(죽은 줄 없음 · 한도 넘으면 알림 · 옛 꼴 렌더 폴더는 뺀다) · 예외 줄은 이음 자리에서 끊는다 · "
                      "렌더가 비운 옛 폴더를 치운다(잔재 파일·읽기 전용 포함)")
    except Exception as e:                                   # noqa: BLE001
        fail.append("3.0.1 시험이 죽었다 — %r" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_orgread(ok, fail, warn):
    """3.0 — 결재본에서 기관 값 후보 읽기: 결재번호 앞부분 · 부서 · 기관명(공문 머리). 적지 않는다 · 자리표 문서는 읽지 않는다."""
    import shutil
    import tempfile
    import zipfile as _zf
    _tmp = tempfile.mkdtemp(prefix="gongmun_org_")
    try:
        import measure as M
        src = os.path.join(SKELETON, "gongmun", "plan-internal.hwpx")

        def make(name, head, no):
            dst = os.path.join(_tmp, name)
            with _zf.ZipFile(src) as zi, _zf.ZipFile(dst, "w", _zf.ZIP_DEFLATED) as zo:
                for it in zi.infolist():
                    data = zi.read(it.filename)
                    if it.filename == "Contents/section0.xml":
                        x = data.decode("utf-8")
                        x = x.replace("<hp:t>○○○</hp:t>", "<hp:t>%s</hp:t>" % head, 1)
                        x = x.replace("○○○과-0000(0000. 0. 0.)", no, 1)
                        data = x.encode("utf-8")
                    zo.writestr(it, data)
            return dst
        fs_ = [make("가.hwpx", "가나시청", "민원과-1203(2026. 3. 16.)"),
               make("나.hwpx", "가나시청", "민원과-88(2026.<hp:fwSpace/>1.<hp:fwSpace/>9.)"),
               make("다.hwpx", "가나시청", "바깥팀-12(2026. 3. 2.)")]
        _bad = []
        r = M.org(fs_)
        if r["파일"] != 3 or r["접두"].most_common(1)[0] != ("민원과-", 2) or r["머리"].most_common(1)[0] != ("가나시청", 3):
            _bad.append("후보 세기 %r %r" % (dict(r["접두"]), dict(r["머리"])))
        r0 = M.org([src, os.path.join(_tmp, "없는 형식.pdf")])
        if r0["접두"] or r0["머리"] or len(r0["못 읽음"]) != 1:
            _bad.append("자리표만 든 골격에서 값을 읽었다 %r" % (dict(r0["머리"]),))
        lines = []
        M.org_report(fs_, out=lines.append)
        o = "\n".join(lines)
        if "`민원과-` (2건)" not in o or "부서 — `민원과`" not in o or "`가나시청` (3건)" not in o or "적지 않는다" not in o \
                or "앞부분이 여럿이다" not in o:
            _bad.append("보고 줄")
        if os.path.isfile(os.path.join(_tmp, "_설정.md")):
            _bad.append("파일을 썼다")
        if _bad:
            fail.append("기관 값 후보 읽기 — %s" % " · ".join(_bad))
        else:
            ok.append("기관 값 후보 읽기 — 결재본에서 결재번호 앞부분·부서·기관명 후보를 세어 보여 준다 · 적지 않는다 · 자리표 문서는 읽지 않는다")
    except Exception as e:                                   # noqa: BLE001
        fail.append("기관 값 후보 읽기 시험이 죽었다 — %r" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_survey(ok, fail, warn):
    """3.0 — 쓰던 폴더의 이름만 읽어 라벨 규칙을 알아내고 새 작업 폴더의 §3 에 적는다 · 깊이 한도."""
    global LABELS
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_survey_")
    _keep = LABELS
    try:
        import survey as S
        _bad = []
        if S.shape("03_운영 계획(안)_250312[완료]")[0] != "{순번}_{문서명}_{날짜}[{결재상태}]" \
                or S.shape("260301 운영 계획(안) (○○사업 기결재)")[0] != "{날짜} {문서명} ({사업명} {결재상태})" \
                or S.shape("2. 참가 계획(안)[○○사업 미결재]")[0] != LABEL_DEFAULT or S.shape("회의자료")[0] is not None:
            _bad.append("이름에서 형식 읽기")
        old_ = os.path.join(_tmp, "쓰던 폴더")
        names = [("01_운영 계획(안)_250301[완료]", ["공문 운영 계획(안).hwpx", "운영 계획(안).hwpx"]),
                 ("02_평가 계획(안)_250401[완료]", ["평가 계획(안).hwp"]),
                 ("03_결과보고_250501[완료]", ["공문_결과보고.hwpx"]),
                 ("04_추가 모집 계획(안)_250601[진행]", ["초안.hwpx"]), ("자료모음", ["x.pdf"])]
        for n, fs_ in names:
            d = os.path.join(old_, "○○사업", "2025", n)
            os.makedirs(d)
            for f in fs_:
                io.open(os.path.join(d, f), "w").write("x")
        before = sorted(os.path.join(r, f) for r, _d, fs_ in os.walk(old_) for f in fs_)
        r = S.read(old_)
        if r["template"] != "{순번}_{문서명}_{날짜}[{결재상태}]" or r["words"] != ("진행", "완료") or r["hit"] != 4 \
                or r["depths"] != [(4, 4)] or len(r["picks"]) != 4 or any("초안" in x[2] for x in r["picks"]):
            _bad.append("읽기 %r %r %r" % (r["template"], r["words"], r["depths"]))
        new_ = os.path.join(_tmp, "새 작업 폴더")
        os.makedirs(new_)
        io.open(os.path.join(new_, "_설정.md"), "w", encoding="utf-8").write(
            "## 2. 사업명\n\n```\n○○사업\n```\n\n## 3. 폴더 라벨\n\n```\n"
            "{순번}. {문서명}[{사업명} {결재상태}]        2. 참가 계획(안)[○○사업 미결재]\n```\n\n"
            "| 어휘 | 값 |\n|---|---|\n| 결재상태 | `미결재` `기결재` **둘뿐** |\n\n"
            "## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n| 2026-01-01 | 최초 작성 | 사용자 입력 |\n")
        _q = []
        if S.run(new_, [old_, "--adopt"], _q.append) != 0 or settings(new_)["라벨_형식"] != LABEL_DEFAULT:
            _bad.append("--adopt 미리보기가 썼다")
        S.run(new_, [old_, "--adopt", "--apply"], _q.append)
        st = settings(new_)
        if st["라벨_형식"] != "{순번}_{문서명}_{날짜}[{결재상태}]" or st["라벨_낱말"] != ("진행", "완료"):
            _bad.append("§3 에 적기 %r %r" % (st["라벨_형식"], st["라벨_낱말"]))
        if sorted(os.path.join(r_, f) for r_, _d, fs_ in os.walk(old_) for f in fs_) != before:
            _bad.append("쓰던 폴더가 바뀌었다")
        _q2 = []
        S.run(new_, [os.path.join(old_, "○○사업", "2025", "자료모음")], _q2.append)
        if not any("읽히지 않는다" in l for l in _q2):
            _bad.append("체계 없는 폴더를 알리지 않는다")
        # 깊이 한도 — 결재 건은 5단계까지 · 보고는 7단계
        LABELS = Labels()
        os.makedirs(os.path.join(new_, "○○사업", "2026", "1차", "세부"))
        try:
            prepare_task(new_, "○○사업/2026/1차/세부", "계획(안)", project="○○사업")
            _bad.append("깊이 한도를 넘는 결재 건을 받는다")
        except ValueError:
            pass
        if depth_of(new_, new_) != 1 or depth_report(new_)["depth"] != 5 or depth_report(new_)["deep"]:
            _bad.append("깊이 세기 %r" % (depth_report(new_),))
        os.makedirs(os.path.join(new_, "가", "나", "다", "라", "마", "바", "사"))
        if not depth_report(new_)["deep"]:
            _bad.append("7단계를 넘는 폴더를 못 본다")
        if _bad:
            fail.append("쓰던 폴더 읽기 — " + " · ".join(_bad))
        else:
            ok.append("쓰던 폴더 읽기 — 이름에서 라벨 형식·상태 낱말·놓인 깊이·결재본 후보 · 새 작업 폴더 §3 에 적기(미리보기는 안 씀) · 쓰던 폴더는 그대로"
                      " · 깊이 한도(결재 건 5단계 · 보고 7단계)")
    except Exception as e:                                   # noqa: BLE001
        fail.append("쓰던 폴더 읽기 시험이 죽는다 — %s" % e)
    finally:
        LABELS = _keep
        shutil.rmtree(_tmp, ignore_errors=True)


def contextlib_redirect():
    """자기 테스트용 — 표준 출력을 삼킨다."""
    import contextlib
    return contextlib.redirect_stdout(io.StringIO())


def _selftest_userwords(root, ok, fail, warn):
    """2.35 — 이 폴더의 `_설정.md` 값이 **지금 돌고 있는 스킬 폴더**에 들어 있지 않은가 (`selftest --full`)."""
    try:
        uw = user_words(root) if root else []
        if not uw:
            return
        import skillpack as _sk
        src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        lk = _sk.leaks(_sk.collect(src), uw)
        if lk:
            fail.append("스킬 폴더에 이 폴더의 기관·사업명이 들어 있다 %d가지 — 자리표(○○…)로 바꾼다(스킬은 기관 값을 들지 않는다): %s"
                        % (len(lk), " / ".join(lk[:3])))
        else:
            ok.append("스킬 폴더에 이 폴더의 기관·사업명이 없다 (`_설정.md` 의 낱말 %d개로 훑음)" % len(uw))
    except Exception as e:                                   # noqa: BLE001
        warn.append("실명 검사를 못 돌렸다 — %s" % e)


def _selftest_cases(ok, fail, warn):
    """2.35 — 역류 차단: 가독성 사례·판례는 작업 폴더 `_사례.md` 에 쌓이고, `_개선.md` 의 「관행」 줄은 낱말 안이다."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_cases_")
    try:
        _bad = []
        p, _b = case_add(_tmp, "가독성", ["칸 안 나열", "쉼표 나열을 줄마다 하나로", "한 줄에 하나가 먼저 보인다", "표 칸", "셋 이하는 그대로"], tag="나열", day="2026-01-02")
        for _i in range(3):
            case_add(_tmp, "판례", ["규칙에 없는 자리 %d" % _i, "이렇게 판정", "근거 | 세로줄", "다음엔 이렇게"], tag="수신", day="2026-01-0%d" % (_i + 3))
        case_add(_tmp, "가독성", ["둘째", "무엇", "왜"], day="2026-01-09")
        d = cases(_tmp)
        if (len(d["가독성"]), len(d["판례"])) != (2, 3) or d["tags"].get(("판례", "수신")) != 3 or d["tags"].get(("가독성", "나열")) != 1:
            _bad.append("세기 %r" % (d["tags"],))
        t = io.open(p, encoding="utf-8").read()
        if t.index("## 가독성 사례") > t.index("### 2026-01-09") or t.index("### 2026-01-09") > t.index("## 판례") or "\n\n\n" in t:
            _bad.append("절 자리·빈 줄")
        if "근거 / 세로줄" not in t:
            _bad.append("표 칸의 세로줄을 안 바꾼다")
        # CRLF 파일이면 CRLF 로 덧붙인다 (PC 실측 — 줄끝이 섞였다)
        io.open(p, "w", encoding="utf-8", newline="").write(t.replace("\n", "\r\n"))
        case_add(_tmp, "판례", ["넷째", "판정", "근거", "다음"], tag="수신", day="2026-01-10")
        raw = io.open(p, encoding="utf-8", newline="").read()
        if raw.count("\r\n") != raw.count("\n"):
            _bad.append("CRLF 파일에 LF 를 섞는다")
        # `_개선.md` — 「관행」은 낱말 안 · 세기에 든다
        ip = os.path.join(_tmp, "_개선.md")
        io.open(ip, "w", encoding="utf-8").write(IMP_TEMPLATE + "| 2026-01-02 | 이 기관은 붙임을 이렇게 적는다 | `_설정.md` 에 | 대기 | 관행 |\n"
                                                 "| 2026-01-03 | 표 검사 오탐 | check.py | 대기 | 코드 |\n")
        im = improvements(path=ip)
        if im["bad"] or im["where"].get(("대기", "관행")) != 1 or "관행" in IMP_ENGINE:
            _bad.append("`_개선.md` 「관행」 %r" % (im["bad"] or im["where"],))
        # 실명 검사 — 이름 목록 없이 `_설정.md` 값으로 (자리표·흔한 낱말은 뺀다 · hwpx 안도 본다)
        import skillpack as _sk
        import zipfile as _zf
        sp = os.path.join(_tmp, "_설정.md")
        io.open(sp, "w", encoding="utf-8").write(
            "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | 가나다재단 미래혁신단 |\n| 부서 | 공감소통팀 |\n"
            "| 결재 목록 파일명 | 기안한문서.xls |\n\n## 2. 사업명\n\n```\n푸른하늘 · ○○사업\n```\n")
        uw = user_words(path=sp)
        if "푸른하늘" not in uw or "공감소통팀" not in uw or any("○" in w or w in ("재단", "기안한문서.xls") for w in uw):
            _bad.append("사용자 층 낱말 %r" % uw)
        f1, f2, f3 = os.path.join(_tmp, "a.md"), os.path.join(_tmp, "b.hwpx"), os.path.join(_tmp, "c.md")
        io.open(f1, "w", encoding="utf-8").write("예시 — 푸른하늘 운영 계획(안)")
        with _zf.ZipFile(f2, "w") as z:
            z.writestr("Contents/header.xml", "<a>공감소통팀</a>")
        io.open(f3, "w", encoding="utf-8").write("예시 — ○○사업 운영 계획(안)")
        lk = _sk.leaks([("s/a.md", f1), ("s/b.hwpx", f2), ("s/c.md", f3)], uw)
        if len(lk) != 2 or not any("a.md" in x for x in lk) or not any("b.hwpx" in x for x in lk):
            _bad.append("실명 검사 %r" % lk)
        if _bad:
            fail.append("사례 대장 — " + " · ".join(_bad))
        else:
            ok.append("역류 차단 — 가독성 사례·판례가 작업 폴더 `_사례.md` 에 쌓인다(절 자리 · 꼬리표 세기 · 줄끝 유지) · `_개선.md` 「관행」은 배포자에게 가지 않는 줄"
                      " · 실명 검사는 이름 목록 없이 `_설정.md` 값으로(자리표 제외 · hwpx 안까지)")
    except Exception as e:                                   # noqa: BLE001
        fail.append("사례 대장 시험이 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_hwpsec(ok, fail, warn):
    """2.34.1·2.34.2 — 한글 보안 모듈: 다운로드 폴더·작업 세트의 zip/DLL 을 찾고, DLL 머리(PE)로 한글과 같은 비트를
    골라 고정 자리로 복사·등록한다. 비트가 어긋나거나 못 고르면 등록하지 않는다(등록부는 가짜)."""
    import shutil
    import struct as _st
    import tempfile
    import zipfile as _zf
    _tmp = tempfile.mkdtemp(prefix="gongmun_hwpsec_")
    try:
        import hwpsec as _hs

        def pe(machine, tag):
            return b"MZ" + b"\0" * 0x3A + _st.pack("<I", 0x40) + b"PE\0\0" + _st.pack("<H", machine) + tag
        D32, D64 = pe(0x14C, b"-32"), pe(0x8664, b"-64")
        _bad, _q = [], []
        if (_hs.pe_bits(D32), _hs.pe_bits(D64), _hs.pe_bits(b"MZ..."), _hs.pe_bits(b"")) != (32, 64, None, None):
            _bad.append("PE 머리 판독")
        dl = os.path.join(_tmp, "Downloads")
        os.makedirs(dl)
        # 이름은 거꾸로 — 판정은 이름이 아니라 머리로 해야 한다
        with _zf.ZipFile(os.path.join(dl, "보안모듈(Automation).zip"), "w") as z:
            z.writestr("보안모듈/x64/FilePathCheckerModuleExample.dll", D32)
            z.writestr("보안모듈/x86/FilePathCheckerModuleExample.dll", D64)
        io.open(os.path.join(dl, "다른 것.zip"), "wb").write(b"not a zip")
        reg = _hs.FakeReg({"raonkhwp": "C:/다른/모듈.dll"})
        dest = os.path.join(_tmp, "고정 자리")
        if _hs.run([], out=_q.append, reg=reg, roots=[dl], dest_dir=dest, bits=32) != 0 or os.path.isdir(dest) \
                or "FilePathCheckerModuleExample" in reg.values:
            _bad.append("미리보기가 무엇인가를 바꿨다")
        if _hs.run(["--apply"], out=_q.append, reg=reg, roots=[dl], dest_dir=dest, bits=32) != 0:
            _bad.append("--apply 실패")
        dp = os.path.join(dest, _hs.DLL_NAME)
        if reg.values.get(_hs.VALUE_NAME) != dp or not os.path.isfile(dp) or io.open(dp, "rb").read() != D32:
            _bad.append("32비트 한글에 32비트 판을 못 골랐다 %r" % (reg.values,))
        if reg.values.get("raonkhwp") != "C:/다른/모듈.dll":
            _bad.append("다른 프로그램의 모듈을 건드렸다")
        _q2 = []
        _hs.run([], out=_q2.append, reg=reg, roots=[dl], dest_dir=dest, bits=32)
        if not any("✅" in l and "창 없이" in l for l in _q2):
            _bad.append("등록 뒤 상태 %r" % _q2[-1:])
        # 64비트 한글이면 같은 등록이 「비트 어긋남」이다
        st = _hs.status(reg, bits=64)
        if st["ok"] or [x[2] for x in st["bad"]] != [32]:
            _bad.append("등록된 모듈의 비트 어긋남을 못 본다 %r" % (st["bad"],))
        # 작업 세트 `_배포/한글 보안모듈/` 의 DLL 하나 (작업 루트에서 4단계) — 64비트 DLL 을 32비트 한글에 → 막는다
        W = os.path.join(_tmp, "작업 폴더")
        sd = os.path.join(W, SET_DIR)
        mod = os.path.join(sd, "_배포", "한글 보안모듈")
        os.makedirs(mod)
        io.open(os.path.join(mod, _hs.DLL_NAME), "wb").write(D64)
        got = _hs.find(_hs.default_roots(W, sd))
        if [os.path.normcase(os.path.realpath(x)) for x in got if x.startswith(_tmp)] != \
                [os.path.normcase(os.path.realpath(os.path.join(mod, _hs.DLL_NAME)))]:
            _bad.append("작업 세트의 `_배포/한글 보안모듈/` 을 못 찾는다 %r" % got)
        r2, d2 = _hs.FakeReg(), os.path.join(_tmp, "자리2")
        _q4 = []
        if _hs.run(["--apply"], out=_q4.append, reg=r2, roots=[(sd, 3)], dest_dir=d2, bits=32) != 2 or r2.values \
                or os.path.isdir(d2) or not any("64비트인데 한글은 32비트" in l for l in _q4):
            _bad.append("비트가 다른 모듈을 막지 않는다 %r" % _q4[-2:])
        # 한글 비트를 못 읽었는데 zip 에 두 판 → 고르지 않고 `--bits` 를 청한다 · `--bits 64` 를 주면 64
        r3, d3, _q5 = _hs.FakeReg(), os.path.join(_tmp, "자리3"), []
        if _hs.run(["--apply"], out=_q5.append, reg=r3, roots=[dl], dest_dir=d3, bits=None) != 2 or r3.values \
                or not any("--bits" in l for l in _q5):
            _bad.append("한글 비트를 모를 때 아무 판이나 골랐다 %r" % _q5[-1:])
        if _hs.run(["--apply", "--bits", "64"], out=_q5.append, reg=r3, roots=[dl], dest_dir=d3, bits=None) != 0 \
                or io.open(os.path.join(d3, _hs.DLL_NAME), "rb").read() != D64:
            _bad.append("`--bits 64` 를 안 따른다")
        _q3 = []
        if _hs.run([], out=_q3.append, reg=_hs.FakeReg(), roots=[os.path.join(_tmp, "빈 곳")], dest_dir=dest, bits=32) != 1 \
                or not any("developer.hancom.com" in l for l in _q3):
            _bad.append("모듈이 없을 때 받는 길을 안 알린다")
        if _hs._exe_of('"C:\\Program Files (x86)\\Hnc\\Office 2020\\HOffice110\\Bin\\Hwp.exe" /Automation') \
                != "C:\\Program Files (x86)\\Hnc\\Office 2020\\HOffice110\\Bin\\Hwp.exe":
            _bad.append("LocalServer32 값에서 exe 경로를 못 뗀다")
        if _bad:
            fail.append("한글 보안 모듈 — " + " · ".join(_bad))
        else:
            ok.append("한글 보안 모듈 — 다운로드·작업 세트 `_배포/` 에서 찾음 · DLL 머리(PE)로 한글과 같은 비트를 골라 복사·등록"
                      " · 비트 어긋나면·못 고르면 안 한다 · 미리보기는 안 바꾼다 · 다른 모듈은 그대로 · 없으면 받는 길")
    except Exception as e:                                   # noqa: BLE001
        fail.append("한글 보안 모듈 시험이 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_firstrun(ok, fail, warn):
    """2.33.3 — 처음 받은 사람: 설정 마법사 꼴의 빈 §7 은 막지 않고, 연결만 한 빈 폴더도 작업 루트로 본다."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_first_")
    _env = os.environ.get("GONGMUN_CONFIG_HOME")
    _cwd = os.getcwd()
    try:
        _bad = []
        sp = os.path.join(_tmp, "빈.md")
        io.open(sp, "w", encoding="utf-8").write(
            "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n"
            "## 7. ★ 비목 — 사업별로 갈린다\n\n### 공통 (기본값 — 해당 사업 절이 없을 때)\n\n| 지출 | 비목 |\n|---|---|\n\n"
            "### (사업별 절 — 규정 파일을 받으면 여기에 추가된다)\n\n```\n### {사업명} ({규정 체계})\n| 지출 | 비목 | 근거 조항 |\n```\n\n## 8. 라벨 표기\n")
        e = settings(path=sp)
        if e["비목_전체"] or e["비목_원문줄"]:
            _bad.append("마법사 꼴 빈 §7 을 비어 있다고 못 본다 (%d · %d)" % (len(e["비목_전체"]), e["비목_원문줄"]))
        bp = os.path.join(_tmp, "깨짐.md")
        io.open(bp, "w", encoding="utf-8").write("## 7. 비목\n\n| 지출 | 비목 |\n|---|---|\n| 회의 | 회의비 |\n\n## 8. 라벨\n")
        x = settings(path=bp)
        if x["비목_전체"] or x["비목_원문줄"] != 1:
            _bad.append("절 없는 비목 줄을 「못 읽음」으로 못 센다 (%d · %d)" % (len(x["비목_전체"]), x["비목_원문줄"]))
        # 연결만 하고 `_설정.md` 는 아직 없는 빈 폴더 — setup 이 그 자리를 작업 루트로 본다
        W = os.path.join(_tmp, "새 작업 폴더")
        os.makedirs(W)
        os.environ["GONGMUN_CONFIG_HOME"] = os.path.join(_tmp, "설정")
        save_bound_root(W)
        os.chdir(_tmp)
        import setup as _setup
        d = _setup.probe()
        if os.path.normcase(os.path.abspath(d.get("root") or "")) != os.path.normcase(os.path.abspath(W)) or d.get("status") == "no_root":
            _bad.append("연결한 빈 폴더를 작업 루트로 못 본다 (%s · %s)" % (d.get("status"), d.get("root")))
        # 지금 세팅 표 · 문서명 제안
        nd = {r[0]: r[1] for r in _setup.needs(d)}
        if not (nd.get("작업 폴더") is True and nd.get("기관 값") is False and nd.get("사업명") is False):
            _bad.append("세팅 표 %r" % nd)
        for a_, b_ in (("01_운영 계획(안)_최종.hwpx", "운영 계획(안)"), ("결과보고(최종).hwpx", "결과보고"),
                       ("공문 운영 계획(안) 1203.hwpx", "운영 계획(안)"), ("붙임1_세부 일정.hwpx", "세부 일정")):
            if clean_title(a_) != b_:
                _bad.append("문서명 제안 %s → %s (기대 %s)" % (a_, clean_title(a_), b_))
        if _bad:
            fail.append("처음 받은 사람 — " + " · ".join(_bad))
        else:
            ok.append("처음 받은 사람 — 마법사 꼴의 빈 비목 표는 막지 않고(줄이 있는데 못 읽을 때만 ❌), 연결만 한 빈 폴더도 작업 루트로 본다 · 지금 세팅 표 · 문서명 제안")
    except Exception as e:                                   # noqa: BLE001
        fail.append("처음 받은 사람 시험이 죽는다 — %s" % e)
    finally:
        os.chdir(_cwd)
        if _env is None:
            os.environ.pop("GONGMUN_CONFIG_HOME", None)
        else:
            os.environ["GONGMUN_CONFIG_HOME"] = _env
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_diagram_tbl(ok, fail, warn):
    """2.33.3 — 그림용 표(조직도)는 표 테두리 자동 교정 · 표 검사에서 빠지고, 자료 표는 그대로 든다."""
    try:
        import hwpx as _E
        sk = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "assets", "skeleton", "attach", "plan-chapters.hwpx")
        if not os.path.isfile(sk):
            warn.append("그림용 표 시험 — 기본 골격이 없어 건너뜀")
            return
        _E.load(sk)
        ts = _E.tables()
        datas = [ti for ti, t in enumerate(ts) if _E._data_tbl(ti, t)]
        idx = _E._bfidx()
        blank = next((tc.get("borderFillIDRef") for t in ts for tr in _E._trs(t) for tc in _E._tcs(tr)
                      if all(idx[tc.get("borderFillIDRef")].find(_E.QH(sd)) is not None and
                             idx[tc.get("borderFillIDRef")].find(_E.QH(sd)).get("type") == "NONE" for sd in _E._SIDES)), None)
        if len(datas) < 2 or blank is None:
            warn.append("그림용 표 시험 — 골격에 자료 표·빈 테두리가 모자라 건너뜀")
            return
        org = ts[datas[-1]]
        cells = [tc for tr in _E._trs(org) for tc in _E._tcs(tr)]
        for tc in cells[1:3]:
            tc.set("borderFillIDRef", blank)                  # 빈 칸 둘 → 조직도처럼
        n = _E.autofix_table_borders()
        _bad = []
        if _E._data_tbl(datas[-1], org):
            _bad.append("빈 칸 둘인 표를 자료 표로 본다")
        if any(tc.get("borderFillIDRef") != blank for tc in cells[1:3]):
            _bad.append("빈 칸에 선을 그었다")
        if not _E._data_tbl(datas[0], ts[datas[0]]):
            _bad.append("자료 표까지 뺐다")
        if _bad:
            fail.append("그림용 표 — " + " · ".join(_bad))
        else:
            ok.append("그림용 표 — 네 변 없는 칸이 2개 이상인 표(조직도)는 테두리 자동 교정 · 표 검사에서 빠지고, 자료 표는 그대로 든다 (교정 %d칸)" % n)
    except Exception as e:                                   # noqa: BLE001
        fail.append("그림용 표 시험이 죽는다 — %s" % e)


# ── 역할 셋 · 독자 확인 자기 테스트 (도면 9 §6-7 · 2.30) ───────────────────────
_WHO_OK = ("## 읽는 사람\n읽는 사람: 결재권자(팀장 · 단장)\n무엇을: 멘토링 운영\n왜: 상위 계획 3항 집행\n"
           "언제: 2026. 12. 1.(화) ~ 12. 5.(토)\n얼마로: 해당 없음\n누가: 멘토 4명\n")


def _reader_text(ans, marks):
    """시험용 7-독자.md — ans {칸: 답}, marks {칸: ✅|❌|''}."""
    L = ["## 독자 답"] + ["%s: %s" % (k, ans.get(k, "(독자가 쓴다)")) for k in READER_KEYS] + ["", "## 대조",
         "| 칸 | 원고 답안 | 판정 | 근거·다음 |", "|---|---|:---:|---|"]
    L += ["| %s | x | %s |  |" % (k, marks.get(k, "")) for k in READER_KEYS]
    return "\n".join(L) + "\n"


# ── 지적이 들어오는 통로 자기 테스트 (도면 9 §7-4 · 2.31) ────────────────────────────
def _selftest_fix(ok, fail, warn):
    """가벼운 판정 — 장부 사전만 먹인다. 파일을 짓지 않는다."""
    try:
        import proof as _pf
        _bad = []
        K, K2 = "k" * 16, "m" * 16
        _d = lambda ts: {"role": "editor", "ts": ts}                                   # noqa: E731
        j = {"dispatch": [_d("1"), _d("3")],
             "fix": [{"layer": "문구", "file": "공문 가.hwpx", "judge_key": K, "ts": "2"},
                     {"layer": "서식", "file": "공문 가.hwpx", "judge_key": K, "ts": "4"},
                     {"layer": "서식", "file": "공문 가.hwpx", "judge_key": K, "ts": "4.1"},      # 한 말에 둘 — 한 회차
                     {"layer": "판단", "file": "공문 가.hwpx", "judge_key": K, "ts": "5"},
                     {"layer": "문구", "file": "붙임문서/나.hwpx", "judge_key": K, "ts": "2"},
                     {"layer": "문구", "file": "공문 가.hwpx", "judge_key": K2, "ts": "2"},
                     {"layer": "문구", "file": "공문 가.hwpx", "judge_rev": 7, "ts": "2"}]}        # 옛 줄 — rev 로
        if _pf.fix_repeats(j, "공문 가.hwpx", K) != 2:
            _bad.append("문구·서식 지적 셈이 산출물·판단·층·회차를 가르지 못한다 (%d)" % _pf.fix_repeats(j, "공문 가.hwpx", K))
        if _pf.fix_repeats(j, "공문 가.hwpx", "z" * 16) != 0:
            _bad.append("판단이 바뀌면 지적 셈이 새로 시작해야 한다")
        if _pf.fix_repeats(j, "공문 가.hwpx", "z" * 16, 7) != 1:
            _bad.append("판단 지문이 없는 옛 줄을 rev 로 못 센다")
        # 서식 통과 전 — 열 번이어도 막지 않는다
        jb = {"receipt": [], "build": [{"judge_key": K, "script": "s%d" % i, "counted": False} for i in range(10)]}
        if _pf.build_gate(jb, K, "s99")[3]:
            _bad.append("서식 통과 전 빌드를 막는다 (편집 중 재빌드는 세지 않는다)")
        # 서식 통과 뒤 — 바뀐 스크립트로 셋째면 막는다 · 같은 스크립트는 안 센다 · 판단이 바뀌면 처음부터
        jp = {"receipt": [{"kind": "서식 통과", "judge_key": K}],
              "build": [{"judge_key": K, "script": "a", "counted": True}, {"judge_key": K, "script": "b", "counted": True}]}
        if not _pf.build_gate(jp, K, "c")[3]:
            _bad.append("서식 통과 뒤 세 번째 빌드를 안 막는다")
        if _pf.build_gate(jp, K, "b")[1] or _pf.build_gate(jp, K, "b")[3]:
            _bad.append("같은 스크립트를 다시 돌린 멱등 빌드를 센다")
        if _pf.build_gate(jp, K2, "c")[3] or _pf.build_gate(jp, K2, "c")[0]:
            _bad.append("판단이 바뀌면 빌드 셈이 새로 시작해야 한다")
        if _pf.build_gate({"receipt": jp["receipt"], "build": jp["build"][:1]}, K, "c")[3]:
            _bad.append("서식 통과 뒤 두 번째 빌드를 막는다")
        (fail if _bad else ok).append("지적 통로 — %s" % (" · ".join(_bad) if _bad else
                                     "문구·서식 지적 셈(산출물·판단 지문·회차 — 한 말의 여러 지적은 한 회차 · 옛 줄은 rev) · 서식 통과 전 빌드는 안 센다 · 뒤 셋째 정지 · 멱등 빌드 안 셈 · 판단 바뀌면 초기화"))
    except Exception as e:                                   # noqa: BLE001
        fail.append("지적 통로 자기 테스트가 죽는다 — %s" % e)


def _selftest_fix_full(ok, fail, warn):
    """합성 과업으로 `fix` — 층 없으면 멈춤 · 셋째 승격 안내 · 판단 층이 `_개선.md` 에 넷 안 낱말로 한 줄 (`selftest --full`)."""
    import contextlib
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_fix_")
    try:
        R = _tmp
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write("## 2. 사업명\n\n```\n○○사업\n```\n")
        T = os.path.join(R, "○○ 2차", "4. 평가 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(T, baton.WORK))
        shutil.copy(os.path.join(SKELETON, "gongmun", "plan-internal.hwpx"), os.path.join(T, "공문 평가 계획(안).hwpx"))
        baton.write(T, "2-판단.md", "# 2-판단\n")
        import cli as _cli
        q = os.path.basename(T)
        _bad = []
        with contextlib.redirect_stdout(io.StringIO()):
            if _cli.cmd_fix(R, [q, "날짜가 틀렸어요"]) != 2:
                _bad.append("층 없는 fix 가 멈추지 않는다")
        import proof as _pf
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):                 # 한 말에 지적 셋 — 한 회차다. 승격하지 않는다 (2.32.1 시험)
            for w_ in ("날짜가 틀렸어요", "표 줄이 안 맞아요", "제목 글자가 커요"):
                _cli.cmd_fix(R, [q, w_, "--layer", "문구" if "날짜" in w_ or "제목" in w_ else "서식", "--file", "공문 평가"])
        if "판단 층으로 올려" in buf.getvalue():
            _bad.append("한 말에 든 지적 셋을 세 회차로 센다(첫 회차에 판단 층 안내)")
        k0 = _pf.judge_key(T)
        baton.write(T, "2-판단.md", "# 2-판단\n\n## 복제 지도\n| p0 | 머리 |\n")         # 편집이 지도를 쓴다 — rev 는 오른다
        if _pf.judge_key(T) != k0:
            _bad.append("편집이 복제 지도를 쓰면 판단 지문이 바뀐다(셈이 0 으로 돈다)")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            for i_, w_ in enumerate(("글자가 아직 커요", "또 커요")):
                _pf.add(T, "dispatch", {"role": "editor", "n": i_ + 1})       # 편집에 다시 맡긴 회차
                _cli.cmd_fix(R, [q, w_, "--layer", "서식", "--file", "공문 평가"])
        if "판단 층으로 올려" not in buf.getvalue():
            _bad.append("같은 산출물 문구·서식 지적 셋째 회차에 판단 층 안내가 없다")
        baton.write(T, "2-판단.md", "# 2-판단\n\n## 기준\n| 산출물 | 기준본 |\n\n## 복제 지도\n| p0 | 머리 |\n")
        if _pf.judge_key(T) == k0:
            _bad.append("「기준」을 고쳐도 판단 지문이 그대로다")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            _cli.cmd_fix(R, [q, "이 사업은 작년 양식이 아니라 올해 양식이에요", "--layer", "판단", "--tag", "기준본 연도"])
        if "revert 2-판단.md" not in buf.getvalue():
            _bad.append("판단 층 fix 가 되돌릴 배턴을 안 짚는다")
        d = improvements(R)
        rows_ = [r_ for r_ in d["rows"] if "판단 지적" in "".join(map(str, r_.values() if isinstance(r_, dict) else r_))]
        if not d["path"] or not rows_:
            _bad.append("판단 층 fix 가 `_개선.md` 에 대기 줄을 안 남긴다")
        if d["bad"]:
            _bad.append("`_개선.md` 의 자동 줄이 낱말 넷 밖이다 %r" % d["bad"][:1])
        # 2.35 — 판단 지적은 기본이 「관행」(이 폴더에 반영 · 배포자에게 안 감) · 스킬 결함이면 --where 로 가른다
        if rows_ and rows_[-1].get("어디") != "관행":
            _bad.append("판단 지적의 기본 「어디」가 관행이 아니다 %r" % rows_[-1].get("어디"))
        with contextlib.redirect_stdout(io.StringIO()):
            _cli.cmd_fix(R, [q, "틀에 이 칸이 아예 없어요", "--layer", "판단", "--tag", "틀", "--where", "스킬"])
            _rc = _cli.cmd_fix(R, [q, "x", "--layer", "판단", "--where", "어딘가"])
        d = improvements(R)
        if d["rows"][-1].get("어디") != "스킬" or _rc != 2 or d["bad"]:
            _bad.append("`fix --where` %r · rc %r" % (d["rows"][-1].get("어디"), _rc))
        (fail if _bad else ok).append("지적 통로(합성 과업) — %s" % (" · ".join(_bad) if _bad else
                                      "층 없으면 멈춤 · 한 말 셋은 한 회차 · 셋째 회차 판단 층 안내 · 복제 지도는 판단 지문 밖 · 판단 층 → revert 안내 · `_개선.md` 대기 줄(기본 「관행」 · `--where` 로 스킬 결함)"))
    except Exception as e:                                   # noqa: BLE001
        fail.append("지적 통로 합성 시험이 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


# ── 보관처·바로가기 자기 테스트 (도면 9 §8-10 · 2.32) ────────────────────────────
# 실측 꼴 바로가기 — 다른 도구(pylnk3)가 IDList 로 쓴 H: 바로가기(한글 긴 이름). 자리표 경로다
_LNK_IDLIST_SAMPLE = (
    "TAAAAAEUAgAAAAAAwAAAAAAAAEaBAQAAAAAAAACavkaUed0BAJq+RpR53QEAmr5GlHndAQAAAAAAAAAAAQAAAAAAAAAAAAAA"
    "AAAAALUBFAAfUOBP0CDqOmkQotgIACswMJ0ZAC9IOlwAAAAAAAAAAAAAAAAAAAAAAAAAQAAyAAAAAAB1XWxFEADksni5IAD0"
    "zujUMNEAACQAAwAEAO++dV1sRXVdbEUUAAAA5LJ4uSAA9M7o1DDRAAAcADwAMgAAAAAAdV1sRRAAtLAgAPTO6NQw0QAAIgAD"
    "AAQA7751XWxFdV1sRRQAAAC0sCAA9M7o1DDRAAAaAEIAMgAAAAAAdV1sRRAARG93bmxvYWRzACoAAwAEAO++dV1sRXVdbEUU"
    "AAAARABvAHcAbgBsAG8AYQBkAHMAAAAYADwAMgAAAAAAdV1sRRAAyyXLJSAA9aw4uwAAIgADAAQA7751XWxFdV1sRRQAAADL"
    "JcslIAD1rDi7AAAaADQAMgAAAAAAdV1sRRAATdY4rtmzAAAeAAMABADvvnVdbEV1XWxFFAAAAE3WOK7ZswAAFgBYADIAAAAA"
    "AHVdbEUQAPWstdFfALXRpccgAKzA+LwuAHAAZABmAAAAMAADAAQA7751XWxFdV1sRRQAAAD1rLXRXwC10aXHIACswPi8LgBw"
    "AGQAZgAAACgAAAAAAAAA")


def _selftest_store(ok, fail, warn):
    """가벼운 판정 — 상대 경로 짓기 · 260자."""
    try:
        import store as _sto
        _bad = []
        for t_, f_, want in ((r"H:\a\b\c\d", r"H:\a\b\x", r"..\c\d"), (r"H:\a\b", r"H:\a\b", "."),
                             (r"H:\증빙\○○ 2차\1. 계획(안)", r"H:\○○ 2차\1. 계획(안)\증빙[멘토]", r"..\..\..\증빙\○○ 2차\1. 계획(안)")):
            if win_rel(t_, f_) != want:
                _bad.append("상대 경로 %s ← %s = %s" % (t_, f_, win_rel(t_, f_)))
        if _sto.too_long("/" + "가" * 10) or not _sto.too_long("/" + "a" * 300):
            _bad.append("260자 판정")
        (fail if _bad else ok).append("보관처 — %s" % (" · ".join(_bad) if _bad else "바로가기 상대 경로 짓기 · 260자 판정"))
    except Exception as e:                                   # noqa: BLE001
        fail.append("보관처 자기 테스트가 죽는다 — %s" % e)


def _selftest_store_full(ok, fail, warn):
    """합성 작업 루트 — .lnk 왕복 · 실측 꼴 셋 · resolve 접두 · mirror 채움·충돌 · 재라벨 ① 접두 · 붙임 ⚠ (`selftest --full`)."""
    import base64
    import shutil
    import tempfile
    import lnk as _lk
    import store as _sto
    _tmp = tempfile.mkdtemp(prefix="gongmun_store_")
    try:
        R = os.path.join(_tmp, "작업")
        os.makedirs(R)
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write(
            "## 2. 사업명\n\n```\n○○사업\n```\n\n## 11. 보관처\n| 보관처 | 대상 | 범위 |\n|---|---|---|\n"
            "| ○○ 증빙 | 멘토 | ○○사업 |\n\n## 12. 경로 접두\n| 접두 | 작업 루트로 |\n|---|---|\n"
            "| H:\\시험 드라이브\\Downloads | (작업 루트의 부모) |\n바로가기를 새로 만들 때 쓰는 접두: H:\\시험 드라이브\\Downloads\n")
        _bad = []
        # 1. 왕복 — 한글 경로 · 절대 · 상대
        lp = os.path.join(_tmp, "왕복.lnk")
        _lk.write(lp, r"H:\시험 드라이브\Downloads\작업\○○ 증빙\홍길동\공통_신분증.pdf", r"..\작업\○○ 증빙\홍길동\공통_신분증.pdf")
        r_ = _lk.read(lp)
        if not r_["abs"].endswith(r"홍길동\공통_신분증.pdf") or r_["rel"] != r"..\작업\○○ 증빙\홍길동\공통_신분증.pdf":
            _bad.append("바로가기 왕복 %r" % r_)
        # 2. 실측 꼴 셋 — IDList(H:) · 우리가 쓴 C: · 깨진 것
        sp = os.path.join(_tmp, "idlist.lnk")
        io.open(sp, "wb").write(base64.b64decode("".join(_LNK_IDLIST_SAMPLE)))
        r2 = _lk.read(sp)
        if r2["via"] != "IDList" or not r2["abs"].startswith("H:") or not r2["abs"].endswith("공통_통장 사본.pdf"):
            _bad.append("IDList 바로가기 %r" % r2.get("abs"))
        cp = os.path.join(_tmp, "c.lnk")
        _lk.write(cp, r"C:\Users\user\Downloads\작업\○○ 증빙\a.pdf")
        if not _lk.read(cp)["abs"].startswith("C:"):
            _bad.append("C: 바로가기")
        bp = os.path.join(_tmp, "깨짐.lnk")
        io.open(bp, "wb").write(io.open(cp, "rb").read()[:60])
        if resolve(bp, R)[1]["state"] != "판독 불가":
            _bad.append("깨진 바로가기를 판독 불가로 못 가른다")
        # 3. resolve — §12 접두 표대로 이 환경의 경로로
        S_ = os.path.join(R, "○○ 증빙")
        os.makedirs(os.path.join(S_, "홍길동"))
        io.open(os.path.join(S_, "홍길동", "공통_신분증.pdf"), "w").write("신분증")
        tgt, inf = resolve(lp, R)
        if inf["state"] != "정상" or inf.get("via") != "접두" or os.path.abspath(tgt) != os.path.abspath(os.path.join(S_, "홍길동", "공통_신분증.pdf")):
            _bad.append("resolve 접두 %r" % inf)
        # 4. mirror — 빈 쪽 채움 · 충돌은 덮어쓰지 않음
        T = os.path.join(R, "○○ 2차", "3. 운영 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(T, ATTACH))
        two = os.path.join(S_, "○○ 2차", os.path.basename(T), "홍길동")
        os.makedirs(two)
        io.open(os.path.join(two, "동의서.pdf"), "w").write("동의서")
        _sto.mirror(R, apply=True, out=lambda *_a: None)
        one = os.path.join(S_, "홍길동", "○○ 2차 3_동의서.pdf")
        if not os.path.isfile(one):
            _bad.append("mirror 가 ① 을 안 채운다")
        io.open(one, "w").write("다른 판")
        st0 = _sto.stores(R)[0]
        if not _sto.plan_mirror(R, st0)[1]:
            _bad.append("①·② 지문이 다른데 충돌로 안 잡는다")
        _sto.mirror(R, apply=True, out=lambda *_a: None)
        if io.open(one).read() != "다른 판":
            _bad.append("충돌인데 덮어썼다")
        io.open(one, "w").write("동의서")
        # 7. 붙임 사본 ↔ ② 원본 — 미결재에서만
        io.open(os.path.join(T, ATTACH, "동의서.pdf"), "w").write("옛 사본")
        if not _sto.attach_drift(R, T):
            _bad.append("미결재 붙임 사본 ↔ 원본 ⚠ 가 안 뜬다")
        # 6. 재라벨 — 순번이 바뀌면 ① 접두와 대장 ① 경로가 따라온다
        _sto.refresh_ledger(R, st0)
        T2 = os.path.join(os.path.dirname(T), "5. 운영 계획(안)[○○사업 미결재]")
        os.rename(T, T2)
        _sto.follow_rename(R, T, T2, out=lambda *_a: None)
        if not os.path.isfile(os.path.join(S_, "홍길동", "○○ 2차 5_동의서.pdf")) or \
                not any("5_동의서" in (x.get("①") or "") for x in _sto.read_ledger(st0)):
            _bad.append("재라벨 — ① 접두·대장 ① 경로가 안 따라온다")
        if not os.path.isdir(os.path.join(S_, "○○ 2차", os.path.basename(T2))):
            _bad.append("재라벨 — ② 같은 경로가 안 따라온다")
        T3 = T2.replace("미결재", "기결재")
        os.rename(T2, T3)
        _sto.follow_rename(R, T2, T3, out=lambda *_a: None)
        if _sto.attach_drift(R, T3):
            _bad.append("기결재 붙임에 ⚠ 를 띄운다(기결재 뒤에는 고정)")
        (fail if _bad else ok).append("보관처(합성) — %s" % (" · ".join(_bad) if _bad else
                                      "바로가기 왕복(한글) · IDList·C:·깨짐 · resolve 접두 · mirror 채움·충돌 정지 · 재라벨 ①②·대장 · 붙임 ⚠ 미결재만"))
    except Exception as e:                                   # noqa: BLE001
        fail.append("보관처 합성 시험이 죽는다 — %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_fp(ok, fail, warn):
    """내용 지문 — 압축만 다른 `.hwpx`(다른 PC·다른 zlib)는 같은 지문, 엔트리 내용이 바뀌면 다른 지문 (2.32.2)."""
    import shutil
    import tempfile
    import zipfile
    import proof as _pf
    _tmp = tempfile.mkdtemp(prefix="gongmun_fp_")
    try:
        a = os.path.join(_tmp, "a.hwpx")
        shutil.copy(os.path.join(SKELETON, "gongmun", "plan-internal.hwpx"), a)

        def _rewrite(dst, level, touch=None):
            with zipfile.ZipFile(a) as zi, zipfile.ZipFile(dst, "w") as zo:
                for i in zi.infolist():
                    d = zi.read(i.filename)
                    if touch and i.filename == touch:
                        d = d.replace(b"</", b" </", 1)
                    n = zipfile.ZipInfo(i.filename, date_time=i.date_time)
                    n.compress_type = i.compress_type
                    zo.writestr(n, d, compresslevel=level if i.compress_type == zipfile.ZIP_DEFLATED else None)
        b, c = os.path.join(_tmp, "b.hwpx"), os.path.join(_tmp, "c.hwpx")
        _rewrite(b, 1)
        _rewrite(c, 9, touch="Contents/section0.xml")
        _bad = []
        if _pf.sha16(a) == _pf.sha16(b):
            _bad.append("시험 파일의 압축 바이트가 안 갈렸다(시험이 무효)")
        if _pf.cfp(a) != _pf.cfp(b) or not _pf.same(b, _pf.cfp(a)) or not _pf.same(a, _pf.sha16(a)):
            _bad.append("압축만 다른 파일을 다른 판으로 본다")
        if _pf.cfp(a) == _pf.cfp(c) or _pf.same(c, _pf.cfp(a)):
            _bad.append("본문이 바뀐 파일을 같은 판으로 본다")
        (fail if _bad else ok).append("산출물 지문 — %s" % (" · ".join(_bad) if _bad else
                                     "압축만 다르면 같은 판(다른 PC에서 다시 지어도 ③~⑦ 유지) · 본문이 바뀌면 다른 판 · 옛 바이트 지문도 받는다"))
    except Exception as e:                                   # noqa: BLE001
        fail.append("산출물 지문 시험이 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_2323(ok, fail, warn):
    """2.32.3 — 붙임문서의 desktop.ini 를 세지 않음 · 못 연 판의 같은 내용 앞 렌더를 둔다 (`selftest --full`)."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_2323_")
    try:
        _bad = []
        T = os.path.join(_tmp, "3. 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(T, ATTACH))
        for f in ("가.hwpx", "desktop.ini", "~$가.hwpx"):
            io.open(os.path.join(T, ATTACH, f), "w").write("x")
        if count_docs(T)["붙임"] != ["가.hwpx"]:
            _bad.append("붙임 셈에 desktop.ini·잠금 파일이 든다 %r" % count_docs(T)["붙임"])
        import render as _rd
        R_ = os.path.join(_tmp, "렌더")
        for lb_, fp_ in (("2024", "a" * 16), ("2022", "b" * 16)):
            os.makedirs(os.path.join(R_, lb_))
            io.open(os.path.join(R_, lb_, "p1.png"), "w").write("x")
            io.open(os.path.join(R_, lb_, _rd.FP_FILE), "w").write(fp_ + "\n")
        got = [x[0] for x in _rd.kept_renders(R_, {"2020": []}, "a" * 16)]
        if got != ["2024"]:
            _bad.append("못 연 판의 앞 렌더 — 같은 내용만 둬야 한다 %r" % got)
        # 3.0 — 쪽 이미지는 폴더를 더 파지 않고 파일 이름으로 편다(`<stem>_<판>_p<쪽>.png`) · 옛 꼴도 읽는다
        _T3 = os.path.join(_tmp, "편 꼴")
        _nm = "공문 계획(안).hwpx"
        _st = _rd.stem_of(_nm)
        os.makedirs(_rd.render_dir(_T3))
        for _f in ("%s_2020_p2.png" % _st, "%s_2020_p1.png" % _st, "%s_2024_p1.png" % _st, "다른문서_abc123_2020_p1.png"):
            io.open(os.path.join(_rd.render_dir(_T3), _f), "w").write("x")
        io.open(_rd._fp_path(_rd.render_dir(_T3), _st, "2024"), "w").write("c" * 16 + "\n")
        _lab, _ps = _rd.page_images(_T3, _nm)
        if _lab != "2020" or [os.path.basename(x) for x in _ps] != ["%s_2020_p1.png" % _st, "%s_2020_p2.png" % _st]:
            _bad.append("편 꼴 쪽 이미지 %r %r" % (_lab, _ps))
        if [x[0] for x in _rd.kept_renders(_rd.render_dir(_T3), {"2020": []}, "c" * 16, stem=_st)] != ["2024"]:
            _bad.append("편 꼴 — 못 연 판의 앞 렌더")
        _T4 = os.path.join(_tmp, "옛 꼴")
        os.makedirs(os.path.join(_rd.render_dir(_T4), _st, "2020"))
        io.open(os.path.join(_rd.render_dir(_T4), _st, "2020", "p1.png"), "w").write("x")
        if _rd.page_images(_T4, _nm)[0] != "2020":
            _bad.append("2.x 에서 렌더해 둔 옛 꼴을 못 읽는다")
        # 2.32.4 — 머리줄 rev 가 색인보다 클 때 revert 가 rev 를 내리지 않고 머리줄 메모를 잇는다
        os.makedirs(os.path.join(T, baton.WORK), exist_ok=True)
        baton.write(T, "1-원고.md", "# 원고\n")
        _pp = baton.path(T, "1-원고.md")
        _tx = io.open(_pp, encoding="utf-8").read()
        io.open(_pp, "w", encoding="utf-8").write(baton.make_header(9, "2026-11-22 10:00", {}, "공문 2항 결정") + "\n" + _tx.split("\n", 1)[1])
        _rv = baton.revert(T, "1-원고.md", "목적 문장")
        _h = baton.parse_header(io.open(_pp, encoding="utf-8").read())
        if _rv["rev"] != 10 or _h[0] != 10 or "공문 2항 결정" not in (_h[3] or ""):
            _bad.append("revert — rev %r · 머리줄 %r (기대 10 · 앞 메모 잇기)" % (_rv["rev"], _h))
        # 2.32.5 — 직전 복귀 사유도 한 겹 잇는다(그 앞 겹은 뗀다) · 메모 안 날짜·rev 조각을 지키고 앞 단계 조각은 뺀다
        baton.revert(T, "1-원고.md", "둘째 복귀")
        _h = baton.parse_header(io.open(_pp, encoding="utf-8").read())
        if (_h[3] or "") != "복귀 — 둘째 복귀 · 앞 메모: 복귀 — 목적 문장":
            _bad.append("revert 앞 메모 한 겹 %r" % _h[3])
        _hh = baton.make_header(5, "2026-11-22 10:00", {"1-원고.md": 3, "2-판단.md": 4}, "결정 · (rev 8 · 2026-11-21 17:50) · 끝")
        if baton.parse_header(_hh)[3] != "결정 · (rev 8 · 2026-11-21 17:50) · 끝":
            _bad.append("머리줄 메모의 날짜·rev 조각 %r" % baton.parse_header(_hh)[3])
        (fail if _bad else ok).append("2.32.3 — %s" % (" · ".join(_bad) if _bad else
                                     "붙임 셈에 desktop.ini·잠금 파일 안 듦 · 2020 만 있는 PC 가 같은 내용의 2024 렌더를 둔다(다른 내용은 안 둔다) · revert 가 rev 를 안 내리고 앞 메모를 한 겹 잇는다 · 머리줄 메모의 날짜 조각을 지킨다"))
    except Exception as e:                                   # noqa: BLE001
        fail.append("2.32.3 시험이 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_plugin(ok, fail, warn):
    """2.33 — 플러그인 모양이면 `gongmun:editor` · `gongmun:reader`, 아니면 None (파일 몇 개만 짓는다)."""
    import shutil
    import tempfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_plugin_")
    try:
        P = os.path.join(_tmp, "plug")
        sd = os.path.join(P, "skills", "gongmun")
        os.makedirs(os.path.join(P, ".claude-plugin"))
        os.makedirs(os.path.join(P, "agents"))
        os.makedirs(sd)
        io.open(os.path.join(P, ".claude-plugin", "plugin.json"), "w", encoding="utf-8").write('{"name": "gongmun"}')
        io.open(os.path.join(P, "agents", "editor.md"), "w", encoding="utf-8").write("---\nname: editor\n---\n")
        got = (plugin_agent("editor", sd), plugin_agent("reader", sd), plugin_agent("editor", os.path.join(_tmp, "loose", "gongmun")))
        if got != ("gongmun:editor", None, None):
            fail.append("플러그인 에이전트 알아보기 %r (기대 gongmun:editor · 정의 없는 역할 None · 플러그인 밖 None)" % (got,))
        else:
            ok.append("플러그인 에이전트 — 플러그인 안이면 `gongmun:editor`, 정의가 없거나 플러그인 밖이면 일반 에이전트")
        # 2.33.1 — `skills --apply --정리`: 설치본에만 남은 파일을 지우지 않고 `_보관/` 로 옮긴다
        import skillpack as _sp
        D = os.path.join(_tmp, "설치본")
        K = os.path.join(_tmp, "세트", "_보관", "옛")
        for rel, body in (("SKILL.md", "본"), ("SIGNATURE.json", "옛1"), ("scripts/license.py", "옛2"), ("old/x/y.md", "옛3")):
            os.makedirs(os.path.dirname(os.path.join(D, *rel.split("/"))), exist_ok=True)
            io.open(os.path.join(D, *rel.split("/")), "w", encoding="utf-8").write(body)
        os.makedirs(os.path.join(K, "scripts"))
        io.open(os.path.join(K, "scripts", "license.py"), "w", encoding="utf-8").write("먼저 옮긴 것")
        mv = _sp.tidy_extras(D, ["SIGNATURE.json", "scripts/license.py", "old/x/y.md", "없는.md"], K)
        _bad = []
        if mv != ["SIGNATURE.json", "old/x/y.md"]:
            _bad.append("옮긴 목록 %r" % (mv,))
        if io.open(os.path.join(K, "scripts", "license.py"), encoding="utf-8").read() != "먼저 옮긴 것" \
                or not os.path.isfile(os.path.join(D, "scripts", "license.py")):
            _bad.append("이미 있는 자리를 덮었다")
        if os.path.exists(os.path.join(D, "old")) or not os.path.isfile(os.path.join(D, "SKILL.md")) \
                or io.open(os.path.join(K, "old", "x", "y.md"), encoding="utf-8").read() != "옛3":
            _bad.append("빈 폴더 걷기·본 파일·옮긴 내용")
        if _bad:
            fail.append("설치본 정리(--정리) — " + " · ".join(_bad))
        else:
            ok.append("설치본 정리(--정리) — 설치본에만 남은 파일을 `_보관/` 로 옮기고, 이미 있는 자리는 덮지 않고, 빈 폴더만 걷는다")
        # 2.33.2 — 형제 스킬(gongmun-readability)의 설치본도 찾고 맞춘다 (전에는 본체만 맞췄다)
        _bad = []
        RS = os.path.join(_tmp, "세트2", "gongmun-readability")
        os.makedirs(os.path.join(RS, "scripts"))
        io.open(os.path.join(RS, "SKILL.md"), "w", encoding="utf-8").write("---\nname: gongmun-readability\n---\n새 본문\n")
        io.open(os.path.join(RS, "scripts", "look.py"), "wb").write(b"# new\r\n")
        zp = os.path.join(_tmp, "세트2", "gongmun-readability.skill")
        _sp.build(_sp.collect(RS), zp)
        HOME = os.path.join(_tmp, "집")
        RI = os.path.join(HOME, ".claude", "skills", "gongmun-readability")
        os.makedirs(os.path.join(RI, "scripts"))
        io.open(os.path.join(RI, "SKILL.md"), "w", encoding="utf-8").write('---\nname: "gongmun-readability"\n---\n새 본문\n')
        io.open(os.path.join(RI, "scripts", "look.py"), "wb").write(b"# old\r\n")
        io.open(os.path.join(RI, "옛.md"), "w", encoding="utf-8").write("옛")
        os.makedirs(os.path.join(HOME, ".agents", "skills", "gongmun"))      # 본체만 있는 호스트 — 형제 스킬 목록에 안 든다
        _env = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
        try:
            os.environ["HOME"] = os.environ["USERPROFILE"] = HOME
            found = _sp.installs("gongmun-readability")
        finally:
            for k, v in _env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        if [(l, os.path.normcase(d)) for l, d, _v in found] != [("Claude", os.path.normcase(RI))] or found[0][2] != "(판 없음)":
            _bad.append("찾기 %r" % (found,))
        _q = []
        hosts = [("Claude", RI, "(판 없음)")]
        if _sp.check_installs(zp, False, _q.append, name="gongmun-readability", hosts=hosts) != 1:
            _bad.append("미리보기에서 어긋남을 못 셌다")
        S2 = os.path.join(_tmp, "세트2")
        _sp.check_installs(zp, True, _q.append, tidy=True, set_dir=S2, name="gongmun-readability", hosts=hosts)
        if io.open(os.path.join(RI, "scripts", "look.py"), "rb").read() != b"# new\r\n":
            _bad.append("look.py 를 안 맞췄다")
        if '"gongmun-readability"' not in io.open(os.path.join(RI, "SKILL.md"), encoding="utf-8").read():
            _bad.append("앱이 다시 쓴 머리말까지 되돌려 썼다")
        _kept = [os.path.join(dp, f) for dp, _d, fs in os.walk(os.path.join(S2, "_보관")) for f in fs]
        if os.path.exists(os.path.join(RI, "옛.md")) or len(_kept) != 1 \
                or not _kept[0].replace(os.sep, "/").endswith("/Claude/gongmun-readability/옛.md"):
            _bad.append("--정리 자리 %r" % (_kept,))
        if _sp.check_installs(zp, False, _q.append, name="gongmun-readability", hosts=hosts) != 0:
            _bad.append("맞춘 뒤에도 어긋남")
        if any("배포본 배포본" in l or "(판 없음)" in l for l in _q):          # 2.33.3 — 판 없는 스킬의 줄
            _bad.append("판 없는 스킬의 줄이 어색하다 %r" % [l for l in _q if "배포본 배포본" in l or "(판 없음)" in l][:1])
        if _bad:
            fail.append("형제 스킬 설치본 — " + " · ".join(_bad))
        else:
            ok.append("형제 스킬 설치본 — `gongmun-readability` 설치본도 찾아 배포본으로 맞추고(앱이 고친 머리말은 둔다) · `--정리` 는 `<설치본>/<스킬>/` 로")
    except Exception as e:                                   # noqa: BLE001
        fail.append("플러그인 에이전트 시험이 죽는다 — %s" % e)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_store_more(ok, fail, warn):
    """2.32.1 — 사업 층 보관함(Q11) 이관·채움 · 서식 배포일 셋 · 사업마다 최신 판 · form · pick 「타기관 양식」 (`selftest --full`)."""
    import shutil
    import tempfile
    import time
    import lnk as _lk
    import store as _sto
    _tmp = tempfile.mkdtemp(prefix="gongmun_store2_")
    quiet = lambda *_a: None                                  # noqa: E731
    try:
        R = os.path.join(_tmp, "작업")
        os.makedirs(R)
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write(
            "## 2. 사업명\n\n```\n○○사업\n```\n\n## 11. 보관처\n| 보관처 | 대상 | 범위 |\n|---|---|---|\n"
            "| ○○ 증빙 | 멘토 | ○○사업 |\n| ○○ 서식 | 배포처 양식 | ○○사업 |\n\n## 12. 경로 접두\n| 접두 | 작업 루트로 |\n|---|---|\n"
            "| H:\\시험 드라이브\\Downloads | (작업 루트의 부모) |\n바로가기를 새로 만들 때 쓰는 접두: H:\\시험 드라이브\\Downloads\n")
        _bad = []
        B2, B3, B4 = (os.path.join(R, "○○ %d차" % n) for n in (2, 3, 4))
        T = os.path.join(B2, "3. 운영 계획(안)[○○사업 미결재]")
        BOX = os.path.join(B2, "수신자료[주관사]")
        for d in (T, BOX, os.path.join(B4, "1. 계획[○○사업 미결재]")):
            os.makedirs(d)
        S = os.path.join(R, "○○ 증빙")
        os.makedirs(os.path.join(S, "홍길동"))
        io.open(os.path.join(S, "홍길동", "견적서.pdf"), "w").write("견적")
        _lk.write(os.path.join(BOX, "견적서.lnk"), r"H:\시험 드라이브\Downloads\작업\○○ 증빙\홍길동\견적서.pdf")
        # 1. 보관함이 단위로 잡히고, 그 안 파일별 바로가기가 이관표에 든다
        if "○○ 2차/수신자료[주관사]" not in _sto._units(R):
            _bad.append("사업 층 보관함을 단위로 못 잡는다")
        rows = _sto.migrate_plan(R, "증빙")[0]
        want2 = os.path.join(S, "○○ 2차", "수신자료[주관사]", "홍길동", "견적서.pdf")
        want1 = os.path.join(S, "홍길동", "○○ 2차 수신자료[주관사]_견적서.pdf")
        if not rows or os.path.abspath(rows[0]["two"]) != os.path.abspath(want2) or os.path.abspath(rows[0]["one"]) != os.path.abspath(want1):
            _bad.append("보관함 이관표 %r" % [(x["two"], x["one"]) for x in rows])
        if _sto.migrate(R, "증빙", apply=True, out=quiet) != 0 or not (os.path.isfile(want2) and os.path.isfile(want1)):
            _bad.append("보관함 이관 실행")
        if os.path.isfile(os.path.join(BOX, "견적서.lnk")):
            _bad.append("파일별 바로가기가 보관함에 남았다(_to_delete 로 가야 한다)")
        tgt, _i = resolve(os.path.join(BOX, "○○ 증빙.lnk"), R)
        if not tgt or os.path.abspath(tgt) != os.path.abspath(os.path.dirname(os.path.dirname(want2))):
            _bad.append("보관함 바로가기 하나가 ② 보관함 폴더를 안 가리킨다 (%s)" % tgt)
        st = [x for x in _sto.stores(R) if x["kind"] == "증빙"][0]
        ops, clash, odd = _sto.plan_mirror(R, st)
        if ops or clash or odd:
            _bad.append("이관 뒤 보관함 ①·② 가 짝이 안 맞는다 %r" % [ops, clash, odd])
        io.open(os.path.join(os.path.dirname(want2), "영수증.pdf"), "w").write("영수증")
        ops = _sto.plan_mirror(R, st)[0]
        if [os.path.basename(o["dst"]) for o in ops] != ["○○ 2차 수신자료[주관사]_영수증.pdf"]:
            _bad.append("보관함 ② → ① 채움 이름 %r" % [o["dst"] for o in ops])
        # 2. 서식 배포일 — 받은 건 제목 · 0-공간.md 「받은 날」 · 파일 시각(⚠)
        F = os.path.join(R, "○○ 서식")
        A1 = os.path.join(B2, "1. 260302 모집 안내[○○사업 기결재]")
        A2 = os.path.join(B3, "2. 모집 안내[재단 수신]")                # 받은 건 — 서식 ② 의 본래 자리
        A3 = os.path.join(B2, "4. 추가 모집[○○사업 미결재]")
        for a, body in ((A1, "판1"), (A2, "판2"), (A3, "판3")):
            os.makedirs(a, exist_ok=True)
            d = os.path.join(F, os.path.relpath(a, R), "재단")
            os.makedirs(d)
            io.open(os.path.join(d, "참가신청서.hwpx"), "w").write(body)
        os.makedirs(os.path.join(A2, baton.WORK), exist_ok=True)
        io.open(os.path.join(A2, baton.WORK, "0-공간.md"), "w", encoding="utf-8").write("# 공간\n- 받은 날: 2026-09-01\n")
        f3 = os.path.join(F, os.path.relpath(A3, R), "재단", "참가신청서.hwpx")
        t3 = time.mktime((2026, 3, 10, 12, 0, 0, 0, 0, -1))
        os.utime(f3, (t3, t3))
        got = [_sto.form_day(a, parse_label(os.path.basename(a)), os.path.join(F, os.path.relpath(a, R), "재단", "참가신청서.hwpx"))
               for a in (A1, A2, A3)]
        if [g[0] for g in got] != ["260302", "260901", "260310"] or "제목" not in got[0][1] or "0-공간" not in got[1][1] \
                or "⚠" not in got[2][1]:
            _bad.append("서식 배포일 %r" % got)
        fs = [x for x in _sto.stores(R) if x["kind"] == "서식"][0]
        last = _sto.form_latest(R, fs)
        if sorted(last) != ["○○ 2차", "○○ 3차"] or last["○○ 2차"]["day"] != "260310":
            _bad.append("사업마다 최신 판 %r" % {k: v["day"] for k, v in last.items()})
        _sto.mirror(R, "서식", apply=True, out=quiet)
        if sorted(os.listdir(os.path.join(F, "재단"))) != ["260302_참가신청서.hwpx", "260310_참가신청서.hwpx", "260901_참가신청서.hwpx"]:
            _bad.append("서식 ① 배포일 이름 %r" % os.listdir(os.path.join(F, "재단")))
        # 3. form — 같은 사업 ② 최신 → 없으면 ① 최신(⚠)
        pick, _o, why = _sto.find_form(R, "참가 신청서", A2)
        if not pick or io.open(pick["path"]).read() != "판2" or "⚠" in why:
            _bad.append("form 같은 사업 %r" % (pick and pick["path"]))
        pick, _o, why = _sto.find_form(R, "참가신청서", A3)
        if not pick or io.open(pick["path"]).read() != "판3":
            _bad.append("form 같은 사업 최신(배포일 순) %r" % (pick and pick["path"]))
        pick, _o, why = _sto.find_form(R, "참가신청서", os.path.join(B4, "1. 계획[○○사업 미결재]"))
        if not pick or pick["where"] != "①" or not pick["path"].endswith("260901_참가신청서.hwpx") or "⚠" not in why:
            _bad.append("form 다른 사업 → ① 최신 ⚠ %r" % (pick and pick["path"], why))
        # 4. pick 「타기관 양식」 — 서식 대장에 같은 지문
        cp = os.path.join(_tmp, "참가신청서(작성).hwpx")
        shutil.copy(f3, cp)
        other = os.path.join(_tmp, "신청서 다른 것.hwpx")
        io.open(other, "w").write("남의 것 아님")
        rows = [{"form": True, "path": cp}, {"form": True, "path": other}, {"form": False, "path": cp}]
        _mark_foreign_forms(R, rows)
        if not rows[0].get("foreign") or "○○ 서식" not in rows[0]["foreign"] or rows[1].get("foreign") or rows[2].get("foreign"):
            _bad.append("타기관 양식 표시 %r" % [x.get("foreign") for x in rows])
        if cand_line(dict(rows[0], year=2026, no=1))[1] != "타기관 양식":
            _bad.append("순위표 꼬리표")
        (fail if _bad else ok).append("보관처 2.32.1(합성) — %s" % (" · ".join(_bad) if _bad else
                                      "보관함 이관·바로가기 하나·채움 이름 · 배포일 제목/0-공간/파일 시각⚠ · 사업마다 최신 판 · "
                                      "form 같은 사업→①⚠ · 받은 건 단위 · 타기관 양식"))
    except Exception as e:                                   # noqa: BLE001
        import traceback
        fail.append("보관처 2.32.1 합성 시험이 죽는다 — %s: %s · %s" % (type(e).__name__, e,
                                                                 traceback.format_exc().splitlines()[-3].strip()))
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)


def _selftest_roles(ok, fail, warn):
    """가벼운 판정 — 파일을 짓지 않는다."""
    try:
        _bad = []
        kv, e = judge_who("# 원고\n" + _WHO_OK + "## 산출물 매핑\n")
        if e or kv.get("얼마로") != NA:
            _bad.append("여섯 줄 · 「해당 없음」을 값으로 못 읽는다 %r" % e)
        if judge_who("# 원고\n")[0] is not None:
            _bad.append("절이 없는데 있다고 한다")
        if judge_who(_WHO_OK.replace("왜: 상위 계획 3항 집행", "왜: {상위 계획(안)의 어느 항목}"))[1] != ["왜"]:
            _bad.append("자리표 {…} 를 빈 칸으로 못 본다")
        if judge_who(_WHO_OK.replace("누가: 멘토 4명", "누가:"))[1] != ["누가"]:
            _bad.append("빈 줄을 못 잡는다")
        (fail if _bad else ok).append("「읽는 사람」 절 — %s" % (" · ".join(_bad) if _bad else
                                      "여섯 줄 · 「해당 없음」은 값 · 자리표와 빈 줄은 빈 칸"))
        who = judge_who(_WHO_OK)[0]
        A = {k: "있음 (1쪽)" for k in READER_KEYS}
        M = {k: "✅" for k in READER_KEYS}
        _bad = []
        for _row in (
            ("다섯 답·전부 ✅·받음 → 통과", _reader_text(A, M), None, "맞음", False, True, False, True),
            ("7-독자.md 없음 → 막음", None, None, "맡기지 않음", False, True, False, False),
            ("시행일 전 원고는 없어도 ⚠", None, None, "맡기지 않음", False, False, False, True),
            ("독자 답 빔 → 막음", _reader_text({}, M), None, "맞음", False, True, False, False),
            ("받음 기록 없음 → 막음", _reader_text(A, M), None, "안 받음", False, True, False, False),
            ("받음 없어도 새 세션 답을 옮겼으면 ⚠", _reader_text(A, M), None, "안 받음", True, True, False, True),
            ("지시문이 바뀌어 넘어감 → 막음", _reader_text(A, M), None, "다름", False, True, False, False),
            ("미판정 칸 → 막음", _reader_text(A, dict(M, 왜="")), None, "맞음", False, True, False, False),
            ("찾지 못함인데 ✅ → 막음", _reader_text(dict(A, 왜="찾지 못함"), M), None, "맞음", False, True, False, False),
            ("앞에 말이 붙은 찾지 못함인데 ✅ → 막음", _reader_text(dict(A, 왜="목적 문장은 찾지 못함"), M), None, "맞음", False, True, False, False),
            ("해당 없음 ↔ 찾지 못함 ✅ → 통과", _reader_text(dict(A, 얼마로="찾지 못함"), M), None, "맞음", False, True, False, True),
            ("❌ 남음 → 막음", _reader_text(A, dict(M, 왜="❌")), None, "맞음", False, True, False, False),
            ("❌ 남음 + 사용자 예외 ⓧ → ⚠", _reader_text(A, dict(M, 왜="❌")), None, "맞음", False, True, True, True),
            ("독자가 본 뒤 산출물이 바뀜 → 막음", _reader_text(A, M), ([], ["공문 a.hwpx"]), "맞음", False, True, False, False),
            ("시행일 전이어도 독자 답이 있는데 산출물 바뀜 → 막음", _reader_text(A, M), ([], ["공문 a.hwpx"]), "맞음", False, False, False, False),
            ("찾은 자리 + 곁말 「찾지 못함」 ✅ → 통과", _reader_text(dict(A, 왜="있음 (1쪽) — 세부 근거는 찾지 못함"), M), None, "맞음", False, True, False, True),
            ("본말 「찾지 못함」 + 근거 쪽 ✅ → 막음", _reader_text(dict(A, 왜="찾지 못함 — 일정만 적혀 있음 (근거 공문 1쪽)"), M), None, "맞음", False, True, False, False),
            ("시행일 전이어도 독자 답이 있으면 미판정 → 막음", _reader_text(A, dict(M, 왜="")), None, "맞음", False, False, False, False),
            ("시행일 전이어도 독자 답이 있으면 ❌ 남음 → 막음", _reader_text(A, dict(M, 왜="❌")), None, "맞음", False, False, False, False),
            ("시행일 전 · 독자 답이 있어도 ❌ + 예외 ⓧ → ⚠", _reader_text(A, dict(M, 왜="❌")), None, "맞음", False, False, True, True),
            ("「읽는 사람」 절 없는 옛 과업 — 대조 표 원고 답안 「해당 없음」 + 찾지 못함 ✅ → 통과",
             _reader_text(dict(A, 얼마로="찾지 못함"), M).replace("| 얼마로 | x |", "| 얼마로 | 해당 없음 |"), None, "맞음", False, False, False, True, "없음"),
            ("「읽는 사람」 절 없는 옛 과업 — 대조 표 원고 답안이 있는데 찾지 못함 ✅ → 막음",
             _reader_text(dict(A, 얼마로="찾지 못함"), M), None, "맞음", False, False, False, False, "없음"),
        ):
            why, t_, cov, ack, ans_, st, al, want = _row[:8]
            b_, _w = judge_7_독자(t_, None if len(_row) > 8 else who, cov, ack, ans_, strict=st, allow_x=al)
            if (not b_) != want:
                _bad.append(why)
        (fail if _bad else ok).append("게이트 ⑦ 독자 — %s" % (" · ".join(_bad) if _bad else
                                      "받음·옮김·미판정·「찾지 못함」인데 ✅(앞말 붙음 · 본말+근거 쪽은 막음 · 곁말은 통과)·❌ 남음·예외 ⓧ·산출물 바뀜 · 독자 답 있으면 시행일 전도 엄격 · 「읽는 사람」 없는 옛 과업은 대조 표 원고 답안 22가지"))
        _kv = reader_kv("## 독자 답\n무엇을: 가\n멈칫: 1) 표 머리\n2) 괄호\n- 셋째\n\n## 대조\n")
        if _kv.get("멈칫") != "1) 표 머리\n2) 괄호\n- 셋째" or reader_kv(set_reader_answers("## 대조\n", _kv)).get("멈칫") != _kv["멈칫"]:
            fail.append("독자 답 여러 줄(멈칫 둘) — 첫 줄만 옮긴다 %r" % _kv.get("멈칫"))
        else:
            ok.append("독자 답 여러 줄 — 멈칫 두세 줄을 답 파일 → 7-독자.md 로 다 옮긴다")
        _miss = [d for sec in SECTIONS for d in sec.get("main", []) + sec.get("editor", []) + sec["docs"]
                 if not os.path.isfile(doc_path(d))] + [d for d in READER_DOCS if not os.path.isfile(doc_path(d))]
        if skill_dir() and _miss:
            fail.append("역할별 문서가 없다 — %s" % sorted(set(_miss)))
        elif skill_dir():
            ok.append("역할별 문서 — 메인·편집·독자가 짚는 문서가 전부 실재한다")
        if fill("{{과업}}·{{회차}}·{{없음}}", {"과업": "가", "회차": "2"}) != "가·2·{{없음}}":
            fail.append("지시문 틀 채우기가 어긋난다")
        else:
            ok.append("지시문 틀 채우기 — 못 채운 자리는 눈에 띄게 남긴다")
    except Exception as _e:                        # noqa: BLE001
        fail.append("역할 셋 판정 시험이 죽었다 (%s: %s)" % (type(_e).__name__, str(_e)[:80]))


def _selftest_roles_full(ok, fail, warn):
    """합성 과업으로 dispatch → ack → 독자 답 → 대조 → 게이트 ⑦ · 영수증 둘 (`selftest --full`)."""
    import contextlib
    import shutil
    import tempfile
    import proof
    _tmp = tempfile.mkdtemp(prefix="gongmun_roles_")
    _since_old = GATE_SINCE["2.30"]
    GATE_SINCE["2.30"] = "2000-01-01"               # 합성 과업은 오늘 지었다 — 막는 판정까지 보려고 시행일을 앞당긴다
    try:
        R = _tmp
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write("## 2. 사업명\n\n```\n○○사업\n```\n")
        T = os.path.join(R, "○○ 2차", "3. 운영 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(T, baton.WORK))
        sk = os.path.join(SKELETON, "gongmun", "plan-internal.hwpx")
        shutil.copy(sk, os.path.join(T, "공문 운영 계획(안).hwpx"))
        baton.write(T, "1-원고.md", "# 원고\n" + _WHO_OK + "## 산출물 매핑\n| 절 | 산출물 |\n|---|---|\n| A | 공문 운영 계획(안).hwpx |\n")
        import cli as _cli
        q = os.path.basename(T)
        buf = io.StringIO()
        _bad = []
        with contextlib.redirect_stdout(buf):
            rc1 = _cli.cmd_dispatch(R, [q, "editor"])
            rc2 = _cli.cmd_ack(R, [q, "editor"])
        if rc1 or rc2 or proof.ack_state(T, "editor")[0] != "맞음":
            _bad.append("편집 dispatch→ack 가 「맞음」이 아니다")
        if "fork 아님" not in buf.getvalue() or "ack" not in buf.getvalue():
            _bad.append("넘길 한 줄·fork 금지가 안 찍힌다")
        with contextlib.redirect_stdout(io.StringIO()):
            _cli.cmd_dispatch(R, [q, "editor"])
        dp = os.path.join(T, proof.last(T, "dispatch", "editor")["file"])
        io.open(dp, "a", encoding="utf-8").write("\n덧붙인 지시\n")
        with contextlib.redirect_stdout(io.StringIO()):
            rc3 = _cli.cmd_ack(R, [q, "editor"])
        if not rc3 or proof.ack_state(T, "editor")[0] != "다름":
            _bad.append("고쳐 넘긴 지시문을 ack 가 못 잡는다")
        if gate_4_편집(T)[0] or not any("바뀌어 넘어갔다" in x for x in gate_4_편집(T)[1]):
            _bad.append("게이트 ④ 가 고쳐 넘긴 지시를 안 막는다")
        # 독자 — 쪽 이미지가 없으니 문서 글로 · 답은 답 파일에 (2.30.2)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc4 = _cli.cmd_dispatch(R, [q, "reader"])
        rp = os.path.join(T, baton.WORK, READER)
        rd = proof.last(T, "dispatch", "reader")
        rtxt = io.open(os.path.join(T, rd["file"]), encoding="utf-8").read() if rd else ""
        if rc4 or not os.path.isfile(rp):
            _bad.append("dispatch reader 가 7-독자.md 틀을 안 만든다")
        if "1-원고.md" in rtxt:
            _bad.append("독자 지시문에 원고 경로가 들어갔다")
        if "문서 글" not in rtxt:
            _bad.append("쪽 이미지가 없을 때 문서 글로 내려가지 않는다")
        _tx = os.path.join(T, baton.WORK, "_지시", "reader-%d-글-1.txt" % rd["n"]) if rd else ""
        _txt_ = io.open(_tx, encoding="utf-8").read() if _tx and os.path.isfile(_tx) else ""
        if "못 옮겼다" in _txt_ or "○○○" not in _txt_ or "| " not in _txt_:
            _bad.append("문서 글에 본문·표 칸 글자가 없다 (%d자)" % len(_txt_))
        _ap = reader_answer_path(T, rd["n"]) if rd else ""
        if rp in rtxt or not (_ap and os.path.isfile(_ap) and os.path.basename(_ap) in rtxt):
            _bad.append("독자 지시문이 답 파일 대신 7-독자.md 를 가리킨다")
        t0 = io.open(rp, encoding="utf-8").read()
        if "| 왜 | 상위 계획 3항 집행 |" not in t0:
            _bad.append("「대조」 표에 원고 답안이 안 옮겨졌다")
        io.open(rp, "w", encoding="utf-8").write(set_reader_answers(t0, {k: "미리 쓴 답" for k in READER_KEYS}))
        with contextlib.redirect_stdout(io.StringIO()):
            _cli.cmd_ack(R, [q, "reader"])
        if any(reader_kv(io.open(rp, encoding="utf-8").read()).get(k) for k in READER_KEYS):
            _bad.append("ack 가 받기 전에 적힌 답을 지우지 않는다")
        io.open(_ap, "w", encoding="utf-8").write(set_reader_answers(
            reader_answer_skeleton(rd["n"]), {"무엇을": "멘토링 운영 (1쪽)", "왜": "상위 계획 집행 (1쪽)",
                                              "언제": "12. 1.~12. 5. (1쪽)", "얼마로": "찾지 못함", "누가": "멘토 4명 (1쪽)"}))
        if "3항 집행" in io.open(_ap, encoding="utf-8").read():
            _bad.append("독자 답 파일에 원고 답안이 있다")
        if not sync_reader_answers(T) or "멘토 4명" not in io.open(rp, encoding="utf-8").read():
            _bad.append("독자 답 파일이 7-독자.md 로 안 옮겨진다")
        t1 = io.open(rp, encoding="utf-8").read()
        t1 = re.sub(r"^\| (무엇을|왜|언제|얼마로|누가) \| ([^|]*) \|  \|", lambda m: "| %s | %s | ✅ |" % (m.group(1), m.group(2)),
                    t1, flags=re.M)
        io.open(rp, "w", encoding="utf-8").write(t1)
        ok7, b7, _w7 = gate_7_독자(T)
        if not ok7:
            _bad.append("게이트 ⑦ 가 맞는 독자 확인을 막는다 %r" % b7[:2])
        shutil.copy(os.path.join(SKELETON, "attach", "plan-chapters.hwpx"), os.path.join(T, "공문 운영 계획(안).hwpx"))
        if gate_7_독자(T)[0]:
            _bad.append("독자가 본 뒤 산출물이 바뀌었는데 ⑦ 이 통과시킨다")
        # 영수증 둘
        r_form = proof.receipt(T, False, 2, form_only=True)
        r_ok = proof.receipt(T, True)
        if "서식 통과" not in r_form or "— 통과 ·" not in r_ok:
            _bad.append("영수증 둘의 문구 %r / %r" % (r_form[:30], r_ok[:30]))
        (fail if _bad else ok).append("역할 셋(합성 과업) — %s" % (" · ".join(_bad) if _bad else
                                      "dispatch→ack · 고쳐 넘긴 지시 막음 · 독자 틀·원고 답안 옮김 · 받기 전 답 지움 · "
                                      "문서 글(본문·표 칸) · 답 파일 → 7-독자.md · ⑦ 통과·산출물 바뀌면 막음 · 영수증 둘"))
    except Exception as _e:                        # noqa: BLE001
        fail.append("역할 셋 합성 시험이 죽었다 (%s: %s)" % (type(_e).__name__, str(_e)[:120]))
    finally:
        GATE_SINCE["2.30"] = _since_old
        shutil.rmtree(_tmp, ignore_errors=True)


# ── 기준본 찾기 자기 테스트 (도면 9 §5-9 · 2.29) ─────────────────────────────
def _selftest_basis(ok, fail, warn, root):
    """가벼운 판정 — 파일을 짓지 않는다. 모든 명령 앞에서 돈다."""
    try:
        _bad = []
        for name, want in (("○○사업 2차 1라운드", "2차"), ("○○사업 1차 3라운드", "1차"),
                           ("○○사업 전담인력 인건비", CHASU_COMMON), ("△△ 2026 협력 행사", "2026"),
                           ("△△ 지원 프로그램", CHASU_COMMON), ("□□ 패키지", CHASU_COMMON),
                           ("○○사업 1·2회차 멘토링", CHASU_COMMON), ("○○사업 2라운드", CHASU_COMMON)):
            got = chasu_of(name)
            if got != want:
                _bad.append("%s → %s (기대 %s)" % (name, got, want))
        if chasu_of("△△ 2026 2차 행사", "△△사업", [("△△사업", r"(20\d\d)")]) != "2026":
            _bad.append("`_설정.md` §13 패턴이 기본 패턴을 이기지 못한다")
        if biz_label("○○·△△사업") != "○○" or biz_label("○○사업") != "○○사업":
            _bad.append("복합 라벨은 앞 낱말이어야 한다 (Q6)")
        (fail if _bad else ok).append("차수·라벨 — %s" % (" · ".join(_bad) if _bad else
                                     "「N차」·연도·공통 · 회차·라운드는 차수가 아니다 · §13 우선 · 복합 라벨은 앞 낱말"))
        _bad = []
        _TYPE_CASES = (("16회차 운영 계획(안)", {"계획"}), ("1라운드 변경 운영계획(안)", {"계획", "변경"}),
                            ("14회차 운영 결과보고", {"결과보고"}), ("행사 참가 협조 요청", {"협조 요청"}),
                            ("멘토링 수당 지급", {"지급"}), ("전담인력 인건비 지급(10월)", {"지급"}),
                            ("활동비 집행 사전 승인(홍길동)", {"사전 승인"}),
                            ("사전 불승인 통보", {"사전 승인"}), ("서류 제출 요청", {"제출"}),
                            ("행사 영상 제작 용역 계약", {"계약"}), ("전담인력 채용 계획(안)", {"계획", "채용"}),
                            ("안내문 발송", {OTHER_TYPE}),
                            # 2.30.2 — 실측 제목 오판 (2.30.1 시험)
                            ("재협약 사업계획서 직인 날인 및 제출 요청", {"제출"}), ("계약직원 인건비 지급(10월)", {"지급"}),
                            ("사전 집행계획 승인(홍길동)", {"사전 승인"}), ("○○ 운영(안)", {"계획"}),
                            ("평가위원회 개최", {"계획"}), ("평가위원회 개최 결과보고", {"결과보고"}),
                            ("보험료 납부", {"지급"}),
                            # 2.32.2 — 2.32.1 시험
                            ("2차(2기) 협약 진행 요청", {"계약"}), ("○○ 사전 집행계획 변경 승인 안내", {"사전 승인", "변경"}),
                            ("집행계획 변경 승인(홍길동)", {"사전 승인", "변경"}))
        for title, want in _TYPE_CASES:
            got = doc_types(title)
            if got != want:
                _bad.append("%s → %s" % (title, sorted(got)))
        for bz, lb_, ch_, want in (("○○ 2차 1라운드", "○○사업", "2차", "라운드"), ("○○ 2차 3라운드", "○○사업", "2차", "라운드"),
                                    ("○○ 2차 ◇◇ 캠프", "○○사업", "2차", "◇◇캠프"), ("○○ 2차", "○○사업", "2차", ""),
                                    ("○○ 공통", "○○사업", CHASU_COMMON, "공통")):
            if branch_of(bz, lb_, ch_) != want:
                _bad.append("사업 폴더 갈래 %s → %r (기대 %r)" % (bz, branch_of(bz, lb_, ch_), want))
        for x, y, same in (("16회차 운영 계획(안)", "15회차 운영 계획(안)", True),
                           ("활동비 집행 사전 승인(홍길동)", "활동비 집행 사전 승인(김철수)", True),
                           ("1·2회차 ◇◇멘토링 운영 계획(안)", "3·4회차 ◇◇멘토링 운영 계획(안)", True),
                           ("운영 계획(안)", "운영 계획(변경)", False),
                           ("운영 계획(안)", "운영 결과보고", False)):
            if (series_key(x) == series_key(y)) != same:
                _bad.append("계열 %s ~ %s" % (x, y))
        (fail if _bad else ok).append("유형·계열 — %s" % (" · ".join(_bad) if _bad else
                                      "낱말 표 %d제목(실측 오판 7 포함) · 회차 번호와 괄호 속 이름을 지운 계열 5쌍" % len(_TYPE_CASES)))
        import registry as _rg
        _bad = [v for v, want in (("2026. 11. 19.", 2026), ("2027-01-06", 2027), ("46345.0", 2026), ("", None))
                if _rg.year_of(v) != want]
        _bad += [v for v, want in (("46345.0", "2026. 11. 19."), ("2026-10-02 14:30", "2026. 10. 2."))
                 if _rg.day_of(v) != want]
        if _rg.NUM.search("○○과-40") is None:
            _bad.append("한두 자리 문서번호를 못 읽는다")
        # 파일명 번호 꼬리 — approve·approvals·doc_nums 가 같이 쓴다 (1월 문서는 한두 자리)
        for f_, want in (("공문 계획(안) 40.hwpx", 40), ("공문 계획(안) 3147.hwpx", 3147), ("공문 계획(안).hwpx", None),
                         ("공문 계획(안) 7.PDF", 7), ("공문 안내(○○부서장 발송본, ○○실-3211).hwp", 3211),
                         ("공문 운영 계획(1-2).hwpx", None)):
            if docno_of(f_) != want:
                _bad.append("파일명 번호 %s" % f_)
        try:
            import cite as _ct
            for t_, want in (("나. ○○과-40(2027. 1. 6.) 운영 계획(안)", "○○과-40"),
                             ("나. ○○과-1462(2026. 4. 7.) 변경 운영계획(안)", "○○과-1462"),
                             ("별지 서식-1 참고", None), ("붙임-2 명단", None)):
                m_ = _ct.DOCNO.search(t_)
                if (m_.group(1) if m_ else None) != want:
                    _bad.append("인용 번호 %r" % t_)
        except ImportError:
            pass
        (fail if _bad else ok).append("결재 연도·번호 — %s" % ("어긋남 %r" % _bad if _bad else
                                      "「2026. 11. 19.」·「2027-01-06」·엑셀 일련값 · 한두 자리 번호(1월 문서) — 목록·파일명·「1. 관련」 인용"))
        # 게이트 ② — 「기준」 표 판정 (파일 없이)
        _c = parse_candidates("<!-- pick · 2026-11-19 10:00 · x · 1-원고.md rev 2 -->\n"
                              "지문 aaaaaaaaaaaaaaaa 1 가/20. 계획[○○사업 기결재]/공문 계획 40.hwpx\n"
                              "지문 bbbbbbbbbbbbbbbb 2 가/12. 계획[○○사업 기결재]/공문 다른 계획 3100.hwpx\n")
        _T = ("## 기준\n| 산출물 | 기준본 | 연도·번호 | 순위 | 복제원 | 사유 |\n|---|---|---|:---:|---|---|\n"
              "| 공문 새 계획 | 가/20. …/공문 계획 40.hwpx | 2027·40 | 1 | = 기준본 | |\n")
        _B = [("공문 새 계획.hwpx", "공문 계획 40.hwpx", "aaaaaaaaaaaaaaaa")]
        _bad = []
        for why, t_, c_, rv, b_, st, al, want in (
            ("1순위 · 같은 지문 통과", _T, _c, 2, _B, True, False, True),
            ("2-후보.txt 없음 막음", _T, None, 2, _B, True, False, False),
            ("「기준」 절 없음 막음", "## 판단\n", _c, 2, _B, True, False, False),
            ("표 행 0 막음", "## 기준\n글만\n", _c, 2, _B, True, False, False),
            ("2순위 사유 비면 막음", _T.replace("가/20. …/공문 계획 40.hwpx", "가/12. …/공문 다른 계획 3100.hwpx"), _c, 2,
             [("공문 새 계획.hwpx", "x.hwpx", "bbbbbbbbbbbbbbbb")], True, False, False),
            ("2순위 사유 칸에 쓰면 통과", _T.replace("가/20. …/공문 계획 40.hwpx", "가/12. …/공문 다른 계획 3100.hwpx").replace("| = 기준본 | |", "| = 기준본 | 장 구성이 같다 |"),
             _c, 2, [("공문 새 계획.hwpx", "x.hwpx", "bbbbbbbbbbbbbbbb")], True, False, True),
            ("다른 칸에만 「사유:」 있으면 막음", _T.replace("가/20. …/공문 계획 40.hwpx", "가/12. …/공문 다른 계획 3100.hwpx") + "\n사유: 아무 데나\n",
             _c, 2, [("공문 새 계획.hwpx", "x.hwpx", "bbbbbbbbbbbbbbbb")], True, False, False),
            ("후보 밖 막음", _T.replace("계획 40.hwpx", "밖 99.hwpx"), _c, 2, [], True, False, False),
            ("후보 밖 + 사용자 예외 ⓡ 는 ⚠", _T.replace("계획 40.hwpx", "밖 99.hwpx"), _c, 2, [], True, True, True),
            ("= 기준본인데 지문 다르면 막음", _T, _c, 2, [("공문 새 계획.hwpx", "y.hwpx", "dddddddddddddddd")], True, False, False),
            ("_구/ 사본 + 사유 통과(반려 수정)", _T.replace("| = 기준본 | |", "| `_작업/_구/상신본.hwpx` | 반려 수정 — 상신본에서 |"),
             _c, 2, [("공문 새 계획.hwpx", "상신본.hwpx", "dddddddddddddddd")], True, False, True),
            ("_구/ 사본 지문 다른데 사유 없으면 막음", _T.replace("| = 기준본 | |", "| `_작업/_구/상신본.hwpx` | |"),
             _c, 2, [("공문 새 계획.hwpx", "상신본.hwpx", "dddddddddddddddd")], True, False, False),
            ("BUILDS 산출물 행이 없으면 막음", _T, _c, 2, [("공문 딴 산출물.hwpx", "z.hwpx", "aaaaaaaaaaaaaaaa")], True, False, False),
            ("시행일 전 배턴은 ⚠ 로만", "## 판단\n", None, 2, [], False, False, True),
        ):
            b2, _w = judge_2_기준(t_, c_, rv, b_, strict=st, allow_out=al)
            if (not b2) != want:
                _bad.append(why)
        for cell, rel_, want in (("붙임 …hwpx", "붙임문서/평가 계획(안).hwpx", True), ("붙임문서/…hwpx", "붙임문서/평가 계획(안).hwpx", True),
                                 ("붙임 1. 평가 계획(안).hwpx", "붙임문서/평가 계획(안).hwpx", True),
                                 ("공문 …hwpx", "공문 평가 계획(안).hwpx", True), ("공문 …hwpx", "붙임문서/평가 계획(안).hwpx", False),
                                 ("붙임 …hwpx", "공문 평가 계획(안).hwpx", False), ("붙임 심사표.hwpx", "붙임문서/평가 계획(안).hwpx", False)):
            if _out_row_hit(cell, rel_) != want:
                _bad.append("「기준」 산출물 칸 %r ↔ %s" % (cell, rel_))
        _G, _A = "공문 평가 계획(안).hwpx", "붙임문서/평가 계획(안).hwpx"
        _rA, _rG = {"산출물": "평가 계획(안).hwpx"}, {"산출물": "공문 평가 계획(안).hwpx"}
        for _rows in ([_rA, _rG], [_rG, _rA]):
            _m = match_out_rows(_rows, [_G, _A])
            if _m[_G][0] is not _rG or _m[_A][0] is not _rA:
                _bad.append("「기준」 행 순서를 바꾸면 짝이 바뀐다")
        _m = match_out_rows([_rA], [_G, _A])
        if _m[_G][0] is not None or _m[_G][1] != _A or _m[_A][0] is not _rA:
            _bad.append("공문 행을 지우면 「행이 없다」 대신 붙임 행을 집는다")
        _r2 = {"산출물": "붙임 …hwpx"}
        _m = match_out_rows([_r2], ["붙임문서/가.hwpx", "붙임문서/나.hwpx"])
        if _m["붙임문서/가.hwpx"][0] is not _r2 or _m["붙임문서/나.hwpx"][0] is not _r2:
            _bad.append("「붙임 …」 한 행이 붙임 둘을 함께 못 맡는다")
        _w = judge_2_기준(_T, _c, 3, _B)[1]
        if not any("원고 rev" in x for x in _w):
            _bad.append("원고를 고친 뒤 다시 안 고른 것을 알리지 않는다")
        (fail if _bad else ok).append("게이트 ② 「기준」 — %s" % (" · ".join(_bad) if _bad else
                                      "칸별 사유 · 후보 밖 · 복제원 지문 · 반려 수정 · 옛 배턴 ⚠ 14가지 · 행 순서와 상관없는 짝"))
        if "6-readability.md" not in [d for sec in SECTIONS for d in sec["docs"]]:
            fail.append("구간 어디에도 6-readability 가 없다 — 안내받지 못한다")
        else:
            ok.append("구간 「제작」이 6-readability 를 짚는다")
        if root and os.path.isdir(root):
            _err = settings(root).get("차수_오류")
            if _err:
                warn.append("`_설정.md` §13 차수 패턴이 정규식이 아니다 — %s (기본 패턴으로 판정한다)" % " · ".join(_err))
    except Exception as _e:                        # noqa: BLE001
        fail.append("기준본 판정 시험이 죽었다 (%s: %s)" % (type(_e).__name__, str(_e)[:80]))


def _selftest_basis_full(ok, fail, warn):
    """합성 작업 루트를 지어 순위·연도·게이트·되돌리기 보고를 끝까지 본다 (`selftest --full`)."""
    import shutil
    import tempfile
    import zipfile
    _tmp = tempfile.mkdtemp(prefix="gongmun_basis_")
    try:
        def _hw(p, approved=False):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            s_ = '<hp:p a="1"/><hp:tbl x="1"/>' + ("<hp:t>생산등록번호</hp:t><hp:t>2026. 3. 4.</hp:t>" if approved else "")
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("Contents/section0.xml", s_)
                z.writestr("Contents/header.xml", "<x/>")
        R = _tmp
        io.open(os.path.join(R, "_설정.md"), "w", encoding="utf-8").write("## 2. 사업명\n\n```\n○○사업 · △△사업\n```\n")
        B2, B1, BC, S6 = (os.path.join(R, x) for x in ("○○ 2차 1라운드", "○○ 1차 3라운드", "○○ 전담인력", "△△ 2026 행사"))
        T = os.path.join(B2, "25. 1·2회차 멘토링 운영 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(T, baton.WORK))
        _hw(os.path.join(B2, "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]", "공문 3·4회차 멘토링 운영 계획(안) 40.hwpx"))
        _hw(os.path.join(B2, "21. 5·6회차 멘토링 운영 계획(안)[○○사업 기결재]", "공문 5·6회차 멘토링 운영 계획(안) 3050.hwpx"))
        _hw(os.path.join(B2, "12. □□멘토링 운영 계획(안)[○○사업 기결재]", "공문 □□멘토링 운영 계획(안) 3100.hwpx"), approved=True)
        _hw(os.path.join(B1, "5. 1·2회차 멘토링 운영 계획(안)[○○사업 기결재]", "공문 1·2회차 멘토링 운영 계획(안) 1500.hwpx"))
        _hw(os.path.join(BC, "3. 전담인력 채용 계획(안)[○○사업 기결재]", "공문 전담인력 채용 계획(안) 700.hwpx"))
        _hw(os.path.join(S6, "2. 행사 운영 계획(안)[△△사업 기결재]", "공문 행사 운영 계획(안) 2000.hwpx"))
        _hw(os.path.join(B2, "공문 레퍼런스", "옛 표본.hwpx"))
        P = os.path.join(B2, "3. 1라운드 운영 계획(안)[○○사업 기결재]")
        _hw(os.path.join(P, "공문 1라운드 운영 계획(안) 1200.hwpx"))
        Tc = os.path.join(P, "3-1. 1라운드 변경 운영 계획(안)[○○사업 미결재]")
        os.makedirs(os.path.join(Tc, baton.WORK))
        reg = [{"번호": 40, "제목": "2027년 ○○사업 3·4회차 멘토링 운영 계획(안)", "연도": 2027},
               {"번호": 3050, "제목": "2026년 ○○사업 5·6회차 멘토링 운영 계획(안)", "연도": 2026},
               {"번호": 3100, "제목": "2026년 ○○사업 □□멘토링 운영 계획(안)", "연도": 2026},
               {"번호": 1200, "제목": "2026년 ○○사업 1라운드 운영 계획(안)", "연도": 2026},
               {"번호": 1200, "제목": "2025년 ○○사업 다른 계획(안)", "연도": 2025}]
        c = candidates(T, R, reg_rows=reg, reg_src="합성")
        got = [(x["rank"], x["no"], x["year"]) for x in c["rows"] if x["kind"] == "공문"]
        want = [(1, 40, 2027), (1, 3050, 2026), (2, 3100, 2026), (2, 1200, 2026), (3, 700, None), (4, 1500, None), (5, 2000, None)]
        _bad = []
        if got != want:
            _bad.append("순위·정렬 %r" % got)
        if any("레퍼런스" in x["rel"] for x in c["rows"]):
            _bad.append("레퍼런스 폴더를 훑었다")
        c2 = candidates(Tc, R, reg_rows=reg, reg_src="합성")
        if not c2["rows"] or c2["rows"][0]["rank"] != 0 or c2["rows"][0]["no"] != 1200:
            _bad.append("하위 결재의 상위 결재가 0순위가 아니다 %r" % [(x["rank"], x["no"]) for x in c2["rows"][:2]])
        c3 = candidates(T, R, reg_rows=[], reg_src=None, year_zip=30)
        if [x["no"] for x in c3["rows"] if x["rank"] == 1] != [3050, 40]:
            _bad.append("결재 목록이 없을 때 파일명 번호 순이 아니다")
        # 2-후보.txt 왕복 + 게이트 ② 끝까지
        baton.write(T, "1-원고.md", "# 원고\n")
        p = write_candidates(T, R, c)
        pc = parse_candidates(io.open(p, encoding="utf-8").read())
        if not pc or pc["rev"] != 1 or len(pc["items"]) != sum(1 for x in c["rows"] if x["listed"]):
            _bad.append("2-후보.txt 왕복 %r" % (pc and (pc["rev"], len(pc["items"]))))
        baton.write(T, "2-판단.md", "## 기준\n| 산출물 | 기준본 | 연도·번호 | 순위 | 복제원 | 사유 |\n|---|---|---|:---:|---|---|\n"
                                    "| 공문 … | ○○ 2차 1라운드/20. …/공문 3·4회차 멘토링 운영 계획(안) 40.hwpx | 2027·40 | 1 | = 기준본 | |\n"
                                    "p1 · 자동번호 없음\n")
        ok2, b2, _w2 = gate_2_판단(T)
        if not ok2:
            _bad.append("게이트 ② 가 맞는 「기준」 표를 막는다 %r" % b2)
        # 되돌리기 보고 — 「읽어라」와 되돌린 뒤의 배턴 목록 (도면 9 §5-6)
        import contextlib
        import cli as _cli
        baton.write(T, "0-공간.md", "# 0\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            _cli.cmd_baton(R, [os.path.basename(T), "revert", "2-판단.md", "시험"])
        txt = buf.getvalue()
        if "읽어라" not in txt or "2-clone.md" not in txt:
            _bad.append("revert 뒤 「읽어라」·2-clone 경로가 안 찍힌다")
        (fail if _bad else ok).append("기준본 순위(합성 작업 루트) — %s" % (" · ".join(_bad) if _bad else
                                      "1~5순위 · 상위 결재 0순위 · (연도, 번호) · 목록 없을 때 · 2-후보 왕복 · 게이트 ② · revert 보고"))
    except Exception as _e:                        # noqa: BLE001
        fail.append("기준본 합성 시험이 죽었다 (%s: %s)" % (type(_e).__name__, str(_e)[:120]))
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)
