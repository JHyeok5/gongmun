# -*- coding: utf-8 -*-
"""hwpxdiff — 두 HWPX 가 XML 에서 어떻게 다른지 본다.

    python hwpxdiff.py <전>.hwpx <후>.hwpx [--lineseg] [-n 2]

한글에게 조작 하나를 시키고 전·후를 비교하면 「그 기능이 XML 에서 무엇인가」가 나온다.
백과사전 1권의 항목은 전부 이 출력에서 왔다.

  · 파트(zip 안 파일)의 추가·삭제·크기 변화를 먼저 찍는다
  · XML 파트는 들여쓰기로 펴서 줄 단위로 비교한다 — 원본은 한 줄로 저장돼 있다
  · 잡음은 걷는다: hp:linesegarray(한글의 줄 배치 캐시) · 저장 시각 · 커서 위치
    줄 배치까지 보려면 --lineseg
읽기만 한다. 파일을 고치지 않는다.
"""
import difflib
import sys
import zipfile

from lxml import etree

NOISE_TAGS = {"linesegarray"}                         # --lineseg 가 아니면 걷는다
NOISE_META = {"CreatedDate", "ModifiedDate", "date"}  # content.hpf 의 저장 시각


def pretty(data, keep_lineseg):
    root = etree.fromstring(data, etree.XMLParser(remove_blank_text=True))
    for el in list(root.iter()):
        if not isinstance(el.tag, str):
            continue
        local = etree.QName(el).localname
        drop = (local in NOISE_TAGS and not keep_lineseg) \
            or local == "CaretPosition" \
            or (local == "meta" and el.get("name") in NOISE_META)
        if drop and el.getparent() is not None:
            el.getparent().remove(el)
    return etree.tostring(root, pretty_print=True, encoding="unicode").splitlines()


REFS = {"charPrIDRef": "charPr", "paraPrIDRef": "paraPr", "borderFillIDRef": "borderFill", "styleIDRef": "style"}


def flat(el):
    """정의 요소 하나를 {경로@속성: 값} 으로 편다 — 같은 이름 형제는 [n] 으로 가른다."""
    out = {}

    def walk(e, path):
        for k, v in e.attrib.items():
            out["%s@%s" % (path, k)] = v
        if not len(e) and not e.attrib:
            out[path] = "(있음)"
        seen = {}
        for c in e:
            if not isinstance(c.tag, str):
                continue
            n = etree.QName(c).localname
            seen[n] = seen.get(n, 0) + 1
            walk(c, "%s/%s%s" % (path, n, "" if seen[n] == 1 else "[%d]" % seen[n]))
    walk(el, ".")
    out.pop(".@id", None)
    return out


def defs(header):
    """header.xml 의 정의 — {(종류, id): 요소}"""
    root = etree.fromstring(header)
    return {(etree.QName(e).localname, e.get("id")): e for e in root.iter()
            if isinstance(e.tag, str) and etree.QName(e).localname in REFS.values() and e.get("id") is not None}


def semantic(za, zb, secs):
    """본문이 가리키는 정의가 바뀐 자리마다, 옛 정의와 새 정의를 속성 단위로 비교한다.
    구조(요소 개수)가 바뀐 문서에서는 짝을 못 지어 건너뛴다 — 그때는 위의 줄 차이를 본다."""
    da, db = defs(za.read("Contents/header.xml")), defs(zb.read("Contents/header.xml"))
    def body(z, s):
        # 줄 배치 캐시는 조작마다 개수가 달라져 짝짓기를 깨뜨린다 — 걷고 센다
        r = etree.fromstring(z.read(s))
        for e in [e for e in r.iter() if isinstance(e.tag, str) and etree.QName(e).localname in NOISE_TAGS]:
            e.getparent().remove(e)
        return [e for e in r.iter() if isinstance(e.tag, str)]

    pairs = set()
    for s in secs:
        ea, eb = body(za, s), body(zb, s)
        if [x.tag for x in ea] != [x.tag for x in eb]:
            continue
        for x, y in zip(ea, eb):
            for attr, kind in REFS.items():
                if x.get(attr) is not None and x.get(attr) != y.get(attr):
                    pairs.add((kind, x.get(attr), y.get(attr)))
    lines = []
    for kind, old, new in sorted(pairs):
        a, b = da.get((kind, old)), db.get((kind, new))
        if a is None or b is None:
            continue
        fa, fb = flat(a), flat(b)
        ch = ["  %s: %s → %s" % (k, fa.get(k, "(없음)"), fb.get(k, "(없음)"))
              for k in sorted(set(fa) | set(fb)) if fa.get(k) != fb.get(k)]
        lines.append("%s %s → %s" % (kind, old, new))
        lines += ch or ["  (속성 차이 없음 — id 만 바뀜)"]
    return lines


def main(argv):
    n = 2
    if "-n" in argv:                                   # 옵션 값을 먼저 떼어 내고 파일 인자를 센다
        i = argv.index("-n")
        n = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    keep = "--lineseg" in argv
    args = [a for a in argv if not a.startswith("-")]
    if len(args) != 2:
        print(__doc__)
        return 2
    za, zb = zipfile.ZipFile(args[0]), zipfile.ZipFile(args[1])
    na, nb = za.namelist(), zb.namelist()
    for p in sorted(set(na) - set(nb)):
        print("- 파트 삭제  %s" % p)
    for p in sorted(set(nb) - set(na)):
        print("+ 파트 추가  %s (%d B)" % (p, zb.getinfo(p).file_size))
    same = 0
    for p in [x for x in nb if x in na]:
        a, b = za.read(p), zb.read(p)
        if a == b:
            same += 1
            continue
        if not p.endswith((".xml", ".hpf")):
            print("~ 이진 변경  %s  %d → %d B" % (p, len(a), len(b)))
            continue
        la, lb = pretty(a, keep), pretty(b, keep)
        d = list(difflib.unified_diff(la, lb, "전/" + p, "후/" + p, n=n, lineterm=""))
        if d:
            print("\n".join(d))
        else:
            same += 1
    print("# 같은 파트 %d개 (잡음만 다른 것 포함)" % same)
    secs = [p for p in nb if p in na and p.startswith("Contents/section") and p.endswith(".xml")]
    if "Contents/header.xml" in na and "Contents/header.xml" in nb:
        sem = semantic(za, zb, secs)
        if sem:
            print("\n## 의미 차이 — 본문이 가리키는 정의가 이렇게 바뀌었다")
            print("\n".join(sem))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
