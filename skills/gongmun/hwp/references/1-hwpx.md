# ① 1권 — HWPX 구조 사전

**한글 프로그램 없이** HWPX 를 읽고·고치고·처음부터 짓기 위한 사전이다. 코워크·클라우드에서도 쓴다.
모든 XML 은 한글 2024(13.0.0.711)가 **실제로 저장한 원문**에서 왔고 기억으로 쓴 것이 없다.
항목 끝의 `[실험 NN]` 은 `lab/experiments.ps1` 의 실험이다 — 한글이 있는 곳에서 다시 돌려 확인할 수 있다.
함정만 빨리 보려면 `0-pitfalls.md` 의 A 표.

## 목차

- §1 패키지 — zip 안에 무엇이 있나
- §2 단위
- §3 header.xml — 정의(글꼴·글자·문단·테두리·스타일)
- §4 section0.xml — 본문
- §5 글자 모양 `hh:charPr`
- §6 문단 모양 `hh:paraPr`
- §7 쪽 — 용지·여백·나누기·머리말·쪽 번호·각주
- §8 표 `hp:tbl`
- §9 특수 글자 — 빈칸·줄바꿈·탭
- §10 누름틀 `hp:fieldBegin`
- §11 그림 `hp:pic`
- §12 문단 번호·글머리표·스타일
- §13 번역표 — COM 숫자 ↔ XML 값
- §14 처음부터 짓기 — 레퍼런스 없이
- §15 판 호환 — 한글 2020 ~ 2024 이상

---

## §1 패키지

빈 문서(`assets/blank.hwpx`)의 엔트리 — **순서 그대로 쓴다.**

| 순서 | 엔트리 | 압축 | 무엇 |
|---|---|---|---|
| 1 | `mimetype` | **STORED** | `application/hwp+zip` — 반드시 첫 엔트리·무압축 |
| 2 | `version.xml` | STORED | 판 정보 |
| 3 | `Contents/header.xml` | DEFLATED | 정의 전부 (§3) |
| 4 | `Contents/section0.xml` | DEFLATED | 본문 (§4). 구역이 여럿이면 section1.xml … |
| 5 | `Preview/PrvText.txt` | DEFLATED | 탐색기 미리보기 글자 — 본문을 바꾸면 같이 갱신(공문 세트 검사 ⑮) |
| 6 | `settings.xml` | DEFLATED | 커서 위치 등 |
| 7 | `Preview/PrvImage.png` | STORED | 미리보기 그림 |
| 8~11 | `META-INF/container.rdf` · `Contents/content.hpf` · `META-INF/container.xml` · `META-INF/manifest.xml` | DEFLATED | 목록. **그림을 넣으면 content.hpf 에 항목이 는다**(§11) |

재포장 규칙(공문 세트 ref-engine 실측과 같다): 엔트리 목록·순서를 원본 그대로, `mimetype` 만 STORED.

## §2 단위

| | 값 | 근거 |
|---|---|---|
| **HWPUNIT** | 1인치 = 7200 · 1mm = 283.465 · 1pt = 100 | 렌더: 7200 → 96px @96dpi [A1 렌더] · 한컴 ParameterSetTable |
| 글자 크기 `charPr@height` | 1pt = 100 (10pt = 1000) | [실험 04] |
| A4 | width 59528 · height 84186 | 빈 문서 |
| 그림 픽셀 | 96dpi 기준 — 120px → 9000 | [실험 62] |
| 테두리 굵기 | 문자열 `"0.12 mm"` (숫자+공백+mm) | [실험 55] |
| 색 | `#RRGGBB` (COM 은 BGR 정수 — 함정 A4) | [실험 06] |
| 문단 여백 | `hp:case` = HWPUNIT(1인치 7200) · `hp:default`·switch 없는 직속 margin = **1인치 14400**(×2) (함정 A1 · §15) | [실험 23 · 판 교차 렌더] |

## §3 header.xml

`hh:head > hh:refList` 아래에 정의 목록이 있고, 본문은 **id 로 가리킨다.**

| 목록 (`itemCnt`) | 정의 | 본문에서 가리키는 속성 |
|---|---|---|
| `hh:fontfaces` (7: 언어별) | `hh:fontface lang=… > hh:font id face type` | charPr 의 `hh:fontRef hangul=… latin=…` |
| `hh:borderFills` | `hh:borderFill id` | `borderFillIDRef` (셀·표·charPr·paraPr border·쪽 테두리) |
| `hh:charProperties` | `hh:charPr id` | `hp:run charPrIDRef` |
| `hh:tabProperties` | `hh:tabPr id` | paraPr `tabPrIDRef` |
| `hh:numberings` · `hh:bullets` | 문단 번호·글머리표 | paraPr `hh:heading idRef` |
| `hh:paraProperties` | `hh:paraPr id` | `hp:p paraPrIDRef` |
| `hh:styles` | `hh:style id` | `hp:p styleIDRef` |

**정의를 더하는 규칙** — 한글이 하는 그대로: 새 id = 그 목록의 마지막 id+1, 목록의 `itemCnt` 를 1 올린다 [실험 01: charProperties itemCnt 7→8, 새 id 7].
한글은 이미 있는 정의를 **고치지 않고 복사해 새로 만든다**(진하게 → charPr 0 을 복사해 bold 만 더한 7번).

### 빈 문서의 기본 정의 (`assets/blank.hwpx`)

| | 내용 |
|---|---|
| 글꼴 | 언어 7종 모두 `0 함초롬돋움` · `1 함초롬바탕` |
| borderFill | `1`·`2` 둘 다 **선 없음**(2 는 채우기 있음). **표용 실선 정의는 없다** — 표를 넣으면 한글이 `3`(실선 0.12mm)을 만든다 |
| charPr | `0` 10pt 함초롬바탕(바탕글) · `1` 10pt 돋움 · `2`·`3`·`4` 9pt · `5` 16pt `#2E74B5`(차례 제목) · `6` 11pt |
| paraPr | 0~19 (스타일마다 하나씩) |
| 스타일 | `0 바탕글` `1 본문` `2~11 개요 1~10` `12 쪽 번호(글자)` `13 줄 번호(글자)` `14 머리말` `15 각주` `16 미주` `17 메모` `18 차례 제목` `19~21 차례 1~3` `22 캡션` — **2020 빈 문서에는 「줄 번호」가 없어 13번부터 하나씩 당겨진다**(§15-6). 번호가 아니라 이름으로 찾는다 |

## §4 section0.xml

```xml
<hs:sec …네임스페이스 15개…>
  <hp:p id="3121190098" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
    <hp:run charPrIDRef="0">
      <hp:secPr …>…용지·여백·각주 설정…</hp:secPr>        ← 구역 설정은 첫 문단 첫 run 에 산다
      <hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/></hp:ctrl>
    </hp:run>
    <hp:run charPrIDRef="0"><hp:t>가나다 ABC 123</hp:t></hp:run>
  </hp:p>
  <hp:p id="0" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
    <hp:run charPrIDRef="0"><hp:t>둘째 문단</hp:t></hp:run>
  </hp:p>
</hs:sec>
```

- 문단 `hp:p` > 글자 묶음 `hp:run`(글자 모양 하나) > 글자 `hp:t`. 글자 모양이 바뀌는 자리마다 run 이 갈린다.
- 표·그림·머리말·누름틀 같은 개체는 run 안의 `hp:ctrl` 또는 직접 자식(`hp:tbl`·`hp:pic`)이다.
- 첫 문단을 지우면 구역 설정이 사라진다. 본문을 바꿀 때 첫 run 의 secPr·colPr 은 건드리지 않는다.
- 새 문단 id 는 0 이어도 된다 [실험 33].

## §5 글자 모양 `hh:charPr`

원형(빈 문서 charPr 0) — **자식 순서가 정해져 있다**(함정 A12):

```xml
<hh:charPr id="0" height="1000" textColor="#000000" shadeColor="none" useFontSpace="0" useKerning="0" symMark="NONE" borderFillIDRef="2">
  <hh:fontRef hangul="1" latin="1" hanja="1" japanese="1" other="1" symbol="1" user="1"/>
  <hh:ratio hangul="100" latin="100" hanja="100" japanese="100" other="100" symbol="100" user="100"/>
  <hh:spacing hangul="0" latin="0" hanja="0" japanese="0" other="0" symbol="0" user="0"/>
  <hh:relSz hangul="100" latin="100" hanja="100" japanese="100" other="100" symbol="100" user="100"/>
  <hh:offset hangul="0" latin="0" hanja="0" japanese="0" other="0" symbol="0" user="0"/>
  <!-- 여기에 <hh:bold/> <hh:italic/> -->
  <hh:underline type="NONE" shape="SOLID" color="#000000"/>
  <hh:strikeout shape="NONE" color="#000000"/>
  <hh:outline type="NONE"/>
  <hh:shadow type="NONE" color="#C0C0C0" offsetX="10" offsetY="10"/>
  <!-- 여기에 <hh:supscript/> (위 첨자) -->
</hh:charPr>
```

| 한글에서 | XML 에서 바뀌는 것 | 근거 |
|---|---|---|
| 진하게 | `<hh:bold/>` 추가 (offset 뒤) | [실험 01] |
| 기울임 | `<hh:italic/>` 추가 (offset 뒤) | [실험 02] |
| 밑줄 | `underline@type` NONE→**BOTTOM** (모양은 `@shape`) | [실험 03] |
| 취소선 | `strikeout@shape` NONE→**SOLID** (취소선은 type 이 아니라 shape) | [실험 09] |
| 크기 12pt | `@height` 1000→1200 | [실험 04] |
| 글꼴 | 해당 언어 `hh:fontface` 에 `hh:font` 추가(id·face·type="TTF"·typeInfo) + `fontRef@hangul` 이 그 id | [실험 05] |
| 글자 색 | `@textColor` | [실험 06] |
| 장평 90% | `ratio@hangul` 100→90 | [실험 07] |
| 자간 −5% | `spacing@hangul` 0→−5 | [실험 08] |
| 위 첨자 | `<hh:supscript/>` 추가 (**shadow 뒤 맨 끝**) | [실험 10] |

언어별 속성(hangul·latin·…)은 한글 「글자 모양」의 언어 탭에 대응한다. COM 으로 `RatioHangul` 만 주면 hangul 만 바뀐다.

## §6 문단 모양 `hh:paraPr`

원형(왼쪽 여백 10pt 를 준 paraPr — [실험 23]):

```xml
<hh:paraPr id="20" tabPrIDRef="0" condense="0" fontLineHeight="0" snapToGrid="1" suppressLineNumbers="0" checked="0" textDir="LTR">
  <hh:align horizontal="JUSTIFY" vertical="BASELINE"/>
  <hh:heading type="NONE" idRef="0" level="0"/>
  <hh:breakSetting breakLatinWord="KEEP_WORD" breakNonLatinWord="KEEP_WORD" widowOrphan="0" keepWithNext="0" keepLines="0" pageBreakBefore="0" lineWrap="BREAK"/>
  <hh:autoSpacing eAsianEng="0" eAsianNum="0"/>
  <hp:switch>
    <hp:case hp:required-namespace="http://www.hancom.co.kr/hwpml/2016/HwpUnitChar">
      <hh:margin>
        <hc:intent value="0" unit="HWPUNIT"/>
        <hc:left value="1000" unit="HWPUNIT"/>      ← 형식 1.4·1.5 판(2020 후기·2022·2024)이 읽는 값 = 실제 HWPUNIT (10pt)
        <hc:right value="0" unit="HWPUNIT"/>
        <hc:prev value="0" unit="HWPUNIT"/>
        <hc:next value="0" unit="HWPUNIT"/>
      </hh:margin>
      <hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/>
    </hp:case>
    <hp:default>
      <hh:margin>
        <hc:intent value="0" unit="HWPUNIT"/>
        <hc:left value="2000" unit="HWPUNIT"/>      ← case × 2 — 형식 1.2 판(2020·2018 초기 빌드)은 이쪽을 읽는다 (§15)
        <hc:right value="0" unit="HWPUNIT"/>
        <hc:prev value="0" unit="HWPUNIT"/>
        <hc:next value="0" unit="HWPUNIT"/>
      </hh:margin>
      <hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/>
    </hp:default>
  </hp:switch>
  <hh:border borderFillIDRef="2" offsetLeft="0" offsetRight="0" offsetTop="0" offsetBottom="0" connect="0" ignoreMargin="0"/>
</hh:paraPr>
```

| 한글에서 | XML 에서 바뀌는 것 | 근거 |
|---|---|---|
| 가운데 정렬 | `align@horizontal` JUSTIFY→CENTER | [실험 20] |
| 줄 간격 130% | case·default **둘 다** `lineSpacing@value` 130 | [실험 21] |
| 내어쓰기 10pt | `intent` case −1000 · default −2000 (음수 = 내어쓰기). **첫 줄은 `left` 자리, 둘째 줄부터 `left + |intent|`** — 왼쪽 20pt·내어쓰기 10pt 가 첫 줄 20pt(141px)·둘째 줄 30pt(154px)로 그려졌다(두 판 같음) | [실험 22 · 2차 시험 렌더] |
| 왼쪽 여백 10pt | `left` case 1000 · default 2000 | [실험 23] |
| 문단 위 5pt·아래 2.5pt | `prev` case 500/default 1000 · `next` case 250/default 500 | [실험 24] |
| 줄 나눔 한글 「어절」 | `breakSetting@breakNonLatinWord` = **BREAK_WORD** (함정 A2) | [실험 25 · 42 렌더] |
| 최소 공백 (화면 25%) | `@condense` 0→75 — COM `Condense=75` 가 XML 75 가 되는 것은 실측, 「화면 25% = condense 75」 대응은 공문 세트 ⓪ §0-5(사용자 확정) | [실험 25] |
| 문단 번호 / 글머리표 | `heading@type` NUMBER·BULLET, `@idRef` = numbering·bullet id (§12) | [실험 65·66] |

**변형 — `heading` 이 switch 안에 있는 정의.** 빈 문서의 paraPr 16·17·18(개요 8~10)은 자식이
`align · switch(heading) · breakSetting · autoSpacing · switch(margin·lineSpacing) · border` 다 — switch 가 둘이고
`heading` 이 첫 switch 안에 있다. paraPr 을 읽을 때 `heading` 을 직속 자식에서만 찾으면 놓친다(시험 에이전트가 찾았다).

## §7 쪽

**용지·여백** — 첫 문단 secPr 안 [빈 문서 · 실험 30·31]:

```xml
<hp:pagePr landscape="WIDELY" width="59528" height="84186" gutterType="LEFT_ONLY">
  <hp:margin header="4252" footer="4252" gutter="0" left="8504" right="8504" top="5668" bottom="4252"/>
</hp:pagePr>
```

- 기본 여백: 좌우 30mm(8504) · 위 20mm(5668) · 아래 15mm(4252) · 머리말·꼬리말 15mm.
- 가로 용지는 `landscape="NARROWLY"` — width·height 는 그대로(함정 A3).
- 본문 폭 = width − left − right = 42520 (A4 기본).

**쪽 나누기** — 다음 문단의 `hp:p@pageBreak="1"` [실험 32]. 문단 나누기는 새 `hp:p` 하나 [실험 33].

**머리말** — 본문 run 안의 컨트롤 [실험 63]:

```xml
<hp:ctrl>
  <hp:header id="1" applyPageType="BOTH">
    <hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="TOP" linkListIDRef="0" linkListNextIDRef="0" textWidth="42520" textHeight="4252" hasTextRef="0" hasNumRef="0">
      <hp:p id="0" paraPrIDRef="9" styleIDRef="14" pageBreak="0" columnBreak="0" merged="0">
        <hp:run charPrIDRef="2"><hp:t>머리말 글</hp:t></hp:run>
      </hp:p>
    </hp:subList>
  </hp:header>
</hp:ctrl>
```

(스타일 14 = 머리말, paraPr 9 · charPr 2 는 그 스타일의 정의. 꼬리말은 `hp:footer`.)

**쪽 번호** — `<hp:ctrl><hp:pageNum pos="BOTTOM_CENTER" formatType="DIGIT" sideChar="-"/></hp:ctrl>` [실험 64]. 위치·형식 값은 §13.

**각주** — [실험 68]:

```xml
<hp:ctrl>
  <hp:footNote number="1" suffixChar="41" instId="1217568778">
    <hp:subList …>
      <hp:p id="0" paraPrIDRef="10" styleIDRef="15" …>
        <hp:run charPrIDRef="3">
          <hp:ctrl><hp:autoNum num="1" numType="FOOTNOTE"><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/></hp:autoNum></hp:ctrl>
          <hp:t> 각주 글</hp:t>
        </hp:run>
      </hp:p>
    </hp:subList>
  </hp:footNote>
</hp:ctrl>
```

## §8 표 `hp:tbl`

표는 **문단 하나의 run 안**에 들어간다. run 자식은 `[hp:tbl, hp:t]` — 표 뒤에 빈 `<hp:t/>` [실험 51].
3×3 표의 원형 [실험 50·51]:

```xml
<hp:p id="0" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
 <hp:run charPrIDRef="0">
  <hp:tbl id="1217566994" zOrder="0" numberingType="TABLE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" pageBreak="CELL" repeatHeader="1" rowCnt="3" colCnt="3" cellSpacing="0" borderFillIDRef="3" noAdjust="0">
    <hp:sz width="41952" widthRelTo="ABSOLUTE" height="0" heightRelTo="ABSOLUTE" protect="0"/>
    <hp:pos treatAsChar="0" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>
    <hp:outMargin left="283" right="283" top="283" bottom="283"/>
    <hp:inMargin left="510" right="510" top="141" bottom="141"/>
    <hp:tr>
      <hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="3">
        <hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" textHeight="0" hasTextRef="0" hasNumRef="0">
          <hp:p id="0" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
            <hp:run charPrIDRef="0"><hp:t>셀 글자</hp:t></hp:run>
          </hp:p>
        </hp:subList>
        <hp:cellAddr colAddr="0" rowAddr="0"/>
        <hp:cellSpan colSpan="1" rowSpan="1"/>
        <hp:cellSz width="13984" height="282"/>
        <hp:cellMargin left="510" right="510" top="141" bottom="141"/>
      </hp:tc>
      … 같은 모양의 hp:tc 가 열 수만큼 …
    </hp:tr>
    … hp:tr 이 행 수만큼 …
  </hp:tbl>
  <hp:t/>
 </hp:run>
</hp:p>
```

표가 쓰는 실선 테두리 정의(한글이 표를 만들 때 header 에 더한 것 [실험 50]):

```xml
<hh:borderFill id="3" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0">
  <hh:slash type="NONE" Crooked="0" isCounter="0"/>
  <hh:backSlash type="NONE" Crooked="0" isCounter="0"/>
  <hh:leftBorder type="SOLID" width="0.12 mm" color="#000000"/>
  <hh:rightBorder type="SOLID" width="0.12 mm" color="#000000"/>
  <hh:topBorder type="SOLID" width="0.12 mm" color="#000000"/>
  <hh:bottomBorder type="SOLID" width="0.12 mm" color="#000000"/>
  <hh:diagonal type="SOLID" width="0.1 mm" color="#000000"/>
</hh:borderFill>
```

| 한글에서 | XML 에서 | 근거 |
|---|---|---|
| 표 만들기 기본 | `treatAsChar="0"` · `pageBreak="CELL"`(쪽 넘으면 셀 단위로 나눔) · `repeatHeader="1"` · 셀 세로 정렬 CENTER · 셀 높이 282(최소) | [실험 50] |
| 표 폭 | 본문 폭 − 바깥 여백×2 를 열 수로 **내림**, 표 폭 = 셀 합 (함정 A13) | [실험 50·51] |
| 셀 합치기 (0,0)+(0,1) | (0,0) `colSpan=2` · 폭 27968, **(0,1) 의 hp:tc 가 사라짐** | [실험 52] |
| 세로로 합치기 (0,0)+(1,0) | (0,0) `rowSpan=2` · 높이 564(=282×2), **(1,0) 의 hp:tc 가 사라짐** — 그 행은 tc 가 하나 적다 | [실험 52b] |
| 셀 나누기 (0,0)→2칸 | `colCnt` 3→4, (0,0)·(0,1) 각 6992, 다른 행 (r,0) 은 `colSpan=2`, 오른쪽 주소 +1 | [실험 53] |
| 셀 하나 폭 +1mm | 격자 열 추가 — (0,0) colSpan 2·폭 14267, (0,2) 13701, 다른 행은 colSpan 2 | [실험 58] |
| 아래 행 추가 | `rowCnt` +1, 같은 폭의 셀 한 줄 | [실험 57] |
| 셀 배경색 | 새 borderFill(기존 복사) 끝에 `<hc:fillBrush><hc:winBrush faceColor="#FFEECC" hatchColor="#000000" alpha="0"/></hc:fillBrush>` + 그 셀 `borderFillIDRef` | [실험 54] |
| 셀 아래 테두리 점선 0.25mm | 그 셀용 새 정의(bottomBorder DOT) **와 아래 셀용 새 정의(topBorder DOT)** 둘 (함정 A8) | [실험 55] |
| 글자처럼 취급 | `hp:pos@treatAsChar` 0→1 | [실험 59] |

**제목 행 반복** — 첫 행 셀들에 `hp:tc@header="1"` 을 주고 표 `repeatHeader="1"` 이면 표가 쪽을 넘을 때 **다음 쪽 맨 위에 그 행이 다시 그려진다.**
`header="0"` 이면 안 나온다 — 64행 표를 두 판으로 만들어 2쪽을 렌더해 확인 [검증 긴 표].

**높이는 비워 둬도 된다** — 표 `hp:sz height="0"`·셀 `cellSz height="282"` 로 써도 한글이 글자에 맞춰 그리고,
다시 저장할 때 표 높이만 계산해 넣는다(0 → 5128). 셀 높이 282 는 **최소값**으로 남는다 [검증 재저장].

## §9 특수 글자

`hp:t` 안에 글자와 **요소가 섞여** 들어간다(혼합 내용) [실험 11~15]:

| 한글에서 (COM 액션) | XML |
|---|---|
| 고정폭 빈칸 (`InsertFixedWidthSpace`) | `a<hp:fwSpace/>b` |
| 묶음 빈칸 (`InsertNonBreakingSpace`) | `a<hp:nbSpace/>b` |
| 줄 바꾸기 — 문단은 그대로 (`BreakLine`) | `a<hp:lineBreak/>b` |
| 탭 (`InsertTab`) | `a<hp:tab width="3432" leader="0" type="1"/>b` — width 는 한글이 계산한다. 손으로 아무 값(예: 1000)을 써도 한글이 저장할 때 다시 잰다(1000→1084, 2차 시험) |
| 전각 공백 **문자** U+3000 | 문자 그대로 `2026.　7.　24.` — fwSpace 와 다르다(함정 A9) |

읽을 때 `t.text` 만 보면 첫 자식 앞에서 잘린다 — 자식의 `tail` 까지 이어 붙인다(공문 세트 `E.txt()` 가 이 일을 한다).

## §10 누름틀 `hp:fieldBegin`

한글 「누름틀 넣기」(안내문 `여기에 수신자`, 이름 `수신자`, 도움말 `수신 기관명`) [실험 60]:

```xml
<hp:run charPrIDRef="0">
  <hp:ctrl>
    <hp:fieldBegin id="1217568415" type="CLICK_HERE" name="수신자" editable="1" dirty="0" zorder="-1" fieldid="627272811" metaTag="">
      <hp:parameters cnt="4" name="">
        <hp:integerParam name="Prop">9</hp:integerParam>
        <hp:stringParam name="Command" xml:space="preserve">Clickhere:set:55:Direction:wstring:7:여기에 수신자 HelpState:wstring:6:수신 기관명  </hp:stringParam>
        <hp:stringParam name="Direction">여기에 수신자</hp:stringParam>
        <hp:stringParam name="HelpState">수신 기관명</hp:stringParam>
      </hp:parameters>
    </hp:fieldBegin>
  </hp:ctrl>
</hp:run>
<hp:run charPrIDRef="7"><hp:t>여기에 수신자</hp:t></hp:run>          ← 안내문: 한글이 빨간 기울임 charPr 를 새로 만든다
<hp:run charPrIDRef="0"><hp:ctrl><hp:fieldEnd beginIDRef="1217568415" fieldid="627272811"/></hp:ctrl></hp:run>
```

- 짝: `fieldEnd@beginIDRef` = `fieldBegin@id`, `fieldid` 같음. 짝이 깨지면 한글이 파일을 못 연다(공문 세트 R11).
- **`Command` 문자열 규칙** (한글 2020·2024 원본이 같다):
  `Clickhere:set:{N}:Direction:wstring:{안내문 글자 수}:{안내문} HelpState:wstring:{도움말 글자 수}:{도움말}␠␠` — **끝은 공백 두 칸**,
  `N` = `set:N:` 뒤 문자열 전체 길이 − 1 (예: 뒤 문자열 56자 → 55). 별도 `Direction`·`HelpState` stringParam 도 함께 두고 `cnt="4"`.
  공백 한 칸·N=전체 길이로 쓴 파일도 2020·2024 가 열고 안내문을 그렸지만, 2024 가 다시 저장하며 별도 stringParam 둘을 지웠다(2차 시험) — 원형대로 쓴다.
- 안내문 run 의 글자 모양은 한글이 만든 대로 **빨간색(`#FF0000`) 기울임** — 2차 시험에서 그대로 그려졌다.
- **채우면**(PutFieldText) 안내문 run 이 사라지고 값이 fieldBegin 과 같은 run 의 `hp:t` 로 들어가며 `dirty="1"` [실험 61].

## §11 그림 `hp:pic`

120×60px PNG 를 넣었을 때 [실험 62] — 세 군데가 같이 바뀐다:

1. 파트 `BinData/image1.png` 추가
2. `Contents/content.hpf` 목록에 `<opf:item id="image1" href="BinData/image1.png" media-type="image/png" isEmbeded="1" hashkey="…"/>` (속성 이름 `isEmbeded` 오타 그대로)
3. 본문 run 안:

```xml
<hp:pic id="1217568505" zOrder="0" numberingType="PICTURE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" href="" groupLevel="0" instid="143826682" reverse="0">
  <hp:offset x="0" y="0"/>
  <hp:orgSz width="9000" height="4500"/>
  <hp:curSz width="0" height="0"/>
  <hp:flip horizontal="0" vertical="0"/>
  <hp:rotationInfo angle="0" centerX="4500" centerY="2250" rotateimage="1"/>
  <hp:renderingInfo>
    <hc:transMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>
    <hc:scaMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>
    <hc:rotMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>
  </hp:renderingInfo>
  <hc:img binaryItemIDRef="image1" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/>
  <hp:imgRect><hc:pt0 x="0" y="0"/><hc:pt1 x="9000" y="0"/><hc:pt2 x="9000" y="4500"/><hc:pt3 x="0" y="4500"/></hp:imgRect>
  <hp:imgClip left="0" right="9000" top="0" bottom="4500"/>
  <hp:inMargin left="0" right="0" top="0" bottom="0"/>
  <hp:imgDim dimwidth="9000" dimheight="4500"/>
  <hp:effects/>
  <hp:sz width="9000" widthRelTo="ABSOLUTE" height="4500" heightRelTo="ABSOLUTE" protect="0"/>
  <hp:pos treatAsChar="1" … vertRelTo="PARA" horzRelTo="COLUMN" …/>
  <hp:outMargin left="0" right="0" top="0" bottom="0"/>
  <hp:shapeComment>그림입니다. …</hp:shapeComment>
</hp:pic>
```

- 크기 = 픽셀 ÷ 96 × 7200. 그림 기본은 **글자처럼 취급**(treatAsChar 1).
- 그림을 지울 때는 본문·BinData·content.hpf 세 군데를 함께(공문 세트 `E.drop_pics`).
- **`hashkey` 는 빼고 쓴다.** 형식 1.5(2022·2024)가 새로 넣은 선택 속성이다 — 사용자 문서의 그림 5,234개 중
  5,161개(98.6%)에 없고, 있는 73개는 전부 2024 저장본이다. 2020 은 아예 쓰지 않는다. 그림 바이트의 MD5·SHA1·SHA256 이
  아니어서 손으로 맞출 수도 없다. 없어도 2020·2024 모두 그림을 그린다(그림 3개 든 공문 사본 · 판 교차 렌더 H).

## §12 문단 번호·글머리표·스타일

| 한글에서 | XML | 근거 |
|---|---|---|
| 문단 번호 | paraPr `heading type="NUMBER" idRef="2"` (header `hh:numberings` 의 id) | [실험 65] |
| 글머리표 | paraPr `heading type="BULLET" idRef="1"` (`hh:bullets` 의 id) | [실험 66] |
| 스타일 「개요 1」 적용 | 문단 `styleIDRef` 0→2, `paraPrIDRef` → 그 스타일의 paraPr(2: `heading type="OUTLINE"` · 왼쪽 여백 case 1000 · condense 20 · tabPr 1) | [실험 67] |

스타일 적용은 「스타일이 가리키는 paraPr·charPr 로 문단을 바꾸는 것」이다. 스타일 id 표는 §3.

**★ 개요 스타일은 번호를 스스로 붙인다.** 「개요 1」(heading OUTLINE)을 적용한 문단에 글자로 「1. 개요」를 쓰면
**「1. 1. 개요」**로 그려진다(2020·2024 렌더 · 2차 시험). 개요 스타일을 쓰면 글자에 번호를 넣지 않는다. 공문처럼 번호
(1. 가. 1))를 글자로 직접 쓰는 문서는 개요 스타일을 쓰지 않는다 — 기결재본도 번호를 텍스트로 쓴다(공문 세트 `hang()` 설명).

**글머리표 정의** — 빈 문서에는 `hh:bullets` 가 **없다.** 글머리표를 쓰려면 header 의 `numberings` 바로 뒤(→ `paraProperties` 앞)에
넣는다. 한글이 만든 원형(2020·2024 같음 · [실험 66]):

```xml
<hh:bullets itemCnt="1">
  <hh:bullet id="1" char="&#xF06C;" useImage="0">
    <hh:paraHead level="0" align="LEFT" useInstWidth="0" autoIndent="1" widthAdjust="0" textOffsetType="PERCENT" textOffset="50" numFormat="DIGIT" charPrIDRef="4294967295" checkable="0"/>
  </hh:bullet>
</hh:bullets>
```

`char` 는 한글 기본 글머리 문자 U+F06C(사용자 정의 영역 — 한글 기호 글꼴에서 ●). 일반 문자 「●」(U+25CF)로 써도 두 판 모두 그렸다(2차 시험).
문단에서는 paraPr `heading type="BULLET" idRef="1"`.

## §13 번역표 — COM 숫자 ↔ XML 값

전체는 `catalog/enums.tsv`(값을 하나씩 넣어 본 결과 [훑기] — 2020·2024 판별 열). **두 판의 번역은 같다** —
다른 것은 2020 이 기본값(NONE 등)일 때 요소를 아예 생략한다는 것뿐이다(함정 A21). 자주 쓰는 것:

| 항목 | COM 값 → XML 값 |
|---|---|
| 정렬 `AlignType` → `align@horizontal` | 0 JUSTIFY(양쪽) · 1 LEFT · 2 RIGHT · 3 CENTER · 4 DISTRIBUTE(배분) · 5 DISTRIBUTE_SPACE(나눔) |
| 줄 간격 종류 `LineSpacingType` | 0 PERCENT · 1 FIXED · 2 BETWEEN_LINES · 3 AT_LEAST |
| 한글 줄 나눔 `BreakNonLatinWord` | 0 BREAK_WORD(**어절**) · 1 KEEP_WORD(**글자**) |
| 영어 줄 나눔 `BreakLatinWord` | 0 KEEP_WORD · 1 HYPHENATION · 2 BREAK_WORD |
| 머리 `HeadingType` | 0 NONE · 1 OUTLINE · 2 NUMBER · 3 BULLET |
| 밑줄 위치 `UnderlineType` | 0 NONE · 1 BOTTOM · 2 CENTER · 3 TOP |
| 외곽선 `OutLineType` (내부 이름 `OutlineType` — 함정 B12) → `outline@type` | 0 NONE · 1 SOLID · 2 DOT · 3 THICK · 4 DASH · 5 DASH_DOT · 6 DASH_DOT_DOT (두 판 같음) |
| 선 모양 `UnderlineShape` | 0 SOLID · 1 DOT · 2 DASH · 3 DASH_DOT · 4 DASH_DOT_DOT · 5 LONG_DASH · 6 CIRCLE · 7 DOUBLE_SLIM · 8 SLIM_THICK · 9 THICK_SLIM · 10 SLIM_THICK_SLIM · 11 WAVE · 12 DOUBLEWAVE · 13 THICK3D |
| 테두리 종류 `BorderType*` | 0 NONE · 1 SOLID · 2 DOT · 3 DASH · 4 DASH_DOT · 5 DASH_DOT_DOT · 6 LONG_DASH · 7 CIRCLE · 8 DOUBLE_SLIM · 9 SLIM_THICK · 10 THICK_SLIM · 11 SLIM_THICK_SLIM · 12 WAVE · 13 DOUBLEWAVE · 14 THICK3D · 15 THICKREV3D · 16 3D · 17 REV3D |
| 테두리 굵기 `BorderWidth*` | 0 0.1 · 1 0.12 · 2 0.15 · 3 0.2 · 4 0.25 · 5 0.3 · 6 0.4 · 7 0.5 · 8 0.6 · 9 0.7 · 10 1.0 · 11 1.5 · 12 2.0 · 13 3.0 · 14 4.0 · 15 5.0 (mm) |
| 쪽 번호 위치 `DrawPos` | 0 NONE · 1 TOP_LEFT · 2 TOP_CENTER · 3 TOP_RIGHT · 4 BOTTOM_LEFT · 5 BOTTOM_CENTER · 6 BOTTOM_RIGHT · 7 OUTSIDE_TOP · 8 OUTSIDE_BOTTOM · 9 INSIDE_TOP · 10 INSIDE_BOTTOM |
| 쪽 번호 형식 `NumberFormat` | 0 DIGIT · 1 CIRCLED_DIGIT · 2 ROMAN_CAPITAL · 3 ROMAN_SMALL · 4 LATIN_CAPITAL · 5 LATIN_SMALL · 8 HANGUL_SYLLABLE(가나다) · 10 HANGUL_JAMO(ㄱㄴㄷ) · 13 IDEOGRAPH(一二三) … |

## §14 처음부터 짓기 — 레퍼런스 없이

기결재본이 없어도 이 순서면 한글이 여는 HWPX 가 나온다. 출발점은 **한글이 만든 빈 문서** `assets/blank.hwpx` 다
(빈 zip 을 손으로 만들지 않는다 — version·settings·content.hpf·META-INF 를 다 맞춰야 한다).

**한글이 있는 윈도우 로컬이면 이 절 대신 2권 §3 으로 한글에게 짓게 하는 것이 더 안전하다.** 이 절은 한글이 없는 곳(코워크 등)의 길이다.

1. **풀기** — `assets/blank.hwpx` 를 사본으로 풀어 header.xml·section0.xml 을 **lxml** 로 연다(함정 A18).
2. **정의 더하기**(header.xml) — 필요한 글자 모양·문단 모양·테두리를 §5·§6·§8 원형을 복사해 만든다.
   새 id = 마지막 id+1, 목록 `itemCnt` +1. 문단 여백은 case·default 두 벌을 같이 쓴다(case=HWPUNIT, default=×2).
   공문이면 모든 paraPr 에 `breakNonLatinWord="BREAK_WORD"` · `condense="75"`(공문 세트 ⓪ §0-5).
   표를 쓰면 실선 테두리 정의(§8, 빈 문서에는 없다)를 더한다. 글머리표를 쓰면 `hh:bullets`(§12, 빈 문서에는 없다)를 더한다.
   글꼴을 바꾸면 7개 언어 `fontface` 에 font 를 더한다. 스타일은 번호가 아니라 이름으로 찾는다(§15-3).
3. **본문 쓰기**(section0.xml) — **첫 문단의 첫 run(secPr·colPr)은 그대로 둔다.** 그 뒤에 run·문단·표를 §4·§8 모양으로 붙인다.
   용지·여백을 바꾸려면 secPr 의 pagePr·margin 값만 고친다(§7).
4. **미리보기 갱신** — `Preview/PrvText.txt`(UTF-8) 에 본문을 한글과 같은 모양으로 쓴다 [검증 재저장]:
   문단마다 `\r\n`, 빈 문단은 빈 줄, 표는 **행마다 한 줄에 `<셀><셀><셀>`**, 고정폭 빈칸은 보통 공백.
   병합으로 첫 칸이 빠진 행은 **윗행 줄에 이어 붙는다**(`<교육><기초 4회><온라인><실전 2회><오프라인>`).
   `PrvImage.png` 는 한글 없이는 못 그린다 — 빈 문서 그림을 둔다(한글이 다음 저장 때 새로 그린다).
5. **다시 묶기** — 엔트리 순서 그대로, `mimetype` 만 STORED(§1).
6. **확인** — 한글이 있으면 2권 §6(열리나·쪽 수·쪽 이미지). 없으면 사용자에게 **무엇을 볼지 구체적으로** 청한다
   (「3쪽 표가 잘리지 않았는지」처럼). 확인 전에는 「완성」이라고 하지 않는다.

`linesegarray` 는 쓰지 않는다 — 한글이 열 때 다시 계산한다(함정 A16).
빈 문단은 한글 모양대로 `<hp:run charPrIDRef="0"/>`(hp:t 없음). 표·그림 id 는 문서 안에서 겹치지 않는 큰 수로 둔다
(한글은 무작위 수를 쓴다. 겹쳤을 때의 영향은 재지 않았다).

### 검증 기록 — 이 절만으로 지어 본 결과 (2026-10-11)

맥락 없는 새 에이전트(Sonnet)에게 **이 사전만** 주고, 한글·레퍼런스·공문 세트 없이 공문 모양 문서를 짓게 했다
(가운데 진하게 제목 · 왼쪽 여백 문단 · 머리행 음영 3×4 표에 세로 병합 · 1:2:1 열 폭 · 고정폭 빈칸 날짜 · 어절·최소 공백 규칙).

- 한글에서 **첫 시도에 열렸고**, 렌더가 요구와 같았다(병합·음영·여백·어절 줄바꿈·오른쪽 정렬 날짜).
- 한글로 다시 저장하자 **header.xml 은 한 글자도 바뀌지 않았다.** 본문은 표 높이(0→계산값)·빈 run 모양만 바뀌었다.
- 에이전트가 「사전에 없어 추측했다」고 보고한 것(세로 병합·높이·제목 행·미리보기 글자 모양)은 이 기록과 §8·§14 에 근거를 붙여 채웠다.
- 같은 파일을 **한글 2020(11.0.0.2129)에서도** 열어 렌더했다 — 열리고, 2024 와 같은 자리에 그려졌다(§15 교차 렌더 G).

**2차 시험** — 같은 방식으로 머리말·쪽 번호(− 1 −)·각주·**손으로 넣은 그림**(hashkey 없음)·누름틀·탭·글머리표·묶음 빈칸·줄 바꾸기·
「개요 1」 스타일(이름으로 찾음)·내어쓰기 문단을 짓게 했다. **2020·2024 두 판 모두 열리고 렌더가 같았다.** 누름틀 목록 `[수신자]`.
틀린 것 하나 — 개요 스타일 문단에 번호를 글자로도 넣어 「1. 1. 개요」가 됐다(§12 에 경고를 더했다). 에이전트가 기억으로 쓴
글머리표 정의·누름틀 Command 숫자는 한글 원형과 대조해 §10·§12 에 원형을 넣었다.

## §15 판 호환 — 한글 2020 ~ 2024 이상

**산출물은 한글 2020 이상 어느 판에서도 열리고 같은 모양으로 보여야 한다**(공문 세트 기준). 이 절의 근거는
같은 실험을 두 판(2020 11.0.0.2129 · 2024 13.0.0.711)에서 돌린 결과와, 같은 파일을 두 판에서 그려 잰 「교차 렌더」,
그리고 사용자 업무 폴더의 HWPX 3,134개를 저장 판별로 센 것이다. **2022(12.x)는 이 PC 에 없어 직접 재지 않았다.**

### 15-1. 판을 가르는 것은 연도가 아니라 형식 판(`version.xml` 의 `xmlVersion`)

| 형식 판 | 쓰는 한글(실제 문서로 확인) | 문단 여백 표기 |
|---|---|---|
| 1.2 | 2020 초기 빌드(11.0.0.2129) · 2018 초기(10.0.0.10640) | switch 없이 **직속 margin** 만 |
| 1.4 | 2020 후기 빌드(8808·9083·9136) · 2018 후기(14515~14910) | switch 두 벌 |
| 1.5 | 2022(12.x) · 2024(13.x) · 맥 · 리눅스 | switch 두 벌 + 1.5 전용 속성(§15-4) |

같은 「한글 2020」이라도 빌드에 따라 1.2 와 1.4 로 갈린다. 사용자 판은 `scripts/hwpver.py <작업 폴더>` 가
작업 폴더 문서의 `version.xml` 을 세어 알려 준다(한글 없이 돈다).

### 15-2. 문단 여백 — 판마다 읽는 쪽이 다르다 (가장 중요)

같은 파일을 두 판에서 그려 첫 글자 왼쪽 끝을 쟀다(96dpi, 여백 0 = 114px) [교차 렌더]:

| 파일 | 2020 초기(1.2) | 2024(1.5) |
|---|---|---|
| A. 2024 가 쓴 10pt (case 1000 · default 2000) | 128 | 128 |
| B. 2020 이 쓴 10pt (직속 2000) | 128 | 128 |
| C. case 7200 · **default 0** | **114** | **210** |
| D. case 0 · **default 7200** | **162** | **114** |
| E. 직속 7200 | 162 | 162 |

- **2024 는 `hp:case`, 2020 초기 빌드는 `hp:default` 를 읽는다.** 둘이 어긋난 파일은 판마다 들여쓰기가 다르다.
- 단위: case 는 1인치 = 7200(HWPUNIT), default 와 직속 margin 은 1인치 = **14400**(×2).
- 그래서 **case = HWPUNIT, default = case×2 로 어긋나지 않게** 쓴다 — 한글이 쓰는 그대로이고 모든 판이 같게 그린다(A·B).
  switch 없는 직속 margin(×2 단위)만 써도 두 판이 같게 그린다(E). 공문 세트 `derive_parapr` 는 switch 문서의 두 벌과 직속 margin(×2)을 모두 맞춘다(2.23.0 은 직속을 ×1 로 써서 반값이었다 — 고침).
- 형식 1.4 판(2020 후기 빌드)이 case·default 중 어느 쪽을 읽는지는 그 빌드가 이 PC 에 없어 재지 못했다 —
  두 벌을 맞추면 어느 쪽을 읽어도 결과가 같으므로 규칙은 그대로다.

### 15-3. 같은 조작 → 같은 XML? (실험 45종을 두 판에서)

29종은 의미가 같고, 다른 것은 표기 방식뿐이다.

| 차이 | 2020 | 2024 | 어떻게 |
|---|---|---|---|
| 문단 여백·간격·줄 간격 | 직속 요소 | switch 두 벌 | §15-2 |
| 글자 모양의 기본값 요소 | 밑줄·취소선·외곽선·그림자가 NONE 이면 **요소를 생략** | 전부 씀 | 읽을 때 「없음 = NONE」. 쓸 때 다 써도 2020 이 연다 |
| 스타일 번호 | 머리말 13 · 각주 14 | 머리말 14 · 각주 15 | **번호를 외우지 않는다** — 그 문서 header 의 스타일 이름으로 찾는다 |
| 누름틀 `fieldBegin` | `metaTag` 없음 | `metaTag=""` | 빼도 된다 |
| 표 `hp:sz height` | 첫 저장부터 계산값 | 첫 저장은 0 | 0 이어도 된다(§8) |
| 그림 | `imgDim` 없음 · `imgClip`·`rotationInfo` 가 0 | 실제 값 | §11 원형(2024)대로 써도 2020 이 그린다 |

### 15-4. 상위 판 전용 — 쓰기 전에 판을 확인한다

| 무엇 | 처음 생긴 판(실측) | 2020 에서 |
|---|---|---|
| XML `hh:paraPr@textDir` · `hp:fieldBegin@metaTag` · `opf:item@hashkey` | 형식 1.5 (2022·2024) — 사용자 문서 1.2·1.4 2,538개에 한 번도 없음 | 이 속성이 든 2024 파일을 **열고 무시**했다 [교차 렌더 G·H·I] |
| 액션 54개 (`PageMarginSetup` `GotoFirstPage` `ModifyFieldClickhere` `TextShadeColor` 메타태그 등) | 2024 (`catalog/actions.tsv` 의 v11 열이 빈 것) | 없음 — 부르면 「없는 액션」 |
| 파라미터셋 항목 75개 (`ParaShape.TextDir` `TableCreation.TextSelect` `SecDef.SectionApplyString` …) | 2024 (`catalog/paramsets.tsv` v11 열이 빈 것) | 없음 |
| 자동화 메서드 21개 (메타태그·변경 추적·`FileTranslate`·`GetCtrlToPicture`·`SelectCtrl`) | 2024 (`catalog/api.tsv`) | 없음 |

**원칙 — 기본은 바닥 판(2020)에 있는 것만 쓴다.** 카탈로그에서 v11 열에 ✓ 가 있는 것이 「2020 에 있다」다.
상위 판 전용은 사용 환경의 판을 확인한 뒤에만 — 윈도우 로컬이면 `Get-HwpInstalls`·`$h.Version`,
그 밖이면 `hwpver.py`(작업 폴더 문서의 저장 판)와 사용자에게 묻기. 2022 는 재지 않았으므로 「2024 에 있다」를
「2022 에도 있다」로 넘겨짚지 않는다. 공문 작업에 쓰는 액션·항목(2권 §4)은 **전부 두 판에 다 있다.**

### 15-5. 교차로 열어 본 것

| 파일 | 2020 초기에서 | 2024 에서 |
|---|---|---|
| 사전으로 지은 시험 문서(2024 빈 문서에서 출발) | 열림 · 같은 자리에 그려짐 | 열림 |
| 2024 가 넣은 그림(`hashkey` 있음) | 열림 | 열림 |
| 2024 누름틀(`metaTag` 있음) | 열림 · 누름틀 목록 `[수신자]` | 열림 |
| 2020 누름틀 | 열림 | 열림 · `[수신자]` |
| 2024 저장 파일을 2020 으로 — `versionwarning:false` **없이** | 막힘 없이 열림(대화상자로 멈추지 않음) | — |

(자동화로 열 때 기준이다. 사람이 화면에서 열 때 상위 판 안내가 뜨는지는 보지 못했다.)

### 15-6. 출발점 빈 문서 — 2024 판을 쓴다

| | 2020 빈 문서(11.0.0.2129) | 2024 빈 문서(`assets/blank.hwpx`) |
|---|---|---|
| 형식 판 | 1.2 | 1.5 |
| 스타일 | 22개 | 23개 — **13번에 「줄 번호」가 추가**돼 그 뒤 번호(머리말·각주·…)가 하나씩 밀린다(함정 A20 의 원인) |
| 문단 여백 | 직속 | switch 두 벌 |
| 메모 정의 | 없음 | 있음 |

스킬은 **2024 빈 문서**를 출발점으로 둔다 — 이것으로 지은 문서가 2020 초기 빌드에서 열리고 같은 자리에 그려졌고(§15-5),
여백을 switch 두 벌로 맞춰 쓰면 형식 1.2·1.4·1.5 판이 모두 같게 읽는다(§15-2). 2020 빈 문서를 쓰더라도 정의를 더할 때
§15-2 규칙은 같다.
