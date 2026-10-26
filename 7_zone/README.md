# 7. 상권 존 탐지 · 존 예산 배분

| 순서 | 실행 | 내용 |
|---|---|---|
| 1 | `python3 zone_detect.py 60 10 400` | 제주 전체 관광 업종 가게로 상권 존 탐지 (DBSCAN: 반경 60m 안 10곳 이상, 존 반경 400m 이하) |
| 2 | `python3 zone_budget.py` | 5장 동별 예산을 존 QR 가게 수 비율로 존·존 밖에 배분 |
| 3 | `python3 zone_map.py` | 지도(`out/zone_map.html`, `out/zone_map_예시.png`) |

- 입력: `QR_가게단위_매칭.csv`(드라이브, 이 폴더에 두기), `../3-1_3-2/3-1_3-2_최종표.csv`
- 결과(`out/`): `zones.csv`, `zone_dong.csv`, `store_zone.csv`, `zone_budget.csv`, `zone_budget_동별점검.csv`, `sensitivity.csv`
- `zone_map.html`은 용량이 커서 저장소에 넣지 않음 (드라이브 상권_1,2 폴더)
