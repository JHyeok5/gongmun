# -*- coding: utf-8 -*-
"""쓰던 폴더의 **이름만** 읽어 라벨 체계를 알아낸다 (3.0 · 설계안 「라벨 체계가 이미 있는 폴더를 고르면」).

    cli.py survey "<쓰던 폴더>"                    폴더·파일 이름을 훑어 라벨 규칙 초안 · 결재본 후보를 보인다
    cli.py survey "<쓰던 폴더>" --adopt [--apply]   그 규칙을 **이 작업 폴더**의 `_설정.md` §3 에 적는다

★ 쓰던 폴더는 바꾸지 않는다 — 파일을 열지도 옮기지도 않고 이름과 고친 시각만 본다. 그 폴더를 작업 폴더로 고르면
  첫 준비(`init`)가 이 결과로 라벨 체계를 물려받는다.
★ 엔진이 아는 것은 개념이다 — 순번 · 문서명 · 사업 · 날짜 · 결재 상태(전/뒤). 이름에서 그 요소를 찾아 형식으로 적는다.
  상태 낱말이 결재 전인지 뒤인지는 흔한 낱말만 짐작하고, 모르면 묻는다.
"""
import _enc  # noqa: F401  — 한글 인코딩 고정 (진입점마다 맨 먼저)
import io
import os
import re
from collections import Counter

DOC_EXT = (".hwpx", ".hwp", ".pdf", ".docx", ".doc")
AFTER = {"기결재", "완료", "결재완료", "결재", "종결", "시행", "완결", "승인", "결재됨", "발송", "시행완료", "종료", "끝"}
BEFORE = {"미결재", "진행", "진행중", "작성중", "기안", "대기", "예정", "준비", "준비중", "작성", "검토", "검토중", "상신", "초안"}
_SKIP = ("$RECYCLE.BIN", "node_modules", "__pycache__", "System Volume Information")
_DATE = r"(?:\d{8}|\d{6}|\d{4}[-.]\d{2}[-.]\d{2})"
_OPEN, _CLOSE = "[(（【", "])）】"


def shape(name):
    """폴더 이름 하나 → (형식, {요소: 값}) 또는 (None, {}) — 결재 상태 꼬리가 있어야 결재 건 후보다."""
    s = name.strip()
    got, pre, post = {}, "", ""
    m = re.match(r"^(.*?)(\s*)([\[\(（【])([^\[\]()（）【】]{1,24})([\]\)）】])$", s)
    if not m:
        return None, {}
    body, gap, o, inner, c = m.groups()
    parts = inner.split()
    if len(parts) == 1:
        got["결재상태"] = parts[0]
        post = "%s%s{결재상태}%s" % (gap, o, c)
    elif len(parts) == 2:
        got["사업명"], got["결재상태"] = parts
        post = "%s%s{사업명} {결재상태}%s" % (gap, o, c)
    else:
        return None, {}
    m = re.match(r"^(\d{1,3}(?:-\d{1,2})*)([._\-)]\s*|\s+)(.+)$", body)
    if m and not re.match(r"^%s$" % _DATE, m.group(1)):
        got["순번"] = m.group(1)
        pre = "{순번}" + m.group(2)
        body = m.group(3)
    m = re.match(r"^(%s)([_\-\s.]+)(.+)$" % _DATE, body)
    if m:
        got["날짜"] = m.group(1)
        pre += "{날짜}" + m.group(2)
        body = m.group(3)
    else:
        m = re.match(r"^(.+?)([_\-\s.]+)(%s)$" % _DATE, body)
        if m:
            got["날짜"] = m.group(3)
            post = m.group(2) + "{날짜}" + post
            body = m.group(1)
    if not body.strip():
        return None, {}
    got["문서명"] = body.strip()
    return pre + "{문서명}" + post, got


def scan(folder, depth=6, limit=30000):
    """[(상대 경로 조각들, 문서 파일 이름들)] — 이름만. 깊이·개수에 한도를 둔다."""
    top = os.path.abspath(folder)
    out, n, partial = [], 0, False
    for r, ds, fs in os.walk(top):
        ds[:] = sorted(d for d in ds if not d.startswith((".", "~$")) and d not in _SKIP)
        rel = os.path.relpath(r, top)
        parts = [] if rel == "." else rel.split(os.sep)
        if len(parts) >= depth:
            ds[:] = []
        docs = [f for f in fs if f.lower().endswith(DOC_EXT) and not f.startswith("~$")]
        if parts:
            out.append((parts, docs))
        n += 1 + len(fs)
        if n > limit:
            partial = True
            break
    return out, partial


def _kind(fname):
    b = os.path.splitext(fname)[0]
    if re.match(r"^(공문|시행문|기안문|기안)", b):
        return "공문"
    if "결과" in b:
        return "결과보고"
    if "계획" in b:
        return "계획(안)"
    return "그 밖"


def read(folder):
    """쓰던 폴더를 읽은 결과 — 형식 후보 · 낱말 · 놓인 깊이 · 결재본 후보."""
    rows, partial = scan(folder)
    tpl, by_tpl, depth_of = Counter(), {}, Counter()
    for parts, docs in rows:
        t, got = shape(parts[-1])
        if t is None:
            continue
        tpl[t] += 1
        by_tpl.setdefault(t, []).append((parts, docs, got))
    res = {"folder": os.path.abspath(folder), "partial": partial, "dirs": len(rows), "cands": sum(tpl.values()),
           "templates": tpl.most_common(4), "template": None, "words": None, "unknown": [], "states": [],
           "depths": [], "picks": [], "examples": [], "hit": 0, "projects": []}
    if not tpl:
        return res
    best, hit = tpl.most_common(1)[0]
    res["template"], res["hit"] = best, hit
    items = by_tpl[best]
    st = Counter(g["결재상태"] for _p, _d, g in items)
    res["states"] = st.most_common(6)
    res["projects"] = [w for w, _n in Counter(g["사업명"] for _p, _d, g in items if g.get("사업명")).most_common()]
    after = [w for w, _n in st.most_common() if w in AFTER]
    before = [w for w, _n in st.most_common() if w in BEFORE]
    res["unknown"] = [w for w, _n in st.most_common() if w not in AFTER and w not in BEFORE]
    if after and before:
        res["words"] = (before[0], after[0])
    for parts, _d, _g in items:
        depth_of[len(parts) + 1] += 1                       # 쓰던 폴더를 1단계로 센다
    res["depths"] = sorted(depth_of.items())
    res["examples"] = ["/".join(p) for p, _d, _g in items[:4]]
    # 결재본 후보 — 결재 뒤로 읽히는 건에서 `.hwpx`·`.hwp` 를 최근 순으로, 종류를 섞어 10건
    cands = []
    for parts, docs, g in items:
        if res["words"] and g["결재상태"] != res["words"][1]:
            continue
        for f in docs:
            if not f.lower().endswith((".hwpx", ".hwp")):
                continue
            p = os.path.join(res["folder"], *(parts + [f]))
            try:
                mt = os.path.getmtime(p)
            except OSError:
                mt = 0
            cands.append((mt, _kind(f), p, g.get("문서명", "")))
    cands.sort(reverse=True)
    picks, used = [], Counter()
    for want in ("공문", "계획(안)", "결과보고", "그 밖") * 4:
        for c in cands:
            if c[1] == want and c not in picks:
                picks.append(c)
                used[want] += 1
                break
        if len(picks) >= 10:
            break
    res["picks"] = picks
    return res


def labels_write(root, template, words, example=None, day=None):
    """이 작업 폴더의 `_설정.md` §3 에 라벨 형식·낱말을 적는다 → 경로."""
    import datetime
    import filing
    import practice
    path = filing.settings_path(root)
    if not path or not os.path.isfile(path):
        raise IOError("`_설정.md` 가 없다 — 작업 폴더를 먼저 세운다(`setup --check`)")
    if filing.Labels(template, words).error:
        raise ValueError(filing.Labels(template, words).error)
    day = day or datetime.date.today().isoformat()
    raw = io.open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if raw.count("\r\n") > raw.count("\n") / 2 else "\n"
    text = raw.replace("\r\n", "\n")
    block = "```\n%s%s\n```\n\n| 어휘 | 값 |\n|---|---|\n| 결재 전 | `%s` |\n| 결재 뒤 | `%s` |\n" % (
        template, ("        " + example) if example else "", words[0], words[1])
    m = re.search(r"^(##\s*3\.[^\n]*\n)(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if m:
        body = m.group(2)
        body = re.sub(r"^[^\n]*\{문서명\}[^\n]*\{결재상태\}[^\n]*\n", "", body, flags=re.M)      # 앞 형식 줄
        body = re.sub(r"^\|\s*결재\s*[전뒤]\s*\|[^\n]*\n", "", body, flags=re.M)                # 앞 낱말 줄
        body = re.sub(r"```\n```\n\n?", "", body)                                             # 비게 된 울타리
        body = re.sub(r"^\|\s*결재상태\s*\|[^\n]*\n",                                          # 옛 낱말 줄 — 새 낱말로
                      "| 결재상태 | `%s`(결재 전) `%s`(결재 뒤) — 이 둘뿐이다 |\n" % (words[0], words[1]), body, flags=re.M)
        text = text[:m.start(2)] + "\n" + block + "\n" + body.lstrip("\n") + text[m.end(2):]
    else:
        text = text.rstrip("\n") + "\n\n## 3. 폴더 라벨\n\n" + block
    text = practice._log_change(text, "폴더 라벨 형식 — %s · 결재 전 `%s` · 결재 뒤 `%s`" % (template, words[0], words[1]),
                                "쓰던 폴더의 이름에서 읽음(`survey`)", day)
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", nl))
    return path


def run(root, args, out=print):
    import filing
    a = list(args)
    apply, adopt = "--apply" in a, "--adopt" in a
    words_arg = None
    if "--words" in a:
        i = a.index("--words")
        words_arg = tuple(a[i + 1:i + 3])
        del a[i:i + 3]
    a = [x for x in a if x not in ("--apply", "--adopt")]
    if len(a) != 1:
        out(__doc__.split("★")[0].rstrip())
        out("    … --words <결재 전 낱말> <결재 뒤 낱말>   상태 낱말을 사람이 정할 때")
        return 2
    folder = os.path.abspath(os.path.expanduser(a[0]))
    if not os.path.isdir(folder):
        out("그런 폴더가 없다: %s" % folder)
        return 2
    if filing.is_root(folder):
        out("이 스킬의 작업 폴더다(`_설정.md` 가 있다) — 읽을 것이 아니라 그대로 연결한다: `root \"%s\" --apply`" % folder)
        return 0
    r = read(folder)
    out("쓰던 폴더 — %s" % r["folder"])
    out("  폴더 %d곳의 이름을 읽었다%s · 파일은 열지 않았다" % (r["dirs"], " (많아서 일부만)" if r["partial"] else ""))
    if not r["template"]:
        out("")
        out("라벨 체계가 읽히지 않는다 — 이름 끝에 결재 상태를 적은 폴더(`…[완료]` · `…(진행)` 꼴)가 없다")
        out("  체계 없이 쌓인 폴더로 본다: 라벨은 기본 형식(`%s`)을 쓰고, 결재본은 사용자가 고른 것을 `bring` 으로 들인다" % filing.LABEL_DEFAULT)
        return 0
    share = r["hit"] / float(r["cands"])
    out("")
    out("라벨 규칙 초안 — %s" % r["template"])
    out("  이 꼴인 폴더 %d곳 중 %d곳(%d%%)%s" % (r["cands"], r["hit"], round(share * 100),
                                         "" if share >= 0.8 else "  ← 꼴이 갈린다. 아래 다른 꼴을 보고 사용자에게 묻는다"))
    for t, n in r["templates"][1:]:
        out("    다른 꼴 %d곳 — %s" % (n, t))
    for e in r["examples"]:
        out("    예  %s" % e)
    out("  상태 낱말 — %s" % " · ".join("%s %d" % x for x in r["states"]))
    words = words_arg if (words_arg and len(words_arg) == 2) else r["words"]
    ask = []
    if words:
        out("    결재 전 = `%s` · 결재 뒤 = `%s`%s" % (words[0], words[1], "" if words_arg else "  (흔한 낱말로 짐작 — 사용자에게 확인한다)"))
    else:
        ask.append("상태 낱말 중 어느 것이 결재 전이고 어느 것이 결재 뒤인가 — %s" % " · ".join(w for w, _n in r["states"]))
    if r["unknown"] and not words_arg:
        ask.append("뜻을 모르는 상태 낱말 — %s (결재 전·뒤 가운데 어느 쪽인가 · 결재 건이 아닌 폴더인가)" % " · ".join(r["unknown"][:5]))
    if share < 0.8:
        ask.append("꼴이 갈린 폴더가 있다 — 최근에 쓰는 꼴이 위 초안이 맞는가")
    out("  결재 건이 놓인 깊이(쓰던 폴더가 1단계) — %s" % " · ".join("%d단계 %d곳" % x for x in r["depths"]))
    deep = [d for d, _n in r["depths"] if d > filing.TASK_DEPTH_MAX]
    if deep:
        ask.append("결재 건이 %d단계에 놓인 곳이 있다 — 새 작업 폴더는 5단계까지다(사업 아래 분류 한 층). 어느 층을 폴더 이름으로 합칠지 정한다" % max(deep))
    if "{사업명}" not in r["template"]:
        out("  ⓘ 이름에 사업이 없다 — 사업은 폴더 층(사업 폴더)으로 가른다")
    if "{순번}" not in r["template"]:
        out("  ⓘ 이름에 순번이 없다 — 편철 순서는 날짜·이름 순이 된다")
    if r["picks"]:
        out("")
        out("결재본 후보 %d건 — 최근 것을 종류를 섞어 골랐다(10건 안팎 · 종류마다 3건 이상을 권한다). 사용자가 고른 것만 `bring` 으로 복사한다:" % len(r["picks"]))
        for _mt, kind, p, title in r["picks"]:
            out("    [%s] %s%s" % (kind, os.path.relpath(p, r["folder"]), "  ← 구형 .hwp — `.hwpx` 로 바꿔서" if p.lower().endswith(".hwp") else ""))
    else:
        out("")
        out("결재본 후보를 못 찾았다 — 결재 뒤로 읽히는 폴더에 `.hwpx`·`.hwp` 가 없다. 사용자가 결재본을 내려받아 넣는다")
    if ask:
        out("")
        out("? 물어볼 것 %d개 — 모아서 한 번에 묻는다:" % len(ask))
        for q in ask:
            out("   · %s" % q)
    out("")
    if not adopt:
        out("다음 — 사용자 확인 뒤 이 규칙을 새 작업 폴더에 적는다: `survey \"%s\" --adopt --apply`%s" % (
            a[0], "" if words else " --words <결재 전> <결재 뒤>"))
        out("  쓰던 폴더는 그대로 둔다 — 새 작업 폴더가 같은 라벨 체계를 쓴다")
        return 0
    if not words:
        out("❌ 상태 낱말을 못 정했다 — `--words <결재 전 낱말> <결재 뒤 낱말>` 로 준다")
        return 2
    L = filing.Labels(r["template"], words)
    if L.error:
        out("❌ 이 형식은 못 쓴다 — %s" % L.error)
        return 2
    if not filing.is_root(root):
        out("❌ 적을 작업 폴더가 없다 — 새 작업 폴더를 먼저 세운다(`root \"<새 폴더>\" --apply` · `setup --check`)")
        return 1
    ex = L.make("3", "운영 계획(안)", "○○사업", "기결재", date="250312")
    out("적을 것 — `%s` §3: 형식 `%s` · 결재 전 `%s` · 결재 뒤 `%s`  (예 %s)" % (
        os.path.basename(filing.settings_path(root)), r["template"], words[0], words[1], ex))
    if not apply:
        out("미리보기다 — 적으려면 `--apply`")
        return 0
    try:
        labels_write(root, r["template"], words, example=ex)
    except (IOError, ValueError) as e:
        out("❌ %s" % e)
        return 1
    filing.use_labels(root)
    out("✔ 적었다 — 이 작업 폴더의 새 과업은 이 형식으로 지어진다(`prepare` · `bring` · 결재 전환)")
    return 0
