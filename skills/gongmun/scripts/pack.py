# -*- coding: utf-8 -*-
"""HWPX 열고 닫기 — unpack · repack · 엔트리 대조.

`gongmun-ref-pack` §1·§1-2 와 ④ §2.0 을 한 구현으로 합쳤다.

★ **repack 은 원본 zip 에서 `section0.xml` 만 갈아끼운다** (ref-pack §1).
  디렉토리로 풀었다가 통째로 다시 묶으면 엔트리 구성·압축방식·부수 파일이 조용히 달라진다 —
  실제로 그 방식에서 `META-INF/container.xml` 이 475→404바이트로 줄어 파일이 열리지 않았다.

  ④ §2.0 에 있던 인라인 `hwpio.py` 의 `pack()` 이 바로 그 금지된 방식이었고,
  게다가 `CONTAINER_REFS_PREVIEW` 라는 **정의되지 않은 이름**을 참조하고 있었다.
  이 파일이 그 둘을 대신한다.

    import sys; sys.path.insert(0, "_gongmun")
    import pack, hwpx as E
    pack.unpack("원본.hwpx", "work")
    E.load("work"); ...; E.save()
    pack.repack("원본.hwpx", "결과.hwpx", "work")
    print(pack.diff_entries("원본.hwpx", "결과.hwpx"))   # ③ 검사 ㉔ — 비어야 정상
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import os
import re
import zipfile

SECTION = "Contents/section0.xml"
HEADER = "Contents/header.xml"
PRVTEXT = "Preview/PrvText.txt"
PRVIMAGE = "Preview/PrvImage.png"


def unpack(src, dst):
    """zip 을 디렉토리로 푼다. unpack 결과는 읽기 전용이라 쓰기 권한을 준다 (④ §2).

    ★ 2026-08-29 — 푸는 김에 **원본 파일명을 `hwpx.DOCNAME` 에 알려 준다.**
      자동 교정의 날짜 고정폭은 공문에만 걸어야 하는데(붙임은 일반 공백이 관행),
      `hwpx` 는 파일 경로를 모른다. 스크립트가 손으로 알려 주게 하면 잊는다 —
      그래서 반드시 지나가는 자리인 여기서 채운다(검사 ㉜ 과 같은 파일명 기준).
    """
    try:
        import hwpx as _E
        _E.DOCNAME = os.path.abspath(src)     # 경로째로 — 폴더명도 판정에 쓴다
    except Exception:
        pass
    with zipfile.ZipFile(src) as z:
        z.extractall(dst)
    for r, ds, fs in os.walk(dst):
        for f in fs:
            p = os.path.join(r, f)
            os.chmod(p, os.stat(p).st_mode | 0o200)
    return dst


def refs_preview(src):
    """`META-INF/container.xml` 이 Preview 를 참조하는가 (ref-pack §1-2).

    참조가 있으면 **`PrvText.txt` 를 지우면 안 된다** — 진입점이 깨져 한글이 못 연다.
    """
    with zipfile.ZipFile(src) as z:
        try:
            return "Preview" in z.read("META-INF/container.xml").decode("utf-8", "replace")
        except KeyError:
            return False


def prvtext(section_bytes, limit=2000):
    """새 본문에서 미리보기 텍스트를 만든다 (ref-pack §1-2).

    ★ **`hp:t` 를 문서 순서대로** 훑고 문단이 바뀔 때 줄을 나눈다.
      문단(`hp:p`) 단위로 모으면 순서가 어긋난다 — 최상위 문단이 표를 품고 있으면
      그 문단의 직속 텍스트가 표보다 먼저 나와, 본문(`hp:t` 순서)과 앞머리가 달라진다.
      그러면 검사 ⑮가 「미리보기 불일치」로 잡는다 (공문 「1. 관련」+머리표에서 실측).
    """
    from lxml import etree
    try:
        import hwpx as E
    except ImportError:
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import hwpx as E
    r = etree.fromstring(section_bytes)
    out, cur, last = [], [], None
    for t in r.iter(E.Q("t")):
        run = t.getparent()
        p = run.getparent() if run is not None else None
        if p is not last:
            if cur:
                out.append("".join(cur).strip())
            cur, last = [], p
        cur.append(E.txt(t))
    if cur:
        out.append("".join(cur).strip())
    return "\n".join(x for x in out if x)[:limit].encode("utf-8")


def _guard_ref(ref, out):
    """`ref` 는 **성한 복제원**이어야 한다 — 직전 산출물을 넘기면 결함이 대물림된다.

    2026-08-17 사고 — 이미 `container.xml` 이 475→404 로 깨진 산출물을 ref 로 넘겨
    같은 결함을 계속 재생산했다. Preview 도 사라진 채였다.
    이 함수는 **막지 못하는 것을 알리기라도 한다** — 산문 규칙은 건너뛰어지지만 출력은 남는다.
    """
    import sys
    bad = []
    try:
        with zipfile.ZipFile(ref) as z:
            names = z.namelist()
            if refs_preview(ref) and not any(n.startswith("Preview/") for n in names):
                bad.append("container.xml 은 Preview 를 참조하는데 Preview 엔트리가 없다")
            # ★★ 2026-08-24 정정 — 그 전까지 「container.xml 이 450B 미만이면 짧다」로 봤다.
            #   **길이는 판정 근거가 못 된다.** 실측 —
            #     392B · rootfile 2 = content.hpf + Preview/PrvText.txt   (hwp→hwpx 변환본)
            #     475B · rootfile 3 = 위 + META-INF/container.rdf         (한글 재저장본)
            #   둘의 차이는 「rootfile 참조가 빠진 것」이 아니라 **container.rdf 한 줄**이고,
            #   그것은 한글이 저장할 때 넣는다. 변환본은 392B 가 **정상**인데 매번 경고가 떴다.
            #   반복되는 오탐은 사람이 ⚠ 를 무시하는 습관을 만든다 — 진짜 결함을 놓친다.
            #   이제 길이가 아니라 **참조한 rootfile 이 zip 에 실제로 있는지**를 이름으로 짚는다.
            try:
                cx = z.read("META-INF/container.xml").decode("utf-8", "replace")
                roots = re.findall(r'full-path="([^"]+)"', cx)
                if not roots:
                    bad.append("container.xml 에 rootfile 참조가 하나도 없다 — 진입점이 없다")
                # Preview 는 위에서 따로 본다 — 여기서 또 짚으면 같은 말이 두 번 나온다
                miss = [r for r in roots
                        if not r.startswith("Preview/") and r not in names]
                if miss:
                    bad.append("container.xml 이 참조하는데 zip 에 없다 — %s" % ", ".join(miss))
            except KeyError:
                bad.append("META-INF/container.xml 이 없다")
    except Exception as e:                                    # noqa: BLE001
        bad.append("zip 을 못 읽는다 — %s" % e)
    if os.path.abspath(ref) == os.path.abspath(out):
        bad.append("ref 와 out 이 같은 파일이다 — 산출물을 자기 자신으로 재포장하고 있다")
    # 배턴 — `out` 은 과업 폴더 안 경로다. 여기서라야 `_작업/` 을 찾을 수 있다
    d = os.path.abspath(os.path.dirname(out) or ".")
    for _ in range(6):
        wd = os.path.join(d, "_작업")
        if os.path.isdir(wd):
            miss = [n for f, n in (("1-원고.md", "① 원고"), ("2-판단.md", "② 복제원 판단"),
                                   ("3-진단.txt", "③ 편집 전 진단"))
                    if not os.path.exists(os.path.join(wd, f))]
            if miss:
                bad.append("건너뛴 단계 — %s (%s)" % (" · ".join(miss), wd))
            break
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    if not bad:
        return
    print("\n" + "!" * 68, file=sys.stderr)
    print("!! 저장 전 검문 — 그대로 두면 결함이 대물림된다 (④ · ref-pack §1 · 라우터)",
          file=sys.stderr)
    print("!!   ref = %s" % ref, file=sys.stderr)
    for b in bad:
        print("!!   · %s" % b, file=sys.stderr)
    if any("ref" in b or "container" in b or "Preview" in b or "zip" in b for b in bad):
        print("!! 기결재 복제원을 ref 로 넘겨라. 직전 산출물이 아니다.", file=sys.stderr)
    if any("건너뛴" in b for b in bad):
        print("!! 한 세션에 한 구간 — 앞 단계를 끝내고 배턴을 남긴 뒤 ④ 로 온다 (라우터).",
              file=sys.stderr)
    print("!" * 68 + "\n", file=sys.stderr)


def blank_png(like=None):
    """흰 PNG — `like`(원래 PNG 바이트)와 같은 크기. 못 읽으면 210×297. Pillow 없이 만든다 (3.2).

    빌드 산출물의 `Preview/PrvImage.png` 가 **복제원의 그림 그대로** 남아 탐색기·한글 미리보기에 옛 결재본이
    보였다. 한글 없이는 새 그림을 못 그리므로 흰 그림을 둔다 — 한글이 다음 저장 때 새로 그린다 (1-hwpx §15-4).
    """
    import struct
    import zlib
    w, h = 210, 297
    if like and like[:8] == b"\x89PNG\r\n\x1a\n" and like[12:16] == b"IHDR":
        w, h = struct.unpack(">II", like[16:24])
        w, h = max(1, min(w, 4000)), max(1, min(h, 4000))
    row = b"\x00" + b"\xff" * (w * 3)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * h, 9)) + chunk(b"IEND", b""))


def repack(ref, out, base, header=True, drop_prvimage=False, update_prvtext=True, also=(), blank_prvimage=False):
    """원본 zip의 엔트리·압축방식·타임스탬프를 그대로 두고 본문만 교체한다 (ref-pack §1).

    ref   원본 `.hwpx` — 엔트리 구성의 정본
    base  편집한 unpack 디렉토리 — 여기서 section0.xml (·header.xml) 을 가져온다

    `container.xml`·`content.hpf`·`manifest.xml`·`version.xml`·`settings.xml` 은 손대지 않는다.
    """
    _guard_ref(ref, out)
    sec = open(os.path.join(base, *SECTION.split("/")), "rb").read()
    hdr = open(os.path.join(base, *HEADER.split("/")), "rb").read() if header else None
    # ★ 3.2 — 미리보기 글은 **있으면 늘** 새 본문으로 바꾼다. 전에는 container.xml 이 Preview 를 가리킬 때만 바꿔,
    #   가리키지 않는 복제원에서는 옛 문서의 글이 산출물 안에 그대로 남았다(탐색기 미리보기·검색에 옛 글)
    new_prv = prvtext(sec) if update_prvtext else None

    src = zipfile.ZipFile(ref)
    with zipfile.ZipFile(out, "w") as z:
        for i in src.infolist():
            n = i.filename
            if n == PRVIMAGE and drop_prvimage:
                continue                      # ★ PrvText.txt 는 남긴다 (§1-2)
            if n == PRVIMAGE and blank_prvimage:
                data = blank_png(src.read(n))  # ★ 3.2 — 복제원의 그림이 미리보기에 남지 않게
            elif n == SECTION:
                data = sec
            elif n == HEADER and hdr is not None:
                data = hdr
            elif n == PRVTEXT and new_prv is not None:
                data = new_prv
            elif n in also:
                # ★ 구역이 여럿인 문서용 — base 에서 함께 가져올 엔트리 (2026-08-21)
                data = open(os.path.join(base, *n.split("/")), "rb").read()
            else:
                data = src.read(n)
            zi = zipfile.ZipInfo(n, date_time=i.date_time)
            zi.compress_type = i.compress_type      # ★ mimetype 은 STORED — OPC 규약
            zi.external_attr = i.external_attr
            z.writestr(zi, data)
    src.close()
    return out


def entries(p):
    """(이름, 압축방식, 크기) 목록."""
    with zipfile.ZipFile(p) as z:
        return [(i.filename, i.compress_type, i.file_size) for i in z.infolist()]


def diff_entries(a, b, ignore=(SECTION, HEADER, PRVTEXT)):
    """원본과 결과의 zip 엔트리를 대조한다 (③ 검사 ㉔). 비어 있으면 정상.

    {only_a, only_b, order, compress, size} — 크기는 `ignore` 밖의 엔트리만 본다.
    """
    ea, eb = entries(a), entries(b)
    na = [x[0] for x in ea]; nb = [x[0] for x in eb]
    da = {x[0]: x for x in ea}; db = {x[0]: x for x in eb}
    out = {
        "only_a": [n for n in na if n not in db],
        "only_b": [n for n in nb if n not in da],
        "order": [] if [n for n in na if n in db] == [n for n in nb if n in da] else [na[:3], nb[:3]],
        "compress": [n for n in na if n in db and da[n][1] != db[n][1]],
        "size": [n for n in na if n in db and n not in ignore and da[n][2] != db[n][2]],
    }
    return {k: v for k, v in out.items() if v}


def text(p, limit=None):
    """압축을 풀지 않고 본문 텍스트만 뽑는다 (④ §2.0).

    ★ `hp:t` 안 `fwSpace`·`tab`·`lineBreak` 를 문자로 되살린다 — 안 그러면 날짜가 붙어버린다.
    """
    x = zipfile.ZipFile(p).read(SECTION).decode("utf-8", "replace")
    out = []
    for s in re.findall(r'<hp:t[^>]*>(.*?)</hp:t>', x, re.S):
        s = re.sub(r'<hp:fwSpace\s*/>', '　', s)
        s = re.sub(r'<hp:nbSpace\s*/>', ' ', s)
        s = re.sub(r'<hp:tab[^>]*/>', '\t', s)
        s = re.sub(r'<hp:lineBreak\s*/>', '\n', s)
        out.append(re.sub(r'<[^>]+>', '', s))
    t = "\n".join(out)
    return t[:limit] if limit else t


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print(__doc__.strip()); sys.exit(2)
    cmd = sys.argv[1]
    if cmd == "unpack":
        print(unpack(sys.argv[2], sys.argv[3]))
    elif cmd == "repack":
        print(repack(sys.argv[2], sys.argv[3], sys.argv[4]))
    elif cmd == "diff":
        d = diff_entries(sys.argv[2], sys.argv[3])
        print(d if d else "엔트리 일치 ✅")
        sys.exit(1 if d else 0)
    elif cmd == "text":
        print(text(sys.argv[2]))
    else:
        print("모르는 명령: %s — unpack|repack|diff|text" % cmd); sys.exit(2)
