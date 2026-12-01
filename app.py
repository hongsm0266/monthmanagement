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

st.set_page_config(page_title="충청호남팀 VDT / 상품 종합관리", layout="wide")
SHEET_URL = "https://docs.google.com/spreadsheets/d/1yZdc4BL5CHLwBQ2QGp8zD5_ov7LDKsEcnrONdQvDyHI/edit?gid=1748736055#gid=1748736055"

default_states = {
    'active_main_screen': "VDT",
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
    ".title-box { background: linear-gradient(90deg, #1e3a8a 0%, #3b82f6 100%); color: white; padding: 12px 16px; border-radius: 8px; margin-bottom: 10px; }",
    "h1, h3, h4 { font-weight: 900 !important; margin: 0; }",
    "h1 { font-size: 17px !important; color: white !important; display:flex; align-items:center; }",
    "h4 { font-size: 14px !important; color: #1e293b !important; }",
    ".wow-table { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 13px; margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }",
    ".wow-table thead th { position: static !important; height: auto !important; vertical-align: middle !important; background-color: #1e293b; color: white; padding: 8px 4px !important; text-align: center; border: 1px solid #334155; font-weight: 900; font-size: 12px; line-height: 1.35 !important; word-break: keep-all; }",
    ".wow-table thead th.sub-th { background-color: #334155 !important; color: #e2e8f0 !important; font-size: 11px !important; font-weight: 700 !important; padding: 5px 2px !important; }",
    ".wow-table td { padding: 7px 3px; text-align: right; border: 1px solid #cbd5e1; background-color: white; font-size: 13px; font-weight: 700; letter-spacing: -0.3px; word-break: keep-all; vertical-align: middle; }",
    ".wow-table td.sub-td { font-size: 11.5px; background-color: #f8fafc; color: #334155; }",
    ".wow-up { color: #dc2626; font-weight: 900; }",
    ".wow-down { color: #2563eb; font-weight: 900; }",
    ".wow-same { color: #64748b; font-weight: 600; }",
    "div.stButton > button { background: #f8fafc !important; color: #020617 !important; font-size: 12px !important; font-weight: 900 !important; border-radius: 6px !important; padding: 5px 8px !important; border: 1px solid #94a3b8 !important; height: auto !important; min-height: 34px; border-bottom: 2px solid #64748b !important; transition: all 0.1s ease !important; }",
    "div.stButton > button[kind='primary'] { background: linear-gradient(180deg, #dbeafe 0%, #bfdbfe 100%) !important; color: #1e3a8a !important; border: 1px solid #60a5fa !important; border-bottom: 2px solid #2563eb !important; }",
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

def _switch_screen(scr):
    st.session_state['active_main_screen'] = scr

cur_screen = st.session_state.get('active_main_screen', 'VDT')

st.markdown(
    "<div class='title-box' style='margin-bottom:8px;'><h1>📊 충청호남팀 VDT / 상품 종합관리 "
    f"<span style='font-size:13px; font-weight:normal; color:#bae6fd; margin-left:10px;'>({current_date.strftime('%y년 %m월 %d일')} 기준 · 화면 전환 클릭)</span></h1></div>",
    unsafe_allow_html=True
)

sw_c1, sw_c2, sw_c3 = st.columns([2.4, 2.4, 7.2])
with sw_c1:
    st.button(
        "✅ VDT 종합관리 (현재)" if cur_screen == "VDT" else "📊 VDT 종합관리 전환",
        key="btn_scr_vdt",
        type="primary" if cur_screen == "VDT" else "secondary",
        on_click=_switch_screen,
        args=("VDT",),
        use_container_width=True
    )
with sw_c2:
    st.button(
        "✅ 상품 종합관리 (현재)" if cur_screen == "PROD" else "🛋️ 상품 종합관리 전환",
        key="btn_scr_prod",
        type="primary" if cur_screen == "PROD" else "secondary",
        on_click=_switch_screen,
        args=("PROD",),
        use_container_width=True
    )
with sw_c3:
    cur_scr_txt = "📊 VDT 종합관리 화면" if cur_screen == "VDT" else "🛋️ 상품 종합관리 화면 (11대 품목 · 드릴다운 · 계약AC/매출AB)"
    st.markdown(
        f"<div style='padding-top:6px; font-size:13px; font-weight:900; color:#1e293b;'>"
        f"현재 화면: <span style='color:#1d4ed8;'>{cur_scr_txt}</span></div>",
        unsafe_allow_html=True
    )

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

if cur_screen == "VDT":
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

        daily_data, raw_snapshots, daily_raw_totals = {}, {}, {}
        sub_kw = ['합계', '소계', '총계', 'INT', '한밭', '위탁']
        exact_kw = ['목표', '사번', '비고', '계', '대리점', '대리점명', '이름', 'HC', 'HC명', '영업사원']
        dealer_names = ["둔산", "목포", "세종", "충주", "광양", "여수", "익산", "충청", "호남", "INT", "한밭"]
        curr_mode, last_valid_dealer = "", ""
        cur_dt = datetime.min.date()

        for row in all_daily_data:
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
                hc_name = re.sub(r'\d+', '', clean_str(raw_hc.split('(')[0]))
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
                    t_next, t_next_next = clean_val(safe_get(row, 24)), clean_val(safe_get(row, 25))
                else:
                    t_next, t_next_next = clean_val(safe_get(row, 23)), clean_val(safe_get(row, 24))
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
                hc_name = re.sub(r'\d+', '', clean_str(raw_dealer.split('(')[0]))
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
                t_sales_move = clean_val(safe_get(row, 19))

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
                hc_name = re.sub(r'\d+', '', clean_str(raw_dealer.split('(')[0]))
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
                    res[metric] = raw_snapshots[max(valid)][hc][metric]
            return res

        def get_direct_group_snap(target_d, target_dealers, min_d=None):
            res = {'sales':0, 'sales_move':0, 'online':0, 'cancel':0, 'next':0, 'next_next':0}
            vn = [d for d, dlrs in daily_raw_totals.items() if d <= target_d and any(v['has_normal'] for v in dlrs.values())]
            vo = [d for d, dlrs in daily_raw_totals.items() if d <= target_d and any(v['has_online'] for v in dlrs.values())]
            vm = [d for d, dlrs in daily_raw_totals.items() if d <= target_d and any(v.get('has_move_sales') for v in dlrs.values())]
            if min_d:
                vn = [d for d in vn if d >= min_d]
                vo = [d for d in vo if d >= min_d]
                vm = [d for d in vm if d >= min_d]
            if vn:
                for d_name, vals in daily_raw_totals[max(vn)].items():
                    if target_dealers is None or d_name in target_dealers:
                        res['sales'] += vals['sales']; res['next'] += vals['next']; res['next_next'] += vals['next_next']
            if vo:
                for d_name, vals in daily_raw_totals[max(vo)].items():
                    if target_dealers is None or d_name in target_dealers:
                        res['online'] += vals['online']; res['cancel'] += vals['cancel']
            if vm:
                for d_name, vals in daily_raw_totals[max(vm)].items():
                    if target_dealers is None or d_name in target_dealers:
                        res['sales_move'] += vals.get('sales_move', 0)
            return res

        def get_single_hc_snap(target_d, hc, min_d=None):
            res = {'sales':0, 'sales_move':0, 'online':0, 'cancel':0, 'next':0, 'next_next':0}
            vn = [d for d, hcs in raw_snapshots.items() if d <= target_d and any('sales' in m for m in hcs.values())]
            vo = [d for d, hcs in raw_snapshots.items() if d <= target_d and any('online' in m for m in hcs.values())]
            vm = [d for d, hcs in raw_snapshots.items() if d <= target_d and any('sales_move' in m for m in hcs.values())]
            if min_d:
                vn = [d for d in vn if d >= min_d]
                vo = [d for d in vo if d >= min_d]
                vm = [d for d in vm if d >= min_d]
            if vn and hc in raw_snapshots[max(vn)]:
                res['sales'] = raw_snapshots[max(vn)][hc].get('sales', 0)
                res['next'] = raw_snapshots[max(vn)][hc].get('next', 0)
                res['next_next'] = raw_snapshots[max(vn)][hc].get('next_next', 0)
            if vo and hc in raw_snapshots[max(vo)]:
                res['online'] = raw_snapshots[max(vo)][hc].get('online', 0)
                res['cancel'] = raw_snapshots[max(vo)][hc].get('cancel', 0)
            if vm and hc in raw_snapshots[max(vm)]:
                res['sales_move'] = raw_snapshots[max(vm)][hc].get('sales_move', 0)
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
                            for k in ['amt', 'est', 'cnt', 'amt_we', 'amt_wd', 'amt_move', 'cnt_move']:
                                item[k] += d_val.get(k, 0)
                curr += timedelta(days=1)

            snap_fn = (lambda d, md: get_single_hc_snap(d, target_hcs[0], md)) if is_single_hc else (lambda d, md: get_direct_group_snap(d, target_dealers, md))
            if r_start.year == r_end.year and r_start.month == r_end.month:
                m_start = r_start.replace(day=1)
                snap_end, snap_prev = snap_fn(r_end, m_start), snap_fn(r_start - timedelta(days=1), m_start)
                item['sales'] = snap_end['sales'] - snap_prev['sales']
                item['sales_move'] = snap_end['sales_move'] - snap_prev['sales_move']
                item['online'] = snap_end['online'] - snap_prev['online']
                item['cancel'] = snap_end['cancel'] - snap_prev['cancel']
                item['next_sales'] = snap_end['next'] - snap_prev['next']
            else:
                m1_end = (r_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                m1_start, m2_start = r_start.replace(day=1), r_end.replace(day=1)
                s1e, s1p = snap_fn(m1_end, m1_start), snap_fn(r_start - timedelta(days=1), m1_start)
                s2e, s2s = snap_fn(r_end, m2_start), snap_fn(m2_start, m2_start)
                item['sales'] = (s1e['sales'] - s1p['sales']) + (s2e['sales'] - s1e['next'])
                item['sales_move'] = (s1e['sales_move'] - s1p['sales_move']) + s2e['sales_move']
                m2_o = 0 if r_end.day == 1 else (s2e['online'] - s2s['online'])
                m2_c = 0 if r_end.day == 1 else (s2e['cancel'] - s2s['cancel'])
                item['online'] = (s1e['online'] - s1p['online']) + m2_o
                item['cancel'] = (s1e['cancel'] - s1p['cancel']) + m2_c
                item['next_sales'] = (s1e['next'] - s1p['next']) + (s2e['next'] - s1e['next_next'])
            return item

        def get_day_filter_blocks(start_d, end_d, is_weekend):
            blocks, cur, b_start = [], start_d, None
            while cur <= end_d:
                if ((cur.weekday() >= 5) if is_weekend else (cur.weekday() < 5)):
                    if b_start is None: b_start = cur
                elif b_start is not None:
                    blocks.append((b_start, cur - timedelta(days=1))); b_start = None
                cur += timedelta(days=1)
            if b_start is not None: blocks.append((b_start, end_d))
            return blocks

        def calc_weekly_net_increments(target_hcs, target_dealers=None, is_single_hc=False, day_filter=None):
            w_res = [new_d() for _ in range(8)]
            for i in range(8):
                s_dt, e_dt = trend_ranges[i][0].date(), trend_ranges[i][1].date()
                if day_filter is None:
                    w_res[i] = calc_range_metrics(s_dt, e_dt, target_hcs, target_dealers, is_single_hc)
                else:
                    for bs, be in get_day_filter_blocks(s_dt, e_dt, is_weekend=(day_filter == 'WE')):
                        part = calc_range_metrics(bs, be, target_hcs, target_dealers, is_single_hc)
                        for k in w_res[i].keys(): w_res[i][k] += part[k]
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

        mtd_target_dates = {mtd_labels[0]: t_mtd, mtd_labels[1]: t_prev1, mtd_labels[2]: t_prev2, mtd_labels[3]: t_prev_y, mtd_labels[4]: custom_prev_dt}

        for hc in existing_hcs:
            for lbl, t_date in mtd_target_dates.items():
                m_start = t_date.replace(day=1)
                prev_m_end = m_start - timedelta(days=1)
                snap = get_snap(t_date, hc, min_d=m_start)
                prev_m_snap = get_snap(prev_m_end, hc, min_d=prev_m_end.replace(day=1))
                trend_hc_mtd[hc][lbl].update({'sales': snap['sales'], 'sales_move': snap['sales_move'], 'prev_carry': prev_m_snap['next'], 'online': snap['online'], 'cancel': snap['cancel'], 'next_sales': snap['next']})
                curr = m_start
                while curr <= t_date:
                    if curr in daily_data and hc in daily_data[curr]:
                        for k in ['amt', 'est', 'cnt', 'amt_we', 'amt_wd', 'amt_move', 'cnt_move']:
                            trend_hc_mtd[hc][lbl][k] += daily_data[curr][hc].get(k, 0)
                    curr += timedelta(days=1)

            for y, m in sorted_ym:
                lbl = f"📊 [월마감] {y%100}년 {m}월"
                m_start = datetime(y, m, 1).date()
                m_end = (m_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                prev_m_end = m_start - timedelta(days=1)
                snap = get_snap(m_end, hc, min_d=m_start)
                prev_m_snap = get_snap(prev_m_end, hc, min_d=prev_m_end.replace(day=1))
                trend_hc_m[hc][lbl].update({'sales': snap['sales'], 'sales_move': snap['sales_move'], 'prev_carry': prev_m_snap['next'], 'online': snap['online'], 'cancel': snap['cancel'], 'next_sales': snap['next']})
                curr = m_start
                while curr <= m_end:
                    if curr in daily_data and hc in daily_data[curr]:
                        for k in ['amt', 'est', 'cnt', 'amt_we', 'amt_wd', 'amt_move', 'cnt_move']:
                            trend_hc_m[hc][lbl][k] += daily_data[curr][hc].get(k, 0)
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
                for lbl in month_labels:
                    for k in keys_to_sum: trend_reg_m[reg][lbl][k] += trend_dlr_m.get(d, {}).get(lbl, new_d())[k]
                for lbl in mtd_labels:
                    for k in keys_to_sum: trend_reg_mtd[reg][lbl][k] += trend_dlr_mtd.get(d, {}).get(lbl, new_d())[k]

        def calc_monthly_filtered(target_hcs, target_dealers=None, is_single_hc=False, day_filter='WD'):
            m_res = {lbl: new_d() for lbl in month_labels}
            for y, m in sorted_ym:
                lbl = f"📊 [월마감] {y%100}년 {m}월"
                m_start = datetime(y, m, 1).date()
                m_end = (m_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                for bs, be in get_day_filter_blocks(m_start, m_end, is_weekend=(day_filter == 'WE')):
                    part = calc_range_metrics(bs, be, target_hcs, target_dealers, is_single_hc)
                    for k in m_res[lbl].keys(): m_res[lbl][k] += part[k]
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
                    try: s_dt = e_dt = datetime(cy, int(dt_match[0]), int(dt_match[1])).date()
                    except: pass
                if s_dt and e_dt:
                    curr = s_dt
                    while curr <= e_dt:
                        if curr in daily_data and hc in daily_data[curr]:
                            d_val = daily_data[curr][hc]
                            for k in ['amt', 'est', 'cnt']:
                                acts[hc][wk_lbl][k] += d_val[k]
                                if md in valid_dealers: rdw[md][wk_lbl][k] += d_val[k]
                        curr += timedelta(days=1)
            curr = eff_selected_date.replace(day=1)
            while curr <= eff_selected_date:
                if curr in daily_data and hc in daily_data[curr]:
                    d_val = daily_data[curr][hc]
                    for k in ['amt', 'est', 'cnt']:
                        month_acts[hc][k] += d_val[k]
                        if md in valid_dealers: rdm[md][k] += d_val[k]
                curr += timedelta(days=1)

        dealer_active_hcs, dealer_sales_sum_active = {}, {}
        for d, hc, tgt in hc_info_raw:
            hc_c = clean_str(hc)
            if hc_c not in EXCLUDED_HCS:
                dealer_active_hcs.setdefault(d, []).append(hc_c)
        for d, hc, tgt in hc_info_raw:
            al = dealer_active_hcs.get(d, [])
            if not al or clean_str(hc) in al:
                dealer_sales_sum_active[d] = dealer_sales_sum_active.get(d, 0.0) + tgt

        final_hc_sales_tgt, targets = {}, {}
        for d, hc, tgt in hc_info_raw:
            hc_c = clean_str(hc)
            wt = (tgt / dealer_sales_sum_active.get(d, 1.0)) if hc_c not in EXCLUDED_HCS and dealer_sales_sum_active.get(d, 0) > 0 else 0.0
            final_hc_sales_tgt[hc_c] = dealer_sales_sum.get(d, 0.0) * wt
            targets[hc_c] = {
                wk: {
                    'amt': dealer_targets.get(d, {}).get(wk, {}).get('amt', 0) * wt,
                    'est': dealer_targets.get(d, {}).get(wk, {}).get('est', 0) * wt,
                    'cnt': dealer_targets.get(d, {}).get(wk, {}).get('cnt', 0) * wt
                } for wk in week_keys
            }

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
            r_d = [
                d, hc_c, tgt, sa, 0.0,
                sum(targets.get(hc_c, {}).get(wk, {}).get('amt', 0) for wk in week_keys), ma['amt'], 0.0,
                sum(targets.get(hc_c, {}).get(wk, {}).get('est', 0) for wk in week_keys), ma['est'], 0.0,
                sum(targets.get(hc_c, {}).get(wk, {}).get('cnt', 0) for wk in week_keys), ma['cnt'], 0.0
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
                    tv_0 = float(stot.get((c[0],c[1],'목표'), 0) or 0)
                    av_0 = float(stot.get((c[0],c[1],'ACT'), 0) or 0)
                    stot[c] = round((av_0 / tv_0 * 100), 0) if tv_0 > 0 else 0.0
            rr.append(pd.Series(stot))

        gt = df.select_dtypes(include=[np.number]).sum()
        gt[d_c], gt[h_c] = "🌟 총계", "🌟 총계"
        gt[('🌟 당월 합계', '계약액(천)', 'ACT')] = sum(rdm.get(d, {}).get('amt', 0) for d in df[d_c].unique())
        gt[('🌟 당월 합계', '견적건', 'ACT')] = sum(rdm.get(d, {}).get('est', 0) for d in df[d_c].unique())
        gt[('🌟 당월 합계', '계약건', 'ACT')] = sum(rdm.get(d, {}).get('cnt', 0) for d in df[d_c].unique())
        sd = df[d_c].unique()[0] if not df.empty else None
        if sd and sd in rdw:
            for wk in rdw[sd].keys():
                wc = [c[0] for c in df.columns if wk in c[0]]
                if wc:
                    w = wc[0]
                    gt[(w, '계약액(천)', 'ACT')] = sum(rdw.get(d, {}).get(wk, {}).get('amt', 0) for d in df[d_c].unique())
                    gt[(w, '견적건', 'ACT')] = sum(rdw.get(d, {}).get(wk, {}).get('est', 0) for d in df[d_c].unique())
                    gt[(w, '계약건', 'ACT')] = sum(rdw.get(d, {}).get(wk, {}).get('cnt', 0) for d in df[d_c].unique())
        for c in df.columns[2:]:
            if c[2] == '달성율(%)':
                tv_0 = float(gt.get((c[0],c[1],'목표'), 0) or 0)
                av_0 = float(gt.get((c[0],c[1],'ACT'), 0) or 0)
                gt[c] = round((av_0 / tv_0 * 100), 0) if tv_0 > 0 else 0.0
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
            return s.split("(")[0].strip() if "(" in s else s

        st.markdown("#### 💡 **주/월 종합지표 비교 (데이터 비교 선택)**")

        if st.session_state.get('wow_curr') not in curr_options:
            st.session_state['wow_curr'] = curr_options[0]
        sel_curr = st.session_state['wow_curr']

        prev_options = [prev1_mtd_label, prev2_mtd_label, prevy_mtd_label, custom_mtd_opt_label] if sel_curr in curr_mtd_options else all_normal_options
        if st.session_state.get('wow_prev') not in prev_options:
            st.session_state['wow_prev'] = prev_options[0]
        sel_prev = st.session_state['wow_prev']

        st.session_state['wow_curr_org'] = st.session_state['wow_curr_hc'] = sel_curr
        st.session_state['wow_prev_org'] = st.session_state['wow_prev_hc'] = sel_prev
        st.session_state['custom_prev_dt_org'] = st.session_state['custom_prev_dt_hc'] = st.session_state['custom_prev_date']

        vt = st.session_state['view_target']
        is_custom_prev_active = (sel_prev == custom_mtd_opt_label)

        tab_org, tab_hc = st.tabs(["🏢 조직별 비교 (전체·상권·대리점)", "👤 인원별 비교 (영업사원)"])

        with tab_org:
            st.markdown('<div id="org-buttons"></div>', unsafe_allow_html=True)
            c_o = st.columns([12, 2, 12, 9, 9, 9, 9, 2, 12, 9, 9, 9])
            for idx, (lbl, tgt) in enumerate([
                ("I 전체통합", "충청호남팀 전체"), ("|", ""),
                ("I 충청통합", "충청팀 통합"), ("둔산", "둔산 대리점"), ("세종", "세종 대리점"), ("목포", "목포 대리점"), ("충주", "충주 대리점"),
                ("|", ""),
                ("I 호남통합", "호남팀 통합"), ("광양", "광양 대리점"), ("익산", "익산 대리점"), ("여수", "여수 대리점")
            ]):
                with c_o[idx]:
                    if lbl == "|":
                        st.markdown("<div style='text-align:center; padding-top:5px; color:#cbd5e1; font-weight:bold; font-size:16px;'>|</div>", unsafe_allow_html=True)
                    else:
                        st.button(f"✅ {lbl.replace('I ', '')}" if vt == tgt else lbl, key=f"btn_org_{idx}", type=btn_type(tgt), on_click=set_view, args=(tgt,), use_container_width=True)

            q_cols = st.columns([2.2, 3.1, 1.8, 4.9]) if is_custom_prev_active else st.columns([2.2, 4.9, 4.9])
            with q_cols[0]: st.markdown("<div style='text-align:center; padding-top:28px; font-weight:900; color:#1e293b; font-size:14px;'>📅 기간 비교 선택 ➡️</div>", unsafe_allow_html=True)
            with q_cols[1]:
                st.markdown("<div style='font-size:14px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                st.selectbox("비교 기준(조직)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_org", on_change=sync_prev_from_org, label_visibility="collapsed")
            if is_custom_prev_active:
                with q_cols[2]:
                    st.markdown("<div style='font-size:13px; font-weight:900; color:#2563eb; margin-bottom:4px;'>📌 비교 기준일 지정</div>", unsafe_allow_html=True)
                    st.date_input("비교 날짜 지정(조직)", min_value=min_date_in_sheet, max_value=current_date.date(), key="custom_prev_dt_org", on_change=sync_custom_dt_from_org, label_visibility="collapsed")
                with q_cols[3]:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(조직)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_org", on_change=sync_curr_from_org, label_visibility="collapsed")
            else:
                with q_cols[2]:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(조직)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_org", on_change=sync_curr_from_org, label_visibility="collapsed")

        with tab_hc:
            all_hc_rows = [(r[('기본정보','대리점','대리점')], r[('기본정보','HC명','HC명')]) for _, r in final_df.iterrows() if r[('기본정보','HC명','HC명')] not in ["🌟 총계","합계","상권합계"] and r[('기본정보','HC명','HC명')] not in EXCLUDED_HCS]
            hc_top1, hc_top2 = st.columns([3.5, 8.5])
            with hc_top1:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#1e293b; margin-bottom:4px;'>🏢 소속 대리점 필터</div>", unsafe_allow_html=True)
                sel_d_filter = st.selectbox("소속 대리점", options=["전체 대리점", "둔산", "세종", "목포", "충주", "광양", "익산", "여수"], key="hc_dealer_filter", label_visibility="collapsed")
            with hc_top2:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#1d4ed8; margin-bottom:4px;'>👤 영업사원 선택 (선택 시 즉시 지표 및 그래프 전환)</div>", unsafe_allow_html=True)
                filtered_hl = ["✨ 인원별 상세 실적 (선택하세요)"] + [f"👤 {d_nm} - {h_nm}" for d_nm, h_nm in all_hc_rows if sel_d_filter == "전체 대리점" or d_nm == sel_d_filter]
                if st.session_state.get('hc_selector') not in filtered_hl: st.session_state['hc_selector'] = filtered_hl[0]
                st.selectbox("인원선택", options=filtered_hl, key='hc_selector', on_change=on_hc_select, label_visibility="collapsed")

            hq_cols = st.columns([2.2, 3.1, 1.8, 4.9]) if is_custom_prev_active else st.columns([2.2, 4.9, 4.9])
            with hq_cols[0]: st.markdown("<div style='text-align:center; padding-top:28px; font-weight:900; color:#1e293b; font-size:14px;'>📅 기간 비교 선택 ➡️</div>", unsafe_allow_html=True)
            with hq_cols[1]:
                st.markdown("<div style='font-size:14px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                st.selectbox("비교 기준(인원)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_hc", on_change=sync_prev_from_hc, label_visibility="collapsed")
            if is_custom_prev_active:
                with hq_cols[2]:
                    st.markdown("<div style='font-size:13px; font-weight:900; color:#2563eb; margin-bottom:4px;'>📌 비교 기준일 지정</div>", unsafe_allow_html=True)
                    st.date_input("비교 날짜 지정(인원)", min_value=min_date_in_sheet, max_value=current_date.date(), key="custom_prev_dt_hc", on_change=sync_custom_dt_from_hc, label_visibility="collapsed")
                with hq_cols[3]:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(인원)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_hc", on_change=sync_curr_from_hc, label_visibility="collapsed")
            else:
                with hq_cols[2]:
                    st.markdown("<div style='font-size:14px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                    st.selectbox("조회 기준(인원)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_hc", on_change=sync_curr_from_hc, label_visibility="collapsed")

        vt, sel_prev, sel_curr = st.session_state['view_target'], st.session_state['wow_prev'], st.session_state['wow_curr']
        c_dt_disp = st.session_state['custom_prev_date']
        prev_disp_label = (f"[{c_dt_disp.month}/{c_dt_disp.day}일]지정누적" if c_dt_disp.year == selected_date.year else f"[{c_dt_disp.year%100}.{c_dt_disp.month}/{c_dt_disp.day}일]지정누적") if sel_prev == custom_mtd_opt_label else str(sel_prev)

        def get_period_data(label, hc_or_dlr_key, day_filter=None):
            empty_d = {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0}
            if label in trend_labels:
                idx = trend_labels.index(label)
                wk_key = 'W_WD' if day_filter == 'WD' else ('W_WE' if day_filter == 'WE' else 'W')
                if vt == "충청호남팀 전체": return trend_pack[wk_key]['tot'][idx]
                if vt in ["충청팀 통합", "호남팀 통합"]: return trend_pack[wk_key]['reg'][hc_or_dlr_key][idx]
                if "대리점" in vt: return trend_pack[wk_key]['dlr'].get(hc_or_dlr_key, [empty_d]*8)[idx]
                return trend_pack[wk_key]['hc'].get(hc_or_dlr_key, [empty_d]*8)[idx]
            if label in month_labels:
                m_key = 'M_WD' if day_filter == 'WD' else ('M_WE' if day_filter == 'WE' else 'M')
                if vt == "충청호남팀 전체": return trend_pack[m_key]['tot'][label]
                if vt in ["충청팀 통합", "호남팀 통합"]: return trend_pack[m_key]['reg'][hc_or_dlr_key][label]
                if "대리점" in vt: return trend_pack[m_key]['dlr'].get(hc_or_dlr_key, {lbl: empty_d for lbl in month_labels})[label]
                return trend_pack[m_key]['hc'].get(hc_or_dlr_key, {lbl: empty_d for lbl in month_labels})[label]
            if label in mtd_labels:
                if vt == "충청호남팀 전체": return trend_pack['MTD']['tot'][label]
                if vt in ["충청팀 통합", "호남팀 통합"]: return trend_pack['MTD']['reg'][hc_or_dlr_key][label]
                if "대리점" in vt: return trend_pack['MTD']['dlr'].get(hc_or_dlr_key, {lbl: empty_d for lbl in mtd_labels})[label]
                return trend_pack['MTD']['hc'].get(hc_or_dlr_key, {lbl: empty_d for lbl in mtd_labels})[label]
            return empty_d

        if vt == "충청호남팀 전체": ct, data_key = "충청호남팀 전체", "tot"
        elif vt in ["충청팀 통합", "호남팀 통합"]: ct, data_key = vt, ("충청상권" if vt == "충청팀 통합" else "호남상권")
        elif "대리점" in vt: td = vt.replace(" 대리점", ""); ct, data_key = f"{td} 대리점", td
        else: thc = vt.replace("👤 ", "").split(" - ")[1]; ct, data_key = f"{thc} 님", thc

        def td_cell(val, p_val, is_unit=False, is_rate=False, is_sub=False):
            delta = val - p_val
            sub_cls = " class='sub-td'" if is_sub else ""
            if is_rate: v_s = f"{delta:+.1f}p%"
            else:
                pct_str = f"<br><span style='font-size:10px;'>({(delta/abs(p_val)*100):+.0f}%)</span>" if p_val != 0 else ""
                v_s = (f"+{int(delta):,}만{pct_str}" if delta > 0 else f"{int(delta):,}만{pct_str}") if is_unit else (f"+{delta:,.0f}{pct_str}" if delta > 0 else f"{delta:,.0f}{pct_str}")
            if delta > 0: return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-up'>{v_s} 🔺</span></td>"
            if delta < 0: return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-down'>{v_s} 🔻</span></td>"
            return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-same'>-</span></td>"

        def td_val(v, is_pct=False, is_unit=False, is_tgt=False, bg="", is_sub=False, border_r=""):
            s = f"{v:.1f}%" if is_pct else (f"{int(v):,}" if is_unit else f"{v:,.0f}")
            sub_cls = " class='sub-td'" if is_sub else ""
            c = "color:#1e3a8a; font-weight:900;" if (is_tgt and not is_sub) else ("color:#1e40af; font-weight:800;" if is_tgt else "font-weight:600;")
            return f"<td{sub_cls} style='text-align:center; {c} {f'background-color:{bg};' if bg else ''} {f'border-right:{border_r};' if border_r else ''}'>{s}</td>"

        def td_val_str(v_str, is_tgt=False, bg="", is_sub=False):
            sub_cls = " class='sub-td'" if is_sub else ""
            c = "color:#1e3a8a; font-weight:900;" if is_tgt else "font-weight:600;"
            return f"<td{sub_cls} style='text-align:center; {c} {f'background-color:{bg};' if bg else ''}'>{v_str}</td>"

        pv, tv = get_period_data(sel_prev, data_key), get_period_data(sel_curr, data_key)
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
        po_pct = f"<br><span style='font-size:11px; font-weight:900; color:#0284c7;'>({po/ps*100:.0f}%)</span>" if ps > 0 else "<br><span style='font-size:11px; color:#64748b;'>(0%)</span>"
        to_pct = f"<br><span style='font-size:11px; font-weight:900; color:#0284c7;'>({to/ts*100:.0f}%)</span>" if ts > 0 else "<br><span style='font-size:11px; color:#64748b;'>(0%)</span>"

        curr_is_week, prev_is_week = "▪️" in str(sel_curr), "▪️" in str(sel_prev)
        closed_cell = "<td style='text-align:center; color:#94a3b8; background-color:#e2e8f0;'>-</td>"
        closed_sub = "<td class='sub-td' style='text-align:center; color:#94a3b8; background-color:#e2e8f0;'>-</td>"

        html_wow = '''
        <table class="wow-table" style="width: 100%; border: 2px solid #94a3b8; border-radius: 8px; overflow: hidden; margin-top: 8px;">
            <colgroup>
                <col style="width: 11%;"><col style="width: 7.5%;"><col style="width: 6.2%;"><col style="width: 6.2%;">
                <col style="width: 6.8%;"><col style="width: 7.5%;"><col style="width: 6.2%;"><col style="width: 6.2%;">
                <col style="width: 6.8%;"><col style="width: 5.5%;"><col style="width: 5.5%;">
                <col style="width: 5.5%;"><col style="width: 5.8%;"><col style="width: 6.8%;">
            </colgroup>
            <thead>
                <tr style="background-color: #1e293b; color: white;">
                    <th rowspan="2" style="border-right: 2px solid #94a3b8;">선택 대상<br><span style="font-size:11px; color:#fde047;">({CT})</span></th>
                    <th colspan="3" style="border-bottom: 1px solid #475569;">💰 총 계약액 (천원)</th>
                    <th rowspan="2" style="background-color:#292524; color:#fde68a;">📦 전월이월<br>(천원)</th>
                    <th colspan="3" style="border-bottom: 1px solid #475569;">💰 총 매출액 (천원)</th>
                    <th rowspan="2">💻 온라인매출<br>(천원)</th>
                    <th rowspan="2">📝 견적<br>(건)</th><th rowspan="2">🤝 계약<br>(건)</th>
                    <th rowspan="2">📊 계약률<br>(%)</th><th rowspan="2">💸 객단가<br>(만원)</th><th rowspan="2">📉 총 취소액<br>(천원)</th>
                </tr>
                <tr>
                    <th style="font-size:11.5px; border-right:1px dashed #64748b; padding:4px 2px !important;">합계</th><th class="sub-th">└ 워크인</th><th class="sub-th">└ 입주</th>
                    <th style="font-size:11.5px; border-right:1px dashed #64748b; padding:4px 2px !important;">합계</th><th class="sub-th">└ 워크인</th><th class="sub-th">└ 입주</th>
                </tr>
            </thead>
            <tbody>
                <tr style='background-color: #f8fafc;'>
                    <td style='text-align:center; font-weight:900; border-right:2px solid #94a3b8; color:#64748b; font-size:12px;'>{SEL_PREV}</td>
                    {TD_PA} {TD_PW} {TD_PM} {DISP_PCARRY} {DISP_PS} {DISP_PSW} {DISP_PSM} {DISP_PO} {TD_PE} {TD_PC} {TD_PR} {TD_PU} {TD_PCAN}
                </tr>
                <tr style='background-color: white;'>
                    <td style='text-align:center; font-weight:900; color:#1e3a8a; border-right:2px solid #94a3b8; font-size:12px;'>{SEL_CURR}</td>
                    {TD_TA} {TD_TW} {TD_TM} {DISP_TCARRY} {DISP_TS} {DISP_TSW} {DISP_TSM} {DISP_TO} {TD_TE} {TD_TC} {TD_TR} {TD_TU} {TD_TCAN}
                </tr>
                <tr style='background-color: #fef2f2;'>
                    <td style='text-align:center; font-weight:900; color:#b91c1c; border-right:2px solid #94a3b8; font-size:12px;'>지표 간 증감</td>
                    {DIFF_A} {DIFF_W} {DIFF_M} {DIFF_CARRY} {DIFF_S} {DIFF_SW} {DIFF_SM} {DIFF_O} {DIFF_E} {DIFF_C} {DIFF_R} {DIFF_U} {DIFF_CAN}
                </tr>
            </tbody>
        </table>
        '''
        reps = {
            "{CT}": ct, "{SEL_PREV}": prev_disp_label, "{SEL_CURR}": str(sel_curr),
            "{TD_PA}": td_val(pa, border_r="1px dashed #94a3b8"), "{TD_PW}": td_val(pw, is_sub=True), "{TD_PM}": td_val(pm, is_sub=True),
            "{DISP_PCARRY}": closed_cell if prev_is_week else td_val(p_carry, bg='#fffbeb'),
            "{DISP_PS}": closed_cell if prev_is_week else td_val(ps, border_r="1px dashed #94a3b8"),
            "{DISP_PSW}": closed_sub if prev_is_week else td_val(ps_walk, is_sub=True),
            "{DISP_PSM}": closed_sub if prev_is_week else td_val(ps_move, is_sub=True),
            "{DISP_PO}": closed_cell if prev_is_week else td_val_str(f"{po:,.0f}{po_pct}"),
            "{TD_PE}": td_val(pe), "{TD_PC}": td_val(pc), "{TD_PR}": td_val(pr, True), "{TD_PU}": td_val(pu, False, True), "{TD_PCAN}": td_val(p_can),
            "{TD_TA}": td_val(ta, is_tgt=True, border_r="1px dashed #94a3b8"), "{TD_TW}": td_val(tw, is_tgt=True, is_sub=True), "{TD_TM}": td_val(tm, is_tgt=True, is_sub=True),
            "{DISP_TCARRY}": closed_cell if curr_is_week else td_val(t_carry, is_tgt=True, bg='#fffbeb'),
            "{DISP_TS}": closed_cell if curr_is_week else td_val(ts, is_tgt=True, border_r="1px dashed #94a3b8"),
            "{DISP_TSW}": closed_sub if curr_is_week else td_val(ts_walk, is_tgt=True, is_sub=True),
            "{DISP_TSM}": closed_sub if curr_is_week else td_val(ts_move, is_tgt=True, is_sub=True),
            "{DISP_TO}": closed_cell if curr_is_week else td_val_str(f"{to:,.0f}{to_pct}", is_tgt=True),
            "{TD_TE}": td_val(te, is_tgt=True), "{TD_TC}": td_val(tc, is_tgt=True), "{TD_TR}": td_val(tr, True, is_tgt=True), "{TD_TU}": td_val(tu, False, True, is_tgt=True), "{TD_TCAN}": td_val(t_can, is_tgt=True),
            "{DIFF_A}": td_cell(ta, pa), "{DIFF_W}": td_cell(tw, pw, is_sub=True), "{DIFF_M}": td_cell(tm, pm, is_sub=True),
            "{DIFF_CARRY}": closed_cell if (curr_is_week or prev_is_week) else td_cell(t_carry, p_carry),
            "{DIFF_S}": closed_cell if (curr_is_week or prev_is_week) else td_cell(ts, ps),
            "{DIFF_SW}": closed_sub if (curr_is_week or prev_is_week) else td_cell(ts_walk, ps_walk, is_sub=True),
            "{DIFF_SM}": closed_sub if (curr_is_week or prev_is_week) else td_cell(ts_move, ps_move, is_sub=True),
            "{DIFF_O}": closed_cell if (curr_is_week or prev_is_week) else td_cell(to, po),
            "{DIFF_E}": td_cell(te, pe), "{DIFF_C}": td_cell(tc, pc), "{DIFF_R}": td_cell(tr, pr, is_rate=True), "{DIFF_U}": td_cell(tu, pu, is_unit=True), "{DIFF_CAN}": td_cell(t_can, p_can)
        }
        for k_r, v_r in reps.items(): html_wow = html_wow.replace(k_r, v_r)
        st.markdown(html_wow, unsafe_allow_html=True)
        st.markdown("---")

        def toggle_state(key): st.session_state[key] = not st.session_state[key]
        def toggle_day_filter(key):
            other = 't_we' if key == 't_wd' else 't_wd'
            nv = not st.session_state[key]
            st.session_state[key] = nv
            if nv:
                st.session_state[other] = False
                if not any(st.session_state[k] for k in metric_toggle_keys): st.session_state['t_amt'] = True

        prev_short, curr_short = short_period_name(prev_disp_label), short_period_name(sel_curr)
        t_c1, t_c2, t_c3 = st.columns([4.7, 4.1, 1.2])
        with t_c1:
            badge = ""
            if st.session_state['t_wd']: badge += " <span style='background:#dbeafe;color:#1d4ed8;padding:2px 7px;border-radius:6px;font-size:12px;'>⚡ 주중</span>"
            elif st.session_state['t_we']: badge += " <span style='background:#fee2e2;color:#dc2626;padding:2px 7px;border-radius:6px;font-size:12px;'>⚡ 주말</span>"
            if st.session_state['show_comparison']: badge += f" <span style='background:#fef08a;color:#854d0e;padding:2px 7px;border-radius:6px;font-size:12px;'>📊 {prev_short} vs {curr_short}</span>"
            st.markdown(f"<h4>📈 {ct} 실적 추이 그래프{badge}</h4>", unsafe_allow_html=True)
        with t_c2:
            vm = st.radio("보기 기준", ["주간 추이 (최근 8주)", "월간 누적 추이", "🔥 최근 4주"], horizontal=True, label_visibility="collapsed", key='view_mode_selector')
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
                    ecn = f"{wk} ({date_headers.get(wk, '')})"
                    t_amts.append(row_data[(ecn, '계약액(천)', '목표')].values[0] / 100000.0)
                    a_amts.append(row_data[(ecn, '계약액(천)', 'ACT')].values[0] / 100000.0)
                else: t_amts.append(0); a_amts.append(0)
            fig = go.Figure()
            fig.add_trace(go.Bar(name='목표 계약액', x=[f"<b>{wk} ({date_headers.get(wk, '')})</b>" for wk in last_4_keys], y=t_amts, marker_color='#94a3b8', text=[f"{v:.1f}억" for v in t_amts], textposition='outside', cliponaxis=False))
            fig.add_trace(go.Bar(name='실제 계약액', x=[f"<b>{wk} ({date_headers.get(wk, '')})</b>" for wk in last_4_keys], y=a_amts, marker_color='#2563eb', text=[f"<b>{v:.1f}억</b>" for v in a_amts], textposition='outside', cliponaxis=False))
            fig.update_layout(barmode='group', height=480, margin=dict(l=20, r=20, t=65, b=25), plot_bgcolor='white', yaxis=dict(range=[0, max(max(t_amts+a_amts)*1.25, 0.5)], title="금액 (억)", gridcolor='#f1f5f9'))
            st.plotly_chart(fig, use_container_width=True)
        else:
            la = month_labels if is_m else trend_labels
            la_chart = [f"<b>{l}</b>" for l in la]
            active_day_filter = 'WD' if st.session_state['t_wd'] else ('WE' if st.session_state['t_we'] else None)
            pack_key = ('M_WD' if is_m else 'W_WD') if active_day_filter == 'WD' else (('M_WE' if is_m else 'W_WE') if active_day_filter == 'WE' else ('M' if is_m else 'W'))
            empty_s = {'amt':0,'est':0,'cnt':0,'sales':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0,'next_sales':0}
            if vt == "충청호남팀 전체": sd = [trend_pack[pack_key]['tot'][l if is_m else trend_labels.index(l)] for l in la]
            elif vt in ["충청팀 통합", "호남팀 통합"]: sd = [trend_pack[pack_key]['reg'][data_key][l if is_m else trend_labels.index(l)] for l in la]
            elif "대리점" in vt: sd = [trend_pack[pack_key]['dlr'].get(data_key, {lbl: empty_s for lbl in la} if is_m else [empty_s]*8)[l if is_m else trend_labels.index(l)] for l in la]
            else: sd = [trend_pack[pack_key]['hc'].get(data_key, {lbl: empty_s for lbl in la} if is_m else [empty_s]*8)[l if is_m else trend_labels.index(l)] for l in la]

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

            y_a = [w.get('amt', 0)/100000 for w in sd]
            y_s = [w.get('sales', 0)/100000 for w in sd]
            y_n = [w.get('next_sales', 0)/100000 for w in sd]
            y_onl = [w.get('online', 0)/100000 for w in sd]
            y_can = [w.get('cancel', 0)/100000 for w in sd]
            y_av = [sum(y_a)/len(y_a) if y_a else 0] * len(y_a)
            y_m = [w.get('amt_move', 0)/100000 for w in sd]
            y_wk = [a - m for a, m in zip(y_a, y_m)]
            y_e = [w.get('est', 0) for w in sd]
            y_c = [w.get('cnt', 0) for w in sd]
            y_cm = [w.get('cnt_move', 0) for w in sd]
            y_cwk = [e - cm for e, cm in zip(y_e, y_cm)]
            y_r = [(c/e*100) if e>0 else 0 for e, c in zip(y_e, y_c)]
            y_u = [(a*100000/(c*10)) if c>0 else 0 for a, c in zip(y_a, y_c)]

            fig = go.Figure()
            ms = [10] * (len(la)-1) + [18]
            active_y_vals = []
            if st.session_state['t_amt']:
                active_y_vals.extend(y_a)
                fig.add_trace(go.Scatter(x=la_chart, y=y_a, mode='lines+markers+text', name='계약액', text=[f"<b>{v:.2f}억</b>" for v in y_a], textposition='top center', cliponaxis=False, textfont=dict(size=14, color='#0f172a'), line=dict(color='#0f172a', width=4), marker=dict(size=ms, color=['#0f172a']*(len(la)-1)+['#dc2626'])))
            if st.session_state['t_sales']:
                active_y_vals.extend(y_s)
                fig.add_trace(go.Scatter(x=la_chart, y=y_s, mode='lines+markers+text', name='당월매출순증분', text=[f"<b>{v:.2f}억</b>" for v in y_s], textposition='bottom center', cliponaxis=False, textfont=dict(size=14, color='#0d9488'), line=dict(color='#14b8a6', width=3), marker=dict(size=ms)))
            if st.session_state['t_next']:
                active_y_vals.extend(y_n)
                fig.add_trace(go.Scatter(x=la_chart, y=y_n, mode='lines+markers+text', name='이월매출', text=[f"<b>{v:.2f}억</b>" for v in y_n], textposition='top left', cliponaxis=False, textfont=dict(size=14, color='#d97706'), line=dict(color='#f59e0b', width=3), marker=dict(size=ms)))
            if st.session_state['t_onl']:
                active_y_vals.extend(y_onl)
                fig.add_trace(go.Scatter(x=la_chart, y=y_onl, mode='lines+markers+text', name='온라인매출', text=[f"<b>{v:.2f}억</b>" for v in y_onl], textposition='top right', cliponaxis=False, textfont=dict(size=13, color='#0284c7'), line=dict(color='#38bdf8', width=3), marker=dict(size=ms)))
            if st.session_state['t_avg']:
                active_y_vals.extend(y_av)
                avg_txt = [""] * len(la); avg_txt[len(la)//2] = f"<b>평균 {y_av[-1]:.2f}억</b>"
                fig.add_trace(go.Scatter(x=la_chart, y=y_av, mode='lines+text', name='평균선', text=avg_txt, textposition='top center', cliponaxis=False, line=dict(color='#94a3b8', width=2, dash='dash')))
            if st.session_state['t_walk']:
                active_y_vals.extend(y_wk)
                fig.add_trace(go.Scatter(x=la_chart, y=y_wk, mode='lines+markers+text', name='워크인', text=[f"{v:.2f}억 ({cw:,.0f})" for v, cw in zip(y_wk, y_cwk)], textposition='top center', cliponaxis=False, line=dict(color='#f97316', width=3, dash='dot'), marker=dict(size=ms)))
            if st.session_state['t_move']:
                active_y_vals.extend(y_m)
                fig.add_trace(go.Scatter(x=la_chart, y=y_m, mode='lines+markers+text', name='입주', text=[f"{v:.2f}억 ({cm:,.0f})" for v, cm in zip(y_m, y_cm)], textposition='bottom center', cliponaxis=False, line=dict(color='#a855f7', width=3, dash='dot'), marker=dict(size=ms)))
            if st.session_state['t_est']:
                fig.add_trace(go.Scatter(x=la_chart, y=y_e, mode='lines+markers+text', name='견적건', text=[f"<b>{v:,.0f}건</b>" for v in y_e], textposition='top center', cliponaxis=False, line=dict(color='#4338ca', width=3), marker=dict(size=ms), yaxis='y2'))
            if st.session_state['t_cnt']:
                fig.add_trace(go.Scatter(x=la_chart, y=y_c, mode='lines+markers+text', name='계약건', text=[f"<b>{v:,.0f}건</b>" for v in y_c], textposition='bottom center', cliponaxis=False, line=dict(color='#10b981', width=3), marker=dict(size=ms), yaxis='y2'))
            if st.session_state['t_rate']:
                fig.add_trace(go.Scatter(x=la_chart, y=y_r, mode='lines+markers+text', name='계약률', text=[f"<b>{v:.1f}%</b>" for v in y_r], textposition='top right', cliponaxis=False, line=dict(color='#ca8a04', width=3), marker=dict(size=ms), yaxis='y3'))
            if st.session_state['t_unit']:
                fig.add_trace(go.Scatter(x=la_chart, y=y_u, mode='lines+markers+text', name='객단가', text=[f"<b>{int(v):,}만</b>" for v in y_u], textposition='bottom left', cliponaxis=False, line=dict(color='#ec4899', width=3), marker=dict(size=ms), yaxis='y4'))
            if st.session_state['t_can']:
                active_y_vals.extend(y_can)
                fig.add_trace(go.Scatter(x=la_chart, y=y_can, mode='lines+markers+text', name='취소액', text=[f"<b>{v:.2f}억</b>" for v in y_can], textposition='top left', cliponaxis=False, line=dict(color='#e11d48', width=3, dash='dot'), marker=dict(size=ms)))

            y_top = (max(active_y_vals) * 1.28) if (active_y_vals and max(active_y_vals) > 0) else 0.5
            y_bot = (min(active_y_vals) - 0.15) if (active_y_vals and min(active_y_vals) < 0) else -0.08
            fig.update_layout(
                height=520, margin=dict(l=35, r=35, t=65, b=45), plot_bgcolor='white',
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                yaxis=dict(range=[y_bot, y_top], tickformat=".1f", ticksuffix="억", gridcolor='#f1f5f9', zeroline=True),
                yaxis2=dict(overlaying='y', side='right', showgrid=False),
                yaxis3=dict(overlaying='y', visible=False),
                yaxis4=dict(overlaying='y', visible=False)
            )
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.markdown(f"#### 📌 {current_month}월 {CURRENT_TABLE_WEEK} {date_headers.get(CURRENT_TABLE_WEEK, '')} 전체 VDT 현황 표 (기준일: {eff_selected_date})")
        uds = [d for d in final_df[('기본정보', '대리점', '대리점')].unique() if d not in ["🌟 총계", "충청상권", "호남상권"]]
        dcs = {d: ['#f8fafc', '#ffffff'][i%2] for i, d in enumerate(uds)}
        cws_s = [50, 70, 55, 55, 55, 55, 55, 55, 45, 45, 45, 45, 45, 45]
        cls_s = [sum(cws_s[:i]) for i in range(len(cws_s))]

        hl_sum = ["<div class='vdt-table-container'><table class='vdt-table'><thead><tr>"]
        hl_sum.append(f"<th rowspan='3' style='position:sticky;top:0;left:0;z-index:20;background:#0f172a;min-width:{cws_s[0]}px;max-width:{cws_s[0]}px;'>대리점</th>")
        hl_sum.append(f"<th rowspan='3' style='position:sticky;top:0;left:{cls_s[1]}px;z-index:20;background:#0f172a;min-width:{cws_s[1]}px;max-width:{cws_s[1]}px;'>HC명</th>")
        hl_sum.append(f"<th colspan='3' style='position:sticky;top:0;left:{cls_s[2]}px;z-index:15;background:#064e3b;color:#a7f3d0;'>🎯 당월매출</th>")
        hl_sum.append(f"<th colspan='9' style='position:sticky;top:0;left:{cls_s[5]}px;z-index:15;background:#064e3b;color:#a7f3d0;'>🌟 당월 합계</th></tr><tr>")
        hl_sum.append(f"<th colspan='3' style='position:sticky;top:33px;left:{cls_s[2]}px;z-index:15;background:#065f46;color:#a7f3d0;'>인별매출(천)</th>")
        hl_sum.append(f"<th colspan='3' style='position:sticky;top:33px;left:{cls_s[5]}px;z-index:15;background:#065f46;color:#a7f3d0;'>계약액(천)</th>")
        hl_sum.append(f"<th colspan='3' style='position:sticky;top:33px;left:{cls_s[8]}px;z-index:15;background:#065f46;color:#a7f3d0;'>견적건</th>")
        hl_sum.append(f"<th colspan='3' style='position:sticky;top:33px;left:{cls_s[11]}px;z-index:15;background:#065f46;color:#a7f3d0;'>계약건</th></tr><tr>")
        for i, c in enumerate(final_df.columns[2:14]):
            ai = i + 2
            hl_sum.append(f"<th style='position:sticky;top:66px;left:{cls_s[ai]}px;z-index:15;background:#047857;color:#a7f3d0;min-width:{cws_s[ai]}px;max-width:{cws_s[ai]}px;'>{c[2]}</th>")
        hl_sum.append("</tr></thead><tbody>")

        for _, r in final_df.iterrows():
            d, hc = r[('기본정보', '대리점', '대리점')], r[('기본정보', 'HC명', 'HC명')]
            rb_bg = "#e2e8f0" if hc in ["합계","상권합계"] else ("#cbd5e1" if "🌟" in str(hc) else dcs.get(d, '#ffffff'))
            hl_sum.append(f"<tr style='background-color:{rb_bg};'><td style='position:sticky;left:0;z-index:6;text-align:center;min-width:{cws_s[0]}px;max-width:{cws_s[0]}px;'>{d}</td>")
            hl_sum.append(f"<td style='position:sticky;left:{cls_s[1]}px;z-index:6;text-align:center;min-width:{cws_s[1]}px;max-width:{cws_s[1]}px;'>{hc}</td>")
            for i, v in enumerate(r[2:14]):
                ai, c = i + 2, final_df.columns[i + 2]
                if c[2] == '달성율(%)':
                    pct = min(max(v, 0), 100)
                    act_v, tgt_v = r.iloc[ai - 1], r.iloc[ai - 2]
                    bar_col = "rgba(5, 150, 105, 0.75)" if v >= 100 else ("rgba(220, 38, 38, 0.7)" if v < 50 else "rgba(37, 99, 235, 0.65)")
                    txt_d = f"<span style='font-size:11px;font-weight:900;'>{act_v:,.0f}/{tgt_v:,.0f}</span> <b>{v:.0f}%</b>" if v > 0 else "<b>0%</b>"
                    bg_s = f"background:linear-gradient(90deg,{bar_col} {pct}%,transparent {pct}%);"
                else:
                    txt_d, bg_s = f"{v:,.0f}", ""
                hl_sum.append(f"<td style='{bg_s}position:sticky;left:{cls_s[ai]}px;z-index:5;min-width:{cws_s[ai]}px;max-width:{cws_s[ai]}px;'>{txt_d}</td>")
            hl_sum.append("</tr>")
        hl_sum.append("</tbody></table></div>")
        st.markdown("".join(hl_sum), unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("#### 🏆 **대리점별 당월 매출 달성률 랭킹**")
        dealer_rank_data = [
            {'Dealer': r[('기본정보', '대리점', '대리점')], 'Target': r[('🎯 당월매출', '인별매출(천)', '목표')], 'Actual': r[('🎯 당월매출', '인별매출(천)', 'ACT')], 'Rate': r[('🎯 당월매출', '인별매출(천)', '달성율(%)')]}
            for _, r in final_df.iterrows()
            if r[('기본정보', 'HC명', 'HC명')] == "합계" and r[('기본정보', '대리점', '대리점')] not in ["🌟 총계", "충청상권", "호남상권"]
        ]
        if dealer_rank_data:
            df_rank = pd.DataFrame(dealer_rank_data).sort_values(by='Rate', ascending=True)
            fig_rank = go.Figure(go.Bar(
                x=df_rank['Rate'], y=df_rank['Dealer'], orientation='h',
                marker_color=['#10b981' if rate >= 100 else '#3b82f6' for rate in df_rank['Rate']],
                text=[f"<b>{r:.0f}%</b> ({a/100000:.1f}억/{t/100000:.1f}억)" for r, a, t in zip(df_rank['Rate'], df_rank['Actual'], df_rank['Target'])],
                textposition='outside', cliponaxis=False, textfont=dict(size=13, color='#0f172a')
            ))
            fig_rank.update_layout(height=300 + len(df_rank)*28, margin=dict(l=20, r=130, t=30, b=20), plot_bgcolor='white', xaxis=dict(range=[0, max(df_rank['Rate'].max()*1.35, 110)]))
            st.plotly_chart(fig_rank, use_container_width=True)
            # --- [2/2 합본] 상품 종합관리 본체 (1/2 코드 맨 아랫줄 바로 아래에 맨 왼쪽부터 붙여넣으세요) ---
if st.session_state.get('active_main_screen') == "PROD":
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
        seen, uniq_headers = {}, []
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

        for st_cat, is_d in [('붙박이장', False), ('드레스룸', True)]:
            mask = (df['cat1'] == st_cat)
            if mask.any():
                sub_idx = df.index[mask]
                sub_tmp = pd.DataFrame({
                    'site': df.loc[sub_idx, '계약현장번호'].astype(str).str.strip(),
                    'igrp': igrp.loc[sub_idx], 'mgrp': mgrp.loc[sub_idx],
                    'mname': mname.loc[sub_idx], 'umodel': umodel.loc[sub_idx],
                    'set_mgrp': set_mgrp.loc[sub_idx], 'set_mname': set_mname.loc[sub_idx]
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
                            cands = [x.replace(' 판넬', '').strip() for x in raw_c if x and ('ACC' not in x) and (x not in ['베이직', '시그니처', 'EURO', 'MILAN', 'BACH'])]
                            d_nm = cands[0] if cands else '단품/부자재'
                    site_map[site_no] = f"{d_nm} ({bg_disp})"

                df.loc[sub_idx, 'cat2'] = sub_tmp['site'].map(site_map)
                df.loc[sub_idx, 'cat3'] = iname.loc[sub_idx].replace('', '세부구성')

        m_mask = (df['cat1'] == '매트리스')
        if m_mask.any():
            df.loc[m_mask, 'cat2'] = iname.loc[m_mask].apply(lambda s: 'SS' if 'SS' in s else 'Q↑')
            df.loc[m_mask, 'cat3'] = mgrp.loc[m_mask].apply(lambda mg: '포시즌 5' if '포시즌 5' in mg or '포시즌5' in mg else ('포시즌 6' if '포시즌 6' in mg or '포시즌6' in mg else ('포시즌 7' if '포시즌 7' in mg or '포시즌7' in mg else (mg if mg else '기타 매트리스'))))
            sz_m = iname.loc[m_mask].str.replace('침실매트리스', '').str.strip()
            df.loc[m_mask, 'cat4'] = mgrp.loc[m_mask].replace('', '매트리스') + " [" + sz_m.replace('', '기타') + "]"

        for b_cat in ['침실침대', '서재침대']:
            b_mask = (df['cat1'] == b_cat)
            if b_mask.any():
                df.loc[b_mask, 'cat2'] = iname.loc[b_mask].apply(lambda s: 'SS' if 'SS' in s else 'Q↑')
                df.loc[b_mask, 'cat3'] = mgrp.loc[b_mask].replace('', '기타 침대')
                sz_b = iname.loc[b_mask].str.replace('침실침대', '').str.replace('서재침대', '').str.strip()
                df.loc[b_mask, 'cat4'] = mname.loc[b_mask].replace('', '침대') + " [" + sz_b.replace('', '일반') + "]"

        for sf_cat in ['일반소파', '리클라이너']:
            s_mask = (df['cat1'] == sf_cat)
            if s_mask.any():
                df.loc[s_mask, 'cat2'] = mgrp.loc[s_mask].replace('', '기타 소파')
                seater = iname.loc[s_mask].str.replace('거실소파', '').str.replace('거실리클라이너', '').str.strip()
                df.loc[s_mask, 'cat3'] = mname.loc[s_mask].replace('', '기본모델') + " (" + seater.replace('', '단품') + ")"

        for etc_cat in ['주방(식탁·의자)', '자녀방', '서재', '기타']:
            e_mask = (df['cat1'] == etc_cat)
            if e_mask.any():
                df.loc[e_mask, 'cat2'] = igrp.loc[e_mask].replace('', '기타품목') + " · " + mgrp.loc[e_mask].replace('', '일반')
                df.loc[e_mask, 'cat3'] = mname.loc[e_mask].replace('', '세부모델')

        return df[['계약현장번호', 'dt', 'dealer', 'hc', 'set_qty', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4']]

    @st.cache_data(ttl=600, show_spinner=False)
    def fetch_and_prepare_product_data():
        if not client:
            return pd.DataFrame(), pd.DataFrame()
        sh = safe_api_call(client.open_by_url, SHEET_URL)
        ws_objs = safe_api_call(sh.worksheets)
        ws_map = {ws.title.strip(): ws for ws in ws_objs}
        c_ws = ws_map.get("상품계약일보") or next((w for t, w in ws_map.items() if "상품계약" in t), None)
        s_ws = ws_map.get("상품매출일보") or next((w for t, w in ws_map.items() if "상품매출" in t), None)
        return _parse_sap_product_rows(safe_api_call(c_ws.get_all_values) if c_ws else [], False), _parse_sap_product_rows(safe_api_call(s_ws.get_all_values) if s_ws else [], True)

    with st.spinner("📦 상품계약일보 · 상품매출일보 데이터를 불러오는 중입니다..."):
        df_prod_cont, df_prod_sales = fetch_and_prepare_product_data()

    if df_prod_cont.empty and df_prod_sales.empty:
        st.info("ℹ️ `상품계약일보` 또는 `상품매출일보` 탭 데이터를 확인해 주세요.")
    else:
        _, p_raw_values, _ = fetch_sheets()
        p_dates = set()
        for r in p_raw_values:
            rh = re.sub(r'\s+', '', "".join([str(c) for c in r[:5]]))
            m_dt = re.search(r'(?:(20\d{2})[년/.-]\s*)?([01]?\d)[월/.-]\s*([0-3]?\d)일?', rh)
            if m_dt and ("일반" in rh or "입주" in rh or "점별" in rh):
                ys, ms, ds = m_dt.groups()
                try: p_dates.add(datetime(int(ys) if ys else datetime.now().year, int(ms), int(ds)).date())
                except: pass
        for d_s in [df_prod_cont['dt'], df_prod_sales['dt']]:
            if not d_s.empty:
                for dv in d_s.dropna().unique():
                    if dv <= datetime.now().date(): p_dates.add(dv)
        p_sorted_dates = sorted(list(p_dates)) if p_dates else [datetime.now().date()]
        p_min_d, p_max_d = p_sorted_dates[0], p_sorted_dates[-1]

        if 'p_date_str' not in st.session_state:
            st.session_state['p_date_str'] = p_max_d.strftime("%Y-%m-%d")
        p_cur_dt = datetime.strptime(st.session_state['p_date_str'], "%Y-%m-%d").date()
        if p_cur_dt < p_min_d: p_cur_dt = p_min_d
        if p_cur_dt > p_max_d: p_cur_dt = p_max_d

        st.markdown("<div style='font-size:13px; font-weight:900; color:#1e3a8a; margin-bottom:4px;'>📅 상품 기준일자 선택</div>", unsafe_allow_html=True)
        p_rec_dates = p_sorted_dates[-10:] if len(p_sorted_dates) > 10 else p_sorted_dates
        p_d_cols = st.columns(len(p_rec_dates))
        for i_d, d_v in enumerate(p_rec_dates):
            ds_v = d_v.strftime("%Y-%m-%d")
            with p_d_cols[i_d]:
                st.button(f"{'✅ ' if d_v == p_cur_dt else ''}{d_v.month}/{d_v.day}", key=f"p_dt_btn_{ds_v}", type="primary" if d_v == p_cur_dt else "secondary", on_click=lambda s=ds_v: st.session_state.update({'p_date_str': s}), use_container_width=True)

        ref_dt = p_cur_dt
        ref_curr_mtd = f"[{ref_dt.month}/{ref_dt.day}일]당월누적"
        ref_mtd_opts = [ref_curr_mtd, "전월동일누적분", "전전월동일누적분", "전년동일누적분"]
        ref_custom_opt = "📅 날짜 직접 선택 (해당월 누적)"
        def_c_prev = get_prev_month_date(ref_dt, 1)

        p_mon = ref_dt - timedelta(days=ref_dt.weekday())
        p_wk_ranges, p_wk_labels = [], []
        for wi in range(7, -1, -1):
            ws_d = p_mon - timedelta(weeks=wi)
            we_d = ws_d + timedelta(days=6)
            p_wk_ranges.append((ws_d, we_d))
            p_wk_labels.append(f"▪️ {ws_d.isocalendar()[1]}주 ({ws_d.strftime('%m.%d')}~{we_d.strftime('%m.%d')})")

        for pk, pv_i in {
            'p_view_target': '충청호남팀 전체', 'p_hc_dealer_filter': '전체 대리점',
            'p_hc_selector': '✨ 인원별 상세 실적 (선택하세요)',
            'p_curr': ref_curr_mtd, 'p_prev': '전월동일누적분',
            'p_custom_prev_dt': def_c_prev, 'p_drill_c1': '🏠 전체 11대 품목',
            'p_drill_c2': '전체', 'p_drill_c3': '전체'
        }.items():
            if pk not in st.session_state: st.session_state[pk] = pv_i

        all_dts = pd.concat([
            df_prod_cont['dt'] if not df_prod_cont.empty else pd.Series(dtype='object'),
            df_prod_sales['dt'] if not df_prod_sales.empty else pd.Series(dtype='object')
        ]).dropna()
        p_m_lbls = sorted(
            [f"📊 [월마감] {y%100}년 {m}월" for y, m in set((d.year, d.month) for d in all_dts if d <= datetime.now().date())],
            key=lambda s: tuple(map(int, re.findall(r'\d+', s)[:2])),
            reverse=True
        )
        p_curr_opts = ref_mtd_opts + p_m_lbls + list(reversed(p_wk_labels))
        if st.session_state['p_curr'] not in p_curr_opts: st.session_state['p_curr'] = p_curr_opts[0]
        p_prev_opts = (["전월동일누적분", "전전월동일누적분", "전년동일누적분", ref_custom_opt] + p_m_lbls) if st.session_state['p_curr'] in ref_mtd_opts else (p_m_lbls + list(reversed(p_wk_labels)))
        if st.session_state['p_prev'] not in p_prev_opts: st.session_state['p_prev'] = p_prev_opts[0]

        def _psv(t): st.session_state['p_view_target'] = t; st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'
        def _poh():
            if st.session_state['p_hc_selector'] != '✨ 인원별 상세 실적 (선택하세요)': st.session_state['p_view_target'] = st.session_state['p_hc_selector']
        def _pbt(t): return "primary" if st.session_state.get('p_view_target') == t else "secondary"

        pvt = st.session_state['p_view_target']
        pt_o, pt_h = st.tabs(["🏢 상품 조직별 비교 (전체·충청/호남·대리점)", "👤 상품 인원별 비교 (영업사원)"])
        with pt_o:
            po = st.columns([12, 2, 12, 9, 9, 9, 9, 2, 12, 9, 9, 9])
            for idx, (lbl, tgt) in enumerate([("I 전체통합","충청호남팀 전체"), ("|",""), ("I 충청통합","충청팀 통합"), ("둔산","둔산 대리점"), ("세종","세종 대리점"), ("목포","목포 대리점"), ("충주","충주 대리점"), ("|",""), ("I 호남통합","호남팀 통합"), ("광양","광양 대리점"), ("익산","익산 대리점"), ("여수","여수 대리점")]):
                with po[idx]:
                    if lbl == "|": st.markdown("<div style='text-align:center;padding-top:5px;color:#cbd5e1;'>|</div>", unsafe_allow_html=True)
                    else: st.button(f"✅ {lbl.replace('I ','')}" if pvt == tgt else lbl, key=f"ps_o_{idx}", type=_pbt(tgt), on_click=_psv, args=(tgt,), use_container_width=True)
        with pt_h:
            ph_df = pd.concat([
                df_prod_cont[['dealer','hc']] if not df_prod_cont.empty else pd.DataFrame(columns=['dealer','hc']),
                df_prod_sales[['dealer','hc']] if not df_prod_sales.empty else pd.DataFrame(columns=['dealer','hc'])
            ]).drop_duplicates()
            ph_df = ph_df[(ph_df['hc']!='') & (~ph_df['hc'].isin(EXCLUDED_HCS))].sort_values(['dealer','hc'])
            hc_c1, hc_c2 = st.columns([3.5, 8.5])
            with hc_c1: p_df_sel = st.selectbox("대리점", ["전체 대리점","둔산","세종","목포","충주","광양","익산","여수"], key="p_hc_dealer_filter", label_visibility="collapsed")
            with hc_c2:
                h_opts = ["✨ 인원별 상세 실적 (선택하세요)"] + [f"👤 {r['dealer']} - {r['hc']}" for _, r in ph_df.iterrows() if p_df_sel=="전체 대리점" or r['dealer']==p_df_sel]
                if st.session_state['p_hc_selector'] not in h_opts: st.session_state['p_hc_selector'] = h_opts[0]
                st.selectbox("인원", h_opts, key="p_hc_selector", on_change=_poh, label_visibility="collapsed")

        is_cp = (st.session_state['p_prev'] == ref_custom_opt)
        cols_q = st.columns([2.2, 3.1, 1.8, 4.9]) if is_cp else st.columns([2.2, 4.9, 4.9])
        with cols_q[0]: st.markdown("<div style='padding-top:8px;font-weight:900;'>📅 기간 비교 ➡️</div>", unsafe_allow_html=True)
        with cols_q[1]: p_sp = st.selectbox("비교", p_prev_opts, index=p_prev_opts.index(st.session_state['p_prev']), key="p_prev", label_visibility="collapsed")
        if is_cp:
            with cols_q[2]: p_cdt = st.date_input("비교일", value=st.session_state['p_custom_prev_dt'], min_value=p_min_d, max_value=p_max_d, key="p_custom_prev_dt", label_visibility="collapsed")
            with cols_q[3]: p_sc = st.selectbox("조회", p_curr_opts, index=p_curr_opts.index(st.session_state['p_curr']), key="p_curr", label_visibility="collapsed")
        else:
            p_cdt = st.session_state['p_custom_prev_dt']
            with cols_q[2]: p_sc = st.selectbox("조회", p_curr_opts, index=p_curr_opts.index(st.session_state['p_curr']), key="p_curr", label_visibility="collapsed")

        def _rng(lbl):
            if lbl == ref_curr_mtd: return ref_dt.replace(day=1), ref_dt, False
            if lbl == "전월동일누적분": d = get_prev_month_date(ref_dt, 1); return d.replace(day=1), d, False
            if lbl == "전전월동일누적분": d = get_prev_month_date(ref_dt, 2); return d.replace(day=1), d, False
            if lbl == "전년동일누적분":
                try: d = datetime(ref_dt.year-1, ref_dt.month, ref_dt.day).date()
                except: d = datetime(ref_dt.year-1, ref_dt.month, ref_dt.day-1).date()
                return d.replace(day=1), d, False
            if lbl == ref_custom_opt: return p_cdt.replace(day=1), p_cdt, False
            if lbl in p_wk_labels: i = p_wk_labels.index(lbl); return p_wk_ranges[i][0], p_wk_ranges[i][1], True
            nums = re.findall(r'\d+', str(lbl))
            if len(nums) >= 2: yy, mm = 2000+int(nums[0]), int(nums[1]); return datetime(yy, mm, 1).date(), datetime(yy, mm, calendar.monthrange(yy, mm)[1]).date(), False
            return ref_dt.replace(day=1), ref_dt, False

        ps_d, pe_d, p_is_wk = _rng(p_sp)
        cs_d, ce_d, c_is_wk = _rng(p_sc)
        p_disp = f"[{p_cdt.month}/{p_cdt.day}일]지정누적" if p_sp == ref_custom_opt else str(p_sp)
        pvt = st.session_state['p_view_target']

        def _flt(src, sd, ed):
            if src is None or src.empty: return pd.DataFrame(columns=['계약현장번호','dt','dealer','hc','set_qty','val_k','cat1','cat2','cat3','cat4'])
            sub = src[(src['dt']>=sd) & (src['dt']<=ed)]
            if pvt == "충청호남팀 전체": return sub
            if pvt == "충청팀 통합": return sub[sub['dealer'].isin(REGION_MAP["충청상권"])]
            if pvt == "호남팀 통합": return sub[sub['dealer'].isin(REGION_MAP["호남상권"])]
            if "대리점" in pvt: return sub[sub['dealer']==pvt.replace(" 대리점","").strip()]
            return sub[sub['hc']==pvt.replace("👤 ","").split(" - ")[-1].strip()]

        fc_p, fc_c = _flt(df_prod_cont, ps_d, pe_d), _flt(df_prod_cont, cs_d, ce_d)
        fs_p, fs_c = (_flt(df_prod_sales, ps_d, pe_d) if not p_is_wk else pd.DataFrame()), (_flt(df_prod_sales, cs_d, ce_d) if not c_is_wk else pd.DataFrame())

        st.radio("대분류", ['🏠 전체 11대 품목'] + PROD_CAT1_ORDER, horizontal=True, key="p_drill_c1", on_change=lambda: st.session_state.update({'p_drill_c2':'전체','p_drill_c3':'전체'}), label_visibility="collapsed")
        dc1, dc2, dc3 = st.session_state['p_drill_c1'], st.session_state['p_drill_c2'], st.session_state['p_drill_c3']
        if dc1 != '🏠 전체 11대 품목':
            u1 = pd.concat([fc_c[fc_c['cat1']==dc1], fs_c[fs_c['cat1']==dc1] if not fs_c.empty else pd.DataFrame(), fc_p[fc_p['cat1']==dc1], fs_p[fs_p['cat1']==dc1] if not fs_p.empty else pd.DataFrame()], ignore_index=True)
            c2_l = ['Q↑','SS'] if dc1 in ['매트리스','침실침대','서재침대'] else [k for k in u1.groupby('cat2')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()]
            n1, n2, n3 = st.columns([5.2, 3.2, 1.6])
            with n1:
                c2_o = ['전체'] + c2_l
                if dc2 not in c2_o: st.session_state['p_drill_c2'] = '전체'
                dc2 = st.selectbox("2단계", c2_o, key="p_drill_c2", on_change=lambda: st.session_state.update({'p_drill_c3':'전체'}), label_visibility="collapsed")
            with n2:
                if dc2 != '전체' and dc1 in ['매트리스','침실침대','서재침대']:
                    u2 = u1[u1['cat2']==dc2] if not u1.empty else pd.DataFrame()
                    c3_o = ['전체'] + ([k for k in u2.groupby('cat3')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()] if not u2.empty else [])
                    if dc3 not in c3_o: st.session_state['p_drill_c3'] = '전체'
                    dc3 = st.selectbox("3단계", c3_o, key="p_drill_c3", label_visibility="collapsed")
                else: dc3 = '전체'
            with n3:
                b1, b2 = st.columns(2)
                with b1: st.button("↩️ 상위", on_click=lambda: st.session_state.update({'p_drill_c3':'전체'} if st.session_state['p_drill_c3']!='전체' else ({'p_drill_c2':'전체'} if st.session_state['p_drill_c2']!='전체' else {'p_drill_c1':'🏠 전체 11대 품목'})), use_container_width=True)
                with b2: st.button("🏠 전체", on_click=lambda: st.session_state.update({'p_drill_c1':'🏠 전체 11대 품목','p_drill_c2':'전체','p_drill_c3':'전체'}), use_container_width=True, type="primary")

        def _slc(df_x):
            if df_x is None or df_x.empty: return pd.DataFrame(columns=['grp_key','계약현장번호','set_qty','val_k']), 0.0
            if dc1 == '🏠 전체 11대 품목': out = df_x.copy(); out['grp_key'] = out['cat1']; return out, df_x['val_k'].sum()
            d1 = df_x[df_x['cat1']==dc1].copy(); den = d1['val_k'].sum()
            if dc2 == '전체': d1['grp_key'] = d1['cat2']; return d1, den
            d2 = d1[d1['cat2']==dc2].copy()
            if dc1 in ['매트리스','침실침대','서재침대'] and dc3 != '전체': d3 = d2[d2['cat3']==dc3].copy(); d3['grp_key'] = d3['cat4']; return d3, den
            d2['grp_key'] = d2['cat3']; return d2, den

        scp, dcp = _slc(fc_p); scc, dcc = _slc(fc_c); ssp, dsp = _slc(fs_p); ssc, dsc = _slc(fs_c)
        def _ag(df_g): return df_g.groupby('grp_key').agg(q=('set_qty','sum'), st=('계약현장번호','nunique'), v=('val_k','sum')) if not df_g.empty else pd.DataFrame(columns=['q','st','v'])
        acp, acc, asp, asc = _ag(scp), _ag(scc), _ag(ssp), _ag(ssc)
        keys_show = PROD_CAT1_ORDER if dc1 == '🏠 전체 11대 품목' else sorted(list(set(acc.index)|set(asc.index)|set(acp.index)|set(asp.index)), key=lambda k: (acc.loc[k,'v'] if k in acc.index else 0)+(asc.loc[k,'v'] if k in asc.index else 0), reverse=True)
        sh_lbl = "전체 합계 대비" if dc1 == '🏠 전체 11대 품목' else f"[{dc1}] 전체 대비"

        rows_p = []
        for k in keys_show:
            cpq, cpv = (float(acp.loc[k,'q']), float(acp.loc[k,'v'])) if k in acp.index else (0.0, 0.0)
            ccq, ccst, ccv = (float(acc.loc[k,'q']), int(acc.loc[k,'st']), float(acc.loc[k,'v'])) if k in acc.index else (0.0, 0, 0.0)
            spq, spv = (float(asp.loc[k,'q']), float(asp.loc[k,'v'])) if k in asp.index else (0.0, 0.0)
            scq, scst, scv = (float(asc.loc[k,'q']), int(asc.loc[k,'st']), float(asc.loc[k,'v'])) if k in asc.index else (0.0, 0, 0.0)
            cu = (ccv/(ccq*10)) if ccq>0 else ((ccv/(ccst*10)) if ccst>0 else 0.0)
            su = (scv/(scq*10)) if scq>0 else ((scv/(scst*10)) if scst>0 else 0.0)
            rows_p.append({'item':k,'cpq':cpq,'cpv':cpv,'ccq':ccq,'ccv':ccv,'cu':cu,'csh':(ccv/dcc*100 if dcc>0 else 0),'spq':spq,'spv':spv,'scq':scq,'scv':scv,'su':su,'ssh':(scv/dsc*100 if dsc>0 else 0)})
        dp_tbl = pd.DataFrame(rows_p)

        # 현재 뷰 합계 배너
        b_ccq, b_ccv, b_scq, b_scv = dp_tbl['ccq'].sum(), dp_tbl['ccv'].sum(), dp_tbl['scq'].sum(), dp_tbl['scv'].sum()
        b_loc = "🏠 전체 11대 품목 총괄" if dc1 == '🏠 전체 11대 품목' else f"🏠 전체 > {dc1}" + (f" > {dc2}" if dc2!='전체' else "") + (f" > {dc3}" if dc3!='전체' else "")
        b_sales_s = "주간 조회 (계약 전용)" if c_is_wk else f"{b_scq:,.0f}세트 · {b_scv:,.0f}천원 ({b_scv/100000:.2f}억)"
        st.markdown(
            f"<div style='background:#0f172a;color:white;padding:10px 15px;border-radius:8px;margin:8px 0 12px 0;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;'>"
            f"<div style='font-size:14px;font-weight:900;'>📍 {b_loc} | 대상: <span style='color:#93c5fd;'>{pvt}</span></div>"
            f"<div style='font-size:13px;font-weight:800;'>📝 계약({p_sc}): <span style='color:#60a5fa;'>{b_ccq:,.0f}세트 · {b_ccv:,.0f}천원 ({b_ccv/100000:.2f}억)</span> | 💰 매출: <span style='color:#34d399;'>{b_sales_s}</span></div></div>",
            unsafe_allow_html=True
        )

        if not dp_tbl.empty and (dp_tbl['ccv'].sum() != 0 or dp_tbl['cpv'].sum() != 0 or dp_tbl['scv'].sum() != 0):
            plot_p = dp_tbl.head(11).iloc[::-1]
            g1, g2 = st.columns([5, 5]) if not c_is_wk else (st.columns([1])[0], None)

            with (g1 if g2 is not None else st.container()):
                f1 = go.Figure()
                mx1 = max(plot_p['cpv'].max(), plot_p['ccv'].max(), 1.0)
                # 겹침 방지를 위해 비교 막대는 연한 색, 조회 막대는 진한 파랑 + 간결한 라벨 표시
                f1.add_trace(go.Bar(
                    name=f"비교 ({p_disp})", y=[f"<b>{x}</b>" for x in plot_p['item']], x=plot_p['cpv'],
                    orientation='h', marker_color='#cbd5e1',
                    text=[f"{v:,.0f}천" if v else "" for v in plot_p['cpv']],
                    textposition='outside', cliponaxis=False, textfont=dict(size=11, color='#64748b')
                ))
                f1.add_trace(go.Bar(
                    name=f"조회 ({p_sc})", y=[f"<b>{x}</b>" for x in plot_p['item']], x=plot_p['ccv'],
                    orientation='h', marker_color='#2563eb',
                    text=[f"<b>{v:,.0f}천</b> ({s:.1f}%·{q:,.0f}세)" if v else "0" for v, s, q in zip(plot_p['ccv'], plot_p['csh'], plot_p['ccq'])],
                    textposition='outside', cliponaxis=False, textfont=dict(size=11.5, color='#1e3a8a')
                ))
                f1.update_layout(
                    title=dict(text=f"<b>📝 계약액 비교 (AC·{sh_lbl})</b>", font=dict(size=13.5)),
                    barmode='group', bargap=0.25, bargroupgap=0.08,
                    height=max(360, 100 + len(plot_p)*44),
                    margin=dict(l=10, r=165, t=48, b=25),
                    plot_bgcolor='white',
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=11)),
                    xaxis=dict(range=[0, mx1 * 1.48], gridcolor='#f1f5f9'),
                    yaxis=dict(tickfont=dict(size=12))
                )
                st.plotly_chart(f1, use_container_width=True)

            if g2 is not None:
                with g2:
                    f2 = go.Figure()
                    mx2 = max(plot_p['spv'].max(), plot_p['scv'].max(), 1.0)
                    if not p_is_wk:
                        f2.add_trace(go.Bar(
                            name=f"비교 ({p_disp})", y=[f"<b>{x}</b>" for x in plot_p['item']], x=plot_p['spv'],
                            orientation='h', marker_color='#cbd5e1',
                            text=[f"{v:,.0f}천" if v else "" for v in plot_p['spv']],
                            textposition='outside', cliponaxis=False, textfont=dict(size=11, color='#64748b')
                        ))
                    f2.add_trace(go.Bar(
                        name=f"조회 ({p_sc})", y=[f"<b>{x}</b>" for x in plot_p['item']], x=plot_p['scv'],
                        orientation='h', marker_color='#059669',
                        text=[f"<b>{v:,.0f}천</b> ({s:.1f}%·{q:,.0f}세)" if v else "0" for v, s, q in zip(plot_p['scv'], plot_p['ssh'], plot_p['scq'])],
                        textposition='outside', cliponaxis=False, textfont=dict(size=11.5, color='#065f46')
                    ))
                    f2.update_layout(
                        title=dict(text=f"<b>💰 매출액 비교 (AB·{sh_lbl})</b>", font=dict(size=13.5)),
                        barmode='group', bargap=0.25, bargroupgap=0.08,
                        height=max(360, 100 + len(plot_p)*44),
                        margin=dict(l=10, r=165, t=48, b=25),
                        plot_bgcolor='white',
                        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=11)),
                        xaxis=dict(range=[0, mx2 * 1.48], gridcolor='#f1f5f9'),
                        yaxis=dict(tickfont=dict(size=12))
                    )
                    st.plotly_chart(f2, use_container_width=True)

            def _dfm(a, b):
                d = a - b
                return "<span class='wow-same'>-</span>" if abs(d)<0.05 else (f"<span class='wow-up'>+{d:,.0f} 🔺</span>" if d>0 else f"<span class='wow-down'>{d:,.0f} 🔻</span>")

            th = ["<div class='vdt-table-container' style='max-height:52vh;'><table class='wow-table'><thead><tr><th rowspan='2'>품목 / 세부 모델</th><th colspan='5' style='background:#1e3a8a;'>📝 계약(AC 소비자가)</th><th colspan='5' style='background:#065f46;'>💰 매출(AB 공급가)</th></tr><tr><th class='sub-th'>세트</th><th class='sub-th'>비교(천)</th><th class='sub-th'>조회(천)</th><th class='sub-th'>증감</th><th class='sub-th'>비중/단가</th><th class='sub-th'>세트</th><th class='sub-th'>비교(천)</th><th class='sub-th'>조회(천)</th><th class='sub-th'>증감</th><th class='sub-th'>비중/단가</th></tr></thead><tbody>"]
            for _, r in dp_tbl.iterrows():
                s_cells = "<td colspan='5' style='text-align:center;color:#94a3b8;'>-</td>" if c_is_wk else f"<td style='text-align:center;font-weight:900;color:#047857;'>{r['scq']:,.0f}</td><td class='sub-td'>{r['spv']:,.0f}</td><td style='font-weight:900;color:#065f46;'>{r['scv']:,.0f}</td><td style='text-align:center;'>{_dfm(r['scv'], r['spv'] if not p_is_wk else r['scv'])}</td><td style='text-align:center;'><b>{r['ssh']:.1f}%</b> ({r['su']:,.0f}만)</td>"
                th.append(f"<tr><td style='text-align:left;padding-left:8px;font-weight:900;'>{r['item']}</td><td style='text-align:center;font-weight:900;color:#1d4ed8;'>{r['ccq']:,.0f}</td><td class='sub-td'>{r['cpv']:,.0f}</td><td style='font-weight:900;color:#1e3a8a;'>{r['ccv']:,.0f}</td><td style='text-align:center;'>{_dfm(r['ccv'],r['cpv'])}</td><td style='text-align:center;'><b>{r['csh']:.1f}%</b> ({r['cu']:,.0f}만)</td>{s_cells}</tr>")
            th.append("</tbody></table></div>")
            st.markdown("".join(th), unsafe_allow_html=True)
