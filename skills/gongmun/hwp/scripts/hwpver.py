# -*- coding: utf-8 -*-
"""hwpver — 작업 폴더의 HWPX 를 읽어 「이 사용자가 어떤 한글로 문서를 저장하는가」를 알려 준다.

    python hwpver.py <폴더 또는 파일> [...] [--days 365] [--floor 2020]

한글 프로그램이 없는 곳(코워크·클라우드)에서도 돈다 — 표준 라이브러리만 쓴다. 읽기만 한다.
HWPX 의 version.xml 에는 저장한 프로그램(appVersion)과 형식 판(xmlVersion)이 적혀 있다.

  주 버전 → 제품: 10 = 한글 2018 · 11 = 2020 · 12 = 2022 · 13 = 2024 (12.30 맥 · 12.90 리눅스)
  형식 판: 1.2 = 2018·2020 초기 빌드(문단 여백을 직속으로만) · 1.4 = 2018·2020 후기 빌드 · 1.5 = 2022·2024

★ 9.1.1.5656 같은 「Windows_Unknown_Version」·PolarisOffice 는 사람이 쓰는 한글이 아니라 시스템
  내려받기·변환기가 만든 파일일 가능성이 높다 — 바닥 판 계산에서 뺀다(목록에는 보인다).
출력 끝의 「바닥 판」이 이 폴더 문서를 열 사람들 가운데 가장 낮은 판이다. 산출물은 그 판에서 열리고
같은 모양으로 보여야 한다 — 상위 판 전용 기능(catalog 의 v11 열이 빈 것)은 바닥 판이 그 판 이상일 때만.
"""
import collections
import os
import re
import sys
import time
import zipfile

YEAR = {"9": "2014~NEO", "10": "2018", "11": "2020", "12": "2022", "13": "2024"}
SYSTEM = re.compile(r"Unknown_Version|Polaris", re.I)


def read(path):
    try:
        v = zipfile.ZipFile(path).read("version.xml").decode("utf-8", "replace")
    except Exception:
        return None
    app = re.search(r'appVersion="([^"]*)"', v)
    xml = re.search(r'xmlVersion="([^"]*)"', v)
    app = app.group(1) if app else ""
    nums = re.findall(r"\d+", app)
    return {"app": app, "major": nums[0] if nums else "?", "build": ".".join(nums[:4]) if nums else "?",
            "xml": xml.group(1) if xml else "?", "system": bool(SYSTEM.search(app)) or not nums}


def main(argv):
    days, floor = 365, 11
    if "--floor" in argv:
        i = argv.index("--floor"); v = argv[i + 1]; floor = int({"2018": 10, "2020": 11, "2022": 12, "2024": 13}.get(v, v)); argv = argv[:i] + argv[i + 2:]
    if "--days" in argv:
        i = argv.index("--days"); days = int(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
    if not argv:
        print(__doc__); return 2
    since = time.time() - days * 86400
    files = []
    for a in argv:
        if os.path.isfile(a):
            files.append(a)
        for dp, dn, fs in os.walk(a):
            dn[:] = [d for d in dn if not d.startswith((".", "_to_delete"))]
            files += [os.path.join(dp, f) for f in fs if f.lower().endswith(".hwpx")]
    rows = collections.Counter(); newest = {}
    people = []
    for f in files:
        r = read(f)
        if not r:
            continue
        k = (r["major"], r["build"], r["xml"], r["system"])
        rows[k] += 1
        newest[k] = max(newest.get(k, 0), os.path.getmtime(f))
        if not r["system"] and os.path.getmtime(f) >= since:
            people.append(r)
    print("%-10s %-16s %-6s %6s  %s" % ("제품", "빌드", "형식", "문서", "최근 수정"))
    for k, n in sorted(rows.items(), key=lambda x: -x[1]):
        major, build, xml, system = k
        name = ("(시스템?) " if system else "") + "한글 " + YEAR.get(major, major)
        print("%-10s %-16s %-6s %6d  %s" % (name, build, xml, n, time.strftime("%Y-%m-%d", time.localtime(newest[k]))))
    if not people:
        print("\n최근 %d일 안에 사람이 저장한 HWPX 가 없다 — 바닥 판을 정하지 못했다. 사용자에게 한글 판을 묻는다." % days)
        return 1
    key = lambda r: (int(r["major"]) if r["major"].isdigit() else 99, r["build"])
    below = [r for r in people if r["major"].isdigit() and int(r["major"]) < floor]
    inside = [r for r in people if r not in below]
    print("\n설정 바닥 판 — 한글 %s (--floor %d · 공문 세트 기준: 2020 이상 모든 판)" % (YEAR.get(str(floor), floor), floor))
    if below:
        b = collections.Counter("%s(%s)" % (YEAR.get(r["major"], r["major"]), r["build"]) for r in below)
        print("  · 바닥 아래 판으로 저장된 문서 %d개 — %s. 다른 기관에서 받은 문서일 수 있다. 그쪽에 보낼 문서면 사용자에게 확인한다"
              % (len(below), ", ".join("%s %d개" % kv for kv in b.most_common(4))))
    if inside:
        low = min(inside, key=key)
        xmls = sorted({r["xml"] for r in inside})
        print("  · 바닥 이상에서 가장 낮은 판 — 한글 %s (빌드 %s, 형식 %s) · 형식 판 %s"
              % (YEAR.get(low["major"], low["major"]), low["build"], low["xml"], "·".join(xmls)))
        if "1.2" in xmls:
            print("  ★ 형식 1.2 를 쓰는 판이 있다 — 문단 여백을 hp:default(×2)·직속 margin 으로 읽는다. case 와 default 를 반드시 맞춘다")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
