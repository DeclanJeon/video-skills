import csv,json,yaml,io,contextlib,collections
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.utils import get_column_letter as CL
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import DataBarRule,CellIsRule,FormulaRule
from openpyxl.chart import BarChart,Reference
import build_cards as B
from library_defs import C,S
with contextlib.redirect_stdout(io.StringIO()): ok=B.main()
AX=yaml.safe_load(open('library-axes.yaml')); ST=json.load(open('axis_stats.json'))
KO={'drama':'드라마','ad':'광고','mv':'뮤직비디오','doc':'다큐','long':'롱폼·크리에이터'}
COL={'drama':'E8DAEF','ad':'FDEBD0','mv':'D6EAF8','doc':'D5F5E3','long':'FCF3CF'}
LK={'shorts_vertical':'쇼츠(세로)','mid_horizontal':'미드폼','long_horizontal':'롱폼'}
cko={(f,k):v['ko'] for f,d in AX['content'].items() for k,v in d.items()}
sko={k:v['ko'] for k,v in AX['structure'].items()}
H=PatternFill('solid',fgColor='1F2A44');HF=Font(bold=True,color='FFFFFF',name='Malgun Gothic',size=10)
BASE=Font(name='Malgun Gothic',size=10);thin=Side(style='thin',color='D9D9D9');BD=Border(left=thin,right=thin,top=thin,bottom=thin)
OUT=Path('../../card-ledger.xlsx')
KEEP={}                                                     # 카드 ID → (상태, 담당/메모). 재생성해도 사람이 입력한 값은 이월
if OUT.exists():
    from openpyxl import load_workbook
    old=load_workbook(OUT)['카드 대장']
    hdr=[c.value for c in old[1]]
    iS,iM,iI=hdr.index('상태'),hdr.index('담당/메모'),hdr.index('카드 ID')
    for row in old.iter_rows(min_row=2,values_only=True):
        if row[iI] and ((row[iS] and row[iS]!='미검토') or row[iM]): KEEP[row[iI]]=(row[iS],row[iM])
wb=Workbook()
def head(ws,cols,widths,row=1):
    for i,(c,w) in enumerate(zip(cols,widths),1):
        x=ws.cell(row,i,c);x.fill=H;x.font=HF;x.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True);x.border=BD
        ws.column_dimensions[CL(i)].width=w
    ws.row_dimensions[row].height=28
# ── 카드 대장 ──
rows=[]
for f in ['drama','ad','mv','doc','long']:
    for r,phrase,spec in ok[f]:
        c,s=C[r['content']],S[r['structure']]
        rows.append(dict(rank=int(r['rank']),fam=KO[f],f=f,title=r['title'],content=cko[(r['src_family'],r['content'])],src=KO[r['src_family']],
          struct=sko[r['structure']],length=LK[r['length']],views=int(float(r['content_median_views'])),meas='실측' if r['content_measured']=='True' else '추정',
          score=float(r['score']),pl=float(r['plausibility']),cross='교차' if r['cross']=='True' else '',phrase=phrase,note=f"{c['note']}. {s['note']}.",
          route=spec.get('route','소재에 따름'),id=r['id']))
rows.sort(key=lambda x:x['rank'])
ws=wb.active;ws.title='카드 대장'
cols=['No','형식','카드 제목','소재','소재 출처','연출 구조','길이','소재 수요\n(중앙 조회수)','수요\n근거','종합\n점수','개연성','교차','복붙 문장','연출 포인트','경로(route)','검증','상태','담당/메모','카드 ID']
wid=[6,12,44,18,10,18,10,14,7,8,8,6,70,70,16,7,10,24,34]
head(ws,cols,wid)
for i,x in enumerate(rows,2):
    st,memo=KEEP.get(x['id'],('미검토',''))
    vals=[x['rank'],x['fam'],x['title'],x['content'],x['src'],x['struct'],x['length'],x['views'],x['meas'],x['score'],x['pl'],x['cross'],x['phrase'],x['note'],x['route'],'통과',st or '미검토',memo or '',x['id']]
    for j,v in enumerate(vals,1):
        c=ws.cell(i,j,v);c.font=BASE;c.border=BD;c.alignment=Alignment(vertical='top',wrap_text=j in(3,13,14))
    ws.cell(i,2).fill=PatternFill('solid',fgColor=COL[x['f']]);ws.cell(i,8).number_format='#,##0'
    for j in (1,2,5,7,9,10,11,12,16,17): ws.cell(i,j).alignment=Alignment(horizontal='center',vertical='top')
    ws.row_dimensions[i].height=48
n=len(rows)+1
ws.freeze_panes='D2';ws.auto_filter.ref=f"A1:{CL(len(cols))}{n}"
dv=DataValidation(type='list',formula1='"미검토,채택,보류,폐기,제작중,완료"',allow_blank=True);ws.add_data_validation(dv);dv.add(f"Q2:Q{n}")
ws.conditional_formatting.add(f"H2:H{n}",DataBarRule(start_type='min',end_type='max',color='5B9BD5'))
ws.conditional_formatting.add(f"J2:J{n}",DataBarRule(start_type='min',end_type='max',color='70AD47'))
for t,col in (('채택','C6EFCE'),('보류','FFEB9C'),('폐기','F4B6B6'),('제작중','BDD7EE'),('완료','A9D08E')):
    ws.conditional_formatting.add(f"Q2:Q{n}",CellIsRule(operator='equal',formula=[f'"{t}"'],fill=PatternFill('solid',bgColor=col,fgColor=col)))
ws.conditional_formatting.add(f"I2:I{n}",CellIsRule(operator='equal',formula=['"추정"'],font=Font(color='C00000',name='Malgun Gothic',size=10)))
ws.sheet_view.zoomScale=90
# ── 대시보드 ──
d=wb.create_sheet('대시보드',0);d.sheet_view.showGridLines=False
d['B2']='영상 프롬프트 카드 대장';d['B2'].font=Font(name='Malgun Gothic',size=20,bold=True,color='1F2A44')
d['B3']='시장조사(YouTube 3,897건) 수요 상위 소재 × 연출 구조 교차로 생성 · 모든 문장 라우터 검증 통과(verify.py)';d['B3'].font=Font(name='Malgun Gothic',size=10,color='666666')
def kpi(cell,label,formula):
    d[cell]=formula;d[cell].font=Font(name='Malgun Gothic',size=24,bold=True,color='1F2A44');d[cell].alignment=Alignment(horizontal='center')
    d[cell].fill=PatternFill('solid',fgColor='EEF2F7')
    r=d[cell].row;col=d[cell].column_letter;d[f"{col}{r+1}"]=label;d[f"{col}{r+1}"].font=Font(name='Malgun Gothic',size=9,color='666666');d[f"{col}{r+1}"].alignment=Alignment(horizontal='center');d[f"{col}{r+1}"].fill=PatternFill('solid',fgColor='EEF2F7')
R="'카드 대장'!"
kpi('B5','전체 카드',f"=COUNTA({R}A2:A{n})");kpi('D5','채택',f'=COUNTIF({R}Q2:Q{n},"채택")');kpi('F5','제작중',f'=COUNTIF({R}Q2:Q{n},"제작중")');kpi('H5','완료',f'=COUNTIF({R}Q2:Q{n},"완료")');kpi('J5','미검토',f'=COUNTIF({R}Q2:Q{n},"미검토")')
for col in 'BCDEFGHIJ': d.column_dimensions[col].width=14
d.column_dimensions['A'].width=3
d['B9']='형식 × 길이';d['B9'].font=Font(name='Malgun Gothic',size=12,bold=True)
hdr=['형식','쇼츠(세로)','미드폼','롱폼','합계','상태: 채택','완료']
for j,h in enumerate(hdr):
    c=d.cell(10,2+j,h);c.fill=H;c.font=HF;c.alignment=Alignment(horizontal='center');c.border=BD
for i,f in enumerate(['드라마','광고','뮤직비디오','다큐','롱폼·크리에이터']):
    r=11+i;d.cell(r,2,f).font=Font(name='Malgun Gothic',size=10,bold=True)
    for j,l in enumerate(['쇼츠(세로)','미드폼','롱폼']): d.cell(r,3+j,f'=COUNTIFS({R}B2:B{n},$B{r},{R}G2:G{n},"{l}")')
    d.cell(r,6,f'=SUM(C{r}:E{r})');d.cell(r,7,f'=COUNTIFS({R}B2:B{n},$B{r},{R}Q2:Q{n},"채택")');d.cell(r,8,f'=COUNTIFS({R}B2:B{n},$B{r},{R}Q2:Q{n},"완료")')
    for j in range(2,9): d.cell(r,j).border=BD; d.cell(r,j).alignment=Alignment(horizontal='center')
    d.cell(r,2).fill=PatternFill('solid',fgColor=COL[['drama','ad','mv','doc','long'][i]])
d.cell(16,2,'합계').font=Font(bold=True,name='Malgun Gothic',size=10)
for j in range(3,9): d.cell(16,j,f'=SUM({CL(j)}11:{CL(j)}15)').font=Font(bold=True);d.cell(16,j).alignment=Alignment(horizontal='center')
# 수요 상위 소재 차트 데이터
d['B19']='수요 상위 소재 (중앙 조회수, YouTube 표본)';d['B19'].font=Font(name='Malgun Gothic',size=12,bold=True)
dem=[];seen=set()
for f,dd in AX['content'].items():
    for k,v in dd.items():
        t=v['tag']
        if t and t in ST and ST[t]['n']>=8 and (f,k) not in seen: dem.append((v['ko'],KO[f],ST[t]['med'],ST[t]['n']));seen.add((f,k))
dem.sort(key=lambda x:-x[2]);dem=dem[:20]
for j,h in enumerate(['소재','형식','중앙 조회수','표본 n']):
    c=d.cell(20,2+j,h);c.fill=H;c.font=HF;c.alignment=Alignment(horizontal='center')
for i,x in enumerate(dem):
    for j,v in enumerate(x): c=d.cell(21+i,2+j,v);c.border=BD;c.font=BASE
    d.cell(21+i,4).number_format='#,##0'
d.conditional_formatting.add('D21:D40',DataBarRule(start_type='num',start_value=0,end_type='max',color='5B9BD5'))
ch=BarChart();ch.type='bar';ch.title='소재별 중앙 조회수 Top20';ch.style=10
ch.add_data(Reference(d,min_col=4,min_row=20,max_row=40),titles_from_data=True);ch.set_categories(Reference(d,min_col=2,min_row=21,max_row=40))
ch.y_axis.numFmt='#,##0';ch.legend=None;ch.height=11;ch.width=18;ch.x_axis.scaling.orientation='maxMin'
d.add_chart(ch,'J9')
d['B43']='※ 수요는 YouTube 공개 검색 표본의 누적 조회수 중앙값(상대 비교용). 쇼츠·Instagram은 표본 부족/수집 불가로 추정치가 섞여 있음(카드 대장 \'수요 근거\' 열).';d['B43'].font=Font(name='Malgun Gothic',size=9,color='C00000')
# ── 사전 ──
ws2=wb.create_sheet('소재 사전');head(ws2,['형식','소재','라우터 반영','별칭(요청에 쓰는 말)','대표 요청어','연출 포인트','수요 중앙 조회수','n','카드 수'],[10,22,12,44,24,70,14,6,8])
cnt=collections.Counter((r['src'],r['content']) for r in rows)
i=2
for f,dd in AX['content'].items():
    for k,v in dd.items():
        c=C[k];t=v['tag'];s=ST.get(t,{}) if t else {}
        vals=[KO[f],v['ko'],'기존' if c['kind']=='exist' else '신규(content_kind)','/'.join(c.get('aliases',[])) or '(기존 별칭 사용)',c['phrase'],c['note'],s.get('med'),s.get('n'),sum(1 for r in rows if r['content']==cko[(f,k)] and r['src']==KO[f])]
        for j,x in enumerate(vals,1): cc=ws2.cell(i,j,x);cc.font=BASE;cc.border=BD;cc.alignment=Alignment(vertical='top',wrap_text=j in(4,6))
        ws2.cell(i,7).number_format='#,##0';ws2.cell(i,1).fill=PatternFill('solid',fgColor=COL[f]);i+=1
ws2.freeze_panes='C2';ws2.auto_filter.ref=f"A1:I{i-1}";ws2.conditional_formatting.add(f"G2:G{i-1}",DataBarRule(start_type='num',start_value=0,end_type='max',color='5B9BD5'))
ws3=wb.create_sheet('연출 구조 사전');head(ws3,['연출 구조','라우터 반영','별칭','대표 요청어','연출 노트','적용 형식','카드 수'],[22,14,40,24,70,24,8])
for i,(k,v) in enumerate(AX['structure'].items(),2):
    s=S[k];vals=[v['ko'],'기존' if s['kind']=='exist' else '신규(device)','/'.join(s.get('aliases',[])) or '(기존 별칭)',s['phrase'],s['note'],', '.join(KO[x] for x in v['fits']),sum(1 for r in rows if r['struct']==v['ko'])]
    for j,x in enumerate(vals,1): c=ws3.cell(i,j,x);c.font=BASE;c.border=BD;c.alignment=Alignment(vertical='top',wrap_text=j in(3,5))
ws3.freeze_panes='B2'
# ── 수요 데이터 ──
ws4=wb.create_sheet('수요 통계');head(ws4,['태그(축.값)','영상 수 n','중앙 조회수','상위25% 조회수'],[40,10,16,16])
for i,(k,v) in enumerate(sorted(ST.items(),key=lambda x:-x[1]['med']),2):
    for j,x in enumerate([k,v['n'],v['med'],v['p75']],1): c=ws4.cell(i,j,x);c.font=BASE
    ws4.cell(i,3).number_format='#,##0';ws4.cell(i,4).number_format='#,##0'
ws4.freeze_panes='A2';ws4.auto_filter.ref=f"A1:D{len(ST)+1}";ws4.conditional_formatting.add(f"C2:C{len(ST)+1}",DataBarRule(start_type='num',start_value=0,end_type='max',color='70AD47'))
# ── 원본 영상 ──
ws5=wb.create_sheet('시장조사 원본');V=list(csv.DictReader(open('videos_all.csv')))
head(ws5,['플랫폼','분류','제목(클릭=영상)','채널','조회수','길이(초)','길이 구분','태그','매칭 쿼리'],[10,8,70,22,14,10,11,40,40])
for i,v in enumerate(V,2):
    vals=[v['platform'],v['cat'],v['title'],v['uploader'],int(v['views']) if v['views'] else None,int(float(v['duration'])) if v['duration'] else None,v['len'],v['tags'],v['queries']]
    for j,x in enumerate(vals,1): c=ws5.cell(i,j,x);c.font=BASE
    ws5.cell(i,3).hyperlink=v['url'];ws5.cell(i,3).font=Font(name='Malgun Gothic',size=10,color='0563C1',underline='single');ws5.cell(i,5).number_format='#,##0'
ws5.freeze_panes='D2';ws5.auto_filter.ref=f"A1:I{len(V)+1}"
# ── 읽는 법 ──
g=wb.create_sheet('읽는 법',1);g.sheet_view.showGridLines=False;g.column_dimensions['B'].width=22;g.column_dimensions['C'].width=100
T=[('시트','내용'),('카드 대장','카드 한 장 = 한 줄. 필터로 형식·길이·소재·연출 구조를 좁히고, 복붙 문장의 {한 줄 소재}만 채워 요청. 상태·메모 열은 직접 편집(드롭다운).'),('대시보드','상태 집계와 형식×길이 분포, 수요 상위 소재 차트. 카드 대장의 상태를 바꾸면 자동 갱신.'),('소재 사전','소재 76종과 요청에 쓰는 별칭, 연출 포인트, 수요 수치.'),('연출 구조 사전','연출 구조 34종과 노트, 어느 형식에 붙는지.'),('수요 통계','제목 태그별 중앙 조회수(상대 비교용).'),('시장조사 원본','수집한 영상 3,897건(제목 클릭 시 영상 이동).'),
   ('',''),('열 설명',''),('소재 수요','소재의 YouTube 검색 표본 중앙 조회수. 성과 예측이 아니라 상대 순위용.'),('수요 근거','실측=표본 8건 이상, 추정=표본 부족해 계열 중앙값 사용(빨간 글씨).'),('종합 점수','소재 수요 + 구조 수요 + 교차·공출현 가점 + 개연성 보정.'),('개연성','Jev가 판정한 조합의 자연스러움(0.6 미만은 제외됨).'),('교차','소재를 다른 형식으로 옮긴 카드(예: 먹방 → 광고).'),('검증','복붙 문장이 라우터에서 기대 경로·축을 만족(python3 prompt-guides/verify.py).')]
for i,(a,b) in enumerate(T,2):
    g.cell(i,2,a).font=Font(name='Malgun Gothic',bold=True,size=10);g.cell(i,3,b).font=BASE;g.cell(i,3).alignment=Alignment(wrap_text=True,vertical='top')
    if i==2:
        for c in (g.cell(i,2),g.cell(i,3)): c.fill=H;c.font=HF
# 기존 3장 부록
gone=sorted(set(KEEP)-{r['id'] for r in rows})
wb.save(OUT);print(OUT.resolve(),len(rows),'이월',len(KEEP)-len(gone))
if gone: print('대장에 상태가 있었지만 카드가 사라짐:',*gone,sep='\n  ')
