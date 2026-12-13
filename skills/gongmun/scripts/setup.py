# -*- coding: utf-8 -*-
"""예비 점검 — 이 폴더에서 세트가 돌 수 있나. **통과하면 아무것도 찍지 않는다.**

    python3 "${SKILL_DIR}/scripts/setup.py" --check   # 조용한 관문 (기본)
    python3 "${SKILL_DIR}/scripts/setup.py" --json    # 첫 실행 — 무엇이 비었는지 한 번에

종료코드
    0  준비됨                       → 그대로 진행. **「점검 완료」를 사용자에게 말하지 않는다**
    2  작업 폴더를 못 찾음           → 폴더 연결을 요청. 후보가 여럿이면 목록을 보여 준다
    3  `_설정.md` 가 없다            → `references/setup.md` ① 단계
    4  기결재 과업이 하나도 없다     → 기본 골격으로 짓는다(한 줄 알림) · 쌓이면 저절로 기준본 후보 (도면 9 §5)

★ 왜 조용한가 — 매 턴 「설치 상태 정상」을 찍으면 사용자가 읽지 않게 되고,
  정말 문제가 생겼을 때의 한 줄도 같이 묻힌다. 말할 것이 있을 때만 말한다.

★ 왜 `doctor` 와 따로 있나 — `doctor` 는 사람이 읽는 진단표(파이썬·lxml·쓰기 권한·폴더 모양)고,
  이것은 **매번 도는 관문**이다. 100 ms 안에 끝나야 해서 파일을 세는 일만 한다.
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
    # ★ `--root` 를 주면 **그대로 쓴다.** 표식이 없다고 딴 폴더로 옮겨 가면,
    #   빈 폴더에 처음 설치하려는 사람이 남의 폴더를 진단받게 된다 (260820 실측).
    if root:
        root = os.path.abspath(root)
    if not root:
        r = filing.find_root(os.getcwd())
        root = r if filing.is_root(r) else None
    if not root:
        # ★ 2.33.3 — 사용자가 `root … --apply` 로 연결한 자리는 `_설정.md` 가 생기기 전에도 작업 루트다.
        #   전에는 표식이 없다고 버리고 연결된 폴더 목록(홈 아래 전부)으로 가서 「어느 폴더를 쓸지 정해야 한다」를
        #   되풀이했다 — 방금 연결한 사람에게(처음 받은 사람 시험). `doctor` 는 이미 이 연결을 쓴다.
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
    d["ref_samples"] = n                       # 옛 레퍼런스 폴더 — 알림용으로만 센다 (2.29 부터 판정에 안 쓴다)
    # ★ 2.29 — 기준본은 기결재 과업에서 찾는다(도면 9 §5). 하나만 찾으면 멈춘다(관문은 100 ms)
    d["approved"] = filing.any_approved(root)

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
    """★ 2.34 「필요한 세팅」 — 새로 쓰는 사람도, 쓰던 폴더가 있는 사람도 **같은 표**를 탄다. 코드가 정본이다.

    [(번호, 이름, 등급, 됐나, 할 일)] — 등급: 필수(없으면 시작 못 함) · 권장(없으면 기본값으로 간다) · 나중 · 선택.
    작업 폴더는 **늘 새로 만든다** — 쓰던 폴더는 그대로 두고 결재본만 `bring` 으로 복사해 들인다.
    """
    root = d.get("root")
    s = filing.settings(root) if (root and d.get("settings")) else {"기관": {}, "사업명": [], "비목_전체": set()}
    org = s["기관"]
    has_org = bool(org.get("기관명") or org.get("기관")) and bool(org.get("부서")) \
        and any("접두" in k and v and "(" not in v for k, v in org.items())
    has_biz = bool([x for x in s["사업명"] if x and not x.startswith("(")])
    reg = d.get("registry") or {}
    has_reg = bool(reg.get("ok")) or bool(root and os.path.isfile(os.path.join(root, "결재 목록.md")))
    return [
        (1, "작업 폴더", "필수", bool(root),
         "새 폴더를 만든다 — `cli.py root \"<새 폴더>\" --create --apply` (쓰던 폴더는 작업 폴더로 쓰지 않는다)"),
        (2, "기관 값 — 기관명 · 부서 · 결재번호 앞부분", "필수", has_org,
         "묻는다(질문 1·2) 또는 `cli.py wizard` 폼 → `_설정.md` §1"),
        (3, "사업명 — 폴더 라벨에 쓸 말 하나 이상", "필수", has_biz, "묻는다(질문 3) → `_설정.md` §2"),
        (4, "결재 목록", "권장", has_reg,
         "전자결재 「기안한문서」 내보내기를 받거나, 없으면 `doctor --fix` 가 `결재 목록.md` 틀을 만든다"),
        (5, "기준본 — 결재 난 문서 10건 안팎", "권장", bool(d.get("approved")),
         "결재본을 `cli.py bring` 으로 복사해 들인다(종류마다 3건 이상 · 쓰던 폴더에 라벨 체계가 있으면 `cli.py survey`) · 없으면 기본 골격으로 짓는다"),
        (6, "비목", "나중", bool(s.get("비목_전체")), "예산표를 지을 때 그 사업의 비목 규정을 받거나 묻는다 → §7"),
        (7, "중간 층 · 차수 패턴 · 보관처 · 라벨 형식", "선택", None, "필요해질 때 — §4 · §13 · §11 · §3(쓰던 폴더의 라벨 체계를 물려받을 때 `survey --adopt`)"),
        (8, "한글 보안 모듈 (윈도·한글 PC 마다)", "권장", _hwpsec_ok(),
         "`cli.py hwpsec` — 없으면 렌더·변환 때마다 「접근 허용」 창이 뜬다 (모듈 zip 을 다운로드 폴더에 두면 찾아서 등록한다)"),
        (9, "문서 관행 — 이 기관이 공문을 쓰는 방식", "권장", _practice_ok(root),
         "결재본을 들인 뒤 `cli.py profile build` 로 재고, 초안을 보여 주며 사용자에게 묻는다 → `profile confirm` (없으면 편람 기본값 · 알리기만)"),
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
    rows = needs(d)
    print("필요한 세팅 (references/setup.md)")
    for n, name, grade, done, todo in rows:
        mark = "✅" if done else ("·" if done is None else "⬜")
        print("  %s %d %-28s %s%s" % (mark, n, name, grade, "" if done else " — " + todo))
    nxt = next((r for r in rows if r[3] is False and r[2] == "필수"), None) \
        or next((r for r in rows if r[3] is False and r[2] == "권장"), None)
    if nxt:
        print("다음 — %d %s: %s" % (nxt[0], nxt[1], nxt[4]))


CODE = {"ready": 0, "no_root": 2, "no_settings": 3, "no_reference": 4}

SAY = {
    "no_root": ("작업 폴더가 아직 없다 — 새 폴더를 만든다(사용자에게 자리만 묻는다): "
                "`cli.py root \"<새 폴더>\" --create --apply` · 쓰던 폴더는 작업 폴더로 쓰지 않는다"),
    "no_settings": ("설치가 안 된 폴더다 — `_설정.md` 가 없다 (references/setup.md ① 로 간다)\n"
                    "   ★ 기관 값을 **폼으로** 채우게 하려면 → `cli.py wizard`"),
    "no_reference": ("작업 폴더에 기결재 과업(공문 `.hwpx`)이 하나도 없다 — 기본 골격에 서식 입히기로 짓는다 "
                     "(「기결재본이 없어 기본 골격으로 짓는다 — 기관 서식과 다를 수 있다」를 알린다 · ② §1-2). "
                     "쓰던 결재본이 있으면 `cli.py bring` 으로 복사해 들인다 — 결재가 쌓이면 저절로 기준본 후보가 된다 (references/setup.md ③)"),
}


def main(argv):
    args = argv[1:]
    root = None
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1]
        del args[i:i + 2]
    if "--read" in args:                          # 3.0 — 결재본·결재 목록에서 기관 값 후보를 읽는다(묻기 전에)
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
        d["세팅"] = [{"번호": n, "이름": a, "등급": g, "됐나": ok, "할 일": t} for n, a, g, ok, t in needs(d)]
        print(json.dumps(d, ensure_ascii=False, indent=1, default=list))
        return CODE[d["status"]]
    if "--세팅" in args:                          # 설치 끝 · 「세팅 어디까지 됐지」 — 표를 늘 찍는다
        print_needs(d)
        return CODE[d["status"]]
    if d["status"] == "ready":
        return 0                                 # ★ 아무것도 찍지 않는다
    print("⛔ %s" % SAY[d["status"]])
    if d["status"] == "no_root" and d["candidates"]:
        print("   후보 %d곳:" % len(d["candidates"]))
        for c in d["candidates"]:
            print("     %s" % c)
    elif d["root"]:
        print("   작업 폴더 — %s" % d["root"])
    print("")
    print_needs(d)
    return CODE[d["status"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv))
