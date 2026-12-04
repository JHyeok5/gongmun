# -*- coding: utf-8 -*-
"""`.skill` 묶기 — 플러그인 저장소의 `skills/<이름>/` 을 claude.ai·Aside 에 올릴 `.skill` 로 묶는다 (3.0).

    python3 tools/pack.py <출력 폴더> [--words <낱말 파일>]

★ 3.0 부터 원본 소스는 이 저장소다. PC 의 작업 폴더에서 묶지 않는다 — 여기서 묶어 내려보낸다.
★ `--words` — 한 줄에 낱말 하나(기관·사업·사람 이름)가 든 파일. 그 낱말이 묶음 안에 있으면 묶지 않는다.
  낱말 파일은 저장소에 두지 않는다(그 목록이 곧 유출이다). 주지 않으면 이름 검사 없이 구조 검사만 한다.
"""
import io
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(os.path.dirname(HERE), "skills")
sys.path.insert(0, os.path.join(SKILLS, "gongmun", "scripts"))
import skillpack  # noqa: E402


def main(argv):
    a = argv[1:]
    words = []
    if "--words" in a:
        i = a.index("--words")
        with io.open(a[i + 1], encoding="utf-8") as f:
            words = [w.strip() for w in f if w.strip() and not w.startswith("#")]
        del a[i:i + 2]
    if len(a) != 1:
        print(__doc__)
        return 2
    out = os.path.abspath(a[0])
    bad = 0
    for name in skillpack.names(SKILLS):
        src = os.path.join(SKILLS, name)
        items = skillpack.collect(src)
        errs = skillpack.audit(src, items, strict=(name == skillpack.MAIN))
        if words:
            errs += ["기관 고유값 — %s" % h for h in skillpack.leaks(items, words)]
        ver = skillpack.version_of(os.path.join(SKILLS, skillpack.MAIN))
        if errs:
            bad += 1
            print("❌ %s — 묶지 않는다" % name)
            for e in errs:
                print("   %s" % e)
            continue
        zp = os.path.join(out, "%s-%s.skill" % (name, ver))
        size = skillpack.build(items, zp)
        print("✔ %s — 파일 %d개 · %.1f MB%s" % (os.path.basename(zp), len(items), size / 1048576.0,
                                             "" if words else " · 이름 검사 없음(--words 없음)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
