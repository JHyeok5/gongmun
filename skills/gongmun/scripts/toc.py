"""자동 목차 — `<!-- 목차 · 자동 -->` 마커가 있는 .md 의 목차를 헤더에서 다시 만든다.

    python3 scripts/toc.py                 # SKILL.md + references/*.md 전부
    python3 scripts/toc.py --check         # 고치지 않고 어긋난 문서만 보고 (exit 1)
    python3 scripts/toc.py <파일…>          # 지정한 것만

★ 2026-09-05 까지 이 생성기는 스킬 안에 없었다 — 마커만 있고 만든 코드는 즉석 스크립트였다.
  그래서 9개 문서의 목차가 낡아 있었고(헤더 ↔ 목차 어긋남 최대 17건), 예전 판은
  **코드 펜스 안의 `# …` 줄을 헤더로 오인**해 `{과업명} 원고` `A. 공문` 같은 유령 항목을 넣었다.

규칙
  · 코드 펜스(```) 안은 헤더가 아니다
  · 첫 헤더(문서 제목)와 「목차」 헤더는 넣지 않는다
  · `#`·`##`·`###` 세 단계. 들여쓰기는 단계 − 1
  · 헤더의 `**` · 백틱은 벗긴다. `★` 는 남긴다 (원래 목차의 관행)
  · 목차 블록 = 마커 다음 줄부터 첫 `---` 줄 앞까지
"""
import _enc  # noqa: F401
import io
import os
import re
import sys

MARK = "<!-- 목차 · 자동 -->"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def _norm(s):
    s = re.sub(r"\*\*|`", "", s)
    return re.sub(r"\s+", " ", s).strip()


def headers(lines):
    out, fence = [], False
    for l in lines:
        if l.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        m = re.match(r"^(#{1,3})\s+(.*)", l)
        if m:
            out.append((len(m.group(1)), _norm(m.group(2))))
    return out


def build(lines):
    hs = headers(lines)
    if not hs:
        return []
    body = [h for h in hs[1:] if h[1] != "목차"]          # 첫 헤더 = 문서 제목
    base = min(lv for lv, _ in body) if body else 1
    return ["%s- %s" % ("  " * (lv - base), t) for lv, t in body]


def apply(path, check_only=False):
    txt = io.open(path, encoding="utf-8").read()
    if MARK not in txt:
        return None
    lines = txt.split("\n")
    mi = next(i for i, l in enumerate(lines) if MARK in l)
    # 마커 다음의 「## 목차」 줄과 빈 줄을 지나 첫 --- 까지
    j = mi + 1
    while j < len(lines) and (lines[j].startswith("## 목차") or lines[j].strip() == ""):
        j += 1
    k = j
    while k < len(lines) and not lines[k].startswith("---"):
        k += 1
    old = [l for l in lines[j:k] if l.strip()]
    new = build(lines)
    if old == new:
        return False
    if check_only:
        return True
    lines[j:k] = new + [""]
    io.open(path, "w", encoding="utf-8", newline="").write("\n".join(lines))
    return True


def main(argv):
    check = "--check" in argv
    files = [a for a in argv if not a.startswith("--")]
    if not files:
        files = [os.path.join(SKILL, "SKILL.md")] + sorted(
            os.path.join(SKILL, "references", f)
            for f in os.listdir(os.path.join(SKILL, "references")) if f.endswith(".md"))
    changed = 0
    for p in files:
        r = apply(p, check)
        if r is None:
            continue
        rel = os.path.relpath(p, SKILL)
        if r:
            changed += 1
            print(("어긋남 " if check else "갱신  ") + rel)
    if check:
        print("목차 어긋난 문서 %d" % changed)
        return 1 if changed else 0
    print("목차 갱신 %d건" % changed)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
