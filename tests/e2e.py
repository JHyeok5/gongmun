# -*- coding: utf-8 -*-
"""2.29 ~ 3.0 끝까지 시험 — 실제 HWPX(스킬 기본 골격)를 기결재본으로 쓴 합성 작업 폴더에서 CLI 를 그대로 부른다.

    python3 e2e.py <스킬 scripts 폴더> <빈 시험 폴더>

★ 시험 폴더는 비어 있거나 이 스크립트가 전에 만든 것이어야 한다 — 그 밖의 폴더는 지우지 않고 멈춘다.
★ 스킬은 임시 자리에 떠서 그 사본으로 돈다(시행일을 시험 값으로 고정) — 원본 스킬 폴더에는 쓰지 않는다.
"""
import atexit
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

S, R = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])

# ★ 시행일 고정 — 이 시험의 날짜(11-10 전 · 11-21 · 11-22 뒤)는 아래 값에 맞춰 짰다. PC 에서 `GATE_SINCE` 를
#   배포하는 날로 고쳐도 시험이 흔들리지 않게, 스킬을 임시 자리에 떠서 그 사본의 두 날짜만 이 값으로 둔다.
#   원본 스킬은 건드리지 않는다.
TEST_SINCE = {"2.29": "2026-11-20", "2.30": "2026-11-21"}
_COPY = tempfile.mkdtemp(prefix="gongmun-e2e-skill-")
atexit.register(shutil.rmtree, _COPY, True)
shutil.copytree(os.path.dirname(S), os.path.join(_COPY, "gongmun"), ignore=shutil.ignore_patterns("__pycache__"))
S = os.path.join(_COPY, "gongmun", "scripts")
_fp = os.path.join(S, "filing.py")
_raw = io.open(_fp, "rb").read().decode("utf-8")
_pin = re.sub(r'("(2\.29|2\.30)"\s*:\s*")\d{4}-\d{2}-\d{2}(")', lambda m: m.group(1) + TEST_SINCE[m.group(2)] + m.group(3), _raw)
if len(re.findall(r'"(?:2\.29|2\.30)"\s*:\s*"\d{4}-\d{2}-\d{2}"', _raw)) != 2:
    sys.exit("❌ filing.py 에서 GATE_SINCE 두 칸(2.29 · 2.30)을 못 찾았다 — 시험을 못 맞춘다")
io.open(_fp, "wb").write(_pin.encode("utf-8"))
SK = os.path.join(os.path.dirname(S), "assets", "skeleton")
CLI = os.path.join(S, "cli.py")
RESULTS = []


def cli(*args, expect=None, show=()):
    p = subprocess.run([sys.executable, CLI, "--root", R] + list(args), capture_output=True, text=True)
    txt = p.stdout + p.stderr
    lines = txt.splitlines()
    ok = expect is None or p.returncode == expect
    RESULTS.append((ok, "%s → exit %d%s" % (" ".join(a[:30] for a in args), p.returncode,
                                           "" if ok else " (기대 %s)" % expect)))
    for pat in show:
        for l in lines:
            if pat in l:
                RESULTS.append((None, "      " + l.strip()[:170]))
    return p.returncode, "\n".join(lines)


def check(cond, what):
    RESULTS.append((bool(cond), what))


def w(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)


MARK = ".e2e-시험폴더"
# ★ 안전 — 지우는 것은 비어 있거나 이 스크립트가 만든 폴더(표식 파일이 있는)뿐이다. 작업 폴더를 주면 멈춘다.
if os.path.isdir(R) and os.listdir(R) and not os.path.isfile(os.path.join(R, MARK)):
    print("⛔ %s 는 비어 있지 않고 이 시험이 만든 폴더도 아니다 — 지우지 않는다. 빈 새 폴더를 준다" % R)
    sys.exit(2)
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
io.open(os.path.join(R, MARK), "w", encoding="utf-8").write("e2e.py 가 만든 시험 폴더 — 다시 돌리면 지우고 새로 만든다\n")
w(os.path.join(R, "_설정.md"),
  "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n"
  "## 2. 사업명\n\n```\n○○사업 · △△사업\n```\n\n## 3. 라벨\n\n`미결재` `기결재`\n\n"
  "## 7. 비목\n\n### 공통\n| 항목 | 비목 |\n|---|---|\n| 회의 | 회의비 |\n\n"
  "## 13. 사업 차수 패턴\n| 라벨 | 차수 패턴 | 예 |\n|---|---|---|\n| ○○사업 | (\\d+)차 | ○○ 2차 → 2차 |\n| △△사업 | (20\\d\\d) | △△ 2026 → 2026 |\n")
G = os.path.join(SK, "gongmun", "plan-internal.hwpx")
A = os.path.join(SK, "attach", "plan-chapters.hwpx")


def _real(src, dst):
    """골격을 **결재 난 문서처럼** 채워 둔다 — 자리표 ○○○ 를 실제 글로 (3.2).
    실제 결재본에는 자리표가 없다. 골격 그대로 두면 검사(㉞·ⓛ)가 그것을 「기본 골격」으로 알아봐 결재본 대조를 건너뛴다."""
    import zipfile as _zf
    zin = _zf.ZipFile(src)
    with _zf.ZipFile(dst, "w") as zo:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename == "Contents/section0.xml":
                data = data.decode("utf-8").replace("○○○", "운영 내용").encode("utf-8")
            zo.writestr(it, data)
    zin.close()


def approved(biz, folder, title, no, attach=True):
    d = os.path.join(R, biz, folder)
    os.makedirs(os.path.join(d, "붙임문서"), exist_ok=True)
    _real(G, os.path.join(d, "공문 %s %s.hwpx" % (title, no)))
    if attach:
        _real(A, os.path.join(d, "붙임문서", "%s.hwpx" % title))
    return d


B2 = "○○ 2차 1라운드"
approved(B2, "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]", "3·4회차 멘토링 운영 계획(안)", 40)
approved(B2, "21. 5·6회차 멘토링 운영 계획(안)[○○사업 기결재]", "5·6회차 멘토링 운영 계획(안)", 3050)
approved(B2, "8. 1라운드 결과보고[○○사업 기결재]", "1라운드 결과보고", 2900)
P = approved(B2, "3. 1라운드 운영 계획(안)[○○사업 기결재]", "1라운드 운영 계획(안)", 1200)
approved("○○ 1차 3라운드", "5. 1·2회차 멘토링 운영 계획(안)[○○사업 기결재]", "1·2회차 멘토링 운영 계획(안)", 1500)
approved("△△ 2026 행사", "2. 행사 운영 계획(안)[△△사업 기결재]", "행사 운영 계획(안)", 2000)
os.makedirs(os.path.join(R, B2, "공문 레퍼런스"))
_real(G, os.path.join(R, B2, "공문 레퍼런스", "옛 표본.hwpx"))   # 3.2 — 옛 표본도 결재본처럼(자리표 없이)
w(os.path.join(R, "결재 목록.md"),
  "| 문서번호 | 제목 | 기안일자 | 결재완료일자 | 수신자 |\n|---|---|---|---|---|\n"
  "| ○○과-40 | 2027년 ○○사업 3·4회차 멘토링 운영 계획(안) | 2027. 1. 5. | 2027. 1. 6. | 내부결재 |\n"
  "| ○○과-3050 | 2026년 ○○사업 5·6회차 멘토링 운영 계획(안) | 2026. 11. 1. | 2026. 11. 2. | 내부결재 |\n"
  "| ○○과-2900 | 2026년 ○○사업 1라운드 결과보고 | 2026. 10. 1. | 2026. 10. 2. | 내부결재 |\n"
  "| ○○과-1200 | 2026년 ○○사업 1라운드 운영 계획(안) | 2026. 5. 1. | 2026. 5. 2. | 내부결재 |\n")
TN = "25. 1·2회차 멘토링 운영 계획(안)[○○사업 미결재]"
T = os.path.join(R, B2, TN)
os.makedirs(os.path.join(T, "붙임문서"))
Q = "1·2회차 멘토링 운영 계획(안)[○○사업 미결재]"

# ── 0. 관문 · 진단 ─────────────────────────────────────────
cli("selftest", expect=0)
p = subprocess.run([sys.executable, os.path.join(S, "setup.py"), "--root", R, "--check"], capture_output=True, text=True)
check(p.returncode == 0, "setup --check → exit %d (준비됨 0 · 2.30.1 부터 정품 경고 5 는 없다)" % p.returncode)
_, out = cli("doctor", show=("기준본 후보", "옛 레퍼런스", "복제원 자격", "변경추적"))

# ── 1. start · route ───────────────────────────────────────
_, out = cli("start", Q, expect=0, show=("기준본 후보",))
check("2027·40" in out and "1순위" in out, "start 가 1순위 = 2027·40 (해 바뀐 짧은 번호가 앞)")
check(os.path.isfile(os.path.join(T, "_작업", "0-공간.md")), "0-공간.md 생겼다")
check("레퍼런스" not in io.open(os.path.join(T, "_작업", "0-공간.md"), encoding="utf-8").read(), "0-공간.md 에 레퍼런스 줄 없음")

# ── 2. 기준본 읽기 · 원고 · 확인 · pick ─────────────────────────
# 3.1 — 원고를 쓰기 전에 기준본을 읽는다(`study`). 원고는 「기준본에서 읽은 것」·「구성 대조」를 둔다
_, out = cli("route", Q, expect=0)
check("지금 — 기준본 읽기 ❌" in out and "`study" in out, "[3.1] route 「시작」 — 순서와 지금 상태(기준본 읽기 ❌)를 찍는다")
check("0-filing.md" in out and "0-cite.md" in out and not any(x in out for x in ("0-approve.md", "0-store.md", "0-code.md")),
      "[3.4] route 「시작」 — 읽을 문서는 편철 바탕·표기만(결재 전환·보관처·코드 목록은 안 읽는다)")
check("5-verify.md" in out and "5-close.md" not in out,
      "[3.5] route 「시작」 — ⑤ 는 ⓐ 쪽(5-verify)만 읽는다(마무리 절 5-close 는 안 읽는다)")
_, out = cli("study", Q, expect=0)
SM = os.path.join(T, "_작업", "1-기준본.md")
smt = io.open(SM, encoding="utf-8").read() if os.path.isfile(SM) else ""
check(all(h in smt for h in ("## 고른 기준본", "## 분량", "## 뼈대", "## 구성 대조", "## 전문")),
      "[3.1] study — `_작업/1-기준본.md` 에 고른 기준본 · 분량 · 뼈대 · 구성 대조 틀 · 전문")
check("40.hwpx" in smt.split("## 분량")[0], "[3.1] study — `pick` 과 같은 1순위 기준본(2027·40)을 읽는다")
_m = re.search(r"<!-- 구성 대조 칸: (.*?) -->", smt)
KEYS = _m.group(1).split(" | ") if _m else []
check(KEYS[:1] == ["공문 · 1. 관련"] and any(k.startswith("붙임 · Ⅰ") for k in KEYS),
      "[3.1] study — 구성 대조 칸이 기준본 장에서 나온다(공문 「1. 관련」 · 붙임 「Ⅰ」 상자 머리) %s" % KEYS[:3])
WONKO0 = ("# 원고\n\n## 산출물 매핑\n| 산출물 | 원고 절 |\n|---|---|\n| 공문 1·2회차 멘토링 운영 계획(안).hwpx | A |\n\n"
          "## A. 공문\n1·2회차 멘토링을 운영하고자 합니다.\n")
w(os.path.join(T, "_작업", "1-원고.md"), WONKO0)
cli("baton", Q, "record", "1-원고.md", expect=0)
_, out = cli("route", Q, expect=0)
check("⛔ 원고가 기준본을 읽고 쓴 것이 아니다" in out, "[3.1] route — 원고가 생겨 「제작」으로 넘어가도 구성 대조가 덜 됐으면 ⛔ 로 알린다")
_, out = cli("confirm", Q, "원고 좋아요 진행해", expect=1)
check("기준본 대조가 덜 됐다" in out and "구성 대조" in out, "[3.1] confirm — 「구성 대조」 없는 원고에는 확인을 남기지 않는다")
_, out = cli("build", Q, "--unconfirmed", "그냥 만들어", expect=1)
check("기준본을 읽고 쓴 것이 아니다" in out, "[3.1] build --unconfirmed — 원고 확인을 건너뛰어도 기준본 대조는 건너뛰지 못한다")
_, out = cli("study", Q, expect=0)
check("원고(`1-원고.md`)가 이미 있다" in out, "[3.1] study — 기준본을 읽기 전에 쓴 원고가 있으면 덧대지 말고 다시 출발하라고 알린다")
LEARN = ("## 기준본에서 읽은 것\n- 공문은 「1. 관련 / 2. 한 문장과 가.~사. 개요 / 붙임」 세 덩어리\n"
         "- 개요 항목은 한 줄씩 — 꾸밈말이 없다\n- 추진 배경·기대효과 장이 없다\n\n")
COMP = ("## 구성 대조\n| 기준본 장 | 원고 장 | 판정 | 사유 |\n|---|---|---|---|\n"
        + "".join(("| %s | — | 뺌 | 공문 단독 결재 건이라 붙임을 만들지 않는다 |\n" % k) if k.startswith("붙임")
                  else ("| %s | %s | 같음 | |\n" % (k, k.split(" · ", 1)[-1])) for k in KEYS) + "\n")
w(os.path.join(T, "_작업", "1-원고.md"), WONKO0.replace("## 산출물 매핑", LEARN + COMP + "## 산출물 매핑", 1))
cli("baton", Q, "record", "1-원고.md", expect=0)
_, out = cli("build", Q, "--unconfirmed", "그냥 만들어", expect=1)
check("기준본 구성을 바꾸지 않는다" in out and "뺌 「붙임" in out,
      "[3.1] build --unconfirmed — 확인 없이 지을 때는 기준본 장을 빼거나 더하지 못한다(실제 세션 시험)")
_, out = cli("confirm", Q, "원고 좋아요 진행해", expect=1)
check("⑤ⓐ 원고 검사를 안 돌렸다" in out, "[3.1] confirm — ⑤ⓐ 원고 검사를 지금 원고로 안 돌렸으면 확인을 남기지 않는다")
cli("verify", Q)
cli("confirm", Q, "원고 좋아요 진행해", expect=0)
_, out = cli("route", Q, expect=0)
check("⛔ 원고가 기준본을" not in out and "「제작」" in out,
      "[3.1] route — 두 절을 채우고 확인받으면 ⛔ 가 사라지고 「제작」으로 간다")
CP = os.path.join(T, "_작업", "2-후보.txt")
_, out = cli("pick", Q, "--보기", expect=0)                       # 2.33.1 — 점검용: 순위표만, 파일은 안 남긴다
check(not os.path.isfile(CP) and "--보기" in out and " 1    " in out and "전체는 `_작업/2-후보.txt`" not in out,
      "pick --보기 — 순위표는 같고 2-후보.txt 는 남기지도 가리키지도 않는다")
_, out = cli("pick", Q, expect=0, show=("남김", " 1    ", "결재 목록"))
check(os.path.isfile(CP), "pick 이 2-후보.txt 를 남겼다")
cand = io.open(CP, encoding="utf-8").read() if os.path.isfile(CP) else ""
check(re.search(r"1-원고\.md rev \d", cand), "2-후보.txt 머리에 원고 rev")
check("레퍼런스" not in "\n".join(l for l in cand.splitlines() if l.startswith("지문")), "후보에 레퍼런스 폴더 파일 없음")
fp = re.findall(r"^지문 ([0-9a-f]{16}) (\d) (.+)$", cand, re.M)
check(fp and fp[0][1] == "1" and fp[0][2].endswith("40.hwpx"), "지문 첫 줄 = 1순위 40번")

# ── 3. 판단 「기준」 + 4-편집.py + build ───────────────────────
REF = os.path.join(R, B2, "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]", "공문 3·4회차 멘토링 운영 계획(안) 40.hwpx")
os.makedirs(os.path.join(T, "_작업", "_구"), exist_ok=True)
CLONE = os.path.join(T, "_작업", "_구", "공문_261120_복제원.hwpx")
shutil.copy(REF, CLONE)
JUDGE = """# 2-판단

## 기준
| 산출물 | 기준본 | 연도·번호 | 순위 | 복제원 | 사유 |
|---|---|---|:---:|---|---|
| 공문 1·2회차 … | ○○ 2차 1라운드/20. …/공문 3·4회차 멘토링 운영 계획(안) 40.hwpx | 2027·40 | 1 | {clone} | {why} |
구성 유형: 공문 단독

## 복제 지도
p0~p12 · 자동번호 없음 · 지울 것 없음
"""
w(os.path.join(T, "_작업", "2-판단.md"), JUDGE.format(clone="= 기준본", why=""))
cli("baton", Q, "record", "2-판단.md", expect=0)
w(os.path.join(T, "_작업", "4-편집.py"),
  "BUILDS = [dict(source='_작업/_구/공문_261120_복제원.hwpx',\n"
  "               output='공문 1·2회차 멘토링 운영 계획(안).hwpx',\n"
  "               edit=lambda E: None)]\n")
_, out = cli("build", Q, expect=0, show=("빌드", "산출물", "❌"))
check(os.path.isfile(os.path.join(T, "공문 1·2회차 멘토링 운영 계획(안).hwpx")), "build 가 산출물을 지었다")


def gate2():
    _, o = cli("gate", Q)
    blk = []
    on = False
    for l in o.splitlines():
        if "② 판단" in l:
            on = True
            blk.append(l.strip())
            continue
        if on and (l.strip().startswith(("❌", "⚠"))):
            blk.append(l.strip())
        elif on:
            break
    return blk


g = gate2()
check(g and g[0].startswith("✅"), "게이트 ② ✅ — 1순위 · = 기준본 · _구 사본 지문 같음  %s" % (g[1:] or ""))

# 3-1. 복제원을 다른 파일로 바꾸고 사유 없음 → ❌
OTHER = os.path.join(R, B2, "8. 1라운드 결과보고[○○사업 기결재]", "공문 1라운드 결과보고 2900.hwpx")
shutil.copy(A, os.path.join(T, "_작업", "_구", "반려본.hwpx"))   # 지문이 기준본과 다른 파일
w(os.path.join(T, "_작업", "4-편집.py"),
  "BUILDS = [dict(source='_작업/_구/반려본.hwpx', output='공문 1·2회차 멘토링 운영 계획(안).hwpx', edit=lambda E: None)]\n")
g = gate2()
check(g and g[0].startswith("❌") and any("「= 기준본」" in x for x in g), "복제원을 몰래 바꾸면 ❌ (= 기준본인데 지문 다름)")
w(os.path.join(T, "_작업", "2-판단.md"), JUDGE.format(clone="`_작업/_구/반려본.hwpx`", why=""))
cli("baton", Q, "record", "2-판단.md")
g = gate2()
check(g and g[0].startswith("❌") and any("사유 칸이 비었다" in x for x in g), "_구 사본 · 지문 다름 · 사유 없음 → ❌")
w(os.path.join(T, "_작업", "2-판단.md"), JUDGE.format(clone="`_작업/_구/반려본.hwpx`", why="반려 수정 — 상신본에서 고친다"))
cli("baton", Q, "record", "2-판단.md")
g = gate2()
check(g and g[0].startswith("✅"), "_구 사본 + 사유 → ✅  %s" % (g[1:] or ""))

# 3-2. 2순위를 고르고 사유 없음 → ❌, 문서 아래쪽 「사유:」 로는 안 넘어감
w(os.path.join(T, "_작업", "4-편집.py"),
  "BUILDS = [dict(source='_작업/_구/공문_261120_복제원.hwpx', output='공문 1·2회차 멘토링 운영 계획(안).hwpx', edit=lambda E: None)]\n")
J2 = JUDGE.replace("20. …/공문 3·4회차 멘토링 운영 계획(안) 40.hwpx | 2027·40 | 1", "3. …/공문 1라운드 운영 계획(안) 1200.hwpx | 2026·1200 | 2")
OTHER = os.path.join(P, "공문 1라운드 운영 계획(안) 1200.hwpx")   # 같은 사업·같은 유형 = 2순위
shutil.copy(OTHER, CLONE)
w(os.path.join(T, "_작업", "2-판단.md"), J2.format(clone="= 기준본", why="") + "\n사유: 아무 데나 적은 한 줄\n")
cli("baton", Q, "record", "2-판단.md")
g = gate2()
check(g and g[0].startswith("❌") and any("2순위인데" in x for x in g), "2순위 + 아래쪽 「사유:」 한 줄 → ❌ (칸 단위)")
w(os.path.join(T, "_작업", "2-판단.md"), J2.format(clone="= 기준본", why="1순위는 회차 표가 달라 장 구성이 맞는 2순위"))
cli("baton", Q, "record", "2-판단.md")
g = gate2()
check(g and g[0].startswith("✅"), "2순위 + 그 행 사유 칸 → ✅")

# 3-3. 후보 밖 → ❌ → allow ⓡ → ⚠
J3 = JUDGE.replace("○○ 2차 1라운드/20. …/공문 3·4회차 멘토링 운영 계획(안) 40.hwpx", "공문 레퍼런스/옛 표본.hwpx")
shutil.copy(os.path.join(R, B2, "공문 레퍼런스", "옛 표본.hwpx"), CLONE)
w(os.path.join(T, "_작업", "2-판단.md"), J3.format(clone="= 기준본", why="옛 표본이 더 맞다"))
cli("baton", Q, "record", "2-판단.md")
g = gate2()
check(g and g[0].startswith("❌") and any("후보 목록에 없다" in x for x in g), "옛 레퍼런스 폴더 파일 → 후보 밖 ❌")
cli("allow", Q, "ⓡ", "옛 표본으로 해 주세요", expect=0)
g = gate2()
check(g and g[0].startswith("✅") and any("사용자 예외" in x for x in g), "사용자 예외 ⓡ → ⚠ 로 내려가 통과")
_, out = cli("gate", Q, show=("사용자 예외 ⓡ",))

# 3-4. 원고를 고친 뒤 pick 을 다시 안 돌림 → ⚠
w(os.path.join(T, "_작업", "1-원고.md"), io.open(os.path.join(T, "_작업", "1-원고.md"), encoding="utf-8").read() + "\n덧붙임\n")
cli("baton", Q, "record", "1-원고.md")
g = gate2()
check(any("원고 rev" in x for x in g), "원고 rev 가 오른 뒤 pick 안 돌림 → ⚠")

# ── 4. 되돌리기 · 되찾기 보고 ───────────────────────────────
_, out = cli("baton", Q, "revert", "2-판단.md", "사용자 지적 — 기준본 다시", expect=0)
check("읽어라" in out and "2-clone.md" in out and "6-readability.md" in out, "revert 뒤 「읽어라」에 2-clone · 6-readability 경로")
check("2-판단.md(rev" in out, "revert 뒤 배턴 줄이 되돌린 뒤 rev 를 찍는다")

# ── 5. 옛 배턴(2.28 꼴) — 시행일 전이면 ⚠, 후면 ❌ ───────────────
OLD = ("## 산출물별 복제원\n| 산출물 | 레퍼런스 파일 | 왜 |\n|---|---|---|\n| 공문 | 공문 레퍼런스/옛 표본.hwpx → `_작업/_구/공문_261120_복제원.hwpx` | 같은 사업 |\n"
       "p1 · 자동번호 없음\n")
w(os.path.join(T, "_작업", "2-판단.md"), OLD)
cli("baton", Q, "record", "2-판단.md")
idx = os.path.join(T, "_작업", "_배턴.json")
j = json.load(io.open(idx, encoding="utf-8"))
j["2-판단.md"]["date"] = "2026-11-10 10:00"
io.open(idx, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False, indent=1))
g = gate2()
check(g and not g[0].startswith("❌") and any("2.29 전 배턴" in x for x in g), "옛 배턴(시행일 전) → 막지 않고 ⚠")
j["2-판단.md"]["date"] = "2026-11-21 10:00"
io.open(idx, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False, indent=1))
g = gate2()
check(g and g[0].startswith("❌") and any("「기준」 절이 없다" in x for x in g), "옛 배턴(시행일 뒤 rev) → ❌")

# ── 6. 하위 결재(변경) — 0순위 ───────────────────────────────
TC = os.path.join(P, "3-1. 1라운드 변경 운영 계획(안)[○○사업 미결재]")
os.makedirs(os.path.join(TC, "붙임문서"))
_, out = cli("pick", "1라운드 변경 운영 계획", expect=0, show=(" 0    ",))
check(re.search(r"^\s+0\s+2026·1200", out, re.M), "변경 결재 → 상위 결재가 0순위")

# ── 7. prepare · refcheck · status ───────────────────────────
cli("prepare", "○○ 3차", "운영 계획(안)", "--project", "○○사업", "--apply", expect=0)
check(not os.path.isdir(os.path.join(R, "○○ 3차", "공문 레퍼런스")), "prepare 가 레퍼런스 폴더를 안 만든다")
_, o = cli("refcheck", expect=0)
check("은퇴" in o and "pick" in o, "[3.4] refcheck — 은퇴를 알리고 대신 쓸 pick 을 가리킨다")
cli("status", expect=None)
cli("selftest", "--full", expect=0)

# ── 8. 2.30 — 읽는 사람 · 편집 지시 · 독자 확인 ─────────────────────
def gate_stage(stage):
    _, o = cli("gate", Q)
    blk, on = [], False
    for l in o.splitlines():
        if stage in l and l.strip()[:1] in "✅❌":
            on = True
            blk.append(l.strip())
            continue
        if on and l.strip().startswith(("❌", "⚠")):
            blk.append(l.strip())
        elif on:
            break
    return blk, o


def set_date(name, day):
    j = json.load(io.open(idx, encoding="utf-8"))
    j[name]["date"] = day
    io.open(idx, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False, indent=1))


# 8-1. 「읽는 사람」 — 시행일 뒤 원고면 없을 때 ❌, 채우면 그 판정이 사라진다
WONKO = io.open(os.path.join(T, "_작업", "1-원고.md"), encoding="utf-8").read()
set_date("1-원고.md", "2026-11-22 09:00")
g, _ = gate_stage("① 원고")
check(any("「읽는 사람」 절이 없다" in x and x.startswith("❌") for x in g), "2.30 원고에 「읽는 사람」 절이 없으면 ❌")
WHO = ("## 읽는 사람\n읽는 사람: 결재권자(팀장 · 부서장)\n무엇을: 1·2회차 멘토링 운영\n왜: 1라운드 운영 계획 3항 집행\n"
       "언제: 2026. 12. 1.(화) ~ 12. 5.(토)\n얼마로: 해당 없음\n누가: 강사 4명 · 참가자 12명\n\n")
w(os.path.join(T, "_작업", "1-원고.md"), WONKO.replace("## 산출물 매핑", WHO + "## 산출물 매핑", 1))
cli("baton", Q, "record", "1-원고.md")
set_date("1-원고.md", "2026-11-22 09:05")
g, _ = gate_stage("① 원고")
check(not any("읽는 사람" in x for x in g), "「읽는 사람」 여섯 줄(「해당 없음」 포함)을 채우면 그 판정이 사라진다")

# 8-2. route — 역할로 찍는다
_, out = cli("route", Q, expect=0)
check("메인이 읽어라" in out, "route 가 「메인이 읽어라」를 찍는다")

# 8-3. 편집 지시 — dispatch → ack, 고쳐 넘기면 ④ 가 막는다
_, out = cli("dispatch", Q, "editor", expect=0, show=("지시문 —",))
check("fork 아님" in out and " ack " in out, "dispatch editor 가 넘길 한 줄과 fork 금지를 찍는다")
ED = os.path.join(T, "_작업", "_지시", "editor-1.md")
ed = io.open(ED, encoding="utf-8").read() if os.path.isfile(ED) else ""
check("{{" not in ed.split("-->", 1)[-1], "편집 지시문에 못 채운 자리가 없다")
check("2-map.md" in ed and "6-readability.md" in ed, "편집 지시문에 2-map · 6-readability 경로")
check("5-close.md" in ed, "[3.5] 편집 지시문에 ⑤ 마무리 절(5-close) 경로")
cli("ack", Q, "editor", expect=0)
g, _ = gate_stage("④ 편집")
check(not any("ack" in x for x in g), "ack 맞음 → ④ 에 지시 판정이 안 뜬다")
cli("dispatch", Q, "editor", expect=0)
io.open(os.path.join(T, "_작업", "_지시", "editor-2.md"), "a", encoding="utf-8").write("\n덧붙인 지시\n")
cli("ack", Q, "editor", expect=1)
g, _ = gate_stage("④ 편집")
check(g and g[0].startswith("❌") and any("바뀌어 넘어갔다" in x for x in g), "지시문을 고쳐 넘기면 ④ ❌")

# 8-4. 독자 — 쪽 이미지 없음 → 문서 글 · 답 파일 · 새 세션 길(answer)
_, out = cli("dispatch", Q, "reader", expect=0, show=("독자가 볼 것",))
RD = os.path.join(T, "_작업", "_지시", "reader-1.md")
rd = io.open(RD, encoding="utf-8").read() if os.path.isfile(RD) else ""
check("1-원고.md" not in rd, "독자 지시문에 원고 경로가 없다")
TX = os.path.join(T, "_작업", "_지시", "reader-1-글-1.txt")
tx = io.open(TX, encoding="utf-8").read() if os.path.isfile(TX) else ""
check("문서 글" in rd and os.path.isfile(TX), "쪽 이미지가 없으면 문서 글을 만들어 준다")
# ★ 2.30.1 실폴더 — 지도 파일에 오류 한 줄만 남았다(capture_output 이중 지정). 본문이 실제로 들어 있는지 본다
check("못 옮겼다" not in tx and "멘토링" in tx and tx.count("\n") >= 5 and "| " in tx,
      "문서 글에 본문과 표 칸 글자가 실제로 들어 있다 (%d줄)" % tx.count("\n"))
RP = os.path.join(T, "_작업", "7-독자.md")
check("| 왜 | 1라운드 운영 계획 3항 집행 |" in io.open(RP, encoding="utf-8").read(), "7-독자.md 「대조」에 원고 답안이 옮겨져 있다")
# ★ 2.30.2 — 독자는 7-독자.md(원고 답안)를 보지 않고 제 답 파일에만 쓴다
AP = os.path.join(T, "_작업", "_지시", "reader-1-답.md")
check(os.path.isfile(AP) and "reader-1-답.md" in rd and RP not in rd, "독자 지시문은 답 파일만 가리키고 7-독자.md 경로는 주지 않는다")
check(os.path.isfile(AP) and "3항 집행" not in io.open(AP, encoding="utf-8").read(), "독자 답 파일에 원고 답안이 없다")
g, _ = gate_stage("⑦ 독자")
check(g and g[0].startswith("❌") and any("「독자 답」이 비었다" in x for x in g), "독자 답 전 → ⑦ ❌")
# 8-4a. 독자 에이전트 길 — ack → 답 파일 → 게이트가 옮긴다 · 앞에 말이 붙은 「찾지 못함」도 잡는다
cli("ack", Q, "reader", expect=0)
io.open(AP, "w", encoding="utf-8").write("## 독자 답\n무엇을: 1·2회차 멘토링 운영 (1쪽)\n왜: 목적 문장은 찾지 못함\n"
                                        "언제: 12. 1.~12. 5. (1쪽)\n얼마로: 찾지 못함\n누가: 멘토 4명 (1쪽)\n멈칫: 없음\n")
g, _ = gate_stage("⑦ 독자")
t7 = io.open(RP, encoding="utf-8").read()
check("목적 문장은 찾지 못함" in t7, "게이트가 독자 답 파일을 7-독자.md 「독자 답」으로 옮겼다")
for k in ("무엇을", "왜", "언제", "얼마로", "누가"):
    t7 = re.sub(r"^\| %s \| ([^|]*) \|  \|" % k, lambda m, k=k: "| %s | %s | ✅ |" % (k, m.group(1)), t7, flags=re.M)
io.open(RP, "w", encoding="utf-8").write(t7)
g, _ = gate_stage("⑦ 독자")
check(g and g[0].startswith("❌") and any("「찾지 못함」인데 ✅" in x and "왜" in x for x in g),
      "「…는 찾지 못함」(앞에 말이 붙음)인데 ✅ → ⑦ ❌ (startswith 로는 놓쳤다)")
# 8-4b. 새 세션 길(answer) — 다시 dispatch
cli("dispatch", Q, "reader", expect=0)
ans = "무엇을: 1·2회차 멘토링 운영 (1쪽)\n왜: 찾지 못함\n언제: 12. 1.~12. 5. (1쪽)\n얼마로: 찾지 못함\n누가: 멘토 4명 (1쪽)\n멈칫: 1쪽 관련 항목만 있다\n"
p_ = subprocess.run([sys.executable, CLI, "--root", R, "answer", Q], input=ans, capture_output=True, text=True)
check(p_.returncode == 0, "answer — 새 세션 독자 답을 넣었다")
t7 = io.open(RP, encoding="utf-8").read()
for k, mk in (("무엇을", "✅"), ("왜", "✅"), ("언제", "✅"), ("얼마로", "✅"), ("누가", "✅")):
    t7 = re.sub(r"^\| %s \| ([^|]*) \|  \|" % k, lambda m, k=k, mk=mk: "| %s | %s | %s |" % (k, m.group(1), mk), t7, flags=re.M)
io.open(RP, "w", encoding="utf-8").write(t7)
g, _ = gate_stage("⑦ 독자")
check(g and g[0].startswith("❌") and any("「찾지 못함」인데 ✅" in x and "왜" in x for x in g), "「왜」를 못 찾았는데 ✅ 로 적으면 ⑦ ❌ (얼마로는 해당 없음이라 통과)")
t7 = t7.replace("| 왜 | 1라운드 운영 계획 3항 집행 | ✅ |", "| 왜 | 1라운드 운영 계획 3항 집행 | ❌ |")
io.open(RP, "w", encoding="utf-8").write(t7)
g, _ = gate_stage("⑦ 독자")
check(g and g[0].startswith("❌") and any("독자 대조 ❌ 왜" in x for x in g), "「왜」 ❌ 가 남으면 ⑦ ❌ (원고·구성 층)")
check(any("사용자가 옮김" in x or "새 세션" in x for x in g), "새 세션 독자 답은 ⚠ 로 보인다")
cli("allow", Q, "ⓧ", "목적은 공문 2항에 있으니 그대로 둬", expect=0)
g, o = gate_stage("⑦ 독자")
check(g and g[0].startswith("✅"), "사용자 예외 ⓧ → ⑦ 통과")
check("독자 답 옮김" in o and "독자 에이전트" in o, "게이트가 독자 확인 경로(옮김·지시)를 사용자에게 보인다")
shutil.copy(A, os.path.join(T, "공문 1·2회차 멘토링 운영 계획(안).hwpx"))
g, _ = gate_stage("⑦ 독자")
check(g and g[0].startswith("❌") and any("독자가 본 뒤 산출물이 바뀌었다" in x for x in g), "독자가 본 뒤 산출물이 바뀌면 ⑦ ❌")

# ── 9. route — 배턴이 다 있어도 다른 게이트가 막으면 ⑦ 하나로 줄이지 않는다 (2.30.2) ─────────
for nm in ("3-진단.txt", "4-편집로그.md", "3-검사.txt", "5-대조.md", "6-렌더.txt"):
    pth = os.path.join(T, "_작업", nm)
    if not os.path.isfile(pth):
        w(pth, "(시험 — 빈 배턴)\n")
        cli("baton", Q, "record", nm)
    if nm == "3-검사.txt":                    # 제작 배턴이 다 있다 — 다음은 마무리
        _, out = cli("route", Q, expect=0)
        _main = out.split("메인이 읽어라", 1)[-1].split("편집에 맡긴다", 1)[0]
        check("5-close.md" in _main and "0-filing.md" in _main,
              "[3.5] route 「마무리」 — 메인이 ⓪ 배치와 ⑤ 마무리 절(5-close)을 읽는다")
_, out = cli("route", Q, expect=0)
check("게이트에 ❌" in out and "그다음 — ⑦" in out, "배턴이 다 있어도 게이트가 막으면 route 가 막는 단계를 먼저 보인다")

# ── 10. 수신 사본 — 받은 문서를 바이트 그대로 붙인다 (2.30.2) ──────────────
import hashlib
_h = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
RECV = os.path.join(T, "_작업", "_구", "수신_안내서.hwpx")
shutil.copy(os.path.join(SK, "attach", "plan-chapters.hwpx"), RECV)
w(os.path.join(T, "_작업", "4-편집.py"),
  "BUILDS = [dict(source='_작업/_구/공문_261120_복제원.hwpx', output='공문 1·2회차 멘토링 운영 계획(안).hwpx', edit=lambda E: None),\n"
  "          dict(source='_작업/_구/수신_안내서.hwpx', output='붙임문서/수신 안내서.hwpx', copy=True)]\n")
cli("build", Q, expect=0)
OUTR = os.path.join(T, "붙임문서", "수신 안내서.hwpx")
check(os.path.isfile(OUTR) and _h(OUTR) == _h(RECV), "수신 사본 — 받은 파일이 바이트 그대로 놓였다")
check("수신 사본" in io.open(os.path.join(T, "_작업", "4-편집로그.md"), encoding="utf-8").read(), "편집 로그에 「수신 사본」으로 남는다")
_, o = cli("gate", Q)
_rl = [l.strip() for l in o.splitlines() if "수신 안내서" in l]
check(any("수신 사본 1개" in l for l in _rl) and not any(l.startswith("❌") for l in _rl),
      "수신 사본은 ④ 빌드 밖·③⑤⑥⑦ 판정에 안 걸리고 ⚠ 로 보인다")
_, o = cli("check", Q)
check("수신 안내서" not in o, "check 는 수신 사본을 돌지 않는다")
# 3.1 — 검사 ⓛ 분량이 배턴에 남는다(복제원과 같은 양 → 막지 않음)
_ck = io.open(os.path.join(T, "_작업", "3-검사.txt"), encoding="utf-8").read()
check("ⓛ 분량 — 서술" in _ck and "1.4배 넘게 긴 산출물 0개" in _ck, "[3.1] check — 검사 ⓛ 분량(복제원 대비)이 `3-검사.txt` 에 남는다 %s"
      % [l for l in _ck.splitlines() if l.startswith("ⓛ")][:3])
with io.open(OUTR, "ab") as f:
    f.write(b"x")
_, o = cli("gate", Q)
check(any(l.strip().startswith("❌") and "수신 안내서" in l for l in o.splitlines()),
      "수신 사본을 한 바이트라도 고치면 보통 산출물이 되어 판정을 받는다")

# ── 11. 기결재 과업 — dispatch 는 --시험 때만 `_작업/` 을 만든다 · 발송본 번호 (2.30.2) ─────────
AT = os.path.join(R, B2, "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]")
if os.path.isdir(os.path.join(AT, "_작업")):
    shutil.rmtree(os.path.join(AT, "_작업"))
cli("dispatch", "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]", "reader", expect=1)
check(not os.path.isdir(os.path.join(AT, "_작업")), "기결재 과업에 dispatch 는 `_작업/` 을 안 만든다 (--시험 없이)")
cli("dispatch", "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]", "reader", "--시험", expect=0)
check(os.path.isfile(os.path.join(AT, "_작업", "_지시", "reader-1.md")), "--시험 이면 기결재 과업에서도 독자 확인을 돌린다")
w(os.path.join(AT, "공문 안내(○○부서장 발송본, ○○실-3211).hwp"), "x")
_, o = cli("approvals")
check("→ `approve`" in o, "[3.4] approvals — 옛 이름은 새 이름(approve)을 알리고 같은 일을 한다")
check("발송본" not in "\n".join(l for l in o.splitlines() if "결재번호가 없다" in l), "approvals 가 「(…발송본, ○○실-3211)」 번호를 읽는다")

# ── 12. 지적이 들어오는 통로 — fix · 재빌드 제한 · _개선.md (2.31) ──────────────────
shutil.copy(RECV, OUTR)                                   # 10 에서 고친 수신 사본을 되돌린다
cli("fix", Q, "날짜가 틀렸어요", expect=2)
_, o1 = cli("fix", Q, "날짜가 틀렸어요", "--layer", "문구", "--file", "공문 1·2회차", expect=0)
_, o1b = cli("fix", Q, "쪽 번호도요", "--layer", "서식", "--file", "공문 1·2회차", expect=0)
check("판단 층으로" not in o1b, "한 말에 든 지적 둘은 한 회차 — 판단 층 안내가 안 뜬다 (2.32.2)")
cli("dispatch", Q, "editor")                               # 편집에 다시 맡긴다 — 다음 지적은 둘째 회차
def _last_editor():
    _f = sorted((f for f in os.listdir(os.path.join(T, "_작업", "_지시")) if re.match(r"editor-\d+\.md$", f)),
                key=lambda f: int(re.findall(r"\d+", f)[0]))[-1]
    return io.open(os.path.join(T, "_작업", "_지시", _f), encoding="utf-8").read()
_et1 = _last_editor()
check("「날짜가 틀렸어요」" in _et1 and "「쪽 번호도요」" in _et1, "편집 지시문에 그 회차 지적 원문이 둘 다 들어간다")
_, o2 = cli("fix", Q, "표 줄이 안 맞아요", "--layer", "서식", "--file", "공문 1·2회차", expect=0)
cli("dispatch", Q, "editor")
_, o3 = cli("fix", Q, "제목 글자가 커요", "--layer", "문구", "--file", "공문 1·2회차", expect=0)
check("판단 층으로" not in o2 and "판단 층으로 올려" in o3, "같은 산출물 문구·서식 지적 셋째 회차에 판단 층 안내 (둘째는 아니다)")
cli("dispatch", Q, "editor", expect=0)
_et = _last_editor()
check("「제목 글자가 커요」" in _et and "「날짜가 틀렸어요」" not in _et, "편집 지시문에는 지난 회차 뒤의 지적 원문만 들어간다")
# 재빌드 제한 — 서식 통과 영수증을 장부에 두고(시험), 4-편집.py 를 바꿔 가며 짓는다
sys.path.insert(0, S)
import proof as _pf, baton as _bt
_rev = _bt.info(T, "2-판단.md").get("rev")
_pf.add(T, "receipt", {"kind": "서식 통과", "fps": {}, "judge_rev": _rev})
_ES = os.path.join(T, "_작업", "4-편집.py")
_base = io.open(_ES, encoding="utf-8").read()
for k_ in (1, 2):
    w(_ES, _base + "# 고침 %d\n" % k_)
    _, o = cli("build", Q, expect=0)
    check("서식 통과 뒤 다시 지었다" in o and "%d번째" % k_ in o, "서식 통과 뒤 %d번째 다시 짓기는 짓고 센다" % k_)
_r0 = _bt.info(T, "4-편집로그.md").get("rev")
_, o = cli("build", Q, expect=0)
check("서식 통과 뒤 다시 지었다" not in o, "같은 스크립트를 다시 돌린 빌드는 세지 않는다")
check("내용이 같다" in o and _bt.info(T, "4-편집로그.md").get("rev") == _r0,
      "같은 내용을 다시 지으면 편집로그 rev 를 안 올린다 — ③⑤⑥ 이 낡지 않는다 (2.32.3)")
w(_ES, _base + "# 고침 3\n")
_, o = cli("build", Q, expect=1)
check("3번째 다시 짓기" in o and "--layer 판단" in o, "서식 통과 뒤 같은 판단으로 세 번째 다시 짓기면 멈춘다")
cli("build", Q, "--again", "그래도 이대로 다시 지어 주세요", expect=0)
_, o = cli("gate", Q)
check("그래도 이대로 다시 지어 주세요" in o, "--again 의 사용자 말이 게이트에 보인다")
w(os.path.join(T, "_작업", "2-판단.md"), io.open(os.path.join(T, "_작업", "2-판단.md"), encoding="utf-8").read() + "\n(판단 다시)\n")
cli("baton", Q, "record", "2-판단.md")
w(_ES, _base + "# 고침 4\n")
_, o = cli("build", Q, expect=0)
check("서식 통과 뒤 다시 지었다" not in o, "2-판단 rev 가 오르면 빌드 셈이 새로 시작한다")
# 판단 층 — revert 안내 · _개선.md 대기 줄 · 같은 꼬리표 둘이면 status 가 알린다
_, o = cli("fix", Q, "작년 양식이 아니라 올해 양식이에요", "--layer", "판단", "--tag", "기준본 연도", expect=0)
check("revert 2-판단.md" in o and "_개선.md" in o, "판단 층 fix — 되돌릴 배턴을 짚고 `_개선.md` 에 남긴다")
_imp = [os.path.join(b_, "_개선.md") for b_ in (os.path.join(R, "공문서 작업 세트"), R) if os.path.isfile(os.path.join(b_, "_개선.md"))]
check(_imp and "판단 지적 — 기준본 연도" in io.open(_imp[0], encoding="utf-8").read(), "`_개선.md` 에 판단 지적 대기 줄")
cli("fix", Q, "또 작년 양식이네요", "--layer", "판단", "--tag", "기준본 연도", expect=0)
_, o = cli("status")
check("판단 지적 반복 — 기준본 연도 2건" in o, "같은 꼬리표 판단 지적 둘이면 status 가 흔적 칸 승격을 알린다")

# ── 13. 보관처 — 바로가기 · 두 벌 보관 · 이관 (2.32 · 도면 9 §8) ─────────────────
sys.path.insert(0, S)
import lnk as _lk, filing as _fl
ST, FM = "○○ 멘토별 증빙", "서식 보관"
with io.open(os.path.join(R, "_설정.md"), "a", encoding="utf-8") as f:
    f.write("\n## 11. 보관처\n| 보관처 | 대상 | 범위 |\n|---|---|---|\n| %s | 멘토 · 평가위원 | ○○사업 |\n| %s | 배포처 | ○○사업 · △△사업 |\n"
            "\n## 12. 경로 접두\n| 접두 | 작업 루트로 |\n|---|---|\n| H:\\시험 드라이브\\Downloads | (작업 루트의 부모) |\n"
            "| C:\\Users\\user\\Downloads | (작업 루트의 부모) |\n바로가기를 새로 만들 때 쓰는 접두: H:\\시험 드라이브\\Downloads\n" % (ST, FM))
SP = os.path.join(R, ST)
_, o0 = cli("status")
n0 = re.search(r"결재 건 (\d+)개", o0) or re.search(r"결재 건 (\d+)", o0)
# 보관처 안 ② 병렬 트리는 과업이 아니다
os.makedirs(os.path.join(SP, B2, "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]", "김멘토"), exist_ok=True)
_, o1 = cli("status")
n1 = re.search(r"결재 건 (\d+)개", o1) or re.search(r"결재 건 (\d+)", o1)
check(n0 and n1 and n0.group(1) == n1.group(1), "보관처 안 ② 병렬 트리를 진도판이 과업으로 세지 않는다 (%s → %s)" % (n0 and n0.group(1), n1 and n1.group(1)))
# 옛 모양 — 원본은 보관처, 결재건에는 파일별 바로가기
os.makedirs(os.path.join(SP, "홍길동", "10. 1R 멘토링"), exist_ok=True)
ORG = os.path.join(SP, "홍길동", "10. 1R 멘토링", "위촉 동의서.pdf"); w(ORG, "위촉 동의서 원본")
ORG2 = os.path.join(SP, "홍길동", "공동 서약서.pdf"); w(ORG2, "두 결재건이 함께 쓰는 서약서")
w(os.path.join(SP, "홍길동", "이력서.pdf"), "어느 결재건도 안 가리킴")
AT2 = os.path.join(R, B2, "20. 3·4회차 멘토링 운영 계획(안)[○○사업 기결재]")
def plink(task_dir, target, nm):
    d = os.path.join(task_dir, "증빙[멘토]"); os.makedirs(d, exist_ok=True)
    lp = os.path.join(d, nm + ".lnk")
    _lk.write(lp, _fl.to_win(target, R), _fl.win_rel(_fl.to_win(target, R), _fl.to_win(d, R)))
    return lp
L1 = plink(T, ORG, "위촉 동의서.pdf")
plink(T, ORG2, "공동 서약서.pdf"); plink(AT2, ORG2, "공동 서약서.pdf")
_bl = os.path.join(T, "증빙[멘토]", "끊긴 것.pdf.lnk")
_lk.write(_bl, "C:\\Users\\user\\Downloads\\없는 곳\\없는 파일.pdf", None)
os.makedirs(os.path.join(T, "붙임문서"), exist_ok=True)
_lk.write(os.path.join(T, "붙임문서", "붙임 바로가기.pdf.lnk"), _fl.to_win(ORG, R), None)
_, o = cli("links", expect=1)
check(re.search(r"정상 \d+ · 끊김 1 · 판독 불가 0", o) and "붙임문서 안 바로가기 — 붙임은 실물이어야 한다(D8) — 1" in o and "C: 1" in o,
      "links — 끊김 1 · 붙임문서 안 바로가기 1 · 대상 드라이브(C:)를 센다")
os.remove(os.path.join(T, "붙임문서", "붙임 바로가기.pdf.lnk"))
check(_fl.resolve(L1, R)[1]["state"] == "정상" and os.path.abspath(_fl.resolve(L1, R)[0]) == os.path.abspath(ORG),
      "resolve — §12 접두 표로 바로가기 대상을 이 환경의 경로로 바꾼다")
# migrate — 미리보기 · 실행 · 사후 대조
_, o = cli("migrate", expect=0)
check("옮길 것 1" in o and "여러 결재건 1" in o and "어디도 안 가리킴 1" in o and "끊긴·판독 불가 바로가기 1" in o,
      "migrate 미리보기 — 옮길 것 1 · 여러 결재건 1 · 안 가리킴 1 · 끊김 1 을 따로 보인다")
cli("migrate", "--apply", expect=2)
_, o = cli("migrate", ST, "--apply", expect=0)
_seq = (_fl.parse_label(os.path.basename(T)) or {}).get("seq")
TWO = os.path.join(SP, B2, os.path.basename(T), "홍길동", "위촉 동의서.pdf")
ONE = os.path.join(SP, "홍길동", "%s %s_위촉 동의서.pdf" % (B2, _seq))
check(os.path.isfile(TWO) and os.path.isfile(ONE) and not os.path.exists(ORG), "migrate --apply — 원본은 ② 로 이동 · ① 로 접두 복사")
check(not os.path.exists(L1) and os.path.isdir(os.path.join(R, "_to_delete")), "파일별 바로가기는 지우지 않고 `_to_delete/` 로")
SL = os.path.join(T, "증빙[멘토]", "%s.lnk" % ST)
check(os.path.isfile(SL) and os.path.abspath(_fl.resolve(SL, R)[0] or "") == os.path.abspath(os.path.dirname(os.path.dirname(TWO))),
      "결재건 바로가기 하나 — ② 의 같은 결재건 폴더를 가리킨다")
check("잃은 것 0" in o, "이관 사후 대조 — 잃은 것 0")
# mirror — 빈 쪽 채움 · 충돌은 멈춤 · --keep
w(os.path.join(os.path.dirname(TWO), "수행 확인서.pdf"), "새로 받은 수행 확인서")
_, o = cli("mirror", expect=0)
check("채울 것 1" in o and "② → ①" in o, "mirror 미리보기 — ② 에 새로 넣은 것을 ① 로 채울 것 1")
cli("mirror", "--apply", expect=0)
check(os.path.isfile(os.path.join(SP, "홍길동", "%s %s_수행 확인서.pdf" % (B2, _seq))), "mirror --apply — ① 에 접두를 붙여 채웠다")
_led = io.open(os.path.join(SP, "_대장.csv"), encoding="utf-8-sig").read()
check("수행 확인서" in _led and "②" in _led, "보관처 `_대장.csv` 에 ①·② 짝이 적힌다")
w(ONE, "고친 다른 판")
_, o = cli("mirror", expect=1)
check("충돌" in o and "위촉 동의서" in o, "mirror — ①·② 지문이 다르면 덮어쓰지 않고 멈춘다")
cli("mirror", "--keep", "②", "위촉 동의서", "② 가 맞아요", expect=0)
check(io.open(ONE, encoding="utf-8").read() == "위촉 동의서 원본" and "② 가 맞아요" in io.open(os.path.join(SP, "_대장_결정.md"), encoding="utf-8").read(),
      "mirror --keep — 사용자 답 쪽으로 맞추고 그 말을 남긴다")
_, o = cli("who", "홍길동", expect=0)
check("① " in o and os.path.basename(T) in o, "who — ① 목록과 ② 결재건")
# prepare · approve — ② 가 따라간다 (⑦⑧)
cli("prepare", B2, "보관처 시험 계획(안)", "--project", "○○사업", "--apply", expect=0)
NT = next(os.path.join(R, B2, d) for d in os.listdir(os.path.join(R, B2)) if "보관처 시험 계획(안)" in d)
NTW = os.path.join(SP, B2, os.path.basename(NT))
check(os.path.isdir(NTW) and os.path.isfile(os.path.join(NT, "증빙[멘토]", "%s.lnk" % ST)), "prepare — ② 결재건 폴더와 결재건 바로가기를 만든다")
os.makedirs(os.path.join(NTW, "김멘토"), exist_ok=True); w(os.path.join(NTW, "김멘토", "동의서.pdf"), "동의서")
os.makedirs(os.path.join(NT, "붙임문서"), exist_ok=True); w(os.path.join(NT, "붙임문서", "동의서.pdf"), "옛 사본")
_, o = cli("route", os.path.relpath(NT, R))
check("② 사람 1 · 파일 1" in o and "원본과 다르다" in o, "route — 증빙 ② 도착 · 미결재 붙임 사본 ↔ ② 원본 ⚠")
cli("mirror", "--apply", expect=0)
cli("approve", os.path.relpath(NT, R), "77", "2026-11-21", "--apply", expect=0)
NT2 = NT.replace("미결재", "기결재"); NTW2 = NTW.replace("미결재", "기결재")
_led = io.open(os.path.join(SP, "_대장.csv"), encoding="utf-8-sig").read()
check(os.path.isdir(NTW2) and not os.path.exists(NTW) and os.path.basename(NTW2) in _led,
      "approve — ⑦ ② 같은 경로를 개명하고 대장 ② 경로를 고친다")
_nl = os.path.join(NT2, "증빙[멘토]", "%s.lnk" % ST)
check(os.path.abspath(_fl.resolve(_nl, R)[0] or "") == os.path.abspath(NTW2), "approve — ⑧ 결재건 바로가기를 새 이름으로 다시 만든다")
import store as _sto
check(os.path.isfile(os.path.join(NT2, "붙임문서", "동의서.pdf")) and _sto.attach_drift(R, NT2) == [],
      "기결재 붙임은 고정 — 원본과 달라도 ⚠ 를 안 띄운다")
# tidy — 결재건 안 실물 증빙이 ② 와 같은 지문이면 정리 후보(옮기지 않는다)
os.makedirs(os.path.join(T, "증빙[멘토]"), exist_ok=True)
shutil.copy(TWO, os.path.join(T, "증빙[멘토]", "위촉 동의서 사본.pdf"))
_, o = cli("tidy")
check("결재건 바로가기로 바꿀 후보" in o and "위촉 동의서 사본.pdf" in o, "tidy — ② 와 같은 실물 증빙을 정리 후보로 보인다(옮기지 않는다)")

# ── 14. 2.32.1 — 사업 층 보관함 · 서식 최신 판 · form · 타기관 양식 ─────────────────
BOX = os.path.join(R, B2, "수신자료[주관사]"); os.makedirs(BOX, exist_ok=True)
EST = os.path.join(SP, "홍길동", "견적서.pdf"); w(EST, "견적서")
_lk.write(os.path.join(BOX, "견적서.pdf.lnk"), _fl.to_win(EST, R), None)
_, o = cli("migrate", ST, expect=0)
check("수신자료[주관사]" in o and "견적서.pdf" in o, "migrate 미리보기 — 사업 층 보관함의 파일별 바로가기도 이관표에 든다 (Q11)")
cli("migrate", ST, "--apply", expect=0)
BTWO = os.path.join(SP, B2, "수신자료[주관사]", "홍길동", "견적서.pdf")
BONE = os.path.join(SP, "홍길동", "%s 수신자료[주관사]_견적서.pdf" % B2)
check(os.path.isfile(BTWO) and os.path.isfile(BONE) and not os.path.exists(EST),
      "보관함 이관 — ② `<사업>/<보관함>/<사람>/` 로 이동 · ① `<사업 폴더> <보관함>_` 로 복사")
_bl2 = os.path.join(BOX, "%s.lnk" % ST)
check(not os.path.exists(os.path.join(BOX, "견적서.pdf.lnk")) and os.path.isfile(_bl2)
      and os.path.abspath(_fl.resolve(_bl2, R)[0] or "") == os.path.abspath(os.path.join(SP, B2, "수신자료[주관사]")),
      "보관함에는 바로가기 하나 — ② 의 같은 보관함 폴더를 가리킨다")
FP = os.path.join(R, FM)
FD = os.path.join(FP, B2, os.path.basename(AT2), "재단"); os.makedirs(FD, exist_ok=True)
FORM = os.path.join(FD, "참가 신청서 양식.hwpx"); shutil.copy(A, FORM)
_, o = cli("status")
check(re.search(r"사업마다 최신 배포 판 — %s \d{6}\(1종 ⚠ 파일 시각\)" % re.escape(B2), o),
      "status — 서식 보관처의 사업마다 최신 배포 판 (배포일을 파일 시각에서 잡으면 ⚠)")
cli("mirror", FM, "--apply", expect=0)
check(any(re.match(r"^\d{6}_참가 신청서 양식\.hwpx$", f) for f in os.listdir(os.path.join(FP, "재단"))),
      "서식 mirror — ① `<배포처>/<배포일>_<서식 이름>`")
_, o = cli("form", "참가신청서", Q, expect=0)
check("고른 판" in o and os.path.basename(AT2) in o and "같은 사업" in o, "form — 같은 사업의 서식 ② 최신 판을 고른다")
_, o = cli("form", "참가신청서", expect=0)
check("⚠" in o and re.search(r"재단.\d{6}_참가 신청서 양식\.hwpx", o), "form — 과업을 안 주면 ① 최신 배포일 판(⚠)")
shutil.copy(A, os.path.join(AT2, "붙임문서", "참가 신청서 양식.hwpx"))
_, o = cli("pick", Q, expect=0)
check("타기관 양식" in o and FM in o, "pick — 서식 대장에 같은 지문이 있는 붙임은 「타기관 양식」")

# ── 15. 2.32.2 — desktop.ini · 없는 보관처 폴더 · 다른 드라이브 안내 ─────────────────
for _d in (os.path.join(T, "붙임문서"), os.path.join(T, "_작업"), os.path.join(SP, "홍길동")):
    w(os.path.join(_d, "desktop.ini"), "[.ShellClassInfo]")
_, o = cli("migrate", ST, expect=0)
check("desktop.ini" not in o, "migrate 가 desktop.ini 를 「어디도 안 가리킴」으로 세지 않는다")
_, o = cli("verify", Q)
check("desktop" not in o, "verify 가 desktop.ini 를 붙임으로 보지 않는다")
_, o = cli("tidy")
check("desktop.ini" not in o, "tidy 가 desktop.ini 를 작업 잔재로 세지 않는다")
check("desktop.ini" not in _fl.count_docs(T)["붙임"], "붙임 셈(route·status·④)에 desktop.ini 가 안 든다 (2.32.3)")
_sp = os.path.join(R, "_설정.md"); _st = io.open(_sp, encoding="utf-8").read()
w(_sp, _st.replace("| %s | 배포처 |" % FM, "| 없는 서식 보관처 | 배포처 | ○○사업 |\n| %s | 배포처 |" % FM, 1))
_, o = cli("status")
check("없는 서식 보관처 — ⚠ 폴더가 없다" in o, "status — §11 에 적혔는데 폴더가 없는 보관처를 알린다")
w(_sp, _st)
_cl = os.path.join(T, "참고 C 드라이브.lnk")                  # C: 접두로 적힌 바로가기 — §12 로 따라간다
_lk.write(_cl, "C:\\Users\\user\\Downloads\\%s\\%s" % (os.path.basename(R), os.path.relpath(EST if os.path.exists(EST) else BONE, R).replace(os.sep, "\\")))
_, o = cli("links", expect=1)
os.remove(_cl)
check("ⓘ 새 접두" in o and "⚠ 새 접두" not in o, "links — 따라가지는 다른 드라이브 바로가기는 ⚠ 목록이 아니라 ⓘ 한 줄")

# ── 16. 2.32.4 — ⑤ 근거 대조 낡음에서 수신 사본 빼기 · revert rev · revert 뒤 수신 사본 ─────────────────
cli("cite", Q)
cli("build", Q, expect=0)
_, o = cli("gate", Q)
check("근거 대조 뒤에 산출물이 바뀌었다" not in o, "⑤ — 수신 사본은 근거 대조 낡음으로 세지 않는다 (2.32.4)")
_hr = _bt.parse_header(_bt.read_text(_bt.path(T, "2-판단.md")))[0]
_ir = _bt.info(T, "2-판단.md")["rev"]
cli("baton", Q, "revert", "2-판단.md", "시험 되돌리기")
_nh = _bt.parse_header(_bt.read_text(_bt.path(T, "2-판단.md")))
check(_bt.info(T, "2-판단.md")["rev"] == max(_hr or 0, _ir or 0) + 1 == _nh[0],
      "revert — 머리줄·색인 rev 중 큰 쪽 + 1 (내려가지 않는다 · 2.32.4)")
check("붙임문서/수신 안내서.hwpx" in _pf.received(T), "revert 로 편집로그가 밀려나도 수신 사본을 알아본다 (2.32.4)")

# ── 17. 2.32.5 — 과업 절대 경로로 지목 ─────────────────
_, o = cli("route", os.path.abspath(T), expect=0)
check("못 찾았다" not in o and os.path.basename(T) in o, "과업 폴더 절대 경로를 주면 그 과업이다 (2.32.5)")
_, o = cli("gate", os.path.abspath(T))
check("못 찾았다" not in o and os.path.basename(T) in o, "gate 도 절대 경로로 지목된다 (2.32.5)")

# ── 18. 2.34 — 작업 폴더는 늘 새로 · 쓰던 폴더의 결재본 들이기(bring) ─────────────────
OLD = tempfile.mkdtemp(prefix="gongmun-e2e-old-")
atexit.register(shutil.rmtree, OLD, True)
_od = os.path.join(OLD, "2025 ○○", "01_운영 계획")
os.makedirs(_od)
SRC = os.path.join(_od, "01_운영 계획(안)_최종.hwpx")
ATT = os.path.join(_od, "붙임1_세부 일정.hwpx")
shutil.copy(G, SRC)
shutil.copy(A, ATT)
_cfg = os.environ.get("GONGMUN_CONFIG_HOME")
os.environ["GONGMUN_CONFIG_HOME"] = os.path.join(tempfile.mkdtemp(prefix="gongmun-e2e-cfg-"))
try:
    _before = sorted(os.listdir(_od))
    _, o = cli("root", OLD, "--apply", expect=0)
    check("작업 루트 연결" in o and "init" in o and sorted(os.listdir(_od)) == _before,
          "[3.3] root — 쓰던 폴더도 작업 폴더로 받고 안의 항목은 그대로 둔다 · 다음은 init")
    _, o = cli("root", R, "--apply", expect=0)
    check("작업 루트 연결" in o, "root — 이 스킬의 작업 폴더(_설정.md 있음)는 다른 PC 에서처럼 그대로 연결한다")
finally:
    if _cfg is None:
        os.environ.pop("GONGMUN_CONFIG_HOME", None)
    else:
        os.environ["GONGMUN_CONFIG_HOME"] = _cfg
BR = ("--business", "○○ 2025", "--project", "○○사업", "--no", "777", "--date", "2025-05-02", "--attach", ATT)
_, o = cli("bring", SRC, *BR, expect=0)
check("미리보기" in o and "공문 운영 계획(안) 777.hwpx" in o and not os.path.isdir(os.path.join(R, "○○ 2025")),
      "bring 미리보기 — 문서명은 파일 이름에서(앞 순번·「최종」을 뗀다) · 아무것도 만들지 않는다")
_, o = cli("bring", SRC, *(BR + ("--apply",)), expect=0)
_bd = os.path.join(R, "○○ 2025")
_t2 = [d for d in (os.listdir(_bd) if os.path.isdir(_bd) else []) if d.endswith("[○○사업 기결재]")]
check(len(_t2) == 1 and os.path.isfile(os.path.join(_bd, _t2[0], "공문 운영 계획(안) 777.hwpx"))
      and os.path.isfile(os.path.join(_bd, _t2[0], "붙임문서", "붙임1_세부 일정.hwpx")),
      "bring --apply — 기결재 과업 · 공문에 번호 꼬리 · 붙임은 붙임문서/ 로 복사")
check(os.path.isfile(SRC) and sorted(os.listdir(_od)) == ["01_운영 계획(안)_최종.hwpx", "붙임1_세부 일정.hwpx"],
      "bring — 쓰던 폴더의 원본은 그대로다(복사)")
_, o = cli("bring", SRC, *(BR + ("--apply",)), expect=1)
check("이미 들였다" in o, "bring — 같은 결재본을 두 번 들이지 않는다")
_, o = cli("pick", "운영 계획", "--보기", "--all", expect=0)
check("777" in o, "들인 결재본이 곧바로 pick 의 후보로 오른다")

# ── 2.35 — 역류 차단: 사례·판례는 작업 폴더에 · `_개선.md` 「관행」 · fix 판단의 기본 「어디」 ─────────────────
_, o = cli("case", expect=0)
check("아직 없다" in o, "case — 대장이 없으면 없다고 한다(만들지 않는다)")
_, o = cli("case", "가독성", "칸 안 나열", "쉼표 나열을 줄마다 하나로", "한 줄에 하나가 먼저 보인다", "--tag", "나열", expect=0)
_cp = next((p_ for p_ in (os.path.join(R, "공문서 작업 세트", "_사례.md"), os.path.join(R, "_사례.md")) if os.path.isfile(p_)), None)
check(_cp is not None and "칸 안 나열" in io.open(_cp, encoding="utf-8").read(), "case 가독성 — 작업 폴더의 `_사례.md` 에 쌓인다(스킬 문서가 아니다)")
for _i in range(3):
    _, o = cli("case", "판례", "규칙에 없는 자리 %d" % _i, "이렇게 판정", "근거", "다음엔 이렇게", "--tag", "수신 사본", expect=0)
check("이 폴더의 규칙으로 올릴 때다" in o and "스킬 문서로는 올리지 않는다" in o, "case 판례 — 같은 꼬리표 셋째에 「이 폴더의 규칙으로」(스킬로 올리지 않는다)")
_, o = cli("case", "판례", "하나만", expect=2)
check("case 판례" in o, "case — 칸이 모자라면 쓰는 법을 찍고 멈춘다")
_, o = cli("note", "이 기관은 붙임 줄을 이렇게 적는다", "`_설정.md` 에", "대기", "관행", expect=0)
check("배포자에게 보내지 않는다" in o, "note … 관행 — 배포자에게 가지 않는 줄이라고 알린다")
_, o = cli("note", "표 검사 오탐", "check.py", "대기", "코드", expect=0)
check("배포자에게 전한다" in o, "note … 코드 — 스킬 결함은 배포자에게")
_, o = cli("status", expect=0)
check("사례 1건 · 판례 3건" in o and "같은 판정 3건" in o, "status — 사례 대장 건수와 셋 쌓인 꼬리표를 찍는다")

# ── 3.0 — 사용자 층: 새 작업 폴더가 쓰던 폴더의 라벨 체계를 물려받고, 결재본을 세어 문서 관행을 채운다 ──────────
N3 = os.path.join(os.path.dirname(R), os.path.basename(R) + "_3.0 새 폴더")
O3 = os.path.join(os.path.dirname(R), os.path.basename(R) + "_3.0 쓰던 폴더")
for _d in (N3, O3):
    shutil.rmtree(_d, ignore_errors=True)
atexit.register(shutil.rmtree, N3, True)
atexit.register(shutil.rmtree, O3, True)
os.environ["GONGMUN_CACHE_HOME"] = tempfile.mkdtemp(prefix="gongmun-e2e-cache-")
atexit.register(shutil.rmtree, os.environ["GONGMUN_CACHE_HOME"], True)


def cli3(*args, expect=None):
    p_ = subprocess.run([sys.executable, CLI, "--root", N3] + list(args), capture_output=True, text=True)
    ok_ = expect is None or p_.returncode == expect
    RESULTS.append((ok_, "[3.0] %s → exit %d%s" % (" ".join(a[:30] for a in args), p_.returncode, "" if ok_ else " (기대 %s)" % expect)))
    return p_.returncode, p_.stdout + p_.stderr


w(os.path.join(N3, "_설정.md"), "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n| 결재번호 접두어 | ○○팀- |\n\n"
  "## 2. 사업명\n\n```\n○○사업\n```\n\n## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n| 2026-01-01 | 최초 작성 | 사용자 입력 |\n")
_names3 = ["01_운영 계획(안)_250301[완료]", "02_평가 계획(안)_250401[완료]", "03_결과보고_250501[완료]", "04_추가 모집 계획(안)_250601[진행]"]
for _i, _n in enumerate(_names3):
    _d = os.path.join(O3, "○○사업", "2025", _n)
    os.makedirs(_d)
    shutil.copy(os.path.join(SK, "gongmun", "plan-internal.hwpx"), os.path.join(_d, "공문 %s.hwpx" % _n.split("_")[1]))
    shutil.copy(os.path.join(SK, "attach", "plan-chapters.hwpx"), os.path.join(_d, "붙임 %s.hwpx" % _n.split("_")[1]))
_old3 = sorted(os.path.join(r_, f_) for r_, _ds, fs_ in os.walk(O3) for f_ in fs_)

_, o = cli3("profile", expect=0)
check("절이 아직 없다" in o and "막는 항목 0개" in o, "[3.0] profile — 새 폴더는 절이 없어도 기본값(편람)으로 돌고 아무것도 막지 않는다")
_, o = cli3("survey", O3, expect=0)
check("{순번}_{문서명}_{날짜}[{결재상태}]" in o and "결재 전 = `진행` · 결재 뒤 = `완료`" in o and "결재본 후보" in o,
      "[3.0] survey — 쓰던 폴더의 이름에서 라벨 형식 · 상태 낱말 · 결재본 후보를 읽는다")
_, o = cli3("survey", O3, "--adopt", "--apply", expect=0)
check("✔ 적었다" in o and _old3 == sorted(os.path.join(r_, f_) for r_, _ds, fs_ in os.walk(O3) for f_ in fs_),
      "[3.0] survey --adopt — 새 작업 폴더 §3 에 적고 쓰던 폴더는 그대로다")
os.makedirs(os.path.join(N3, "○○사업", "2026"))
_, o = cli3("prepare", "○○사업/2026", "운영 계획(안)", "--project", "○○사업", "--apply", expect=0)
_t3 = [d for d in os.listdir(os.path.join(N3, "○○사업", "2026")) if d.endswith("[진행]")]
check(len(_t3) == 1 and re.match(r"^1_운영 계획\(안\)_\d{6}\[진행\]$", _t3[0]) is not None,
      "[3.0] prepare — 이 폴더의 라벨 형식으로 과업을 짓는다 (%s)" % (_t3[:1] or "없음"))
check("## 14. 문서 관행" in io.open(os.path.join(N3, "_설정.md"), encoding="utf-8").read(),
      "[3.0] 첫 과업을 만들 때 「문서 관행」 절이 기본값으로 선다")
for _i, _n in enumerate(_names3[:3]):                        # 결재본 3건을 들인다 — 공문 + 붙임
    _d = os.path.join(O3, "○○사업", "2025", _n)
    _ttl = _n.split("_")[1]
    _, o = cli3("bring", os.path.join(_d, "공문 %s.hwpx" % _ttl), "--business", "○○사업/2025", "--project", "○○사업",
                "--no", str(101 + _i), "--date", "2025-0%d-02" % (3 + _i), "--title", _ttl, "--attach", os.path.join(_d, "붙임 %s.hwpx" % _ttl), "--apply", expect=0)
_b3 = sorted(os.listdir(os.path.join(N3, "○○사업", "2025"))) if os.path.isdir(os.path.join(N3, "○○사업", "2025")) else []
check(len(_b3) == 3 and all(x.endswith("[완료]") for x in _b3), "[3.0] bring — 들인 결재본이 이 폴더의 형식·「결재 뒤」 낱말로 선다 (%s)" % (_b3[:1] or "없음"))
_, o = cli3("status", expect=0)
check("문서 관행 — 3.0 전에 쓰던" not in o, "[3.0] status — 새 폴더에는 이사 안내 줄이 없다(할 일이 없으면 조용하다)")
_, o = cli3("profile", "build", "--apply", expect=0)
check("결재본 6건을 쟀다" in o and "확정으로 올릴 만한 항목" in o and "✔" in o, "[3.0] profile build — 결재본 6건을 재어 잠정으로 적고 확정은 제안만 한다")
_, o = cli3("profile", expect=0)
check("| 줄 나눔 | 어절 | 잠정 |" in o and "막는 항목 0개" in o, "[3.0] 잠정은 알리기만 — 막는 항목이 없다")
_, o = cli3("profile", "confirm", "셀 세로 정렬", "", "--apply", expect=2)
check("사용자 말" in o, "[3.0] profile confirm — 사용자 말 없이는 확정하지 않는다")
_, o = cli3("profile", "confirm", "줄 나눔", "네 어절 단위가 맞아요", "--apply", expect=0)
_, o = cli3("profile", expect=0)
check("| 줄 나눔 | 어절 | 확정 |" in o and "막는 항목 1개" in o, "[3.0] profile confirm — 사용자 말로 확정하면 그 항목부터 막는다")
_, o = cli3("approve", _t3[0] if _t3 else "x", "301", "2026-12-02", "--apply", expect=0)
_a3 = [d for d in os.listdir(os.path.join(N3, "○○사업", "2026")) if d.endswith("[완료]")]
check(len(_a3) == 1 and _a3[0].startswith("1_운영 계획(안)_"), "[3.0] approve — 결재 전환이 이 폴더의 낱말로 상태만 바꾼다 (%s)" % (_a3[:1] or "없음"))
_, o = cli3("doctor", expect=None)
check("문서 관행  ✅" in o and "폴더 깊이  ✅ 가장 깊은 곳" in o and not re.search(r"— \((Name|Attribute|Type|Key)Error\)", o),
      "[3.0] doctor — 문서 관행 · 폴더 깊이 줄이 살아 있다(죽은 줄 없음 · 3.0.1)")
os.makedirs(os.path.join(N3, "○○사업", "2026", "1차", "세부"), exist_ok=True)
_, o = cli3("prepare", "○○사업/2026/1차/세부", "계획(안)", "--project", "○○사업", "--apply", expect=1)
check("깊이 한도" in o, "[3.0] prepare — 깊이 한도(결재 건 5단계)를 넘으면 만들지 않는다")

# 3.0 — 작업 폴더에 스킬 원본이 없는 것이 정상이다 · 결재본에서 기관 값 후보 읽기 · 2.x 에서 쓰던 폴더 이사
_, o = cli3("skills", expect=0)
check("스킬 원본이 없다" in o and "설치본" in o, "[3.0] skills — 작업 폴더에 원본이 없으면 설치본의 판만 알린다")
_org3 = []
for _i, (_head, _no) in enumerate((("가나시청", "민원과-1203(2026. 3. 16.)"), ("가나시청", "민원과-88(2026. 1. 9.)"))):
    _f = os.path.join(N3, "..", os.path.basename(N3) + "_결재본%d.hwpx" % _i)
    with zipfile.ZipFile(os.path.join(SK, "gongmun", "plan-internal.hwpx")) as _zi, zipfile.ZipFile(_f, "w", zipfile.ZIP_DEFLATED) as _zo:
        for _it in _zi.infolist():
            _data = _zi.read(_it.filename)
            if _it.filename == "Contents/section0.xml":
                _x = _data.decode("utf-8").replace("<hp:t>○○○</hp:t>", "<hp:t>%s</hp:t>" % _head, 1)
                _data = _x.replace("○○○과-0000(0000. 0. 0.)", _no, 1).encode("utf-8")
            _zo.writestr(_it, _data)
    _org3.append(os.path.abspath(_f))
    atexit.register(lambda p=_org3[-1]: os.path.isfile(p) and os.remove(p))
_p = subprocess.run([sys.executable, os.path.join(os.path.dirname(CLI), "setup.py"), "--read"] + _org3, capture_output=True, text=True)
o = _p.stdout + _p.stderr
check(_p.returncode == 0 and "`민원과-` (2건)" in o and "`가나시청` (2건)" in o and "적지 않는다" in o,
      "[3.0] setup.py --read — 결재본에서 결재번호 앞부분 · 부서 · 기관명 후보를 읽어 보여 준다")
# 3.0.1 — 받은 `.skill` 로 PC 의 설치본 폴더를 맞춘다 (작업 폴더에 원본이 없어 `skills --apply` 의 길이 끊겼다)
import skillpack as _skp3
_h3 = tempfile.mkdtemp(prefix="gongmun-e2e-home-")
atexit.register(shutil.rmtree, _h3, True)
_src3 = os.path.dirname(os.path.dirname(CLI))
_zp3 = os.path.join(_h3, "gongmun-시험.skill")
_skp3.build(_skp3.collect(_src3), _zp3)
_inst3 = os.path.join(_h3, ".aside", "u", "0", "skills", "user", "gongmun")
shutil.copytree(_src3, _inst3, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
w(os.path.join(_inst3, "VERSION"), "2.34.1\n")
_env3 = dict(os.environ, HOME=_h3, USERPROFILE=_h3, GONGMUN_QUIET_ENGINE="1")
_p = subprocess.run([sys.executable, CLI, "--root", N3, "skills", "--from", _zp3], capture_output=True, text=True, env=_env3)
o = _p.stdout + _p.stderr
check(_p.returncode == 1 and "❌ 설치본 Aside 2.34.1" in o and io.open(os.path.join(_inst3, "VERSION")).read().strip() == "2.34.1",
      "[3.0.1] skills --from — 받은 묶음과 설치본 폴더를 대조한다(미리보기는 안 바꾼다)")
_p = subprocess.run([sys.executable, CLI, "--root", N3, "skills", "--from", _zp3, "--apply"], capture_output=True, text=True, env=_env3)
o = _p.stdout + _p.stderr
check(_p.returncode == 0 and "맞췄다" in o and io.open(os.path.join(_inst3, "VERSION")).read().strip() == io.open(os.path.join(_src3, "VERSION")).read().strip(),
      "[3.0.1] skills --from --apply — 설치본 폴더를 받은 묶음대로 맞춘다")
_p = subprocess.run([sys.executable, CLI, "--root", N3, "skills"], capture_output=True, text=True, env=_env3)
check("이 PC 의 설치본 폴더 — Aside" in (_p.stdout + _p.stderr), "[3.0.1] skills — 이 PC 에 깔린 설치본 폴더와 판을 함께 알린다")
# 3.0.2 — 작업 폴더에 옛 판 원본이 남은 채(이사 전) 새 판 설치본으로 돌린다: 옛 원본을 기준으로 「같다」고 하지 않고, 설치본을 옛 판으로 내리지 않는다
_s3 = os.path.join(os.path.dirname(R), os.path.basename(R) + "_3.0 옛 원본")
shutil.rmtree(_s3, ignore_errors=True)
atexit.register(shutil.rmtree, _s3, True)
w(os.path.join(_s3, "_설정.md"), "## 1. 기관\n\n| 항목 | 값 |\n|---|---|\n| 기관명 | ○○기관 |\n\n## 9. 변경 기록\n\n| 일자 | 무엇을 | 근거 |\n|---|---|---|\n")
w(os.path.join(_s3, "공문서 작업 세트", "gongmun", "SKILL.md"), "---\nname: gongmun\n---\n")
w(os.path.join(_s3, "공문서 작업 세트", "gongmun", "VERSION"), "2.34.1\n")
os.makedirs(os.path.join(_s3, "공문서 작업 세트", "_배포"))
w(os.path.join(_inst3, "VERSION"), "2.34.1\n")
_p = subprocess.run([sys.executable, CLI, "--root", _s3, "skills"], capture_output=True, text=True, env=_env3)
o = _p.stdout + _p.stderr
check(_p.returncode == 0 and "옛 판이다" in o and "이 PC 의 설치본 폴더 — Aside 판 2.34.1 ← 판이 다르다" in o and "배포본과 같다" not in o,
      "[3.0.2] skills — 옛 원본이 남은 폴더: 옛 판이라고 알리고 PC 사본의 판 차이를 보인다(「같다」고 하지 않는다)")
_p = subprocess.run([sys.executable, CLI, "--root", _s3, "skills", "--apply"], capture_output=True, text=True, env=_env3)
check(_p.returncode == 1 and "하지 않았다" in (_p.stdout + _p.stderr) and not os.listdir(os.path.join(_s3, "공문서 작업 세트", "_배포")),
      "[3.0.2] skills --apply — 옛 원본으로 묶거나 설치본을 내리지 않는다")

_, o = cli("profile", expect=0)
check("3.0 전에 쓰던 작업 폴더" in o and "막는 항목 12개" in o, "[3.0] 2.x 에서 쓰던 폴더 — 절이 없어도 전과 같게 막는다(12개 확정)")
_, o = cli("status", expect=0)
check("★ 문서 관행 — 3.0 전에 쓰던 폴더다" in o and "profile adopt" in o, "[3.0.1] status — 2.x 에서 쓰던 폴더에는 이사 안내 한 줄")
_, o = cli("profile", "adopt", "--apply", expect=0)
_, o = cli("profile", expect=0)
check("3.0 전에 쓰던 작업 폴더" not in o and "막는 항목 12개" in o and "| 줄 나눔 | 어절 | 확정 |" in o,
      "[3.0] profile adopt — 2.x 고정값을 이 폴더의 `_설정.md` 에 확정으로 적는다 · 막는 것은 그대로")
_, o = cli("status", expect=0)
check("문서 관행 — 3.0 전에 쓰던" not in o, "[3.0.1] status — 이사한 뒤에는 안내 줄이 사라진다")
_, o = cli("doctor", expect=None)
check("폴더 깊이" in o and "가장 깊은 곳" in o and not re.search(r"— \((Name|Attribute|Type|Key)Error\)", o),
      "[3.0.1] doctor — 쓰던 폴더에서도 죽은 줄이 없다")

# 3.0.5 — 공개판 내기(tools/publish.py): 저장소를 통째로 베껴 임시 git 저장소로 만들고 실제로 뽑아 본다
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PB = os.path.join(os.path.dirname(R), os.path.basename(R) + "_3.0.5 공개판")
shutil.rmtree(_PB, ignore_errors=True)
atexit.register(shutil.rmtree, _PB, True)
_dev, _out = os.path.join(_PB, "dev"), os.path.join(_PB, "out")
_G = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]


def _git(*a, cwd=None):
    return subprocess.run(_G + list(a), cwd=cwd or _dev, capture_output=True, text=True)


def _pub(*a):
    _r = subprocess.run([sys.executable, os.path.join(_dev, "tools", "publish.py")] + list(a),
                        capture_output=True, text=True, env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    return _r.returncode, _r.stdout + _r.stderr


if not os.path.isfile(os.path.join(_REPO, "tools", "publish.py")) or shutil.which("git") is None:
    RESULTS.append((None, "[3.0.5] 공개판 내기 — 건너뜀(저장소 밖이거나 git 이 없다)"))
else:
    shutil.copytree(_REPO, _dev, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "*.skill"))
    _git("init", "-q", "-b", "main")
    _git("remote", "add", "origin", "https://github.com/someone/dev-repo.git")
    _meta = json.load(io.open(os.path.join(_dev, ".claude-plugin", "plugin.json"), encoding="utf-8"))
    _old = re.search(r"github\.com/([^/]+/[^/]+?)/?$", _meta["repository"]).group(1)
    _git("add", "-A")
    _git("commit", "-q", "-m", "c")
    rc, o = _pub(_out, "--repo", "someone/dev-repo")
    check(rc == 1 and "이름이 개발 저장소와 같다" in o and not os.path.exists(_out),
          "[3.0.5] 공개판 — 개발 저장소와 같은 이름으로는 내지 않는다(이력이 드러난다)")
    rc, o = _pub(_out, "--repo", "someone/pub-repo")
    _rd = lambda *q: io.open(os.path.join(_out, *q), encoding="utf-8").read()   # noqa: E731
    check(rc == 0 and "걸린 것 없음" in o and os.path.isfile(os.path.join(_out, "skills", "gongmun", "scripts", "cli.py"))
          and not os.path.exists(os.path.join(_out, "tools", "publish.py")) and not os.path.exists(os.path.join(_out, ".git")),
          "[3.0.5] 공개판 — 커밋된 파일을 한 벌로 뽑는다(이력 없이 · 내는 도구는 빼고)")
    _pj = json.loads(_rd(".claude-plugin", "plugin.json"))
    check(_pj["repository"].endswith("github.com/someone/pub-repo") and _pj["license"] == "Apache-2.0"
          and _old not in _rd("README.md") and "someone/pub-repo" in _rd("README.md"),
          "[3.0.5] 공개판 — 저장소 주소를 공개 저장소로 바꾼다")
    check("비공개 저장소" not in _rd("README.md") and "공개판에서만" not in _rd("README.md")
          and "someone/pub-repo/releases" in _rd("README.md"),
          "[3.0.5] 공개판 — 비공개 구간은 걷고 공개판 구간은 드러낸다")
    check(_rd("LICENSE").lstrip().startswith("Apache License") and "Copyright" in _rd("NOTICE")
          and "Copyright" in _rd("skills", "gongmun", "NOTICE.md") and os.path.isfile(os.path.join(_out, "skills", "gongmun-readability", "LICENSE.md")),
          "[3.0.5] 공개판 — 사용권(Apache-2.0)과 저작자 표시(NOTICE)가 저장소와 스킬 둘에 실린다")
    # 받아 둔 공개 저장소 위에 덮어쓰기 — .git 은 남기고, 없어진 파일은 지운다
    subprocess.run(_G + ["init", "-q", "-b", "main"], cwd=_out, capture_output=True)
    subprocess.run(_G + ["remote", "add", "origin", "https://github.com/someone/pub-repo.git"], cwd=_out, capture_output=True)
    w(os.path.join(_out, "없어진 파일.md"), "옛 판에만 있던 것\n")
    rc, o = _pub(_out, "--repo", "someone/pub-repo")
    check(rc == 0 and "이어서" in o and os.path.isdir(os.path.join(_out, ".git")) and not os.path.exists(os.path.join(_out, "없어진 파일.md"))
          and os.path.isfile(os.path.join(_out, "README.md")),
          "[3.0.5] 공개판 — 받아 둔 공개 저장소 위에 덮어쓴다(.git 은 그대로 · 없어진 파일은 지운다)")
    rc, o = _pub(_out, "--repo", "someone/other-repo")
    check(rc == 1 and "다른 저장소다" in o, "[3.0.5] 공개판 — 출력 폴더가 다른 저장소면 덮어쓰지 않는다")
    rc, o = _pub(os.path.join(_dev, "x"), "--repo", "someone/pub-repo")
    check(rc == 1 and "개발 저장소 안이다" in o, "[3.0.5] 공개판 — 개발 저장소 안으로는 내지 않는다")
    # 걸리는 것 — 전자우편 · 개인 폴더 경로 · 올리면 안 되는 파일 · 이름(--words)
    _before = _rd("README.md")
    w(os.path.join(_dev, "README.md"), io.open(os.path.join(_dev, "README.md"), encoding="utf-8").read() + "\n문의 gildong" + "@" + "some-corp.co.kr · C:\\Users" + "\\gildong\\문서\n")   # 이 파일이 검사에 걸리지 않게 끊어 쓴다
    rc, o = _pub(_out, "--repo", "someone/pub-repo")
    check(rc == 1 and "커밋하지 않은 변경" in o, "[3.0.5] 공개판 — 커밋하지 않은 변경이 있으면 멈춘다")
    w(os.path.join(_dev, "skills", "gongmun", "scrub.py"), "# 낱말\n")
    _git("add", "-A")
    _git("commit", "-q", "-m", "c2")
    rc, o = _pub(_out, "--repo", "someone/pub-repo")
    check(rc == 1 and "전자우편 주소 — README.md" in o and "개인 폴더 경로 — README.md" in o and "올리면 안 되는 파일 — skills/gongmun/scrub.py" in o
          and "gildong" not in o and _rd("README.md") == _before,
          "[3.0.5] 공개판 — 전자우편 · 개인 폴더 경로 · 올리면 안 되는 파일이 있으면 내지 않고 출력 폴더도 그대로 둔다(값은 찍지 않는다)")
    _git("reset", "-q", "--hard", "HEAD~1")
    _wf = os.path.join(_PB, "낱말.txt")
    _word = "마바사" + "진흥원"   # 이 파일이 검사에 걸리지 않게 끊어 쓴다
    w(_wf, "# 기관 낱말\n%s\n" % _word)
    rc, o = _pub(_out, "--repo", "someone/pub-repo", "--words", _wf)
    check(rc == 0 and "낱말 1개 : 걸린 것 없음" in o, "[3.0.5] 공개판 — 낱말 파일로 이름까지 검사한다(없으면 통과)")
    w(os.path.join(_dev, "skills", "gongmun", "references", "setup.md"),
      io.open(os.path.join(_dev, "skills", "gongmun", "references", "setup.md"), encoding="utf-8").read() + "\n%s 예시\n" % _word)
    _git("add", "-A")
    _git("commit", "-q", "-m", "c3")
    rc, o = _pub(_out, "--repo", "someone/pub-repo", "--words", _wf)
    check(rc == 1 and "이름 — " in o and _rd("README.md") == _before, "[3.0.5] 공개판 — 낱말이 하나라도 있으면 내지 않는다")


# ── 3.2 서식 입히기 — 같은 종류 결재본이 없는 작업 폴더(②단계) ─────────────────────────────
#   위 작업 폴더에는 다른 사업의 같은 종류(계획) 결재본이 있어 ①단계가 된다 — 따로 판 작업 폴더에서 본다
R32 = tempfile.mkdtemp(prefix="gongmun-e2e-32-")
atexit.register(shutil.rmtree, R32, True)


def cli32(*args, expect=None):
    p = subprocess.run([sys.executable, CLI, "--root", R32] + list(args), capture_output=True, text=True)
    ok = expect is None or p.returncode == expect
    RESULTS.append((ok, "[3.2] %s → exit %d%s" % (" ".join(a[:30] for a in args), p.returncode, "" if ok else " (기대 %s)" % expect)))
    return p.returncode, p.stdout + p.stderr


w(os.path.join(R32, "_설정.md"), io.open(os.path.join(R, "_설정.md"), encoding="utf-8").read())
_d = os.path.join(R32, B2, "8. 1라운드 결과보고[○○사업 기결재]")
os.makedirs(os.path.join(_d, "붙임문서"))
_real(G, os.path.join(_d, "공문 1라운드 결과보고 2900.hwpx"))
_real(A, os.path.join(_d, "붙임문서", "1라운드 결과보고.hwpx"))
T32 = os.path.join(R32, B2, "25. 1·2회차 멘토링 운영 계획(안)[○○사업 미결재]")
os.makedirs(os.path.join(T32, "붙임문서"))
cli32("start", Q, expect=0)
_, out = cli32("study", Q, expect=0)
check("공문 ②단계 · 붙임 ②단계" in out and "서식 입히기" in out, "[3.2] study — 같은 종류(계획) 결재본이 없으면 ②단계 서식 입히기를 찍는다")
smt = io.open(os.path.join(T32, "_작업", "1-기준본.md"), encoding="utf-8").read()
_m = re.search(r"<!-- 구성 대조 칸: (.*?) -->", smt)
K32 = _m.group(1).split(" | ") if _m else []
check("붙임 · Ⅲ. 소요 예산" in K32 and "공문 · 1. 관련" in K32 and "<!-- 표준 구성 칸:" in smt and "서식원" in smt,
      "[3.2] study — 구성 대조 칸은 유형 표준 구성(계획) · 서식원과 분량 기준을 적는다 %s" % K32[:3])
_, out = cli32("pick", Q, expect=0)
c32 = io.open(os.path.join(T32, "_작업", "2-후보.txt"), encoding="utf-8").read()
STY = {k: rel for _s, k, rel in re.findall(r"^서식지문 (\S+) (공문|붙임) (.+)$", c32, re.M)}
check("단계 — 공문 ②단계 · 붙임 ②단계" in c32 and set(STY) == {"공문", "붙임"} and "결과보고" in STY.get("붙임", ""),
      "[3.2] pick — 2-후보.txt 에 단계 줄과 서식 후보(다른 종류 결재본)·서식지문")
_rows = "".join("| %s | %s | %s | %s |\n" % ((k, "—", "뺌", "1회성 운영이라 후속 일정이 없다") if "향후" in k else (k, k.split(" · ", 1)[1], "같음", ""))
                for k in K32)
W32 = ("<!-- rev: 1 -->\n# 원고\n\n조사: 생략 — 자료가 충분하다\n\n## 읽는 사람\n읽는 사람: 결재권자(팀장)\n무엇을: 1·2회차 멘토링 운영\n"
       "왜: 연간 계획 집행\n언제: 2027. 3. 15.(월) ~ 3. 22.(월)\n얼마로: 강사료 1,600,000원\n누가: 참가 30명\n\n"
       "## 기준본에서 읽은 것\n- 붙임은 상자 장 머리(Ⅰ)와 1. · 가. 두 단계 기호\n- 항목은 한 줄 — 「이름: 값」 꼴\n- 공문은 1. 관련 · 2. 한 문장과 가.~ 개요\n\n"
       "## 구성 대조\n| 기준본 장 | 원고 장 | 판정 | 사유 |\n|---|---|---|---|\n" + _rows + "\n"
       "## 산출물 매핑\n| 절 | 산출물 | 자리 |\n|---|---|---|\n| A. 공문 | 공문 1·2회차 멘토링 운영 계획(안).hwpx | 과업 폴더 루트 |\n"
       "| B. 붙임문서 | 1·2회차 멘토링 운영 계획(안).hwpx | 붙임문서/ |\n\n"
       "## A. 공문\n제목: 1·2회차 멘토링 운영 계획(안)\n1. 관련: ○○과-1200(2026. 5. 2.) 「1라운드 운영 계획(안)」\n"
       "2. 1·2회차 멘토링을 아래와 같이 운영하고자 합니다.\n  가. 일시: 2027. 3. 15.(월) ~ 3. 22.(월)\n"
       "  나. 소요 예산: 금1,600,000원(금일백육십만원)\n붙임  1·2회차 멘토링 운영 계획(안) 1부.  끝.\n\n"
       "## B. 붙임문서\n1·2회차 멘토링 운영 계획(안)\n\nⅠ. 개요\n1. 목적: 참가팀 사업화 역량 강화\n2. 대상: 참가 30명\n\n"
       "Ⅱ. 세부 운영 내용\n1. 1회차: 문제 정의 멘토링\n2. 2회차: 시제품 점검 멘토링\n\nⅢ. 소요 예산\n"
       "| 비목 | 산출 내역 | 금액(원) |\n|---|---|---|\n| 강사료 | 200,000원 × 8회 | 1,600,000 |\n| 합계 | | 1,600,000 |\n")
w(os.path.join(T32, "_작업", "1-원고.md"), W32)
cli32("baton", Q, "record", "1-원고.md", expect=0)
cli32("verify", Q)
_, out = cli32("confirm", Q, "원고 좋아요 진행해", expect=0)
check("뺐다" not in out, "[3.2] confirm — 표준 구성의 선택 장(향후 일정)을 뺀 것은 알리지 않는다")
cli32("pick", Q, expect=0)
J32 = ("# 2-판단\n\n## 기준\n| 산출물 | 기준본 | 연도·번호 | 순위 | 복제원 | 사유 |\n|---|---|---|:---:|---|---|\n"
       "| 공문 1·2회차 멘토링 운영 계획(안).hwpx | 없음 — 서식 입히기 | — | — | %s | 같은 종류(계획) 결재본이 없다 |\n"
       "| 붙임문서/1·2회차 멘토링 운영 계획(안).hwpx | 없음 — 서식 입히기 | — | — | %s | 같은 종류 결재본이 없다 |\n"
       "구성 유형: 공문 + 붙임 1\n\n## 복제 지도\n서식 입히기 — 원고 절로 짓는다 · 자동번호 없음\n") % (STY.get("공문"), STY.get("붙임"))
w(os.path.join(T32, "_작업", "2-판단.md"), J32)
cli32("baton", Q, "record", "2-판단.md", expect=0)
# ① 다른 종류 결재본을 복제해 고치면 게이트 ② 가 막는다(3.2 시행 뒤 · 이 판단은 오늘 rev)
w(os.path.join(T32, "_작업", "4-편집.py"),
  "BUILDS = [dict(source=%r, output='붙임문서/1·2회차 멘토링 운영 계획(안).hwpx', edit=lambda E: None)]\n" % STY.get("붙임"))
_, out = cli32("gate", Q)
check("서식 입히기로 짓는다" in out, "[3.2] 게이트 ② — ②단계 종류에서 다른 종류 결재본을 복제해 고치면 막는다")
# ② 서식 입히기 — 서식원 글(표지 날짜 칸)이 남으면 빌드가 멈춘다 → edit 으로 바꾸면 지어진다
BUILD32 = ("%sBUILDS = [\n    dict(source=%r, output='공문 1·2회차 멘토링 운영 계획(안).hwpx', compose='A. 공문'),\n"
           "    dict(source=%r, output='붙임문서/1·2회차 멘토링 운영 계획(안).hwpx', compose='B. 붙임문서'%s),\n]\n")
w(os.path.join(T32, "_작업", "4-편집.py"), BUILD32 % ("", STY.get("공문"), STY.get("붙임"), ""))
_, out = cli32("build", Q, expect=1)
check("서식원 글이" in out and "산출물은 쓰지 않았다" in out
      and not os.path.isfile(os.path.join(T32, "붙임문서", "1·2회차 멘토링 운영 계획(안).hwpx")),
      "[3.2] build — 서식원 글(표지 날짜 칸)이 남으면 멈추고 산출물을 쓰지 않는다")
_left = re.findall(r"^\s+· (.+)$", out, re.M)
w(os.path.join(T32, "_작업", "4-편집.py"),
  BUILD32 % ("def e_att(E):\n%s\n\n" % "\n".join("    E.replace_text(%r, '2027. 3. 2.(화)>')" % x.strip() for x in _left[:3]),
             STY.get("공문"), STY.get("붙임"), ", edit=e_att"))
_, out = cli32("build", Q, expect=0)
check("서식 입히기 — 원고 「B. 붙임문서」 절" in out and os.path.isfile(os.path.join(T32, "붙임문서", "1·2회차 멘토링 운영 계획(안).hwpx")),
      "[3.2] build — 서식 입히기로 공문·붙임을 지었다")
_gm = os.path.join(T32, "공문 1·2회차 멘토링 운영 계획(안).hwpx")
with zipfile.ZipFile(_gm) as _z:
    _sx = _z.read("Contents/section0.xml").decode("utf-8")
check("제목" in _sx and "1·2회차 멘토링 운영 계획(안)" in _sx and "1. 관련" in _sx and "<hp:tbl" in _sx.split("1. 관련")[0],
      "[3.2] build — 공문 머리표(제목 칸)가 남고 원고 제목이 들어갔다(날짜 자동 교정이 머리표를 지우지 않는다)")
cli32("diag", Q)
_, out = cli32("check", Q)
check("ⓛ 분량 — 서식 입히기" in out and "`1-기준본.md`" in out, "[3.2] check — 서식 입히기 산출물의 ⓛ 는 1-기준본.md 분량 기준으로 잰다")
_, out = cli32("gate", Q)
_g2 = [l for l in out.splitlines() if "② 판단" in l]
check(_g2 and _g2[0].strip().startswith("✅") and "서식 입히기 — `붙임문서/" in out,
      "[3.2] gate — ② 판단 ✅(서식 후보에서 고른 서식원) · 「건너뛴 것」에 서식 입히기 사실")


# ── 3.3 — 첫 사용: 폴더 하나만 받고 `init` 이 묻지 않고 준비한다 · 쓰던 폴더는 그대로 ──────────
import hashlib  # noqa: E402

FU = tempfile.mkdtemp(prefix="gongmun-e2e-first-")
atexit.register(shutil.rmtree, FU, True)
os.environ["GONGMUN_CONFIG_HOME"] = os.path.join(FU, "_cfg")


def cli33(*args, root=None, expect=None):
    a_ = [sys.executable, CLI] + (["--root", root] if root else []) + list(args)
    p_ = subprocess.run(a_, capture_output=True, text=True)
    ok_ = expect is None or p_.returncode == expect
    RESULTS.append((ok_, "[3.3] %s → exit %d%s" % (" ".join(os.path.basename(x)[:30] for x in args), p_.returncode,
                                                   "" if ok_ else " (기대 %s)" % expect)))
    return p_.returncode, p_.stdout + p_.stderr


def setting33(root, key):
    p_ = subprocess.run([sys.executable, "-c", "import sys,json,filing; print(json.dumps(filing.settings(sys.argv[1])[sys.argv[2]], ensure_ascii=False))",
                         root, key], capture_output=True, text=True, cwd=S)
    return json.loads(p_.stdout or "null")


def tree33(top, skip=("_설정.md", "결재 목록.md")):
    """파일 이름·내용 해시 — init 이 쓰는 두 파일은 뺀다."""
    got = {}
    for r_, _d, fs_ in os.walk(top):
        for f_ in fs_:
            if f_ in skip:
                continue
            p_ = os.path.join(r_, f_)
            got[os.path.relpath(p_, top)] = hashlib.sha1(open(p_, "rb").read()).hexdigest()
    return got


# ① 빈 새 자리
N33 = os.path.join(FU, "새 공문서")
_, o = cli33("init", N33, expect=0)
check(os.path.isfile(os.path.join(N33, "_설정.md")) and os.path.isfile(os.path.join(N33, "결재 목록.md"))
      and "?" not in o and "기본 형식" in o,
      "[3.3] init ① 빈 자리 — 만들고 `_설정.md`·`결재 목록.md` 를 쓰며 묻지 않는다")
_org = setting33(N33, "기관")
check(_org.get("기관명") == "(미확인)" and setting33(N33, "사업명") == [],
      "[3.3] init ① — 읽을 파일이 없으면 기관 값은 (미확인), 사업명은 비어 있다(지어내지 않는다)")
# ② 이름 체계가 있는 쓰던 폴더 — 결재본 이름이 「공문 …」 이 아니다
O33 = os.path.join(FU, "쓰던 업무")
for _f, _src in (("2025 ○○사업/02_참가 계획(완료)/시행문_참가 계획.hwpx", G),
                 ("2025 ○○사업/03_행사 운영 계획(완료)/시행문_행사 운영 계획.hwpx", G),
                 ("2025 ○○사업/03_행사 운영 계획(완료)/행사 운영 계획(안)_최종.hwpx", A),
                 ("2025 ○○사업/04_결과보고(진행)/메모.txt", None)):
    _p = os.path.join(O33, *_f.split("/"))
    os.makedirs(os.path.dirname(_p), exist_ok=True)
    _real(_src, _p) if _src else w(_p, "메모")
_t0 = tree33(O33)
_, o = cli33("init", O33, expect=0)
check("쓰던 폴더 그대로" in o and "{순번}_{문서명}({결재상태})" in o and "결재 뒤 `완료`" in o,
      "[3.3] init ② 쓰던 폴더 — 이름 꼴과 상태 낱말을 물려받는다")
check(tree33(O33) == _t0, "[3.3] init ② — 기존 파일의 이름·내용이 하나도 바뀌지 않았다")
_, o = cli33("pick", "결과보고", "--보기", "--all", root=O33, expect=0)
check("시행문_참가 계획.hwpx" in o and "행사 운영 계획(안)_최종.hwpx" in o,
      "[3.3] pick ② — 「공문 …」 이 아닌 쓰던 폴더의 결재본도 이름으로 공문·붙임을 갈라 후보에 오른다")
# ③ 이름이 제각각인 쓰던 폴더
M33 = os.path.join(FU, "제각각")
w(os.path.join(M33, "자료", "회의록.txt"), "x")
_real(G, os.path.join(M33, "옛날 공문.hwpx"))
_t0 = tree33(M33)
_, o = cli33("init", M33, expect=0)
check("기본 형식" in o and tree33(M33) == _t0, "[3.3] init ③ 이름이 제각각 — 기본 형식으로 가고 기존 항목은 그대로")
# ④ 이미 설치된 작업 폴더 + 두 번째 init
_s0 = open(os.path.join(O33, "_설정.md"), "rb").read()
_, o = cli33("init", O33, expect=0)
check("이미 이 스킬의 작업 폴더" in o and open(os.path.join(O33, "_설정.md"), "rb").read() == _s0,
      "[3.3] init ④ 이미 설치된 폴더(두 번째 init) — 연결만 하고 설정은 그대로")
_, o = cli33("init", os.path.expanduser("~"), expect=2)
check("너무 넓다" in o, "[3.3] init — 홈 폴더 자체는 받지 않는다")
# 3.5 — §2 가 비었을 때만 처음 받은 사업명을 적는다
_, o = cli33("prepare", "2026 행사", "운영 계획(안)", "--project", "○○사업", root=N33, expect=0)
check(setting33(N33, "사업명") == [], "[3.3] prepare 미리보기 — 사업명을 적지 않는다")
_, o = cli33("prepare", "2026 행사", "운영 계획(안)", "--project", "○○사업", "--apply", root=N33, expect=0)
check(setting33(N33, "사업명") == ["○○사업"] and "사업명 `○○사업` 더함" in io.open(os.path.join(N33, "_설정.md"), encoding="utf-8").read(),
      "[3.3] prepare --apply — §2 가 비었으면 처음 받은 사업명을 §2 와 변경 기록에 적는다")
_, o = cli33("prepare", "2026 행사", "결과보고", "--project", "△△사업", root=N33, expect=1)
check("§2에 없다" in o, "[3.3] prepare — §2 에 사업명이 있으면 없는 이름은 지금처럼 거절한다")
N33b = os.path.join(FU, "새 공문서 둘")
cli33("init", N33b, expect=0)
_, o = cli33("prepare", "가/나/다/라/마", "운영 계획(안)", "--project", "○○사업", "--apply", root=N33b, expect=1)
check("깊이 한도" in o and setting33(N33b, "사업명") == [], "[3.3] prepare 실패(깊이 한도) — 사업명을 §2 에 적지 않는다")
_, o = cli33("prepare", "2026 행사", "운영 계획(안)", "--project", "가·나사업", "--apply", root=N33b, expect=1)
check("가운뎃점" in o and setting33(N33b, "사업명") == [], "[3.3] prepare — 가운뎃점 든 사업명은 §2 를 가르므로 받지 않는다")
# 4 — 관문: 막지 않고 다음 한 줄 · 0·4 는 조용하다
SETUP = os.path.join(S, "setup.py")


def gate33(*a_, cwd=None, env=None):
    p_ = subprocess.run([sys.executable, SETUP] + list(a_), capture_output=True, text=True, cwd=cwd,
                        env=dict(os.environ, **(env or {})))
    return p_.returncode, (p_.stdout + p_.stderr).strip()


_rc, o = gate33("--root", N33, "--check")
check(_rc == 4 and o == "", "[3.3] 관문 — 첫 준비가 끝났고 기결재가 없는 폴더는 exit 4 · 아무것도 찍지 않는다")
_rc, o = gate33("--root", O33, "--check")
check(_rc == 0 and o == "", "[3.3] 관문 — 쓰던 폴더(첫 준비 뒤 · 결재본 있음)는 exit 0 · 아무것도 찍지 않는다")
E33 = os.path.join(FU, "연결만")
os.makedirs(E33)
_rc, o = gate33("--root", E33, "--check")
check(_rc == 3 and "init" in o and E33 in o and "?" not in o.replace("묻지 않고", ""),
      "[3.3] 관문 — `_설정.md` 가 없으면 exit 3 · 묻지 않고 칠 init 한 줄을 찍는다")
_nh = os.path.join(FU, "_빈 홈")       # 이 PC 의 작업 폴더 후보가 섞이지 않게 — 빈 홈 · 빈 연결
for _d in (_nh, os.path.join(FU, "_빈 연결")):
    os.makedirs(_d, exist_ok=True)
_rc, o = gate33("--check", cwd=_nh, env={"USERPROFILE": _nh, "HOME": _nh, "GONGMUN_CONFIG_HOME": os.path.join(FU, "_빈 연결")})
check(_rc == 2 and "하나만 묻는다" in o and "init" in o,
      "[3.3] 관문 — 작업 폴더가 없으면 exit 2 · 폴더 하나만 묻는 문장과 init 한 줄을 찍는다")
# 리뷰 뒤 — 넓은 자리는 root 도 받지 않는다 · 작업 폴더 안을 고르면 그 작업 폴더를 연결한다 · 과업 밖 check 에 남의 판정 없음
_, o = cli33("root", os.path.expanduser("~"), "--apply", expect=2)
check("너무 넓은" in o, "[3.3] root — 홈 폴더 자체는 연결하지 않는다")
_s0 = open(os.path.join(O33, "_설정.md"), "rb").read()
_, o = cli33("init", os.path.join(O33, "2025 ○○사업"), expect=0)
check("작업 폴더 「쓰던 업무」 안이다" in o and not os.path.isfile(os.path.join(O33, "2025 ○○사업", "_설정.md"))
      and open(os.path.join(O33, "_설정.md"), "rb").read() == _s0,
      "[3.3] init — 작업 폴더 안의 하위 폴더를 고르면 위 작업 폴더를 연결하고 새 루트를 만들지 않는다")
_rc, o = gate33("--root", N33, "--세팅")
check("지금 세팅" in o and "다음 —" not in o and "필수" not in o, "[3.3] --세팅 — 등급·「다음 —」 없이 지금 세팅과 없을 때의 길만 찍는다")
# 5 — 과업 없이 파일 하나
L33 = os.path.join(FU, "따로 받은 공문.hwpx")
_real(G, L33)
_, o = cli33("check", L33, root=N33, expect=0)
check("과업 밖 파일" in o and "ⓛ" in o and not os.path.isdir(os.path.join(FU, "_작업")),
      "[3.3] check — 과업 밖 `.hwpx` 하나에 바로 돌고 배턴을 남기지 않는다")
check("정본은 `CHECKS` 표" not in o, "[3.3] check — 과업 밖 파일 검사 끝에 다른 과업의 판정을 찍지 않는다")


# ── 3.4 — 결재 전환: 번호·시행일은 결재 목록에서 · 후속 과업 「1. 관련」 채우기 ──────────
N34 = os.path.join(FU, "결재 시험")
cli33("init", N34, expect=0)
_sp = os.path.join(N34, "_설정.md")
w(_sp, io.open(_sp, encoding="utf-8").read().replace("| 결재번호 접두어 | (미확인) |", "| 결재번호 접두어 | `○○과-` |"))
for _tt in ("운영 계획(안)", "결과보고", "참가 안내", "점검 계획", "참가자 모집"):
    cli33("prepare", "2026 행사", _tt, "--project", "○○사업", "--apply", root=N34, expect=0)
_bd = os.path.join(N34, "2026 행사")
_tk = {d.split(". ", 1)[1].split("[")[0]: os.path.join(_bd, d) for d in os.listdir(_bd)}
_wB = os.path.join(_tk["결과보고"], "_작업", "1-원고.md")
_wC = os.path.join(_tk["참가 안내"], "_작업", "1-원고.md")
w(_wB, "# 결과보고 원고\n\n## A. 공문\n\n1. 관련\n  가. 「○○사업」 운영 계획(안)\n  나. 「△△사업」 운영 계획(안)\n"
   "  다. 「○○사업」 운영 계획(안) 변경\n  라. 2025년 ○○사업 운영 계획(안)\n\n2. 운영 계획(안)에 따라 아래와 같이 보고합니다.\n")
w(_wC, "# 참가 안내 원고\n\n## A. 공문\n\n1. 관련: ○○과-77(2026. 1. 2.) 「○○사업」 운영 계획(안)\n")
_wD = os.path.join(_tk["점검 계획"], "_작업", "1-원고.md")      # 기결재 후속 — 건드리지 않는다
w(_wD, "# 점검 계획 원고\n\n1. 관련: 「○○사업」 운영 계획(안)\n")
_dD = os.path.join(_bd, os.path.basename(_tk["점검 계획"]).replace("미결재]", "기결재]"))
os.rename(_tk["점검 계획"], _dD)
_wD = os.path.join(_dD, "_작업", "1-원고.md")
_d0 = io.open(_wD, encoding="utf-8").read()
_wE = os.path.join(N34, "2026 다른 행사", "1. 정산 보고[△△사업 미결재]", "_작업", "1-원고.md")   # 다른 사업 — 같은 제목을 인용해도 건드리지 않는다
os.makedirs(os.path.dirname(_wE))
w(_wE, "# 정산 보고 원고\n\n1. 관련\n  가. 「△△사업」 운영 계획(안)\n")
_e0 = io.open(_wE, encoding="utf-8").read()
_reg = os.path.join(N34, "결재 목록.md")
w(_reg, io.open(_reg, encoding="utf-8").read()
  + "| ○○과-1203 | 2026년 ○○사업 운영 계획(안) | 2026. 3. 15. | 2026. 3. 16. | 내부결재 |\n"
  + "| ○○과-1300 | 2026년 ○○사업 1차 참가 안내 | 2026. 4. 1. | 2026. 4. 2. | 내부결재 |\n"
  + "| ○○과-1301 | 2026년 ○○사업 2차 참가 안내 | 2026. 4. 3. | 2026. 4. 4. | 내부결재 |\n"
  + "| ○○과-1400 | 2026년 △△사업 참가자 모집 | 2026. 4. 5. | 2026. 4. 6. | 내부결재 |\n")
_b0, _c0 = io.open(_wB, encoding="utf-8").read(), io.open(_wC, encoding="utf-8").read()
_, o = cli33("approve", "운영 계획(안)", root=N34, expect=0)
check("결재 목록에서 읽었다" in o and "1203" in o and "2026. 3. 16." in o, "[3.4] approve — 번호·시행일 없이 부르면 결재 목록에서 읽고 어디서 읽었는지 알린다")
check("결과보고" in o and "○○과-1203(2026. 3. 16.)" in o and "참가 안내" not in o.split("── 결재 전환")[1],
      "[3.4] approve 미리보기 — 번호가 빈 후속 원고의 「1. 관련」 줄만 채울 것으로 보인다")
check(io.open(_wB, encoding="utf-8").read() == _b0, "[3.4] approve 미리보기 — 후속 원고를 바꾸지 않는다")
_sh = subprocess.run([sys.executable, "-c", "import sys,proof; print(proof.wonko_sha(sys.argv[1]))", _tk["결과보고"]],
                     capture_output=True, text=True, cwd=S).stdout.strip()
subprocess.run([sys.executable, "-c", "import sys,proof; t=sys.argv[1]; "
                "proof.add(t, 'confirm', {'what': '원고', 'sha': proof.wonko_sha(t), 'words': '진행해'})",
                _tk["결과보고"]], cwd=S, check=True)            # 후속 과업은 원고 확인을 받아 둔 상태
_, o = cli33("approve", "운영 계획(안)", "--apply", root=N34, expect=0)
_b1 = io.open(_wB, encoding="utf-8").read()
check("  가. ○○과-1203(2026. 3. 16.) 「○○사업」 운영 계획(안)" in _b1 and "2. 운영 계획(안)에 따라 아래와" in _b1,
      "[3.4] approve --apply — 「1. 관련」 줄에 번호·시행일을 채우고 본문 줄은 그대로 둔다")
check("  나. 「△△사업」 운영 계획(안)\n" in _b1 and "  다. 「○○사업」 운영 계획(안) 변경\n" in _b1
      and "  라. 2025년 ○○사업 운영 계획(안)\n" in _b1,
      "[3.4] approve --apply — 같은 사업 원고라도 다른 사업(「△△사업」)·다른 문서(「… 변경」)·다른 연도를 가리키는 줄은 채우지 않는다")
check(io.open(_wC, encoding="utf-8").read() == _c0, "[3.4] approve --apply — 이미 번호가 있는 후속 원고는 그대로")
check(io.open(_wD, encoding="utf-8").read() == _d0, "[3.4] approve --apply — 기결재 후속 과업의 원고는 그대로")
check(io.open(_wE, encoding="utf-8").read() == _e0, "[3.4] approve --apply — 다른 사업 과업의 원고는 같은 제목을 인용해도 그대로")
check(io.open(_reg, encoding="utf-8").read().count("1203") == 1, "[3.4] approve --apply — 결재 목록에서 읽은 결재는 목록에 다시 적지 않는다")
_sh2 = subprocess.run([sys.executable, "-c", "import sys,proof; print(proof.wonko_sha(sys.argv[1]))", _tk["결과보고"]],
                      capture_output=True, text=True, cwd=S).stdout.strip()
check(_sh and _sh2 and _sh != _sh2 and "다시 짓고" in o, "[3.4] approve --apply — 후속 원고 지문이 바뀐다(게이트가 다시 짓기를 요구하는 근거) · 다시 짓기를 알린다")
check(any(d.endswith("[○○사업 기결재]") and "운영 계획(안)" in d for d in os.listdir(_bd)), "[3.4] approve --apply — 결재 건은 기결재 라벨로")
_, o = cli33("gate", "결과보고", root=N34, expect=None)
check("확인" in o and "원고가 바뀌었다" in o, "[3.4] approve --apply 뒤 후속 과업 게이트 — 「확인 뒤에 원고가 바뀌었다」 를 알린다(경고 · 막지 않는다)")
_, o = cli33("approve", "결과보고", root=N34, expect=2)
check("알려 주세요" in o and "없다" in o, "[3.4] approve — 결재 목록에 없으면 번호·시행일을 묻는 안내")
_, o = cli33("approve", "참가 안내", root=N34, expect=2)
check("하나로 못 정한다" in o and "1300" in o and "1301" in o, "[3.4] approve — 결재 목록에 후보가 여럿이면 고르지 않고 후보를 보인다")
_, o = cli33("approve", "참가자 모집", root=N34, expect=2)
check("사업" in o and "1400" in o and "읽었다" not in o, "[3.4] approve — 결재 목록의 같은 제목 줄이 다른 사업 것이면 쓰지 않고 후보로 보이며 묻는다")
w(_reg, io.open(_reg, encoding="utf-8").read() + "| ○○과-1600 | 2026년 지역○○사업 결과보고 | 2026. 5. 1. | 2026. 5. 2. | 내부결재 |\n")
_, o = cli33("approve", "결과보고", root=N34, expect=2)
check("1600" in o and "읽었다" not in o, "[3.4] approve — 사업 이름이 겹쳐도(「지역○○사업」 ⊃ 「○○사업」) 다른 사업 줄은 쓰지 않고 묻는다")
w(_sp, io.open(_sp, encoding="utf-8").read().replace("| 결재번호 접두어 | `○○과-` |", "| 결재번호 접두어 | (미확인) |"))
w(_wB, "# 결과보고 원고\n\n1. 관련: 「○○사업」 참가자 모집\n")
_b2 = io.open(_wB, encoding="utf-8").read()
_, o = cli33("approve", "참가자 모집", "1500", "2026-04-10", root=N34, expect=0)
check("결과보고" in o and "접두어를 몰라" in o and io.open(_wB, encoding="utf-8").read() == _b2,
      "[3.4] approve — 접두어를 몰라도 채울 자리(과업·줄)는 보이고 쓰지 않는다")
_, o = cli33("approvals", "결과보고", root=N34, expect=None)
check("→ `approve`" in o and "결재 전환" not in o, "[3.4] approvals — 옛 이름에 붙은 인자는 버리고 전수 대조만 한다")
_, o = cli33("route", "결과보고", root=N34, expect=None)
check("신호가 있을 때 그 부분만" in o and "사용자에게 묻는다" not in o, "[3.4] route — 결재·반려 소식을 늘 묻게 하지 않는다(신호가 있을 때만)")
_, o = cli33("status", "--due", root=N34, expect=0)
check("제출 대기" in o, "[3.4] status --due — 제출 대기 목록(옛 due)")


bad = [m for ok, m in RESULTS if ok is False]
for ok, m in RESULTS:
    print(("  " if ok is None else ("✅ " if ok else "❌ ")) + m)
print("\n결과 — 실패 %d건 / 판정 %d건" % (len(bad), sum(1 for ok, _ in RESULTS if ok is not None)))
sys.exit(1 if bad else 0)
