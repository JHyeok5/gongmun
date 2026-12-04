"""
.hwp -> .hwpx 안전 변환 어댑터.

Windows에 정식 한글이 설치되어 있으면 한컴이 공개한 HwpObject 자동화 인터페이스를
먼저 사용한다. 이 경로는 설치 프로그램의 내부 파일을 분석하거나 복제하지 않는다.
공식 자동화를 쓸 수 없는 환경에서는 기존 hwp2hwpx JAR(Apache-2.0)을 예비 경로로
사용한다. 두 경로 모두 불가능하면 호출자가 수동 변환을 안내할 수 있도록 예외를 낸다.

원본 HWP는 열기만 한다. 결과는 임시 HWPX로 만든 뒤 기본 구조를 검증하고, 검증을
통과한 경우에만 목적 경로로 교체한다.
"""

import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import argparse
import os
import shutil
import subprocess
import uuid
import zipfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_HANCOM_SCRIPT = _HERE / "hwp_convert_hancom.ps1"
_LAST_ENGINE = None


def _find_jar():
    """hwp2hwpx JAR를 찾는다.

    정본 자리는 이 스킬 안 `scripts/hwp2hwpx/` 다. 별도 보관 스킬(gongmun-hwp)은
    2026-09-24 에 없앴다(같은 jar 가 두 벌이었다). 형제 스킬 폴더·작업 폴더
    `_gongmun/` 탐색은 옛 배치 호환용 예비 자리로만 남긴다.
    """
    names = ("hwp2hwpx-all.jar",)
    subs = ("", "hwp2hwpx", "scripts/hwp2hwpx", "assets/hwp2hwpx")

    def hit(base):
        for sub in subs:
            for name in names:
                path = Path(base) / sub / name if sub else Path(base) / name
                if path.is_file():
                    return path
        return None

    env = os.environ.get("GONGMUN_HWP2HWPX")
    if env:
        path = Path(env)
        if path.is_file():
            return path
        found = hit(path)
        if found:
            return found

    found = hit(_HERE) or hit(_HERE.parent)
    if found:
        return found

    roots = [_HERE.parent.parent]
    for root in (
        "~/.claude/skills/synced",
        "~/.claude/skills",
        "~/.agents/skills",
        "~/.codex/skills",
        "~/.claude/plugins",
    ):
        roots.append(Path(os.path.expanduser(root)))

    seen = set()
    for base in roots:
        resolved = str(base.resolve()) if base.exists() else str(base)
        if resolved in seen or not base.is_dir():
            continue
        seen.add(resolved)
        try:
            children = sorted(base.iterdir())
        except OSError:
            continue
        for child in children:
            if child.is_dir() and not child.name.startswith("."):
                found = hit(child)
                if found:
                    return found

    try:
        import filing

        candidates = [filing.find_root(os.getcwd())] + list(filing.root_candidates())
        for root in candidates:
            for base in (root, os.path.join(root, filing.SET_DIR)):
                found = hit(os.path.join(base, "_gongmun"))
                if found:
                    return found
    except Exception:  # 변환기 탐색 실패가 모듈 전체를 막아서는 안 된다.
        pass
    return None


def jar():
    """찾은 hwp2hwpx JAR 경로. 없으면 None."""
    return _find_jar()


def _powershell():
    return shutil.which("powershell.exe") or shutil.which("powershell")


def _hwpobject_registered():
    """32/64비트 Windows 등록부에서 한컴 HwpObject 등록 여부를 읽기만 한다."""
    if os.name != "nt":
        return False
    try:
        import winreg
    except ImportError:
        return False

    views = [0]
    for name in ("KEY_WOW64_32KEY", "KEY_WOW64_64KEY"):
        flag = getattr(winreg, name, None)
        if flag is not None:
            views.append(flag)

    for prog_id in ("HWPFrame.HwpObject.2", "HWPFrame.HwpObject.1", "HWPFrame.HwpObject"):
        for view in views:
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CLASSES_ROOT,
                    prog_id,
                    0,
                    winreg.KEY_READ | view,
                ):
                    return True
            except OSError:
                continue
    return False


def hancom_available():
    """설치된 한글의 공식 자동화 경로를 시도할 수 있는지 확인한다."""
    return _HANCOM_SCRIPT.is_file() and _powershell() is not None and _hwpobject_registered()


def jar_available():
    return shutil.which("java") is not None and jar() is not None


def engines():
    """현재 시도 가능한 엔진을 우선순위 순으로 반환한다."""
    result = []
    if hancom_available():
        result.append("hancom")
    if jar_available():
        result.append("jar")
    return result


def why():
    """자동 변환을 전혀 시도할 수 없는 이유. 가능하면 None."""
    if engines():
        return None

    problems = []
    if os.name != "nt":
        problems.append("한컴 자동화는 Windows에서만 사용 가능")
    elif not _hwpobject_registered():
        problems.append("설치된 한글의 HwpObject 자동화 객체를 찾지 못함")
    elif _powershell() is None:
        problems.append("PowerShell을 찾지 못함")
    elif not _HANCOM_SCRIPT.is_file():
        problems.append("한컴 자동화 보조 스크립트가 없음")

    if shutil.which("java") is None:
        problems.append("Java가 없음")
    if jar() is None:
        problems.append("hwp2hwpx JAR가 없음")
    return "; ".join(problems)


def available():
    return bool(engines())


def last_engine():
    """가장 최근 convert() 호출에서 실제 성공한 엔진."""
    return _LAST_ENGINE


def _validate_hwpx(path):
    """컨테이너와 HWPX 핵심 파트가 읽히는지 최소 검증한다."""
    try:
        with zipfile.ZipFile(path, "r") as archive:
            names = set(archive.namelist())
            if "Contents/header.xml" not in names:
                raise RuntimeError("Contents/header.xml이 없습니다")
            sections = sorted(
                name for name in names
                if name.startswith("Contents/section") and name.endswith(".xml")
            )
            if not sections:
                raise RuntimeError("본문 section XML이 없습니다")
            archive.read("Contents/header.xml")
            for section in sections:
                archive.read(section)
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f"손상된 ZIP 항목: {bad}")
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise RuntimeError(f"생성된 HWPX 기본 구조 검증 실패: {exc}") from exc


def _convert_hancom(source, target):
    command = [
        _powershell(),
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(_HANCOM_SCRIPT),
        "-InputPath",
        str(source),
        "-OutputPath",
        str(target),
    ]
    result = subprocess.run(command, env=_enc.env(), timeout=180, **_enc.RUN)
    if result.returncode != 0 or not target.is_file():
        detail = (_enc.text(result.stderr) or _enc.text(result.stdout)).strip()
        raise RuntimeError(f"한컴 자동화 변환 실패(exit {result.returncode}): {detail}")


def _convert_jar(source, target):
    result = subprocess.run(["java", "-jar", str(jar()), str(source), str(target)],
                            env=_enc.env(), timeout=180, **_enc.RUN)
    if result.returncode != 0 or not target.is_file():
        detail = "\n".join(
            line for line in result.stderr.splitlines() if not line.startswith("Picked up")
        ) or result.stdout
        raise RuntimeError(f"JAR 변환 실패(exit {result.returncode}): {detail.strip()}")


def convert(hwp_path, hwpx_path=None, engine="auto"):
    """HWP를 HWPX로 변환한다. 원본은 유지하고 검증된 결과만 목적지에 둔다."""
    global _LAST_ENGINE

    source = Path(hwp_path).expanduser().resolve()
    target = (
        Path(hwpx_path).expanduser().resolve()
        if hwpx_path is not None
        else source.with_suffix(".hwpx")
    )
    selected = str(engine).lower()
    if selected not in ("auto", "hancom", "jar"):
        raise RuntimeError("engine은 auto, hancom, jar 중 하나여야 합니다")
    if not source.is_file():
        raise RuntimeError(f"원본이 없습니다: {source}")
    if source == target:
        raise RuntimeError("입력과 출력 경로가 같습니다")

    choices = engines() if selected == "auto" else [selected]
    if not choices:
        raise RuntimeError(f"자동 변환 불가 — {why()}. 수동 변환 안내로 전환하세요.")
    if selected == "hancom" and not hancom_available():
        raise RuntimeError("한컴 자동화 변환을 사용할 수 없습니다")
    if selected == "jar" and not jar_available():
        raise RuntimeError("JAR 변환을 사용할 수 없습니다")

    target.parent.mkdir(parents=True, exist_ok=True)
    failures = []
    _LAST_ENGINE = None
    for choice in choices:
        temporary = target.with_name(f".{target.stem}.{uuid.uuid4().hex}.tmp.hwpx")
        try:
            if choice == "hancom":
                _convert_hancom(source, temporary)
            else:
                _convert_jar(source, temporary)
            _validate_hwpx(temporary)
            os.replace(temporary, target)
            _LAST_ENGINE = choice
            return target
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            failures.append(f"{choice}: {exc}")
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass

    raise RuntimeError("변환 실패 — " + " | ".join(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HWP를 HWPX로 안전 변환")
    parser.add_argument("--engine", choices=("auto", "hancom", "jar"), default="auto")
    parser.add_argument("input", help="입력 .hwp 경로")
    parser.add_argument("output", nargs="?", help="출력 .hwpx 경로")
    args = parser.parse_args()

    try:
        output = convert(args.input, args.output, engine=args.engine)
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        raise SystemExit(1)
    print(f"OK [{last_engine()}] {output}")
