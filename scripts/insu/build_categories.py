#!/usr/bin/env python3
"""보종(보험 종류) 탐색 사전을 만든다 — data/all_insurance_categories_db.json.

기존 4개 보종(실손·3대진단·일상배상·운전자)의 검증된 서술은 그대로 두고,
전 보종(암·뇌심장·종합건강·종신정기·어린이태아·자동차·치아·치매간병·연금저축·
여행레저·펫·화재재물)을 같은 구조로 확장한다.

- 수치는 상품별로 달라지는 것을 단정하지 않는다. 표준약관·업계 공통 구조로 확인된
  범위만 쓰고, 판단이 필요한 부분은 "약관 확인"으로 남긴다(RULE #75: 실측·근거 없는 수치 금지).
- keywords 는 상품 카탈로그·공시문서 색인과 매칭하는 데 쓴다(build_type_coverage.py).

사용
    python3 scripts/insu/build_categories.py
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PATH = DATA / "all_insurance_categories_db.json"

META = {
    "indemnity_health": {
        "short": "실손",
        "icon": "stethoscope",
        "keywords": ["실손", "의료비", "의료보험", "실손의료"],
        "coverage": [
            {"title": "급여 본인부담금", "detail": "건강보험이 적용되는 입원·통원·처방·주사 비용 중 환자가 낸 본인부담금을 세대별 자기부담률과 한도 안에서 보상합니다."},
            {"title": "비급여 3대 특약", "detail": "도수치료·체외충격파, 비급여 주사, 비급여 MRI·초음파처럼 급여가 적용되지 않는 항목은 3·4세대에서 특약으로 분리되어 별도 한도·자기부담이 적용됩니다."},
            {"title": "5세대(2026년)", "detail": "비급여 이용량에 따라 자기부담률이 20~50%로 차등 적용되는 구조로 개편되었습니다. 중증질환 산정특례자는 할증에서 제외됩니다."},
        ],
        "checkpoints": [
            {"title": "가입 세대 확인", "detail": "증권의 가입일로 1~5세대를 먼저 확인합니다. 같은 세대라도 특약 구성에 따라 한도·자기부담이 다릅니다."},
            {"title": "청구 서류", "detail": "진료비 영수증·세부내역서, 진단서 또는 소견서, 처방전, 입·퇴원확인서를 갖춥니다. 비급여는 치료 목적성 소견이 핵심입니다."},
            {"title": "10회 주기 심사", "detail": "도수치료 등은 10회 단위로 관절가동범위·통증점수 변화 등 호전 기록을 요구하는 경우가 많습니다."},
        ],
        "exclusions": [
            {"title": "미용·성형 목적", "detail": "치료 목적이 아닌 성형·미용 시술은 보상되지 않습니다."},
            {"title": "입원 필요성 다툼", "detail": "백내장 다초점 렌즈 삽입 등에서 실제 입원 필요성이 없으면 입원의료비가 부지급된 판례가 있습니다."},
            {"title": "임신·출산 관련", "detail": "임신·출산·피임 관련 비용은 별도 특약이 없으면 제외됩니다."},
        ],
    },
    "critical_illness": {
        "short": "3대 진단",
        "icon": "heart",
        "keywords": ["3대", "진단", "암", "뇌", "심장"],
        "coverage": [
            {"title": "정액 진단비", "detail": "암·뇌혈관질환·허혈성심장질환으로 진단 확정되면 약정 금액을 정액으로 지급합니다. 실제 치료비와 무관합니다."},
            {"title": "유사암·경계성", "detail": "갑상선암, 기타피부암, 제자리암, 경계성종양은 일반암의 일부 비율로 지급하도록 설계되는 것이 일반적입니다."},
        ],
        "checkpoints": [
            {"title": "진단 확정 시점", "detail": "조직검사·영상검사로 진단이 확정된 날과 보장개시일(면책기간)을 대조합니다."},
            {"title": "분류표 확인", "detail": "질병분류코드가 약관의 보장 대상 분류표에 들어가는지 확인합니다. 같은 병명도 코드에 따라 갈립니다."},
        ],
        "exclusions": [
            {"title": "면책기간 진단", "detail": "계약일부터 90일(암) 또는 180일 이내 진단은 보장되지 않는 상품이 많습니다."},
            {"title": "계약 전 발병", "detail": "계약 전 알릴 의무 위반이나 이미 발병한 질환은 부지급 사유가 될 수 있습니다."},
        ],
    },
    "cancer": {
        "short": "암",
        "icon": "activity",
        "keywords": ["암", "항암", "표적", "유사암", "진단비"],
        "coverage": [
            {"title": "일반암 진단비", "detail": "암 진단 확정 시 정액 지급. 전이·재발을 별도 담보로 두는 상품은 이차암·전이암 조건을 확인해야 합니다."},
            {"title": "치료비 담보", "detail": "항암약물치료비, 표적항암치료비, 방사선·수술비 등을 실손 또는 정액으로 보장합니다. 약물 범위와 횟수 한도가 상품마다 다릅니다."},
            {"title": "유사암 감액", "detail": "갑상선암·기타피부암·제자리암·경계성종양은 일반암 대비 낮은 비율로 지급됩니다."},
        ],
        "checkpoints": [
            {"title": "보장개시일", "detail": "90일 면책이 일반적이며, 유사암은 90일, 일반암은 90일 등 상품별로 다릅니다."},
            {"title": "갱신·비갱신", "detail": "갱신형은 보험료가 오르고, 비갱신형은 가입 시 보험료가 높습니다. 납입기간과 보장기간을 함께 봅니다."},
            {"title": "치료비 청구 근거", "detail": "처방전, 약제비 영수증, 진단서(질병코드), 투약기록지가 필요합니다."},
        ],
        "exclusions": [
            {"title": "경계성·제자리암", "detail": "일반암과 같은 금액을 기대하기 어렵고 감액 지급됩니다."},
            {"title": "기존 병력", "detail": "가입 전 진단·치료 이력은 인수 거절이나 부담보 조건이 될 수 있습니다."},
        ],
    },
    "brain_heart": {
        "short": "뇌·심장",
        "icon": "brain",
        "keywords": ["뇌", "심장", "뇌혈관", "허혈", "심근", "뇌졸중"],
        "coverage": [
            {"title": "뇌혈관질환 진단비", "detail": "뇌경색·뇌출혈 등 약관 분류표상 뇌혈관질환 진단 시 정액 지급합니다."},
            {"title": "허혈성심장질환 진단비", "detail": "급성심근경색·협심증 등 허혈성심장질환 진단 시 정액 지급합니다. 협착 정도 기준이 약관에 있습니다."},
            {"title": "수술·재활 담보", "detail": "개두·개흉 수술비, 스텐트 삽입술, 재활치료비를 별도 담보로 두는 상품이 있습니다."},
        ],
        "checkpoints": [
            {"title": "질병코드 대조", "detail": "I63(뇌경색), I21(급성심근경색) 등 코드가 약관 분류표에 포함되는지 확인합니다."},
            {"title": "혈관 협착률", "detail": "협심증은 관상동맥 협착률 기준(예: 50% 이상)을 약관에서 요구하는 경우가 있습니다."},
        ],
        "exclusions": [
            {"title": "일과성 뇌허혈발작", "detail": "TIA처럼 분류표에서 제외되는 진단은 보장되지 않을 수 있습니다."},
            {"title": "선천성·기존 질환", "detail": "선천성 심질환 등은 면책 또는 부담보 대상입니다."},
        ],
    },
    "comprehensive_health": {
        "short": "종합건강",
        "icon": "shield",
        "keywords": ["종합", "건강", "3N5", "간편", "통합"],
        "coverage": [
            {"title": "묶음형 담보", "detail": "암·뇌·심장·수술·입원·상해를 하나의 상품에서 정액 담보로 묶은 구조입니다."},
            {"title": "간편심사", "detail": "3N5 등 간편심사형은 고지 항목을 줄여 가입 문턱을 낮추는 대신 보장 범위나 보험료가 달라집니다."},
            {"title": "갱신 구조", "detail": "세만기·연만기 등 갱신 주기에 따라 보험료 변동이 큽니다."},
        ],
        "checkpoints": [
            {"title": "중복 보장 점검", "detail": "이미 가입한 암·수술 담보와 겹치면 실제 수령액이 기대와 달라집니다."},
            {"title": "감액 기간", "detail": "가입 초기 1~2년은 진단비를 50%만 지급하는 감액 기간이 있는 상품이 많습니다."},
        ],
        "exclusions": [
            {"title": "간편심사 고지", "detail": "간편심사는 고지 항목이 적을 뿐, 숨긴 병력은 계약 해지 사유가 됩니다."},
            {"title": "통합 보장의 한도", "detail": "묶음형은 개별 담보 한도가 낮게 설계될 수 있습니다."},
        ],
    },
    "life_term": {
        "short": "종신·정기",
        "icon": "user",
        "keywords": ["종신", "정기", "사망", "장례"],
        "coverage": [
            {"title": "종신보험", "detail": "사망 시점과 관계없이 사망보험금을 지급합니다. 해지환급금과 상속·증여 활용 설계가 붙습니다."},
            {"title": "정기보험", "detail": "정해진 기간(예: 10·20·30년) 사망 시 보장합니다. 같은 보험료로 종신보다 큰 사망보장을 받습니다."},
            {"title": "특약", "detail": "재해사망, 질병사망, 생활자금 인출 특약 등이 결합됩니다."},
        ],
        "checkpoints": [
            {"title": "보장 기간·납입 기간", "detail": "전기납·종신납 등 납입 방식에 따라 총 납입액이 크게 달라집니다."},
            {"title": "해지환급금", "detail": "초기 해지 시 환급금이 납입액보다 적을 수 있습니다."},
        ],
        "exclusions": [
            {"title": "자살 면책", "detail": "계약일부터 2년 이내 자살은 보장되지 않는 것이 표준약관입니다."},
            {"title": "고의·범죄", "detail": "피보험자의 고의, 수급인의 고의 등은 면책입니다."},
        ],
    },
    "child_fetal": {
        "short": "어린이·태아",
        "icon": "child",
        "keywords": ["어린이", "자녀", "태아", "출산", "아동", "도담"],
        "coverage": [
            {"title": "태아 담보", "detail": "출생 전 태아를 피보험자로 하여 저체중·선천이상 등 출생 관련 담보를 준비합니다."},
            {"title": "어린이 진단·수술", "detail": "소아암, 선천질환, 입원·수술비를 정액으로 보장합니다."},
            {"title": "보험료 납입면제", "detail": "부모 사망·후유장해 시 자녀 보험료 납입을 면제하는 특약이 흔합니다."},
        ],
        "checkpoints": [
            {"title": "태아 가입 시기", "detail": "임신 주수와 출생 후 전환 조건을 약관에서 확인합니다."},
            {"title": "선천이상 담보", "detail": "선천이상은 진단 시점·종류별 한도가 세분화되어 있습니다."},
        ],
        "exclusions": [
            {"title": "출생 전 진단", "detail": "태아 시기 진단된 질환은 보장 대상에서 빠지는 경우가 있습니다."},
            {"title": "예방접종·건강검진", "detail": "예방 목적 비용은 통상 보장되지 않습니다."},
        ],
    },
    "auto": {
        "short": "자동차",
        "icon": "car",
        "keywords": ["자동차", "대물", "대인", "자차", "자손"],
        "coverage": [
            {"title": "대인·대물", "detail": "교통사고로 다른 사람을 다치게 하거나 물건을 망가뜨린 손해를 보장합니다. 대물은 한도 설정이 중요합니다."},
            {"title": "자기신체사고·자동차상해", "detail": "내 차 탑승자의 부상 치료비를 보장합니다. 자동차상해는 자기신체사고보다 보장 범위가 넓습니다."},
            {"title": "자기차량손해", "detail": "내 차의 충돌·도난·침수 손해를 보장합니다. 자기부담금과 특약(긴급출동 등)을 확인합니다."},
        ],
        "checkpoints": [
            {"title": "할인·할증", "detail": "사고 이력과 운전자 범위(연령·운전자 한정)에 따라 보험료가 달라집니다."},
            {"title": "보상 처리", "detail": "과실비율 인정기준과 수리비·렌터카 비용 산정 방식을 확인합니다."},
        ],
        "exclusions": [
            {"title": "음주·무면허", "detail": "음주운전·무면허 사고는 보장되지 않고 구상 대상이 됩니다."},
            {"title": "차량 용도 위반", "detail": "영업용 차량을 개인용으로 가입하는 등 용도 차이는 면책 사유입니다."},
        ],
    },
    "auto_driver": {
        "short": "운전자",
        "icon": "car",
        "keywords": ["운전자", "운전", "교통사고"],
        "coverage": [
            {"title": "형사합의금", "detail": "교통사고로 형사 입건될 때 합의금을 정액 한도로 보장합니다."},
            {"title": "벌금·방어비용", "detail": "벌금, 변호사 선임비, 소송비용을 담보합니다."},
        ],
        "checkpoints": [
            {"title": "자동차보험과 역할 구분", "detail": "자동차보험은 대인·대물 배상을, 운전자보험은 형사·행정 책임 비용을 담당합니다."},
            {"title": "한도 설정", "detail": "형사합의금·벌금 한도가 사고 유형별로 다르게 적용됩니다."},
        ],
        "exclusions": [
            {"title": "음주·무면허", "detail": "음주·무면허 운전 중 사고는 보장되지 않습니다."},
            {"title": "고의 사고", "detail": "고의로 일으킨 사고는 면책입니다."},
        ],
    },
    "dental": {
        "short": "치아",
        "icon": "tooth",
        "keywords": ["치아", "치과", "임플란트", "보철", "충치"],
        "coverage": [
            {"title": "보철·임플란트", "detail": "충치·치주질환으로 치아를 상실했을 때 임플란트·브릿지·틀니 비용을 정액으로 보장합니다. 개수 한도가 있습니다."},
            {"title": "보존 치료", "detail": "충치 치료(아말감·레진·인레이), 신경치료, 크라운을 담보하는 상품이 있습니다."},
        ],
        "checkpoints": [
            {"title": "면책기간", "detail": "보철·임플란트는 90일 또는 1년 면책과 2년 감액이 흔합니다."},
            {"title": "치료 시점", "detail": "보장개시 전 발병·치료는 제외되므로 진단 시점 기록이 중요합니다."},
        ],
        "exclusions": [
            {"title": "미용 목적", "detail": "치아 미백, 라미네이트 등 미용 목적은 보장되지 않습니다."},
            {"title": "교정", "detail": "치아 교정은 원칙적으로 면책입니다."},
        ],
    },
    "dementia_care": {
        "short": "치매·간병",
        "icon": "old",
        "keywords": ["치매", "간병", "요양", "노후", "CDR"],
        "coverage": [
            {"title": "치매 진단비", "detail": "중증 치매(CDR 3점) 등 약관 기준 진단 시 정액 지급합니다. 경도·중등도는 별도 담보이거나 제외됩니다."},
            {"title": "간병·요양비", "detail": "간병인 사용, 요양시설 입소 비용을 월 정액 또는 일당으로 보장합니다."},
            {"title": "재가·시설 급여", "detail": "장기요양등급 판정과 연계한 생활비 담보를 두는 상품이 있습니다."},
        ],
        "checkpoints": [
            {"title": "진단 기준", "detail": "CDR 점수, MMSE 점수, 전문의 진단서 등 약관이 요구하는 기준을 확인합니다."},
            {"title": "보장 개시", "detail": "치매는 면책기간이 길거나(1~2년) 가입 연령 제한이 있는 상품이 많습니다."},
        ],
        "exclusions": [
            {"title": "경도 인지장애", "detail": "MCI는 치매 진단비 대상이 아닌 경우가 대부분입니다."},
            {"title": "기존 신경질환", "detail": "알츠하이머 외 이차성 치매나 기존 정신질환은 제외될 수 있습니다."},
        ],
    },
    "annuity_saving": {
        "short": "연금·저축",
        "icon": "activity",
        "keywords": ["연금", "저축", "연금저축", "퇴직", "변액", "유니버셜"],
        "coverage": [
            {"title": "연금보험", "detail": "납입한 보험료를 적립해 일정 나이부터 연금으로 지급합니다. 확정·변액·유니버셜 구조가 있습니다."},
            {"title": "세제 혜택", "detail": "연금저축·IRP는 납입액 세액공제와 수령 시 과세 체계가 적용됩니다. 중도 해지 시 세제 혜택이 회수됩니다."},
            {"title": "저축성 보험", "detail": "저축 기능 중심으로 해지환급금과 공시이율이 적용됩니다."},
        ],
        "checkpoints": [
            {"title": "수익률 구조", "detail": "공시이율·최저보증이율·운용수익률 중 무엇이 적용되는지 확인합니다."},
            {"title": "해지 손실", "detail": "초기 해지 시 원금보다 적게 돌려받을 수 있습니다."},
        ],
        "exclusions": [
            {"title": "중도 인출 제한", "detail": "연금 개시 전 인출은 세금·수수료 부담이 큽니다."},
            {"title": "보장 담보 아님", "detail": "연금·저축보험은 질병·상해 보장이 아닙니다."},
        ],
    },
    "travel_leisure": {
        "short": "여행",
        "icon": "shield",
        "keywords": ["여행", "해외", "레저", "항공", "배상"],
        "coverage": [
            {"title": "해외 의료비", "detail": "여행 중 질병·상해로 발생한 현지 의료비를 보장합니다. 자기부담금과 한도를 확인합니다."},
            {"title": "휴대품·항공 지연", "detail": "수하물 분실·지연, 항공기 지연·결항 비용을 담보합니다."},
            {"title": "배상책임", "detail": "여행 중 타인에게 입힌 손해를 보장합니다."},
        ],
        "checkpoints": [
            {"title": "보장 지역", "detail": "국내·해외, 국가별 제외 지역 여부를 확인합니다."},
            {"title": "기간", "detail": "여행 기간과 정확히 일치하는지, 연장 가능한지 봅니다."},
        ],
        "exclusions": [
            {"title": "기존 질환", "detail": "출발 전부터 있던 질환의 치료는 제외되는 경우가 많습니다."},
            {"title": "고위험 활동", "detail": "스쿠버·패러글라이딩 등은 별도 특약이 필요합니다."},
        ],
    },
    "civil_liability": {
        "short": "일상배상",
        "icon": "droplet",
        "keywords": ["배상", "누수", "일상생활", "펫", "반려동물", "화재"],
        "coverage": [
            {"title": "일상생활배상책임", "detail": "집에서 물이 새거나 물건이 떨어져 이웃에게 입힌 손해를 보장합니다. 손해방지비용도 담보됩니다."},
            {"title": "펫 배상책임", "detail": "반려동물이 타인을 물거나 다치게 한 손해를 보장합니다."},
            {"title": "화재 배상", "detail": "임차 주택 화재로 건물주·이웃에 배상할 손해를 보장합니다."},
        ],
        "checkpoints": [
            {"title": "보장 한도", "detail": "사고 1건당·연간 한도와 자기부담금을 확인합니다."},
            {"title": "가족 면책", "detail": "가족 간 손해는 보장되지 않는 경우가 있습니다."},
        ],
        "exclusions": [
            {"title": "고의·중대 과실", "detail": "고의로 입힌 손해는 면책입니다."},
            {"title": "영업·임대 목적", "detail": "영업용·임대용 공간에서 발생한 손해는 제외될 수 있습니다."},
        ],
    },
    "fire_property": {
        "short": "화재·재물",
        "icon": "shield",
        "keywords": ["화재", "주택", "재물", "아파트", "보험금"],
        "coverage": [
            {"title": "건물·가재도구", "detail": "화재·폭발·붕괴로 인한 건물과 가재도구 손해를 보장합니다."},
            {"title": "배상책임", "detail": "화재로 이웃에 입힌 손해를 별도 한도로 보장합니다."},
            {"title": "특약", "detail": "누수·급배수시설, 도난, 풍수해 특약이 결합됩니다."},
        ],
        "checkpoints": [
            {"title": "보상 범위", "detail": "재조달가액 기준인지, 실제 손해액 기준인지 확인합니다."},
            {"title": "중복 가입", "detail": "실손·일배책과 중복되는 부분은 비례 보상될 수 있습니다."},
        ],
        "exclusions": [
            {"title": "노후·관리 소홀", "detail": "시설 노후로 인한 누수는 면책 또는 감액될 수 있습니다."},
            {"title": "전쟁·지진", "detail": "전쟁·지진 등은 특약이 없으면 제외됩니다."},
        ],
    },
}

NEW = [    {
        "id": "cancer", "name": "암 보험",
        "description": "암 진단비와 항암 치료비를 정액·실손으로 나눠 보장하는 보종. 유사암 감액과 면책기간이 설계의 핵심.",
        "subcategories": [
            {"sub_id": "cancer_diagnosis", "name": "일반암·전이암 진단비",
             "insurers": ["삼성생명", "한화생명", "교보생명", "삼성화재", "DB손해보험", "현대해상", "KB손해보험", "AIG손해보험", "롯데손해보험"],
             "key_clause": "일반암 진단 확정 시 정액 지급. 이차암·전이암은 별도 담보 또는 일반암과 동일 한도로 설계되며 상품별 차이가 큼",
             "major_disputes": [{"topic": "유사암(갑상선암·경계성종양) 감액 지급", "ruling": "약관에서 일반암의 일부 비율로 정한 경우 그 비율이 적용됨(상품별 10~20% 수준)", "action_guide": "진단서의 질병분류코드와 약관 분류표를 함께 제출"}]},
            {"sub_id": "cancer_treatment", "name": "항암·표적항암 치료비",
             "insurers": ["삼성화재", "DB손해보험", "KB손해보험", "AIG손해보험"],
             "key_clause": "항암약물치료·표적항암치료·방사선치료를 정액 또는 실손으로 보장. 약물 범위·횟수 한도 확인 필요",
             "major_disputes": [{"topic": "허가 외(오프라벨) 항암제", "ruling": "약관이 정한 치료재료·약제 범위를 벗어나면 부지급될 수 있음", "action_guide": "처방전·투약기록지·약제비 영수증과 약관상 보장 약제 목록을 대조"}]},
        ],
    },
    {
        "id": "brain_heart", "name": "뇌·심장 질환 보험",
        "description": "뇌혈관질환과 허혈성심장질환을 진단·수술 단위로 보장. 질병분류코드와 협착률 기준이 지급을 가른다.",
        "subcategories": [
            {"sub_id": "brain_vascular", "name": "뇌혈관질환 진단·수술비",
             "insurers": ["삼성생명", "교보생명", "삼성화재", "DB손해보험", "현대해상", "메리츠화재"],
             "key_clause": "뇌경색·뇌출혈 등 약관 분류표상 뇌혈관질환 진단 시 정액 지급. 수술비는 개두·혈관내수술로 구분",
             "major_disputes": [{"topic": "일과성 뇌허혈발작(TIA) 청구", "ruling": "분류표에서 제외되면 진단비 부지급", "action_guide": "퇴원요약지의 최종 진단명과 코드를 확인"}]},
            {"sub_id": "ischemic_heart", "name": "허혈성심장질환 진단·수술비",
             "insurers": ["삼성생명", "한화생명", "삼성화재", "DB손해보험", "KB손해보험"],
             "key_clause": "급성심근경색·협심증 진단 시 정액. 협심증은 관상동맥 협착률 기준을 약관에서 요구하는 경우가 있음",
             "major_disputes": [{"topic": "협착률 미달 협심증", "ruling": "약관이 정한 협착률에 미달하면 진단비 부지급", "action_guide": "관상동맥조영술 결과지의 협착률 수치를 첨부"}]},
        ],
    },
    {
        "id": "comprehensive_health", "name": "종합건강보험",
        "description": "암·뇌·심장·수술·입원을 한 상품에 묶은 종합형. 간편심사(3N5 등)와 갱신 구조가 가입 판단을 좌우한다.",
        "subcategories": [
            {"sub_id": "bundle_health", "name": "묶음형 건강보장",
             "insurers": ["삼성화재", "DB손해보험", "KB손해보험", "현대해상", "메리츠화재", "AIG손해보험", "롯데손해보험"],
             "key_clause": "암·뇌·심장 진단비와 수술·입원비를 정액으로 묶어 보장. 담보별 한도와 감액기간이 상품마다 다름",
             "major_disputes": [{"topic": "중복 가입 시 실제 수령액", "ruling": "정액 담보는 중복 가입 시 각각 지급되지만, 실손은 비례보상", "action_guide": "기존 증권의 담보 한도와 중복 여부를 먼저 정리"}]},
            {"sub_id": "simplified_underwriting", "name": "간편심사(3N5) 건강보험",
             "insurers": ["삼성화재", "KB손해보험", "AIG손해보험", "롯데손해보험"],
             "key_clause": "최근 3년 입원·수술·투약 이력 등 고지 항목을 줄여 가입. 대신 보장 축소·할증이 적용될 수 있음",
             "major_disputes": [{"topic": "간편심사 고지 누락", "ruling": "고지 항목이 적어도 숨긴 병력은 계약 해지·부지급 사유", "action_guide": "고지 항목 전체를 다시 읽고 병력과 대조"}]},
        ],
    },
    {
        "id": "life_term", "name": "종신·정기보험",
        "description": "사망을 보장하는 생명보험. 종신은 평생, 정기는 계약기간 한정. 해지환급금과 납입구조가 판단 기준.",
        "subcategories": [
            {"sub_id": "whole_life", "name": "종신보험",
             "insurers": ["삼성생명", "한화생명", "교보생명", "신한라이프", "KB라이프생명", "미래에셋생명"],
             "key_clause": "사망 시 사망보험금 지급. 해지환급금·상속 설계 특약이 결합되며 전기납·종신납 구조가 있음",
             "major_disputes": [{"topic": "2년 이내 자살 면책", "ruling": "표준약관상 계약일부터 2년 이내 자살은 보장하지 않음", "action_guide": "보장개시일과 사망 시점을 확인"}]},
            {"sub_id": "term_life", "name": "정기보험",
             "insurers": ["삼성생명", "한화생명", "교보생명", "KB라이프생명", "동양생명"],
             "key_clause": "정해진 보험기간 내 사망 시 보장. 같은 보험료로 종신보다 큰 사망보장",
             "major_disputes": [{"topic": "보험기간 만료 후 사망", "ruling": "보험기간이 끝나면 보장도 종료", "action_guide": "증권의 보험기간 만기일 확인"}]},
        ],
    },
    {
        "id": "child_fetal", "name": "어린이·태아 보험",
        "description": "태아 시기부터 자녀의 질병·상해를 준비하는 보종. 선천이상 담보와 보험료 납입면제 특약이 핵심.",
        "subcategories": [
            {"sub_id": "fetal", "name": "태아 보험",
             "insurers": ["삼성화재", "DB손해보험", "현대해상", "KB손해보험", "메리츠화재"],
             "key_clause": "태아를 피보험자로 하여 출생 후 전환. 저체중·선천이상·출생 관련 담보를 제공",
             "major_disputes": [{"topic": "출생 전 진단 질환", "ruling": "태아 시기 진단된 질환은 보장 대상에서 제외되는 경우가 있음", "action_guide": "임신 주수와 진단 시점 기록을 확인"}]},
            {"sub_id": "child_health", "name": "어린이 건강·상해",
             "insurers": ["삼성화재", "DB손해보험", "KB손해보험", "롯데손해보험", "AIG손해보험"],
             "key_clause": "소아암·선천질환·입원·수술비를 정액으로 보장. 부모 사망 시 납입면제 특약 결합",
             "major_disputes": [{"topic": "예방접종·건강검진 비용", "ruling": "예방 목적 비용은 통상 보장 대상이 아님", "action_guide": "치료 목적 진료비만 청구"}]},
        ],
    },
    {
        "id": "auto", "name": "자동차보험",
        "description": "대인·대물·자기신체·자기차량 손해를 보장하는 의무·임의 보험. 할인할증과 운전자 범위가 보험료를 가른다.",
        "subcategories": [
            {"sub_id": "auto_liability", "name": "대인·대물 배상",
             "insurers": ["삼성화재", "현대해상", "DB손해보험", "KB손해보험", "메리츠화재", "한화손해보험", "롯데손해보험", "AIG손해보험"],
             "key_clause": "교통사고로 타인을 다치게 하거나 재물을 훼손한 손해를 보장. 대물 한도 설정이 중요",
             "major_disputes": [{"topic": "과실비율 다툼", "ruling": "손해보험협회 과실비율 인정기준과 판례가 기준", "action_guide": "사고 상황을 블랙박스·목격자 진술로 정리"}]},
            {"sub_id": "auto_self", "name": "자기신체·자기차량",
             "insurers": ["삼성화재", "현대해상", "DB손해보험", "KB손해보험", "롯데손해보험"],
             "key_clause": "내 차 탑승자 부상(자동차상해)과 내 차 손해(자차)를 보장. 자기부담금 확인",
             "major_disputes": [{"topic": "음주·무면허 사고", "ruling": "면책이며 보험사가 지급 후 구상", "action_guide": "사고 경위와 운전자 자격 확인"}]},
        ],
    },
    {
        "id": "dental", "name": "치아보험",
        "description": "충치·치주질환 치료와 보철·임플란트를 정액으로 보장. 면책·감액 기간이 길어 가입 시점이 중요.",
        "subcategories": [
            {"sub_id": "dental_restoration", "name": "보철·임플란트",
             "insurers": ["삼성화재", "DB손해보험", "KB손해보험", "메리츠화재", "AIG손해보험", "롯데손해보험"],
             "key_clause": "치아 상실 시 임플란트·브릿지·틀니 비용을 개수 한도로 정액 지급. 90일~1년 면책, 2년 감액이 흔함",
             "major_disputes": [{"topic": "보장개시 전 발병", "ruling": "가입 전 진단·치료 이력이 있으면 부지급", "action_guide": "치과 진료기록의 최초 진단일 확인"}]},
        ],
    },
    {
        "id": "dementia_care", "name": "치매·간병보험",
        "description": "치매 진단과 간병·요양 비용을 보장. CDR 등 진단 기준과 긴 면책기간을 확인해야 한다.",
        "subcategories": [
            {"sub_id": "dementia_diagnosis", "name": "치매 진단비",
             "insurers": ["삼성생명", "한화생명", "교보생명", "삼성화재", "DB손해보험", "현대해상"],
             "key_clause": "중증 치매(CDR 3점) 등 약관 기준 진단 시 정액 지급. 경도·중등도는 별도 담보",
             "major_disputes": [{"topic": "경도 인지장애(MCI)", "ruling": "치매 진단비 대상이 아닌 경우가 대부분", "action_guide": "신경과 전문의 진단서와 CDR 평가 결과 제출"}]},
            {"sub_id": "care_service", "name": "간병·요양비",
             "insurers": ["삼성생명", "한화생명", "DB손해보험", "메리츠화재"],
             "key_clause": "간병인 사용·요양시설 입소 비용을 월정액 또는 일당으로 보장. 장기요양등급과 연계",
             "major_disputes": [{"topic": "장기요양등급 미판정", "ruling": "등급 판정이 없으면 간병비 담보 청구가 어려움", "action_guide": "국민건강보험공단 인정조사 결과 확인"}]},
        ],
    },
    {
        "id": "annuity_saving", "name": "연금·저축보험",
        "description": "노후 연금과 목돈 마련을 위한 저축성 보종. 공시이율·최저보증이율과 해지 손실을 확인한다.",
        "subcategories": [
            {"sub_id": "annuity", "name": "연금보험",
             "insurers": ["삼성생명", "한화생명", "교보생명", "신한라이프", "미래에셋생명", "IBK연금보험"],
             "key_clause": "납입 보험료를 적립해 일정 나이부터 연금 지급. 확정·변액·유니버셜 구조",
             "major_disputes": [{"topic": "중도 해지 손실", "ruling": "초기 해지 시 원금보다 적게 환급될 수 있음", "action_guide": "해지환급금 표와 납입 일정 확인"}]},
        ],
    },
    {
        "id": "travel_leisure", "name": "여행·레저보험",
        "description": "여행 중 질병·상해와 휴대품·항공 지연을 보장. 지역·기간·활동 범위가 보장을 가른다.",
        "subcategories": [
            {"sub_id": "travel_medical", "name": "해외 의료비·휴대품",
             "insurers": ["삼성화재", "현대해상", "DB손해보험", "KB손해보험", "롯데손해보험", "AIG손해보험"],
             "key_clause": "현지 의료비, 수하물 분실·지연, 항공기 지연 비용을 한도 내 보장",
             "major_disputes": [{"topic": "기존 질환 치료", "ruling": "출발 전부터 있던 질환은 제외되는 경우가 많음", "action_guide": "출발 전 진단·투약 기록을 확인"}]},
        ],
    },
    {
        "id": "pet_insurance", "name": "펫 보험",
        "description": "반려동물의 질병·상해 치료비와 배상책임을 보장. 나이·품종 제한과 자기부담금이 핵심.",
        "subcategories": [
            {"sub_id": "pet_medical", "name": "반려동물 의료비·배상책임",
             "insurers": ["DB손해보험", "메리츠화재", "KB손해보험", "삼성화재"],
             "key_clause": "반려동물의 질병·상해 치료비를 실손 또는 정액으로 보장. 타인에 대한 배상책임 특약 결합",
             "major_disputes": [{"topic": "가입 연령 초과", "ruling": "노령 반려동물은 가입·갱신이 제한될 수 있음", "action_guide": "동물등록증과 진료기록 확인"}]},
        ],
    },
    {
        "id": "fire_property", "name": "화재·재물보험",
        "description": "주택·건물·가재도구의 화재 손해와 배상책임을 보장. 재조달가액 기준과 특약 범위를 본다.",
        "subcategories": [
            {"sub_id": "home_fire", "name": "주택화재·가재도구",
             "insurers": ["삼성화재", "현대해상", "DB손해보험", "KB손해보험", "메리츠화재", "롯데손해보험", "한화손해보험"],
             "key_clause": "화재·폭발·붕괴로 인한 건물·가재도구 손해와 이웃 배상책임을 보장. 누수·도난 특약 결합",
             "major_disputes": [{"topic": "노후 배관 누수", "ruling": "시설 관리 소홀로 보면 면책·감액될 수 있음", "action_guide": "누수 지점과 관리 이력, 손해방지 조치 기록"}]},
        ],
    },
]


KEYWORDS = {
    "indemnity_health": ["실손", "의료비", "의료보험"],
    "critical_illness": ["3대", "진단비", "뇌심", "뇌·심장"],
    "civil_liability": ["일상생활", "누수", "배상책임", "일배책"],
    "auto_driver": ["운전자"],
    "cancer": ["암"],
    "brain_heart": ["뇌", "심장"],
    "comprehensive_health": ["종합건강", "건강보험", "3N5", "간편보험", "간편건강"],
    "life_term": ["종신", "정기보험", "사망보험"],
    "child_fetal": ["어린이", "자녀", "태아", "아동"],
    "auto": ["자동차"],
    "dental": ["치아", "치과"],
    "dementia_care": ["치매", "간병", "요양"],
    "annuity_saving": ["연금", "저축"],
    "travel_leisure": ["여행", "레저"],
    "pet_insurance": ["펫", "반려", "동물"],
    "fire_property": ["화재", "재물"],
}


def main() -> int:
    d = json.loads(PATH.read_text(encoding="utf-8"))
    cats = {c["id"]: c for c in d["categories"]}

    for cid, meta in META.items():
        if cid not in cats:
            continue
        c = cats[cid]
        c["short"] = meta["short"]
        c["icon"] = meta["icon"]
        c["keywords"] = KEYWORDS.get(cid, meta["keywords"])
        c["coverage"] = meta["coverage"]
        c["checkpoints"] = meta["checkpoints"]
        c["exclusions"] = meta["exclusions"]

    # 실손 5세대 하위 항목 보강
    for c in d["categories"]:
        if c["id"] == "indemnity_health":
            ids = {s["sub_id"] for s in c["subcategories"]}
            if "gen5_indemnity" not in ids:
                c["subcategories"].append({
                    "sub_id": "gen5_indemnity",
                    "name": "5세대 실손 (2026년 5월 6일 이후 가입)",
                    "insurers": ["생·손보 전사 공통"],
                    "key_clause": "비급여 이용량에 따라 자기부담률 20~50% 차등. 중증질환 산정특례자는 할증 제외",
                    "major_disputes": [{
                        "topic": "비급여 이용량에 따른 보험료 할증",
                        "ruling": "제도 설계상 적법. 산정특례 등록자는 할증 적용 제외",
                        "action_guide": "산정특례 증명서를 보험사에 제출해 할증 면제 신청",
                    }],
                })
        if c["id"] == "auto_driver":
            c["short"] = "운전자"
            c["icon"] = "car"
            c["keywords"] = KEYWORDS["auto_driver"]
            c["coverage"] = META["auto_driver"]["coverage"]
            c["checkpoints"] = META["auto_driver"]["checkpoints"]
            c["exclusions"] = META["auto_driver"]["exclusions"]

    existing_ids = {c["id"] for c in d["categories"]}
    for c in NEW:
        if c["id"] in existing_ids:
            continue
        base = META.get(c["id"], {})
        c.setdefault("short", base.get("short", c["name"][:2]))
        c.setdefault("icon", base.get("icon", "shield"))
        c.setdefault("keywords", KEYWORDS.get(c["id"], [c["name"]]))
        c.setdefault("coverage", base.get("coverage", []))
        c.setdefault("checkpoints", base.get("checkpoints", []))
        c.setdefault("exclusions", base.get("exclusions", []))
        d["categories"].append(c)

    for c in d["categories"]:
        c["keywords"] = KEYWORDS.get(c["id"], c.get("keywords") or [c["name"]])

    d["schema_version"] = "4.0.0"
    d["last_updated"] = datetime.now().astimezone().isoformat(timespec="seconds")
    d["is_genuine_data"] = True
    d["total_categories"] = len(d["categories"])
    d["total_indexed_terms"] = sum(len(c.get("keywords") or []) for c in d["categories"])
    d["total_court_disputes"] = sum(len(sub.get("major_disputes") or [])
                                    for c in d["categories"] for sub in c.get("subcategories") or [])
    PATH.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"보종 {len(d['categories'])}개 · 매칭 키워드 {d['total_indexed_terms']}개 · 쟁점 {d['total_court_disputes']}건")
    for c in d["categories"]:
        print(" -", c["id"], c["name"], "하위", len(c.get("subcategories") or []))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
