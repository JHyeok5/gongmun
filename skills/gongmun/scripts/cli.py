# -*- coding: utf-8 -*-
"""gongmun — 공문서 작업 폴더의 상태를 코드가 판정한다.

    python3 "${SKILL_DIR}/scripts/cli.py" <명령> [인자]

  코드는 **스킬 안에 산다.** 작업 폴더에는 데이터만 있다.
  작업 폴더는 스스로 찾는다 — cwd 에서 위로, 안 되면 연결된 폴더를 훑는다.
  후보가 여럿이면 목록만 찍고 멈춘다. `--root <경로>` 로 지정한다.

  doctor  [--fix]       ★ 이 컴퓨터에서 돌 수 있나 — 파이썬·lxml·쓰기 권한·폴더 모양
  init "<폴더>"         ★ 첫 준비 — 쓰던 폴더나 새 자리를 작업 폴더로. 묻지 않고 정한 것을 알린다
  root [경로] [--create] [--replace] [--apply]  작업 루트 보기·연결 — **여러 자리를 함께 기억한다**
  selftest [--full]     폴더명 파싱·세기가 실폴더에서 도는지 (다른 명령이 첫머리에 자동 실행)
                        --full 은 합성 작업 루트를 짓는 무거운 시험까지 (기준본 순위 · 되돌리기 보고)
  status  [질의]        진도판 — 어디까지 됐나. 질의를 주면 그 과업만
  status  --due [--all] 제출 대기 — `제출[{수신처}]/` 의 마감 임박순. --all 은 낸 것까지 (⓪ §2-3)
  route   <질의>        「행사 참가 이어서」 → 어느 과업, 이번 세션에 무슨 구간
  start   <질의>        `_작업/` 과 `0-공간.md` 를 만들고 구간을 지목
  baton   <질의> [하위] 배턴 현황 / sync·record·revert·invalidate
  gate    [질의]        단계별 통과 조건을 판정 (개선안 §8-2)
  finish  <질의>        회수 — 게이트를 다 통과한 과업의 `_작업/`을 세트 `_보관/배턴/`으로
  tidy    [--apply] [--prune]  쓸기 — 남은 `_작업/` 회수 + `_작업/` 밖 부산물 목록(.tmp·시험·즉석 폴더) + 기결재 중간본 목록(`--prune` 은 휴지통으로)
  reopen  <질의>        되찾기 — 회수한 배턴을 과업 폴더로 되돌린다 (반려·수정·이어서)
  milestone [--apply]   마일스톤 대장 ↔ 과업 폴더 대조 — 문서명·결재상태·갱신일 (⓪ §3-1)
  prepare "<사업 폴더>" "<과업명>" --project "<라벨>" [--seq N] [--apply]
  bring   <결재본.hwpx> --business <사업 폴더> --project <라벨> --no <번호> --date <시행일> [--title <문서명>] [--attach <붙임>]… [--apply]  작업 폴더 밖 결재본을 복사해 기결재 과업으로 (setup 「다른 곳의 결재본 들이기」)
  hwpsec  [<DLL 또는 zip>] [--bits 32|64] [--apply]   한글 보안 모듈 등록 — 렌더·변환 때마다 뜨는 「접근 허용」 창을 없앤다 (윈도·한글 PC 에서 한 번 · 한글과 같은 비트로)
                        예상 과업 폴더·라벨·붙임문서/·_작업/을 미리 준비 (기본 미리보기)
  approve                결재 상태와 파일 이름의 어긋남 전수 대조
  approve "<과업>" [<번호> <시행일>] [--apply]   결재 전환 — 폴더·파일명·결재 목록·후속 원고 「1. 관련」 (기본 미리보기 · 번호를 안 주면 결재 목록에서)
  struct  <질의|파일.hwpx>  hwpx 구조 요약 — 표·문단 (② 복제원 고르기)
  study   <질의>        ★ 원고 전에 — 기준본의 뼈대·분량·전문을 `_작업/1-기준본.md` 로 (구성 대조 틀 포함 · ① §0-3 · 3.1)
  pick    <질의> [--all] [--보기] 기준본 후보 — 기결재 과업에서 순위표 + `_작업/2-후보.txt` (② §4-5) · --보기 는 파일을 남기지 않는다
  note    "무엇" "처방" [상태] [어디]   개선 대장에 한 줄 — 상태 반영/대기/정정/기록 · 어디 코드/스킬/문서(스킬 결함 → 배포자) · 운용 · 관행(이 기관의 방식 → 이 폴더에만)
  case    [가독성 "<제목>" "<무엇>" "<왜>" ["<가져갈 방향>" "<넘치면 안 되는 곳>"] | 판례 "<무엇을 만났나>" "<어떻게 판정했나>" "<근거>" "<다음엔>"] [--tag <꼬리표>]
                        이 폴더의 사례 대장 `_사례.md` — 가독성 사례·판례를 스킬이 아니라 작업 폴더에 쌓는다 (2.35) · 인자 없으면 현황
  profile [seed|adopt|set <항목> <값>|confirm <항목> [<값>] "<사용자 말>"|build|update] [--apply]
                        문서 관행 — 이 기관이 공문을 쓰는 방식(`_설정.md` 「문서 관행」 절). 확정된 항목만 막는다 (3.0 · references/user-layer.md)
  survey  "<쓰던 폴더>" [--adopt [--words <전> <뒤>] [--apply]]
                        쓰던 폴더의 **이름만** 읽어 라벨 규칙 초안·결재본 후보를 낸다(그 폴더는 그대로) · --adopt 는 이 작업 폴더의 `_설정.md` §3 에 적는다 (3.0)
  checks                검사 대장 — `filing.CHECKS` 정본을 찍는다 (③)
  placed                배치 대조 — 빌드 로그의 sha 와 과업 폴더 파일을 맞대어 본다
  textdiff <가.hwpx> <나.hwpx>   본문 대조 — 두 판이 **글자로** 무엇이 다른가 (손질본 판정)
  pairs   [--deep]      한 자리에 과업 폴더가 둘 — 순번이 겹친 곳. 어느 쪽이 정본인지 결재 목록으로 판정
  relabel [<과업> <새 문서명>] [--apply]   폴더 문서명 ↔ 결재 목록 제목 대조. 개명은 ★ rename 만
  wizard  [--force]     설정 마법사(HTML)를 작업 폴더로 꺼낸다 — 기관 값을 폼으로 채운다
  skills  [--apply] [--slim] [--정리]   설치본의 판을 알린다 · (작업 세트에 원본 소스가 있을 때만) 소스 ↔ 배포본 대조·재포장
  skills  --from "<받은 .skill>" [--apply] [--정리]   받은 묶음으로 이 PC 의 설치본 폴더를 맞춘다 (3.0.1)
                                (`gongmun.zip` 쌍둥이도 같이 맞춘다 — ChatGPT·Codex 용)
                        --slim 은 jar 를 뺀다 (개발용 · 배포판이 아니다)

  build   <질의> [--force] [--again "<말>"]   `_작업/4-편집.py` 실행 — ★ 멱등 재빌드 (④ §2)
                                        서식 통과 뒤 같은 판단으로 세 번째 다시 짓기면 멈춘다 — 사용자가 지으라 하면 --again (2.31)
                                        폴더 산출물이 로그와 다르고 복제원도 아니면 멈춘다 (손질본 보호)
  diag    <질의> [복제원]               진단 → `_작업/3-진단.txt` 자동 (③ §1)
  check   <질의> [결과.hwpx] [원본]     서식 검사 → `_작업/3-검사.txt` 자동 (③ §3)
  verify  <질의> [산출물.hwpx] [절]     ⓑ 대조 → `_작업/5-대조.md` 자동 (⑤ §2)
                                        + ⓒ 근거 대조 → `_작업/5-근거.md` (판정 칸은 남는다 · ⑤ §2-1)
  cite    <질의>                        ⓒ 근거 대조만 — 공문·붙임 전체의 법령·규정 인용 ↔ 원문 (⑤ §2-1)
  research <질의>                       ① 내용 조사 판단 + `_작업/1-조사.md` 틀 — 새 결재건에서 필요할 때만 (① §0-1)
  wrap    <질의> [--no-render]          마무리 한 번에 — 렌더를 띄워 두고 그동안 검사→대조, 끝나면 게이트 (병렬)
  confirm <질의> "<사용자 말>"          원고 확인 기록 — 없으면 build 가 멈춘다 (건너뛰기 방지 · ref-env §8)
  fix     <질의> "<사용자 말>" --layer 문구|서식|판단 [--file <산출물>] [--tag <꼬리표>] [--where 관행|스킬|코드|문서|운용]
                                        지적 — 층부터 가른다. 문구·서식은 편집에 그 자리만, 판단은 앞 판단으로 되돌린다 (2.31 · SKILL §4-3)
  links   [--all]  ·  links --sync [<질의>]
                                        바로가기 점검(끊김·판독 불가·드라이브·결재건 안·붙임문서 안·260자) · 결재건 바로가기 만들기 (2.32 · ⓪ §2-4)
  mirror  [<보관처>] [--apply]  ·  mirror --keep ①|② "<경로 일부>" "<사용자 말>"
                                        증빙·서식 두 벌 — ①(사람별) ↔ ②(병렬 트리) 빈 쪽 채움 · 지문이 다르면 멈추고 묻는다 (2.32)
  who     <이름>                         사람·업체·배포처 하나의 ① 목록과 ② 결재건 (2.32)
  form    "<양식 이름 일부>" [<질의>]     빈 양식 — 같은 사업의 서식 ② 최신 판, 없으면 ① 같은 배포처 최신 배포일(⚠) (2.32.1)
  migrate [<보관처>] [--apply]            지금 파일을 ①·② 모양으로 — 기본 미리보기 · 실행은 보관처 하나씩 (2.32)
  dispatch <질의> editor|reader [--note "<말>"] [--시험]  에이전트 지시문을 `_작업/_지시/` 에 쓰고 넘길 한 줄을 찍는다 (SKILL §2-3)
                        --시험 — 기결재 과업에서 독자 확인을 시험으로 돌릴 때만(`_작업/` 을 새로 만든다 · 끝나면 `tidy --apply`)
                                        reader 는 `_작업/7-독자.md` 틀도 만든다 — 쪽 이미지(없으면 읽기 지도)만 준다
  ack     <질의> editor|reader           에이전트의 첫 일 — 받은 지시문이 dispatch 때와 같은지 장부에 (게이트 ④·⑦)
  answer  <질의> [--file <글>]          서브에이전트가 없을 때 — 새 세션 독자의 답을 「독자 답」에 넣는다 (표준입력)
  seen    <질의> "<산출물>" "1쪽: …" …  렌더 소견 — 쪽 이미지를 연 뒤 쪽마다 한 줄. 없으면 게이트 ⑥ 차단
  allow   <질의> <검사기호> "<사용자 말>" 사용자가 지시해 넘기는 차단 검사 — ❌ 를 ⚠ 로, 게이트가 보인다
  absorb  <질의> [--apply]              손질본 흡수 — 한글에서 고친(이름 바꾼) 판을 정본으로 받는다
  doctor --sources [--ping]             바깥 출처 상태 — 공공데이터 키 · 법령 서버 · 국내 공개 API 목록 스킬 (ref-sources)
  kstartup "<낱말>" [--biz] [--region R] [--since YYYYMMDD] [--all] [--rows N] [--task <과업>]
                                        K-Startup 공고·사업 소개 조회 — 키가 없으면 웹 길을 알려 준다 (ref-sources §3)
  law     "<법령명>" [제N조|별표N]       법제처 조문 한 번 보기 — cite 가 쓰는 길과 같다 (ref-sources §2)
  render  <질의> [산출물.hwpx]          ⑥ 한글(2020·최신)로 열어 쪽 이미지 → `_작업/6-렌더.txt` 자동 (⑤ §5)
  rel     <질의>                       「1. 관련」 표기 일관성 ⑲ (③ §4)
  sync    <질의>                        ★ 연동 대조 — 같은 값이 공문·붙임·배턴·상태판에서
                                        서로 맞는지 본다. **고치지 않는다** (⓪ §6-7)

  ★ 셋 다 **파일을 안 주면 `4-편집.py` 의 BUILDS 를 읽어 산출물 수만큼 돌고 합본 하나를 남긴다.**
    산출물이 공문+붙임 둘이면 둘 다 재고 한 배턴에 담는다 — 하나만 남던 구멍을 막았다.
    verify 의 절은 원고 「산출물 매핑」 표에서 산출물 이름으로 찾아 붙인다.

셋 다 **돌리면 배턴이 저절로 남는다** — 화면으로 보고 넘어가는 길이 막힌다 (개선안 §4-D).

작업 폴더 최상위(`_설정.md`·세트 표식이 있는 층)는 스스로 찾는다. `--root <경로>` 로 지정할 수도 있다.
"""

import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import io
import os
import sys
import re
import unicodedata

sys.dont_write_bytecode = True  # 작업 폴더에 __pycache__ 를 남기지 않는다
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baton  # noqa: E402
import filing  # noqa: E402

MARK = {True: "✅", False: "❌"}


def out(s=""):
    try:
        print(s)
    except UnicodeEncodeError:  # 윈도우 콘솔
        print(s.encode("utf-8", "replace").decode("utf-8", "replace"))


# ── 폭 — 한글은 두 칸을 차지한다. %-16s 로는 표가 어긋난다 ───────────
def dw(s):
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def cut(s, n):
    """표시 폭 n 으로 줄인다. 긴 경로는 가운데를 접는다 — 끝(과업명)이 더 중요하다."""
    if dw(s) <= n:
        return s
    head, tail, hw, tw = "", "", 0, 0
    for c in s:
        w = dw(c)
        if hw + w > n // 3:
            break
        head += c
        hw += w
    for c in reversed(s):
        w = dw(c)
        if tw + w > n - hw - 1:
            break
        tail = c + tail
        tw += w
    return head + "…" + tail


def pad(s, n):
    s = cut(s, n)
    return s + " " * max(0, n - dw(s))


# ── 명령 ────────────────────────────────────────────────────────────
def cmd_root(root, args):
    """사용자별 작업 루트를 보여 주거나 연결한다. 특정 경로는 배포본 안에 쓰지 않는다."""
    apply = "--apply" in args
    create = "--create" in args
    replace = "--replace" in args
    pos = [x for x in args if x not in ("--apply", "--create", "--replace")]
    if not pos:
        # ★ 연결은 여럿이다 — PC 마다 같은 폴더를 다른 경로로 본다 (⓪ §16-6)
        b = filing.root_bindings()
        if b["roots"]:
            live = [r for r in b["roots"] if os.path.isdir(r)]
            out("연결된 작업 루트 %d곳  [%s]" % (len(b["roots"]), b["source"]))
            for r in b["roots"]:
                here = os.path.isdir(r)
                mark = "✅ 이 자리에 있음" if here else "—  다른 자리 (지우지 않는다)"
                out("  %s %s" % (mark, r))
            if not live:
                out("★ 지금 자리에서 쓸 수 있는 연결이 없다 — cwd 에서 찾아 쓴다")
            elif len(live) > 1:
                out("★ 실재 후보가 %d곳이다 — 작업 폴더 안에서 명령을 돌리거나 `--root` 로 지정한다" % len(live))
            if b["path"]:
                out("연결 정보 — %s" % b["path"])
        else:
            out("작업 루트 — 아직 정하지 않음")
        cands = [c for c in filing.root_candidates()
                 if os.path.realpath(c) not in {os.path.realpath(r) for r in b["roots"]}]
        if cands:
            out("연결 안 된 후보 —")
            for c in cands:
                out("  %s" % c)
        out("연결(더하기): root \"<기존 폴더>\" --apply")
        out("연결(갈아치움): root \"<기존 폴더>\" --replace --apply")
        out("생성: root \"<새 폴더>\" --create --apply")
        return 0
    if len(pos) != 1:
        out("경로는 하나만 준다 — `root \"<경로>\" [--create] [--replace] [--apply]`")
        return 2
    target = os.path.abspath(os.path.expanduser(pos[0]))
    if filing.is_set_dir(target):
        out("❌ 도구 폴더는 작업 루트로 연결하지 않는다: %s" % target)
        return 2
    if not os.path.isdir(target) and not create:
        out("그런 폴더가 없다: %s" % target)
        out("새로 만들려면 `--create`를 함께 준다")
        return 2
    import setup as _setup
    if _setup._broad(target):
        out("❌ 너무 넓은 자리다 — 그 안에서 공문서를 모으는 폴더를 고른다: %s" % target)
        return 2
    action = "새 작업 루트 생성·연결" if not os.path.isdir(target) else "기존 작업 루트 연결"
    # 쓰던 폴더도 그대로 받는다 — 안의 항목은 건드리지 않는다. 이름 체계·설정은 `init` 이 읽어 적는다.
    if not apply:
        out("미리보기 — %s" % action)
        out("  %s" % target)
        out("  이 위치를 %s사용자 연결 정보에 기록한다 — 그 밖의 폴더는 만들지 않는다" % ("만들고 " if not os.path.isdir(target) else ""))
        out("적용하려면 같은 명령에 `--apply`를 붙인다")
        return 0
    try:
        if not os.path.isdir(target):
            os.makedirs(target)
        p = filing.save_bound_root(target, replace=replace)
    except (OSError, ValueError) as e:
        out("❌ 작업 루트 연결 실패: %s" % e)
        return 1
    out("작업 루트 연결 ✔ %s" % target)
    out("연결 정보 %s — 스킬 업데이트와 분리되어 유지된다" % p)
    out("격리된 앱은 각자 연결하되, 같은 업무 폴더를 고르면 진전·산출물 정본은 하나다")
    if not os.path.isfile(filing.settings_path(target)):
        out("다음 — `_설정.md`가 없다. 첫 준비를 돌린다: `init \"%s\"`" % target)
    return 0


def cmd_init(root, args):
    """첫 준비 — `init "<폴더>"`. 묻지 않고 연결·설정·결재 목록 틀·관행 잠정까지 한 번에 하고 정한 것을 알린다 (setup.init)."""
    if len(args) != 1:
        out("형식: init \"<작업 폴더 — 쓰던 폴더나 새로 만들 자리>\""); return 2
    import setup
    return setup.init(args[0], out=out)


def cmd_prepare(root, args):
    """예상 과업의 라벨 구조를 미리 만든다. 기본은 미리보기다."""
    a = list(args)
    apply = "--apply" in a
    project = None
    seq = None
    for flag in ("--project", "--seq"):
        if flag in a:
            i = a.index(flag)
            if i + 1 >= len(a):
                out("%s 뒤에 값이 없다" % flag); return 2
            value = a[i + 1]
            del a[i:i + 2]
            if flag == "--project":
                project = value
            else:
                seq = value
    a = [x for x in a if x != "--apply"]
    if len(a) != 2:
        out("형식: prepare \"<사업 폴더 상대경로>\" \"<과업명>\" --project \"<사업 라벨>\" [--seq N] [--apply]")
        return 2
    try:
        r = filing.prepare_task(root, a[0], a[1], project=project, seq=seq, apply=apply)
    except (OSError, ValueError) as e:
        out("❌ 준비할 수 없다 — %s" % e)
        return 1
    out(("준비됨 ✔ " if apply else "미리보기 — ") + os.path.relpath(r["target"], root))
    out("라벨 [%s 미결재] · 순번 %s" % (r["project"], r["seq"]))
    out("구조 붙임문서/ · _작업/ (빈 HWPX는 만들지 않음)")
    out("기준본 — 레퍼런스 폴더를 만들지 않는다. 원고 뒤 `pick` 이 기결재 과업에서 순위로 찾는다")
    if not apply:
        out("적용하려면 같은 명령에 `--apply`를 붙인다")
    elif not r["created"]:
        out("이미 같은 구조가 있어 그대로 두었다")
    else:
        try:                                           # ② 병렬 트리 · 결재건 바로가기 (2.32)
            import store
            store.prepare_two(root, r["target"], out=out)
        except Exception as e:                         # noqa: BLE001
            out("⚠ 보관처 ② 폴더를 못 만들었다 — %s" % e)
    return 0


def cmd_bring(root, args):
    """결재본 들이기 — 쓰던 폴더의 결재 난 문서를 새 작업 폴더에 **복사해** 기결재 과업으로 둔다 (2.34).

        bring "<결재본.hwpx>" --business "<사업 폴더>" --project <사업 라벨> --no <결재번호> --date <시행일>
              [--title "<문서명>"] [--attach "<붙임 파일>"]… [--apply]

    ★ 원본은 옮기지도 바꾸지도 않는다 — 복사한다. 기본은 미리보기다.
    ★ 하는 일 = `prepare`(과업 폴더) + 공문·붙임 복사 + `approve`(기결재 · 번호 꼬리 · 결재 목록 한 줄).
      들인 과업은 곧바로 `pick` 의 기준본 후보가 된다.
    """
    import re as _re
    import shutil as _sh
    a = list(args)
    apply = "--apply" in a
    a = [x for x in a if x != "--apply"]
    opt, attach = {}, []
    for flag in ("--business", "--project", "--no", "--date", "--title", "--attach"):
        while flag in a:
            i = a.index(flag)
            if i + 1 >= len(a):
                out("%s 뒤에 값이 없다" % flag); return 2
            if flag == "--attach":
                attach.append(a[i + 1])
            else:
                opt[flag[2:]] = a[i + 1]
            del a[i:i + 2]
    if len(a) != 1 or not all(k in opt for k in ("business", "project", "no", "date")):
        out(cmd_bring.__doc__); return 2
    src = os.path.abspath(os.path.expanduser(a[0]))
    if not os.path.isfile(src):
        out("그런 파일이 없다: %s" % src); return 2
    if src.lower().endswith(".hwp"):
        out("❌ 구형 `.hwp` 다 — 먼저 `.hwpx` 로 바꾼다(한글에서 다른 이름으로 저장 → 한글 문서(*.hwpx)) 뒤 그 파일을 준다"); return 2
    if not src.lower().endswith(".hwpx"):
        out("❌ 공문은 `.hwpx` 로 준다 — PDF 결재본은 `--attach` 로 붙임에 둔다"); return 2
    if filing.inside(root, src):
        out("❌ 이미 작업 폴더 안의 파일이다 — 들이기는 작업 폴더 **밖**의 결재본을 복사해 오는 일이다"); return 2
    for f in attach:
        if not os.path.isfile(os.path.abspath(os.path.expanduser(f))):
            out("그런 붙임 파일이 없다: %s" % f); return 2
    title = opt.get("title") or filing.clean_title(os.path.basename(src))
    try:
        r = filing.prepare_task(root, opt["business"], title, project=opt["project"], apply=False)
    except (OSError, ValueError) as e:
        out("❌ 들일 수 없다 — %s" % e); return 1
    target = r["target"]
    base = os.path.basename(target)
    done_base = filing.LABELS.flip(base, "기결재") or base
    gm = "공문 %s %s.hwpx" % (title, opt["no"])
    _biz = os.path.dirname(target)
    if os.path.isdir(_biz):                            # 같은 결재본을 두 번 들이지 않는다
        for _d in os.listdir(_biz):
            if os.path.isfile(os.path.join(_biz, _d, gm)):
                out("❌ 이미 들였다 — %s/%s" % (os.path.relpath(_biz, root), _d)); return 1
    out("── 결재본 들이기 %s — 원본은 그대로 두고 복사한다" % ("실행" if apply else "미리보기"))
    out("  원본   %s" % src)
    out("  과업   %s" % os.path.join(os.path.relpath(os.path.dirname(target), root), done_base))
    out("  공문   %s" % gm)
    for f in attach:
        out("  붙임   붙임문서/%s" % os.path.basename(f))
    if not apply:
        out("\n미리보기다 — 문서명이 맞지 않으면 `--title \"<문서명>\"` 으로 준다. 들이려면 `--apply`")
        return 0
    r = filing.prepare_task(root, opt["business"], title, project=opt["project"], apply=True)
    target = r["target"]
    if any(f.startswith("공문 ") for f in os.listdir(target)):
        out("❌ 그 과업 폴더에 이미 공문이 있다 — 덮지 않는다: %s" % target); return 1
    _sh.copy2(src, os.path.join(target, "공문 %s.hwpx" % title))
    if attach:
        ad = os.path.join(target, filing.ATTACH)
        os.makedirs(ad, exist_ok=True)
        for f in attach:
            _sh.copy2(os.path.abspath(os.path.expanduser(f)), os.path.join(ad, os.path.basename(f)))
    return cmd_approve(root, [target, opt["no"], opt["date"], "--apply"])


def cmd_profile(root, args):
    """문서 관행 — 이 기관이 공문을 쓰는 방식 · `_설정.md` 「문서 관행」 절 (practice.py · 3.0)."""
    import practice
    return practice.run(root, list(args), out=out)


def cmd_survey(root, args):
    """쓰던 폴더의 이름만 읽어 라벨 체계·결재본 후보를 알아낸다 · `--adopt` 로 이 작업 폴더의 §3 에 적는다 (survey.py · 3.0)."""
    import survey
    return survey.run(root, list(args), out=out)


def cmd_hwpsec(root, args):
    """한글 보안 모듈 — 렌더·변환 때마다 뜨는 「접근 허용」 창을 없앤다 (hwpsec.py · 2.34.1).
    2.34.2 — 다운로드·바탕화면·문서에 더해 작업 세트(`_배포/` 등)와 작업 루트도 훑는다."""
    import hwpsec
    if args and args[0] in ("-h", "--help"):
        out(hwpsec.__doc__.split("★")[0].strip()); return 0
    known = filing.is_root(root) or bool(filing.bound_root(start=root))
    roots = hwpsec.default_roots(root, filing.set_dir(root)) if known else None
    return hwpsec.run(list(args), out=out, roots=roots)


def cmd_selftest(root, args, quiet=False):
    r = filing.selftest(root, full="--full" in (args or []))
    if not quiet:
        for s in r["ok"]:
            out("  ✅ %s" % s)
    # ★ 경고는 조용한 모드에서도 찍는다 — 막지 않되 모르고 지나가지도 않게
    for s in r.get("warn", []):
        out("  ⚠ %s" % s)
    for s in r["fail"]:
        out("  ❌ %s" % s)
    if r["fail"]:
        out("★ 자기 테스트 실패 — 아래 결과를 믿지 말 것")
    elif not quiet:
        out("자기 테스트 %d항목 통과 · 최상위 %s" % (len(r["ok"]), root))
    return 1 if r["fail"] else 0


def _pick(root, q, open_only=True):
    # ★ 실재하는 과업 폴더 경로(절대·작업 루트 기준·지금 자리 기준)를 주면 그 과업 하나다 — 경로는 낱말 겹침 점수로 맞추지 않는다
    #   (2.32.4 시험: `--root <임시>` 사본에서 절대 경로를 주니 「못 찾았다」 — 앞머리가 긴 경로는 40점 아래였다)
    _q = (q or "").strip().strip('"')
    if _q and ("/" in _q or "\\" in _q or os.path.isabs(_q)):
        for cand in (_q, os.path.join(root, _q)):
            if os.path.isdir(cand):
                ap = os.path.normcase(os.path.abspath(cand))
                hit = [r for r in filing.route(root, "", open_only=False)
                       if os.path.normcase(os.path.abspath(r.get("path") or "")) == ap]
                if hit:
                    return hit[:1]
    rows = filing.route(root, q, open_only=open_only)
    if not rows and open_only:
        rows = filing.route(root, q, open_only=False)
    # ★ 경로·폴더 이름을 그대로 주면 그것 하나다 — 「후보 12곳」을 늘어놓지 않는다 (2.32.1 시험)
    _n = lambda x: re.sub(r"[\s/\\]+", "", x or "")             # noqa: E731
    exact = [r for r in rows if _n(q) in (_n(r.get("rel")), _n(os.path.basename(r.get("path") or "")))]
    if len(exact) == 1:
        return exact
    return rows


def cmd_due(root, args):
    """제출 대기 — 결재를 거치지 않고 외부에 낼 것들 (⓪ §2-3).

    결재 건은 `status` 가 본다. 이쪽은 결재가 없어 진도판에 안 뜨고,
    부수자료에 넣으면 마감이 사라진다 — 그래서 명령을 따로 둔다.
    """
    rows = filing.submits(root, include_done="--all" in args)
    if not rows:
        out("제출 대기가 없다.")
        out("결재 없이 낼 것이 생기면 그 사업 폴더에 `제출[{수신처}]/` 를 만들고")
        out("`{마감YYMMDD}까지_{제출물명}.ext` 로 넣는다 — 이름이 곧 마감이다 (⓪ §2-3).")
        return 0
    out("%s %s %s %s %s" % (pad("마감", 8), pad("D-", 7), pad("수신처", 14),
                            pad("제출물", 40), "사업"))
    out("─" * 104)
    late = soon = 0
    for r in rows:
        if r["done"]:
            dd = "냈음"
        elif r["dday"] is None:
            dd = "—"
        elif r["dday"] < 0:
            dd = "D+%d" % (-r["dday"]); late += 1
        else:
            dd = "D-%d" % r["dday"]
            if r["dday"] <= 7:
                soon += 1
        mark = "  ⚠ " + r["note"] if r.get("note") else ""
        out("%s %s %s %s %s%s" % (pad(r["due"], 8), pad(dd, 7), pad(r["to"], 14),
                                  pad(r["title"], 40), r["biz"] + ((" › " + r["task"][:24]) if r.get("task") else ""), mark))
    out("─" * 104)
    pend = [r for r in rows if not r["done"]]
    out("대기 %d건 · 임박(D-7 이내) %d건 · 마감 지남 %d건" % (len(pend), soon, late))
    if late:
        out("★ 마감이 지난 것은 낸 뒤 `_완료/{제출YYMMDD}제출_{…}` 로 내린다 — 대기함에 남기지 않는다.")
    return 1 if late else 0


def _why_unread(e):
    """못 읽은 까닭 한마디 — 모듈이 없어서면 **모듈 이름**과 고치는 길을 댄다 (3.0.1 · 예외 이름만 찍어 무엇이 없는지 몰랐다)."""
    if isinstance(e, ImportError):
        _nm = getattr(e, "name", None) or "?"
        return "파이썬 모듈 `%s` 없음 — `pip install %s`" % (_nm, _nm)
    return type(e).__name__


def cmd_status(root, args):
    if "--due" in args:                          # 제출 대기(결재 없이 내는 것) — 결재 건 진도와 따로
        return cmd_due(root, [a for a in args if a != "--due"])
    q = " ".join(args)
    rows = filing.progress(root)
    if q:
        keep = {r["rel"] for r in _pick(root, q, open_only=False)}
        rows = [r for r in rows if r["rel"] in keep]
    if not rows:
        if q:
            out("해당하는 과업 폴더가 없다: %r" % q)
            return 1
        out("아직 과업 폴더가 없다 — 새 작업 폴더다.")
        out("「○○ 계획안 만들어줘」라고 하면 첫 과업 폴더부터 만든다. 작업 폴더 밖에 결재 난 문서가 있으면 `bring` 으로 복사해 들인다 — 기준본 후보가 된다 (⓪ §15-1 · setup 「다른 곳의 결재본 들이기」).")
        return 0
    out("%s %s %s %s" % (pad("사업·상태", 19), pad("배턴", 14), pad("공문·붙임", 11), "과업"))
    out("─" * 96)
    group = None
    for r in sorted(rows, key=lambda r: r["rel"]):
        parts = r["rel"].replace("\\", "/").split("/")
        if len(parts) > 1 and parts[0] != group:
            group = parts[0]
            out(group)
        name = "%s. %s" % (r["seq"], r["title"]) if r["seq"] else r["title"]
        depth = "   " * max(1, len(parts) - 1) if len(parts) > 1 else ""
        flag = ("  ← " + " · ".join(r["flags"])) if r["flags"] else ""
        out("%s %s %s %s%s%s" % (
            pad("%s %s" % (r["project"], r["state"] or r["source"] or "?"), 19), pad(r["step"], 14),
            pad("%d · %d" % (r["공문"], r["붙임"]), 11), depth, pad(name, 44), flag))
    out("─" * 96)
    out("결재 건 %d · 미결재 %d · 손볼 것 %d" % (
        sum(1 for r in rows if r["kind"] == "결재건"),
        sum(1 for r in rows if r["state"] == "미결재"),
        sum(1 for r in rows if r["flags"])))
    orph = filing.orphan_work(root)
    for o in orph:
        out("⚠ 라벨 폴더 밖의 `_작업/` — %s (%s) · 진도판이 못 본다 (⓪ §8)" % (o["rel"], " · ".join(o["batons"])))
    # ★ 제출 대기 — 결재 건이 아니라 위 표에 안 나온다. 한 줄로 존재를 알린다 (⓪ §2-3)
    try:
        _sub = [r for r in filing.submits(root) if not r["done"]]
    except Exception:
        _sub = []
    if _sub:
        _soon = [r for r in _sub if r["dday"] is not None and r["dday"] <= 7]
        _late = [r for r in _sub if r["dday"] is not None and r["dday"] < 0]
        _tail = "제출 대기 %d건" % len(_sub)
        if _soon:
            _tail += " · 임박 %d건" % len(_soon)
        if _late:
            _tail += " · ★마감 지남 %d건" % len(_late)
        out(_tail + " — 자세히는 `status --due`")
    # ★ 한 번에 보는 진도판 (2026-08-22) — 폴더·대장·결재 목록 셋을 한 자리에서 본다.
    #   예전에는 `status` `milestone` `approvals` 를 따로 돌려야 어긋남이 보였다.
    _line = []
    try:
        import milestone as _M
        if _M.books(root):
            _ms = _M.scan(root)
            _kinds = {}
            for _r in _ms:
                _kinds[_r[3]] = _kinds.get(_r[3], 0) + 1
            _line.append("대장 %d권 · 어긋남 %d건%s"
                         % (len(_M.books(root)), len(_ms),
                            (" (%s)" % " · ".join("%s %d" % (k, v)
                             for k, v in sorted(_kinds.items()))) if _kinds else ""))
    except Exception as _e:                   # noqa: BLE001 — 요약이 진도판을 막지 않는다
        _line.append("대장 — 못 읽음(%s)" % _why_unread(_e))
    try:
        import registry as _R
        # ★ 2.34 — `.xls` 만 읽어, `결재 목록.md` 로 대신하는 폴더(처음 받은 사람 · 결재본 들이기 뒤)에서
        #   「결재 목록 — 못 읽음(RuntimeError)」 이 떴다. `pick` 과 같은 길(`rows` — xls, 없으면 .md)로 센다
        _rows, _src = _R.rows(root)
        if _rows:
            _done = sum(1 for _v in _rows if str(_v.get("처리현황") or "").strip() == "종료")
            _line.append("결재 목록 %d건%s" % (len(_rows), ("(종료 %d)" % _done) if _src == _R.NAME else " (%s)" % _src))
        elif os.path.isfile(_R.path(root)) or os.path.isfile(os.path.join(root, _R.MD_NAME)):
            _line.append("결재 목록 — 비어 있다")
    except Exception as _e:                   # noqa: BLE001
        _line.append("결재 목록 — 못 읽음(%s)" % _why_unread(_e))
    if _line:
        out(" · ".join(_line))
        out("   대장·결재 목록을 폴더와 맞추려면 — `milestone` (미리보기) · `milestone --apply`")
    # ★ 보관처 (2.32 · 도면 9 §8) — 보관처마다 ② 결재건 수 · 대장 어긋남(있는지만 본다 — 해시는 `mirror` 가)
    try:
        import store as _st
        for _s in _st.stores(root):
            _two = sum(1 for _r in rows if os.path.isdir(os.path.join(_s["path"], *_r["rel"].split("/"))))
            _d = _st.ledger_drift(_s)
            out("보관처 %s — ② 결재건 %d곳 · 대장 어긋남 %d%s" % (_s["name"], _two, _d, " (`mirror` 미리보기)" if _d else ""))
            if _s["kind"] == "서식":                    # 사업마다 최신 배포 판 (2.32.1)
                _last = _st.form_latest(root, _s)
                if _last:
                    out("   사업마다 최신 배포 판 — " + " · ".join(
                        "%s %s(%d종%s)" % (_b, _u["day"], len(_u["files"]), " ⚠ 파일 시각" if "⚠" in _u["src"] else "")
                        for _b, _u in sorted(_last.items())))
        for _x in _st.missing(root):                   # §11 에 적혔는데 폴더가 없다 — 조용히 빠지지 않게 (2.32.2)
            out("보관처 %s — ⚠ 폴더가 없다(`_설정.md` §11 에는 적혔다)%s" % (
                _x["name"], " · 서식 줄·`form`·「타기관 양식」이 이 보관처를 못 본다" if _x.get("kind") == "서식" else ""))
    except Exception:                                  # noqa: BLE001
        pass
    # ★ 판단 지적 반복 (2.31 · 도면 9 §7-3) — 같은 꼬리표가 둘 이상이면 규칙으로 올릴 때다 (문제 6)
    #   2.35 — 올리는 자리는 **이 폴더**다(`_설정.md` · `_사례.md`). 스킬로 올리면 한 기관의 관행이 공통 규칙이 된다
    try:
        import proof as _pf
        _tags = {}
        for r in rows:
            for x in _pf.load(r["path"]).get("fix", []):
                if x.get("layer") == "판단" and x.get("tag"):
                    _tags.setdefault(x["tag"], []).append(r["rel"])
        for _t, _w in sorted(_tags.items()):
            if len(_w) >= 2:
                out("★ 판단 지적 반복 — %s %d건 · 이 폴더의 규칙으로 올릴 것(`_설정.md` · `_사례.md`) — %s" % (
                    _t, len(_w), " · ".join(sorted(set(_w))[:3])))
    except Exception:                         # noqa: BLE001 — 진도판을 막지 않는다
        pass
    # ★ 사례 대장 (2.35) — 같은 꼬리표가 셋이면 이 폴더의 규칙으로 올릴 때다
    try:
        _cs = filing.cases(root)
        if _cs["path"]:
            out("사례 %d건 · 판례 %d건 — `%s`" % (len(_cs["가독성"]), len(_cs["판례"]), os.path.relpath(_cs["path"], root)))
            for (_k, _t), _n in sorted(_cs["tags"].items()):
                if _n >= filing.CASE_PROMOTE:
                    out("★ 같은 %s %d건 — %s · 이 폴더의 규칙으로 올릴 때다(`_설정.md`)" % ("판정" if _k == "판례" else "사례", _n, _t))
    except Exception:                         # noqa: BLE001 — 진도판을 막지 않는다
        pass
    # ★ 문서 관행 (3.0.1) — 할 일이 있을 때만 한 줄: 이사 전 폴더 · 모르는 형식 · 못 읽은 줄. 잘 돌면 조용하다
    try:
        import practice as _prc
        _pp = _prc.load(root)
        if _pp.newer:
            out("★ 문서 관행 — 절이 이 스킬이 모르는 형식(%s)이다 · 스킬을 갱신한다(그때까지 기본값으로 돈다)" % _pp.format)
        elif _pp.legacy:
            out("★ 문서 관행 — 3.0 전에 쓰던 폴더다 · 지금은 2.x 값을 확정으로 읽어 전과 같게 막는다 · `profile adopt` 로 이 폴더에 적는다")
        elif _pp.bad:
            out("★ 문서 관행 — 못 읽은 줄이 있다(%s) · `profile` 로 본다 — 그 항목은 막지 않는다" % " · ".join(k for k, _v, _w in _pp.bad[:3]))
    except Exception:                         # noqa: BLE001 — 진도판을 막지 않는다
        pass
    # ★ 세트 자신의 진도 — `_개선.md` 를 **코드가 센다** (회차 B-3).
    #   손으로 세던 동안 같은 파일이 세 번 다른 숫자를 냈다.
    out("")
    out(filing.improvements_line(root))
    return 0



def _one(rows, q, what):
    """★ 쓰기 명령은 후보가 여럿이면 **고르지 않는다.**

    2026-08-19 실측 — 「중간 평가 서류 접수 결과 보고」 한 마디에 후보가 **7곳**이었다.
    `route` 는 목록을 보여 주는데 `build`·`finish`·`approve` 는 말없이 첫 번째를 집었다.
    엉뚱한 과업에 빌드하거나 회수하면 되돌리기 어렵다 — 읽기는 첫 후보로 보여줘도 되지만
    **쓰기는 사람이 정한 뒤에 한다** (라우터 §1-1 「임의로 첫 번째를 집지 않는다」).
    """
    if not rows:
        out("못 찾았다: %r — `status` 로 목록을 본다" % q)
        return None
    if len(rows) == 1:
        return rows[0]
    # `filing.route` 는 점수순으로 준다. **1등이 홀로 1등이면 그것으로 간다** —
    # 그러지 않으면 「행사 참가 계획」(85 대 57)처럼 뚜렷한 질의도 막혀 쓸 수 없다.
    # 동점이 둘 이상일 때만 사람에게 넘긴다.
    top = rows[0].get("score", 0)
    tie = [r for r in rows if r.get("score", 0) == top]
    if len(tie) == 1:
        out("후보 %d곳 중 가장 잘 맞는 것 — %s" % (len(rows), rows[0]["rel"]))
        return rows[0]
    out("동점 후보 %d곳 — 어느 것인지 정해야 %s 를 한다. 이름을 더 준다:" % (len(tie), what))
    for r in tie[:10]:
        out("  %s" % r["rel"])
    if len(tie) > 10:
        out("  … 외 %d곳" % (len(tie) - 10))
    return None

def cmd_route(root, args):
    q = " ".join(args)
    if not q:
        out("질의가 없다 — `route 행사 참가` 처럼 과업 이름 한 마디를 준다")
        return 2
    rows = _pick(root, q)
    if not rows:
        out("못 찾았다: %r — `status` 로 목록을 본다" % q)
        return 1
    if len(rows) > 1:
        out("후보 %d곳 — 어느 것인가" % len(rows))
        for i, r in enumerate(rows[:8], 1):
            # ★ 회수된 과업을 「배턴 0/7」로 찍으면 미착수로 오독한다 — 처음부터 다시 시작하는 사고
            arc0 = filing.baton_archive(r["path"], root)
            st = "회수 ✔" if (not r["batons"]) and os.path.isdir(arc0) else "배턴 %d/%d" % (len(r["batons"]), len(baton.ORDER))
            out("  %d) %s  [%s]" % (i, r["rel"], st))
        out("")
    r = rows[0]
    _report_task(root, r)
    return 0


def _stale_line(s):
    if s["actual"] is None:
        return "%s 가 읽었다는 %s 가 지금 없다" % (s["name"], s["dep"])
    return "%s 는 %s rev %s 를 읽고 썼는데 지금은 rev %s — 옛 정보다" % (
        s["name"], s["dep"], s["recorded"], s["actual"])


def _report_task(root, r):
    task = r["path"]
    sec = filing.section_of(task)
    arc = filing.baton_archive(task, root)
    archived = (not r["batons"]) and os.path.isdir(arc)
    out("과업   %s" % r["rel"])
    out("라벨   [%s]%s" % (r["label"], "  ← 결재 건이 아니다" if r["kind"] != "결재건" else ""))
    if archived:
        out("배턴   회수 ✔ — `%s`" % os.path.relpath(arc, root))
    else:
        out("배턴   %s" % (" · ".join("%s(rev %s)" % (n, baton.info(task, n)["rev"]) for n in r["batons"]) or "없음 0/%d" % len(baton.ORDER)))
    out("산출물 공문 %d · 붙임 %d%s" % (r["공문"], r["붙임"], " · pdf %d" % r["pdf"] if r["pdf"] else ""))
    try:                                               # 증빙 ② 도착 (2.32 · 보관처가 있을 때만)
        import store
        if store.stores(root) and r["kind"] == "결재건":
            _np, _nf = store.task_evidence(root, task)
            out("증빙   ② 사람 %d · 파일 %d%s" % (_np, _nf, "" if _nf else " — 아직 없다(받으면 ② 사람 폴더에 넣고 `mirror`)"))
            for _x in store.attach_drift(root, task):
                out("       ⚠ %s" % _x)
    except Exception:                                  # noqa: BLE001
        pass
    if r["kind"] == "결재건" and r["state"] == "미결재":
        # ★ 2.29 — 레퍼런스 폴더 대신 기결재 과업의 순위표 머리만 (도면 9 §5-7). 전체는 `pick`
        try:
            c = filing.candidates(task, root, marks=0, year_zip=0, sha=False)
        except Exception as e:                  # noqa: BLE001 — 보고가 죽으면 구간 안내가 사라진다
            c = None
            out("기준본 후보  (못 셌다 — %s) → `pick`" % type(e).__name__)
        if c is not None:
            for kind in ("공문", "붙임"):
                xs = [x for x in c["rows"] if x["kind"] == kind]
                if xs:
                    x = xs[0]
                    yn, _t, _s = filing.cand_line(x)
                    out("기준본 후보 %s %d순위 — %s %s · 후보 %d건" % (kind, x["rank"], yn, x["rel"], len(xs)))
                else:
                    out("기준본 후보 %s — 기결재 과업 어디에도 없다 → 기본 골격 %s [② §1-2 · ㉞]"
                        % (kind, filing.skeleton_dirs().get(kind, "없음")))
            cp = os.path.join(task, baton.WORK, filing.CANDS)
            out("            %s" % ("`_작업/2-후보.txt` 있음 — 원고를 고쳤으면 `pick` 을 다시" if os.path.isfile(cp)
                                   else "`pick` 을 돌려 `_작업/2-후보.txt` 를 남긴다 (게이트 ②)"))
    if r["stale"]:
        out("")
        out("★ 배턴 어긋남 — 어긋난 단계부터 다시 (⓪ §8-2)")
        for s in r["stale"]:
            out("   %s %s" % (MARK[False] if s["level"] == "error" else "⚠", _stale_line(s)))
    out("")
    if archived:
        out("→ 흐름이 끝나 배턴을 회수한 과업이다 — 산출물만 남아 있는 것이 정상.")
        out("  반려·수정으로 다시 손대려면 먼저 — reopen \"<과업>\" (배턴이 되돌아온다)")
    # ★ 3.1 — 원고가 있는데 기준본 대조가 덜 됐으면 어느 구간이든 먼저 알린다(원고가 생기면 「제작」으로 넘어가 시작 줄이 안 보인다)
    if not archived and os.path.isfile(baton.path(task, "1-원고.md")) and filing._since(task, "1-원고.md", "3.1"):
        _b31r = filing.judge_구성(task)[0]
        if _b31r:
            out("⛔ 원고가 기준본을 읽고 쓴 것이 아니다 — %s" % _b31r[0][:120])
            out("   `study \"%s\"` → 원고 「기준본에서 읽은 것」·「구성 대조」 → 사용자 확인. 그 전에는 `confirm`·`build` 가 멈춘다 (① §0-3)"
                % r["rel"].split("/")[-1][:40])
        else:
            import proof as _pf2
            if _pf2.confirm_state(task)[0] == "없음" and filing.verify_a_state(task) != "됨":
                out("⛔ 원고를 사용자에게 보이기 전에 — ⑤ⓐ 원고 검사 `verify \"%s\"` 를 지금 원고로 돌린다. 걸린 것을 함께 보이고 `confirm` (안 돌리면 confirm 이 멈춘다)"
                    % r["rel"].split("/")[-1][:40])
    if archived:
        pass
    elif sec["next"]:
        out("→ 이번 세션은 「%s」 구간 — %s" % (sec["next"]["key"], sec["next"]["skills"]))
        if sec["next"]["key"] == "시작":
            # ★ 3.1 — 시작 구간의 순서와 지금 어디까지 왔나. 건너뛰면 게이트 ①·confirm·build 가 막는다
            import proof as _pf
            _q1 = r["rel"].split("/")[-1][:40]
            _has_st = os.path.isfile(baton.path(task, filing.STUDY))
            _has_wk = os.path.isfile(baton.path(task, "1-원고.md"))
            _b31 = filing.judge_구성(task)[0] if (_has_st and _has_wk) else ["-"]
            _cst = _pf.confirm_state(task)[0] if _has_wk else "없음"
            _vas = filing.verify_a_state(task) if _has_wk else "없음"
            out("  순서 — ① `study \"%s\"` → `_작업/%s` 를 끝까지 읽는다(구성·분량·쓰는 방식)" % (_q1, filing.STUDY))
            out("         ② 원고 `1-원고.md` — 「기준본에서 읽은 것」·「구성 대조」·「읽는 사람」 절 (① §0-2·§0-3)")
            out("         ③ ⑤ⓐ 원고 검사 `verify \"%s\"`   ④ 원고 · 구성 대조 · ⓐ 에 걸린 것을 사용자에게 보이고 → `confirm`" % _q1)
            out("  지금 — 기준본 읽기 %s · 원고 %s · 구성 대조 %s · ⑤ⓐ 원고 검사 %s · 사용자 확인 %s"
                % ("✅" if _has_st else "❌", "✅" if _has_wk else "❌",
                   "✅" if not _b31 else "❌", "✅" if _vas == "됨" else ("⚠ 원고가 바뀌었다" if _vas == "옛 원고" else "❌"),
                   "✅" if _cst in ("확인", "생략") else ("⚠ 확인 뒤 바뀜" if _cst == "확인 뒤 바뀜" else "❌")))
            out("  (건너뛰면 — 게이트 ① · `confirm` · `build` 가 막는다)")
            # ★ 내용 조사 (2026-11-08) — 새 결재건이면 원고 전에 판단한다. 코드가 근거를 찍어 준다
            _h = filing.research_hint(task)
            out("  내용 조사 — %s · %s%s" % (_h["need"], _h["why"],
                "  → `research <과업>` (① §0-1)" if _h["need"] == "권장" else ""))
            if _h["need"] in ("권장", "판단", "이미 함"):
                out("     육하원칙·단계 배치 — %s" % filing.doc_path("ref-sources.md"))
        # ★ 어느 문서를 읽을지 **코드가 경로로 말한다.** 기억으로 고르면 틀린다 (_개선 #183)
        # ★ 2.30 — 역할로 나눠 찍는다: 메인이 읽을 것 · 편집에 맡길 것 · 서브에이전트가 없을 때 (SKILL §2-3)
        _sec = sec["next"]
        out("  메인이 읽어라 —")
        for _d in _sec.get("main") or _sec.get("docs", []):
            out("     %s" % filing.doc_path(_d))
        if _sec.get("editor"):
            _q = r["rel"].split("/")[-1][:40]
            if _sec["key"] == "제작":
                import proof as _pfc
                _cs = _pfc.confirm_state(task)[0]
                out("  메인이 먼저 — `pick` → `2-판단.md` 「기준」 표%s" % (
                    " (원고 확인은 받았다 — 다시 받지 않는다)" if _cs in ("확인", "생략") else
                    " → 확인 뒤 바뀐 원고를 사용자에게 보이고 `confirm`" if _cs == "확인 뒤 바뀜" else
                    " → 원고를 사용자에게 보이고 `confirm`"))
            out("  편집에 맡긴다 — `dispatch \"%s\" editor` → 찍힌 한 줄을 **새 에이전트**에(fork 아님). 편집이 읽을 문서는 지시문에 들어 있다" % _q)
            out("  서브에이전트가 없으면 — 이 세션이 읽는다(옛 길) —")
            for _d in [x for x in _sec.get("docs", []) if x not in (_sec.get("main") or [])]:
                out("     %s" % filing.doc_path(_d))
        out("  끝나면 남길 배턴 — %s" % " · ".join(_sec["batons"]))
        out("  근거 — 배턴이 %s" % (r["step"] if r["batons"] else "하나도 없음"))
    else:
        # ★ 2.30.2 — 배턴이 다 있어도 다른 게이트가 막고 있을 수 있다(2.30.1 시험: ⑦ 만 찍었는데 게이트는 ❌ 6).
        #   남은 것을 ⑦ 하나로 줄이지 않는다 — 게이트가 막는 단계를 먼저 다 보인다
        _g = filing.gate(task)
        _other = [(x["stage"], x["bad"]) for x in _g["gates"] if x["bad"] and x["baton"] != filing.READER]
        _stale = [s_ for s_ in _g.get("stale", []) if s_.get("level") == "error"]
        _n = sum(len(b_) for _, b_ in _other) + len(_stale)
        _ok7, _b7, _w7 = filing.gate_7_독자(task)
        if _n:
            out("→ 배턴 %d종이 다 있지만 게이트에 ❌ %d건이 남았다 — 이것부터 (`gate \"%s\"` 가 전부 보인다)"
                % (len(baton.ORDER), _n, r["rel"].split("/")[-1][:40]))
            for _st, _b in _other:
                out("  %s ❌ %d — %s" % (_st, len(_b), _b[0][:140]))
            if _stale:
                out("  낡음 ❌ %d — %s" % (len(_stale), _stale_line(_stale[0])[:140]))
            if not _ok7:
                out("  그다음 — ⑦ 독자 확인 (`dispatch … reader` · ⑤ §6)")
        elif os.path.isfile(baton.path(task, filing.READER)) and _ok7:
            out("→ 배턴 %d종과 독자 확인이 다 있다. `gate` 로 통과 조건을 본다 (⑥ 렌더 이미지는 눈으로 본다)" % len(baton.ORDER))
            if (filing.parse_label(os.path.basename(task)) or {}).get("state") == "미결재":
                out("  결재를 기다리는 과업이다 — 이 과업의 결재·반려 소식만 묻는다 (SKILL §4)")
        else:
            _q = r["rel"].split("/")[-1][:40]
            out("→ 배턴 %d종이 다 있다. 남은 것 — ⑦ 독자 확인 (⑤ §6)" % len(baton.ORDER))
            out("  `dispatch \"%s\" reader` → 찍힌 한 줄을 **새 에이전트**에(fork 아님 · 쪽 이미지만 본다)" % _q)
            out("  → 독자가 「독자 답」을 쓰면 메인이 「대조」 표를 판정 → `gate` (영수증 「통과」)")
            for _x in (_b7 or _w7)[:2]:
                out("     · %s" % _x)
    out("")
    out("판정할 수 없는 것(결재·반려 소식 · 자료)은 신호가 있을 때 그 부분만 묻는다 (SKILL §4)")
    out("「계속·진행해·다시」 = 다음 할 일을 하라는 뜻 — 게이트·검사 생략 지시가 아니다")


def cmd_start(root, args):
    q = " ".join(args)
    rows = _pick(root, q)
    r0 = _one(rows, q, "`start`")
    if r0 is None:
        return 1
    r = rows[0]
    task = r["path"]
    baton.ensure(task)
    added = baton.sync(task)
    if added:
        out("기존 배턴 %d종을 색인에 올렸다 — %s" % (len(added), " · ".join(added)))
    if not os.path.isfile(baton.path(task, "0-공간.md")):
        body = "\n".join([
            "# 0-공간",
            "",
            "- 과업 폴더 : `%s`" % r["rel"],
            "- 구성 유형 : (공문 N + 붙임문서 N — 채운다)",
            "- 기준본    : 원고 뒤 `pick` → `2-판단.md` 「기준」 절",
            "- 라벨 상태 : `[%s]`" % r["label"],
            "- 선행 결재 : (「1. 관련」에 넣을 것 — ⓪ §6-2·§6-4)",
            "",
        ])
        baton.write(task, "0-공간.md", body, note="라우터 생성")
        out("`_작업/0-공간.md` 를 만들었다 — 구성 유형·선행 결재를 채운다")
    out("")
    fresh = [x for x in filing.progress(root) if x["rel"] == r["rel"]]
    _report_task(root, fresh[0] if fresh else r)
    return 0


def cmd_pick(root, args):
    """기준본 후보 — 작업 루트의 **기결재 과업**에서 순위표를 찍고 `_작업/2-후보.txt` 를 남긴다 (도면 9 §5).

    0 상위 결재 · 1 같은 사업(라벨+차수)·같은 계열 · 2 같은 사업·같은 유형 · 3 차수 공통 · 4 다른 차수 · 5 다른 사업.
    같은 순위는 (결재 연도, 문서번호) 큰 것부터 — 연도는 결재 목록(`기안한문서.xls` · `결재 목록.md`)이 정본.
    레퍼런스 폴더는 더 찾지 않는다 — 손으로 채우는 표본은 멈춘다(도면 9 §3-7).
    lxml 없이 돈다 — 파일명 + zip 문자열 계량.
    """
    q = " ".join(a for a in args if a not in ("--all", "--보기"))
    show_all = "--all" in args
    look_only = "--보기" in args        # ★ 2.33.1 — 순위표만 보고 `2-후보.txt` 는 남기지 않는다(점검 도구가 과업 파일을 건드리지 않게)
    if not q:
        out("사용 — pick <질의> [--all] [--보기]")
        return 2
    rows = _pick(root, q)
    if not rows:
        out("못 찾았다: %r — `status` 로 목록을 본다" % q)
        return 1
    if len(rows) > 1:                     # route 와 같은 예절 — 임의로 첫 후보를 집지 않는다
        out("후보 %d곳 — 첫 번째 기준으로 보여준다. 다른 과업이면 이름을 더 준다" % len(rows))
        for i, r in enumerate(rows[:8], 1):
            out("  %d) %s" % (i, r["rel"]))
        out("")
    r0 = rows[0]
    task = r0["path"]
    c = filing.candidates(task, root)
    me = c["me"]
    out("과업   %s" % r0["rel"])
    out("사업   %s %s   유형 %s   계열 「%s」" % (me["label"] or "?", me["chasu"],
                                              " · ".join(sorted(me["types"])), me["series"]))
    out("결재 목록  %s" % (("%s ✔" % c["registry"]) if c["registry"] else
                         "없음 — 연도는 결재란 결재일, 그것도 없으면 「연도?」 (%s)" % (c.get("registry_why") or "")[:60]))
    if not c["upper"] and r0.get("seq") and "-" in (r0.get("seq") or ""):
        out("상위 결재  ⚠ 하위 결재인데 기결재 상위 폴더를 못 찾았다 — 상위가 아직 미결재인가")
    shown = 0
    style = filing.style_candidates(task, root, c)
    tr = filing.tiers(c, style)
    out("단계   공문 %s단계 · 붙임 %s단계   (① 복제 · ② 서식 입히기 — 기관의 다른 결재본 모양 · ③ 서식 입히기 — 기본 골격)"
        % (filing.TIER_MARK[tr["공문"]], filing.TIER_MARK[tr["붙임"]]))
    for kind in ("공문", "붙임"):
        xs = [x for x in c["rows"] if x["kind"] == kind]
        out("")
        out("── %s 후보 %d건 — %s단계 %s" % (kind, len(xs), filing.TIER_MARK[tr[kind]], filing.TIER_NOTE[tr[kind]]))
        if tr[kind] == 2:
            out("  서식 후보 — 겉모습만 빌린다. 글·구성은 원고에서 (BUILDS 에 compose=\"<원고 절 머리>\" · ④ §2.1)")
            for x in style.get(kind, []):
                out("    서식  %s  %s  [%s]" % (pad("%s·%s" % (x["year"] or "연도?", x["no"] or "번호 없음"), 15),
                                            x["rel"], x["fp"] or "지문 안 잼"))
        elif tr[kind] == 3:
            sk = filing.skeleton_dirs().get(kind)
            out("  기관 결재본이 없다 → 기본 골격 %s 에 서식 입히기  [결재본을 `bring` 으로 들이면 ①② · ㉞]" % (sk or "없음"))
        if not xs:
            continue
        out("  순위  %s %s 문단 표   경로" % (pad("연도·번호", 15), pad("표시", 18)))
        for x in (xs if show_all else xs[:10]):
            yn, tags, size = filing.cand_line(x)
            out("  %2d    %s %s %s   %s" % (x["rank"], pad(yn, 15), pad(tags, 18), size, x["rel"]))
            shown += 1
        if len(xs) > 10 and not show_all:
            out("  … 외 %d건 (%s)" % (len(xs) - 10, "`--all` 로 전부 — `--보기` 라 `2-후보.txt` 는 쓰지 않는다" if look_only
                                     else "`--all` · 전체는 `_작업/2-후보.txt`"))
    out("")
    for rk in sorted({x["rank"] for x in c["rows"]}):
        out("  %d순위 — %s" % (rk, filing.RANK_NOTE.get(rk, "")))
    if any(x.get("form") and not x.get("foreign") for x in c["rows"][:20]):
        out("  양식? — 붙임 이름에 양식·서식·신청서 낱말. 남이 만든 양식을 채운 것일 수 있다 → 고르면 ref-catalog §7-2 대조를 사유 칸에")
    fx = [x for x in c["rows"][:20] if x.get("foreign")]
    if fx:
        out("  타기관 양식 — 서식 보관처 대장에 같은 지문이 있다(%s). 기준본으로 고르지 않는다 — 빈 양식은 `form` 으로 받는다"
            % " · ".join(sorted({x["foreign"] for x in fx})))
    if any((x.get("marks") or {}).get("approved") for x in c["rows"]):
        out("  결재란有 — 시스템에서 받은 실제 결재본. 기준본으로 가장 믿을 만하다. 복제원이면 결재란·생산등록번호 표를 「지울 것」에")
    if look_only:
        out("")
        out("(--보기 — `2-후보.txt` 는 남기지 않았다)")
    elif r0.get("state") == "미결재" and r0.get("kind") == "결재건":
        p = filing.write_candidates(task, root, c, style=style)
        out("")
        out("남김 — `%s`" % os.path.relpath(p, root))
    out("")
    out("기준본은 0순위(있으면)·1순위를 쓴다. 다른 것을 쓰면 `2-판단.md` 「기준」 표의 **그 행 사유 칸**에 적는다 (게이트 ② · ② §4-5).")
    out("원고(`1-원고.md`)를 고친 뒤에는 `pick` 을 다시 돌린다 — 게이트가 원고 rev 를 맞대어 본다.")
    return 0


def cmd_gate(root, args):
    q = " ".join(args)
    rows = _pick(root, q, open_only=False) if q else filing.progress(root)
    if not rows:
        out("못 찾았다: %r" % q)
        return 1
    rows = rows[:1] if q else [r for r in rows if r["batons"]]
    bad_total = 0
    bad7, g = 0, None
    for r in rows:
        g = filing.gate(r["path"])
        out("── %s" % r["rel"])
        for x in g["gates"]:
            if not x["exists"] and not x["bad"]:
                continue
            out("  %s %-8s %s" % (MARK[x["ok"]], x["stage"], x["baton"]))
            for b in x["bad"]:
                out("        ❌ %s" % b)
                bad_total += 1
                if x["baton"] == filing.READER:
                    bad7 += 1
            for w in x["warn"]:
                out("        ⚠ %s" % w)
        for s in g["stale"]:
            out("  %s %s" % (MARK[False] if s["level"] == "error" else "⚠", _stale_line(s)))
            if s["level"] == "error":
                bad_total += 1
        for name, why in g.get("janjae", []):
            out("  ⚠ 부산물 %s — %s" % (name, why))
        import proof
        _dis = proof.disclosures(r["path"])
        if _dis:
            out("  ── 건너뛴 것 · 사용자 예외 (사용자에게 그대로 보인다)")
            for d in _dis:
                out("     · %s" % d)
        out("  🙍 %s" % g["human"])
        # ★ 다음 한 줄 (2026-08-22) — 게이트가 「어디까지」만 말하고 「그래서 다음은」을
        #   말하지 않아, 구간 하나 끝내고 **결재 건이 준비되지 않은 채로 끝나는** 일이 잦았다.
        #   판정은 이미 route 가 한다 — 게이트가 그 답을 끝줄로 옮겨 준다.
        if g.get("rel"):
            out("  ▶ 다음 — `route \"%s\"` 가 이번에 할 구간을 지목한다"
                % g["rel"].split("/")[-1][:34])
        out("")
    if bad_total:
        out("⛔ 아직 결재 건이 준비되지 않았다 — 위 ❌ %d건을 지우기 전에는 「됐습니다」가 아니다." % bad_total)
        out("   이번 세션 구간이 끝났으면, **무엇이 남았고 다음 구간이 무엇인지** 사용자에게 그대로 전한다.")
        # ★ 2026-11-09 — 긴 세션 끝에 모델이 ❌ 9건을 「세 가지 남았다」로 줄여 전했다(어사이드 실측). 수를 박아 둔다
        out("   ★ 줄이지 않는다 — 사용자에게 전하는 「남은 것」은 위 ❌ %d건과 수가 같아야 한다 (묶어도 건수는 밝힌다)" % bad_total)
    if q and rows:
        # ★ 영수증 (2026-11-08) — 「됐습니다」라고 말할 때 이 줄을 그대로 붙인다. 없으면 게이트를 안 돌린 것이다
        # ★ 2.30 — 영수증 둘. 「서식 통과」(①~⑥ · 독자 확인 남음)와 「통과」(①~⑦). 「됐습니다」에는 「통과」만
        import proof
        task0 = rows[0]["path"]
        form_only = bool(bad_total) and bad_total == bad7
        line = proof.receipt(task0, not bad_total, bad_total, form_only=form_only)
        _r7 = [x for x in (g or {}).get("gates", []) if x["baton"] == filing.READER]
        if not bad_total and _r7 and not _r7[0]["exists"]:
            line += " · 독자 확인 없음(2.30 전 원고라 막지 않았다)"
        out("")
        out(line)
        if form_only:
            out("   「서식 통과」는 편집이 끝났다는 보고다 — 결재 건이 준비된 것은 아니다. 「됐습니다」는 「통과」에만")
        if not bad_total or form_only:
            # 장부 — 2.31 의 재빌드 셈이 「서식 통과 뒤」의 빌드를 센다. 같은 영수증은 두 번 적지 않는다
            fps_ = {r_: proof.cfp(os.path.join(task0, r_)) for r_ in proof.finals(task0)}
            kind = "통과" if not bad_total else "서식 통과"
            last = proof.last(task0, "receipt")
            if not last or last.get("kind") != kind or last.get("fps") != fps_:
                proof.add(task0, "receipt", {"kind": kind, "fps": fps_,
                                             "judge_rev": baton.info(task0, "2-판단.md").get("rev"),
                                             "judge_key": proof.judge_key(task0)})
    return 1 if bad_total else 0


def cmd_baton(root, args):
    if not args:
        out("사용 — baton <질의> [sync|record <배턴>|revert <배턴> [사유]|invalidate <배턴> [사유]]")
        return 2
    sub = None
    for i, a in enumerate(args):
        if a in ("sync", "record", "revert", "invalidate", "show"):
            sub, q, rest = a, " ".join(args[:i]), args[i + 1:]
            break
    if sub is None:
        sub, q, rest = "show", " ".join(args), []
    rows = _pick(root, q, open_only=False)
    if _one(rows, q, "`baton`") is None:
        return 1
    task = rows[0]["path"]
    out("과업 %s" % rows[0]["rel"])
    if sub == "show":
        for i in baton.survey(task):
            out("  %s %s %s %s" % (
                "✅" if i["exists"] else "  ", pad(i["name"], 15), pad(i["stage"], 30),
                ("rev %s · %s%s" % (i["rev"], i["date"], (" · " + i["note"]) if i["note"] else "")) if i["exists"] else ""))
        st = baton.stale(task)
        for s in st:
            out("  %s %s" % (MARK[False] if s["level"] == "error" else "⚠", _stale_line(s)))
        n = baton.nxt(task)
        out("  다음 배턴 — %s (%s)" % (n, baton.STAGE[n]) if n else "  %d종 전부 있음" % len(baton.ORDER))
        return 1 if any(s["level"] == "error" for s in st) else 0
    if sub == "sync":
        a = baton.sync(task)
        out("색인에 올림 %d종 — %s" % (len(a), " · ".join(a) or "없음"))
        return 0
    if not rest:
        out("배턴 이름이 필요하다 — %s" % " · ".join(baton.ORDER))
        return 2
    name, reason = rest[0], " ".join(rest[1:])
    if sub == "record":
        i = baton.record(task, name, note=reason)
        out("기록 — %s rev %d%s" % (name, i["rev"], (" · " + reason) if reason else ""))
        return 0
    if sub == "invalidate":
        mv = baton.invalidate(task, name, reason)
        out("_구/ 로 밀어냄 %d종 — %s" % (len(mv), " · ".join(m[0] for m in mv) or "없음"))
        _report_after(root, rows[0]["rel"])
        return 0
    if sub == "revert":
        r = baton.revert(task, name, reason)
        out("복귀 — %s rev %s · 무효화 %d종 %s" % (
            r["to"], r["rev"], len(r["moved"]), " · ".join(m[0] for m in r["moved"])))
        out("폴더 라벨은 그대로 둔다 — 반려는 결재가 난 것이 아니다")
        _report_after(root, rows[0]["rel"])
        return 0
    return 2


def _report_after(root, rel):
    """되돌린 **뒤** 진도를 다시 읽어 `route` 보고를 붙인다 — 이번 구간·읽을 문서·남길 배턴 (도면 9 §5-6).

    ★ 되돌리기 전의 행을 넘기면 옛 배턴 목록이 찍힌다 — 그래서 `cmd_start` 처럼 다시 읽는다.
    """
    fresh = [x for x in filing.progress(root) if x["rel"] == rel]
    if fresh:
        out("")
        _report_task(root, fresh[0])


# ── 역할 셋 — 지시 · 받음 · 독자 답 (2.30 · 도면 9 §6-3·§6-4) ─────────────────────
ROLES = {"editor": ("편집", "agent-editor.md"), "reader": ("독자", "agent-reader.md")}


def _doc_list(names):
    return "\n".join("- `%s`" % filing.doc_path(n) for n in names)


def _reader_view(task):
    """독자에게 줄 것 — (설명, [경로…]). 쪽 이미지가 다 있으면 이미지, 아니면 읽기 지도 글(렌더 없는 환경)."""
    import proof
    import render
    fs = proof.judged(task)                           # 수신 사본은 독자에게 주지 않는다 (2.30.2)
    imgs, missing = [], []
    for r_ in fs:
        lab, ps = render.page_images(task, os.path.basename(r_))
        if ps:
            imgs += ps
        else:
            missing.append(r_)
    if fs and not missing:
        return "쪽 이미지 %d장" % len(imgs), imgs
    return None, missing


def _readmaps(task, n, files):
    """쪽 이미지가 없을 때 — 산출물마다 **독자용 전문**을 `_작업/_지시/reader-{n}-글-{k}.txt` 로 (`readmap.py --full`).

    ★ 2.30.1 실폴더 시험 — `capture_output` 를 `_enc.RUN` 과 겹쳐 넘겨 호출이 늘 죽었고, 지도 파일에는 오류 한 줄만
      남았다(독자 첫 회가 무효). 그리고 지도(배치 요약)는 문단을 자르고 표 칸을 안 보여 없는 멈칫을 만들었다.
      → 호출을 고치고, 전문을 준다. 글이 비거나 오류면 독자에게 넘기지 않고 멈춘다(`dispatch` 가 본다).
    """
    import subprocess
    import _enc
    out_, bad = [], []
    for k, r_ in enumerate(files, 1):
        p = os.path.join(task, baton.WORK, "_지시", "reader-%d-글-%d.txt" % (n, k))
        try:
            res = subprocess.run([sys.executable, os.path.join(HERE, "readmap.py"), os.path.join(task, r_), "--full"],
                                 env=_enc.env(), timeout=120, **_enc.RUN)
            txt = _enc.text(res.stdout) if res.returncode == 0 else ""
            if res.returncode != 0:
                err = (_enc.text(res.stderr) or "").strip().splitlines()
                bad.append("%s — %s" % (r_, err[-1] if err else "exit %d" % res.returncode))
        except Exception as e:                        # noqa: BLE001
            txt = ""
            bad.append("%s — %s" % (r_, e))
        if txt.strip() and len(txt.strip().splitlines()) < 3:
            bad.append("%s — 글이 거의 없다" % r_)
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("# %s\n\n%s" % (r_, txt or "(글을 못 옮겼다)"))
        out_.append(p)
    return out_, bad


def cmd_dispatch(root, args):
    """지시 — dispatch <과업> editor|reader [--note "<말>"] (2.30 · SKILL §2-3).

    지시문을 `_작업/_지시/{역할}-{n}.md` 로 쓰고, 에이전트에 넘길 **한 줄**을 찍는다. 장부에 지시문 지문을 남긴다.
    메인은 그 한 줄을 고치지 않고 **새 에이전트**(fork 아님)에 넘긴다 — 에이전트의 첫 일은 `ack` 다.
    """
    import proof
    a, note = list(args), ""
    if "--note" in a:
        i = a.index("--note"); note = a[i + 1] if i + 1 < len(a) else ""; del a[i:i + 2]
    trial = "--시험" in a
    a = [x for x in a if x != "--시험"]
    if len(a) < 2 or a[-1] not in ROLES:
        out("사용 — dispatch <과업> editor|reader [--note \"<말>\"] [--시험]"); return 2
    role = a[-1]
    task, rel_ = _task1(root, a[:-1], "`dispatch`")
    if not task:
        return 1
    # ★ 2.30.2 — 기결재 과업에 `_작업/` 을 새로 만들지 않는다(잠금 5 · 배턴을 회수한 결재 폴더). 2.30.1 실폴더 시험에서
    #   기결재 4건에 독자 확인을 돌리자 회수한 폴더마다 `_작업/` 이 다시 생겼다. 시험으로 돌릴 때만 `--시험`
    _lab = filing.parse_label(os.path.basename(os.path.normpath(task))) or {}
    if _lab.get("state") == "기결재" and not os.path.isdir(os.path.join(task, baton.WORK)):
        if not trial:
            out("❌ 기결재 과업이다 — 결재 폴더에 `_작업/` 을 새로 만들지 않는다 (잠금 5).")
            out("   독자 확인을 시험으로 돌리려면 `--시험` 을 붙인다 — 끝나면 `tidy --apply` 로 `_작업/` 을 회수한다")
            return 1
        out("ⓘ 기결재 과업에서 시험으로 돈다 — 끝나면 `tidy --apply` 로 `_작업/` 을 회수한다 (결재본 파일은 건드리지 않는다)")
    label, tmpl = ROLES[role]
    tp = filing.doc_path(tmpl)
    if not os.path.isfile(tp):
        out("❌ 지시문 틀이 없다 — %s" % tp); return 1
    n = len([x for x in proof.load(task).get("dispatch", []) if x.get("role") == role]) + 1
    wd = os.path.join(task, baton.WORK, "_지시")
    os.makedirs(wd, exist_ok=True)
    dp = os.path.join(wd, "%s-%d.md" % (role, n))
    cli_ = os.path.join(HERE, "cli.py")
    q = os.path.basename(task)
    vals = {"과업": q, "과업_경로": task, "작업루트": os.path.abspath(root), "회차": str(n), "지시문": dp,
            "명령": 'python3 "%s" --root "%s"' % (cli_, os.path.abspath(root)), "메모": note or "(없음)",
            "스킬": os.path.dirname(HERE)}
    if role == "editor":
        docs = []
        for sec in filing.SECTIONS:
            for d in sec.get("editor", []):
                if d != tmpl and d not in docs:
                    docs.append(d)
        vals["읽을 문서"] = _doc_list(docs)
        vals["남길 배턴"] = " · ".join(b for sec in filing.SECTIONS[1:] for b in sec["batons"])
        # ★ 2.31 — 지난 편집 지시 뒤에 들어온 문구·서식 지적을 **사용자 말 그대로** 싣는다(고칠 자리만 · 도면 9 §7-1)
        _j = proof.load(task)
        _last = max([i_ for i_, x in enumerate(_j.get("dispatch", [])) if x.get("role") == "editor"] or [-1])
        _since_ts = _j["dispatch"][_last].get("ts", "") if _last >= 0 else ""
        _fx = [x for x in _j.get("fix", []) if x.get("layer") in ("문구", "서식") and x.get("ts", "") > _since_ts]
        if _fx:
            vals["메모"] = (note + "\n\n" if note else "") + "사용자 지적 — **그 자리만** 고친다(사용자 말 그대로):\n" + \
                "\n".join("- 「%s」 (%s 층%s)" % (x.get("words"), x.get("layer"), (" · " + x["file"]) if x.get("file") else "")
                          for x in _fx)
    else:
        view, paths = _reader_view(task)
        if view is None:
            if not paths and not proof.judged(task):
                out("❌ 산출물이 없다 — 독자에게 보일 것이 없다. 편집을 먼저 끝낸다"); return 1
            no_img = paths if paths else proof.judged(task)
            paths, bad_ = _readmaps(task, n, no_img)
            if bad_:
                out("❌ 독자에게 줄 글을 못 만들었다 — %s" % " · ".join(map(str, bad_)))
                out("   쪽 이미지로 가려면 먼저 `render \"%s\"` (한글이 있는 컴퓨터에서)" % os.path.basename(task))
                return 1
            # ★ 「렌더 없는 환경」이라고 단정하지 않는다 — 한글이 있어도 `render` 를 안 돌렸으면 이미지가 없다 (2.30.1 시험)
            view = "문서 글 %d개 (쪽 이미지가 없다 — `render` 를 안 돌렸거나 한글이 없다 · 문단·표 칸 글자를 다 옮겼다)" % len(paths)
            out("ⓘ 쪽 이미지가 없는 산출물 %d개 — 글로 준다. 이미지로 주려면 `render` 뒤에 `dispatch … reader` 를 다시" % len(no_img))
        vals["보는 것"] = view
        vals["볼 파일"] = "\n".join("- `%s`" % p for p in paths)
        rp = baton.path(task, filing.READER)
        if os.path.isfile(rp):                       # 옛 답은 지우지 않고 밀어낸다
            old = os.path.join(task, baton.WORK, baton.OLD, "7-독자_reader-%d.md" % (n - 1))
            os.makedirs(os.path.dirname(old), exist_ok=True)
            os.replace(rp, old)
        kv, _e = filing.judge_who(baton.read(task, "1-원고.md") or "")
        with io.open(rp, "w", encoding="utf-8", newline="\n") as f:
            f.write(filing.reader_skeleton(task, n, view, kv))
        # ★ 독자는 `7-독자.md` 를 보지 않는다 — 「대조」 절에 원고 답안이 있다(2.30.1 시험에서 독자가 스스로 알렸다).
        #   독자는 제 답 파일에만 쓰고, 게이트가 그 답을 `7-독자.md` 로 옮긴다(`filing.sync_reader_answers`).
        ap = filing.reader_answer_path(task, n)
        with io.open(ap, "w", encoding="utf-8", newline="\n") as f:
            f.write(filing.reader_answer_skeleton(n))
        vals["독자 파일"] = ap
    # 틀 머리의 설명 주석(「이 파일을 직접 읽고 일하지 않는다」)은 지시문에 싣지 않는다 — 받는 쪽이 헷갈린다
    body = filing.fill(re.sub(r"^\s*<!--.*?-->\s*", "", io.open(tp, encoding="utf-8").read(), count=1, flags=re.S), vals)
    with io.open(dp, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    fps_ = {r_: proof.cfp(os.path.join(task, r_)) for r_ in proof.finals(task)}
    proof.add(task, "dispatch", {"role": role, "n": n, "file": proof.rel(task, dp), "sha": proof.sha16(dp), "fps": fps_})
    out("지시문 — %s (%s %d회차)" % (proof.rel(task, dp), label, n))
    if role == "reader":
        out("독자 답 파일 — %s (독자가 여기에만 쓴다 · `%s` 은 독자에게 주지 않는다 — 원고 답안이 있다)"
            % (proof.rel(task, vals["독자 파일"]), filing.READER))
        out("독자가 볼 것 — %s" % vals["보는 것"])
    out("")
    _pa = filing.plugin_agent(role)
    if _pa:
        # ★ 플러그인이 정의한 에이전트 — 도구를 좁혀 두었다(독자는 Read·Write·Bash · 둘 다 다른 에이전트·스킬을 부르지 못한다) (2.33)
        out("★ 에이전트 종류 — **`%s`** (플러그인 정의). 그런 에이전트가 없다고 나오면(claude.ai 대화 등) 새 일반 에이전트로" % _pa)
    out("★ **새 에이전트**로 띄운다 — fork 아님. fork 는 메인의 대화를 물려받아 %s" %
        ("원고를 이미 안다(독자 확인이 무너진다)" if role == "reader" else "메인 컨텍스트가 그대로 실려 간다"))
    out("★ 아래 한 줄만 **고치지 않고** 넘긴다 — 지시를 풀어 쓰거나 덧붙이지 않는다(ack 가 지문으로 맞춘다)")
    out("")
    out("  「%s」 를 읽고 그대로 한다. 첫 일로 `python3 \"%s\" --root \"%s\" ack \"%s\" %s` 를 돌린다."
        " 명령은 작업 폴더가 있는 이 컴퓨터에서 돌린다(다른 가상머신이 아니라)." % (dp, cli_, os.path.abspath(root), q, role))
    out("  ※ 에이전트가 다른 자리(코워크 가상머신 등)에서 돌면 경로가 안 맞거나 장부 시각이 어긋난다 — 메인과 같은 자리에서 띄운다")
    if role == "reader":
        out("")
        out("서브에이전트가 없으면 — 새 대화에 지시문 파일과 위 「볼 파일」만 올린다(작업 폴더는 연결하지 않는다).")
        out("  답을 받아 오면 — `answer \"%s\"` (표준입력으로 붙여 넣는다) · 게이트가 「사용자가 옮김」으로 보인다" % q)
    return 0


def cmd_ack(root, args):
    """받음 — ack <과업> editor|reader. 에이전트의 첫 일. 받은 지시문이 dispatch 때와 같은지 장부에 남긴다."""
    import proof
    if len(args) < 2 or args[-1] not in ROLES:
        out("사용 — ack <과업> editor|reader"); return 2
    role = args[-1]
    task, rel_ = _task1(root, args[:-1], "`ack`")
    if not task:
        return 1
    d = proof.last(task, "dispatch", role)
    if not d:
        out("❌ %s 지시가 없다 — 메인이 `dispatch <과업> %s` 를 먼저 한다" % (ROLES[role][0], role)); return 1
    p = os.path.join(task, d["file"])
    sha = proof.sha16(p) if os.path.isfile(p) else None
    ok = sha == d.get("sha")
    proof.add(task, "ack", {"role": role, "n": d.get("n"), "sha": sha, "ok": ok})
    if not ok:
        out("❌ 지시문이 dispatch 때와 다르다 — %s. 메인에게 보고하고 멈춘다 (지시문을 고쳐 넘기면 안 된다)" % d["file"])
        return 1
    if role == "reader":                              # ★ 받기 전에 적힌 답은 독자의 것이 아니다 — 자리표로 되돌린다
        rp = baton.path(task, filing.READER)
        if os.path.isfile(rp):
            t = io.open(rp, encoding="utf-8").read()
            with io.open(rp, "w", encoding="utf-8", newline="\n") as f:
                f.write(filing.set_reader_answers(t, {}))
        ap = filing.reader_answer_path(task, d.get("n") or 1)
        with io.open(ap, "w", encoding="utf-8", newline="\n") as f:
            f.write(filing.reader_answer_skeleton(d.get("n") or 1))
    out("받음 ✔ %s-%s — 지시문 그대로. 이제 지시문대로 한다" % (role, d.get("n")))
    return 0


def cmd_answer(root, args):
    """독자 답 옮김 — answer <과업> [--file <글>] (표준입력). 서브에이전트가 없을 때 새 세션 독자의 답을 넣는다."""
    import proof
    a = list(args)
    src_file = None
    if "--file" in a:
        i = a.index("--file"); src_file = a[i + 1] if i + 1 < len(a) else None; del a[i:i + 2]
    task, rel_ = _task1(root, a, "`answer`")
    if not task:
        return 1
    d = proof.last(task, "dispatch", "reader")
    rp = baton.path(task, filing.READER)
    if not d or not os.path.isfile(rp):
        out("❌ 독자 지시가 없다 — 먼저 `dispatch <과업> reader`"); return 1
    text = io.open(src_file, encoding="utf-8").read() if src_file else sys.stdin.read()
    kv = filing.reader_kv("## 독자 답\n" + text)                 # 여러 줄 값(멈칫 두 줄)을 받는다 (2.32.2)
    miss = [k for k in filing.READER_KEYS if not kv.get(k)]
    if miss:
        out("❌ 답에 칸이 빠졌다 — %s. 「무엇을: …」 꼴로 다섯 칸(못 찾은 것은 「찾지 못함」)" % " · ".join(miss)); return 1
    t = io.open(rp, encoding="utf-8").read()
    with io.open(rp, "w", encoding="utf-8", newline="\n") as f:
        f.write(filing.set_reader_answers(t, kv))
    proof.add(task, "answer", {"n": d.get("n"), "src": "새 세션 · 사용자가 옮김"})
    out("독자 답을 넣었다 — reader-%s · 출처 「새 세션 · 사용자가 옮김」(게이트가 사용자에게 보인다)" % d.get("n"))
    out("다음 — 메인이 `7-독자.md` 「대조」 표를 판정하고 `gate`")
    return 0


def cmd_finish(root, args):
    """회수 — 흐름이 끝난 과업의 `_작업/`을 세트 `_보관/배턴/`으로 옮긴다.

    「끝났다」 = 게이트 전부 통과 (사람 확인 전, 최종 산출물이 나온 시점 — 2026-08-15 요청).
    지우지 않는다 — 4-편집.py 가 편집의 정본이다. `reopen` 으로 언제든 되돌린다."""
    import shutil
    q = " ".join(args)
    rows = _pick(root, q, open_only=False)
    if _one(rows, q, "`finish` (회수)") is None:
        return 1
    r = rows[0]
    task = r["path"]
    wd = os.path.join(task, baton.WORK)
    arc = filing.baton_archive(task, root)
    if not os.path.isdir(wd):
        if os.path.isdir(arc):
            out("이미 회수됨 ✔ — `%s`" % os.path.relpath(arc, root)); return 0
        out("`_작업/`이 없다 — 회수할 것이 없다 (%s)" % r["rel"]); return 1
    g = filing.gate(task)
    missing = [x["baton"] for x in g["gates"] if not x["exists"]]
    bad = sum(len(x["bad"]) for x in g["gates"] if x["exists"]) \
        + sum(1 for s in g["stale"] if s["level"] == "error")
    if missing or bad:
        out("❌ 회수 불가 — 흐름이 아직 안 끝났다. 게이트부터 통과한다")
        if missing:
            out("   빠진 배턴 — %s" % " · ".join(missing))
        if bad:
            out("   게이트 위반 %d건 — `gate \"%s\"` 로 본다" % (bad, q or r["rel"]))
        return 1
    if os.path.isdir(arc):
        out("❌ 회수 자리에 이전 기록이 이미 있다: `%s` — 살펴보고 정리한 뒤 다시" % os.path.relpath(arc, root))
        return 1
    # ★ rename 만 쓴다 — shutil.move 는 rename 이 일시 실패하면 「복사 후 삭제」로
    #   떨어지는데, 지우기 막힌 마운트에서는 반쯤 복사하고 죽어 회수본·원본이 둘 다
    #   남는다 (260817 실측 — 과거 잔재 14건과 같은 무늬).
    try:
        os.makedirs(os.path.dirname(arc), exist_ok=True)
        os.rename(wd, arc)
    except OSError as e:
        out("❌ 이동 실패(%s) — 탐색기·한글이 폴더를 잡고 있으면 닫고 다시 finish" % e)
        return 1
    out("회수 ✔ `_작업/` → `%s`" % os.path.relpath(arc, root))
    out("과업 폴더엔 산출물만 남았다 — 공문·붙임문서. 한글 확인·결재는 그대로 진행한다.")
    out("반려·수정으로 다시 손댈 일이 생기면 — reopen \"%s\"" % (q or r["rel"]))
    jz = filing.janjae_scan(task)
    if jz:
        out("")
        out("⚠ 부산물 %d건이 남아 있다 — 산출물만 남기는 것이 마무리다 (⓪ §3-2)" % len(jz))
        for name, why in jz:
            out("   %s — %s" % (name, why))
    return 0


JANJAE = ("4-편집로그.md", "_배턴.json")


def cmd_tidy(root, args):
    """쓸기 — 폴더 전체를 돌며 남은 `_작업/`을 정리한다 (`finish` 는 과업 하나짜리다).

    `_작업/`은 build·check·record 어느 하나만 돌아도 `baton.ensure` 가 만든다.
    그런데 회수(`finish`)는 **게이트를 다 통과한 과업**에서만 도니까,
    빌드만 한 번 하고 만 과업엔 로그 한 장짜리 `_작업/`이 영영 남는다.
    이 명령이 그 구멍을 쓴다 — 2026-08-15 사용자 지적.

      흐름 완료(게이트 통과)   → 회수
      빈 폴더 · 잔재만(로그·색인) → 회수 (같은 자리로, 지우지 않는다)
      진짜 작업 중(실배턴 2장+) → 그대로 두고 이름만 알린다

    `--apply` 를 줘야 실제로 옮긴다. 그냥 돌리면 무엇을 할지만 보여준다.
    """
    import shutil
    apply = "--apply" in args
    try:                                               # 보관처 — 정리 후보 · 붙임 사본 ↔ ② 원본 (2.32 · 보고만)
        import store
        _cand = store.tidy_report(root)
        _drift = [x for t_, _l in filing.walk_tasks(root, only_approvable=True) for x in store.attach_drift(root, t_)]
        if _cand:
            out("보관처 ② 와 같은 실물 증빙 %d개 — 결재건 바로가기로 바꿀 후보(옮기지 않는다):" % len(_cand))
            for x in _cand[:15]:
                out("   %s" % x)
        for x in _drift:
            out("⚠ %s" % x)
    except Exception:                                  # noqa: BLE001
        pass
    moved, kept, blocked = [], [], []
    for task, _lab in filing.walk_tasks(root):
        wd = os.path.join(task, baton.WORK)
        if not os.path.isdir(wd):
            continue
        rel = os.path.relpath(task, root)
        names = sorted(os.listdir(wd))
        real = [n for n in names if n not in JANJAE and not n.startswith("_") and not filing.is_junk(n)]   # desktop.ini 는 작업 잔재가 아니다 (2.32.2)
        g = filing.gate(task)
        done = not [x for x in g["gates"] if not x["exists"]] and \
            not sum(len(x["bad"]) for x in g["gates"] if x["exists"])
        # ★ 기결재면 게이트와 무관하게 회수한다 (2026-08-27).
        #   결재가 나면 그 폴더는 **수정 금지**(⓪ §13)다 — 더 손댈 수 없는 것을
        #   「작업 중」으로 묶어 두면 회수가 영영 안 돈다. 게이트는 **상신 전 점검**이지
        #   회수 조건이 아니다. 회수는 지우기가 아니라 `_보관/배턴/` 으로 옮기기다.
        #   실측 — 기결재인데 `_작업/` 이 남은 과업 7곳이 전부 여기 묶여 있었다.
        #   (배치가 로그와 어긋나면 아래에서 여전히 막는다 — 그건 산출물의 문제다)
        approved = (_lab or {}).get("state") == "기결재"
        if approved and not done:
            done = True
            why_approved = "기결재 — 결재 뒤 배턴"
        else:
            why_approved = None
        why = why_approved or ("흐름 완료" if done
                               else ("빈 폴더" if not names else "잔재만 — %s" % " · ".join(names)))
        if not done and real:
            kept.append((rel, "작업 중 — %s" % " · ".join(real)))
            continue
        # ★ 회수 전에 배치를 본다 — 한 번 회수되면 `gate` 는 배턴이 없어 다시 못 본다.
        #   2026-08-18 실측: 「6. 평가위원회 구성·개최」가 복제원 그대로인 채 회수돼 있었다.
        try:
            import placed
            pl = [x for x in placed.check_task(task) if x[0] not in ("일치", "이름줄임")]
        except Exception:
            pl = []
        if pl and not approved:
            blocked.append((rel, "배치가 로그와 어긋난다 — `placed` 로 보고 재빌드한 뒤에 회수"))
            continue
        if pl and approved:
            # ★ 기결재는 배치 어긋남으로 막지 않는다 (2026-08-27).
            #   ⓪ §13 이 「기결재 폴더의 공문·붙임을 수정하지 말 것」이라 **재빌드가 불가능**한데,
            #   막는 사유가 「재빌드한 뒤에 회수」다 — 규약끼리 어긋나 회수가 영영 안 돈다.
            #   결재 과정의 손질·시행 PDF 추가·파일명에 문서번호 붙이기(§3-1-②)만으로도
            #   로그와 달라지므로 기결재가 로그와 다른 것은 **정상**이다.
            #   배치 검사의 근거(§2-2 「회수하면 gate 가 다시 못 본다」)는 아직 고칠 수 있는
            #   미결재에서만 성립한다.
            why = "기결재 — 배치가 로그와 다름(결재 중 손질)"
        arc = filing.baton_archive(task, root)
        if os.path.isdir(arc):
            blocked.append((rel, "회수 자리에 이전 기록이 있다"))
            continue
        if apply:
            try:
                os.makedirs(os.path.dirname(arc), exist_ok=True)
                os.rename(wd, arc)            # ★ rename 만 — 폴백 금지 (finish 의 주석)
            except OSError as e:
                blocked.append((rel, "이동 실패(%s) — 잡은 프로그램을 닫고 다시" % e))
                continue
        moved.append((rel, why))
    for rel, why in moved:
        out("%s %s %s" % (pad("회수 ✔" if apply else "회수 예정", 9), pad(why, 30), rel))
    for rel, why in kept:
        out("%s %s %s" % (pad("그대로", 9), pad(why, 30), rel))
    for rel, why in blocked:
        out("%s %s %s" % (pad("❌ 막힘", 9), pad(why, 30), rel))
    # ── 부산물 — `_작업/` 밖의 잔재 (2026-08-17 4번 문제. 목록만 — 정리는 사람이 정한다) ──
    jz = []
    for task, info in filing.walk_tasks(root):
        if info["kind"] != "결재건":
            continue
        for name, why in filing.janjae_scan(task):
            jz.append((os.path.relpath(task, root), name, why))
    bz = [(biz, name, why) for biz, name, why in filing.janjae_biz(root)]
    if jz or bz:
        out("")
        out("부산물 — 옮기지 않는다, 목록만 (막지 않고 알린다)")
        for rel, name, why in (jz + bz)[:40]:
            out("  %s › %s — %s" % (rel, name, why))
        if len(jz) + len(bz) > 40:
            out("  … 외 %d건" % (len(jz) + len(bz) - 40))
        out("  결재 건 안 %d건 · 사업 층 %d건" % (len(jz), len(bz)))
    # ── 회수 자리 점검 — `_보관/배턴/` 도 규약을 지킨다 (2026-08-18) ──
    az = filing.archive_scan(root)
    if az:
        out("")
        out("회수 자리(`_보관/배턴/`) — 목록만")
        for biz, name, why in az[:20]:
            out("  %s › %s — %s" % (biz, name, why))
        if len(az) > 20:
            out("  … 외 %d건" % (len(az) - 20))
    try:
        pr = filing.pair_scan(root)
        if pr:
            out("")
            out("한 자리에 과업 폴더가 둘 — %d곳 (정리 가능 %d) · 자세히는 `pairs`"
                % (len(pr), sum(1 for r in pr if r["keep"])))
    except Exception:
        pass
    # ── 기결재 중간본 — 전환 ⑥ 의 `_구/` 정리 (2026-09-24 사용자 확정, ⓪ §14) ──
    #   기본은 목록만. `--prune` 을 줘야 휴지통으로 보낸다 (사용자 확인 뒤에만 준다).
    #   남기는 것: 복제원 · 사용자 손질본 · 상신판 · 받은 원본 (filing.PRUNE_KEEP).
    prune = "--prune" in args
    pz = []
    for task, _lab in filing.walk_tasks(root):
        if (_lab or {}).get("state") != "기결재":
            continue
        wd = os.path.join(task, baton.WORK)
        if not os.path.isdir(wd):
            wd = filing.baton_archive(task, root)
        if not os.path.isdir(wd):
            continue
        c, h = filing.prune_candidates(wd, with_hold=True)
        hz_n = len(h)
        if c or h:
            pz.append((os.path.relpath(task, root), wd, c, h))
    if pz:
        n_hold = sum(len(h) for _r, _w, _c, h in pz)
        pz = [(r, w, c) for r, w, c, _h in pz if c]
        n_all = sum(len(c) for _r, _w, c in pz)
        kb = sum(os.path.getsize(p) for _r, _w, c in pz for p in c if os.path.isfile(p)) // 1024
        out("")
        out("기결재 중간본 — %d곳 · %d개 · %d KB (남김: %s)"
            % (len(pz), n_all, kb, "·".join(filing.PRUNE_KEEP)))
        for rel, wd, c in pz:
            out("  %s — %d개" % (rel, len(c)))
            for p in c[:6]:
                out("      %s" % os.path.relpath(p, wd))
            if len(c) > 6:
                out("      … 외 %d개" % (len(c) - 6))
        if n_hold:
            out("  보류 %d개 — 중간본 이름 꼴이 아니라 받은 자료일 수 있다. 손대지 않는다 (사람이 본다)" % n_hold)
        if prune:
            bad = filing.to_trash([p for _r, _w, c in pz for p in c])
            out("  휴지통으로 보냈다 — %d개 · 실패 %d개" % (n_all - len(bad), len(bad)))
            for p, why in bad[:10]:
                out("    ❌ %s — %s" % (os.path.relpath(p, root), why))
        else:
            out("  사용자에게 목록을 보이고 확인받은 뒤 — tidy --prune (휴지통으로, 되살릴 수 있다)")
    out("")
    out("%s %d건 · 그대로 %d건 · 막힘 %d건"
        % ("회수함" if apply else "회수 예정", len(moved), len(kept), len(blocked)))
    if moved and not apply:
        out("실제로 옮기려면 — tidy --apply")
    return 1 if blocked else 0


def cmd_reopen(root, args):
    """되찾기 — 회수한 배턴을 과업 폴더로 되돌린다 (반려·수정·이어서 작업)."""
    import shutil
    q = " ".join(args)
    rows = _pick(root, q, open_only=False)
    if _one(rows, q, "`reopen` (되찾기)") is None:
        return 1
    r = rows[0]
    task = r["path"]
    wd = os.path.join(task, baton.WORK)
    arc = filing.baton_archive(task, root)
    if os.path.isdir(wd):
        out("`_작업/`이 이미 있다 — 되찾을 것이 없다 (%s)" % r["rel"]); return 0
    if not os.path.isdir(arc):
        out("회수된 배턴이 없다 — `%s`" % os.path.relpath(arc, root)); return 1
    try:
        os.rename(arc, wd)                    # ★ rename 만 — 폴백 금지 (finish 의 주석)
    except OSError as e:
        out("❌ 이동 실패(%s) — 잡은 프로그램을 닫고 다시 reopen" % e)
        return 1
    try:                          # 배턴만 꺼내고 남은 빈 껍데기는 스스로 치운다 (2026-08-18)
        os.rmdir(os.path.dirname(arc))
    except OSError:               # 지우기 막힌 마운트면 `tidy` 가 목록으로 알린다
        pass
    out("되찾음 ✔ `%s` → `_작업/`" % os.path.relpath(arc, root))
    out("배턴 rev·기록은 그대로다 — 어긋난 단계부터 이어서 간다 (⓪ §8-2)")
    _report_after(root, r["rel"])
    return 0


HERE = os.path.dirname(os.path.abspath(__file__))


def _runs_from_builds(root, task, kind):
    """`4-편집.py` 의 BUILDS 를 읽어 **산출물 수만큼** 돌 인자 목록을 만든다.

    산출물이 둘(공문+붙임)인 과업에서 마지막 하나만 배턴에 남던 것을 막는다 —
    2026-08-15 「△△사업 2기 모집 계획」에서 합본을 손으로 만들어야 했다.
    """
    import build as buildmod
    import proof
    ps = buildmod.pairs(task, root)
    # ★ 2026-11-09 — BUILDS 밖의 **최종층 산출물**도 돈다. 손질본을 흡수만 하고 짓지 않은 붙임(사용자 손질
    #   그대로 두기로 한 계획안)이 기본 대상에서 빠졌는데 게이트는 그 지문을 요구해, 파일을 따로 줘야 했다.
    #   따로 주면 복제원 없이 돌아 거짓 차단(테두리 비대칭·linesegarray)이 났다. 흡수본의 비교 원본은
    #   장부의 보관본이다. 흡수도 BUILDS 도 아닌 산출물은 복제원 없이 돌고 이름표에 그렇게 적는다.
    have = set(os.path.normcase(os.path.abspath(o)) for o, _ in ps)
    extra = []
    for r in proof.judged(task):                      # 수신 사본은 돌지 않는다 (2.30.2)
        p = os.path.join(task, r)
        if os.path.normcase(os.path.abspath(p)) in have:
            continue
        rec = next((x for x in reversed(proof.load(task)["absorb"]) if x.get("file") == r), None)
        kept = os.path.join(task, rec["kept"]) if rec and rec.get("kept") else None
        if kept and os.path.isfile(kept):
            extra.append((p, kept, "손질본 흡수 — 비교 원본 = 보관본"))
        else:
            extra.append((p, None, "빌드 밖 — 복제원 없이 돈다 · `absorb` 하거나 BUILDS 에"))
    n = len(ps) + len(extra)
    runs = []
    for i, (out_path, src_path) in enumerate(ps):
        label = "산출물 %d/%d %s" % (i + 1, n, os.path.relpath(out_path, task))
        runs.append((label, [out_path, src_path] if kind == "check" else [out_path]))
    for j, (out_path, src_path, why) in enumerate(extra):
        label = "산출물 %d/%d %s (%s)" % (len(ps) + j + 1, n, os.path.relpath(out_path, task), why)
        runs.append((label, ([out_path] + ([src_path] if src_path else [])) if kind == "check" else [out_path]))
    return runs


def _merge_sections(old, label, seg, key=None):
    """`══ <라벨>` 구획 합본 — 같은 라벨은 갈아 끼우고 **다른 라벨은 남긴다.**

    ★★ 2026-08-24 — `diag <과업> <파일>` 을 복제원 둘에 차례로 돌리면 **앞 진단이 사라졌다.**
      `BUILDS` 가 아직 없는 ② 구간에서는 파일 인자 말고 길이 없는데, 그 유일한 길이
      기록을 지웠다. 실제로 공문 진단을 한 번 잃었다. 이제 대상별로 쌓인다.
    """
    blocks, cur = [], None
    for ln in (old or "").split("\n"):
        if ln.startswith("══ "):
            cur = [ln[3:].strip(), []]
            blocks.append(cur)
        elif cur is not None:
            cur[1].append(ln)
    new = "══ %s\n\n%s" % (label, seg.strip())
    if not blocks:
        if (old or "").strip():   # 구획 없는 통짜 구판 — 이름을 못 붙이니 그대로 감싼다
            return "══ (이전 판 — 대상 미상)\n\n%s\n\n%s\n" % (old.strip(), new)
        return new + "\n"
    merged, replaced = [], False
    for lb, body in blocks:
        # ★ 2026-11-09 — 이름표가 달라도 **같은 파일**의 구획이면 갈아 끼운다(key = 파일 이름). 자동 확장 길은
        #   「산출물 2/3 …」, 파일을 준 길은 「산출물 1/1 …」·파일 이름이라, 옛 구획이 남아 ❌ 가 두 번 셌다
        if lb == label or (key and key in lb):
            if not replaced:
                merged.append(new)
            replaced = True
        else:
            merged.append("══ %s\n%s" % (lb, "\n".join(body).rstrip()))
    if not replaced:
        merged.append(new)
    return "\n\n".join(merged) + "\n"


def _loose_file(q):
    """과업 폴더 밖의 `.hwpx` 파일 하나 → 절대 경로, 아니면 None. 과업(라벨 폴더·그 `붙임문서/`) 안이면 None — 지금 길 그대로."""
    p = os.path.abspath(os.path.expanduser((q or "").strip().strip('"')))
    if not (os.path.isfile(p) and p.lower().endswith(".hwpx")):
        return None
    d = os.path.dirname(p)
    if os.path.basename(d) == filing.ATTACH:
        d = os.path.dirname(d)
    return None if filing.parse_label(os.path.basename(d)) else p


def _run_into_baton(root, args, script, argv, name, note, runs=None, merge=False):
    """스크립트를 돌리고 **출력을 배턴으로 저장한 뒤** 화면에도 낸다 (개선안 §4-D).

    화면으로만 보고 넘어가는 길을 막는 것이 목적이다.
    `runs` 를 주면 산출물마다 돌려 **합본 하나**를 배턴으로 남긴다.
    """
    import subprocess
    if not args:
        out("질의가 없다 — `%s <과업> ...` 형태로 준다" % script[:-3]); return 2
    loose = _loose_file(args[0])
    if loose:                                        # 과업 밖 파일 하나 — 그 파일에 바로 돌리고 화면에만 낸다
        r = subprocess.run([sys.executable, os.path.join(HERE, script), loose] + list(argv), env=_enc.env(), **_enc.RUN)
        out((_enc.text(r.stdout) + _enc.text(r.stderr)).rstrip())
        out("ⓘ 과업 밖 파일이다 — 결과는 화면에만 냈다(배턴 없음)")
        return r.returncode
    rows = _pick(root, args[0], open_only=False)
    if _one(rows, args[0], "이 명령") is None:
        return 1
    task = rows[0]["path"]
    p = os.path.join(HERE, script)
    if not os.path.isfile(p):
        out("❌ %s 가 없다 — 스킬의 `scripts/` 를 확인한다 (doctor 의 「도는 코드」 줄)" % script); return 1
    solo = runs is None      # 파일 인자를 직접 준 길 — 대상 하나만 돈다
    if solo:
        # ★ 라벨을 붙인다 — 아래에서 대상별 구획으로 합본해 앞 기록을 지키기 위한 열쇠다
        runs = [(os.path.basename(argv[0]) if argv else None, argv)]
    parts, rc = [], 0

    def _one_run(av):
        return subprocess.run([sys.executable, p] + list(av), env=_enc.env(), **_enc.RUN)

    # ★ 병렬 (2026-11-08) — 산출물·복제원마다 도는 진단·검사·대조는 서로를 읽지 않는다.
    #   공문+붙임 셋이면 셋을 함께 돌리고 **결과는 원래 차례대로** 붙인다(합본 배턴의 모양은 그대로).
    #   렌더만은 예외 — 한글 자동화는 한 번에 하나다(⑤ §5). 배턴 쓰기는 끝에 한 번이라 겹치지 않는다.
    if len(runs) > 1 and script != "render.py":
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(4, len(runs))) as _ex:
            results = list(_ex.map(_one_run, [av for _, av in runs]))
    else:
        results = [_one_run(av) for _, av in runs]
    import proof
    _segs = []
    for (label, av), r in zip(runs, results):
        _err = _enc.text(r.stderr)
        seg = _enc.text(r.stdout) + (("\n[stderr]\n" + _err) if _err.strip() else "")
        rc = rc or r.returncode
        # ★ 지문 (2026-11-08) — 이 실행이 **무엇을** 봤는지 남긴다. 게이트가 최종층 산출물 전부와 맞댄다(proof.py)
        if script in ("check.py", "verify.py", "render.py", "diag.py") and r.returncode is not None:
            _fp = proof.fp_lines(task, [a for a in av if isinstance(a, str)])
            if _fp:
                seg = seg.rstrip() + "\n\n" + _fp
        _segs.append(seg.rstrip())
        if label:
            parts.append("══ %s\n\n%s" % (label, seg.rstrip()))
        else:
            parts.append(seg.rstrip())
    body = "\n\n".join(parts) + "\n"
    out(body.rstrip())
    if not body.strip():
        out("⚠ 출력이 비었다 — 배턴을 쓰지 않는다"); return 1
    if "Traceback (most recent call last)" in body:
        out("\n❌ 스크립트가 예외로 죽었다 — 배턴에 쓰지 않는다 (쓰레기 배턴 금지)"); return 1
    baton.ensure(task)
    if name.endswith(".md"):
        baton.write(task, name, body, note=note)
    else:
        _bp = baton.path(task, name)
        _io2 = __import__("io")
        if (solo and runs[0][0]) or merge:
            # 대상 하나만 돌렸다 — 다른 대상의 구획을 지우지 않고 이 대상 자리만 갈아 끼운다
            # ★ 2026-11-09 — `verify <과업> <파일>` 도 이 길로(merge). 전에는 배턴을 통째로 다시 써서
            #   다른 산출물의 대조가 사라졌고, 게이트가 「대조 안 한 산출물 3개」로 막았다
            _old = ""
            if os.path.isfile(_bp):
                with _io2.open(_bp, encoding="utf-8") as f:
                    _old = f.read()
            for (_lb, _av), _seg in zip(runs, _segs):
                if not _lb:
                    continue
                _key = os.path.basename(_av[2]) if (script == "verify.py" and len(_av) > 2 and _av[0] == "compare") \
                    else (os.path.basename(_av[0]) if _av and isinstance(_av[0], str) and _av[0].lower().endswith(".hwpx") else None)
                _old = _merge_sections(_old, _lb, _seg, key=_key)
            body = _old
        with _io2.open(_bp, "w", encoding="utf-8", newline="\n") as f:
            f.write(body)
        baton.record(task, name, note=note)
    i = baton.info(task, name)
    out("\n→ `_작업/%s` rev %s 에 남겼다 (%s)" % (name, i["rev"], rows[0]["rel"]))
    return rc


def cmd_build(root, args):
    """멱등 빌드 — 4-편집.py 를 항상 복제원에서 돌리고 4-편집로그.md 를 자동으로 남긴다."""
    import build as buildmod
    import proof
    force = "--force" in args
    args = list(args)
    args, again = _pop_opt(args, "--again")
    unconf = None
    if "--unconfirmed" in args:
        i = args.index("--unconfirmed")
        unconf = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    q = " ".join(a for a in args if a != "--force")
    rows = _pick(root, q, open_only=False)
    if _one(rows, q, "`build` (빌드)") is None:
        return 1
    task = rows[0]["path"]
    # ★ 원고 확인 (2026-11-08) — 원고를 사용자에게 보이지 않고 짓는 것이 가장 흔한 건너뛰기다.
    #   확인 기록이 없으면 짓지 않는다. 사용자가 「그냥 만들어」라고 했으면 그 말을 그대로 남기고 짓는다.
    _st, _rec = proof.confirm_state(task)
    if _st == "없음" and (unconf is None or not unconf.strip()):
        out("❌ 빌드를 멈춘다 — 원고를 사용자에게 확인받은 기록이 없다 (① §7).")
        out("   ① 원고를 보이고, 사용자가 진행을 말하면 — confirm \"%s\" \"<사용자 말 그대로>\"" % (q or rows[0]["rel"]))
        out("   ② 사용자가 확인 없이 지으라고 했으면 — build \"%s\" --unconfirmed \"<사용자 말 그대로>\"" % (q or rows[0]["rel"]))
        out("   모델이 스스로 판단해 넘기지 않는다. 남긴 말은 게이트가 「건너뛴 것」으로 사용자에게 보인다.")
        return 1
    # ★ 3.1 — 기준본을 안 읽고 쓴 원고로는 짓지 않는다. `--unconfirmed` 로 원고 확인을 건너뛰어도 이것은 남는다
    _b3, _w3 = filing.judge_구성(task)
    _s31 = filing._since(task, "1-원고.md", "3.1")
    if _b3 and _s31:
        out("❌ 빌드를 멈춘다 — 원고가 기준본을 읽고 쓴 것이 아니다 (① §0-3).")
        for x in _b3:
            out("   · %s" % x)
        out("   `study \"%s\"` → 원고 「기준본에서 읽은 것」·「구성 대조」 → 사용자 확인 → 다시 build" % (q or rows[0]["rel"]))
        return 1
    # ★ 3.1 — 확인 없이 지을 때는 기준본 구성을 바꾸지 않는다. 실제 세션 시험: 「급해 · 묻지 말고 끝까지」에
    #   기준본 장 하나를 「자료에 근거가 없다」며 빼고 확인 없이 지었다. 구성을 바꾸는 것은 사용자가 본 원고만
    if _st == "없음" and _s31:
        import study as _stm
        _ch = _stm.changes(baton.read(task, "1-원고.md") or "")
        if _ch:
            out("❌ 빌드를 멈춘다 — 확인 없이 지을 때는 기준본 구성을 바꾸지 않는다 (① §0-3).")
            for v, n, why in _ch[:6]:
                out("   · %s 「%s」 — %s" % (v, n[:30], why[:50] or "사유 없음"))
            out("   ① 기준본 장을 살려 쓴다 — 「같음」·「바꿈」으로(자료가 없는 수치·날짜만 비운다). 더할 내용은 기존 장 안에")
            out("   ② 구성을 바꿔야 하면 — 원고와 「구성 대조」를 사용자에게 보이고 `confirm`")
            return 1
    # ★ 3.2 — 확인 없이 지어도 ⑤ⓐ 원고 검사는 건너뛰지 못한다. confirm 은 ⑤ⓐ 를 요구하는데
    #   `--unconfirmed` 길은 보지 않아, 「묻지 말고 끝까지」에서 원고 검사 없이 지을 수 있었다
    if _st == "없음" and _s31 and filing.verify_a_state(task) != "됨":
        out("❌ 빌드를 멈춘다 — 확인 없이 지어도 ⑤ⓐ 원고 검사는 지금 원고로 돌려야 한다 (① §7).")
        out("   `verify \"%s\"` → 걸린 것(❌)을 고친 뒤 다시 build" % (q or rows[0]["rel"]))
        return 1
    if _st == "없음":
        proof.add(task, "skip", {"step": "원고 확인", "words": unconf.strip()})
        out("⚠ 원고 확인 없이 짓는다 — 사용자 말: 「%s」 (장부에 남았다)" % unconf.strip())
    elif _st == "확인 뒤 바뀜":
        out("⚠ 확인(%s) 뒤에 원고가 바뀌었다 — 바뀐 곳을 사용자에게 보였으면 `confirm` 한 줄" % _rec.get("at", ""))
    # ★ 손질본 보호 — 폴더 산출물이 로그보다 새롭고 내용도 다르면 멈춘다 (2026-08-18 사고).
    #   빌드는 로그를 산출물보다 뒤에 쓴다. 파일이 더 새롭다는 것은 빌드 밖에서 손댔다는 뜻이다.
    if not force:
        try:
            import placed
            newer = placed.divergent(task)
        except Exception:
            newer = []
        if newer:
            out("❌ 빌드를 멈춘다 — 폴더 산출물이 로그와 다른데 `_구/` 복제원도 아니다.")
            out("   한글에서 손질한 판일 수 있고, 재빌드는 그것을 말없이 덮는다.")
            for name, got, exp, hint in newer:
                out("   · %s — 폴더 %s B / 로그 %s B (%s)"
                    % (name, format(got, ","), format(exp, ","), hint))
            out("   ① 손질을 `_작업/4-편집.py` 에 접어넣고 빌드한다 (④ §2.1 — 스크립트가 편집의 정본)")
            out("   ② 무엇이 다른지 먼저 보려면 — 폴더 파일을 딴 데 복사 → `build … --force`")
            out("      → `textdiff \"<복사본>\" \"<새 산출물>\"`")
            out("   ③ 손질을 버려도 되면 — build \"%s\" --force" % (q or rows[0]["rel"]))
            return 1
    # ★ 재빌드 제한 (2.31 · D17) — 서식 통과 뒤 같은 판단으로 세 번째 다시 짓기면 멈춘다. 편집 중 재빌드는 세지 않는다
    _rev = baton.info(task, "2-판단.md").get("rev")
    _jk = proof.judge_key(task)                       # 판단 지문 — 편집이 복제 지도를 써도 안 바뀐다 (2.32.2)
    _sp = os.path.join(task, baton.WORK, "4-편집.py")
    _script = proof.sha16(_sp) if os.path.isfile(_sp) else None
    _after, _counted, _n, _block = proof.build_gate(proof.load(task), _jk, _script, _rev)
    if _block and not (again or "").strip():
        out("❌ 빌드를 멈춘다 — 같은 판단(판단 지문 %s · 복제 지도는 빼고 본다)으로 서식 통과 뒤 %d번째 다시 짓기다." % ((_jk or "?")[:8], _n + 1))
        out("   보여 주고 → 지적받고 → 덧대어 다시 짓기가 되풀이되고 있다. 처음 판단부터 본다:")
        out("   `fix \"%s\" \"<사용자 말>\" --layer 판단` → `baton … revert 2-판단.md` (또는 1-원고.md)" % os.path.basename(task))
        out("   사용자가 그래도 이대로 다시 지으라고 했으면 — build \"%s\" --again \"<사용자 말 그대로>\"" % (q or rows[0]["rel"]))
        return 1
    try:
        results = buildmod.run(task, root)
    except (FileNotFoundError, ValueError) as e:
        out("❌ %s" % e); return 1
    if not results:
        # 기결재 과업을 `BUILDS = []` 로 잠가 두는 쓰임이 있다 — 죽지 않고 말하고 끝낸다
        # (_개선 #195 · 2026-08-19 실측 IndexError)
        out("빌드 대상 없음 — `_작업/4-편집.py` 의 `BUILDS` 가 비어 있다.")
        out("   기결재 과업을 잠가 둔 것이면 정상이다. 아니면 BUILDS 에 (복제원, 산출물) 을 적는다 (④ §2.1)")
        return 0
    for r in results:
        out("빌드 ✅ %s → %s ({:,}바이트, sha %s)".format(r["bytes"]) % (r["source"], r["output"], r["sha"]))
        if r.get("compose"):
            out("   서식 입히기 — 원고 「%s」 절을 서식원 모양으로 새로 지었다" % r["compose"])
            for x in r.get("compose_report") or []:
                out("     · %s" % x)
            if r.get("frame_notice"):
                out("   ⚠ 서식원의 틀 글이 그대로다 — 이 문서에 맞는지 본다: %s"
                    % " · ".join(x[:24] for x in r["frame_notice"][:6]))
        elif r["entries_diff"]:
            out("   ⚠ 엔트리 차이: %s" % r["entries_diff"])
    stray = buildmod.stray_sources(task, root)
    if stray:
        out("⚠ `_작업/_구/` 에 BUILDS 가 안 쓰는 복제원 %d개 — 어느 것이 현행인지 흐려진다"
            % len(stray))
        for f in stray:
            out("     %s" % f)
    baton.ensure(task)
    _prev = proof.last(task, "build")
    _cf = {r_["output"]: proof.cfp(os.path.join(task, r_["output"])) for r_ in results
           if os.path.isfile(os.path.join(task, r_["output"]))}
    # ★ 같은 내용을 다시 지었으면 편집로그 rev 를 올리지 않는다 — 올리면 ③⑤⑥ 이 「옛 rev 를 읽고 썼다」로 낡는다
    #   (2.32.2 시험: 다른 PC 에서 바이트까지 같게 지었는데 rev 31→32 로 ❌ 3). 로그 본문(자리·sha)은 새로 쓴다
    _same_out = bool(_prev and _prev.get("cfp") and _prev["cfp"] == _cf and baton.info(task, "4-편집로그.md")["exists"])
    i = baton.write(task, "4-편집로그.md", buildmod.log_md(results), note="build 자동 (회차=rev)", bump=not _same_out)
    if _same_out:
        out("ⓘ 지난 빌드와 내용이 같다 — `4-편집로그.md` rev %s 그대로(검사·대조·렌더·독자 기록이 낡지 않는다)" % i["rev"])
    _env = proof.build_env()
    proof.add(task, "build", {"files": [r_["output"] for r_ in results], "judge_rev": _rev, "judge_key": _jk, "after_pass": _after,
                              "counted": _counted, "n": _n + (1 if _counted else 0), "script": _script,
                              "again": (again or "").strip() or None, "cfp": _cf, "env": _env,
                              "received": {r_["output"]: r_["sha"] for r_ in results if r_.get("copy")},
                              "compose": {r_["output"]: r_["source"] for r_ in results if r_.get("compose")}})
    # ★ 같은 스크립트인데 내용이 다르면 알린다 — 무엇이 달랐는지(자리) 함께 (2.32.1 시험: PC 를 바꿔 지으니 ③~⑦ 이 낡았다)
    if _prev and _prev.get("script") == _script and _prev.get("cfp"):
        _diff = [o for o, v in _cf.items() if _prev["cfp"].get(o) and _prev["cfp"][o] != v]
        if _diff:
            _ch, _sk = proof.env_changes(_prev.get("env"), _env)
            out("⚠ 같은 `4-편집.py` 인데 지난 빌드와 **내용**이 다르다 — %s" % " · ".join(_diff))
            out("   빌드한 자리: %s — ③~⑦ 을 다시 돌린다." % (" · ".join(_ch) if _ch else "지난번과 같다"))
            if _sk:
                # ★ 3.5.1 — 판이 바뀐 스킬이 먼저 의심할 곳이다. 지문은 압축을 푼 내용이라 파이썬·zlib 판만으로는 안 바뀐다
                out("   스킬 판이 바뀌었다 — 새 판이 산출물을 다르게 지은 것이다(예: 3.2 부터 미리보기 그림을 흰 그림으로 둔다). "
                    "한 번 ③~⑦ 을 다시 돌리면 그 뒤로는 같은 바이트가 나온다")
            elif _ch:
                out("   스킬 판은 같다 — 지문은 압축을 푼 내용을 재므로 파이썬·zlib 판만으로는 달라지지 않는다. lxml 판(직렬화)이나 스크립트가 시각·순서에 기대는지 본다")
            else:
                out("   자리가 같은데 다르다 — 스크립트가 시각·순서에 기대는지 본다")
    if _counted:
        out("ⓘ 서식 통과 뒤 다시 지었다 — 같은 판단(rev %s)에서 %d번째 (%d번째면 멈춘다)" % (_rev, _n + 1, proof.BUILD_CAP))
    out("\n→ `_작업/4-편집로그.md` rev %s (%s)" % (i["rev"], rows[0]["rel"]))
    # ★ 배치 대조 — 빌드 직후 폴더를 다시 본다 (2026-08-17 사고). 게이트에도 같은 검사가 물려 있다.
    try:
        import placed
        rows_p = placed.check_task(task)
        bad_p = [x for x in rows_p if x[0] != "일치"]
        if bad_p:
            for st, name, exp, got, clone in bad_p:
                out("  %s 배치 %s — %s (로그 %s B / 실제 %s B)"
                    % ("❌" if (clone or st == "파일없음") else "⚠", st, name,
                       format(exp, ","), format(got, ",")))
        elif rows_p:
            out("배치 대조 ✅ 산출물 %d건이 과업 폴더에 그대로 놓였다" % len(rows_p))
    except Exception as e:
        out("⚠ 배치 대조를 못 돌렸다 — %s" % e)
    out("다음 — 서식 검사: check \"<과업>\" \"%s\" \"%s\"" % (results[0]["out_path"], results[0]["src_path"]))
    return 0


def _auto(root, args, kind):
    """산출물을 안 주면 BUILDS 에서 뽑아 산출물 수만큼 돌린다. 주면 그 하나만."""
    if len(args) > 1 or (args and _loose_file(args[0])):
        return None
    rows = _pick(root, args[0], open_only=False) if args else []
    if not rows:
        return None
    try:
        return _runs_from_builds(root, rows[0]["path"], kind)
    except Exception as e:
        out("⚠ BUILDS 를 못 읽어 자동 확장을 건너뛴다 — %s" % e)
        return None


def cmd_diag(root, args):
    runs = _auto(root, args, "diag")
    if runs:   # ★ 진단은 복제원을 잰다 — 산출물이 아니라 복제원 경로로 바꾼다
        import build as buildmod
        rows = _pick(root, args[0], open_only=False)
        ps = buildmod.pairs(rows[0]["path"], root)
        runs = [("%d/%d %s (복제원)" % (i + 1, len(ps), os.path.basename(s)), [s])
                for i, (_, s) in enumerate(ps)]
    return _run_into_baton(root, args, "diag.py", args[1:2], "3-진단.txt", "diag 자동", runs)


def cmd_render(root, args):
    """⑥ 렌더 — 산출물을 한글(바닥 판 2020 + 최신 판)로 열어 쪽 이미지를 뜨고 `6-렌더.txt` 로 남긴다."""
    return _run_into_baton(root, args, "render.py", args[1:2], "6-렌더.txt", "render 자동",
                           _auto(root, args, "render"))


def cmd_check(root, args):
    rc = _run_into_baton(root, args, "check.py", args[1:3], "3-검사.txt", "check 자동",
                         _auto(root, args, "check"))
    if not (args and _loose_file(args[0])):
        _check_verdict(root, args)
    return rc


def _check_verdict(root, args):
    """검사 끝에 **게이트와 같은 판정**을 찍는다 (2026-08-26 신설).

    ★ 왜 필요한가 — 검사기는 `❌` 를 **경고급 기호에도** 붙인다(③⑫⑯⑰⑳㉑).
      심각도의 정본은 `filing.CHECKS` 이고 게이트는 그것으로 판정하는데,
      **사람은 출력만 본다.** 그래서 출력의 ❌ 를 세면 게이트와 다른 답이 나온다 —
      실측으로 같은 파일을 「차단 0」이라고도, 「차단 122」라고도 셌다. 둘 다 틀렸다.
      이 줄이 있으면 사람과 게이트가 같은 답을 본다.
    """
    try:
        rows = _pick(root, " ".join(args[:1]), open_only=False) if args else []
        if not rows:
            return
        p = os.path.join(rows[0]["path"], "_작업", "3-검사.txt")
        if not os.path.isfile(p):
            return
        with io.open(p, encoding="utf-8") as f:
            ok, bad, warn = filing.judge_3_검사(f.read())
    except Exception:
        return
    out("")
    out("판정 — %s · 차단 %d · 경고 %d   (정본은 `CHECKS` 표 · `checks` 로 본다)"
        % ("🟢 통과" if ok else "🔴 차단", len(bad), len(warn)))
    for b in bad:
        out("  ❌ %s" % b[:100])
    if warn:
        out("  ⚠ 경고 %d건 — `gate` 로 전체를 본다" % len(warn))


def _section_for(md, out_path):
    """원고 「산출물 매핑」 표에서 이 산출물이 어느 절인지 찾는다 (없으면 None = 원고 전체).

    ★★ 2026-08-24 정정 — 그 전까지 **행의 첫 칸**을 절 이름으로 썼다. 매핑표에 순번 칸이
      있으면(`| 1 | 공문 | …경로… |`) 「1」을 절 이름으로 잡고, `compare` 가 `section in l`
      로 `## ` 줄을 찾으므로 **「1」을 품은 첫 제목**(「## Ⅱ. 붙임 1 — 회의록」)에 걸렸다.
      그러면 **공문을 회의록 절과 대조**한다. 실측 — only_doc 30줄·23줄이 전부 이 오작동이었고,
      게이트가 ❌ 를 내는데 원인이 원고에 없어서 사람이 자기 원고를 두 번 고쳤다가 되돌렸다.

      이제 **첫 칸이 아니라 원고의 `## ` 제목과 실제로 맞아떨어지는 칸**을 고른다.
      맞는 칸이 없으면 SystemExit 로 죽지 않고 **원고 전체 대조로 떨어뜨리고 그 사실을 알린다.**
    """
    import io as _io
    import re as _re
    base = os.path.basename(out_path)
    heads, row = [], None
    try:
        for ln in _io.open(md, encoding="utf-8"):
            s = ln.strip()
            if s.startswith("## "):
                heads.append(s)
            elif row is None and s.startswith("|") and base in s:
                cells = [c.strip().strip("`").strip() for c in s.strip("|").split("|")]
                # ★★ 2026-08-24 — **칸 단위 정확 일치**로 본다. `base in s`(줄 전체 포함)만
                #   보면 **한 파일명이 다른 파일명의 부분 문자열일 때 엉뚱한 행이 걸린다.**
                #   실측 — 공문이 「공문 OOO.hwpx」, 붙임이 「OOO.hwpx」로 갈려 **붙임 이름이 공문
                #   이름의 꼬리**가 됐을 때, 붙임을 찾는데 **공문 행이 먼저 매칭**되어 붙임을
                #   공문 절과 대조했다. only_doc 83줄이 전부 그 오작동이었다.
                if any(c == base or c.endswith("/" + base) for c in cells):
                    row = cells
    except OSError:
        return None
    if not row:
        return None

    cand = []
    for c in row:
        if not c or _re.match(r"^[-: ]+$", c) or base in c:
            continue                                   # 빈 칸·구분선·파일명 칸은 건너뛴다
        if _re.sub(r"[\s　]", "", c) in ("전체", "아래전체"):
            return c                                   # 구형 표기 — compare 가 처리한다
        if len([h for h in heads if c in h]) == 1:      # `## ` 제목 하나에만 맞는 칸
            cand.append(c)
    if cand:
        return max(cand, key=len)                       # 여럿이면 가장 구체적인 것

    out("   ⚠ 매핑표에서 「%s」의 절 이름을 못 찾았다 — **원고 전체**와 대조한다.\n"
        "      매핑표 칸 중 원고의 `## ` 제목과 맞는 것이 없다. 칸: %s"
        % (base, " | ".join(row)[:120]))
    return None


def cmd_sync(root, args):
    """★ 연동 대조 (2026-08-29 신설) — 같은 값이 여러 파일에서 갈렸는지만 본다.

    실측 — 사업비를 한 번 고쳤더니 한 과업 안에서 `2-판단.md`·`5-대조.md`·hwpx·
    사업 상태판이 서로 다른 금액을 들고 있었고, 넷 다 「최신」이라고 적혀 있었다.
    대장 셋은 `milestone` 이 맞대지만 **값**은 아무도 안 보고 있었다.

    ★ 고치지 않는다 — 어느 쪽이 정본인지는 코드가 모른다. 같은 날 `verify` 가
      배턴을 자동 재작성해 사람이 쓴 본문을 지운 사고가 있었다.
    """
    if not args:
        out("사용 — sync <질의>          연동 대조 (탐지만 · ⓪ §6-7)")
        return 2
    rows = _pick(root, args[0], open_only=False)
    if _one(rows, args[0], "`sync` (연동 대조)") is None:
        return 1
    import sync as syncmod
    return syncmod.run(rows[0]["path"], root, out)


def cmd_verify(root, args):
    if not args:
        out("사용 — verify <질의> [산출물.hwpx] [원고의 절 이름]"); return 2
    rows = _pick(root, args[0], open_only=False)
    if _one(rows, args[0], "`verify` (대조)") is None:
        return 1
    md = baton.path(rows[0]["path"], "1-원고.md")
    if not os.path.isfile(md):
        out("❌ `1-원고.md` 가 없다 — ⓑ 대조는 원고와 산출물을 맞대는 것이다"); return 1
    # ★ ⓐ 원고 자체를 재는 셋 — 2026-08-16 까지 `verify.py` 에 있기만 하고 아무도 안 불렀다.
    #   ① 스킬이 「가장 자주 틀린다」고 적어 둔 붙임 줄을 정작 세트가 재지 않고 있었다.
    #   폴더 하나에 한 번이면 되는 일이라 산출물별 compare **앞**에 한 벌만 둔다.
    #   ★★ 산출물을 직접 준 길에서도 **반드시** 돈다. 처음엔 자동 확장 길에만 붙였다가
    #      `verify <과업> <파일>` 로 부르면 ⓐ 가 통째로 빠지고 게이트가 exit 0 을 주는
    #      **우회로**를 내가 만들어 놓은 것을 리뷰에서 찾았다 (도면 0 §3-①의 함정).
    _a = [("원고 ⓐ 붙임 줄 ↔ `붙임문서/`", ["annex", md, os.path.join(rows[0]["path"], "붙임문서")]),
          ("원고 ⓐ 요일 정합", ["weekday", md]),
          # ★ 3.2 — 공문 요지 점검(판단 거리 · 빠진 요지 · 예산표). 막지 않는다 — 걸린 자리를 원고와 함께 사용자에게 보인다
          ("원고 ⓐ 공문 요지 (판단할 자리 · 빠진 요지 · 소요예산 표)", ["brief", md]),
          ("원고 ⓐ 고유값", ["uniq", md])]
    # ★ ⓒ 근거 대조 (2026-11-08) — 「1. 관련」만이 아니라 공문·붙임 **전체**의 법령·규정 인용을
    #   원문과 맞댄다. 산출물이 없으면 원고를 잰다. 판정 칸은 `_작업/5-근거.md` 에 남고
    #   다시 돌려도 지워지지 않는다. 배턴 합본에는 요약만 들어간다.
    _c = [("ⓒ 근거 대조 (문서 기준 — 실무는 안 본다)", ["cite", rows[0]["path"]]),
          # ★ ⓓ (2026-11-09) — 공문 예산표와 붙임 예산표의 비목·세목 이름. 금액이 같아 sync 가 못 보던 자리
          ("ⓓ 예산표 공문 ↔ 붙임 (같은 금액 행의 비목·세목)", ["budget", rows[0]["path"]])]
    runs = _auto(root, args, "verify")
    _file_mode = False
    if runs:
        expanded = list(_a)
        for lb, av in runs:
            sec = _section_for(md, av[0])
            expanded.append((lb + (" ← 원고 「%s」" % sec if sec else ""),
                             ["compare", md, av[0]] + ([sec] if sec else [])))
        runs = expanded + _c
    elif len(args) >= 2:
        _file_mode = True
        runs = _a + [("산출물 1/1 %s" % os.path.basename(args[1]),
                      ["compare", md] + list(args[1:3]))] + _c
    else:
        # ★ 산출물이 아직 없다 = 「시작」 구간의 ⓐ 다. 라우터가 ⑤ⓐ 를 부르라고 하는 바로 그 자리인데
        #   여기서 usage 를 뱉고 끝나 **ⓐ 를 돌릴 길이 없었다** (2026-08-21).
        #   ⓑ(원고↔산출물 대조)는 산출물이 생긴 뒤 다시 부르면 합본이 갱신된다.
        out("산출물이 아직 없다 — ⓐ(원고 자체) 검사와 원고의 근거 대조만 돌린다 (「시작」 구간)")
        runs = _a + _c
    return _run_into_baton(root, args, "verify.py",
                           ["compare", md] + list(args[1:3]), "5-대조.md", "⑤ⓐⓑ 자동", runs,
                           merge=_file_mode)


def cmd_wrap(root, args):
    """마무리 한 번에 — ⑥ 렌더를 띄워 두고 그동안 ③ 검사 → ⑤ 대조(ⓒ 근거 포함)를 돌린 뒤 게이트.

    ★ 병렬 (2026-11-08) — 렌더는 4-편집로그만 읽고(baton.DEPS) 한글을 띄우느라 가장 오래 걸린다.
      검사·대조는 렌더를 기다릴 이유가 없다. 대조는 검사 배턴을 읽으므로 둘은 차례로 돈다.
      각 단계는 따로 도는 `cli.py` 라 배턴·출력이 평소와 같다. 게이트는 셋이 다 끝난 뒤.
    """
    import subprocess
    import threading
    if not args:
        out("사용 — wrap <질의> [--no-render]"); return 2
    q = [a for a in args if not a.startswith("--")]
    rows = _pick(root, " ".join(q), open_only=False)
    if _one(rows, " ".join(q), "`wrap` (마무리 묶음)") is None:
        return 1
    me = os.path.abspath(__file__)
    base = [sys.executable, me, "--root", root]
    query = " ".join(q)          # ★ 사용자가 준 질의 그대로 — 여기서 하나로 풀렸으니 하위 명령도 같은 것을 고른다

    def _cli(cmd):
        r = subprocess.run(base + [cmd, query], env=_enc.env(), **_enc.RUN)
        return r.returncode, (_enc.text(r.stdout) + _enc.text(r.stderr)).rstrip()

    got = {}
    th = None
    if "--no-render" not in args:
        th = threading.Thread(target=lambda: got.__setitem__("render", _cli("render")))
        th.start()
    out("과업 %s — 렌더%s · 검사 → 대조 를 함께 돈다" % (rows[0]["rel"], "" if th else "(건너뜀)"))
    got["check"] = _cli("check")
    got["verify"] = _cli("verify")
    if th:
        th.join()
    for k, title in (("check", "③ 검사"), ("verify", "⑤ 대조 (ⓐⓑⓒ)"), ("render", "⑥ 렌더")):
        if k not in got:
            continue
        rc, txt = got[k]
        tail = [l for l in txt.splitlines() if l.strip()][-6:]
        out("")
        out("══ %s — exit %d" % (title, rc))
        for l in tail:
            out("  " + l)
    out("")
    out("══ 게이트")
    return cmd_gate(root, [query])


def cmd_research(root, args):
    """① 내용 조사 — 새 결재건에서 필요할 때만 (① §0-1). 판단을 찍고 `_작업/1-조사.md` 틀을 둔다.

    코드는 검색하지 않는다 — 검색·읽기·인사이트는 AI 가 웹 도구로 한다.
    여기서 하는 일은 셋: ① 이 과업에 조사가 필요한지 근거와 함께 찍는다 ② 검색 갈래를 제안한다
    ③ 결과를 담을 틀을 만든다(있으면 건드리지 않는다). 서식 레퍼런스는 이 단계와 무관하다(②).
    """
    if not args:
        out("사용 — research <질의>"); return 2
    rows = _pick(root, " ".join(args), open_only=False)
    if _one(rows, " ".join(args), "`research` (내용 조사)") is None:
        return 1
    task = rows[0]["path"]
    h = filing.research_hint(task)
    out("과업 %s" % rows[0]["rel"])
    out("조사 판단 — %s · %s" % (h["need"], h["why"]))
    p = baton.path(task, filing.RESEARCH)
    if os.path.isfile(p):
        out("→ `_작업/%s` 이 이미 있다 — 이어서 채운다 (덮어쓰지 않는다)" % filing.RESEARCH)
        return 0
    if h["need"] == "생략 가능":
        out("→ 조사 없이 간다. 원고에 「조사: 생략 — %s」 한 줄을 남긴다. 그래도 하려면 `_작업/%s` 를 직접 만든다"
            % (h["why"], filing.RESEARCH))
        return 0
    body = filing.research_scaffold(task, root)      # ★ 파일을 열기 전에 — 열면 「이미 함」으로 읽힌다
    baton.ensure(task)
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    out("→ `_작업/%s` 틀을 만들었다. 갈래별 검색을 **한 턴에 함께** 보내고(병렬), 출처·인사이트·원고 반영 표를 채운다" % filing.RESEARCH)
    out("  읽어라 — %s (누가·언제·어디서·무엇을·어떻게·왜)" % filing.doc_path("ref-sources.md"))
    out("  공고 갈래 — `kstartup \"<낱말>\" --task \"<과업>\"` · 법령 — `law \"<법령명>\" 제N조` · 상태 — `doctor --sources`")
    out("  원고에는 「조사: 함 (1-조사.md)」 한 줄 + 반영한 절. 서식은 레퍼런스 그대로 (① §0-1)")
    return 0


def cmd_study(root, args):
    """기준본 읽기 — 원고를 쓰기 **전에** (① §0-3 · 3.1).

    `pick` 과 같은 순위로 기준본을 골라 뼈대(장 구성과 장마다 쓴 양) · 분량 · 구성 대조 틀 · 전문을
    `_작업/1-기준본.md` 에 쓴다. 원고는 그것을 읽고 「기준본에서 읽은 것」·「구성 대조」 절을 둔다 —
    게이트 ① · `confirm` · `build` 가 그 두 절을 본다. 다시 돌리면 새로 쓴다(기준본이 바뀌었을 수 있다).
    """
    import study as stmod
    if not args:
        out("사용 — study <질의>"); return 2
    rows = _pick(root, " ".join(args), open_only=False)
    if _one(rows, " ".join(args), "`study` (기준본 읽기)") is None:
        return 1
    task = rows[0]["path"]
    if rows[0].get("state") == "기결재":
        out("❌ 기결재 과업이다 — `study` 는 새로 쓸(미결재) 과업에서 돌린다. 기결재 폴더에는 아무것도 쓰지 않는다 (잠금 5)")
        return 1
    baton.ensure(task)
    p, n = stmod.write(task, root, out=out)
    out("과업 %s" % rows[0]["rel"])
    t = io.open(p, encoding="utf-8").read()
    _tl = next((ln for ln in t.splitlines() if ln.startswith("단계 — ")), "")
    if _tl:
        out(_tl)
    if not n:
        keys = stmod.study_keys(t)
        out("같은 종류 결재본이 없다 — **서식 입히기**로 짓는다. 구성은 유형 표준 구성(%d장), 서식은 %s"
            % (len(keys), "기본 골격" if stmod.NONE_RE.search(t) else "기관의 다른 결재본(서식 후보)"))
        if stmod.NONE_RE.search(t):
            out("  ★ 받아 둔 결재본이 있으면 먼저 들인다 — `bring <결재본.hwpx> --business … --project … --no … --date …` (setup 「다른 곳의 결재본 들이기」) → `study` 다시")
            out("    다운로드·임시 폴더에 둔 결재본은 읽지 않는다. 그대로 지으면 이 기관의 구성·분량이 아니라 기본 골격을 닮는다")
        out("→ `_작업/%s` — **끝까지 읽고** 원고를 쓴다. 원고에 둘 절 — `## 구성 대조`(표준 구성 %d장 빠짐없이 · 같음이 아니면 사유)%s"
            % (stmod.NAME, len(keys), "" if stmod.NONE_RE.search(t) else " · `## 기준본에서 읽은 것`(서식원의 쓰는 방식 세 줄 이상)"))
        out("  짓기는 BUILDS 에 compose=\"<원고 절 머리>\" — 서식원 모양에 원고를 얹는다. 서식원 글이 남으면 빌드가 멈춘다 (④ §2.1)")
        return 0
    for ln in t.splitlines():
        if ln.startswith("| 공문 ") or ln.startswith("| 붙임"):
            if "| 기준본 장 |" in ln or ln.count("|") > 8:
                continue
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if len(cells) >= 7:
                out("  %s %s순위 — %s · 서술 %s · 문단 %s · 표 %s" % (cells[0], cells[1], cells[2].strip("`"), cells[3], cells[4], cells[6]))
    keys = stmod.study_keys(t)
    out("→ `_작업/%s` — 뼈대 %d장 · 분량 · 구성 대조 틀 · 전문" % (stmod.NAME, len(keys)))
    out("  **이 파일을 끝까지 읽고** 원고를 쓴다. 가져오는 것은 구성·분량·쓰는 방식 — 사실(번호·날짜·수치·이름)은 이번 자료에서")
    out("  원고에 둘 절 — `## 기준본에서 읽은 것`(세 줄 이상) · `## 구성 대조`(기준본 장 %d개 빠짐없이 · 같음이 아니면 사유)" % len(keys))
    out("  원고를 보일 때 구성 대조 표를 함께 보인다 → `confirm` (없으면 confirm·build 가 멈춘다 · 게이트 ①)")
    # ★ 실제 세션 시험 — 기준본을 읽기 전에 쓴 원고가 남아 있으면, 그 원고에 구성 대조를 덧대어 옛 구성(장 하나 뺌)을 그대로 지었다
    if os.path.isfile(baton.path(task, "1-원고.md")) and not stmod._section(baton.read(task, "1-원고.md") or "", "구성 대조"):
        out("⚠ 원고(`1-원고.md`)가 이미 있다 — 기준본을 읽기 전에 쓴 원고다. 구성 대조로 덧대지 말고, 위 뼈대에서 다시 출발해")
        out("   장 구성·항목·분량을 기준본에 맞춰 고쳐 쓴다. 옛 원고와 달라진 곳은 원고를 보일 때 함께 알린다")
    return 0


def _task1(root, args, what):
    rows = _pick(root, args[0] if args else "", open_only=False) if args else []
    if not args or _one(rows, args[0], what) is None:
        return None, None
    return rows[0]["path"], rows[0]["rel"]


def _pop_src(args):
    """`--src "<어디>"` — 사용자 말을 **이번 대화가 아닌 기록에서** 옮겼으면 그 자리(예: `0-공간.md 53줄`).

    ★ 2026-11-09 — 장부의 「사용자 말」이 기록(0-공간.md)의 문구와 글자가 달랐다. 이번 대화의 말인지,
      기록을 옮기며 다듬은 것인지 장부만으로는 알 수 없었다. 출처를 남기고 게이트가 그대로 보인다.
    """
    a = list(args)
    src = None
    if "--src" in a:
        i = a.index("--src")
        src = a[i + 1].strip() if i + 1 < len(a) else None
        del a[i:i + 2]
    return a, src


def _pop_opt(a, name):
    """`--name 값` 을 꺼낸다 — (남은 인자, 값 또는 None)."""
    a = list(a)
    if name in a:
        i = a.index(name)
        v = a[i + 1] if i + 1 < len(a) else ""
        del a[i:i + 2]
        return a, v
    return a, None


def cmd_fix(root, args):
    """지적 — fix <과업> "<사용자 말 그대로>" --layer 문구|서식|판단 [--file <산출물>] [--tag <꼬리표>] [--src <출처>] (2.31).

    사용자 지적이 오면 **층부터** 가른다(도면 9 §7 · 해결 방향 ㄷ). 고칠 줄을 찾기보다 처음 판단이 맞았는지부터 본다.
      문구 — 낱말·숫자·문장 하나      → 편집에 그 자리만 다시 맡긴다(지시문에 지적 원문이 들어간다)
      서식 — 정렬·표·글꼴·쪽 나눔     → 편집에 다시 맡긴다
      판단 — 기준본·읽는 사람·구성·무엇을 남기고 뺄지 → 앞 판단으로 되돌린다(`baton revert`) · `_개선.md` 에 대기 줄
    층은 **메인이 고른다** — 없으면 멈춘다. 장부에 사용자 말 그대로 남고 게이트가 사용자에게 보인다.
    """
    import datetime
    import proof
    a, src = _pop_src(args)
    a, layer = _pop_opt(a, "--layer")
    a, fname = _pop_opt(a, "--file")
    a, tag = _pop_opt(a, "--tag")
    a, where = _pop_opt(a, "--where")
    if len(a) < 2 or not a[1].strip():
        out("사용 — fix <과업> \"<사용자 말 그대로>\" --layer 문구|서식|판단 [--file <산출물>] [--tag <꼬리표>] [--where <어디>] [--src <출처>]")
        return 2
    if where and where not in filing.IMP_WHERE:
        out("`--where` 는 %s 중 하나다 (준 값: %r)" % (" · ".join(filing.IMP_WHERE), where)); return 2
    if layer not in proof.FIX_LAYERS:
        out("❌ 층을 고르지 않았다 — `--layer 문구|서식|판단`. 고칠 줄을 찾기 전에 **어느 층의 지적인지**부터 가른다")
        out("   문구 — 낱말·숫자·문장 하나 · 서식 — 정렬·표·글꼴·쪽 나눔")
        out("   판단 — 기준본·읽는 사람·구성·무엇을 남기고 뺄지 (문구·서식으로 보여도 같은 지적이 되풀이되면 판단이다)")
        return 2
    task, rel_ = _task1(root, a[:1], "`fix`")
    if not task:
        return 1
    file_ = None
    if fname:
        key = fname.replace(" ", "").replace("\\", "/")
        fs = proof.finals(task)
        hits = [r for r in fs if r.replace(" ", "") == key or os.path.basename(r).replace(" ", "") == key] or \
               [r for r in fs if key in r.replace(" ", "")]
        if len(hits) != 1:
            out("❌ 산출물을 하나로 못 골랐다 — %r → %s" % (fname, " · ".join(hits) if hits else "없음"))
            out("   최종층: %s" % " · ".join(fs))
            return 1
        file_ = hits[0]
    rev = baton.info(task, "2-판단.md").get("rev")
    jk = proof.judge_key(task)
    words = a[1].strip()
    proof.add(task, "fix", {"layer": layer, "words": words, "src": src or "이번 대화", "file": file_,
                            "tag": tag or "", "judge_rev": rev, "judge_key": jk})
    q = os.path.basename(task)
    out("지적을 남겼다 — %s 층%s · 「%s」" % (layer, (" · " + file_) if file_ else "", words))
    if layer in ("문구", "서식"):
        n = proof.fix_repeats(proof.load(task), file_, jk, rev)
        if n >= proof.FIX_ESCALATE:
            out("")
            out("★ 같은 산출물에 문구·서식 지적이 %d회차째다(같은 판단 · 편집에 다시 맡긴 회차로 센다) — **판단 층으로 올려 처음 판단부터 다시 본다**" % n)
            out("   기준본이 맞았나 · 읽는 사람을 맞게 잡았나 · 구성이 맞나 → `fix \"%s\" \"<사용자 말>\" --layer 판단`" % q)
            out("   덧대어 고치기만 되풀이하면 같은 지적이 또 온다 (문제 3)")
        else:
            out("다음 — 편집에 그 자리만 다시 맡긴다: `dispatch \"%s\" editor` (이 지적 원문이 지시문에 들어간다)" % q)
            out("   서브에이전트가 없으면 이 세션이 `4-편집.py` 를 고쳐 `build` (같은 판단에서 %d회차 지적 · 한 말에 든 지적은 한 회차)" % n)
        return 0
    # 판단 층 — 앞 판단으로 되돌리고, 대장에 대기 줄
    out("")
    out("다음 — 앞 판단으로 되돌린다:")
    out("   기준본·구성이면     `baton \"%s\" revert 2-판단.md \"%s\"`" % (q, words[:40].replace('"', "'")))
    out("   읽는 사람·남길 것이면 `baton \"%s\" revert 1-원고.md \"%s\"`" % (q, words[:40].replace('"', "'")))
    out("   그다음 `route` — 되돌린 구간부터 읽을 문서를 짚어 준다")
    p = filing.improvements_path(root) or filing.improvements_ensure(root)
    if p:
        day = datetime.date.today().isoformat()
        # ★ 2.35 — 판단 지적은 기본이 「관행」이다(기준본·읽는 사람·구성 = 이 기관이 문서를 쓰는 방식).
        #   배포자에게 가지 않고 이 폴더에 반영된다. 스킬의 틀이 모자라서 생긴 지적일 때만 `--where 스킬|코드|문서`.
        where = where or "관행"
        what = "판단 지적 — %s: %s (%s)" % (tag or "꼬리표 없음", words[:40], q[:40])
        act = ("이 폴더의 규칙으로 올릴지 검토 — `_설정.md` · `_사례.md` (같은 판단 지적이 되풀이되면)" if where == "관행"
               else "스킬 쪽 틀 보강 검토(같은 판단 지적이 되풀이된다)")
        line = "| %s | %s | %s | %s | %s |\n" % (day, what.replace("|", "/"), act, "대기", where)
        _append_line(p, line)
        out("→ `_개선.md` 에 대기 줄을 남겼다 — %s" % line.strip())
        if where == "관행":
            out("   「관행」 줄은 배포자에게 보내지 않는다 — 이 폴더에 반영한다. 스킬의 틀이 모자라서 생긴 지적이면 `--where 스킬`")
    else:
        out("⚠ `_개선.md` 를 찾지도 만들지도 못했다 — 판단 지적이 대장에 안 남았다")
    return 0


def cmd_links(root, args):
    """바로가기 점검 — links [--all] · 결재건 바로가기 만들기 — links --sync [<과업>] (2.32 · 도면 9 §8).

    점검은 읽기만 한다: 끊김 · 판독 불가 · 대상 드라이브 섞임 · 대상이 결재건 안(결재 전환 때 끊긴다) ·
    붙임문서 안 바로가기(붙임은 실물이어야 한다 · D8) · 260자를 넘는 경로.
    """
    import store
    if "--sync" in args:
        rest = [a for a in args if a != "--sync"]
        only = None
        if rest:
            only, _rel = _task1(root, rest[:1], "`links --sync`")
            if not only:
                return 1
        return store.sync_links(root, only=only, out=out)
    show_all = "--all" in args
    xs = store.scan_links(root)
    live = [x for x in xs if not x["trash"]]
    n = lambda k, v=None: [x for x in live if (x[k] == v if v is not None else x[k])]
    ok_, cut, bad = n("state", "정상"), n("state", "끊김"), n("state", "판독 불가")
    out("바로가기 %d개 — 정상 %d · 끊김 %d · 판독 불가 %d%s" % (
        len(live), len(ok_), len(cut), len(bad),
        ("  (치워 둔 `_to_delete/` 안 %d개는 따로)" % (len(xs) - len(live))) if len(xs) != len(live) else ""))
    drives = {}
    for x in live:
        drives[x["drive"] or "(경로 없음)"] = drives.get(x["drive"] or "(경로 없음)", 0) + 1
    if drives:
        out("대상 드라이브 — %s" % " · ".join("%s %d" % kv for kv in sorted(drives.items())))
    pre = filing.settings(root).get("새 접두") or ""
    want = pre[:2].upper() if len(pre) > 1 and pre[1] == ":" else None
    mixed = [x for x in live if want and x["drive"] and x["drive"] != want]
    # ★ §12 접두로 따라간 다른 드라이브는 이 환경에서는 열린다 — ⚠ 목록이 아니라 한 줄 안내로 (2.32.1 시험: C: 88 이 전부 ⚠)
    mixed_ok = [x for x in mixed if x["state"] == "정상"]
    cap = None if show_all else 15
    for title, rows, mark in (("끊김 — 대상이 없다", cut, "❌"), ("판독 불가 — 바로가기가 깨졌다", bad, "❌"),
                              ("붙임문서 안 바로가기 — 붙임은 실물이어야 한다(D8)", n("in_attach"), "❌"),
                              ("대상이 결재건 안 — 결재 전환 때 폴더 이름이 바뀌어 끊긴다(원본은 보관처에)", n("in_task"), "⚠"),
                                                            ("260자를 넘는 경로 — 탐색기·한글·전자결재 올리기 창이 막힌다", n("long"), "⚠")):
        if rows:
            out("%s %s — %d" % (mark, title, len(rows)))
            for x in rows[:cap]:
                out("     %s%s" % (x["rel"], (" → %s" % x["abs"]) if x["abs"] and x["state"] != "정상" else ""))
            if cap and len(rows) > cap:
                out("     … %d개 더 (`links --all`)" % (len(rows) - cap))
    if mixed_ok:
        out("ⓘ 새 접두(%s)가 아닌 드라이브 %d — 이 환경에서는 따라간다(§12 접두 또는 그 경로가 있다). 다른 PC 에서는 그 드라이브가 있어야 열린다 · "
            "이관(`migrate`) 때 결재건 바로가기 하나로 바뀐다" % (want, len(mixed_ok)))
        # ★ 최근에 고쳐 쓰인 것 — 무엇이 바로가기를 다시 썼는지 시각으로 가린다 (2.32.2 시험: 동기화 직후 31개가 C: 로)
        import datetime as _dt
        _now = _dt.datetime.now().timestamp()
        _rec = sorted(((os.path.getmtime(x["path"]), x) for x in mixed_ok if _now - os.path.getmtime(x["path"]) <= 3 * 86400),
                      key=lambda t: -t[0])
        if _rec:
            out("ⓘ 그 가운데 최근 3일 안에 고쳐 쓰인 것 %d — 시각이 몰려 있으면 그때 돈 것(동기화·탐색기에서 열기·다른 도구)이 고쳐 썼다:" % len(_rec))
            for mt, x in _rec[:cap or len(_rec)]:
                out("     %s  %s" % (_dt.datetime.fromtimestamp(mt).strftime("%m-%d %H:%M"), x["rel"]))
            if cap and len(_rec) > cap:
                out("     … %d개 더 (`links --all`)" % (len(_rec) - cap))
    if not live:
        out("(바로가기가 없다)")
    return 1 if (cut or bad or n("in_attach")) else 0


def cmd_mirror(root, args):
    """두 벌 보관 — mirror [<보관처>] [--apply] · 충돌 맞추기 — mirror --keep ①|② "<경로 일부>" "<사용자 말>" (2.32)."""
    import store
    if "--keep" in args:
        i = args.index("--keep")
        rest = args[i + 1:]
        if len(rest) < 3 or rest[0] not in ("①", "②") or not rest[2].strip():
            out("사용 — mirror --keep ①|② \"<경로 일부>\" \"<사용자 말 그대로>\""); return 2
        return store.keep(root, rest[0], rest[1], rest[2].strip(), out=out)
    name = next((a for a in args if not a.startswith("--")), None)
    return store.mirror(root, name, apply="--apply" in args, out=out)


def cmd_form(root, args):
    """빈 양식 — form "<양식 이름 일부>" [<과업>] (2.32.1). 같은 사업의 서식 ② 최신 판 → 없으면 ① 같은 배포처 최신 배포일(⚠).

    읽기만 한다. 고른 판을 붙임으로 쓰려면 BUILDS 에 `source=` 로 이 경로를 적는다(2-clone 「빈 양식」).
    """
    import store
    if not args:
        out("사용 — form \"<양식 이름 일부>\" [<과업>]"); return 2
    task = None
    if len(args) > 1:
        task, _rel = _task1(root, args[1:2], "`form`")
        if not task:
            return 1
    pick, others, why = store.find_form(root, args[0], task)
    if not pick:
        out("❌ %s — 받은 빈 양식이면 서식 보관처 ② `<받은 건 경로>/<배포처>/` 에 두고 다시 (⓪ §2-4)" % why)
        return 1
    out("고른 판 — %s" % os.path.relpath(pick["path"], root))
    out("   %s · 배포처 %s · 배포일 %s (%s)" % (why, pick["person"], pick["day"], pick["src"]))
    if pick.get("rel_task"):
        out("   받은 건 — %s" % pick["rel_task"])
    if others:
        out("다른 판 %d개:" % len(others))
        for h in sorted(others, key=lambda h: h["day"], reverse=True)[:8]:
            out("   %s %s  %s" % (h["where"], h["day"], os.path.relpath(h["path"], root)))
    out("")
    out("붙임으로 쓰려면 — `_작업/4-편집.py` BUILDS 에 `source=r\"%s\"` (원본은 보관처에 그대로 · 붙임은 사본)" % pick["path"])
    return 0


def cmd_who(root, args):
    """사람·업체·배포처 하나 — who <이름> (① 목록과 ② 의 결재건 목록 · 2.32)."""
    import store
    if not args:
        out("사용 — who <이름>"); return 2
    return store.who(root, " ".join(args), out=out)


def cmd_migrate(root, args):
    """이관 — migrate [<보관처>] [--apply] (2.32 · 도면 9 §8-7). 기본은 미리보기 · 실행은 보관처 하나씩."""
    import store
    name = next((a for a in args if not a.startswith("--")), None)
    if "--apply" in args and not name:
        out("❌ 실행은 보관처 하나씩 — `migrate \"<보관처>\" --apply` (한 번에 하나 · 드라이브 동기화가 끝난 뒤)"); return 2
    return store.migrate(root, name, apply="--apply" in args, out=out)


def cmd_confirm(root, args):
    """원고 확인 기록 — confirm <과업> "<사용자 말 그대로>" (proof.py · ① §7).

    원고를 사용자에게 보였고, 사용자가 진행을 말했을 때만 쓴다. 말은 **사용자 말 그대로** —
    모델이 지어낸 승인은 승인이 아니다. 원고 지문과 함께 남아, 원고가 바뀌면 게이트가 알린다.
    """
    import proof
    args, src = _pop_src(args)
    if len(args) < 2 or not args[1].strip():
        out("사용 — confirm <과업> \"<사용자 말 그대로>\" [--src \"<그 말이 적힌 곳>\"]"); return 2
    task, rel_ = _task1(root, args[:1], "`confirm`")
    if not task:
        return 1
    sh = proof.wonko_sha(task)
    if not sh:
        out("❌ `_작업/1-원고.md` 가 없다 — 확인할 원고가 없다"); return 1
    # ★ 3.1 — 구성 대조가 덜 된 원고에는 확인을 남기지 않는다. 사용자가 기준본과 어디가 다른지 보고 승인해야 한다
    _b, _w = filing.judge_구성(task)
    if _b and filing._since(task, "1-원고.md", "3.1"):
        out("❌ 원고 확인을 남기지 않았다 — 기준본 대조가 덜 됐다 (① §0-3)")
        for x in _b:
            out("   · %s" % x)
        out("   `study \"%s\"` → 원고에 두 절을 채우고, 원고와 함께 「구성 대조」 표를 사용자에게 보인 뒤 다시 confirm"
            % (args[0]))
        return 1
    # ★ 3.2 — 공문 요지 점검은 막지 않는다(필요한 내용이 기계식으로 빠지면 안 된다). 판단 거리를 확인 때 함께 보인다
    _w = _w + filing.judge_간결(task)[1]
    # ★ 3.1 — ⑤ⓐ 원고 검사를 지금 원고로 돌렸나. 실제 세션 시험에서 원고를 쓰고 ⓐ 없이 바로 보였다(건너뛴 단계)
    _va = filing.verify_a_state(task)
    if _va != "됨" and filing._since(task, "1-원고.md", "3.1"):
        out("❌ 원고 확인을 남기지 않았다 — ⑤ⓐ 원고 검사를 %s (① §7)" % ("안 돌렸다" if _va == "없음" else "고친 원고로 다시 돌리지 않았다"))
        out("   `verify \"%s\"` → 걸린 것(❌)을 원고와 함께 사용자에게 보이고, 사용자가 진행을 말하면 다시 confirm" % args[0])
        return 1
    for x in _w:                                     # ★ 3.1 — 원고가 기준본보다 길다 같은 경고는 확인 때 사용자에게 보인다
        out("⚠ %s" % x)
    rec = proof.add(task, "confirm", {"what": "원고", "sha": sh, "words": args[1].strip(), "src": src or "이번 대화"})
    out("원고 확인을 남겼다 — %s · 원고 지문 %s · 사용자: 「%s」" % (rel_, sh, rec["words"]))
    return 0


def cmd_seen(root, args):
    """렌더 소견 — seen <과업> "<산출물 이름 일부>" "1쪽: …" "2쪽: …" … (proof.py · ⑤ §5).

    쪽 이미지를 Read 로 **연 뒤에** 쪽마다 본 것을 한 줄씩 적는다 — 「이상 없음」만 적지 말고
    무엇이 어디 있었는지(표·줄맞춤·쪽 넘김). 산출물 지문과 함께 남아, 다시 빌드하면 다시 본다.
    """
    import proof
    if len(args) < 3:
        out("사용 — seen <과업> \"<산출물 이름 일부>\" \"1쪽: …\" [\"2쪽: …\" …]"); return 2
    task, rel_ = _task1(root, args[:1], "`seen`")
    if not task:
        return 1
    key = args[1].replace(" ", "").replace("\\", "/")
    _fs = proof.finals(task)
    # ★ 2026-11-09 — 경로·파일 이름이 **그대로 같은** 것을 먼저 고른다. 부분 일치만 쓰면 「「…」 ○○」 같은 제목 앞부분이
    #   공문과 붙임에 함께 걸려 「하나로 못 골랐다」가 났다
    hits = [r for r in _fs if r.replace(" ", "") == key or os.path.basename(r).replace(" ", "") == key]
    if not hits:
        hits = [r for r in _fs if key in r.replace(" ", "")]
    if len(hits) != 1:
        out("❌ 산출물을 하나로 못 골랐다 (%d개) — %s" % (len(hits), " · ".join(hits) or "최종층에 없다")); return 1
    r = hits[0]
    notes = [n.strip() for n in args[2:] if n.strip()]
    bad = [n for n in notes if len(re.sub(r"^\d+\s*쪽\s*[:：]?", "", n).strip()) < 6]
    if bad:
        out("❌ 쪽 소견이 너무 짧다 — 무엇이 어디 있었는지 적는다: %s" % " / ".join(bad)); return 1
    sh = proof.cfp(os.path.join(task, r))                  # 내용 지문 — 다른 PC 에서 다시 지어도 같다 (2.32.2)
    rt = ""
    try:
        with io.open(baton.path(task, "6-렌더.txt"), encoding="utf-8") as f:
            rt = f.read()
    except OSError:
        pass
    if not proof.same(os.path.join(task, r), proof.fps(rt).get(r)):
        out("❌ 이 산출물의 지금 판을 렌더한 기록이 없다 — `render <과업>` 을 먼저"); return 1
    n = proof.pages_in_render(rt, r) or 1
    if len(notes) < n:
        out("❌ %d쪽인데 소견이 %d줄 — 쪽마다 한 줄" % (n, len(notes))); return 1
    proof.add(task, "seen", {"file": r, "sha": sh, "pages": n, "notes": notes})
    out("렌더 소견을 남겼다 — %s · %d쪽" % (r, n))
    return 0


def cmd_allow(root, args):
    """사용자 예외 — allow <과업> <검사기호> "<사용자 말 그대로>" [--file "<산출물 일부>"].

    사용자가 **지시해서** 차단 검사를 넘길 때만 (예: ⑩ 서술 열 양쪽 정렬 ↔ 「왼쪽 정렬로」).
    게이트는 그 ❌ 를 ⚠ 로 내리고 「사용자 예외」로 사용자에게 보인다. 모델 판단으로 쓰지 않는다.
    """
    import proof
    a, src = _pop_src(args)
    f = None
    if "--file" in a:
        i = a.index("--file"); f = a[i + 1] if i + 1 < len(a) else None; del a[i:i + 2]
    if len(a) < 3 or not a[2].strip():
        out("사용 — allow <과업> <검사기호> \"<사용자 말 그대로>\" [--file \"<산출물 일부>\"]"); return 2
    task, rel_ = _task1(root, a[:1], "`allow`")
    if not task:
        return 1
    mark = a[1].strip()[:1]
    if mark not in [c[0] for c in filing.CHECKS] and mark not in filing.EXTRA_ALLOW:
        out("❌ 모르는 검사기호 — `checks` 로 본다: %s" % a[1]); return 1
    fr = None
    if f:
        hits = [r for r in proof.finals(task) if f.replace(" ", "") in r.replace(" ", "")]
        fr = hits[0] if len(hits) == 1 else None
    proof.add(task, "allow", {"mark": mark, "file": fr, "words": a[2].strip(), "src": src or "이번 대화"})
    out("사용자 예외를 남겼다 — %s %s · 「%s」 · 게이트가 사용자에게 그대로 보인다" % (mark, fr or "(산출물 전체)", a[2].strip()))
    return 0


def cmd_absorb(root, args):
    """손질본 흡수 — absorb <과업> [--apply] (proof.py · ⓔ 2026-11-08).

    사용자가 한글에서 고친(이름까지 바꾼) 판을 정본으로 받는다. 기본은 미리보기, `--apply` 로 실행.
      ① 한글이 켜져 있으면 멈춘다 — 「저장하지 말고 닫으라」
      ② 빌드 로그와 다른 산출물·로그에 없는 산출물을 찾는다(이름이 바뀐 것은 본문이 닮은 옛 산출물과 짝짓는다)
      ③ `_작업/_복제원/{YYMMDD}_복제원_사용자 손질본({HHMM}) <이름>` 으로 보관하고 장부에 지문을 남긴다
      ④ 바뀐 표기를 맞대 보인다 — 공문 붙임 줄 ↔ 붙임 파일명 · 공문 파일명 ↔ 제목 · 같은 문서 안 「…」 표기
      ⑤ 할 일을 찍는다 — BUILDS 의 source·output, 원고 해당 절(textdiff), 공문 붙임에 없는 붙임문서/ 파일
    """
    import proof
    import absorb as ab
    a = [x for x in args if x != "--apply"]
    task, rel_ = _task1(root, a[:1], "`absorb`")
    if not task:
        return 1
    return ab.run(task, root, apply="--apply" in args, out=out)


def cmd_opendata(root, args):
    """바깥 출처 상태 — 공공데이터 키·법령 서버·국내 공개 API 목록 스킬 (ref-sources)."""
    import opendata
    return opendata.status(out=out, ping="--ping" in args)


def cmd_kstartup(root, args):
    """K-Startup 공고·사업 소개 조회 (① 내용 조사 · ref-sources §3).

    kstartup "<낱말>" [--biz] [--region <지역>] [--since YYYYMMDD] [--all] [--rows N] [--task "<과업>"]
    키가 없으면 조회하지 않고 웹 길을 알려 준다 — 키를 묻지도 받지도 않는다.
    """
    import opendata
    a = list(args)

    def opt(k, d=None):
        if k in a:
            i = a.index(k)
            v = a[i + 1] if i + 1 < len(a) else d
            del a[i:i + 2]
            return v
        return d
    kind = "biz" if "--biz" in a else "ann"
    open_only = "--all" not in a
    a = [x for x in a if x not in ("--biz", "--all")]
    region, since, rows, task_q = opt("--region"), opt("--since"), opt("--rows", "20"), opt("--task")
    q = " ".join(a).strip()
    if not q:
        out("사용 — kstartup \"<낱말>\" [--biz] [--region <지역>] [--since YYYYMMDD] [--all] [--rows N] [--task \"<과업>\"]")
        return 2
    try:
        total, items = opendata.kstartup(q, kind, region, since, open_only, rows)
    except opendata.Unavailable as e:
        out("✗ %s" % e)
        out("  → 웹으로 연다: %s (검색창에 「%s」) — 읽은 공고는 1-조사.md 출처 표에 적는다" % (opendata.KSTARTUP_WEB, q))
        return 1
    title = "%s — 「%s」%s%s · %d건 중 %d건 · 조회 %s" % (
        opendata.KSTARTUP[kind]["name"], q, (" · 지역 " + region) if region else "",
        "" if (kind == "biz" or open_only) else " · 마감 포함", total, len(items),
        __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"))
    body = opendata.table(items, kind)
    out(title)
    out(body)
    if task_q:
        rows_ = _pick(root, task_q, open_only=False)
        if _one(rows_, task_q, "`kstartup --task`") is None:
            return 1
        if opendata.append_research(rows_[0]["path"], title, body):
            out("→ `_작업/1-조사.md` 에 덧붙였다 — 읽은 공고만 「출처」 표로 옮기고 인사이트를 뽑는다")
        else:
            out("⚠ `_작업/1-조사.md` 가 없다 — 먼저 `research \"%s\"`" % task_q)
    return 0


def cmd_law(root, args):
    """법령 조문 한 번 보기 — law "<법령명>" [제N조|제N조의M|별표N] (ref-sources §2).

    AI 는 법령 MCP 도구(search_law → get_law_text)를 쓰는 것이 먼저다. 이 명령은 도구가 안 붙은
    앱에서도 같은 서버를 부르는 길이고, `cite` 가 쓰는 것과 같은 길이다.
    """
    import opendata
    import re as _re
    if not args:
        out("사용 — law \"<법령명>\" [제N조|별표N]"); return 2
    art = args[-1] if len(args) > 1 and _re.match(r"^(제\d+조(의\d+)?|별표\d+)$", args[-1].replace(" ", "")) else None
    name = " ".join(args[:-1] if art else args)
    try:
        hit = opendata.law_find(name)
    except opendata.Unavailable as e:
        out("✗ %s — 법령 MCP 도구나 https://www.law.go.kr 로 본다" % e); return 1
    if not hit:
        out("✗ 법제처에 이름이 정확히 같은 법령·행정규칙이 없다: 「%s」 — 기관 자체 규정이면 `_규정/` 원문을 본다" % name)
        return 1
    out("「%s」 %s · 공포 %s · 시행 %s%s" % (hit["name"], hit["kind"], opendata.ymd(hit["promul"]),
                                       opendata.ymd(hit["effect"]), " · 행정규칙(%s)" % hit["ministry"] if hit["admin"] else ""))
    if not art:
        return 0
    if hit["admin"] or not hit["mst"]:
        out("행정규칙 조문은 법령 MCP 도구(execute_tool · get_admin_rule, id %s)로 본다" % hit["admin_id"]); return 0
    a = art.replace(" ", "")
    lines = opendata.law_annex(hit["name"], a[2:]) if a.startswith("별표") else opendata.law_article(hit["mst"], a)
    for l in lines[:80]:
        out(l)
    return 0


def cmd_cite(root, args):
    """⑤ⓒ 근거 대조만 — `_작업/5-근거.md` 를 고치고(판정 칸은 남긴다) 요약을 찍는다.

    `verify` 가 같은 일을 함께 한다. 판정을 적고 나서 다시 세어 보고 싶을 때 이것만 부른다.
    """
    import cite
    if not args:
        out("사용 — cite <질의>"); return 2
    rows = _pick(root, " ".join(args), open_only=False)
    if _one(rows, " ".join(args), "`cite` (근거 대조)") is None:
        return 1
    out("과업 %s" % rows[0]["rel"])
    return cite.run(rows[0]["path"], root, out=out)


def cmd_rel(root, args):
    """⑲ — 과업 폴더 안 공문들의 「1. 관련」 표기가 갈렸는가. 배턴을 쓰지 않는다(파일 하나의 일이 아니다)."""
    import subprocess
    q = " ".join(args)
    rows = _pick(root, q, open_only=False) if q else []
    target = rows[0]["path"] if rows else root
    p = os.path.join(HERE, "rel.py")
    if not os.path.isfile(p):
        out("❌ rel.py 가 없다"); return 1
    r = subprocess.run([sys.executable, p, target], env=_enc.env(), **_enc.RUN)
    out("대상 %s" % os.path.relpath(target, root))
    out(_enc.text(r.stdout).rstrip() or "(출력 없음)")
    if _enc.text(r.stderr).strip(): out("[stderr] " + _enc.text(r.stderr).strip()[:200])
    return r.returncode


def cmd_struct(root, args):
    """문서의 뼈대를 찍는다 — 문단 인덱스·표·누름틀·그림 (② §3-1 · 회차 D).

    ★ ②④ 가 매번 이 조각 코드를 손으로 짰다. **인덱스를 잘못 세면 엉뚱한 문단을 지운다** —
      그게 이 명령이 생긴 이유다.
    """
    import tempfile, zipfile, atexit, shutil, re
    if not args:
        out("사용 — struct <질의> [파일.hwpx]   또는   struct <파일.hwpx>"); return 2
    tgt = None
    if args[-1].lower().endswith((".hwpx", ".xml")) and os.path.exists(args[-1]):
        tgt = args[-1]
    else:
        rows = _pick(root, " ".join(args), open_only=False)
        if not rows:
            out("못 찾았다: %r" % " ".join(args)); return 1
        task = rows[0]["path"]
        # ★ `4-편집.py` 가 없는 과업(복제 전·회수 후)에서도 돌아야 한다 — struct 는
        #   **복제원을 고르기 전에** 쓰는 명령이기도 하다. BUILDS 가 없으면 폴더의
        #   hwpx 를 직접 집는다 (2026-08-16 회차 D 리뷰 — 전에는 traceback).
        ps = []
        try:
            import build as buildmod
            ps = buildmod.pairs(task, root)
        except Exception:
            pass
        if ps:
            tgt = ps[0][0]
        else:
            cands = [os.path.join(task, f) for f in sorted(os.listdir(task))
                     if f.lower().endswith(".hwpx")]
            ad = os.path.join(task, "붙임문서")
            if os.path.isdir(ad):
                cands += [os.path.join(ad, f) for f in sorted(os.listdir(ad))
                          if f.lower().endswith(".hwpx")]
            cands.sort(key=lambda p: not os.path.basename(p).startswith("공문 "))
            if not cands:
                out("과업에 hwpx 가 없다 — 파일 경로를 직접 준다"); return 1
            tgt = cands[0]
            if len(cands) > 1:
                out("(hwpx %d개 중 첫 번째 — 다른 것은 경로로 직접 준다)" % len(cands))
    sys.path.insert(0, HERE)
    import hwpx as E
    if tgt.lower().endswith(".hwpx"):
        d = tempfile.mkdtemp(prefix="struct-")
        atexit.register(shutil.rmtree, d, True)
        zipfile.ZipFile(tgt).extractall(d)
        E.load(d)
    else:
        out("hwpx 를 준다"); return 2
    out("── %s" % os.path.relpath(tgt, root))
    tops = E.tops()
    _fb, _fe = E.field_pairs()
    out("문단 %d개 · 표 %d개 · 누름틀 begin %d / end %d%s"
        % (len(tops), len(E.tables()), _fb, _fe, "" if _fb == _fe else "  ❌ 짝 불일치 (검사 ⑭)"))
    out("")
    for i, p in enumerate(tops):
        tb = next(p.iter(E.Q("tbl")), None)
        body = re.sub(r"[\s　]+", " ", E.raw(p)).strip()
        mark = ""
        if tb is not None:
            trs = tb.findall("hp:tr", E.NS)
            span = sum(1 for tc in tb.iter(E.Q("tc"))
                       if tc.find("hp:cellSpan", E.NS) is not None
                       and (int(tc.find("hp:cellSpan", E.NS).get("colSpan")) > 1
                            or int(tc.find("hp:cellSpan", E.NS).get("rowSpan")) > 1))
            mark = "[표 %sx%s%s%s] " % (
                tb.get("rowCnt"), tb.get("colCnt"),
                " 병합%d" % span if span else "",
                " 부유" if tb.get("treatAsChar") != "1" else "")
            if not body:
                body = re.sub(r"[\s　]+", " ",
                              "".join(E.txt(y) for y in trs[0].iter(E.Q("t")))).strip() if trs else ""
                body = "머리행: " + body
        if E.has_field(p):
            mark += "[누름틀] "
        pic = len(p.findall(".//*[@binaryItemIDRef]"))
        if pic:
            mark += "[그림 %d] " % pic
        out("%3d  %s%s" % (i, mark, body[:60]))
    out("")
    out("표 목록 — `E.tables()` 인덱스")
    for ti, tb in enumerate(E.tables()):
        trs = tb.findall("hp:tr", E.NS)
        h = re.sub(r"[\s　]+", " ",
                   "".join(E.txt(y) for y in trs[0].iter(E.Q("t")))).strip() if trs else ""
        out("  T%-2d %sx%s  %s" % (ti, tb.get("rowCnt"), tb.get("colCnt"), h[:56]))
    out("")
    m, tb = E.border_roles_scan()
    return 0


def _append_line(p, line):
    """표 끝에 한 줄 — **그 파일의 줄끝을 따른다**(2.35). LF 로만 덧붙이면 CRLF 파일에 줄끝이 섞인다(PC 실측 2.34)."""
    raw = io.open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if raw.count("\r\n") > raw.count("\n") / 2 else "\n"
    body = line.rstrip("\r\n")
    with io.open(p, "a", encoding="utf-8", newline="") as f:
        f.write(("" if not raw or raw.endswith(("\n", "\r")) else nl) + body + nl)


def cmd_case(root, args):
    """이 폴더의 사례 대장 `_사례.md` (2.35 · 설계안 A1·A2).

        case                                          현황 — 건수 · 같은 꼬리표가 셋 이상인 것
        case 가독성 "<제목>" "<무엇>" "<왜>" ["<가져갈 방향>" "<넘치면 안 되는 곳>"] [--tag <꼬리표>]
        case 판례 "<무엇을 만났나>" "<어떻게 판정했나>" "<근거>" "<다음엔>" [--tag <꼬리표>]

    ★ 가독성 사례·판례는 **이 기관의 것**이다. 스킬 문서로 올리지 않는다 — 올리면 다음 판에서 다른 기관의 규칙이 된다.
      같은 꼬리표가 세 번 쌓이면 이 폴더의 규칙(`_설정.md`)으로 올릴지 사용자에게 묻는다.
    """
    a, tag = _pop_opt(list(args), "--tag")
    if not a:
        d = filing.cases(root)
        if not d["path"]:
            out("사례 대장이 아직 없다 — 첫 `case 가독성 …` · `case 판례 …` 가 `_사례.md` 를 만든다")
            return 0
        out("사례 대장 — %s" % os.path.relpath(d["path"], root))
        out("  가독성 사례 %d건 · 판례 %d건" % (len(d["가독성"]), len(d["판례"])))
        for (k, t), n in sorted(d["tags"].items(), key=lambda kv: -kv[1]):
            out("  %s %s [%s] %d건%s" % ("★" if n >= filing.CASE_PROMOTE else "·", k, t, n,
                                       " — 이 폴더의 규칙으로 올릴 때다(`_설정.md` · 사용자에게 묻는다)" if n >= filing.CASE_PROMOTE else ""))
        return 0
    kind, rest = a[0], a[1:]
    need = {"가독성": 3, "판례": 4}
    if kind not in filing.CASE_KINDS or len(rest) < need.get(kind, 9) or not all(x.strip() for x in rest[:need.get(kind, 0)]):
        out(cmd_case.__doc__.split("★")[0].rstrip())
        return 2
    p, block = filing.case_add(root, kind, rest, tag=tag or "")
    if not p:
        out("❌ `_사례.md` 를 만들 자리가 없다 — 작업 폴더를 먼저 정한다(`setup --check`)"); return 1
    out("→ %s 에 덧붙였다 (%s)" % (os.path.relpath(p, root), kind))
    out(block)
    if tag:
        n = filing.cases(root)["tags"].get((kind, tag), 0)
        if n >= filing.CASE_PROMOTE:
            out("")
            out("★ 같은 꼬리표 [%s] 가 %d건이다 — **이 폴더의 규칙으로 올릴 때다.** 사용자에게 묻고 `_설정.md` 에 적는다" % (tag, n))
            out("   스킬 문서로는 올리지 않는다 — 스킬은 갱신본에 덮이고, 다른 기관에는 이 관행이 맞지 않는다")
    else:
        out("   `--tag <꼬리표>` 를 붙이면 같은 판단이 몇 번째인지 센다 (셋이면 규칙으로 올릴 때)")
    return 0


def cmd_note(root, args):
    """`_개선.md` 에 한 줄 남긴다 — 상태 낱말을 코드가 검사한다 (회차 D).

        note "걸린 것" "고칠 자리" [반영|대기|정정|기록] [코드|스킬|문서|운용]
    """
    import datetime
    if len(args) < 2:
        out("사용 — note \"무엇이 걸렸나\" \"어디를 고치면 되나\" [상태] [어디]")
        out("  상태 %s · 어디 %s" % (" ".join(filing.IMP_STATES), " ".join(filing.IMP_WHERE)))
        return 2
    what, act = args[0], args[1]
    st = args[2] if len(args) > 2 else "대기"
    if len(args) <= 3:
        out("⚠ 「어디」를 안 줬다 — 「코드」로 적는다. 스킬의 결함(코드·스킬·문서)인지 이 기관의 관행(관행)인지 가른다")
    wh = args[3] if len(args) > 3 else "코드"
    if st not in filing.IMP_STATES:
        out("상태는 %s 중 하나다 (준 값: %r)" % (" · ".join(filing.IMP_STATES), st)); return 2
    if wh not in filing.IMP_WHERE:
        out("어디는 %s 중 하나다 (준 값: %r)" % (" · ".join(filing.IMP_WHERE), wh)); return 2
    p = filing.improvements_path(root) or filing.improvements_ensure(root)
    if not p:
        out("❌ `_개선.md` 를 찾지도 만들지도 못했다 — `doctor --fix` 를 먼저 돌린다"); return 1
    day = datetime.date.today().isoformat()
    line = "| %s | %s | %s | %s | %s |\n" % (day, what.replace("|", "/"),
                                             act.replace("|", "/"), st, wh)
    _append_line(p, line)
    out("→ %s 에 한 줄 남겼다" % os.path.relpath(p, root))
    out(line.rstrip())
    # ★ 2.35 — 「어디」가 가는 길을 정한다 (설계안 A3)
    if wh == "관행":
        out("   「관행」 = 이 기관이 공문을 쓰는 방식 — **배포자에게 보내지 않는다.** 이 폴더의 `_설정.md` · `반려사례.yaml` · `_사례.md` 에 반영한다")
    elif wh in filing.IMP_ENGINE:
        out("   「%s」 = 스킬 자체의 결함 — 배포자에게 전한다. 이 기관에서만 그런 것이면 「관행」으로 적는다" % wh)
    out("")
    out(filing.improvements_line(root))
    return 0


def cmd_approvals(root, args):
    """결재 상태와 실제 폴더·파일 이름의 어긋남을 찾는다 (⓪ §6-4 · 회차 D 잔여).

    기결재인데 공문 파일명에 결재번호 꼬리가 없거나, 미결재인데 번호가 붙어 있으면 알린다.
    """
    import re as _re
    rows = filing.progress(root)
    bad = 0
    for r in rows:
        if r["kind"] != "결재건":
            continue
        import build as buildmod
        docs = [f for f in os.listdir(r["path"])
                if f.startswith("공문 ") and f.lower().endswith((".hwpx", ".hwp"))]
        for f in docs:
            has_no = bool(filing.DOCNO_TAIL.search(f))        # 한두 자리(1월)도 번호다 (2.29)
            if r["state"] == "기결재" and not has_no:
                bad += 1
                out("❌ 기결재인데 공문 파일명에 결재번호가 없다 — %s / %s" % (r["rel"], f))
            if r["state"] == "미결재" and has_no:
                bad += 1
                out("⚠ 미결재인데 파일명에 번호가 붙어 있다 — %s / %s" % (r["rel"], f))
    out("결재 건 %d개 검사 · 어긋남 %d건" % (sum(1 for r in rows if r["kind"] == "결재건"), bad))
    return 1 if bad else 0


def _dn(text):
    """문서 이름 대조용 — `_tnorm` 에 끝 마침표·말줄임표를 뗀다."""
    return filing._tnorm(text).rstrip(".…")


def _names_project(text, project):
    """`text` 에 사업 이름이 **낱말로** 있는가 — 앞뒤가 빈칸·「」·괄호 따위로 끊겨야 한다.
    「2026년 지역○○사업 결과보고」 의 ○○사업은 아니다(실제 결재 목록에서 사업 이름은 늘 앞뒤가 끊겨 있었다)."""
    pn = filing._tnorm(project)
    pat = r"[\s「」‘’'\"·]*".join(map(re.escape, pn))
    return bool(pn) and re.search(r"(?<![가-힣A-Za-z0-9])%s(?![가-힣A-Za-z0-9])" % pat, text or "") is not None


def _approval_from_registry(root, q):
    """번호·시행일 없이 「결재 났어」 — 결재 목록에서 이 과업 제목으로 한 줄을 찾는다
    → (번호, 시행일, 결재 목록의 제목) 또는 None(안내를 찍었다)."""
    import registry
    rows = _pick(root, q, open_only=False)
    if not rows:
        out("못 찾았다: %r" % q); return None
    lab = filing.parse_label(os.path.basename(rows[0]["path"])) or {}
    title = lab.get("title") or rows[0].get("title", "")
    tn = _dn(title)
    try:
        reg, src = registry.rows(root)
    except Exception as e:                           # noqa: BLE001
        reg, src = [], "결재 목록을 못 읽었다(%s)" % e
    hit = [r for r in reg if tn and _dn(r.get("제목")).endswith(tn)]
    # 같은 제목은 사업마다 있다(「결과보고」) — 제목에 이 사업 이름이 낱말로 든 줄만 그대로 쓴다. 아니면 후보로 보이고 묻는다
    own = [r for r in hit if _names_project(r.get("제목"), lab.get("project"))]
    day = registry.day_of(own[0].get("결재완료일자")) if len(own) == 1 else ""
    if len(own) == 1 and own[0].get("번호") and re.match(r"^20\d\d\. \d{1,2}\. \d{1,2}\.$", day):
        out("ⓘ 결재 목록에서 읽었다 — %s · %s · 결재완료 %s" % (src, own[0].get("문서번호") or own[0]["번호"], day))
        return str(own[0]["번호"]), day, own[0].get("제목") or ""
    hit = own or hit
    why = ("%d줄 — 하나로 못 정한다" % len(hit) if len(hit) > 1 else
           "결재완료일자가 비었다" if own else
           "있지만 사업 「%s」 의 문서인지 제목으로 못 가린다" % lab.get("project") if hit else "없다")
    out("결재 목록(%s)에서 「%s」 이 %s — 결재번호와 시행일을 알려 주세요:" % (src or "없음", title, why))
    out('  approve "%s" <결재번호> <시행일>' % q)
    for r in hit[:5]:
        out("   후보 — %s · %s · %s" % (r.get("문서번호") or r.get("번호"), r.get("제목"), r.get("결재완료일자") or "(결재완료일자 없음)"))
    return None


_REL_ONE = re.compile(r"^(\s*(?:[-*]\s*)?1\.\s*관련\s*[:：]?\s*)")
_REL_SUB = re.compile(r"^(\s*(?:[-*]\s*)?[가-하]\.\s*)")
_HAS_NO = re.compile(r"-\s*\d{1,5}\s*\(|20\d\d\.\s*\d{1,2}\.\s*\d{1,2}\.")


def _cite_fills(root, task, title, prefix, no, day, full=""):
    """이 결재를 인용하는 **미결재** 과업 원고(`_작업/1-원고.md`)의 「1. 관련」 줄 중 이 결재를 가리키고 번호가 빈 줄
    → [(과업 경로, rel, 줄 번호, 옛 줄, 새 줄)]. 「1. 관련」 줄과 바로 아래 가.·나. 줄만 본다 — 본문은 건드리지 않는다.
    이 결재를 가리키는 줄 = 문서 이름이 결재 목록의 제목(`full`)이거나, [시행 연도] 사업 이름 + 과업 제목이거나,
    같은 사업의 과업에서 [시행 연도] 과업 제목만인 줄. 「「B사업」 …」·「… 변경」·다른 연도는 같은 제목이 들어 있어도 아니다.
    접두어를 모르면 새 줄은 None(자리만 알린다)."""
    tn = _dn(title)
    if not tn:
        return []
    proj = (filing.parse_label(os.path.basename(task)) or {}).get("project")
    pn, y = filing._tnorm(proj), day[:4] + "년"
    named = {d for d in (_dn(full), pn and pn + tn, pn and y + pn + tn) if d}
    put = "%s%s(%s) " % (prefix, no, day)
    fills = []
    for r2 in filing.progress(root):
        if r2["path"] == task or r2["kind"] != "결재건":
            continue
        lab2 = filing.parse_label(os.path.basename(r2["path"])) or {}
        if lab2.get("state") != "미결재":
            continue
        same = bool(pn) and filing._tnorm(lab2.get("project")) == pn
        ok = named | {tn, y + tn} if same else named
        try:
            lines = io.open(baton.path(r2["path"], "1-원고.md"), encoding="utf-8", newline="").read().split("\n")
        except OSError:
            continue
        block = False
        for i, l in enumerate(lines):
            m = _REL_ONE.match(l)
            if m:
                block = True
            elif block and l.strip():
                m = _REL_SUB.match(l)
                if not m:
                    block = False
            if not (block and m) or _HAS_NO.search(l):
                continue
            # 다른 사업(「B사업」 …)·다른 문서(「… 변경」)를 가리키는 줄은 같은 제목이 들어 있어도 채우지 않는다
            if _dn(l[m.end():]) not in ok:
                continue
            fills.append((r2["path"], r2["rel"], i, l, (l[:m.end()] + put + l[m.end():]) if prefix else None))
    return fills


def cmd_approve(root, args):
    """결재가 났을 때 — 폴더·파일 이름을 바꾸고 결재 목록에 적는다.

        approve "<과업>"                                ← 번호·시행일을 결재 목록에서 찾아 미리보기 (없으면 묻는 안내)
        approve "<과업>" <결재번호> <시행일>            ← 미리보기 (아무것도 안 바꾼다)
        approve "<과업>" <결재번호> <시행일> --apply    ← 실행
        approve                                         ← 결재 상태와 파일 이름의 어긋남 전수 대조

    ★ **사용자 폴더의 이름을 바꾸는 유일한 명령**이라 기본이 미리보기다.
      바꾸는 것 — ⑴ 폴더 라벨 [X 미결재]→[X 기결재] ⑵ 공문 파일명에 번호 꼬리
      ⑶ `결재 목록.md` 한 줄 ⑷ 이 결재를 인용하는 **미결재** 과업 원고의 「1. 관련」 줄 중 번호가 빈 줄.
    """
    import datetime
    import re as _re
    apply = "--apply" in args
    args = [a for a in args if a != "--apply"]
    if not args:                                     # 인자 없이 — 결재 상태와 파일 이름의 어긋남 전수 대조
        return cmd_approvals(root, [])
    from_reg = len(args) == 1
    if from_reg:                                     # 번호·시행일 없이 — 결재 목록에서 제목으로 찾는다
        got = _approval_from_registry(root, args[0])
        if not got:
            return 2
        args, full = [args[0], got[0], got[1]], got[2]
    if len(args) < 3:
        out(cmd_approve.__doc__); return 2
    q, no, day = args[0], args[1], args[2]
    if not _re.match(r"^\d{1,5}$", no):                 # ★ 2.29 — 1월 문서는 한두 자리다
        out("결재번호는 숫자만 준다 (예: 1517 · 1월이면 40) — 받은 값 %r" % no); return 2
    # 2026-08-14 → 2026. 8. 14.  (관행 — 달·날의 앞 0 을 벗긴다)
    _m = _re.match(r"^(\d{4})[.\-\s]+(\d{1,2})[.\-\s]+(\d{1,2})\.?$", day.strip())
    if not _m:
        out("시행일은 2026-08-14 나 2026. 8. 14. 꼴로 준다 — 받은 값 %r" % day); return 2
    day = "%s. %d. %d." % (_m.group(1), int(_m.group(2)), int(_m.group(3)))
    rows = _pick(root, q, open_only=False)
    if not rows:
        out("못 찾았다: %r" % q); return 1
    task = rows[0]["path"]
    base = os.path.basename(task)
    # 3.0 — 라벨 형식은 이 폴더의 것이다(`_설정.md` §3). 결재 전 → 결재 뒤로 상태 낱말만 바꾼다
    _lab0 = filing.parse_label(base) or {}
    new_base = filing.LABELS.flip(base, "기결재") if (_lab0.get("kind") == "결재건" and _lab0.get("state") == "미결재") else None
    if not new_base or new_base == base:
        out("폴더 라벨이 결재 전(「%s」) 꼴이 아니다 — %s" % (filing.LABELS.word("미결재"), base))
        out("이미 기결재이거나 라벨이 어휘 밖이다 (⓪ §3)"); return 1
    plan = [("폴더", base, new_base)]
    for f in sorted(os.listdir(task)):
        if f.startswith("공문 ") and f.lower().endswith(".hwpx") \
                and not filing.DOCNO_TAIL.search(f):
            plan.append(("파일", f, f[:-5].rstrip() + " " + no + ".hwpx"))
    reg = os.path.join(root, "결재 목록.md")
    prefix = filing.settings(root)["기관"].get("결재번호 접두어", "")
    if prefix.startswith("("):                       # 「(미확인)」 — 접두어를 모른다
        prefix = ""
    reg_line = "| %s%s | %s | %s | %s | %s |" % (
        prefix, no, rows[0]["title"], "", day, "")
    out("── 결재 전환 %s — %s%s (%s)" % ("실행" if apply else "미리보기", prefix, no, day))
    for kind, a, b in plan:
        out("  %s  %s\n      → %s" % (kind, a, b))
    if from_reg:
        out("  목록  결재 목록에 이미 있다 — 적지 않는다")
    elif os.path.isfile(reg):
        out("  목록  결재 목록.md 에 한 줄: %s" % reg_line)
    else:
        out("  목록  결재 목록.md 없음 — `doctor --fix` 가 틀을 만든다 (기안한문서.xls 는 손대지 않는다)")
    # 이 결재를 인용하는 미결재 과업 — 원고 「1. 관련」 에서 번호가 빈 줄을 채운다 (⓪ §3-1)
    fills = _cite_fills(root, task, rows[0]["title"], prefix, no, day, full if from_reg else "")
    for _t, rel_, i_, old_, new_ in fills:
        out("  관련  %s  1-원고.md %d줄\n        %s\n      → %s" % (rel_, i_ + 1, old_.strip(),
                                                              new_.strip() if new_ else "(접두어를 몰라 채우지 않는다 — 원고에서 직접)"))
    if not prefix:
        out("  관련  결재번호 접두어를 모른다(`_설정.md` §1) — 후속 원고의 「1. 관련」 은 채우지 않는다%s"
            % (" · 위 %d곳은 원고에서 직접" % len(fills) if fills else ""))
        fills = []
    if not apply:
        out("\n미리보기다 — 실행하려면 --apply 를 붙인다")
        return 0
    _old_task = task
    for kind, a, b in plan:
        src = os.path.join(task if kind == "파일" else os.path.dirname(task), a)
        dst = os.path.join(task if kind == "파일" else os.path.dirname(task), b)
        if kind == "폴더":
            src, dst = task, os.path.join(os.path.dirname(task), b)
        _old = task
        os.rename(src, dst)
        if kind == "폴더":
            task = dst
            try:                                       # ⑦⑧ — 보관처 ② 같은 경로 · 대장 · 결재건 바로가기 (2.32 · ⓪ §3-1)
                import store
                store.follow_rename(root, _old, task, out=out)
            except Exception as e:                     # noqa: BLE001 — 결재 전환을 막지 않는다
                out("⚠ 보관처를 따라 바꾸지 못했다 — %s · `mirror` · `links --sync` 를 따로 돌린다" % e)
    if os.path.isfile(reg) and not from_reg:
        with io.open(reg, "a", encoding="utf-8", newline="\n") as f:
            f.write(reg_line + "\n")
    for t_, rel_, i_, old_, new_ in fills:            # 후속 원고 「1. 관련」 — 하위 결재 건이면 개명된 자리로
        if filing.inside(_old_task, t_):
            t_ = os.path.join(task, os.path.relpath(t_, _old_task))
        md = baton.path(t_, "1-원고.md")
        lines = io.open(md, encoding="utf-8", newline="").read().split("\n")
        if i_ < len(lines) and lines[i_] == old_:
            lines[i_] = new_
            with io.open(md, "w", encoding="utf-8", newline="") as f:
                f.write("\n".join(lines))
            out("  관련  채웠다 — %s (원고가 바뀌어 다시 짓고 확인받아야 한다)" % rel_)
        else:
            out("⚠ 관련  %s 원고가 미리보기 뒤에 바뀌어 채우지 않았다 — 원고에서 직접" % rel_)
    out("\n✅ 전환 완료 — 진도판에서 확인: status")
    # ★ 3.0 — 결재본이 하나 늘었다. 문서 관행을 다시 세어, 확정으로 올릴 만한 항목·바뀐 것 같은 항목이 있을 때만 알린다
    #   (쓰지 않는다 — 올리는 것은 사용자에게 묻고 `profile confirm`).
    try:
        import measure
        measure.after_approve(root, out=out)
    except Exception:                                  # noqa: BLE001 — 결재 전환을 막지 않는다
        pass
    return 0


def cmd_relabel(root, args):
    """폴더 문서명을 결재 목록 제목에 맞춘다 — **개명은 `os.rename` 만** (2026-08-19 사고).

    인자 없이 부르면 **대조 보고**만 한다. 폴더 문서명 · 결재 목록 제목 · 공문 안 「제목」 칸
    셋을 맞댄다. 개명은 사람이 새 이름을 주어야 한다 — 결재 제목에서 사업명을 어디까지
    벗길지는 규칙으로 못 정한다 (⓪ §3 「사업명·연도를 뺀 실질 제목」).

        relabel                              전수 대조
        relabel "<과업>" "<새 문서명>" --apply   그 과업만 개명

    ★ 복사하지 않는다. `os.rename` 이 실패하면 **그 자리에서 멈춘다** — 복사로 떨어지면
      지우기 막힌 폴더에서 원본이 남아 두 벌이 된다 (2026-08-19 34곳이 그렇게 갈라졌다).
    ★ `_보관/배턴/` 의 회수본 이름도 **함께** 바꾼다 — 안 바꾸면 배턴이 미아가 된다 (_개선 #192).
    """
    apply = "--apply" in args
    rest = [a for a in args if a != "--apply"]
    try:
        import registry
        reg = registry.load(root)
    except Exception as e:
        out("결재 목록을 못 읽는다 — %s" % e)
        return 1

    if len(rest) >= 2:                                   # ── 개명 ──
        rows = _pick(root, rest[0], open_only=False)
        if not rows:
            out("못 찾았다: %r" % rest[0]); return 1
        if len(rows) > 1:                    # ★ 임의로 첫 번째를 집지 않는다 (라우터 §1-1)
            out("후보 %d곳 — 어느 것인가. 더 좁혀서 다시 부른다:" % len(rows))
            for r in rows[:8]:
                out("  %s" % r["rel"])
            return 1
        task = rows[0]["path"]
        lab = filing.parse_label(os.path.basename(task))
        if not lab or lab.get("kind") != "결재건":
            out("결재 건 폴더가 아니다 — %s" % rows[0]["rel"]); return 1
        new_title = " ".join(rest[1:]).strip()
        if "[" in new_title or "]" in new_title or "/" in new_title:
            out("문서명에 대괄호·경로 구분자를 쓰지 않는다 (⓪ §3)"); return 1
        new_name = filing.LABELS.rename(os.path.basename(task), new_title) or \
            "%s. %s[%s %s]" % (lab["seq"], new_title, lab["project"], lab["state"])
        dst = os.path.join(os.path.dirname(task), new_name)
        # ★ `baton_archive` 는 회수본의 **`_작업` 경로**를 준다. 개명 대상은 그 **부모**(과업 폴더)다 —
        #   처음에 `_작업` 을 개명 대상으로 잡아 아카이브를 깨뜨릴 뻔했다 (2026-08-19 자체 검토)
        arc_src = os.path.dirname(filing.baton_archive(task, root))
        arc_dst = os.path.join(os.path.dirname(arc_src), new_name)
        out("개명  %s" % os.path.basename(task))
        out("  →   %s" % new_name)
        if os.path.isdir(arc_src):
            out("회수본도 함께 — %s" % os.path.relpath(arc_src, root))
        if os.path.exists(dst):
            out("❌ 그 이름이 이미 있다 — 합칠지 사람이 정한다 (`pairs` 로 본다)"); return 1
        if not apply:
            out("\n미리보기다 — 실행하려면 --apply"); return 0
        try:
            os.rename(task, dst)                          # ★ rename 만. 폴백 금지
        except OSError as e:
            out("❌ 이름 바꾸기 실패(%s) — **여기서 멈춘다.**" % e)
            out("   복사로 대신하지 않는다. 탐색기·한글이 폴더를 잡고 있으면 닫고 다시.")
            return 1
        if os.path.isdir(arc_src):
            try:
                os.rename(arc_src, arc_dst)
            except OSError as e:
                out("⚠ 폴더는 바꿨는데 회수본이 실패했다(%s) — 배턴이 미아다. 손으로 맞춘다." % e)
                return 1
        try:                                           # ⑦⑧ — 보관처도 따라간다 (2.32)
            import store
            store.follow_rename(root, task, dst, out=out)
        except Exception as e:                         # noqa: BLE001
            out("⚠ 보관처를 따라 바꾸지 못했다 — %s · `mirror` · `links --sync` 를 따로 돌린다" % e)
        out("✅ 개명 완료")
        return 0

    # ── 대조 보고 ──
    bad = 0
    for r in filing.progress(root):
        if r["kind"] != "결재건":
            continue
        nums = sorted(filing.doc_nums(r["path"]))
        if not nums:
            continue
        lab = filing.parse_label(os.path.basename(r["path"]))
        name = filing._tnorm(lab.get("title"))
        titles = [(n, (reg.get(n) or {}).get("제목")) for n in nums]
        if any(t and filing._tnorm(t).endswith(name) for _, t in titles):
            continue
        bad += 1
        out("⚠ %s" % r["rel"])
        out("     폴더  %s" % lab.get("title"))
        for n, t in titles:
            out("     %-5s %s" % (n, t if t else "결재 목록에 없다"))
            doc = [f for f in os.listdir(r["path"])
                   if f.startswith("공문 ") and (" %d." % n) in f]
            if doc:
                dt = registry.doc_title(os.path.join(r["path"], doc[0]))
                if dt:
                    out("     공문  %s" % dt)
    out("")
    out("결재번호가 있는 결재 건 대조 — 어긋남 %d건" % bad)
    if bad:
        out('고치려면 — relabel "<과업>" "<새 문서명>" --apply')
    return 1 if bad else 0


def cmd_pairs(root, args):
    """순번이 겹친 과업 — 어느 쪽이 정본인가 (2026-08-19 34곳 사고)."""
    deep = "--deep" in args
    try:
        import registry
        reg = registry.load(root)
        src = "결재 목록 %d건" % len(reg)
    except Exception as e:
        reg, src = {}, "결재 목록 못 읽음(%s) — 이름 판정은 못 한다" % e
    rows = filing.pair_scan(root, deep=deep, reg=reg)
    if not rows:
        out("순번이 겹친 자리 없음 ✔")
        return 0
    ok = [r for r in rows if r["verdict"] in ("포함", "빈폴더") and r["keep"]]
    hold = [r for r in rows if r not in ok]
    out("한 자리에 둘 — %d곳 (%s · %s 대조)" % (len(rows), src, "md5" if deep else "이름·크기"))
    out("")
    out("■ 정리 가능 %d곳 — 남길 쪽을 결재 목록이 정했다" % len(ok))
    for r in ok:
        out("  [%s] %s" % (r["biz"], r["seq"]))
        out("     남김 %s" % r["keep"])
        out("     지움 %s   (%s)" % (r["drop"], r["verdict"]))
    out("")
    out("■ 사람이 봐야 하는 곳 %d곳" % len(hold))
    for r in hold:
        why = {"다른 건": "결재번호가 달라 애초에 다른 문서다 — 순번 재부여가 필요할 수 있다",
               "확인 필요": "한쪽만 결재번호가 있다 — 같은 건인지 코드가 단정 못 한다",
               "다름": "양쪽에만 있는 파일이 있다",
               "포함": "내용은 한쪽이 다 갖고 있는데 **어느 이름이 옳은지** 결재 목록에 없다"}
        out("  [%s] %s — %s" % (r["biz"], r["seq"], why.get(r["verdict"], r["verdict"])))
        for f in r["folders"]:
            out("     %-52s 파일 %3d · 번호 %s" % (f["name"][:52], f["files"], f["nums"] or "없음"))
    if not deep:
        out("")
        out("크기로만 봤다 — 지우기 전에 `pairs --deep` 으로 md5 까지 맞대 본다")
    return 0


def cmd_textdiff(root, args):
    """본문 대조 — 손질본인지 재저장인지 가른다 (2026-08-18)."""
    import textdiff
    if len(args) < 2:
        out('textdiff "<가.hwpx>" "<나.hwpx>" — 두 판의 본문 글자를 맞대어 본다')
        return 1
    return textdiff.run(args[0], args[1], out=out)


def cmd_placed(root, args):
    """배치 대조 — 빌드 로그의 sha 와 과업 폴더 파일을 맞대어 본다 (2026-08-17 사고)."""
    import subprocess
    p = os.path.join(HERE, "placed.py")
    r = subprocess.run([sys.executable, p, root], env=_enc.env(), **_enc.RUN)
    out(_enc.text(r.stdout).rstrip() or _enc.text(r.stderr).rstrip()[:400])
    return r.returncode


def cmd_checks(root, args):
    """검사 대장을 코드가 뱉는다 — 스킬·도면이 목록을 베낄 이유를 없앤다 (회차 C)."""
    import subprocess
    p = os.path.join(HERE, "check.py")
    r = subprocess.run([sys.executable, p, "--list"], env=_enc.env(), **_enc.RUN)
    out(_enc.text(r.stdout).rstrip() or _enc.text(r.stderr).rstrip()[:400])
    return r.returncode


def cmd_doctor(root, args):
    if "--sources" in args:                      # 바깥 출처 상태 — 공공데이터 키 · 법령 서버
        return cmd_opendata(root, [a for a in args if a != "--sources"])
    import doctor
    return doctor.report(root, fix=("--fix" in args))


def cmd_wizard(root, args):
    """설정 마법사를 작업 폴더로 꺼낸다.

    ★ 왜 명령인가 — 마법사는 스킬 안(`assets/`)에 있어서 **사용자 눈에 안 보인다.**
      「복사해 주세요」를 산문으로만 적어 두면 건너뛰어진다. 실제로 설치를 돌려 보고
      「그런 건 어디서 어떻게 해야 할지 모르겠다」는 말이 나왔다 (260820).
      코드로 내려서 경로를 찍게 한다 — 코드의 출력은 건너뛰어지지 않는다 (_개선 #183).
    """
    sd = filing.skill_dir()
    if not sd:
        out("스킬 밖에서 돌고 있다 — 마법사를 찾을 수 없다")
        return 1
    src = os.path.join(sd, "assets", "setup-wizard.html")
    if not os.path.isfile(src):
        out("마법사 파일이 없다: %s" % src)
        return 1
    dst = os.path.join(root, "설정 마법사.html")
    if os.path.isfile(dst) and "--force" not in args:
        out("이미 있다 — %s" % dst)
    else:
        with io.open(src, "rb") as f, io.open(dst, "wb") as g:
            g.write(f.read())
        out("꺼냈다 — %s" % dst)
    out("")
    out("사용자에게 할 일 — 아래 둘을 **함께** 한다")
    out("  ① 이 파일을 **채팅에 첨부해 건넨다** (폴더를 못 여는 환경일 수 있다)")
    out("  ② 「폴더 맨 위 「설정 마법사.html」 을 더블클릭해 브라우저로 여세요」")
    out("")
    out("칸은 전부 비어 있다 — 회색 글씨는 모양 예시일 뿐이라고 말해 준다.")
    out("다 채우고 「_설정.md 만들기」를 누르면 파일이 내려받아진다.")
    out("그 파일을 채팅에 첨부하거나 폴더 맨 위에 넣으면 설치가 이어진다.")
    return 0


def cmd_skills(root, args):
    """소스 ↔ 배포본 대조·재포장 (skillpack.py) — 정본은 `<세트>/gongmun/`."""
    import skillpack
    # ★ 2.33.3 — 모르는 인자를 말없이 넘기면 `--정리` 를 잘못 쳐도 미리보기로 조용히 끝난다(`--help` 도 미리보기로 돌았다)
    known = ("--apply", "--slim", "--정리")
    args = list(args)
    pkgs = []
    while "--from" in args:                    # 3.0.1 — 받은 `.skill` 로 이 PC 의 설치본 폴더를 맞춘다
        i = args.index("--from")
        if i + 1 >= len(args):
            out("--from 뒤에 `.skill` 파일이 없다"); return 2
        pkgs.append(args[i + 1])
        del args[i:i + 2]
    if pkgs:
        return _skills_from(root, pkgs, apply=("--apply" in args), tidy=("--정리" in args))
    if any(a in ("-h", "--help", "help", "도움말") for a in args):
        out("사용 — skills [--apply] [--slim] [--정리] · skills --from \"<받은 .skill>\" [--from …] [--apply] [--정리]")
        out("  --from   받은 `.skill` 묶음과 이 PC 의 설치본 폴더(Claude · .agents · Codex · Aside)를 대조 — `--apply` 로 그 묶음대로 맞춘다")
        out("  (인자 없음) 소스 ↔ 배포본 ↔ 이 PC 설치본 대조 — 아무것도 바꾸지 않는다")
        out("  --apply  바뀐 배포본을 다시 묶고 이미 깔린 설치본을 맞춘다 · --slim 은 jar 를 뺀 개발용")
        out("  --정리   (--apply 와 함께) 설치본에만 남은 파일을 `<세트>/_보관/설치본 옛 파일_YYMMDD/` 로 옮긴다")
        return 0
    unknown = [a for a in args if a not in known]
    if unknown:
        out("❌ 모르는 인자 %s — 아무것도 하지 않았다. 쓸 수 있는 것: %s" % (" ".join(unknown), " · ".join(known)))
        return 2
    if "--정리" in args and "--apply" not in args:
        out("ⓘ `--정리` 는 `--apply` 와 함께일 때만 옮긴다 — 지금은 미리보기다")
    _sd = filing.skill_dir()
    _set = filing.set_dir(root)
    if skillpack.MAIN not in skillpack.names(_set):
        # ★ 3.0 — 원본 소스는 배포자의 저장소에 있다. 작업 폴더에 스킬 사본이 없는 것이 정상이고, 그때 이 명령은 판만 알린다
        _ver = ""
        try:
            with io.open(os.path.join(_sd or "", "VERSION"), encoding="utf-8") as _f:
                _ver = _f.read().strip()
        except (IOError, OSError):
            pass
        out("이 작업 폴더에는 스킬 원본이 없다 — 3.0 부터 그것이 정상이다 (원본은 배포자의 저장소에 있고, PC 에는 설치본만 둔다)")
        out("  이 스킬 폴더 — 설치본 · 판 %s  (%s)" % (_ver or "?", _sd or "?"))
        out("  갱신 — 플러그인으로 깔았으면 플러그인 업데이트 · 계정 스킬이면 새 `.skill` 을 대화에 올려 저장한다")
        _skills_local(_ver)
        out("  고칠 것은 설치본을 고치지 않는다 — `note` 로 `_개선.md` 에 적어 배포자에게 전한다 (이 기관의 관행이면 이 폴더에 반영)")
        return 0
    # ★ 3.0.2 — 작업 폴더에 옛 판 원본이 남은 채(이사 전) 새 판 설치본으로 이 명령을 돌리면, 옛 원본·옛 배포본을 기준으로
    #   「설치본 2.34.1 ✅ 배포본과 같다」고 찍었다(PC 3.0.1 시험 — 도는 코드는 3.0.1). `--apply` 면 설치본을 옛 판으로 **내린다.**
    _vt = lambda v: tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])
    try:
        with io.open(os.path.join(_sd or "", "VERSION"), encoding="utf-8") as _f:
            _run_ver = _f.read().strip()
    except (IOError, OSError):
        _run_ver = ""
    _src_ver = skillpack.version_of(skillpack.src_dir(_set))
    if _sd and _run_ver and not filing.is_source_skill(_sd) and _vt(_src_ver) < _vt(_run_ver):
        out("★ 작업 폴더의 스킬 원본은 판 %s — 지금 도는 설치본(%s)보다 옛 판이다" % (_src_ver, _run_ver))
        out("  3.0 부터 원본은 배포자의 저장소에 있다. 이 옛 사본으로 묶거나 설치본을 맞추지 않는다 — 맞추면 설치본이 옛 판으로 내려간다")
        out("  이 사본(`gongmun/` · `gongmun-readability/` · `_배포/`)은 작업 폴더 밖으로 옮긴다 — `references/user-layer.md` 「3.0 전에 쓰던 작업 폴더」")
        out("  이 스킬 폴더 — 설치본 · 판 %s  (%s)" % (_run_ver, _sd))
        _skills_local(_run_ver)
        if "--apply" in args:
            out("❌ `--apply` 는 하지 않았다 — 옛 원본으로 설치본을 덮지 않는다. 받은 묶음으로 맞추려면 `skills --from \"<gongmun-….skill>\" --apply`")
            return 1
        return 0
    if _sd:
        out("이 스킬 폴더 — %s  (%s)" % (
            "원본 소스 · 배포자가 고치는 정본 (SKILL §6 예외)" if filing.is_source_skill(_sd)
            else "설치본 · 고치지 않는다 — 원본 소스를 고치고 `skills --apply` 로 맞춘다", _sd))
    return skillpack.run(filing.set_dir(root), apply=("--apply" in args), out=out,
                         slim=("--slim" in args), tidy=("--정리" in args))


def _skills_local(ver):
    """이 PC 의 폴더에 깔아 둔 사본(Claude · .agents · Codex · Aside)과 그 판 — 도는 판과 다르면 맞추라고 한다 (3.0.1 · 3.0.2)."""
    import skillpack
    try:
        loc = skillpack.installs(skillpack.MAIN)
    except Exception:                          # noqa: BLE001
        loc = []
    for lb, d, v in loc:
        out("  이 PC 의 설치본 폴더 — %s 판 %s%s  (%s)" % (lb, v, "" if v == ver else " ← 판이 다르다", d))
    if any(v != ver for lb, d, v in loc):
        out("  ★ 같은 스킬이 판이 다른 채 여러 곳에 있다 — 받은 `.skill` 로 맞춘다: `skills --from \"<gongmun-….skill>\" --apply` (쓰지 않는 자리는 폴더를 밖으로 옮긴다)")
    return loc


def _skills_from(root, pkgs, apply=False, tidy=False):
    """받은 `.skill` 묶음 ↔ 이 PC 의 설치본 폴더 — 대조하고, `--apply` 면 묶음대로 맞춘다 (3.0.1).

    ★ 3.0 부터 작업 폴더에 원본 소스가 없다 — 설치본 폴더(Claude · .agents · Codex · Aside)를 맞추던 `skills --apply` 의 길이 끊겼다.
      계정 스킬·플러그인은 앱이 맞추지만, PC 의 폴더에 깔아 둔 사본은 누가 맞춰 주지 않는다. 이 명령이 그 길이다.
    """
    import zipfile as _zf
    import skillpack
    bad = 0
    for p in pkgs:
        zp = os.path.abspath(os.path.expanduser(p))
        if not os.path.isfile(zp):
            out("그런 파일이 없다: %s" % zp); return 2
        try:
            with _zf.ZipFile(zp) as z:
                tops = sorted(set(n.split("/", 1)[0] for n in z.namelist() if "/" in n))
                ver = ""
                if len(tops) == 1 and (tops[0] + "/VERSION") in z.namelist():
                    ver = z.read(tops[0] + "/VERSION").decode("utf-8", "replace").strip()
                has_skill = len(tops) == 1 and (tops[0] + "/SKILL.md") in z.namelist()
        except (_zf.BadZipFile, OSError) as e:
            out("❌ 묶음을 못 연다 — %s (%s)" % (os.path.basename(zp), e.__class__.__name__)); return 2
        if not has_skill:
            out("❌ `.skill` 묶음이 아니다 — 맨 위에 스킬 폴더 하나와 그 안의 `SKILL.md` 가 있어야 한다: %s" % os.path.basename(zp)); return 2
        name = tops[0]
        out("받은 묶음 — %s%s  (%s)" % (name, (" 판 " + ver) if ver else "", os.path.basename(zp)))
        hosts = skillpack.installs(name)
        if not hosts:
            out("  이 PC 에 깔린 `%s` 설치본 폴더가 없다 — 계정 스킬·플러그인으로만 쓰는 PC 다. 맞출 것이 없다" % name)
            continue
        bad += skillpack.check_installs(zp, apply, out, tidy=tidy, set_dir=filing.set_dir(root), name=name, hosts=hosts)
    if bad and not apply:
        out("")
        out("어긋난 설치본 %d곳 — 같은 명령에 `--apply` 로 받은 묶음대로 맞춘다 (설치본에만 있는 파일은 지우지 않는다 · `--정리` 로 `_보관/` 에 옮긴다)" % bad)
        return 1
    return 0


def cmd_milestone(root, args):
    """마일스톤 대장 ↔ 과업 폴더 대조 (⓪ §3-1 · milestone.py)

        milestone            점검만 — 무엇이 낡았는지 표로
        milestone --apply    `과업` · `결재 상태` · `갱신일` 세 칸을 고친다

    ★ 2.7.3 배포본에는 빠져 있었다 — 이 폴더가 쓰는 `_마일스톤_*.xlsx` workflow 라 되살린다.
    진행 단계·시한·다음 행동·비고는 **사람의 판단**이라 건드리지 않는다.
    """
    import milestone as M
    apply = "--apply" in args
    try:
        rows = M.scan(root)
    except ImportError:
        out("openpyxl 이 없다 — `pip install openpyxl` 뒤에 다시"); return 2
    if not M.books(root):
        out("작업 폴더 최상위에 `_마일스톤_*.xlsx` 가 없다"); return 0
    order = ("문서명", "결재상태", "단계낡음", "순번중복", "폴더없음", "행없음", "머리글없음")
    for kind in order:
        sel = [r for r in rows if r[3] == kind]
        if not sel:
            continue
        out("── %s %d건" % (kind, len(sel)))
        for r in sel[:12]:
            out("     %-44s → %s" % (str(r[4])[:44], str(r[5])[:64]))
        if len(sel) > 12:
            out("     … 그 밖 %d건" % (len(sel) - 12))
    fixable = [r for r in rows if r[1] and r[3] in ("문서명", "결재상태")]
    out("")
    out("고칠 수 있는 것 %d건(문서명·결재상태) · 사람이 볼 것 %d건"
        % (len(fixable), len(rows) - len(fixable)))
    out("")
    out("── 연계 — 대장 ↔ 결재 목록 ↔ 폴더 (2026-08-22)")
    M.enrich(root, out, do=apply)
    if not apply:
        out("미리보기다 — 실행하려면 --apply 를 붙인다"); return 0
    M.apply(root, rows, out)
    return 0

CMDS = {
    "root": cmd_root,
    "init": cmd_init,
    "prepare": cmd_prepare,
    "approve": cmd_approve,
    "struct": cmd_struct,
    "note": cmd_note,
    "case": cmd_case,
    "profile": cmd_profile,
    "survey": cmd_survey,
    "checks": cmd_checks,
    "placed": cmd_placed,
    "textdiff": cmd_textdiff,
    "pairs": cmd_pairs,
    "relabel": cmd_relabel,
    "skills": cmd_skills,
    "bring": cmd_bring,
    "hwpsec": cmd_hwpsec,
    "wizard": cmd_wizard,
    "doctor": cmd_doctor,
    "selftest": cmd_selftest,
    "build": cmd_build,
    "diag": cmd_diag,
    "check": cmd_check,
    "verify": cmd_verify,
    "cite": cmd_cite,
    "wrap": cmd_wrap,
    "research": cmd_research,
    "study": cmd_study,
    "confirm": cmd_confirm,
    "dispatch": cmd_dispatch,
    "fix": cmd_fix,
    "links": cmd_links,
    "mirror": cmd_mirror,
    "who": cmd_who,
    "form": cmd_form,
    "migrate": cmd_migrate,
    "ack": cmd_ack,
    "answer": cmd_answer,
    "seen": cmd_seen,
    "allow": cmd_allow,
    "absorb": cmd_absorb,
    "kstartup": cmd_kstartup,
    "law": cmd_law,
    "render": cmd_render,
    "sync": cmd_sync,
    "rel": cmd_rel,
    "status": cmd_status,
    "route": cmd_route,
    "pick": cmd_pick,
    "start": cmd_start,
    "gate": cmd_gate,
    "finish": cmd_finish,
    "tidy": cmd_tidy,
    "reopen": cmd_reopen,
    "baton": cmd_baton,
    "milestone": cmd_milestone,
}

# 합친 옛 이름 → (새 명령, 덧붙일 인자). 3.4.x 동안만 — 다음 판에서 뺀다
ALIASES = {
    "approvals": ("approve", None),                  # 옛 이름은 인자를 받지 않았다 — 덧붙은 인자는 버린다
    "due": ("status", ["--due"]),
    "opendata": ("doctor", ["--sources"]),
}
RETIRED = {
    "refcheck": "기준본은 `pick <과업>` 이 기결재 과업에서 순위로 고른다 (⓪ §7)",
}


def main(argv):
    args = list(argv[1:])
    root = None
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1]
        del args[i:i + 2]
    if not args or args[0] in ("-h", "--help", "help"):
        out(__doc__.strip())
        return 0
    cmd = args[0]
    if cmd in RETIRED:
        out("ⓘ `%s` 는 은퇴했다 — %s" % (cmd, RETIRED[cmd]))
        return 0
    if cmd in ALIASES:                           # 합친 옛 이름 — 이 판(3.4.x) 동안만 남긴다
        new, extra = ALIASES[cmd]
        out("ⓘ `%s` → `%s` (옛 이름 · 같은 일을 한다)" % (cmd, " ".join([new] + (extra or []))))
        args = [new] + (extra + args[1:] if extra is not None else [])
        cmd = new
    if cmd not in CMDS:
        out("모르는 명령: %s\n" % cmd)
        out(__doc__.strip())
        return 2
    # 작업 루트를 고르는 명령은 작업 루트가 아직 없어도 돌아야 한다.
    if cmd in ("root", "init"):
        return CMDS[cmd](None, args[1:])
    # ★ 바로가기를 만나면 대상으로 판정한다 (2.32 · 도면 9 §8-6) — 파일을 받는 명령의 `.lnk` 인자를 대상 경로로
    if cmd in ("check", "verify", "render", "textdiff", "struct", "diag", "cite", "wrap"):
        _a = []
        for x in args[1:]:
            if x.lower().endswith(".lnk") and os.path.isfile(x):
                _t, _i = filing.resolve(x, root)
                if _t:
                    out("ⓘ 바로가기 → 대상으로 본다: %s" % _t)
                    x = _t
                else:
                    out("❌ 바로가기가 %s — %s" % (_i["state"], x)); return 1
            _a.append(x)
        args = [cmd] + _a
    # ★ 최상위 찾기 — 순서가 곧 신뢰도다.
    #   ① --root  ② cwd 에서 위로  ③ 연결된 폴더 훑기  ④ (마지막) 코드 위치에서 위로
    #   ③ 을 ④ 보다 앞에 둔 이유 — 코드가 세트 폴더에 있으면 ④ 가 **세트 폴더를 작업 폴더로**
    #   잡아 버린다. 실제로 그렇게 잡혀 과업을 하나도 못 찾았다 (260819).
    # ★ `--root` 를 준 것은 **사람이 지목한 것**이다. 표식이 없어도 그것이 답이다.
    #   설치 첫 순간의 작업 폴더는 **비어 있다** — 표식이 없다고 자동탐색이 덮으면
    #   받은 사람 폴더 대신 엉뚱한 폴더에 설치된다 (260820 실측).
    given = root is not None
    root = os.path.abspath(root) if root else filing.find_root(os.getcwd())
    if given:
        if not os.path.isdir(root):
            out("그런 폴더가 없다: %s\n" % root)
            return 2
        if not filing.is_root(root) and cmd not in ("wizard", "doctor", "setup"):
            out("아직 설치 전 폴더다 (`_설정.md`·세트 표식이 없다) — %s\n" % root)
    elif not filing.is_root(root):
        cands = filing.root_candidates()
        if len(cands) == 1:
            root = cands[0]
        elif len(cands) > 1:
            out("작업 폴더 후보 %d곳 — 어느 것인지 정해야 한다. `--root \"<경로>\"` 를 준다:" % len(cands))
            for c in cands:
                out("   %s" % c)
            out("")
            return 2
    if not given and not filing.is_root(root):
        here = os.path.dirname(os.path.abspath(__file__))
        for cand in (os.path.dirname(here), os.path.dirname(os.path.dirname(here))):
            if filing.is_root(cand):
                root = cand
                break
    if not given and not filing.is_root(root) and not filing.bound_root(start=root):
        out("⚠ 작업 폴더를 못 찾았다 (`_설정.md` 도 세트 표식도 안 보인다): %s" % root)
        out("  폴더를 연결하거나 `--root <경로>` 를 준다\n")
    if cmd != "selftest":
        if cmd_selftest(root, [], quiet=True):
            return 1
    if cmd != "selftest":                      # 자기 테스트는 기본 형식의 합성 폴더로 돈다
        filing.use_labels(root)                # 3.0 — 이 작업 폴더의 라벨 형식(`_설정.md` §3)
    return CMDS[cmd](root, args[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
