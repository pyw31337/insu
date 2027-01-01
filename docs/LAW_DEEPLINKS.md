# 렛츠인슈 → 렛츠로(법률) 판례·법안 딥링크

렛츠인슈가 이미 들고 있는 법제처 판례(`precSeq`)와 국회 의안번호(`bill_no`)가 렛츠로(law)
원장에도 있을 때, 공식 원문 링크(law.go.kr · likms.assembly.go.kr) **옆에** 렛츠로 캐노니컬
링크를 함께 붙인다.

- 판례: `https://pyw31337.github.io/law/cases.html?t=prec&id=<precSeq>&y=<결정연도>`
- 법안: `https://pyw31337.github.io/law/bills.html?no=<의안번호>`

## 구조

| 파일 | 역할 |
|---|---|
| `scripts/insu/law_links.py` | URL 템플릿·검증 지도 조회(`LawLinks`). 지도에 없으면 `None`. 사건번호 가드 포함 |
| `scripts/insu/build_law_links.py` | 렛츠인슈 후보(판례 33·분쟁 판례 244·시나리오 판례 6 / 법안 40)를 렛츠로 원장과 대조해 `data/law_entity_links.json` 생성 |
| `data/law_entity_links.json` | 검증 지도(커밋됨). 렛츠로 라이브 원장 기준 — 2026-12-30: 판례 276/276, 법안 40/40 |
| `scripts/insu/build_v3_bundle.py` | `data.js` 빌드 때 `law_url` 을 붙임(판례·법안 피드, 분쟁 스토리·하이라이트, 청구 시나리오 근거 판례, 상품 상세 사례) |
| `tests/test_law_links.py` | 지도 무결성·URL 형식·공식 원문 링크 보존 회귀 테스트 |

## 화면

- `market.html` 피드, `index.html` 브리프, `situations.html` 판례·분쟁 탐색기,
  `shared.js` 청구 시나리오의 근거 판례, `js/product.js` 상품 상세 사례에서
  원문 링크 옆에 **렛츠로** 링크가 보인다.

## 갱신

수집기가 새 판례·법안을 교차 링크(`data/insu_live_intel.json`)에 추가하면:

```bash
python3 scripts/insu/build_law_links.py        # 렛츠로 라이브 원장과 재대조
python3 scripts/insu/build_v3_bundle.py        # data.js 재생성
```

교차 링크 목록은 최신 40건 창이라 시간이 지나면 옛 항목이 밀려난다. 지도를 새로 만들면
`tests/fixtures/law_links_source_snapshot.json`도 그 시점의 `law_crosslinks`(판례 `source_id`→`case_number`,
법안 `bill_no`→`bill_name`)로 함께 갱신한다 — `tests/test_law_links.py`가 현재 창과 이 스냅샷의 합집합으로
지도 항목의 출처를 검증한다.

로컬 체크아웃으로 검증하려면 `--law-dir ../law`. 현재 지도가 최신인지만 보려면 `--check`.
렛츠로 원장에 없는 항목은 지도에 넣지 않으므로 외부 원문 링크만 남는다(깨진 내부 링크 없음).
