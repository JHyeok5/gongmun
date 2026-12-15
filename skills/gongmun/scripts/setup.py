# -*- coding: utf-8 -*-
"""예비 점검과 첫 준비.

    python3 "${SKILL_DIR}/scripts/setup.py" --check          # 매번 도는 관문 — 통과하면 아무것도 찍지 않는다
    python3 "${SKILL_DIR}/scripts/setup.py" --init "<폴더>"   # 첫 준비 — 묻지 않는다 (= cli.py init)
    python3 "${SKILL_DIR}/scripts/setup.py" --세팅            # 지금 세팅과 근거 표
    python3 "${SKILL_DIR}/scripts/setup.py" --json           # 상태 한 벌(JSON)

관문 종료코드 — 관문은 쓰지 않는다. 쓰는 일은 `--init` 만 한다
    0  준비됨                  → 그대로 진행. 아무것도 말하지 않는다
    2  작업 폴더가 없다         → 사용자에게 폴더 하나만 묻고(쓰던 폴더나 새 자리) `cli.py init "<폴더>"`
    3  `_설정.md` 가 없다       → 묻지 않고 찍힌 `cli.py init "<작업 폴더>"`
    4  기결재 과업이 아직 없다  → 그대로 진행(기본 골격으로 짓는다). 아무것도 찍지 않는다

관문은 100 ms 안에 끝나야 해서 파일을 세는 일만 한다. 사람이 읽는 진단표는 `doctor` 다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filing  # noqa: E402


def probe(root=None):
    """상태 한 벌. 아무것도 찍지 않는다."""
    cands = []
    if root:                                     # `--root` 는 사람이 지목한 것 — 표식이 없어도 그대로 쓴다
        root = os.path.abspath(root)
    if not root:
        r = filing.find_root(os.getcwd())
        root = r if filing.is_root(r) else None
    if not root:                                 # 연결한 자리는 `_설정.md` 가 생기기 전에도 작업 루트다
        b = filing.bound_root()
        if b and os.path.isdir(b):
            root = b
    if not root:
        cands = filing.root_candidates()
        if len(cands) == 1:
            root = cands[0]

    d = {
        "status": "ready", "can_proceed": True, "root": root,
        "candidates": cands, "settings": None, "refs": {}, "ref_samples": 0, "approved": None,
        "binding": filing.root_binding(),
        "registry": None, "skill_dir": filing.skill_dir(),
        "code": os.path.dirname(os.path.abspath(__file__)),
    }
    if not root:
        # 표식이 있는 곳이 없다 — 그래도 **연결된 폴더는 있을 수 있다**(처음 받은 사람).
        conn = filing.connected_dirs()
        d["connected"] = conn
        if len(conn) == 1:
            d["root"] = root = conn[0]          # 하나뿐이면 거기다
        else:
            d.update(status="no_root", can_proceed=False, candidates=conn)
            return d

    sp = filing.settings_path(root)
    d["settings"] = sp if os.path.isfile(sp) else None

    n = 0
    for business in filing.business_dirs(root):
        rel = os.path.relpath(business, root)
        row = {}
        for name in filing.REF:
            p = os.path.join(business, name)
            c = 0
            if os.path.isdir(p):
                for _dp, _dn, fs in os.walk(p):
                    c += sum(1 for f in fs if f.lower().endswith((".hwpx", ".hwp")))
            row[name] = {"exists": os.path.isdir(p), "samples": c}
            n += c
        if any(x["exists"] for x in row.values()):
            d["refs"][rel] = row
    d["ref_samples"] = n                       # 옛 레퍼런스 폴더 — 알림용으로만 센다(판정에 안 쓴다)
    filing.use_labels(root)                    # 이 폴더의 라벨 형식(§3)으로 결재 건을 알아본다
    d["approved"] = filing.any_approved(root)  # 기준본은 기결재 과업에서 — 하나만 찾으면 멈춘다

    try:
        import registry
        ok, why = registry.status(root)
        d["registry"] = {"ok": bool(ok), "why": why}
    except Exception as e:                      # noqa: BLE001 — 관문이 예외로 죽으면 안 된다
        d["registry"] = {"ok": False, "why": "%s" % e}

    if not d["settings"]:
        d.update(status="no_settings", can_proceed=False)
    elif not d["approved"]:
        d.update(status="no_reference", can_proceed=False)
    return d


def needs(d):
    """지금 세팅 — [(이름, 됐나, 없을 때 어떻게 가나)]. 됐나: 참 · 거짓 · None(해당 없음).

    작업 폴더 밖은 없어도 일을 막지 않는다 — 필요해질 때 그 자리에서 다룬다(`references/setup.md`).
    """
    root = d.get("root")
    s = filing.settings(root) if (root and d.get("settings")) else {"기관": {}, "사업명": [], "비목_전체": set()}
    org = s["기관"]

    def known(v):
        return bool(v) and not v.startswith("(")
    has_org = known(org.get("기관명") or org.get("기관")) and known(org.get("부서")) \
        and any("접두" in k and known(v) for k, v in org.items())
    has_biz = any(known(x) for x in s["사업명"])
    reg = d.get("registry") or {}
    has_reg = bool(reg.get("ok")) or bool(root and os.path.isfile(os.path.join(root, "결재 목록.md")))
    return [
        ("작업 폴더", bool(root), "폴더 하나를 묻고 `cli.py init \"<폴더>\"`"),
        ("기관 값", has_org, "(미확인) — 문서에 찍혀야 할 때 그 값만 묻는다"),
        ("사업명", has_biz, "첫 과업 때 요청에서 받는다"),
        ("결재 목록", has_reg, "`init` 이 `결재 목록.md` 틀을 만든다 · 「기안한문서」 내보내기가 오면 그것이 정본"),
        ("기준본", bool(d.get("approved")), "기본 골격으로 짓는다 — 결재가 나면 그 문서가 기준본이 된다"),
        ("비목", bool(s.get("비목_전체")), "예산표를 지을 때 그 사업의 비목 규정을 받거나 묻는다"),
        ("한글 보안 모듈", _hwpsec_ok(), "렌더·변환 때 「접근 허용」 창이 뜨면 `cli.py hwpsec`"),
        ("문서 관행", _practice_ok(root), "편람 기본값 — 어긋나도 알리기만 한다"),
    ]


def _practice_ok(root):
    """「문서 관행」 절에 결재본에서 읽었거나 사용자가 확인한 줄이 하나라도 있나 — 3.0 전에 쓰던 폴더는 None(이사 대상)."""
    try:
        import practice
        p = practice.load(root) if root else None
        if p is None or not p.path:
            return False
        if p.legacy:
            return None
        return any(r["확정도"] in ("확정", "잠정") for r in p.rows.values())
    except Exception:                          # noqa: BLE001
        return None


def _hwpsec_ok():
    """윈도·한글 PC 면 등록 여부(참/거짓), 아니면 None(해당 없음)."""
    try:
        import hwpsec
        st = hwpsec.status()
        return st["ok"] if st["applies"] else None
    except Exception:                          # noqa: BLE001
        return None


def print_needs(d):
    print("지금 세팅 — 없는 것도 일을 막지 않는다")
    for name, done, how in needs(d):
        print("  %s %-10s%s" % ("✅" if done else ("·" if done is None else "—"), name, "" if done or done is None else "  " + how))


TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "settings.md")
UNKNOWN = "(미확인)"


def write_settings(root, vals, day=None):
    """`_설정.md` 를 틀(`assets/settings.md`)에서 쓴다 → 경로. 이미 있으면 None — 덮지 않는다.

    vals — 기관명 · 부서 · 접두어(값 또는 None) · 사업명([…]) · 기관 근거 · 사업명 근거 · 기록 근거(글)
    """
    import datetime
    import io
    p = filing.settings_path(root)
    if os.path.isfile(p):
        return None
    day = day or datetime.date.today().isoformat()

    def cell(v):
        return (v or "").replace("|", "/").replace("\n", " ").strip()
    pre = cell(vals.get("접두어"))
    fill = {
        "작성일": day,
        "기관명": cell(vals.get("기관명")) or UNKNOWN,
        "부서": cell(vals.get("부서")) or UNKNOWN,
        "접두어": "`%s`" % pre if pre else UNKNOWN,
        "접두어 예": pre or "○○과-",
        "사업명": " · ".join(cell(x) for x in vals.get("사업명") or [] if cell(x)),
        "기관 근거": vals.get("기관 근거") or "결재본에서 읽지 못했다 — 「%s」 값은 문서에 찍혀야 할 때 그 값만 묻는다" % UNKNOWN,
        "사업명 근거": vals.get("사업명 근거") or "아직 없다 — 첫 과업을 만들 때 요청에서 받아 여기에 적는다",
        "기록 근거": vals.get("기록 근거") or "기본값",
    }
    text = io.open(TEMPLATE, encoding="utf-8").read()
    for k, v in fill.items():
        text = text.replace("{{%s}}" % k, v)
    with io.open(p, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return p


_WIDE = {"desktop", "documents", "downloads", "pictures", "videos", "music", "바탕 화면", "문서", "다운로드"}


def _broad(p):
    """작업 폴더로 받지 않는 넓은 자리 — 드라이브 루트 · 홈 · 홈(또는 OneDrive) 바로 아래 바탕화면·문서·다운로드 따위."""
    p = os.path.normcase(os.path.realpath(p))
    home = os.path.normcase(os.path.realpath(os.path.expanduser("~")))
    if os.path.dirname(p) == p or p == home:
        return True
    parent, name = os.path.dirname(p), os.path.basename(p).lower()
    if parent == home and (name in _WIDE or name.startswith("onedrive")):
        return True
    return os.path.dirname(parent) == home and os.path.basename(parent).lower().startswith("onedrive") and name in _WIDE


def init(folder, out=print, day=None):
    """첫 준비 — **묻지 않는다.** 연결 → 이름 체계 → 기관 값 → `_설정.md` → 결재 목록 틀 → 문서 관행 잠정 → 알림 한 덩어리.

    쓰던 폴더는 그대로 작업 폴더가 된다 — 이미 있는 폴더·파일은 개명·이동·삭제하지 않고, 있는 파일은 덮지 않는다.
    → 0 됨 · 2 받지 않는 폴더(넓은 자리·도구 폴더) · 1 연결 실패
    """
    import measure
    import survey
    target = os.path.abspath(os.path.expanduser(folder))
    name = os.path.basename(target.rstrip("\\/")) or target
    if filing.is_set_dir(target):
        out("❌ 도구 폴더는 작업 폴더로 쓰지 않는다 — 그 위 폴더를 고른다")
        return 2
    if _broad(target):
        out("❌ 「%s」 는 너무 넓다 — 그 안에서 공문서를 모으는 폴더를 고르거나, 새로 만들 폴더 이름을 준다" % name)
        return 2
    up = os.path.dirname(target)
    while up and up != os.path.dirname(up):
        if filing.is_root(up):
            target, name = up, os.path.basename(up.rstrip("\\/")) or up
            out("ⓘ 고른 폴더는 작업 폴더 「%s」 안이다 — 그 작업 폴더를 연결한다" % name)
            break
        up = os.path.dirname(up)
    made = not os.path.isdir(target)
    try:
        if made:
            os.makedirs(target)
        filing.save_bound_root(target)
    except (OSError, ValueError) as e:
        out("❌ 작업 폴더를 연결하지 못했다 — %s" % e)
        return 1
    if filing.is_root(target):
        out("첫 준비 — 「%s」 는 이미 이 스킬의 작업 폴더다. 연결만 했다(설정은 그대로)" % name)
        return 0

    made_files, notes = [], []
    # ① 이름 체계 — 일정한 꼴이면 물려받는다. 모르는 상태 낱말은 결재 전으로 본다(기준본으로 안 쓴다)
    r = None if made else survey.read(target)
    tpl = words = None
    if r and r["template"] and r["hit"] >= 2 and r["hit"] >= 0.8 * r["cands"]:
        st = [w for w, _n in r["states"]]
        after = [w for w in st if w in survey.AFTER]
        before = [w for w in st if w in survey.BEFORE]
        tpl, words = r["template"], (before[0] if before else "미결재", after[0] if after else "기결재")
        unknown = [w for w in st if w not in survey.AFTER and w not in survey.BEFORE]
        if unknown:
            notes.append("상태 낱말 %s 이 붙은 폴더는 결재 건으로 보지 않았다(기준본으로 안 쓴다) — 결재 난 것이면 말씀만 하세요"
                         % " · ".join("`%s`" % w for w in unknown[:4]))
    # ② 기관 값 — 결재본 후보와 결재 목록에서. 가장 많이 나온 값을 쓰고 다른 후보는 알린다
    docs = [p for _mt, _k, p, _t in (r["picks"] if r else []) if p.lower().endswith(".hwpx")]
    xls = [os.path.join(target, f) for f in os.listdir(target) if f.lower().endswith(".xls") and "기안" in f]
    v = measure.org_values(docs + xls) if (docs or xls) else None
    got = {k: (v[k][0] if v else None) for k in ("기관명", "부서", "결재번호 앞부분")}
    others = ["%s 다른 후보 %s" % (k, " · ".join("`%s`" % x for x in v[k][1])) for k in ("기관명", "결재번호 앞부분") if v and v[k][1]]
    basis = ("결재본%s %d건에서 읽음(가장 많이 나온 값)" % (" · 결재 목록" if xls else "", v["파일"])) if v and any(got.values()) else None
    if basis and others:
        basis += " — " + " / ".join(others)
    projects = (r or {}).get("projects") or []
    write_settings(target, {
        "기관명": got["기관명"], "부서": got["부서"], "접두어": got["결재번호 앞부분"], "사업명": projects,
        "기관 근거": basis, "사업명 근거": "쓰던 폴더 이름에서 읽음" if projects else None,
        "기록 근거": "쓰던 폴더에서 읽음(`init`)" if (basis or projects or tpl) else "기본값"}, day)
    made_files.append("_설정.md")
    if tpl:
        try:
            survey.labels_write(target, tpl, words, day=day)
        except (IOError, ValueError) as e:
            tpl = None
            notes.append("쓰던 이름 꼴을 라벨 형식으로 못 쓴다(%s) — 기본 형식으로 간다" % e)
    filing.use_labels(target)
    # ③ 결재 목록 — 「기안한문서」 내보내기가 없을 때만 틀
    if not xls and not os.path.isfile(os.path.join(target, "결재 목록.md")):
        import doctor
        try:
            doctor.write_registry(target)
            made_files.append("결재 목록.md")
        except OSError:
            pass
    # ④ 문서 관행 — 결재본이 있으면 재어 「잠정」으로 (확정은 사용자가 말할 때만)
    approved = filing.any_approved(target)
    prac = "편람 기본값"
    if approved:
        import practice
        sink = []
        if practice.run(target, ["build", "--apply"], out=sink.append) == 0:
            prac = "결재본에서 읽어 「잠정」으로 적었다(어긋나도 알리기만 한다)"

    out("첫 준비 끝 — 「%s」%s" % (name, " (새로 만들었다)" if made else " (쓰던 폴더 그대로 · 이름은 하나도 바꾸지 않았다)"))
    org_line = " · ".join("%s %s" % (k, got[k] or UNKNOWN) for k in ("기관명", "부서", "결재번호 앞부분"))
    out("  기관      %s%s" % (org_line, ("  ← " + basis) if basis else "  — 문서에 찍혀야 할 때 그 값만 묻는다"))
    out("  사업명    %s" % (" · ".join(projects) + "  ← 폴더 이름에서" if projects else "%s — 첫 과업 때 요청에서 받는다" % UNKNOWN))
    out("  라벨      %s" % ("%s · 결재 전 `%s` / 결재 뒤 `%s`  ← 쓰던 이름 꼴" % (tpl, words[0], words[1]) if tpl
                           else "기본 형식 %s" % filing.LABEL_DEFAULT))
    out("  기준본    %s" % ("결재 난 건이 있다 — 같은 종류부터 기준본으로 쓴다" if approved
                           else "아직 없다 — 기본 골격으로 짓고, 결재가 나면 그 문서가 기준본이 된다"))
    out("  문서 관행 %s" % prac)
    out("  만든 파일 %s" % " · ".join(made_files))
    for n in notes:
        out("  ⓘ %s" % n)
    out("고칠 값은 말씀만 하면 `_설정.md` 에 고쳐 적는다.")
    return 0


CODE = {"ready": 0, "no_root": 2, "no_settings": 3, "no_reference": 4}

ASK = "공문서를 모아 둔 폴더를 골라 주시거나, 새로 만들 자리를 알려 주세요."


def main(argv):
    args = argv[1:]
    root = None
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1]
        del args[i:i + 2]
    if "--init" in args:                          # 첫 준비 — 묻지 않는다
        rest = args[args.index("--init") + 1:]
        if not rest or rest[0].startswith("--"):
            print("사용 — setup.py --init \"<폴더>\"")
            return 2
        return init(rest[0])
    if "--read" in args:                          # 결재본·결재 목록에서 기관 값 후보를 읽는다
        files = [os.path.abspath(os.path.expanduser(x)) for x in args[args.index("--read") + 1:] if not x.startswith("--")]
        if not files:
            print("사용 — setup.py --read \"<결재본.hwpx>\" [\"<결재 목록.xls>\"] …")
            return 2
        missing = [f for f in files if not os.path.isfile(f)]
        if missing:
            print("그런 파일이 없다: %s" % " · ".join(missing))
            return 2
        import measure
        return measure.org_report(files, out=print)
    d = probe(root)
    if "--json" in args:
        d["세팅"] = [{"이름": a, "됐나": ok, "없을 때": t} for a, ok, t in needs(d)]
        print(json.dumps(d, ensure_ascii=False, indent=1, default=list))
        return CODE[d["status"]]
    if "--세팅" in args:                          # 「세팅 어디까지 됐지」
        print_needs(d)
        return CODE[d["status"]]
    if d["status"] == "no_root":
        print("작업 폴더가 없다 — 사용자에게 이것 하나만 묻는다: 「%s」" % ASK)
        for c in d["candidates"]:
            print("   (이 PC 에서 찾은 후보 — %s)" % c)
        print("답을 받으면 — python3 \"%s\" init \"<그 폴더>\"" % os.path.join(d["code"], "cli.py"))
    elif d["status"] == "no_settings":
        print("첫 준비가 안 된 폴더다 — 묻지 않고 돌린다: python3 \"%s\" init \"%s\"" % (os.path.join(d["code"], "cli.py"), d["root"]))
    return CODE[d["status"]]                     # 0 · 4 는 아무것도 찍지 않는다


if __name__ == "__main__":
    sys.exit(main(sys.argv))
