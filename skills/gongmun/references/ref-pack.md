> **참조 문서** `references/ref-pack.md` — 원래 스킬 `references/ref-pack.md`
>
> WHAT HWPX 파일이 한글에서 열리지 않거나 레이아웃이 깨질 때의 원인과 규칙 — zip 재포장(pack) 방식, Preview와 container.xml의 관계, 레이아웃 캐시 linesegarray, 표 행은 엔진으로만 넣고 뺀다, 표를 고르는 법(머리행 텍스트), 열 폭·열 정렬 재계산, 원인 좁히기(zip 엔트리 대조·이분 탐색). WHEN .hwpx를 편집·생성한 뒤 "파일이 안 열려", "에러가 뜨면서 열리지 않아", "열리긴 하는데 다 깨졌어", "글자가 겹쳐", "표가 넘쳐", "금액 정렬이 이상해", "미리보기가 편집 전 내용이야" 같은 말이 나올 때. ④references/4-edit.md로 표를 편집하기 전에 읽어 두면 사고를 예방한다. HOW 원본 zip의 엔트리·압축방식을 그대로 두고 section0.xml만 교체한다. container.xml은 절대 건드리지 않는다. 편집한 문단의 linesegarray는 전량 제거해 한글이 재계산하게 한다. 표의 tr은 손으로 지우지 않는다. 병합 없는 표는 E.del_row(안에서 renumber), 병합표는 비워 두고 사용자가 한글에서 지운다. 표는 colCnt가 아니라 머리행 텍스트로 고른다 — 머리표도 열이 많다. 금액 열은 우측, 산출내역은 양쪽 정렬로 paraPr을 파생한다. 원인은 추측하지 말고 원본과 산출물의 zip 엔트리를 대조해 좁힌다. 【공문서 작업 세트 참조 — ④references/4-edit.md·③references/3-inspect.md 보완】


# HWPX 재포장·표 편집 — 안 열리거나 깨질 때

<!-- 목차 · 자동 -->
## 목차

- 0. 증상 → 원인 대응표
- 1. ★ pack — 원본 zip을 살리고 section0.xml만 갈아끼운다
  - 하지 말 것 — unpack → 통째로 repack
  - 1-2. Preview — container.xml이 참조하면 건드리지 말 것 ★
- 2. ★ linesegarray — 편집했으면 지운다
- 3. ★ 표 — tr을 손으로 지우지 않는다 · 표는 머리행으로 고른다
  - 3-1. 행은 엔진으로만 넣고 뺀다
  - 3-2. ★ 표는 colCnt가 아니라 머리행 텍스트로 고른다
- 4. ★ 열 폭과 열 정렬은 복제원 내용에 맞춰진 값이다
  - 4-1. 폭 — 총합을 보존하며 재배분
  - 4-2. ★ 정렬 — 열 성격대로
- 5. 줄바꿈은 요소다
- 6. ★ 원인은 추측하지 말고 대조로 좁힌다
  - 6-1. 먼저 zip 엔트리를 대조한다 — 여기서 대부분 잡힌다
  - 6-2. 그래도 모르면 이분 탐색
  - 6-3. 열리는 것이 확인된 문서를 복제원으로 삼는다
- 7. 편집 후 자가 검사
- 핵심 한 줄

---

④`references/4-edit.md`의 편집 규칙을 보완한다. **실제 사고에서 얻은 것만** 적었다.

---

# 0. 증상 → 원인 대응표

| 증상 | 가장 먼저 볼 것 | 절 |
|---|---|:---:|
| **에러가 뜨며 아예 안 열림** | `META-INF/container.xml`이 원본과 다른가 | §1 |
| 〃 | 표의 `tr`을 지웠는가 | §3 |
| 〃 | 누름틀 `fieldBegin`/`fieldEnd` 짝 · `hp:t` 안 raw 개행 | ④ · §5 |
| **열리는데 글자가 겹치고 잘림** | `linesegarray`를 지웠는가 | §2 |
| **표가 넘치거나 칸을 벗어남** | 복제원의 열 폭을 그대로 뒀는가 | §4 |
| **엉뚱한 표가 바뀌었음** | 표를 `colCnt`로 골랐는가 | §3-2 |
| 금액이 왼쪽에 붙어 있음 | 열 정렬 paraPr | §4-2 |
| 미리보기가 편집 전 내용 / 아예 안 뜸 | `Preview/PrvImage.png` | §1-2 |

---

# 1. ★ pack — 원본 zip을 살리고 section0.xml만 갈아끼운다

## 하지 말 것 — unpack → 통째로 repack

디렉토리로 풀었다가 다시 묶으면 **엔트리 구성·압축방식·부수 파일이 조용히 달라진다.** 실제로 이 방식에서 `META-INF/container.xml`이 475→404바이트로 줄어 파일이 열리지 않았다.

**코드는 `${SKILL_DIR}/scripts/pack.py`에 있다.**

```python
import sys; sys.path.insert(0, "${SKILL_DIR}/scripts")
import pack
pack.repack("원본.hwpx", "결과.hwpx", "work")        # 원본 엔트리·압축방식·타임스탬프 보존
pack.diff_entries("원본.hwpx", "결과.hwpx")          # ③ 검사 ㉔ — 비어야 정상
```

`repack`이 하는 것 — 원본 zip의 엔트리를 순서대로 돌면서 `section0.xml`(과 필요하면 `header.xml`)만
갈아끼우고, `compress_type`·`date_time`·`external_attr`를 그대로 물려준다.

**`container.xml`·`content.hpf`·`manifest.xml`·`version.xml`·`settings.xml`은 절대 손대지 않는다.**
`header.xml`은 paraPr·charPr 파생이 필요할 때만 교체한다(§4-2).

## 1-2. Preview — container.xml이 참조하면 건드리지 말 것 ★

```python
refs = "Preview" in zipfile.ZipFile(p).read("META-INF/container.xml").decode()
```

| `container.xml` | 해도 되는 것 |
|---|---|
| Preview **참조 없음** | `Preview/` 통째로 빼도 된다 |
| Preview **참조 있음** | **`PrvText.txt`는 반드시 남긴다.** 지우면 진입점이 깨져 **안 열린다.**<br>`PrvImage.png`만 빼고 `PrvText.txt`는 새 본문 텍스트로 갱신 |

> **실제 사고** — 「manifest 참조도 지운다」는 옛 규칙의 정규식이 `container.xml`의
> `<ocf:rootfile full-path="Preview/PrvText.txt" .../>`를 지워 파일이 죽었다.
> Preview 참조는 `content.hpf`·`manifest.xml`이 아니라 **`container.xml`에만** 있다. **그 정규식은 쓰지 않는다.**

`pack.repack()`이 이것을 자동으로 한다 — `container.xml`이 Preview를 참조하면
`PrvText.txt`를 새 본문으로 갱신하고, 참조가 없으면 건드리지 않는다. `pack.prvtext(sec)` 로 따로 부를 수도 있다.

---

# 2. ★ linesegarray — 편집했으면 지운다

문단마다 들어 있는 **줄 배치 캐시**다. 텍스트를 바꿔도 옛 좌표가 남아 **글자가 겹치고 잘리고 표가 밀린다.** "열리긴 하는데 완전히 깨졌다"의 정체다.

```python
for la in root.findall(".//hp:linesegarray", NS): la.getparent().remove(la)
```

**전량 제거해도 안전하다** — 한글이 열 때 재계산한다. 한 문단만 고쳐도 주변이 밀리므로 부분 제거보다 전량이 낫다.

---

# 3. ★ 표 — `tr`을 손으로 지우지 않는다 · 표는 머리행으로 고른다

## 3-1. 행은 엔진으로만 넣고 뺀다

`tr`만 떼어 내면 `tbl`의 `sz.height`·셀 높이 합·`rowAddr`가 어긋나 **한글이 파일을 거부한다.** (④ R16, 2026-09-24 개정)

| 작업 | 가부 |
|---|---|
| 병합 없는 표의 행 **추가·삭제** | **된다**: `E.add_row` · `E.del_row` (둘 다 안에서 `E.renumber`). 검사 ㉓으로 확인 |
| 병합 있는 표의 행 추가·삭제 · 열 삭제 · 병합 변경 | **엔진 행 수술로 하지 않는다**. 격자를 다시 짓거나(④ R16) 남는 행을 비워 두고 사용자에게 한글에서 지워 달라고 한다 |

```python
import hwpx as E                      # 엔진 함수만 부른다 (④ R1: 조각 코드 금지)
tbl = E.find_tbl(E.sroot, "비목", "산출내역")   # 머리행 텍스트로 고른다 (§3-2)
new = E.add_row(tbl)                  # 끝행 앞 중간행을 복제해 넣는다. 안에서 strip_fields·renumber
E.put_row(tbl, -2, {0: "값", 1: "값"})
E.del_row(tbl, ri=3)                  # 병합 없는 표만. 안에서 renumber
```

> 복제한 행의 누름틀 표식은 `clone_row`가 걷어낸다(④ R11). 행 수를 바꾼 뒤에는 테두리 역할(㉘)과 세로정렬(㉗)도 다시 본다.

## 3-2. ★ 표는 `colCnt`가 아니라 머리행 텍스트로 고른다

> **실제 사고** — 예산표를 고르려고 `colCnt < 15`로 걸렀더니 **머리표(8×8)가 걸려** 「운영비_기타운영비」가 수신자 칸에 들어갔다. 머리표·시행란도 열이 많다.

```python
def find_tbl(root, *keys):
    """머리행에 keys 가 모두 있는 표를 고른다"""
    for t in root.iter(Q("tbl")):
        head = "".join(txt(x) for x in t.findall("hp:tr", NS)[0].iter(Q("t")))
        if all(k in head for k in keys): return t
    raise SystemExit("표를 못 찾음: %s" % (keys,))

tb = find_tbl(root, "산출내역", "비목")      # 예산표
tb = find_tbl(root, "연번", "성명")          # 명단표
```

**병합이 있으면 행마다 칸 수가 다르다.** 인덱스로 쓰기 전에 먼저 센다.

```python
print([len(tr.findall("hp:tc", NS)) for tr in tb.findall("hp:tr", NS)])   # 예: [4,4,3,3]
```

칸 수가 줄어든 행은 **세로 병합**이 있다는 뜻이다. 그런 표에 행을 늘리면 병합이 깨지므로, **한 칸 안에 줄바꿈으로 나눠 적는다.**

---

# 4. ★ 열 폭과 열 정렬은 복제원 내용에 맞춰진 값이다

## 4-1. 폭 — 총합을 보존하며 재배분

> 실측 — 명단표(연번/성명/소속/직위/성별, 폭 5000·8000·18982·8000·8000)의 8000 칸에 15자쯤 되는 소속명」을 넣어 깨졌다. → 3800·17000·6000·8000·13182.

폭 재배분은 **`E.add_cols(tbl, widths)`** 가 총합 보존까지 맡는다 — 첫행 폭합 = `sz.width` 가 실측 99%고, 검사 ①이 어긋남을 잡는다.

## 4-2. ★ 정렬 — 열 성격대로

| 열 | 정렬 |
|---|---|
| **금액·단가·수량** | **우측** (RIGHT) |
| **산출내역·내용** | **양쪽** (JUSTIFY) |
| 구분·비목·머리행 | 가운데 (CENTER) |

문서에 우측정렬 `paraPr`이 없는 경우가 많다. **그 표의 본문 셀 `paraPr`을 복제해 `align`만 바꿔 파생**한다 — `header.xml` 교체가 필요하다(§1).

**파생은 엔진이 한다** — `E.right_twin(ppr)`(우측 쌍둥이) · `E.derive_parapr(src, align=…)`.

> ★ 여기 있던 인라인 코드는 **지웠다** — `hp:switch` 이중 저장을 다루지 않는 옛 판이라,
> 베끼면 `default` 쪽이 안 맞아 **한글 버전에 따라 수정이 무시되거나 여백이 두 배로 어긋났다.**
> `derive_parapr` 는 `default = case × 2`(실측 61,638/61,638 = 100%)를 알고 있다.

셀에 적용할 때는 그 셀 안 **모든 `hp:p`의 `paraPrIDRef`**를 바꾼다. 셀 높이는 건드리지 않는다 — `linesegarray`를 지웠으면 한글이 다시 잡는다.

---

# 5. 줄바꿈은 요소다

`hp:t` 안에 raw `\n`을 넣으면 안 된다. 줄바꿈은 `<hp:lineBreak/>`, 전각 고정폭 빈칸은 `<hp:fwSpace/>`.

> 엔진의 `settext`는 문자열을 그대로 넣는다. `settext_fw`(그리고 `set_para`)는 전각 공백을 `<hp:fwSpace/>`로, `\n`을 `<hp:lineBreak/>`로 바꾼다(2026-09-24부터). 엔진을 쓰면 아래 코드는 필요 없다. 엔진 없이 손으로 쓸 때만 참고한다.

```python
def settext(t, s):
    for c in list(t): t.remove(c)
    t.text = None; cur = None; buf = ""
    def flush():
        nonlocal buf
        if cur is None: t.text = buf or None
        else: cur.tail = buf or None
        buf = ""
    for ch in s:
        if ch in ("　", "\n"):
            flush(); cur = etree.SubElement(t, Q("fwSpace" if ch == "　" else "lineBreak"))
        else: buf += ch
    flush()
```

---

# 6. ★ 원인은 추측하지 말고 대조로 좁힌다

**한 번에 하나씩 고쳐 사용자에게 열어보게 하는 것은 최악이다.** 실제로 원인을 세 번 잘못 짚어 네 번 헛걸음시켰다.

## 6-1. 먼저 zip 엔트리를 대조한다 — 여기서 대부분 잡힌다

```python
A, B = zipfile.ZipFile(ref), zipfile.ZipFile(out)
print("차이:", {i.filename for i in A.infolist()} ^ {i.filename for i in B.infolist()})
for n in ("META-INF/container.xml","Contents/content.hpf","META-INF/manifest.xml",
          "version.xml","settings.xml"):
    if A.read(n) != B.read(n): print("★ 다름:", n, len(A.read(n)), "→", len(B.read(n)))
```

**본문 외의 파일이 하나라도 다르면 그것이 원인이다.**

## 6-2. 그래도 모르면 이분 탐색

① 레퍼런스 그대로 복사 → ② `section0.xml` 손대지 않고 repack → ③ 편집본.
②가 안 열리면 §1, 열리면 편집(§2·§3·§5)을 의심한다.

## 6-3. 열리는 것이 확인된 문서를 복제원으로 삼는다

세션 안에서 **이미 열린다고 확인된 산출물**이 가장 안전한 복제원이다. Preview 유무·표 구조·pack 방식이 모두 검증된 상태다.

---

# 7. 편집 후 자가 검사

```bash
python3 "${SKILL_DIR}/scripts/cli.py" check "<과업>"   # ㉒(lineseg)·⑭(누름틀)·①(표)·㉔(엔트리)·⑩(정렬) 전부. raw 개행은 등록 검사가 없다(§5)
python3 "${SKILL_DIR}/scripts/cli.py" gate  "<과업>"
```

조각 assert 를 다시 짜지 않는다 — 여기 있던 검사들은 전부 `check.py` 에 번호로 들어가 있고 게이트가 판정한다.

**렌더** — 기기가 연결돼 있으면 AI가 한글을 띄워 먼저 본다. 아니면 사용자만 확인할 수 있다. 문단·표를 손댔으면 **「먼저 열리는지 봐 달라」**고 반드시 말하고, 최종 판단은 사람이 한다 (③ §0-2).

---

# 핵심 한 줄

원본 zip은 **본문 말고 아무것도 바꾸지 않는다.** 레이아웃 캐시는 **지워서 한글에게 다시 계산시키고**, 표는 **머리행으로 골라 행은 엔진으로만 넣고 뺀다.**

