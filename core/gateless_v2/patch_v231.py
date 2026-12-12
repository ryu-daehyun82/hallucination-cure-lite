#!/usr/bin/env python3
"""
cure_gateless.py v2.3.1 패치 스크립트
누락된 패턴 추가 + 가중치 조정
"""
import re

FILE = "cure_gateless.py"

with open(FILE, "r") as f:
    content = f.read()

# 1. 항상 가중치 0.20 -> 0.35
content = content.replace(
    '''PatternRule(
            name="always",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])항상(?![가-힣A-Za-z0-9])'),
            weight=0.20,
            flags=["항상"]
        ),''',
    '''PatternRule(
            name="always",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])항상(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["항상"]
        ),'''
)

# 2. 결코, 완벽, 완전히, 현재, 가장, 100% 패턴 추가
# korean_num 패턴 뒤에 삽입
new_patterns = '''PatternRule(
            name="korean_num",
            regex=re.compile(r'(?:천|백|십|만|억)\\s*(?:명|개|원)'),
            weight=0.25,
            flags=["한글수치"]
        ),
        
        # === v2.3.1 추가 패턴 ===
        PatternRule(
            name="never",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])결코(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["결코"]
        ),
        PatternRule(
            name="perfect",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])(?:완벽하?게?|완전히)(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["완벽"]
        ),
        PatternRule(
            name="hundred_percent",
            regex=re.compile(r'100\\s*%'),
            weight=0.40,
            flags=["100%"]
        ),
        PatternRule(
            name="current",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])현재(?![가-힣A-Za-z0-9])'),
            weight=0.30,
            flags=["현재"]
        ),
        PatternRule(
            name="superlative",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])가장(?![가-힣A-Za-z0-9])'),
            weight=0.25,
            flags=["가장"]
        ),
        PatternRule(
            name="numeric_percent",
            regex=re.compile(r'\\d+(?:\\.\\d+)?\\s*%'),
            weight=0.25,
            flags=["수치"]
        ),
        PatternRule(
            name="numeric_time",
            regex=re.compile(r'\\d+\\s*(?:초|분|시간|일|주|달|년)'),
            weight=0.20,
            flags=["시간"]
        ),
        PatternRule(
            name="numeric_temp",
            regex=re.compile(r'\\d+\\s*도(?![가-힣])'),
            weight=0.20,
            flags=["수치"]
        ),'''

old_korean_num = '''PatternRule(
            name="korean_num",
            regex=re.compile(r'(?:천|백|십|만|억)\\s*(?:명|개|원)'),
            weight=0.25,
            flags=["한글수치"]
        ),
        
        # === 무오류/완벽 표현'''

content = content.replace(old_korean_num, new_patterns + '''
        
        # === 무오류/완벽 표현''')

# 3. 버전 표시 업데이트
content = content.replace(
    "Hallucination Cure Gate-less v2.3",
    "Hallucination Cure Gate-less v2.3.1"
)

content = content.replace(
    "v2.3 변경:",
    "v2.3.1 변경 (LOCKED):"
)

content = content.replace(
    "Hallucination Cure Gate-less v2.3 - 효과 요약",
    "Hallucination Cure Gate-less v2.3.1 - 효과 요약 (LOCKED)"
)

with open(FILE, "w") as f:
    f.write(content)

print("✅ v2.3.1 패치 완료")
print("추가된 패턴: 결코, 완벽, 완전히, 100%, 현재, 가장, 수치%, 시간, 온도")
print("수정된 가중치: 항상 0.20 -> 0.35")
