import socket
socket.setdefaulttimeout(60.0) 

import streamlit as st
import pandas as pd
import numpy as np
import json
import gspread
from google.oauth2.service_account import Credentials
import traceback
from datetime import datetime, timedelta
import plotly.graph_objects as go 
import re 
import time
import calendar

st.set_page_config(page_title="충청호남팀 영업사원 주차별 VDT 목표 관리", layout="wide")
SHEET_URL = "https://docs.google.com/spreadsheets/d/1yZdc4BL5CHLwBQ2QGp8zD5_ov7LDKsEcnrONdQvDyHI/edit?gid=1748736055#gid=1748736055"

default_states = {
    'view_target': "충청호남팀 전체", 'hc_selector': "✨ 인원별 상세 실적 (선택하세요)", 
    'hc_dealer_filter': "전체 대리점",
    'view_mode': "주간 추이 (최근 8주)", 't_amt': True, 't_sales': False, 't_next': False,
    't_avg': False, 't_wd': False, 't_we': False, 't_walk': False, 't_move': False,
    't_est': False, 't_cnt': False, 't_rate': False, 't_unit': False, 
    't_onl': False, 't_can': False, 'show_comparison': False,
    'wow_prev': '전월동일누적분', 'wow_curr': '', 'custom_prev_date': None
}
for key, value in default_states.items():
    if key not in st.session_state:
        st.session_state[key] = value

metric_toggle_keys = ['t_amt', 't_sales', 't_next', 't_avg', 't_walk', 't_move', 't_est', 't_cnt', 't_rate', 't_unit', 't_onl', 't_can']
EXCLUDED_HCS = ["장재형", "강지인", "이민호"]

@st.cache_resource
def init_connection():
    try:
        creds_dict = json.loads(st.secrets["gcp"]["key"])
        creds = Credentials.from_service_account_info(
            creds_dict, 
            scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
        )
        return gspread.authorize(creds)
    except Exception as e:
        st.error(f"구글 API 키 오류: {e}")
        return None

client = init_connection()
current_date = datetime.now()
current_month = current_date.month

css_styles = [
    "<style>",
    "@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap');",
    "html, body, [class*='css'], [class*='st-'], th, td { font-family: 'Noto Sans KR', sans-serif !important; }",
    "div[data-testid='stTabs'] button { font-size: 15px !important; font-weight: 700 !important; color: #94a3b8 !important; }",
    "div[data-testid='stTabs'] button[aria-selected='true'] { color: #1d4ed8 !important; font-weight: 900 !important; border-bottom: 3px solid #1d4ed8 !important; }",
    "div[data-testid='stSelectbox'] div[data-baseweb='select'] > div { border: 2px solid #1e293b !important; background-color: #ffffff !important; color: #0f172a !important; font-weight: 900 !important; }",
    "div[data-testid='stSelectbox'] div[data-baseweb='select'] * { color: #0f172a !important; font-weight: 900 !important; }",
    ".vdt-table-container { width: 100%; max-height: 65vh; overflow: auto; border: 1px solid #cbd5e1; border-radius: 8px; margin-top: 10px; }",
    ".vdt-table-container::-webkit-scrollbar { width: 14px; height: 14px; }",
    ".vdt-table-container::-webkit-scrollbar-track { background: #f1f5f9; border-radius: 8px; }",
    ".vdt-table-container::-webkit-scrollbar-thumb { background: #94a3b8; border-radius: 8px; border: 3px solid #f1f5f9; }",
    ".vdt-table { width: 100%; border-collapse: collapse; font-size: 13px; white-space: nowrap; }",
    ".vdt-table tbody tr:hover { background-color: #dbeafe !important; font-weight: 900 !important; transition: all 0.1s ease-in-out; }",
    ".vdt-table tbody tr:hover td { background-color: transparent !important; color: #0f172a !important; }",
    ".vdt-table thead th { height: 34px; position: sticky; z-index: 10; }",
    ".vdt-table thead tr:nth-child(1) th { top: 0; }",
    ".vdt-table thead tr:nth-child(2) th { top: 33px; }",
    ".vdt-table thead tr:nth-child(3) th { top: 66px; }",
    ".vdt-table th { background-color: #0f172a; color: white; padding: 6px 8px; text-align: center; border: 1px solid #334155; font-weight: 700; }",
    ".vdt-table td { padding: 4px 8px; text-align: right; border: 1px solid #e2e8f0; }",
    ".title-box { background: linear-gradient(90deg, #1e3a8a 0%, #3b82f6 100%); color: white; padding: 12px 15px; border-radius: 8px; margin-bottom: 12px; }",
    "h1, h3, h4 { font-weight: 900 !important; margin: 0; }",
    "h1 { font-size: 16px !important; color: white !important; display:flex; align-items:center; }",
    "h4 { font-size: 14px !important; color: #1e293b !important; }",
    ".wow-table { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 13px; margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }",
    ".wow-table thead th { position: static !important; height: auto !important; vertical-align: middle !important; background-color: #1e293b; color: white; padding: 8px 4px !important; text-align: center; border: 1px solid #334155; font-weight: 900; font-size: 12px; line-height: 1.35 !important; word-break: keep-all; }",
    ".wow-table thead th.sub-th { background-color: #334155 !important; color: #e2e8f0 !important; font-size: 11px !important; font-weight: 700 !important; padding: 5px 2px !important; }",
    ".wow-table td { padding: 7px 3px; text-align: right; border: 1px solid #cbd5e1; background-color: white; font-size: 13px; font-weight: 700; letter-spacing: -0.3px; word-break: keep-all; vertical-align: middle; }",
    ".wow-table td.sub-td { font-size: 11.5px; background-color: #f8fafc; color: #334155; }",
    ".wow-up { color: #dc2626; font-weight: 900; }",
    ".wow-down { color: #2563eb; font-weight: 900; }",
    ".wow-same { color: #64748b; font-weight: 600; }",
    "div.stButton > button { background: #f8fafc !important; color: #020617 !important; font-size: 12px !important; font-weight: 900 !important; border-radius: 6px !important; padding: 4px 6px !important; border: 1px solid #94a3b8 !important; height: auto !important; min-height: 32px; border-bottom: 2px solid #64748b !important; transition: all 0.1s ease !important; }",
    "div.stButton > button[kind='primary'] { background: linear-gradient(180deg, #fee2e2 0%, #fecaca 100%) !important; color: #991b1b !important; border: 1px solid #f87171 !important; border-bottom: 2px solid #ef4444 !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(1) button { background-color: #faf5ff !important; border-color: #e9d5ff !important; color: #9333ea !important; border-bottom: 2px solid #d8b4fe !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(1) button[kind='primary'] { background: linear-gradient(180deg, #f3e8ff 0%, #e9d5ff 100%) !important; color: #3b0764 !important; border-bottom: 2px solid #7e22ce !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(3) button { background-color: #f0f9ff !important; border-color: #bae6fd !important; color: #0284c7 !important; border-bottom: 2px solid #7dd3fc !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(3) button[kind='primary'] { background: linear-gradient(180deg, #e0f2fe 0%, #bae6fd 100%) !important; color: #082f49 !important; border-bottom: 2px solid #0284c7 !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(9) button { background-color: #f0fdf4 !important; border-color: #bbf7d0 !important; color: #16a34a !important; border-bottom: 2px solid #86efac !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(9) button[kind='primary'] { background: linear-gradient(180deg, #dcfce7 0%, #bbf7d0 100%) !important; color: #052e16 !important; border-bottom: 2px solid #16a34a !important; }",
    ".chart-btn-group { font-size: 11px; font-weight: 800; color: #475569; background: #e2e8f0; border-radius: 4px; padding: 2px 0; text-align: center; margin-bottom: 4px; border: 1px solid #cbd5e1;}",
    ".chart-btn-group-filter { font-size: 11px; font-weight: 900; color: #1e3a8a; background: #dbeafe; border-radius: 4px; padding: 2px 0; text-align: center; margin-bottom: 4px; border: 1px solid #93c5fd;}",
    ".mode-toggle { font-size: 14px; font-weight: 900; color: #0f172a; display:flex; align-items:center; gap:10px;}",
    "</style>"
]
st.markdown("".join(css_styles), unsafe_allow_html=True)

title_html = [
    "<div class='title-box'><h1>📊 충청호남팀 VDT 종합 관리 ",
    f"<span style='font-size:13px; font-weight:normal; color:#bae6fd; margin-left:10px;'>({current_date.strftime('%y년 %m월 %d일')} 기준)</span></h1></div>"
]
st.markdown("".join(title_html), unsafe_allow_html=True)

def clean_str(val): return re.sub(r'\s+', '', str(val))
def safe_get(row, idx): return str(row[idx]).strip() if len(row) > idx else ""

def clean_val(v):
    if not v or pd.isna(v): return 0.0
    v_str = str(v).replace('%', '').replace(',', '').strip()
    m = 100000000 if '억' in v_str else (10000 if '만' in v_str else 1)
    match = re.search(r'-?\d+(?:\.\d+)?', v_str)
    if match:
        try:
            return float(match.group()) * m
        except ValueError:
            return 0.0
    return 0.0

def get_mapped_dealer(raw_d):
    c_d = clean_str(raw_d)
    if not c_d: return ""
    if any(k in c_d for k in ["한밭", "INT충청", "701347", "세종2"]): return "세종"
    for d_base in ["둔산", "목포", "세종", "충주", "광양", "여수", "익산"]:
        if c_d == d_base or c_d == f"{d_base}점":
            return d_base
    return raw_d.strip()

REGION_MAP = {"충청상권": ["둔산", "목포", "세종", "충주"], "호남상권": ["광양", "여수", "익산"]}

current_monday = current_date - timedelta(days=current_date.weekday())
trend_ranges, trend_labels = [], []
for i in range(7, -1, -1):
    w_start = current_monday - timedelta(weeks=i)
    w_end = w_start + timedelta(days=6)
    iso_week = w_start.isocalendar()[1]
    trend_ranges.append((w_start, w_end))
    trend_labels.append(f"▪️ {iso_week}주 ({w_start.strftime('%m.%d')}~{w_end.strftime('%m.%d')})")

def get_trend_week_idx(m, d, y=current_date.year):
    try:
        t_d = datetime(y, m, d).date()
        for i, (s, e) in enumerate(trend_ranges):
            if s.date() <= t_d <= e.date(): return i
    except: pass
    return -1

def get_prev_month_date(dt_obj, months_back):
    m = dt_obj.month - months_back
    y = dt_obj.year
    while m <= 0:
        m += 12
        y -= 1
    last_day_of_target_month = calendar.monthrange(y, m)[1]
    target_d = min(dt_obj.day, last_day_of_target_month)
    return datetime(y, m, target_d).date()

def safe_api_call(func, *args, **kwargs):
    for attempt in range(6):
        try: return func(*args, **kwargs)
        except gspread.exceptions.APIError as e:
            if "429" in str(e) and attempt < 5:
                time.sleep(15 * (attempt + 1))
                continue
            raise e

@st.cache_data(ttl=600, show_spinner=False)
def fetch_sheets():
    if not client: return [], [], []
    sh = safe_api_call(client.open_by_url, SHEET_URL)
    all_ws_objs = safe_api_call(sh.worksheets)
    all_ws = [ws.title for ws in all_ws_objs]
    
    target_ws = sh.worksheet("주차별 목표 세팅")
    all_targets = safe_api_call(target_ws.get_all_values)
    
    daily_ws = None
    for ws in all_ws_objs:
        if "모음" in ws.title or "통합" in ws.title:
            daily_ws = ws
            break
            
    all_daily_data = safe_api_call(daily_ws.get_all_values) if daily_ws else []
    return all_targets, all_daily_data, all_ws

with st.spinner("🚀 최신 일보 데이터를 초고속으로 스캔하고 있습니다..."):
    all_targets, all_daily_data, all_ws = fetch_sheets()

if not all_daily_data:
    st.error("🚨 일보 데이터를 불러오지 못했습니다.")
    st.stop()

available_dates_set = set()
for row in all_daily_data:
    r_head = clean_str("".join([safe_get(row, i) for i in range(min(5, len(row)))]))
    match = re.search(r'(?:(20\d{2})[년/.-]\s*)?([01]?\d)[월/.-]\s*([0-3]?\d)일?', r_head)
    if match and ("일반" in r_head or "입주" in r_head or "점별" in r_head):
        y_str, m_str, d_str = match.groups()
        y = int(y_str) if y_str else current_date.year
        m, d = int(m_str), int(d_str)
        try:
            available_dates_set.add(datetime(y, m, d).date())
        except: pass

available_dates = sorted(list(available_dates_set))
max_date_in_sheet = available_dates[-1] if available_dates else current_date.date()
min_date_in_sheet = available_dates[0] if available_dates else None

is_weekly_selected = "▪️" in str(st.session_state.get('wow_curr', ''))

c_cal1, c_cal2 = st.columns([10, 2])
with c_cal2:
    st.markdown("<div style='font-size:13px; font-weight:900; color:#1e293b; margin-bottom:4px;'>조회 기준일 선택 📅</div>", unsafe_allow_html=True)
    selected_date = st.date_input(
        "기준일", 
        value=max_date_in_sheet, 
        min_value=min_date_in_sheet, 
        max_value=current_date.date(), 
        disabled=is_weekly_selected, 
        label_visibility="collapsed"
    )
    if is_weekly_selected:
        st.markdown("<div style='font-size:11px; color:#ef4444; margin-top:2px; font-weight:bold;'>🔒 주간 실적 조회 중 (달력 잠김)</div>", unsafe_allow_html=True)

# 비교 기준일 직접 선택 시 기본값 세팅 (전월 동일일자 기준)
default_custom_prev = get_prev_month_date(selected_date, 1)
if min_date_in_sheet and default_custom_prev < min_date_in_sheet:
    default_custom_prev = min_date_in_sheet
if default_custom_prev > current_date.date():
    default_custom_prev = current_date.date()

if st.session_state.get('custom_prev_date') is None:
    st.session_state['custom_prev_date'] = default_custom_prev

curr_mtd_label = f"[{selected_date.month}/{selected_date.day}일]당월누적"
prev1_mtd_label = "전월동일누적분"
prev2_mtd_label = "전전월동일누적분"
prevy_mtd_label = "전년동일누적분"
custom_mtd_opt_label = "📅 날짜 직접 선택 (해당월 누적)"

mtd_labels = [curr_mtd_label, prev1_mtd_label, prev2_mtd_label, prevy_mtd_label, custom_mtd_opt_label]
curr_mtd_options = [curr_mtd_label, prev1_mtd_label, prev2_mtd_label, prevy_mtd_label]

all_normal_options = list(reversed(trend_labels))
curr_options = curr_mtd_options + all_normal_options

if not st.session_state.get('wow_curr') or str(st.session_state.get('wow_curr')).endswith("당월누적"):
    st.session_state['wow_curr'] = curr_mtd_label

custom_prev_dt_val = st.session_state['custom_prev_date']

def process_vdt_data(all_targets, all_daily_data, selected_date, mtd_labels, custom_prev_dt):
    hc_to_dealer_master, hc_info_dict, dealer_sales_sum = {}, {}, {}
    for row in all_targets[15:]:
        if len(row) > 17:
            raw_dealer, hc_name, tgt_str = str(row[14]).strip(), clean_str(row[15]), str(row[17]).strip()
            if not raw_dealer or not hc_name or hc_name.isdigit() or hc_name in ['HC', 'HC명', '영업사원', '이름']: continue
            d = get_mapped_dealer(raw_dealer)
            hc_to_dealer_master[hc_name] = d
            tgt = clean_val(tgt_str) / 1000.0  
            if hc_name in hc_info_dict: hc_info_dict[hc_name]['tgt'] += tgt
            else: hc_info_dict[hc_name] = {'dealer': d, 'tgt': tgt}
            dealer_sales_sum[d] = dealer_sales_sum.get(d, 0.0) + tgt

    hc_info_raw = [(v['dealer'], k, v['tgt']) for k, v in hc_info_dict.items()]
    
    week_row_idx, date_row_idx = -1, -1
    for i, row in enumerate(all_targets[:10]):
        rs = "".join(str(c) for c in row)
        if "주" in rs and re.search(r'\d+주', rs) and week_row_idx == -1: week_row_idx = i
        if (re.search(r'\d+/\d+', rs) or re.search(r'\d+\.\d+', rs)) and date_row_idx == -1: date_row_idx = i
    
    week_cols, date_headers = {}, {}
    if week_row_idx != -1:
        wr = all_targets[week_row_idx]
        dr = all_targets[date_row_idx] if date_row_idx != -1 else all_targets[week_row_idx+1]
        for col_idx, cv in enumerate(wr):
            c_val = str(cv).strip()
            if "주" in c_val and col_idx >= 1: 
                week_cols[c_val] = {'amt': col_idx, 'est': col_idx+1, 'cnt': col_idx+2}
                date_headers[c_val] = str(dr[col_idx]).strip() if col_idx < len(dr) else ""
            
    if not week_cols:
        week_cols = {'1주차': {'amt': 1, 'est': 2, 'cnt': 3}, '2주차': {'amt': 4, 'est': 5, 'cnt': 6}, '3주차': {'amt': 7, 'est': 8, 'cnt': 9}, '4주차': {'amt': 10, 'est': 11, 'cnt': 12}, '5주차': {'amt': 13, 'est': 14, 'cnt': 15}}
        date_headers = {k: k for k in week_cols}
        
    week_keys = list(week_cols.keys())
    date_to_target_week = {}
    cy = current_date.year
    for wk, d_str in date_headers.items():
        dt = re.findall(r'\d+', d_str)
        if len(dt) >= 4:
            try:
                m1, d1, m2, d2 = map(int, dt[:4])
                s_dt = datetime(cy, m1, d1)
                e_dt = datetime(cy + (1 if m1==12 and m2==1 else 0), m2, d2)
                c = s_dt
                while c <= e_dt:
                    date_to_target_week[(c.month, c.day)] = wk
                    c += timedelta(days=1)
            except: pass
        elif len(dt) >= 2:
            try: date_to_target_week[(int(dt[0]), int(dt[1]))] = wk
            except: pass

    dealer_targets = {}
    for row in all_targets[:15]: 
        if len(row) > 0 and str(row[0]).strip():
            rd = str(row[0]).strip()
            if rd in ['대리점명', '구분', '대리점']: continue
            d_name = get_mapped_dealer(rd)
            if d_name not in dealer_targets: dealer_targets[d_name] = {wk: {'amt': 0, 'est': 0, 'cnt': 0} for wk in week_keys}
            for wk, cols in week_cols.items():
                dealer_targets[d_name][wk]['amt'] += (clean_val(safe_get(row, cols['amt'])) / 1000.0) 
                dealer_targets[d_name][wk]['est'] += clean_val(safe_get(row, cols['est']))
                dealer_targets[d_name][wk]['cnt'] += clean_val(safe_get(row, cols['cnt']))

    existing_hcs = [clean_str(h) for d, h, t in hc_info_raw]
    
    daily_data = {}       
    raw_snapshots = {}
    daily_raw_totals = {} 
    
    sub_kw = ['합계', '소계', '총계', 'INT', '한밭', '위탁']
    exact_kw = ['목표', '사번', '비고', '계', '대리점', '대리점명', '이름', 'HC', 'HC명', '영업사원']
    dealer_names = ["둔산", "목포", "세종", "충주", "광양", "여수", "익산", "충청", "호남", "INT", "한밭"]
    curr_mode = ""
    last_valid_dealer = ""

    for r_idx, row in enumerate(all_daily_data):
        row_header = clean_str("".join([safe_get(row, i) for i in range(min(5, len(row)))]))
        
        if "일반" in row_header or "입주" in row_header or "점별" in row_header:
            date_match = re.search(r'(?:(20\d{2})[년/.-]\s*)?([01]?\d)[월/.-]\s*([0-3]?\d)일?', row_header)
            if date_match:
                ys, ms, ds = date_match.groups()
                y = int(ys) if ys else current_date.year
                try: cur_dt = datetime(y, int(ms), int(ds)).date()
                except: cur_dt = datetime.min.date()
                
            if "일반" in row_header: curr_mode = "일반"
            elif "입주" in row_header: curr_mode = "입주"
            elif "점별" in row_header: curr_mode = "점별"
            last_valid_dealer = ""
            continue
            
        if curr_mode == "일반" and len(row) > 3:
            raw_dealer = safe_get(row, 1) 
            if raw_dealer:
                cand_d = get_mapped_dealer(raw_dealer)
                if cand_d and not any(x in cand_d for x in sub_kw) and cand_d not in exact_kw:
                    last_valid_dealer = cand_d

            raw_hc = safe_get(row, 3) 
            if not raw_hc and len(row) > 1: raw_hc = raw_dealer 
            hc_name = clean_str(raw_hc.split('(')[0]) 
            hc_name = re.sub(r'\d+', '', hc_name) 
            
            is_dealer = get_mapped_dealer(hc_name) in dealer_names or hc_name in dealer_names
            if not hc_name or any(x in hc_name for x in sub_kw) or hc_name in exact_kw or is_dealer:
                continue
                
            cur_dealer = last_valid_dealer if last_valid_dealer else get_mapped_dealer(raw_dealer)
            mapped_d = hc_to_dealer_master.get(hc_name) or cur_dealer
            if hc_name not in hc_to_dealer_master and mapped_d:
                hc_to_dealer_master[hc_name] = mapped_d
            if hc_name not in existing_hcs:
                existing_hcs.append(hc_name)

            t_est, t_cnt = clean_val(safe_get(row, 4)), clean_val(safe_get(row, 5))
            t_amt = clean_val(safe_get(row, 15)) 
            t_sales = clean_val(safe_get(row, 18)) 
            
            if cur_dt != datetime.min.date() and cur_dt >= datetime(cur_dt.year, 10, 2).date():
                t_next = clean_val(safe_get(row, 24))       
                t_next_next = clean_val(safe_get(row, 25))  
            else:
                t_next = clean_val(safe_get(row, 23))       
                t_next_next = clean_val(safe_get(row, 24))  
            
            is_we = cur_dt.weekday() >= 5 if cur_dt != datetime.min.date() else False
            
            if cur_dt not in daily_data: daily_data[cur_dt] = {}
            if hc_name not in daily_data[cur_dt]: daily_data[cur_dt][hc_name] = {'amt':0, 'est':0, 'cnt':0, 'amt_we':0, 'amt_wd':0, 'amt_move':0, 'cnt_move':0}
            daily_data[cur_dt][hc_name]['amt'] += t_amt
            daily_data[cur_dt][hc_name]['est'] += t_est
            daily_data[cur_dt][hc_name]['cnt'] += t_cnt
            if is_we: daily_data[cur_dt][hc_name]['amt_we'] += t_amt
            else: daily_data[cur_dt][hc_name]['amt_wd'] += t_amt
                
            if cur_dt not in raw_snapshots: raw_snapshots[cur_dt] = {}
            if hc_name not in raw_snapshots[cur_dt]: raw_snapshots[cur_dt][hc_name] = {}
            
            raw_snapshots[cur_dt][hc_name]['sales'] = raw_snapshots[cur_dt][hc_name].get('sales', 0) + t_sales
            raw_snapshots[cur_dt][hc_name]['next'] = raw_snapshots[cur_dt][hc_name].get('next', 0) + t_next
            raw_snapshots[cur_dt][hc_name]['next_next'] = raw_snapshots[cur_dt][hc_name].get('next_next', 0) + t_next_next

            if cur_dt not in daily_raw_totals: daily_raw_totals[cur_dt] = {}
            if mapped_d not in daily_raw_totals[cur_dt]: daily_raw_totals[cur_dt][mapped_d] = {'has_normal': False, 'has_online': False, 'has_move_sales': False, 'sales': 0, 'sales_move': 0, 'next': 0, 'next_next': 0, 'online': 0, 'cancel': 0}
            daily_raw_totals[cur_dt][mapped_d]['has_normal'] = True
            daily_raw_totals[cur_dt][mapped_d]['sales'] += t_sales
            daily_raw_totals[cur_dt][mapped_d]['next'] += t_next
            daily_raw_totals[cur_dt][mapped_d]['next_next'] += t_next_next

        elif curr_mode == "입주" and len(row) > 1:
            raw_dealer = safe_get(row, 1)
            raw_hc = safe_get(row, 1) 
            hc_name = clean_str(raw_hc.split('(')[0]) 
            hc_name = re.sub(r'\d+', '', hc_name) 
            
            is_dealer = get_mapped_dealer(hc_name) in dealer_names or hc_name in dealer_names
            if not hc_name or any(x in hc_name for x in sub_kw) or hc_name in exact_kw or is_dealer:
                continue
            
            mapped_d = hc_to_dealer_master.get(hc_name) or get_mapped_dealer(raw_dealer)
            if hc_name not in hc_to_dealer_master and mapped_d:
                hc_to_dealer_master[hc_name] = mapped_d
            if hc_name not in existing_hcs:
                existing_hcs.append(hc_name)
            
            dm = clean_val(safe_get(row, 12)) + clean_val(safe_get(row, 17))
            cm = clean_val(safe_get(row, 3))
            t_sales_move = clean_val(safe_get(row, 19))  # 입주일보 T열 (전산실적계 = 월 누적 입주매출)
            
            if cur_dt not in daily_data: daily_data[cur_dt] = {}
            if hc_name not in daily_data[cur_dt]: daily_data[cur_dt][hc_name] = {'amt':0, 'est':0, 'cnt':0, 'amt_we':0, 'amt_wd':0, 'amt_move':0, 'cnt_move':0}
            daily_data[cur_dt][hc_name]['amt_move'] += dm
            daily_data[cur_dt][hc_name]['cnt_move'] += cm

            if cur_dt not in raw_snapshots: raw_snapshots[cur_dt] = {}
            if hc_name not in raw_snapshots[cur_dt]: raw_snapshots[cur_dt][hc_name] = {}
            raw_snapshots[cur_dt][hc_name]['sales_move'] = raw_snapshots[cur_dt][hc_name].get('sales_move', 0) + t_sales_move

            if cur_dt not in daily_raw_totals: daily_raw_totals[cur_dt] = {}
            if mapped_d not in daily_raw_totals[cur_dt]: daily_raw_totals[cur_dt][mapped_d] = {'has_normal': False, 'has_online': False, 'has_move_sales': False, 'sales': 0, 'sales_move': 0, 'next': 0, 'next_next': 0, 'online': 0, 'cancel': 0}
            daily_raw_totals[cur_dt][mapped_d]['has_move_sales'] = True
            daily_raw_totals[cur_dt][mapped_d]['sales_move'] += t_sales_move

        elif curr_mode == "점별" and len(row) > 1:
            raw_dealer = safe_get(row, 1)
            raw_hc = safe_get(row, 1) 
            hc_name = clean_str(raw_hc.split('(')[0]) 
            hc_name = re.sub(r'\d+', '', hc_name) 
            
            is_dealer = get_mapped_dealer(hc_name) in dealer_names or hc_name in dealer_names
            if not hc_name or any(x in hc_name for x in sub_kw) or hc_name in exact_kw or is_dealer:
                continue
            
            mapped_d = hc_to_dealer_master.get(hc_name) or get_mapped_dealer(raw_dealer)
            if hc_name not in hc_to_dealer_master and mapped_d:
                hc_to_dealer_master[hc_name] = mapped_d
            if hc_name not in existing_hcs:
                existing_hcs.append(hc_name)
            
            t_online = clean_val(safe_get(row, 25)) 
            t_cancel = clean_val(safe_get(row, 37)) + clean_val(safe_get(row, 38)) 
            
            if cur_dt not in raw_snapshots: raw_snapshots[cur_dt] = {}
            if hc_name not in raw_snapshots[cur_dt]: raw_snapshots[cur_dt][hc_name] = {}
            
            raw_snapshots[cur_dt][hc_name]['online'] = raw_snapshots[cur_dt][hc_name].get('online', 0) + t_online
            raw_snapshots[cur_dt][hc_name]['cancel'] = raw_snapshots[cur_dt][hc_name].get('cancel', 0) + t_cancel

            if cur_dt not in daily_raw_totals: daily_raw_totals[cur_dt] = {}
            if mapped_d not in daily_raw_totals[cur_dt]: daily_raw_totals[cur_dt][mapped_d] = {'has_normal': False, 'has_online': False, 'has_move_sales': False, 'sales': 0, 'sales_move': 0, 'next': 0, 'next_next': 0, 'online': 0, 'cancel': 0}
            daily_raw_totals[cur_dt][mapped_d]['has_online'] = True
            daily_raw_totals[cur_dt][mapped_d]['online'] += t_online
            daily_raw_totals[cur_dt][mapped_d]['cancel'] += t_cancel

    valid_dealers = list(set(hc_to_dealer_master.values()))
    av_dates = sorted(list(set(daily_data.keys()).union(set(raw_snapshots.keys()))))
    
    if selected_date not in av_dates:
        valid_dates = [d for d in av_dates if d <= selected_date]
        eff_selected_date = max(valid_dates) if valid_dates else max_date_in_sheet
    else:
        eff_selected_date = selected_date

    def get_snap(target_d, hc, min_d=None):
        res = {'sales':0, 'sales_move':0, 'online':0, 'cancel':0, 'next':0, 'next_next':0}
        for metric in res.keys():
            valid = [d for d in raw_snapshots.keys() if d <= target_d and hc in raw_snapshots[d] and metric in raw_snapshots[d][hc]]
            if min_d: valid = [d for d in valid if d >= min_d]
            if valid:
                eff_d = max(valid)
                res[metric] = raw_snapshots[eff_d][hc][metric]
        return res

    def get_direct_group_snap(target_d, target_dealers, min_d=None):
        res = {'sales':0, 'sales_move':0, 'online':0, 'cancel':0, 'next':0, 'next_next':0}
        
        valid_n_dates = [d for d, dlrs in daily_raw_totals.items() if d <= target_d and any(v['has_normal'] for v in dlrs.values())]
        valid_o_dates = [d for d, dlrs in daily_raw_totals.items() if d <= target_d and any(v['has_online'] for v in dlrs.values())]
        valid_m_dates = [d for d, dlrs in daily_raw_totals.items() if d <= target_d and any(v.get('has_move_sales') for v in dlrs.values())]
        
        if min_d:
            valid_n_dates = [d for d in valid_n_dates if d >= min_d]
            valid_o_dates = [d for d in valid_o_dates if d >= min_d]
            valid_m_dates = [d for d in valid_m_dates if d >= min_d]
            
        eff_n = max(valid_n_dates) if valid_n_dates else None
        eff_o = max(valid_o_dates) if valid_o_dates else None
        eff_m = max(valid_m_dates) if valid_m_dates else None
        
        if eff_n:
            for d_name, vals in daily_raw_totals[eff_n].items():
                if target_dealers is None or d_name in target_dealers:
                    res['sales'] += vals['sales']
                    res['next'] += vals['next']
                    res['next_next'] += vals['next_next']
        if eff_o:
            for d_name, vals in daily_raw_totals[eff_o].items():
                if target_dealers is None or d_name in target_dealers:
                    res['online'] += vals['online']
                    res['cancel'] += vals['cancel']
        if eff_m:
            for d_name, vals in daily_raw_totals[eff_m].items():
                if target_dealers is None or d_name in target_dealers:
                    res['sales_move'] += vals.get('sales_move', 0)
        return res

    def get_single_hc_snap(target_d, hc, min_d=None):
        res = {'sales':0, 'sales_move':0, 'online':0, 'cancel':0, 'next':0, 'next_next':0}
        valid_n = [d for d, hcs in raw_snapshots.items() if d <= target_d and any('sales' in m for m in hcs.values())]
        valid_o = [d for d, hcs in raw_snapshots.items() if d <= target_d and any('online' in m for m in hcs.values())]
        valid_m = [d for d, hcs in raw_snapshots.items() if d <= target_d and any('sales_move' in m for m in hcs.values())]
        if min_d:
            valid_n = [d for d in valid_n if d >= min_d]
            valid_o = [d for d in valid_o if d >= min_d]
            valid_m = [d for d in valid_m if d >= min_d]
        eff_n = max(valid_n) if valid_n else None
        eff_o = max(valid_o) if valid_o else None
        eff_m = max(valid_m) if valid_m else None
        if eff_n and hc in raw_snapshots[eff_n]:
            res['sales'] = raw_snapshots[eff_n][hc].get('sales', 0)
            res['next'] = raw_snapshots[eff_n][hc].get('next', 0)
            res['next_next'] = raw_snapshots[eff_n][hc].get('next_next', 0)
        if eff_o and hc in raw_snapshots[eff_o]:
            res['online'] = raw_snapshots[eff_o][hc].get('online', 0)
            res['cancel'] = raw_snapshots[eff_o][hc].get('cancel', 0)
        if eff_m and hc in raw_snapshots[eff_m]:
            res['sales_move'] = raw_snapshots[eff_m][hc].get('sales_move', 0)
        return res

    def new_d(): return {'amt':0, 'est':0, 'cnt':0, 'amt_wd':0, 'amt_we':0, 'sales':0, 'sales_move':0, 'prev_carry':0, 'next_sales':0, 'amt_move':0, 'cnt_move':0, 'online':0, 'cancel':0}

    def calc_range_metrics(r_start, r_end, target_hcs, target_dealers=None, is_single_hc=False):
        item = new_d()
        curr = r_start
        while curr <= r_end:
            if curr in daily_data:
                for hc in target_hcs:
                    if hc in daily_data[curr]:
                        d_val = daily_data[curr][hc]
                        item['amt'] += d_val['amt']
                        item['est'] += d_val['est']
                        item['cnt'] += d_val['cnt']
                        item['amt_we'] += d_val['amt_we']
                        item['amt_wd'] += d_val['amt_wd']
                        item['amt_move'] += d_val['amt_move']
                        item['cnt_move'] += d_val.get('cnt_move', 0)
            curr += timedelta(days=1)

        snap_fn = (lambda d, md: get_single_hc_snap(d, target_hcs[0], md)) if is_single_hc else (lambda d, md: get_direct_group_snap(d, target_dealers, md))

        if r_start.year == r_end.year and r_start.month == r_end.month:
            m_start = r_start.replace(day=1)
            snap_end = snap_fn(r_end, m_start)
            snap_prev = snap_fn(r_start - timedelta(days=1), m_start)
            
            item['sales'] = snap_end['sales'] - snap_prev['sales']
            item['sales_move'] = snap_end['sales_move'] - snap_prev['sales_move']
            item['online'] = snap_end['online'] - snap_prev['online']
            item['cancel'] = snap_end['cancel'] - snap_prev['cancel']
            item['next_sales'] = snap_end['next'] - snap_prev['next']
        else:
            m1_end = (r_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            m1_start = r_start.replace(day=1)
            m2_start = r_end.replace(day=1)
            
            snap_m1_end = snap_fn(m1_end, m1_start)
            snap_m1_prev = snap_fn(r_start - timedelta(days=1), m1_start)
            snap_m2_end = snap_fn(r_end, m2_start)
            snap_m2_start = snap_fn(m2_start, m2_start)
            
            m1_sales = snap_m1_end['sales'] - snap_m1_prev['sales']
            m2_sales = snap_m2_end['sales'] - snap_m1_end['next']
            item['sales'] = m1_sales + m2_sales
            
            m1_smove = snap_m1_end['sales_move'] - snap_m1_prev['sales_move']
            m2_smove = snap_m2_end['sales_move']
            item['sales_move'] = m1_smove + m2_smove
            
            m1_online = snap_m1_end['online'] - snap_m1_prev['online']
            m1_cancel = snap_m1_end['cancel'] - snap_m1_prev['cancel']
            if r_end.day == 1:
                m2_online, m2_cancel = 0, 0
            else:
                m2_online = snap_m2_end['online'] - snap_m2_start['online']
                m2_cancel = snap_m2_end['cancel'] - snap_m2_start['cancel']
            item['online'] = m1_online + m2_online
            item['cancel'] = m1_cancel + m2_cancel
            
            m1_next = snap_m1_end['next'] - snap_m1_prev['next']
            m2_next = snap_m2_end['next'] - snap_m1_end['next_next']
            item['next_sales'] = m1_next + m2_next
        return item

    def get_day_filter_blocks(start_d, end_d, is_weekend):
        blocks = []
        cur = start_d
        b_start = None
        while cur <= end_d:
            match = (cur.weekday() >= 5) if is_weekend else (cur.weekday() < 5)
            if match:
                if b_start is None: b_start = cur
            else:
                if b_start is not None:
                    blocks.append((b_start, cur - timedelta(days=1)))
                    b_start = None
            cur += timedelta(days=1)
        if b_start is not None:
            blocks.append((b_start, end_d))
        return blocks

    def calc_weekly_net_increments(target_hcs, target_dealers=None, is_single_hc=False, day_filter=None):
        w_res = [new_d() for _ in range(8)]
        for i in range(8):
            s_dt = trend_ranges[i][0].date()
            e_dt = trend_ranges[i][1].date()
            if day_filter is None:
                w_res[i] = calc_range_metrics(s_dt, e_dt, target_hcs, target_dealers, is_single_hc)
            else:
                blocks = get_day_filter_blocks(s_dt, e_dt, is_weekend=(day_filter == 'WE'))
                for bs, be in blocks:
                    part = calc_range_metrics(bs, be, target_hcs, target_dealers, is_single_hc)
                    for k in w_res[i].keys():
                        w_res[i][k] += part[k]
        return w_res
    
    sorted_ym = sorted(list(set((d.year, d.month) for d in av_dates)))
    month_labels = [f"📊 [월마감] {y%100}년 {m}월" for y, m in sorted_ym]
    
    trend_hc_w = {hc: calc_weekly_net_increments([hc], is_single_hc=True) for hc in existing_hcs}
    trend_dlr_w = {d: calc_weekly_net_increments([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) == d], target_dealers=[d]) for d in valid_dealers}
    trend_reg_w = {reg: calc_weekly_net_increments([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) in dlrs], target_dealers=dlrs) for reg, dlrs in REGION_MAP.items()}
    trend_tot_w = calc_weekly_net_increments(existing_hcs, target_dealers=None)

    trend_hc_w_wd = {hc: calc_weekly_net_increments([hc], is_single_hc=True, day_filter='WD') for hc in existing_hcs}
    trend_dlr_w_wd = {d: calc_weekly_net_increments([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) == d], target_dealers=[d], day_filter='WD') for d in valid_dealers}
    trend_reg_w_wd = {reg: calc_weekly_net_increments([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) in dlrs], target_dealers=dlrs, day_filter='WD') for reg, dlrs in REGION_MAP.items()}
    trend_tot_w_wd = calc_weekly_net_increments(existing_hcs, target_dealers=None, day_filter='WD')

    trend_hc_w_we = {hc: calc_weekly_net_increments([hc], is_single_hc=True, day_filter='WE') for hc in existing_hcs}
    trend_dlr_w_we = {d: calc_weekly_net_increments([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) == d], target_dealers=[d], day_filter='WE') for d in valid_dealers}
    trend_reg_w_we = {reg: calc_weekly_net_increments([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) in dlrs], target_dealers=dlrs, day_filter='WE') for reg, dlrs in REGION_MAP.items()}
    trend_tot_w_we = calc_weekly_net_increments(existing_hcs, target_dealers=None, day_filter='WE')

    trend_hc_m = {hc: {lbl: new_d() for lbl in month_labels} for hc in existing_hcs}
    trend_hc_mtd = {hc: {lbl: new_d() for lbl in mtd_labels} for hc in existing_hcs}

    t_mtd = eff_selected_date
    t_prev1 = get_prev_month_date(eff_selected_date, 1)
    t_prev2 = get_prev_month_date(eff_selected_date, 2)
    try: t_prev_y = datetime(eff_selected_date.year - 1, eff_selected_date.month, eff_selected_date.day).date()
    except: t_prev_y = datetime(eff_selected_date.year - 1, eff_selected_date.month, eff_selected_date.day - 1).date()
    
    mtd_target_dates = {
        mtd_labels[0]: t_mtd,
        mtd_labels[1]: t_prev1,
        mtd_labels[2]: t_prev2,
        mtd_labels[3]: t_prev_y,
        mtd_labels[4]: custom_prev_dt
    }
    
    for hc in existing_hcs:
        for lbl, t_date in mtd_target_dates.items():
            m_start = t_date.replace(day=1)
            prev_m_end = m_start - timedelta(days=1)
            prev_m_start = prev_m_end.replace(day=1)
            
            snap = get_snap(t_date, hc, min_d=m_start)
            prev_m_snap = get_snap(prev_m_end, hc, min_d=prev_m_start)
            
            trend_hc_mtd[hc][lbl]['sales'] = snap['sales']
            trend_hc_mtd[hc][lbl]['sales_move'] = snap['sales_move']
            trend_hc_mtd[hc][lbl]['prev_carry'] = prev_m_snap['next']  # 직전 월 말일 일반일보 M+1 이월매출
            trend_hc_mtd[hc][lbl]['online'] = snap['online']
            trend_hc_mtd[hc][lbl]['cancel'] = snap['cancel']
            trend_hc_mtd[hc][lbl]['next_sales'] = snap['next']
            
            curr = m_start
            while curr <= t_date:
                if curr in daily_data and hc in daily_data[curr]:
                    d_val = daily_data[curr]
                    trend_hc_mtd[hc][lbl]['amt'] += d_val[hc]['amt']
                    trend_hc_mtd[hc][lbl]['est'] += d_val[hc]['est']
                    trend_hc_mtd[hc][lbl]['cnt'] += d_val[hc]['cnt']
                    trend_hc_mtd[hc][lbl]['amt_we'] += d_val[hc]['amt_we']
                    trend_hc_mtd[hc][lbl]['amt_wd'] += d_val[hc]['amt_wd']
                    trend_hc_mtd[hc][lbl]['amt_move'] += d_val[hc]['amt_move']
                    trend_hc_mtd[hc][lbl]['cnt_move'] += d_val[hc].get('cnt_move', 0)
                curr += timedelta(days=1)

    for hc in existing_hcs:
        for y, m in sorted_ym:
            lbl = f"📊 [월마감] {y%100}년 {m}월"
            m_start = datetime(y, m, 1).date()
            m_end = (m_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            prev_m_end = m_start - timedelta(days=1)
            prev_m_start = prev_m_end.replace(day=1)
            
            snap = get_snap(m_end, hc, min_d=m_start)
            prev_m_snap = get_snap(prev_m_end, hc, min_d=prev_m_start)
            
            trend_hc_m[hc][lbl]['sales'] = snap['sales']
            trend_hc_m[hc][lbl]['sales_move'] = snap['sales_move']
            trend_hc_m[hc][lbl]['prev_carry'] = prev_m_snap['next']  # 직전 월 말일 일반일보 M+1 이월매출
            trend_hc_m[hc][lbl]['online'] = snap['online']
            trend_hc_m[hc][lbl]['cancel'] = snap['cancel']
            trend_hc_m[hc][lbl]['next_sales'] = snap['next']
            
            curr = m_start
            while curr <= m_end:
                if curr in daily_data and hc in daily_data[curr]:
                    d_val = daily_data[curr]
                    trend_hc_m[hc][lbl]['amt'] += d_val[hc]['amt']
                    trend_hc_m[hc][lbl]['est'] += d_val[hc]['est']
                    trend_hc_m[hc][lbl]['cnt'] += d_val[hc]['cnt']
                    trend_hc_m[hc][lbl]['amt_we'] += d_val[hc]['amt_we']
                    trend_hc_m[hc][lbl]['amt_wd'] += d_val[hc]['amt_wd']
                    trend_hc_m[hc][lbl]['amt_move'] += d_val[hc]['amt_move']
                    trend_hc_m[hc][lbl]['cnt_move'] += d_val[hc].get('cnt_move', 0)
                curr += timedelta(days=1)

    trend_dlr_m = {d: {lbl: new_d() for lbl in month_labels} for d in valid_dealers}
    trend_dlr_mtd = {d: {lbl: new_d() for lbl in mtd_labels} for d in valid_dealers}
    trend_tot_m = {lbl: new_d() for lbl in month_labels}
    trend_tot_mtd = {lbl: new_d() for lbl in mtd_labels}
    
    keys_to_sum = ['sales', 'sales_move', 'prev_carry', 'next_sales', 'est', 'cnt', 'amt', 'amt_we', 'amt_wd', 'amt_move', 'cnt_move', 'online', 'cancel']
    for hc in existing_hcs:
        md = hc_to_dealer_master.get(hc, "기타")
        if md in valid_dealers:
            for lbl in month_labels:
                for k in keys_to_sum:
                    trend_dlr_m[md][lbl][k] += trend_hc_m[hc][lbl][k]
                    trend_tot_m[lbl][k] += trend_hc_m[hc][lbl][k]
            for lbl in mtd_labels:
                for k in keys_to_sum:
                    trend_dlr_mtd[md][lbl][k] += trend_hc_mtd[hc][lbl][k]
                    trend_tot_mtd[lbl][k] += trend_hc_mtd[hc][lbl][k]

    trend_reg_m = {k: {lbl: new_d() for lbl in month_labels} for k in REGION_MAP.keys()}
    trend_reg_mtd = {k: {lbl: new_d() for lbl in mtd_labels} for k in REGION_MAP.keys()}
    
    for reg, dlrs in REGION_MAP.items():
        for d in dlrs:
            dm = trend_dlr_m.get(d, {lbl: new_d() for lbl in month_labels})
            dmtd = trend_dlr_mtd.get(d, {lbl: new_d() for lbl in mtd_labels})
            for lbl in month_labels:
                for k in keys_to_sum: trend_reg_m[reg][lbl][k] += dm[lbl][k]
            for lbl in mtd_labels:
                for k in keys_to_sum: trend_reg_mtd[reg][lbl][k] += dmtd[lbl][k]

    def calc_monthly_filtered(target_hcs, target_dealers=None, is_single_hc=False, day_filter='WD'):
        m_res = {lbl: new_d() for lbl in month_labels}
        for y, m in sorted_ym:
            lbl = f"📊 [월마감] {y%100}년 {m}월"
            m_start = datetime(y, m, 1).date()
            m_end = (m_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            blocks = get_day_filter_blocks(m_start, m_end, is_weekend=(day_filter == 'WE'))
            for bs, be in blocks:
                part = calc_range_metrics(bs, be, target_hcs, target_dealers, is_single_hc)
                for k in m_res[lbl].keys():
                    m_res[lbl][k] += part[k]
        return m_res

    trend_hc_m_wd = {hc: calc_monthly_filtered([hc], is_single_hc=True, day_filter='WD') for hc in existing_hcs}
    trend_dlr_m_wd = {d: calc_monthly_filtered([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) == d], target_dealers=[d], day_filter='WD') for d in valid_dealers}
    trend_reg_m_wd = {reg: calc_monthly_filtered([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) in dlrs], target_dealers=dlrs, day_filter='WD') for reg, dlrs in REGION_MAP.items()}
    trend_tot_m_wd = calc_monthly_filtered(existing_hcs, target_dealers=None, day_filter='WD')

    trend_hc_m_we = {hc: calc_monthly_filtered([hc], is_single_hc=True, day_filter='WE') for hc in existing_hcs}
    trend_dlr_m_we = {d: calc_monthly_filtered([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) == d], target_dealers=[d], day_filter='WE') for d in valid_dealers}
    trend_reg_m_we = {reg: calc_monthly_filtered([hc for hc in existing_hcs if hc_to_dealer_master.get(hc) in dlrs], target_dealers=dlrs, day_filter='WE') for reg, dlrs in REGION_MAP.items()}
    trend_tot_m_we = calc_monthly_filtered(existing_hcs, target_dealers=None, day_filter='WE')

    acts = {hc: {wk: {'amt': 0, 'est': 0, 'cnt': 0} for wk in week_keys} for hc in existing_hcs}
    month_acts = {hc: {'amt': 0, 'est': 0, 'cnt': 0} for hc in existing_hcs}
    rdm = {d: {'amt': 0, 'est': 0, 'cnt': 0} for d in valid_dealers}
    rdw = {d: {wk: {'amt': 0, 'est': 0, 'cnt': 0} for wk in week_keys} for d in valid_dealers}
    latest_sales_dict = {}

    for hc in existing_hcs:
        md = hc_to_dealer_master.get(hc, "기타")
        latest_sales_dict[hc] = get_snap(eff_selected_date, hc, min_d=eff_selected_date.replace(day=1)).get('sales', 0.0)
        
        for wk_lbl, d_str in date_headers.items():
            dt_match = re.findall(r'\d+', d_str)
            s_dt, e_dt = None, None
            if len(dt_match) >= 4:
                try:
                    s_dt = datetime(cy, int(dt_match[0]), int(dt_match[1])).date()
                    e_dt = datetime(cy + (1 if int(dt_match[0])==12 and int(dt_match[2])==1 else 0), int(dt_match[2]), int(dt_match[3])).date()
                except: pass
            elif len(dt_match) >= 2:
                try:
                    s_dt = datetime(cy, int(dt_match[0]), int(dt_match[1])).date()
                    e_dt = s_dt
                except: pass

            if s_dt and e_dt:
                curr = s_dt
                while curr <= e_dt:
                    if curr in daily_data and hc in daily_data[curr]:
                        d_val = daily_data[curr][hc]
                        acts[hc][wk_lbl]['amt'] += d_val['amt']
                        acts[hc][wk_lbl]['est'] += d_val['est']
                        acts[hc][wk_lbl]['cnt'] += d_val['cnt']
                        if md in valid_dealers:
                            rdw[md][wk_lbl]['amt'] += d_val['amt']
                            rdw[md][wk_lbl]['est'] += d_val['est']
                            rdw[md][wk_lbl]['cnt'] += d_val['cnt']
                    curr += timedelta(days=1)
                
        m_start = eff_selected_date.replace(day=1)
        curr = m_start
        while curr <= eff_selected_date:
            if curr in daily_data and hc in daily_data[curr]:
                d_val = daily_data[curr][hc]
                month_acts[hc]['amt'] += d_val['amt']
                month_acts[hc]['est'] += d_val['est']
                month_acts[hc]['cnt'] += d_val['cnt']
                if md in valid_dealers:
                    rdm[md]['amt'] += d_val['amt']
                    rdm[md]['est'] += d_val['est']
                    rdm[md]['cnt'] += d_val['cnt']
            curr += timedelta(days=1)

    dealer_active_hcs, dealer_sales_sum_active = {}, {}
    for d, hc, tgt in hc_info_raw:
        hc_c = clean_str(hc)
        if hc_c not in EXCLUDED_HCS:
            if d not in dealer_active_hcs: dealer_active_hcs[d] = []
            dealer_active_hcs[d].append(hc_c)
            
    for d, hc, tgt in hc_info_raw:
        al = dealer_active_hcs.get(d, [])
        if not al or clean_str(hc) in al: dealer_sales_sum_active[d] = dealer_sales_sum_active.get(d, 0.0) + tgt

    final_hc_sales_tgt, targets = {}, {}
    for d, hc, tgt in hc_info_raw:
        hc_c = clean_str(hc)
        wt = (tgt / dealer_sales_sum_active.get(d, 1.0)) if hc_c not in EXCLUDED_HCS and dealer_sales_sum_active.get(d, 0) > 0 else 0.0
        final_hc_sales_tgt[hc_c] = dealer_sales_sum.get(d, 0.0) * wt
        
        targets[hc_c] = {}
        for wk in week_keys:
            d_amt = dealer_targets.get(d, {}).get(wk, {}).get('amt', 0) * wt
            d_est = dealer_targets.get(d, {}).get(wk, {}).get('est', 0) * wt
            d_cnt = dealer_targets.get(d, {}).get(wk, {}).get('cnt', 0) * wt
            targets[hc_c][wk] = {'amt': d_amt, 'est': d_est, 'cnt': d_cnt}

    col_tuples = [
        ('기본정보', '대리점', '대리점'), ('기본정보', 'HC명', 'HC명'), 
        ('🎯 당월매출', '인별매출(천)', '목표'), ('🎯 당월매출', '인별매출(천)', 'ACT'), ('🎯 당월매출', '인별매출(천)', '달성율(%)'), 
        ('🌟 당월 합계', '계약액(천)', '목표'), ('🌟 당월 합계', '계약액(천)', 'ACT'), ('🌟 당월 합계', '계약액(천)', '달성율(%)'), 
        ('🌟 당월 합계', '견적건', '목표'), ('🌟 당월 합계', '견적건', 'ACT'), ('🌟 당월 합계', '견적건', '달성율(%)'), 
        ('🌟 당월 합계', '계약건', '목표'), ('🌟 당월 합계', '계약건', 'ACT'), ('🌟 당월 합계', '계약건', '달성율(%)')
    ]
    
    for wk in week_keys:
        wl = f"{wk} ({date_headers.get(wk, '')})"
        for k in ['계약액(천)', '견적건', '계약건']:
            col_tuples.extend([(wl, k, '목표'), (wl, k, 'ACT'), (wl, k, '달성율(%)')])
        
    columns = pd.MultiIndex.from_tuples(col_tuples, names=['주차', '항목', '구분'])
    rows = []
    
    for hc_c in existing_hcs:
        if hc_c in EXCLUDED_HCS: continue
        d = hc_to_dealer_master.get(hc_c, "기타")
        tgt = final_hc_sales_tgt.get(hc_c, 0.0)
        ma = month_acts.get(hc_c, {'amt':0,'est':0,'cnt':0})
        sa = latest_sales_dict.get(hc_c, 0.0)
        
        if tgt == 0.0 and ma['amt'] == 0 and ma['est'] == 0 and ma['cnt'] == 0 and sa == 0: continue
        
        tgt_amt_sum = sum([targets.get(hc_c, {}).get(wk, {}).get('amt', 0) for wk in week_keys])
        tgt_est_sum = sum([targets.get(hc_c, {}).get(wk, {}).get('est', 0) for wk in week_keys])
        tgt_cnt_sum = sum([targets.get(hc_c, {}).get(wk, {}).get('cnt', 0) for wk in week_keys])
        
        r_d = [
            d, hc_c, tgt, sa, 0.0, 
            tgt_amt_sum, ma['amt'], 0.0, 
            tgt_est_sum, ma['est'], 0.0, 
            tgt_cnt_sum, ma['cnt'], 0.0
        ]
        
        for wk in week_keys:
            t = targets.get(hc_c, {}).get(wk, {'amt':0,'est':0,'cnt':0})
            a = acts.get(hc_c, {}).get(wk, {'amt':0,'est':0,'cnt':0})
            r_d.extend([t['amt'], a['amt'], 0.0, t['est'], a['est'], 0.0, t['cnt'], a['cnt'], 0.0])
        rows.append(r_d)

    df = pd.DataFrame(rows, columns=columns)
    
    for c in df.columns[2:]:
        if c[2] == '달성율(%)': 
            tgt_col = pd.to_numeric(df[(c[0], c[1], '목표')], errors='coerce').fillna(0)
            act_col = pd.to_numeric(df[(c[0], c[1], 'ACT')], errors='coerce').fillna(0)
            df[c] = np.where(tgt_col > 0, (act_col / tgt_col * 100).round(0), 0)
    
    tp = {
        'W': {'hc': trend_hc_w, 'dlr': trend_dlr_w, 'tot': trend_tot_w, 'reg': trend_reg_w},
        'W_WD': {'hc': trend_hc_w_wd, 'dlr': trend_dlr_w_wd, 'tot': trend_tot_w_wd, 'reg': trend_reg_w_wd},
        'W_WE': {'hc': trend_hc_w_we, 'dlr': trend_dlr_w_we, 'tot': trend_tot_w_we, 'reg': trend_reg_w_we},
        'M': {'hc': trend_hc_m, 'dlr': trend_dlr_m, 'tot': trend_tot_m, 'reg': trend_reg_m},
        'M_WD': {'hc': trend_hc_m_wd, 'dlr': trend_dlr_m_wd, 'tot': trend_tot_m_wd, 'reg': trend_reg_m_wd},
        'M_WE': {'hc': trend_hc_m_we, 'dlr': trend_dlr_m_we, 'tot': trend_tot_m_we, 'reg': trend_reg_m_we},
        'MTD': {'hc': trend_hc_mtd, 'dlr': trend_dlr_mtd, 'tot': trend_tot_mtd, 'reg': trend_reg_mtd}
    }
    ctw = date_to_target_week.get((eff_selected_date.month, eff_selected_date.day), week_keys[-1] if week_keys else '1주차')
    return df, date_headers, hc_to_dealer_master, rdm, rdw, week_keys, tp, ctw, month_labels, eff_selected_date


if all_daily_data:
    (df_raw, date_headers, hc_to_dealer_master, rdm, rdw, 
     week_keys_list, trend_pack, CURRENT_TABLE_WEEK, month_labels, eff_selected_date) = process_vdt_data(
         all_targets, all_daily_data, selected_date, mtd_labels, custom_prev_dt_val
     )

    def calc_subtotals(df, rdm, rdw):
        if df.empty: return df
        rr = []
        d_c, h_c = ('기본정보', '대리점', '대리점'), ('기본정보', 'HC명', 'HC명')
        for d, grp in df.groupby(d_c, sort=False):
            for _, r in grp.iterrows(): rr.append(r)
            stot = grp.select_dtypes(include=[np.number]).sum()
            stot[d_c], stot[h_c] = d, "합계"
            if d in rdm:
                stot[('🌟 당월 합계', '계약액(천)', 'ACT')] = rdm[d]['amt']
                stot[('🌟 당월 합계', '견적건', 'ACT')] = rdm[d]['est']
                stot[('🌟 당월 합계', '계약건', 'ACT')] = rdm[d]['cnt']
            if d in rdw:
                for wk, wd in rdw[d].items():
                    wc = [c[0] for c in df.columns if wk in c[0]]
                    if wc:
                        w = wc[0]
                        stot[(w, '계약액(천)', 'ACT')] = wd['amt']
                        stot[(w, '견적건', 'ACT')] = wd['est']
                        stot[(w, '계약건', 'ACT')] = wd['cnt']
            
            for c in df.columns[2:]:
                if c[2] == '달성율(%)': 
                    tgt_val = float(stot.get((c[0],c[1],'목표'), 0) or 0)
                    act_val = float(stot.get((c[0],c[1],'ACT'), 0) or 0)
                    stot[c] = round((act_val / tgt_val * 100), 0) if tgt_val > 0 else 0.0
            rr.append(pd.Series(stot))

        gt = df.select_dtypes(include=[np.number]).sum()
        gt[d_c], gt[h_c] = "🌟 총계", "🌟 총계"
        gt[('🌟 당월 합계', '계약액(천)', 'ACT')] = sum([rdm.get(d, {}).get('amt', 0) for d in df[d_c].unique()])
        gt[('🌟 당월 합계', '견적건', 'ACT')] = sum([rdm.get(d, {}).get('est', 0) for d in df[d_c].unique()])
        gt[('🌟 당월 합계', '계약건', 'ACT')] = sum([rdm.get(d, {}).get('cnt', 0) for d in df[d_c].unique()])
        
        sd = df[d_c].unique()[0] if not df.empty else None
        if sd and sd in rdw:
            for wk in rdw[sd].keys():
                wc = [c[0] for c in df.columns if wk in c[0]]
                if wc:
                    w = wc[0]
                    gt[(w, '계약액(천)', 'ACT')] = sum([rdw.get(d, {}).get(wk, {}).get('amt', 0) for d in df[d_c].unique()])
                    gt[(w, '견적건', 'ACT')] = sum([rdw.get(d, {}).get(wk, {}).get('est', 0) for d in df[d_c].unique()])
                    gt[(w, '계약건', 'ACT')] = sum([rdw.get(d, {}).get(wk, {}).get('cnt', 0) for d in df[d_c].unique()])

        for c in df.columns[2:]:
            if c[2] == '달성율(%)': 
                tgt_val = float(gt.get((c[0],c[1],'목표'), 0) or 0)
                act_val = float(gt.get((c[0],c[1],'ACT'), 0) or 0)
                gt[c] = round((act_val / tgt_val * 100), 0) if tgt_val > 0 else 0.0
        rr.append(pd.Series(gt))
        return pd.DataFrame(rr)

    if not df_raw.empty:
        final_df = calc_subtotals(df_raw, rdm, rdw)
        
        def set_view(target):
            st.session_state['view_target'] = target
            st.session_state['hc_selector'] = "✨ 인원별 상세 실적 (선택하세요)"

        def on_hc_select():
            if st.session_state['hc_selector'] != "✨ 인원별 상세 실적 (선택하세요)":
                st.session_state['view_target'] = st.session_state['hc_selector']

        def sync_prev_from_org(): st.session_state['wow_prev'] = st.session_state['wow_prev_org']
        def sync_curr_from_org(): st.session_state['wow_curr'] = st.session_state['wow_curr_org']
        def sync_prev_from_hc(): st.session_state['wow_prev'] = st.session_state['wow_prev_hc']
        def sync_curr_from_hc(): st.session_state['wow_curr'] = st.session_state['wow_curr_hc']
        def sync_custom_dt_from_org(): st.session_state['custom_prev_date'] = st.session_state['custom_prev_dt_org']
        def sync_custom_dt_from_hc(): st.session_state['custom_prev_date'] = st.session_state['custom_prev_dt_hc']

        def btn_type(t): return "primary" if st.session_state.get('view_target') == t else "secondary"

        def short_period_name(lbl):
            s = str(lbl).replace("▪️", "").replace("📊", "").replace("🌟", "").replace("📅", "").strip()
            if "(" in s:
                s = s.split("(")[0].strip()
            return s

        st.markdown("#### 💡 **주/월 종합지표 비교 (데이터 비교 선택)**")

        if st.session_state.get('wow_curr') not in curr_options:
            st.session_state['wow_curr'] = curr_options[0]
        sel_curr = st.session_state['wow_curr']

        # 당월/전월 등 누적 비교 모드일 때 '전월동일누적분' 기본 유지 + '📅 날짜 직접 선택' 활성화
        if sel_curr in curr_mtd_options:
            prev_options = [prev1_mtd_label, prev2_mtd_label, prevy_mtd_label, custom_mtd_opt_label]
        else:
            prev_options = all_normal_options

        if st.session_state.get('wow_prev') not in prev_options:
            st.session_state['wow_prev'] = prev_options[0]
        sel_prev = st.session_state['wow_prev']

        st.session_state['wow_curr_org'] = sel_curr
        st.session_state['wow_curr_hc'] = sel_curr
        st.session_state['wow_prev_org'] = sel_prev
        st.session_state['wow_prev_hc'] = sel_prev
        st.session_state['custom_prev_dt_org'] = st.session_state['custom_prev_date']
        st.session_state['custom_prev_dt_hc'] = st.session_state['custom_prev_date']

        vt = st.session_state['view_target']
        is_custom_prev_active = (sel_prev == custom_mtd_opt_label)

        tab_org, tab_hc = st.tabs(["🏢 조직별 비교 (전체·상권·대리점)", "👤 인원별 비교 (영업사원)"])

        with tab_org:
            st.markdown('<div id="org-buttons"></div>', unsafe_allow_html=True)
            c_o = st.columns([12, 2, 12, 9, 9, 9, 9, 2, 12, 9, 9, 9])
            with c_o[0]: 
                st.button("I 전체통합" if vt != "충청호남팀 전체" else "✅ 전체통합", key="btn_org_all", type=btn_type("충청호남팀 전체"), on_click=set_view, args=("충청호남팀 전체",), use_container_width=True)
            with c_o[1]: 
                st.markdown("<div style='text-align:center; padding-top:5px; color:#cbd5e1; font-weight:bold; font-size:16px;'>|</div>", unsafe_allow_html=True)
            with c_o[2]: 
                st.button("I 충청통합" if vt != "충청팀 통합" else "✅ 충청통합", key="btn_org_cc", type=btn_type("충청팀 통합"), on_click=set_view, args=("충청팀 통합",), use_container_width=True)
            with c_o[3]: 
                st.button("둔산" if vt != "둔산 대리점" else "✅ 둔산", key="btn_org_ds", type=btn_type("둔산 대리점"), on_click=set_view, args=("둔산 대리점",), use_container_width=True)
            with c_o[4]: 
                st.button("세종" if vt != "세종 대리점" else "✅ 세종", key="btn_org_sj", type=btn_type("세종 대리점"), on_click=set_view, args=("세종 대리점",), use_container_width=True)
            with c_o[5]: 
                st.button("목포" if vt != "목포 대리점" else "✅ 목포", key="btn_org_mp", type=btn_type("목포 대리점"), on_click=set_view, args=("목포 대리점",), use_container_width=True)
            with c_o[6]: 
                st.button("충주" if vt != "충주 대리점" else "✅ 충주", key="btn_org_cj", type=btn_type("충주 대리점"), on_click=set_view, args=("충주 대리점",), use_container_width=True)
            with c_o[7]: 
                st.markdown("<div style='text-align:center; padding-top:5px; color:#cbd5e1; font-weight:bold; font-size:16px;'>|</div>", unsafe_allow_html=True)
            with c_o[8]: 
                st.button("I 호남통합" if vt != "호남팀 통합" else "✅ 호남통합", key="btn_org_hn", type=btn_type("호남팀 통합"), on_click=set_view, args=("호남팀 통합",), use_container_width=True)
            with c_o[9]: 
                st.button("광양" if vt != "광양 대리점" else "✅ 광양", key="btn_org_gy", type=btn_type("광양 대리점"), on_click=set_view, args=("광양 대리점",), use_container_width=True)
            with c_o[10]: 
                st.button("익산" if vt != "익산 대리점" else "✅ 익산", key="btn_org_is", type=btn_type("익산 대리점"), on_click=set_view, args=("익산 대리점",), use_container_width=True)
            with c_o[11]: 
                st.button("여수" if vt != "여수 대리점" else "✅ 여수", key="btn_org_ys", type=btn_type("여수 대리점"), on_click=set_view, args=("여수 대리점",), use_container_width=True)

            if is_custom_prev_active:
                oc1, oc2, oc2_sub, oc3 = st.columns([2.2, 3.1, 1.8, 4.9])
                with oc1:
                    st.markdown("<div style='text-align:center; padding-top:28px; font-weight:900; color:#1e293b; font-size:14px;'>📅 기간 비교 선택 ➡️</div>", unsafe_allow_html=True)
                with oc2:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                    st.selectbox("비교 기준(조직)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_org", on_change=sync_prev_from_org, label_visibility="collapsed")
                with oc2_sub:
                    st.markdown("<div style='font-size:13px; font-weight:900; color:#2563eb; margin-bottom:4px;'>📌 비교 기준일 지정</div>", unsafe_allow_html=True)
                    st.date_input("비교 날짜 지정(조직)", min_value=min_date_in_sheet, max_value=current_date.date(), key="custom_prev_dt_org", on_change=sync_custom_dt_from_org, label_visibility="collapsed")
                with oc3:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(조직)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_org", on_change=sync_curr_from_org, label_visibility="collapsed")
            else:
                oc1, oc2, oc3 = st.columns([2.2, 4.9, 4.9])
                with oc1:
                    st.markdown("<div style='text-align:center; padding-top:28px; font-weight:900; color:#1e293b; font-size:14px;'>📅 기간 비교 선택 ➡️</div>", unsafe_allow_html=True)
                with oc2:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                    st.selectbox("비교 기준(조직)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_org", on_change=sync_prev_from_org, label_visibility="collapsed")
                with oc3:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(조직)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_org", on_change=sync_curr_from_org, label_visibility="collapsed")

        with tab_hc:
            all_hc_rows = [(r[('기본정보','대리점','대리점')], r[('기본정보','HC명','HC명')]) for _, r in final_df.iterrows() if r[('기본정보','HC명','HC명')] not in ["🌟 총계","합계","상권합계"] and r[('기본정보','HC명','HC명')] not in EXCLUDED_HCS]
            dealer_filter_opts = ["전체 대리점", "둔산", "세종", "목포", "충주", "광양", "익산", "여수"]
            
            hc_top1, hc_top2 = st.columns([3.5, 8.5])
            with hc_top1:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#1e293b; margin-bottom:4px;'>🏢 소속 대리점 필터</div>", unsafe_allow_html=True)
                sel_d_filter = st.selectbox("소속 대리점", options=dealer_filter_opts, key="hc_dealer_filter", label_visibility="collapsed")
            with hc_top2:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#1d4ed8; margin-bottom:4px;'>👤 영업사원 선택 (선택 시 즉시 지표 및 그래프 전환)</div>", unsafe_allow_html=True)
                filtered_hl = ["✨ 인원별 상세 실적 (선택하세요)"] + [
                    f"👤 {d_nm} - {h_nm}" for d_nm, h_nm in all_hc_rows 
                    if sel_d_filter == "전체 대리점" or d_nm == sel_d_filter
                ]
                if st.session_state.get('hc_selector') not in filtered_hl:
                    st.session_state['hc_selector'] = filtered_hl[0]
                st.selectbox("인원선택", options=filtered_hl, key='hc_selector', on_change=on_hc_select, label_visibility="collapsed")

            if is_custom_prev_active:
                hc_b1, hc_b2, hc_b2_sub, hc_b3 = st.columns([2.2, 3.1, 1.8, 4.9])
                with hc_b1:
                    st.markdown("<div style='text-align:center; padding-top:28px; font-weight:900; color:#1e293b; font-size:14px;'>📅 기간 비교 선택 ➡️</div>", unsafe_allow_html=True)
                with hc_b2:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                    st.selectbox("비교 기준(인원)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_hc", on_change=sync_prev_from_hc, label_visibility="collapsed")
                with hc_b2_sub:
                    st.markdown("<div style='font-size:13px; font-weight:900; color:#2563eb; margin-bottom:4px;'>📌 비교 기준일 지정</div>", unsafe_allow_html=True)
                    st.date_input("비교 날짜 지정(인원)", min_value=min_date_in_sheet, max_value=current_date.date(), key="custom_prev_dt_hc", on_change=sync_custom_dt_from_hc, label_visibility="collapsed")
                with hc_b3:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(인원)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_hc", on_change=sync_curr_from_hc, label_visibility="collapsed")
            else:
                hc_b1, hc_b2, hc_b3 = st.columns([2.2, 4.9, 4.9])
                with hc_b1:
                    st.markdown("<div style='text-align:center; padding-top:28px; font-weight:900; color:#1e293b; font-size:14px;'>📅 기간 비교 선택 ➡️</div>", unsafe_allow_html=True)
                with hc_b2:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                    st.selectbox("비교 기준(인원)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_hc", on_change=sync_prev_from_hc, label_visibility="collapsed")
                with hc_b3:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(인원)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_hc", on_change=sync_curr_from_hc, label_visibility="collapsed")

        vt = st.session_state['view_target']
        sel_prev = st.session_state['wow_prev']
        sel_curr = st.session_state['wow_curr']
        c_dt_disp = st.session_state['custom_prev_date']
        if sel_prev == custom_mtd_opt_label:
            prev_disp_label = f"[{c_dt_disp.month}/{c_dt_disp.day}일]지정누적" if c_dt_disp.year == selected_date.year else f"[{c_dt_disp.year%100}.{c_dt_disp.month}/{c_dt_disp.day}일]지정누적"
        else:
            prev_disp_label = str(sel_prev)
        
        def get_period_data(label, hc_or_dlr_key, day_filter=None):
            if label in trend_labels:
                idx = trend_labels.index(label)
                wk_key = 'W_WD' if day_filter == 'WD' else ('W_WE' if day_filter == 'WE' else 'W')
                if vt == "충청호남팀 전체": return trend_pack[wk_key]['tot'][idx]
                elif vt in ["충청팀 통합", "호남팀 통합"]: return trend_pack[wk_key]['reg'][hc_or_dlr_key][idx]
                elif "대리점" in vt: return trend_pack[wk_key]['dlr'].get(hc_or_dlr_key, [{'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for _ in range(8)])[idx]
                else: return trend_pack[wk_key]['hc'].get(hc_or_dlr_key, [{'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for _ in range(8)])[idx]
            elif label in month_labels:
                m_key = 'M_WD' if day_filter == 'WD' else ('M_WE' if day_filter == 'WE' else 'M')
                if vt == "충청호남팀 전체": return trend_pack[m_key]['tot'][label]
                elif vt in ["충청팀 통합", "호남팀 통합"]: return trend_pack[m_key]['reg'][hc_or_dlr_key][label]
                elif "대리점" in vt: return trend_pack[m_key]['dlr'].get(hc_or_dlr_key, {lbl: {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for lbl in month_labels})[label]
                else: return trend_pack[m_key]['hc'].get(hc_or_dlr_key, {lbl: {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for lbl in month_labels})[label]
            elif label in mtd_labels:
                if vt == "충청호남팀 전체": return trend_pack['MTD']['tot'][label]
                elif vt in ["충청팀 통합", "호남팀 통합"]: return trend_pack['MTD']['reg'][hc_or_dlr_key][label]
                elif "대리점" in vt: return trend_pack['MTD']['dlr'].get(hc_or_dlr_key, {lbl: {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for lbl in mtd_labels})[label]
                else: return trend_pack['MTD']['hc'].get(hc_or_dlr_key, {lbl: {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for lbl in mtd_labels})[label]
            return {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0}
        
        if vt == "충청호남팀 전체":
            ct, data_key = "충청호남팀 전체", "tot"
        elif vt in ["충청팀 통합", "호남팀 통합"]:
            ct, data_key = f"{vt}", "충청상권" if vt == "충청팀 통합" else "호남상권"
        elif "대리점" in vt: 
            td = vt.replace(" 대리점", "")
            ct, data_key = f"{td} 대리점", td
        else: 
            thc = vt.replace("👤 ", "").split(" - ")[1]
            ct, data_key = f"{thc} 님", thc
            
        def td_cell(val, p_val, is_unit=False, is_rate=False, is_sub=False):
            delta = val - p_val
            sub_cls = " class='sub-td'" if is_sub else ""
            if is_rate: 
                v_s = f"+{delta:.1f}p%" if delta > 0 else f"{delta:.1f}p%"
            else:
                pct_str = ""
                if p_val != 0:
                    pct_val = (delta / abs(p_val)) * 100
                    pct_str = f"<br><span style='font-size:10px; letter-spacing:-0.5px;'>({'+' if pct_val>0 else ''}{pct_val:.0f}%)</span>"
                
                if is_unit: v_s = f"+{int(delta):,}만{pct_str}" if delta > 0 else f"{int(delta):,}만{pct_str}"
                else: v_s = f"+{delta:,.0f}{pct_str}" if delta > 0 else f"{delta:,.0f}{pct_str}"
                
            if delta > 0: return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-up'>{v_s} 🔺</span></td>"
            elif delta < 0: return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-down'>{v_s} 🔻</span></td>"
            return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-same'>-</span></td>"

        def td_val(v, is_pct=False, is_unit=False, is_tgt=False, bg="", is_sub=False, border_r=""):
            s = f"{v:.1f}%" if is_pct else (f"{int(v):,}" if is_unit else f"{v:,.0f}")
            sub_cls = " class='sub-td'" if is_sub else ""
            c = "color: #1e3a8a; font-weight: 900;" if (is_tgt and not is_sub) else ("color: #1e40af; font-weight: 800;" if is_tgt else "font-weight: 600;")
            b = f"background-color:{bg};" if bg else ""
            br = f"border-right:{border_r};" if border_r else ""
            return f"<td{sub_cls} style='text-align:center; {c} {b} {br}'>{s}</td>"
            
        def td_val_str(v_str, is_tgt=False, bg="", is_sub=False):
            sub_cls = " class='sub-td'" if is_sub else ""
            c = "color: #1e3a8a; font-weight: 900;" if is_tgt else "font-weight: 600;"
            b = f"background-color:{bg};" if bg else ""
            return f"<td{sub_cls} style='text-align:center; {c} {b}'>{v_str}</td>"

        pv = get_period_data(sel_prev, data_key)
        tv = get_period_data(sel_curr, data_key)
        
        pa, ta = pv.get('amt',0), tv.get('amt',0)
        pm, tm = pv.get('amt_move',0), tv.get('amt_move',0)
        pw, tw = pa - pm, ta - tm

        p_carry, t_carry = pv.get('prev_carry',0), tv.get('prev_carry',0)

        ps, ts = pv.get('sales',0), tv.get('sales',0)
        ps_move, ts_move = pv.get('sales_move',0), tv.get('sales_move',0)
        ps_walk, ts_walk = ps - ps_move, ts - ts_move

        po, to = pv.get('online',0), tv.get('online',0)
        pe, te, pc, tc = pv.get('est',0), tv.get('est',0), pv.get('cnt',0), tv.get('cnt',0)
        p_can, t_can = pv.get('cancel',0), tv.get('cancel',0)
        
        pr, tr = (pc/pe*100) if pe>0 else 0, (tc/te*100) if te>0 else 0
        pu, tu = (pa/(pc*10)) if pc>0 else 0, (ta/(tc*10)) if tc>0 else 0
        
        po_pct = f"<br><span style='font-size:11px; font-weight:900; color:#0284c7;'>({po/ps*100:.0f}%)</span>" if ps > 0 else "<br><span style='font-size:11px; font-weight:900; color:#64748b;'>(0%)</span>"
        to_pct = f"<br><span style='font-size:11px; font-weight:900; color:#0284c7;'>({to/ts*100:.0f}%)</span>" if ts > 0 else "<br><span style='font-size:11px; font-weight:900; color:#64748b;'>(0%)</span>"

        curr_is_week = "▪️" in str(sel_curr)
        prev_is_week = "▪️" in str(sel_prev)

        closed_cell = "<td style='text-align:center; color:#94a3b8; background-color:#e2e8f0;'>-</td>"
        closed_sub = "<td class='sub-td' style='text-align:center; color:#94a3b8; background-color:#e2e8f0;'>-</td>"

        disp_pcarry = closed_cell if prev_is_week else td_val(p_carry, bg='#fffbeb')
        disp_tcarry = closed_cell if curr_is_week else td_val(t_carry, is_tgt=True, bg='#fffbeb')
        disp_diff_carry = closed_cell if (curr_is_week or prev_is_week) else td_cell(t_carry, p_carry)

        disp_ps = closed_cell if prev_is_week else td_val(ps, border_r="1px dashed #94a3b8")
        disp_psw = closed_sub if prev_is_week else td_val(ps_walk, is_sub=True)
        disp_psm = closed_sub if prev_is_week else td_val(ps_move, is_sub=True)

        disp_ts = closed_cell if curr_is_week else td_val(ts, is_tgt=True, border_r="1px dashed #94a3b8")
        disp_tsw = closed_sub if curr_is_week else td_val(ts_walk, is_tgt=True, is_sub=True)
        disp_tsm = closed_sub if curr_is_week else td_val(ts_move, is_tgt=True, is_sub=True)

        disp_diff_s = closed_cell if (curr_is_week or prev_is_week) else td_cell(ts, ps)
        disp_diff_sw = closed_sub if (curr_is_week or prev_is_week) else td_cell(ts_walk, ps_walk, is_sub=True)
        disp_diff_sm = closed_sub if (curr_is_week or prev_is_week) else td_cell(ts_move, ps_move, is_sub=True)

        disp_po = closed_cell if prev_is_week else td_val_str(f"{po:,.0f}{po_pct}")
        disp_to = closed_cell if curr_is_week else td_val_str(f"{to:,.0f}{to_pct}", is_tgt=True)
        disp_diff_o = closed_cell if (curr_is_week or prev_is_week) else td_cell(to, po)

        html_wow = '''
        <table class="wow-table" style="width: 100%; border: 2px solid #94a3b8; border-radius: 8px; overflow: hidden; margin-top: 8px;">
            <colgroup>
                <col style="width: 11%;">
                <col style="width: 7.5%;"><col style="width: 6.2%;"><col style="width: 6.2%;">
                <col style="width: 6.8%;">
                <col style="width: 7.5%;"><col style="width: 6.2%;"><col style="width: 6.2%;">
                <col style="width: 6.8%;">
                <col style="width: 5.5%;"><col style="width: 5.5%;">
                <col style="width: 5.5%;"><col style="width: 5.8%;"><col style="width: 6.8%;">
            </colgroup>
            <thead>
                <tr style="background-color: #1e293b; color: white;">
                    <th rowspan="2" style="border-right: 2px solid #94a3b8;">선택 대상<br><span style="font-size:11px; color:#fde047;">({CT})</span></th>
                    <th colspan="3" style="border-bottom: 1px solid #475569;">💰 총 계약액 (천원)</th>
                    <th rowspan="2" style="background-color:#292524; color:#fde68a;">📦 전월이월<br>(천원)</th>
                    <th colspan="3" style="border-bottom: 1px solid #475569;">💰 총 매출액 (천원)</th>
                    <th rowspan="2">💻 온라인매출<br>(천원)</th>
                    <th rowspan="2">📝 견적<br>(건)</th>
                    <th rowspan="2">🤝 계약<br>(건)</th>
                    <th rowspan="2">📊 계약률<br>(%)</th>
                    <th rowspan="2">💸 객단가<br>(만원)</th>
                    <th rowspan="2">📉 총 취소액<br>(천원)</th>
                </tr>
                <tr>
                    <th style="font-size:11.5px; border-right:1px dashed #64748b; padding:4px 2px !important;">합계</th>
                    <th class="sub-th">└ 워크인</th>
                    <th class="sub-th">└ 입주</th>
                    <th style="font-size:11.5px; border-right:1px dashed #64748b; padding:4px 2px !important;">합계</th>
                    <th class="sub-th">└ 워크인</th>
                    <th class="sub-th">└ 입주</th>
                </tr>
            </thead>
            <tbody>
                <tr style='background-color: #f8fafc;'>
                    <td style='text-align:center; font-weight:900; border-right:2px solid #94a3b8; color:#64748b; font-size:12px;'>{SEL_PREV}</td>
                    {TD_PA} {TD_PW} {TD_PM}
                    {DISP_PCARRY}
                    {DISP_PS} {DISP_PSW} {DISP_PSM}
                    {DISP_PO} {TD_PE} {TD_PC} {TD_PR} {TD_PU} {TD_PCAN}
                </tr>
                <tr style='background-color: white;'>
                    <td style='text-align:center; font-weight:900; color:#1e3a8a; border-right:2px solid #94a3b8; font-size:12px;'>{SEL_CURR}</td>
                    {TD_TA} {TD_TW} {TD_TM}
                    {DISP_TCARRY}
                    {DISP_TS} {DISP_TSW} {DISP_TSM}
                    {DISP_TO} {TD_TE} {TD_TC} {TD_TR} {TD_TU} {TD_TCAN}
                </tr>
                <tr style='background-color: #fef2f2;'>
                    <td style='text-align:center; font-weight:900; color:#b91c1c; border-right:2px solid #94a3b8; font-size:12px;'>지표 간 증감</td>
                    {DIFF_A} {DIFF_W} {DIFF_M}
                    {DIFF_CARRY}
                    {DIFF_S} {DIFF_SW} {DIFF_SM}
                    {DIFF_O} {DIFF_E} {DIFF_C} {DIFF_R} {DIFF_U} {DIFF_CAN}
                </tr>
            </tbody>
        </table>
        '''
        
        html_wow = html_wow.replace("{CT}", ct).replace("{SEL_PREV}", prev_disp_label).replace("{SEL_CURR}", str(sel_curr))
        html_wow = html_wow.replace("{TD_PA}", td_val(pa, border_r="1px dashed #94a3b8")).replace("{TD_PW}", td_val(pw, is_sub=True)).replace("{TD_PM}", td_val(pm, is_sub=True))
        html_wow = html_wow.replace("{DISP_PCARRY}", disp_pcarry)
        html_wow = html_wow.replace("{DISP_PS}", disp_ps).replace("{DISP_PSW}", disp_psw).replace("{DISP_PSM}", disp_psm)
        html_wow = html_wow.replace("{DISP_PO}", disp_po).replace("{TD_PE}", td_val(pe)).replace("{TD_PC}", td_val(pc)).replace("{TD_PR}", td_val(pr,True)).replace("{TD_PU}", td_val(pu,False,True)).replace("{TD_PCAN}", td_val(p_can))
        
        html_wow = html_wow.replace("{TD_TA}", td_val(ta,is_tgt=True, border_r="1px dashed #94a3b8")).replace("{TD_TW}", td_val(tw,is_tgt=True, is_sub=True)).replace("{TD_TM}", td_val(tm,is_tgt=True, is_sub=True))
        html_wow = html_wow.replace("{DISP_TCARRY}", disp_tcarry)
        html_wow = html_wow.replace("{DISP_TS}", disp_ts).replace("{DISP_TSW}", disp_tsw).replace("{DISP_TSM}", disp_tsm)
        html_wow = html_wow.replace("{DISP_TO}", disp_to).replace("{TD_TE}", td_val(te,is_tgt=True)).replace("{TD_TC}", td_val(tc,is_tgt=True)).replace("{TD_TR}", td_val(tr,True,is_tgt=True)).replace("{TD_TU}", td_val(tu,False,True,is_tgt=True)).replace("{TD_PCAN}", td_val(p_can)).replace("{TD_TCAN}", td_val(t_can,is_tgt=True))
        
        html_wow = html_wow.replace("{DIFF_A}", td_cell(ta,pa)).replace("{DIFF_W}", td_cell(tw,pw,is_sub=True)).replace("{DIFF_M}", td_cell(tm,pm,is_sub=True))
        html_wow = html_wow.replace("{DIFF_CARRY}", disp_diff_carry)
        html_wow = html_wow.replace("{DIFF_S}", disp_diff_s).replace("{DIFF_SW}", disp_diff_sw).replace("{DIFF_SM}", disp_diff_sm)
        html_wow = html_wow.replace("{DIFF_O}", disp_diff_o).replace("{DIFF_E}", td_cell(te,pe)).replace("{DIFF_C}", td_cell(tc,pc)).replace("{DIFF_R}", td_cell(tr,pr,is_rate=True)).replace("{DIFF_U}", td_cell(tu,pu,is_unit=True)).replace("{DIFF_CAN}", td_cell(t_can,p_can))
        
        st.markdown(html_wow, unsafe_allow_html=True)
        st.markdown("---")
                
        def toggle_state(key): st.session_state[key] = not st.session_state[key]

        def toggle_day_filter(key):
            other = 't_we' if key == 't_wd' else 't_wd'
            new_val = not st.session_state[key]
            st.session_state[key] = new_val
            if new_val:
                st.session_state[other] = False
                if not any(st.session_state[k] for k in metric_toggle_keys):
                    st.session_state['t_amt'] = True

        prev_short = short_period_name(prev_disp_label)
        curr_short = short_period_name(sel_curr)

        t_c1, t_c2, t_c3 = st.columns([4.7, 4.1, 1.2])
        with t_c1:
            filter_badge = ""
            if st.session_state['t_wd']:
                filter_badge += " <span style='background-color:#dbeafe; color:#1d4ed8; padding:3px 8px; border-radius:6px; font-size:12px; margin-left:6px; border:1px solid #93c5fd;'>⚡ 주중 기준</span>"
            elif st.session_state['t_we']:
                filter_badge += " <span style='background-color:#fee2e2; color:#dc2626; padding:3px 8px; border-radius:6px; font-size:12px; margin-left:6px; border:1px solid #fca5a5;'>⚡ 주말 기준</span>"
            if st.session_state['show_comparison']:
                filter_badge += f" <span style='background-color:#fef08a; color:#854d0e; padding:3px 8px; border-radius:6px; font-size:12px; margin-left:6px; border:1px solid #eab308;'>📊 비교 중: {prev_short} vs {curr_short}</span>"
            st.markdown(f"<h4>📈 {ct} 실적 추이 그래프{filter_badge}</h4>", unsafe_allow_html=True)
        with t_c2:
            st.markdown("<div class='mode-toggle'>", unsafe_allow_html=True)
            vm = st.radio("보기 기준", ["주간 추이 (최근 8주)", "월간 누적 추이", "🔥 최근 4주"], horizontal=True, label_visibility="collapsed", key='view_mode_selector')
            st.markdown("</div>", unsafe_allow_html=True)
        with t_c3:
            st.button("✅ 비교데이터 ON" if st.session_state['show_comparison'] else "📊 비교데이터 OFF", on_click=toggle_state, args=('show_comparison',), use_container_width=True, type="primary" if st.session_state['show_comparison'] else "secondary")
            
        is_m = "월간" in vm
        
        if "최근 4주" in vm:
            last_4_keys = week_keys_list[-4:] if len(week_keys_list) >= 4 else week_keys_list
            
            t_amts, a_amts = [], []
            search_key = "🌟 총계" if "전체" in vt else ("합계" if "통합" in vt or "대리점" in vt else data_key)
            
            for wk in last_4_keys:
                if "전체" in vt: row_data = final_df[final_df[('기본정보', 'HC명', 'HC명')] == search_key]
                elif "통합" in vt: 
                    d_list = REGION_MAP["충청상권" if "충청" in vt else "호남상권"]
                    row_data = final_df[(final_df[('기본정보', '대리점', '대리점')].isin(d_list)) & (final_df[('기본정보', 'HC명', 'HC명')] == "합계")].sum(numeric_only=True).to_frame().T
                elif "대리점" in vt: row_data = final_df[(final_df[('기본정보', '대리점', '대리점')] == data_key) & (final_df[('기본정보', 'HC명', 'HC명')] == "합계")]
                else: row_data = final_df[final_df[('기본정보', 'HC명', 'HC명')] == search_key]

                if not row_data.empty:
                    exact_col_name = f"{wk} ({date_headers.get(wk, '')})"
                    t_amts.append(row_data[(exact_col_name, '계약액(천)', '목표')].values[0] / 100000.0)
                    a_amts.append(row_data[(exact_col_name, '계약액(천)', 'ACT')].values[0] / 100000.0)
                else:
                    t_amts.append(0); a_amts.append(0)

            x_lbls = [f"<b>{wk} ({date_headers.get(wk, '')})</b>" for wk in last_4_keys]

            fig = go.Figure()
            fig.add_trace(go.Bar(name='목표 계약액', x=x_lbls, y=t_amts, marker_color='#94a3b8', text=[f"{v:.1f}억" for v in t_amts], textposition='auto'))
            fig.add_trace(go.Bar(name='실제 계약액', x=x_lbls, y=a_amts, marker_color='#2563eb', text=[f"<b>{v:.1f}억</b>" for v in a_amts], textposition='auto'))
            fig.update_layout(barmode='group', height=500, margin=dict(l=20, r=20, t=60, b=20), plot_bgcolor='white', legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="right", x=1))
            fig.update_yaxes(title="금액 (억)", gridcolor='#f1f5f9')
            fig.update_xaxes(showgrid=True, gridcolor='#f1f5f9', tickfont=dict(size=14, color='black'))
            st.plotly_chart(fig, use_container_width=True)
            
        else:
            la = month_labels if is_m else trend_labels
            la_chart = [f"<b>{l}</b>" for l in la] 
            
            active_day_filter = 'WD' if st.session_state['t_wd'] else ('WE' if st.session_state['t_we'] else None)
            if active_day_filter == 'WD': pack_key = 'M_WD' if is_m else 'W_WD'
            elif active_day_filter == 'WE': pack_key = 'M_WE' if is_m else 'W_WE'
            else: pack_key = 'M' if is_m else 'W'

            if vt == "충청호남팀 전체": sd = [trend_pack[pack_key]['tot'][l if is_m else trend_labels.index(l)] for l in la]
            elif vt in ["충청팀 통합", "호남팀 통합"]: sd = [trend_pack[pack_key]['reg'][data_key][l if is_m else trend_labels.index(l)] for l in la]
            elif "대리점" in vt: sd = [trend_pack[pack_key]['dlr'].get(data_key, {lbl: {'amt':0,'est':0,'cnt':0,'sales':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for lbl in la} if is_m else [{'amt':0,'est':0,'cnt':0,'sales':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for _ in range(8)])[l if is_m else trend_labels.index(l)] for l in la]
            else: sd = [trend_pack[pack_key]['hc'].get(data_key, {lbl: {'amt':0,'est':0,'cnt':0,'sales':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for lbl in la} if is_m else [{'amt':0,'est':0,'cnt':0,'sales':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0} for _ in range(8)])[l if is_m else trend_labels.index(l)] for l in la]
            
            g_c1, g_c2, g_c3, g_c4 = st.columns([4.8, 3.6, 1.8, 2.2])
            with g_c1:
                st.markdown("<div class='chart-btn-group'>💰 재무 지표</div>", unsafe_allow_html=True)
                c1, c2, c3, c4, c5 = st.columns(5)
                with c1: st.button("✅ 계약액" if st.session_state['t_amt'] else "계약액", on_click=toggle_state, args=('t_amt',), use_container_width=True, type="primary" if st.session_state['t_amt'] else "secondary")
                with c2: st.button("✅ 당월매출순증분" if st.session_state['t_sales'] else "당월매출순증분", on_click=toggle_state, args=('t_sales',), use_container_width=True, type="primary" if st.session_state['t_sales'] else "secondary")
                with c3: st.button("✅ 이월매출(순증분)" if st.session_state['t_next'] else "이월매출(순증분)", on_click=toggle_state, args=('t_next',), use_container_width=True, type="primary" if st.session_state['t_next'] else "secondary")
                with c4: st.button("✅ 온라인(순증분)" if st.session_state['t_onl'] else "온라인(순증분)", on_click=toggle_state, args=('t_onl',), use_container_width=True, type="primary" if st.session_state['t_onl'] else "secondary")
                with c5: st.button("✅ 평균(계약)" if st.session_state['t_avg'] else "평균(계약)", on_click=toggle_state, args=('t_avg',), use_container_width=True, type="primary" if st.session_state['t_avg'] else "secondary")
            with g_c2:
                st.markdown("<div class='chart-btn-group-filter'>⚡ 최상위 필터 (주중/주말) & 채널</div>", unsafe_allow_html=True)
                c1, c2, c3, c4 = st.columns([1.15, 1.15, 0.85, 0.85])
                with c1: st.button("✅ [전체필터] 주중" if st.session_state['t_wd'] else "⚡ [전체필터] 주중", on_click=toggle_day_filter, args=('t_wd',), use_container_width=True, type="primary" if st.session_state['t_wd'] else "secondary")
                with c2: st.button("✅ [전체필터] 주말" if st.session_state['t_we'] else "⚡ [전체필터] 주말", on_click=toggle_day_filter, args=('t_we',), use_container_width=True, type="primary" if st.session_state['t_we'] else "secondary")
                with c3: st.button("✅ 워크인" if st.session_state['t_walk'] else "워크인", on_click=toggle_state, args=('t_walk',), use_container_width=True, type="primary" if st.session_state['t_walk'] else "secondary")
                with c4: st.button("✅ 입주" if st.session_state['t_move'] else "입주", on_click=toggle_state, args=('t_move',), use_container_width=True, type="primary" if st.session_state['t_move'] else "secondary")
            with g_c3:
                st.markdown("<div class='chart-btn-group'>📝 건수 지표</div>", unsafe_allow_html=True)
                c1, c2 = st.columns(2)
                with c1: st.button("✅ 견적건" if st.session_state['t_est'] else "견적건", on_click=toggle_state, args=('t_est',), use_container_width=True, type="primary" if st.session_state['t_est'] else "secondary")
                with c2: st.button("✅ 계약건" if st.session_state['t_cnt'] else "계약건", on_click=toggle_state, args=('t_cnt',), use_container_width=True, type="primary" if st.session_state['t_cnt'] else "secondary")
            with g_c4:
                st.markdown("<div class='chart-btn-group'>📊 효율 지표</div>", unsafe_allow_html=True)
                c1, c2, c3 = st.columns(3)
                with c1: st.button("✅ 계약률" if st.session_state['t_rate'] else "계약률", on_click=toggle_state, args=('t_rate',), use_container_width=True, type="primary" if st.session_state['t_rate'] else "secondary")
                with c2: st.button("✅ 객단가" if st.session_state['t_unit'] else "객단가", on_click=toggle_state, args=('t_unit',), use_container_width=True, type="primary" if st.session_state['t_unit'] else "secondary")
                with c3: st.button("✅ 취소액" if st.session_state['t_can'] else "취소액", on_click=toggle_state, args=('t_can',), use_container_width=True, type="primary" if st.session_state['t_can'] else "secondary")
            
            y_a = [(w.get('amt', 0)/100000) for w in sd]
            y_s = [(w.get('sales', 0)/100000) for w in sd]
            y_n = [(w.get('next_sales', 0)/100000) for w in sd]
            y_onl = [(w.get('online', 0)/100000) for w in sd]
            y_can = [(w.get('cancel', 0)/100000) for w in sd]
            y_av = [sum(y_a)/len(y_a) if y_a else 0] * len(y_a)
            y_m = [(w.get('amt_move', 0)/100000) for w in sd]
            y_wk = [a - m for a, m in zip(y_a, y_m)]
            
            y_e = [w.get('est', 0) for w in sd]
            y_c = [w.get('cnt', 0) for w in sd]
            y_cm = [w.get('cnt_move', 0) for w in sd]
            y_cwk = [e - cm for e, cm in zip(y_e, y_cm)]
            
            ym_txt, yw_txt, y_onl_txt = [], [], []
            for w, m, a, o, s, cw, cm in zip(y_wk, y_m, y_a, y_onl, y_s, y_cwk, y_cm):
                if a != 0:
                    ym_txt.append(f"<b>{m:.2f}억</b> ({(m/a*100):.0f}%)<br><span style='font-size:12px; font-weight:900;'>{cm:,.0f}건</span>")
                    yw_txt.append(f"<b>{w:.2f}억</b> ({(w/a*100):.0f}%)<br><span style='font-size:12px; font-weight:900;'>{cw:,.0f}건</span>")
                else:
                    ym_txt.append(f"<b>{m:.2f}억</b><br><span style='font-size:12px; font-weight:900;'>{cm:,.0f}건</span>")
                    yw_txt.append(f"<b>{w:.2f}억</b><br><span style='font-size:12px; font-weight:900;'>{cw:,.0f}건</span>")
                    
                if s > 0:
                    y_onl_txt.append(f"<b>{o:.2f}억</b><br><span style='font-size:12px; font-weight:900;'>({(o/s*100):.0f}%)</span>")
                else:
                    y_onl_txt.append(f"<b>{o:.2f}억</b>")
            
            y_r = [(c/e*100) if e>0 else 0 for e, c in zip(y_e, y_c)]
            y_u = [(a*100000/(c*10)) if c>0 else 0 for a, c in zip(y_a, y_c)] 

            comp_pv = get_period_data(sel_prev, data_key, day_filter=active_day_filter)
            comp_tv = get_period_data(sel_curr, data_key, day_filter=active_day_filter)
            comp_y_extras = []
            
            def draw_comparison(key_name, label_title, y_array, line_color, yaxis='y', x_pos=0.5):
                if not st.session_state['show_comparison']: return
                
                if key_name == 'amt_walk':
                    p_val = (comp_pv.get('amt',0) - comp_pv.get('amt_move',0)) / 100000
                    t_val = (comp_tv.get('amt',0) - comp_tv.get('amt_move',0)) / 100000
                    is_rt, unit = False, "억"
                elif key_name == 'rate':
                    p_val = (comp_pv.get('cnt',0)/comp_pv.get('est',0)*100) if comp_pv.get('est',0) else 0
                    t_val = (comp_tv.get('cnt',0)/comp_tv.get('est',0)*100) if comp_tv.get('est',0) else 0
                    is_rt, unit = True, "%"
                elif key_name == 'unit':
                    p_val = (comp_pv.get('amt',0)*100000/(comp_pv.get('cnt',0)*10)) if comp_pv.get('cnt',0) else 0
                    t_val = (comp_tv.get('amt',0)*100000/(comp_tv.get('cnt',0)*10)) if comp_tv.get('cnt',0) else 0
                    is_rt, unit = False, "만"
                elif key_name in ['est', 'cnt']:
                    p_val = comp_pv.get(key_name, 0)
                    t_val = comp_tv.get(key_name, 0)
                    is_rt, unit = False, "건"
                else:
                    p_val = comp_pv.get(key_name, 0) / 100000
                    t_val = comp_tv.get(key_name, 0) / 100000
                    is_rt, unit = False, "억"
                
                if yaxis == 'y':
                    comp_y_extras.append(p_val)
                    
                delta = t_val - p_val
                val_fmt = ".1f" if is_rt else (".2f" if unit == "억" else ",.0f")
                
                if is_rt:
                    diff_str = f"{delta:+.1f}p%"
                else:
                    pct_val = (delta / abs(p_val) * 100) if p_val != 0 else 0
                    d_fmt = "+.2f" if unit == "억" else "+,.0f"
                    diff_str = f"{delta:{d_fmt}}{unit} ({pct_val:+.0f}%)"
                    
                arrow_s = "🔺" if delta > 0 else ("🔻" if delta < 0 else "-")
                tc = "#dc2626" if delta > 0 else ("#2563eb" if delta < 0 else "#475569")
                
                fig.add_shape(
                    type="line", xref="paper", yref=yaxis,
                    x0=0, x1=1, y0=p_val, y1=p_val,
                    line=dict(color=line_color, width=2.5, dash="dot")
                )
                
                box_html = (
                    f"<span style='color:{line_color};'>📌 [{label_title}] {prev_short} 기준: <b>{p_val:{val_fmt}}{unit}</b></span>"
                    f" &nbsp;|&nbsp; "
                    f"<span style='color:{tc};'>{curr_short} 대비 <b>{diff_str} {arrow_s}</b></span>"
                )
                fig.add_annotation(
                    xref="paper", yref=yaxis,
                    x=x_pos, y=p_val,
                    text=box_html,
                    showarrow=False,
                    xanchor="center", yanchor="middle",
                    font=dict(size=13, color="#0f172a"),
                    bgcolor="rgba(255, 255, 255, 0.96)",
                    bordercolor=line_color,
                    borderwidth=2,
                    borderpad=6
                )
                
                if sel_curr in la:
                    idx = la.index(sel_curr)
                    xp, yp = la_chart[idx], y_array[idx]
                    fig.add_trace(go.Scatter(
                        x=[xp], y=[yp], mode='markers', hoverinfo='skip',
                        marker=dict(size=26, color='rgba(0,0,0,0)', line=dict(color=line_color, width=4)),
                        showlegend=False, yaxis=yaxis
                    ))
                    
            if any([st.session_state[k] for k in metric_toggle_keys]):
                fig = go.Figure()
                ms = [10] * (len(la)-1) + [20]
                active_y_vals = []
                
                pos_move = ['top center' if v <= 0.02 else 'bottom center' for v in y_m]
                pos_can = ['top left' if v < 0 else 'bottom left' for v in y_can]
                pos_sales = ['top right' if v <= 0.02 else 'bottom right' for v in y_s]
                
                if st.session_state['t_amt']:
                    active_y_vals.extend(y_a)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_a, mode='lines+markers+text', name='계약액', text=[f"<b>{v:.2f}억</b>" for v in y_a], textposition='top center', cliponaxis=False, textfont=dict(size=15, color='black'), line=dict(color='#0f172a', width=4), marker=dict(size=ms, color=['#0f172a'] * (len(la)-1) + ['#dc2626'], line=dict(width=2, color='white'))))
                    draw_comparison('amt', '계약액', y_a, '#e11d48', 'y', x_pos=0.48)
                if st.session_state['t_sales']:
                    active_y_vals.extend(y_s)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_s, mode='lines+markers+text', name='당월매출순증분', text=[f"<b>{v:.2f}억</b>" for v in y_s], textposition=pos_sales, cliponaxis=False, textfont=dict(size=15, color='#0d9488'), line=dict(color='#14b8a6', width=3), marker=dict(size=ms, line=dict(width=2, color='white'))))
                    draw_comparison('sales', '당월매출순증분', y_s, '#0d9488', 'y', x_pos=0.54)
                if st.session_state['t_next']:
                    active_y_vals.extend(y_n)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_n, mode='lines+markers+text', name='이월매출(순증분)', text=[f"<b>{v:.2f}억</b>" for v in y_n], textposition='top left', cliponaxis=False, textfont=dict(size=15, color='#d97706'), line=dict(color='#f59e0b', width=3), marker=dict(size=ms, line=dict(width=2, color='white'))))
                    draw_comparison('next_sales', '이월매출', y_n, '#d97706', 'y', x_pos=0.44)
                if st.session_state['t_onl']:
                    active_y_vals.extend(y_onl)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_onl, mode='lines+markers+text', name='온라인매출(순증분)', text=y_onl_txt, textposition='top right', cliponaxis=False, textfont=dict(size=14, color='#0284c7'), line=dict(color='#38bdf8', width=3), marker=dict(size=ms, line=dict(width=2, color='white'))))
                    draw_comparison('online', '온라인매출', y_onl, '#0284c7', 'y', x_pos=0.58)
                
                if st.session_state['t_avg']: 
                    active_y_vals.extend(y_av)
                    avg_txt = [""] * len(la)
                    mid_idx = len(la) // 2
                    avg_txt[mid_idx] = f"<b>평균 {y_av[-1]:.2f}억</b>"
                    fig.add_trace(go.Scatter(x=la_chart, y=y_av, mode='lines+text', name='평균선', text=avg_txt, textposition='top center', cliponaxis=False, textfont=dict(size=18, color='#0f172a'), line=dict(color='#94a3b8', width=2, dash='dash')))
                    
                if st.session_state['t_walk']:
                    active_y_vals.extend(y_wk)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_wk, mode='lines+markers+text', name='워크인', text=yw_txt, textposition='top center', cliponaxis=False, textfont=dict(size=14, color='#f97316'), line=dict(color='#f97316', width=3, dash='dot'), marker=dict(size=ms, line=dict(width=2, color='white'))))
                    draw_comparison('amt_walk', '워크인', y_wk, '#ea580c', 'y', x_pos=0.38)
                if st.session_state['t_move']:
                    active_y_vals.extend(y_m)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_m, mode='lines+markers+text', name='입주', text=ym_txt, textposition=pos_move, cliponaxis=False, textfont=dict(size=14, color='#a855f7'), line=dict(color='#a855f7', width=3, dash='dot'), marker=dict(size=ms, line=dict(width=2, color='white'))))
                    draw_comparison('amt_move', '입주', y_m, '#9333ea', 'y', x_pos=0.62)
                if st.session_state['t_est']:
                    fig.add_trace(go.Scatter(x=la_chart, y=y_e, mode='lines+markers+text', name='견적건', text=[f"<b>{v:,.0f}건</b>" for v in y_e], textposition='top center', cliponaxis=False, textfont=dict(size=15, color='#4338ca'), line=dict(color='#4338ca', width=3), marker=dict(size=ms, line=dict(width=2, color='white')), yaxis='y2'))
                    draw_comparison('est', '견적건', y_e, '#4338ca', 'y2', x_pos=0.45)
                if st.session_state['t_cnt']:
                    fig.add_trace(go.Scatter(x=la_chart, y=y_c, mode='lines+markers+text', name='계약건', text=[f"<b>{v:,.0f}건</b>" for v in y_c], textposition='bottom center', cliponaxis=False, textfont=dict(size=15, color='#10b981'), line=dict(color='#10b981', width=3), marker=dict(size=ms, line=dict(width=2, color='white')), yaxis='y2'))
                    draw_comparison('cnt', '계약건', y_c, '#059669', 'y2', x_pos=0.55)
                if st.session_state['t_rate']:
                    fig.add_trace(go.Scatter(x=la_chart, y=y_r, mode='lines+markers+text', name='계약률', text=[f"<b>{v:.1f}%</b>" for v in y_r], textposition='top right', cliponaxis=False, textfont=dict(size=15, color='#ca8a04'), line=dict(color='#ca8a04', width=3), marker=dict(size=ms, line=dict(width=2, color='white')), yaxis='y3'))
                    draw_comparison('rate', '계약률', y_r, '#ca8a04', 'y3', x_pos=0.50)
                if st.session_state['t_unit']:
                    fig.add_trace(go.Scatter(x=la_chart, y=y_u, mode='lines+markers+text', name='객단가', text=[f"<b>{int(v):,}만</b>" for v in y_u], textposition='bottom left', cliponaxis=False, textfont=dict(size=15, color='#ec4899'), line=dict(color='#ec4899', width=3), marker=dict(size=ms, line=dict(width=2, color='white')), yaxis='y4'))
                    draw_comparison('unit', '객단가', y_u, '#db2777', 'y4', x_pos=0.50)
                if st.session_state['t_can']:
                    active_y_vals.extend(y_can)
                    fig.add_trace(go.Scatter(x=la_chart, y=y_can, mode='lines+markers+text', name='취소액', text=[f"<b>{v:.2f}억</b>" for v in y_can], textposition=pos_can, cliponaxis=False, textfont=dict(size=14, color='#9f1239'), line=dict(color='#e11d48', width=3, dash='dot'), marker=dict(size=ms, line=dict(width=2, color='white'))))
                    draw_comparison('cancel', '취소액', y_can, '#9f1239', 'y', x_pos=0.50)
                
                all_y_for_range = active_y_vals + comp_y_extras
                yaxis_cfg = dict(
                    title="", tickformat=".1f", ticksuffix="억", gridcolor='#f1f5f9',
                    zeroline=True, zerolinecolor='#cbd5e1', zerolinewidth=1.5
                )
                if all_y_for_range:
                    max_y = max(all_y_for_range)
                    min_y = min(all_y_for_range)
                    span = max(max_y - min_y, max(abs(max_y), 0.5))
                    cext = 1.35 if st.session_state['show_comparison'] else 1.28
                    y_top = max_y * cext if max_y > 0 else 0.5
                    if min_y < 0:
                        y_bot = min_y - max(span * 0.20, 0.14)
                    else:
                        y_bot = -max(span * 0.16, 0.10)
                    yaxis_cfg['range'] = [y_bot, y_top]
                    if max_y > 2.5:
                        yaxis_cfg['dtick'] = 0.5

                yaxis2_cfg = dict(title=dict(text="<b>건수 (건)</b>", font=dict(size=13, color='#ea580c')), overlaying='y', side='right', showgrid=False)
                active_cnt_vals = []
                if st.session_state['t_est']:
                    active_cnt_vals.extend(y_e)
                    if st.session_state['show_comparison']: active_cnt_vals.append(comp_pv.get('est', 0))
                if st.session_state['t_cnt']:
                    active_cnt_vals.extend(y_c)
                    if st.session_state['show_comparison']: active_cnt_vals.append(comp_pv.get('cnt', 0))
                if active_cnt_vals:
                    max_c = max(active_cnt_vals)
                    if max_c > 0:
                        cext_c = 1.35 if st.session_state['show_comparison'] else 1.28
                        yaxis2_cfg['range'] = [-max(max_c * 0.15, 2), max_c * cext_c]

                fig.update_layout(
                    height=600, margin=dict(l=35, r=35, t=80, b=60), plot_bgcolor='white', 
                    legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="right", x=1), 
                    annotations=list(fig.layout.annotations) + [dict(xref='paper', yref='paper', x=0, y=1.08, xanchor='left', yanchor='bottom', text='<b>금액 (억)</b>', font=dict(size=13, color='#1e3a8a'), showarrow=False)], 
                    yaxis=yaxis_cfg, 
                    yaxis2=yaxis2_cfg, 
                    yaxis3=dict(overlaying='y', visible=False), 
                    yaxis4=dict(overlaying='y', visible=False)
                )
                fig.update_xaxes(showgrid=True, gridcolor='#f1f5f9', tickfont=dict(size=14, color='black'), ticklabelstandoff=14)
                st.plotly_chart(fig, use_container_width=True)
            else: st.info("👆 위 세부 지표 버튼을 클릭하시면 실시간 꺾은선 그래프가 나타납니다.")
            
        st.markdown("---")

        tdr = date_headers.get(CURRENT_TABLE_WEEK, "")
        
        if "님" in ct:
            r_data = final_df[final_df[('기본정보', 'HC명', 'HC명')] == data_key]
            if not r_data.empty:
                t_amt = r_data[('🌟 당월 합계', '계약액(천)', '목표')].values[0]
                a_amt = r_data[('🌟 당월 합계', '계약액(천)', 'ACT')].values[0]
                pct_amt = r_data[('🌟 당월 합계', '계약액(천)', '달성율(%)')].values[0]
                
                t_c = '#047857' if pct_amt >= 100 else ('#ef4444' if pct_amt < 50 else '#ea580c')
                b_c = '#10b981' if pct_amt >= 100 else ('#ef4444' if pct_amt < 50 else '#f97316')
                b_w = min(pct_amt, 100)
                
                html_card = '''
                <div style="display:flex; gap:15px; margin-bottom:20px;">
                    <div style="flex:1; background:white; padding:15px; border-radius:10px; border:2px solid #e2e8f0; box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
                        <div style="font-size:13px; color:#64748b; font-weight:bold;">🎯 당월 계약액 목표 (천원)</div>
                        <div style="font-size:22px; font-weight:900; color:#0f172a;">{T_AMT}</div>
                    </div>
                    <div style="flex:1; background:white; padding:15px; border-radius:10px; border:2px solid #e2e8f0; box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
                        <div style="font-size:13px; color:#64748b; font-weight:bold;">🏆 현재 계약액 실적 (천원)</div>
                        <div style="font-size:22px; font-weight:900; color:#1d4ed8;">{A_AMT}</div>
                    </div>
                    <div style="flex:1; background:white; padding:15px; border-radius:10px; border:2px solid #e2e8f0; box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
                        <div style="font-size:13px; color:#64748b; font-weight:bold;">🔥 목표 달성율 (%)</div>
                        <div style="font-size:22px; font-weight:900; color:{T_C};">{PCT_AMT}%</div>
                        <div style="width:100%; background-color:#e2e8f0; height:6px; border-radius:3px; margin-top:5px;">
                            <div style="width:{B_W}%; background-color:{B_C}; height:100%; border-radius:3px;"></div>
                        </div>
                    </div>
                </div>
                '''
                
                html_card = html_card.replace("{T_AMT}", f"{t_amt:,.0f}").replace("{A_AMT}", f"{a_amt:,.0f}")
                html_card = html_card.replace("{PCT_AMT}", f"{pct_amt:,.0f}").replace("{T_C}", t_c)
                html_card = html_card.replace("{B_W}", str(b_w)).replace("{B_C}", b_c)
                
                st.markdown(html_card, unsafe_allow_html=True)

        st.markdown(f"<div style='background-color: #f8fafc; padding: 15px; border-left: 5px solid #3b82f6; border-radius: 5px; margin-bottom: 20px;'><h4 style='margin:0; color: #1e3a8a;'>📌 {current_month}월 {CURRENT_TABLE_WEEK} {tdr} 전체 VDT 현황 표 (기준일: {eff_selected_date})</h4></div>", unsafe_allow_html=True)
        
        uds = [d for d in final_df[('기본정보', '대리점', '대리점')].unique() if d not in ["🌟 총계", "충청상권", "호남상권"]]
        dcs = {d: ['#f8fafc', '#ffffff'][i%2] for i, d in enumerate(uds)}
        
        cws_s = [50, 70, 55, 55, 55, 55, 55, 55, 45, 45, 45, 45, 45, 45]
        cls_s = [sum(cws_s[:i]) for i in range(len(cws_s))]
        
        tab1, tab2 = st.tabs(["📊 핵심 요약 뷰 (달성률 게이지 적용)", "📆 주차별 상세 뷰 (필터 조회 기능)"])

        with tab1:
            hl_sum = ["<div class='vdt-table-container'><table class='vdt-table'><thead><tr>"]
            
            w_css = f"min-width:{cws_s[0]}px; max-width:{cws_s[0]}px;"
            hl_sum.append(f"<th rowspan='3' style='position:sticky; top:0; left:0; z-index:20; background-color:#0f172a; border-right:1px solid #cbd5e1; {w_css}'>대리점</th>")
            w_css = f"min-width:{cws_s[1]}px; max-width:{cws_s[1]}px;"
            hl_sum.append(f"<th rowspan='3' style='position:sticky; top:0; left:{cls_s[1]}px; z-index:20; background-color:#0f172a; border-right:2px solid #94a3b8; {w_css}'>HC명</th>")
            
            h1_list_sum = []
            for c in final_df.columns[2:14]:
                if c[0] not in h1_list_sum: h1_list_sum.append(c[0])
                    
            for h1 in h1_list_sum:
                sp = "position:sticky; top:0; background-color:#064e3b; color:#a7f3d0; border-top:2px solid #047857;"
                if h1 == '🎯 당월매출': hl_sum.append(f"<th colspan='3' style='{sp} left:{cls_s[2]}px; z-index:15; border-right:3px solid #1e293b;'>{h1}</th>")
                elif "🌟 당월 합계" in h1: hl_sum.append(f"<th colspan='9' style='{sp} left:{cls_s[5]}px; z-index:15; border-right:4px solid #94a3b8;'>{h1}</th>")
            hl_sum.append("</tr><tr>")
            
            for h1 in h1_list_sum:
                sp = "position:sticky; top:33px; background-color:#065f46; color:#a7f3d0;"
                if h1 == '🎯 당월매출': hl_sum.append(f"<th colspan='3' style='{sp} left:{cls_s[2]}px; z-index:15; border-right:3px solid #1e293b;'>인별매출(천)</th>")
                elif "🌟 당월 합계" in h1: hl_sum.append(f"<th colspan='3' style='{sp} left:{cls_s[5]}px; z-index:15;'>계약액(천)</th><th colspan='3' style='{sp} left:{cls_s[8]}px; z-index:15;'>견적건</th><th colspan='3' style='{sp} left:{cls_s[11]}px; z-index:15; border-right:4px solid #94a3b8;'>계약건</th>")
            hl_sum.append("</tr><tr>")
            
            for i, c in enumerate(final_df.columns[2:14]):
                ai = i + 2
                w_css = f"min-width:{cws_s[ai]}px; max-width:{cws_s[ai]}px;"
                sp = f"position:sticky; top:66px; background-color:#047857; color:#a7f3d0; left:{cls_s[ai]}px; z-index:15; {w_css}"
                if c[0]=='🎯 당월매출' and c[2]=='달성율(%)': sp += " border-right:3px solid #1e293b;"
                if "🌟 당월 합계" in c[0] and c[1]=='계약건' and c[2]=='달성율(%)': sp += " border-right:4px solid #94a3b8;"
                hl_sum.append(f"<th style='{sp}'>{c[2]}</th>")
            hl_sum.append("</tr></thead><tbody>")
            
            for _, r in final_df.iterrows():
                d, hc = r[('기본정보', '대리점', '대리점')], r[('기본정보', 'HC명', 'HC명')]
                bg, rb = ("#e2e8f0", "style='background-color:#e2e8f0;'") if hc in ["합계","상권합계"] else (("#cbd5e1", "style='background-color:#cbd5e1;'") if "🌟" in str(hc) else (dcs.get(d, '#ffffff'), f"style='background-color:{dcs.get(d, '#ffffff')};'"))
                
                w_css = f"min-width:{cws_s[0]}px; max-width:{cws_s[0]}px;"
                hl_sum.append(f"<tr {rb}><td class='text-center' style='position:sticky; left:0; z-index:6; border-right:1px solid #cbd5e1; {w_css}'>{d}</td>")
                w_css = f"min-width:{cws_s[1]}px; max-width:{cws_s[1]}px;"
                hl_sum.append(f"<td class='text-center' style='position:sticky; left:{cls_s[1]}px; z-index:6; border-right:2px solid #94a3b8; {w_css}'>{hc}</td>")
                
                for i, v in enumerate(r[2:14]):
                    ai, c = i + 2, final_df.columns[i + 2]
                    
                    if c[2] == '달성율(%)':
                        pct = min(max(v, 0), 100)
                        act_val = r.iloc[ai - 1] 
                        tgt_val = r.iloc[ai - 2]
                        
                        if hc in ["합계","상권합계"] or "🌟" in str(hc):
                            if v >= 100: bar_col = "rgba(139, 92, 246, 0.85)"
                            elif v < 50: bar_col = "rgba(225, 29, 72, 0.8)"
                            else: bar_col = "rgba(168, 85, 247, 0.75)"
                        else:
                            if v >= 100: bar_col = "rgba(5, 150, 105, 0.85)"
                            elif v < 50: bar_col = "rgba(220, 38, 38, 0.8)"
                            else: bar_col = "rgba(37, 99, 235, 0.75)"
                            
                        if v > 0:
                            txt_display = f"<span style='font-size:11px; color:#0f172a; font-weight:900;'>{act_val:,.0f} / {tgt_val:,.0f}</span> <span style='color:#000000; font-weight:900; margin-left:4px; font-size:13px;'>{v:.0f}%</span>"
                        else:
                            txt_display = f"<span style='font-size:12px; color:#0f172a; font-weight:900;'>0%</span>"
                            
                        sp = f"background: linear-gradient(90deg, {bar_col} {pct}%, transparent {pct}%);"
                    else:
                        sp = ""
                        txt_display = f"{v:,.0f}"
                        
                    w_css = f"min-width:{cws_s[ai]}px; max-width:{cws_s[ai]}px;"
                    sp += f" position:sticky; left:{cls_s[ai]}px; z-index:5; {w_css}"
                    if c[0]=='🎯 당월매출' and c[2]=='달성율(%)': sp += " border-right:3px solid #1e293b;"
                    if "🌟 당월 합계" in c[0] and c[1]=='계약건' and c[2]=='달성율(%)': sp += " border-right:4px solid #94a3b8;"
                    
                    hl_sum.append(f"<td style='{sp}'>{txt_display}</td>")
                hl_sum.append("</tr>")
            hl_sum.append("</tbody></table></div>")
            st.markdown("".join(hl_sum), unsafe_allow_html=True)

        with tab2:
            st.markdown("<div style='margin-bottom:10px; font-weight:bold; color:#475569;'>🔎 확인하고 싶은 주차를 선택하세요 (기본: 전체보기)</div>", unsafe_allow_html=True)
            wk_filter_options = ["전체 보기"] + [f"{wk} ({date_headers.get(wk, '')})" for wk in week_keys_list]
            wk_filter_sel = st.radio("주차별 필터", wk_filter_options, horizontal=True, label_visibility="collapsed")
            
            wk_filter = wk_filter_sel.split(" (")[0] if wk_filter_sel != "전체 보기" else "전체 보기"
            
            cws = [60,75,55,55,55,55,55,55,45,45,45,45,45,45]
            cls = [sum(cws[:i]) for i in range(len(cws))]
            
            hl = ["<div class='vdt-table-container'><table class='vdt-table'><thead><tr>"]
            
            w_css = f"min-width:{cws[0]}px; max-width:{cws[0]}px;"
            hl.append(f"<th rowspan='3' style='position:sticky; top:0; left:0; z-index:20; background-color:#0f172a; border-right:1px solid #cbd5e1; {w_css}'>대리점</th>")
            w_css = f"min-width:{cws[1]}px; max-width:{cws[1]}px;"
            hl.append(f"<th rowspan='3' style='position:sticky; top:0; left:{cls[1]}px; z-index:20; background-color:#0f172a; border-right:2px solid #94a3b8; {w_css}'>HC명</th>")
            
            h1_list = []
            for c in final_df.columns[2:]:
                if c[0] not in h1_list: h1_list.append(c[0])
                    
            for h1 in h1_list:
                if h1 not in ['🎯 당월매출', '🌟 당월 합계'] and wk_filter != "전체 보기" and wk_filter not in h1: continue
                    
                ic, im = CURRENT_TABLE_WEEK in h1, "당월" in h1
                sp = "position:sticky; top:0; " + ("background-color:#1e3a8a; border:3px solid #60a5fa;" if ic else ("background-color:#064e3b; color:#a7f3d0; border-top:2px solid #047857;" if im else "background-color:#0f172a;"))
                if h1 == '🎯 당월매출': hl.append(f"<th colspan='3' style='{sp} left:{cls[2]}px; z-index:15; border-right:3px solid #1e293b;'>{h1}</th>")
                elif "🌟 당월 합계" in h1: hl.append(f"<th colspan='9' style='{sp} left:{cls[5]}px; z-index:15; border-right:4px solid #94a3b8;'>{h1}</th>")
                else: hl.append(f"<th colspan='9' style='{sp} z-index:10;'>{h1}</th>")
            hl.append("</tr><tr>")
            
            for h1 in h1_list:
                if h1 not in ['🎯 당월매출', '🌟 당월 합계'] and wk_filter != "전체 보기" and wk_filter not in h1: continue
                    
                ic, im = CURRENT_TABLE_WEEK in h1, "당월" in h1
                sp = "position:sticky; top:33px; " + ("background-color:#1e40af; border-left:3px solid #60a5fa; border-right:3px solid #60a5fa;" if ic else ("background-color:#065f46; color:#a7f3d0;" if im else "background-color:#0f172a;"))
                if h1 == '🎯 당월매출': hl.append(f"<th colspan='3' style='{sp} left:{cls[2]}px; z-index:15; border-right:3px solid #1e293b;'>인별매출(천)</th>")
                elif "🌟 당월 합계" in h1: hl.append(f"<th colspan='3' style='{sp} left:{cls[5]}px; z-index:15;'>계약액(천)</th><th colspan='3' style='{sp} left:{cls[8]}px; z-index:15;'>견적건</th><th colspan='3' style='{sp} left:{cls[11]}px; z-index:15; border-right:4px solid #94a3b8;'>계약건</th>")
                else: hl.append(f"<th colspan='3' style='{sp} z-index:10;'>계약액(천)</th><th colspan='3' style='{sp} z-index:10;'>견적건</th><th colspan='3' style='{sp} z-index:10;'>계약건</th>")
            hl.append("</tr><tr>")
            
            for i, c in enumerate(final_df.columns[2:]):
                if c[0] not in ['🎯 당월매출', '🌟 당월 합계'] and wk_filter != "전체 보기" and wk_filter not in c[0]: continue
                    
                ai = i + 2
                ic, im = CURRENT_TABLE_WEEK in c[0], "당월" in c[0]
                sp = "position:sticky; top:66px; " + ("background-color:#1d4ed8; border-bottom:3px solid #60a5fa;" + ("border-left:3px solid #60a5fa;" if c[1]=='계약액(천)' and c[2]=='목표' else "") + ("border-right:3px solid #60a5fa;" if c[1]=='계약건' and c[2]=='달성율(%)' else "") if ic else ("background-color:#047857; color:#a7f3d0;" if im else "background-color:#0f172a;"))
                
                if ai <= 13:
                    w_css = f"min-width:{cws[ai]}px; max-width:{cws[ai]}px;"
                    sp += f" left:{cls[ai]}px; z-index:15; {w_css}"
                else:
                    sp += " z-index:10; min-width:50px; max-width:50px;"
                    
                if c[0]=='🎯 당월매출' and c[2]=='달성율(%)': sp += " border-right:3px solid #1e293b;"
                if "🌟 당월 합계" in c[0] and c[1]=='계약건' and c[2]=='달성율(%)': sp += " border-right:4px solid #94a3b8;"
                hl.append(f"<th style='{sp}'>{c[2]}</th>")
            hl.append("</tr></thead><tbody>")
            
            for _, r in final_df.iterrows():
                d, hc = r[('기본정보', '대리점', '대리점')], r[('기본정보', 'HC명', 'HC명')]
                bg, rb = ("#e2e8f0", "style='background-color:#e2e8f0;'") if hc in ["합계","상권합계"] else (("#cbd5e1", "style='background-color:#cbd5e1;'") if "🌟" in str(hc) else (dcs.get(d, '#ffffff'), f"style='background-color:{dcs.get(d, '#ffffff')};'"))
                
                w_css = f"min-width:{cws[0]}px; max-width:{cws[0]}px;"
                hl.append(f"<tr {rb}><td class='text-center' style='position:sticky; left:0; z-index:6; border-right:1px solid #cbd5e1; {w_css}'>{d}</td>")
                w_css = f"min-width:{cws[1]}px; max-width:{cws[1]}px;"
                hl.append(f"<td class='text-center' style='position:sticky; left:{cls[1]}px; z-index:6; border-right:2px solid #94a3b8; {w_css}'>{hc}</td>")
                
                for i, v in enumerate(r[2:]):
                    c = final_df.columns[i + 2]
                    if c[0] not in ['🎯 당월매출', '🌟 당월 합계'] and wk_filter != "전체 보기" and wk_filter not in c[0]: continue
                        
                    ai = i + 2
                    ic, im = CURRENT_TABLE_WEEK in c[0], "당월" in c[0]
                    sp = ("border-left:3px solid #3b82f6;" if c[1]=='계약액(천)' and c[2]=='목표' else "") + ("border-right:3px solid #3b82f6;" if c[1]=='계약건' and c[2]=='달성율(%)' else "") if ic else ""
                    
                    if wk_filter != "전체 보기" and c[2] == '달성율(%)' and c[0] not in ['🎯 당월매출', '🌟 당월 합계']:
                        pct = min(max(v, 0), 100)
                        act_val = r.iloc[ai - 1] 
                        tgt_val = r.iloc[ai - 2]
                        
                        if hc in ["합계","상권합계"] or "🌟" in str(hc):
                            if v >= 100: bar_col = "rgba(139, 92, 246, 0.85)"
                            elif v < 50: bar_col = "rgba(225, 29, 72, 0.8)"
                            else: bar_col = "rgba(168, 85, 247, 0.75)"
                        else:
                            if v >= 100: bar_col = "rgba(5, 150, 105, 0.85)"
                            elif v < 50: bar_col = "rgba(220, 38, 38, 0.8)"
                            else: bar_col = "rgba(37, 99, 235, 0.75)"
                            
                        if v > 0:
                            vs = f"<span style='font-size:11px; color:#0f172a; font-weight:900;'>{act_val:,.0f} / {tgt_val:,.0f}</span> <span style='color:#000000; font-weight:900; margin-left:4px; font-size:13px;'>{v:.0f}%</span>"
                        else:
                            vs = f"<span style='font-size:12px; color:#0f172a; font-weight:900;'>0%</span>"
                            
                        sp += f" background: linear-gradient(90deg, {bar_col} {pct}%, transparent {pct}%);"
                    else:
                        if c[2] == '달성율(%)':
                            vs = f"<span style='color:{'#047857' if im else '#1d4ed8'}; font-weight:900;'>{v:.0f}%</span>" if v>=100 else (f"<span style='font-weight:600;'>{v:.0f}%</span>" if v>0 else "0%")
                        else:
                            vs = f"{v:,.0f}"

                    if ai <= 13:
                        w_css = f"min-width:{cws[ai]}px; max-width:{cws[ai]}px;"
                        sp += f" position:sticky; left:{cls[ai]}px; z-index:5; {w_css}" 
                    else:
                        sp += " min-width:50px; max-width:50px;"
                        
                    if c[0]=='🎯 당월매출' and c[2]=='달성율(%)': sp += " border-right:3px solid #1e293b;"
                    if "🌟 당월 합계" in c[0] and c[1]=='계약건' and c[2]=='달성율(%)': sp += " border-right:4px solid #94a3b8;"
                    
                    hl.append(f"<td style='{sp}'>{vs}</td>")
                hl.append("</tr>")
            hl.append("</tbody></table></div>")
            
            st.markdown("".join(hl), unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("#### 🏆 **대리점별 당월 매출 달성률 랭킹**")
        
        dealer_rank_data = []
        for _, r in final_df.iterrows():
            d_name = r[('기본정보', '대리점', '대리점')]
            hc_name = r[('기본정보', 'HC명', 'HC명')]
            
            if hc_name == "합계" and d_name not in ["🌟 총계", "충청상권", "호남상권"]:
                tgt = r[('🎯 당월매출', '인별매출(천)', '목표')]
                act = r[('🎯 당월매출', '인별매출(천)', 'ACT')]
                rate = r[('🎯 당월매출', '인별매출(천)', '달성율(%)')]
                dealer_rank_data.append({'Dealer': d_name, 'Target': tgt, 'Actual': act, 'Rate': rate})
                
        if dealer_rank_data:
            df_rank = pd.DataFrame(dealer_rank_data)
            df_rank = df_rank.sort_values(by='Rate', ascending=True)
            
            colors = ['#10b981' if rate >= 100 else '#3b82f6' for rate in df_rank['Rate']]
            texts = [f"<b>{r:.0f}%</b> ({a/100000:.1f}억 / {t/100000:.1f}억)" if t > 0 else f"<b>{r:.0f}%</b> ({a/100000:.1f}억 / 0억)" for r, a, t in zip(df_rank['Rate'], df_rank['Actual'], df_rank['Target'])]
            
            fig_rank = go.Figure(go.Bar(
                x=df_rank['Rate'],
                y=df_rank['Dealer'],
                orientation='h',
                marker_color=colors,
                text=texts,
                textposition='auto',
                textfont=dict(size=14, color='white')
            ))
            
            fig_rank.update_layout(
                height=300 + (len(df_rank) * 30),
                margin=dict(l=20, r=20, t=30, b=20),
                plot_bgcolor='white',
                xaxis=dict(showgrid=True, gridcolor='#f1f5f9', title="달성률 (%)"),
                yaxis=dict(showgrid=False, tickfont=dict(size=14, color='black', weight='bold'))
            )
            st.plotly_chart(fig_rank, use_container_width=True)
            # ==============================================================================
# 🛋️ [하단 추가 모듈] 상품군별 계약(소비자가) · 매출(공급가) 및 세부 모델 드릴다운 분석
# (기존 VDT 코드 맨 마지막 줄 아래에 들여쓰기 없이 그대로 붙여넣으세요!)
# ==============================================================================

PROD_CAT1_ORDER = [
    '붙박이장', '드레스룸', '침실침대', '서재침대', '매트리스',
    '일반소파', '리클라이너', '주방(식탁·의자)', '자녀방', '서재', '기타'
]

def _map_sap_dealer_prod(raw_store):
    s = str(raw_store).strip()
    if any(k in s for k in ['이원', '둔산']): return '둔산'
    if any(k in s for k in ['가온디자인', '한밭', '세종', '701347']): return '세종'
    if any(k in s for k in ['엘에프', '광양']): return '광양'
    if '익산' in s: return '익산'
    if '목포' in s: return '목포'
    if '충주' in s: return '충주'
    if '여수' in s: return '여수'
    return '기타'

def _parse_sap_product_rows(raw_rows, is_sales=False):
    if not raw_rows:
        return pd.DataFrame()
    hdr_idx = -1
    for i, r in enumerate(raw_rows[:15]):
        if any('계약현장번호' in str(c) for c in r):
            hdr_idx = i
            break
    if hdr_idx == -1 or hdr_idx + 1 >= len(raw_rows):
        return pd.DataFrame()

    headers = [str(c).strip() for c in raw_rows[hdr_idx]]
    seen = {}
    uniq_headers = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            uniq_headers.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 0
            uniq_headers.append(h)

    max_len = len(uniq_headers)
    data_rows = [
        r[:max_len] + [''] * (max_len - len(r)) if len(r) < max_len else r[:max_len]
        for r in raw_rows[hdr_idx + 1:]
    ]
    df = pd.DataFrame(data_rows, columns=uniq_headers)
    if '계약현장번호' not in df.columns:
        return pd.DataFrame()

    df = df[df['계약현장번호'].astype(str).str.strip() != ''].copy()
    if df.empty:
        return pd.DataFrame()

    date_col = '고객배송일(예정)' if is_sales else '오더생성일(YYYYMMDD)'
    if date_col not in df.columns:
        date_col = uniq_headers[4] if is_sales else uniq_headers[5]

    dt_str = df[date_col].astype(str).str.replace(r'\.0$', '', regex=True).str.replace(r'[^0-9]', '', regex=True)
    df['dt'] = pd.to_datetime(dt_str, format='%Y%m%d', errors='coerce').dt.date
    df = df[df['dt'].notna()].copy()
    if df.empty:
        return pd.DataFrame()

    store_col = '판매처명' if '판매처명' in df.columns else uniq_headers[8]
    hc_col = '대리점영업사원명(SAP)' if '대리점영업사원명(SAP)' in df.columns else uniq_headers[9]
    qty_col = '세트 수량' if '세트 수량' in df.columns else uniq_headers[26]

    if is_sales:
        amt_col = next((c for c in df.columns if '매출액(' in c), uniq_headers[27] if max_len > 27 else uniq_headers[-1])
    else:
        amt_col = next((c for c in df.columns if '소비자가' in c or 'OMS' in c), uniq_headers[28] if max_len > 28 else uniq_headers[-1])

    df['dealer'] = df[store_col].apply(_map_sap_dealer_prod)
    df['hc'] = (
        df[hc_col].astype(str)
        .apply(lambda x: x.split('(')[0])
        .str.replace(r'\s+', '', regex=True)
        .str.replace(r'\d+', '', regex=True)
    )
    # 사원 마스터 매핑 보정
    if 'hc_to_dealer_master' in globals():
        df['dealer'] = df.apply(
            lambda r: hc_to_dealer_master.get(r['hc'], r['dealer']) if r['dealer'] == '기타' else r['dealer'],
            axis=1
        )

    df['set_qty'] = pd.to_numeric(df[qty_col].astype(str).str.replace(',', ''), errors='coerce').fillna(0.0)
    df['val_k'] = pd.to_numeric(df[amt_col].astype(str).str.replace(',', ''), errors='coerce').fillna(0.0) / 1000.0

    def _col_s(cname, fallback_idx):
        c_use = cname if cname in df.columns else (uniq_headers[fallback_idx] if max_len > fallback_idx else None)
        if c_use is None:
            return pd.Series('', index=df.index)
        return df[c_use].astype(str).str.strip().replace(['nan', 'None', '<NA>'], '')

    p_cls = _col_s('상품분류명', 11)
    room = _col_s('실구분명', 15)
    igrp = _col_s('품목군명', 16)
    iname = _col_s('품목명', 17)
    mgrp = _col_s('모델그룹명', 18)
    mname = _col_s('모델명', 19)
    umodel = _col_s('상위모델명', 20)
    mdiv = _col_s('모델구분명(수납)', 21)
    set_mgrp = _col_s('세트 모델그룹명', 24)
    set_mname = _col_s('세트 모델명', 25)

    # 1단계: 11대 대분류 (침실침대/서재침대 분리, 서재/기타 분리)
    cat1 = pd.Series('기타', index=df.index)
    cat1[room == '서재'] = '서재'
    cat1[room == '자녀방'] = '자녀방'
    cat1[room == '주방'] = '주방(식탁·의자)'
    cat1[igrp.str.contains('소파', na=False)] = '일반소파'
    cat1[igrp.str.contains('리클라이너', na=False)] = '리클라이너'
    cat1[igrp.str.contains('매트리스', na=False)] = '매트리스'
    cat1[igrp == '침실침대'] = '침실침대'
    cat1[igrp == '서재침대'] = '서재침대'

    is_storage = (p_cls == '수납')
    is_dr = is_storage & (mdiv.str.contains('드레스룸', na=False) | (room == '드레스룸'))
    cat1[is_storage & ~is_dr] = '붙박이장'
    cat1[is_dr] = '드레스룸'

    df['cat1'] = cat1
    df['cat2'] = ''
    df['cat3'] = ''
    df['cat4'] = ''

    # A) 붙박이장 & 드레스룸: 현장번호(계약현장번호) 단위로 몸통+도어 묶어 바로 "도어모델명 (시그니쳐)" 표기
    for st_cat, is_d in [('붙박이장', False), ('드레스룸', True)]:
        mask = (df['cat1'] == st_cat)
        if mask.any():
            sub_idx = df.index[mask]
            sub_tmp = pd.DataFrame({
                'site': df.loc[sub_idx, '계약현장번호'].astype(str).str.strip(),
                'igrp': igrp.loc[sub_idx],
                'mgrp': mgrp.loc[sub_idx],
                'mname': mname.loc[sub_idx],
                'umodel': umodel.loc[sub_idx],
                'set_mgrp': set_mgrp.loc[sub_idx],
                'set_mname': set_mname.loc[sub_idx]
            })
            site_map = {}
            for site_no, grp in sub_tmp.groupby('site', sort=False):
                pure_body = grp[grp['igrp'].str.endswith('몸통')]
                b_cands = [x for x in pure_body['mgrp'].tolist() if x]
                if b_cands:
                    bg = b_cands[0]
                else:
                    s_cands = [x for x in grp['set_mgrp'].tolist() if x]
                    m_cands = [x for x in grp['mgrp'].tolist() if x]
                    bg = s_cands[0] if s_cands else (m_cands[0] if m_cands else '일반')
                bg_disp = '시그니쳐' if bg == '시그니처' else bg

                sm_cands = [x for x in grp['set_mname'].tolist() if x]
                if sm_cands:
                    d_nm = sm_cands[0]
                else:
                    if is_d:
                        cands = [x for x in (pure_body['mname'].tolist() + grp['mname'].tolist()) if x and 'ACC' not in x]
                        d_nm = cands[0] if cands else '기타 드레스룸'
                    else:
                        door_p = grp[grp['igrp'].str.contains('도어|SRD', na=False) & ~grp['igrp'].str.contains('ACC', na=False)]
                        raw_c = door_p['mname'].tolist() + door_p['umodel'].tolist() + grp['umodel'].tolist() + grp['mname'].tolist()
                        cands = [
                            x.replace(' 판넬', '').strip() for x in raw_c
                            if x and ('ACC' not in x) and (x not in ['베이직', '시그니처', 'EURO', 'MILAN', 'BACH'])
                        ]
                        d_nm = cands[0] if cands else '단품/부자재'
                site_map[site_no] = f"{d_nm} ({bg_disp})"

            df.loc[sub_idx, 'cat2'] = sub_tmp['site'].map(site_map)
            df.loc[sub_idx, 'cat3'] = iname.loc[sub_idx].replace('', '세부구성')

    # B) 매트리스: 2단계 Q↑ / SS -> 3단계 포시즌 5~7 등 시리즈 -> 4단계 경도·사이즈(Q/K/KK/SS)
    m_mask = (df['cat1'] == '매트리스')
    if m_mask.any():
        df.loc[m_mask, 'cat2'] = iname.loc[m_mask].apply(lambda s: 'SS' if 'SS' in s else 'Q↑')
        def _matt_series(mg):
            if '포시즌 5' in mg or '포시즌5' in mg: return '포시즌 5'
            if '포시즌 6' in mg or '포시즌6' in mg: return '포시즌 6'
            if '포시즌 7' in mg or '포시즌7' in mg: return '포시즌 7'
            return mg if mg else '기타 매트리스'
        df.loc[m_mask, 'cat3'] = mgrp.loc[m_mask].apply(_matt_series)
        sz_m = iname.loc[m_mask].str.replace('침실매트리스', '').str.strip()
        df.loc[m_mask, 'cat4'] = (mgrp.loc[m_mask].replace('', '매트리스') + " [" + sz_m.replace('', '기타') + "]")

    # C) 침실침대 & 서재침대: 2단계 Q↑ / SS -> 3단계 모델그룹 -> 4단계 컬러·사이즈
    for b_cat in ['침실침대', '서재침대']:
        b_mask = (df['cat1'] == b_cat)
        if b_mask.any():
            df.loc[b_mask, 'cat2'] = iname.loc[b_mask].apply(lambda s: 'SS' if 'SS' in s else 'Q↑')
            df.loc[b_mask, 'cat3'] = mgrp.loc[b_mask].replace('', '기타 침대')
            sz_b = iname.loc[b_mask].str.replace('침실침대', '').str.replace('서재침대', '').str.strip()
            df.loc[b_mask, 'cat4'] = mname.loc[b_mask].replace('', '침대') + " [" + sz_b.replace('', '일반') + "]"

    # D) 일반소파 & 리클라이너: 2단계 모델그룹(비중 표시) -> 3단계 컬러(모델명) + 인용(품목명)
    for sf_cat in ['일반소파', '리클라이너']:
        s_mask = (df['cat1'] == sf_cat)
        if s_mask.any():
            df.loc[s_mask, 'cat2'] = mgrp.loc[s_mask].replace('', '기타 소파')
            seater = iname.loc[s_mask].str.replace('거실소파', '').str.replace('거실리클라이너', '').str.strip()
            df.loc[s_mask, 'cat3'] = mname.loc[s_mask].replace('', '기본모델') + " (" + seater.replace('', '단품') + ")"

    # E) 주방 / 자녀방 / 서재 / 기타: 2단계 품목군·모델그룹 -> 3단계 세부 모델명
    for etc_cat in ['주방(식탁·의자)', '자녀방', '서재', '기타']:
        e_mask = (df['cat1'] == etc_cat)
        if e_mask.any():
            df.loc[e_mask, 'cat2'] = (igrp.loc[e_mask].replace('', '기타품목') + " · " + mgrp.loc[e_mask].replace('', '일반'))
            df.loc[e_mask, 'cat3'] = mname.loc[e_mask].replace('', '세부모델')

    return df[['계약현장번호', 'dt', 'dealer', 'hc', 'set_qty', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4']]

@st.cache_data(ttl=600, show_spinner=False)
def fetch_and_prepare_product_data():
    if not client:
        return pd.DataFrame(), pd.DataFrame(), []
    sh = safe_api_call(client.open_by_url, SHEET_URL)
    ws_objs = safe_api_call(sh.worksheets)
    ws_map = {ws.title.strip(): ws for ws in ws_objs}

    cont_ws = ws_map.get("상품계약일보") or next((w for t, w in ws_map.items() if "상품계약" in t), None)
    sales_ws = ws_map.get("상품매출일보") or next((w for t, w in ws_map.items() if "상품매출" in t), None)

    raw_c = safe_api_call(cont_ws.get_all_values) if cont_ws else []
    raw_s = safe_api_call(sales_ws.get_all_values) if sales_ws else []

    df_c = _parse_sap_product_rows(raw_c, is_sales=False)
    df_s = _parse_sap_product_rows(raw_s, is_sales=True)
    loaded_names = [w.title for w in [cont_ws, sales_ws] if w is not None]
    return df_c, df_s, loaded_names

st.markdown("---")
st.markdown(
    "<div class='title-box' style='background: linear-gradient(90deg, #0f172a 0%, #1d4ed8 100%); margin-top:10px;'>"
    "<h1>🛋️ 충청호남팀 상품군별 계약(소비자가) · 매출(공급가) 및 세부 모델 드릴다운 분석</h1></div>",
    unsafe_allow_html=True
)

with st.spinner("📦 상품계약일보 · 상품매출일보 데이터를 불러오는 중입니다..."):
    df_prod_cont, df_prod_sales, prod_loaded_tabs = fetch_and_prepare_product_data()

if df_prod_cont.empty and df_prod_sales.empty:
    st.info("ℹ️ 구글 시트에서 `상품계약일보` 또는 `상품매출일보` 탭 데이터를 아직 찾지 못했습니다. 탭 이름과 4행 헤더(`계약현장번호` 등)를 확인해 주세요.")
else:
    # 상품 분석 전용 세션 상태 초기화 (기본값은 상단 VDT 설정과 동일하게 세팅)
    prod_defaults = {
        'p_view_target': st.session_state.get('view_target', '충청호남팀 전체'),
        'p_hc_dealer_filter': '전체 대리점',
        'p_hc_selector': '✨ 인원별 상세 실적 (선택하세요)',
        'p_curr': st.session_state.get('wow_curr', curr_mtd_label),
        'p_prev': st.session_state.get('wow_prev', prev1_mtd_label),
        'p_custom_prev_dt': st.session_state.get('custom_prev_date', default_custom_prev),
        'p_drill_c1': '🏠 전체 11대 품목',
        'p_drill_c2': '전체',
        'p_drill_c3': '전체'
    }
    for pk, pv_init in prod_defaults.items():
        if pk not in st.session_state:
            st.session_state[pk] = pv_init

    # 상품 시트 내 전체 월마감 라벨 구성 (기존 month_labels와 병합해 5월~ 데이터까지 모두 조회 가능)
    all_prod_dts = pd.concat([
        df_prod_cont['dt'] if not df_prod_cont.empty else pd.Series(dtype='object'),
        df_prod_sales['dt'] if not df_prod_sales.empty else pd.Series(dtype='object')
    ]).dropna()
    prod_yms = sorted(list(set((d.year, d.month) for d in all_prod_dts if d <= current_date.date())))
    prod_month_labels = [f"📊 [월마감] {y%100}년 {m}월" for y, m in prod_yms]
    for ml in (month_labels if 'month_labels' in globals() else []):
        if ml not in prod_month_labels:
            prod_month_labels.append(ml)
    prod_month_labels = sorted(
        prod_month_labels,
        key=lambda s: tuple(map(int, re.findall(r'\d+', s)[:2])) if len(re.findall(r'\d+', s)) >= 2 else (0, 0),
        reverse=True
    )

    p_curr_options = curr_mtd_options + prod_month_labels + list(reversed(trend_labels))
    if st.session_state['p_curr'] not in p_curr_options:
        st.session_state['p_curr'] = p_curr_options[0]

    if st.session_state['p_curr'] in curr_mtd_options:
        p_prev_options = [prev1_mtd_label, prev2_mtd_label, prevy_mtd_label, custom_mtd_opt_label] + prod_month_labels
    else:
        p_prev_options = prod_month_labels + list(reversed(trend_labels))

    if st.session_state['p_prev'] not in p_prev_options:
        st.session_state['p_prev'] = p_prev_options[0]

    def _p_set_view(tgt):
        st.session_state['p_view_target'] = tgt
        st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'

    def _p_on_hc_select():
        if st.session_state['p_hc_selector'] != '✨ 인원별 상세 실적 (선택하세요)':
            st.session_state['p_view_target'] = st.session_state['p_hc_selector']

    def _sync_from_vdt_top():
        st.session_state['p_view_target'] = st.session_state.get('view_target', '충청호남팀 전체')
        if st.session_state.get('wow_curr') in p_curr_options:
            st.session_state['p_curr'] = st.session_state['wow_curr']
        if st.session_state.get('wow_prev') in p_prev_options:
            st.session_state['p_prev'] = st.session_state['wow_prev']
        st.session_state['p_custom_prev_dt'] = st.session_state.get('custom_prev_date', default_custom_prev)

    def _p_btn_type(t):
        return "primary" if st.session_state.get('p_view_target') == t else "secondary"

    # --- 상품 전용 상단 쿼리 탭 (VDT 동일 스타일) ---
    hdr_q1, hdr_q2 = st.columns([8.2, 1.8])
    with hdr_q1:
        st.markdown("#### 🔎 **상품 실적 조회 대상 및 기간 비교 선택** <span style='font-size:12px; color:#64748b; font-weight:600;'>(계약: 소비자가 AC열 | 매출: 공급가 AB열 | 주간 조회 시 계약만 표시)</span>", unsafe_allow_html=True)
    with hdr_q2:
        st.button("🔄 상단 VDT 조건 동기화", key="btn_p_sync_top", on_click=_sync_from_vdt_top, use_container_width=True)

    pvt = st.session_state['p_view_target']
    p_tab_org, p_tab_hc = st.tabs(["🏢 상품 조직별 비교 (전체·충청/호남·대리점)", "👤 상품 인원별 비교 (영업사원)"])

    with p_tab_org:
        pc_o = st.columns([12, 2, 12, 9, 9, 9, 9, 2, 12, 9, 9, 9])
        with pc_o[0]: st.button("I 전체통합" if pvt != "충청호남팀 전체" else "✅ 전체통합", key="p_org_all", type=_p_btn_type("충청호남팀 전체"), on_click=_p_set_view, args=("충청호남팀 전체",), use_container_width=True)
        with pc_o[1]: st.markdown("<div style='text-align:center; padding-top:5px; color:#cbd5e1; font-weight:bold;'>|</div>", unsafe_allow_html=True)
        with pc_o[2]: st.button("I 충청통합" if pvt != "충청팀 통합" else "✅ 충청통합", key="p_org_cc", type=_p_btn_type("충청팀 통합"), on_click=_p_set_view, args=("충청팀 통합",), use_container_width=True)
        with pc_o[3]: st.button("둔산" if pvt != "둔산 대리점" else "✅ 둔산", key="p_org_ds", type=_p_btn_type("둔산 대리점"), on_click=_p_set_view, args=("둔산 대리점",), use_container_width=True)
        with pc_o[4]: st.button("세종" if pvt != "세종 대리점" else "✅ 세종", key="p_org_sj", type=_p_btn_type("세종 대리점"), on_click=_p_set_view, args=("세종 대리점",), use_container_width=True)
        with pc_o[5]: st.button("목포" if pvt != "목포 대리점" else "✅ 목포", key="p_org_mp", type=_p_btn_type("목포 대리점"), on_click=_p_set_view, args=("목포 대리점",), use_container_width=True)
        with pc_o[6]: st.button("충주" if pvt != "충주 대리점" else "✅ 충주", key="p_org_cj", type=_p_btn_type("충주 대리점"), on_click=_p_set_view, args=("충주 대리점",), use_container_width=True)
        with pc_o[7]: st.markdown("<div style='text-align:center; padding-top:5px; color:#cbd5e1; font-weight:bold;'>|</div>", unsafe_allow_html=True)
        with pc_o[8]: st.button("I 호남통합" if pvt != "호남팀 통합" else "✅ 호남통합", key="p_org_hn", type=_p_btn_type("호남팀 통합"), on_click=_p_set_view, args=("호남팀 통합",), use_container_width=True)
        with pc_o[9]: st.button("광양" if pvt != "광양 대리점" else "✅ 광양", key="p_org_gy", type=_p_btn_type("광양 대리점"), on_click=_p_set_view, args=("광양 대리점",), use_container_width=True)
        with pc_o[10]: st.button("익산" if pvt != "익산 대리점" else "✅ 익산", key="p_org_is", type=_p_btn_type("익산 대리점"), on_click=_p_set_view, args=("익산 대리점",), use_container_width=True)
        with pc_o[11]: st.button("여수" if pvt != "여수 대리점" else "✅ 여수", key="p_org_ys", type=_p_btn_type("여수 대리점"), on_click=_p_set_view, args=("여수 대리점",), use_container_width=True)

    with p_tab_hc:
        prod_hc_df = pd.concat([
            df_prod_cont[['dealer', 'hc']] if not df_prod_cont.empty else pd.DataFrame(columns=['dealer', 'hc']),
            df_prod_sales[['dealer', 'hc']] if not df_prod_sales.empty else pd.DataFrame(columns=['dealer', 'hc'])
        ]).drop_duplicates()
        prod_hc_df = prod_hc_df[(prod_hc_df['hc'] != '') & (~prod_hc_df['hc'].isin(EXCLUDED_HCS))].sort_values(['dealer', 'hc'])

        phc1, phc2 = st.columns([3.5, 8.5])
        with phc1:
            st.markdown("<div style='font-size:13px; font-weight:900; color:#1e293b; margin-bottom:4px;'>🏢 소속 대리점 필터</div>", unsafe_allow_html=True)
            p_dlr_sel = st.selectbox("상품 소속 대리점", options=["전체 대리점", "둔산", "세종", "목포", "충주", "광양", "익산", "여수"], key="p_hc_dealer_filter", label_visibility="collapsed")
        with phc2:
            st.markdown("<div style='font-size:13px; font-weight:900; color:#1d4ed8; margin-bottom:4px;'>👤 영업사원 선택</div>", unsafe_allow_html=True)
            p_hc_opts = ["✨ 인원별 상세 실적 (선택하세요)"] + [
                f"👤 {r['dealer']} - {r['hc']}" for _, r in prod_hc_df.iterrows()
                if p_dlr_sel == "전체 대리점" or r['dealer'] == p_dlr_sel
            ]
            if st.session_state.get('p_hc_selector') not in p_hc_opts:
                st.session_state['p_hc_selector'] = p_hc_opts[0]
            st.selectbox("상품 인원선택", options=p_hc_opts, key="p_hc_selector", on_change=_p_on_hc_select, label_visibility="collapsed")

    # 공통 기간 비교 컨트롤 바
    p_is_custom = (st.session_state.get('p_prev') == custom_mtd_opt_label)
    if p_is_custom:
        pq1, pq2, pq2_dt, pq3 = st.columns([2.2, 3.1, 1.8, 4.9])
    else:
        pq1, pq2, pq3 = st.columns([2.2, 4.9, 4.9])

    with pq1:
        st.markdown("<div style='text-align:center; padding-top:26px; font-weight:900; color:#1e293b; font-size:14px;'>📅 상품 기간 비교 ➡️</div>", unsafe_allow_html=True)
    with pq2:
        st.markdown("<div style='font-size:13.5px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
        p_sel_prev = st.selectbox("상품 비교 기준", options=p_prev_options, index=p_prev_options.index(st.session_state['p_prev']), key="p_prev", label_visibility="collapsed")
    if p_is_custom:
        with pq2_dt:
            st.markdown("<div style='font-size:13px; font-weight:900; color:#2563eb; margin-bottom:4px;'>📌 비교 기준일 지정</div>", unsafe_allow_html=True)
            p_c_dt = st.date_input("상품 비교 날짜 지정", value=st.session_state['p_custom_prev_dt'], max_value=current_date.date(), key="p_custom_prev_dt", label_visibility="collapsed")
    with pq3:
        st.markdown("<div style='font-size:13.5px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
        p_sel_curr = st.selectbox("상품 조회 기준", options=p_curr_options, index=p_curr_options.index(st.session_state['p_curr']), key="p_curr", label_visibility="collapsed")

    # 날짜 범위 변환 함수 (VDT와 100% 동일 기준)
    def _resolve_prod_date_range(lbl):
        if lbl == curr_mtd_label:
            return selected_date.replace(day=1), selected_date, False
        elif lbl == prev1_mtd_label:
            d_end = get_prev_month_date(selected_date, 1)
            return d_end.replace(day=1), d_end, False
        elif lbl == prev2_mtd_label:
            d_end = get_prev_month_date(selected_date, 2)
            return d_end.replace(day=1), d_end, False
        elif lbl == prevy_mtd_label:
            try: d_end = datetime(selected_date.year - 1, selected_date.month, selected_date.day).date()
            except: d_end = datetime(selected_date.year - 1, selected_date.month, selected_date.day - 1).date()
            return d_end.replace(day=1), d_end, False
        elif lbl == custom_mtd_opt_label:
            cd = st.session_state.get('p_custom_prev_dt', default_custom_prev)
            return cd.replace(day=1), cd, False
        elif lbl in trend_labels:
            w_idx = trend_labels.index(lbl)
            return trend_ranges[w_idx][0].date(), trend_ranges[w_idx][1].date(), True
        elif "[월마감]" in str(lbl):
            nums = re.findall(r'\d+', str(lbl))
            if len(nums) >= 2:
                yy, mm = 2000 + int(nums[0]), int(nums[1])
                last_d = calendar.monthrange(yy, mm)[1]
                return datetime(yy, mm, 1).date(), datetime(yy, mm, last_d).date(), False
        return selected_date.replace(day=1), selected_date, False

    p_prev_s, p_prev_e, p_prev_is_wk = _resolve_prod_date_range(p_sel_prev)
    p_curr_s, p_curr_e, p_curr_is_wk = _resolve_prod_date_range(p_sel_curr)

    if p_sel_prev == custom_mtd_opt_label:
        cd_tmp = st.session_state.get('p_custom_prev_dt', default_custom_prev)
        p_prev_disp = f"[{cd_tmp.month}/{cd_tmp.day}일]지정누적" if cd_tmp.year == selected_date.year else f"[{cd_tmp.year%100}.{cd_tmp.month}/{cd_tmp.day}일]지정누적"
    else:
        p_prev_disp = str(p_sel_prev)
    p_curr_disp = str(p_sel_curr)

    # 조직 / 영업사원 필터링 함수
    pvt = st.session_state['p_view_target']
    if pvt == "충청호남팀 전체":
        p_target_title = "충청호남팀 전체"
    elif pvt in ["충청팀 통합", "호남팀 통합"]:
        p_target_title = pvt
    elif "대리점" in pvt:
        p_target_title = pvt
    else:
        p_target_title = f"{pvt.replace('👤 ', '').split(' - ')[-1]} 님"

    def _filter_prod_df(src_df, d_start, d_end):
        if src_df is None or src_df.empty:
            return pd.DataFrame(columns=['계약현장번호', 'dt', 'dealer', 'hc', 'set_qty', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4'])
        sub = src_df[(src_df['dt'] >= d_start) & (src_df['dt'] <= d_end)]
        if pvt == "충청호남팀 전체":
            return sub
        elif pvt == "충청팀 통합":
            return sub[sub['dealer'].isin(REGION_MAP["충청상권"])]
        elif pvt == "호남팀 통합":
            return sub[sub['dealer'].isin(REGION_MAP["호남상권"])]
        elif "대리점" in pvt:
            dlr_nm = pvt.replace(" 대리점", "").strip()
            return sub[sub['dealer'] == dlr_nm]
        else:
            hc_nm = pvt.replace("👤 ", "").split(" - ")[-1].strip()
            return sub[sub['hc'] == hc_nm]

    fc_prev = _filter_prod_df(df_prod_cont, p_prev_s, p_prev_e)
    fc_curr = _filter_prod_df(df_prod_cont, p_curr_s, p_curr_e)
    fs_prev = _filter_prod_df(df_prod_sales, p_prev_s, p_prev_e) if not p_prev_is_wk else pd.DataFrame()
    fs_curr = _filter_prod_df(df_prod_sales, p_curr_s, p_curr_e) if not p_curr_is_wk else pd.DataFrame()

    # ==========================================================================
    # 🎯 드릴다운 네비게이션 컨트롤 (상위 복귀 시 전체 세트수량·금액 즉시 복원)
    # ==========================================================================
    st.markdown("<div style='margin-top:8px;'></div>", unsafe_allow_html=True)

    def _reset_drill_all():
        st.session_state['p_drill_c1'] = '🏠 전체 11대 품목'
        st.session_state['p_drill_c2'] = '전체'
        st.session_state['p_drill_c3'] = '전체'

    def _step_up_drill():
        if st.session_state['p_drill_c3'] != '전체':
            st.session_state['p_drill_c3'] = '전체'
        elif st.session_state['p_drill_c2'] != '전체':
            st.session_state['p_drill_c2'] = '전체'
        else:
            st.session_state['p_drill_c1'] = '🏠 전체 11대 품목'

    def _on_c1_change():
        st.session_state['p_drill_c2'] = '전체'
        st.session_state['p_drill_c3'] = '전체'

    def _on_c2_change():
        st.session_state['p_drill_c3'] = '전체'

    st.markdown(
        "<div style='background:linear-gradient(90deg,#eff6ff 0%,#dbeafe 100%); border:2px solid #2563eb; border-radius:10px; padding:10px 14px; margin-bottom:6px;'>"
        "<span style='font-size:14px; font-weight:900; color:#1e3a8a;'>🖱️ 품목 클릭 드릴다운 탐색기</span> "
        "<span style='font-size:12px; font-weight:700; color:#334155; margin-left:8px;'>품목을 선택하면 하위 규격(Q↑/SS) · 모델 · 컬러/인용 및 비중(%)까지 파고들며, [전체 11대 품목]으로 돌아오면 전체 합계가 즉시 복원됩니다.</span>"
        "</div>",
        unsafe_allow_html=True
    )

    c1_opts = ['🏠 전체 11대 품목'] + PROD_CAT1_ORDER
    st.radio("1단계 품목 선택", options=c1_opts, horizontal=True, key="p_drill_c1", on_change=_on_c1_change, label_visibility="collapsed")

    sel_c1 = st.session_state['p_drill_c1']
    sel_c2 = st.session_state['p_drill_c2']
    sel_c3 = st.session_state['p_drill_c3']

    # 선택된 1단계에 따라 2단계·3단계 하위 선택기 자동 전개
    if sel_c1 != '🏠 전체 11대 품목':
        sub_c1_union = pd.concat([
            fc_curr[fc_curr['cat1'] == sel_c1],
            fs_curr[fs_curr['cat1'] == sel_c1] if not fs_curr.empty else pd.DataFrame(),
            fc_prev[fc_prev['cat1'] == sel_c1],
            fs_prev[fs_prev['cat1'] == sel_c1] if not fs_prev.empty else pd.DataFrame()
        ], ignore_index=True)

        if sel_c1 in ['매트리스', '침실침대', '서재침대']:
            c2_list = ['Q↑', 'SS']
        else:
            if not sub_c1_union.empty and 'cat2' in sub_c1_union.columns:
                c2_totals = sub_c1_union.groupby('cat2')['val_k'].sum().sort_values(ascending=False)
                c2_list = [k for k in c2_totals.index.tolist() if str(k).strip() != '']
            else:
                c2_list = []

        nav_col1, nav_col2, nav_col3 = st.columns([5.2, 3.2, 1.6])
        with nav_col1:
            c2_lbl = "2단계 규격 선택 (Q↑ / SS)" if sel_c1 in ['매트리스', '침실침대', '서재침대'] else f"2단계 [{sel_c1}] 모델/라인업 선택 (클릭 시 세부 컬러·규격 전개)"
            st.markdown(f"<div style='font-size:12.5px; font-weight:900; color:#1d4ed8; margin-bottom:3px;'>↳ {c2_lbl}</div>", unsafe_allow_html=True)
            c2_full_opts = ['전체'] + c2_list
            if st.session_state['p_drill_c2'] not in c2_full_opts:
                st.session_state['p_drill_c2'] = '전체'
            sel_c2 = st.selectbox("2단계 선택", options=c2_full_opts, key="p_drill_c2", on_change=_on_c2_change, label_visibility="collapsed")

        with nav_col2:
            if sel_c2 != '전체' and sel_c1 in ['매트리스', '침실침대', '서재침대']:
                sub_c2_union = sub_c1_union[sub_c1_union['cat2'] == sel_c2] if not sub_c1_union.empty else pd.DataFrame()
                if not sub_c2_union.empty:
                    c3_totals = sub_c2_union.groupby('cat3')['val_k'].sum().sort_values(ascending=False)
                    c3_list = [k for k in c3_totals.index.tolist() if str(k).strip() != '']
                else:
                    c3_list = []
                st.markdown(f"<div style='font-size:12.5px; font-weight:900; color:#7e22ce; margin-bottom:3px;'>↳ 3단계 [{sel_c2}] 시리즈 선택 (포시즌5~7 등 세부 보기)</div>", unsafe_allow_html=True)
                c3_full_opts = ['전체'] + c3_list
                if st.session_state['p_drill_c3'] not in c3_full_opts:
                    st.session_state['p_drill_c3'] = '전체'
                sel_c3 = st.selectbox("3단계 선택", options=c3_full_opts, key="p_drill_c3", label_visibility="collapsed")
            else:
                sel_c3 = '전체'
                st.markdown("<div style='padding-top:24px; font-size:12px; color:#64748b; font-weight:700;'>💡 우측 버튼으로 언제든 상위 요약으로 복귀할 수 있습니다.</div>", unsafe_allow_html=True)

        with nav_col3:
            st.markdown("<div style='padding-top:20px;'></div>", unsafe_allow_html=True)
            b_up1, b_up2 = st.columns(2)
            with b_up1:
                st.button("↩️ 상위", key="btn_p_up", on_click=_step_up_drill, use_container_width=True)
            with b_up2:
                st.button("🏠 전체", key="btn_p_home", on_click=_reset_drill_all, use_container_width=True, type="primary")

    # 현재 드릴다운 깊이에 따른 그룹핑 컬럼 및 비중 분모(모수) 결정
    # 요청사항 반영:
    # - 매트리스는 포시즌5~7 등 하위로 내려가도 '전체 매트리스 계약액/매출액'에서 차지하는 비중(%) 표시!
    # - 소파(일반소파/리클라이너)는 모델그룹부터 전체 해당 소파군 내 비중(%) 표시!
    # - 붙박이장/드레스룸도 전체 해당 수납군 내 비중(%) 표시!
    def _prepare_level_slice(df_slice):
        if df_slice is None or df_slice.empty:
            return pd.DataFrame(columns=['grp_key', '계약현장번호', 'set_qty', 'val_k']), 0.0

        if sel_c1 == '🏠 전체 11대 품목':
            denom = df_slice['val_k'].sum()
            out = df_slice.copy()
            out['grp_key'] = out['cat1']
            return out, denom

        cat1_df = df_slice[df_slice['cat1'] == sel_c1].copy()
        denom = cat1_df['val_k'].sum()  # 해당 대분류(예: 전체 매트리스, 전체 일반소파, 전체 붙박이장) 총액을 비중 모수로 고정!

        if sel_c2 == '전체':
            cat1_df['grp_key'] = cat1_df['cat2']
            return cat1_df, denom

        cat2_df = cat1_df[cat1_df['cat2'] == sel_c2].copy()
        if sel_c1 in ['매트리스', '침실침대', '서재침대'] and sel_c3 != '전체':
            cat3_df = cat2_df[cat2_df['cat3'] == sel_c3].copy()
            cat3_df['grp_key'] = cat3_df['cat4']
            return cat3_df, denom
        else:
            cat2_df['grp_key'] = cat2_df['cat3']
            return cat2_df, denom

    sc_prev, denom_c_prev = _prepare_level_slice(fc_prev)
    sc_curr, denom_c_curr = _prepare_level_slice(fc_curr)
    ss_prev, denom_s_prev = _prepare_level_slice(fs_prev)
    ss_curr, denom_s_curr = _prepare_level_slice(fs_curr)

    def _agg_slice(sl_df):
        if sl_df is None or sl_df.empty:
            return pd.DataFrame(columns=['set_qty', 'sites', 'val_k'])
        return sl_df.groupby('grp_key').agg(
            set_qty=('set_qty', 'sum'),
            sites=('계약현장번호', 'nunique'),
            val_k=('val_k', 'sum')
        )

    ac_prev = _agg_slice(sc_prev)
    ac_curr = _agg_slice(sc_curr)
    as_prev = _agg_slice(ss_prev)
    as_curr = _agg_slice(ss_curr)

    if sel_c1 == '🏠 전체 11대 품목':
        row_keys = PROD_CAT1_ORDER
        share_basis_name = "전체 합계 대비"
        breadcrumb_txt = "🏠 전체 11대 품목 총괄"
    else:
        all_k = set(ac_curr.index).union(set(as_curr.index)).union(set(ac_prev.index)).union(set(as_prev.index))
        all_k = [k for k in all_k if str(k).strip() != '']
        if sel_c1 in ['매트리스', '침실침대', '서재침대'] and sel_c2 == '전체':
            row_keys = [k for k in ['Q↑', 'SS'] if k in all_k] + [k for k in all_k if k not in ['Q↑', 'SS']]
        else:
            row_keys = sorted(
                all_k,
                key=lambda k: (ac_curr.loc[k, 'val_k'] if k in ac_curr.index else 0.0) + (as_curr.loc[k, 'val_k'] if k in as_curr.index else 0.0),
                reverse=True
            )
        share_basis_name = f"[{sel_c1}] 전체 대비"
        breadcrumb_txt = f"🏠 전체 > {sel_c1}" + (f" > {sel_c2}" if sel_c2 != '전체' else "") + (f" > {sel_c3}" if sel_c3 != '전체' else "")

    # 테이블 및 차트용 통합 데이터프레임 조립
    summary_rows = []
    for rk in row_keys:
        cp_q = float(ac_prev.loc[rk, 'set_qty']) if rk in ac_prev.index else 0.0
        cp_st = int(ac_prev.loc[rk, 'sites']) if rk in ac_prev.index else 0
        cp_v = float(ac_prev.loc[rk, 'val_k']) if rk in ac_prev.index else 0.0

        cc_q = float(ac_curr.loc[rk, 'set_qty']) if rk in ac_curr.index else 0.0
        cc_st = int(ac_curr.loc[rk, 'sites']) if rk in ac_curr.index else 0
        cc_v = float(ac_curr.loc[rk, 'val_k']) if rk in ac_curr.index else 0.0

        sp_q = float(as_prev.loc[rk, 'set_qty']) if rk in as_prev.index else 0.0
        sp_st = int(as_prev.loc[rk, 'sites']) if rk in as_prev.index else 0
        sp_v = float(as_prev.loc[rk, 'val_k']) if rk in as_prev.index else 0.0

        sc_q = float(as_curr.loc[rk, 'set_qty']) if rk in as_curr.index else 0.0
        sc_st = int(as_curr.loc[rk, 'sites']) if rk in as_curr.index else 0
        sc_v = float(as_curr.loc[rk, 'val_k']) if rk in as_curr.index else 0.0

        # 객단가(만원): 세트수량 > 0 이면 세트당 단가, 세트수량이 0인 단품이면 고유 현장수 기준 단가
        cc_unit = (cc_v / (cc_q * 10.0)) if cc_q > 0 else ((cc_v / (cc_st * 10.0)) if cc_st > 0 else 0.0)
        sc_unit = (sc_v / (sc_q * 10.0)) if sc_q > 0 else ((sc_v / (sc_st * 10.0)) if sc_st > 0 else 0.0)

        cc_share = (cc_v / denom_c_curr * 100.0) if denom_c_curr > 0 else 0.0
        sc_share = (sc_v / denom_s_curr * 100.0) if denom_s_curr > 0 else 0.0

        summary_rows.append({
            'item': rk,
            'cp_q': cp_q, 'cp_v': cp_v,
            'cc_q': cc_q, 'cc_st': cc_st, 'cc_v': cc_v, 'cc_unit': cc_unit, 'cc_share': cc_share,
            'sp_q': sp_q, 'sp_v': sp_v,
            'sc_q': sc_q, 'sc_st': sc_st, 'sc_v': sc_v, 'sc_unit': sc_unit, 'sc_share': sc_share
        })

    df_sum_prod = pd.DataFrame(summary_rows)

    # 현재 뷰 합계 배너 표시
    tot_cc_q = df_sum_prod['cc_q'].sum() if not df_sum_prod.empty else 0.0
    tot_cc_v = df_sum_prod['cc_v'].sum() if not df_sum_prod.empty else 0.0
    tot_sc_q = df_sum_prod['sc_q'].sum() if not df_sum_prod.empty else 0.0
    tot_sc_v = df_sum_prod['sc_v'].sum() if not df_sum_prod.empty else 0.0

    sales_banner_txt = "주간 조회 중 (계약 전용)" if p_curr_is_wk else f"{tot_sc_q:,.0f}세트 · {tot_sc_v:,.0f}천원 ({tot_sc_v/100000:.2f}억)"
    st.markdown(
        f"<div style='background:#0f172a; color:white; padding:10px 16px; border-radius:8px; margin:6px 0 12px 0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;'>"
        f"<div style='font-size:14.5px; font-weight:900;'>📍 현재 위치: <span style='color:#fde047;'>{breadcrumb_txt}</span> &nbsp;|&nbsp; 대상: <span style='color:#93c5fd;'>{p_target_title}</span></div>"
        f"<div style='font-size:13px; font-weight:800;'>"
        f"📝 조회기준({p_curr_disp}) 계약합계: <span style='color:#60a5fa;'>{tot_cc_q:,.0f}세트 · {tot_cc_v:,.0f}천원 ({tot_cc_v/100000:.2f}억)</span>"
        f" &nbsp;|&nbsp; 💰 매출합계: <span style='color:#34d399;'>{sales_banner_txt}</span>"
        f"</div></div>",
        unsafe_allow_html=True
    )

    if df_sum_prod.empty or (df_sum_prod['cc_v'].sum() == 0 and df_sum_prod['cp_v'].sum() == 0 and df_sum_prod['sc_v'].sum() == 0):
        st.warning("선택하신 기간 및 조직/사원 조건에 해당하는 상품 실적이 없습니다.")
    else:
        # ======================================================================
        # 📊 시각화 그래프 (글자 잘림 0% 가로형 그룹 막대 그래프: 비교대상 vs 조회기준 & 비중 표시)
        # ======================================================================
        ch_col1, ch_col2 = st.columns([5, 5]) if not p_curr_is_wk else (st.columns([1])[0], None)

        # 상위 최대 12개 항목 표시 (가독성 및 글씨 겹침 완벽 방지)
        plot_df = df_sum_prod.head(12).iloc[::-1].copy()

        with (ch_col1 if ch_col2 is not None else st.container()):
            fig_pc = go.Figure()
            max_cv = max(plot_df['cp_v'].max(), plot_df['cc_v'].max(), 1.0)
            min_cv = min(plot_df['cp_v'].min(), plot_df['cc_v'].min(), 0.0)

            fig_pc.add_trace(go.Bar(
                name=f"비교 ({p_prev_disp})",
                y=[f"<b>{x}</b>" for x in plot_df['item']],
                x=plot_df['cp_v'],
                orientation='h',
                marker_color='#cbd5e1',
                text=[f"{v:,.0f}천 ({q:,.0f}세트)" if v != 0 else "" for v, q in zip(plot_df['cp_v'], plot_df['cp_q'])],
                textposition='outside',
                cliponaxis=False,
                textfont=dict(size=11.5, color='#475569')
            ))
            fig_pc.add_trace(go.Bar(
                name=f"조회 ({p_curr_disp})",
                y=[f"<b>{x}</b>" for x in plot_df['item']],
                x=plot_df['cc_v'],
                orientation='h',
                marker_color='#2563eb',
                text=[f"<b>{v:,.0f}천</b> ({sh:.1f}% · {q:,.0f}세트)" if v != 0 else "0" for v, sh, q in zip(plot_df['cc_v'], plot_df['cc_share'], plot_df['cc_q'])],
                textposition='outside',
                cliponaxis=False,
                textfont=dict(size=12, color='#1e3a8a')
            ))
            fig_pc.update_layout(
                title=dict(text=f"<b>📝 상품 계약액 비교 (소비자가 천원 · {share_basis_name} 비중)</b>", font=dict(size=14, color='#0f172a')),
                barmode='group',
                height=max(340, 110 + len(plot_df) * 42),
                margin=dict(l=15, r=145, t=48, b=25),
                plot_bgcolor='white',
                legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=11.5)),
                xaxis=dict(range=[min_cv * 1.25 if min_cv < 0 else 0, max_cv * 1.42], gridcolor='#f1f5f9', title="계약액 (천원)"),
                yaxis=dict(tickfont=dict(size=12.5, color='#0f172a'))
            )
            st.plotly_chart(fig_pc, use_container_width=True)

        if ch_col2 is not None:
            with ch_col2:
                fig_ps = go.Figure()
                max_sv = max(plot_df['sp_v'].max(), plot_df['sc_v'].max(), 1.0)
                min_sv = min(plot_df['sp_v'].min(), plot_df['sc_v'].min(), 0.0)

                if not p_prev_is_wk:
                    fig_ps.add_trace(go.Bar(
                        name=f"비교 ({p_prev_disp})",
                        y=[f"<b>{x}</b>" for x in plot_df['item']],
                        x=plot_df['sp_v'],
                        orientation='h',
                        marker_color='#cbd5e1',
                        text=[f"{v:,.0f}천 ({q:,.0f}세트)" if v != 0 else "" for v, q in zip(plot_df['sp_v'], plot_df['sp_q'])],
                        textposition='outside',
                        cliponaxis=False,
                        textfont=dict(size=11.5, color='#475569')
                    ))
                fig_ps.add_trace(go.Bar(
                    name=f"조회 ({p_curr_disp})",
                    y=[f"<b>{x}</b>" for x in plot_df['item']],
                    x=plot_df['sc_v'],
                    orientation='h',
                    marker_color='#059669',
                    text=[f"<b>{v:,.0f}천</b> ({sh:.1f}% · {q:,.0f}세트)" if v != 0 else "0" for v, sh, q in zip(plot_df['sc_v'], plot_df['sc_share'], plot_df['sc_q'])],
                    textposition='outside',
                    cliponaxis=False,
                    textfont=dict(size=12, color='#065f46')
                ))
                fig_ps.update_layout(
                    title=dict(text=f"<b>💰 상품 매출액 비교 (공급가 천원 · {share_basis_name} 비중)</b>", font=dict(size=14, color='#0f172a')),
                    barmode='group',
                    height=max(340, 110 + len(plot_df) * 42),
                    margin=dict(l=15, r=145, t=48, b=25),
                    plot_bgcolor='white',
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=11.5)),
                    xaxis=dict(range=[min_sv * 1.25 if min_sv < 0 else 0, max_sv * 1.42], gridcolor='#f1f5f9', title="매출액 (천원)"),
                    yaxis=dict(tickfont=dict(size=12.5, color='#0f172a'))
                )
                st.plotly_chart(fig_ps, use_container_width=True)

        # ======================================================================
        # 📋 상품별 상세 비교 테이블 (세트수량 · 금액 · 증감 · 비중% · 객단가)
        # ======================================================================
        def _fmt_diff_prod(curr_v, prev_v):
            d = curr_v - prev_v
            if abs(d) < 0.05:
                return "<span class='wow-same'>-</span>"
            pct_s = f" ({d/abs(prev_v)*100:+.0f}%)" if prev_v != 0 else ""
            if d > 0:
                return f"<span class='wow-up'>+{d:,.0f}{pct_s} 🔺</span>"
            return f"<span class='wow-down'>{d:,.0f}{pct_s} 🔻</span>"

        tbl_html = [
            "<div class='vdt-table-container' style='max-height:55vh;'><table class='wow-table' style='margin-bottom:0;'>",
            "<thead><tr style='background-color:#0f172a; color:white;'>",
            f"<th rowspan='2' style='width:18%; border-right:2px solid #94a3b8;'>품목 / 세부 모델명<br><span style='font-size:11px; color:#fde047;'>({share_basis_name})</span></th>",
            "<th colspan='6' style='background-color:#1e3a8a; border-right:2px solid #94a3b8;'>📝 상품 계약 실적 (소비자가 AC열 기준)</th>",
            "<th colspan='6' style='background-color:#065f46;'>💰 상품 매출 실적 (매출액 AB열 기준)</th>",
            "</tr><tr style='background-color:#334155; color:#f8fafc;'>",
            f"<th class='sub-th'>비교 세트</th><th class='sub-th'>조회 세트</th><th class='sub-th'>비교 계약(천)</th><th class='sub-th'>조회 계약(천)</th><th class='sub-th'>계약 증감</th><th class='sub-th' style='border-right:2px solid #94a3b8;'>비중 / 객단가</th>",
            f"<th class='sub-th'>비교 세트</th><th class='sub-th'>조회 세트</th><th class='sub-th'>비교 매출(천)</th><th class='sub-th'>조회 매출(천)</th><th class='sub-th'>매출 증감</th><th class='sub-th'>비중 / 객단가</th>",
            "</tr></thead><tbody>"
        ]

        dash_td = "<td style='text-align:center; color:#94a3b8; background-color:#f1f5f9;'>-</td>"

        for _, r in df_sum_prod.iterrows():
            c_unit_tag = f"{r['cc_unit']:,.0f}만" if r['cc_q'] > 0 else (f"{r['cc_unit']:,.0f}만(현장)" if r['cc_st'] > 0 else "-")
            s_unit_tag = f"{r['sc_unit']:,.0f}만" if r['sc_q'] > 0 else (f"{r['sc_unit']:,.0f}만(현장)" if r['sc_st'] > 0 else "-")

            row_str = [
                "<tr>",
                f"<td style='text-align:left; padding-left:10px; font-weight:900; color:#0f172a; border-right:2px solid #94a3b8;'>{r['item']}</td>",
                f"<td class='sub-td' style='text-align:center;'>{r['cp_q']:,.0f}</td>",
                f"<td style='text-align:center; color:#1d4ed8; font-weight:900;'>{r['cc_q']:,.0f}</td>",
                f"<td class='sub-td' style='text-align:right; padding-right:6px;'>{r['cp_v']:,.0f}</td>",
                f"<td style='text-align:right; padding-right:6px; color:#1e3a8a; font-weight:900;'>{r['cc_v']:,.0f}</td>",
                f"<td style='text-align:center; background:#fef2f2;'>{_fmt_diff_prod(r['cc_v'], r['cp_v'])}</td>",
                f"<td style='text-align:center; border-right:2px solid #94a3b8;'><span style='color:#dc2626; font-weight:900;'>{r['cc_share']:.1f}%</span> <span style='color:#475569; font-size:11.5px;'>({c_unit_tag})</span></td>"
            ]

            if p_curr_is_wk:
                row_str.extend([dash_td] * 6)
            elif p_prev_is_wk:
                row_str.extend([
                    dash_td,
                    f"<td style='text-align:center; color:#047857; font-weight:900;'>{r['sc_q']:,.0f}</td>",
                    dash_td,
                    f"<td style='text-align:right; padding-right:6px; color:#065f46; font-weight:900;'>{r['sc_v']:,.0f}</td>",
                    dash_td,
                    f"<td style='text-align:center;'><span style='color:#059669; font-weight:900;'>{r['sc_share']:.1f}%</span> <span style='color:#475569; font-size:11.5px;'>({s_unit_tag})</span></td>"
                ])
            else:
                row_str.extend([
                    f"<td class='sub-td' style='text-align:center;'>{r['sp_q']:,.0f}</td>",
                    f"<td style='text-align:center; color:#047857; font-weight:900;'>{r['sc_q']:,.0f}</td>",
                    f"<td class='sub-td' style='text-align:right; padding-right:6px;'>{r['sp_v']:,.0f}</td>",
                    f"<td style='text-align:right; padding-right:6px; color:#065f46; font-weight:900;'>{r['sc_v']:,.0f}</td>",
                    f"<td style='text-align:center; background:#fef2f2;'>{_fmt_diff_prod(r['sc_v'], r['sp_v'])}</td>",
                    f"<td style='text-align:center;'><span style='color:#059669; font-weight:900;'>{r['sc_share']:.1f}%</span> <span style='color:#475569; font-size:11.5px;'>({s_unit_tag})</span></td>"
                ])
            row_str.append("</tr>")
            tbl_html.append("".join(row_str))

        # 최하단 합계 행
        tot_cp_q, tot_cp_v = df_sum_prod['cp_q'].sum(), df_sum_prod['cp_v'].sum()
        tot_sp_q, tot_sp_v = df_sum_prod['sp_q'].sum(), df_sum_prod['sp_v'].sum()
        tot_c_sh = (tot_cc_v / denom_c_curr * 100.0) if denom_c_curr > 0 else 0.0
        tot_s_sh = (tot_sc_v / denom_s_curr * 100.0) if denom_s_curr > 0 else 0.0
        tot_c_unit = f"{tot_cc_v / (tot_cc_q * 10.0):,.0f}만" if tot_cc_q > 0 else "-"
        tot_s_unit = f"{tot_sc_v / (tot_sc_q * 10.0):,.0f}만" if tot_sc_q > 0 else "-"

        tot_row = [
            "<tr style='background-color:#e2e8f0; border-top:2px solid #475569;'>",
            "<td style='text-align:center; font-weight:900; color:#0f172a; border-right:2px solid #94a3b8; background:#cbd5e1;'>🌟 현재 목록 합계</td>",
            f"<td style='text-align:center; font-weight:900; background:#e2e8f0;'>{tot_cp_q:,.0f}</td>",
            f"<td style='text-align:center; font-weight:900; color:#1e3a8a; background:#dbeafe;'>{tot_cc_q:,.0f}</td>",
            f"<td style='text-align:right; padding-right:6px; font-weight:900; background:#e2e8f0;'>{tot_cp_v:,.0f}</td>",
            f"<td style='text-align:right; padding-right:6px; font-weight:900; color:#1e3a8a; background:#dbeafe;'>{tot_cc_v:,.0f}</td>",
            f"<td style='text-align:center; background:#fee2e2;'>{_fmt_diff_prod(tot_cc_v, tot_cp_v)}</td>",
            f"<td style='text-align:center; font-weight:900; border-right:2px solid #94a3b8; background:#dbeafe;'>{tot_c_sh:.1f}% ({tot_c_unit})</td>"
        ]
        if p_curr_is_wk:
            tot_row.extend([dash_td] * 6)
        elif p_prev_is_wk:
            tot_row.extend([
                dash_td,
                f"<td style='text-align:center; font-weight:900; color:#065f46; background:#d1fae5;'>{tot_sc_q:,.0f}</td>",
                dash_td,
                f"<td style='text-align:right; padding-right:6px; font-weight:900; color:#065f46; background:#d1fae5;'>{tot_sc_v:,.0f}</td>",
                dash_td,
                f"<td style='text-align:center; font-weight:900; background:#d1fae5;'>{tot_s_sh:.1f}% ({tot_s_unit})</td>"
            ])
        else:
            tot_row.extend([
                f"<td style='text-align:center; font-weight:900; background:#e2e8f0;'>{tot_sp_q:,.0f}</td>",
                f"<td style='text-align:center; font-weight:900; color:#065f46; background:#d1fae5;'>{tot_sc_q:,.0f}</td>",
                f"<td style='text-align:right; padding-right:6px; font-weight:900; background:#e2e8f0;'>{tot_sp_v:,.0f}</td>",
                f"<td style='text-align:right; padding-right:6px; font-weight:900; color:#065f46; background:#d1fae5;'>{tot_sc_v:,.0f}</td>",
                f"<td style='text-align:center; background:#fee2e2;'>{_fmt_diff_prod(tot_sc_v, tot_sp_v)}</td>",
                f"<td style='text-align:center; font-weight:900; background:#d1fae5;'>{tot_s_sh:.1f}% ({tot_s_unit})</td>"
            ])
        tot_row.append("</tr></tbody></table></div>")
        tbl_html.append("".join(tot_row))

        st.markdown("".join(tbl_html), unsafe_allow_html=True)
