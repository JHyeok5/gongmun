# -*- coding: utf-8 -*-
"""본문 대조 — hwpx 두 판이 **글자로** 무엇이 다른가.

    python3 "${SKILL_DIR}/scripts/cli.py" textdiff "가.hwpx" "나.hwpx"

## 왜 있나

2026-08-18 — 폴더 산출물과 `4-편집.py` 재빌드본이 8 KB 어긋난 것을 두고
「한글이 재저장하며 부푼 것」인지 「사람이 고친 것」인지 가릴 방법이 없었다.
크기·sha 는 다르다는 것만 말하고 **무엇이** 다른지는 말하지 않는다.
실제로 이 대조로 갈랐다 — 제목 3줄→1줄 통합, 근거 각주 정리, 절 순서 이동.
사람의 편집이었고, 그걸 모른 채 재빌드해 덮을 뻔했다 (`placed.newer_than_log`).

## 어떻게 읽나

문단은 **표 안으로 내려가지 않고** 제 글자만 뽑는다. 표는 `표행:` 으로 셀을 이어 붙인다.
서식·스타일은 보지 않는다 — 한글 재저장은 스타일 XML 을 크게 불리지만 글자는 그대로다.
그래서 **글자가 같은데 크기만 다르면 재저장, 글자가 다르면 사람의 편집**이다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import difflib
import os
import re
import sys
import zipfile

H = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
SEC = re.compile(r"Contents/section\d+\.xml$")


SPECIAL = {"fwSpace": "\u3000", "nbSpace": " ", "tab": "\t", "lineBreak": "\n"}


def _t(el):
    """`hp:t` 전문 — `ch.text` 만 읽으면 **첫 자식 앞에서 잘린다** (③ §0-1 · R10).

    ★ 2026-08-21 — 공문 일시가 `2026.<fwSpace/>8.<fwSpace/>20.<fwSpace/>(수) …` 이라
      `ch.text` 는 `2026.` 에서 멈추고, **요일을 (수)→(목)으로 고쳤는데 대조가
      「다른 곳 없다」고 답했다.** 문서번호·날짜·요일이 전부 고정폭 빈칸 뒤에 있으니
      하필 가장 자주 틀리는 자리를 통째로 못 보고 있었다.
    """
    o = [el.text or ""]
    for c in el:
        o.append(SPECIAL.get(c.tag.split("}")[-1], ""))
        o.append(c.tail or "")
    return "".join(o)


def _own(p, et):
    """이 문단이 직접 가진 글자 — 하위 표 안의 글자는 빼고."""
    buf = []
    for r in p.findall(H + "run"):
        for ch in r:
            if ch.tag == H + "t":
                buf.append(_t(ch))
            elif ch.tag == H + "tbl":
                buf.append("〔표〕")
    return re.sub(r"[　\s]+", " ", "".join(buf)).strip()


def blocks(path):
    """문단·표행을 순서대로 뽑는다."""
    from lxml import etree
    z = zipfile.ZipFile(path)
    out = []
    for n in sorted(x for x in z.namelist() if SEC.match(x)):
        root = etree.fromstring(z.read(n))
        for p in root.findall(H + "p"):
            t = _own(p, etree)
            if t:
                out.append(t)
            for tbl in p.iter(H + "tbl"):
                for tr in tbl.findall(H + "tr"):
                    cells = []
                    for tc in tr.findall(H + "tc"):
                        sl = tc.find(H + "subList")
                        ps = sl.findall(H + "p") if sl is not None else []
                        cells.append(" ".join(x for x in (_own(q, etree) for q in ps) if x))
                    row = " | ".join(cells).strip(" |")
                    if row:
                        out.append("표행: " + row)
    return out


def run(a, b, out=print, la=None, lb=None):
    for f in (a, b):
        if not os.path.isfile(f):
            out("파일이 없다: %s" % f)
            return 1
    try:
        x, y = blocks(a), blocks(b)
    except ImportError:
        out("lxml 이 없다 — `doctor --fix` 로 설치한다")
        return 1
    la = la or os.path.basename(a)
    lb = lb or os.path.basename(b)
    out("%s — %d블록 · %s B" % (la, len(x), format(os.path.getsize(a), ",")))
    out("%s — %d블록 · %s B" % (lb, len(y), format(os.path.getsize(b), ",")))
    out("-" * 70)
    n = 0
    for line in difflib.unified_diff(x, y, lineterm="", n=0):
        if line.startswith(("---", "+++")):
            continue
        if line.startswith("@@"):
            out(line)
            continue
        n += 1
        out("  %s %s" % ("－" if line[0] == "-" else "＋", line[1:].strip()[:200]))
    if n:
        out("")
        out("다른 블록 %d개 — **글자가 다르다. 사람의 편집으로 본다** (④ §2.1)" % n)
    else:
        out("본문 글자는 같다 — 크기 차이는 서식·재저장 때문이다. 덮어써도 내용은 안 잃는다")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1], sys.argv[2]))
