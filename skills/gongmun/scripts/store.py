# -*- coding: utf-8 -*-
"""보관처 — 증빙·서식 두 벌 보관 (2.32 · 도면 9 §8). 바로가기 점검(`links`) · `mirror` · `who` · `migrate`.

모양 (보관처는 `_설정.md` §11 에 적힌 작업 루트 층 폴더)
    <보관처>/<사람>/<파일>                          ① 사람·업체(서식은 배포처)별 — 사업·차수 무관
        공통 서류   공통_<원래 이름>
        결재건 서류 <사업 폴더> <순번>_<원래 이름>
        서식       <배포일 YYMMDD>_<서식 이름>
    <보관처>/<공문 트리 경로 그대로>/<사람>/<파일>    ② 병렬 트리 — 결재건 맥락 · 파일은 원래 이름
    <보관처>/<공문 트리 경로>/_공동/<파일>            ② 여러 사람이 함께 든 서류(서명부·종합평가표 · Q2)
    <보관처>/_대장.csv                              보관처마다 하나(Q3)

★ 입구는 하나, 다른 쪽은 코드가 채운다(D12). 두 자리의 해시가 다르면 **덮어쓰지 않고 멈춰서 묻는다.**
★ 모든 복사·이동·덮어쓰기 전에 해시를 대조한다(잠금 11). 지우지 않는다 — 옮긴 것은 `_to_delete/` 로.
★ 기관 이름은 여기 없다 — 보관처 이름·대상·범위·경로 접두는 `_설정.md` §11·§12 가 정본이다.
"""
import _enc  # noqa: F401  한글 인코딩 고정
import csv
import datetime
import hashlib
import io
import os
import re
import shutil

import filing

LEDGER = "_대장.csv"
DECIDE = "_대장_결정.md"
COLS = ("id", "①", "②", "sha256", "결재건", "입구", "넣은 날", "대조한 날")
SHARED = "_공동"                     # ② 여러 사람이 함께 든 서류 (Q2)
COMMON = "공통_"
MAXPATH = 260                        # 탐색기·한글·전자결재 올리기 창의 한계 (도면 9 §8-6)
DELETE_DIR = "_to_delete"


def _sha(p):
    h = hashlib.sha256()
    with open(filing.long_path(p), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def stores(root):
    """[{name, path, kind, 대상, 범위, 주체}] — `_설정.md` §11 에 적혔고 실제로 있는 보관처."""
    out = []
    for name, x in filing.store_names(root).items():
        p = os.path.join(root, name)
        if os.path.isdir(p):
            first = re.split(r"[·,\s]+", x.get("대상") or "")[0] or "대상"
            out.append(dict(x, path=p, 주체=first))
    return sorted(out, key=lambda x: x["name"])


def missing(root):
    """`_설정.md` §11 에 적혔는데 폴더가 없는 보관처 [{name, kind, …}] — 조용히 빠지지 않게 알린다 (2.32.2)."""
    return [dict(x) for name, x in sorted(filing.store_names(root).items()) if not os.path.isdir(os.path.join(root, name))]


def _tasks(root):
    """{작업 루트 기준 상대 경로: (과업 경로, 라벨)} — 결재건만."""
    out = {}
    for path, info in filing.walk_tasks(root, only_approvable=True):
        out[os.path.relpath(path, root).replace(os.sep, "/")] = (path, info)
    return out


def _labelled(root):
    """{상대 경로: (경로, 라벨)} — 순번 있는 라벨 폴더: 결재건 + 받은 건(`N. 문서명[기관 수신]` · ⓪ §3). 서식 ② 는 받은 건 자리에 든다."""
    out = {}
    for path, info in filing.walk_tasks(root):
        if info["kind"] == "결재건" or (info["kind"] in filing.SOURCES and info.get("seq")):
            out[os.path.relpath(path, root).replace(os.sep, "/")] = (path, info)
    return out


def _biz_names(root, labelled=None):
    return {rel.split("/", 1)[0] for rel in (labelled if labelled is not None else _labelled(root))}


BOX_TITLES = ("수신자료", "제작자료", "증빙", "지출증빙", "서식")


def _boxes(root, bizs=None):
    """{작업 루트 기준 상대 경로: (보관함 경로, 라벨)} — 사업 폴더 바로 아래의 순번 없는 보관함(`수신자료[…]` 등 · Q11)."""
    out = {}
    for biz in sorted(bizs if bizs is not None else _biz_names(root)):
        d = os.path.join(root, biz)
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            lb = filing.parse_label(n) or {}
            if os.path.isdir(os.path.join(d, n)) and not lb.get("seq") and (lb.get("title") or "") in BOX_TITLES \
                    and lb.get("kind") != "결재건":
                out["%s/%s" % (biz, n)] = (os.path.join(d, n), lb)
    return out


def _units(root):
    """{상대 경로: (경로, 라벨, 열쇠, 종류)} — ② 병렬 트리의 단위.

    결재건 · 받은 건(열쇠 = 순번 — 순번은 사업 폴더 안에서 둘이 함께 매기는 편철 순서다) · 사업 층 보관함(열쇠 = 보관함 이름 · Q11).
    """
    lab = _labelled(root)
    out = {}
    for rel, (p, info) in lab.items():
        out[rel] = (p, info, _seq_key(info), "결재건" if info["kind"] == "결재건" else "받은 건")
    for rel, (p, info) in _boxes(root, _biz_names(root, lab)).items():
        out[rel] = (p, info, rel.split("/", 1)[1], "보관함")
    return out


_KEY = r"(\d+(?:-\d+)?|[^_/]*\[[^\]]*\])"     # ① 접두의 열쇠 — 순번 또는 보관함 이름


def _unit_by_key(units, biz, key):
    for rel, (p, info, k, kind) in units.items():
        if rel.split("/", 1)[0] == biz and k == key:
            return rel, p, info
    return None, None, None


def _walk_unit(path):
    """단위 폴더 안 — 그 안에 든 다른 결재건(하위 결재 `1-1.`)은 그 결재건 몫이라 들어가지 않는다."""
    for r, ds, fs in os.walk(path):
        ds[:] = [d for d in ds if not d.startswith(".") and d != filing.baton.WORK
                 and (filing.parse_label(d) or {}).get("kind") != "결재건"]
        yield r, ds, fs


def _seq_key(info):
    return str(info.get("seq") or "").strip()


def one_name(biz, seq, name):
    """① 결재건 서류 파일명 — `<사업 폴더> <순번>_<원래 이름>`. 사업 층 보관함이면 순번 자리에 보관함 이름(Q11)."""
    return "%s %s_%s" % (biz, seq, name)


# ── 서식 배포일 — 받은 건 제목 → `0-공간.md` 「받은 날」 줄 → 파일 시각(⚠) ─────────────
_YMD = re.compile(r"(?<!\d)(20\d{2}|\d{2})\s*[.\-년/]\s*(\d{1,2})\s*[.\-월/]\s*(\d{1,2})(?!\d)")
_YYMMDD = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2})(?!\d)")
DAY_LINE = re.compile(r"^.*(받은\s*날|접수일|배포일|시행일)[^\n]*$", re.M)


def _day_of(text):
    """글 안의 첫 날짜 → YYMMDD. 연도가 없는 날짜(`11. 3.`)는 고르지 않는다 — 해가 갈려 틀린다."""
    for rx in (_YMD, _YYMMDD):
        for m in rx.finditer(text or ""):
            y, mo, d = m.group(1), int(m.group(2)), int(m.group(3))
            y = int(y) % 100
            try:
                datetime.date(2000 + y, mo, d)
            except ValueError:
                continue
            return "%02d%02d%02d" % (y, mo, d)
    return None


def form_day(task, info, path):
    """서식 ① 이름의 배포일 → (YYMMDD, 어디서 잡았나). 파일 시각은 내려받은 날일 수 있어 ⚠ 를 붙인다."""
    d = _day_of((info or {}).get("title"))
    if d:
        return d, "받은 건 제목에서"
    m = DAY_LINE.search(filing.baton.read(task, "0-공간.md") or "")
    d = _day_of(m.group(0)) if m else None
    if d:
        return d, "`_작업/0-공간.md` 「%s」 줄에서" % m.group(1)
    day = datetime.date.fromtimestamp(os.path.getmtime(path)).strftime("%y%m%d")
    return day, "⚠ 파일 시각에서 — 내려받은 날일 수 있다. 받은 공문의 날짜로 고친다(`0-공간.md` 에 「받은 날: YYYY-MM-DD」)"


# ── ①·② 읽기 ─────────────────────────────────────────────────────────
def layout(root, st):
    """보관처 하나 → (② 목록, ① 목록).

    ② — [{rel_task, person, name, path}] (person 이 `_공동` 이면 공동 서류)
    ① — [{person, name, path, kind: 공통|결재건|서식|기타, biz, seq, base}]
    """
    S = st["path"]
    units = _units(root)
    biz = {rel.split("/", 1)[0] for rel in units}
    two, one = [], []
    for rel_task in units:
        d = os.path.join(S, *rel_task.split("/"))
        if not os.path.isdir(d):
            continue
        for person in sorted(os.listdir(d)):
            pd = os.path.join(d, person)
            if not os.path.isdir(pd):
                continue
            for f in sorted(os.listdir(pd)):
                fp = os.path.join(pd, f)
                if os.path.isfile(fp) and not f.lower().endswith(".lnk") and not filing.is_junk(f):
                    two.append({"rel_task": rel_task, "person": person, "name": f, "path": fp})
    for person in sorted(os.listdir(S)):
        pd = os.path.join(S, person)
        if not os.path.isdir(pd) or person in biz or person.startswith(("_", ".", "00_")):
            continue
        for f in sorted(os.listdir(pd)):
            fp = os.path.join(pd, f)
            if not os.path.isfile(fp) or f.lower().endswith(".lnk") or f.startswith("_") or filing.is_junk(f):
                continue
            rec = {"person": person, "name": f, "path": fp, "kind": "기타", "biz": None, "seq": None, "base": f}
            if f.startswith(COMMON):
                rec.update(kind="공통", base=f[len(COMMON):])
            elif st["kind"] == "서식" and re.match(r"^\d{6}_", f):
                rec.update(kind="서식", base=f[7:])
            else:
                for b in sorted(biz, key=len, reverse=True):
                    m = re.match(r"^%s %s_(.+)$" % (re.escape(b), _KEY), f)
                    if m:
                        rec.update(kind="결재건" if m.group(1)[0].isdigit() else "보관함", biz=b, seq=m.group(1), base=m.group(2))
                        break
            one.append(rec)
    return two, one


def evidence_people(task):
    """원고 「산출물 매핑」 표의 「증빙」 행에 적힌 사람 — 공통 서류를 ② 로 복사할 사람만 (Q7)."""
    t = filing.baton.read(task, "1-원고.md") or ""
    m = re.search(r"^##\s*산출물\s*매핑[^\n]*$(.*?)(?=^##\s|\Z)", t, re.S | re.M)
    out = []
    for line in (m.group(1) if m else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].startswith("증빙"):
            out += [x for x in re.split(r"[·,\s]+", " ".join(cells[1:])) if x and not x.startswith(("공통", "("))]
    return out


def plan_mirror(root, st):
    """빈 쪽 채우기 계획 — [{op: copy, src, dst, why}] · 충돌 [{a, b, why}] · 못 맞춤 [설명]."""
    S = st["path"]
    two, one = layout(root, st)
    units = _units(root)
    ops, clash, odd = [], [], []
    one_by_name = {(x["person"], x["name"]): x for x in one}
    # ② → ① (결재건 서류 · 서식)
    for x in two:
        if x["person"] == SHARED:
            continue                                   # 공동 서류는 ② 에만 (Q2)
        path, info, key, _kind = units[x["rel_task"]]
        if st["kind"] == "서식":
            hit = [y for y in one if y["person"] == x["person"] and y["kind"] == "서식" and y["base"] == x["name"]]
            if hit:
                if not any(_sha(y["path"]) == _sha(x["path"]) for y in hit):
                    clash.append({"a": x["path"], "b": hit[-1]["path"], "why": "서식 ①·② 지문이 다르다"})
                continue
            day, src_ = form_day(path, info, x["path"])
            ops.append({"src": x["path"], "dst": os.path.join(S, x["person"], "%s_%s" % (day, x["name"])),
                        "why": "② → ① (배포일 %s · %s)" % (day, src_), "task": x["rel_task"], "entry": "②"})
            continue
        biz = x["rel_task"].split("/", 1)[0]
        dst_name = one_name(biz, key, x["name"])
        y = one_by_name.get((x["person"], dst_name))
        if y is None:
            ops.append({"src": x["path"], "dst": os.path.join(S, x["person"], dst_name), "why": "② → ①",
                        "task": x["rel_task"], "entry": "②"})
        elif _sha(y["path"]) != _sha(x["path"]):
            clash.append({"a": x["path"], "b": y["path"], "why": "①·② 지문이 다르다 — 어느 쪽이 맞는지 사용자에게"})
    # ① → ② (결재건 서류인데 ② 가 없을 때 · 공통 서류는 원고 「증빙」 행의 사람만)
    have2 = {(x["rel_task"], x["person"], x["name"]) for x in two}
    for y in one:
        if y["kind"] in ("결재건", "보관함"):
            rel_task, _p, _i = _unit_by_key(units, y["biz"], y["seq"])
            if not rel_task:
                odd.append("① %s — 결재건(%s %s)을 작업 루트에서 못 찾았다" % (os.path.relpath(y["path"], S), y["biz"], y["seq"]))
                continue
            if (rel_task, y["person"], y["base"]) not in have2:
                ops.append({"src": y["path"], "dst": os.path.join(S, *rel_task.split("/"), y["person"], y["base"]),
                            "why": "① → ②", "task": rel_task, "entry": "①"})
        elif y["kind"] == "공통":
            for rel_task, (path, info) in _tasks(root).items():
                if y["person"] in evidence_people(path) and (rel_task, y["person"], y["base"]) not in have2:
                    ops.append({"src": y["path"], "dst": os.path.join(S, *rel_task.split("/"), y["person"], y["base"]),
                                "why": "① 공통 → ② (원고 「증빙」 행)", "task": rel_task, "entry": "①"})
        elif y["kind"] == "기타":
            odd.append("① %s — 이름 꼴이 「공통_」·「<사업 폴더> <순번>_」·「<사업 폴더> <보관함>_」 어느 것도 아니다" % os.path.relpath(y["path"], S))
    return ops, clash, odd


def too_long(p):
    return len(os.path.abspath(p)) > MAXPATH


def _copy_checked(src, dst):
    if os.path.exists(dst):
        raise IOError("이미 있다 — 덮어쓰지 않는다: %s" % dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(filing.long_path(src), filing.long_path(dst))
    if _sha(src) != _sha(dst):
        raise IOError("복사본 지문이 다르다: %s" % dst)


# ── 대장 ──────────────────────────────────────────────────────────────
def read_ledger(st):
    p = os.path.join(st["path"], LEDGER)
    if not os.path.isfile(p):
        return []
    with io.open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_ledger(st, rows):
    p = os.path.join(st["path"], LEDGER)
    with io.open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLS})


def refresh_ledger(root, st, entries=None):
    """①·② 짝을 지금 실물로 다시 적는다 — id 는 처음 지문(앞 16자)으로 유지. entries 는 이번에 넣은 (①, ②, 입구)."""
    S = st["path"]
    old = read_ledger(st)
    by2 = {r["②"]: r for r in old if r.get("②")}
    by1 = {r["①"]: r for r in old if r.get("①")}
    today = datetime.date.today().isoformat()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    two, one = layout(root, st)
    units = _units(root)
    rows, seen1 = [], set()
    entry_of = {}
    for e in entries or []:
        entry_of[e.get("dst")] = e.get("entry")
    for x in two:
        rel2 = os.path.relpath(x["path"], S).replace(os.sep, "/")
        path, info, key, _kind = units[x["rel_task"]]
        if x["person"] == SHARED:
            rel1 = ""
        elif st["kind"] == "서식":
            hit = [y for y in one if y["person"] == x["person"] and y["base"] == x["name"]]
            rel1 = os.path.relpath(hit[-1]["path"], S).replace(os.sep, "/") if hit else ""
        else:
            p1 = os.path.join(S, x["person"], one_name(x["rel_task"].split("/", 1)[0], key, x["name"]))
            rel1 = os.path.relpath(p1, S).replace(os.sep, "/") if os.path.isfile(p1) else ""
        seen1.add(rel1)
        o = by2.get(rel2) or (by1.get(rel1) if rel1 else None) or {}
        sh = _sha(x["path"])
        ent = o.get("입구") or ("①" if entry_of.get(x["path"]) == "①" else "②")
        rows.append({"id": o.get("id") or sh[:16], "①": rel1, "②": rel2, "sha256": sh, "결재건": x["rel_task"],
                     "입구": ent, "넣은 날": o.get("넣은 날") or today, "대조한 날": now})
    for y in one:
        rel1 = os.path.relpath(y["path"], S).replace(os.sep, "/")
        if rel1 in seen1:
            continue
        o = by1.get(rel1) or {}
        sh = _sha(y["path"])
        rows.append({"id": o.get("id") or sh[:16], "①": rel1, "②": "", "sha256": sh, "결재건": "",
                     "입구": "①", "넣은 날": o.get("넣은 날") or today, "대조한 날": now})
    write_ledger(st, rows)
    return rows


def ledger_drift(st, deep=False):
    """대장과 실물의 어긋남 수 — 대장에 있는데 실물이 없는 줄(deep 이면 ② 지문이 다른 줄도). 진도판은 얕게 본다."""
    n = 0
    for r in read_ledger(st):
        for k in ("②", "①"):
            if r.get(k):
                p = os.path.join(st["path"], *r[k].split("/"))
                if not os.path.isfile(p):
                    n += 1
                    break
                if deep and k == "②" and r.get("sha256") and _sha(p) != r["sha256"]:
                    n += 1
                    break
    return n


# ── mirror ────────────────────────────────────────────────────────────
def mirror(root, name=None, apply=False, out=print):
    """① ↔ ② 빈 쪽 채움. 충돌은 덮어쓰지 않고 목록으로 — 0 이면 정상."""
    sts = [x for x in stores(root) if not name or name in x["name"]]
    if not sts:
        out("보관처가 없다 — `_설정.md` §11 에 보관처 표를 적는다 (⓪ §2-4)")
        return 1
    bad = 0
    for st in sts:
        ops, clash, odd = plan_mirror(root, st)
        out("── %s (%s) — 채울 것 %d · 충돌 %d · 못 맞춤 %d" % (st["name"], st["kind"], len(ops), len(clash), len(odd)))
        for o in ops[:30]:
            out("   %s  %s → %s" % (o["why"], os.path.relpath(o["src"], st["path"]), os.path.relpath(o["dst"], st["path"])))
        for c in clash:
            out("   ❌ 충돌 — %s ↔ %s · %s" % (os.path.relpath(c["a"], st["path"]), os.path.relpath(c["b"], st["path"]), c["why"]))
        for x in odd[:20]:
            out("   ⚠ %s" % x)
        longs = [o for o in ops if too_long(o["dst"])]
        for o in longs:
            out("   ❌ 경로가 %d자 — 260자를 넘는다: %s" % (len(os.path.abspath(o["dst"])), o["dst"]))
        bad += len(clash) + len(longs)
        if apply and not longs:
            done = []
            for o in ops:
                _copy_checked(o["src"], o["dst"])
                done.append(o)
            refresh_ledger(root, st, done)
            out("   ✅ %d개를 채웠다 · 대장 %s 갱신" % (len(done), LEDGER))
    if clash_total(root, sts):
        out("")
        out("충돌은 덮어쓰지 않았다 — 어느 쪽이 맞는지 사용자에게 묻고 `mirror --keep ①|② \"<경로 일부>\" \"<사용자 말>\"`")
    if not apply:
        out("")
        out("미리보기다 — 채우려면 `mirror --apply`")
    return 1 if bad else 0


def clash_total(root, sts=None):
    return sum(len(plan_mirror(root, st)[1]) for st in (sts or stores(root)))


def keep(root, side, frag, words, out=print):
    """충돌 하나를 사용자 답대로 맞춘다 — side 쪽을 정본으로, 다른 쪽은 보관 후 덮는다. 사용자 말을 `_대장_결정.md` 에."""
    for st in stores(root):
        for c in plan_mirror(root, st)[1]:
            if frag.replace(" ", "") not in (c["a"] + c["b"]).replace(" ", ""):
                continue
            a2, b1 = c["a"], c["b"]                     # a = ② · b = ①
            src, dst = (b1, a2) if side == "①" else (a2, b1)
            bk = os.path.join(st["path"], "_보관", datetime.date.today().strftime("%y%m%d") + "_mirror_전",
                              os.path.relpath(dst, st["path"]))
            os.makedirs(os.path.dirname(bk), exist_ok=True)
            shutil.copy2(dst, bk)
            shutil.copyfile(src, dst)
            if _sha(src) != _sha(dst):
                raise IOError("맞춘 뒤에도 지문이 다르다: %s" % dst)
            with io.open(os.path.join(st["path"], DECIDE), "a", encoding="utf-8", newline="\n") as f:
                f.write("| %s | %s 쪽으로 맞춤 | %s | 「%s」 | 옛 것 `%s` |\n" % (
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), side,
                    os.path.relpath(dst, st["path"]), words, os.path.relpath(bk, st["path"])))
            refresh_ledger(root, st)
            out("✅ %s 쪽으로 맞췄다 — %s (옛 것은 %s)" % (side, os.path.relpath(dst, st["path"]), os.path.relpath(bk, st["path"])))
            return 0
    out("❌ 그런 충돌을 못 찾았다 — `mirror` 미리보기에서 경로를 본다")
    return 1


# ── 서식 — 사업마다 최신 배포 판 · form ─────────────────────────────────────
def _seq_tuple(key):
    return tuple(int(x) for x in re.findall(r"\d+", key or "")) or (0,)


def form_units(root, st):
    """서식 보관처 ② → [{biz, rel_task, task, info, day, src, files: [{person, name, path}]}] — 단위(받은 건)마다 한 줄."""
    units = _units(root)
    by = {}
    for x in layout(root, st)[0]:
        if x["person"] == SHARED:
            continue
        by.setdefault(x["rel_task"], []).append(x)
    out = []
    for rel_task, xs in by.items():
        path, info, key, _kind = units[rel_task]
        day, src = form_day(path, info, xs[0]["path"])
        out.append({"biz": rel_task.split("/", 1)[0], "rel_task": rel_task, "task": path, "info": info, "key": key,
                    "day": day, "src": src, "files": xs})
    out.sort(key=lambda u: (u["biz"], u["day"], _seq_tuple(u["key"])))
    return out


def form_latest(root, st):
    """{사업 폴더: 최신 단위} — 진도판 「사업마다 최신 배포 판」."""
    last = {}
    for u in form_units(root, st):
        last[u["biz"]] = u                              # 정렬이 (사업, 배포일, 순번) — 마지막이 최신
    return last


def _norm(t):
    return re.sub(r"\s+", "", t or "").lower()


def find_form(root, frag, task=None):
    """빈 양식 찾기 — (고른 것 | None, 다른 후보들, 근거). 같은 사업의 서식 ② 최신 판 → 없으면 ① 같은 배포처 최신 YYMMDD(⚠).

    고른 것 — {path, day, where, person, biz, rel_task}
    """
    want = _norm(frag)
    biz = None
    if task:
        biz = os.path.relpath(task, root).replace(os.sep, "/").split("/", 1)[0]
    two_hits, one_hits = [], []
    for st in stores(root):
        if st["kind"] != "서식":
            continue
        for u in form_units(root, st):
            for f in u["files"]:
                if want in _norm(f["name"]):
                    two_hits.append({"path": f["path"], "day": u["day"], "src": u["src"], "person": f["person"],
                                     "biz": u["biz"], "rel_task": u["rel_task"], "key": u["key"], "store": st["name"],
                                     "where": "②"})
        for y in layout(root, st)[1]:
            if y["kind"] == "서식" and want in _norm(y["base"]):
                one_hits.append({"path": y["path"], "day": y["name"][:6], "src": "① 이름의 배포일", "person": y["person"],
                                 "biz": None, "rel_task": None, "key": "", "store": st["name"], "where": "①"})
    def _late(h):
        return (h["day"], _seq_tuple(h["key"]))
    same = sorted([h for h in two_hits if biz and h["biz"] == biz], key=_late)
    if same:
        pick = same[-1]
        return pick, [h for h in two_hits + one_hits if h is not pick], "같은 사업(%s)의 서식 ② 최신 판" % biz
    people = {h["person"] for h in two_hits}
    pool = [h for h in one_hits if not people or h["person"] in people] or one_hits
    if pool:
        pick = sorted(pool, key=_late)[-1]
        why = ("⚠ 같은 사업의 받은 판이 없다 — ① %s 의 최신 배포일 판. 이번 사업에 이 판이 맞는지 배포처 공문으로 확인한다"
               % pick["person"])
        return pick, [h for h in two_hits + one_hits if h is not pick], why
    if two_hits:
        pick = sorted(two_hits, key=_late)[-1]
        return pick, [h for h in two_hits if h is not pick], "⚠ 다른 사업의 ② 판 — 이번 사업 판인지 확인한다"
    gone = [x["name"] for x in missing(root) if x.get("kind") == "서식"]
    if gone:
        return None, [], "서식 보관처 폴더가 없다 — `%s` (`_설정.md` §11 에는 적혔다). 폴더를 만들고 받은 빈 양식을 넣은 뒤 다시" % " · ".join(gone)
    if not any(st["kind"] == "서식" for st in stores(root)):
        return None, [], "서식 보관처가 없다 — `_설정.md` §11 에 대상이 「배포처」인 보관처를 적는다 (⓪ §2-4)"
    return None, [], "서식 보관처에 「%s」 가 든 이름이 없다" % frag


# ── who ───────────────────────────────────────────────────────────────
def who(root, name, out=print):
    hit = 0
    for st in stores(root):
        two, one = layout(root, st)
        mine1 = [y for y in one if y["person"] == name]
        mine2 = {}
        for x in two:
            if x["person"] == name:
                mine2.setdefault(x["rel_task"], []).append(x["name"])
        if not mine1 and not mine2:
            continue
        hit += 1
        out("── %s" % st["name"])
        out("   ① %d개" % len(mine1))
        for y in mine1:
            out("      %s" % y["name"])
        out("   ② 결재건 %d곳" % len(mine2))
        for t, fs in sorted(mine2.items()):
            out("      %s — %d개" % (t, len(fs)))
    if not hit:
        out("「%s」 — 어느 보관처에도 없다" % name)
    return 0


# ── links 점검 · 결재건 바로가기 ─────────────────────────────────────────
def scan_links(root):
    """작업 루트 전체의 바로가기 → [{path, state, target, abs, drive, in_task, in_attach, long}]."""
    out = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not d.startswith(".") and d != "__pycache__"]
        for f in fs:
            if not f.lower().endswith(".lnk"):
                continue
            p = os.path.join(r, f)
            tgt, info = filing.resolve(p, root)
            abs_ = info.get("abs") or ""
            m = re.match(r"^([A-Za-z]):", abs_)
            drive = (m.group(1).upper() + ":") if m else ("UNC" if abs_.startswith("\\\\") else "")
            parts = (os.path.relpath(tgt, root).split(os.sep) if tgt else [x for x in abs_.split("\\") if x])
            in_task = any((filing.parse_label(x) or {}).get("kind") == "결재건" for x in parts[:-1])
            rel_ = os.path.relpath(p, root)
            out.append({"path": p, "rel": rel_, "state": info["state"], "target": tgt, "abs": abs_, "drive": drive,
                        "via": info.get("via"),
                        "in_task": in_task and not rel_.split(os.sep)[0] == DELETE_DIR,
                        "in_attach": filing.ATTACH in rel_.split(os.sep)[:-1],
                        "trash": rel_.split(os.sep)[0] == DELETE_DIR,
                        "long": len(os.path.abspath(p)) > MAXPATH or len(abs_) > MAXPATH})
    return out


def task_link_dir(task, st):
    return os.path.join(task, "%s[%s]" % ("서식" if st["kind"] == "서식" else "증빙", st["주체"]))


def sync_links(root, only=None, apply=True, out=print):
    """결재건마다 ② 의 같은 결재건 폴더를 가리키는 바로가기 하나(보관처마다) — 만들거나 고친다 (D12 · §8-4)."""
    import lnk as _lnk
    pre = filing.settings(root).get("새 접두")
    if not pre:
        out("❌ `_설정.md` §12 「바로가기를 새로 만들 때 쓰는 접두」가 없다 — 바로가기 절대 경로를 못 짓는다")
        return 1
    made = fixed = same = 0
    bad = []
    for rel_task, (task, info, _key, kind) in sorted(_units(root).items()):
        if only and os.path.abspath(task) != os.path.abspath(only):
            continue
        for st in stores(root):
            two_dir = os.path.join(st["path"], *rel_task.split("/"))
            if not os.path.isdir(two_dir):
                continue
            ld = task if kind == "보관함" else task_link_dir(task, st)     # 보관함은 그 안에 바로가기 하나 (Q11)
            lp = os.path.join(ld, "%s.lnk" % st["name"])
            if os.path.isfile(lp):
                tgt, _i = filing.resolve(lp, root)
                if tgt and os.path.abspath(tgt) == os.path.abspath(two_dir):
                    same += 1
                    continue
            abs_win = filing.to_win(two_dir, root)
            rel_win = filing.win_rel(abs_win, filing.to_win(ld, root))
            if len(abs_win) > MAXPATH or too_long(lp):
                bad.append("260자를 넘는다 — %s" % lp)
                continue
            if apply:
                os.makedirs(ld, exist_ok=True)
                existed = os.path.isfile(lp)
                _lnk.write(lp, abs_win, rel_win, is_dir=True)
                if existed:
                    fixed += 1
                else:
                    made += 1
    out("결재건 바로가기 — 새로 %d · 고침 %d · 그대로 %d%s" % (made, fixed, same, (" · ❌ %d" % len(bad)) if bad else ""))
    for b in bad:
        out("   ❌ %s" % b)
    return 1 if bad else 0


def follow_rename(root, old_task, new_task, out=print):
    """결재 전환·재라벨 ⑦⑧ — ② 같은 경로 개명 · 대장 경로 · 순번이 바뀌면 ① 접두 · 결재건 바로가기 다시 (§8-5)."""
    old_rel = os.path.relpath(old_task, root).replace(os.sep, "/")
    new_rel = os.path.relpath(new_task, root).replace(os.sep, "/")
    old_lab = filing.parse_label(os.path.basename(old_task)) or {}
    new_lab = filing.parse_label(os.path.basename(new_task)) or {}
    biz_old, biz_new = old_rel.split("/", 1)[0], new_rel.split("/", 1)[0]
    moved = 0
    for st in stores(root):
        a = os.path.join(st["path"], *old_rel.split("/"))
        b = os.path.join(st["path"], *new_rel.split("/"))
        rows = read_ledger(st)
        if os.path.isdir(a):
            if os.path.exists(b):
                out("   ❌ %s — ② 에 새 이름이 이미 있다. 합칠지 사람이 정한다: %s" % (st["name"], new_rel))
                continue
            os.rename(a, b)
            moved += 1
            out("   ⑦ %s — ② %s → %s" % (st["name"], old_rel, new_rel))
        seq_o, seq_n = _seq_key(old_lab), _seq_key(new_lab)
        for r in rows:
            if r.get("②", "").startswith(old_rel + "/"):
                r["②"] = new_rel + r["②"][len(old_rel):]
            if r.get("결재건") == old_rel:
                r["결재건"] = new_rel
                if r.get("①") and (seq_o != seq_n or biz_old != biz_new):
                    d1, f1 = os.path.split(r["①"])
                    pre_o = "%s %s_" % (biz_old, seq_o)
                    if f1.startswith(pre_o):
                        nf = "%s %s_%s" % (biz_new, seq_n, f1[len(pre_o):])
                        pa = os.path.join(st["path"], *r["①"].split("/"))
                        pb = os.path.join(st["path"], d1, nf)
                        if os.path.isfile(pa) and not os.path.exists(pb):
                            os.rename(pa, pb)
                            r["①"] = (d1 + "/" + nf) if d1 else nf
                            out("   ⑦ %s — ① 접두 %s → %s" % (st["name"], f1, nf))
        if rows:
            write_ledger(st, rows)
    if moved or stores(root):
        sync_links(root, only=new_task, out=lambda s: out("   ⑧ " + s))
    return moved


def prepare_two(root, task, out=print):
    """새 결재건 — 범위에 든 보관처마다 ② 같은 이름의 결재건 폴더 + 결재건 바로가기 (§8-5)."""
    rel_task = os.path.relpath(task, root).replace(os.sep, "/")
    lab = filing.parse_label(os.path.basename(task)) or {}
    label = filing.biz_label(lab.get("project"))
    made = 0
    for st in stores(root):
        if st["범위"] and not any(filing.biz_label(x) == label or x == label for x in st["범위"]):
            continue
        d = os.path.join(st["path"], *rel_task.split("/"))
        if not os.path.isdir(d):
            os.makedirs(d)
            made += 1
    if made:
        out("② 병렬 트리 — 보관처 %d곳에 결재건 폴더를 만들었다 (사람 폴더는 서류가 올 때)" % made)
        sync_links(root, only=task, out=out)
    return made


def task_evidence(root, task):
    """결재건 하나의 ② 도착 — (사람 수, 파일 수)."""
    rel_task = os.path.relpath(task, root).replace(os.sep, "/")
    people, files = set(), 0
    for st in stores(root):
        d = os.path.join(st["path"], *rel_task.split("/"))
        if not os.path.isdir(d):
            continue
        for person in os.listdir(d):
            pd = os.path.join(d, person)
            if os.path.isdir(pd):
                n = len([f for f in os.listdir(pd) if os.path.isfile(os.path.join(pd, f)) and not filing.is_junk(f)])
                if n:
                    people.add(person)
                    files += n
    return len(people), files


def attach_drift(root, task):
    """붙임문서 사본 ↔ ② 원본(같은 이름) 지문이 다른 것 — 미결재에서만 ⚠ (기결재 붙임은 고정 · §8-4)."""
    lab = filing.parse_label(os.path.basename(task)) or {}
    if lab.get("state") != "미결재":
        return []
    ad = os.path.join(task, filing.ATTACH)
    if not os.path.isdir(ad):
        return []
    rel_task = os.path.relpath(task, root).replace(os.sep, "/")
    out = []
    for st in stores(root):
        d = os.path.join(st["path"], *rel_task.split("/"))
        if not os.path.isdir(d):
            continue
        for person in os.listdir(d):
            pd = os.path.join(d, person)
            if not os.path.isdir(pd):
                continue
            for f in os.listdir(pd):
                if filing.is_junk(f):
                    continue
                a = os.path.join(ad, f)
                if os.path.isfile(a) and _sha(a) != _sha(os.path.join(pd, f)):
                    out.append("붙임문서/%s — ② %s/%s 원본과 다르다(원본을 다시 받았는데 붙임은 옛것)" % (f, st["name"], person))
    return out


def tidy_report(root):
    """결재건 안 실물 증빙(붙임문서 제외) 중 ② 에 같은 지문이 있는 것 — 정리 후보 (§8-6)."""
    out = []
    shas = {}
    for st in stores(root):
        for x in layout(root, st)[0]:
            shas.setdefault(_sha(x["path"]), x)
    if not shas:
        return out
    for rel_task, (task, info) in _tasks(root).items():
        for r, ds, fs in os.walk(task):
            ds[:] = [d for d in ds if d not in (filing.ATTACH, filing.baton.WORK) and not d.startswith(".")]
            for f in fs:
                p = os.path.join(r, f)
                if f.lower().endswith(".lnk") or f.startswith("공문 ") or os.path.dirname(p) == task or filing.is_junk(f):
                    continue
                if _sha(p) in shas:
                    out.append("%s — ② 에 같은 지문이 있다 · 결재건 바로가기로 바꿀 후보" % os.path.relpath(p, root))
    return out


# ── migrate — 지금 파일을 새 모양으로 (걸음 ⓑ 미리보기 · ⓒ 실행) ─────────────────
def migrate_plan(root, name=None):
    """이관표 — 결재건 폴더 안의 파일별 바로가기가 「이 파일은 이 결재건 것」의 기록이다 (§8-7).

    → (rows, many, none, broken, longs) — rows: {src, two, one, task, person, links}
    """
    sts = [x for x in stores(root) if not name or name in x["name"]]
    units = _units(root)
    refs = {}
    broken = []
    for rel_task, (task, info, _k, _kind) in units.items():
        for r, ds, fs in _walk_unit(task):
            for f in fs:
                if not f.lower().endswith(".lnk"):
                    continue
                lp = os.path.join(r, f)
                tgt, info_ = filing.resolve(lp, root)
                if info_["state"] != "정상":
                    broken.append((lp, info_["state"], info_.get("abs", "")))
                    continue
                if os.path.isfile(tgt):
                    refs.setdefault(os.path.abspath(tgt), []).append((rel_task, lp))
    rows, many, none, longs = [], [], [], []
    for st in sts:
        S = os.path.abspath(st["path"])
        two_tasks = {os.path.join(S, *t.split("/")) for t in units}
        for r, ds, fs in os.walk(S):
            ds[:] = [d for d in ds if not d.startswith((".", "_"))]
            if any(os.path.abspath(r).startswith(t) for t in two_tasks):
                continue                                          # 이미 ② 자리
            rel_dir = os.path.relpath(r, S)
            if rel_dir == ".":
                continue                                          # 보관처 바로 아래 낱파일(00_안내 등)
            person = rel_dir.split(os.sep)[0]
            for f in fs:
                if f.lower().endswith(".lnk") or f.startswith("_") or filing.is_junk(f):
                    continue
                src = os.path.abspath(os.path.join(r, f))
                if os.path.dirname(src) == os.path.join(S, person) and (f.startswith(COMMON) or re.match(r"^.+ %s_" % _KEY, f)):
                    continue                                      # 이미 ① 꼴
                ts = refs.get(src, [])
                tset = sorted({t for t, _ in ts})
                if len(tset) == 1:
                    rel_task = tset[0]
                    path, info, key, _kind = units[rel_task]
                    two = os.path.join(S, *rel_task.split("/"), person, f)
                    one = os.path.join(S, person, one_name(rel_task.split("/", 1)[0], key, f))
                    row = {"store": st["name"], "src": src, "two": two, "one": one, "task": rel_task, "person": person,
                           "links": [lp for _t, lp in ts], "sha": _sha(src)}
                    if too_long(two) or too_long(one):
                        longs.append(row)
                    else:
                        rows.append(row)
                elif len(tset) > 1:
                    many.append({"store": st["name"], "src": src, "tasks": tset})
                else:
                    none.append({"store": st["name"], "src": src})
    return rows, many, none, broken, longs


def snapshot(root, path_csv):
    """보관처 전부와 결재건 폴더 안 증빙(붙임문서 제외)의 해시 목록."""
    rows = []
    for st in stores(root):
        for r, ds, fs in os.walk(st["path"]):
            for f in fs:
                if f in (LEDGER, DECIDE) or f.lower().endswith(".lnk") or filing.is_junk(f):
                    continue
                p = os.path.join(r, f)
                rows.append((os.path.relpath(p, root), _sha(p)))
    os.makedirs(os.path.dirname(path_csv), exist_ok=True)
    with io.open(path_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(("경로", "sha256"))
        w.writerows(sorted(rows))
    return rows


def migrate(root, name=None, apply=False, out=print):
    rows, many, none, broken, longs = migrate_plan(root, name)
    day = datetime.date.today().strftime("%y%m%d")
    work = os.path.join(filing.set_dir(root), "_보관", "이관_%s" % day)
    out("이관표 — 옮길 것 %d · 따로 볼 것: 여러 결재건 %d · 어디도 안 가리킴 %d · 260자 %d · 끊긴·판독 불가 바로가기 %d"
        % (len(rows), len(many), len(none), len(longs), len(broken)))
    for x in rows[:20]:
        out("   %s → ② %s · ① %s" % (os.path.relpath(x["src"], root), os.path.relpath(x["two"], root), os.path.basename(x["one"])))
    if len(rows) > 20:
        out("   … %d개 더 (이관표 csv)" % (len(rows) - 20))
    for title, xs, fmt in (("여러 결재건이 함께 가리킴 — 입구 결재건을 사용자가 고른다", many,
                            lambda x: "%s ← %s" % (os.path.relpath(x["src"], root), " · ".join(x["tasks"]))),
                           ("어느 결재건도 안 가리킴 — 공통 서류면 ① `공통_` 로만", none, lambda x: os.path.relpath(x["src"], root)),
                           ("260자를 넘는다", longs, lambda x: os.path.relpath(x["src"], root)),
                           ("끊긴·판독 불가 바로가기", broken, lambda x: "%s (%s) %s" % (os.path.relpath(x[0], root), x[1], x[2]))):
        if xs:
            out("── %s — %d" % (title, len(xs)))
            for x in xs[:15]:
                out("   %s" % fmt(x))
    os.makedirs(work, exist_ok=True)
    with io.open(os.path.join(work, "이관표.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(("보관처", "지금", "② 로", "① 로", "결재건", "사람", "sha256", "파일별 바로가기"))
        for x in rows:
            w.writerow((x["store"], os.path.relpath(x["src"], root), os.path.relpath(x["two"], root),
                        os.path.relpath(x["one"], root), x["task"], x["person"], x["sha"],
                        " | ".join(os.path.relpath(l, root) for l in x["links"])))
    out("이관표 — %s" % os.path.relpath(os.path.join(work, "이관표.csv"), root))
    if not apply:
        out("")
        out("미리보기다 — 실행은 보관처 하나씩 `migrate \"<보관처>\" --apply` (드라이브 동기화가 끝난 뒤)")
        return 0
    before = snapshot(root, os.path.join(work, "전.csv"))
    trash = os.path.join(root, DELETE_DIR, "%s_증빙 바로가기 정리" % day)
    done, touched = 0, set()
    for x in rows:
        if _sha(x["src"]) != x["sha"]:
            out("   ⏭ 지문이 이관표와 다르다 — 건너뜀: %s" % os.path.relpath(x["src"], root))
            continue
        if os.path.exists(x["two"]) or os.path.exists(x["one"]):
            out("   ⏭ 자리에 이미 있다 — 건너뜀: %s" % os.path.relpath(x["two"], root))
            continue
        os.makedirs(os.path.dirname(x["two"]), exist_ok=True)
        os.rename(filing.long_path(x["src"]), filing.long_path(x["two"]))        # ② 로는 이동
        _copy_checked(x["two"], x["one"])                                         # ① 로는 복사(접두)
        for lp in x["links"]:
            dst = os.path.join(trash, os.path.relpath(lp, root))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isfile(lp):
                os.rename(lp, dst)                                                # 파일별 바로가기 — 지우지 않고 옮긴다
        touched.add(x["task"])
        done += 1
    for rel_task in sorted(touched):
        sync_links(root, only=_units(root)[rel_task][0], out=lambda s: None)
    for st in stores(root):
        refresh_ledger(root, st)
    after = snapshot(root, os.path.join(work, "후.csv"))
    lost = {h for _p, h in before} - {h for _p, h in after}
    out("✔ 옮김 %d · 파일별 바로가기는 %s 로 · 결재건 바로가기 %d곳" % (done, os.path.relpath(trash, root), len(touched)))
    out(("✅ 사후 대조 — 잃은 것 0 (해시 %d종 그대로)" % len({h for _p, h in after})) if not lost else
        "❌ 사후 대조 — 이관 전에 있던 해시 %d종이 없다. 전.csv · 후.csv 를 본다" % len(lost))
    return 1 if lost else 0
