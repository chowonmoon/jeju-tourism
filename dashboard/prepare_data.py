"""대시보드용 데이터 만들기 (분석 결과 → dash/data/)
분석 결과가 바뀌면 이 스크립트만 다시 돌리면 된다.
입력 경로는 아래 SRC에서 바꾼다.
"""
import os
import numpy as np, pandas as pd

SRC = {
    'final': '../3-1_3-2/3-1_3-2_최종표.csv',         # 3-1·3-2 등급·예산
    'place': '../1-5_reach/1-5_프로모션배치표.csv',    # 1-5 타깃 국적·QR 우선 업종
    'zones': '../7_zone/out/zones.csv',                              # 상권 존
    'zone_budget': '../7_zone/out/zone_budget.csv',
    'dong_check': '../7_zone/out/zone_budget_동별점검.csv',
    'stores': '../7_zone/out/store_zone.csv',
}
OUT = 'data'
os.makedirs(OUT, exist_ok=True)
rd = lambda k: pd.read_csv(SRC[k], encoding='utf-8-sig')

# ---------- 동 (43개) ----------
DEMAND_FAIL = ['추자면', '삼양동', '봉개동', '효돈동', '영천동', '서홍동']   # 1-1 수요 필터 탈락
st = rd('stores')
dong = pd.DataFrame({'행정동명': sorted(st['행정동명'].unique())})
f = rd('final'); p = rd('place'); c = rd('dong_check')
dong['구분'] = np.where(dong['행정동명'].isin(f['행정동명']), '할인 대상',
                np.where(dong['행정동명'].isin(DEMAND_FAIL), '수요 부족', '대상 아님'))
dong = dong.merge(f[['행정동명', '등급', '순위', '원인', '할인방식', '할인율', '1인당한도', '최소결제금액',
                     '방문', '도달비중', '최종배분예산', 'cap', 'cap_보수']], on='행정동명', how='left')
dong = dong.merge(p[['행정동명', '타깃 국적 (비중)', '결제 근거', 'QR 설치 우선 업종 TOP3',
                     'QR 없는 관광 가게', 'QR 없음 비율(%)']], on='행정동명', how='left')
dong = dong.merge(c[['행정동명', '존수', '존예산합', '존밖예산', '동QR가게', '존안QR비중']], on='행정동명', how='left')
# 운영 방식: 동 QR 가게 중 상권 존 안에 있는 비중으로 구분
#   50% 이상 = 상권 집중형 / 30~50% = 혼합형(존 + 동 전역) / 30% 미만 = 분산형 / 존 없음
dong['운영방식'] = np.select(
    [dong['구분'] != '할인 대상', dong['존수'].fillna(0) == 0,
     dong['존안QR비중'] >= 0.5, dong['존안QR비중'] >= 0.3],
    [None, '존 없음 (동 전역 할인)', '상권 집중형', '혼합형 (상권 존 + 동 전역)'],
    default='분산형 (동 전역 할인)')
dong.to_csv(f'{OUT}/dong.csv', index=False, encoding='utf-8-sig')

# ---------- 상권 존 ----------
z = rd('zones')
z = z[z['할인대상포함']]
z.to_csv(f'{OUT}/zones.csv', index=False, encoding='utf-8-sig')
rd('zone_budget').to_csv(f'{OUT}/zone_budget.csv', index=False, encoding='utf-8-sig')

# ---------- 가게 (할인 대상 동, 존 안팎 모두) ----------
s = st[st['할인대상동']][['존ID', '행정동명', '상호명', '도로명주소', '세부업종', '위도', '경도', 'QR상태']]
s.to_csv(f'{OUT}/stores.csv', index=False, encoding='utf-8-sig')

# ---------- 시뮬레이터 입력 ----------
sim = f[['행정동명', '등급', '원인', '방문', '결제가능방문', '타깃도달방문', 'QR가맹률', '소비갭']].copy()
sim['방문당소비'] = (89806 / np.exp(sim['소비갭'])).round(0)    # 소비갭 = ln(중앙값 89,806 / 방문당소비)
sim.drop(columns='소비갭').to_csv(f'{OUT}/sim_input.csv', index=False, encoding='utf-8-sig')

print({k: len(pd.read_csv(f'{OUT}/{k}.csv', encoding='utf-8-sig'))
       for k in ['dong', 'zones', 'zone_budget', 'stores', 'sim_input']})
