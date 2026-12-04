# -*- coding: utf-8 -*-
"""배치 대조 — 빌드가 만든 것이 **과업 폴더에 실제로 놓였는가** (2026-08-17 사고 대응).

    python3 "${SKILL_DIR}/scripts/placed.py" [작업 루트]

## 왜 있나

2026-08-17 실측 — 「△△사업 2기 / 5. 모집 계획(안)」은 8/16 빌드가 정상으로 끝났고
`4-편집로그.md` 에 크기·sha 까지 남았는데, **과업 폴더에는 8/14 복제원이 그대로 있었다.**
붙임 문단이 157개여야 하는데 46개였다. 결재 직전까지 아무도 몰랐다.

막지 못한 이유는 하나다 — **검사·대조·게이트가 전부 「빌드가 만든 파일」을 봤고,
「폴더에 놓인 파일」은 아무도 안 봤다.** 폴더에는 같은 이름의 복제원이 있어서
「파일이 있다 = 됐다」가 성립해 버렸다.

이 스크립트는 그 하나만 본다. 배턴의 `4-편집로그.md` 가 적은 sha 와
과업 폴더 파일의 sha 를 맞대어 본다.

## 읽는 법

    일치      로그가 말한 그 파일이 폴더에 있다
    어긋남    폴더 파일이 로그와 다르다 — ① 재빌드 후 로그를 안 갱신했거나
              ② 한글에서 열어 저장했거나 ③ **배치가 안 된 것**이다. ③이면 다시 빌드한다
    파일없음  산출물 자체가 없다

`_구/` 의 복제원과 md5 가 같으면 ③이 확실하다 — 그 경우를 따로 찍는다.
"""
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import hashlib
import os
import re
import sys

LOG = "4-편집로그.md"
ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{16})`", re.M)


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()[:16]


def _md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def clone_pool(work):
    """**복제원으로 볼 파일만** 고른다 (절대경로 목록).

    ★★ 2026-08-24 정정 — 그 전까지 `_구/` **안 파일 전체**와 md5 를 맞댔다.
      그런데 ④ §7-2 는 사용자 손질본을 `_작업/_구/` 에 백업하라고 **지시한다.**
      그러면 폴더의 산출물이 **자기 백업과 맞아떨어져** 「복제원 그대로 — 배치 안 됨」으로
      판정된다. **스킬 지시를 따르면 게이트가 막히는** 자리였다 (2026-08-24 실측).

      이제 둘 중 하나로 좁힌다 —
        ① `4-편집.py` 의 `BUILDS` 에 적힌 `source=` (정본. 그것이 곧 복제원이다)
        ② 못 읽으면 `_구/` 안에서 **이름에 「복제원」이 든 것만**
    """
    ku = os.path.join(work, "_구")
    edit = os.path.join(work, "4-편집.py")
    if os.path.isfile(edit):
        try:
            with open(edit, encoding="utf-8") as f:
                src = f.read()
            hits = re.findall(r'source\s*=\s*["\']([^"\']+)["\']', src)
            task = os.path.dirname(os.path.abspath(work))
            got = [os.path.join(task, h) for h in hits]
            got = [p for p in got if os.path.isfile(p)]
            if got:
                return got
        except OSError:
            pass
    if not os.path.isdir(ku):
        return []
    return [os.path.join(ku, x) for x in os.listdir(ku)
            if "복제원" in x and os.path.isfile(os.path.join(ku, x))]


def _is_clone(f_, work):
    """산출물이 **복제원 그대로**인가 — 배치가 안 된 것이다."""
    pool = clone_pool(work)
    if not pool:
        return False
    mine = _md5(f_)
    return any(_md5(p) == mine for p in pool)


def check_task(task, work=None):
    """과업 하나만 본다. `[(상태, 산출물, 로그크기, 실제크기, 복제원과동일)]`.

    게이트(`filing.gate_4_편집`)가 이것을 부른다 — 흐름이 끝날 때마다 저절로 걸리게 하려고
    명령이 아니라 **함수**로 뺐다 (2026-08-17 사용자 지시: 「내가 대조하는 게 아니라
    워크플로우가 돌고 나면 검사돼야 한다」).
    """
    work = work or os.path.join(task, "_작업")
    log = os.path.join(work, LOG)
    if not os.path.isfile(log):
        return []
    with open(log, encoding="utf-8") as f:
        txt = f.read()
    ku, out = os.path.join(work, "_구"), []
    for m in ROW.finditer(txt):
        name = m.group(2).strip()
        if "…" in name or "산출물" in name:
            out.append(("이름줄임", name, 0, 0, False)); continue
        exp, sha = int(m.group(3).replace(",", "")), m.group(4)
        f_ = os.path.join(task, name)
        if not os.path.isfile(f_):
            out.append(("파일없음", name, exp, 0, False)); continue
        if _sha(f_) == sha:
            out.append(("일치", name, exp, os.path.getsize(f_), False)); continue
        clone = _is_clone(f_, work)
        out.append(("어긋남", name, exp, os.path.getsize(f_), clone))
    return out


def _logs(root):
    """과업별로 **읽어야 할 로그 한 장**을 고른다 — 현행 `_작업/` 이 회수본을 이긴다.

    ★ 2026-08-18 실측 — 예전 `scan` 은 배턴 보관소가 있으면 **그쪽만** 보고(break) 끝냈다.
      배턴이 두 벌로 갈라진 과업에서 어제 회수본(rev 3)을 읽고 오늘 현행(rev 12)을 무시해
      **6건 중 3건을 헛경보**로 냈다. 헛경보가 절반이면 사람이 검사를 안 믿게 되고,
      그 틈에 진짜 미배치가 묻힌다. 그래서 둘 다 훑고 현행을 우선한다.
    """
    barn = os.path.join(root, "공문서 작업 세트", "_보관", "배턴")
    abarn = os.path.abspath(barn)
    picked = {}
    for base, live in ((barn, False), (root, True)):
        if not os.path.isdir(base):
            continue
        for dp, dns, fns in os.walk(base):
            if live and os.path.abspath(dp).startswith(abarn):
                continue                      # 루트를 훑을 때 보관소를 두 번 읽지 않는다
            if "_to_delete" in dp or LOG not in fns:
                continue
            rel = os.path.relpath(dp, base)
            rel = rel[:-len(os.sep + "_작업")] if rel.endswith(os.sep + "_작업") else rel
            if live or rel not in picked:
                picked[rel] = dp
    return picked


def divergent(task, work=None):
    """폴더 산출물이 로그와 다른데 **`_구/` 복제원도 아닌** 것 — 사람이 손댄 판일 수 있다.

    `[(산출물, 실제크기, 로그크기, 시각힌트)]`. 빈 목록이면 재빌드해도 잃을 것이 없다.

    ★ 판정 근거를 **시각이 아니라 정체**로 잡는다 (2026-08-18, 두 번째 시도).
      첫 시안은 「파일이 로그보다 새로우면 멈춘다」였는데 **그 자리에서 뚫렸다** —
      손질본을 백업에서 `cp -p` 로 되돌리자 mtime 이 옛것으로 붙어 로그보다 낡아 보였고,
      방어벽이 그냥 통과시켜 손질본을 두 번째로 덮었다. 시각은 복사·동기화·시간대에
      쉽게 흔들린다. 그래서 지금은 이렇게 가른다 —

        로그의 sha 와 같다              → 정상. 진행한다
        `_구/` 복제원과 md5 가 같다      → **배치가 안 된 것**이다. 재빌드가 정답이므로 진행한다
        그 밖에 다르다                  → **멈춘다.** 무엇이 다른지는 `textdiff` 가 답한다

      「모르면 멈춘다」 쪽으로 기울였다 — 헛경보는 `--force` 한 번이지만
      덮어쓴 손질은 되돌릴 수 없다.
    """
    work = work or os.path.join(task, "_작업")
    log = os.path.join(work, LOG)
    if not os.path.isfile(log):
        return []
    lm = os.path.getmtime(log)
    with open(log, encoding="utf-8") as f:
        txt = f.read()
    ku, out = os.path.join(work, "_구"), []
    for m in ROW.finditer(txt):
        name = m.group(2).strip()
        if "…" in name or "산출물" in name:
            continue
        f_ = os.path.join(task, name)
        if not os.path.isfile(f_) or _sha(f_) == m.group(4):
            continue
        if _is_clone(f_, work):     # 복제원 그대로면 미배치 — 재빌드가 정답
            continue
        hint = "파일이 로그보다 새롭다" if os.path.getmtime(f_) > lm else "시각으로는 못 가린다"
        out.append((name, os.path.getsize(f_), int(m.group(3).replace(",", "")), hint))
    return out


def scan(root):
    """(상태, 과업, 산출물, 로그크기, 실제크기, 복제원과 동일?) 목록."""
    out = []
    picked = _logs(root)
    for rel in sorted(picked):
            dp = picked[rel]
            task = os.path.join(root, rel)
            with open(os.path.join(dp, LOG), encoding="utf-8") as f:
                txt = f.read()
            for m in ROW.finditer(txt):
                name = m.group(2).strip()
                if "…" in name or "산출물" in name:     # 손으로 줄여 쓴 줄은 대조 못 한다
                    out.append(("이름줄임", rel, name, 0, 0, False))
                    continue
                exp, sha = int(m.group(3).replace(",", "")), m.group(4)
                f_ = os.path.join(task, name)
                if not os.path.isfile(f_):
                    out.append(("파일없음", rel, name, exp, 0, False))
                    continue
                same = _sha(f_) == sha
                clone = (not same) and _is_clone(f_, dp)
                out.append(("일치" if same else "어긋남", rel, name, exp, os.path.getsize(f_), clone))
    return out


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    rows = scan(root)
    ok = [r for r in rows if r[0] == "일치"]
    bad = [r for r in rows if r[0] not in ("일치", "이름줄임")]
    skip = [r for r in rows if r[0] == "이름줄임"]
    print("배치 대조 — 산출물 %d건 · 일치 %d · 어긋남 %d · 대조불가 %d"
          % (len(rows), len(ok), len(bad), len(skip)))
    for st, task, name, exp, got, clone in bad:
        mark = "❌ 복제원 그대로 — 배치 안 됨" if clone else "⚠ 확인 필요"
        print("  %s [%s] %s" % (mark, st, task))
        print("       %s" % name)
        print("       로그 %s B / 실제 %s B" % (format(exp, ","), format(got, ",")))
    for st, task, name, *_ in skip:
        print("  · 대조불가(로그에 파일명이 줄여 적혀 있다) %s — %s" % (task, name))
    sys.exit(1 if any(r[5] for r in bad) else 0)
