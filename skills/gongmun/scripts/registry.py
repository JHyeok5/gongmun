# -*- coding: utf-8 -*-
"""결재 목록 — `기안한문서.xls` 를 **코드가 읽는다**.

전자결재의 「기안한문서」 내보내기다. **제목과 시행일의 정본**이다 (⓪ §6-4).

## 왜 신설했나

세트는 이 파일을 **이름만 알고 한 번도 읽지 않았다.** `approvals` 는 「공문 파일명 끝에
번호 꼬리가 있나」만 봤다. 「결재 목록이 정본이다」를 스킬에 써 놓고 코드는 안 읽는 상태였다 —
산문 규칙은 건너뛰어진다 (_개선 #183).

결재 제목에 맞춰 폴더를 다시 라벨링하는 일이 **세트 밖에서** 일어나면(복사 뒤 원본 삭제가 권한에 막혀)
폴더가 두 벌씩 남는다. 세트에 그 길이 없으면 사람이 밖으로 나간다 — 이 모듈이 그 길의 바닥이다.

## 형식

진짜 BIFF(.xls)라 `openpyxl` 로는 안 읽힌다 — **`xlrd`** 가 필요하다.
없으면 **추측하지 않고 없다고 말한다** (`doctor` 가 유무를 알린다).

    처리현황 · 문서종류 · 시행종류 · 문서번호 · 제목 · 기안일자 · 결재권자 · 결재완료일자 · 수신자
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import os
import re

NAME = "기안한문서.xls"
HEAD = ("처리현황", "문서종류", "시행종류", "문서번호", "제목",
        "기안일자", "결재권자", "결재완료일자", "수신자")
NUM = re.compile(r"(\d{1,5})\s*$")          # 「○○과-1530」 의 꼬리 숫자
# ★ 2.29 — 한두 자리도 받는다. 번호는 해마다 1부터 다시 매겨 1월 문서는 「○○과-40」처럼 짧다 (도면 9 §3-2 #13)


def path(root):
    return os.path.join(root, NAME)


def status(root):
    """(읽을 수 있나, 한 줄 설명). `doctor` 가 쓴다."""
    p = path(root)
    if not os.path.isfile(p):
        return False, "%s 없음 — 전자결재에서 「기안한문서」를 내보내 작업 폴더에 둔다" % NAME
    try:
        import xlrd                                        # noqa: F401
    except ImportError:
        return False, "xlrd 없음 — `.xls` 는 openpyxl 로 못 읽는다. `doctor --fix` 로 설치"
    return True, "%s 읽힘" % NAME


def _xls_rows(root):
    """`.xls` 의 줄을 **순서대로 전부** — 번호가 없는 줄은 뺀다. 못 읽으면 예외."""
    ok, why = status(root)
    if not ok:
        raise RuntimeError(why)
    import xlrd
    sh = xlrd.open_workbook(path(root)).sheet_by_index(0)
    hrow = None
    for r in range(min(20, sh.nrows)):
        vals = [str(sh.cell_value(r, c)).strip() for c in range(sh.ncols)]
        if "문서번호" in vals and "제목" in vals:
            hrow = r
            idx = {v: i for i, v in enumerate(vals)}
            break
    if hrow is None:
        raise RuntimeError("%s 에서 머리행(문서번호·제목)을 못 찾았다 — 내보내기 형식이 바뀌었나" % NAME)
    out = []
    for r in range(hrow + 1, sh.nrows):
        def cell(k):
            i = idx.get(k)
            return str(sh.cell_value(r, i)).strip() if i is not None else ""
        doc = cell("문서번호")
        m = NUM.search(doc)
        if not m:
            continue
        rec = {k: cell(k) for k in HEAD}
        rec["번호"] = int(m.group(1))
        out.append(rec)
    return out


def load(root):
    """`{번호(int): {제목, 문서번호, 처리현황, 문서종류, 시행종류, 기안일자, 결재완료일자, 수신자}}`.

    읽을 수 없으면 **빈 dict 가 아니라 예외**다 — 「목록이 없다」와 「목록이 비었다」를
    같게 다루면 조용히 아무것도 안 하는 검사가 된다 (_개선 #193 교훈).

    ★ 번호가 열쇠라 **해마다 다시 매기는 번호가 겹치면 뒤 줄이 앞 줄을 덮는다.**
      연도가 필요한 곳(기준본 순위 · 도면 9 §5)은 `rows()` 를 쓴다. 이 함수는 바깥 계약이라 그대로 둔다.
    """
    return {rec["번호"]: rec for rec in _xls_rows(root)}


# ── 줄 전부 + 연도 (도면 9 §5 · 2.29) ─────────────────────────────────
#   기준본 순위는 「같은 순위 안에서 (결재 연도, 문서번호) 큰 것부터」다. 문서번호는 해마다
#   1부터 다시 매긴다(2026-11-19 사용자 확인) — 번호만 보면 1월 문서가 12월 문서 뒤로 간다.
MD_NAME = "결재 목록.md"          # `.xls` 를 못 받을 때의 대행 정본 (⓪ §6-4 · `init` 이 틀을 만든다)
_EXCEL_EPOCH = (1899, 12, 30)


def year_of(v):
    """날짜 칸 하나 → 연도(int) 또는 None. 「2026. 11. 19.」「2026-11-19」 · 엑셀 일련값(46345.0) 모두."""
    s = str(v or "").strip()
    m = re.search(r"(20\d\d)", s)
    if m:
        return int(m.group(1))
    try:
        f = float(s)
    except ValueError:
        return None
    if 20000 <= f <= 80000:                 # 엑셀 날짜 일련값 (1954 ~ 2119)
        import datetime
        return (datetime.date(*_EXCEL_EPOCH) + datetime.timedelta(days=int(f))).year
    return None


def day_of(v):
    """날짜 칸 → 「2026. 5. 2.」(관행 꼴). 엑셀 일련값도 받는다. 못 읽으면 받은 글 그대로."""
    import datetime
    s = str(v or "").strip()
    m = re.match(r"^\s*(20\d\d)\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})", s)
    if m:
        return "%s. %d. %d." % (m.group(1), int(m.group(2)), int(m.group(3)))
    try:
        f = float(s)
    except ValueError:
        return s
    if 20000 <= f <= 80000:
        d = datetime.date(*_EXCEL_EPOCH) + datetime.timedelta(days=int(f))
        return "%d. %d. %d." % (d.year, d.month, d.day)
    return s


def _md_rows(root):
    """`결재 목록.md` 의 표 — 머리에 문서번호·제목이 있는 표만 읽는다."""
    import io
    p = os.path.join(root, MD_NAME)
    t = io.open(p, encoding="utf-8").read()
    out, idx = [], None
    for line in t.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            idx = None
            continue
        cells = [c.strip().strip("`").strip() for c in s[1:-1].split("|")]
        if idx is None:
            if "문서번호" in cells and "제목" in cells:
                idx = {v: i for i, v in enumerate(cells)}
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rec = {k: (cells[idx[k]] if k in idx and idx[k] < len(cells) else "") for k in HEAD}
        m = NUM.search(rec["문서번호"])
        if not m:
            continue
        rec["번호"] = int(m.group(1))
        out.append(rec)
    return out


def rows(root):
    """(줄 목록, 출처) — 줄마다 `번호`·`연도`(결재완료일자, 없으면 기안일자)가 붙는다.

    `.xls` 가 읽히면 그것, 아니면 `결재 목록.md`. 둘 다 없거나 못 읽으면 `([], 이유)` —
    **목록이 없는 것은 오류가 아니다**(코워크·xlrd 없음). 부르는 쪽이 「출처 파일명」으로 내려간다.
    """
    src, got = None, []
    try:
        got, src = _xls_rows(root), NAME
    except Exception as e:                      # noqa: BLE001 — 없거나 xlrd 가 없다
        why = str(e)
        if os.path.isfile(os.path.join(root, MD_NAME)):
            try:
                got, src = _md_rows(root), MD_NAME
            except Exception as e2:             # noqa: BLE001
                return [], "%s · %s 못 읽음 (%s)" % (why, MD_NAME, e2)
        else:
            return [], why
    for rec in got:
        rec["연도"] = year_of(rec.get("결재완료일자")) or year_of(rec.get("기안일자"))
    return got, src


def title_of(reg, num):
    r = reg.get(num)
    return r["제목"] if r else None


def doc_title(path):
    """공문 `.hwpx` 안의 「제목」 칸 — 결재 목록과 맞대는 셋째 근거.

    시행문 서식은 「제목」 다음 문단이 제목 값이다 (실측).
    못 읽으면 `None`. 추측하지 않는다.
    """
    import re as _re
    import zipfile
    try:
        from lxml import etree
    except ImportError:
        return None
    H = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
    try:
        z = zipfile.ZipFile(path)
        secs = sorted(x for x in z.namelist() if _re.match(r"Contents/section\d+\.xml$", x))
        for n in secs[:1]:
            root = etree.fromstring(z.read(n))
            seen = []
            for para in root.iter(H + "p"):
                t = "".join(x.text or "" for x in para.iter(H + "t")).strip()
                if t:
                    seen.append(t)
            for i, t in enumerate(seen[:40]):
                if t == "제목" and i + 1 < len(seen):
                    return seen[i + 1].strip()
    except Exception:
        return None
    return None
