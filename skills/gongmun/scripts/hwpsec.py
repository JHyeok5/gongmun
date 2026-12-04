# -*- coding: utf-8 -*-
"""한글 보안 모듈 — 자동화로 한글을 열 때마다 뜨는 「접근 허용」 창을 없앤다 (2.34.1 · 2.34.2).

    cli.py hwpsec                     지금 상태 · 찾은 모듈 · --apply 가 할 일 (아무것도 안 바꾼다)
    cli.py hwpsec "<DLL 또는 zip>"     그 파일로
    cli.py hwpsec … --bits 32|64      한글 비트를 못 읽을 때 사람이 정한다
    cli.py hwpsec … --apply           모듈을 이 PC 의 고정 자리로 복사하고 등록한다

★ 왜 — 렌더(⑥)·`.hwp` 변환은 한글을 자동으로 띄워 파일을 연다. 한글은 그때마다 「한글을 이용하여 위 파일에
  접근하려는 시도…」 창으로 묻는다. 「모두 허용」은 **그 한글 프로세스 안에서만** 통해서, 렌더마다 새로 뜨는
  자동화 한글은 다시 묻는다. 한컴이 개발 가이드에서 주는 보안 모듈(`FilePathCheckerModuleExample.dll`)을
  `HKCU\\Software\\HNC\\HwpAutomation\\Modules` 에 등록해 두면, 스킬의 스크립트(`hwp/scripts/hwpcom.ps1` ·
  `hwp_convert_hancom.ps1`)가 `RegisterModule("FilePathCheckDLL", <값 이름>)` 으로 붙여 창이 뜨지 않는다.
★ 모듈 DLL 은 **스킬에 싣지 않는다** — 한컴 배포물이라 재배포 조건이 분명하지 않다. 사용자가 한 번 받아
  다운로드 폴더나 작업 세트(`_배포/`)에 두면(zip 그대로도) 여기서 찾아 고정 자리로 복사하고 등록한다.
  관리자 권한은 필요 없다(HKCU).
★ 값 이름은 `FilePathCheckerModule…` 로 둔다 — 스크립트는 이 이름으로 시작하는 한컴 공식 모듈만 쓴다.
  같은 키의 다른 프로그램 모듈(전자결재 편집기의 것 등)은 건드리지 않는다.
★ 비트가 맞아야 한다 (2.34.2 실측) — 32비트 한글(`Program Files (x86)` · 한글 2020 x86)은 64비트
  DLL 을 못 싣는다. 등록은 되는데 창은 그대로 뜨고, 아무 오류도 없다. 그래서
    · 한글 쪽 — 자동화 객체의 등록을 **두 보기(32·64)** 다 본다. 32비트 한글은 `LocalServer32` 를 WOW6432Node
      쪽에만 둬서 64비트 파이썬의 기본 보기로는 안 보인다. 못 찾으면 `Program Files (x86)\\Hnc` · `Program Files\\Hnc`
      의 `Hwp.exe` 를 찾는다. 비트는 그 exe 의 머리(PE)로 읽는다.
    · 모듈 쪽 — 파일 이름·폴더가 아니라 **DLL 머리(PE)** 로 읽는다.
    · 둘이 다르면 등록하지 않는다(exit 2). 한글 비트를 못 읽었는데 zip 에 두 판이 다 있으면 고르지 않고 `--bits` 를 청한다.
"""
import _enc  # noqa: F401  — 한글 인코딩 고정 (진입점마다 맨 먼저)
import hashlib
import io
import os
import re
import shutil
import struct
import zipfile

KEY = r"Software\HNC\HwpAutomation\Modules"
PREFIX = "FilePathCheckerModule"
DLL_NAME = "FilePathCheckerModuleExample.dll"
VALUE_NAME = "FilePathCheckerModuleExample"
AUTO = "auto"


# ── 등록부 — 윈도에서는 winreg(HKCU), 시험에서는 사전으로 갈아 끼운다 ──────────────
class WinReg(object):
    def read(self):
        import winreg
        got = {}
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_READ) as k:
                i = 0
                while True:
                    try:
                        n, v, _t = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    got[n] = v
                    i += 1
        except OSError:
            pass
        return got

    def write(self, name, value):
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


class FakeReg(object):
    def __init__(self, values=None):
        self.values = dict(values or {})

    def read(self):
        return dict(self.values)

    def write(self, name, value):
        self.values[name] = value


# ── 비트 — 파일 머리(PE)로 읽는다 ───────────────────────────────────────────
def pe_bits(data):
    """exe·dll 머리(PE)의 기계 종류 → 32 · 64. 못 읽으면 None."""
    try:
        if data[:2] != b"MZ":
            return None
        off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[off:off + 4] != b"PE\0\0":
            return None
        machine = struct.unpack_from("<H", data, off + 4)[0]
    except (struct.error, TypeError):
        return None
    return {0x014C: 32, 0x8664: 64}.get(machine)


def file_bits(path):
    """파일의 PE 비트 — 머리만 읽는다(e_lfanew 가 멀면 거기까지)."""
    try:
        with io.open(path, "rb") as f:
            head = f.read(4096)
            if head[:2] == b"MZ" and len(head) >= 0x40:
                off = struct.unpack_from("<I", head, 0x3C)[0]
                if off + 6 > len(head) and off < 1 << 20:
                    f.seek(0)
                    head = f.read(off + 6)
    except OSError:
        return None
    return pe_bits(head)


_B64 = ("x64", "64bit", "64비트", "/64/", "win64", "amd64")
_B32 = ("x86", "32bit", "32비트", "/32/", "win32")


def _bits_by_name(name):
    low = name.replace("\\", "/").lower()
    if any(t in low for t in _B64):
        return 64
    if any(t in low for t in _B32):
        return 32
    return None


def _reg_default(path):
    """HKCR 의 기본값 — 64·32 두 보기를 다 본다(32비트 한글은 WOW6432Node 쪽에만 있다)."""
    import winreg
    for flag in (0, getattr(winreg, "KEY_WOW64_32KEY", 0), getattr(winreg, "KEY_WOW64_64KEY", 0)):
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, path, 0, winreg.KEY_READ | flag) as k:
                v, _t = winreg.QueryValueEx(k, "")
                if v:
                    return str(v)
        except OSError:
            continue
    return None


def _exe_of(cmd):
    """`"C:\\…\\Hwp.exe" /Automation` → 경로"""
    m = re.match(r'\s*"([^"]+)"', cmd or "") or re.match(r"\s*(.+?\.exe)\b", cmd or "", re.I)
    return os.path.expandvars(m.group(1)) if m else None


def _hnc_exes(bases=None, depth=4):
    """설치 폴더에서 Hwp.exe — 등록부로 못 찾을 때"""
    if bases is None:
        bases = [os.environ.get(v) for v in ("ProgramFiles(x86)", "ProgramW6432", "ProgramFiles")]
    got, seen = [], set()
    for b in bases:
        r = os.path.join(b, "Hnc") if b else None
        if not r or not os.path.isdir(r):
            continue
        base = r.rstrip(os.sep).count(os.sep)
        for dp, dns, fs in os.walk(r):
            if dp.count(os.sep) - base >= depth:
                dns[:] = []
            for f in fs:
                if f.lower() == "hwp.exe":
                    p = os.path.join(dp, f)
                    k = os.path.normcase(os.path.realpath(p))
                    if k not in seen:
                        seen.add(k)
                        got.append(p)
    return got


def hancom_exe():
    """자동화 객체가 띄우는 Hwp.exe — (경로, 어디서 읽었나). 모르면 (None, 이유)."""
    if os.name != "nt":
        return None, "윈도가 아니다"
    try:
        clsid = _reg_default(r"HWPFrame.HwpObject\CLSID")
        cmd = _reg_default(r"CLSID\%s\LocalServer32" % clsid) if clsid else None
        exe = _exe_of(cmd)
        if exe:
            return exe, "등록부"
    except Exception:                                        # noqa: BLE001
        pass
    exes = _hnc_exes()
    if len(exes) == 1:
        return exes[0], "설치 폴더"
    if len(exes) > 1:
        bits = set(file_bits(e) or (32 if "(x86)" in e.lower() else 64) for e in exes)
        if len(bits) == 1:
            return exes[0], "설치 폴더 (%d벌)" % len(exes)
        return None, "한글이 32·64비트로 여럿 깔려 있다 — %s" % " · ".join(exes)
    return None, "자동화 객체의 등록도 `Program Files…\\Hnc\\…\\Hwp.exe` 도 못 찾았다"


def hancom_bits(exe=None):
    """깔린 한글의 비트 — (32 · 64 · None, 설명)"""
    why = ""
    if exe is None:
        exe, why = hancom_exe()
    if not exe:
        return None, why
    b = file_bits(exe)
    if b:
        return b, "%s (%s · 머리)" % (exe, why or "준 경로")
    return (32 if "(x86)" in exe.lower() else 64), "%s (%s · 자리로 짐작)" % (exe, why or "준 경로")


# ── 상태 ───────────────────────────────────────────────────────────────────
def applies():
    """이 자리에 한글 자동화가 있나 — (예/아니오, 이유)"""
    if os.name != "nt":
        return False, "윈도가 아니다(코워크·클라우드 가상머신 등) — 한글이 없다"
    try:
        import hwp_convert
        if not hwp_convert._hwpobject_registered():
            return False, "이 PC 에 한글 자동화(HwpObject)가 등록돼 있지 않다"
    except Exception:                                        # noqa: BLE001
        pass
    return True, ""


def entries(reg):
    """[(값 이름, DLL 경로, 파일 있나)] — 한컴 공식 모듈 이름만"""
    return [(n, v, os.path.isfile(str(v))) for n, v in sorted(reg.read().items()) if str(n).startswith(PREFIX)]


def status(reg=None, bits=AUTO):
    """{"applies","why","ok","entries","hancom","bad"} — ok = 파일이 있고 비트가 어긋나지 않은 공식 모듈이 하나라도 등록돼 있다.
    bad = [(값 이름, 경로, 모듈 비트)] — 한글과 비트가 다른 것(등록은 됐는데 창이 그대로 뜬다)."""
    a, why = applies() if reg is None else (True, "")
    if not a:
        return {"applies": False, "why": why, "ok": None, "entries": [], "hancom": (None, ""), "bad": []}
    es = entries(reg or WinReg())
    hb = hancom_bits() if bits == AUTO else (bits, "준 값" if bits else "")
    bad, good = [], False
    for n, v, isf in es:
        if not isf:
            continue
        mb = file_bits(v)
        if hb[0] and mb and mb != hb[0]:
            bad.append((n, v, mb))
        else:
            good = True
    return {"applies": True, "why": "", "ok": good, "entries": es, "hancom": hb, "bad": bad}


def home_dir():
    """복사해 둘 고정 자리 — 다운로드 폴더 정리에 휩쓸리지 않게 사용자 영역에."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".gongmun")
    return os.path.join(base, "gongmun", "hwp-보안모듈")


# ── 찾기 ───────────────────────────────────────────────────────────────────
def _zip_dlls(zp):
    try:
        with zipfile.ZipFile(zp) as z:
            return [n for n in z.namelist() if os.path.basename(n).lower().startswith(PREFIX.lower())
                    and n.lower().endswith(".dll")]
    except (OSError, zipfile.BadZipFile):
        return []


_SKIP = ("node_modules", "$RECYCLE.BIN", "__pycache__", "_to_delete")


def default_roots(work_root=None, set_dir=None):
    """[(자리, 깊이)] — 다운로드·바탕화면·문서(4단계) · 작업 세트(3단계 — `_배포/한글 보안모듈/` 등) · 작업 루트(2단계)"""
    home = os.path.expanduser("~")
    rs = [(os.path.join(home, d), 4) for d in ("Downloads", "다운로드", "Desktop", "바탕 화면", "Documents", "문서")]
    if set_dir:
        rs.append((set_dir, 3))
    if work_root and work_root != set_dir:
        rs.append((work_root, 2))
    return rs


def find(roots=None, depth=4):
    """모듈 후보 — DLL 이나 그것이 든 zip. roots 는 [자리] 또는 [(자리, 깊이)]."""
    roots = roots if roots is not None else default_roots()
    got, seen = [], set()
    for r in roots:
        r, dep = r if isinstance(r, tuple) else (r, depth)
        if not r or not os.path.isdir(r):
            continue
        base = r.rstrip(os.sep).count(os.sep)
        for dp, dns, fs in os.walk(r):
            if dp.count(os.sep) - base >= dep:
                dns[:] = []
            dns[:] = [d for d in dns if not d.startswith(".") and d not in _SKIP]
            for f in fs:
                p = os.path.join(dp, f)
                low = f.lower()
                if not ((low.startswith(PREFIX.lower()) and low.endswith(".dll"))
                        or (low.endswith(".zip") and _zip_dlls(p))):
                    continue
                key = os.path.normcase(os.path.realpath(p))
                if key not in seen:
                    seen.add(key)
                    got.append(p)
    return sorted(got, key=lambda p: -os.path.getmtime(p))


def modules_in(src):
    """[(이름, 데이터, 비트, 어떻게)] — DLL 이면 그 하나, zip 이면 안의 모듈마다. 어떻게 = 「머리」 · 「이름」 · None."""
    if src.lower().endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            items = [(n, z.read(n)) for n in _zip_dlls(src)]
    else:
        items = [(os.path.basename(src), io.open(src, "rb").read())]
    got = []
    for n, d in items:
        b = pe_bits(d)
        how = "머리" if b else None
        if not b:
            b = _bits_by_name(n)
            how = "이름" if b else None
        got.append((n, d, b, how))
    return got


def choose(mods, want):
    """한글 비트(want)에 맞는 모듈 → (모듈, 알림, 막는 까닭). 막는 까닭이 있으면 등록하지 않는다."""
    if not mods:
        return None, "", "모듈이 없다"
    if want:
        same = sorted([m for m in mods if m[2] == want], key=lambda m: m[3] != "머리")
        if same:
            return same[0], "", ""
        unk = [m for m in mods if not m[2]]
        if unk:
            return unk[0], "⚠ 모듈의 비트를 못 읽었다 — 한글(%d비트)과 다르면 창이 그대로 뜬다" % want, ""
        have = sorted(set(m[2] for m in mods))
        return None, "", ("이 모듈은 %s비트인데 한글은 %d비트다 — 등록해도 「접근 허용」 창이 그대로 뜬다. "
                          "한컴 zip 의 %d비트 판(보통 %s 폴더)을 쓴다"
                          % ("·".join(str(h) for h in have), want, want, "`x86`·`32`" if want == 32 else "`x64`·`64`"))
    kinds = set(m[2] for m in mods)
    if len(mods) == 1 or len(kinds) == 1:
        return mods[0], "⚠ 한글 비트를 못 읽었다 — 모듈은 %s. 한글과 다르면 창이 그대로 뜬다" % (
            "%d비트" % mods[0][2] if mods[0][2] else "비트 모름"), ""
    return None, "", ("zip 에 32·64비트 판이 다 있는데 한글 비트를 못 읽었다 — 고르지 않는다. "
                      "한글이 `Program Files (x86)` 에 깔렸으면 32비트다: 같은 명령에 `--bits 32` 또는 `--bits 64`")


def install(data, reg=None, dest_dir=None):
    """모듈 바이트를 고정 자리로 복사하고 등록한다 → (복사한 경로, 값 이름, 한 일 목록)."""
    reg = reg or WinReg()
    dest_dir = dest_dir or home_dir()
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, DLL_NAME)
    done = []
    if os.path.isfile(dest) and hashlib.sha256(io.open(dest, "rb").read()).hexdigest() != hashlib.sha256(data).hexdigest():
        if os.path.exists(dest + ".전"):
            os.remove(dest + ".전")
        shutil.move(dest, dest + ".전")
        done.append("전에 둔 모듈은 %s 로 남겼다" % (DLL_NAME + ".전"))
    if not os.path.isfile(dest):
        io.open(dest, "wb").write(data)
        done.append("복사 → %s" % dest)
    else:
        done.append("이미 같은 파일이 있다 — %s" % dest)
    reg.write(VALUE_NAME, dest)
    done.append("등록 → HKCU\\%s · %s = %s" % (KEY, VALUE_NAME, dest))
    return dest, VALUE_NAME, done


HOW_TO_GET = (
    "모듈 파일이 아직 없다 — 한 번만 받는다:\n"
    "  ① 한컴디벨로퍼(developer.hancom.com) → 개발 가이드 · 한글 오토메이션의 「보안 모듈」 zip 을 받는다\n"
    "     (안에 `FilePathCheckerModuleExample.dll` 이 있다 · 메뉴 이름은 조금 다를 수 있다)\n"
    "  ② zip 을 풀지 말고 그대로 다운로드 폴더(또는 작업 세트의 `_배포/`)에 둔다\n"
    "  ③ `cli.py hwpsec` 를 다시 돌린다 — 찾아서 복사·등록까지 한다\n"
    "  이미 받은 파일이 다른 곳에 있으면 그 경로를 준다: `cli.py hwpsec \"<DLL 또는 zip>\"`")


def _parse(args):
    apply = "--apply" in args
    bits, pos, err = AUTO, [], ""
    it = iter(args)
    for a in it:
        if a == "--apply":
            continue
        if a == "--bits":
            v = next(it, "")
            if v not in ("32", "64"):
                err = "`--bits` 는 32 또는 64"
            else:
                bits = int(v)
        elif a.startswith("--"):
            err = "모르는 선택 %s" % a
        else:
            pos.append(a)
    return apply, bits, pos, err


def run(args, out=print, reg=None, roots=None, dest_dir=None, bits=AUTO):
    apply, bits_arg, pos, err = _parse(list(args))
    if err:
        out(err)
        return 2
    if bits_arg != AUTO:
        bits = bits_arg
    if reg is None:
        a, why = applies()
        if not a:
            out("한글 보안 모듈 — 해당 없음: %s" % why)
            return 0
    reg_ = reg or WinReg()
    hb = hancom_bits() if bits == AUTO else (bits, "`--bits`" if bits_arg != AUTO else "준 값")
    st = status(reg_, bits=hb[0])
    bad = set(x[0] for x in st["bad"])
    for n, v, isf in st["entries"]:
        if not isf:
            out("  ❌ 등록됨  %s = %s  (파일이 없다)" % (n, v))
        elif n in bad:
            out("  ❌ 등록됨  %s = %s  (%d비트 모듈 · 한글은 %d비트 — 창이 그대로 뜬다)"
                % (n, v, [x[2] for x in st["bad"] if x[0] == n][0], hb[0]))
        else:
            out("  ✅ 등록됨  %s = %s" % (n, v))
    out("한글  %s" % ("%d비트 — %s" % hb if hb[0] else "비트 모름 — %s" % hb[1]))
    if st["ok"] and not pos:
        out("한글 보안 모듈 ✅ — 스킬의 렌더·변환은 「접근 허용」 창 없이 연다")
        return 0
    src = pos[0] if pos else None
    if src and not os.path.isfile(src):
        out("그런 파일이 없다: %s" % src)
        return 2
    if src and src.lower().endswith(".zip") and not _zip_dlls(src):
        out("❌ 그 zip 에 `%s…dll` 이 없다 — 한컴의 보안 모듈 zip 인지 본다" % PREFIX)
        return 2
    if not src:
        cands = find(roots)
        if not cands:
            out("⚠ 한글 보안 모듈이 등록돼 있지 않다 — 렌더·변환 때마다 「접근 허용」 창이 뜬다")
            out(HOW_TO_GET)
            return 1
        src = cands[0]
        if len(cands) > 1:
            out("찾은 후보 %d개 — 가장 최근 것을 쓴다 (다른 것을 쓰려면 경로를 준다)" % len(cands))
            for c in cands[:5]:
                out("  · %s" % c)
    mods = modules_in(src)
    m, note, stop = choose(mods, hb[0])
    out("모듈  %s" % src)
    if len(mods) > 1 or src.lower().endswith(".zip"):
        for n, _d, b, how in mods:
            out("  %s %s — %s" % ("→" if m and n == m[0] else " ", n,
                                  "%d비트 (%s로 읽음)" % (b, how) if b else "비트 모름"))
    elif m:
        out("판    %s" % ("%d비트 (%s로 읽음)" % (m[2], m[3]) if m[2] else "비트 모름"))
    if stop:
        out("❌ " + stop)
        return 2
    if note:
        out(note)
    out("자리  %s (다운로드 폴더를 지워도 남는다)" % os.path.join(dest_dir or home_dir(), DLL_NAME))
    out("등록  HKCU\\%s · %s (관리자 권한 필요 없음 · 다른 프로그램의 모듈은 건드리지 않는다)" % (KEY, VALUE_NAME))
    if not apply:
        out("\n미리보기다 — 등록하려면 같은 명령에 `--apply`")
        return 0
    _dest, _name, done = install(m[1], reg=reg_, dest_dir=dest_dir)
    if src.lower().endswith(".zip"):
        done.insert(0, "zip 에서 꺼냄 — %s" % m[0])
    for d in done:
        out("  " + d)
    out("✔ 등록했다 — 열려 있는 한글을 모두 닫으면 다음 렌더부터 창이 뜨지 않는다")
    return 0
