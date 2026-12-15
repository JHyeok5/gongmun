# -*- coding: utf-8 -*-
"""환경 점검 — 이 컴퓨터에서 세트가 돌 수 있는가.

라우터가 **첫머리에 부른다.** 사용자가 칠 일은 없다.

    python3 "${SKILL_DIR}/scripts/cli.py" doctor          # 점검만
    python3 "${SKILL_DIR}/scripts/cli.py" doctor --fix    # 없으면 설치까지 시도

## 왜 필요한가

이 세트는 두 층으로 나뉜다 —

| 층 | 필요한 것 | 없으면 |
|---|---|---|
| 배턴 · 진도판 · 게이트 · 라우팅 | **표준 라이브러리만** | 언제나 돈다 |
| 편집 · 진단 · 검사 · 대조 (hwpx) | **`lxml`** | 문서를 만들지 못한다 |

앞의 층이 뒤의 층 없이도 도는 것은 의도한 설계다. `lxml` 이 없어도
「어디까지 왔나」는 답할 수 있고, **무엇이 없어서 못 하는지 정확히 말할 수 있다.**

## 설치가 안 되는 환경이 있다

Cowork 가 사용자 컴퓨터에서 돌 때, 파이썬은 **네트워크가 없는 로컬 VM** 에서 실행된다.
거기서는 `pip install` 이 실패한다 — 실측 확인. 그때는 억지로 재시도하지 말고
**무엇이 없는지, 어디서 해결해야 하는지** 사용자에게 말한다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import os
import platform
import subprocess
import sys

NEEDED = [("lxml", "hwpx 편집·진단·검사·대조")]
OPTIONAL = [("PIL", "그림 다루기 — 없으면 렌더 쪽 이미지가 BMP 로 남아 미리보기를 못 본다"), ("openpyxl", "xlsx 읽기")]


def write_registry(root):
    """`결재 목록.md` 틀 — 「기안한문서」 내보내기(.xls)가 없을 때 그 정본을 대행한다(⓪ §6-4) → 경로.
    틀은 코드가 준다(칸이 문서마다 달라지지 않게). 이미 있으면 덮지 않는다(FileExistsError)."""
    p = os.path.join(root, "결재 목록.md")
    with open(p, "x", encoding="utf-8", newline="\n") as f:
        f.write("# 결재 목록 — 「1. 관련」 번호의 정본\n\n"
                "전자결재 **「기안한문서」 내보내기**(`기안한문서.xls`)가 있으면 그것이 정본이다.\n"
                "없을 때 이 파일에 채운다 — **결재가 날 때마다 한 줄**.\n\n"
                "「결재 났어, ○○과-1517, 4월 17일」이라고 알려주면 AI 가 채운다.\n\n"
                "| 문서번호 | 제목 | 기안일자 | 결재완료일자 | 수신자 |\n"
                "|---|---|---|---|---|\n")
    return p


def _has(mod):
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def _net(timeout=4):
    import socket
    for host in ("pypi.org", "files.pythonhosted.org"):
        try:
            socket.create_connection((host, 443), timeout=timeout).close()
            return True
        except Exception:
            continue
    return False


def _pip(mod):
    """설치를 시도한다. 환경마다 막는 방식이 달라 세 갈래를 차례로 본다."""
    tries = [
        [sys.executable, "-m", "pip", "install", "-q", mod],
        [sys.executable, "-m", "pip", "install", "-q", "--user", mod],
        [sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", mod],
    ]
    for cmd in tries:
        try:
            r = subprocess.run(cmd, env=_enc.env(), timeout=180, **_enc.RUN)
        except Exception as e:
            return False, "%s: %s" % (type(e).__name__, e)
        if r.returncode == 0:
            return True, " ".join(cmd[3:])
    return False, (_enc.text(r.stderr) or _enc.text(r.stdout)).strip().split("\n")[-1][:160]


def check(root=".", fix=False):
    """{ok, can_edit, lines, todo} — ok 는 배턴층, can_edit 는 편집층."""
    lines = []
    todo = []

    lines.append("파이썬 %s · %s %s" % (platform.python_version(), platform.system(), platform.machine()))
    if sys.version_info < (3, 6):
        todo.append("파이썬 3.6 이상이 필요하다 (지금 %s)" % platform.python_version())

    # 쓰기 권한 — 배턴을 남길 수 있어야 한다
    #
    # ★ 지우기로 판정하지 않는다. Cowork 가 사용자 컴퓨터에서 돌 때 마운트된 폴더는
    #   **쓰기는 되고 지우기는 안 된다**(`rm` 이 Operation not permitted). 처음 이 점검을
    #   「쓰고 지워보기」로 짰다가 멀쩡한 환경을 「쓰기 불가」로 오판했다.
    #   배턴을 남기는 데 필요한 것은 **쓰기와 덮어쓰기**뿐이다.
    # ★ 재는 자리는 **작업 폴더**(세트 폴더)다 — 2.23.0 까지 스킬 scripts/ 를 재서, 스킬이
    #   읽기 전용으로 깔린 곳(코워크 스킬 캐시 등)에서 멀쩡한 작업 폴더를 「쓰기 불가」로 오판했다.
    can_write = False
    import filing as _fw
    probe = os.path.join(_fw.set_dir(root), ".write_test")   # license·skillpack 이 무시하는 이름
    try:
        for _ in range(2):                    # 두 번 — 덮어쓰기까지 확인
            with open(probe, "w") as f:
                f.write("gongmun doctor")
        can_write = True
    except OSError as e:
        todo.append("작업 폴더에 쓸 수 없다 (%s) — 배턴을 남기지 못한다" % e.__class__.__name__)
    try:
        os.remove(probe)                      # 지워지면 좋고, 안 지워져도 문제 아니다
        rm_ok = True
    except OSError:
        rm_ok = False
    lines.append("작업 폴더 쓰기 %s%s" % ("가능" if can_write else "❌ 불가",
                                     "" if rm_ok else " (지우기는 막혀 있다 — 아래 「지우기」 줄을 본다)"))

    # 필수 모듈
    missing = [(m, why) for m, why in NEEDED if not _has(m)]
    if missing and fix:
        online = _net()
        lines.append("네트워크 %s" % ("있음" if online else "없음"))
        if online:
            for m, why in list(missing):
                ok, how = _pip(m)
                lines.append("%s 설치 %s (%s)" % (m, "✅" if ok else "❌", how))
                if ok:
                    missing = [x for x in missing if x[0] != m]
        else:
            lines.append("네트워크가 없어 설치를 시도하지 않았다")
    for m, why in NEEDED:
        lines.append("%-10s %s   ← %s" % (m, "✅" if _has(m) else "❌ 없음", why))
    for m, why in OPTIONAL:
        lines.append("%-10s %s   ← %s (선택)" % (m, "✅" if _has(m) else "—", why))

    if missing:
        todo.append("`%s` 가 없다 — **문서를 만들거나 검사할 수 없다.** "
                    "배턴·진도판·게이트는 그대로 돈다" % ", ".join(m for m, _ in missing))
        if not _net():
            todo.append("이 환경은 **네트워크가 없어 `pip install` 이 안 된다.** "
                        "네트워크가 있는 세션에서 돌리거나, 관리자에게 `pip install lxml` 을 요청한다")

    # 기준본 후보 — 기결재 과업 (도면 9 §5). `pick` 과 같은 규칙 — `공문 …` 이 없으면 이름으로 가른다(`loose_docs`)
    import filing as _filing
    per_label, n_docs, files = {}, 0, []
    for _t, _lab in _filing.walk_tasks(root, only_approvable=True):
        if _lab.get("state") != "기결재":
            continue
        c = _filing.count_docs(_t)
        gong = [os.path.join(_t, f) for f in c["공문"]] or [p for k_, p in _filing.loose_docs(_t) if k_ == "공문"]
        if not gong:
            continue
        k = _filing.biz_label(_lab.get("project"))
        per_label[k] = per_label.get(k, 0) + 1
        n_docs += len(gong)
        files += gong
    if per_label:
        lines.append("기준본 후보 — 기결재 과업 %d곳 · 공문 %d건 (%s)" % (
            sum(per_label.values()), n_docs,
            " · ".join("%s %d" % (k, v) for k, v in sorted(per_label.items(), key=lambda x: -x[1]))))
        for k, v in sorted(per_label.items()):
            if v <= 2:
                lines.append("  ⚠ %s 기결재 과업 %d곳 — 관찰은 되지만 관행이라고 부르기엔 적다" % (k, v))
    else:
        lines.append("기준본 후보 — 기결재 과업 없음")
        todo.append("기결재 과업(공문 `.hwpx`)이 하나도 없다 — **막지 않는다.** 기본 골격에 서식 입히기(③단계)로 짓고, "
                    "결재가 쌓이면 `pick` 이 저절로 후보로 올린다 — 같은 종류면 복제(①), 다른 종류면 그 모양을 빌린다(②) (② §1-2)")
    _old = [os.path.join(b_, x) for b_ in _filing.business_dirs(root) for x in _filing.REF
            if os.path.isdir(os.path.join(b_, x))]
    if _old:
        lines.append("  (옛 레퍼런스 폴더 %d곳 — 더 읽지 않는다. 지우지 않고 둔다)" % len(_old))

    # ㊴ 복제원 자격 — 잠긴 문서·변경추적 기록은 복제원이 될 수 없다 (회차 A-4). 최근 20건만 본다(느린 일)
    try:
        import sys as _sys
        _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import hwpx as _E
        unfit = []
        for fp in sorted(files)[-20:]:
            if not fp.lower().endswith(".hwpx"):
                continue
            okq, why, _, _dead = _E.qualify(fp)
            if not okq:
                unfit.append((os.path.relpath(fp, root), why[0]))
        if unfit:
            lines.append("  ❌ 복제원으로 못 쓰는 기결재 공문 %d건 (최근 20건 중)" % len(unfit))
            for f, why in unfit[:5]:
                lines.append("     %s — %s" % (f[-50:], why[:60]))
            todo.append("복제원 자격 없는 기결재 공문 %d건 — 잠긴 문서나 변경추적이 남은 문서다. "
                        "기준본으로 고르면 한글에서 풀어 다시 저장한 사본을 쓴다" % len(unfit))
        elif files:
            lines.append("  ✅ 최근 기결재 공문 %d건 전부 열리고 변경추적 기록 없음" % min(20, len(files)))
    except Exception as e:
        lines.append("  — 복제원 자격 검사를 건너뜀 (%s)" % type(e).__name__)

    try:
        reg = [f for f in os.listdir(root)
               if f == "결재 목록.md" or (f.lower().endswith(".xls") and "기안" in f)]
    except OSError:
        reg = []

    # ★ 이 폴더에서 **지우기가 되는가** — 실측한다 (2026-08-19 사고의 배경 조건).
    #   Cowork 가 붙여 주는 폴더는 rm·rmdir 이 「Operation not permitted」로 막히는 일이 있다.
    #   그러면 「복사 → 원본 삭제」로 개명하는 방식이 **삭제만 실패**해 폴더가 두 벌 남는다.
    #   실제로 그렇게 34곳이 갈라졌다. 세션 첫머리에 알면 사람도 AI도 그 방식을 안 고른다.
    _canrm = rm_ok            # 위 쓰기 검사에서 이미 실측했다 — 두 번 재지 않는다
    if _canrm:
        lines.append("지우기    ✅ 된다   ← 개명·정리에 제약 없음")
    else:
        lines.append("지우기    ⚠ 막혀 있다   ← **폴더 개명은 반드시 이름 바꾸기(rename)로.**")
        lines.append("            복사 후 원본 삭제 방식은 삭제만 실패해 **두 벌이 남는다** (⓪ §3-1)")
        todo.append("이 폴더는 지우기가 막혀 있다 — 지울 것은 `_to_delete/` 로 옮긴다")

    # ★ 지울 수 **없는 이름** — 꼬리 공백·꼬리 점 (2026-08-23 실측).
    #   Win32 는 일반 경로의 꼬리를 잘라내고 찾는다. 그래서 탐색기도 rmdir 도 「없다」고
    #   하는데 폴더는 남는다. 위 「지우기 ✅ 된다」는 **정상 이름으로만** 잰 것이라 이걸 못 잡는다.
    #   실사고 — `_to_delete/` 안 두 곳이 안 지워져 사용자가 「이 PC 문제」로 오해했다.
    try:
        import sys as _s3
        _s3.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import filing as _fl0
        _tails = _fl0.tail_bad_names(root)
        if _tails and fix:
            _done, _left = 0, []
            for _p, _clean in _tails:
                try:
                    os.rename(_fl0.long_path(_p),
                              _fl0.long_path(os.path.join(os.path.dirname(_p), _clean)))
                    _done += 1
                except Exception:                 # noqa: BLE001
                    _left.append(_p)
            lines.append("이름 점검  ✅ 꼬리 공백·점 %d곳을 바로잡았다" % _done)
            for _p in _left:
                todo.append("이름을 못 고쳤다 — %s" % os.path.relpath(_p, root))
        elif _tails:
            lines.append("이름 점검  ⚠ 지울 수 없는 이름 %d곳   ← 꼬리 공백·꼬리 점" % len(_tails))
            for _p, _c in _tails[:5]:
                lines.append("            [%s]" % os.path.relpath(_p, root))
            todo.append("꼬리 공백·꼬리 점이 붙은 이름 %d곳 — **탐색기로는 못 지운다.** "
                        "`doctor --fix` 가 이름을 바로잡는다" % len(_tails))
        else:
            lines.append("이름 점검  ✅ 꼬리 공백·점 없음   ← 탐색기로 지워진다")
    except Exception as _e:                       # noqa: BLE001
        lines.append("이름 점검  — (%s)" % type(_e).__name__)

    # 결재 목록을 **읽을 수 있는가** — 이름만 아는 것과 읽는 것은 다르다
    try:
        import sys as _s2
        _s2.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import registry as _rg
        _ok, _why = _rg.status(root)
        lines.append("결재 목록  %s %s   ← 제목·시행일의 정본 (⓪ §6-4)"
                     % ("✅" if _ok else "⚠", _why))
        if not _ok and "xlrd" in _why:
            todo.append("xlrd 없음 — `기안한문서.xls` 를 못 읽어 재라벨 판정이 안 된다")
    except Exception as _e:
        lines.append("결재 목록  — (%s)" % type(_e).__name__)
    # `_개선.md` — 없으면 `--fix` 로 틀을 만든다. 표의 모양이 코드에만 있어야 안 낡는다.
    try:
        import sys as _s
        _s.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import filing as _fl
        _ip = _fl.improvements_path(root)
        if _ip:
            _im = _fl.improvements(root)
            lines.append("개선 대장  ✅ %d건   ← 쓸수록 나아지는 고리" % len(_im["rows"]))
            if _im["bad"]:
                todo.append("`_개선.md` 상태 낱말이 넷(반영·대기·정정·기록) 밖인 줄 %d개 — "
                            "세기에서 빠진다" % len(_im["bad"]))
        elif fix:
            _new = _fl.improvements_ensure(root)
            lines.append("개선 대장  ✅ 틀을 만들었다 — %s"
                         % (os.path.relpath(_new, root) if _new else "만들지 못했다"))
        else:
            lines.append("개선 대장  —   ← 쓸수록 나아지는 고리")
            todo.append("`_개선.md` 가 없다 — `doctor --fix` 가 틀을 만든다. "
                        "**표의 칸 모양을 지어내지 않는다**")
    except Exception as e:
        lines.append("개선 대장  — (%s)" % type(e).__name__)

    if not reg and fix:
        try:
            write_registry(root)
            reg = ["결재 목록.md"]
            lines.append("결재 목록  ✅ 틀을 만들었다 — 결재 목록.md")
        except OSError as e:
            lines.append("결재 목록  — 틀을 못 만들었다 (%s)" % type(e).__name__)
    else:
        if not reg:
            lines.append("결재 목록  —   ← 「1. 관련」 번호의 정본이 없다")
    if not reg:
        todo.append("결재 목록이 없다 — `doctor --fix` 가 `결재 목록.md` 틀을 만든다 (⓪ §6-4)")

    # ★ 지금 도는 코드가 어디 것인가 — 스킬 안인가 폴더 안인가.
    #   두 벌이 생기면 조용히 갈린다. 갈리기 전에 어느 쪽이 도는지 늘 보이게 한다.
    lines.append("파이썬 경로  %s" % sys.executable)   # ★ 인터프리터가 갈리면 lxml 유무가 갈린다
    import filing as _fg
    _sk = _fg.skill_dir()
    # ★ 연결은 여럿일 수 있다 — PC 마다 같은 폴더를 다른 경로로 본다 (2026-08-26)
    _bind = _fg.root_bindings()
    _live = [r for r in _bind["roots"] if os.path.isdir(r)]
    if _bind["roots"]:
        _rp = os.path.realpath(root)
        _hit = any(os.path.realpath(r) == _rp for r in _bind["roots"])
        lines.append("작업 루트  %s 연결 %d곳 · 이 자리 %d곳   ← %s" %
                     ("✅" if _hit else "⚠", len(_bind["roots"]), len(_live), _bind["source"]))
        for _r in _bind["roots"]:
            lines.append("           %s %s" % ("·" if os.path.isdir(_r) else "—", _r))
        if not _live:
            todo.append("이 자리에서 쓸 수 있는 연결이 없다 — `cli.py root \"%s\" --apply` 로 더한다" % root)
        elif not _hit:
            todo.append("지금 도는 루트가 연결 목록에 없다 — `cli.py root \"%s\" --apply` 로 더한다" % root)
    else:
        lines.append("작업 루트  — 사용자 연결 없음   ← 설치 때 `cli.py root`로 고른다")
    if _sk:
        lines.append("도는 코드  스킬 안 — %s" % _sk)
        _rf = os.path.join(_sk, "references")
        _n = len([f for f in os.listdir(_rf) if f.endswith(".md")]) if os.path.isdir(_rf) else 0
        lines.append("참조 문서  %s   ← references/ %d벌" % ("✅" if _n >= 11 else "❌", _n))
        if _n < 11:
            todo.append("`references/` 문서가 %d벌뿐이다 — 스킬이 온전히 안 들어왔다 (11벌이어야 한다)" % _n)
    else:
        lines.append("도는 코드  폴더 안(소스) — %s   ← 개발용. 배포본은 스킬 안에 있다"
                     % os.path.dirname(os.path.abspath(__file__)))
    # `.hwp` 변환기 — 한컴 공식 자동화 우선, 기존 JAR 예비. 없어도 나머지는 다 돈다.
    try:
        import hwp_convert as _hc
        _why = _hc.why()
        if _why is None:
            _engines = _hc.engines()
            lines.append("hwp 변환기 ✅ %s   ← .hwp → .hwpx 자동 변환" % " → ".join(_engines))
            if "jar" in _engines:
                lines.append("            JAR: %s" % _hc.jar())
        else:
            lines.append("hwp 변환기 —   ← %s" % _why)
            lines.append("            (없어도 나머지는 다 돈다 — 한글에서 hwpx 로 저장을 부탁하면 된다)")
    except Exception as _e:                   # noqa: BLE001
        lines.append("hwp 변환기 — (%s)" % type(_e).__name__)

    # 문서 관행 (3.0) — 이 기관이 공문을 쓰는 방식. 확정 항목만 막는다
    try:
        import practice as _pr
        _pf = _pr.load(root)
        if _pf.newer:
            lines.append("문서 관행  ⚠ 절이 형식 %s — 이 스킬은 형식 %d 까지 읽는다 ← 스킬을 갱신한다(그때까지 기본값으로 돈다)" % (_pf.format, _pr.FORMAT))
        elif _pf.legacy:
            lines.append("문서 관행  ★ 3.0 전에 쓰던 작업 폴더 — 절이 없다. 2.x 값을 확정으로 읽어 전과 같게 막는다 ← `cli.py profile adopt` 로 이 폴더에 적는다")
        elif _pf.path and not _pf.present:
            lines.append("문서 관행  ⬜ 절 없음 — 기본값(편람)으로 돈다 ← `cli.py profile seed --apply` · 결재본이 있으면 `profile build`")
        elif _pf.path:
            _nb = sum(1 for k in _pr.catalog() if _pf.blocks(k))
            _nw = sum(1 for k in _pr.catalog() if _pf.judged(k) and not _pf.blocks(k))
            lines.append("문서 관행  ✅ 막는 항목 %d · 알리기만 %d · 판정 안 함 %d   ← `cli.py profile`" % (_nb, _nw, len(_pr.catalog()) - _nb - _nw))
        for _k, _v, _why in _pf.bad:
            lines.append("            ⚠ 못 읽은 줄 — %s = %r · %s (그 항목은 막지 않는다)" % (_k, _v, _why))
    except Exception as _e:                   # noqa: BLE001
        lines.append("문서 관행  — (%s)" % type(_e).__name__)

    # 깊이·경로 길이 (3.0) — 작업 폴더를 1단계로 세어 7단계까지 · 경로는 260자(윈도)
    try:
        import filing                       # ★ 3.0.1 — 이 이름을 들이지 않아 NameError 로 줄이 죽어 있었다(시험이 「폴더 깊이」 글자만 봤다)
        _dr = filing.depth_report(root)
        _pruned = 0
        _olds = filing.old_render_dirs(root)   # 3.0.3 — 깊이 검사가 훑다 멈춘 범위와 상관없이 전부 모은다
        if fix and _olds:                    # 비어 있는 옛 꼴 렌더 폴더(잔재 파일만 남은 것 포함)를 치운다. 이미지가 있으면 그대로 둔다
            import render as _rdr
            for _d, _k in _olds:
                _pruned += 1 if _rdr.prune_empty(_d, tries=1) else 0
            if _pruned:
                _dr = filing.depth_report(root)
                _olds = filing.old_render_dirs(root)
        _ok = not _dr["deep"] and _dr["maxlen"] < filing.PATH_WARN
        lines.append("폴더 깊이  %s 가장 깊은 곳 %d단계(한도 %d) · 가장 긴 경로 %d자(윈도 한도 %d)%s" % (
            "✅" if _ok else "⚠", _dr["depth"], filing.DEPTH_MAX, _dr["maxlen"], filing.PATH_MAX,
            " · 일부만 훑었다" if _dr["partial"] else ""))
        if _pruned:
            lines.append("            빈 옛 렌더 폴더 %d곳을 치웠다" % _pruned)
        if _olds:
            _nh = sum(1 for _d, _k in _olds if _k == "해시")
            lines.append("            옛 꼴 렌더 폴더 %d곳 — 깊이에서 뺐다(다시 만들 수 있는 캐시다) · 빈 것은 `doctor --fix` 가 치운다" % len(_olds))
            if _nh:
                lines.append("              · 2.30~2.35 가 만든 것 %d곳 — 그 문서를 다시 렌더하면 사라진다" % _nh)
            if len(_olds) - _nh:
                lines.append("              · 그 전 판이 만든 것 %d곳 — 지금 판이 읽지 않는다. 다시 렌더해도 남는다 · 지워도 된다(사용자가 정한다)" % (len(_olds) - _nh))
        for _x in _dr["deep"][:3]:
            lines.append("            깊다 — %s" % _x)
        for _x in _dr["long"][:3]:
            lines.append("            길다(%d자 이상) — …%s" % (filing.PATH_WARN, _x[-70:]))
        if _dr["deep"]:
            todo.append("폴더가 %d단계를 넘는 곳이 있다 — 사업 아래 분류를 한 층으로 줄이거나, 하위 결재 건을 번호(`1-1.`)로 같은 층에 둔다" % filing.DEPTH_MAX)
        if _dr["maxlen"] >= filing.PATH_WARN:
            todo.append("경로가 %d자를 넘는 파일이 있다 — 윈도는 %d자에서 막힌다. 폴더·파일 이름을 줄인다" % (filing.PATH_WARN, filing.PATH_MAX))
    except Exception as _e:                   # noqa: BLE001
        lines.append("폴더 깊이  — (%s)" % type(_e).__name__)

    # 한글 보안 모듈 (2.34.1) — 없으면 렌더·변환 때마다 「접근 허용」 창이 뜬다. 윈도·한글 PC 에서만 본다
    try:
        import hwpsec as _hs
        _st = _hs.status()
        if _st["applies"]:
            if _st["ok"]:
                lines.append("한글 보안  ✅ 모듈 등록됨   ← 렌더·변환 때 「접근 허용」 창이 뜨지 않는다")
            elif _st.get("bad"):
                lines.append("한글 보안  ⚠ 비트 어긋남 — %d비트 모듈 · 한글은 %d비트   ← 창이 그대로 뜬다 · `cli.py hwpsec`"
                             % (_st["bad"][0][2], _st["hancom"][0]))
            else:
                lines.append("한글 보안  ⚠ 모듈 없음   ← 렌더·변환 때마다 「접근 허용」 창이 뜬다 · `cli.py hwpsec`")
    except Exception as _e:                   # noqa: BLE001
        lines.append("한글 보안  — (%s)" % type(_e).__name__)

    for _old in (os.path.join(root, "_gongmun"),
                 os.path.join(root, "공문서 작업 세트", "_gongmun")):
        if os.path.isdir(_old):
            lines.append("옛 코드    ⚠ %s 가 남아 있다 — 지금 도는 것은 위의 것이다"
                         % os.path.relpath(_old, root))

    # 세트 폴더가 하위에 있는 배치(작업폴더/공문서 작업 세트/)도 본다
    sd = _fg.set_dir(root)
    if os.path.abspath(sd) != os.path.abspath(root):
        lines.append("세트 폴더  공문서 작업 세트/   ← 도구·설정이 이 안에 있다")
    for f, why in [("_설정.md", "기관 고유값 — 라벨·비목·결재번호 형식"),
                   ("README.md", "사용자용 안내")]:
        here = os.path.isfile(os.path.join(sd, f)) or os.path.isfile(os.path.join(root, f))
        lines.append("%-10s %s   ← %s" % (f, "✅" if here else "—", why))
        if f == "_설정.md" and not here:
            todo.append("`_설정.md` 가 없다 — 스킬이 본문의 예시값(○○대 기준)을 쓰게 된다")

    return {"ok": can_write and not [t for t in todo if "파이썬" in t or "쓸 수 없다" in t],
            "can_edit": not missing,
            "lines": lines, "todo": todo}


def report(root=".", fix=False):
    r = check(root, fix)
    for l in r["lines"]:
        print("  " + l)
    print()
    if r["todo"]:
        for t in r["todo"]:
            print("  ⚠ " + t)
        print()
    if r["can_edit"] and r["ok"]:
        print("준비됨 — 편집까지 전부 돈다")
    elif r["ok"]:
        print("일부 준비됨 — **배턴·진도판·게이트는 되고, 문서 편집·검사는 안 된다**")
    else:
        print("❌ 준비 안 됨 — 위 ⚠ 를 먼저 해결한다")
    return 0 if (r["ok"] and r["can_edit"]) else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    sys.exit(report(args[0] if args else ".", fix="--fix" in sys.argv))
