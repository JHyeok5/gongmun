# -*- coding:utf-8 -*-
"""미리보기 — 한글이 그린 실제 화면을 이미지로 뽑는다 (③ §7-2 · 2026-09-19 신설).

    python preview.py "<문서>.hwpx" [쪽번호 ...] [--dpi 130] [--all]

★★ 원본을 절대 건드리지 않는다. 이것이 이 스크립트의 존재 이유다.
   한글 COM 으로 HWPX 를 열어 PDF 로 SaveAs 했더니 **원본 HWPX 까지 다시 저장된 적이 있다.**
   2026-09-19 관측 — linesegarray 0→391개 · 표 높이 10,023→13,487 · 190,191→197,499 B.
   (2026-10-11 두 판 재현 시험에서는 재현되지 않았다 — 사본 원칙은 그대로 지킨다. ⑥ 렌더는 hwp/scripts/hwpcheck.ps1)
   그래서 여기서는 **임시 폴더에 사본을 만들어 사본만** 변환하고,
   끝나면 원본 해시를 다시 재서 한 바이트도 안 바뀐 것을 확인한다.

왜 필요한가 — 서식은 구조로 보장되지만 **치수·쪽 경계·넘침은 보장되지 않는다**(② §5 끝).
그동안 이 자리를 「사용자가 한글에서 열어 확인해 주세요」로 넘겼다. 이제 먼저 보고 판단한다.

언제 쓰나 — ③ §7-2 의 판정표를 따른다. **구조가 바뀌었으면 본다. 값만 바뀌었으면 건너뛴다.**
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

import _enc  # 한글 인코딩 고정 — subprocess 호출에 **_enc.RUN 을 붙인다

HERE = os.path.dirname(os.path.abspath(__file__))
PS1 = os.path.join(HERE, "hwp_convert_hancom.ps1")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def to_pdf(src_copy, out_pdf):
    """한글 COM 으로 PDF 를 뽑는다 — 넘기는 것은 반드시 **사본**이어야 한다."""
    if not os.path.isfile(PS1):
        return False, "hwp_convert_hancom.ps1 이 없다"
    script = open(PS1, encoding="utf-8").read().replace(
        '$hwp.SaveAs($tout, "HWPX", "")', '$hwp.SaveAs($tout, "PDF", "")')
    if '"PDF"' not in script:
        return False, "hwp_convert_hancom.ps1 의 저장 줄이 바뀌어 PDF 로 바꿀 자리를 못 찾았다"
    tmp_ps1 = os.path.join(tempfile.mkdtemp(), "to_pdf.ps1")
    with open(tmp_ps1, "w", encoding="utf-8") as f:
        f.write(script)
    for exe in ("pwsh", "powershell"):
        try:
            r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass",
                                "-File", tmp_ps1, "-InputPath", src_copy,
                                "-OutputPath", out_pdf],
                               env=_enc.env(), timeout=180, **_enc.RUN)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        if os.path.isfile(out_pdf):
            return True, "ok"
        return False, (r.stderr or r.stdout or "").strip()[:300]
    return False, "PowerShell 을 못 찾았다"


def render(pdf, pages, dpi, outdir, stem):
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf          # 옛 이름
        except ImportError:
            return [], "pymupdf 가 없다 — PDF 는 만들었으니 그것을 열어 본다"
    doc = pymupdf.open(pdf)
    want = pages if pages else range(doc.page_count)
    made = []
    for i in want:
        if not (0 <= i < doc.page_count):
            continue
        png = os.path.join(outdir, "%s_p%d.png" % (stem, i + 1))
        doc[i].get_pixmap(dpi=dpi).save(png)
        made.append(png)
    return made, "쪽수 %d" % doc.page_count


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    src = os.path.abspath(argv[0])
    if not os.path.isfile(src):
        print("파일이 없다: %s" % src)
        return 2
    dpi = 130
    pages, want_all = [], False
    rest = argv[1:]
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--dpi" and i + 1 < len(rest):
            dpi = int(rest[i + 1]); i += 2; continue
        if a == "--all":
            want_all = True; i += 1; continue
        if a.isdigit():
            pages.append(int(a) - 1)
        i += 1
    if want_all:
        pages = []

    before = sha(src)
    work = tempfile.mkdtemp(prefix="gm_preview_")
    stem = os.path.splitext(os.path.basename(src))[0][:24]
    copy = os.path.join(work, "사본.hwpx")
    shutil.copy2(src, copy)                       # ★ 사본만 넘긴다
    pdf = os.path.join(work, stem + ".pdf")

    ok, msg = to_pdf(copy, pdf)
    after = sha(src)
    if before != after:
        print("⛔ 원본이 바뀌었다 — 즉시 멈춘다. 백업에서 되돌린다")
        return 1
    if not ok:
        print("미리보기 실패 — %s" % msg)
        print("  한글이 실행 중이면 닫고 다시 시도한다")
        return 1

    made, note = render(pdf, pages, dpi, work, stem)
    print("원본 해시 %s — 변환 전후 동일 ✔" % before[:12])
    print("PDF  %s (%s)" % (pdf, note))
    for p in made:
        print("이미지 %s" % p)
    if not made:
        print("  이미지는 못 만들었다 — 위 PDF 를 연다")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
