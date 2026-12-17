# -*- coding: utf-8 -*-
"""스킬 빌드 — 소스 한 벌을 `.skill` 한 개로 묶는다.

    python3 "${SKILL_DIR}/scripts/cli.py" skills            # 소스 ↔ 배포본 대조
    python3 "${SKILL_DIR}/scripts/cli.py" skills --apply    # 다시 묶는다

    소스   `<세트>/gongmun/`            SKILL.md · references/ · scripts/ · assets/
    배포본 `<세트>/_배포/gongmun.skill` (zip · 안에서 최상위는 `gongmun/`)
           `<세트>/_배포/gongmun.zip`   같은 파일의 쌍둥이 — ChatGPT 데스크톱·Codex 용
                                        (`zip_twin` 참고 · 빌드할 때 같이 맞춘다)
    설치본 이 PC 의 호스트 사본 — Claude `.claude` · 공용 `.agents` · Codex `.codex` · Aside `.aside`
           대조는 배포본과 한다 · 묶을 때 **이미 깔린 사본만** 맞춘다 (`installs` 참고 · 2026-09-27)

★ 계정에 저장된 스킬은 코드가 못 만진다 — 새로 묶은 `.skill` 을 대화에 올려
  「Save skill」 을 다시 눌러야 계정 판이 바뀐다. 같은 이름이면 덮어쓴다.

★ 이 파일의 옛 일 — 스킬 12종을 세 자리(plugin·`.claude`·`.skill`)에 맞춰 두는 것이었다.
  260817 에 그 세 벌이 실제로 갈렸다(③ 이 37,260 B 구판 vs 배포 25,696 B). **판을 하나로 줄여
  그 일 자체를 없앴다** — 이제 소스 한 벌과 배포본 한 벌뿐이고, 이 파일은 둘의 어긋남만 본다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import hashlib
import io
import json
import os
import shutil
import re
import zipfile

MAIN = "gongmun"          # 본체 — 엄격 검사를 받는다
# ★ jar 2.5 MB 는 **기본으로 넣는다** — 배포판은 「파일 하나 올리고 Save」여야 한다.
#   260819 에 한 번 뺐다가 되돌렸다. 뺀 이유가 「코드는 자주 고치고 jar 는 안 바뀐다」였는데,
#   그 비용은 **배포하는 한 사람이 한동안** 물고 설치 비용은 **받는 사람 전부가 영원히** 문다.
#   개발 중 가볍게 돌리고 싶으면 `skills --apply --slim` — 그때도 우리 작업 폴더의
#   `_gongmun/hwp2hwpx/` 가 네 번째 탐색 자리로 남아 있어 변환은 그대로 된다.
# 묶지 않는 것 — 캐시·숨김·빌드 도구. `scrub.py` 는 금지어 목록이 그대로 들어 있어 **배포하지 않는다**.
#   `SIGNATURE.json` 은 2.30.1 에 서명을 걷어낸 뒤의 옛 찌꺼기다 — 지우지 못한 자리에 남아도 묶이지 않게.
SKIP_DIR = {"__pycache__", ".git"}
SLIM_DIR = {"hwp2hwpx"}
SKIP_FILE = {"_descs.json", ".write_test", ".DS_Store", "Thumbs.db", "desktop.ini",
             "scrub.py", "SIGNATURE.json"}
SKIP_EXT = (".pyc", ".pyo", ".swp", ".skill")
MAX_FILES = 200          # claude.ai 스킬 상한
MAX_BYTES = 8 * 1024 * 1024


def names(set_dir):
    """세트 폴더 안에서 스킬 소스를 찾는다 — `SKILL.md` 를 이고 있는 폴더가 곧 스킬이다.

    ★ 목록을 코드에 박지 않는다. `gongmun-readability` 같은 선택 부품이 늘어도 그대로 잡힌다.
    """
    got = []
    for n in sorted(os.listdir(set_dir)):
        if n.startswith((".", "_")):
            continue
        if os.path.isfile(os.path.join(set_dir, n, "SKILL.md")):
            got.append(n)
    return got


def src_dir(set_dir, name=MAIN):
    return os.path.join(set_dir, name)


def out_path(set_dir, name=MAIN):
    return os.path.join(set_dir, "_배포", name + ".skill")


def zip_twin(zp):
    """`.skill` 과 **바이트까지 같은** `.zip` — ChatGPT 데스크톱·Codex 는 `.zip` 을 받는다.

    ★★ 2026-09-19 신설. `_배포/설치.md` 는 「둘은 **같은 파일**입니다」라고 안내하는데
      `.zip` 은 손으로 만들던 것이라 빌드할 때마다 조용히 뒤처졌다 —
      실측: `.skill` 이 2.19.0 일 때 `.zip` 은 **2.13.0**(43파일 중 20개가 소스와 달랐다).
      안내가 거짓이 되면 받는 사람이 **여섯 판 구판**을 설치한다.
      `.skill` 도 zip 이라 확장자만 바꿔 복사하면 된다 — 빌더가 같이 만든다.
    """
    return os.path.splitext(zp)[0] + ".zip"


def sync_zip(zp, apply):
    """(어긋났나, 할 말) — `.skill` 과 `.zip` 을 같게 둔다"""
    tw = zip_twin(zp)
    if os.path.exists(zp) and os.path.exists(tw) and _sha(zp) == _sha(tw):
        return False, ""
    if not apply:
        return True, "`.zip` 쌍둥이가 `.skill` 과 다르다 — `skills --apply`"
    shutil.copyfile(zp, tw)
    return True, "`.zip` 쌍둥이도 맞췄다"


# ── 설치본 — 호스트 사본 (회차 0 · 2026-09-27 · 도면 6 §3-5) ──────────────────────
#   ★ 머리말의 「판을 하나로 줄였다」는 **스킬 12종 × 자리 셋**을 없앤 이야기다. 본체 한 벌을
#     여러 호스트에 까는 일은 남았고, 그것이 다시 갈렸다 — 09-27 실측 Aside 사본만 2.21.0,
#     나머지 셋은 2.22.1. 그런데 과업 스크립트 27개가 **Aside 사본**을 `sys.path` 로 부른다
#     → 고친 엔진이 과업에 닿지 않았다. 손으로 맞추던 일(회차마다)을 빌더로 옮긴다.
#   ★ 대조는 **배포본(.skill) 과** 한다 — 설치본은 배포본을 푼 것이어야 한다.
#   ★ 이미 깔린 호스트만 맞춘다. 새 호스트에 깔지 않는다.
#     설치본에만 있는 파일은 **지우지 않고 알린다**(`__pycache__` 는 안 센다).
def installs(name=MAIN):
    """[(이름, 폴더, 판)] — 호스트 목록은 엔진(`hwpx.ENGINE_HOSTS`)이 정본이다.

    ★ 2.33.1 PC 적용 — 형제 스킬(`gongmun-readability`)은 `_배포/` 에 다시 묶기만 하고 설치본 셋은 옛 판으로 남았다
      (2.33 에서 고친 look.py 가 PC 에 닿지 않았다). 같은 호스트 뿌리에서 그 이름의 폴더를 찾는다.
      본체는 `VERSION` 으로, 형제 스킬은 `SKILL.md` 로 깔렸는지 본다(형제 스킬에는 VERSION 이 없다).
    """
    try:
        import hwpx
    except Exception:
        return []
    if name == MAIN:
        return hwpx.engine_copies()[1]
    home = os.path.expanduser("~")
    got = []
    for label, parts in hwpx.ENGINE_HOSTS:
        d = os.path.join(home, *(tuple(parts[:-1]) + (name,)))
        if os.path.isfile(os.path.join(d, "SKILL.md")):
            vp = os.path.join(d, "VERSION")
            v = io.open(vp, encoding="utf-8").read().strip() if os.path.isfile(vp) else "(판 없음)"
            got.append((label, d, v))
    return got


def aside_front(text):
    """Aside 설치본의 SKILL.md 앞머리 — `name` 을 큰따옴표로, `description` 을 한 겹 더 감싼다.

    ★ Aside 가 스킬을 들일 때 앞머리를 이렇게 다시 써 두었다(2026-09-19 대조 · 7바이트 차이).
      그 꼴을 되살려 두는 것이 Aside 쪽에서 본 「같은 판」이다 — 본문은 한 글자도 안 바꾼다.
    """
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return text
    for i in range(1, len(lines)):
        ln = lines[i]
        if ln.strip() == "---":
            break
        if ln.startswith("name: ") and not ln[6:].startswith('"'):
            lines[i] = 'name: "%s"' % ln[6:].strip()
        elif ln.startswith('description: "') and not ln.startswith('description: " \\"') \
                and ln.endswith('"'):
            lines[i] = 'description: " \\' + ln[len("description: "):-1] + '\\""'
    return "\n".join(lines)


def _packed(zp):
    """배포본 안 파일 {스킬 안 상대경로: 바이트}"""
    with zipfile.ZipFile(zp) as z:
        return {n.split("/", 1)[1]: z.read(n) for n in z.namelist()
                if not n.endswith("/") and "/" in n}


def _expect(label, rel, data):
    # ★ 2026-10-11 — Aside 설치본도 **배포본 그대로** 둔다. aside_front 로 앞머리를 고쳐 쓰면 (그때의) 서명과
    #   어긋나 어사이드에서만 「정품 확인 실패(SKILL.md 바뀜)」가 매번 떴다. 9/28 설치본은 원본 앞머리
    #   (`name: gongmun`) 그대로 2주간 어사이드에서 정상으로 읽혔다 — 고쳐 쓸 필요가 없다.
    return data


def _same_install(rel, have, exp):
    """설치본 파일이 배포본과 같은가 — SKILL.md 는 **앱이 다시 쓴 머리말**을 같은 것으로 본다 (2.29).

    ★ 앱(claude.ai·Aside)이 설치 뒤 머리말을 고쳐 쓰는데 바이트로만 비교하면 `skills --apply` 가
      매번 되돌려 쓰고, 앱은 또 고쳐 쓴다. 그래서 머리말을 한 꼴로 고친 뒤 비교한다(`skill_md_canon`).
    """
    if have == exp:
        return True
    return rel == "SKILL.md" and skill_md_canon(have) == skill_md_canon(exp)


# ── SKILL.md 머리말 정규화 (2.29 · 2.30.1 에 서명 모듈에서 옮김) ──────────────
#   claude.ai 계정에 「Save skill」 하면 앱이 SKILL.md **머리말만** 다시 쓴다 — 2.28.2 실측:
#   `name: gongmun` → `name: "gongmun"` 단 2바이트, 본문은 0바이트 차이. Aside 는 `description` 을
#   한 겹 더 감싸고(`aside_front`), 줄바꿈 CRLF→LF 도 머리말에서만 일어난다.
#   ★ 설치본 대조는 머리말의 값을 따옴표·감싸기·줄바꿈과 무관한 한 꼴로 고친 뒤 한다. 본문은 그대로.
_FRONT_PLAIN = ("name",)                       # 슬러그 값은 따옴표 없이 — 원본 꼴


def _unquote(v):
    v = v.strip()
    for _ in range(3):                         # Aside 의 두 겹(`" \"…\""`)까지
        if len(v) >= 2 and v[0] == v[-1] == '"':
            try:
                v = json.loads(v)
            except ValueError:
                v = v[1:-1]
        elif len(v) >= 2 and v[0] == v[-1] == "'":
            v = v[1:-1].replace("''", "'")
        else:
            break
        v = v.strip()
    return v


def skill_md_canon(b):
    """SKILL.md 바이트 → 서명용 바이트. 머리말(첫 `---` ~ 다음 `---`)의 `키: 값` 만 한 꼴로, 본문은 그대로."""
    if not b.startswith(b"---"):
        return b
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        return b
    first = t.find("\n")
    end = t.find("\n---", first) if first >= 0 else -1
    if end < 0:
        return b
    eol = t.find("\n", end + 1)
    eol = len(t) if eol < 0 else eol
    out = ["---"]
    for ln in t[first + 1:end].replace("\r", "").split("\n"):
        m = re.match(r"^([A-Za-z0-9_-]+):[ \t]*(.*?)[ \t]*$", ln)
        if not m:
            out.append(ln.rstrip())
            continue
        k, v = m.group(1), _unquote(m.group(2))
        if k in _FRONT_PLAIN and re.fullmatch(r"[A-Za-z0-9_.-]+", v):
            out.append("%s: %s" % (k, v))
        else:
            out.append("%s: %s" % (k, json.dumps(v, ensure_ascii=False)))
    return ("\n".join(out) + "\n" + t[end + 1:eol].replace("\r", "") + t[eol:]).encode("utf-8")



def install_state(want, label, d):
    """(바뀜, 없음, 설치본에만) — 모두 상대경로 목록"""
    chg, add = [], []
    for rel, data in sorted(want.items()):
        p = os.path.join(d, *rel.split("/"))
        if not os.path.isfile(p):
            add.append(rel)
        elif not _same_install(rel, io.open(p, "rb").read(), _expect(label, rel, data)):
            chg.append(rel)
    extra = []
    for dp, dns, fs in os.walk(d):
        dns[:] = [x for x in dns if x != "__pycache__"]
        for f in fs:
            rel = os.path.relpath(os.path.join(dp, f), d).replace(os.sep, "/")
            if rel not in want:
                extra.append(rel)
    return chg, add, sorted(extra)


def sync_install(want, label, d):
    n = 0
    for rel, data in sorted(want.items()):
        p = os.path.join(d, *rel.split("/"))
        exp = _expect(label, rel, data)
        if os.path.isfile(p) and _same_install(rel, io.open(p, "rb").read(), exp):
            continue
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        io.open(p, "wb").write(exp)
        n += 1
    return n


def tidy_extras(d, extra, keep_dir):
    """설치본에만 있는 파일을 지우지 않고 `keep_dir/<상대경로>` 로 옮긴다 → 옮긴 상대경로 목록 (2.33.1).

    ★ 2.33.0 적용 — 옛 판의 `SIGNATURE.json` · `license.py` · `scrub.py` · 옛 이름의 빈 틀이 설치본 셋에 남아 손으로 옮겼다.
      판에서 파일이 빠질 때마다 또 남는다 — 물어본 뒤(`--정리`) 코드가 옮긴다. 이미 있는 자리는 덮지 않는다.
    """
    moved = []
    for rel in extra:
        src = os.path.join(d, *rel.split("/"))
        dst = os.path.join(keep_dir, *rel.split("/"))
        if not os.path.isfile(src) or os.path.exists(dst):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        moved.append(rel)
        up = os.path.dirname(src)                       # 옮겨서 빈 폴더만 걷는다(설치본 뿌리는 남긴다)
        while os.path.normcase(os.path.abspath(up)) != os.path.normcase(os.path.abspath(d)) and not os.listdir(up):
            os.rmdir(up)
            up = os.path.dirname(up)
    return moved


def check_installs(zp, apply, out, tidy=False, set_dir=None, name=MAIN, hosts=None, stats=None):
    """설치본마다 한 줄. 어긋난(못 맞춘) 수를 돌려준다. tidy — 설치본에만 있는 파일을 `<세트>/_보관/` 로 옮긴다.

    name — 어느 스킬의 설치본인가(본체 · 형제 스킬) · hosts — 자기 테스트가 넣는 설치본 목록(없으면 이 PC 에서 찾는다)
    """
    hosts = installs(name) if hosts is None else hosts
    if not hosts or not os.path.isfile(zp):
        return 0
    want = _packed(zp)
    # ★ 2.33.3 — 형제 스킬에는 VERSION 이 없다. 판 자리에 「배포본」을 넣으면 「배포본 배포본 과 다르다」 ·
    #   「(판 없음) → 배포본」 처럼 읽혔다(2.33.2). 판이 없으면 판을 말하지 않는다.
    has_ver = "VERSION" in want
    ver = want["VERSION"].decode("utf-8", "replace").strip() if has_ver else ""
    bad = 0
    import datetime as _dt
    for label, d, v in hosts:
        vv = (" " + v) if (v and v != "(판 없음)") else ""
        chg, add, extra = install_state(want, label, d)
        if extra and apply and tidy and set_dir:
            keep = os.path.join(set_dir, "_보관", "설치본 옛 파일_%s" % _dt.date.today().strftime("%y%m%d"), label, name)
            mv = tidy_extras(d, extra, keep)
            if mv:
                out("  %-14s 설치본 %s — 설치본에만 있던 %d개를 옮겼다(지우지 않음) → %s" % ("", label, len(mv), keep))
            extra = [x for x in extra if x not in mv]
        tail = ("  · 설치본에만 %d (%s%s) — 지우지 않는다 · 옮기려면 `skills --apply --정리`(`_보관/` 로)"
                % (len(extra), ", ".join(extra[:3]), " …" if len(extra) > 3 else "")) if extra else ""
        if not (chg or add):
            out("  %-14s ✅ 설치본 %s%s — 배포본과 같다%s" % ("", label, vv, tail))
            continue
        if apply:
            n = sync_install(want, label, d)
            if stats is not None:
                stats["synced"] = stats.get("synced", 0) + 1
            out("  %-14s 설치본 %s 맞췄다 — %s · %d파일%s"
                % ("", label, ("%s → %s" % (v, ver)) if has_ver else "배포본대로", n, tail))
        else:
            bad += 1
            out("  %-14s ❌ 설치본 %s%s — %s 다르다 · 바뀜 %d · 없음 %d (%s)%s"
                % ("", label, vv, ("배포본 %s 과" % ver) if has_ver else "배포본과",
                   len(chg), len(add), ", ".join((chg + add)[:3]), tail))
    return bad


def collect(src, slim=False):
    """묶을 파일 목록 — (아카이브 안 경로, 실제 경로). 정렬된 채로 돌려준다."""
    got = []
    skip = set(SKIP_DIR)
    if slim and os.path.basename(src.rstrip(os.sep)) == MAIN:
        skip |= SLIM_DIR
    for dp, dns, fs in os.walk(src):
        dns[:] = sorted(d for d in dns if d not in skip and not d.startswith("."))
        for f in sorted(fs):
            if f in SKIP_FILE or f.endswith(SKIP_EXT) or f.startswith("."):
                continue
            p = os.path.join(dp, f)
            got.append((os.path.basename(src.rstrip(os.sep)) + "/"
                        + os.path.relpath(p, src).replace(os.sep, "/"), p))
    return sorted(got)


BODY_MAX = 500                              # SKILL.md 본문(머리 뺀) 줄 상한
BODY_CHARS_MAX = 23000                      # SKILL.md 본문 글자 상한 — 줄을 합쳐 줄 수만 맞추는 길을 막는다
START_CHARS_MAX = 105000                    # 시작 구간 묶음(SKILL + 시작 구간 읽을 문서) 글자 상한 (skill-documents)


def audit(src, items, strict=True):
    """묶기 전에 막는 것들. 통과하면 빈 목록.

    strict — 본체(`gongmun`)에만 건다. 선택 부품은 파일 보관함이라 references/ 도 cli.py 도 없다.
    """
    name = os.path.basename(src.rstrip(os.sep))
    bad = []
    tops = [a for a, _ in items if a.count("/") == 1 and a.endswith("SKILL.md")]
    if len(tops) != 1:
        bad.append("최상위 SKILL.md 가 %d개다 — 정확히 하나여야 한다 (%s)" % (len(tops), tops))
    deep = [a for a, _ in items if a.endswith("SKILL.md") and a.count("/") > 1]
    if deep:
        bad.append("하위에 SKILL.md 가 있다 — 스킬이 여럿으로 읽힌다: %s" % deep)
    # ★ 경로는 영문·숫자·`._-/` 만 — claude.ai 업로드가 「Zip file contains path with invalid characters」로
    #   거부한다(2026-10-11 실측: 한글·빈칸·괄호·가운뎃점 이름의 골격 파일)
    odd = [a for a, _ in items if any(not (c.isascii() and (c.isalnum() or c in "._-/")) for c in a)]
    if odd:
        bad.append("영문이 아닌 경로가 있다 — 업로드가 거부된다: %s" % odd[:3])
    if len(items) > MAX_FILES:
        bad.append("파일이 %d개다 — 상한 %d개" % (len(items), MAX_FILES))
    tot = sum(os.path.getsize(p) for _, p in items)
    if tot > MAX_BYTES:
        bad.append("원본 합계 %.1f MB — 상한 %d MB" % (tot / 1048576.0, MAX_BYTES // 1048576))
    if strict:
        refs = [a for a, _ in items
                if a.startswith(name + "/references/") and a.endswith(".md")]
        if len(refs) < 11:
            bad.append("references/ 가 %d벌뿐이다 — 11벌이어야 한다" % len(refs))
        if not any(a.endswith("scripts/cli.py") for a, _ in items):
            bad.append("scripts/cli.py 가 없다")
        if not any(a.endswith("scripts/setup.py") for a, _ in items):
            bad.append("scripts/setup.py 가 없다")
        for a, p in items:                  # 라우터는 매번 읽힌다 — 세부는 references/ 로 (skill-documents)
            if a == name + "/SKILL.md":
                body = io.open(p, encoding="utf-8").read().replace("\r\n", "\n").split("\n---\n", 1)[-1]
                if body.count("\n") >= BODY_MAX:
                    bad.append("SKILL.md 본문이 %d줄이다 — %d줄 아래여야 한다(세부는 references/ 로)" % (body.count("\n"), BODY_MAX))
        try:                                # 글자로도 잰다 — 정본 계산은 filing.reading_budget
            import filing as _f
            _b, _s = _f.reading_budget(src)
            if _b > BODY_CHARS_MAX:
                bad.append("SKILL.md 본문이 %d자다 — %d자를 넘으면 안 된다(세부는 references/ 로)" % (_b, BODY_CHARS_MAX))
            if _s > START_CHARS_MAX:
                bad.append("시작 구간 묶음(SKILL + 시작 구간 읽을 문서)이 %d자다 — %d자를 넘으면 안 된다" % (_s, START_CHARS_MAX))
        except (OSError, StopIteration) as _e:
            bad.append("읽는 양을 재지 못했다 (%s)" % type(_e).__name__)
        # ★ 2.30.1 — 옛 개인용 사용권이 지우지 못한 자리에 남았으면 묶지 않는다(오픈소스 판에 섞이면 안 된다)
        for a, p in items:
            if a == name + "/LICENSE.md" and "개인용 사용권" in io.open(p, encoding="utf-8", errors="replace").read():
                bad.append("옛 개인용 사용권 `LICENSE.md` 가 남았다 — 지운다 (2.30.1 에 사용권·서명을 걷어냈다)")
    return bad


_TEXT_EXT = (".md", ".py", ".yaml", ".yml", ".json", ".html", ".htm", ".ps1", ".txt", ".js", ".css", ".xml", ".csv")


def leaks(items, words, limit=8):
    """묶을 파일에 사용자 층의 값(`filing.user_words`)이 들어 있나 → ["낱말 — 파일(건수) …"] (2.35).

    글 파일은 그대로, `.hwpx`(기본 골격)는 zip 안의 XML 까지 본다 — 만든 사람 이름이 머리 정보에 남는다.
    """
    import zipfile
    hit = {}
    words = [w for w in (words or []) if w]
    if not words:
        return []
    for arc, p in items:
        low = arc.lower()
        try:
            if low.endswith(_TEXT_EXT):
                text = io.open(p, encoding="utf-8", errors="replace").read()
            elif low.endswith(".hwpx"):
                with zipfile.ZipFile(p) as z:
                    text = "\n".join(z.read(n).decode("utf-8", "replace") for n in z.namelist()
                                     if n.lower().endswith((".xml", ".hpf", ".txt", ".rdf")))
            else:
                continue
        except (OSError, zipfile.BadZipFile):
            continue
        for w in words:
            n = text.count(w)
            if n:
                hit.setdefault(w, []).append("%s(%d)" % (arc, n))
    return ["「%s」 — %s" % (w, " · ".join(fs[:3]) + (" 외 %d곳" % (len(fs) - 3) if len(fs) > 3 else ""))
            for w, fs in sorted(hit.items(), key=lambda kv: -len(kv[1]))][:limit]


def _sha(p):
    return hashlib.sha256(io.open(p, "rb").read()).hexdigest()


def _md5(p):
    return hashlib.md5(io.open(p, "rb").read()).hexdigest()


def diff(items, zp):
    """소스 ↔ 배포본. (없음|같음|다름, 설명)

    """
    if not os.path.isfile(zp):
        return "없음", "배포본이 없다"
    try:
        with zipfile.ZipFile(zp) as z:
            have = {n: hashlib.md5(z.read(n)).hexdigest() for n in z.namelist()
                    if not n.endswith("/")}
    except zipfile.BadZipFile:
        return "다름", "배포본이 깨졌다"
    want = {a: _md5(p) for a, p in items}
    add = sorted(set(want) - set(have))
    gone = sorted(set(have) - set(want))
    chg = sorted(a for a in set(want) & set(have) if want[a] != have[a])
    if not (add or gone or chg):
        return "같음", "%d파일 일치" % len(want)
    parts = []
    for label, xs in (("새 파일", add), ("빠진 파일", gone), ("바뀜", chg)):
        if xs:
            parts.append("%s %d (%s%s)" % (label, len(xs),
                         ", ".join(x.split("/", 1)[1] for x in xs[:3]),
                         " …" if len(xs) > 3 else ""))
    return "다름", " · ".join(parts)


def build(items, zp):
    d = os.path.dirname(zp)
    if not os.path.isdir(d):
        os.makedirs(d)
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for a, p in items:
            zi = zipfile.ZipInfo(a, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, io.open(p, "rb").read())
    return os.path.getsize(zp)


def version_of(src):
    vp = os.path.join(src, "VERSION")
    if os.path.isfile(vp):
        return io.open(vp, encoding="utf-8").read().strip()
    # 구판 호환 — 예전에는 SKILL.md 머리말에 version을 두었다.
    for ln in io.open(os.path.join(src, "SKILL.md"), encoding="utf-8"):
        if ln.startswith("version:"):
            return ln.split(":", 1)[1].strip().strip('"')
    return "0"


def one(set_dir, name, apply, out, slim=False, tidy=False, stats=None):
    src, zp = src_dir(set_dir, name), out_path(set_dir, name)
    items = collect(src, slim=slim)
    bad = audit(src, items, strict=(name == MAIN and not slim))
    # ★ 기관 고유값 — **경고가 아니라 차단이다.** 한 번 나간 파일은 되돌릴 수 없다.
    #   2.35 — 이름 목록 없이 **이 폴더의 `_설정.md` 값**으로 본다(`filing.user_words`). 목록을 저장소에 두면 그 목록이 유출이다.
    #   옛 `scrub.py`(PC 에만 있는 목록)는 있으면 함께 돈다. 둘 다 못 돌리면 묶지 않는다.
    _checked = False
    try:
        import filing as _f
        _sp = next((c for c in (os.path.join(set_dir, "_설정.md"), os.path.join(os.path.dirname(set_dir.rstrip(os.sep)), "_설정.md"))
                    if os.path.isfile(c)), None)
        _words = _f.user_words(path=_sp) if _sp else []
        if _words:
            _checked = True
            _lk = leaks(items, _words)
            if _lk:
                bad.append("사용자 층의 값이 스킬 안에 있다 %d가지 — 자리표(○○…)로 바꾼다: %s" % (len(_lk), " / ".join(_lk[:3])))
    except Exception as _e:                                  # noqa: BLE001
        bad.append("사용자 층 값 검사가 죽었다 — %s" % _e)
    try:
        import scrub
        _d = scrub.scan(src, exempt=scrub.EXEMPT | SKIP_FILE, set_dir=set_dir)
        _n = sum(len(v) for v in _d.values())
        _checked = True
        if _n:
            bad.append("기관 고유값 %d건 — `python3 scripts/scrub.py` 로 자리를 본다 (%s)"
                       % (_n, ", ".join(sorted(_d)[:3])))
    except ImportError:
        pass
    if not _checked:
        bad.append("기관 고유값을 검사하지 못했다 — `_설정.md` 에 기관·사업명이 없고 `scrub.py` 도 없다. 묶지 않는다")
    raw = sum(os.path.getsize(p) for _, p in items)
    if bad:
        out("  %-14s ❌ %s" % (name, " · ".join(bad)))
        return 1
    # ★ 설치본은 **온전한 판**만 — slim(jar 없음)을 이 PC 에 깔면 안 된다
    #   형제 스킬도 설치본을 맞춘다(2.33.2 — 전에는 본체만 맞춰 가독성 설치본 셋이 옛 판으로 남았다)
    _mine = not slim
    state, why = diff(items, zp)
    if state == "같음":
        #   `.skill` 은 같아도 `.zip` 쌍둥이가 뒤처져 있을 수 있다 — 그것도 어긋남이다
        zch, zwhy = sync_zip(zp, apply) if name == MAIN else (False, "")
        if zch and not apply:
            out("  %-14s ❌ %s" % (name, zwhy))
            return 1
        out("  %-14s ✅ 한 판 — %d파일 · %.0f KB%s"
            % (name, len(items), raw / 1024.0, ("  · " + zwhy) if zch else ""))
        return 1 if (_mine and check_installs(zp, apply, out, tidy=tidy, set_dir=set_dir, name=name, stats=stats)) else 0
    if not apply:
        out("  %-14s ❌ %s" % (name, why))
        return 1          # 설치본은 배포본 기준이라, 배포본을 다시 묶은 뒤에 본다
    n = build(items, zp)
    if stats is not None:
        stats["rebuilt"] = stats.get("rebuilt", 0) + 1
    if name == MAIN:
        sync_zip(zp, True)
    out("  %-14s 다시 묶었다 — %d파일 · zip %.0f KB  (%s)" % (name, len(items), n / 1024.0, why))
    return 1 if (_mine and check_installs(zp, apply, out, tidy=tidy, set_dir=set_dir, name=name, stats=stats)) else 0


def run(set_dir, apply=False, out=print, slim=False, tidy=False):
    ns = names(set_dir)
    if MAIN not in ns:
        out("본체 소스가 없다: %s/SKILL.md" % src_dir(set_dir))
        return 1
    if slim:
        out("  (--slim — jar 를 뺀다. 개발용이지 배포판이 아니다)")
    stats = {"rebuilt": 0, "synced": 0}
    bad = sum(one(set_dir, n, apply, out, slim=slim, tidy=tidy, stats=stats) for n in ns)
    out("")
    if bad and not apply:
        out("스킬 %d벌 · 어긋남 %d — `skills --apply` 로 바뀐 배포본을 다시 묶고 설치본을 맞춘다" % (len(ns), bad))
        return 1
    if bad:
        out("스킬 %d벌 · 못 묶은 것 %d — 위 ❌ 를 먼저 고친다" % (len(ns), bad))
        return 1
    if apply:
        # ★ 2.33.3 — 내용이 같아 건너뛴 배포본도 「다시 묶었다」, 계정이 이미 같은 판이어도 「올려 저장한다」 고 했다
        if stats["rebuilt"]:
            out("스킬 %d벌 중 %d벌 다시 묶었다 — `_배포/*.skill`" % (len(ns), stats["rebuilt"]))
        else:
            out("스킬 %d벌 · 배포본은 소스와 같아 그대로 뒀다" % len(ns))
        if stats["synced"]:
            out("설치본 %d곳을 배포본대로 맞췄다" % stats["synced"])
        if stats["rebuilt"]:
            out("★ 계정 판까지 맞추려면 다시 묶은 `.skill` 을 대화에 올려 저장한다 (같은 이름이면 덮어쓴다 · 계정이 이미 이 판이면 할 일 없다)")
    else:
        out("스킬 %d벌 · 소스와 배포본이 한 판이다" % len(ns))
    return 0
