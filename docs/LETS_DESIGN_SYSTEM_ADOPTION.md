# 렛츠 패밀리 디자인시스템 적용

신규 화면은 [`Lets Design System`](https://github.com/pyw31337/lets/blob/main/docs/LETS_DESIGN_SYSTEM.md) v1.1.0을 기준으로 한다. 공통 CSS/JS는 `lets/css/lets-design-system.css`, `lets/js/lets-design-system.js`, 토큰은 `lets/tokens/lets-design-tokens.json`을 사용한다. 기존 완성 화면은 회귀 위험이 있는 경우 예외 문서에 사유와 폐기일을 남긴다.

## 회사명·심볼 병기 규칙 (2026-12-22, 필수)

- 화면에 나오는 모든 보험사명은 심볼이나 로고와 함께 쓴다. 표 머리글, 비교 칸, 문장 속 회사명, 버튼도 같다.
- 구현은 `LI.insBrand(이름)`(심볼+이름) 하나만 쓴다. 목록 행은 바로 앞에 `LI.logoHTML` 로고가 있으면 이름만 써도 된다. 회사명을 `esc(p.in)` 로 바로 찍지 않는다.
- 심볼 파일이 없는 회사는 첫 글자 모노그램으로 대신한다. 다른 회사 로고나 임의로 그린 로고는 쓰지 않는다.
- 예외: 그림을 넣을 수 없는 `<option>`, `title`·`aria-label`·메타 태그.
- `tests/test_product_points.py` 의 `BrandRule` 이 이름만 찍는 코드를 검사한다.

## 강조·비교 표시 규칙 (2026-12-22)

- 핵심 문구는 노란 형광펜 `<mark class="hl">`(데이터에서는 `==글==`, `LI.hl` 이 바꾼다). 한 문장에 한두 곳만 쓴다.
- 비교표는 모두 같은 항목을 위에 한 번만 모으고, 표에는 다른 항목만 남긴다. 가장 유리한 값은 형광펜, 가장 불리하거나 대부분 있는데 못 찾은 값은 빨간 글씨 `.pd-cmp__no`.
- '있음' 대신 금액을 쓴다. 금액이 원문에 없으면 없다고 쓰고 지어내지 않는다.
- 보관 중인 PDF와 서비스 안에서 열리는 원문은 `data-view` 를 붙여 모달로 연다(RULE #74).
