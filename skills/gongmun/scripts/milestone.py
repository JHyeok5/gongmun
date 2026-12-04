# -*- coding: utf-8 -*-
"""마일스톤 대장 ↔ 과업 폴더 대조 (⓪ §3-1 전환 절차의 다섯째 칸).

작업 폴더 최상위의 `_마일스톤_*.xlsx` 「마일스톤」 시트는 **행 하나가 과업 폴더 하나**다.
라벨을 바꾸면(문서명 정렬·결재 전환) 대장이 바로 낡는다 — 그것을 코드가 판정한다.

    python3 "_gongmun/cli.py" milestone            # 점검만
    python3 "_gongmun/cli.py" milestone --apply    # 과업명·결재 상태·갱신일을 고친다

★ 고치는 칸은 셋뿐이다 — `과업` · `결재 상태` · `갱신일`.
  진행 단계·시한·다음 행동·비고는 **사람의 판단**이라 건드리지 않는다.

★ 저장은 백업을 뜨고, zip 엔트리가 줄면 되돌린다.
  대장에 `xl/drawings/` 가 든 경우가 있어 openpyxl 왕복에서 사라질 수 있다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import io
import os
import re
import shutil
import zipfile

LAB = re.compile(r'^(\d+(?:-\d+)?)\.\s*(.+?)\[(.+?)\s+(기결재|미결재)\]$')
NUM = re.compile(r'^(\d+(?:-\d+)?)\.\s*(.*)$')
SKIP_STATE = ("수신", "제작", "예정")     # 결재 건이 아닌 행


def books(root):
    return sorted(os.path.join(root, f) for f in os.listdir(root)
                  if f.startswith("_마일스톤_") and f.endswith(".xlsx")
                  and "백업" not in f and not f.startswith("~$"))


def live(root):
    """{사업 폴더: {순번: (문서명, 결재상태, 상대경로)}}"""
    out = {}
    for r, ds, fs in os.walk(root):
        if any(k in r for k in ("_보관", "레퍼런스", "_작업", "_삭제", "_to_delete")):
            continue
        m = LAB.match(os.path.basename(r))
        if m:
            no, name, biz, st = m.groups()
        else:                                  # 3.0 — 이 폴더의 라벨 형식(`_설정.md` §3)으로도 읽는다
            try:
                import filing as _f
                _i = _f.parse_label(os.path.basename(r))
            except Exception:                  # noqa: BLE001
                _i = None
            if not _i or _i.get("kind") != "결재건" or not _i.get("seq"):
                continue
            no, name, biz, st = _i["seq"], _i["title"], _i["project"], _i["state"]
        top = os.path.relpath(r, root).split(os.sep)[0]
        out.setdefault(top, {}).setdefault(no, []).append((name, st, os.path.relpath(r, root)))
    return out


def scan(root):
    """(책, 시트, 행번호, 판정, 지금, 되어야 할 것) 목록"""
    import openpyxl
    L = live(root)
    rows = []
    for p in books(root):
        wb = openpyxl.load_workbook(p)
        if "마일스톤" not in wb.sheetnames:
            continue
        ws = wb["마일스톤"]
        head = {str(c.value).strip(): i for i, c in enumerate(ws[1], 1) if c.value}
        need = ("사업 폴더", "과업", "결재 상태")
        if not all(k in head for k in need):
            rows.append((p, None, 0, "머리글없음", ",".join(head), ",".join(need)))
            continue
        seen = {}
        for ri in range(2, ws.max_row + 1):
            biz = (ws.cell(ri, head["사업 폴더"]).value or "").strip()
            task = (ws.cell(ri, head["과업"]).value or "").strip()
            st = (ws.cell(ri, head["결재 상태"]).value or "").strip()
            if not biz and not task:
                continue
            if task.startswith("└") or st in SKIP_STATE:
                continue
            m = NUM.match(task)
            if not m:
                continue
            no, name = m.group(1), m.group(2).strip()
            seen.setdefault(biz, set()).add(no)
            cand = L.get(biz, {}).get(no) or []
            if not cand:
                rows.append((p, ri, no, "폴더없음", "%s / %s. %s" % (biz, no, name), "—"))
                continue
            if len(cand) > 1:
                # ★ 순번이 겹친다 — 폴더 쪽 결함이다 (⓪ §3 순번은 재사용하지 않는다)
                exact = [c for c in cand if c[0] == name]
                if not exact:
                    rows.append((p, ri, no, "순번중복", "%s / %s. %s" % (biz, no, name),
                                 " | ".join("%s. %s [%s]" % (no, c[0], c[1]) for c in cand)))
                    continue
                cand = exact
            fname, fst, rel = cand[0]
            if name != fname:
                rows.append((p, ri, no, "문서명", "%s. %s" % (no, name), "%s. %s" % (no, fname)))
            if st != fst:
                rows.append((p, ri, no, "결재상태", "%s (%s)" % (st, no), fst))
            # 결재가 났는데 진행 단계가 아직 「결재 대기」·「상신 예정」이면 사람이 봐야 한다
            if "진행 단계" in head and fst == "기결재":
                stage = (ws.cell(ri, head["진행 단계"]).value or "").strip()
                if stage in ("결재 대기", "상신 예정", "진행"):
                    rows.append((p, ri, no, "단계낡음",
                                 "%s. %s — 진행 단계 「%s」" % (no, fname, stage),
                                 "기결재이니 「완료」 인지 사람이 판단"))
        for biz, d in L.items():
            if biz not in seen:
                continue
            for no, lst in sorted(d.items()):
                if no in seen[biz]:
                    continue
                for fname, fst, rel in lst:
                    rows.append((p, None, no, "행없음", "—", "%s / %s. %s [%s]" % (biz, no, fname, fst)))
    return rows


def apply(root, rows, out=print):
    import openpyxl
    today = datetime.date.today().isoformat()
    bak = os.path.join(root, "공문서 작업 세트", "_보관", "마일스톤 백업")
    os.makedirs(bak, exist_ok=True)
    done = 0
    for p in sorted({r[0] for r in rows if r[1]}):
        fix = [r for r in rows if r[0] == p and r[1] and r[3] in ("문서명", "결재상태")]
        if not fix:
            continue
        before = set(zipfile.ZipFile(p).namelist())
        stamp = datetime.datetime.now().strftime("%y%m%d-%H%M")
        b = os.path.join(bak, "%s_%s" % (stamp, os.path.basename(p)))
        shutil.copy2(p, b)
        wb = openpyxl.load_workbook(p)
        ws = wb["마일스톤"]
        head = {str(c.value).strip(): i for i, c in enumerate(ws[1], 1) if c.value}
        for _, ri, no, kind, now, should in fix:
            if kind == "문서명":
                ws.cell(ri, head["과업"]).value = should
            else:
                ws.cell(ri, head["결재 상태"]).value = should
            if "갱신일" in head:
                ws.cell(ri, head["갱신일"]).value = today
            done += 1
        wb.save(p)
        after = set(zipfile.ZipFile(p).namelist())
        lost = before - after
        if lost:
            # openpyxl 왕복이 엔트리를 잃었다 — 되돌리고 정밀 편집으로 다시 (drawing 보존)
            shutil.copy2(b, p)
            edits = []
            for _, ri, no, kind, now, should in fix:
                edits.append((ri, head["과업" if kind == "문서명" else "결재 상태"], should))
                if "갱신일" in head:
                    edits.append((ri, head["갱신일"], today))
            try:
                surgical(p, edits)
                if set(zipfile.ZipFile(p).namelist()) != before:
                    raise RuntimeError("엔트리 불일치")
                out("  ✅ %s — %d칸 고침 · 정밀 편집(엔트리 보존) · 백업 %s"
                    % (os.path.basename(p), len(fix), os.path.basename(b)))
                continue
            except Exception as e:
                shutil.copy2(b, p)
                out("  ❌ %s — 자동 수정 실패(%s). 엑셀에서 손으로 고친다" % (os.path.basename(p), e))
                done -= len(fix)
                continue
        out("  ✅ %s — %d칸 고침 (백업 %s)" % (os.path.basename(p), len(fix), os.path.basename(b)))
    return done


# ── 정밀 편집 — 시트 XML 의 셀만 갈아끼운다 ─────────────────
#    openpyxl 왕복은 `xl/drawings/`·`docProps/custom.xml` 을 잃는다(실측).
#    그래서 zip 을 열어 **해당 셀 요소만** inlineStr 로 바꾸고 나머지는 바이트째 옮긴다.
NS_X = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"



def _swap(tmp, path):
    """임시 파일을 제자리에 앉힌다.

    ★ 지우기가 막힌 마운트(클라우드↔기기 다리)에서는 `os.replace` 가
      **덮어쓸 대상을 지우지 못해** PermissionError 로 죽는다. 그때는 **원본 파일에 바로 쓴다** —
      내용은 이미 메모리에 다 있고, 대장은 실행 전에 백업을 뜬다.
    """
    try:
        os.replace(tmp, path)
        return "replace"
    except (PermissionError, OSError):
        with open(tmp, "rb") as r, open(path, "wb") as w:
            w.write(r.read())
        try:
            os.remove(tmp)
        except OSError:
            pass
        return "inplace"

def _col(i):
    s = ""
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _sheet_path(z, name):
    from lxml import etree
    wb = etree.fromstring(z.read("xl/workbook.xml"))
    rels = etree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid = None
    for sh in wb.iter("{%s}sheet" % NS_X):
        if sh.get("name") == name:
            rid = sh.get("{%s}id" % NS_R); break
    if rid is None:
        return None
    for rl in rels:
        if rl.get("Id") == rid:
            t = rl.get("Target")
            if t.startswith("/"):          # 패키지 루트 기준 절대 경로 (/xl/worksheets/sheet1.xml)
                return t.lstrip("/")
            return t if t.startswith("xl/") else "xl/" + t
    return None


def surgical(path, edits, sheet="마일스톤"):
    """edits: [(행, 열, 값)] — 1-기반. 셀만 inlineStr 로 교체하고 나머지 엔트리는 그대로."""
    from lxml import etree
    with zipfile.ZipFile(path) as z:
        sp = _sheet_path(z, sheet)
        if sp is None:
            raise KeyError("시트 %s 없음" % sheet)
        data = {i.filename: z.read(i.filename) for i in z.infolist()}
        infos = z.infolist()
    root = etree.fromstring(data[sp])
    sd = root.find("{%s}sheetData" % NS_X)
    rowmap = {int(r.get("r")): r for r in sd.iter("{%s}row" % NS_X)}
    for ri, ci, val in edits:
        row = rowmap.get(ri)
        if row is None:
            continue
        ref = "%s%d" % (_col(ci), ri)
        cell = next((c for c in row if c.get("r") == ref), None)
        if cell is None:
            cell = etree.SubElement(row, "{%s}c" % NS_X); cell.set("r", ref)
        style = cell.get("s")
        for ch in list(cell):
            cell.remove(ch)
        cell.attrib.clear(); cell.set("r", ref)
        if style:
            cell.set("s", style)
        cell.set("t", "inlineStr")
        is_ = etree.SubElement(cell, "{%s}is" % NS_X)
        t = etree.SubElement(is_, "{%s}t" % NS_X)
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t.text = "" if val is None else str(val)
    data[sp] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as o:
        for i in infos:
            o.writestr(i, data[i.filename])
    _swap(tmp, path)


def append_row(path, values, sheet="마일스톤"):
    """대장 맨 끝에 행 하나를 붙인다 — `surgical` 과 같은 정밀 편집이라 drawing 이 살아남는다.

    ★ `surgical` 은 **있는 행만** 고친다(`if row is None: continue`) — 과업 폴더를 새로 만들면
      대장에 행이 없어서 「행없음」으로만 남고 아무도 못 고쳤다 (2026-08-21).
    ★ 중간에 끼우지 않고 **끝에 붙인다** — 중간 삽입은 뒤 행 전부와 `dimension`·`autoFilter`
      를 다시 매겨야 해서 잃을 것이 더 많다. 묶어 보고 싶으면 엑셀에서 끌어 올리면 된다.

    values: {열이름: 값} — 머리행(1행)의 이름으로 찾는다.
    """
    from lxml import etree
    with zipfile.ZipFile(path) as z:
        sp = _sheet_path(z, sheet)
        if sp is None:
            raise KeyError("시트 %s 없음" % sheet)
        data = {i.filename: z.read(i.filename) for i in z.infolist()}
        infos = z.infolist()
        ss = []
        if "xl/sharedStrings.xml" in data:
            sr = etree.fromstring(data["xl/sharedStrings.xml"])
            ss = ["".join(t.text or "" for t in si.iter("{%s}t" % NS_X)) for si in sr]
    root = etree.fromstring(data[sp])
    sd = root.find("{%s}sheetData" % NS_X)
    rows = list(sd.iter("{%s}row" % NS_X))
    if not rows:
        raise ValueError("빈 시트")

    def _txt(c):
        v = c.find("{%s}v" % NS_X); is_ = c.find("{%s}is" % NS_X)
        if is_ is not None:
            return "".join(t.text or "" for t in is_.iter("{%s}t" % NS_X))
        if v is not None:
            return ss[int(v.text)] if c.get("t") == "s" else (v.text or "")
        return ""

    head = {}                                  # 열이름 → 열 문자
    for c in rows[0]:
        nm = _txt(c).strip()
        if nm:
            head[nm] = c.get("r")[:len(c.get("r")) - len(rows[0].get("r"))]
    miss = [k for k in values if k not in head]
    if miss:
        raise KeyError("머리행에 없는 열: %s (있는 것: %s)" % (miss, sorted(head)))

    last = rows[-1]
    style = {c.get("r")[:len(c.get("r")) - len(last.get("r"))]: c.get("s") for c in last}
    n = max(int(r.get("r")) for r in rows) + 1
    new = etree.SubElement(sd, "{%s}row" % NS_X); new.set("r", str(n))
    if last.get("ht"):
        new.set("ht", last.get("ht")); new.set("customHeight", last.get("customHeight") or "1")
    for name, col in sorted(head.items(), key=lambda kv: (len(kv[1]), kv[1])):
        val = values.get(name)
        cell = etree.SubElement(new, "{%s}c" % NS_X); cell.set("r", "%s%d" % (col, n))
        if style.get(col):
            cell.set("s", style[col])
        if val in (None, ""):
            continue
        cell.set("t", "inlineStr")
        t = etree.SubElement(etree.SubElement(cell, "{%s}is" % NS_X), "{%s}t" % NS_X)
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t.text = str(val)

    for tag, attr in (("dimension", "ref"), ("autoFilter", "ref")):
        el = root.find("{%s}%s" % (NS_X, tag))
        if el is None or not el.get(attr):
            continue
        a, _, b = el.get(attr).partition(":")
        if b:
            import re as _re
            el.set(attr, "%s:%s" % (a, _re.sub(r"\d+$", str(n), b)))

    data[sp] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as o:
        for i in infos:
            o.writestr(i, data[i.filename])
    _swap(tmp, path)
    return n


# ── 대장 ↔ 결재 목록 ↔ 폴더 연계 (2026-08-22) ────────────────────────
#   세 대장이 한 폴더에 있으면서 서로를 안 봤다. 사람이 손으로 옮겨 적다 낡는다.
#   ⑴ 폴더에는 있는데 대장에 행이 없으면 → 기본값으로 만들어 넣는다
#   ⑵ 기결재인데 비고에 결재번호가 없으면 → 결재 목록에서 읽어 채운다 (정본은 ⓪ §6-4)

def _norm(t):
    """제목 비교용 — 앞 순번·낫표·공백을 지운다."""
    t = re.sub(r"^\s*\d+(?:-\d+)?\.\s*", "", t or "")
    return re.sub(r"[「」『』\s\u3000]+", "", t)


def stamps(root):
    """`[(정규화 제목, 문서번호, 시행일)]` — 결재가 끝난 것만."""
    import registry as R
    out = []
    for _no, r in sorted(R.load(root).items()):
        m = re.match(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", str(r.get("결재완료일자") or ""))
        if not m:
            continue
        d = "%s. %d. %d." % (m.group(1), int(m.group(2)), int(m.group(3)))
        out.append((_norm(r.get("제목")), str(r.get("문서번호") or "").strip(), d))
    return out


def stamp_for(sm, task_name):
    """대장의 문서명으로 결재 건을 찾는다.

    ★ 곧이곧대로 같기를 바라면 안 된다 — 폴더 문서명은 사업명을 떼고(`6. 평가위원회 개최
      계획(안)`), 결재 제목은 붙인다(`「○○사업」 중간 평가위원회 개최 계획(안)`).
      **꼬리 일치**로 보고, 후보가 둘 이상이면 **고르지 않는다** — 틀린 번호를 적느니 비워 둔다.
    """
    key = _norm(task_name)
    if len(key) < 6:
        return None
    hit = [(t, n, d) for t, n, d in sm if t == key or t.endswith(key) or key in t]
    if len(hit) != 1:
        return None
    return hit[0][1], hit[0][2]


def enrich(root, out=print, do=False):
    """행 자동 추가 + 결재번호·시행일 채움. `do=False` 면 미리보기."""
    import datetime
    import openpyxl
    today = datetime.date.today().isoformat()
    L = live(root)
    try:
        SM = stamps(root)
    except Exception as e:                    # noqa: BLE001 — 결재 목록이 없어도 ⑴ 은 돌아야 한다
        SM = []
        out("  ⚠ 결재 목록을 못 읽었다 (%s) — 결재번호 채움은 건너뛴다" % type(e).__name__)
    added = filled = 0
    for p in books(root):
        wb = openpyxl.load_workbook(p)
        if "마일스톤" not in wb.sheetnames:
            continue
        ws = wb["마일스톤"]
        head = {str(c.value).strip(): i for i, c in enumerate(ws[1], 1) if c.value}
        if not all(k in head for k in ("사업 폴더", "과업", "결재 상태")):
            continue
        seen, edits = {}, []
        maxid = 0
        for ri in range(2, ws.max_row + 1):
            biz = (ws.cell(ri, head["사업 폴더"]).value or "")
            task = (ws.cell(ri, head["과업"]).value or "")
            st = (ws.cell(ri, head["결재 상태"]).value or "")
            biz, task, st = str(biz).strip(), str(task).strip(), str(st).strip()
            if "ID" in head:
                try: maxid = max(maxid, int(str(ws.cell(ri, head["ID"]).value or 0).strip() or 0))
                except ValueError: pass
            if not biz and not task:
                continue
            m = NUM.match(task)
            if m:
                seen.setdefault(biz, set()).add(m.group(1))
            # ⑵ 결재번호·시행일
            if st == "기결재" and m and "비고" in head:
                note = str(ws.cell(ri, head["비고"]).value or "").strip()
                got = stamp_for(SM, m.group(2))
                if got and got[0] and got[0] not in note:
                    edits.append((ri, head["비고"],
                                  ("%s(%s) · %s" % (got[0], got[1], note)).rstrip(" ·")))
                    if "갱신일" in head:
                        edits.append((ri, head["갱신일"], today))
                    filled += 1
                    out("  · 결재번호 %s ← %s. %s" % (got[0], m.group(1), m.group(2)[:34]))
        # ⑴ 행없음
        news = []
        for biz, d in sorted(L.items()):
            if biz not in seen:
                continue                      # 사업 자체가 대장에 없으면 사람이 정한다
            for no, lst in sorted(d.items()):
                if no in seen[biz]:
                    continue
                for fname, fst, _rel in lst:
                    maxid += 1
                    news.append({
                        "ID": str(maxid), "사업 폴더": biz,
                        "과업": "%s. %s" % (no, fname), "결재 상태": fst,
                        "진행 단계": "완료" if fst == "기결재" else "착수 전",
                        "갱신일": today, "비고": "폴더에서 자동 추가 (%s)" % today})
                    out("  + 행 추가 %s / %s. %s [%s]" % (biz, no, fname, fst))
                    added += 1
        if not do:
            continue
        if edits:
            surgical(p, edits)
        for v in news:
            append_row(p, v)
    out("")
    out("행 추가 %d건 · 결재번호 채움 %d건%s" % (added, filled, "" if do else "  (미리보기)"))
    return added + filled
