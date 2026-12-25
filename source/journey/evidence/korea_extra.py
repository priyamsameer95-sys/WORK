"""Supplement service-level metadata with a bounded set of official function tables.

python3 -B korea_extra.py /path/to/private-cache [--fetch]
Offline by default. Use --fetch to fill missing Markdown files after reviewing current
portal terms. Requests stay on the public documentation host and stop on restrictions.
Raw files may include contact information or examples. Keep cache outside site assets.
The selected service set emphasizes sparse English output glosses, plus transit
and facility examples. Reviewed title translations match original Korean headings
exactly. The portal's generic service address does not imply an operation path or verb.
"""
import argparse
import datetime
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.robotparser import RobotFileParser

from korea import HERE, REG, meaning

# Service numbers with English operation labels keyed by exact Korean function name.
SERVICES = {'kr-15051043': {'병원약국개폐업목록조회': 'Hospital and pharmacy openings, closures and suspensions'},
 'kr-15052669': {'노선별정류장정보 조회': 'Stops on a route',
                 '버스정류장정보 조회': 'Bus stop directory',
                 '교통카드충전소정보 조회': 'Transit card recharge locations',
                 '버스도착정보 조회': 'Bus arrivals',
                 '버스시간표정보 조회': 'Bus timetables',
                 '노선정보 조회': 'Routes'},
 'kr-15058269': {'표준화 기구 정보조회': 'Standards organizations',
                 '표준 번호별 선언/등재특허 정보조회': 'Patents by standard number',
                 '선언/등재 주체별 선언/등재특허 정보조회': 'Patents by declaring or listing organization',
                 '기술분야별 선언/등재특허': 'Patents by technology',
                 '산업/정책분류 연계 정보조회': 'Industry and policy classification links',
                 '선언/등재특허 상세': 'Declared or listed patent details',
                 '표준특허 코드정보조회': 'Standard patent codes'},
 'kr-15097077': {'상시 일별 시간대별 통계 데이터 조회': 'Continuous counts by hour and day',
                 '상시 월별 시간대별 통계 데이터 조회': 'Continuous counts by hour and month',
                 '상시 년별 차종별 통계 데이터 조회': 'Annual continuous counts by vehicle type',
                 '상시 일별 차종별 통계 데이터 조회': 'Daily continuous counts by vehicle type',
                 '상시 월별 차종별 통계 데이터 조회': 'Monthly continuous counts by vehicle type',
                 '상시 년별 시간대별 통계 데이터 조회': 'Continuous counts by hour and year',
                 '수시 년도별 차종별 통계 데이터 조회': 'Annual occasional counts by vehicle type',
                 '수시 년도별 시간대별 통계 데이터 조회': 'Annual occasional counts by hour',
                 '개별 차량별 시간(분)별 원시 데이터 조회': 'Raw vehicle observations by minute'},
 'kr-15108846': {'운동처방가이드 목록 조회': 'Exercise guides',
                 '체력인증측정방법 목록 조회': 'Fitness assessment methods',
                 '운동처방동영상 목록 조회': 'Exercise videos',
                 '근골격계운동 목록 조회': 'Musculoskeletal exercises',
                 '생애주기별표준운동 목록 조회': 'Exercises by life stage',
                 '목적별루틴운동 목록 조회': 'Routines by goal',
                 '동영상 목록 조회': 'Video catalog'},
 'kr-15110659': {'대전광역시 주차장 목록 조회': 'Parking facilities in Daejeon'},
 'kr-15056569': {'교차로특수일계획정보': 'Special-day intersection plans',
                 '교차로요일계획정보': 'Day-of-week intersection plans',
                 '교차로예약계획정보': 'Scheduled intersection plans',
                 '교차로운영계획정보': 'Intersection operating plans'},
 'kr-15056654': {'직장암 협력병기 조사 정보조회': 'Rectal cancer collaborative staging survey'},
 'kr-15056812': {'결장암 협력병기 조사 정보조회': 'Colon cancer collaborative staging survey'},
 'kr-15056856': {'위판장별 위탁판매 현황 조회': 'Consignment sales by auction market'},
 'kr-15057033': {'제주 BUS E-CALL 정보 목록 조회 서비스': 'Jeju bus E-Call directory',
                 'JEJU BUS E-CALL 정보 상세 조회 서비스': 'Jeju bus E-Call details'},
 'kr-15057063': {'유방암 협력병기 조사 정보조회': 'Breast cancer collaborative staging survey'},
 'kr-15057106': {'가뭄 예경보': 'Drought forecasts and warnings'},
 'kr-15057368': {'사용자영역 기반 팜 맵 간략조회': 'Farm map summary by area',
                 '팜 맵ID 기반 상세조회': 'Farm map by ID',
                 '좌표기반 팜 맵 상세조회': 'Farm map by coordinates',
                 'PNU 기반 팜 맵 상세조회': 'Farm map by parcel number',
                 '팜 맵ID 기반 지적조회': 'Cadastral records by farm map ID'},
 'kr-15057385': {'부산 생활용수 및 공업용수 생산량 현황': 'Busan domestic and industrial water production',
                 '부산 오늘의 수질(공업용수)': 'Busan daily industrial water quality',
                 '부산 오늘의 원수 수질': 'Busan daily raw water quality',
                 '부산 오늘의 정수 수질': 'Busan daily treated water quality',
                 '부산 오늘의 정수 상세': 'Detailed treated water measurements in Busan'},
 'kr-15057586': {'외내항 컨테이너 처리실적 통계정보 (연월)': 'Monthly international and domestic container '
                                            'throughput',
                 '외내항 컨테이너 처리실적 통계정보 (연도)': 'Annual international and domestic container '
                                            'throughput'},
 'kr-15057689': {'일자별 위탁판매 현황 조회': 'Consignment sales by date'},
 'kr-15057963': {'예보 정보 조회 서비스': 'Meteorological drought forecast'},
 'kr-15057999': {'분양임대공고별 상세정보 조회': 'Housing sale and rental notice details'},
 'kr-15058009': {'위암 협력병기 조사 정보조회': 'Stomach cancer collaborative staging survey'},
 'kr-15058121': {'연안정보도 1:5000 축척 도엽정보 리스트 정보 현황': 'Coastal map sheets at 1:5,000',
                 '연안정보도 1:5000 축척 도엽 상세정보 현황': 'Coastal map sheet details at 1:5,000',
                 '연안정보도 1:5000 축척 도엽 다운로드 정보 현황': 'Coastal map sheet downloads at 1:5,000',
                 '연안정보도 1:25000 축척 도엽정보 리스트 정보 현황': 'Coastal map sheets at 1:25,000',
                 '연안정보도 1:25000 축척 도엽 상세정보 현황': 'Coastal map sheet details at 1:25,000',
                 '연안정보도 1:25000 축척 도엽 다운로드 정보 현황': 'Coastal map sheet downloads at 1:25,000'},
 'kr-15058399': {'통산 경주기록': 'Lifetime race results for horses and participants'},
 'kr-15058410': {'토지이용규제 행위제한정보': 'Land use restrictions', '토지이용행위 조회': 'Land use activities'},
 'kr-15058629': {'기상개황조회': 'Weather overview',
                 '육상예보조회': 'Land forecast',
                 '해상예보조회': 'Marine forecast'},
 'kr-15058655': {'좌표기반 토양검정 상세조회': 'Soil test by coordinates',
                 'PNU기반 토양검정 상세조회': 'Soil test by parcel number',
                 '팜맵ID기반 토양검정 상세조회': 'Soil test by farm map ID'},
 'kr-15058815': {'데이터셋 개방표준에 따른 입찰공고정보': 'Public tender notices',
                 '데이터셋 개방표준에 따른 낙찰정보': 'Contract awards',
                 '데이터셋 개방표준에 따른 계약정보': 'Procurement contracts'},
 'kr-15059466': {'일러두기조회': 'Data notes',
                 '방재기상관측지점일람표조회': 'Weather stations for disaster prevention',
                 '연요약자료조회': 'Annual weather summaries',
                 '지점별월요약자료조회': 'Monthly weather summaries by station'},
 'kr-15059468': {'중기전망조회': 'Medium-range outlook',
                 '중기육상예보조회': 'Medium-range land forecast',
                 '중기기온조회': 'Medium-range temperature',
                 '중기해상예보조회': 'Medium-range marine forecast'},
 'kr-15059581': {'정보공개재산조회': 'Disclosed government assets'},
 'kr-15059586': {'종목별상환내역조회': 'Mortgage repayments by issue',
                 '만기별상환내역조회': 'Mortgage repayments by maturity'},
 'kr-15059587': {'발행금액현황통계조회': 'Mortgage issuance amounts',
                 '발행금리현황통계조회': 'Mortgage issuance rates'},
 'kr-15059589': {'원본및이자지급내역조회': 'Mortgage principal and interest payments'},
 'kr-15059590': {'콜옵션행사내역조회': 'Mortgage call option exercises'},
 'kr-15059594': {'금융회사재무상태표조회': 'Financial institution balance sheets',
                 '금융회사요약재무제표조회': 'Financial statement summaries',
                 '금융회사손익계산서조회': 'Financial institution income statements'},
 'kr-15059598': {'건별거래조회': 'Repo transactions',
                 '매입증권별잔고금액조회': 'Repo balances by purchased security',
                 '통화별잔고금액조회': 'Repo balances by currency'},
 'kr-15059599': {'발행개요조회': 'Mortgage issuance overview',
                 '종목별예상만기조회': 'Expected maturities by issue',
                 '대상기초자산정보조회': 'Underlying mortgage assets'},
 'kr-15059600': {'모기지론종목기본정보조회': 'Mortgage security overview',
                 '배당이자지급관련정보조회': 'Dividend and interest payments',
                 '신용등급관련정보조회': 'Mortgage security credit ratings'},
 'kr-15059609': {'권리행사사유별일정조회': 'Stock rights events by reason'},
 'kr-15059612': {'주식대차종목순위조회': 'Securities lending rankings',
                 '주식종목별대차거래현황조회': 'Lending activity by stock',
                 '월별대차거래현황조회': 'Monthly securities lending',
                 '주식업종별참여현황조회': 'Stock lending by industry',
                 '내외국인대차잔고비교조회': 'Domestic and foreign lending balances',
                 '내외국인대차거래량조회': 'Domestic and foreign lending volume'},
 'kr-15059614': {'대부매각자산조회': 'State assets for lease or sale'},
 'kr-15061055': {'국가 위험물 정보 목록 조회': 'National hazardous materials directory',
                 '국가 위험물 정보 상세 조회': 'Hazardous materials record details'},
 'kr-15062495': {'경상남도 공원현황': 'Parks in South Gyeongsang Province'},
 'kr-15062543': {'경상남도 발전현황DB': 'Power generation in South Gyeongsang Province'},
 'kr-15062559': {'경상남도 사설학원 및 독서실 현황': 'Private academies and study rooms in South Gyeongsang '
                                       'Province'},
 'kr-15062799': {'경상남도 시군별,지목별 면적 정보': 'Land area by municipality and land category in South '
                                       'Gyeongsang Province'},
 'kr-15062847': {'경상남도 어선현황': 'Fishing vessels in South Gyeongsang Province'},
 'kr-15062888': {'경상남도 자동차등록현황 정보': 'Vehicle registrations in South Gyeongsang Province'},
 'kr-15062908': {'경상남도 주택현황 및 보급률 정보': 'Housing stock and supply rate in South Gyeongsang '
                                       'Province'},
 'kr-15062926': {'경상남도 학교 총개항 정보': 'School enrollment and staffing in South Gyeongsang '
                                   'Province'},
 'kr-15063096': {'국립원예특작과학원 버섯이미지 목록': 'Mushroom image catalog'},
 'kr-15064131': {'포유류표본 목록 검색': 'Mammal specimen search',
                 '포유류표본 상세정보 조회': 'Mammal specimen details',
                 '포유류도감 목록 검색': 'Mammal field guide search',
                 '포유류도감 상세정보 조회': 'Mammal field guide entry'},
 'kr-15064134': {'조류도감 상세정보 조회': 'Bird field guide entry',
                 '조류표본 목록 검색': 'Bird specimen search',
                 '조류표본 상세정보 조회': 'Bird specimen details',
                 '조류도감 목록 검색': 'Bird field guide search'},
 'kr-15068257': {'해양생태도 정보조회': 'Marine ecology map information'},
 'kr-15073891': {'의료기기 유해사례별 조치방법조회': 'Recorded actions for medical device adverse events'},
 'kr-15073894': {'의료기기 유해사례별 후속조치조회': 'Follow-up to reported medical device adverse events'},
 'kr-15074337': {'경상남도 해황조사 해역 카테고리': 'South Gyeongsang marine survey areas',
                 '경상남도 해황조사 지점 카테고리': 'Marine survey sites',
                 '경상남도 해황조사 종류 카테고리': 'Marine survey categories',
                 '경상남도 해황조사 결과': 'Marine survey results'},
 'kr-15075698': {'특성평가격자 WMS 조회': 'Marine assessment grid map (WMS)',
                 '특성평가격자 WFS 조회': 'Marine assessment grid features (WFS)'},
 'kr-15075713': {'해양공간 범위 WMS조회': 'Marine planning boundary map (WMS)',
                 '해양공간 범위 WFS조회': 'Marine planning boundary features (WFS)'},
 'kr-15075843': {'해양용도구역 WMS조회': 'Marine use zones map (WMS)',
                 '해양용도구역 WFS조회': 'Marine use zone features (WFS)'},
 'kr-15075844': {'해양용도구역이미결정된해양공간범위 WMS조회': 'Marine areas with designated uses (WMS)',
                 '해양용도구역이미결정된해양공간범위 WFS조회': 'Designated marine area features (WFS)'}}
HOST = 'https://www.data.go.kr'
AGENT = 'CommonIndices/0.1 (documentation review; https://commonindices.com)'


def route(key):
    assert re.fullmatch(r'kr-15[0-9]{6}', key)
    return f'{HOST}/data/{key[3:]}/openapi.do'


def retrieve(url):
    command = ['curl', '--proto', '=https', '--max-time', '20', '--max-filesize',
               '524288', '--fail', '--header', 'Accept: text/markdown,text/html;q=0.8',
               '--user-agent', AGENT, '--silent', '--show-error', '-w', '%{http_code}', url]
    response = subprocess.check_output(command).decode('utf8')
    if not response.endswith('200'):
        raise ValueError('Unexpected HTTP response at ' + url)
    return response[:-3]


def check(key, body):
    if f'- 식별자: {key[3:]}' not in body.splitlines() or route(key) not in body:
        raise ValueError('Unexpected document for ' + key)


def fetch(cache):
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    pending = [k for k in SERVICES if not (cache / (k + '.md')).is_file()]
    if not pending:
        return
    rules = RobotFileParser()
    rules.parse(retrieve(HOST + '/robots.txt').splitlines())
    for key in pending:
        url = route(key)
        if not rules.can_fetch(AGENT, url):
            raise ValueError('Disallowed by portal robots policy')
        time.sleep(max(3, rules.crawl_delay(AGENT) or 0))
        doc = retrieve(url)
        check(key, doc)
        with (cache / (key + '.md')).open('x', encoding='utf8') as file:
            file.write(doc)


FIELD_GLOSSES = {'kr-15058269': {'stdorgancd': 'Standards organization code',
                 'sginfoclass': 'Study group category',
                 'sginfoclass1': 'Study group category 1',
                 'sginfoclass2': 'Study group category 2',
                 'sginfoclass3': 'Study group category 3',
                 'stdfield_eng': 'Standards field in English',
                 'stdfield_kor': 'Standards field in Korean',
                 'declarercountry_adjust': 'Normalized declarant country',
                 'stdno': 'Standard number',
                 'startdeclaredate': 'Declaration start date',
                 'enddeclaredate': 'Declaration end date',
                 'oecdyn': 'OECD membership (Y/N)',
                 'club2050yn': '20-50 Club membership (Y/N)',
                 'applicant': 'KIPRIS applicant',
                 'inventor': 'KIPRIS inventor',
                 'inventtitle': 'KIPRIS invention title',
                 'declarer_adjust': 'Normalized declarant',
                 'ipc': 'KIPRIS IPC list',
                 'ipctitle': 'KIPRIS IPC name',
                 'ipclist': 'First IPC classification',
                 'productclass': 'KIPRIS product category',
                 'producttitle': 'KIPRIS product name',
                 'industryclass': 'KSIC industry classification',
                 'industrytitle': 'KSIC industry name',
                 'patno_org': 'Original patent number',
                 'appno': 'Patent application number',
                 'publicno': 'Patent publication number',
                 'regno': 'Patent registration number',
                 'cd': 'Code',
                 'cdclass': 'Code classification',
                 'cdtitle': 'Code name'},
 'kr-15097077': {'serviceKey': 'Service key',
                 'spot_id': 'Observation point ID',
                 'year': 'Year',
                 'month': 'Month',
                 'dtype': 'Road type',
                 'numOfRows': 'Results per page',
                 'pageNo': 'Page number',
                 'eqp_id': 'Traffic counter ID',
                 'datetime': 'Observation date and time'},
 'kr-15108846': {'aggrp_nm': 'Age band',
                 'ftns_fctr_nm': 'Fitness factor',
                 'ftns_lvl_nm': 'Fitness level',
                 'trng_nm': 'Exercise',
                 'tool_nm': 'Equipment',
                 'chck_se_nm': 'Assessment category',
                 'trng_plc_nm': 'Exercise venue',
                 'trng_part_nm': 'Body area',
                 'trng_step_nm': 'Exercise stage',
                 'trng_week_nm': 'Week of training',
                 'trng_sqnc_nm': 'Exercise order',
                 'trng_aim_nm': 'Exercise goal',
                 'trng_se_nm': 'Exercise category'},
 'kr-15110659': {'PRKPLCENO': 'Parking facility ID',
                 'PRKPLCENM': 'Parking lot name',
                 'PRKPLCESE': 'Public or private lot',
                 'PRKPLCETYPE': 'Street, off-street or attached parking',
                 'LNMADR': 'Land lot address',
                 'PRKCMPRT': 'Number of spaces',
                 'FEEDINGSE': 'Tariff zone',
                 'ENFORCESE': 'Vehicle rotation rule',
                 'OPERDAY': 'Operating days',
                 'WEEKDAYOPEROPENHHMM': 'Weekday opening time',
                 'WEEKDAYOPERCOLSEHHMM': 'Weekday closing time',
                 'SATOPEROPEROPENHHMM': 'Saturday opening time',
                 'SATOPERCLOSEHHMM': 'Saturday closing time',
                 'HOLIDAYOPEROPENHHMM': 'Holiday opening time',
                 'HOLIDAYCLOSEOPENHHMM': 'Holiday closing time',
                 'PARKINGCHRGEINFO': 'Paid, free or mixed parking',
                 'BASICTIME': 'Basic period in minutes',
                 'BASICCHARGE': 'Basic rate in won',
                 'ADDUNITTIME': 'Additional period in minutes',
                 'ADDUNITCHARGE': 'Additional rate in won',
                 'DAYCMMTKTADJTIME': 'Time at which the day rate applies',
                 'DAYCMMTKT': 'Day rate',
                 'MONTHCMMTKT': 'Monthly pass rate in won',
                 'METPAY': 'Payment method',
                 'LATITUDE': 'Entrance latitude',
                 'LONGITUDE': 'Entrance longitude',
                 'REFERENCEDATE': 'Reference date',
                 'RDNMADR': 'Street address',
                 'SPCMNT': 'Special conditions'},
 'kr-15056569': {'srchCRNm': 'Intersection name'},
 'kr-15056654': {'resultType': 'Requested data format'},
 'kr-15056856': {'mxtrNm': 'Cooperative name',
                 'csmtmktNm': 'Auction market name',
                 'mprcStdCode': 'Seafood standard code',
                 'mprcStdCodeNm': 'Seafood code name'},
 'kr-15057033': {'fromDate': 'Start date and time',
                 'toDate': 'End date and time',
                 'type': 'Requested data format'},
 'kr-15057106': {'anlDt': 'Analysis month'},
 'kr-15057368': {'positionX': 'X coordinate',
                 'positionY': 'Y coordinate',
                 'radius': 'Radius in metres',
                 'intpCode': 'Interpretation code',
                 'pnwlHistory': 'Update history code',
                 'changeCode': 'Change type',
                 'id': 'Farm map ID',
                 'pnuCode': 'Parcel code'},
 'kr-15057385': {'argDate': 'Production date'},
 'kr-15057586': {'sym': 'Start year and month',
                 'eym': 'End year and month',
                 'syear': 'Start year',
                 'eyear': 'End year'},
 'kr-15057689': {'mxtrCode': 'Cooperative code',
                 'arrCsmtmktCode': 'Auction market codes',
                 'arrMprcStdCode': 'Seafood codes',
                 'mxtrNm': 'Cooperative name',
                 'mprcStdCodeNm': 'Seafood code name'},
 'kr-15057999': {'SPL_INF_TP_CD': 'Supply category',
                 'CCR_CNNT_SYS_DS_CD': 'Customer service system code',
                 'PAN_ID': 'Notice ID',
                 'UPP_AIS_TP_CD': 'Parent listing type',
                 'AIS_TP_CD': 'Listing type'},
 'kr-15058121': {'type': 'Search field',
                 'metaMapNum': 'Map sheet number',
                 '_type': 'Response format'},
 'kr-15058399': {'meet': 'Racecourse code',
                 'pr_gubun': 'Horse, owner, trainer or jockey',
                 'pr_name': 'Name',
                 'pr_no': 'Unique ID'},
 'kr-15058410': {'ucodeList': 'District code', 'landUseNm': 'Land use'},
 'kr-15058629': {'stnId': 'Forecast office', 'regId': 'Forecast zone code'},
 'kr-15058815': {'bidNtceBgnDt': 'Tender notice start time',
                 'bidNtceEndDt': 'Tender notice end time',
                 'bsnsDivCd': 'Procurement category',
                 'opengBgnDt': 'Bid opening start time',
                 'opengEndDt': 'Bid opening end time',
                 'cntrctCnclsBgnDate': 'Contract signing start date',
                 'cntrctCnclsEndDate': 'Contract signing end date',
                 'type': 'Response format'},
 'kr-15059468': {'tmFc': 'Forecast publication time',
                 'stnId': 'Station number',
                 'regId': 'Forecast area code'},
 'kr-15059581': {'ntnlAstLctnSidoNm': 'Asset location by city or province'},
 'kr-15059587': {'rqdzPlanCd': 'Securitization plan code',
                 'scrsIssuYr': 'Security issuance year'},
 'kr-15059594': {'basDt': 'Reference date', 'bizYear': 'Fiscal year'},
 'kr-15059598': {'rpTrDt': 'Transaction date and time', 'basDt': 'Reference date'},
 'kr-15059599': {'mbsDtlCsfNm': 'Mortgage-backed security category',
                 'scrsIssuYr': 'Security issuance year'},
 'kr-15056812': {'resultType': 'Requested data format'},
 'kr-15057063': {'resultType': 'Requested data format'},
 'kr-15058009': {'resultType': 'Requested data format'},
 'kr-15059589': {'scrsIssuYr': 'Security issuance year'},
 'kr-15059590': {'scrsIssuYr': 'Security issuance year'},
 'kr-15059600': {'scrsIssuYr': 'Security issuance year'},
 'kr-15059609': {'basDt': 'Reference date',
                 'issuCmpyKsdCustNo': 'Issuer code at Korea Securities Depository',
                 'stckIssuCmpyNm': 'Stock issuer name'},
 'kr-15059612': {'basDt': 'Reference date',
                 'isinCdNm': 'International security identifier name',
                 'sicNm': 'Industry category'},
 'kr-15057963': {'anlDt': 'Analysis month'},
 'kr-15058655': {'positionX': 'X coordinate',
                 'positionY': 'Y coordinate',
                 'id': 'Farm map ID',
                 'pnuCode': 'Parcel code',
                 'year': 'Year'},
 'kr-15059466': {'month': 'Publication month', 'year': 'Publication year'},
 'kr-15059614': {'ntnlAstLccdNm': 'State asset category',
                 'ntnlAstLctnSidoNm': 'Asset location by city or province'},
 'kr-15061055': {'casNo': 'CAS number'},
 'kr-15063096': {'option': 'Order (7), family (9) or genus (13)', 'pageIndex': 'Page number'},
 'kr-15064131': {'st': 'Common or scientific name matching'},
 'kr-15064134': {'st': 'Common or scientific name matching'},
 'kr-15068257': {'grdcde': 'Grid code', 'rgncde': 'Sea area code'},
 'kr-15073891': {'TRGT_BSSH_NM': 'Company name',
                 'MDEQ_CSEF_RELAT': 'Device causal relationship'},
 'kr-15073894': {'TRGT_BSSH_NM': 'Company name',
                 'MDEQ_CSEF_RELAT': 'Device causal relationship',
                 'MDEQ_CSEF_RELAT_NM': 'Device causal relationship'},
 'kr-15074337': {'FG_CODE': 'Survey site code',
                 'FGS_CODE': 'Survey category code',
                 'SA_CODE': 'Sea area code'},
 'kr-15075698': {'cheval_grid_area_id': 'Assessment grid area ID',
                 'cheval_grid_msp_id': 'Assessment grid ID'},
 'kr-15075843': {'ntfc_cd': 'Marine use zone code',
                 'ntfc_year': 'Notice year',
                 'area_id': 'Area ID'},
 'kr-15075844': {'ntfc_cd': 'Marine use zone code',
                 'ntfc_year': 'Notice year',
                 'area_id': 'Area ID'}}


def fields(table, incoming, key):
    # Read only column labels, documented identifiers and literal requirement words.
    # Ignore all examples and unstructured descriptions except exact glossary hits.
    seen = set()
    selected = []
    for line in table.splitlines():
        if not line.startswith('|') or line.count('|') != 7:
            continue
        ko, name, _, req, _, description = (s.strip() for s in line[1:-1].split('|'))
        if name in seen or not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_.-]{0,49}(?:\{month\})?', name):
            continue
        seen.add(name)
        label = meaning(ko) if ko else meaning(description)
        if incoming and name == 'q1' and key in {'kr-15064131', 'kr-15064134'}:
            label = {'표본번호(anmlSmplNo)': 'Specimen number', '종ID(anmlSpecsId)': 'Species ID'}.get(description)
        if incoming and not label:
            label = FIELD_GLOSSES.get(key, {}).get(name)
        label = label or {'servicekey': 'Service key', 'pageno': 'Page number',
                          'numofrows': 'Results per page'}.get(name.casefold())
        if re.fullmatch(r'[가-힣A-Za-z0-9 .()/_⁻%·-]{1,46}', ko) and re.search('[가-힣]', ko):
            label = f'{label} · {ko}' if label else ko
        req = {'필': 'Required', '필수': 'Required', '옵': 'Optional',
               '옵션': 'Optional', '선택': 'Optional'}.get(req) if incoming else None
        info = ' · '.join(filter(None, (label, req)))
        selected.append([name, info] if info else name)
    return selected


def parse(key, body):
    check(key, body)
    ops = []
    for chunk in re.split(r'^### [0-9]+\. ', body, flags=re.M)[1:]:
        heading = chunk.splitlines()[0].strip()
        if heading not in SERVICES[key]:
            continue
        parts = re.split(r'^#### (?:요청변수|출력결과)\s*$', chunk, flags=re.M)
        # WMS documents the image body in prose, with no tabular fields.
        if len(parts) == 2 and 'WMS' in heading and '맵 이미지' in body and '#### 요청변수' in chunk:
            ops.append({'title': SERVICES[key][heading] + ' · ' + heading,
                        'inputs': fields(parts[1], True, key), 'outputs': ['Map image']})
            continue
        if len(parts) != 3 or not re.search(r'#### 요청변수.*#### 출력결과', chunk, re.S):
            continue
        inputs = fields(parts[1], True, key)
        outputs = fields(parts[2], False, key)
        if outputs:
            ops.append({'title': SERVICES[key][heading] + ' · ' + heading,
                        'inputs': inputs, 'outputs': outputs})
    if not ops:
        return None
    record = {'status': 'docs', 'url': route(key), 'extra': REG,
              'reason': 'Korean public data portal · named functions and field tables',
              'note': 'The portal lists fields by function. Confirm the request URL and HTTP method in the provider’s guide.',
              'operations': ops}
    date = re.search(r'^- 수정일: (\d{4}-\d{2}-\d{2})$', body, re.M)
    if date:
        record['date'] = datetime.date.fromisoformat(date[1]).isoformat()
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    if args.fetch:
        fetch(args.cache)
    data = {}
    for key in SERVICES:
        item = parse(key, (args.cache / (key + '.md')).read_text(encoding='utf8'))
        if not item:
            raise ValueError('No reviewed operation tables for ' + key)
        data[key] = item
    print(len(data), 'services,', sum(len(item['operations']) for item in data.values()), 'functions')
    (HERE / 'korea_extra.json').write_text(
        json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
