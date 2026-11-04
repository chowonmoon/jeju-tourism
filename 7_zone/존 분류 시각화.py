"""분류기준과_대표후보검토.md를 3장의 한글 그래프로 변환합니다.

입력: 이 코드와 같은 폴더의 분류기준과_대표후보검토.md
필요 패키지: matplotlib
설치: python -m pip install matplotlib
실행: python visualize_classification_review.py
다른 경로: python visualize_classification_review.py --md "문서 경로.md"
출력: review_visuals 폴더의 PNG 3개와 읽어낸 데이터 JSON

CSV 없이 MD 파일만으로 실행할 수 있습니다. 원본 문서·CSV를 수정하지 않습니다.
관광 연계 그림은 문서에 기록된 직선거리 비교이며 지도나 실제 보행 경로가 아닙니다.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
# 이 작업 환경에서만 사용하는 전용 패키지 경로. 일반 환경에서는 pip 설치분 사용.
local_packages = BASE / 'qr_visuals' / '_packages'
if importlib.util.find_spec('matplotlib') is None and local_packages.exists():
    sys.path.insert(0, str(local_packages))
config = BASE / 'review_visuals' / '_matplotlib_cache'
config.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(config))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator

BLUE = '#176B8C'
ORANGE = '#CE702D'
GRAY = '#65717D'
LIGHT = '#E8EEF2'
TEXT = '#24323D'


def find(pattern, text, message, flags=0):
    match = re.search(pattern, text, flags)
    if not match:
        raise ValueError(message)
    return match


def parse_document(path: Path) -> dict:
    text = path.read_text(encoding='utf-8-sig')
    rule = find(r'QR\s*(\d+)곳 이상 또는 확인 비율\s*([\d.]+)% 이상', text,
                'QR 수·비율 기준 문장을 찾지 못했습니다.')
    groups = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if line.strip().startswith('|') and len(cells) >= 3:
            m = re.match(r'([ABCD])\.\s*(.+)', cells[0])
            if m and cells[1].isdigit():
                groups[m.group(1)] = {'label':m.group(2), 'count':int(cells[1]), 'action':cells[2]}
    if set(groups) != set('ABCD'):
        raise ValueError('문서의 A~D 유형 집계표가 필요합니다.')
    results = find(r'할인 우선\s*(\d+)개,\s*확충 우선\s*(\d+)개,\s*합계\s*(\d+)개', text,
                   '문서의 전체 트랙 집계 문장을 찾지 못했습니다.')
    discount, expansion, total = map(int, results.groups())
    assert sum(g['count'] for g in groups.values()) == total
    assert sum(groups[k]['count'] for k in 'ABC') == discount
    assert groups['D']['count'] == expansion

    sections = re.split(r'^###\s+', text, flags=re.M)[1:]
    reps = []
    routes = []
    for section in sections:
        header = section.splitlines()[0]
        match = re.match(r'(.+?)\s*—\s*(할인 우선|확충 우선)\s*$', header)
        if not match:
            continue
        # 다음 상위 제목이 나온 경우 이 대표 후보의 본문만 사용합니다.
        body = re.split(r'^##\s+', section, maxsplit=1, flags=re.M)[0]
        counts = find(r'대상\s*(\d+)곳 중 QR 확인\s*(\d+)곳\(([\d.]+)%\)', body,
                      f'{header}: 대상·QR 수를 찾지 못했습니다.')
        rank = find(r'접근성:\s*77개 중\s*(\d+)위', body, f'{header}: 접근성 순위가 필요합니다.')
        budget = find(r'기존 존 배분예산\s*([\d,]+)원', body, f'{header}: 예산이 필요합니다.')
        n, q, p = int(counts[1]), int(counts[2]), float(counts[3])
        assert 0 <= q <= n and n > 0
        assert abs(q / n * 100 - p) <= .051
        reps.append({'zone':match[1], 'track':match[2], 'stores':n, 'qr':q, 'unknown':n-q,
                     'ratio_pct':q/n*100, 'access_rank77':int(rank[1]),
                     'budget_won':int(budget[1].replace(',',''))})
        route_pattern = (
            r'-\s*\[([^\]]+)\]\((https?://[^\s)]+)\):[^\n]*?직선\s*(\d+)m\.\s*주소:\s*([^\n]+)\n'
            r'\s*대상 QR 가게까지 직선거리 중앙값\s*(\d+)m,\s*500m 내\s*(\d+)곳\s*/\s*전체 QR\s*(\d+)곳'
        )
        for rm in re.finditer(route_pattern, body):
            assert int(rm[7]) == q
            routes.append({'zone':match[1], 'attraction':rm[1], 'source':rm[2],
                           'nearest_m':int(rm[3]), 'store_address':rm[4].rstrip('.'),
                           'median_m':int(rm[5]), 'within500':int(rm[6]), 'qr_total':q})
    if len(reps) != 3 or len(routes) != 4:
        raise ValueError(f'대표 후보 3곳과 관광 연계 4건이 필요합니다. 현재 {len(reps)}곳/{len(routes)}건')
    return {'source':str(path.resolve()), 'count_threshold':int(rule[1]),
            'ratio_threshold_pct':float(rule[2]), 'total':total,
            'discount':discount,'expansion':expansion,'groups':groups,'representatives':reps,'routes':routes}


def configure_font():
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    preferred = ['Malgun Gothic','AppleGothic','Noto Sans CJK KR','Noto Sans KR','NanumGothic']
    name = next((n for n in preferred if n in available), None)
    if name is None:
        raise RuntimeError('한글 폰트가 필요합니다. 맑은 고딕·Noto Sans KR·나눔고딕 중 하나를 설치해 주세요.')
    plt.rcParams.update({'font.family':name,'font.size':11,'axes.unicode_minus':False,
                         'axes.titlesize':14,'axes.titleweight':'bold','text.color':TEXT,
                         'axes.labelcolor':TEXT,'xtick.color':TEXT,'ytick.color':TEXT,
                         'axes.spines.top':False,'axes.spines.right':False})


def save(fig, output, name):
    path = output / name
    fig.savefig(path, dpi=170, facecolor='white', bbox_inches='tight')
    plt.close(fig)
    return str(path)


def classification_figure(d, output):
    fig, (matrix, bars) = plt.subplots(1,2,figsize=(14,7),gridspec_kw={'width_ratios':[1.25,1]})
    fig.subplots_adjust(left=.07,right=.97,bottom=.19,top=.79,wspace=.32)
    fig.suptitle(f"QR {d['count_threshold']}곳 이상 또는 확인 비율 {d['ratio_threshold_pct']:g}% 이상 → 할인 우선",
                 fontsize=18,weight='bold',y=.96)
    fig.text(.5,.875,'가게 수는 기존 QR의 규모, 확인 비율은 대상 가게 중 보급 수준을 뜻합니다.',ha='center',color=GRAY)
    count=d['count_threshold'];pct=d['ratio_threshold_pct']
    quadrants=[('C',0,1,BLUE,'규모는 작지만 절반 이상 확인'),('A',1,1,BLUE,'규모·비율 모두 충족'),
               ('D',0,0,ORANGE,'규모·비율 모두 미달'),('B',1,0,BLUE,'비율은 낮지만 기존 QR 활용')]
    for k,x,y,color,detail in quadrants:
        g=d['groups'][k]
        matrix.add_patch(Rectangle((x,y),1,1,facecolor=color,alpha=.11,linewidth=0))
        matrix.text(x+.5,y+.77,f'{k} 유형',ha='center',fontsize=12,color=GRAY)
        matrix.text(x+.5,y+.49,f"{g['count']}개",ha='center',va='center',fontsize=28,weight='bold',color=color)
        matrix.text(x+.5,y+.24,g['action'],ha='center',fontsize=12,weight='bold')
        matrix.text(x+.5,y+.09,detail,ha='center',fontsize=10)
    matrix.axvline(1,color='white',linewidth=4);matrix.axhline(1,color='white',linewidth=4)
    matrix.set(xlim=(0,2),ylim=(0,2),xticks=[.5,1.5],yticks=[.5,1.5],
               xticklabels=[f'QR {count}곳 미만',f'QR {count}곳 이상'],
               yticklabels=[f'{pct:g}% 미만',f'{pct:g}% 이상'],
               xlabel='할인 대상 QR 확인 가게 수',ylabel='할인 대상 QR 확인 비율')
    matrix.tick_params(length=0,pad=12)
    for spine in matrix.spines.values():spine.set_visible(False)
    matrix.set_title('① 두 지표가 엇갈려도 배정 이유를 구분',pad=18)
    values=[d['discount'],d['expansion']]
    bars.barh([1,0],values,color=[BLUE,ORANGE],height=.48)
    for y,v in zip([1,0],values):
        bars.text(v+1,y,f'{v}개 ({v/d["total"]:.1%})',va='center',fontsize=14,weight='bold')
    bars.set(yticks=[1,0],yticklabels=['할인 우선','QR 확충 우선'],
             xlim=(0,max(values)*1.45),ylim=(-.6,1.6),xlabel='존 수 (개)')
    bars.xaxis.set_major_locator(MaxNLocator(integer=True,nbins=5))
    bars.grid(axis='x',alpha=.15);bars.set_axisbelow(True)
    bars.set_title(f"② {d['total']}개 존을 빠짐없이 두 트랙으로 배정",pad=18)
    fig.text(.5,.075,'11곳은 77개 존의 중앙값, 50%는 절반 보급이라는 제안 기준입니다. 실제 운영 성과로 검증된 최소 기준은 아닙니다.',ha='center',color=GRAY,fontsize=11)
    return save(fig,output,'01_classification_rule.png')


def representative_figure(d, output):
    reps=d['representatives'];labels=[r['zone'] for r in reps]
    fig, axes=plt.subplots(1,3,figsize=(17,6))
    fig.subplots_adjust(left=.07,right=.95,bottom=.23,top=.76,wspace=.55)
    fig.suptitle('대표 후보 3곳은 왜 골랐을까요?',fontsize=20,weight='bold',y=.96)
    fig.text(.5,.875,'일도1동·용담1동은 기존 QR 활용, 송산동은 높은 접근성에 비해 부족한 QR 기반 확대',ha='center',fontsize=12,color=GRAY)
    y=list(range(len(reps)));colors=[BLUE if r['track']=='할인 우선' else ORANGE for r in reps]
    ax=axes[0]
    ax.barh(y,[r['stores'] for r in reps],color=LIGHT,height=.46,label='QR 미확인')
    ax.barh(y,[r['qr'] for r in reps],color=colors,height=.46,label='QR 확인')
    for i,r in enumerate(reps):
        ax.text(r['stores']+3,i,f"{r['qr']}/{r['stores']}곳\n{r['ratio_pct']:.1f}%",va='center',fontsize=11)
        ax.text(r['qr']/2,i,str(r['qr']),ha='center',va='center',color='white',weight='bold')
    ax.set(yticks=y,yticklabels=labels,xlim=(0,max(r['stores'] for r in reps)*1.40),xlabel='할인 대상 부분의 가게 수 (곳)')
    ax.invert_yaxis();ax.set_title('① 대상 규모와 QR 확인 현황',pad=18)
    ax.legend(handles=[Line2D([0],[0],color=BLUE,lw=7,label='QR 확인'),Line2D([0],[0],color=LIGHT,lw=7,label='QR 미확인')],loc='upper center',bbox_to_anchor=(.5,-.17),ncol=2,frameon=False)

    ax=axes[1]
    ax.barh(y,[r['access_rank77'] for r in reps],color=colors,height=.46)
    for i,r in enumerate(reps):ax.text(r['access_rank77']+.2,i,f"{r['access_rank77']}위",va='center',fontsize=12,weight='bold')
    ax.set(yticks=y,yticklabels=labels,xlim=(0,max(r['access_rank77'] for r in reps)+2),xlabel='77개 존 중 순위 (작을수록 접근성 높음)')
    ax.xaxis.set_major_locator(MaxNLocator(integer=True,nbins=5))
    ax.invert_yaxis();ax.set_title('② 관광 접근성 순위',pad=18)

    ax=axes[2]
    ax.barh(y,[r['budget_won']/10000 for r in reps],color=colors,height=.46)
    for i,r in enumerate(reps):ax.text(r['budget_won']/10000+5,i,f"{r['budget_won']:,}원",va='center',fontsize=10)
    ax.set(yticks=y,yticklabels=labels,xlim=(0,max(r['budget_won'] for r in reps)/10000*1.60),xlabel='기존 배분 할인 예산 (만원)')
    ax.invert_yaxis();ax.set_title('③ 기존 할인 예산',pad=18)
    for ax in axes:
        ax.set_axisbelow(True);ax.grid(axis='x',alpha=.15)
    fig.text(.5,.075,'QR 미확인은 실제 미가맹 확정이 아닙니다. 송산동의 확충 활동비는 표시된 할인 예산에 포함되지 않습니다.',ha='center',color=GRAY,fontsize=11)
    return save(fig,output,'02_representative_comparison.png')


def distance_figure(d, output):
    rs=d['routes'];fig, ax=plt.subplots(figsize=(13,6.5))
    fig.subplots_adjust(left=.25,right=.85,top=.78,bottom=.22)
    fig.suptitle('관광지와 실제 할인 대상 QR 가게는 얼마나 가까울까요?',fontsize=18,weight='bold',y=.96)
    fig.text(.5,.875,'첨부 문서의 공식 대표 좌표 간 직선거리 비교 — 실제 도보 경로·소요시간과 다릅니다.',ha='center',color=GRAY,fontsize=12)
    maxdist=max(max(r['nearest_m'],r['median_m']) for r in rs)
    for i,r in enumerate(rs):
        color=ORANGE if r['zone']=='송산동-01' else BLUE
        ax.plot([r['nearest_m'],r['median_m']],[i,i],color=color,alpha=.55,linewidth=3)
        ax.scatter(r['nearest_m'],i,marker='o',s=100,color=color,zorder=3)
        ax.scatter(r['median_m'],i,marker='D',s=70,color=color,zorder=3)
        ax.annotate(f"{r['nearest_m']}m",(r['nearest_m'],i),xytext=(0,-22),textcoords='offset points',ha='center',fontsize=11)
        ax.annotate(f"{r['median_m']}m",(r['median_m'],i),xytext=(0,12),textcoords='offset points',ha='center',fontsize=11)
        ax.text(maxdist*1.20,i,f"500m 내\n{r['within500']}/{r['qr_total']}곳",va='center',fontsize=11)
    ax.set(yticks=range(len(rs)),yticklabels=[r['zone']+'\n'+r['attraction'] for r in rs],
           xlim=(0,maxdist*1.10),ylim=(-.7,len(rs)-.3),xlabel='관광지 대표점에서 대상 QR 가게까지 직선거리 (m)')
    ax.invert_yaxis();ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True)
    ax.legend(handles=[Line2D([0],[0],marker='o',color=GRAY,linestyle='',label='가장 가까운 QR 가게'),
                       Line2D([0],[0],marker='D',color=GRAY,linestyle='',label='대상 QR 가게까지 거리 중앙값')],
              loc='upper center',bbox_to_anchor=(.5,-.19),ncol=2,frameon=False)
    fig.text(.5,.035,'일도1동-01도 존 전체가 아닌 이도1동의 할인 대상 QR 가게만 계산했습니다. 이 그림은 지도가 아닙니다.',ha='center',color=GRAY,fontsize=11)
    return save(fig,output,'03_tourism_straight_distances.png')


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--md',type=Path,default=BASE/'분류기준과_대표후보검토.md')
    parser.add_argument('--output-dir',type=Path,default=BASE/'review_visuals')
    args=parser.parse_args()
    data=parse_document(args.md)
    configure_font();args.output_dir.mkdir(parents=True,exist_ok=True)
    outputs=[classification_figure(data,args.output_dir),representative_figure(data,args.output_dir),distance_figure(data,args.output_dir)]
    (args.output_dir/'source_data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'output_images':outputs,'total':data['total'],'discount':data['discount'],
                      'expansion':data['expansion'],'representatives':[r['zone'] for r in data['representatives']],
                      'source_modified':False},ensure_ascii=True))


if __name__=='__main__':
    main()
