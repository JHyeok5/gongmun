> **참조 문서** `references/0-code.md` — ⓪ 편철에서 나눈 절
>
> WHAT 작업 폴더의 버전 관리, 점검 체크리스트, `scripts/` 명령 목록과 배턴 쓰는 길, 세션 구간 코드, 작업 루트가 여럿일 때, 세트 밖 도구가 기대는 것. WHEN 명령을 찾을 때, 바깥 도구와 맞출 때.


# ⓪ 코드 목록 — 버전 · 점검표 · 명령 · 바깥 계약

> 절 번호는 ⓪(`0-filing.md`)과 같다 — 「⓪ §N」이 이 파일에 있으면 여기서 읽는다. 절 지도는 `0-filing.md` 머리에 있다.

<!-- 목차 · 자동 -->
## 목차

- 14. 버전 관리
- 15. 점검 체크리스트
- 16. ★ 코드로 내린 것 — ${SKILL_DIR}/scripts/
  - 16-1. 명령
  - 16-2. 배턴을 쓰는 두 갈래 (§8-1 규약 2의 강제)
  - 16-4. 세션 구간 — 셋 (SKILL.md §2 · 정본은 코드 filing.SECTIONS)
  - 16-6. ★ 자리가 바뀐다 — 작업 루트는 여럿, 파이썬도 여럿
    - 작업 루트 — 후보를 여럿 기억한다
    - 파이썬 — 인터프리터가 갈리면 기능이 조용히 반쪽이 된다
  - 16-7. ★ 바깥 계약 — 세트 밖 도구가 기대는 것 (2026-11-08)
  - 16-5. 코드가 판정하지 않는 것
- 핵심 한 줄

---

# 14. 버전 관리

**보이는 자리에는 최신본 하나만 둔다.** 지나간 판은 `_작업/_구/` 가 맡는다
(기본 — 지나간 판을 보이는 자리에 두는 기관이면 `_설정.md` §10 편철 관행에 적는다).

| 무엇 | 이름·자리 |
|---|---|
| 최신본 | 과업 루트·`붙임문서/` 에 **꼬리표 없는 이름** (`_v2` `_최종` `최종본` 금지, §5) |
| 편집 직전 백업 | `_구/YYMMDD_<무엇>전.hwpx` (공문·붙임을 가르려면 앞에 `공문_` 또는 `붙임_`) 예: `260923_원칙5재적용전` |
| 갈래 판 | `_구/YYMMDD_<무엇>판.hwpx` (앞말 규칙 같음) 예: `260922_6분과판` |
| 사용자 한글 손질본 | 덮어쓰기 전에 바로 `_구/YYMMDD_붙임_사용자손질본(<메모>).hwpx` (공문이면 `공문_`), ④ §7-2. `_작업/` 바로 아래 이미 둔 것(예: `_손질본_260923_…`)은 그대로 둔다 |
| 복제원 | `_구/공문_YYMMDD_복제원.hwpx` · `_구/붙임_YYMMDD_복제원.hwpx` |

**보존은 종류로 정한다.**

| 종류 | 얼마나 | 왜 |
|---|---|---|
| 받은 원본 (수신 문서·주관기관 양식·마스킹본·증빙) | 영구 | 다시 받을 수 없다. 바로잡은 판은 덧쓰지 않고 더한다 |
| 사용자 손질본 | 영구 | 사람의 판단이 든 판이다. 가독성 학습(⑥)의 기준이다 |
| 복제원 | 결재 끝까지 | 검사가 「원본 유래」를 복제원과 대조해 판정한다 |
| 에이전트 중간본 (`…전` `…판`) | 작업 중에만 | 편집 사고 복구와 `textdiff` 범위 증명의 근거다. 기결재 전환 ⑥ 에서 휴지통으로 정리한다 (§3-1) |

- 드라이브에는 최신본만 올린다
- **예외 — 규정 문서는 개정 전 버전을 남긴다.** 조문 번호가 바뀌면 과거 계획안의 인용 근거를 추적할 수 없다

---

# 15. 점검 체크리스트

**구조**
- [ ] 과업 폴더가 `N. 문서명[사업명 결재상태]` 형식인가 (§3)
- [ ] 공문이 과업 폴더 루트에, 붙임이 `붙임문서/`에 있는가
- [ ] `붙임문서/`의 작성형은 HWPX, 증빙형은 PDF 한 정본인가 — PDF/HWPX가 함께 있지 않은가
- [ ] **기준본을 `pick` 순위에서 골랐나** — `_작업/2-후보.txt` 가 있고, 「기준」 표에 순위·복제원·사유가 칸마다 있나 (§7-2)
- [ ] 옛 이름·중첩 폴더·구본이 없는가
- [ ] 결재와 무관한 자료가 과업 폴더를 어지럽히고 있지 않은가 → `부수자료[주체]`
- [ ] 라벨 앞말이 `부수자료`·`증빙`·`제출` 셋 중 하나인가 (§2-1)
- [ ] 마감 있는 제출물이 `제출[수신처]/` 에 마감 이름으로 들어 있는가 — `status --due` 로 확인 (§2-3)

**배턴**
- [ ] `_작업/`이 있고 이번 단계 산출물이 쓰였는가
- [ ] 배턴 첫 줄에 `rev`가 있는가
- [ ] 복귀했다면 뒤 단계 파일을 `_구/`로 밀어냈는가
- [ ] `1-원고.md`에 **산출물 매핑표**가 있는가

**이름**
- [ ] 붙임 줄 문서명 = `붙임문서/`의 실제 파일 제목인가
- [ ] 파일명 회차 표기가 문서 내부와 일치하는가

---

# 16. ★ 코드로 내린 것 — `${SKILL_DIR}/scripts/`

**규칙 중 기계가 할 수 있는 것은 파이썬으로 내렸다.** 코드는 **이 스킬 안에 함께 산다** —
작업 폴더에는 데이터만 있고, 폴더를 새로 만들어도 **복사할 것이 없다.**
파이썬 밖의 패키지는 **`lxml` 하나만 필요하다** (편집·진단·검사·대조가 쓴다, §16-6). 나머지는 표준 라이브러리다. `.hwp→.hwpx` 자동 변환(`hwp_convert.py`)은 Windows에 정식 한글이 설치되어 있으면 **한컴 HwpObject 자동화**를 먼저 쓰고, 불가능하면 기존 **Java(JRE 8+) + JAR**로 넘어가는 선택 기능이다. 둘 다 안 되면 수동 변환을 안내한다.

```
${SKILL_DIR}/
  SKILL.md        라우터 — 진입점 (구간 판정 · 읽을 문서 지목)
  references/     단계·참조 문서 12벌 (이 문서를 포함)
  assets/         설정 마법사 등 사용자에게 꺼내 주는 파일
  scripts/
    cli.py      명령 진입점 — `help` 가 명령 대장이다
    setup.py    예비 점검 — 매번 도는 관문 (통과하면 무출력)
    filing.py   폴더 파싱 · 라우팅 · 진도판 · 게이트 · 기준본 후보 순위  (§3·§7·§9)
    baton.py    배턴 read/write · rev · 무효화 · 복귀   (§8·§8-2)
    registry.py 결재 목록(`기안한문서.xls` · `결재 목록.md`) 읽기 — 제목·시행일·결재 연도의 정본 (§3-5·§6-4·§7)
    hwpx.py     엔진 — HWPX 읽기·쓰기 (ref-engine.md)
    check.py    서식 검사 · diag.py 진단 · verify.py 대조 · pack.py 포장
    build.py    `4-편집.py` 실행 · placed.py 배치 대조 · textdiff.py 본문 대조
    doctor.py   환경 진단 · skillpack.py 스킬 빌드
    hwp_convert.py  .hwp→.hwpx 안전 변환 — 한컴 공식 자동화 우선, JAR 예비
    hwp_convert_hancom.ps1  한컴 HwpObject 자동화 보조 스크립트 (Windows)
    rules/      반려 사례 빈 틀 (선택 — 반려를 겪으면 작업 폴더에 쌓인다)
```

`.hwp→.hwpx`는 설치된 한글의 공개 자동화 인터페이스를 우선 사용한다. **설치 프로그램의 내부 파일을 분석·복제하지 않는다.** 한글이 이미 실행 중이면 열린 문서를 보호하기 위해 이 경로를 시작하지 않는다. 원본은 유지하고, 임시 HWPX의 ZIP·핵심 XML을 검증한 뒤에만 목적 파일을 교체한다.

예비 변환기 jar(2.5 MB)는 **스킬 안에 함께 들어 있다** (`scripts/hwp2hwpx/`).
따로 빼면 설치 비용을 받는 사람 전부가 영원히 문다. 배포판은 「파일 하나 올리고 Save」여야 한다. 개발 중 가볍게 묶으려면 `skills --apply --slim`.
판에서 빠진 파일은 이 PC 설치본에 「설치본에만」으로 남는다 — `skills --apply` 는 알리기만 하고, `skills --apply --정리` 가
`<세트>/_보관/설치본 옛 파일_YYMMDD/<설치본>/<스킬>/` 로 옮긴다(지우지 않는다 · 이미 있는 자리는 덮지 않는다).
설치본 맞추기는 **세트의 스킬마다** 한다 — 본체 `gongmun` 과 형제 스킬 `gongmun-readability` 둘 다, 이미 깔린 호스트(Claude · 공용 .agents · Codex · Aside)만.

JAR 예비 경로에서 `hwp_convert.py` 는 다섯 자리를 훑는다 — 어느 배치로 받아도 걸리게 — 환경변수 `GONGMUN_HWP2HWPX` · 코드 옆 ·
**형제 스킬 폴더**(예비 탐색 자리) · 작업 폴더 `_gongmun/hwp2hwpx/` ·
알려진 스킬 뿌리. **이름이 아니라 파일이 있는가로 찾는다** — 설치 배치마다 폴더 이름이 다르다.
못 찾아도 나머지는 다 돈다 — 「한글에서 `.hwpx` 로 저장해 주세요」로 넘어간다.
JAR 경로는 **jar와 Java(JRE 8+)가 모두 있어야** 한다. `why()`가 한컴 자동화와 JAR 중 무엇을 쓸 수 없는지 구분하고, `doctor`의 「hwp 변환기」 줄이 사용 가능한 엔진 순서를 찍는다.

> ★ **어느 코드가 도는가** — 부른 `cli.py` 그것이 돈다. 다른 자리에 옛 `_gongmun/` 이
> 남아 있으면 `doctor` 가 ⚠ 로 알린다. **두 벌이 있으면 조용히 갈린다** — 한 벌만 둔다.
> 지금 도는 자리는 `doctor` 의 「도는 코드」 줄에 찍힌다.

## 16-1. 명령

```bash
cd "<작업 폴더>"                              # 작업 루트
python3 "${SKILL_DIR}/scripts/cli.py" root [경로] [--create] [--replace] [--apply]  # 작업 루트 — 여러 자리 (§16-6)
python3 "${SKILL_DIR}/scripts/cli.py" status [질의]       # 진도판 (§9)
python3 "${SKILL_DIR}/scripts/cli.py" route  <질의>       # 과업 지목 + 구간 판정
python3 "${SKILL_DIR}/scripts/cli.py" start  <질의>       # _작업/ + 0-공간.md 생성
python3 "${SKILL_DIR}/scripts/cli.py" gate   [질의]       # 단계별 통과 조건 판정
python3 "${SKILL_DIR}/scripts/cli.py" baton  <질의> [sync|record|revert|invalidate]
python3 "${SKILL_DIR}/scripts/cli.py" pick   <질의> [--all] [--보기] # 기준본 후보 순위표 + _작업/2-후보.txt (§7) · --보기 는 파일을 남기지 않는다(점검용)
python3 "${SKILL_DIR}/scripts/cli.py" status --due [--all] # 제출 대기 — 마감 임박순 (§2-3)
python3 "${SKILL_DIR}/scripts/cli.py" approve [<질의> [<번호> <시행일>]] [--apply]  # 결재 전환 — 번호를 안 주면 결재 목록에서 · 인자 없이는 전수 대조 (§3-1)
python3 "${SKILL_DIR}/scripts/cli.py" prepare <사업폴더> <과업명> --project <라벨> [--seq N] [--apply]
python3 "${SKILL_DIR}/scripts/cli.py" hwpsec  [<DLL 또는 zip>] [--bits 32|64] [--apply]   # 한글 보안 모듈 — 렌더·변환 때마다 뜨는 「접근 허용」 창을 없앤다 (윈도·한글 PC 마다 한 번 · 한글과 같은 비트로)
python3 "${SKILL_DIR}/scripts/cli.py" case    [가독성 "<제목>" "<무엇>" "<왜>" … | 판례 "<만난 것>" "<판정>" "<근거>" "<다음엔>"] [--tag <꼬리표>]   # 사례 대장 `_사례.md` — 가독성 사례·판례를 작업 폴더에 쌓는다 (§0-4)
python3 "${SKILL_DIR}/scripts/cli.py" bring   <결재본.hwpx> --business <사업폴더> --project <라벨> --no <번호> --date <시행일> [--title …] [--attach …] [--apply]  # 작업 폴더 밖 결재본을 복사해 들이기 (setup 「다른 곳의 결재본 들이기」)
python3 "${SKILL_DIR}/scripts/cli.py" profile [seed|adopt|set <항목> <값>|confirm <항목> [<값>] "<사용자 말>"|build|update] [--apply]   # 문서 관행 — 이 기관이 공문을 쓰는 방식 (§0-5 · `user-layer.md`)
python3 "${SKILL_DIR}/scripts/cli.py" survey  "<쓰던 폴더>" [--adopt [--words <전> <뒤>] [--apply]]   # 쓰던 폴더의 이름 체계 읽기 — 이름만 본다 (`init` 이 부른다)
python3 "${SKILL_DIR}/scripts/cli.py" pairs   [--deep]    # 순번이 겹친 자리 — 어느 쪽이 정본인가 (§3-5)
python3 "${SKILL_DIR}/scripts/cli.py" relabel [<과업> <새 문서명>] [--apply]   # 결재 제목 대조·개명 (§3-5)
python3 "${SKILL_DIR}/scripts/cli.py" sync    <질의>       # 연동 값 대조 — 고치지 않는다 (§6-7)
python3 "${SKILL_DIR}/scripts/cli.py" cite    <질의>       # 근거 대조 — 법령·규정 인용 ↔ 원문 (⑤ §2-1)
python3 "${SKILL_DIR}/scripts/cli.py" study <질의>         # ★ 원고 전에 — 기준본 뼈대·분량·전문 + 구성 대조 틀 → _작업/1-기준본.md (① §0-3)
python3 "${SKILL_DIR}/scripts/cli.py" research <질의>      # 내용 조사 판단 + _작업/1-조사.md 틀 (① §0-1)
python3 "${SKILL_DIR}/scripts/cli.py" wrap    <질의>       # 마무리 묶음 — 렌더 ∥ 검사→대조, 끝나면 게이트 (SKILL §2-2)
python3 "${SKILL_DIR}/scripts/cli.py" confirm <질의> "<사용자 말 그대로>" [--src "<기록 자리>"]  # 원고 확인 — 장부에 원고 지문과 함께 (① §7)
python3 "${SKILL_DIR}/scripts/cli.py" fix      <질의> "<사용자 말>" --layer 문구|서식|판단 [--file <산출물>] [--tag <꼬리표>]  # 지적 — 층부터 (SKILL §4-3)
python3 "${SKILL_DIR}/scripts/cli.py" links    [--all] | --sync [<질의>]                   # 바로가기 점검 · 결재건 바로가기 (§2-4)
python3 "${SKILL_DIR}/scripts/cli.py" mirror   [<보관처>] [--apply] | --keep ①|② "<경로>" "<말>"  # 증빙·서식 두 벌 (§2-4)
python3 "${SKILL_DIR}/scripts/cli.py" who      "<이름>"                                   # 한 사람의 ①·② (§2-4)
python3 "${SKILL_DIR}/scripts/cli.py" form     "<양식 이름 일부>" [<질의>]                  # 빈 양식 — 같은 사업 서식 ② 최신 판 (§2-4)
python3 "${SKILL_DIR}/scripts/cli.py" migrate  [<보관처>] [--apply]                       # 지금 파일을 ①·② 모양으로 — 보관처 하나씩 (§2-4)
python3 "${SKILL_DIR}/scripts/cli.py" dispatch <질의> editor|reader [--note "<말>"] [--시험]  # 에이전트 지시문 + 넘길 한 줄 (SKILL §2-3 · ⑤ §6) · 기결재 과업은 --시험 때만
python3 "${SKILL_DIR}/scripts/cli.py" ack      <질의> editor|reader   # 에이전트의 첫 일 — 받은 지시문 지문을 장부에
python3 "${SKILL_DIR}/scripts/cli.py" answer   <질의> [--file <글>]  # 서브에이전트가 없을 때 — 새 세션 독자 답을 넣는다
python3 "${SKILL_DIR}/scripts/cli.py" seen    <질의> "<산출물>" "1쪽: …" "2쪽: …"  # 렌더 이미지를 열어 본 소견 — 쪽마다 한 줄 (⑤ §5)
python3 "${SKILL_DIR}/scripts/cli.py" allow   <질의> <검사기호> "<사용자 말>" [--file <산출물>] [--src "<기록 자리>"]  # 사용자 지시로 차단 검사를 넘긴다 (ⓓ · 후보 밖 기준본 ⓡ · 독자 대조 ❌ ⓧ 도)
python3 "${SKILL_DIR}/scripts/cli.py" absorb  <질의> [--apply]  # 사용자가 한글에서 고친 판(손질본)을 정본으로 받는다 — 짓지 않고 두면 보관본을 비교 원본으로 기본 대상에 든다
python3 "${SKILL_DIR}/scripts/cli.py" selftest [--full]   # 다른 명령이 첫머리에 자동 실행 · --full 은 합성 작업 루트 시험까지
python3 "${SKILL_DIR}/scripts/hwp_convert.py" [--engine auto|hancom|jar] <입력.hwp> [출력.hwpx]
```

종료코드 `0` 통과 / `1` 걸린 것 있음 / `2` 사용법 오류.
**`[exit 0]`이 아니면 「됐습니다」라고 말하지 않는다.**

**★ 「했다」는 지문과 장부가 말한다** (`scripts/proof.py`) — `check`·`verify`·`render`·`diag` 는 배턴에
대상마다 `지문 <sha16> <상대 경로>` 줄을 남기고, 게이트는 과업의 **최종층 산출물 전부**(공문 · `붙임문서/` · `제출[…]/`)를
그 지문과 맞댄다. 지문이 없으면 「그 단계를 안 돌린 것」, 다르면 「그 단계 뒤에 바뀐 것」 — 둘 다 차단이다.
사람만 할 수 있는 일(원고 확인 · 렌더 이미지 보기 · 사용자 예외 · 손질본 받기)은 `_작업/_장부.json` 에
**사용자 말 그대로** 남고, 게이트가 「건너뛴 것 · 사용자 예외」로 그대로 보인다. 지문이 없는 배턴은
`check`·`verify`·`render` 를 한 번 다시 돌리면 된다. `gate "<과업>"` 끝 줄의 **게이트 영수증**을 「됐습니다」와 함께 인용한다.

**★ 쓰기 명령은 후보가 동점이면 고르지 않는다** — `start`·`baton`·`build`·`diag`·`check`·
`verify`·`finish`·`reopen`·`relabel`. 1등이 홀로 1등이면 그것으로 가고, **동점이 둘 이상이면
목록을 보이고 멈춘다.** 엉뚱한 과업에 빌드하거나 회수하면 되돌리기 어렵다 (라우터 §1-1을
코드가 집행한다 — 한 마디 질의에 후보가 수십 곳 나오는 일이 있다).

## 16-2. 배턴을 쓰는 두 갈래 (§8-1 규약 2의 강제)

```bash
# ① 스킬이 본문을 만든 경우
python3 -c "import sys; sys.path.insert(0,'${SKILL_DIR}/scripts'); import baton; \
            baton.write('<과업 폴더>', '2-판단.md', open('/tmp/body.md').read(), note='복제원 확정')"

# ② 도구 출력을 tee 로 남긴 경우 — 그 뒤에 색인에 올린다
python3 diag.py "<원본.hwpx>" | tee "<과업 폴더>/_작업/3-진단.txt"
python3 "${SKILL_DIR}/scripts/cli.py" baton "<질의>" record 3-진단.txt
```

`write()`가 하는 것 — `.tmp`로 쓰고 `os.replace`(§8-2 반쪽 배턴 방지) · **rev 자동 증가** ·
앞 단계 rev를 헤더와 색인에 함께 박는다.

> **rev의 정본은 `_작업/_배턴.json`이다.** `3-진단.txt`·`3-검사.txt`는 도구 출력 원문이라
> 첫 줄에 `<!-- rev -->`를 넣을 수 없다. `.md` 첫 줄 주석은 **사람이 읽으라고 함께 쓰는 사본**이다.
> 색인이 없는 옛 폴더는 `.md` 헤더에서 읽어 `baton sync`로 올린다.

## 16-4. 세션 구간 — 셋 (`SKILL.md` §2 · 정본은 코드 `filing.SECTIONS`)

| 구간 | 메인 | 편집에 맡김(`dispatch … editor`) | 끝나면 남는 배턴 |
|---|---|---|---|
| 시작 | router + **⓪** + ① + ⑤ⓐ | — | `0-공간.md` `1-원고.md` |
| 제작 | ②기준본(`pick` · 「기준」 · 원고가 바뀌었을 때만 `confirm`) | ②복제 지도 + ③진단 + ④ + ③검사 + ⑥가독성 | `2-판단.md` `3-진단.txt` `4-편집로그.md` `3-검사.txt` (+ 작업 파일 `2-후보.txt`) |
| 마무리 | **⓪배치** | ⑤ⓑⓒ + ⑥렌더 | `5-대조.md` `6-렌더.txt` |
| (다 되면) | ⑦ 대조 | 독자(`dispatch … reader`) | 작업 파일 `7-독자.md` |

구간 목록의 정본은 코드 `filing.SECTIONS`, 세션을 끊는 규칙은 `SKILL.md` §0 규칙 2 다.
배턴·기록에 옛 구간 이름(준비·내용·서식·실행)이 남아 있으면 이 표로 읽는다.

## 16-6. ★ 자리가 바뀐다 — 작업 루트는 여럿, 파이썬도 여럿

같은 사람이 **한 PC 에서는 로컬 디스크, 다른 PC 에서는 클라우드 마운트**로 같은 폴더를 본다.
경로가 다르다고 다른 폴더가 아니다.

### 작업 루트 — 후보를 여럿 기억한다

```bash
python3 "${SKILL_DIR}/scripts/cli.py" root                        # 연결 목록 · 이 자리에 있는 것
python3 "${SKILL_DIR}/scripts/cli.py" root "<이 자리 경로>" --apply   # 후보에 **더한다**
python3 "${SKILL_DIR}/scripts/cli.py" root "<경로>" --replace --apply # 갈아치운다 (드물다)
```

- 연결은 `~/.gongmun/root.json` 에 **머신별로** 산다. 스킬 업데이트와 분리돼 살아남는다
- **지금 없는 경로를 지우지 않는다** — 그 경로는 다른 자리의 것이고 거기서는 살아 있다
- 실재 후보가 둘 이상이면 **작업 폴더 안에서 명령을 돌린다** — 시작점을 품은 것을 고른다.
  그래도 애매하면 `--root` 로 지정한다 (쓰기 명령은 동점이면 안 고른다 — §16-1)

> 경로 하나만 저장하면 다른 PC 에서 죽은 경로가 된다 — cwd 폴백으로 **우연히** 맞는 동안 `doctor` 는
> 죽은 경로를 「작업 루트」로 찍는다. 그래서 자리를 여럿 저장하고 살아 있는 것만 쓴다.

### 파이썬 — 인터프리터가 갈리면 기능이 조용히 반쪽이 된다

`lxml` 이 있는 파이썬과 없는 파이썬이 한 PC에 함께 있을 수 있다. **없는 쪽으로 돌면
편집·진단·검사·대조가 통째로 죽는다** — 그런데 편철·진도판·검사대장 같은 나머지는
멀쩡히 돌아 «되는 줄 알고» 넘어간다.

```
Programs\Python\Python314\python.exe   lxml ❌   ← 이쪽으로 돌면 ④③⑤ 가 죽는다
Local\Python\bin\python.exe            lxml ✅
```

- `doctor` 가 **`sys.executable` 경로를 찍는다** — 어느 파이썬이 도는지 늘 보이게
- `lxml` 이 ❌ 면 `doctor` 가 그 자리에서 알린다. 넘어가지 않는다
- 처방은 **그 PC의 모든 파이썬에 `pip install lxml`** — 어느 것으로 불려도 같게

> 「어느 코드가 도는가」(§16)와 같은 부류의 문제다. 코드가 두 벌이면 조용히 갈리듯,
> **인터프리터가 두 벌이어도 조용히 갈린다.**

## 16-7. ★ 바깥 계약 — 세트 밖 도구가 기대는 것 (2026-11-08)

작업 폴더에는 세트 말고도 **이 코드와 이 어휘에 기대는 도구**가 있다. 이름 하나를 바꾸면
그 도구가 **조용히** 멈추거나 틀린 값을 보인다. 그래서 계약으로 적고 자기 테스트가 지킨다
(`filing.CONTRACT` · `CONTRACT_BATONS` · `CONTRACT_CLI` · `CONTRACT_ROW`).

| 바깥 도구 | 기대는 것 | 깨지면 |
|---|---|---|
| **대시보드** (`_대시보드/대시보드_갱신.py`) | `filing.progress()` 한 줄의 열쇠(`step` · `batons` · `state` · `rel` · `project` …) · `filing.parse_label` · `filing.submits` · `registry.load`/`path` · `milestone.scan` · 배턴 이름 `5-대조.md`(상신 준비 판정) | 진도판이 비거나 「상신 예정」이 0 으로 보인다 |
| **대시보드 서버** (`_대시보드/대시보드_서버.pyw`) | 스킬 폴더의 `scripts/cli.py` 경로 · `approve` 명령의 인자 순서(`approve "<과업>" <번호> <시행일> [--apply]`) | 결재 전환 단추가 실패한다 |
| **메일 접수 루틴** (`_메일 접수/00_루틴 절차.md`) | 코드는 안 부른다. **라벨 어휘** `수신자료[{기관}]` · `부수자료[{기관} 수신]` 과 「사업 폴더에 직접 넣지 않고 편철 후보만 제안」 | 편철 후보가 세트가 모르는 라벨로 제안된다 |

- **이 표의 이름을 바꿀 일이 생기면** — 옛 이름을 별칭으로 남기고(지우지 않는다), 바깥 도구를 고친 뒤 별칭을 지운다
- **배턴을 새로 만들 때** — `baton.ORDER` 에 넣으면 `progress()` 의 `step` 이 바뀐다. 대시보드는
  `step` 낱말로 단계를 가른다. ⓒ 근거 대조의 `5-근거.md` 와 ① 내용 조사의 `1-조사.md` · 기준본 읽기의 `1-기준본.md` 를 **배턴이 아닌 작업 파일**로 둔 이유다
- 자기 테스트가 「바깥 계약이 깨졌다」로 막으면 **세트를 고치지 말고 먼저 이 표를 본다**

## 16-5. 코드가 판정하지 않는 것

결재 났나 · 반려됐나 · 자료가 다 왔나 · **한글에서 열리나**. 넷 다 사용자에게 묻는다.

---

# 핵심 한 줄

명령은 `cli.py` 도움말이 정본이고, 바깥 계약이 깨지면 세트를 고치기 전에 §16-4 표를 본다.
