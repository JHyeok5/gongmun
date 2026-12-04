# ② 2권 — 한글 프로그램 조작 사전

**설치된 한글(HWP)을 자동화(COM)로 부리는 법.** 한글에게 직접 문서를 짓게 하고, 연 문서를 고치고,
PDF·이미지로 렌더해 **눈으로 확인**한다. 1권(XML)으로는 보장 못 하는 「한글에서 열리나 · 쪽 경계 · 넘침」을 여기서 잰다.
실측 판: 한글 2024 13.0.0.711 · 한글 2020 11.0.0.2129 · 2026-10-11. 함정은 `0-pitfalls.md` 의 B·C 표, 판 차이는 1권 §15.

## 목차

- §0 쓸 수 있나 — 환경 판정
- §1 도우미 `scripts/hwpcom.ps1`
- §2 기본 흐름과 시간 제한
- §3 한글에게 문서 짓게 하기 — 액션
- §4 자주 쓰는 액션 (실측)
- §5 메서드 — 필드·그림·글자 읽기·저장
- §6 확인 — 열리나·쪽 수·쪽 이미지
- §7 모르는 기능 배우기 — 실험 장비
- §8 공식 자료와 사용 조건

---

## §0 쓸 수 있나

| 환경 | 한글 COM | 이 문서 |
|---|---|---|
| 윈도우 로컬 세션 (Claude Code 데스크톱 · 터미널) + 한글 설치 | **된다** (이 PC 실측) | 쓴다 |
| **코워크** | **안 된다** — 이 PC 의 가상머신(`vm_bundles\claudevm.bundle`) 안에서 돌아 윈도우 한글 바깥이다 | 1권으로 하고 사용자에게 확인을 청한다 |
| 클라우드·맥·리눅스 | 안 된다 | 〃 |

한 줄로 판정한다 — 성공하면 버전이 찍힌다.

```powershell
pwsh -NoProfile -Command ". '<SKILL_DIR>\hwp\scripts\hwpcom.ps1'; $h = Start-Hwp; $h.Version; Stop-Hwp $h"
```

실패 코드: `80080005` 는 이 실행 맥락에서 한글 서버가 못 뜬 것(공문 세트 2026-09-05 기록 — 원인 미상),
`80010108` 은 내려가는 중인 한글에 붙은 것(도우미가 다시 시도한다 — 함정 B4).

### 판 확인 — 상위 판 기능을 쓰기 전에

```powershell
. '<SKILL_DIR>\hwp\scripts\hwpcom.ps1'
Get-HwpInstalls          # 이 PC 의 한글 전부: 판·주 버전·빌드·경로·COM 기본 여부
$h = Start-Hwp -Version 2020; $h.Version; Stop-Hwp $h      # 그 판을 골라 띄운다(레지스트리 안 바꿈)
```

| 주 버전 | 11 | 12 | 13 |
|---|---|---|---|
| 제품 | 한글 2020 | 2022 | 2024 |

- **문서를 열 사람의 판**이 기준이다 — 이 PC 의 판이 아니다. 다른 PC·다른 기관 판은 `python <SKILL_DIR>/hwp/scripts/hwpver.py <작업 폴더>` 로
  작업 폴더 문서를 저장한 판을 센다(한글 없이 돈다). 바닥은 2020(공문 세트 기준).
- 상위 판 전용 액션·항목·메서드는 `catalog/*.tsv` 에서 **v11 열이 빈 것**이다. 바닥 판에 없으면 쓰지 않거나, 판을 확인하고 쓴다(1권 §15-4).
- 여러 판이 깔린 PC 에서 COM 기본이 아닌 판을 부르면 형식 접근이 어긋날 수 있다(함정 B14) — 도우미가 검사한다.

## §1 도우미 `scripts/hwpcom.ps1`

설치할 것 없이 PowerShell 만으로 돈다. 점(`.`)으로 불러 쓴다.

| 함수 | 하는 일 |
|---|---|
| `Start-Hwp [-Visible] [-Version 2020]` | 한글을 (숨겨서) 띄운다. `-Version` 이면 그 판을 골라 붙고 **붙은 판을 검증**한다. 바로 앞 한글이 내려가는 중이면 다시 시도 |
| `Stop-Hwp $h` | 저장하지 않고 닫고, 프로세스가 내려갈 때까지 기다린다 |
| `Get-HwpInstalls` · `Get-HwpComExe` · `Get-HwpMajor $h` | 깔린 판 목록 · COM 기본 판 · 붙은 판의 주 버전 |
| `Get-HwpAutomationPids` · `Stop-HwpOrphans -Before` | 자동화 한글 PID · **새로 뜬 자동화 한글만** 정리(사용자 한글은 안 건드림 — 함정 B15) |
| `Invoke-HwpAction $h <액션> @{항목=값} [-With {param($p) …}]` | 액션 실행. 항목 이름을 **실행 중인 판의** 카탈로그로 검증하고 없으면 멈춘다(함정 B1). 경로는 한컴 예제와 같은 `HAction` + `HParameterSet`, 값은 형식 속성으로 대입(함정 B2·B12). 형식 셋이 어긋나면 문자열 경로로 돌고 내부 이름은 `catalog/itemids.tsv`(함정 B14) |
| `Open-Hwp $h <경로> [-InPlace]` | **기본은 임시 사본을 연다.** 돌려준 경로가 실제로 연 파일 |
| `Save-Hwp $h <경로> [-Force]` | 확장자로 형식 선택(.hwpx HWPX · .hwp HWP · .pdf PDF · .txt TEXT · .html HTML). 있는 파일은 `-Force` 없이 안 덮는다 |
| `Invoke-HwpExperiment -Name -Setup -Act -Out` | 실험 한 번(§7) |

```powershell
. "<SKILL_DIR>\hwp\scripts\hwpcom.ps1"
$h = Start-Hwp
try {
    Invoke-HwpAction $h InsertText @{ Text = '제목' }
    [void]$h.Run('SelectAll')
    Invoke-HwpAction $h CharShape @{ Bold = 1; Height = 1500 }          # 15pt 진하게
    Save-Hwp $h 'C:\out\문서.hwpx'
} finally { Stop-Hwp $h }
```

## §2 기본 흐름과 시간 제한

```
Start-Hwp → (Open-Hwp 사본) → 액션·메서드 → Save-Hwp → Stop-Hwp      ← finally 에서 반드시 Stop
```

**숨은 창에 대화상자가 뜨면 COM 호출이 영영 안 돌아온다**(함정 B5). 처음 쓰는 액션·남의 파일은
**별도 프로세스 + 시간 제한**으로 돌린다. 넘으면 그 한글만 내린다.

```powershell
. "<SKILL_DIR>\hwp\scripts\hwpcom.ps1"
$before = Get-HwpAutomationPids
$j = Start-Job { & pwsh -NoProfile -File '<작업 스크립트>.ps1' 2>&1 | Out-String }
if (-not (Wait-Job $j -Timeout 60)) { Stop-Job $j; Stop-HwpOrphans -Before $before }
```

**★ 「한글 전부 강제 종료」(`Get-Process Hwp | Stop-Process`)는 절대 쓰지 않는다** — 사용자가 작업 중인 한글이
저장 없이 닫힌다. `Stop-HwpOrphans` 는 **새로 뜬 자동화 한글**(실행 인자 `-Automation`/`-Embedding`)만 끈다.
사용자가 직접 연 한글에는 그 인자가 없다(실측: COM → `-Automation -Embedding`, 미리 띄운 판 → `-Automation`).
한글을 수십 번 띄우는 실험 묶음은 숨김 창이어도 포커스를 흔들 수 있으니 **사용자가 PC 를 쓰지 않을 때** 돌린다.

## §3 한글에게 문서 짓게 하기 — 액션

한글의 거의 모든 기능은 **액션**(이름 문자열)이다. 1,787개가 실재한다(`catalog/actions.tsv`, 한글에게 하나씩 물어 거른 목록).

1. **이름을 찾는다** — `catalog/actions.tsv` 를 grep. 기억으로 쓰지 않는다(기억으로 쓴 8개 중 2개 — `ParaShape`·`TableCellBorderFill` — 가 없는 이름이었다. 맞는 이름은 `ParagraphShape`·`CellBorderFill`).
   둘째 열이 쓰는 파라미터셋이다. 비어 있으면 값 없이 `Run` 하는 액션. 마지막 열들(`v11` = 2020, `v13` = 2024)이
   **그 판에 있나**다 — v11 이 빈 것은 2020 에 없다(1권 §15-4).
2. **넣을 항목을 찾는다** — `catalog/paramsets.tsv` 에서 그 셋의 항목·타입.
3. **값의 뜻을 찾는다** — 열거값은 `catalog/enums.tsv`, 단위는 아래.
4. **실행** — `Invoke-HwpAction`. 하위 셋은 `-With { param($p) $p.FillAttr.WinBrushFaceColor = … }`.

| COM 단위 | |
|---|---|
| 글자 크기 `Height` | 1pt = 100 |
| 문단 여백·간격 `LeftMargin` `Indentation` `PrevSpacing` … | **HWPUNIT × 2** — 10pt 는 2000 (함정 B3) |
| 줄 간격 `LineSpacing` | % (PERCENT 일 때) |
| 쪽 여백 `PageDef.*Margin`, 표·셀 크기 | HWPUNIT (1mm = 283.465) |
| 색 `TextColor` `WinBrushFaceColor` | **BGR 정수** — RGB(255,238,204) 는 `0x00CCEEFF` (함정 A4) |

**선택이 먼저다.** 글자·문단 모양 액션은 선택 영역(없으면 커서 자리)에 먹는다 — `SelectAll`, 셀은 `TableCellBlock`.

## §4 자주 쓰는 액션 (실측)

모두 `lab/experiments.ps1` 에서 **한글 2020·2024 두 판으로** 돌려 XML 결과까지 확인한 것이다(1권 §5~§12, 판 차이는 §15).
아래 액션·항목은 **전부 두 판에 다 있다.** 외곽선은 `CharShape @{OutLineType=1}`(형식 대입이라 먹는다 — 함정 B12) 또는 `CharShapeOutline`(켜고 끔).

| 하고 싶은 것 | 액션 · 항목 |
|---|---|
| 글자 넣기 | `InsertText @{Text=…}` |
| 문단 나누기 / 줄 바꾸기 / 쪽 나누기 | `BreakPara` / `BreakLine` / `BreakPage` |
| 탭 · 고정폭 빈칸 · 묶음 빈칸 | `InsertTab` · `InsertFixedWidthSpace` · `InsertNonBreakingSpace` |
| 이동·선택 | `MoveDocBegin` `MoveDocEnd` `MoveParaEnd` `SelectAll` |
| 글자 모양 | `CharShape @{Bold=1; Italic=1; Height=1200; TextColor=…; RatioHangul=90; SpacingHangul=-5; UnderlineType=1; StrikeOutType=1; SuperScript=1; FaceNameHangul='휴먼명조'; FontTypeHangul=1}` |
| 문단 모양 | `ParagraphShape @{AlignType=3; LineSpacing=130; LeftMargin=2000; Indentation=-2000; PrevSpacing=1000; NextSpacing=500; BreakNonLatinWord=0; Condense=75}` |
| 쪽 설정 | `PageSetup -With { param($p) $p.PageDef.TopMargin = 5669; $p.PageDef.Landscape = 1 }` |
| 표 만들기 | `TableCreate @{Rows=3; Cols=3}` — 커서가 (0,0) 셀로 들어간다 |
| 셀 고르기·넓히기 | `TableCellBlock` → `TableCellBlockExtend` → `TableRightCell`/`TableLowerCell` |
| 셀 합치기 / 나누기 | `TableMergeCell` / `TableSplitCell @{Rows=0; Cols=2}` |
| 셀 테두리 | `CellBorderFill @{BorderTypeBottom=2; BorderWidthBottom=4}` (값은 enums) |
| 셀 배경 | `CellBorderFill -With { param($p) $p.FillAttr.type=1; $p.FillAttr.WindowsBrush=1; $p.FillAttr.WinBrushFaceColor=0x00CCEEFF; $p.FillAttr.WinBrushHatchColor=0; $p.FillAttr.WinBrushFaceStyle=-1 }` |
| 셀 정렬 | `TableCellAlignCenterCenter` 등 9가지 (액션 이름이 곧 위치) |
| 행 추가 · 셀 폭 조금 | `TableInsertLowerRow` · `TableResizeCellRight`(1mm) |
| 글자처럼 취급 켜고 끄기 | `TableTreatAsChar` |
| 누름틀 | `InsertFieldTemplate @{TemplateDirection='안내문'; TemplateName='이름'; TemplateHelp='도움말'}` |
| 머리말 | `HeaderFooter` → (머리말 안으로 들어감) `InsertText` → `CloseEx` |
| 쪽 번호 | `PageNumPos @{DrawPos=5; NumberFormat=0}` (아래 가운데, 1 2 3) |
| 문단 번호 / 글머리표 | `PutParaNumber` / `PutBullet` (선택 영역에) |
| 스타일 | `Style @{Apply=2}` — Apply 는 스타일 id(2 = 개요 1, 1권 §3) |
| 각주 | `InsertFootnote` → `InsertText` → `CloseEx` |

## §5 메서드

액션이 아닌 것 — 자동화 객체에 바로 부른다(전체 시그니처 `catalog/api.tsv`).

| 메서드 | 쓰임 · 실측 |
|---|---|
| `PutFieldText(이름, 값)` | 누름틀 채우기 — 안내문이 사라지고 값이 들어간다 [실험 61] |
| `GetFieldList(번호, 옵션)` · `GetFieldText(이름)` · `FieldExist(이름)` | 누름틀 목록·값 — **시그니처만 확인**, 실행 실측 전 |
| `InsertPicture(경로, $true, 0, $false, $false, 0, 0, 0)` | 그림 넣기(포함·원래 크기) — BinData 와 목록까지 한글이 처리 [실험 62] |
| `PageCount` | 쪽 수 |
| `GetPageText(쪽0부터, 0)` | 그 쪽의 글자 |
| `GetTextFile("TEXT", "")` | 문서 전체 글자 (`"saveblock"` = 선택 영역만) |
| `CreatePageImage(경로, 쪽0부터, dpi, 24, "bmp")` | 쪽 렌더. **bmp·gif 만 먹는다** — png 를 줘도 BMP 로 저장하며 확장자를 .bmp 로 바꾼다(함정 B6) |
| `SaveAs(경로, 형식, "")` | 형식 `HWPX` `HWP` `PDF` `TEXT` `HTML` |
| `Open(경로, "", "lock:false;forceopen:true;versionwarning:false")` | 열기 옵션(공문 세트 변환기와 같은 값) |
| `Run(액션)` | 파라미터 없는 액션 |
| `Clear(1)` | 저장하지 않고 비운다 — 같은 한글로 새 문서를 시작할 때 |

## §6 확인 — 열리나·쪽 수·쪽 이미지

1권으로 지은 파일, 공문 세트 엔진으로 고친 파일 모두 마지막에 여기를 지난다. **한 줄이다.**

```powershell
pwsh -NoProfile -File "<SKILL_DIR>\hwp\scripts\hwpcheck.ps1" "<문서>.hwpx" -Out "<이미지 폴더>"
```

```
쪽 수: 1
  1쪽 글자 526자: 1. 관련 가. ○○○○-423(2026.4.23., …
이미지: <이미지 폴더>\p*.png  (원본 해시 그대로 ✔)
```

사본을 열고, 별도 프로세스·시간 제한(기본 90초)으로 돌고, 끝나면 원본 해시를 다시 잰다.
exit `0` 열림 · `1` 안 열림/오류 · `2` 시간 초과(대화상자 추정) · `3` 원본이 바뀜. 이미지는 `Read` 로 바로 본다.

- 「열렸다」만으로 정상이라 하지 않는다 — **암호화(DRM, `.pme` 시그니처 504d4500) 파일도 Open 이 True** 를 주고 깨진 글자 40쪽을 만든다(공문 세트 _개선 2026-09-16). 쪽 수와 쪽 글자(`GetPageText`)를 함께 본다.
- 쪽별 글자(`GetPageText`)에는 **표 안 글자가 빠진다**(함정 B13) — 글자 수가 적다고 내용이 없는 것이 아니다.
- 줄·쪽 판정은 **렌더 이미지**로 한다. 저장 파일의 `linesegarray` 는 캐시라 렌더와 다를 수 있다(함정 A16).
- 렌더 이미지는 1쪽 794×1122px(96dpi, A4). 왼쪽 본문 시작은 114px(30mm) — 들여쓰기 같은 치수를 픽셀로 잴 수 있다(1인치 = 96px).

## §7 모르는 기능 배우기 — 실험 장비

이 사전에 없는 기능을 만나면 **추측해서 XML 을 쓰지 말고 한글에게 시켜서 본다.** 장비가 스킬에 들어 있다.

```powershell
. "<SKILL_DIR>\hwp\scripts\hwpcom.ps1"
Invoke-HwpExperiment -Name '70-새기능' -Out 'C:\tmp\lab' `
    -Setup { param($h) Invoke-HwpAction $h InsertText @{ Text = '가나다' } } `
    -Act   { param($h) [void]$h.Run('SelectAll'); Invoke-HwpAction $h <액션> @{ <항목> = <값> } }
# → C:\tmp\lab\70-새기능.diff — 줄 차이 + 「의미 차이」(정의가 속성 단위로 어떻게 바뀌었나)
```

| 장비 | 하는 일 |
|---|---|
| `scripts/hwpxdiff.py 전.hwpx 후.hwpx` | 두 HWPX 의 XML 차이. 잡음(줄 배치 캐시·저장 시각·커서)을 걷고, 본문이 가리키는 정의가 바뀐 자리를 속성 단위로 보여 준다 |
| `lab/experiments.ps1 -Out … [-Only '5*']` | 이 사전의 근거 실험 전부 — 실험마다 별도 프로세스·시간 제한 |
| `lab/sweep.ps1 -Out …` | 열거값을 0부터 넣어 보며 XML 값을 모은다(→ `catalog/enums.tsv`) |
| `scripts/build_catalog.ps1` | 액션·파라미터셋·API 카탈로그를 설치된 한글에서 다시 뽑는다(15초) |

**배운 것은 남긴다** — 새 실험을 `lab/experiments.ps1` 에 더하고, 결과를 1권 해당 절과 함정 표에 근거 이름과 함께 적는다.
한글 판이 바뀌면 `build_catalog.ps1` → `experiments.ps1` → `sweep.ps1` 를 다시 돌려 달라진 것만 고친다.

## §8 공식 자료와 사용 조건

| 자료 | 위치 | 쓰임 |
|---|---|---|
| 한컴 자동화 문서 3종(2025-04판): HwpAutomation(API 69쪽) · ActionTable(52쪽) · ParameterSetTable(179쪽) | `github.com/hancom-io/devcenter-archive` 의 `hwp-automation/` | 액션·항목의 공식 설명. 이 사전의 카탈로그는 프로그램에서 직접 뽑은 것이라 설명이 없다 — 뜻이 궁금하면 여기 |
| 한컴 개발자 포럼(자동화) | `forum.developer.hancom.com/c/hwp-automation/52` | 직원 답변 — 보안 모듈 등 함정의 1차 근거 |
| OWPML 표준 KS X 6101 (2024-10-30 3차 개정) | e-나라표준 · KSSN | HWPX 형식의 공식 규격 |
| hwpx-owpml-model (Apache-2.0) | `github.com/hancom-io/hwpx-owpml-model` | 한컴이 공개한 OWPML 요소 모델(C++) |

> **사용 조건** — 한컴 개발자 허브는 「개인의 비상업 목적은 자유, 상업 판매 솔루션·응용프로그램 개발에는 한컴 승인과
> 별도 라이선스」라고 고지한다. 이 스킬은 비상업 업무용이다(배포자 확인 2026-10-11). 그래도 이 사전은 공식 문서의 표를
> 옮기지 않고 **설치된 프로그램에서 직접 잰 결과**와 링크만 담는다.
