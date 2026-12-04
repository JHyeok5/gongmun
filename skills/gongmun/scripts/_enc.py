# -*- coding: utf-8 -*-
"""한글 인코딩 고정 — 진입점마다 **맨 먼저** 부른다 (2026-08-22).

★ 왜 — GPT(Work)·Codex 의 콘솔이 CP949 로 열리면 상태 기호(✅ ❌ ⚠ ★ ⓪①②)와 한글
  경로에서 `UnicodeEncodeError` 로 죽거나 물음표로 깨졌다. 이 세트는 **판정 결과를 글자로**
  전하므로, 출력이 깨지면 세트 전체가 무용지물이다. 그래서 규칙이 아니라 코드로 고정한다.

  ⑴ 진입점에서 `import _enc` 한 줄 — 표준 출력·오류를 UTF-8(errors=replace)로 다시 연다
  ⑵ 하위 프로세스에는 `env=_enc.env()` 로 `PYTHONUTF8=1` · `PYTHONIOENCODING=utf-8` 을 물린다
  ⑶ `subprocess.run(..., **_enc.RUN)` 으로 `encoding="utf-8", errors="replace"` 를 붙인다
  ⑷ 받은 쪽은 `(r.stderr or "").strip()` 으로 방어한다 — None 이 올 수 있다

  회귀 시험은 `filing.selftest()` 의 「인코딩」 항목이 지킨다.
"""
import os
import sys

RUN = dict(capture_output=True, text=True, encoding="utf-8", errors="replace")
# ★ creationflags=CREATE_NO_WINDOW 를 여기 넣지 않는다 (2026-10-11 실측) — 어사이드 샌드박스에서
#   PowerShell(.cmd 런처)이 아무것도 못 찍어 ⑥ 렌더가 「한글이 깔려 있지 않다」로 끝났다.
#   번쩍이던 터미널 창은 이 스킬의 하위 프로세스가 아니었다(명령이 끝난 뒤에도 떴다).


def env(base=None):
    """하위 프로세스에 물려줄 환경 — UTF-8 을 강제한다."""
    e = dict(os.environ if base is None else base)
    e["PYTHONUTF8"] = "1"
    e["PYTHONIOENCODING"] = "utf-8"
    return e


def text(x):
    """`None` 일 수 있는 하위 프로세스 출력을 안전하게 문자열로."""
    return x or ""


def _mkdtemp(suffix=None, prefix=None, dir=None):
    """`tempfile.mkdtemp` 와 같되 **권한을 부모 폴더에서 물려받는다** (2026-10-11 · 어사이드 실측).

    ★ 파이썬 3.13+ 윈도우의 mkdtemp 는 0o700 을 「소유자만」 ACL 로 건다. 샌드박스(AppContainer)
      프로세스는 그 목록에 없어 **자기가 만든 임시 폴더 안에 하위 폴더를 못 만든다**(WinError 5) —
      자기 테스트가 실패하고, 그러면 모든 명령이 exit 1 이 된다.
    """
    import tempfile
    import uuid
    base = dir or tempfile.gettempdir()
    for _ in range(100):
        p = os.path.join(base, (prefix or "tmp") + uuid.uuid4().hex[:8] + (suffix or ""))
        try:
            os.mkdir(p)                       # 모드 없이 — 부모 ACL 상속
        except FileExistsError:
            continue
        return os.path.abspath(p)
    raise FileExistsError("임시 폴더를 만들지 못했다: %s" % base)


def fix():
    if os.name == "nt" and sys.version_info >= (3, 13):
        import tempfile
        tempfile.mkdtemp = _mkdtemp           # TemporaryDirectory 도 이것을 부른다
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass                      # 파이프·재정의 불가 스트림이면 조용히 넘어간다
    return True


fix()
