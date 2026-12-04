# -*- coding: utf-8 -*-
"""Windows 바로가기(.lnk) 읽기·쓰기 — 표준 라이브러리만 (2.32 · 도면 9 §8-6).

    from lnk import read, write
    read(path)  -> {"abs": "H:\\…\\대상", "rel": "..\\..\\대상", "via": "LinkInfo"|"IDList", "dir": bool}
    write(path, abs_target, rel_target=None, is_dir=False)

★ 형식은 MS-SHLLINK(Shell Link Binary File Format). 코워크(리눅스)에서도 돌아야 하므로 COM·pywin32 를 쓰지 않는다.
★ 읽기 — 대상 경로는 LinkInfo 의 LocalBasePath(유니코드가 있으면 그것, 없으면 ANSI 를 cp949 로) + CommonPathSuffix,
  네트워크 경로면 NetName + 접미. LinkInfo 가 없으면 IDList(드라이브 항목 + 파일 항목의 긴 이름)에서 짓는다.
  상대 경로는 StringData 의 RELATIVE_PATH. 깨졌으면 `LnkError`.
★ 쓰기 — LinkInfo(유니코드 경로 포함) + RELATIVE_PATH + WORKING_DIR. IDList 는 쓰지 않는다 — 탐색기는 LinkInfo 로
  대상을 찾는다. **다른 PC 에서 열리는지 시험한 뒤 확정한다**(도면 9 §8-8 · Q4).
"""
import struct

CLSID = bytes.fromhex("0114020000000000C000000000000046")
HAS_IDLIST, HAS_LINKINFO, HAS_NAME, HAS_RELPATH = 0x1, 0x2, 0x4, 0x8
HAS_WORKDIR, HAS_ARGS, HAS_ICON, IS_UNICODE = 0x10, 0x20, 0x40, 0x80
ATTR_DIR, ATTR_ARCHIVE = 0x10, 0x20
ANSI = "cp949"                     # 한국어 Windows 의 시스템 코드 페이지 — 유니코드 칸이 없는 옛 바로가기용


class LnkError(ValueError):
    pass


def _cstr(b, off, enc):
    end = b.index(b"\x00", off)
    return b[off:end].decode(enc, "replace")


def _wstr(b, off):
    i = off
    while i + 1 < len(b) and b[i:i + 2] != b"\x00\x00":
        i += 2
    return b[off:i].decode("utf-16-le", "replace")


def _join(base, suffix):
    if not suffix:
        return base
    return base.rstrip("\\") + "\\" + suffix.lstrip("\\")


def _linkinfo(b, off):
    size, hsize, flags, vol_off, lbp_off, net_off, suf_off = struct.unpack_from("<7I", b, off)
    lbp_u = suf_u = None
    if hsize >= 0x24:
        lbp_u, suf_u = struct.unpack_from("<2I", b, off + 28)
    base = suffix = ""
    if flags & 0x1:                                   # VolumeIDAndLocalBasePath
        base = _wstr(b, off + lbp_u) if lbp_u else _cstr(b, off + lbp_off, ANSI)
    if flags & 0x2 and net_off:                       # CommonNetworkRelativeLinkAndPathSuffix
        n = off + net_off
        _sz, _fl, name_off = struct.unpack_from("<3I", b, n)
        if name_off > 0x14:
            name_u = struct.unpack_from("<I", b, n + 20)[0]
            base = _wstr(b, n + name_u)
        else:
            base = _cstr(b, n + name_off, ANSI)
    if suf_u:
        suffix = _wstr(b, off + suf_u)
    elif suf_off:
        suffix = _cstr(b, off + suf_off, ANSI)
    return _join(base, suffix), off + size


def _idlist_path(b, off, end):
    """IDList → 경로(최선) — 드라이브 항목(0x2F)과 파일·폴더 항목(0x3x)의 긴 이름(확장 블록 BEEF0004)."""
    parts, i = [], off
    while i + 2 <= end:
        n = struct.unpack_from("<H", b, i)[0]
        if n == 0:
            break
        item = b[i:i + n]
        t = item[2] if len(item) > 2 else 0
        if t == 0x2F:                                 # 드라이브 「H:\」
            parts = [item[3:].split(b"\x00", 1)[0].decode("ascii", "replace").rstrip("\\")]
        elif t & 0x70 == 0x30:                        # 파일·폴더
            name = None
            sig = item.find(b"\x04\x00\xef\xbe")
            if sig >= 4:
                blk = item[sig - 4:]
                # 확장 블록 안의 UTF-16 문자열 가운데 첫 번째가 긴 이름이다(버전마다 앞 칸 수가 달라 훑는다)
                j = 18
                while j + 2 < len(blk):
                    s = _wstr(blk, j)
                    if s and all(ord(c) >= 0x20 for c in s) and len(s.encode("utf-16-le")) + j < len(blk):
                        name = s
                        break
                    j += 2
            if not name:
                name = item[14:].split(b"\x00", 1)[0].decode(ANSI, "replace")
            parts.append(name)
        i += n
    return "\\".join(parts) if parts else ""


def read(path):
    with open(path, "rb") as f:
        b = f.read()
    if len(b) < 0x4C or struct.unpack_from("<I", b, 0)[0] != 0x4C or b[4:20] != CLSID:
        raise LnkError("바로가기 머리가 아니다")
    flags, attrs = struct.unpack_from("<2I", b, 20)
    off = 0x4C
    try:
        idl = None
        if flags & HAS_IDLIST:
            n = struct.unpack_from("<H", b, off)[0]
            idl = (off + 2, off + 2 + n)
            off += 2 + n
        abs_, via = "", None
        if flags & HAS_LINKINFO:
            abs_, off = _linkinfo(b, off)
            via = "LinkInfo"
        if not abs_ and idl:
            abs_ = _idlist_path(b, idl[0], idl[1])
            via = "IDList" if abs_ else None
        strings = {}
        for bit, key in ((HAS_NAME, "name"), (HAS_RELPATH, "rel"), (HAS_WORKDIR, "workdir"),
                         (HAS_ARGS, "args"), (HAS_ICON, "icon")):
            if flags & bit:
                cnt = struct.unpack_from("<H", b, off)[0]
                off += 2
                if flags & IS_UNICODE:
                    strings[key] = b[off:off + 2 * cnt].decode("utf-16-le", "replace")
                    off += 2 * cnt
                else:
                    strings[key] = b[off:off + cnt].decode(ANSI, "replace")
                    off += cnt
    except (struct.error, ValueError, IndexError) as e:
        raise LnkError("바로가기를 끝까지 못 읽었다 — %s" % e)
    if not abs_ and not strings.get("rel"):
        raise LnkError("대상 경로가 없다(LinkInfo·IDList·상대 경로 모두 비었다)")
    return {"abs": abs_, "rel": strings.get("rel", ""), "via": via or "상대 경로", "dir": bool(attrs & ATTR_DIR),
            "workdir": strings.get("workdir", "")}


def _counted(s):
    return struct.pack("<H", len(s)) + s.encode("utf-16-le")


def write(path, abs_target, rel_target=None, is_dir=False):
    """바로가기를 쓴다 — abs_target 은 Windows 꼴(`H:\\…`). rel_target 은 바로가기 자리 기준(`..\\…`)."""
    abs_target = abs_target.replace("/", "\\")
    ansi = abs_target.encode(ANSI, "replace") + b"\x00"
    uni = abs_target.encode("utf-16-le") + b"\x00\x00"
    vol = struct.pack("<4I", 0x11, 3, 0, 0x10) + b"\x00"     # VolumeID — 고정 디스크 · 일련번호 0 · 이름 없음
    hsize = 0x24
    vol_off = hsize
    lbp_off = vol_off + len(vol)
    suf_off = lbp_off + len(ansi)
    lbp_u = suf_off + 1
    suf_u = lbp_u + len(uni)
    size = suf_u + 2
    info = struct.pack("<9I", size, hsize, 0x1, vol_off, lbp_off, 0, suf_off, lbp_u, suf_u) + vol + ansi + b"\x00" + uni + b"\x00\x00"
    flags = HAS_LINKINFO | HAS_WORKDIR | IS_UNICODE | (HAS_RELPATH if rel_target else 0)
    head = struct.pack("<I", 0x4C) + CLSID + struct.pack("<2I", flags, ATTR_DIR if is_dir else ATTR_ARCHIVE) + \
        b"\x00" * 24 + struct.pack("<IiI", 0, 0, 1) + b"\x00" * 12   # HotKey·예약 — 머리 76바이트
    strings = b""
    if rel_target:
        strings += _counted(rel_target.replace("/", "\\"))
    workdir = abs_target if is_dir else abs_target.rsplit("\\", 1)[0]
    strings += _counted(workdir)
    with open(path, "wb") as f:
        f.write(head + info + strings + b"\x00\x00\x00\x00")   # 끝 블록(TerminalBlock)
