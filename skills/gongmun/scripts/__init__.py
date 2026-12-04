# -*- coding: utf-8 -*-
"""_gongmun — 공문서 작업 폴더의 메커니즘.

스킬(⓪~⑤)이 규범을 지고, 이 패키지가 **기계가 할 수 있는 것**을 진다.
작업 폴더와 함께 이동한다 — 사용자 PC 에 아무것도 설치하지 않는다.

    baton    배턴 read/write · rev · 무효화 · 복귀   (⓪ §8·§8-2)
    filing   폴더 파싱 · 라우팅 · 진도판 · 게이트 · 레퍼런스 점검  (⓪ §3·§7·§9)
    cli      python3 _gongmun/cli.py <명령>

아직 없는 것 — hwpx.py · build.py · diag.py · check.py (개선안 §10-1 5번)
"""

__all__ = ["baton", "filing"]
__version__ = "0.1"
