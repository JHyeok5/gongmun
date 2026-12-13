> **참조 문서** `references/ref-engine.md` — 원래 스킬 `references/ref-engine.md`
>
> HWPX 편집 엔진 찾아보기 — 코드 본문은 작업 폴더의 `${SKILL_DIR}/scripts/hwpx.py` 에 있고 이 스킬은 **어떤 함수가 있고 어떻게 부르는지**만 담는다. hp:t 텍스트 입출력(txt·settext·settext_fw·raw), 누름틀 짝 관리(strip_fields·has_field·field_pairs·check_fields), 문단·셀 쓰기(set_para·set_cell·set_cell_text·clone_row·put_row·drop), 표 수술(renumber·add_row·del_row·add_cols·donors·find_tbl·border_roles_scan·inline_table), 스타일 파생(derive_charpr·derive_parapr·right_twin·derive_borderfill), 셀 폭·헤더바·볼드·라벨·그림·복제원 자격(qualify)·저장(save). 【공문서 작업 세트 참조 — ④references/4-edit.md 이 쓴다】 WHEN ④로 HWPX를 편집할 때. "E.set_cell 어떻게 쓰지", "누름틀 지우는 함수", "셀에 값 넣는 함수", "볼드 함수", "스타일 쌍둥이", "저장 함수", "엔진 어디 있지" 같은 요청일 때. HOW `import hwpx as E` 후 `E.load(unpack 디렉토리)`. 조각 코드를 새로 짜지 않고 여기 있는 함수를 쓴다. `${SKILL_DIR}/scripts/hwpx.py` 가 없으면 **기억으로 엔진을 다시 쓰지 말고 멈춰서 사용자에게 알린다.**


# ▣ 편집 엔진 — 함수 찾아보기

**코드는 작업 폴더 안에 있다.** 이 스킬은 색인이다.

```
<작업 폴더>/${SKILL_DIR}/scripts/hwpx.py     ← 엔진 본문 (약 1,800줄, 2026-09-24 기준)
```

## 쓰는 법

```python
import sys; sys.path.insert(0, "${SKILL_DIR}/scripts")   # 작업 폴더에서 실행
import hwpx as E
E.load("work")            # ← unpack 디렉토리. 문서를 바꿀 때마다 다시 부른다
...
E.save()                  # 누름틀 걷어내기(R11)·짝 검증·자동 교정·linesegarray 제거 포함
```

> **3.2 — 서식 입히기 엔진은 따로다(`scripts/compose.py`).** 편집 스크립트가 부르지 않는다 — BUILDS 항목에 `compose="<원고 절 머리>"` 를
> 두면 빌드가 서식원을 풀어 본문을 원고로 다시 짓고, 그다음 `edit(E)` 가 있으면 돈다(④ §2.1). `edit` 안에서 쓸 만한 것 —
> `E.replace_text("<옛 글>", "<새 글>")`(표 번호 없이 글로 찾아 바꾼다 · 못 찾으면 멈춘다).
> `python3 scripts/compose.py <서식원.hwpx…>` 는 서식 지문(갈래 요약)을 찍는다 — `pick` 「서식 후보」의 그 줄이다.

> **옛 방식과 달라진 것 하나** — 예전에는 이 스킬 본문의 코드를 파일로 복사해 저장하고 그 안의 `BASE` 값을 고친 뒤
> **한 프로세스에 한 번만** import 해야 했다. **그 방식은 이제 쓰지 않는다.** 지금은 `E.load()`가
> 그 자리를 대신하고 **파생 스타일 캐시를 비우므로 문서를 여러 번 열어도 안전하다.**
> (옛 `_bold_id(cache={})`는 기본 인자 캐시라 두 번째 문서에 첫 문서의 charPr id를 물려줬다.)

## ★ 엔진을 import 할 수 없을 때 — 사다리

앱이 스킬을 읽기 전용 캐시로 꺼내 두면 **그 경로가 셸의 파일시스템에 없을 수 있다**
(`os.path.isdir` False · `[WinError 3]`). 그렇다고 조각 코드로 내려가지 않는다.

```
① scripts/hwpx.py 를 import 한다                                    ← ④ R1. 언제나 첫 번째
② 안 되면 셸에서 보이는 설치본을 찾아 쓴다 — 같은 코드다 (판 `VERSION` 이 같아야 한다)
     ~/.claude/plugins/…/skills/gongmun/scripts · ~/.claude/skills/…/gongmun/scripts
③ 그것도 안 되면 lxml 로 직접 다룬다
④ lxml 도 없으면 원시 XML 문자열 치환만 한다 — 텍스트만. 구조는 못 바꾼다
⑤ xml.etree.ElementTree 로 재직렬화하지 않는다                       ← 절대
```

> **★ ET 로 재직렬화하면 파일이 깨진다.** 등록하지 않은 네임스페이스 접두사를 `ns0`·`ns2` 로
> 바꾼다. 2026-09-05 실측 — 루트가 `<hs:sec>` → `<ns0:sec>`, `xmlns` 접두사 **15개 → 3개**(14개 소실).
> `register_namespace('hp', …)` 로 하나만 등록해도 나머지가 날아간다.
> **엔진이 lxml 을 쓰는 이유가 이것이다** — lxml 은 접두사를 그대로 보존한다.

### 엔진 없이 편집했다면 — 마지막에 반드시 엔진으로 한 번 재저장한다

`save()` 가 해 주던 뒤처리를 조각 코드는 통째로 빠뜨린다. 2026-09-05 실측 —
lxml 로 직접 저장한 공문 두 건에 **`linesegarray` 78·79개**가 남아 차단 ㉒ 에 걸렸고(글자 겹침),
`Preview/PrvText.txt` 도 옛 내용 그대로여서 탐색기 미리보기에 다른 문서가 보였다(검사 ⑮).

```python
base = tempfile.mkdtemp(); zipfile.ZipFile(DOC).extractall(base)
E.load(base); E.save(); pack.repack(DOC, DOC + ".new", base)   # 편집 없이 돌려도 된다
```

결과 — `linesegarray` 78/79 → **0**, `PrvText` 2,069 → 2,652 바이트로 갱신,
파일 크기는 오히려 64.5KB → 61.6KB 로 줄었다.

### 검증 체크리스트 — 엔진 없이 만든 산출물

```python
zo = zipfile.ZipFile(out)
assert zo.testzip() is None                                   # zip 무결성
assert zo.namelist() == 원본_namelist                         # 엔트리 수·순서
assert zo.getinfo("mimetype").compress_type == 0              # STORED
t = zo.read("Contents/section0.xml").decode("utf-8")
assert len(re.findall(r"\bns\d+:", t)) == 0                   # 자동 접두사 0
assert "<hs:sec" in t[:400]                                   # 루트 보존
assert len(set(re.findall(r"xmlns:(\w+)=", t[:2000]))) == 15  # 접두사 개수
for n in names:                                               # 손댄 것 외 바이트 동일
    if n != KEY: assert zo.read(n) == 원본[n]
```

재포장은 **`mimetype` 만 `ZIP_STORED`**, 나머지는 `ZIP_DEFLATED`, 엔트리 목록과 순서를 원본 그대로.
압축률 차이로 파일 크기가 줄 수는 있으나 위 검증을 통과하면 정상이다.

---

> **★ 조각 코드를 새로 짜지 않는다** (④ R1). 새로 짜면 `settext`의 자식 제거(R10)나
> `strip_fields`(R11)를 반드시 빠뜨린다. 반쪽 엔진으로 편집한 사고가 실제로 있었다.
>
> **★ 검증·읽기 코드도 같다.** 즉석 XML 파싱이 엔진과 다른 답을 내면 **의심할 쪽은 즉석 코드다** —
> 즉석 검증이 `hp:switch` 를 몰라 여백을 0/0으로 읽고, 멀쩡한 `derive_parapr` 를 뒤엎은 사고가
> 있었다. 여백은 `E.margin_of(pp_id)`, 행잉은 `E.hang(p)`·`E.align_hangs()` 로 맞춘다(§내어쓰기).

> **★ `${SKILL_DIR}/scripts/hwpx.py`가 없으면 위 사다리를 ②부터 탄다.** 기억으로 엔진을 다시
> 쓰지 않는다. ②(셸에서 보이는 설치본)까지 실패했을 때만 사용자에게
> 「엔진 `hwpx.py` 를 못 찾았습니다 — SKILL_DIR 을 다시 잡아 주세요」라고 알린다.
> 이 세트는 코드가 **스킬과 함께** 다닌다.

---

# 함수 찾아보기

| 하고 싶은 것 | 함수 |
|---|---|
| 문서 열기 | `load(base)` — unpack 디렉토리. 캐시를 비운다 |
| `hp:t` 전문 읽기 (fwSpace 포함) | `txt(t)` · `raw(p)` 직속만 · `raw_all(p)` 표 안까지 |
| `hp:t` 쓰기 | `settext` · **전각공백 살려 쓰기 `settext_fw`** |
| 문단 텍스트 교체 | `set_para` · **누름틀 run 의 옛 텍스트까지 `set_para_all`** |
| 셀 값 교체 | `set_cell(lines)` 문단 분할 · **셀 서식 그대로 글자만 `set_cell_text`** |
| 셀 주소로 쓰기 | `put(ti,row,{colAddr:값})` · `cell_at` — 없는 주소면 **예외**(R2) |
| 복제 | `clone_para` · `clone_row` — **둘 다 내부에서 `strip_fields`** |
| 문단 삭제 | `drop([i])` — 누름틀 있으면 예외 (먼저 `strip_fields(p)`) |
| 누름틀 | `strip_fields` · `has_field` · `field_pairs` · `check_fields` |
| 셀에 들어가나 | `fitcheck(tc,text)` → 1.0 초과면 압축, 1.4 초과면 겹침 |
| 줄바꿈 방식 | `set_linewrap(tbl,"BREAK")` |
| 장 헤더바 | `set_section_header(tbl,"Ⅳ","제목")` — 폭 재계산 포함 |
| 공문 표 1pt 줄이기 | `body_height()` · `shrink_table_font(tbl)` |
| 볼드 | `bold_header_row` · `bold_column` · `bold_runs` · `set_para_bold_label` |
| 스타일 쌍둥이 | `derive_charpr` · `derive_parapr` · **금액 우측정렬 `right_twin`** · `derive_borderfill` |
| 라벨 정리 | `unpad_labels()` — 공백 패딩 + 가운뎃점 |
| 위계 | `apply_hanging()` — 원본 방식 자동 판별 |
| **여백 읽기 (switch 안)** | `margin_of(pp_id)` — 검증은 반드시 이걸로. `paraPr` 직속 margin 은 한글이 안 읽는다 |
| **행잉 인덴트** | `hang(p)` — `left`=0 · `intent`=−(**앞 빈칸 + 글머리 + 뒤 빈칸** 폭, `head_w` 실측 모형). 2026-11-08 두 판 재측정으로 「앞 빈칸 제외」 규칙을 버렸다 — 아래 §내어쓰기 |
| **글머리 문단 한 번에 맞추기** | `align_hangs(scope="all", k=2, numbered=False, uniform=True)` — 기호 글머리(❍=U+F06D 등) 뒤 빈칸을 **고정폭 빈칸 k개**로, 내어쓰기를 실측 모형으로, 머리를 자간 0 의 제 run 으로(같은 단계끼리 시작이 같게). 복제원에서 딸려 온 제각각 값(−3331·−8108·−10004 …)을 바로잡는다 · `numbered=True` 면 가. 1. 1) (1) 가) 도 |
| 글머리 폭 | `head_w(head, p)` 또는 `head_w(head, em=, spacing=, bold=)` — HU · `run_metrics(p)` → (em, 자간, 굵게) · `bullet_gap(text, k=2)` 문자열만 |
| **엔진 사본 판** | 불러올 때 다른 호스트 사본(Claude·.agents·Codex·Aside)이 더 새 판이면 stderr 로 알린다 — `engine_copies()` · 맞추기 `cli.py skills --apply` · 끄기 `GONGMUN_QUIET_ENGINE=1` |
| 그림 | `fix_pics` · `drop_pics(base)` — **BinData·manifest까지** |
| **행 수술 (회차 D 승격)** | `add_row(tbl,src,after)`·`del_row(tbl,ri)` 복제·삭제(안에서 `renumber`) · **`renumber`** rowAddr·rowCnt·높이 재부여(병합표는 높이 보존). **병합 없는 표에만** 쓴다 (④ R16). ⚠ `src=-2` 가 중간행인 것은 **4행 이상** 표뿐이다 — 3행 표(머리·첫·끝)에서는 「첫행」을 복제해 행마다 이중선이 생긴다. 3행 표는 늘린 뒤 `border_roles(tbl)` 로 역할 지도를 읽어 **행 위치에 맞게** `borderFillIDRef` 를 다시 매긴다 — 엔진에 적용 함수는 아직 없다(회차 2) |
| **열 수술** | `add_cols(tbl,widths,roles=,bf=)` — 폭 총합 보존 · 몇 열이든 |
| **참조 기반 쓰기** | `put_row(tbl,ri,{colAddr:값})` — 표 복제 후에도 안전 |
| **표 찾기·고르기** | `find_tbl(root,"비목","산출내역")` 머리행 텍스트 · `donors(tbl,col)` 1×1만 |
| **테두리 역할 지도** | `border_roles_scan()` — 복제원에서 읽는다. 상수 금지 |
| **부유 표 인라인** | `inline_table(tbl)` — 멱등 |
| **복제원 자격** | `qualify(path)` → (ok, 이유, 참고, 못읽음) — 잠금·변경추적 |
| 저장 | `save()` — 누름틀 걷어내기 + 짝 검증 + 줄 나눔·표 테두리 자동 교정 + linesegarray 제거 |

**모듈 전역** — `NS` `Q()` `QH()` `tables()` `tops()` `rows(ti)` `live_cp()` `live_pp()` ·
장 헤더바 상수 `HDR_NUM` `HDR_GAP` `HDR_MIN` `HDR_FILL`.

---

# 내어쓰기 — 글머리 문단의 넘어간 줄 (2026-11-08 두 판 재측정)

**규칙 하나 — 한글은 넘어간 줄을 「문단 왼쪽 + |intent|」에 놓는다**(한글 2020 11.0.0.2129 · 2024 13.0.0.711 같다).
첫 줄 본문은 앞 빈칸·글머리·뒤 빈칸 뒤에서 시작하므로 `intent = −(그 셋의 폭)` 이다. 앞 빈칸을 빼면
「  가. 」 −10px · 「    1) 」 −28px · 「   ❍ 」 −24px 만큼 넘어간 줄이 왼쪽으로 나간다.

**폭 모형** (`head_w`) — 폭 = Σ(글자별 계수) × em × (1 + 자간/100) × (굵게면 1.02), em = 글자 크기 × 한글 장평

| 글자 | 계수 | 글자 | 계수 |
|---|---|---|---|
| 일반 빈칸 | 0.5 | 고정폭 빈칸(`hp:fwSpace`, U+3000) | **0.25** — 이름은 「전각」이지만 1em 이 아니다 |
| 기호 글머리 ❍ 등 | 0.98 | 한글·전각 | 1.0 |
| 숫자 | 0.55 | 마침표·쉼표 | 0.25 |
| 괄호 | 0.33 | 그 밖 반각 | 0.5 |

실측 맞춤(96dpi · 1px = 75 HU) — 12pt 「   ❍＋고정폭 2」 3555(모형 3576) · 자간 −6 3333(3361) · 굵게 3630(3648) ·
10pt 「❍＋고정폭 1」 1280(1230) · 「❍＋고정폭 2」 1510(1480) · 「  가.＋고정폭 2」 3263(3300) · 「    1)＋고정폭 2」 3975(4056).

**뒤 빈칸은 고정폭으로** — 일반 빈칸은 양쪽 정렬(최소 공백 25%)이 줄마다 늘이고 줄인다. 번호 글머리 뒤 일반 빈칸은
+2~3px 남았다(「  가. 」 +2 · 「    1) 」 +3). 고정폭 빈칸 2개 = 일반 빈칸 1개 간격. `align_hangs()` 가 바꾼다.

**같은 단계끼리도 맞춘다** (2026-11-09) — 내어쓰기가 문단마다 맞아도, 같은 단계 ❍ 문단의 **자간이 문단마다 다르면**
(복제원에서 굵은 문단 자간 0 · 보통 문단 자간 −6) 글머리가 3px, 본문이 3~4px 어긋난다. `align_hangs()` 는 기본으로
머리(앞 빈칸 + 글머리 + 뒤 빈칸)를 **제 run 으로 떼어 자간 0** 의 글자 모양을 준다(`uniform=True` · 본문 글자 모양은 그대로).
실측 — 과업지시서에서 같은 단계 어긋남 6줄 → 0줄, 넘어간 줄 13줄 모두 2px 안(두 판). 머리가 빈 `hp:t` 뒤에 있거나
탭 같은 안쪽 요소가 있으면 떼지 않는다. 글자 모양을 읽을 때는 **글자가 든** 첫 run 을 본다(빈 run 의 자간 0 을 읽어 2px 틀렸다).

**확인은 렌더로** — `render` 가 쪽마다 `hangcheck.py` 를 돌려 「내어쓰기 어긋남」을 센다(±2px 넘으면 ⚠).
넘어간 줄(문단 안)과 **같은 단계 글머리 시작·본문 시작**(문단 사이)을 함께 잰다.
완료 기준 실측: 기결재 과업지시서를 복제원으로 `align_hangs()` 한 판 — ❍ 문단 43개, 넘어간 줄 17줄 모두 2px 안(두 판).
같은 판에서 내어쓰기만 −3000 으로 비튼 대조판은 17줄 중 16줄이 5~8px 로 잡혔다.

```python
E.load(base)
… 편집 …
E.align_hangs()                 # 기호 글머리 전부 — 표 안까지
E.align_hangs(numbered=True)    # 번호 글머리까지 (기결재 관행 「가. 」 뒤 일반 빈칸을 고정폭으로 바꾼다 — 사용자 확인 뒤)
E.save()
```

> ★ 2026-11-08 사고 — 첫 `hp:t` 조각이 앞 빈칸뿐(「   」+「❍ 계약상대자는…」)인 문단에서 옛 코드가 첫 조각을
> 글머리 조각으로 오인해 앞 빈칸을 고정폭 둘로 바꿨다 → 4px 어긋남. 지금은 문단 글자 위치로 바꾼다(`_replace_span`).

---

# 왜 이 함수들이 이렇게 생겼나 — 다섯 줄

각 함수의 docstring에 근거가 그대로 붙어 있다. 자주 걸리는 것만 —

| | |
|---|---|
| `txt()`가 따로 있는 이유 | `t.text`만 읽으면 **첫 자식 앞에서 잘린다.** 공문 날짜(`2026.　7.　24.`)가 여기 걸린다 |
| `settext()`가 자식을 지우는 이유 | 안 지우면 옛 `tail`이 새 텍스트 **뒤에 남는다** (R10) |
| `clone_*`가 `strip_fields`를 부르는 이유 | 누름틀 끝 표식이 함께 복제돼 짝이 깨지고 **한글이 파일을 아예 못 연다** (R11) |
| `field_pairs()`가 `name="본문"`을 빼는 이유 | 실측 35개 파일에서 `name=""` 40:40 ✅ · `name="본문"` **65:14**. 포함하면 정상 문서가 막힌다 |
| `put()`이 없는 주소에 예외를 던지는 이유 | 조용히 아무 데도 안 쓰이는 것이 가장 나쁜 실패다 (R2) |

절대 규칙 R1~R19와 표준 편집 절차는 **④ `references/4-edit.md`** 이 정본이다.

---

# 핵심 한 줄

**조각 코드를 새로 짜면 반드시 `settext`의 자식 제거와 `strip_fields`를 빠뜨린다.** `${SKILL_DIR}/scripts/hwpx.py`의 함수를 쓴다.
