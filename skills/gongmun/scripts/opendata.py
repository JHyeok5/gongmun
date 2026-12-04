# -*- coding: utf-8 -*-
"""바깥 출처 — 국내 공공데이터·법령 조문을 공문 작업에 쓰는 몫만 (2026-11-08 신설).

    python3 "${SKILL_DIR}/scripts/cli.py" opendata                     # 무엇을 쓸 수 있나 — 키·도구 상태
    python3 "${SKILL_DIR}/scripts/cli.py" kstartup "<낱말>" [--biz] [--region <지역>] [--since 20260101]
                                         [--all] [--rows 20] [--task "<과업>"]
    python3 "${SKILL_DIR}/scripts/cli.py" law "<법령명>" [제N조|별표N]  # 법제처 조문 한 번 보기

육하원칙·단계 배치의 정본은 `references/ref-sources.md` 다. 이 파일은 그 문서가 부르는 손이다.

## 국내 공개 API 목록 스킬(public-apis-kr)에서 흡수한 것 · 맡긴 것

흡수 — 공문 작업에 **늘 쓰는 몫**만 이 세트 안에 둔다(그 스킬이 없어도 돈다).
  · K-Startup 조회서비스(공공데이터포털 15125364)의 **지원사업 공고**·**통합공고 사업 소개** 두 오퍼레이션 —
    요청변수·출력항목은 그 스킬의 `spec 15125364 --op 1·4` 로 2026-11-08 에 확인한 명세 그대로다
  · 인증키 규약 — 환경변수 `DATA_GO_KR_SERVICE_KEY` 하나(그 스킬과 같은 이름이라 키 하나로 둘 다 돈다).
    **키를 묻지도 받지도 않는다.** 사용자가 환경변수로 넣는다
  · 데이터 포털은 오류도 HTTP 200 으로 줄 때가 있다 — 응답 본문의 결과 코드를 본다
맡김 — **목록 전체(국내 328행)·링크 점검·다른 API 의 명세·호출 틀**은 그 스킬에 둔다.
  목록은 상류가 계속 고치고, 공문 작업에 필요한 것은 몇 개뿐이다. 있으면 `opendata` 가 자리를 찾아 알려 준다.
  그 스킬의 규칙(어떤 API 를 쓸지 고르지 않는다 · 링크 상태는 문구 그대로)은 그 스킬을 쓸 때 그대로 따른다.

## 법령 — 법령 조문 조회 서버(korean-law MCP)를 코드에서도 부른다

같은 서버를 AI 는 MCP 도구로, `cite`(⑤ⓒ)·`law` 는 HTTP 로 부른다. 기본 주소는 공개 서버
`https://mcp.gomdori.app/law` (키 없이 공용 한도). 본인 키(법제처 Open API OC)는 환경변수
`GONGMUN_LAW_OC`, 다른 주소는 `GONGMUN_LAW_URL`, 끄려면 `GONGMUN_LAW_URL=off`.
닿지 않으면(클라우드 허용 목록 등) 조용히 실패하지 않고 「법령 서버에 닿지 못했다」고 적는다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import datetime
import glob
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

KEY_ENV = "DATA_GO_KR_SERVICE_KEY"
LAW_URL_DEFAULT = "https://mcp.gomdori.app/law"
TIMEOUT = 15

KSTARTUP = {
    "ann": {
        "name": "K-Startup 지원사업 공고",
        "url": "https://apis.data.go.kr/B552735/kisedKstartupService01/getAnnouncementInformation01",
        "q": "cond[biz_pbanc_nm::LIKE]",
        "cols": [("biz_pbanc_nm", "공고명"), ("pbanc_ntrp_nm", "지원기관"), ("sprv_inst", "주관"),
                 ("supt_regin", "지역"), ("supt_biz_clsfc", "분야"), ("aply_trgt", "대상"),
                 ("pbanc_rcpt_bgng_dt", "접수 시작"), ("pbanc_rcpt_end_dt", "접수 끝"),
                 ("detl_pg_url", "URL")],
    },
    "biz": {
        "name": "K-Startup 통합공고 지원사업(사업 소개)",
        "url": "https://apis.data.go.kr/B552735/kisedKstartupService01/getBusinessInformation01",
        "q": "cond[supt_biz_titl_nm::LIKE]",
        "cols": [("supt_biz_titl_nm", "사업명"), ("biz_yr", "연도"), ("biz_supt_trgt_info", "지원 대상"),
                 ("biz_supt_bdgt_info", "예산·규모"), ("supt_biz_chrct", "특징"), ("detl_pg_url", "URL")],
    },
}
KSTARTUP_WEB = "https://www.k-startup.go.kr/web/contents/bizpbanc-ongoing.do"

CATALOG = [
    ("kstartup", "K-Startup 지원사업 공고 · 통합공고 사업 소개", "창업진흥원 · 공공데이터 15125364",
     "① 내용 조사 — 같은 주제의 최근 공고·정부 사업 규모", "키 " + KEY_ENV, "kstartup"),
    ("law", "법령·행정규칙·자치법규 조문", "법제처 국가법령정보 · 법령 조회 서버",
     "① 원고 근거 찾기 · ⑤ⓒ 근거 대조(`cite` 가 자동 조회)", "키 없어도 공용 한도 · GONGMUN_LAW_OC", "law"),
]


class Unavailable(Exception):
    """닿지 못했다·키가 없다 — 「없다」와 구별한다."""


# ── 공공데이터 포털 ────────────────────────────────────────────────
def service_key():
    k = (os.environ.get(KEY_ENV) or "").strip()
    if not k and os.name == "nt":                 # setx 로 넣고 아직 새 창을 안 연 경우
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = (winreg.QueryValueEx(h, KEY_ENV)[0] or "").strip()
        except OSError:
            k = ""
    return k


def _get(url, params, key):
    q = urllib.parse.urlencode([(k, v) for k, v in params if v not in (None, "")])
    # ★ 포털의 인증키는 「인코딩」판(%가 든 것)과 「디코딩」판이 있다. 인코딩판을 다시 인코딩하면 401 이다.
    sk = key if "%" in key else urllib.parse.quote(key, safe="")
    full = "%s?serviceKey=%s&%s" % (url, sk, q)
    req = urllib.request.Request(full, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise Unavailable("인증키가 맞지 않거나 이 API(15125364)를 활용신청하지 않았다 — HTTP %d" % e.code)
        raise Unavailable("포털 오류 HTTP %d" % e.code)
    except (urllib.error.URLError, OSError) as e:
        raise Unavailable("포털에 닿지 못했다 — %s" % str(getattr(e, "reason", e))[:80])
    try:
        j = json.loads(body)
    except ValueError:
        m = re.search(r"<returnAuthMsg>([^<]+)|<resultMsg>([^<]+)", body)
        raise Unavailable("포털이 JSON 이 아닌 응답을 줬다 — %s" % ((m.group(1) or m.group(2)) if m else body[:80]))
    if isinstance(j, dict) and str(j.get("resultCode", "00")) not in ("00", "0", "200"):
        raise Unavailable("포털 결과 코드 %s — %s" % (j.get("resultCode"), j.get("resultMsg", "")))
    return j


def _rows(j):
    d = j.get("data") if isinstance(j, dict) else None
    if isinstance(d, dict):
        d = d.get("data")
    return d if isinstance(d, list) else []


def kstartup(q, kind="ann", region=None, since=None, open_only=True, rows=20):
    """K-Startup 조회 → (총 건수, 행 목록). 키가 없거나 닿지 못하면 Unavailable."""
    key = service_key()
    if not key:
        raise Unavailable("인증키가 없다 — 환경변수 %s (공공데이터포털에서 15125364 활용신청 뒤 사용자가 넣는다)" % KEY_ENV)
    spec = KSTARTUP[kind]
    params = [("page", 1), ("perPage", int(rows)), ("returnType", "json"), (spec["q"], q)]
    if kind == "ann":
        params += [("cond[supt_regin::LIKE]", region), ("cond[pbanc_rcpt_bgng_dt::GTE]", since),
                   ("cond[rcrt_prgs_yn::EQ]", "Y" if open_only else None)]
    j = _get(spec["url"], params, key)
    return int(j.get("totalCount") or j.get("matchCount") or 0), _rows(j)


def table(rows, kind="ann"):
    cols = KSTARTUP[kind]["cols"]
    out = ["| # | " + " | ".join(h for _, h in cols) + " |", "|---|" + "---|" * len(cols)]
    for i, r in enumerate(rows, 1):
        cells = [str(r.get(k, "") or "").replace("|", "／").replace("\n", " ").strip()[:60] for k, _ in cols]
        out.append("| %d | %s |" % (i, " | ".join(cells)))
    return "\n".join(out)


def append_research(task, title, body):
    """`_작업/1-조사.md` 끝에 조회 기록을 덧붙인다 — 언제·무엇으로 찾았는지가 남게."""
    p = os.path.join(task, "_작업", "1-조사.md")
    if not os.path.isfile(p):
        return False
    with io.open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write("\n## %s\n\n%s\n" % (title, body))
    return True


# ── 법령 조회 서버 (korean-law MCP 와 같은 서버를 HTTP 로) ─────────────
def law_url():
    u = (os.environ.get("GONGMUN_LAW_URL") or LAW_URL_DEFAULT).strip()
    if u.lower() in ("off", "0", "none", ""):
        return None
    oc = (os.environ.get("GONGMUN_LAW_OC") or "").strip()
    if oc and "oc=" not in u:
        u += ("&" if "?" in u else "?") + "oc=" + urllib.parse.quote(oc)
    return u


_LAW_CACHE = {}


def law_call(tool, args):
    """tools/call 한 번 → 본문 텍스트. 닿지 못하면 Unavailable."""
    u = law_url()
    if not u:
        raise Unavailable("법령 조회를 껐다 (GONGMUN_LAW_URL=off)")
    ck = (tool, json.dumps(args, sort_keys=True, ensure_ascii=False))
    if ck in _LAW_CACHE:
        return _LAW_CACHE[ck]
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(u, data=body, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json, text/event-stream"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as e:
        raise Unavailable("법령 서버에 닿지 못했다 — %s" % str(getattr(e, "reason", e))[:80])
    if raw.lstrip().startswith("event:") or "\ndata:" in raw:          # SSE 로 오면 마지막 data 줄
        datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
        raw = datas[-1] if datas else "{}"
    try:
        j = json.loads(raw)
    except ValueError:
        raise Unavailable("법령 서버 응답을 못 읽었다")
    if "error" in j:
        raise Unavailable("법령 서버 오류 — %s" % str(j["error"])[:80])
    txt = "\n".join(c.get("text", "") for c in (j.get("result") or {}).get("content", []) if c.get("type") == "text")
    _LAW_CACHE[ck] = txt
    return txt


def _n(s):
    return re.sub(r"[\s·ㆍ「」]", "", s or "")


def parse_search(txt, name):
    """search_law 결과 → 이름이 **정확히** 같은 첫 항목 {name, kind, mst, promul, effect, ministry} 또는 None.

    ★ 부분 매칭은 받지 않는다 — 「연구비 집행지침」이 「시험연구비 집행지침」(다른 기관)으로
      자동 폴백된다(2026-11-08 실측). 이름이 다르면 그 법령이 아니다.
    """
    if not txt or txt.startswith("[NOT_FOUND]"):
        return None
    admin = "행정규칙 검색 결과" in txt
    for m in re.finditer(r"^\s*\d+\.\s+(.+?)(?:\s+\[[^\]]*\])?\s*$((?:\n\s+-\s+.+)+)", txt, re.M):
        nm, block = m.group(1).strip(), m.group(2)
        if _n(nm) != _n(name):
            continue
        g = lambda pat: (re.search(pat, block) or [None, ""])[1]
        return {"name": nm, "admin": admin, "mst": g(r"MST:\s*(\d+)"), "lawId": g(r"법령ID:\s*(\d+)"),
                "admin_id": g(r"행정규칙일련번호:\s*(\d+)"),
                "promul": g(r"공포일:\s*(\d{8})") or g(r"발령일:\s*(\d{8})"),
                "effect": g(r"시행일:\s*(\d{8})"), "kind": g(r"구분:\s*(\S+)"),
                "ministry": g(r"소관부처:\s*(.+)")}
    return None


def law_find(name):
    return parse_search(law_call("search_law", {"query": name, "display": 20}), name)


def law_article(mst, jo):
    """조문 하나 → 줄 목록 (cite.snippet 이 항·호를 자른다)."""
    t = law_call("get_law_text", {"mst": mst, "jo": jo})
    return [l for l in t.splitlines()]


def law_annex(name, n):
    t = law_call("get_annexes", {"lawName": name, "annexNo": str(n), "knd": "1"})
    return [l for l in t.splitlines()]


def ymd(s):
    return "%d. %d. %d." % (int(s[:4]), int(s[4:6]), int(s[6:8])) if s and len(s) == 8 else (s or "")


# ── 국내 공개 API 목록 스킬의 자리 ─────────────────────────────────
def pakr_path():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # gongmun/
    home = os.path.expanduser("~")
    cands = [os.path.join(os.path.dirname(here), "public-apis-kr"),        # 같은 스킬 묶음 안의 이웃
             os.path.join(home, ".claude", "skills", "public-apis-kr"),
             os.path.join(home, ".agents", "skills", "public-apis-kr"),
             os.path.join(home, ".codex", "skills", "public-apis-kr")]
    cands += glob.glob(os.path.join(home, ".aside", "u", "*", "skills", "*", "public-apis-kr"))
    for c in cands:
        p = os.path.join(c, "bin", "pakr.mjs")
        if os.path.isfile(p):
            return p
    return None


def status(out=print, ping=False):
    key = service_key()
    out("바깥 출처 — 공문 작업에 쓰는 몫 (정본: references/ref-sources.md)")
    out("")
    for _id, name, org, when, need, cmd in CATALOG:
        out("  %-8s %s — %s" % (_id, name, org))
        out("           언제: %s" % when)
        out("           필요: %s · 명령: `%s`" % (need, cmd))
    out("")
    out("  공공데이터 인증키(%s) — %s" % (KEY_ENV, "있음" if key else
        "없음 → K-Startup 은 웹(%s)으로 연다. 키는 사용자가 환경변수로 넣는다(묻지도 받지도 않는다)" % KSTARTUP_WEB))
    u = law_url()
    out("  법령 조회 서버 — %s%s" % (re.sub(r"oc=[^&]+", "oc=***", u) if u else "꺼짐",
                                 " · 본인 키" if os.environ.get("GONGMUN_LAW_OC") else " · 공용 한도"))
    if ping and u:
        try:
            law_call("search_law", {"query": "민법", "display": 1})
            out("    ✔ 응답한다")
        except Unavailable as e:
            out("    ✗ %s — AI 는 법령 MCP 도구로, 그것도 없으면 웹(law.go.kr)으로" % e)
    p = pakr_path()
    out("  국내 공개 API 목록 스킬 — %s" % (("있음 `node \"%s\" search <낱말>` (목록 밖 API 찾기)" % p) if p else
        "없음 — 목록 밖 API 가 필요할 때만 설치를 권한다"))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "status":
        sys.exit(status(ping="--ping" in a))
    print(__doc__.strip())
    sys.exit(2)
