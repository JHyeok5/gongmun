# 공문서 작업 세트 (gongmun)

한국 공공기관의 **공문서(HWPX) 작업을 폴더 단위로 일관되게 관리하는 Claude 플러그인**입니다.
A Claude plugin for Korean public-sector document work (HWPX): filing, drafting from approved references, editing, checking, rendering and approval tracking.

판정은 기억이 아니라 **코드가 실제 파일을 읽어서** 합니다(`cli.py` 의 게이트 ①~⑦).

## 담긴 것

| 구성 | 이름 | 하는 일 | 누가 부르나 |
|---|---|---|---|
| 스킬 | `gongmun` | 작업 흐름 전체 — 라벨링·편철, 기결재본을 기준본으로 복제 작성(같은 종류 결재본이 없으면 기관의 다른 결재본 모양에 원고를 얹는 서식 입히기), 검사·렌더·독자 확인 게이트, 결재 전환, 증빙·서식 두 벌 보관, 법령·규정 근거 대조 | AI 가 요청에 맞춰 고른다 |
| 스킬 | `gongmun-readability` | 완성본을 렌더해 보고 읽는 사람이 멈칫하는 자리를 고치는 가독성 루프 · 사용자가 한글에서 고친 자리로부터 배우기 | AI 가 요청에 맞춰 고른다(「가독성 봐줘」 등) |
| 에이전트 | `gongmun:editor` | 편집 — 복제 지도·진단·HWPX 편집·검사·대조·렌더 | 메인이 `dispatch <과업> editor` 뒤에 |
| 에이전트 | `gongmun:reader` | 독자 확인 — 처음 받는 결재권자의 눈으로 쪽 이미지만 보고 다섯 답과 멈칫 | 메인이 `dispatch <과업> reader` 뒤에 |
| 훅 | 끝내기 전 점검 (Stop) | 산출물을 고친 뒤 검사·게이트를 안 돌리고 끝내려 하면 한 번 멈춰 세운다 — 작업 폴더 안에서만 · 최근 3시간 안에 바뀐 산출물만 | Claude Code · Cowork 가 자동으로 |

에이전트의 할 일은 `dispatch` 가 쓰는 **지시문 파일이 정본**입니다. 에이전트 정의는 도구를 좁히고 테두리만 둡니다(독자는 Read·Write·Bash 만 · 둘 다 다른 에이전트·스킬을 부르지 못함).

### 두 층 — 플러그인과 작업 폴더 (3.0)

| | 무엇 | 어디 |
|---|---|---|
| **엔진** | 한글 파일을 깨뜨리지 않고 다루는 기술 · 일하는 순서 · 게이트 | 이 플러그인 |
| **사용자 층** | 그 기관이 공문을 쓰는 방식 — 기관 값 · 폴더 이름 형식 · 비목 · **문서 관행**(줄 나눔·날짜 모양·종결·표 정렬 …) · 반려 사례 · 가독성 사례 | 작업 폴더(`_설정.md` · `_사례.md` · `반려사례.yaml` · 결재본) |

플러그인은 사용자 층을 **읽기만** 합니다. 관행은 행정업무운영 편람을 기본값으로 시작해, 들여 온 결재본에서 읽고(잠정),
사용자가 「우리는 이렇게 쓴다」고 확인한 것만 굳힙니다(확정). **확정된 것만 어긋날 때 막고** 나머지는 알리기만 합니다.
한 기관의 방식이 플러그인으로 올라와 다른 기관의 규칙이 되는 길은 없습니다 — [`references/user-layer.md`](skills/gongmun/references/user-layer.md).

### 어디서 무엇이 잡히나

| | claude.ai 대화 | Cowork(데스크톱) | Claude Code |
|---|:---:|:---:|:---:|
| 스킬 둘 | ✅ | ✅ | ✅ |
| 에이전트 둘 | — (일반 에이전트로 대신) | ✅ | ✅ |

## 설치

### Claude Code

```
/plugin marketplace add JHyeok5/gongmun
/plugin install gongmun@gongmun
```

셸에서는 `claude plugin marketplace add JHyeok5/gongmun` → `claude plugin install gongmun@gongmun --scope user`.

### claude.ai · Cowork

**Customize → Plugins → Add → Add marketplace** 에 `JHyeok5/gongmun` 을 넣고 `gongmun` 을 설치합니다.
또는 **Upload plugin** 에 이 저장소를 zip 으로 묶어 올립니다.
스킬만 쓸 때는 [Releases](https://github.com/JHyeok5/gongmun/releases) 의 `gongmun-<판>.skill` · `gongmun-readability-<판>.skill` 을 받아 **Customize → Skills** 에 올립니다(아래 「같은 스킬을 두 번 깔지 않는다」).

### ★ 같은 스킬을 두 번 깔지 않는다

계정에 `gongmun` · `gongmun-readability` 를 **스킬로 따로 올려 두었다면 끄거나 지웁니다.** 플러그인과 함께 두면 같은 스킬이 두 번 잡혀
어느 판이 불릴지 정할 수 없습니다. 스킬로만 쓰고 싶으면 반대로 플러그인을 깔지 않고
`skills/gongmun/`(필요하면 `skills/gongmun-readability/` 도) 폴더를 스킬로 올립니다.

**이름으로는 가리지 못합니다** — 앱에 따라 계정에 올린 스킬도 `gongmun:gongmun` 처럼 보입니다. 플러그인으로 깔렸는지는

- 플러그인 목록 — claude.ai · Cowork 는 **Customize → Plugins**, Claude Code 는 `/plugin` 또는 `claude plugin list`
- `dispatch <과업> editor` 출력의 「에이전트 종류 — `gongmun:editor`」 줄 — 스킬 폴더 둘레에 `.claude-plugin/plugin.json` 과 `agents/` 가 있을 때만 나옵니다

로 봅니다. Claude Code 는 `~/.claude/skills/gongmun` 에 둔 스킬도 따로 잡으니, 플러그인으로 옮겼다면 그 폴더(와 `gongmun-readability`)를 치웁니다.

## 요구 사항

- Python 3.8 이상(시험한 판: 3.14 윈도 · 3.13 리눅스) · `lxml` — `python3 "<스킬>/scripts/setup.py" --check` 가 확인합니다
- 렌더(`render`) — 윈도 + 한글 2020 이상. 없으면 「환경상 불가」로 알리고 사용자 확인으로 넘깁니다
- 한글 보안 모듈(권장 · PC 마다 한 번) — 없으면 렌더·변환 때마다 한글이 「접근 허용」 창을 띄웁니다. 한컴디벨로퍼 개발 가이드의
  보안 모듈 zip(`FilePathCheckerModuleExample.dll`)을 받아 다운로드 폴더에 두고 `cli.py hwpsec --apply` 하면 찾아서 등록합니다.
  모듈은 깔린 한글과 같은 비트(32/64)여야 합니다 — `hwpsec` 이 둘 다 파일 머리로 읽어 맞는 판만 등록합니다
  (관리자 권한 필요 없음). 모듈 파일은 한컴 배포물이라 이 플러그인에 싣지 않습니다
- 가독성 렌더 — 한글 + `pymupdf`
- 구형 `.hwp` 변환 — Java (함께 싣는 `skills/gongmun/scripts/hwp2hwpx/`)

## 처음 쓰기

「공문서 설치」라고 말하면 스킬이 **새 작업 폴더**를 만들고, 자료를 먼저 청한 뒤 **읽은 것을 보여 주며 확인받습니다.**

1. **작업 폴더** — 새로 만듭니다(쓰던 업무 폴더는 작업 폴더로 쓰지 않고 손대지도 않습니다)
2. **자료 받기** — 결재 난 공문·붙임 `.hwpx` 10건쯤(종류마다 3건 이상이면 좋습니다) · 전자결재 대장 내보내기 · 사업 규정. 있는 것만
3. **읽기** — 기관명·부서·결재번호 앞부분(`setup.py --read`) · 쓰던 폴더의 이름 체계(`cli.py survey` — 이름만 읽습니다) · 공문을 쓰는 방식(`cli.py profile build`)
4. **확인** — 「이게 맞나요?」로 묻고, 그렇다고 한 것만 적습니다. 파일에 없는 것(사업명 줄임말 등)만 따로 묻습니다
5. **점검** — `cli.py doctor`

| 세팅 | 등급 |
|---|---|
| 작업 폴더 · 기관 값(기관명 · 부서 · 결재번호 앞부분) · 사업명 | 필수 |
| 결재 목록 · 기준본(결재 난 문서 10건 안팎) · 문서 관행 · 한글 보안 모듈 | 권장 — 없으면 틀·기본 골격(서식 입히기)·편람 기본값으로 |
| 비목 | 예산표를 만들 때 |
| 중간 층 · 차수 패턴 · 보관처 · 폴더 이름 형식 | 필요해질 때 |

결재본은 `bring` 으로 새 작업 폴더에 **복사해** 들입니다 — 다음 문서를 지을 때 서식의 기준이 되고, 쌓일수록 관행을 더 정확히 읽습니다.
어디까지 됐는지는 `setup.py --check --세팅` 이 표로 보여 줍니다.
일하는 절차의 정본은 [`skills/gongmun/references/0-filing.md`](skills/gongmun/references/0-filing.md), 전체 흐름은 [`skills/gongmun/SKILL.md`](skills/gongmun/SKILL.md) 입니다.

기관 이름·사업명·보관처·경로 접두, 그리고 **공문을 쓰는 방식**은 플러그인에 넣지 않고 작업 폴더에 적습니다.

### 2.x 에서 쓰던 작업 폴더

플러그인을 3.0 으로 올려도 **검사가 조용히 느슨해지지 않습니다** — 「문서 관행」 절이 없는 옛 폴더는 2.x 가 고정으로 들고 있던 값을 확정으로 읽습니다.
`cli.py profile adopt --apply` 가 그 값을 그 폴더의 `_설정.md` 에 적고, 그 뒤로는 거기서 고칩니다.
작업 폴더 안에 두던 스킬 원본(`공문서 작업 세트/gongmun/` · `_배포/`)은 폴더 밖으로 옮깁니다 — 3.0 부터 원본은 이 저장소입니다.

## 자기 테스트

```
python3 skills/gongmun/scripts/cli.py --root <빈 폴더> selftest --full
python3 tests/e2e.py skills/gongmun/scripts <빈 폴더>
claude plugin validate ./.claude-plugin/plugin.json --strict
```

`tests/e2e.py` 는 합성 작업 폴더에서 명령을 끝까지 돌려 보는 끝단 시험입니다(새 폴더 · 2.x 에서 쓰던 폴더 · 다른 기관의 관행).


## 판과 업데이트

판 번호는 `skills/gongmun/VERSION` 과 `.claude-plugin/plugin.json` 의 `version` 에 같이 적힙니다.
스킬로만 쓰는 앱(계정 스킬 · Aside)에는 [Releases](https://github.com/JHyeok5/gongmun/releases) 의 `.skill` 을 올리고,
PC 의 폴더에 깔아 둔 사본(`~/.claude/skills/` · `~/.agents/skills/` · Aside)은 받은 `.skill` 로 맞춥니다 — `cli.py skills --from "<gongmun-….skill>" --apply`.
`.skill` 을 직접 묶으려면 `python3 tools/pack.py <출력 폴더>` 입니다.


## 사용권 · 만든 사람

**Apache License 2.0** — [LICENSE](LICENSE) · 저작자 표시는 [NOTICE](NOTICE).

Copyright 2026 **JHyeok5** (https://github.com/JHyeok5)

- 다시 배포하거나 고쳐서 배포할 때는 `LICENSE` 와 `NOTICE` 를 함께 싣고, 고친 파일에는 고쳤다고 적습니다(Apache-2.0 제4조)
- 함께 싣는 변환기 `skills/gongmun/scripts/hwp2hwpx/` 는 neolord0(dogfoot) 님의 Apache-2.0 저작물입니다 — 그 폴더의 `LICENSE-Apache-2.0.txt` · `THIRD-PARTY-NOTICES.txt`
- 스킬만 따로 묶은 `.skill` 안에도 `LICENSE.md` · `NOTICE.md` 가 들어 있습니다

## 문의 · 제안

버그와 제안은 [Issues](https://github.com/JHyeok5/gongmun/issues) 로 받습니다.
이 저장소는 **판마다 커밋 하나**로 올라오는 배포 저장소입니다 — 보내 주신 PR 은 개발 쪽에 옮겨 다음 판에 반영합니다.
