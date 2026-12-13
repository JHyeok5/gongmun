# -*- coding: utf-8 -*-
"""멱등 빌드 — 편집을 스크립트로 남기고, 항상 복제원에서 다시 만든다 (개선안 §3-1).

    python3 "${SKILL_DIR}/scripts/cli.py" build "<과업>"

## 왜 이렇게 하나

「현재 산출물을 고치는」 편집은 두 번 돌리면 두 번 적용된다 —
행 복제가 대표다: rowCnt 5 → 6 → 7 로 누적된다.
그래서 **산출물을 고치지 않는다. 매번 복제원에서 새로 만든다.**

- 편집 자체가 `_작업/4-편집.py` 라는 **파일(배턴)** 이 된다 — 무엇을 어떻게 바꿨는지가 코드로 남는다
- 임시 작업 폴더는 매번 새로 판다 — 이전 실행의 흔적이 없다
- `hwpx.load()` 가 id 카운터·파생 스타일 캐시를 리셋하므로 **결과 바이트가 결정적이다**
  (두 번 돌려 해시가 같음을 검증했다)
- `4-편집로그.md` 가 자동으로 남는다 — rev 가 곧 빌드 회차다

## `_작업/4-편집.py` 규약

    # 산출물 하나짜리
    SOURCE = "붙임문서 레퍼런스/[참가계획안·1장·표4] ….hwpx"   # 복제원. 작업 폴더 최상위 기준
    OUTPUT = "붙임문서/○○사업 2026 … 참가 계획(안).hwpx"        # 과업 폴더 기준
    def edit(E):                                              # E = 이미 load 된 hwpx 모듈
        ps = E.tops()
        E.set_para(ps[6], "가. 교육명: …")

    # 산출물 여럿(공문 + 붙임)이면
    BUILDS = [
        dict(source="공문 레퍼런스/….hwpx",   output="공문 ….hwpx",        edit=edit_공문),
        dict(source="붙임문서 레퍼런스/….hwpx", output="붙임문서/….hwpx",   edit=edit_붙임),
    ]

    # 받은 문서를 그대로 붙이면(다른 기관이 보낸 안내서·서식 등) — **수신 사본** (2.30.2)
    BUILDS = [
        dict(source="공문 레퍼런스/….hwpx", output="공문 ….hwpx", edit=edit_공문),
        dict(source="받은 문서/….hwpx",    output="붙임문서/….hwpx", copy=True),   # 바이트 그대로 · edit 없음
    ]

    # 같은 종류 결재본이 없으면 — **서식 입히기** (3.2). 다른 결재본(또는 기본 골격)의 모양에 원고 절을 얹어 새로 짓는다
    BUILDS = [
        dict(source="<서식원>.hwpx", output="붙임문서/….hwpx", compose="B. 붙임문서"),            # edit 은 선택
        dict(source="<서식원>.hwpx", output="….hwpx", compose="A. 공문", edit=edit_공문, keep=("<기관명>",)),
    ]

서식 입히기는 서식원의 글을 한 줄도 남기지 않는다 — 남으면 빌드가 멈춘다(`compose.leaks`). 자세한 것은 `compose.py`.

수신 사본은 풀지도 고치지도 않고 **바이트 그대로** 복사한다. 로그에 「수신 사본」으로 남고, 지금 파일이 그 지문과
같은 동안은 ②「기준」·③ 검사·⑤ 대조·⑥ 렌더 소견·⑦ 독자의 판정 대상에서 빠진다(우리가 쓴 문서가 아니다).
한 글자라도 고치면 수신 사본이 아니다 — 그때는 보통 산출물로 돌아가 모든 판정을 받는다.

편집 함수 안에서는 `${SKILL_DIR}/scripts/hwpx.py` 의 함수만 쓴다 (④ R1) — `E.set_para` `E.put`
`E.clone_row` `E.set_section_header` … 목록은 `gongmun-ref-engine`.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import hashlib
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SCRIPT = "4-편집.py"


def _resolve(src, task, root):
    for base in (root, task, ""):
        p = os.path.join(base, src) if base else src
        if os.path.isfile(p):
            return p
    raise FileNotFoundError("복제원을 못 찾았다: %r (최상위·과업 폴더 기준으로 찾았다)" % src)


def _snapshot(task):
    """과업 폴더의 산출물(.hwpx) 상태 — 크기·mtime. 배턴(`_작업/`)은 바뀌어도 정상이라 뺀다."""
    snap = {}
    for base in (task, os.path.join(task, "붙임문서")):
        if not os.path.isdir(base):
            continue
        for f in os.listdir(base):
            if f.lower().endswith(".hwpx"):
                fp = os.path.join(base, f)
                try:
                    st = os.stat(fp)
                    snap[fp] = (st.st_size, int(st.st_mtime))
                except OSError:
                    pass
    return snap


def _diff_snapshot(a, b):
    return sorted(os.path.basename(k) for k in set(a) | set(b) if a.get(k) != b.get(k))


def _declares_builds(code, path):
    """**돌리지 않고** BUILDS/SOURCE 선언 여부만 본다 (ast).

    ★★ 2026-08-29 — 이 검사가 없어서 **읽기 명령이 문서를 덮어썼다.**
      `verify`·`check`·`diag` 는 BUILDS 를 읽으려고 아래 `exec` 를 탄다. 그런데
      `4-편집.py` 가 BUILDS 없이 **모듈 맨 위에서 곧장 편집·저장하는 꼴**이면,
      읽으려는 순간 그 편집이 그대로 돌아 산출물이 옛 판으로 되돌아간다.
      12번 협약 공문이 이 길로 **두 번**(8/29 10:16 · 21:57) rev10 → rev2 로
      되돌아갔고, 배턴에는 「반영 완료」로 적혀 있어 하마터면 그대로 상신될 뻔했다.
      되돌아간 판: `_구/공문_verify로_되돌아간본_260829_1016.hwpx`.

      그래서 **선언이 없으면 아예 실행하지 않는다.** 있을 때만 exec 한다
      (edit 이 함수라 값까지 정적으로 읽을 수는 없다 — 실행 여부만 가른다).
    """
    import ast
    try:
        tree = ast.parse(code, filename=path)
    except SyntaxError:
        return False
    names = set()
    for node in tree.body:                      # **모듈 최상위만** 본다
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
    return "BUILDS" in names or {"SOURCE", "OUTPUT", "edit"} <= names


def _load_specs(task):
    p = os.path.join(task, "_작업", SCRIPT)
    if not os.path.isfile(p):
        raise FileNotFoundError(
            "`_작업/%s` 가 없다 — ④가 편집을 스크립트로 아직 안 썼다.\n"
            "  SOURCE/OUTPUT/edit(E) 를 정의한 파이썬 파일이다 (④ §2.1)" % SCRIPT)
    ns = {"__file__": p}
    with io.open(p, encoding="utf-8") as f:
        code = f.read()
    if not _declares_builds(code, p):
        raise ValueError(
            "%s 에 BUILDS 또는 SOURCE/OUTPUT/edit 이 없다 — **돌리지 않았다.**\n"
            "  선언 없이 맨 위에서 곧장 편집·저장하는 스크립트라면, 읽으려고 돌리는 것만으로\n"
            "  산출물이 옛 판으로 되돌아간다(2026-08-29 12번 공문 실측 2회).\n"
            "  자동 확장을 쓰려면 BUILDS = [dict(source=…, output=…, edit=…)] 를 선언한다 (④ §2.1)"
            % SCRIPT)
    #   ★ 선언이 있어도 exec 는 exec 다 — 규약상 편집은 `edit()` 안에서만 하지만,
    #     지키지 않은 스크립트가 하나라도 있으면 같은 사고가 난다. **돌기 전후로
    #     산출물이 바뀌었는지 재고, 바뀌었으면 크게 알린다.** 조용히 지나가지 않는다.
    before = _snapshot(task)
    exec(compile(code, p, "exec"), ns)
    changed = _diff_snapshot(before, _snapshot(task))
    if changed:
        sys.stderr.write(
            "\n!! ★ BUILDS 를 **읽기만** 했는데 산출물이 바뀌었다 — %s 가 모듈 맨 위에서\n"
            "!!   편집·저장을 하고 있다. 편집은 반드시 `edit()` 안에서만 한다 (④ §2.1).\n"
            "!!   바뀐 것: %s\n"
            "!!   → 되돌린 뒤 스크립트를 고친다. 그대로 두면 검사·대조를 돌릴 때마다 되돌아간다.\n\n"
            % (SCRIPT, " · ".join(changed[:6])))
    if "BUILDS" in ns:
        specs = list(ns["BUILDS"])
    elif "SOURCE" in ns and "OUTPUT" in ns and "edit" in ns:
        specs = [dict(source=ns["SOURCE"], output=ns["OUTPUT"], edit=ns["edit"])]
    else:
        raise ValueError("%s 에 BUILDS 또는 SOURCE/OUTPUT/edit 이 없다" % SCRIPT)
    for s in specs:
        for k in ("source", "output") + (() if (s.get("copy") or s.get("compose")) else ("edit",)):
            if k not in s:
                raise ValueError("BUILDS 항목에 %r 가 없다: %r" % (k, {x: s.get(x) for x in ("source", "output")}))
        if s.get("copy") and s.get("edit"):
            raise ValueError("BUILDS 항목이 copy=True 인데 edit 도 있다 — 수신 사본은 고치지 않는다: %r" % s["output"])
        if s.get("copy") and s.get("compose"):
            raise ValueError("BUILDS 항목이 copy=True 인데 compose 도 있다 — 수신 사본은 짓지 않는다: %r" % s["output"])
    return specs


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def run(task, root):
    """빌드 전부를 돌리고 [{source, output, out_path, sha, entries_diff}] 를 돌려준다."""
    import hwpx as E
    import pack

    specs = _load_specs(task)
    results = []
    for s in specs:
        src = _resolve(s["source"], task, root)
        out_path = os.path.join(task, s["output"])
        od = os.path.dirname(out_path)
        if od and not os.path.isdir(od):
            os.makedirs(od)

        if s.get("copy"):                                  # 수신 사본 — 바이트 그대로 (2.30.2)
            shutil.copyfile(src, out_path)
            if _sha(out_path) != _sha(src):
                raise IOError("수신 사본 배치 실패 — 쓴 파일이 원본과 다르다: %s" % os.path.abspath(out_path))
            results.append(dict(source=s["source"], src_path=src, output=s["output"], copy=True,
                                out_path=out_path, abs_path=os.path.abspath(out_path), sha=_sha(out_path),
                                bytes=os.path.getsize(out_path), entries_diff={}))
            continue
        tmp = tempfile.mkdtemp(prefix="gongmun_build_")   # ★ 매번 새로 — 멱등의 핵심
        try:
            work = os.path.join(tmp, "work")
            pack.unpack(src, work)
            E.load(work)                                   # id 카운터·캐시 리셋 → 결정적
            report, notice = None, []
            if s.get("compose"):                           # ★ 3.2 서식 입히기 — 서식원의 모양에 원고 절을 얹어 새로 짓는다
                import compose as C
                md = os.path.join(task, "_작업", "1-원고.md")
                if not os.path.isfile(md):
                    raise FileNotFoundError("서식 입히기는 원고 절로 짓는다 — `_작업/1-원고.md` 가 없다")
                sets = C.source_sets(E)                    # 고치기 전에 서식원 글을 적어 둔다(남았는지 볼 잣대)
                report = C.compose(E, md, s["compose"], out=lambda *_: None)
            if s.get("edit"):
                s["edit"](E)
            E.save()
            if s.get("compose"):
                block, notice = C.leaks(E, sets, md, s.get("keep", ()))
                if block:
                    raise C.ComposeError(
                        "서식 입히기 — 서식원 글이 %d곳 남았다 (다른 문서의 글이다 · 「%s」):\n%s\n%s"
                        "  → 원고에 그 글을 쓰거나, edit(E) 에서 이 문서 글로 바꾼다. 이 문서에도 맞는 글(기관명 등)이면\n"
                        "    BUILDS 항목에 keep=(\"…\",) 로 적는다. 산출물은 쓰지 않았다"
                        % (len(block), s["output"], "\n".join("     · %s" % b[:60] for b in block[:12]),
                           "  ※ 자리표(○○ · [ ] · 날짜 뒤 빈 요일 「(  )」)가 든 줄이 있다 — 값을 채운다(요일까지 · keep 으로 넘기지 않는다)\n"
                           if any(C.PLACEHOLDER.search(b) for b in block) else ""))
            out_tmp = os.path.join(tmp, "out.hwpx")
            pack.repack(src, out_tmp, work, blank_prvimage=True)      # ★ 3.2 — 복제원 미리보기 그림을 흰 그림으로
            if s.get("compose"):
                C.trim_package(out_tmp)                    # 둘째 구역 · 서식원 문서 정보를 뺀다
            diff = pack.diff_entries(src, out_tmp)
            shutil.copyfile(out_tmp, out_path)             # 덮어쓰기 — 지우기 막힌 환경에서도 된다
            # ★ 쓰고 나서 다시 읽는다 (2026-08-17 사고 — 빌드는 성공했는데 폴더에는 복제원이 남아 있었다).
            #   여기서 잡는 것은 「복사 자체가 안 된 경우」다. 「엉뚱한 폴더에 쓴 경우」는
            #   경로를 로그에 남겨 사람이 보게 한다 — placed.py 가 과업 폴더를 따로 대조한다.
            if _sha(out_path) != _sha(out_tmp):
                raise IOError("배치 실패 — 쓴 파일이 다르다: %s" % os.path.abspath(out_path))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        results.append(dict(source=s["source"], src_path=src, output=s["output"],
                            out_path=out_path, abs_path=os.path.abspath(out_path), sha=_sha(out_path),
                            bytes=os.path.getsize(out_path), entries_diff=diff,
                            compose=s.get("compose"), compose_report=report, frame_notice=notice))
    return results


def stray_sources(task, root):
    """`_작업/_구/` 에 있는데 BUILDS 가 안 쓰는 복제원 — 어느 것이 현행인지 흐려진다.

    손질을 되받을 때마다 하나씩 쌓인다. 지우지 않고 이름만 알린다 (2026-08-15 실측 4개).
    """
    d = os.path.join(task, "_작업", "_구")
    if not os.path.isdir(d):
        return []
    try:
        used = {os.path.basename(s["source"]) for s in _load_specs(task)}
    except (FileNotFoundError, ValueError):
        return []
    return sorted(f for f in os.listdir(d)
                  if f.lower().endswith((".hwpx", ".hwp")) and f not in used)


def pairs(task, root):
    """빌드하지 않고 **(산출물 경로, 복제원 경로)** 목록만 돌려준다.

    ③ 검사·⑤ 대조가 산출물 수만큼 스스로 돌기 위해 쓴다 —
    산출물이 둘인 과업에서 마지막 하나만 배턴에 남던 것을 막는다 (2026-08-15 실측).
    """
    return [(os.path.join(task, s["output"]), _resolve(s["source"], task, root))
            for s in _load_specs(task) if not s.get("copy")]


def copies(task, root):
    """수신 사본 항목(copy=True)의 (산출물 경로, 원본 경로) — 짓지 않고 바이트 그대로 붙이는 것 (2.30.2)."""
    return [(os.path.join(task, s["output"]), _resolve(s["source"], task, root))
            for s in _load_specs(task) if s.get("copy")]


def log_md(results):
    """`4-편집로그.md` 본문 — 빌드가 자동으로 쓴다. rev 가 빌드 회차다."""
    L = ["# 편집 로그 — `_작업/4-편집.py` 빌드", "",
         "**멱등** — 매번 복제원에서 새로 만들었다. 같은 스크립트면 같은 바이트가 나온다.", "",
         "| 복제원 | 산출물 | 크기 | sha256(16) | zip 엔트리 |", "|---|---|---:|---|---|"]
    for r in results:
        d = r["entries_diff"]
        if r.get("compose"):                      # 서식 입히기 — 구역·문서 정보를 바꾸므로 엔트리 차이가 정상이다
            d = {k: v for k, v in d.items() if not k.startswith(("Contents/section", "Contents/content.hpf"))}
        L.append("| %s | %s | %s | `%s` | %s |" % (
            r["source"] + (" (서식원 — 서식 입히기)" if r.get("compose") else ""), r["output"],
            "{:,}".format(r["bytes"]), r["sha"],
            "수신 사본 — 바이트 그대로" if r.get("copy") else ("동일 ✅" if not d else "⚠ " + " · ".join(d.keys()))))
    for r in results:
        if r.get("compose_report"):
            L += ["", "**서식 입히기 — %s** (원고 「%s」 절)" % (r["output"], r["compose"])]
            L += ["- %s" % x for x in r["compose_report"]]
            if r.get("frame_notice"):
                L.append("- 서식원의 틀 글이 그대로다(기관명·결재란 등) — 이 문서에 맞는지 본다: "
                         + " · ".join(x[:24] for x in r["frame_notice"][:8]))
    L += ["", "**놓인 자리** — 아래 경로에 실제로 이 sha 로 놓였는지 확인해야 한다 (2026-08-17 사고).", ""]
    for r in results:
        L.append("- `%s`" % r.get("abs_path", r["out_path"]))
    L += ["", "편집 내용은 `_작업/4-편집.py` 가 정본이다 — 이 로그는 결과 기록이다.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__.strip()); sys.exit(2)
    task = sys.argv[1]
    root = sys.argv[2] if len(sys.argv) > 2 else "."
    for r in run(task, root):
        print("빌드 ✅ %s → %s (%s, %s)" % (r["source"], r["output"], r["bytes"], r["sha"]))
        if r["entries_diff"]:
            print("   ⚠ 엔트리 차이:", r["entries_diff"])
