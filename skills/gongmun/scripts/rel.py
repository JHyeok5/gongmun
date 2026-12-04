# -*- coding: utf-8 -*-
"""검사 ⑲ — 「1. 관련」 표기가 과업 폴더 안에서 갈렸는가 (③ §3-2).

파일 하나로는 못 잡는다. 폴더 단위로 돈다.

`gongmun-3-inspect` 스킬 본문의 코드를 **그대로** 옮긴 것이다. 출력 문구를 바꾸지 않았다 —
`cli.py gate` 가 이 출력을 읽어 통과를 판정하기 때문이다 (개선안 §8-2).

    python3 "${SKILL_DIR}/scripts/rel.py" "<과업 또는 사업 폴더>"
"""

# rel.py — python3 rel.py "…/1. 중간 평가 계획(안)[△△사업 기결재]/.."
import _enc  # 한글 인코딩 고정 (진입점마다 맨 먼저)
import sys, os, re, zipfile
from collections import defaultdict
from lxml import etree
HP="http://www.hancom.co.kr/hwpml/2011/paragraph"; Q=lambda t:"{%s}%s"%(HP,t)
SPECIAL={"fwSpace":"　","nbSpace":" ","tab":"\t","lineBreak":"\n"}
def txt(t):
    o=[t.text or ""]
    for c in t: o.append(SPECIAL.get(etree.QName(c).localname,"")); o.append(c.tail or "")
    return "".join(o)
reg=defaultdict(set)
for root,_,fs in os.walk(sys.argv[1]):
    if "레퍼런스" in root: continue
    for f in fs:
        if not (f.startswith("공문 ") and f.endswith(".hwpx")): continue
        s=etree.fromstring(zipfile.ZipFile(os.path.join(root,f)).read("Contents/section0.xml"))
        for p in s.iter(Q("p")):
            v=re.sub(r'[\s　]+',' ',"".join(txt(y) for y in p.iter(Q("t")))).strip()
            if not re.match(r'^[가-힣]\.\s', v): continue
            if not re.search(r'\(\s*20\d\d\.', v): continue          # 근거 인용 줄만
            key=re.sub(r'[^가-힣A-Za-z0-9]','', re.sub(r'\(.*?\)|[-–]\s*\d*','',v))[-20:]
            reg[key].add(v[:100])
bad=0
for k,vs in sorted(reg.items()):
    if len(vs)>1:
        bad+=1; print("⑲ ❌ 같은 근거인데 표기가 갈림")
        for x in sorted(vs): print("      %s"%x)
print("⑲ 불일치 %d건"%bad)
