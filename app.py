import socket
socket.setdefaulttimeout(60.0)

import streamlit as st
import pandas as pd
import numpy as np
import json
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, timedelta
import plotly.graph_objects as go
import re
import time
import calendar

st.set_page_config(page_title="충청호남팀 VDT / 상품 종합관리", layout="wide")
SHEET_URL = "https://docs.google.com/spreadsheets/d/1yZdc4BL5CHLwBQ2QGp8zD5_ov7LDKsEcnrONdQvDyHI/edit?gid=1748736055#gid=1748736055"

EXCLUDED_HCS = ["장재형", "강지인", "이민호"]
CUSTOM_RANGE_OPT = "✏️ 기간 직접 선택 (시작일~마감일)"


def _format_week_span(ws_d, we_d):
    if ws_d.month == we_d.month:
        return f"{ws_d.strftime('%m.%d')}~{we_d.strftime('%d')}"
    return f"{ws_d.strftime('%m.%d')}~{we_d.strftime('%m.%d')}"


def _load_service_account_dict():
    if "gcp_service_account" in st.secrets:
        sa_raw = dict(st.secrets["gcp_service_account"])
        if "private_key" in sa_raw and isinstance(sa_raw["private_key"], str):
            sa_raw["private_key"] = sa_raw["private_key"].replace("\\n", "\n")
        return sa_raw
    if "gcp" in st.secrets:
        gcp_sec = st.secrets["gcp"]
        if "key" in gcp_sec:
            raw_k = gcp_sec["key"]
            creds_dict = dict(raw_k) if isinstance(raw_k, dict) else json.loads(raw_k)
            if "private_key" in creds_dict and isinstance(creds_dict["private_key"], str):
                creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
            return creds_dict
    raise KeyError("st.secrets에 'gcp_service_account' 또는 'gcp' 설정이 없습니다.")


@st.cache_resource
def init_connection():
    try:
        creds_dict = _load_service_account_dict()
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
    "div[data-testid='stTabs'] div[role='tablist'] { gap: 8px; border-bottom: 2px solid #cbd5e1; padding-bottom: 6px; margin-bottom: 10px; }",
    "div[data-testid='stTabs'] button { font-size: 15px !important; font-weight: 800 !important; color: #334155 !important; background-color: #f1f5f9 !important; border: 1.5px solid #cbd5e1 !important; border-radius: 8px 8px 0 0 !important; padding: 9px 18px !important; cursor: pointer !important; transition: all 0.15s ease !important; }",
    "div[data-testid='stTabs'] button:hover { background-color: #e2e8f0 !important; color: #0f172a !important; border-color: #94a3b8 !important; }",
    "div[data-testid='stTabs'] button[aria-selected='true'] { color: #ffffff !important; background: linear-gradient(90deg, #1e3a8a 0%, #2563eb 100%) !important; font-weight: 900 !important; border: 1.5px solid #1e3a8a !important; border-bottom: 3px solid #fde047 !important; box-shadow: 0 3px 8px rgba(30,58,138,0.25) !important; }",
    "div[data-testid='stSelectbox'] div[data-baseweb='select'] > div { border: 2px solid #1e293b !important; background-color: #ffffff !important; color: #0f172a !important; font-weight: 900 !important; }",
    "div[data-testid='stSelectbox'] div[data-baseweb='select'] * { color: #0f172a !important; font-weight: 900 !important; }",
    ".vdt-table-container { width: 100%; max-height: 65vh; overflow: auto; border: 1.5px solid #94a3b8; border-radius: 8px; margin-top: 8px; }",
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
    ".hero-banner { background: linear-gradient(90deg, #1e3a8a 0%, #2563eb 55%, #1d4ed8 100%); color: white; padding: 14px 18px 12px 18px; border-radius: 12px; margin-bottom: 10px; border: 2px solid #1e40af; box-shadow: 0 4px 12px rgba(30,58,138,0.18); }",
    ".hero-top { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px; }",
    ".hero-title { font-size: 19px !important; font-weight: 900 !important; color: #ffffff !important; margin: 0; }",
    ".hero-sub { font-size: 13.5px; font-weight: 900; color: #fde047; }",
    ".hero-tabs-wrap { display:flex; gap:10px; align-items:center; flex-wrap:wrap; background: rgba(15, 23, 42, 0.35); padding: 6px 8px; border-radius: 8px; }",
    "h1, h3, h4 { font-weight: 900 !important; margin: 0; }",
    "h4 { font-size: 14.5px !important; color: #0f172a !important; }",
    ".wow-table { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 12.5px; margin-bottom: 14px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }",
    ".wow-table thead th { position: static !important; height: auto !important; vertical-align: middle !important; background-color: #1e293b; color: white; padding: 6px 3px !important; text-align: center; border: 1px solid #334155; font-weight: 900; font-size: 12px; line-height: 1.25 !important; word-break: keep-all; }",
    ".wow-table thead th.sub-th { background-color: #334155 !important; color: #e2e8f0 !important; font-size: 11px !important; font-weight: 800 !important; padding: 4px 2px !important; }",
    ".wow-table td { padding: 5px 4px; text-align: right; border: 1px solid #cbd5e1; background-color: white; font-size: 12.5px; font-weight: 900; letter-spacing: -0.3px; word-break: keep-all; vertical-align: middle; line-height: 1.25; }",
    ".wow-table td.sub-td { font-size: 12px; font-weight: 900; background-color: #f1f5f9; color: #0f172a; padding: 5px 4px; }",
    ".wow-table td.curr-td { font-size: 12.5px; font-weight: 900; background-color: #dcfce7; color: #0f172a; padding: 5px 4px; }",
    ".wow-table td.cmp-td { font-size: 12.5px; font-weight: 900; background-color: #fef9c3; color: #0f172a; padding: 5px 4px; }",
    ".wow-up { color: #dc2626; font-weight: 900; }",
    ".wow-down { color: #2563eb; font-weight: 900; }",
    ".wow-same { color: #475569; font-weight: 800; }",
    ".summary-box-curr { background: #0f172a; color: #ffffff; padding: 14px 16px; border-radius: 10px; border-left: 6px solid #facc15; box-shadow: 0 3px 10px rgba(15,23,42,0.14); min-height: 128px; height: 100%; display: flex; flex-direction: column; justify-content: center; box-sizing: border-box; overflow: hidden; }",
    ".summary-box-prev { background: #e0f2fe; color: #0f172a; padding: 14px 16px; border-radius: 10px; border: 1.5px solid #7dd3fc; border-left: 6px solid #1d4ed8; box-shadow: 0 3px 10px rgba(30,58,138,0.08); min-height: 128px; height: 100%; display: flex; flex-direction: column; justify-content: center; box-sizing: border-box; overflow: hidden; }",
    ".sum-main-line { display:flex; align-items:center; flex-wrap:wrap; gap:5px; font-size: 14px; font-weight: 900; line-height: 1.45; word-break: keep-all; }",
    ".sum-sub-line { display:flex; align-items:center; flex-wrap:wrap; gap:5px; font-size: 13px; font-weight: 900; line-height: 1.45; margin-top: 7px; padding-left: 2px; word-break: keep-all; }",
    ".section-card { border-radius: 10px; padding: 10px 14px; margin: 6px 0; box-shadow: 0 2px 6px rgba(0,0,0,0.05); box-sizing: border-box; word-break: keep-all; }",
    ".sub-split-card { background: #f1f5f9; border: 1.5px solid #93c5fd; border-left: 5px solid #2563eb; border-radius: 10px; padding: 11px 14px; min-height: 136px; height: 100%; display: flex; flex-direction: column; justify-content: space-between; box-sizing: border-box; box-shadow: 0 2px 5px rgba(15,23,42,0.05); word-break: keep-all; }",
    ".pkg-kpi-card { background: #ffffff; border: 1.5px solid #cbd5e1; border-left: 5px solid #1d4ed8; border-radius: 10px; padding: 12px 14px; min-height: 152px; height: 100%; display: flex; flex-direction: column; justify-content: space-between; box-sizing: border-box; box-shadow: 0 2px 6px rgba(15,23,42,0.05); word-break: keep-all; }",
    ".coupon-equal-card { background: #fffbeb; border: 1.5px solid #f59e0b; border-left: 5px solid #d97706; border-radius: 10px; padding: 13px 14px; min-height: 235px; height: 100%; display: flex; flex-direction: column; justify-content: space-between; box-sizing: border-box; box-shadow: 0 2px 6px rgba(120,53,15,0.08); word-break: keep-all; }",
    ".rank-card { background: #ffffff; border: 1.5px solid #cbd5e1; border-top: 4px solid #1e3a8a; border-radius: 10px; padding: 12px 14px; height: 100%; box-shadow: 0 2px 6px rgba(15,23,42,0.05); word-break: keep-all; }",
    ".wk-sector-card { background: #eff6ff; border: 1.5px solid #93c5fd; border-left: 5px solid #1d4ed8; border-radius: 10px; padding: 11px 14px; min-height: 126px; height: 100%; display: flex; flex-direction: column; justify-content: flex-start; box-sizing: border-box; box-shadow: 0 2px 5px rgba(30,58,138,0.06); word-break: keep-all; }",
    ".cat1-strip { height: 4px; border-radius: 4px; background: #2563eb; margin-bottom: 4px; }",
    ".cat1-strip-active { height: 4px; border-radius: 4px; background: #dc2626; margin-bottom: 4px; }",
    ".sub-pick-lbl { font-size: 12.5px; font-weight: 900; color: #1e3a8a; padding-top: 9px; white-space: nowrap; }",
    "div.stButton > button { background: #ffffff !important; color: #020617 !important; font-size: 12.5px !important; font-weight: 800 !important; border-radius: 7px !important; padding: 5px 8px !important; border: 1px solid #94a3b8 !important; height: auto !important; min-height: 36px; border-bottom: 2px solid #64748b !important; transition: all 0.1s ease !important; white-space: nowrap !important; }",
    "div.stButton > button[kind='primary'], div.stButton > button[data-testid='stBaseButton-primary'] { background: #fee2e2 !important; color: #991b1b !important; font-weight: 900 !important; border: 1.5px solid #ef4444 !important; border-bottom: 2.5px solid #b91c1c !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(1) button { background-color: #faf5ff !important; border-color: #d8b4fe !important; color: #7e22ce !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(3) button { background-color: #f0f9ff !important; border-color: #7dd3fc !important; color: #0369a1 !important; }",
    "#org-buttons + div[data-testid='stHorizontalBlock'] > div:nth-child(9) button { background-color: #f0fdf4 !important; border-color: #86efac !important; color: #15803d !important; }",
    ".chart-btn-group { font-size: 11.5px; font-weight: 900; color: #1e293b; background: #e2e8f0; border-radius: 5px; padding: 3px 0; text-align: center; margin-bottom: 4px; border: 1px solid #94a3b8;}",
    ".chart-btn-group-filter { font-size: 11.5px; font-weight: 900; color: #1e3a8a; background: #dbeafe; border-radius: 5px; padding: 3px 0; text-align: center; margin-bottom: 4px; border: 1px solid #93c5fd;}",
    ".vdt-compact-metric-btn div.stButton > button { font-size: 11px !important; padding: 4px 4px !important; min-height: 34px !important; letter-spacing: -0.4px !important; }",
    ".vdt-reset-btn div.stButton > button { font-size: 10.5px !important; min-height: 24px !important; height: 24px !important; width: 62px !important; min-width: 62px !important; padding: 0px 5px !important; background: #fff1f2 !important; color: #be123c !important; border: 1px solid #fda4af !important; border-bottom: 1px solid #fb7185 !important; }",
    "div[role='radiogroup'] label { font-size: 13.5px !important; font-weight: 800 !important; padding: 4px 8px !important; }",
    ".prod-clean-btn div.stButton > button { background: #ffffff !important; color: #0f172a !important; border: 1px solid #94a3b8 !important; border-bottom: 2px solid #64748b !important; }",
    ".prod-clean-btn div.stButton > button[kind='primary'], .prod-clean-btn div.stButton > button[data-testid='stBaseButton-primary'] { background: #fee2e2 !important; color: #991b1b !important; font-weight: 900 !important; border: 1.5px solid #ef4444 !important; border-bottom: 2.5px solid #b91c1c !important; }",
    ".prod-mode-bar div.stButton > button { min-height: 32px !important; padding: 3px 8px !important; font-size: 12px !important; border-radius: 6px !important; }",
    ".prod-mode-bar div.stButton > button[kind='primary'], .prod-mode-bar div.stButton > button[data-testid='stBaseButton-primary'] { background: #dc2626 !important; color: #ffffff !important; border: 1px solid #b91c1c !important; border-bottom: 2px solid #991c1c !important; }",
    ".vdt-card-btn div.stButton > button { white-space: normal !important; text-align: left !important; min-height: 78px !important; padding: 7px 9px !important; line-height: 1.32 !important; border-radius: 8px !important; border: 1.5px solid #94a3b8 !important; }",
    "</style>"
]
st.markdown("".join(css_styles), unsafe_allow_html=True)

today_actual = datetime.now().date()
p_mon_today = today_actual - timedelta(days=today_actual.weekday())
last_closed_end_def = p_mon_today - timedelta(days=1)
last_closed_start_def = last_closed_end_def - timedelta(days=6)
prev_closed_end_def = last_closed_start_def - timedelta(days=1)
prev_closed_start_def = prev_closed_end_def - timedelta(days=6)

auto_curr_wk_def = f"▪️ {last_closed_start_def.isocalendar()[1]}주 ({_format_week_span(last_closed_start_def, last_closed_end_def)})"
auto_prev_wk_def = f"▪️ {prev_closed_start_def.isocalendar()[1]}주 ({_format_week_span(prev_closed_start_def, prev_closed_end_def)})"

default_states = {
    'active_main_screen': "VDT",
    'p_main_mode_val': "CONTRACT",
    'view_target': "충청호남팀 전체",
    'hc_selector': "✨ 인원별 상세 실적 (선택하세요)",
    'hc_dealer_filter': "전체 대리점",
    'view_mode': "주간 추이 (최근 8주)",
    't_amt': True, 't_sales': False, 't_next': False,
    't_avg': False, 't_wd': False, 't_we': False, 't_walk': False, 't_move': False,
    't_est': False, 't_cnt': False, 't_rate': False, 't_unit': False,
    't_onl': False, 't_can': False, 'show_comparison': False,
    'wow_prev': auto_prev_wk_def,
    'wow_curr': auto_curr_wk_def,
    'vdt_curr_start_dt': last_closed_start_def,
    'vdt_curr_end_dt': last_closed_end_def,
    'vdt_prev_start_dt': prev_closed_start_def,
    'vdt_prev_end_dt': prev_closed_end_def,
    'custom_prev_date': None,
    'vdt_ref_date': today_actual
}
for key, value in default_states.items():
    if key not in st.session_state:
        st.session_state[key] = value

metric_toggle_keys = ['t_amt', 't_sales', 't_next', 't_avg', 't_walk', 't_move', 't_est', 't_cnt', 't_rate', 't_unit', 't_onl', 't_can']


def _switch_screen(scr):
    st.session_state['active_main_screen'] = scr


def _set_prod_mode(m_key):
    st.session_state['active_main_screen'] = "PROD"
    st.session_state['p_main_mode_val'] = m_key


cur_screen = st.session_state.get('active_main_screen', 'VDT')
cur_pmode = st.session_state.get('p_main_mode_val', 'CONTRACT')

st.markdown(
    "<div class='hero-banner'>"
    "<div class='hero-top'>"
    "<div class='hero-title'>📊 충청호남팀 VDT / 상품 종합관리</div>"
    f"<div class='hero-sub'>({current_date.strftime('%y년 %m월 %d일')} 기준 · 단위: 천원)</div>"
    "</div>"
    "<div class='hero-tabs-wrap'>"
    f"<span style='display:inline-block;padding:6px 14px;border-radius:7px;font-size:13.5px;font-weight:900;{'background:#fde047;color:#0f172a;border:2px solid #facc15;' if cur_screen=='VDT' else 'background:rgba(255,255,255,0.14);color:#fef08a;border:1px solid rgba(254,240,138,0.45);'}'>{'● VDT 종합관리' if cur_screen=='VDT' else '○ VDT 종합관리'}</span>"
    f"<span style='display:inline-block;padding:6px 14px;border-radius:7px;font-size:13.5px;font-weight:900;{'background:#dc2626;color:#ffffff;border:2px solid #fca5a5;' if cur_screen=='PROD' else 'background:rgba(255,255,255,0.14);color:#fed7aa;border:1px solid rgba(254,215,170,0.45);'}'>{'● 상품 종합관리' if cur_screen=='PROD' else '○ 상품 종합관리'}</span>"
    "</div></div>",
    unsafe_allow_html=True
)

if cur_screen == "PROD":
    st.markdown('<div class="prod-mode-bar">', unsafe_allow_html=True)
    sw_c1, sw_c2, sw_c3, sw_c4 = st.columns([1.8, 1.1, 1.1, 8.0])
    with sw_c1:
        st.button("⇄ VDT 화면 전환", key="btn_scr_vdt", type="secondary", on_click=_switch_screen, args=("VDT",), use_container_width=True)
    with sw_c2:
        st.button("✓ 계약" if cur_pmode == "CONTRACT" else "계약", key="btn_pmode_contract", type="primary" if cur_pmode == "CONTRACT" else "secondary", on_click=_set_prod_mode, args=("CONTRACT",), use_container_width=True)
    with sw_c3:
        st.button("✓ 매출" if cur_pmode == "SALES" else "매출", key="btn_pmode_sales", type="primary" if cur_pmode == "SALES" else "secondary", on_click=_set_prod_mode, args=("SALES",), use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)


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
    trend_labels.append(f"▪️ {iso_week}주 ({_format_week_span(w_start, w_end)})")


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


# ==============================================================================
# 1부: VDT 실적관리 화면
# ==============================================================================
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

    if st.session_state.get('vdt_ref_date') is None:
        st.session_state['vdt_ref_date'] = today_actual
    if min_date_in_sheet and st.session_state['vdt_ref_date'] < min_date_in_sheet:
        st.session_state['vdt_ref_date'] = min_date_in_sheet
    if st.session_state['vdt_ref_date'] > current_date.date():
        st.session_state['vdt_ref_date'] = current_date.date()

    selected_date = st.session_state['vdt_ref_date']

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

    all_normal_options = list(reversed(trend_labels)) + [CUSTOM_RANGE_OPT]
    curr_options = list(reversed(trend_labels)) + curr_mtd_options + [CUSTOM_RANGE_OPT]

    def_vdt_curr = auto_curr_wk_def if auto_curr_wk_def in curr_options else (trend_labels[-2] if len(trend_labels) >= 2 else curr_options[0])
    def_vdt_prev = auto_prev_wk_def if auto_prev_wk_def in all_normal_options else (trend_labels[-3] if len(trend_labels) >= 3 else all_normal_options[0])

    if not st.session_state.get('wow_curr') or (str(st.session_state.get('wow_curr')).endswith("당월누적") and st.session_state.get('wow_curr') != curr_mtd_label):
        st.session_state['wow_curr'] = def_vdt_curr
    elif st.session_state.get('wow_curr') not in curr_options:
        st.session_state['wow_curr'] = def_vdt_curr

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
            'MTD': {'hc': trend_hc_mtd, 'dlr': trend_dlr_mtd, 'tot': trend_tot_mtd, 'reg': trend_reg_mtd},
            'raw_daily': daily_data,
            'raw_snap': raw_snapshots,
            'raw_totals': daily_raw_totals,
            'hc_master': hc_to_dealer_master,
            'existing_hcs': existing_hcs,
            'valid_dealers': valid_dealers
        }
        ctw = date_to_target_week.get((eff_selected_date.month, eff_selected_date.day), week_keys[-1] if week_keys else '1주차')

        tot_contract_tgt_k = sum(
            dealer_targets.get(d, {}).get(wk, {}).get('amt', 0.0)
            for d in valid_dealers for wk in week_keys
        )
        tot_sales_tgt_k = sum(dealer_sales_sum.values())

        return (
            df, date_headers, hc_to_dealer_master, rdm, rdw,
            week_keys, tp, ctw, month_labels, eff_selected_date,
            tot_contract_tgt_k, tot_sales_tgt_k
        )

    (df_raw, date_headers, hc_to_dealer_master, rdm, rdw,
     week_keys_list, trend_pack, CURRENT_TABLE_WEEK, month_labels, eff_selected_date,
     _tot_contract_target_k, _tot_sales_target_k) = process_vdt_data(
        all_targets, all_daily_data, selected_date, mtd_labels, custom_prev_dt_val
    )

    _tot_mtd_dict = trend_pack['MTD']['tot'].get(curr_mtd_label, {})
    _contract_target_k = float(_tot_contract_target_k)
    _contract_act_k = float(_tot_mtd_dict.get('amt', 0.0))
    _sales_target_k = float(_tot_sales_target_k)
    _sales_act_k = float(_tot_mtd_dict.get('sales', 0.0))

    _c_tgt_eok = round(_contract_target_k / 100000.0, 2)
    _c_act_eok = round(_contract_act_k / 100000.0, 2)
    _c_rate_str = f"{(_contract_act_k / _contract_target_k * 100.0):.1f}%" if _contract_target_k > 0 else "0.0%"

    _s_tgt_eok = round(_sales_target_k / 100000.0, 2)
    _s_act_eok = round(_sales_act_k / 100000.0, 2)
    _s_rate_str = f"{(_sales_act_k / _sales_target_k * 100.0):.1f}%" if _sales_target_k > 0 else "0.0%"

    sw_c1, sw_c2, sw_c3 = st.columns([1.8, 1.8, 8.4])
    with sw_c1:
        st.button("✓ VDT 화면 사용중", key="btn_scr_vdt", type="primary", on_click=_switch_screen, args=("VDT",), use_container_width=True)
    with sw_c2:
        st.button("★ 상품 화면 보기", key="btn_scr_prod", type="secondary", on_click=_switch_screen, args=("PROD",), use_container_width=True)
    with sw_c3:
        st.markdown(
            f"<div style='display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:10px;"
            f"background:#f8fafc;border:1.5px solid #cbd5e1;border-left:5px solid #1d4ed8;border-radius:8px;padding:6px 12px;min-height:36px;font-size:12.5px;font-weight:900;'>"
            f"<div><span style='color:#475569;'>계약목표</span> <span style='color:#0f172a;'>{_c_tgt_eok:.2f}억</span>"
            f" <span style='color:#cbd5e1;'>|</span> <span style='color:#1d4ed8;'>실적 {_c_act_eok:.2f}억</span>"
            f" <span style='color:#cbd5e1;'>|</span> <span style='color:#dc2626;'>달성률 {_c_rate_str}</span></div>"
            f"<span style='color:#94a3b8;'>/</span>"
            f"<div><span style='color:#475569;'>매출목표</span> <span style='color:#0f172a;'>{_s_tgt_eok:.2f}억</span>"
            f" <span style='color:#cbd5e1;'>|</span> <span style='color:#0f766e;'>실적 {_s_act_eok:.2f}억</span>"
            f" <span style='color:#cbd5e1;'>|</span> <span style='color:#dc2626;'>달성률 {_s_rate_str}</span></div>"
            f"</div>",
            unsafe_allow_html=True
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
            if not str(target).startswith("👤 "):
                st.session_state['hc_selector'] = "✨ 인원별 상세 실적 (선택하세요)"

        def _clear_vdt_emp_selection():
            st.session_state['view_target'] = "충청호남팀 전체"
            st.session_state['hc_selector'] = "✨ 인원별 상세 실적 (선택하세요)"

        def _on_vdt_dealer_filter_change():
            if str(st.session_state.get('view_target', '')).startswith("👤 "):
                st.session_state['view_target'] = "충청호남팀 전체"
            st.session_state['hc_selector'] = "✨ 인원별 상세 실적 (선택하세요)"

        def on_hc_select():
            sel_h = st.session_state.get('hc_selector', "✨ 인원별 상세 실적 (선택하세요)")
            if sel_h != "✨ 인원별 상세 실적 (선택하세요)":
                st.session_state['view_target'] = sel_h
            elif str(st.session_state.get('view_target', '')).startswith("👤 "):
                st.session_state['view_target'] = "충청호남팀 전체"

        def sync_prev_from_org(): st.session_state['wow_prev'] = st.session_state['wow_prev_org']
        def sync_curr_from_org():
            st.session_state['wow_curr'] = st.session_state['wow_curr_org']
            c_v = st.session_state['wow_curr']
            if c_v in trend_labels:
                idx_w = trend_labels.index(c_v)
                if idx_w - 1 >= 0 and trend_labels[idx_w - 1] in all_normal_options:
                    st.session_state['wow_prev'] = trend_labels[idx_w - 1]

        def sync_prev_from_hc(): st.session_state['wow_prev'] = st.session_state['wow_prev_hc']
        def sync_curr_from_hc():
            st.session_state['wow_curr'] = st.session_state['wow_curr_hc']
            c_v = st.session_state['wow_curr']
            if c_v in trend_labels:
                idx_w = trend_labels.index(c_v)
                if idx_w - 1 >= 0 and trend_labels[idx_w - 1] in all_normal_options:
                    st.session_state['wow_prev'] = trend_labels[idx_w - 1]

        def btn_type(t): return "primary" if st.session_state.get('view_target') == t else "secondary"

        def short_period_name(lbl):
            s = str(lbl).replace("▪️", "").replace("📊", "").replace("🌟", "").replace("📅", "").replace("✏️", "").strip()
            return s.split("(")[0].strip() if "(" in s else s

        st.markdown("#### 💡 **주/월 종합지표 비교 (기본: 직전 마감주 조회 / 그 직전주 비교)**")

        if st.session_state.get('wow_curr') not in curr_options:
            st.session_state['wow_curr'] = def_vdt_curr
        sel_curr = st.session_state['wow_curr']

        prev_options = [prev1_mtd_label, prev2_mtd_label, prevy_mtd_label, custom_mtd_opt_label] if sel_curr in curr_mtd_options else all_normal_options
        if st.session_state.get('wow_prev') not in prev_options:
            st.session_state['wow_prev'] = def_vdt_prev if def_vdt_prev in prev_options else prev_options[0]
        sel_prev = st.session_state['wow_prev']

        st.session_state['wow_curr_org'] = st.session_state['wow_curr_hc'] = sel_curr
        st.session_state['wow_prev_org'] = st.session_state['wow_prev_hc'] = sel_prev

        if str(st.session_state.get('view_target', '')).startswith("👤 "):
            cur_dealer_f = st.session_state.get('hc_dealer_filter', "전체 대리점")
            valid_hc_names_for_f = [
                f"👤 {r[('기본정보','대리점','대리점')]} - {r[('기본정보','HC명','HC명')]}"
                for _, r in final_df.iterrows()
                if r[('기본정보','HC명','HC명')] not in ["🌟 총계","합계","상권합계"]
                and r[('기본정보','HC명','HC명')] not in EXCLUDED_HCS
                and (cur_dealer_f == "전체 대리점" or r[('기본정보','대리점','대리점')] == cur_dealer_f)
            ]
            if st.session_state['view_target'] not in valid_hc_names_for_f:
                st.session_state['view_target'] = "충청호남팀 전체"
                st.session_state['hc_selector'] = "✨ 인원별 상세 실적 (선택하세요)"

        vt = st.session_state['view_target']
        is_week_query = ("▪️" in str(sel_curr))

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

            def _get_org_kpis(tgt_label):
                if tgt_label == "충청호남팀 전체": d_k = "tot"
                elif tgt_label == "충청팀 통합": d_k = "충청상권"
                elif tgt_label == "호남팀 통합": d_k = "호남상권"
                else: d_k = tgt_label.replace(" 대리점", "")

                if sel_curr in trend_labels:
                    w_i = trend_labels.index(sel_curr)
                    if tgt_label == "충청호남팀 전체": p_d = trend_pack['W']['tot'][w_i]
                    elif tgt_label in ["충청팀 통합", "호남팀 통합"]: p_d = trend_pack['W']['reg'][d_k][w_i]
                    else: p_d = trend_pack['W']['dlr'].get(d_k, [{'amt':0,'sales':0,'est':0,'cnt':0}]*8)[w_i]
                elif sel_curr in month_labels:
                    if tgt_label == "충청호남팀 전체": p_d = trend_pack['M']['tot'][sel_curr]
                    elif tgt_label in ["충청팀 통합", "호남팀 통합"]: p_d = trend_pack['M']['reg'][d_k][sel_curr]
                    else: p_d = trend_pack['M']['dlr'].get(d_k, {}).get(sel_curr, {'amt':0,'sales':0,'est':0,'cnt':0})
                elif sel_curr in mtd_labels:
                    if tgt_label == "충청호남팀 전체": p_d = trend_pack['MTD']['tot'][sel_curr]
                    elif tgt_label in ["충청팀 통합", "호남팀 통합"]: p_d = trend_pack['MTD']['reg'][d_k][sel_curr]
                    else: p_d = trend_pack['MTD']['dlr'].get(d_k, {}).get(sel_curr, {'amt':0,'sales':0,'est':0,'cnt':0})
                else:
                    p_d = {'amt':0,'sales':0,'est':0,'cnt':0}

                return float(p_d.get('amt', 0.0)) / 100000.0, float(p_d.get('sales', 0.0)) / 100000.0, float(p_d.get('est', 0.0)), float(p_d.get('cnt', 0.0))

            org_card_items = [
                ("전체통합", "충청호남팀 전체"), ("충청통합", "충청팀 통합"), ("둔산", "둔산 대리점"), ("세종", "세종 대리점"), ("목포", "목포 대리점"),
                ("충주", "충주 대리점"), ("호남통합", "호남팀 통합"), ("광양", "광양 대리점"), ("익산", "익산 대리점"), ("여수", "여수 대리점")
            ]

            kpi_rows = []
            for s_lbl, f_tgt in org_card_items:
                a_b, s_b, e_c, c_v = _get_org_kpis(f_tgt)
                kpi_rows.append({"short": s_lbl, "target": f_tgt, "amt_b": a_b, "sales_b": s_b, "est": e_c, "cnt": c_v})

            df_org_kpi = pd.DataFrame(kpi_rows)
            fig_org_bar = go.Figure()
            fig_org_bar.add_trace(go.Bar(
                name="계약액(억)", x=df_org_kpi["short"], y=df_org_kpi["amt_b"], marker_color="#2563eb",
                text=[f"{v:.2f}억" for v in df_org_kpi["amt_b"]], textposition="outside", cliponaxis=False,
                customdata=df_org_kpi["target"], hovertemplate="<b>%{x}</b><br>계약액: %{y:.2f}억<extra></extra>"
            ))
            if not is_week_query:
                fig_org_bar.add_trace(go.Bar(
                    name="매출액(억)", x=df_org_kpi["short"], y=df_org_kpi["sales_b"], marker_color="#0d9488",
                    text=[f"{v:.2f}억" for v in df_org_kpi["sales_b"]], textposition="outside", cliponaxis=False,
                    customdata=df_org_kpi["target"], hovertemplate="<b>%{x}</b><br>매출액: %{y:.2f}억<extra></extra>"
                ))

            chart_title_txt = (
                f"<b>주간 조직별 계약액 현황 ({short_period_name(sel_curr)}) — 막대 클릭 또는 아래 매장 카드 클릭</b>"
                if is_week_query else
                f"<b>조직별 계약액 · 매출액 현황 ({short_period_name(sel_curr)}) — 막대 클릭 또는 아래 매장 카드 클릭</b>"
            )
            fig_org_bar.update_layout(
                title=dict(text=chart_title_txt, font=dict(size=14, color="#0f172a")),
                barmode="group", height=300, margin=dict(l=20, r=20, t=50, b=26), plot_bgcolor="white",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                yaxis=dict(ticksuffix="억", gridcolor="#f1f5f9")
            )
            try:
                ev_org = st.plotly_chart(fig_org_bar, use_container_width=True, on_select="rerun", selection_mode="points", key="vdt_org_kpi_chart")
                if ev_org and hasattr(ev_org, "selection") and ev_org.selection and ev_org.selection.get("points"):
                    clicked_tgt = ev_org.selection["points"][0].get("customdata")
                    if clicked_tgt and clicked_tgt != st.session_state.get("view_target"):
                        st.session_state["view_target"] = clicked_tgt
                        st.session_state["hc_selector"] = "✨ 인원별 상세 실적 (선택하세요)"
                        st.rerun()
            except TypeError:
                st.plotly_chart(fig_org_bar, use_container_width=True, key="vdt_org_kpi_chart_fallback")

            st.markdown('<div class="vdt-card-btn">', unsafe_allow_html=True)
            card_cols = st.columns(5)
            for idx_c, item_c in enumerate(kpi_rows):
                with card_cols[idx_c % 5]:
                    is_sel_c = (vt == item_c["target"])
                    btn_txt = (
                        f"{'● ' if is_sel_c else ''}{item_c['short']}\n계약액 {item_c['amt_b']:.2f}억\n견적 {item_c['est']:,.0f}건 · 계약 {item_c['cnt']:,.0f}건"
                        if is_week_query else
                        f"{'● ' if is_sel_c else ''}{item_c['short']}\n계 {item_c['amt_b']:.2f}억 · 매 {item_c['sales_b']:.2f}억\n견적 {item_c['est']:,.0f}건"
                    )
                    st.button(btn_txt, key=f"vdt_kpi_card_{idx_c}", type="primary" if is_sel_c else "secondary", on_click=set_view, args=(item_c["target"],), use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)

            q_cols = st.columns([1.8, 5.1, 5.1])
            with q_cols[0]:
                st.markdown("<div style='text-align:center; padding-top:26px; font-weight:900; color:#1e293b; font-size:13.5px;'>📅 기간 비교 ➡️</div>", unsafe_allow_html=True)
            with q_cols[1]:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                st.selectbox("비교 기준(조직)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_org", on_change=sync_prev_from_org, label_visibility="collapsed")
                if st.session_state['wow_prev_org'] == CUSTOM_RANGE_OPT:
                    p_d1, p_d2 = st.columns(2)
                    with p_d1:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#334155;margin-top:4px;'>비교 시작일</div>", unsafe_allow_html=True)
                        st.date_input("비교 시작일(조직)", value=st.session_state['vdt_prev_start_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_prev_start_dt", label_visibility="collapsed")
                    with p_d2:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#334155;margin-top:4px;'>비교 마감일</div>", unsafe_allow_html=True)
                        st.date_input("비교 마감일(조직)", value=st.session_state['vdt_prev_end_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_prev_end_dt", label_visibility="collapsed")
            with q_cols[2]:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                st.selectbox("조회 기준(조직)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_org", on_change=sync_curr_from_org, label_visibility="collapsed")
                if st.session_state['wow_curr_org'] == CUSTOM_RANGE_OPT:
                    c_d1, c_d2 = st.columns(2)
                    with c_d1:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#991b1b;margin-top:4px;'>조회 시작일</div>", unsafe_allow_html=True)
                        st.date_input("조회 시작일(조직)", value=st.session_state['vdt_curr_start_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_curr_start_dt", label_visibility="collapsed")
                    with c_d2:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#991b1b;margin-top:4px;'>조회 마감일</div>", unsafe_allow_html=True)
                        st.date_input("조회 마감일(조직)", value=st.session_state['vdt_curr_end_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_curr_end_dt", label_visibility="collapsed")

        with tab_hc:
            all_hc_rows = [(r[('기본정보','대리점','대리점')], r[('기본정보','HC명','HC명')]) for _, r in final_df.iterrows() if r[('기본정보','HC명','HC명')] not in ["🌟 총계","합계","상권합계"] and r[('기본정보','HC명','HC명')] not in EXCLUDED_HCS]
            hc_top1, hc_top2, hc_top3 = st.columns([3.0, 7.2, 1.8])
            with hc_top1:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#1e293b; margin-bottom:4px;'>🏢 소속 대리점 필터</div>", unsafe_allow_html=True)
                sel_d_filter = st.selectbox("소속 대리점", options=["전체 대리점", "둔산", "세종", "목포", "충주", "광양", "익산", "여수"], key="hc_dealer_filter", on_change=_on_vdt_dealer_filter_change, label_visibility="collapsed")
            with hc_top2:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#1d4ed8; margin-bottom:4px;'>👤 영업사원 선택 (대리점 변경 시 자동 초기화)</div>", unsafe_allow_html=True)
                filtered_hl = ["✨ 인원별 상세 실적 (선택하세요)"] + [f"👤 {d_nm} - {h_nm}" for d_nm, h_nm in all_hc_rows if sel_d_filter == "전체 대리점" or d_nm == sel_d_filter]
                if st.session_state.get('hc_selector') not in filtered_hl:
                    st.session_state['hc_selector'] = filtered_hl[0]
                st.selectbox("인원선택", options=filtered_hl, key='hc_selector', on_change=on_hc_select, label_visibility="collapsed")
            with hc_top3:
                st.markdown("<div style='font-size:12px; font-weight:800; color:transparent; margin-bottom:4px;'>해제</div>", unsafe_allow_html=True)
                st.button("인원 해제", key="btn_clear_vdt_hc", on_click=_clear_vdt_emp_selection, use_container_width=True)

            hq_cols = st.columns([1.8, 5.1, 5.1])
            with hq_cols[0]:
                st.markdown("<div style='text-align:center; padding-top:26px; font-weight:900; color:#1e293b; font-size:13.5px;'>📅 기간 비교 ➡️</div>", unsafe_allow_html=True)
            with hq_cols[1]:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#64748b; margin-bottom:4px;'>⬅️ (비교 대상)</div>", unsafe_allow_html=True)
                st.selectbox("비교 기준(인원)", options=prev_options, index=prev_options.index(sel_prev), key="wow_prev_hc", on_change=sync_prev_from_hc, label_visibility="collapsed")
                if st.session_state['wow_prev_hc'] == CUSTOM_RANGE_OPT:
                    hp_d1, hp_d2 = st.columns(2)
                    with hp_d1:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#334155;margin-top:4px;'>비교 시작일</div>", unsafe_allow_html=True)
                        st.date_input("비교 시작일(인원)", value=st.session_state['vdt_prev_start_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_prev_start_dt_hc", label_visibility="collapsed")
                    with hp_d2:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#334155;margin-top:4px;'>비교 마감일</div>", unsafe_allow_html=True)
                        st.date_input("비교 마감일(인원)", value=st.session_state['vdt_prev_end_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_prev_end_dt_hc", label_visibility="collapsed")
            with hq_cols[2]:
                st.markdown("<div style='font-size:13px; font-weight:900; color:#dc2626; margin-bottom:4px;'>➡️ (조회 기준)</div>", unsafe_allow_html=True)
                st.selectbox("조회 기준(인원)", options=curr_options, index=curr_options.index(sel_curr), key="wow_curr_hc", on_change=sync_curr_from_hc, label_visibility="collapsed")
                if st.session_state['wow_curr_hc'] == CUSTOM_RANGE_OPT:
                    hc_d1, hc_d2 = st.columns(2)
                    with hc_d1:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#991b1b;margin-top:4px;'>조회 시작일</div>", unsafe_allow_html=True)
                        st.date_input("조회 시작일(인원)", value=st.session_state['vdt_curr_start_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_curr_start_dt_hc", label_visibility="collapsed")
                    with hc_d2:
                        st.markdown("<div style='font-size:11.5px;font-weight:800;color:#991b1b;margin-top:4px;'>조회 마감일</div>", unsafe_allow_html=True)
                        st.date_input("조회 마감일(인원)", value=st.session_state['vdt_curr_end_dt'], min_value=min_date_in_sheet, max_value=current_date.date(), key="vdt_curr_end_dt_hc", label_visibility="collapsed")

        vt, sel_prev, sel_curr = st.session_state['view_target'], st.session_state['wow_prev'], st.session_state['wow_curr']

        def _vdt_range_dates(lbl, is_curr_side=True):
            if lbl == CUSTOM_RANGE_OPT:
                sd_v = st.session_state.get('vdt_curr_start_dt' if is_curr_side else 'vdt_prev_start_dt', last_closed_start_def)
                ed_v = st.session_state.get('vdt_curr_end_dt' if is_curr_side else 'vdt_prev_end_dt', last_closed_end_def)
                return min(sd_v, ed_v), max(sd_v, ed_v)
            if lbl in trend_labels:
                idx_w = trend_labels.index(lbl)
                return trend_ranges[idx_w][0].date(), trend_ranges[idx_w][1].date()
            if lbl in month_labels:
                nums = re.findall(r'\d+', str(lbl))
                if len(nums) >= 2:
                    yy, mm = 2000 + int(nums[0]), int(nums[1])
                    return datetime(yy, mm, 1).date(), datetime(yy, mm, calendar.monthrange(yy, mm)[1]).date()
            if lbl == curr_mtd_label:
                return eff_selected_date.replace(day=1), eff_selected_date
            if lbl == prev1_mtd_label:
                d = get_prev_month_date(eff_selected_date, 1)
                return d.replace(day=1), d
            if lbl == prev2_mtd_label:
                d = get_prev_month_date(eff_selected_date, 2)
                return d.replace(day=1), d
            if lbl == prevy_mtd_label:
                try: d = datetime(eff_selected_date.year - 1, eff_selected_date.month, eff_selected_date.day).date()
                except: d = datetime(eff_selected_date.year - 1, eff_selected_date.month, eff_selected_date.day - 1).date()
                return d.replace(day=1), d
            return eff_selected_date.replace(day=1), eff_selected_date

        v_ps_d, v_pe_d = _vdt_range_dates(sel_prev, is_curr_side=False)
        v_cs_d, v_ce_d = _vdt_range_dates(sel_curr, is_curr_side=True)

        prev_disp_label = f"{v_ps_d.strftime('%m.%d')}~{v_pe_d.strftime('%m.%d')}" if sel_prev == CUSTOM_RANGE_OPT else str(sel_prev)
        curr_disp_label = f"{v_cs_d.strftime('%m.%d')}~{v_ce_d.strftime('%m.%d')}" if sel_curr == CUSTOM_RANGE_OPT else str(sel_curr)

        if vt == "충청호남팀 전체": ct, data_key = "충청호남팀 전체", "tot"
        elif vt in ["충청팀 통합", "호남팀 통합"]: ct, data_key = vt, ("충청상권" if vt == "충청팀 통합" else "호남상권")
        elif "대리점" in vt: td = vt.replace(" 대리점", ""); ct, data_key = f"{td} 대리점", td
        else: thc = vt.replace("👤 ", "").split(" - ")[1]; ct, data_key = f"{thc} 님", thc

        def _calc_vdt_custom_range_dict(sd_x, ed_x):
            out_d = {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0}
            r_daily = trend_pack.get('raw_daily', {})
            r_snap = trend_pack.get('raw_snap', {})
            r_tot = trend_pack.get('raw_totals', {})
            hc_m = trend_pack.get('hc_master', {})
            ex_hcs = trend_pack.get('existing_hcs', [])

            if vt == "충청호남팀 전체":
                t_hcs, t_dlrs, is_single = ex_hcs, None, False
            elif vt in ["충청팀 통합", "호남팀 통합"]:
                dlrs_r = REGION_MAP["충청상권" if vt == "충청팀 통합" else "호남상권"]
                t_hcs, t_dlrs, is_single = [h for h in ex_hcs if hc_m.get(h) in dlrs_r], dlrs_r, False
            elif "대리점" in vt:
                dlr_one = vt.replace(" 대리점", "").strip()
                t_hcs, t_dlrs, is_single = [h for h in ex_hcs if hc_m.get(h) == dlr_one], [dlr_one], False
            else:
                hc_one = vt.replace("👤 ", "").split(" - ")[-1].strip()
                t_hcs, t_dlrs, is_single = [hc_one], None, True

            cur_d = sd_x
            while cur_d <= ed_x:
                if cur_d in r_daily:
                    for h_k in t_hcs:
                        if h_k in r_daily[cur_d]:
                            dv = r_daily[cur_d][h_k]
                            out_d['amt'] += dv.get('amt', 0)
                            out_d['est'] += dv.get('est', 0)
                            out_d['cnt'] += dv.get('cnt', 0)
                            out_d['amt_move'] += dv.get('amt_move', 0)
                            out_d['cnt_move'] += dv.get('cnt_move', 0)
                cur_d += timedelta(days=1)

            def _snap_range(target_d, min_d):
                res = {'sales':0,'sales_move':0,'online':0,'cancel':0,'next':0,'next_next':0}
                if is_single:
                    h_one = t_hcs[0]
                    vn = [d for d, hcs in r_snap.items() if d <= target_d and d >= min_d and any('sales' in m for m in hcs.values())]
                    vo = [d for d, hcs in r_snap.items() if d <= target_d and d >= min_d and any('online' in m for m in hcs.values())]
                    vm = [d for d, hcs in r_snap.items() if d <= target_d and d >= min_d and any('sales_move' in m for m in hcs.values())]
                    if vn and h_one in r_snap[max(vn)]:
                        res['sales'] = r_snap[max(vn)][h_one].get('sales', 0)
                        res['next'] = r_snap[max(vn)][h_one].get('next', 0)
                        res['next_next'] = r_snap[max(vn)][h_one].get('next_next', 0)
                    if vo and h_one in r_snap[max(vo)]:
                        res['online'] = r_snap[max(vo)][h_one].get('online', 0)
                        res['cancel'] = r_snap[max(vo)][h_one].get('cancel', 0)
                    if vm and h_one in r_snap[max(vm)]:
                        res['sales_move'] = r_snap[max(vm)][h_one].get('sales_move', 0)
                else:
                    vn = [d for d, dlrs in r_tot.items() if d <= target_d and d >= min_d and any(v['has_normal'] for v in dlrs.values())]
                    vo = [d for d, dlrs in r_tot.items() if d <= target_d and d >= min_d and any(v['has_online'] for v in dlrs.values())]
                    vm = [d for d, dlrs in r_tot.items() if d <= target_d and d >= min_d and any(v.get('has_move_sales') for v in dlrs.values())]
                    if vn:
                        for dn_k, vals in r_tot[max(vn)].items():
                            if t_dlrs is None or dn_k in t_dlrs:
                                res['sales'] += vals['sales']; res['next'] += vals['next']; res['next_next'] += vals['next_next']
                    if vo:
                        for dn_k, vals in r_tot[max(vo)].items():
                            if t_dlrs is None or dn_k in t_dlrs:
                                res['online'] += vals['online']; res['cancel'] += vals['cancel']
                    if vm:
                        for dn_k, vals in r_tot[max(vm)].items():
                            if t_dlrs is None or dn_k in t_dlrs:
                                res['sales_move'] += vals.get('sales_move', 0)
                return res

            m_s = ed_x.replace(day=1)
            s_e = _snap_range(ed_x, m_s)
            s_p = _snap_range(sd_x - timedelta(days=1), m_s)
            out_d['sales'] = s_e['sales'] - s_p['sales']
            out_d['sales_move'] = s_e['sales_move'] - s_p['sales_move']
            out_d['online'] = s_e['online'] - s_p['online']
            out_d['cancel'] = s_e['cancel'] - s_p['cancel']
            out_d['next_sales'] = s_e['next'] - s_p['next']
            return out_d

        def get_period_data(label, hc_or_dlr_key, day_filter=None):
            empty_d = {'amt':0,'est':0,'cnt':0,'sales':0,'sales_move':0,'prev_carry':0,'amt_move':0,'cnt_move':0,'online':0,'cancel':0}
            if label == CUSTOM_RANGE_OPT:
                sd_u, ed_u = _vdt_range_dates(label, is_curr_side=(label == sel_curr))
                return _calc_vdt_custom_range_dict(sd_u, ed_u)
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

        def td_cell(val, p_val, is_unit=False, is_rate=False, is_sub=False):
            delta = val - p_val
            sub_cls = " class='sub-td'" if is_sub else ""
            if is_rate: v_s = f"{delta:+.1f}p%"
            else:
                pct_str = f"<br><span style='font-size:11px;font-weight:900;'>({(delta/abs(p_val)*100):+.0f}%)</span>" if p_val != 0 else ""
                v_s = (f"+{int(delta):,}만{pct_str}" if delta > 0 else f"{int(delta):,}만{pct_str}") if is_unit else (f"+{delta:,.0f}{pct_str}" if delta > 0 else f"{delta:,.0f}{pct_str}")
            if delta > 0: return f"<td{sub_cls} style='text-align:center; background-color:#fef2f2;'><span class='wow-up'>{v_s} 🔺</span></td>"
            if delta < 0: return f"<td{sub_cls} style='text-align:center; background-color:#eff6ff;'><span class='wow-down'>{v_s} 🔻</span></td>"
            return f"<td{sub_cls} style='text-align:center; background-color:#f8fafc;'><span class='wow-same'>-</span></td>"

        def td_val(v, is_pct=False, is_unit=False, is_tgt=False, bg="", is_sub=False, border_r=""):
            s = f"{v:.1f}%" if is_pct else (f"{int(v):,}" if is_unit else f"{v:,.0f}")
            sub_cls = " class='sub-td'" if is_sub else ""
            c = "color:#0f172a; font-weight:900;"
            return f"<td{sub_cls} style='text-align:center; {c} {f'background-color:{bg};' if bg else ''} {f'border-right:{border_r};' if border_r else ''}'>{s}</td>"

        def td_val_str(v_str, is_tgt=False, bg="", is_sub=False):
            sub_cls = " class='sub-td'" if is_sub else ""
            c = "color:#0f172a; font-weight:900;"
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
        po_pct = f"<br><span style='font-size:11.5px; font-weight:900; color:#0369a1;'>({po/ps*100:.0f}%)</span>" if ps > 0 else "<br><span style='font-size:11px; color:#475569;'>(0%)</span>"
        to_pct = f"<br><span style='font-size:11.5px; font-weight:900; color:#0369a1;'>({to/ts*100:.0f}%)</span>" if ts > 0 else "<br><span style='font-size:11px; color:#475569;'>(0%)</span>"

        curr_is_week, prev_is_week = "▪️" in str(sel_curr), "▪️" in str(sel_prev)
        closed_cell = "<td style='text-align:center; color:#64748b; background-color:#e2e8f0;'>-</td>"
        closed_sub = "<td class='sub-td' style='text-align:center; color:#64748b; background-color:#e2e8f0;'>-</td>"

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
                <tr style='background-color: #e2e8f0;'>
                    <td style='text-align:center; font-weight:900; border-right:2px solid #94a3b8; color:#0f172a; font-size:12.5px; background:#cbd5e1;'>{SEL_PREV}</td>
                    {TD_PA} {TD_PW} {TD_PM} {DISP_PCARRY} {DISP_PS} {DISP_PSW} {DISP_PSM} {DISP_PO} {TD_PE} {TD_PC} {TD_PR} {TD_PU} {TD_PCAN}
                </tr>
                <tr style='background-color: white;'>
                    <td style='text-align:center; font-weight:900; color:#1e3a8a; border-right:2px solid #94a3b8; font-size:12.5px;'>{SEL_CURR}</td>
                    {TD_TA} {TD_TW} {TD_TM} {DISP_TCARRY} {DISP_TS} {DISP_TSW} {DISP_TSM} {DISP_TO} {TD_TE} {TD_TC} {TD_TR} {TD_TU} {TD_TCAN}
                </tr>
                <tr style='background-color: #fef2f2;'>
                    <td style='text-align:center; font-weight:900; color:#b91c1c; border-right:2px solid #94a3b8; font-size:12.5px;'>지표 간 증감</td>
                    {DIFF_A} {DIFF_W} {DIFF_M} {DIFF_CARRY} {DIFF_S} {DIFF_SW} {DIFF_SM} {DIFF_O} {DIFF_E} {DIFF_C} {DIFF_R} {DIFF_U} {DIFF_CAN}
                </tr>
            </tbody>
        </table>
        '''
        reps = {
            "{CT}": ct, "{SEL_PREV}": prev_disp_label, "{SEL_CURR}": curr_disp_label,
            "{TD_PA}": td_val(pa, border_r="1px dashed #94a3b8"), "{TD_PW}": td_val(pw, is_sub=True), "{TD_PM}": td_val(pm, is_sub=True),
            "{DISP_PCARRY}": closed_cell if prev_is_week else td_val(p_carry, bg='#fef3c7'),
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

        def reset_vdt_chart_filters():
            st.session_state['t_amt'] = True
            for k_m in ['t_sales', 't_next', 't_avg', 't_wd', 't_we', 't_walk', 't_move', 't_est', 't_cnt', 't_rate', 't_unit', 't_onl', 't_can']:
                st.session_state[k_m] = False
            st.session_state['show_comparison'] = False

        prev_short, curr_short = short_period_name(prev_disp_label), short_period_name(curr_disp_label)
        t_c1, t_c2, t_c3 = st.columns([4.8, 4.0, 1.2])
        with t_c1:
            badge = ""
            if st.session_state['t_wd']: badge += " <span style='background:#dbeafe;color:#1d4ed8;padding:2px 7px;border-radius:6px;font-size:12px;'>⚡ 주중</span>"
            elif st.session_state['t_we']: badge += " <span style='background:#fee2e2;color:#dc2626;padding:2px 7px;border-radius:6px;font-size:12px;'>⚡ 주말</span>"
            if st.session_state['show_comparison']: badge += f" <span style='background:#fef08a;color:#854d0e;padding:2px 7px;border-radius:6px;font-size:12px;'>📊 {prev_short} vs {curr_short}</span>"
            h_col1, h_col2 = st.columns([6.6, 3.4])
            with h_col1:
                st.markdown(f"<div style='display:flex;align-items:center;padding-top:5px;white-space:nowrap;'><h4>📈 {ct} 실적 추이 그래프{badge}</h4></div>", unsafe_allow_html=True)
            with h_col2:
                st.markdown('<div class="vdt-reset-btn" style="padding-top:4px;">', unsafe_allow_html=True)
                st.button("↺ 초기화", key="vdt_chart_reset_btn", on_click=reset_vdt_chart_filters)
                st.markdown('</div>', unsafe_allow_html=True)
        with t_c2:
            vm = st.radio("보기 기준", ["주간 추이 (최근 8주)", "월간 누적 추이", "🔥 최근 4주"], horizontal=True, label_visibility="collapsed", key='view_mode_selector')
        with t_c3:
            st.button("✅ 비교데이터 ON" if st.session_state['show_comparison'] else "📊 비교데이터 OFF", on_click=toggle_state, args=('show_comparison',), use_container_width=True, type="primary" if st.session_state['show_comparison'] else "secondary")

        vdt_tab_chart, vdt_tab_cancel = st.tabs(["📈 실적 추이 그래프", "📉 취소액 순위"])

        with vdt_tab_chart:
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

                g_c1, g_c2, g_c3, g_c4 = st.columns([4.8, 3.8, 1.7, 2.1])
                with g_c1:
                    st.markdown("<div class='chart-btn-group'>💰 재무 지표</div>", unsafe_allow_html=True)
                    st.markdown('<div class="vdt-compact-metric-btn">', unsafe_allow_html=True)
                    c1, c2, c3, c4, c5 = st.columns([0.75, 1.25, 1.15, 1.05, 0.8])
                    with c1: st.button("✅ 계약액" if st.session_state['t_amt'] else "계약액", on_click=toggle_state, args=('t_amt',), use_container_width=True, type="primary" if st.session_state['t_amt'] else "secondary")
                    with c2: st.button("✅ 당월매출순증분" if st.session_state['t_sales'] else "당월매출순증분", on_click=toggle_state, args=('t_sales',), use_container_width=True, type="primary" if st.session_state['t_sales'] else "secondary")
                    with c3: st.button("✅ 이월매출(순증분)" if st.session_state['t_next'] else "이월매출(순증분)", on_click=toggle_state, args=('t_next',), use_container_width=True, type="primary" if st.session_state['t_next'] else "secondary")
                    with c4: st.button("✅ 온라인(순증분)" if st.session_state['t_onl'] else "온라인(순증분)", on_click=toggle_state, args=('t_onl',), use_container_width=True, type="primary" if st.session_state['t_onl'] else "secondary")
                    with c5: st.button("✅ 평균(계약)" if st.session_state['t_avg'] else "평균(계약)", on_click=toggle_state, args=('t_avg',), use_container_width=True, type="primary" if st.session_state['t_avg'] else "secondary")
                    st.markdown('</div>', unsafe_allow_html=True)
                with g_c2:
                    st.markdown("<div class='chart-btn-group-filter'>⚡ 최상위 필터 (주중/주말) & 채널</div>", unsafe_allow_html=True)
                    st.markdown('<div class="vdt-compact-metric-btn">', unsafe_allow_html=True)
                    c1, c2, c3, c4 = st.columns([1.3, 1.3, 0.7, 0.7])
                    with c1: st.button("✅ 최상위 주중" if st.session_state['t_wd'] else "최상위 주중", on_click=toggle_day_filter, args=('t_wd',), use_container_width=True, type="primary" if st.session_state['t_wd'] else "secondary")
                    with c2: st.button("✅ 최상위 주말" if st.session_state['t_we'] else "최상위 주말", on_click=toggle_day_filter, args=('t_we',), use_container_width=True, type="primary" if st.session_state['t_we'] else "secondary")
                    with c3: st.button("✅ 워크인" if st.session_state['t_walk'] else "워크인", on_click=toggle_state, args=('t_walk',), use_container_width=True, type="primary" if st.session_state['t_walk'] else "secondary")
                    with c4: st.button("✅ 입주" if st.session_state['t_move'] else "입주", on_click=toggle_state, args=('t_move',), use_container_width=True, type="primary" if st.session_state['t_move'] else "secondary")
                    st.markdown('</div>', unsafe_allow_html=True)
                with g_c3:
                    st.markdown("<div class='chart-btn-group'>📝 건수 지표</div>", unsafe_allow_html=True)
                    st.markdown('<div class="vdt-compact-metric-btn">', unsafe_allow_html=True)
                    c1, c2 = st.columns(2)
                    with c1: st.button("✅ 견적건" if st.session_state['t_est'] else "견적건", on_click=toggle_state, args=('t_est',), use_container_width=True, type="primary" if st.session_state['t_est'] else "secondary")
                    with c2: st.button("✅ 계약건" if st.session_state['t_cnt'] else "계약건", on_click=toggle_state, args=('t_cnt',), use_container_width=True, type="primary" if st.session_state['t_cnt'] else "secondary")
                    st.markdown('</div>', unsafe_allow_html=True)
                with g_c4:
                    st.markdown("<div class='chart-btn-group'>📊 효율 지표</div>", unsafe_allow_html=True)
                    st.markdown('<div class="vdt-compact-metric-btn">', unsafe_allow_html=True)
                    c1, c2, c3 = st.columns(3)
                    with c1: st.button("✅ 계약률" if st.session_state['t_rate'] else "계약률", on_click=toggle_state, args=('t_rate',), use_container_width=True, type="primary" if st.session_state['t_rate'] else "secondary")
                    with c2: st.button("✅ 객단가" if st.session_state['t_unit'] else "객단가", on_click=toggle_state, args=('t_unit',), use_container_width=True, type="primary" if st.session_state['t_unit'] else "secondary")
                    with c3: st.button("✅ 취소액" if st.session_state['t_can'] else "취소액", on_click=toggle_state, args=('t_can',), use_container_width=True, type="primary" if st.session_state['t_can'] else "secondary")
                    st.markdown('</div>', unsafe_allow_html=True)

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

        with vdt_tab_cancel:
            st.markdown(f"<div style='font-size:15px;font-weight:900;color:#0f172a;margin:4px 0 8px 0;'>📉 조회 기간({curr_disp_label}) 인원별 취소액 순위 · {ct}</div>", unsafe_allow_html=True)
            hc_m_all = trend_pack.get('hc_master', {})
            ex_hcs_all = trend_pack.get('existing_hcs', [])
            r_snap_all = trend_pack.get('raw_snap', {})

            if vt == "충청호남팀 전체":
                target_hc_list = [h for h in ex_hcs_all if h not in EXCLUDED_HCS]
            elif vt in ["충청팀 통합", "호남팀 통합"]:
                dlrs_r = REGION_MAP["충청상권" if vt == "충청팀 통합" else "호남상권"]
                target_hc_list = [h for h in ex_hcs_all if h not in EXCLUDED_HCS and hc_m_all.get(h) in dlrs_r]
            elif "대리점" in vt:
                d_one = vt.replace(" 대리점", "").strip()
                target_hc_list = [h for h in ex_hcs_all if h not in EXCLUDED_HCS and hc_m_all.get(h) == d_one]
            else:
                h_one = vt.replace("👤 ", "").split(" - ")[-1].strip()
                target_hc_list = [h_one] if h_one not in EXCLUDED_HCS else []

            def _hc_cancel_in_range(hc_k, sd_r, ed_r):
                m_s = ed_r.replace(day=1)
                v_e = [d for d, hcs in r_snap_all.items() if d <= ed_r and d >= m_s and hc_k in hcs and 'cancel' in hcs[hc_k]]
                v_p = [d for d, hcs in r_snap_all.items() if d < sd_r and d >= m_s and hc_k in hcs and 'cancel' in hcs[hc_k]]
                val_e = float(r_snap_all[max(v_e)][hc_k].get('cancel', 0.0)) if v_e else 0.0
                val_p = float(r_snap_all[max(v_p)][hc_k].get('cancel', 0.0)) if v_p else 0.0
                return val_e - val_p

            can_rank_rows = []
            for h_nm in target_hc_list:
                d_nm = hc_m_all.get(h_nm, "기타")
                c_val = _hc_cancel_in_range(h_nm, v_cs_d, v_ce_d)
                p_val = _hc_cancel_in_range(h_nm, v_ps_d, v_pe_d)
                can_rank_rows.append({
                    'dealer': d_nm,
                    'hc': h_nm,
                    'label': f"{d_nm}-{h_nm}",
                    'curr_cancel': c_val,
                    'prev_cancel': p_val,
                    'diff_cancel': c_val - p_val
                })

            df_can_rank = pd.DataFrame(can_rank_rows)
            if not df_can_rank.empty:
                df_can_rank['_abs_cancel'] = df_can_rank['curr_cancel'].abs()
                df_can_rank = (
                    df_can_rank
                    .sort_values(['_abs_cancel', 'curr_cancel', 'hc'], ascending=[False, True, True])
                    .drop(columns=['_abs_cancel'])
                    .reset_index(drop=True)
                )
                df_can_rank['rank'] = df_can_rank.index + 1

                th_cr = [
                    "<div class='vdt-table-container' style='max-height:52vh;'><table class='wow-table'><thead>",
                    "<tr style='background:#0f172a;color:white;'>"
                    "<th style='width:10%;'>순위</th>"
                    "<th style='width:24%;'>소속-이름</th>"
                    "<th style='width:22%;'>조회 취소액(천원)</th>"
                    f"<th style='width:22%;'>비교({prev_short}) 취소액</th>"
                    "<th style='width:22%;'>증감</th></tr></thead><tbody>"
                ]
                for _, rr_c in df_can_rank.iterrows():
                    dv_c = float(rr_c['diff_cancel'])
                    diff_s = (
                        f"<span style='color:#dc2626;'>+{dv_c:,.0f} ▲</span>" if dv_c > 0.05
                        else (f"<span style='color:#2563eb;'>{dv_c:,.0f} ▼</span>" if dv_c < -0.05 else "<span class='wow-same'>-</span>")
                    )
                    th_cr.append(
                        f"<tr>"
                        f"<td style='text-align:center;font-weight:900;color:#0f172a;'>{int(rr_c['rank'])}등</td>"
                        f"<td style='text-align:left;padding-left:8px;font-weight:900;color:#1e3a8a;'>{rr_c['label']}</td>"
                        f"<td style='text-align:right;padding-right:8px;font-weight:900;color:#dc2626;'>{float(rr_c['curr_cancel']):,.0f}</td>"
                        f"<td style='text-align:right;padding-right:8px;font-weight:800;color:#334155;'>{float(rr_c['prev_cancel']):,.0f}</td>"
                        f"<td style='text-align:center;'>{diff_s}</td>"
                        f"</tr>"
                    )
                th_cr.append("</tbody></table></div>")
                st.markdown("".join(th_cr), unsafe_allow_html=True)
            else:
                st.info("선택된 기간/대상에 해당하는 취소액 데이터가 없습니다.")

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


# ==============================================================================
# 2부: 충청호남팀 상품 종합관리 화면
# ==============================================================================
if cur_screen == "PROD":
    PROD_CAT1_8 = [
        '수납', '침실침대', '매트리스',
        '소파', '주방(식탁·의자)', '학생방', '서재', '기타'
    ]

    COUPON_6_MAP = {
        '[신학기 OFF] 조이 책상 구매시 단품 할인': '조이책상+단품할인',
        '[OFF 신학기] 조이시리즈 특가': '조이단독할인쿠폰',
        '[신학기] 조이시리즈 특가': '조이단독할인쿠폰',
        '[신학기]조이 책상 할인': '조이단독할인쿠폰',
        '[신학기] 조이 집중팩 특가': '집중팩할인',
        '[OFF] 조이 집중팩 구매시 의자 20%할인': '플러스팩',
        '[OFF] 조이 책상 구매시 의자 10% 할인': '조이책상+의자할인',
        '[OFF] 집중팩+의자 구매시 단품 할인': '풀케어팩'
    }

    def _map_sap_dealer_prod(raw_store):
        s = str(raw_store or '').strip()
        if any(k in s for k in ['이원', '둔산']): return '둔산'
        if any(k in s for k in ['가온디자인', '한밭', '세종', '701347']): return '세종'
        if any(k in s for k in ['엘에프', '광양']): return '광양'
        if '익산' in s: return '익산'
        if '목포' in s: return '목포'
        if '충주' in s: return '충주'
        if '여수' in s: return '여수'
        return '기타'

    def _col_str_safe(df, cname, fb_idx):
        if cname in df.columns:
            return df[cname].astype(str).str.strip().replace(['nan', 'None', '<NA>'], '')
        if fb_idx < len(df.columns):
            return df.iloc[:, fb_idx].astype(str).str.strip().replace(['nan', 'None', '<NA>'], '')
        return pd.Series('', index=df.index)

    def _norm_storage_name(d_name, bg_raw):
        bg_d = '시그니쳐' if bg_raw == '시그니처' else (bg_raw if bg_raw else '일반')
        dn = str(d_name).strip()
        if '바이엘' in dn:
            if re.search(r'\bSL\b', dn) or ' SL ' in dn or dn.endswith('SL') or '슬라이딩' in dn:
                base_n = '바이엘 SL'
            else:
                base_n = '바이엘'
        elif '스케치' in dn:
            base_n = '스케치 붙박이장'
        elif '인피니' in dn:
            base_n = '인피니 붙박이장'
        elif '페어' in dn:
            base_n = '페어 붙박이장'
        elif '데코' in dn:
            base_n = '데코 붙박이장'
        elif '아트월' in dn:
            base_n = '아트월 붙박이장'
        elif '뮤트' in dn:
            base_n = '뮤트 옷장'
        elif '데일리' in dn:
            base_n = '데일리 옷장'
        elif '드레스룸' in dn:
            m_dr = re.match(r'^([가-힣A-Za-z0-9]+(?:\s+[가-힣A-Za-z0-9]+)?)\s+드레스룸', dn)
            base_n = f"{m_dr.group(1)} 드레스룸" if m_dr else dn
        else:
            cleaned = re.sub(r'^[A-Z]\d+\s+', '', dn).replace(' 붙박이장', '').strip()
            base_n = f"{cleaned} 붙박이장" if cleaned else dn
        return f"{base_n}({bg_d})"

    def _classify_storage_group(set_mdiv_val, mdiv_val, igrp_val, room_val):
        smd = str(set_mdiv_val or '').strip()
        md = str(mdiv_val or '').strip()
        ig = str(igrp_val or '').strip()
        rm = str(room_val or '').strip()

        if md == '붙박이장':
            return '붙박이장'
        if md == '옷장':
            return '옷장'
        if md == '드레스룸':
            return '드레스룸'
        if md == '멀티수납' or md == '빌트인':
            return '빌트인'

        if smd in ['붙박이장', '옷장', '드레스룸', '빌트인']:
            return smd
        if smd == '멀티수납':
            return '빌트인'
        if rm == '드레스룸' or ('드레스룸' in ig):
            return '드레스룸'
        if '옷장' in ig:
            return '옷장'
        if '빌트인' in ig:
            return '빌트인'
        return '붙박이장'

    def _count_wardrobe_body_sites(df_sub):
        if df_sub is None or df_sub.empty:
            return 0
        oz_rows = df_sub[df_sub['mdiv_raw'].astype(str).str.strip() == '옷장']
        if oz_rows.empty:
            return 0
        body_rows = oz_rows[oz_rows['igrp_raw'].astype(str).str.strip().isin(['침실몸통', '드레스룸몸통'])]
        sites = set(body_rows['site_no'].astype(str).str.strip()) - {'', 'nan', 'None'}
        return len(sites)

    def _x_first_closet_group_qty_val(df_b):
        groups = {
            'SIG': {'q': 0.0, 'v': 0.0},
            'BASIC': {'q': 0.0, 'v': 0.0},
            'MILAN': {'q': 0.0, 'v': 0.0},
            'OTHER': {'q': 0.0, 'v': 0.0},
        }
        if df_b is None or df_b.empty:
            return groups

        tmp = df_b.copy()
        tmp['_site'] = tmp['site_no'].astype(str).str.strip()
        tmp['_x'] = tmp['set_mgrp_raw'].astype(str).str.strip() if 'set_mgrp_raw' in tmp.columns else pd.Series('', index=tmp.index)
        tmp['_s'] = tmp['mgrp_raw'].astype(str).str.strip()

        site_map = {}
        for s_id, g in tmp.groupby('_site'):
            x_vals = [x for x in g['_x'].tolist() if x]
            if x_vals:
                xv = x_vals[0]
                if '시그니처' in xv or '시그니쳐' in xv:
                    site_map[s_id] = 'SIG'
                elif '베이직' in xv:
                    site_map[s_id] = 'BASIC'
                elif 'MILAN' in xv.upper() or '밀란' in xv:
                    site_map[s_id] = 'MILAN'
                else:
                    site_map[s_id] = 'OTHER'
            else:
                s_joined = " ".join(g['_s'].tolist())
                has_sig = ('시그니처' in s_joined) or ('시그니쳐' in s_joined)
                has_bas = ('베이직' in s_joined)
                if has_sig and not has_bas:
                    site_map[s_id] = 'SIG'
                elif has_bas and not has_sig:
                    site_map[s_id] = 'BASIC'
                elif 'MILAN' in s_joined.upper() or '밀란' in s_joined:
                    site_map[s_id] = 'MILAN'
                else:
                    site_map[s_id] = 'OTHER'

        tmp['_grp'] = tmp['_site'].map(site_map).fillna('OTHER')
        agg = tmp.groupby('_grp').agg(q=('raw_sq', 'sum'), v=('val_k', 'sum')).to_dict('index')
        for k in groups:
            groups[k]['q'] = float(agg.get(k, {}).get('q', 0.0))
            groups[k]['v'] = float(agg.get(k, {}).get('v', 0.0))
        return groups

    def _clean_table_title(row_s):
        for col_cand in ['mgrp', 'mname', 'umodel']:
            val = str(row_s[col_cand]).strip()
            if val and '의자' not in val:
                val = re.sub(r'^(주방식탁|주방\s*\d+인식탁|주방\s*식탁|식탁세트|식탁)\s*', '', val).strip()
                val = re.sub(r'\s*(화이트마블|내추럴|샌드화이트|도브베이지|화이트워시|슬림|식탁세트)$', '', val).strip()
                if val:
                    return val
        return "기타 식탁"

    def _empty_prod_df():
        return pd.DataFrame(columns=[
            'site_no', 'sales_order', 'order_key', 'dt', 'dealer', 'hc',
            'pname_raw', 'igrp_raw', 'iname_raw', 'mgrp_raw', 'mname_raw', 'umodel_raw', 'mdiv_raw',
            'set_mdiv_raw', 'set_mgrp_raw', 'set_mname_raw', 'room_raw', 'storage_grp', 'is_storage_4_set',
            'is_child_room_no_aux_desk',
            'raw_sq', 'qty_cnt', 'sale_qty', 'is_amt_only', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4',
            'coupon_tag', 'is_fourseason', 'is_fs_567', 'is_bed_q_up', 'is_matt_q_up',
            'is_on_biz', 'is_on_order', 'is_joy_desk', 'is_tio_desk',
            'is_basic_grp', 'is_sig_grp', 'is_milan_wardrobe'
        ])

    def _find_ae_biz_col_index(uniq_headers):
        for i, h in enumerate(uniq_headers):
            h_clean = re.sub(r'\s+', '', str(h))
            if '모델개발조직' in h_clean or '개발조직' in h_clean:
                return i
        if len(uniq_headers) > 30:
            return 30
        return len(uniq_headers) - 1 if len(uniq_headers) > 0 else -1

    def _parse_sap_product_rows(raw_rows, is_sales=False):
        if not raw_rows:
            return _empty_prod_df()
        hdr_idx = -1
        for i, r in enumerate(raw_rows[:15]):
            r_joined = " ".join([str(c) for c in r])
            if ('계약현장번호' in r_joined) or ('품목군명' in r_joined and '개발조직' in r_joined):
                hdr_idx = i
                break
        if hdr_idx == -1 or hdr_idx + 1 >= len(raw_rows):
            return _empty_prod_df()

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

        so_col = next((c for c in df.columns if ('판매오더' in c) or (c == '오더번호')), None)
        if so_col is not None:
            df['sales_order'] = df[so_col].astype(str).str.strip().replace(['nan', 'None', ''], '')
        elif max_len > 1 and '계약현장번호' not in uniq_headers[:2]:
            c1_s = df.iloc[:, 1].astype(str).str.strip()
            df['sales_order'] = np.where(c1_s.str.contains('C', na=False), '', c1_s.replace(['nan', 'None'], ''))
        else:
            df['sales_order'] = ''

        site_col = '계약현장번호' if '계약현장번호' in df.columns else (uniq_headers[2] if max_len > 2 and ('판매오더' in str(uniq_headers[1]) or df['sales_order'].str.len().mean() > 0) else uniq_headers[1])
        df['site_no'] = df[site_col].astype(str).str.strip()
        df = df[(df['site_no'] != '') & (df['site_no'] != 'nan')].copy()
        if df.empty:
            return _empty_prod_df()

        df['order_key'] = np.where(df['sales_order'] != '', df['site_no'] + "__" + df['sales_order'], df['site_no'])

        date_col = '고객배송일(예정)' if is_sales else '오더생성일(YYYYMMDD)'
        dt_raw = _col_str_safe(df, date_col, 5 if max_len > 5 else 4).str.replace(r'\.0$', '', regex=True).str.replace(r'[^0-9]', '', regex=True)
        df['dt'] = pd.to_datetime(dt_raw, format='%Y%m%d', errors='coerce').dt.date
        df = df[df['dt'].notna()].copy()
        if df.empty:
            return _empty_prod_df()

        store_col = '판매처명' if '판매처명' in df.columns else uniq_headers[min(8, max_len-1)]
        hc_col = '대리점영업사원명(SAP)' if '대리점영업사원명(SAP)' in df.columns else uniq_headers[min(9, max_len-1)]

        qty_col = '세트 수량' if '세트 수량' in df.columns else uniq_headers[min(26, max_len-1)]
        sale_qty_col = next((c for c in df.columns if '판매 수량' in c or '판매수량' in c), None)

        if is_sales:
            amt_col = next((c for c in df.columns if '매출액(' in c), None)
            if amt_col is None:
                amt_col = uniq_headers[min(28, max_len - 1)]
        else:
            amt_col = next((c for c in df.columns if '소비자가' in c or 'OMS' in c), None)
            if amt_col is None:
                amt_col = uniq_headers[min(29, max_len - 1)]

        df['dealer'] = df[store_col].apply(_map_sap_dealer_prod)
        df['hc'] = (
            df[hc_col].astype(str)
            .apply(lambda x: x.split('(')[0])
            .str.replace(r'\s+', '', regex=True)
            .str.replace(r'\d+', '', regex=True)
        )
        df['raw_sq'] = pd.to_numeric(df[qty_col].astype(str).str.replace(',', ''), errors='coerce').fillna(0.0)
        if sale_qty_col is not None:
            df['sale_qty'] = pd.to_numeric(df[sale_qty_col].astype(str).str.replace(',', ''), errors='coerce').fillna(0.0)
        else:
            df['sale_qty'] = df['raw_sq']
        df['val_k'] = pd.to_numeric(df[amt_col].astype(str).str.replace(',', ''), errors='coerce').fillna(0.0) / 1000.0

        p_cls = _col_str_safe(df, '상품분류명', 11)
        pname = _col_str_safe(df, '상품명', 12)
        coupon_col = _col_str_safe(df, '상품쿠폰 혜택명', 14)
        room = _col_str_safe(df, '실구분명', 15)
        igrp = _col_str_safe(df, '품목군명', 16)
        iname = _col_str_safe(df, '품목명', 17)
        mgrp = _col_str_safe(df, '모델그룹명', 18)
        mname = _col_str_safe(df, '모델명', 19)
        umodel = _col_str_safe(df, '상위모델명', 20)
        mdiv = _col_str_safe(df, '모델구분명(수납)', 21)
        set_mdiv = _col_str_safe(df, '세트 모델구분명(수납)', 22)
        set_mgrp_su = _col_str_safe(df, '세트 모델그룹명(수납)', 23)
        set_mgrp = _col_str_safe(df, '세트 모델그룹명', 24)
        set_mname = _col_str_safe(df, '세트 모델명', 25)

        biz_idx = _find_ae_biz_col_index(uniq_headers)
        if biz_idx >= 0:
            biz_s = df.iloc[:, biz_idx].astype(str).str.strip().replace(['nan', 'None', '<NA>'], '')
            df['is_on_biz'] = (biz_s == '온라인사업부') | biz_s.str.contains('온라인사업부', na=False)
        else:
            df['is_on_biz'] = False

        on_keys = set(df.loc[df['is_on_biz'], 'order_key'].unique())
        on_sites = set(df.loc[df['is_on_biz'], 'site_no'].unique())
        df['is_on_order'] = df['order_key'].isin(on_keys) | df['site_no'].isin(on_sites)

        storage_4_set = {'붙박이장', '옷장', '드레스룸', '빌트인'}
        df['is_storage_4_set'] = set_mdiv.isin(storage_4_set) | mdiv.isin(['붙박이장', '옷장', '드레스룸', '멀티수납'])

        cat1 = pd.Series('기타', index=df.index)
        cat1[room == '서재'] = '서재'
        cat1[igrp == '서재침대'] = '서재'
        cat1[room.isin(['자녀방', '학생방'])] = '학생방'
        cat1[room == '주방'] = '주방(식탁·의자)'
        cat1[igrp.str.contains('소파|리클라이너', na=False)] = '소파'
        cat1[igrp.str.contains('매트리스', na=False)] = '매트리스'
        cat1[igrp == '침실침대'] = '침실침대'
        is_st = (p_cls == '수납') | mdiv.isin(['붙박이장', '옷장', '드레스룸', '멀티수납']) | (room == '드레스룸')
        cat1[is_st] = '수납'

        df['cat1'] = cat1
        df['pname_raw'] = pname
        df['igrp_raw'] = igrp
        df['iname_raw'] = iname
        df['mgrp_raw'] = mgrp
        df['mname_raw'] = mname
        df['umodel_raw'] = umodel
        df['mdiv_raw'] = mdiv
        df['set_mdiv_raw'] = set_mdiv
        df['set_mgrp_raw'] = set_mgrp_su.where(set_mgrp_su != '', set_mgrp)
        df['set_mname_raw'] = set_mname
        df['room_raw'] = room

        df['storage_grp'] = [
            _classify_storage_group(sm_v, md_v, ig_v, rm_v)
            for sm_v, md_v, ig_v, rm_v in zip(set_mdiv, mdiv, igrp, room)
        ]

        df['is_child_room_no_aux_desk'] = (
            (room == '자녀방') &
            (igrp == '자녀방책상') &
            (iname != '자녀방 보조책상')
        )

        df['qty_cnt'] = 0.0
        df['is_amt_only'] = False
        df['cat2'] = ''
        df['cat3'] = ''
        df['cat4'] = ''
        df['coupon_tag'] = coupon_col.map(COUPON_6_MAP).fillna('')
        df['is_fourseason'] = False
        df['is_fs_567'] = False
        df['is_bed_q_up'] = (igrp == '침실침대') & (~iname.str.contains('SS', na=False))
        df['is_matt_q_up'] = igrp.str.contains('매트리스', na=False) & (~iname.str.contains('SS', na=False))

        df['is_basic_grp'] = mgrp.str.contains('베이직', na=False) | umodel.str.contains('베이직', na=False)
        df['is_sig_grp'] = mgrp.str.contains('시그니처|시그니쳐', na=False) | umodel.str.contains('시그니처|시그니쳐', na=False)
        df['is_milan_wardrobe'] = mgrp.str.contains('MILAN|밀란', case=False, na=False) | mname.str.contains('밀란|뮤트', na=False)

        df['is_joy_desk'] = (
            df['is_child_room_no_aux_desk'] &
            (mgrp.str.contains('조이', case=False, na=False) | mname.str.contains('조이', case=False, na=False))
        )
        df['is_tio_desk'] = (
            df['is_child_room_no_aux_desk'] &
            (mgrp.str.contains(r'티오\s*2\s*6000|티오2\s*6000|티오', case=False, na=False) | mname.str.contains(r'티오\s*2\s*6000|티오2\s*6000|티오', case=False, na=False))
        )

        st_mask = (df['cat1'] == '수납')
        if st_mask.any():
            idx_m = df.index[st_mask]
            sub_t = pd.DataFrame({
                'okey': df.loc[idx_m, 'order_key'],
                'igrp': igrp.loc[idx_m], 'mgrp': mgrp.loc[idx_m],
                'mname': mname.loc[idx_m], 'umodel': umodel.loc[idx_m],
                'set_mgrp': df.loc[idx_m, 'set_mgrp_raw'], 'set_mname': set_mname.loc[idx_m],
                'sgrp': df.loc[idx_m, 'storage_grp']
            })
            okey_cat2 = {}
            for ok, g in sub_t.groupby('okey', sort=False):
                main_sg = g['sgrp'].mode().iloc[0] if not g['sgrp'].mode().empty else '붙박이장'
                pure_b = g[g['igrp'].str.endswith('몸통')]
                b_c = [x for x in pure_b['mgrp'].tolist() if x]
                if b_c:
                    bg = b_c[0]
                else:
                    sc = [x for x in g['set_mgrp'].tolist() if x]
                    mc = [x for x in g['mgrp'].tolist() if x]
                    bg = sc[0] if sc else (mc[0] if mc else '일반')

                sm = [x for x in g['set_mname'].tolist() if x]
                if sm:
                    dn = sm[0]
                elif main_sg == '드레스룸':
                    cands = [x for x in (pure_b['mname'].tolist() + g['mname'].tolist()) if x and 'ACC' not in x]
                    dn = cands[0] if cands else '기타 드레스룸'
                else:
                    dp = g[g['igrp'].str.contains('도어|SRD', na=False) & ~g['igrp'].str.contains('ACC', na=False)]
                    rc = dp['mname'].tolist() + dp['umodel'].tolist() + g['umodel'].tolist() + g['mname'].tolist()
                    cands = [x.replace(' 판넬', '').strip() for x in rc if x and 'ACC' not in x and x not in ['베이직', '시그니처', 'EURO', 'MILAN', 'BACH']]
                    dn = cands[0] if cands else f'기타 {main_sg}'
                okey_cat2[ok] = f"[{main_sg}] {_norm_storage_name(dn, bg)}"

            df.loc[idx_m, 'cat2'] = sub_t['okey'].map(okey_cat2)
            c3_clean = igrp.loc[idx_m].str.replace(r'^(침실|드레스룸|빌트인|현관장?)\s*', '', regex=True).str.strip()
            mn_clean = mname.loc[idx_m].str.replace(r'^(침실|드레스룸|빌트인)\s*', '', regex=True).str.strip()
            df.loc[idx_m, 'cat3'] = c3_clean.replace('', '세부구성') + np.where(mn_clean != '', " · " + mn_clean, "")
            df.loc[idx_m, 'qty_cnt'] = df.loc[idx_m, 'raw_sq']

        sf_mask = (df['cat1'] == '소파')
        if sf_mask.any():
            idx_s = df.index[sf_mask]
            df.loc[idx_s, 'cat2'] = np.where(igrp.loc[idx_s].str.contains('리클라이너', na=False), '리클라이너', '일반소파')
            base_prod_s = mgrp.loc[idx_s].str.replace(r'^(거실소파|거실리클라이너|일반소파|리클라이너)\s*', '', regex=True).str.strip()
            m_s = mname.loc[idx_s].str.replace(r'^(거실소파|거실리클라이너)\s*', '', regex=True).str.strip()
            seater_s = iname.loc[idx_s].str.replace(r'^(거실소파|거실리클라이너|일반소파|리클라이너)\s*', '', regex=True).str.strip()
            df.loc[idx_s, 'cat3'] = np.where(base_prod_s != '', base_prod_s, m_s.replace('', '기본모델'))
            df.loc[idx_s, 'cat4'] = m_s.replace('', '기본모델') + np.where(seater_s != '', " (" + seater_s + ")", "")
            df.loc[idx_s, 'qty_cnt'] = df.loc[idx_s, 'raw_sq']

        m_mask = (df['cat1'] == '매트리스')
        if m_mask.any():
            idx_m = df.index[m_mask]
            df.loc[idx_m, 'cat2'] = iname.loc[idx_m].apply(lambda s: 'SS' if 'SS' in s else 'Q↑')
            def _fs_grp(mg):
                if '포시즌 5' in mg or '포시즌5' in mg: return '포시즌 5'
                if '포시즌 6' in mg or '포시즌6' in mg: return '포시즌 6'
                if '포시즌 7' in mg or '포시즌7' in mg: return '포시즌 7'
                return '그외 매트리스'
            mgrp_m = mgrp.loc[idx_m]
            df.loc[idx_m, 'cat3'] = mgrp_m.apply(_fs_grp)
            df.loc[idx_m, 'is_fourseason'] = mgrp_m.str.contains('포시즌', na=False)
            df.loc[idx_m, 'is_fs_567'] = mgrp_m.str.contains(r'포시즌\s*[567]|포시즌[567]', regex=True, na=False)
            sz_m = iname.loc[idx_m].str.replace(r'^(침실매트리스|매트리스)\s*', '', regex=True).str.strip()
            mg_m = mgrp_m.str.replace(r'^(침실매트리스|매트리스)\s*', '', regex=True).str.strip()
            df.loc[idx_m, 'cat4'] = mg_m.replace('', '매트리스') + np.where(sz_m != '', " [" + sz_m + "]", "")
            df.loc[idx_m, 'qty_cnt'] = df.loc[idx_m, 'raw_sq']

        b_mask = (df['cat1'] == '침실침대')
        if b_mask.any():
            idx_b = df.index[b_mask]
            df.loc[idx_b, 'cat2'] = iname.loc[idx_b].apply(lambda s: 'SS' if 'SS' in s else 'Q↑')
            mg_b = mgrp.loc[idx_b].str.replace(r'^(침실침대|침대)\s*', '', regex=True).str.strip()
            df.loc[idx_b, 'cat3'] = mg_b.replace('', '기타 침대')
            sz_b = iname.loc[idx_b].str.replace(r'^(침실침대|침대)\s*', '', regex=True).str.strip()
            mn_b = mname.loc[idx_b].str.replace(r'^(침실침대|침대)\s*', '', regex=True).str.strip()
            df.loc[idx_b, 'cat4'] = mn_b.replace('', '침대') + np.where(sz_b != '', " [" + sz_b + "]", "")
            df.loc[idx_b, 'qty_cnt'] = df.loc[idx_b, 'raw_sq']

        k_mask = (df['cat1'] == '주방(식탁·의자)')
        if k_mask.any():
            idx_k = df.index[k_mask]
            sub_k = pd.DataFrame({
                'okey': df.loc[idx_k, 'order_key'],
                'igrp': igrp.loc[idx_k], 'iname': iname.loc[idx_k],
                'mgrp': mgrp.loc[idx_k], 'mname': mname.loc[idx_k], 'umodel': umodel.loc[idx_k]
            })
            okey_tbl = {}
            for ok, g in sub_k.groupby('okey', sort=False):
                tbl_rows = g[~g['igrp'].str.contains('의자', na=False) & ~g['iname'].str.contains('의자', na=False)]
                okey_tbl[ok] = _clean_table_title(tbl_rows.iloc[0]) if not tbl_rows.empty else "식탁 단품/기타"

            df.loc[idx_k, 'cat2'] = sub_k['okey'].map(okey_tbl)
            is_chair_r = igrp.loc[idx_k].str.contains('의자', na=False) | iname.loc[idx_k].str.contains('의자', na=False)
            df.loc[idx_k, 'cat3'] = np.where(is_chair_r, '의자(금액포함)', '식탁본체')
            df.loc[idx_k, 'qty_cnt'] = np.where(is_chair_r, 0.0, df.loc[idx_k, 'raw_sq'])

        kd_mask = (room == '자녀방')
        if kd_mask.any():
            idx_kd = df.index[kd_mask]
            ig_kd = igrp.loc[idx_kd]
            in_kd = iname.loc[idx_kd]
            mg_kd = mgrp.loc[idx_kd].str.replace(r'^(자녀방|학생방)\s*', '', regex=True).str.strip()
            mn_kd = mname.loc[idx_kd].str.replace(r'^(자녀방|학생방)\s*', '', regex=True).str.strip()

            is_desk = (ig_kd == '자녀방책상')
            is_aux_desk = is_desk & (in_kd == '자녀방 보조책상')
            is_chair = ig_kd.str.contains('의자', na=False)
            is_bed = ig_kd.str.contains('침대', na=False)

            c2_kd = pd.Series('기타', index=idx_kd)
            c2_kd[is_desk] = '책상'
            c2_kd[is_chair] = '의자'
            c2_kd[is_bed] = '침대'

            desk_type = np.where(in_kd.str.contains('일자', na=False), '일자책상',
                        np.where(in_kd.str.contains('단독', na=False), '단독책상',
                        np.where(is_aux_desk, '보조책상', '일반책상')))
            prod_d = np.where(mg_kd != '', mg_kd, mn_kd.replace('', '책상'))
            c3_kd = np.where(is_desk, prod_d + ' ' + desk_type,
                    np.where(is_chair | is_bed, mn_kd.replace('', '기본'), mn_kd.replace('', '기타')))

            df.loc[idx_kd, 'cat2'] = c2_kd
            df.loc[idx_kd, 'cat3'] = c3_kd
            df.loc[idx_kd, 'qty_cnt'] = np.where(is_aux_desk, 0.0, df.loc[idx_kd, 'raw_sq'])
            df.loc[idx_kd, 'is_amt_only'] = is_aux_desk

        st_r_mask = (df['cat1'] == '서재')
        if st_r_mask.any():
            idx_st = df.index[st_r_mask]
            ig_st = igrp.loc[idx_st]
            mn_st = mname.loc[idx_st].str.replace(r'^서재\s*', '', regex=True).str.strip()
            mg_st = mgrp.loc[idx_st].str.replace(r'^서재\s*', '', regex=True).str.strip()

            is_s_desk = ig_st.str.contains('책상', na=False) & ~ig_st.str.contains('의자', na=False)
            is_s_chair = ig_st.str.contains('의자', na=False)
            is_s_bed = ig_st == '서재침대'

            c2_st = pd.Series('기타', index=idx_st)
            c2_st[is_s_desk] = '책상'
            c2_st[is_s_chair] = '의자'
            c2_st[is_s_bed] = '서재침대'

            c3_st = np.where(is_s_desk | is_s_chair | is_s_bed,
                             np.where(mn_st != '', mn_st, mg_st.replace('', '세부모델')),
                             '기타')
            df.loc[idx_st, 'cat2'] = c2_st
            df.loc[idx_st, 'cat3'] = c3_st
            df.loc[idx_st, 'qty_cnt'] = df.loc[idx_st, 'raw_sq']

        e_mask = (df['cat1'] == '기타')
        if e_mask.any():
            idx_e = df.index[e_mask]
            ig_e = igrp.loc[idx_e].str.replace(r'^(침실|거실|주방|자녀방|학생방|서재|드레스룸|공통|현관)\s*', '', regex=True).str.strip()
            mn_e = mname.loc[idx_e].str.replace(r'^(침실|거실|주방|자녀방|학생방|서재|드레스룸|공통|현관)\s*', '', regex=True).str.strip()
            df.loc[idx_e, 'cat2'] = ig_e.replace('', '기타품목')
            df.loc[idx_e, 'cat3'] = mn_e.replace('', '세부모델')
            df.loc[idx_e, 'qty_cnt'] = df.loc[idx_e, 'raw_sq']

        return df[['site_no', 'sales_order', 'order_key', 'dt', 'dealer', 'hc',
                   'pname_raw', 'igrp_raw', 'iname_raw', 'mgrp_raw', 'mname_raw', 'umodel_raw', 'mdiv_raw',
                   'set_mdiv_raw', 'set_mgrp_raw', 'set_mname_raw', 'room_raw', 'storage_grp', 'is_storage_4_set',
                   'is_child_room_no_aux_desk',
                   'raw_sq', 'qty_cnt', 'sale_qty', 'is_amt_only', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4',
                   'coupon_tag', 'is_fourseason', 'is_fs_567', 'is_bed_q_up', 'is_matt_q_up',
                   'is_on_biz', 'is_on_order', 'is_joy_desk', 'is_tio_desk',
                   'is_basic_grp', 'is_sig_grp', 'is_milan_wardrobe']]

    @st.cache_data(ttl=600, show_spinner=False)
    def fetch_product_bundle_v17(has_client):
        info = {"tabs": [], "c_raw_rows": 0, "s_raw_rows": 0, "pc_rows": 0, "ps_rows": 0, "err": ""}
        if not has_client or not client:
            info["err"] = "client 없음"
            return _empty_prod_df(), _empty_prod_df(), info
        try:
            sh = safe_api_call(client.open_by_url, SHEET_URL)
            ws_objs = safe_api_call(sh.worksheets)
            info["tabs"] = [ws.title.strip() for ws in ws_objs]
            ws_map = {ws.title.strip(): ws for ws in ws_objs}
            c_ws = ws_map.get("상품계약일보") or next((w for t, w in ws_map.items() if "상품계약" in t), None)
            s_ws = ws_map.get("상품매출일보") or next((w for t, w in ws_map.items() if "상품매출" in t), None)
            rc = safe_api_call(c_ws.get_all_values) if c_ws else []
            rs = safe_api_call(s_ws.get_all_values) if s_ws else []
            info["c_raw_rows"] = len(rc)
            info["s_raw_rows"] = len(rs)
            dpc = _parse_sap_product_rows(rc, False)
            dps = _parse_sap_product_rows(rs, True)
            info["pc_rows"] = len(dpc)
            info["ps_rows"] = len(dps)
            return dpc, dps, info
        except Exception as e:
            info["err"] = f"{type(e).__name__}: {e}"
            return _empty_prod_df(), _empty_prod_df(), info

    with st.spinner("📦 충청호남팀 상품계약일보 · 상품매출일보 데이터를 불러오는 중입니다..."):
        df_pc, df_ps, p_diag = fetch_product_bundle_v17(client is not None)

    if df_pc.empty and df_ps.empty:
        msg_extra = f" (시트 탭: {', '.join(p_diag['tabs'])})" if p_diag["tabs"] else ""
        err_extra = f" — 오류: {p_diag['err']}" if p_diag["err"] else ""
        st.info(f"ℹ️ `상품계약일보` 또는 `상품매출일보` 탭 데이터를 확인해 주세요.{msg_extra}{err_extra}")
    else:
        _, vdt_daily_rows, _ = fetch_sheets()
        v_dates = set()
        for r in vdt_daily_rows:
            rh = re.sub(r'\s+', '', "".join([str(c) for c in r[:5]]))
            m_dt = re.search(r'(?:(20\d{2})[년/.-]\s*)?([01]?\d)[월/.-]\s*([0-3]?\d)일?', rh)
            if m_dt and ("일반" in rh or "입주" in rh or "점별" in rh):
                ys, ms, ds = m_dt.groups()
                try: v_dates.add(datetime(int(ys) if ys else datetime.now().year, int(ms), int(ds)).date())
                except: pass
        for ds_col in [df_pc['dt'], df_ps['dt']]:
            if not ds_col.empty:
                for dv in ds_col.dropna().unique():
                    if dv <= datetime.now().date(): v_dates.add(dv)
        p_dates_sorted = sorted(list(v_dates)) if v_dates else [datetime.now().date()]
        p_min_d, p_max_d = p_dates_sorted[0], p_dates_sorted[-1]

        is_sales_mode = (cur_pmode == 'SALES')
        mode_kr = "매출" if is_sales_mode else "계약"

        if 'p_ref_date' not in st.session_state:
            st.session_state['p_ref_date'] = today_actual

        if 'p_custom_curr_dt' not in st.session_state:
            st.session_state['p_custom_curr_dt'] = min(max(st.session_state['p_ref_date'], p_min_d), p_max_d)

        ref_dt = st.session_state['p_ref_date']
        ref_curr_mtd = f"[{ref_dt.month}/{ref_dt.day}일]당월누적"
        ref_mtd_opts = [ref_curr_mtd, "전월동일누적분", "전전월동일누적분", "전년동일누적분"]
        def_c_prev = get_prev_month_date(ref_dt, 1)

        p_mon = ref_dt - timedelta(days=ref_dt.weekday())
        p_wk_ranges, p_wk_labels = [], []
        for wi in range(7, -1, -1):
            ws_d = p_mon - timedelta(weeks=wi)
            we_d = ws_d + timedelta(days=6)
            p_wk_ranges.append((ws_d, we_d))
            p_wk_labels.append(f"▪️ {ws_d.isocalendar()[1]}주 ({_format_week_span(ws_d, we_d)})")

        last_closed_end = p_mon - timedelta(days=1)
        last_closed_start = last_closed_end - timedelta(days=6)
        prev_closed_end = last_closed_start - timedelta(days=1)
        prev_closed_start = prev_closed_end - timedelta(days=6)

        auto_curr_wk_lbl = f"▪️ {last_closed_start.isocalendar()[1]}주 ({_format_week_span(last_closed_start, last_closed_end)})"
        auto_prev_wk_lbl = f"▪️ {prev_closed_start.isocalendar()[1]}주 ({_format_week_span(prev_closed_start, prev_closed_end)})"

        all_dts = pd.concat([
            df_pc['dt'] if not df_pc.empty else pd.Series(dtype='object'),
            df_ps['dt'] if not df_ps.empty else pd.Series(dtype='object')
        ]).dropna()
        p_m_lbls = sorted(
            [f"📊 [월마감] {y%100}년 {m}월" for y, m in set((d.year, d.month) for d in all_dts if d <= datetime.now().date())],
            key=lambda s: tuple(map(int, re.findall(r'\d+', s)[:2])),
            reverse=True
        )

        p_curr_opts = ref_mtd_opts + p_m_lbls + list(reversed(p_wk_labels)) + [CUSTOM_RANGE_OPT]
        p_prev_opts = ["전월동일누적분", "전전월동일누적분", "전년동일누적분"] + p_m_lbls + list(reversed(p_wk_labels)) + [CUSTOM_RANGE_OPT]

        default_curr_p = auto_curr_wk_lbl if auto_curr_wk_lbl in p_curr_opts else (p_wk_labels[-2] if len(p_wk_labels) >= 2 else p_curr_opts[0])
        default_prev_p = auto_prev_wk_lbl if auto_prev_wk_lbl in p_prev_opts else (p_wk_labels[-3] if len(p_wk_labels) >= 3 else p_prev_opts[0])

        for pk, pv_i in {
            'p_view_target': '충청호남팀 전체',
            'p_hc_dealer_filter': '전체 대리점',
            'p_hc_selector': '✨ 인원별 상세 실적 (선택하세요)',
            'p_curr': default_curr_p,
            'p_prev': default_prev_p,
            'p_curr_start_dt': last_closed_start,
            'p_curr_end_dt': last_closed_end,
            'p_prev_start_dt': prev_closed_start,
            'p_prev_end_dt': prev_closed_end,
            'p_custom_prev_dt': def_c_prev,
            'p_custom_curr_dt': min(max(ref_dt, p_min_d), p_max_d),
            'p_drill_c1': '🏠 전체 품목',
            'p_drill_c2': '전체',
            'p_drill_c3': '전체'
        }.items():
            if pk not in st.session_state:
                st.session_state[pk] = pv_i

        if st.session_state.get('p_drill_c1') in ['🏠 전체 8대 품목', '🏠 전체 9대 품목']:
            st.session_state['p_drill_c1'] = '🏠 전체 품목'
        elif st.session_state.get('p_drill_c1') == '드레스룸':
            st.session_state['p_drill_c1'] = '수납'

        if str(st.session_state.get('p_curr', '')).endswith("당월누적") and st.session_state.get('p_curr') != ref_curr_mtd:
            st.session_state['p_curr'] = ref_curr_mtd
        elif st.session_state['p_curr'] not in p_curr_opts:
            st.session_state['p_curr'] = default_curr_p
        if st.session_state['p_prev'] not in p_prev_opts:
            st.session_state['p_prev'] = default_prev_p

        def _on_p_curr_change():
            cur_v = st.session_state['p_curr']
            m_mtd_p = re.match(r'^\[(\d{1,2})/(\d{1,2})일\]당월누적$', str(cur_v))
            if m_mtd_p:
                mm, dd = int(m_mtd_p.group(1)), int(m_mtd_p.group(2))
                base_y = st.session_state.get('p_ref_date', today_actual).year
                last_d = calendar.monthrange(base_y, mm)[1]
                cand_d = datetime(base_y, mm, min(dd, last_d)).date()
                st.session_state['p_ref_date'] = cand_d
                st.session_state['p_custom_curr_dt'] = min(max(cand_d, p_min_d), p_max_d)
                if "전월동일누적분" in p_prev_opts:
                    st.session_state['p_prev'] = "전월동일누적분"
            elif "[월마감]" in str(cur_v) and cur_v in p_m_lbls:
                idx_m = p_m_lbls.index(cur_v)
                if idx_m + 1 < len(p_m_lbls) and p_m_lbls[idx_m + 1] in p_prev_opts:
                    st.session_state['p_prev'] = p_m_lbls[idx_m + 1]
            elif cur_v in p_wk_labels:
                idx_w = p_wk_labels.index(cur_v)
                if idx_w - 1 >= 0 and p_wk_labels[idx_w - 1] in p_prev_opts:
                    st.session_state['p_prev'] = p_wk_labels[idx_w - 1]

        def _psv(t):
            st.session_state['p_view_target'] = t
            if not str(t).startswith("👤 "):
                st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'

        def _clear_prod_emp_selection():
            st.session_state['p_view_target'] = '충청호남팀 전체'
            st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'

        def _on_prod_dealer_filter_change():
            if str(st.session_state.get('p_view_target', '')).startswith("👤 "):
                st.session_state['p_view_target'] = '충청호남팀 전체'
            st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'

        def _poh():
            sel_ph = st.session_state.get('p_hc_selector', '✨ 인원별 상세 실적 (선택하세요)')
            if sel_ph != '✨ 인원별 상세 실적 (선택하세요)':
                st.session_state['p_view_target'] = sel_ph
            elif str(st.session_state.get('p_view_target', '')).startswith("👤 "):
                st.session_state['p_view_target'] = '충청호남팀 전체'

        def _pbt(t):
            return "primary" if st.session_state.get('p_view_target') == t else "secondary"

        ph_df = pd.concat([
            df_pc[['dealer', 'hc']] if not df_pc.empty else pd.DataFrame(columns=['dealer', 'hc']),
            df_ps[['dealer', 'hc']] if not df_ps.empty else pd.DataFrame(columns=['dealer', 'hc'])
        ]).drop_duplicates()
        ph_df = ph_df[(ph_df['hc'] != '') & (~ph_df['hc'].isin(EXCLUDED_HCS))].sort_values(['dealer', 'hc'])

        if str(st.session_state.get('p_view_target', '')).startswith("👤 "):
            cur_p_df = st.session_state.get('p_hc_dealer_filter', "전체 대리점")
            valid_p_hcs = [
                f"👤 {r['dealer']} - {r['hc']}"
                for _, r in ph_df.iterrows()
                if cur_p_df == "전체 대리점" or r['dealer'] == cur_p_df
            ]
            if st.session_state['p_view_target'] not in valid_p_hcs:
                st.session_state['p_view_target'] = '충청호남팀 전체'
                st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'

        pvt = st.session_state['p_view_target']
        pt_o, pt_h = st.tabs(["🏢 조직별 비교", "👤 인원별 비교"])
        with pt_o:
            st.markdown('<div class="prod-clean-btn">', unsafe_allow_html=True)
            po = st.columns([12, 1.5, 12, 9, 9, 9, 9, 1.5, 12, 9, 9, 9])
            for idx, (lbl, tgt) in enumerate([("전체통합","충청호남팀 전체"), ("|",""), ("충청통합","충청팀 통합"), ("둔산","둔산 대리점"), ("세종","세종 대리점"), ("목포","목포 대리점"), ("충주","충주 대리점"), ("|",""), ("호남통합","호남팀 통합"), ("광양","광양 대리점"), ("익산","익산 대리점"), ("여수","여수 대리점")]):
                with po[idx]:
                    if lbl == "|": st.markdown("<div style='text-align:center;padding-top:5px;color:#cbd5e1;'>|</div>", unsafe_allow_html=True)
                    else: st.button(f"✓ {lbl}" if pvt == tgt else lbl, key=f"ps_o_{idx}", type=_pbt(tgt), on_click=_psv, args=(tgt,), use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
        with pt_h:
            hc_c1, hc_c2, hc_c3 = st.columns([3.0, 7.2, 1.8])
            with hc_c1:
                st.selectbox("대리점", ["전체 대리점","둔산","세종","목포","충주","광양","익산","여수"], key="p_hc_dealer_filter", on_change=_on_prod_dealer_filter_change, label_visibility="collapsed")
            with hc_c2:
                p_df_sel = st.session_state.get('p_hc_dealer_filter', "전체 대리점")
                h_opts = ["✨ 인원별 상세 실적 (선택하세요)"] + [f"👤 {r['dealer']} - {r['hc']}" for _, r in ph_df.iterrows() if p_df_sel=="전체 대리점" or r['dealer']==p_df_sel]
                if st.session_state['p_hc_selector'] not in h_opts: st.session_state['p_hc_selector'] = h_opts[0]
                st.selectbox("인원", h_opts, key="p_hc_selector", on_change=_poh, label_visibility="collapsed")
            with hc_c3:
                st.button("인원 해제", key="btn_clear_prod_hc", on_click=_clear_prod_emp_selection, use_container_width=True)

        cols_q = st.columns([1.6, 5.2, 5.2])
        with cols_q[0]:
            st.markdown("<div style='padding-top:26px;font-weight:900;font-size:14.5px;color:#0f172a;'>📅 기간 비교</div>", unsafe_allow_html=True)
        with cols_q[1]:
            st.markdown("<div style='color:#475569;font-size:13px;font-weight:900;margin-bottom:4px;'>⬅️ 비교 기준</div>", unsafe_allow_html=True)
            p_sp = st.selectbox("비교", p_prev_opts, index=p_prev_opts.index(st.session_state['p_prev']), key="p_prev", label_visibility="collapsed")
            if p_sp == CUSTOM_RANGE_OPT:
                dr_p1, dr_p2 = st.columns(2)
                with dr_p1:
                    st.markdown("<div style='font-size:11.5px;font-weight:800;color:#334155;margin-top:4px;'>비교 시작일</div>", unsafe_allow_html=True)
                    p_sd_in = st.date_input("비교 시작일", value=st.session_state['p_prev_start_dt'], min_value=p_min_d, max_value=p_max_d, key="p_prev_start_dt", label_visibility="collapsed")
                with dr_p2:
                    st.markdown("<div style='font-size:11.5px;font-weight:800;color:#334155;margin-top:4px;'>비교 마감일</div>", unsafe_allow_html=True)
                    p_ed_in = st.date_input("비교 마감일", value=st.session_state['p_prev_end_dt'], min_value=p_min_d, max_value=p_max_d, key="p_prev_end_dt", label_visibility="collapsed")
            else:
                p_sd_in, p_ed_in = st.session_state['p_prev_start_dt'], st.session_state['p_prev_end_dt']

        with cols_q[2]:
            st.markdown("<div style='color:#991b1b;font-size:13px;font-weight:900;margin-bottom:4px;'>➡️ 조회 기준</div>", unsafe_allow_html=True)
            p_sc = st.selectbox("조회", p_curr_opts, index=p_curr_opts.index(st.session_state['p_curr']), key="p_curr", on_change=_on_p_curr_change, label_visibility="collapsed")
            if p_sc == CUSTOM_RANGE_OPT:
                dr_c1, dr_c2 = st.columns(2)
                with dr_c1:
                    st.markdown("<div style='font-size:11.5px;font-weight:800;color:#991b1b;margin-top:4px;'>조회 시작일</div>", unsafe_allow_html=True)
                    c_sd_in = st.date_input("조회 시작일", value=st.session_state['p_curr_start_dt'], min_value=p_min_d, max_value=p_max_d, key="p_curr_start_dt", label_visibility="collapsed")
                with dr_c2:
                    st.markdown("<div style='font-size:11.5px;font-weight:800;color:#991b1b;margin-top:4px;'>조회 마감일</div>", unsafe_allow_html=True)
                    c_ed_in = st.date_input("조회 마감일", value=st.session_state['p_curr_end_dt'], min_value=p_min_d, max_value=p_max_d, key="p_curr_end_dt", label_visibility="collapsed")
            else:
                c_sd_in, c_ed_in = st.session_state['p_curr_start_dt'], st.session_state['p_curr_end_dt']

        def _rng_custom(lbl, s_dt, e_dt):
            if lbl == CUSTOM_RANGE_OPT:
                return (min(s_dt, e_dt), max(s_dt, e_dt))
            if lbl == ref_curr_mtd:
                return ref_dt.replace(day=1), ref_dt
            if lbl == "전월동일누적분":
                d = get_prev_month_date(ref_dt, 1)
                return d.replace(day=1), d
            if lbl == "전전월동일누적분":
                d = get_prev_month_date(ref_dt, 2)
                return d.replace(day=1), d
            if lbl == "전년동일누적분":
                try: d = datetime(ref_dt.year - 1, ref_dt.month, ref_dt.day).date()
                except: d = datetime(ref_dt.year - 1, ref_dt.month, ref_dt.day - 1).date()
                return d.replace(day=1), d
            if lbl in p_wk_labels:
                i = p_wk_labels.index(lbl)
                return p_wk_ranges[i][0], p_wk_ranges[i][1]
            nums = re.findall(r'\d+', str(lbl))
            if len(nums) >= 2:
                yy, mm = 2000 + int(nums[0]), int(nums[1])
                return datetime(yy, mm, 1).date(), datetime(yy, mm, calendar.monthrange(yy, mm)[1]).date()
            return ref_dt.replace(day=1), ref_dt

        ps_d, pe_d = _rng_custom(p_sp, p_sd_in, p_ed_in)
        cs_d, ce_d = _rng_custom(p_sc, c_sd_in, c_ed_in)

        p_disp = f"{ps_d.strftime('%m.%d')}~{pe_d.strftime('%m.%d')}" if p_sp == CUSTOM_RANGE_OPT else str(p_sp).replace("▪️", "").strip()
        c_disp = f"{cs_d.strftime('%m.%d')}~{ce_d.strftime('%m.%d')}" if p_sc == CUSTOM_RANGE_OPT else str(p_sc).replace("▪️", "").strip()
        is_wk_view = ("▪️" in str(p_sc)) or ("▪️" in str(p_sp))

        def _build_prev_short(curr_lbl, prev_lbl):
            c_txt = str(curr_lbl)
            p_txt = str(prev_lbl).replace("▪️", "").strip()
            if prev_lbl == CUSTOM_RANGE_OPT:
                return p_disp
            if "▪️" in c_txt:
                w_part = p_txt.split("(")[0].strip()
                d_part = p_txt.split("(")[1].replace(")", "").strip() if "(" in p_txt else ""
                return f"{w_part} {d_part}" if d_part else w_part
            if "[월마감]" in c_txt:
                m_part = p_txt.replace("📊 [월마감]", "").strip()
                return f"전월 마감({m_part})" if m_part else "전월 마감"
            if p_txt == "전월동일누적분":
                return "전월동일"
            if p_txt == "전전월동일누적분":
                return "전전월동일"
            if p_txt == "전년동일누적분":
                return "전년동일"
            return p_txt.replace("📊 [월마감]", "").strip()

        def _get_dynamic_compare_prefix():
            if "▪️" in str(p_sc) or "▪️" in str(p_sp):
                return "전주"
            return "전월"

        prev_short_lbl = _build_prev_short(c_disp, p_disp)
        dyn_cmp_lbl = _get_dynamic_compare_prefix()
        prev_card_prefix = f"전주비교({prev_short_lbl})" if is_wk_view else prev_short_lbl
        pvt = st.session_state['p_view_target']
        is_emp_selected = pvt.startswith("👤 ")

        def _flt(src, sd, ed):
            if src is None or src.empty:
                return _empty_prod_df()
            sub = src[(src['dt'] >= sd) & (src['dt'] <= ed)]
            if pvt == "충청호남팀 전체":
                return sub
            if pvt == "충청팀 통합":
                return sub[sub['dealer'].isin(REGION_MAP["충청상권"])]
            if pvt == "호남팀 통합":
                return sub[sub['dealer'].isin(REGION_MAP["호남상권"])]
            if "대리점" in pvt:
                return sub[sub['dealer'] == pvt.replace(" 대리점", "").strip()]
            return sub[sub['hc'] == pvt.replace("👤 ", "").split(" - ")[-1].strip()]

        src_active = df_ps if is_sales_mode else df_pc
        f_prev = _flt(src_active, ps_d, pe_d)
        f_curr = _flt(src_active, cs_d, ce_d)

        st.markdown(
            "<div class='section-card' style='background:#f8fafc;border:1.5px solid #cbd5e1;padding:12px 16px;'>"
            "<div style='display:flex;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:8px;'>"
            "<span style='font-size:16px;font-weight:900;color:#0f172a;'>🛋️ 8대 품목</span>"
            f"<span style='color:#1e3a8a;font-size:13.5px;font-weight:900;'>/ 조회: {c_disp}</span>"
            f"<span style='color:#065f46;font-size:13.5px;font-weight:900;'>/ 비교: {prev_short_lbl}</span></div>",
            unsafe_allow_html=True
        )

        def _select_cat1(c1_val):
            st.session_state['p_drill_c1'] = c1_val
            st.session_state['p_drill_c3'] = '전체'

        top_row_buttons = [
            ('🏠 전체 품목', '🏠 전체 품목'),
            ('수납', '수납'),
            ('붙박이장', '붙박이장'),
            ('침실침대', '침실침대'),
            ('매트리스', '매트리스'),
        ]
        bot_row_buttons = [
            ('소파', '소파'),
            ('주방(식탁·의자)', '주방(식탁·의자)'),
            ('학생방', '학생방'),
            ('서재', '서재'),
            ('기타', '기타'),
        ]

        st.markdown('<div class="prod-clean-btn">', unsafe_allow_html=True)
        c1_top_cols = st.columns(5)
        for idx_t, (btn_lbl, target_c1) in enumerate(top_row_buttons):
            with c1_top_cols[idx_t]:
                is_act_b = (st.session_state['p_drill_c1'] == target_c1)
                st.markdown(f"<div class='{'cat1-strip-active' if is_act_b else 'cat1-strip'}'></div>", unsafe_allow_html=True)
                st.button(
                    f"✓ {btn_lbl}" if is_act_b else btn_lbl,
                    key=f"p_c1_top_{idx_t}",
                    type="primary" if is_act_b else "secondary",
                    on_click=_select_cat1,
                    args=(target_c1,),
                    use_container_width=True
                )

        c1_bot_cols = st.columns(5)
        for idx_b, (btn_lbl, target_c1) in enumerate(bot_row_buttons):
            with c1_bot_cols[idx_b]:
                is_act_b = (st.session_state['p_drill_c1'] == target_c1)
                st.markdown(f"<div class='{'cat1-strip-active' if is_act_b else 'cat1-strip'}'></div>", unsafe_allow_html=True)
                st.button(
                    f"✓ {btn_lbl}" if is_act_b else btn_lbl,
                    key=f"p_c1_bot_{idx_b}",
                    type="primary" if is_act_b else "secondary",
                    on_click=_select_cat1,
                    args=(target_c1,),
                    use_container_width=True
                )
        st.markdown('</div>', unsafe_allow_html=True)

        dc1 = st.session_state['p_drill_c1']

        def _get_cat1_slice(df_src, c1_mode):
            if df_src is None or df_src.empty:
                return _empty_prod_df()
            if c1_mode == '수납':
                return df_src[df_src['cat1'] == '수납'].copy()
            if c1_mode == '붙박이장':
                return df_src[(df_src['cat1'] == '수납') & (df_src['mdiv_raw'].astype(str).str.strip() == '붙박이장')].copy()
            if c1_mode == '학생방':
                return df_src[df_src['room_raw'].astype(str).str.strip() == '자녀방'].copy()
            return df_src[df_src['cat1'] == c1_mode].copy()

        if dc1 != '🏠 전체 품목':
            c_sub_all = _get_cat1_slice(f_curr, dc1)
            p_sub_all = _get_cat1_slice(f_prev, dc1)
            u1 = pd.concat([c_sub_all, p_sub_all], ignore_index=True)

            if dc1 == '수납':
                c2_l = ['붙박이장', '옷장', '빌트인', '드레스룸']
            elif dc1 in ['매트리스', '침실침대']:
                c2_l = ['Q↑', 'SS']
            elif dc1 == '소파':
                c2_l = ['일반소파', '리클라이너']
            elif dc1 == '학생방':
                c2_l = ['책상', '의자', '침대', '기타']
            elif dc1 == '서재':
                c2_l = ['책상', '의자', '서재침대', '기타']
            else:
                c2_l = [k for k in u1.groupby('cat2')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()]

            c2_o = ['전체'] + c2_l
            if st.session_state.get('p_drill_c2', '전체') not in c2_o:
                st.session_state['p_drill_c2'] = '전체'

            n1, n2, n3 = st.columns([5.2, 3.2, 1.6])
            with n1:
                sub_l1, sub_s1 = st.columns([1.4, 4.6])
                with sub_l1:
                    st.markdown("<div class='sub-pick-lbl'>세부상품</div>", unsafe_allow_html=True)
                with sub_s1:
                    dc2 = st.selectbox("2단계 하위카테고리", c2_o, key="p_drill_c2", on_change=lambda: st.session_state.update({'p_drill_c3': '전체'}), label_visibility="collapsed")
            with n2:
                if dc2 != '전체' and dc1 in ['매트리스', '침실침대']:
                    u2 = u1[u1['cat2'] == dc2] if not u1.empty else pd.DataFrame()
                    c3_base = ['포시즌 5', '포시즌 6', '포시즌 7', '그외 매트리스'] if dc1 == '매트리스' else []
                    c3_dyn = [k for k in u2.groupby('cat3')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()] if not u2.empty else []
                    c3_o = ['전체'] + [x for x in c3_base if x in c3_dyn or dc1 == '매트리스'] + [x for x in c3_dyn if x not in c3_base]
                    if st.session_state.get('p_drill_c3', '전체') not in c3_o:
                        st.session_state['p_drill_c3'] = '전체'
                    dc3 = st.selectbox("3단계 세부라인", c3_o, key="p_drill_c3", label_visibility="collapsed")
                elif dc2 != '전체' and dc1 == '소파':
                    u2 = u1[u1['cat2'] == dc2] if not u1.empty else pd.DataFrame()
                    c3_o = ['전체'] + ([k for k in u2.groupby('cat3')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()] if not u2.empty else [])
                    if st.session_state.get('p_drill_c3', '전체') not in c3_o:
                        st.session_state['p_drill_c3'] = '전체'
                    dc3 = st.selectbox("3단계(제품선택)", c3_o, key="p_drill_c3", label_visibility="collapsed")
                else:
                    st.session_state['p_drill_c3'] = '전체'
                    dc3 = '전체'
            with n3:
                b1, b2 = st.columns(2)
                with b1:
                    st.button("↩️ 상위", on_click=lambda: st.session_state.update({'p_drill_c3': '전체'} if st.session_state['p_drill_c3'] != '전체' else ({'p_drill_c2': '전체'} if st.session_state['p_drill_c2'] != '전체' else {'p_drill_c1': '🏠 전체 품목'})), use_container_width=True)
                with b2:
                    st.button("🏠 전체", on_click=lambda: st.session_state.update({'p_drill_c1': '🏠 전체 품목', 'p_drill_c2': '전체', 'p_drill_c3': '전체'}), use_container_width=True, type="primary")

            path_txt = f"전체 품목 > {dc1}" + (f" > {dc2}" if dc2 != '전체' else "") + (f" > {dc3}" if dc3 != '전체' else "")
            st.markdown(f"<div style='font-size:13px;font-weight:900;color:#334155;margin:4px 0 2px 2px;'>📂 {path_txt}</div>", unsafe_allow_html=True)
        else:
            st.session_state['p_drill_c2'] = '전체'
            st.session_state['p_drill_c3'] = '전체'
            dc2, dc3 = '전체', '전체'

        st.markdown("</div>", unsafe_allow_html=True)

        def _slc_prod(df_x):
            if df_x is None or df_x.empty:
                return _empty_prod_df(), 0.0
            if dc1 == '🏠 전체 품목':
                out = df_x.copy()
                out['grp_key'] = out['cat1']
                return out, float(df_x['val_k'].sum())

            d1 = _get_cat1_slice(df_x, dc1)
            den = float(d1['val_k'].sum())

            if dc1 == '수납':
                if dc2 == '전체':
                    d1['grp_key'] = d1['storage_grp']
                    return d1, den
                d2 = d1[d1['storage_grp'] == dc2].copy()
                d2['grp_key'] = d2['cat2']
                return d2, den

            if dc2 == '전체':
                d1['grp_key'] = d1['cat2']
                return d1, den
            d2 = d1[d1['cat2'] == dc2].copy()
            if dc3 != '전체' and dc1 in ['매트리스', '침실침대', '소파']:
                d3 = d2[d2['cat3'] == dc3].copy()
                d3['grp_key'] = d3['cat4']
                return d3, den
            d2['grp_key'] = d2['cat3']
            return d2, den

        sp_df, den_p = _slc_prod(f_prev)
        sc_df, den_c = _slc_prod(f_curr)

        def _ag_prod(df_g):
            if df_g is None or df_g.empty:
                return pd.DataFrame(columns=['q', 'st', 'v', 'amt_only'])
            return df_g.groupby('grp_key').agg(
                q=('qty_cnt', 'sum'),
                st=('order_key', 'nunique'),
                v=('val_k', 'sum'),
                amt_only=('is_amt_only', 'all')
            )

        ap, ac = _ag_prod(sp_df), _ag_prod(sc_df)

        if dc1 == '수납' and dc2 == '전체':
            for df_a_x, df_raw_x in [(ap, f_prev), (ac, f_curr)]:
                if '옷장' in df_a_x.index and df_a_x.loc['옷장', 'q'] == 0:
                    df_a_x.loc['옷장', 'q'] = float(_count_wardrobe_body_sites(df_raw_x))

        def _amt_compare_badge(cur_v, prev_v):
            d = cur_v - prev_v
            if abs(d) < 0.05:
                return f"{dyn_cmp_lbl} -", "#475569"
            pct_s = f" ({d/abs(prev_v)*100:+.0f}%)" if abs(prev_v) > 0 else ""
            if d > 0:
                return f"{dyn_cmp_lbl} +{d:,.0f}{pct_s} ▲", "#dc2626"
            return f"{dyn_cmp_lbl} {d:,.0f}{pct_s} ▼", "#1d4ed8"

        def _cmp_str(a, b):
            d = a - b
            if abs(d) < 0.05:
                return "比 -", "#475569"
            pct_s = f" ({d/abs(b)*100:+.0f}%)" if b > 0 else ""
            if d > 0:
                return f"比 +{d:,.0f}{pct_s} ▲", "#dc2626"
            return f"比 {d:,.0f}{pct_s} ▼", "#2563eb"

        def _calc_child_room_site_avg_man(df_sub):
            if df_sub is None or df_sub.empty:
                return 0.0
            jr_only = df_sub[df_sub['room_raw'].astype(str).str.strip() == '자녀방'].copy()
            if jr_only.empty:
                return 0.0
            desk_sites = set(jr_only.loc[jr_only['is_child_room_no_aux_desk'].astype(bool), 'site_no'].dropna().astype(str).str.strip()) - {'', 'nan', 'None'}
            if not desk_sites:
                return 0.0
            site_totals_k = jr_only[jr_only['site_no'].astype(str).str.strip().isin(desk_sites)].groupby('site_no')['val_k'].sum()
            if site_totals_k.empty:
                return 0.0
            return float(site_totals_k.mean()) / 10.0

        extra_summary_rows = []
        if dc1 == '🏠 전체 품목':
            keys_show = PROD_CAT1_8
        elif dc1 == '수납' and dc2 == '전체':
            order_st = ['붙박이장', '옷장', '빌트인', '드레스룸']
            all_k = set(ac.index) | set(ap.index)
            keys_show = [x for x in order_st if x in all_k] + [x for x in all_k if x not in order_st]
        elif dc1 == '학생방' and dc2 == '전체':
            order_kd = ['책상', '의자', '침대', '기타']
            all_k = set(ac.index) | set(ap.index)
            keys_show = [x for x in order_kd if x in all_k] + [x for x in all_k if x not in order_kd]
        elif dc1 in ['매트리스', '침실침대'] and dc2 == '전체':
            all_k = set(ac.index) | set(ap.index)
            keys_show = [x for x in ['Q↑', 'SS'] if x in all_k] + [x for x in all_k if x not in ['Q↑', 'SS']]
        elif dc1 == '매트리스' and dc2 != '전체' and dc3 == '전체':
            all_k = set(ac.index) | set(ap.index)
            fs_ord = ['포시즌 5', '포시즌 6', '포시즌 7']
            keys_show = [x for x in fs_ord if x in all_k] + ([x for x in all_k if x not in fs_ord and x != '그외 매트리스']) + (['그외 매트리스'] if '그외 매트리스' in all_k else [])

            def _sum_fs(sl_d, is_fs_target):
                if sl_d is None or sl_d.empty or 'is_fourseason' not in sl_d.columns:
                    return 0.0, 0.0
                sub_f = sl_d[sl_d['is_fourseason'].astype(bool) == is_fs_target]
                return float(sub_f['qty_cnt'].sum()), float(sub_f['val_k'].sum())

            fs_pq, fs_pv = _sum_fs(f_prev[f_prev['cat1'] == '매트리스'] if not f_prev.empty else _empty_prod_df(), True)
            fs_cq, fs_cv = _sum_fs(f_curr[f_curr['cat1'] == '매트리스'] if not f_curr.empty else _empty_prod_df(), True)
            ot_pq, ot_pv = _sum_fs(f_prev[f_prev['cat1'] == '매트리스'] if not f_prev.empty else _empty_prod_df(), False)
            ot_cq, ot_cv = _sum_fs(f_curr[f_curr['cat1'] == '매트리스'] if not f_curr.empty else _empty_prod_df(), False)

            for lbl_s, pq_s, pv_s, cq_s, cv_s in [
                ("포시즌 합계", fs_pq, fs_pv, fs_cq, fs_cv),
                ("그외 매트 합계", ot_pq, ot_pv, ot_cq, ot_cv)
            ]:
                cu_s = (cv_s / (cq_s * 10.0)) if cq_s > 0 else 0.0
                csh_s = (cv_s / den_c * 100.0) if den_c > 0 else 0.0
                psh_s = (pv_s / den_p * 100.0) if den_p > 0 else 0.0
                dtg_s, _ = _cmp_str(cv_s, pv_s)
                extra_summary_rows.append({
                    'item': lbl_s, 'amt_only': False,
                    'pq': pq_s, 'pv': pv_s, 'psh': psh_s,
                    'cq': cq_s, 'cv': cv_s, 'csh': csh_s, 'cu': cu_s,
                    'diff_v': cv_s - pv_s, 'diff_tag': dtg_s, 'is_sum_row': True
                })
        else:
            keys_show = sorted(list(set(ac.index) | set(ap.index)), key=lambda k: (ac.loc[k, 'v'] if k in ac.index else 0.0), reverse=True)

        sh_lbl = "전체 대비" if dc1 == '🏠 전체 품목' else f"{dc1} 대비"

        rows_p = []
        for k in keys_show:
            pq, pv_v = (float(ap.loc[k, 'q']), float(ap.loc[k, 'v'])) if k in ap.index else (0.0, 0.0)
            cq, cst, cv_v = (float(ac.loc[k, 'q']), int(ac.loc[k, 'st']), float(ac.loc[k, 'v'])) if k in ac.index else (0.0, 0, 0.0)
            ao_flag = bool(ac.loc[k, 'amt_only']) if k in ac.index else (bool(ap.loc[k, 'amt_only']) if k in ap.index else False)

            cu = (cv_v / (cq * 10.0)) if cq > 0 else ((cv_v / (cst * 10.0)) if cst > 0 else 0.0)
            p_sh = (pv_v / den_p * 100.0) if den_p > 0 else 0.0
            c_sh = (cv_v / den_c * 100.0) if den_c > 0 else 0.0
            diff_tag, _ = _cmp_str(cv_v, pv_v)

            rows_p.append({
                'item': k, 'amt_only': ao_flag,
                'pq': pq, 'pv': pv_v, 'psh': p_sh,
                'cq': cq, 'cv': cv_v, 'csh': c_sh, 'cu': cu,
                'diff_v': cv_v - pv_v, 'diff_tag': diff_tag, 'is_sum_row': False
            })
        rows_p.extend(extra_summary_rows)
        dp_tbl = pd.DataFrame(rows_p)

        scope_curr = f_curr if dc1 == '🏠 전체 품목' else _get_cat1_slice(f_curr, dc1)
        scope_prev = f_prev if dc1 == '🏠 전체 품목' else _get_cat1_slice(f_prev, dc1)

        if dc1 == '학생방':
            cur_view_q = float(scope_curr['qty_cnt'].sum()) if not scope_curr.empty else 0.0
            cur_view_v = float(scope_curr['val_k'].sum()) if not scope_curr.empty else 0.0
            prev_view_q = float(scope_prev['qty_cnt'].sum()) if not scope_prev.empty else 0.0
            prev_view_v = float(scope_prev['val_k'].sum()) if not scope_prev.empty else 0.0
            cur_view_u = _calc_child_room_site_avg_man(f_curr)
            prev_view_u = _calc_child_room_site_avg_man(f_prev)
        else:
            cur_view_q = float(dp_tbl[~dp_tbl['is_sum_row']]['cq'].sum()) if not dp_tbl.empty else 0.0
            cur_view_v = float(dp_tbl[~dp_tbl['is_sum_row']]['cv'].sum()) if not dp_tbl.empty else 0.0
            prev_view_q = float(dp_tbl[~dp_tbl['is_sum_row']]['pq'].sum()) if not dp_tbl.empty else 0.0
            prev_view_v = float(dp_tbl[~dp_tbl['is_sum_row']]['pv'].sum()) if not dp_tbl.empty else 0.0
            cur_view_u = (cur_view_v / (cur_view_q * 10.0)) if cur_view_q > 0 else 0.0
            prev_view_u = (prev_view_v / (prev_view_q * 10.0)) if prev_view_q > 0 else 0.0

        on_v, on_q = 0.0, 0.0
        if not scope_curr.empty and 'is_on_biz' in scope_curr.columns:
            on_sub_c = scope_curr[scope_curr['is_on_biz'].astype(bool)]
            on_v = float(on_sub_c['val_k'].sum()) if not on_sub_c.empty else 0.0
            on_q = float(on_sub_c['raw_sq'].sum()) if not on_sub_c.empty else 0.0
        on_pct = (on_v / cur_view_v * 100.0) if cur_view_v > 0 else 0.0

        on_pv, on_pq = 0.0, 0.0
        if not scope_prev.empty and 'is_on_biz' in scope_prev.columns:
            on_sub_p = scope_prev[scope_prev['is_on_biz'].astype(bool)]
            on_pv = float(on_sub_p['val_k'].sum()) if not on_sub_p.empty else 0.0
            on_pq = float(on_sub_p['raw_sq'].sum()) if not on_sub_p.empty else 0.0
        on_ppct = (on_pv / prev_view_v * 100.0) if prev_view_v > 0 else 0.0

        if dc1 == '🏠 전체 품목':
            base_view_loc = f"{pvt} · 전체"
        elif dc1 == '학생방':
            base_view_loc = f"{pvt} · 자녀방 전체 {mode_kr}액" + (f" > {dc2}" if dc2 != '전체' else "") + (f" > {dc3}" if dc3 != '전체' else "")
        else:
            base_view_loc = f"{pvt} · {dc1}" + (f" > {dc2}" if dc2 != '전체' else "") + (f" > {dc3}" if dc3 != '전체' else "")

        view_loc = base_view_loc
        prev_main_lbl = f"{prev_card_prefix} · 자녀방 전체 {mode_kr}액" if dc1 == '학생방' else prev_card_prefix

        tot_diff_lbl, tot_diff_c = _amt_compare_badge(cur_view_v, prev_view_v)
        on_diff_lbl, on_diff_c = _amt_compare_badge(on_v, on_pv)

        box_left, box_right = st.columns([6.0, 6.0])
        with box_left:
            st.markdown(
                f"<div class='summary-box-curr'>"
                f"<div class='sum-main-line'><span>📦 {view_loc}:</span> "
                f"<span style='color:#fde047;font-size:17px;'>{cur_view_v:,.0f}</span> "
                f"<span style='color:#93c5fd;font-size:13px;'>({cur_view_q:,.0f}개 · 객단가 {cur_view_u:,.0f}만)</span></div>"
                f"<div class='sum-sub-line' style='color:#7dd3fc;'>"
                f"<span>└ ON {mode_kr}: <b>{on_v:,.0f}</b> (비중 {on_pct:.1f}% · {on_q:,.0f}개)</span>"
                f"</div></div>",
                unsafe_allow_html=True
            )
        with box_right:
            st.markdown(
                f"<div class='summary-box-prev'>"
                f"<div class='sum-main-line' style='color:#0f172a;'>"
                f"<span>⬅️ {prev_main_lbl} <b>{prev_view_v:,.0f}</b> ({prev_view_q:,.0f}개 · 객단가 {prev_view_u:,.0f}만)</span> "
                f"<span style='color:{tot_diff_c};font-weight:900;font-size:13px;white-space:nowrap;'>{tot_diff_lbl}</span></div>"
                f"<div class='sum-sub-line' style='color:#1e3a8a;'>"
                f"<span>┗ {prev_card_prefix} ON: <b>{on_pv:,.0f}</b> (비중 {on_ppct:.1f}% · {on_pq:,.0f}개)</span> "
                f"<span style='color:{on_diff_c};font-weight:900;font-size:13px;white-space:nowrap;'>{on_diff_lbl}</span>"
                f"</div></div>",
                unsafe_allow_html=True
            )

        if dc1 == '학생방' and not is_sales_mode:
            cr_desk_c_df = f_curr[f_curr['is_child_room_no_aux_desk'].astype(bool)] if not f_curr.empty else _empty_prod_df()
            cr_desk_p_df = f_prev[f_prev['is_child_room_no_aux_desk'].astype(bool)] if not f_prev.empty else _empty_prod_df()

            cr_desk_c = float(cr_desk_c_df['raw_sq'].sum()) if not cr_desk_c_df.empty else 0.0
            cr_desk_p = float(cr_desk_p_df['raw_sq'].sum()) if not cr_desk_p_df.empty else 0.0
            cr_sites_c = int(cr_desk_c_df.loc[cr_desk_c_df['site_no'].astype(str).str.strip() != '', 'site_no'].nunique()) if not cr_desk_c_df.empty else 0

            cr_d = cr_desk_c - cr_desk_p
            cr_pct_s = f" ({cr_d/abs(cr_desk_p)*100:+.0f}%)" if cr_desk_p > 0 else ""
            cr_diff_txt = f"比 +{cr_d:,.0f}개{cr_pct_s} ▲" if cr_d > 0.05 else (f"比 {cr_d:,.0f}개{cr_pct_s} ▼" if cr_d < -0.05 else "比 -")
            cr_diff_col = "#dc2626" if cr_d > 0.05 else ("#2563eb" if cr_d < -0.05 else "#475569")

            joy_desk_c_df = f_curr[f_curr['is_joy_desk'].astype(bool)] if not f_curr.empty else _empty_prod_df()
            joy_desk_p_df = f_prev[f_prev['is_joy_desk'].astype(bool)] if not f_prev.empty else _empty_prod_df()

            joy_s2_q_c = float(joy_desk_c_df[joy_desk_c_df['mgrp_raw'].astype(str).str.strip() == '조이 S2']['raw_sq'].sum()) if not joy_desk_c_df.empty else 0.0
            joy_sa_q_c = float(joy_desk_c_df[joy_desk_c_df['mgrp_raw'].astype(str).str.strip() == '조이A']['raw_sq'].sum()) if not joy_desk_c_df.empty else 0.0
            joy_desk_q_c = float(joy_desk_c_df['raw_sq'].sum()) if not joy_desk_c_df.empty else 0.0
            joy_desk_q_p = float(joy_desk_p_df['raw_sq'].sum()) if not joy_desk_p_df.empty else 0.0
            joy_desk_v_c = float(joy_desk_c_df['val_k'].sum()) if not joy_desk_c_df.empty else 0.0
            joy_sites_c = int(joy_desk_c_df.loc[joy_desk_c_df['site_no'].astype(str).str.strip() != '', 'site_no'].nunique()) if not joy_desk_c_df.empty else 0

            jd_q_diff = joy_desk_q_c - joy_desk_q_p
            jd_q_pct = f" ({jd_q_diff/abs(joy_desk_q_p)*100:+.0f}%)" if joy_desk_q_p > 0 else ""
            jd_q_badge = (
                f"<span style='color:#dc2626;'>+{jd_q_diff:,.0f}개{jd_q_pct} ▲</span>" if jd_q_diff > 0.05
                else (f"<span style='color:#2563eb;'>{jd_q_diff:,.0f}개{jd_q_pct} ▼</span>" if jd_q_diff < -0.05 else "<span class='wow-same'>-</span>")
            )

            jd_cols = st.columns([6.0, 6.0])
            with jd_cols[0]:
                st.markdown(
                    f"<div class='section-card' style='background:#dbeafe;border:1.5px solid #93c5fd;border-left:6px solid #1e3a8a;padding:12px 14px;min-height:74px;height:100%;display:flex;align-items:center;overflow:hidden;'>"
                    f"<div><span style='font-size:14.5px;font-weight:900;color:#0f172a;'>자녀방 책상 수량: "
                    f"<span style='color:#1d4ed8;font-size:16.5px;'>{cr_desk_c:,.0f}개</span> "
                    f"<span style='color:#0f172a;font-size:13.5px;'>(합계 현장 수 {cr_sites_c}개)</span></span> "
                    f"<span style='color:#1e3a8a;font-size:13px;font-weight:900;'>({dyn_cmp_lbl} {cr_desk_p:,.0f}개 "
                    f"<span style='color:{cr_diff_col};'>{cr_diff_txt}</span>)</span></div></div>",
                    unsafe_allow_html=True
                )
            with jd_cols[1]:
                st.markdown(
                    f"<div class='section-card' style='background:#eff6ff;border:1.5px solid #60a5fa;border-left:6px solid #2563eb;padding:12px 14px;min-height:74px;height:100%;display:flex;align-items:center;overflow:hidden;'>"
                    f"<div><div style='font-size:14px;font-weight:900;color:#1e3a8a;line-height:1.4;'>조이S2: {joy_s2_q_c:,.0f}개 + 조이 A 책상: {joy_sa_q_c:,.0f}개 "
                    f"<span style='color:#0f172a;font-size:14px;'>(합계 {joy_desk_q_c:,.0f}개 / 합계 현장 수 {joy_sites_c}개 / 계약액 {joy_desk_v_c:,.0f})</span></div>"
                    f"<div style='font-size:12.5px;font-weight:900;color:#334155;margin-top:3px;'>"
                    f"{dyn_cmp_lbl} {joy_desk_q_p:,.0f}개 比 {jd_q_badge}</div></div></div>",
                    unsafe_allow_html=True
                )

        if dc1 == '소파':
            sf_c = f_curr[f_curr['cat1'] == '소파'].copy() if not f_curr.empty else _empty_prod_df()
            sf_tot_v = float(sf_c['val_k'].sum()) if not sf_c.empty else 0.0
            norm_sf_v = float(sf_c[sf_c['cat2'] == '일반소파']['val_k'].sum()) if not sf_c.empty else 0.0
            recl_sf_v = float(sf_c[sf_c['cat2'] == '리클라이너']['val_k'].sum()) if not sf_c.empty else 0.0
            norm_sf_pct = (norm_sf_v / sf_tot_v * 100.0) if sf_tot_v > 0 else 0.0
            recl_sf_pct = (recl_sf_v / sf_tot_v * 100.0) if sf_tot_v > 0 else 0.0

            st.markdown(
                f"<div class='section-card' style='background:#e0e7ff;border:1.5px solid #a5b4fc;border-left:6px solid #4338ca;color:#0f172a;font-size:14.5px;font-weight:900;'>"
                f"🛋️ 일반소파 <b>{norm_sf_v:,.0f} ({norm_sf_pct:.1f}%)</b> · 리클라이너 <b>{recl_sf_v:,.0f} ({recl_sf_pct:.1f}%)</b></div>",
                unsafe_allow_html=True
            )

        if dc1 in ['수납', '붙박이장']:
            st_c_base = f_curr[f_curr['cat1'] == '수납'].copy() if not f_curr.empty else _empty_prod_df()
            st_p_base = f_prev[f_prev['cat1'] == '수납'].copy() if not f_prev.empty else _empty_prod_df()

            def _sg_metrics(df_s, sg_key):
                if df_s.empty:
                    return 0.0, 0.0
                sub_g = df_s[df_s['storage_grp'] == sg_key]
                q_val = float(sub_g['raw_sq'].sum())
                if sg_key == '옷장' and q_val == 0:
                    q_val = float(_count_wardrobe_body_sites(df_s))
                return q_val, float(sub_g['val_k'].sum())

            st.markdown(
                "<div style='font-size:15px;font-weight:900;color:#0f172a;margin:10px 0 6px 2px;'>"
                "📦 수납 세부 구분 (모델구분명(수납) 기준)</div>",
                unsafe_allow_html=True
            )

            sub_cards_meta = [
                ('붙박이장', '붙박이장'),
                ('옷장', '옷장'),
                ('빌트인', '빌트인'),
                ('드레스룸', '드레스룸'),
            ]
            sc_cols = st.columns(4)
            for idx_sc, (sg_key, sg_title) in enumerate(sub_cards_meta):
                cq_s, cv_s = _sg_metrics(st_c_base, sg_key)
                pq_s, pv_s = _sg_metrics(st_p_base, sg_key)
                diff_s_lbl, diff_s_col = _amt_compare_badge(cv_s, pv_s)
                with sc_cols[idx_sc]:
                    st.markdown(
                        f"<div class='sub-split-card'>"
                        f"<div style='font-size:14px;font-weight:900;color:#0f172a;margin-bottom:4px;'>• {sg_title}</div>"
                        f"<div style='font-size:15.5px;font-weight:900;color:#1d4ed8;'>{cq_s:,.0f}개 / <span style='color:#0f172a;'>{cv_s:,.0f}</span></div>"
                        f"<div style='font-size:12px;font-weight:900;color:#1e3a8a;margin-top:4px;'>({prev_short_lbl} {pq_s:,.0f}개/{pv_s:,.0f})</div>"
                        f"<div style='font-size:12px;font-weight:900;color:{diff_s_col};margin-top:2px;'>{diff_s_lbl}</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

            if dc1 == '붙박이장':
                b_curr = st_c_base[st_c_base['mdiv_raw'].astype(str).str.strip() == '붙박이장'].copy()
                b_prev = st_p_base[st_p_base['mdiv_raw'].astype(str).str.strip() == '붙박이장'].copy()
                b_tot_q = float(b_curr['raw_sq'].sum()) if not b_curr.empty else 0.0
                bp_tot_q = float(b_prev['raw_sq'].sum()) if not b_prev.empty else 0.0
                b_tot_v = float(b_curr['val_k'].sum()) if not b_curr.empty else 0.0

                cg = _x_first_closet_group_qty_val(b_curr)
                pg = _x_first_closet_group_qty_val(b_prev)

                sg_q, sg_v = cg['SIG']['q'], cg['SIG']['v']
                bas_q, bas_v = cg['BASIC']['q'], cg['BASIC']['v']
                ml_q, ml_v = cg['MILAN']['q'], cg['MILAN']['v']
                oth_q, oth_v = cg['OTHER']['q'], cg['OTHER']['v']

                sg_pct = (sg_q / b_tot_q * 100.0) if b_tot_q > 0 else 0.0
                bas_pct = (bas_q / b_tot_q * 100.0) if b_tot_q > 0 else 0.0
                ml_pct = (ml_q / b_tot_q * 100.0) if b_tot_q > 0 else 0.0
                oth_pct = (oth_q / b_tot_q * 100.0) if b_tot_q > 0 else 0.0

                sg_p_pct = (pg['SIG']['q'] / bp_tot_q * 100.0) if bp_tot_q > 0 else 0.0
                q_diff_sg = sg_q - pg['SIG']['q']
                q_diff_col = "#dc2626" if q_diff_sg > 0.05 else ("#1d4ed8" if q_diff_sg < -0.05 else "#475569")
                q_diff_lbl = f"{dyn_cmp_lbl} +{q_diff_sg:,.0f}개 ▲" if q_diff_sg > 0.05 else (f"{dyn_cmp_lbl} {q_diff_sg:,.0f}개 ▼" if q_diff_sg < -0.05 else f"{dyn_cmp_lbl} -")

                st.markdown(
                    "<div style='font-size:15px;font-weight:900;color:#0f172a;margin:12px 0 6px 2px;'>"
                    "🗄️ 붙박이장 비중 (세트수량 기준 · 시그니처·베이직·밀란·기타)</div>",
                    unsafe_allow_html=True
                )

                bc1, bc2 = st.columns([5.8, 6.2])
                with bc1:
                    st.markdown(
                        f"<div class='section-card' style='background:#dbeafe;border:1.5px solid #60a5fa;border-left:6px solid #1d4ed8;color:#0f172a;min-height:124px;height:100%;display:flex;flex-direction:column;justify-content:center;white-space:normal;'>"
                        f"<div style='font-size:14.5px;font-weight:900;color:#1e3a8a;'>★ 시그니처 붙박이장 비중 (수량 기준)</div>"
                        f"<div style='font-size:18px;font-weight:900;color:#1d4ed8;margin-top:5px;'>{sg_pct:.1f}% "
                        f"<span style='font-size:13.5px;color:#0f172a;'>({sg_q:,.0f}개 / {b_tot_q:,.0f}개 · {mode_kr}액 {sg_v:,.0f}/{b_tot_v:,.0f})</span></div>"
                        f"<div style='font-size:12.5px;font-weight:900;color:#1e3a8a;margin-top:5px;'>"
                        f"{prev_short_lbl} {sg_p_pct:.1f}% ({pg['SIG']['q']:,.0f}개) · <span style='color:{q_diff_col};'>{q_diff_lbl}</span></div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )
                with bc2:
                    st.markdown(
                        f"<div class='section-card' style='background:#e0f2fe;border:1.5px solid #7dd3fc;border-left:6px solid #0284c7;color:#0f172a;font-size:13.5px;font-weight:900;line-height:1.7;min-height:124px;height:100%;display:flex;flex-direction:column;justify-content:center;white-space:normal;'>"
                        f"<div>• <b>베이직(도어포함)</b>: <b>{bas_q:,.0f}개</b> (<b>{bas_pct:.1f}%</b>) · {mode_kr}액 {bas_v:,.0f}</div>"
                        f"<div>• <b>밀란</b>: <b>{ml_q:,.0f}개</b> (<b>{ml_pct:.1f}%</b>) · {mode_kr}액 {ml_v:,.0f}</div>"
                        f"<div>• <b>기타(일반·미분류)</b>: <b>{oth_q:,.0f}개</b> (<b>{oth_pct:.1f}%</b>) · {mode_kr}액 {oth_v:,.0f}</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

        if dc1 == '매트리스':
            m_curr_sub = f_curr[f_curr['cat1'] == '매트리스'] if not f_curr.empty else _empty_prod_df()
            fs567_c = m_curr_sub[m_curr_sub['is_fs_567'].astype(bool)] if not m_curr_sub.empty else _empty_prod_df()
            fs567_q = float(fs567_c['qty_cnt'].sum()) if not fs567_c.empty else 0.0
            fs567_v = float(fs567_c['val_k'].sum()) if not fs567_c.empty else 0.0

            def _calc_q_combo_rate(df_src):
                if df_src is None or df_src.empty:
                    return 0.0, 0.0, 0.0
                bed_q_ord = df_src[df_src['is_bed_q_up'].astype(bool)].groupby('site_no')['qty_cnt'].sum()
                matt_q_ord = df_src[df_src['is_matt_q_up'].astype(bool)].groupby('site_no')['qty_cnt'].sum()
                tot_b_q = float(bed_q_ord.sum()) if not bed_q_ord.empty else 0.0
                sites_with_mq = set(matt_q_ord[matt_q_ord > 0].index) if not matt_q_ord.empty else set()
                matched_b_q = float(bed_q_ord[bed_q_ord.index.isin(sites_with_mq)].sum()) if not bed_q_ord.empty else 0.0
                pct_r = (matched_b_q / tot_b_q * 100.0) if tot_b_q > 0 else 0.0
                return pct_r, matched_b_q, tot_b_q

            def _calc_ss_combo_rate(df_src):
                if df_src is None or df_src.empty:
                    return 0.0, 0.0, 0.0
                in_s = df_src['iname_raw'].astype(str).str.strip()
                bed_ss_ord = df_src[in_s.isin(['침실침대 SS', '서재침대 SS', '자녀방침대 SS'])].groupby('site_no')['raw_sq'].sum()
                matt_ss_ord = df_src[in_s == '침실매트리스 SS'].groupby('site_no')['raw_sq'].sum()
                tot_bss_q = float(bed_ss_ord.sum()) if not bed_ss_ord.empty else 0.0
                sites_with_mss = set(matt_ss_ord[matt_ss_ord > 0].index) if not matt_ss_ord.empty else set()
                matched_bss_q = float(bed_ss_ord[bed_ss_ord.index.isin(sites_with_mss)].sum()) if not bed_ss_ord.empty else 0.0
                pct_r = (matched_bss_q / tot_bss_q * 100.0) if tot_bss_q > 0 else 0.0
                return pct_r, matched_bss_q, tot_bss_q

            c_q_pct, c_q_mat, c_q_tot = _calc_q_combo_rate(f_curr)
            p_q_pct, _, _ = _calc_q_combo_rate(f_prev)
            c_ss_pct, c_ss_mat, c_ss_tot = _calc_ss_combo_rate(f_curr)
            p_ss_pct, _, _ = _calc_ss_combo_rate(f_prev)

            st.markdown(
                f"<div class='section-card' style='background:#dcfce7;border:1.5px solid #86efac;border-left:6px solid #16a34a;color:#0f172a;font-size:14px;font-weight:900;line-height:1.55;'>"
                f"포시즌 5·6·7: <span style='color:#15803d;'>{fs567_v:,.0f} ({fs567_q:,.0f}개)</span> · "
                f"침대+매트(Q↑) PKG율: <span style='color:#15803d;font-size:15.5px;'>{c_q_pct:.1f}%</span> "
                f"<span style='color:#334155;'>({c_q_mat:,.0f}/{c_q_tot:,.0f}개 · {prev_short_lbl} {p_q_pct:.1f}%)</span> · "
                f"침대+매트(SS) PKG율: <span style='color:#0369a1;font-size:15.5px;'>{c_ss_pct:.1f}%</span> "
                f"<span style='color:#334155;'>({c_ss_mat:,.0f}/{c_ss_tot:,.0f}개 · {prev_short_lbl} {p_ss_pct:.1f}%)</span></div>",
                unsafe_allow_html=True
            )

        def _render_standard_chart_and_table():
            def _diff_txt_and_color(a, b):
                d = a - b
                if abs(d) < 0.05:
                    return "比 -", "#475569"
                pct_s = f" ({d/abs(b)*100:+.0f}%)" if b > 0 else ""
                if d > 0:
                    return f"比 +{d:,.0f}{pct_s} ▲", "#dc2626"
                return f"比 {d:,.0f}{pct_s} ▼", "#2563eb"

            if not dp_tbl.empty and (dp_tbl['cv'].sum() != 0 or dp_tbl['pv'].sum() != 0):
                plot_p = dp_tbl[~dp_tbl['is_sum_row']].head(10).copy()
                if plot_p.empty:
                    plot_p = dp_tbl.head(10).copy()

                mx_v = max(plot_p['pv'].max(), plot_p['cv'].max(), 1.0)
                mn_v = min(plot_p['pv'].min(), plot_p['cv'].min(), 0.0)

                if dc1 == '🏠 전체 품목':
                    curr_hovers, curr_annots = [], []
                    for _, pr_row in plot_p.iterrows():
                        dt_str, dt_col = _diff_txt_and_color(pr_row['cv'], pr_row['pv'])
                        q_str = "-" if pr_row['amt_only'] else f"{pr_row['cq']:,.0f}개"
                        pq_str = "-" if pr_row['amt_only'] else f"{pr_row['pq']:,.0f}개"
                        u_str = "-" if pr_row['amt_only'] else f"{pr_row['cu']:,.0f}만"
                        curr_hovers.append(
                            f"<b>{pr_row['item']}</b><br>"
                            f"조회({c_disp}): <b>{pr_row['cv']:,.0f}</b> ({pr_row['csh']:.1f}% · {q_str} · 객단가 {u_str})<br>"
                            f"{prev_short_lbl}: <b>{pr_row['pv']:,.0f}</b> ({pr_row['psh']:.1f}% · {pq_str})<br>"
                            f"<span style='color:{dt_col};'><b>{dt_str}</b></span>"
                        )
                        curr_annots.append((dt_str, dt_col))

                    fig_p = go.Figure()
                    fig_p.add_trace(go.Bar(
                        name=f"{prev_short_lbl}",
                        x=[f"<b>{x}</b>" for x in plot_p['item']],
                        y=plot_p['pv'],
                        marker_color='#94a3b8',
                        text=[f"<b>{v:,.0f}</b><br>{sh:.1f}%·{'-' if ao else f'{q:,.0f}개'}" if v != 0 else "" for v, sh, q, ao in zip(plot_p['pv'], plot_p['psh'], plot_p['pq'], plot_p['amt_only'])],
                        textposition='outside', cliponaxis=False,
                        textfont=dict(size=12.5, color='#1e293b'),
                        hoverinfo='skip'
                    ))
                    fig_p.add_trace(go.Bar(
                        name=f"조회 ({c_disp})",
                        x=[f"<b>{x}</b>" for x in plot_p['item']],
                        y=plot_p['cv'],
                        marker_color='#2563eb' if not is_sales_mode else '#059669',
                        text=[f"<b>{v:,.0f}</b><br>{sh:.1f}%·{'-' if ao else f'{q:,.0f}개'}" if v != 0 else "0개" for v, sh, q, ao in zip(plot_p['cv'], plot_p['csh'], plot_p['cq'], plot_p['amt_only'])],
                        textposition='outside', cliponaxis=False,
                        textfont=dict(size=13, color='#0f172a'),
                        hovertext=curr_hovers,
                        hovertemplate="%{hovertext}<extra></extra>"
                    ))
                    for idx_x, x_lbl in enumerate(plot_p['item']):
                        dt_s, dt_c = curr_annots[idx_x]
                        top_y = max(float(plot_p['pv'].iloc[idx_x]), float(plot_p['cv'].iloc[idx_x]), 0.0)
                        fig_p.add_annotation(
                            x=f"<b>{x_lbl}</b>",
                            y=top_y + mx_v * 0.14,
                            text=f"<span style='color:{dt_c};font-size:12px;font-weight:900;'>{dt_s}</span>",
                            showarrow=False, yshift=6
                        )
                    fig_p.update_layout(
                        title=dict(text=f"<b>8대 품목 {mode_kr} 비교 ({sh_lbl} %)</b>", font=dict(size=16, color='#0f172a')),
                        barmode='group', bargap=0.22, bargroupgap=0.08,
                        height=530,
                        margin=dict(l=25, r=25, t=95, b=45),
                        plot_bgcolor='white',
                        hoverlabel=dict(font=dict(size=14, family='Noto Sans KR'), bgcolor='#ffffff', bordercolor='#1e293b'),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=12.5)),
                        xaxis=dict(tickfont=dict(size=13.5, color='#0f172a'), showgrid=False),
                        yaxis=dict(range=[mn_v * 1.2 if mn_v < 0 else 0, mx_v * 1.48], gridcolor='#f1f5f9', tickfont=dict(size=12))
                    )
                else:
                    if dc1 == '침실침대' and dc2 == '전체':
                        order_map = {'Q↑': 0, 'SS': 1}
                        plot_p = plot_p.copy()
                        plot_p['_ord'] = plot_p['item'].map(lambda x: order_map.get(str(x).strip(), 99))
                        plot_p = plot_p.sort_values(['_ord', 'cv'], ascending=[True, False]).drop(columns=['_ord'])
                        plot_h = plot_p.iloc[::-1]
                    else:
                        plot_h = plot_p.iloc[::-1]

                    h_hovers = []
                    for _, pr_row in plot_h.iterrows():
                        dt_str, dt_col = _diff_txt_and_color(pr_row['cv'], pr_row['pv'])
                        q_str = "-" if pr_row['amt_only'] else f"{pr_row['cq']:,.0f}개"
                        pq_str = "-" if pr_row['amt_only'] else f"{pr_row['pq']:,.0f}개"
                        u_str = "-" if pr_row['amt_only'] else f"{pr_row['cu']:,.0f}만"
                        h_hovers.append(
                            f"<b>{pr_row['item']}</b><br>"
                            f"조회({c_disp}): <b>{pr_row['cv']:,.0f}</b> ({pr_row['csh']:.1f}% · {q_str} · 객단가 {u_str})<br>"
                            f"{prev_short_lbl}: <b>{pr_row['pv']:,.0f}</b> ({pr_row['psh']:.1f}% · {pq_str})<br>"
                            f"<span style='color:{dt_col};'><b>{dt_str}</b></span>"
                        )
                    fig_p = go.Figure()
                    fig_p.add_trace(go.Bar(
                        name=f"{prev_short_lbl}",
                        y=[f"<b>{x}</b>" for x in plot_h['item']],
                        x=plot_h['pv'],
                        orientation='h',
                        marker_color='#94a3b8',
                        text=[f"<b>{v:,.0f} ({sh:.1f}%·{'-' if ao else f'{q:,.0f}개'})</b>" if v != 0 else "" for v, sh, q, ao in zip(plot_h['pv'], plot_h['psh'], plot_h['pq'], plot_h['amt_only'])],
                        textposition='outside', cliponaxis=False,
                        textfont=dict(size=12.5, color='#1e293b'),
                        hoverinfo='skip'
                    ))
                    fig_p.add_trace(go.Bar(
                        name=f"조회 ({c_disp})",
                        y=[f"<b>{x}</b>" for x in plot_h['item']],
                        x=plot_h['cv'],
                        orientation='h',
                        marker_color='#2563eb' if not is_sales_mode else '#059669',
                        text=[
                            f"<b>{v:,.0f} ({sh:.1f}%·{'-' if ao else f'{q:,.0f}개'})</b> <span style='color:{_diff_txt_and_color(v, pv_x)[1]};'>[{_diff_txt_and_color(v, pv_x)[0]}]</span>" if v != 0 else "0개"
                            for v, pv_x, sh, q, ao in zip(plot_h['cv'], plot_h['pv'], plot_h['csh'], plot_h['cq'], plot_h['amt_only'])
                        ],
                        textposition='outside', cliponaxis=False,
                        textfont=dict(size=13, color='#0f172a'),
                        hovertext=h_hovers,
                        hovertemplate="%{hovertext}<extra></extra>"
                    ))
                    fig_p.update_layout(
                        title=dict(text=f"<b>{mode_kr} 비교 ({sh_lbl} %)</b>", font=dict(size=16, color='#0f172a')),
                        barmode='group', bargap=0.22, bargroupgap=0.08,
                        height=max(420, 120 + len(plot_h) * 48),
                        margin=dict(l=15, r=285, t=54, b=28),
                        plot_bgcolor='white',
                        hoverlabel=dict(font=dict(size=14, family='Noto Sans KR'), bgcolor='#ffffff', bordercolor='#1e293b'),
                        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=12.5)),
                        xaxis=dict(range=[mn_v * 1.2 if mn_v < 0 else 0, mx_v * 1.72], gridcolor='#f1f5f9', tickfont=dict(size=12)),
                        yaxis=dict(tickfont=dict(size=13.5, color='#0f172a'))
                    )

                st.plotly_chart(fig_p, use_container_width=True)

                st.markdown(f"<div style='font-size:17.5px;font-weight:900;color:#0f172a;margin:8px 0 4px 0;'>📋 {mode_kr} 상세 비교표</div>", unsafe_allow_html=True)

                def _dfm_p(a, b):
                    d = a - b
                    if abs(d) < 0.05:
                        return "<span class='wow-same'>-</span>"
                    pct_s = f" ({d/abs(b)*100:+.0f}%)" if b > 0 else ""
                    if d > 0:
                        return f"<span style='color:#dc2626;font-weight:900;'>+{d:,.0f}{pct_s} ▲</span>"
                    return f"<span style='color:#2563eb;font-weight:900;'>{d:,.0f}{pct_s} ▼</span>"

                th = [
                    "<div class='vdt-table-container' style='max-height:58vh;'><table class='wow-table'><thead>",
                    f"<tr style='background:#0f172a;color:white;'><th rowspan='2' style='width:20%;border-right:2px solid #94a3b8;'>품목 / 모델<br><span style='font-size:11px;color:#fde047;'>({sh_lbl})</span></th>",
                    f"<th colspan='3' style='background:#475569;border-right:2px solid #94a3b8;'>⬅️ {prev_short_lbl}</th>",
                    f"<th colspan='3' style='background:{'#166534' if not is_sales_mode else '#065f46'};border-right:2px solid #94a3b8;'>➡️ 조회 ({c_disp})</th>",
                    "<th colspan='3' style='width:29%;background:#854d0e;'>📊 비교</th></tr>",
                    "<tr>",
                    "<th class='sub-th' style='width:6.5%;'>수량</th><th class='sub-th' style='width:8%;'>금액</th><th class='sub-th' style='width:6.5%;border-right:2px solid #94a3b8;'>비중</th>",
                    "<th class='sub-th' style='width:6.5%;background:#15803d;color:#ffffff;'>수량</th><th class='sub-th' style='width:8%;background:#15803d;color:#ffffff;'>금액</th><th class='sub-th' style='width:6.5%;background:#15803d;color:#ffffff;border-right:2px solid #94a3b8;'>비중</th>",
                    "<th class='sub-th' style='width:12%;background:#a16207;color:#ffffff;'>금액 比</th><th class='sub-th' style='width:9%;background:#a16207;color:#ffffff;'>수량 比</th><th class='sub-th' style='width:8%;background:#a16207;color:#ffffff;'>객단가</th>",
                    "</tr></thead><tbody>"
                ]
                for _, r in dp_tbl.iterrows():
                    is_sr = bool(r.get('is_sum_row', False))
                    tr_bg = "background:#fef9c3;border-top:2px solid #ca8a04;" if is_sr else ""
                    pq_s = "-" if r['amt_only'] else f"<b>{r['pq']:,.0f}개</b>"
                    cq_s = "-" if r['amt_only'] else f"<span style='color:#15803d;font-weight:900;'>{r['cq']:,.0f}개</span>"
                    q_diff = r['cq'] - r['pq']
                    qdiff_s = "-" if r['amt_only'] else (f"<span style='color:#dc2626;'>{q_diff:+,.0f}개 ▲</span>" if q_diff > 0.05 else (f"<span style='color:#2563eb;'>{q_diff:+,.0f}개 ▼</span>" if q_diff < -0.05 else "-"))
                    u_s = "-" if r['amt_only'] else f"<b style='color:#0f172a;'>{r['cu']:,.0f}만</b>"
                    th.append(
                        f"<tr style='{tr_bg}'>"
                        f"<td style='text-align:left;padding:5px 7px;font-weight:900;color:#0f172a;border-right:2px solid #94a3b8;'>{r['item']}</td>"
                        f"<td class='sub-td' style='text-align:center;'>{pq_s}</td>"
                        f"<td class='sub-td' style='text-align:right;padding-right:5px;color:#0f172a;font-weight:900;'>{r['pv']:,.0f}</td>"
                        f"<td class='sub-td' style='text-align:center;border-right:2px solid #94a3b8;color:#0f172a;'><b>{r['psh']:.1f}%</b></td>"
                        f"<td class='curr-td' style='text-align:center;'>{cq_s}</td>"
                        f"<td class='curr-td' style='text-align:right;padding-right:5px;font-weight:900;color:#0f172a;'>{r['cv']:,.0f}</td>"
                        f"<td class='curr-td' style='text-align:center;border-right:2px solid #94a3b8;'><span style='color:#b91c1c;font-weight:900;'>{r['csh']:.1f}%</span></td>"
                        f"<td class='cmp-td' style='text-align:center;'>{_dfm_p(r['cv'], r['pv'])}</td>"
                        f"<td class='cmp-td' style='text-align:center;font-weight:900;'>{qdiff_s}</td>"
                        f"<td class='cmp-td' style='text-align:center;'>{u_s}</td>"
                        "</tr>"
                    )
                th.append("</tbody></table></div>")
                st.markdown("".join(th), unsafe_allow_html=True)
            else:
                st.warning(f"선택하신 조건에 해당하는 상품 {mode_kr} 실적이 없습니다.")

        def _build_joy_detail_breakdown(df_sub):
            if df_sub is None or df_sub.empty:
                base_empty = _empty_prod_df()
                return base_empty, base_empty, base_empty, 0.0, 0.0, 0.0, pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

            d_jr = df_sub[df_sub['is_child_room_no_aux_desk'].astype(bool)].copy()
            s2_df = d_jr[d_jr['mgrp_raw'].astype(str).str.strip() == '조이 S2'].copy()
            sa_df = d_jr[d_jr['mgrp_raw'].astype(str).str.strip() == '조이A'].copy()
            tio_df = d_jr[d_jr['is_tio_desk'].astype(bool)].copy() if 'is_tio_desk' in d_jr.columns else _empty_prod_df()

            s2_tot_v = float(s2_df['val_k'].sum()) if not s2_df.empty else 0.0
            sa_tot_v = float(sa_df['val_k'].sum()) if not sa_df.empty else 0.0
            tio_tot_v = float(tio_df['val_k'].sum()) if not tio_df.empty else 0.0

            def _row_stat(sub_x, label_name, top_cat_v, is_sub=False):
                q_val = float(sub_x['raw_sq'].sum()) if not sub_x.empty else 0.0
                v_val = float(sub_x['val_k'].sum()) if not sub_x.empty else 0.0
                pct_val = (v_val / top_cat_v * 100.0) if top_cat_v > 0 else 0.0
                return {
                    '구분': label_name,
                    'is_sub': is_sub,
                    '세트수량': q_val,
                    '계약액': v_val,
                    '상위모델_계약액_비중': pct_val
                }

            p_s2 = s2_df['pname_raw'].astype(str)
            i_s2 = s2_df['iname_raw'].astype(str) if 'iname_raw' in s2_df.columns else pd.Series('', index=s2_df.index)

            is_s2_motion = p_s2.str.contains('모션', na=False)
            is_s2_lite_magic = (~is_s2_motion) & p_s2.str.contains('매직', na=False) & p_s2.str.contains(r'LITE|라이트', case=False, na=False)
            is_s2_magic = (~is_s2_motion) & (~is_s2_lite_magic) & p_s2.str.contains('매직', na=False)
            is_s2_func = is_s2_magic | is_s2_lite_magic

            is_s2_single = (~is_s2_motion) & (~is_s2_func) & (p_s2.str.contains('단독책상', na=False) | i_s2.str.contains('단독책상', na=False))
            is_s2_straight = (~is_s2_motion) & (~is_s2_func) & (~is_s2_single)

            s2_rows = [
                _row_stat(s2_df, '조이S2 전체', s2_tot_v, is_sub=False),
                _row_stat(s2_df[is_s2_motion], '모션', s2_tot_v, is_sub=False),
                _row_stat(s2_df[is_s2_single | is_s2_straight], '일반', s2_tot_v, is_sub=False),
                _row_stat(s2_df[is_s2_single], '└ 단독', s2_tot_v, is_sub=True),
                _row_stat(s2_df[is_s2_straight], '└ 일자', s2_tot_v, is_sub=True),
                _row_stat(s2_df[is_s2_func], '기능형', s2_tot_v, is_sub=False),
                _row_stat(s2_df[is_s2_magic], '└ 매직', s2_tot_v, is_sub=True),
                _row_stat(s2_df[is_s2_lite_magic], '└ LITE매직', s2_tot_v, is_sub=True),
            ]

            p_sa = sa_df['pname_raw'].astype(str)
            is_sa_motion = p_sa.str.contains('모션', na=False)

            sa_rows = [
                _row_stat(sa_df, '조이A 전체', sa_tot_v, is_sub=False),
                _row_stat(sa_df[is_sa_motion], '모션', sa_tot_v, is_sub=False),
                _row_stat(sa_df[~is_sa_motion], '일반', sa_tot_v, is_sub=False),
            ]

            p_tio = tio_df['pname_raw'].astype(str) if not tio_df.empty else pd.Series([], dtype=str)
            is_tio_motion = p_tio.str.contains('모션', na=False) if not tio_df.empty else pd.Series([], dtype=bool)
            tio_rows = [
                _row_stat(tio_df, '티오2 6000 전체', tio_tot_v, is_sub=False),
                _row_stat(tio_df[is_tio_motion] if not tio_df.empty else _empty_prod_df(), '모션', tio_tot_v, is_sub=False),
                _row_stat(tio_df[~is_tio_motion] if not tio_df.empty else _empty_prod_df(), '일반', tio_tot_v, is_sub=False),
            ]

            return s2_df, sa_df, tio_df, s2_tot_v, sa_tot_v, tio_tot_v, pd.DataFrame(s2_rows), pd.DataFrame(sa_rows), pd.DataFrame(tio_rows)

        def _render_joy_compare_table(df_curr_b, df_prev_b, title_txt, header_bg):
            st.markdown(f"<div style='font-size:15.5px;font-weight:900;color:#0f172a;margin:6px 0 6px 0;'>{title_txt}</div>", unsafe_allow_html=True)
            if df_curr_b.empty and df_prev_b.empty:
                st.info("해당 조건의 자녀방 책상 실적이 없습니다.")
                return

            p_map = {}
            if not df_prev_b.empty:
                for _, pr in df_prev_b.iterrows():
                    p_map[pr['구분']] = (float(pr['세트수량']), float(pr['계약액']), float(pr['상위모델_계약액_비중']))

            html_parts = [
                "<div class='vdt-table-container' style='max-height:50vh;'><table class='wow-table'><thead>",
                f"<tr style='background:{header_bg};color:white;'>"
                "<th rowspan='2' style='width:24%;border-right:2px solid #94a3b8;'>형태 구분</th>"
                f"<th colspan='3' style='background:#475569;border-right:2px solid #94a3b8;'>⬅️ {prev_short_lbl}</th>"
                f"<th colspan='3' style='background:#166534;border-right:2px solid #94a3b8;'>➡️ 조회 ({c_disp})</th>"
                "<th colspan='2' style='background:#854d0e;'>📊 비교</th></tr>",
                "<tr>"
                "<th class='sub-th'>수량</th><th class='sub-th'>계약액</th><th class='sub-th' style='border-right:2px solid #94a3b8;'>비중</th>"
                "<th class='sub-th' style='background:#15803d;color:#ffffff;'>수량</th><th class='sub-th' style='background:#15803d;color:#ffffff;'>계약액</th><th class='sub-th' style='background:#15803d;color:#ffffff;border-right:2px solid #94a3b8;'>비중</th>"
                "<th class='sub-th' style='background:#a16207;color:#ffffff;'>금액 比</th><th class='sub-th' style='background:#a16207;color:#ffffff;'>비중 比</th>"
                "</tr></thead><tbody>"
            ]

            for _, cr in df_curr_b.iterrows():
                g_name = cr['구분']
                is_top_tot = str(g_name).endswith('전체')
                is_sub_r = bool(cr['is_sub'])
                row_bg = "background:#fef9c3;border-bottom:2px solid #eab308;" if is_top_tot else ("background:#f8fafc;" if is_sub_r else "background:#ffffff;")
                name_style = "text-align:left;padding:5px 8px;font-weight:900;color:#0f172a;" + ("padding-left:20px;color:#334155;" if is_sub_r else "")

                cq_v = float(cr['세트수량'])
                cv_v = float(cr['계약액'])
                cp_v = 100.0 if (is_top_tot and cv_v > 0) else float(cr['상위모델_계약액_비중'])

                pq_v, pv_v, pp_v = p_map.get(g_name, (0.0, 0.0, 0.0))
                if is_top_tot and pv_v > 0:
                    pp_v = 100.0

                v_diff = cv_v - pv_v
                v_pct_s = f" ({v_diff/abs(pv_v)*100:+.0f}%)" if pv_v > 0 else ""
                v_diff_s = (
                    f"<span style='color:#dc2626;'>+{v_diff:,.0f}{v_pct_s} ▲</span>" if v_diff > 0.05
                    else (f"<span style='color:#2563eb;'>{v_diff:,.0f}{v_pct_s} ▼</span>" if v_diff < -0.05 else "<span class='wow-same'>-</span>")
                )
                p_diff = cp_v - pp_v
                p_diff_s = (
                    f"<span style='color:#dc2626;'>{p_diff:+.1f}%p ▲</span>" if p_diff > 0.05
                    else (f"<span style='color:#2563eb;'>{p_diff:+.1f}%p ▼</span>" if p_diff < -0.05 else "<span class='wow-same'>-</span>")
                )

                html_parts.append(
                    f"<tr style='{row_bg}'>"
                    f"<td style='{name_style}'>{g_name}</td>"
                    f"<td class='sub-td' style='text-align:center;'>{pq_v:,.0f}개</td>"
                    f"<td class='sub-td' style='text-align:right;padding-right:6px;'>{pv_v:,.0f}</td>"
                    f"<td class='sub-td' style='text-align:center;border-right:2px solid #94a3b8;'>{pp_v:.1f}%</td>"
                    f"<td class='curr-td' style='text-align:center;color:#15803d;'>{cq_v:,.0f}개</td>"
                    f"<td class='curr-td' style='text-align:right;padding-right:6px;color:#0f172a;'>{cv_v:,.0f}</td>"
                    f"<td class='curr-td' style='text-align:center;border-right:2px solid #94a3b8;color:#b91c1c;'>{cp_v:.1f}%</td>"
                    f"<td class='cmp-td' style='text-align:center;'>{v_diff_s}</td>"
                    f"<td class='cmp-td' style='text-align:center;'>{p_diff_s}</td>"
                    "</tr>"
                )
            html_parts.append("</tbody></table></div>")
            st.markdown("".join(html_parts), unsafe_allow_html=True)

        def _clean_bed_model_name(raw_mg):
            s = re.sub(r'\s*침실\s*$', '', str(raw_mg or '').strip()).strip()
            return s if s else '기타 침대'

        def _fmt_diff_cnt_pct(cur_n, prev_n):
            d_n = cur_n - prev_n
            pct_s = f" ({d_n/abs(prev_n)*100:+.0f}%)" if prev_n > 0 else ""
            if d_n > 0:
                return f"比 +{d_n:,}{pct_s} ▲"
            if d_n < 0:
                return f"比 {d_n:,}{pct_s} ▼"
            return "比 -"

        def _build_child_pkg_analytics(df_sub):
            empty_out = {
                'bed_models': pd.DataFrame(columns=['모델명', '세트수량', '계약액']),
                'bed_details': pd.DataFrame(columns=['모델명', '세트모델명', '상품명', '세트수량', '계약액']),
                'ss_matt_kinds': pd.DataFrame(columns=['매트리스종류', '수량', '계약액']),
                'ss_matt_details': pd.DataFrame(columns=['매트리스종류', '세트모델명', '상품명', '수량', '계약액']),
                'n_joy_sites': 0,
                'n_all_desk_sites': 0,
                'n_jr_bed_ss_sites': 0,
                'n_all_bed_ss_sites': 0,
                'n_mss_sites': 0,
                'jr_matt_tot_qty': 0.0,
                'jr_matt_ss_pct': 0.0,
                'c1_joy_pkg_pct': 0.0, 'c1_joy_num': 0,
                'c1_all_pkg_pct': 0.0, 'c1_all_num': 0,
                'c2_joy_pkg_pct': 0.0, 'c2_joy_num': 0,
                'c2_all_pkg_pct': 0.0, 'c2_all_num': 0,
                'c3_joy_pkg_pct': 0.0, 'c3_joy_num': 0,
                'c3_all_pkg_pct': 0.0, 'c3_all_num': 0,
                'c3_ssall_pkg_pct': 0.0, 'c3_ssall_num': 0,
                'c4_jr_pkg_pct': 0.0, 'c4_jr_num': 0,
                'c4_ssall_pkg_pct': 0.0, 'c4_ssall_num': 0,
                'light_qty': 0.0,
                'light_joy_num': 0, 'light_joy_pkg_pct': 0.0,
                'light_all_num': 0, 'light_all_pkg_pct': 0.0,
                'book_qty': 0.0,
                'book_joy_num': 0, 'book_joy_pkg_pct': 0.0,
                'book_all_num': 0, 'book_all_pkg_pct': 0.0,
                'chair_qty': 0.0,
                'chair_joy_num': 0, 'chair_joy_pkg_pct': 0.0,
                'chair_all_num': 0, 'chair_all_pkg_pct': 0.0,
                'combos': [],
                'other_combo_detail': ''
            }
            if df_sub is None or df_sub.empty:
                return empty_out

            d = df_sub.copy()
            d['_site'] = d['site_no'].astype(str).str.strip()
            d = d[d['_site'] != ''].copy()
            if d.empty:
                return empty_out

            rm_s = d['room_raw'].astype(str).str.strip()
            ig_s = d['igrp_raw'].astype(str).str.strip()
            in_s = d['iname_raw'].astype(str).str.strip() if 'iname_raw' in d.columns else pd.Series('', index=d.index)
            mg_s = d['mgrp_raw'].astype(str).str.strip()
            pn_s = d['pname_raw'].astype(str).str.strip()
            sm_s = d['set_mname_raw'].astype(str).str.strip() if 'set_mname_raw' in d.columns else pd.Series('', index=d.index)
            sq_num = pd.to_numeric(d['raw_sq'], errors='coerce').fillna(0.0)

            bed_mask = (rm_s == '자녀방') & (ig_s == '자녀방침대')
            bed_df = d[bed_mask].copy()
            if not bed_df.empty:
                bed_df['_bed_lbl'] = bed_df['mgrp_raw'].apply(_clean_bed_model_name)
                bed_models = (
                    bed_df.groupby('_bed_lbl', as_index=False)
                    .agg(세트수량=('raw_sq', 'sum'), 계약액=('val_k', 'sum'))
                    .rename(columns={'_bed_lbl': '모델명'})
                    .sort_values('세트수량', ascending=False)
                )
                bed_details = (
                    bed_df.assign(
                        세트모델명=np.where(sm_s.loc[bed_df.index] != '', sm_s.loc[bed_df.index], bed_df['mname_raw']),
                        상품명=bed_df['pname_raw']
                    )
                    .groupby(['_bed_lbl', '세트모델명', '상품명'], as_index=False)
                    .agg(세트수량=('raw_sq', 'sum'), 계약액=('val_k', 'sum'))
                    .rename(columns={'_bed_lbl': '모델명'})
                    .sort_values('세트수량', ascending=False)
                )
            else:
                bed_models = pd.DataFrame(columns=['모델명', '세트수량', '계약액'])
                bed_details = pd.DataFrame(columns=['모델명', '세트모델명', '상품명', '세트수량', '계약액'])

            matt_ss_mask = (in_s == '침실매트리스 SS')
            matt_ss_df = d[matt_ss_mask].copy()
            matt_ss_sq_sites = set(d.loc[matt_ss_mask & (sq_num > 0), '_site'].unique())
            tot_mss_q = float(d.loc[matt_ss_mask & (sq_num > 0), 'raw_sq'].sum()) if (matt_ss_mask & (sq_num > 0)).any() else 0.0

            if not matt_ss_df.empty:
                matt_ss_df['_mkind'] = np.where(
                    matt_ss_df['mgrp_raw'].astype(str).str.strip() != '',
                    matt_ss_df['mgrp_raw'].astype(str).str.strip(),
                    np.where(matt_ss_df['mname_raw'].astype(str).str.strip() != '', matt_ss_df['mname_raw'].astype(str).str.strip(), '기타 SS매트')
                )
                ss_matt_kinds = (
                    matt_ss_df.groupby('_mkind', as_index=False)
                    .agg(수량=('raw_sq', 'sum'), 계약액=('val_k', 'sum'))
                    .rename(columns={'_mkind': '매트리스종류'})
                    .sort_values('수량', ascending=False)
                )
                ss_matt_details = (
                    matt_ss_df.assign(
                        세트모델명=np.where(sm_s.loc[matt_ss_df.index] != '', sm_s.loc[matt_ss_df.index], matt_ss_df['mname_raw']),
                        상품명=matt_ss_df['pname_raw']
                    )
                    .groupby(['_mkind', '세트모델명', '상품명'], as_index=False)
                    .agg(수량=('raw_sq', 'sum'), 계약액=('val_k', 'sum'))
                    .rename(columns={'_mkind': '매트리스종류'})
                    .sort_values('수량', ascending=False)
                )
            else:
                ss_matt_kinds = pd.DataFrame(columns=['매트리스종류', '수량', '계약액'])
                ss_matt_details = pd.DataFrame(columns=['매트리스종류', '세트모델명', '상품명', '수량', '계약액'])

            all_desk_mask = d['is_child_room_no_aux_desk'].astype(bool)
            all_desk_sites = set(d.loc[all_desk_mask & (sq_num > 0), '_site'].unique()) or set(d.loc[all_desk_mask, '_site'].unique())

            joy_desk_sites = set(d.loc[
                all_desk_mask &
                (mg_s.isin(['조이 S2', '조이A'])) &
                (sq_num > 0),
                '_site'
            ].unique())

            jr_bed_ss_sites = set(d.loc[(in_s == '자녀방침대 SS') & (sq_num > 0), '_site'].unique())
            all_bed_ss_sites = set(d.loc[(in_s.isin(['침실침대 SS', '자녀방침대 SS', '서재침대 SS'])) & (sq_num > 0), '_site'].unique())

            jr_mg_set = {'포시즌 주니어 프레시 매트', '포시즌 주니어 에센셜 매트'}
            jr_matt_ss_mask = matt_ss_mask & (sq_num > 0) & mg_s.isin(jr_mg_set)
            jr_matt_tot_qty = float(d.loc[jr_matt_ss_mask, 'raw_sq'].sum()) if jr_matt_ss_mask.any() else 0.0
            jr_matt_ss_pct = (jr_matt_tot_qty / tot_mss_q * 100.0) if tot_mss_q > 0 else 0.0
            jr_matt_sites = set(d.loc[jr_matt_ss_mask, '_site'].unique())

            n_joy = len(joy_desk_sites)
            n_all_d = len(all_desk_sites)
            n_jr_b = len(jr_bed_ss_sites)
            n_all_b = len(all_bed_ss_sites)
            n_mss = len(matt_ss_sq_sites)

            c1_joy_num = len(joy_desk_sites & jr_bed_ss_sites)
            c1_all_num = len(all_desk_sites & jr_bed_ss_sites)
            c1_joy_pkg_pct = (c1_joy_num / n_joy * 100.0) if n_joy > 0 else 0.0
            c1_all_pkg_pct = (c1_all_num / n_all_d * 100.0) if n_all_d > 0 else 0.0

            jr_bed_and_matt_sites = jr_bed_ss_sites & matt_ss_sq_sites
            c2_joy_num = len(joy_desk_sites & jr_bed_and_matt_sites)
            c2_all_num = len(all_desk_sites & jr_bed_and_matt_sites)
            c2_joy_pkg_pct = (c2_joy_num / n_joy * 100.0) if n_joy > 0 else 0.0
            c2_all_pkg_pct = (c2_all_num / n_all_d * 100.0) if n_all_d > 0 else 0.0

            jr_bed_and_jrmatt_sites = jr_bed_ss_sites & jr_matt_sites
            c3_joy_num = len(joy_desk_sites & jr_bed_and_jrmatt_sites)
            c3_all_num = len(all_desk_sites & jr_bed_and_jrmatt_sites)
            c3_ssall_num = len(all_bed_ss_sites & jr_matt_sites)
            c3_joy_pkg_pct = (c3_joy_num / n_joy * 100.0) if n_joy > 0 else 0.0
            c3_all_pkg_pct = (c3_all_num / n_all_d * 100.0) if n_all_d > 0 else 0.0
            c3_ssall_pkg_pct = (c3_ssall_num / n_all_b * 100.0) if n_all_b > 0 else 0.0

            c4_jr_num = len(jr_bed_ss_sites & matt_ss_sq_sites)
            c4_ssall_num = len(all_bed_ss_sites & matt_ss_sq_sites)
            c4_jr_pkg_pct = (c4_jr_num / n_jr_b * 100.0) if n_jr_b > 0 else 0.0
            c4_ssall_pkg_pct = (c4_ssall_num / n_all_b * 100.0) if n_all_b > 0 else 0.0

            light_mask = (rm_s == '자녀방') & (ig_s == '자녀방ACC') & pn_s.str.contains('책상조명', na=False)
            light_qty = float(d.loc[light_mask, 'sale_qty'].sum()) if light_mask.any() else 0.0
            light_sites = set(d.loc[light_mask & (pd.to_numeric(d['sale_qty'], errors='coerce').fillna(0.0) > 0), '_site'].unique())
            light_joy_num = len(joy_desk_sites & light_sites)
            light_all_num = len(all_desk_sites & light_sites)

            book_mask = (rm_s == '자녀방') & (ig_s == '자녀방책장') & (~in_s.str.contains('책상장', na=False))
            book_qty = float(d.loc[book_mask, 'sale_qty'].sum()) if book_mask.any() else 0.0
            book_sites = set(d.loc[book_mask & (pd.to_numeric(d['sale_qty'], errors='coerce').fillna(0.0) > 0), '_site'].unique())
            book_joy_num = len(joy_desk_sites & book_sites)
            book_all_num = len(all_desk_sites & book_sites)

            chair_mask = (rm_s == '자녀방') & (ig_s == '자녀방책상의자')
            chair_qty = float(d.loc[chair_mask, 'sale_qty'].sum()) if chair_mask.any() else 0.0
            chair_sites = set(d.loc[chair_mask & (pd.to_numeric(d['sale_qty'], errors='coerce').fillna(0.0) > 0), '_site'].unique())
            chair_joy_num = len(joy_desk_sites & chair_sites)
            chair_all_num = len(all_desk_sites & chair_sites)

            cb_cnt = {
                '자녀방책상만': 0,
                '자녀방책상+조명만': 0,
                '자녀방책상+의자만': 0,
                '자녀방책상+책장만': 0,
                '자녀방책상+조명+의자': 0,
                '자녀방책상+조명+의자+책장': 0,
                '기타조합': 0
            }
            sub_other_cnt = {'조명+책장': 0, '의자+책장': 0}
            for s_id in all_desk_sites:
                hl = s_id in light_sites
                hc = s_id in chair_sites
                hb = s_id in book_sites
                if (not hl) and (not hc) and (not hb):
                    cb_cnt['자녀방책상만'] += 1
                elif hl and (not hc) and (not hb):
                    cb_cnt['자녀방책상+조명만'] += 1
                elif hc and (not hl) and (not hb):
                    cb_cnt['자녀방책상+의자만'] += 1
                elif hb and (not hl) and (not hc):
                    cb_cnt['자녀방책상+책장만'] += 1
                elif hl and hc and (not hb):
                    cb_cnt['자녀방책상+조명+의자'] += 1
                elif hl and hc and hb:
                    cb_cnt['자녀방책상+조명+의자+책장'] += 1
                else:
                    cb_cnt['기타조합'] += 1
                    if hl and hb and (not hc):
                        sub_other_cnt['조명+책장'] += 1
                    elif hc and hb and (not hl):
                        sub_other_cnt['의자+책장'] += 1

            combos_list = []
            for k_cb, v_cb in cb_cnt.items():
                j_c = sum(1 for s_i in joy_desk_sites if (
                    ((k_cb == '자녀방책상만') and (s_i not in light_sites) and (s_i not in chair_sites) and (s_i not in book_sites)) or
                    ((k_cb == '자녀방책상+조명만') and (s_i in light_sites) and (s_i not in chair_sites) and (s_i not in book_sites)) or
                    ((k_cb == '자녀방책상+의자만') and (s_i in chair_sites) and (s_i not in light_sites) and (s_i not in book_sites)) or
                    ((k_cb == '자녀방책상+책장만') and (s_i in book_sites) and (s_i not in light_sites) and (s_i not in chair_sites)) or
                    ((k_cb == '자녀방책상+조명+의자') and (s_i in light_sites) and (s_i in chair_sites) and (s_i not in book_sites)) or
                    ((k_cb == '자녀방책상+조명+의자+책장') and (s_i in light_sites) and (s_i in chair_sites) and (s_i in book_sites)) or
                    ((k_cb == '기타조합') and not (
                        ((s_i not in light_sites) and (s_i not in chair_sites) and (s_i not in book_sites)) or
                        ((s_i in light_sites) and (s_i not in chair_sites) and (s_i not in book_sites)) or
                        ((s_i in chair_sites) and (s_i not in light_sites) and (s_i not in book_sites)) or
                        ((s_i in book_sites) and (s_i not in light_sites) and (s_i not in chair_sites)) or
                        ((s_i in light_sites) and (s_i in chair_sites) and (s_i not in book_sites)) or
                        ((s_i in light_sites) and (s_i in chair_sites) and (s_i in book_sites))
                    ))
                ))
                combos_list.append({
                    'name': k_cb,
                    'joy_num': j_c,
                    'joy_pct': (j_c / n_joy * 100.0) if n_joy > 0 else 0.0,
                    'all_num': v_cb,
                    'all_pct': (v_cb / n_all_d * 100.0) if n_all_d > 0 else 0.0
                })

            other_detail_txt = (
                f"조명+책장 {sub_other_cnt['조명+책장']}개 ({sub_other_cnt['조명+책장']/n_all_d*100 if n_all_d else 0:.1f}%) · "
                f"의자+책장 {sub_other_cnt['의자+책장']}개 ({sub_other_cnt['의자+책장']/n_all_d*100 if n_all_d else 0:.1f}%)"
            )

            return {
                'bed_models': bed_models,
                'bed_details': bed_details,
                'ss_matt_kinds': ss_matt_kinds,
                'ss_matt_details': ss_matt_details,
                'n_joy_sites': n_joy,
                'n_all_desk_sites': n_all_d,
                'n_jr_bed_ss_sites': n_jr_b,
                'n_all_bed_ss_sites': n_all_b,
                'n_mss_sites': n_mss,
                'jr_matt_tot_qty': jr_matt_tot_qty,
                'jr_matt_ss_pct': jr_matt_ss_pct,
                'c1_joy_pkg_pct': c1_joy_pkg_pct, 'c1_joy_num': c1_joy_num,
                'c1_all_pkg_pct': c1_all_pkg_pct, 'c1_all_num': c1_all_num,
                'c2_joy_pkg_pct': c2_joy_pkg_pct, 'c2_joy_num': c2_joy_num,
                'c2_all_pkg_pct': c2_all_pkg_pct, 'c2_all_num': c2_all_num,
                'c3_joy_pkg_pct': c3_joy_pkg_pct, 'c3_joy_num': c3_joy_num,
                'c3_all_pkg_pct': c3_all_pkg_pct, 'c3_all_num': c3_all_num,
                'c3_ssall_pkg_pct': c3_ssall_pkg_pct, 'c3_ssall_num': c3_ssall_num,
                'c4_jr_pkg_pct': c4_jr_pkg_pct, 'c4_jr_num': c4_jr_num,
                'c4_ssall_pkg_pct': c4_ssall_pkg_pct, 'c4_ssall_num': c4_ssall_num,
                'light_qty': light_qty,
                'light_joy_num': light_joy_num, 'light_joy_pkg_pct': (light_joy_num / n_joy * 100.0) if n_joy > 0 else 0.0,
                'light_all_num': light_all_num, 'light_all_pkg_pct': (light_all_num / n_all_d * 100.0) if n_all_d > 0 else 0.0,
                'book_qty': book_qty,
                'book_joy_num': book_joy_num, 'book_joy_pkg_pct': (book_joy_num / n_joy * 100.0) if n_joy > 0 else 0.0,
                'book_all_num': book_all_num, 'book_all_pkg_pct': (book_all_num / n_all_d * 100.0) if n_all_d > 0 else 0.0,
                'chair_qty': chair_qty,
                'chair_joy_num': chair_joy_num, 'chair_joy_pkg_pct': (chair_joy_num / n_joy * 100.0) if n_joy > 0 else 0.0,
                'chair_all_num': chair_all_num, 'chair_all_pkg_pct': (chair_all_num / n_all_d * 100.0) if n_all_d > 0 else 0.0,
                'combos': combos_list,
                'other_combo_detail': other_detail_txt
            }

        def _calc_coupon_users_map(df_sub):
            """쿠폰 태그별 사용자(대리점-HC명) 및 개수 집계"""
            out_map = {}
            if df_sub is None or df_sub.empty:
                return out_map
            d = df_sub[df_sub['coupon_tag'].astype(str).str.strip() != ''].copy()
            if d.empty:
                return out_map
            d['_emp'] = np.where(
                (d['dealer'].astype(str).str.strip() != '') & (d['dealer'].astype(str).str.strip() != '기타'),
                d['dealer'].astype(str).str.strip() + "-" + d['hc'].astype(str).str.strip(),
                d['hc'].astype(str).str.strip()
            )
            d = d[d['_emp'].str.replace('-', '', regex=False).str.strip() != '']
            if d.empty:
                return out_map

            for t_name, g_t in d.groupby('coupon_tag'):
                if t_name == '집중팩할인':
                    emp_cnts = {}
                    for ok, g_ok in g_t.groupby('order_key'):
                        p_col = g_ok['pname_raw'].astype(str)
                        sq_col = pd.to_numeric(g_ok['sale_qty'], errors='coerce').fillna(0.0)
                        qh = float(sq_col[p_col.str.contains('거치대', na=False)].sum()) if p_col.str.contains('거치대', na=False).any() else 0.0
                        qa = float(sq_col[p_col.str.contains(r'책상장\s*ACC', regex=True, na=False)].sum()) if p_col.str.contains(r'책상장\s*ACC', regex=True, na=False).any() else 0.0
                        ql = float(sq_col[p_col.str.contains('책상조명', na=False)].sum()) if p_col.str.contains('책상조명', na=False).any() else 0.0
                        if qh >= 1 and qa >= 1 and ql >= 1:
                            add_c = 2 if min(qh, qa, ql) >= 2 else 1
                            emp_nm = str(g_ok['_emp'].iloc[0]).strip()
                            emp_cnts[emp_nm] = emp_cnts.get(emp_nm, 0) + add_c
                    out_map[t_name] = sorted(emp_cnts.items(), key=lambda x: (-x[1], x[0]))
                elif t_name == '조이단독할인쿠폰':
                    emp_q = {}
                    for emp_nm, g_e in g_t.groupby('_emp'):
                        q_sum = float(pd.to_numeric(g_e['qty_cnt'], errors='coerce').fillna(0.0).sum())
                        if q_sum <= 0:
                            q_sum = float(g_e['order_key'].nunique())
                        emp_q[emp_nm] = int(round(q_sum))
                    out_map[t_name] = sorted(emp_q.items(), key=lambda x: (-x[1], x[0]))
                else:
                    emp_o = g_t.groupby('_emp')['order_key'].nunique().to_dict()
                    out_map[t_name] = sorted(emp_o.items(), key=lambda x: (-x[1], x[0]))
            return out_map

        def _render_coupon_tab(df_c_src, df_p_src):
            jb_c, s2_c, sa_c, n_joy_pkg_c, n_all_pkg_c, cp_c = _calc_coupon_summary(df_c_src)
            jb_p, s2_p, sa_p, n_joy_pkg_p, n_all_pkg_p, cp_p = _calc_coupon_summary(df_p_src)
            users_c = _calc_coupon_users_map(df_c_src)

            st.markdown(
                f"<div class='section-card' style='background:#fffbeb;border:1.5px solid #f59e0b;border-left:6px solid #d97706;margin-top:6px;margin-bottom:8px;'>"
                f"<div style='font-size:15.5px;font-weight:900;color:#78350f;'>"
                f"🎟️ 조이 쿠폰 체크 · 조회 <b>{c_disp}</b> vs 비교 <b>{prev_short_lbl}</b></div></div>",
                unsafe_allow_html=True
            )

            c2_i = cp_c.get('조이단독할인쿠폰', {'qty': 0, 'sites': 0, 's2_cnt': 0, 'sa_cnt': 0})
            c2_p = cp_p.get('조이단독할인쿠폰', {'qty': 0, 'sites': 0, 's2_cnt': 0, 'sa_cnt': 0})
            jip_i = cp_c.get('집중팩할인', {'cnt': 0, 'multi_sites': 0, 'total_jip_cnt': 0, 'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0})
            jip_p = cp_p.get('집중팩할인', {'cnt': 0, 'multi_sites': 0, 'total_jip_cnt': 0, 'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0})
            pls_i = cp_c.get('플러스팩', {'cnt': 0, 'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0})
            pls_p = cp_p.get('플러스팩', {'cnt': 0, 'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0})
            ful_i = cp_c.get('풀케어팩', {'cnt': 0, 'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0})
            ful_p = cp_p.get('풀케어팩', {'cnt': 0, 'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0})

            def _fmt_users_badge(t_key):
                u_list = users_c.get(t_key, [])
                if not u_list:
                    return "<div style='font-size:12px;color:#64748b;margin-top:6px;border-top:1px dashed #f59e0b;padding-top:5px;'>사용 내역 없음</div>"
                txt_items = ", ".join([f"<b>{nm}</b> {cnt}개" for nm, cnt in u_list])
                return (
                    f"<div style='font-size:12px;font-weight:800;color:#0f172a;margin-top:6px;"
                    f"border-top:1px dashed #f59e0b;padding-top:5px;line-height:1.45;'>"
                    f"👤 사용자: {txt_items}</div>"
                )

            def _cmp_cnt_txt(cur_v, prev_v):
                d_v = cur_v - prev_v
                if d_v > 0:
                    return f"<span style='color:#dc2626;'>{prev_short_lbl} {prev_v}개 (+{d_v} ▲)</span>"
                if d_v < 0:
                    return f"<span style='color:#1d4ed8;'>{prev_short_lbl} {prev_v}개 ({d_v} ▼)</span>"
                return f"<span style='color:#475569;'>{prev_short_lbl} {prev_v}개 (-)</span>"

            cc1, cc2, cc3, cc4 = st.columns(4)
            with cc1:
                st.markdown(
                    f"<div class='coupon-equal-card'>"
                    f"<div style='font-size:14px;font-weight:900;color:#78350f;'>조이단독할인쿠폰</div>"
                    f"<div style='font-size:16px;font-weight:900;color:#0f172a;margin:3px 0;'>총 계약 수량 {c2_i['qty']}개 (현장수 {c2_i['sites']}개)</div>"
                    f"<div style='font-size:13px;font-weight:900;color:#1e3a8a;'>조이S2 {c2_i['s2_cnt']}개 · 조이A {c2_i['sa_cnt']}개</div>"
                    f"<div style='font-size:12px;font-weight:900;margin-top:3px;'>{_cmp_cnt_txt(c2_i['qty'], c2_p.get('qty', 0))}</div>"
                    f"{_fmt_users_badge('조이단독할인쿠폰')}"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with cc2:
                st.markdown(
                    f"<div class='coupon-equal-card'>"
                    f"<div style='font-size:14px;font-weight:900;color:#78350f;'>집중팩할인</div>"
                    f"<div style='font-size:13.5px;font-weight:900;color:#0f172a;margin:3px 0;'>총 {jip_i['all_num']}개 현장 / 2set 현장 총{jip_i['multi_sites']}개 (집중팩 {jip_i['total_jip_cnt']}개)</div>"
                    f"<div style='font-size:12.5px;font-weight:900;color:#b91c1c;background:#fef3c7;border-radius:5px;padding:3px 6px;'>┗ 조이(S2+A) 현장 기준 PKG율 {jip_i['joy_pct']:.1f}% ({jip_i['joy_num']}/{n_joy_pkg_c}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:800;color:#334155;margin-top:2px;'>┗ 전체 자녀방책상 현장 기준 PKG율 {jip_i['all_pct']:.1f}% ({jip_i['all_num']}/{n_all_pkg_c}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:900;margin-top:2px;'>{_cmp_cnt_txt(jip_i['total_jip_cnt'], jip_p.get('total_jip_cnt', 0))}</div>"
                    f"{_fmt_users_badge('집중팩할인')}"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with cc3:
                st.markdown(
                    f"<div class='coupon-equal-card'>"
                    f"<div style='font-size:14px;font-weight:900;color:#78350f;'>플러스팩</div>"
                    f"<div style='font-size:20px;font-weight:900;color:#0f172a;margin:3px 0;'>{pls_i['cnt']}개</div>"
                    f"<div style='font-size:12.5px;font-weight:900;color:#b91c1c;background:#fef3c7;border-radius:5px;padding:3px 6px;'>조이(S2+A) 기준 PKG율 {pls_i['joy_pct']:.1f}% ({pls_i['joy_num']}/{n_joy_pkg_c}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:800;color:#334155;margin-top:2px;'>전체 자녀방책상 기준 PKG율 {pls_i['all_pct']:.1f}% ({pls_i['all_num']}/{n_all_pkg_c}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:900;margin-top:2px;'>{_cmp_cnt_txt(pls_i['cnt'], pls_p.get('cnt', 0))}</div>"
                    f"{_fmt_users_badge('플러스팩')}"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with cc4:
                st.markdown(
                    f"<div class='coupon-equal-card'>"
                    f"<div style='font-size:14px;font-weight:900;color:#78350f;'>풀케어팩</div>"
                    f"<div style='font-size:20px;font-weight:900;color:#0f172a;margin:3px 0;'>{ful_i['cnt']}개</div>"
                    f"<div style='font-size:12.5px;font-weight:900;color:#b91c1c;background:#fef3c7;border-radius:5px;padding:3px 6px;'>조이(S2+A) 기준 PKG율 {ful_i['joy_pct']:.1f}% ({ful_i['joy_num']}/{n_joy_pkg_c}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:800;color:#334155;margin-top:2px;'>전체 자녀방책상 기준 PKG율 {ful_i['all_pct']:.1f}% ({ful_i['all_num']}/{n_all_pkg_c}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:900;margin-top:2px;'>{_cmp_cnt_txt(ful_i['cnt'], ful_p.get('cnt', 0))}</div>"
                    f"{_fmt_users_badge('풀케어팩')}"
                    f"</div>",
                    unsafe_allow_html=True
                )

            if is_wk_view:
                w_cn = p_sc.split("(")[0].replace("▪️", "").strip()
                w_pn = p_sp.split("(")[0].replace("▪️", "").strip()

                def _wk_diff_badge(cur_val, prev_val, unit="개"):
                    d_v = cur_val - prev_val
                    if abs(d_v) < 0.05:
                        return "<span style='color:#475569;font-weight:900;'>(전주 比 -)</span>"
                    pct_t = f" ({d_v/abs(prev_val)*100:+.0f}%)" if prev_val > 0 else ""
                    if d_v > 0:
                        return f"<span style='color:#dc2626;font-weight:900;'>(전주 比 +{d_v:,.0f}{unit}{pct_t} ▲)</span>"
                    return f"<span style='color:#2563eb;font-weight:900;'>(전주 比 {d_v:,.0f}{unit}{pct_t} ▼)</span>"

                st.markdown(
                    f"<div style='font-size:15px;font-weight:900;color:#1e3a8a;margin:10px 0 6px 2px;'>"
                    f"📌 주간 비교 ({w_cn} vs {w_pn})</div>",
                    unsafe_allow_html=True
                )
                wk_s1, wk_s2 = st.columns(2)
                with wk_s1:
                    st.markdown(
                        f"<div class='wk-sector-card'>"
                        f"<div style='font-size:14px;font-weight:900;color:#1e3a8a;margin-bottom:6px;'>📘 조이 책상 주간 비교</div>"
                        f"<div style='font-size:13.5px;color:#0f172a;line-height:1.7;font-weight:800;'>"
                        f"• <b>조이 책상(S2+A)</b>: {w_cn} <b>{jb_c:,.0f}개</b> vs {w_pn} <b>{jb_p:,.0f}개</b> {_wk_diff_badge(jb_c, jb_p, '개')}<br>"
                        f"• <b>조이 S2</b>: {w_cn} <b>{s2_c:,.0f}개</b> vs {w_pn} <b>{s2_p:,.0f}개</b> {_wk_diff_badge(s2_c, s2_p, '개')}<br>"
                        f"• <b>조이A</b>: {w_cn} <b>{sa_c:,.0f}개</b> vs {w_pn} <b>{sa_p:,.0f}개</b> {_wk_diff_badge(sa_c, sa_p, '개')}"
                        f"</div></div>",
                        unsafe_allow_html=True
                    )
                with wk_s2:
                    c2_p_qty = cp_p.get('조이단독할인쿠폰', {}).get('qty', 0)
                    jip_p_cnt = cp_p.get('집중팩할인', {}).get('cnt', 0)
                    st.markdown(
                        f"<div class='wk-sector-card'>"
                        f"<div style='font-size:14px;font-weight:900;color:#1e3a8a;margin-bottom:6px;'>🎟️ 조이 쿠폰 주간 비교</div>"
                        f"<div style='font-size:13.5px;color:#0f172a;line-height:1.7;font-weight:800;'>"
                        f"• <b>조이단독할인쿠폰</b>: {w_cn} <b>{c2_i['qty']}개</b> vs {w_pn} <b>{c2_p_qty}개</b> {_wk_diff_badge(c2_i['qty'], c2_p_qty, '개')}<br>"
                        f"• <b>집중팩할인</b>: {w_cn} <b>{jip_i['cnt']}개</b> vs {w_pn} <b>{jip_p_cnt}개</b> {_wk_diff_badge(jip_i['cnt'], jip_p_cnt, '개')}"
                        f"</div></div>",
                        unsafe_allow_html=True
                    )

        def _render_junior_matt_tab(df_c_src, df_p_src):
            jr_names = ['포시즌 주니어 에센셜 매트', '포시즌 주니어 프레시 매트']
            sel_jr = st.selectbox(
                "주니어 매트 모델그룹 선택",
                ["전체(에센셜+프레시)", "포시즌 주니어 에센셜 매트", "포시즌 주니어 프레시 매트"],
                key="jr_matt_model_sel"
            )
            target_models = jr_names if sel_jr == "전체(에센셜+프레시)" else [sel_jr]

            def _prep_jr(df_in):
                if df_in is None or df_in.empty:
                    return pd.DataFrame(columns=['emp', 'model', 'qty', 'amt'])
                sub_j = df_in[df_in['mgrp_raw'].astype(str).str.strip().isin(target_models)].copy()
                if sub_j.empty:
                    return pd.DataFrame(columns=['emp', 'model', 'qty', 'amt'])
                sub_j['emp'] = np.where(
                    (sub_j['dealer'].astype(str).str.strip() != '') & (sub_j['dealer'].astype(str).str.strip() != '기타'),
                    sub_j['dealer'].astype(str).str.strip() + "-" + sub_j['hc'].astype(str).str.strip(),
                    sub_j['hc'].astype(str).str.strip()
                )
                sub_j['model'] = sub_j['mgrp_raw'].astype(str).str.strip()
                return sub_j

            dc_j = _prep_jr(df_c_src)
            dp_j = _prep_jr(df_p_src)

            tot_cq = float(dc_j['raw_sq'].sum()) if not dc_j.empty else 0.0
            tot_cv = float(dc_j['val_k'].sum()) if not dc_j.empty else 0.0
            tot_pq = float(dp_j['raw_sq'].sum()) if not dp_j.empty else 0.0
            tot_pv = float(dp_j['val_k'].sum()) if not dp_j.empty else 0.0

            st.markdown(
                f"<div class='section-card' style='background:#eff6ff;border:1.5px solid #93c5fd;border-left:6px solid #1d4ed8;'>"
                f"<div style='font-size:14.5px;font-weight:900;color:#1e3a8a;'>"
                f"🛏️ {sel_jr} · 조회({c_disp}): <b>{tot_cq:,.0f}세트 / {tot_cv:,.0f}천원</b> "
                f"(비교 {prev_short_lbl}: {tot_pq:,.0f}세트 / {tot_pv:,.0f}천원)</div></div>",
                unsafe_allow_html=True
            )

            if not dc_j.empty:
                grp_emp = (
                    dc_j.groupby('emp', as_index=False)
                    .agg(세트수량=('raw_sq', 'sum'), 금액=('val_k', 'sum'), 품목=('model', lambda s: ", ".join(sorted(set(s)))))
                    .sort_values(['금액', '세트수량'], ascending=[False, False])
                )
                th_j = [
                    "<div class='vdt-table-container' style='max-height:48vh;'><table class='wow-table'><thead>",
                    f"<tr style='background:#1e3a8a;color:white;'>"
                    "<th style='width:10%;'>순위</th>"
                    "<th style='width:24%;'>소속-이름</th>"
                    "<th style='width:26%;'>모델그룹명</th>"
                    "<th style='width:18%;'>세트수량</th>"
                    f"<th style='width:22%;'>{mode_kr}액(천원)</th></tr></thead><tbody>"
                ]
                for idx_j, r_j in enumerate(grp_emp.itertuples(), start=1):
                    th_j.append(
                        f"<tr>"
                        f"<td style='text-align:center;font-weight:900;'>{idx_j}등</td>"
                        f"<td style='text-align:left;padding-left:8px;font-weight:900;color:#1e3a8a;'>{r_j.emp}</td>"
                        f"<td style='text-align:left;padding-left:8px;font-weight:800;color:#334155;'>{r_j.품목}</td>"
                        f"<td style='text-align:center;font-weight:900;color:#15803d;'>{float(r_j.세트수량):,.0f}세트</td>"
                        f"<td style='text-align:right;padding-right:8px;font-weight:900;color:#0f172a;'>{float(r_j.금액):,.0f}</td>"
                        f"</tr>"
                    )
                th_j.append("</tbody></table></div>")
                st.markdown("".join(th_j), unsafe_allow_html=True)
            else:
                st.info("선택된 기간에 해당하는 주니어 매트 실적이 없습니다.")

        def _render_child_pkg_tab(df_c_src, df_p_src):
            pk_c = _build_child_pkg_analytics(df_c_src)
            pk_p = _build_child_pkg_analytics(df_p_src)
            cmp_lbl = prev_short_lbl

            st.markdown(
                f"<div class='section-card' style='background:#f8fafc;border:1.5px solid #cbd5e1;font-size:13px;font-weight:800;color:#334155;'>"
                f"📌 조회 <b>{c_disp}</b> · 비교 <b>{cmp_lbl}</b></div>",
                unsafe_allow_html=True
            )

            st.markdown(
                f"<div class='section-card' style='background:#eff6ff;border:1.5px solid #93c5fd;border-left:6px solid #1d4ed8;'>"
                f"<div style='font-size:14.5px;font-weight:900;color:#1e3a8a;line-height:1.5;'>"
                f"🛏️ 1. 자녀방책상 기준 침대매트 PKG율 "
                f"(현장개수 : 조이 {pk_c['n_joy_sites']} · 전체책상 {pk_c['n_all_desk_sites']} · "
                f"주니어SS침대 {pk_c['n_jr_bed_ss_sites']} · 전체SS침대 {pk_c['n_all_bed_ss_sites']} · "
                f"침실매트SS {pk_c['n_mss_sites']} [포시즌주니어 합산 {pk_c['jr_matt_tot_qty']:,.0f}개, SS 중 {pk_c['jr_matt_ss_pct']:.1f}%])</div>"
                f"<div style='font-size:12.5px;font-weight:900;color:#0f172a;margin-top:8px;padding-top:6px;border-top:1px dashed #93c5fd;line-height:1.5;'>"
                f"↳ 비교({cmp_lbl}): 조이 {pk_p['n_joy_sites']} ({_fmt_diff_cnt_pct(pk_c['n_joy_sites'], pk_p['n_joy_sites'])}) · "
                f"전체책상 {pk_p['n_all_desk_sites']} ({_fmt_diff_cnt_pct(pk_c['n_all_desk_sites'], pk_p['n_all_desk_sites'])}) · "
                f"주니어SS {pk_p['n_jr_bed_ss_sites']} · 전체SS {pk_p['n_all_bed_ss_sites']} · "
                f"침실매트SS {pk_p['n_mss_sites']} (포시즌주니어 {pk_p['jr_matt_tot_qty']:,.0f}개, SS 중 {pk_p['jr_matt_ss_pct']:.1f}%)</div>"
                f"</div>",
                unsafe_allow_html=True
            )

            k1_top1, k1_top2 = st.columns(2)
            with k1_top1:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#0284c7;'>"
                    f"<div style='font-size:13.5px;font-weight:900;color:#0369a1;'>① 자녀방책상 + 주니어SS침대 PKG율</div>"
                    f"<div style='margin:4px 0;line-height:1.5;'>"
                    f"<span style='font-size:18.5px;font-weight:900;color:#1d4ed8;'>조이 PKG율 {pk_c['c1_joy_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12.5px;font-weight:800;color:#0f172a;'>({pk_c['c1_joy_num']}/{pk_c['n_joy_sites']}개 현장)</span> "
                    f"<span style='font-size:14px;font-weight:900;color:#334155;'>· 전체책상 PKG율 {pk_c['c1_all_pkg_pct']:.1f}% ({pk_c['c1_all_num']}/{pk_c['n_all_desk_sites']}개 현장)</span></div>"
                    f"<div style='font-size:12.5px;font-weight:900;color:#1e3a8a;'>비교({cmp_lbl}): 조이 {pk_p['c1_joy_pkg_pct']:.1f}% · 전체책상 {pk_p['c1_all_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with k1_top2:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#15803d;'>"
                    f"<div style='font-size:13.5px;font-weight:900;color:#166534;'>② 자녀방책상 + 주니어침대 + 매트 PKG율</div>"
                    f"<div style='margin:4px 0;line-height:1.5;'>"
                    f"<span style='font-size:18.5px;font-weight:900;color:#15803d;'>조이책상기준 PKG율 {pk_c['c2_joy_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12.5px;font-weight:800;color:#0f172a;'>({pk_c['c2_joy_num']}/{pk_c['n_joy_sites']}개 현장)</span> "
                    f"<span style='font-size:14px;font-weight:900;color:#334155;'>· 전체책상기준 PKG율 {pk_c['c2_all_pkg_pct']:.1f}% ({pk_c['c2_all_num']}/{pk_c['n_all_desk_sites']}개 현장)</span></div>"
                    f"<div style='font-size:12.5px;font-weight:900;color:#166534;'>비교({cmp_lbl}): 조이 {pk_p['c2_joy_pkg_pct']:.1f}% · 전체책상 {pk_p['c2_all_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

            k1_bot1, k1_bot2 = st.columns(2)
            with k1_bot1:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#7c3aed;margin-top:8px;'>"
                    f"<div style='font-size:13.5px;font-weight:900;color:#5b21b6;'>③ 자녀방책상 + 주니어침대 + 포시즌주니어매트 PKG율</div>"
                    f"<div style='background:#f3e8ff;border-radius:7px;padding:6px 9px;margin:4px 0;'>"
                    f"<span style='font-size:16px;font-weight:900;color:#5b21b6;'>조이책상 기준 주니어침대+포시즌주니어매트 PKG율 {pk_c['c3_joy_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12.5px;font-weight:800;color:#0f172a;'>({pk_c['c3_joy_num']}/{pk_c['n_joy_sites']}개 현장)</span></div>"
                    f"<div style='font-size:13px;font-weight:900;color:#0f172a;line-height:1.5;'>"
                    f"전체 자녀방책상 기준 주니어침대+포시즌주니어매트 PKG율 <b>{pk_c['c3_all_pkg_pct']:.1f}%</b> ({pk_c['c3_all_num']}/{pk_c['n_all_desk_sites']}개 현장)<br>"
                    f"SS침대 전체 기준 포시즌주니어매트 PKG율 <b>{pk_c['c3_ssall_pkg_pct']:.1f}%</b> ({pk_c['c3_ssall_num']}/{pk_c['n_all_bed_ss_sites']}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:900;color:#5b21b6;margin-top:3px;'>비교({cmp_lbl}): 조이 {pk_p['c3_joy_pkg_pct']:.1f}% · 전체책상 {pk_p['c3_all_pkg_pct']:.1f}% · SS침대 전체 {pk_p['c3_ssall_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with k1_bot2:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#b45309;margin-top:8px;'>"
                    f"<div style='font-size:13.5px;font-weight:900;color:#92400e;'>④ 침대 + 침실매트리스 SS PKG율 (주니어SS침대 · SS침대 전체)</div>"
                    f"<div style='background:#fef3c7;border-radius:7px;padding:6px 9px;margin:4px 0;'>"
                    f"<span style='font-size:16.5px;font-weight:900;color:#92400e;'>주니어SS침대 기준 PKG율 {pk_c['c4_jr_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12.5px;font-weight:800;color:#0f172a;'>({pk_c['c4_jr_num']}/{pk_c['n_jr_bed_ss_sites']}개 현장)</span></div>"
                    f"<div style='font-size:13.5px;font-weight:900;color:#0f172a;'>"
                    f"SS침대 전체 기준 PKG율 <b>{pk_c['c4_ssall_pkg_pct']:.1f}%</b> ({pk_c['c4_ssall_num']}/{pk_c['n_all_bed_ss_sites']}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:900;color:#92400e;margin-top:3px;'>비교({cmp_lbl}): 주니어SS {pk_p['c4_jr_pkg_pct']:.1f}% · SS침대 전체 {pk_p['c4_ssall_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

            st.markdown(
                "<div class='section-card' style='background:#fffbeb;border:1.5px solid #fcd34d;border-left:6px solid #d97706;margin-top:12px;'>"
                "<div style='font-size:15.5px;font-weight:900;color:#78350f;'>"
                "💡 2. 자녀방책상 옵션 PKG율</div></div>",
                unsafe_allow_html=True
            )
            opt_c1, opt_c2, opt_c3 = st.columns(3)
            with opt_c1:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#2563eb;background:#f8fafc;'>"
                    f"<div style='font-size:14px;font-weight:900;color:#1e3a8a;'>책상조명 (판매수량 {pk_c['light_qty']:,.0f}개)</div>"
                    f"<div style='background:#dbeafe;border-radius:7px;padding:6px 9px;margin:4px 0;'>"
                    f"<span style='font-size:13px;font-weight:900;color:#1e3a8a;'>조이(S2+A) 기준 PKG율</span> "
                    f"<span style='font-size:19.5px;font-weight:900;color:#1d4ed8;'>{pk_c['light_joy_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12px;font-weight:800;color:#0f172a;'>({pk_c['light_joy_num']}/{pk_c['n_joy_sites']}개 현장)</span></div>"
                    f"<div style='font-size:13px;font-weight:800;color:#334155;'>전체 자녀방책상 기준 PKG율 <b>{pk_c['light_all_pkg_pct']:.1f}%</b> ({pk_c['light_all_num']}/{pk_c['n_all_desk_sites']}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:800;color:#475569;margin-top:2px;'>{cmp_lbl}: 조이 {pk_p['light_joy_pkg_pct']:.1f}% · 전체 {pk_p['light_all_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with opt_c2:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#0d9488;background:#f8fafc;'>"
                    f"<div style='font-size:14px;font-weight:900;color:#0f766e;'>일반책장 (판매수량 {pk_c['book_qty']:,.0f}개)</div>"
                    f"<div style='background:#ccfbf1;border-radius:7px;padding:6px 9px;margin:4px 0;'>"
                    f"<span style='font-size:13px;font-weight:900;color:#115e59;'>조이(S2+A) 기준 PKG율</span> "
                    f"<span style='font-size:19.5px;font-weight:900;color:#0f766e;'>{pk_c['book_joy_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12px;font-weight:800;color:#0f172a;'>({pk_c['book_joy_num']}/{pk_c['n_joy_sites']}개 현장)</span></div>"
                    f"<div style='font-size:13px;font-weight:800;color:#334155;'>전체 자녀방책상 기준 PKG율 <b>{pk_c['book_all_pkg_pct']:.1f}%</b> ({pk_c['book_all_num']}/{pk_c['n_all_desk_sites']}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:800;color:#475569;margin-top:2px;'>{cmp_lbl}: 조이 {pk_p['book_joy_pkg_pct']:.1f}% · 전체 {pk_p['book_all_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with opt_c3:
                st.markdown(
                    f"<div class='pkg-kpi-card' style='border-left-color:#b45309;background:#f8fafc;'>"
                    f"<div style='font-size:14px;font-weight:900;color:#92400e;'>책상의자 (판매수량 {pk_c['chair_qty']:,.0f}개)</div>"
                    f"<div style='background:#fef3c7;border-radius:7px;padding:6px 9px;margin:4px 0;'>"
                    f"<span style='font-size:13px;font-weight:900;color:#92400e;'>조이(S2+A) 기준 PKG율</span> "
                    f"<span style='font-size:19.5px;font-weight:900;color:#b45309;'>{pk_c['chair_joy_pkg_pct']:.1f}%</span> "
                    f"<span style='font-size:12px;font-weight:800;color:#0f172a;'>({pk_c['chair_joy_num']}/{pk_c['n_joy_sites']}개 현장)</span></div>"
                    f"<div style='font-size:13px;font-weight:800;color:#334155;'>전체 자녀방책상 기준 PKG율 <b>{pk_c['chair_all_pkg_pct']:.1f}%</b> ({pk_c['chair_all_num']}/{pk_c['n_all_desk_sites']}개 현장)</div>"
                    f"<div style='font-size:12px;font-weight:800;color:#475569;margin-top:2px;'>{cmp_lbl}: 조이 {pk_p['chair_joy_pkg_pct']:.1f}% · 전체 {pk_p['chair_all_pkg_pct']:.1f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

            st.markdown(
                "<div class='section-card' style='background:#f1f5f9;border:1.5px solid #94a3b8;border-left:6px solid #0f172a;margin-top:12px;'>"
                "<div style='font-size:15.5px;font-weight:900;color:#0f172a;'>"
                "🧩 3. 자녀방책상 옵션 조합 PKG율</div></div>",
                unsafe_allow_html=True
            )

            p_cb_map = {item_p['name']: item_p for item_p in pk_p['combos']}
            cb_items_c = pk_c['combos']
            for row_start in range(0, len(cb_items_c), 3):
                row_chunk = cb_items_c[row_start:row_start + 3]
                cb_cols = st.columns(3)
                for c_idx, cb_d in enumerate(row_chunk):
                    cb_name = cb_d['name']
                    prev_d = p_cb_map.get(cb_name, {'joy_pct': 0.0, 'all_pct': 0.0})
                    extra_sub = (
                        f"<div style='font-size:11.5px;font-weight:800;color:#1e3a8a;margin-top:4px;border-top:1px dashed #cbd5e1;padding-top:3px;'>{pk_c['other_combo_detail']}</div>"
                        if cb_name == '기타조합' else ""
                    )
                    with cb_cols[c_idx]:
                        st.markdown(
                            f"<div class='pkg-kpi-card' style='border-top:4px solid #1e3a8a;border-left:1.5px solid #cbd5e1;'>"
                            f"<div style='font-size:13.5px;font-weight:900;color:#0f172a;'>{cb_name}</div>"
                            f"<div style='background:#dbeafe;border-radius:6px;padding:5px 8px;margin:3px 0;'>"
                            f"<span style='font-size:12px;font-weight:900;color:#1e3a8a;'>조이(S2+A) PKG율</span> "
                            f"<span style='font-size:17.5px;font-weight:900;color:#1d4ed8;'>{cb_d['joy_pct']:.1f}%</span> "
                            f"<span style='font-size:12px;font-weight:800;color:#0f172a;'>({cb_d['joy_num']}/{pk_c['n_joy_sites']}개)</span></div>"
                            f"<div style='font-size:12.5px;font-weight:800;color:#334155;'>전체 자녀방책상 PKG율 <b>{cb_d['all_pct']:.1f}%</b> ({cb_d['all_num']}/{pk_c['n_all_desk_sites']}개)</div>"
                            f"<div style='font-size:11.5px;font-weight:800;color:#475569;margin-top:2px;'>{cmp_lbl}: 조이 {prev_d['joy_pct']:.1f}% · 전체 {prev_d['all_pct']:.1f}%</div>"
                            f"{extra_sub}</div>",
                            unsafe_allow_html=True
                        )

            bm_tbl = pk_c['bed_models']
            if not bm_tbl.empty:
                st.markdown("<div style='font-size:14.5px;font-weight:900;color:#0f172a;margin:14px 0 4px 2px;'>📋 침대 모델별 수량</div>", unsafe_allow_html=True)
                th_b = [
                    "<div class='vdt-table-container' style='max-height:36vh;'><table class='wow-table'><thead>",
                    "<tr style='background:#1e3a8a;color:white;'>"
                    "<th style='width:40%;'>침대 모델명</th>"
                    "<th style='width:30%;'>세트수량</th>"
                    "<th style='width:30%;'>계약액(천원)</th></tr></thead><tbody>"
                ]
                for _, rb_row in bm_tbl.iterrows():
                    th_b.append(
                        f"<tr>"
                        f"<td style='text-align:left;padding:5px 8px;color:#0f172a;'>{rb_row['모델명']}</td>"
                        f"<td style='text-align:center;color:#1d4ed8;'>{float(rb_row['세트수량']):,.0f}개</td>"
                        f"<td style='text-align:right;padding-right:8px;color:#0f172a;'>{float(rb_row['계약액']):,.0f}</td>"
                        f"</tr>"
                    )
                th_b.append("</tbody></table></div>")
                st.markdown("".join(th_b), unsafe_allow_html=True)

            ss_kinds_df = pk_c['ss_matt_kinds']
            ss_det_df = pk_c['ss_matt_details']
            if not ss_kinds_df.empty:
                kind_opts = ['전체 SS매트리스'] + ss_kinds_df['매트리스종류'].tolist()
                if st.session_state.get('pkg_ss_kind_sel') not in kind_opts:
                    st.session_state['pkg_ss_kind_sel'] = '전체 SS매트리스'

                sel_cols = st.columns([4.2, 7.8])
                with sel_cols[0]:
                    st.markdown("<div style='font-size:13.5px;font-weight:900;color:#1e3a8a;margin:8px 0 3px 0;'>매트리스 종류</div>", unsafe_allow_html=True)
                    sel_kind = st.selectbox("매트리스 종류", kind_opts, key="pkg_ss_kind_sel", label_visibility="collapsed")

                show_det = ss_det_df if sel_kind == '전체 SS매트리스' else ss_det_df[ss_det_df['매트리스종류'] == sel_kind]
                if not show_det.empty:
                    st.markdown("<div style='font-size:14px;font-weight:900;color:#0f172a;margin:8px 0 3px 2px;'>매트리스 상세</div>", unsafe_allow_html=True)
                    th_d = [
                        "<div class='vdt-table-container' style='max-height:36vh;'><table class='wow-table'><thead>",
                        "<tr style='background:#334155;color:white;'>"
                        "<th style='width:20%;'>매트리스 종류</th>"
                        "<th style='width:26%;'>세트모델명</th>"
                        "<th style='width:32%;'>상품명</th>"
                        "<th style='width:11%;'>수량</th>"
                        "<th style='width:11%;'>계약액</th></tr></thead><tbody>"
                    ]
                    for _, rd_row in show_det.head(50).iterrows():
                        th_d.append(
                            f"<tr>"
                            f"<td style='text-align:left;padding:4px 7px;color:#0f172a;'>{rd_row['매트리스종류']}</td>"
                            f"<td style='text-align:left;padding:4px 7px;color:#1e3a8a;'>{rd_row['세트모델명']}</td>"
                            f"<td style='text-align:left;padding:4px 7px;color:#0f172a;'>{rd_row['상품명']}</td>"
                            f"<td style='text-align:center;color:#1d4ed8;'>{float(rd_row['수량']):,.0f}개</td>"
                            f"<td style='text-align:right;padding-right:6px;color:#0f172a;'>{float(rd_row['계약액']):,.0f}</td>"
                            f"</tr>"
                        )
                    th_d.append("</tbody></table></div>")
                    st.markdown("".join(th_d), unsafe_allow_html=True)

        def _render_top5_emp_card(title_lbl, items_list, accent_col):
            if not items_list:
                body_html = "<div style='font-size:13px;color:#64748b;padding:8px 0;'>해당 실적 없음</div>"
            else:
                lines = []
                for rank_i, line_txt in enumerate(items_list, start=1):
                    badge_bg = "#fef08a" if rank_i == 1 else "#f1f5f9"
                    lines.append(
                        f"<div style='display:flex;align-items:center;justify-content:space-between;gap:6px;"
                        f"background:{badge_bg};border-radius:6px;padding:6px 9px;margin-top:5px;font-size:13px;font-weight:900;color:#0f172a;'>"
                        f"<span><b>{rank_i}등</b> · {line_txt[0]}</span>"
                        f"<span style='color:{accent_col};white-space:nowrap;'>{line_txt[1]}</span></div>"
                    )
                body_html = "".join(lines)

            st.markdown(
                f"<div class='rank-card' style='border-top-color:{accent_col};'>"
                f"<div style='font-size:14px;font-weight:900;color:#0f172a;margin-bottom:4px;'>{title_lbl}</div>"
                f"{body_html}</div>",
                unsafe_allow_html=True
            )

        if dc1 == '학생방':
            if not is_emp_selected and not is_sales_mode:
                jr_all_emp = f_curr[f_curr['room_raw'].astype(str).str.strip() == '자녀방'].copy() if not f_curr.empty else _empty_prod_df()
                jr_all_emp = jr_all_emp[
                    jr_all_emp['hc'].notna()
                    & (jr_all_emp['hc'] != '')
                    & (~jr_all_emp['hc'].isin(EXCLUDED_HCS))
                ].copy()

                def _fmt_emp_with_dealer(df_sub_emp):
                    if df_sub_emp is None or df_sub_emp.empty:
                        return pd.Series([], dtype=str)
                    dlr_map = (
                        df_sub_emp.groupby('hc')['dealer']
                        .agg(lambda s: " / ".join(sorted({str(x).strip() for x in s if str(x).strip() and str(x).strip() != '기타'})))
                    )
                    return df_sub_emp['hc'].map(
                        lambda nm: f"{nm} <span style='font-size:11.5px;color:#475569;'>({dlr_map.get(nm, '')})</span>" if dlr_map.get(nm, '') else nm
                    )

                def _top5_by_metric(df_r, sort_by='val'):
                    if df_r is None or df_r.empty:
                        return []
                    tmp_r = df_r.copy()
                    tmp_r['emp_disp'] = _fmt_emp_with_dealer(tmp_r)
                    g_emp = (
                        tmp_r.groupby('emp_disp', as_index=False)
                        .agg(val=('val_k', 'sum'), qty=('raw_sq', 'sum'))
                    )
                    if sort_by == 'qty':
                        g_emp = g_emp.sort_values(['qty', 'val'], ascending=[False, False]).head(5)
                        return [(r['emp_disp'], f"{r['qty']:,.0f}세트 ({r['val']:,.0f})") for _, r in g_emp.iterrows()]
                    g_emp = g_emp.sort_values(['val', 'qty'], ascending=[False, False]).head(5)
                    return [(r['emp_disp'], f"{r['val']:,.0f} ({r['qty']:,.0f}세트)") for _, r in g_emp.iterrows()]

                top5_jr_all = _top5_by_metric(jr_all_emp, sort_by='val')

                jr_desk_base = jr_all_emp[jr_all_emp['is_child_room_no_aux_desk'].astype(bool)]
                top5_joy_s2 = _top5_by_metric(jr_desk_base[jr_desk_base['mgrp_raw'].astype(str).str.strip() == '조이 S2'], sort_by='qty')
                top5_joy_a = _top5_by_metric(jr_desk_base[jr_desk_base['mgrp_raw'].astype(str).str.strip() == '조이A'], sort_by='qty')

                cp_jip_df = f_curr[f_curr['coupon_tag'] == '집중팩할인'].copy() if not f_curr.empty else _empty_prod_df()
                cp_jip_df = cp_jip_df[
                    cp_jip_df['hc'].notna()
                    & (cp_jip_df['hc'] != '')
                    & (~cp_jip_df['hc'].isin(EXCLUDED_HCS))
                ].copy()
                top5_jip_emp = []
                if not cp_jip_df.empty:
                    valid_jip_okeys = set()
                    for ok, g_ok in cp_jip_df.groupby('order_key'):
                        p_col = g_ok['pname_raw'].astype(str)
                        sq_col = pd.to_numeric(g_ok['sale_qty'], errors='coerce').fillna(0.0)
                        qh = float(sq_col[p_col.str.contains('거치대', na=False)].sum()) if p_col.str.contains('거치대', na=False).any() else 0.0
                        qa = float(sq_col[p_col.str.contains(r'책상장\s*ACC', regex=True, na=False)].sum()) if p_col.str.contains(r'책상장\s*ACC', regex=True, na=False).any() else 0.0
                        ql = float(sq_col[p_col.str.contains('책상조명', na=False)].sum()) if p_col.str.contains('책상조명', na=False).any() else 0.0
                        if qh >= 1 and qa >= 1 and ql >= 1:
                            valid_jip_okeys.add(ok)
                    v_df = cp_jip_df[cp_jip_df['order_key'].isin(valid_jip_okeys)].copy()
                    if not v_df.empty:
                        v_df['emp_disp'] = _fmt_emp_with_dealer(v_df)
                        c_emp = (
                            v_df.groupby('emp_disp', as_index=False)['order_key']
                            .nunique()
                            .rename(columns={'order_key': 'cnt'})
                            .sort_values('cnt', ascending=False)
                            .head(5)
                        )
                        top5_jip_emp = [(r['emp_disp'], f"{int(r['cnt'])}건") for _, r in c_emp.iterrows()]

                st.markdown(
                    "<div style='font-size:15px;font-weight:900;color:#0f172a;margin:10px 0 6px 2px;'>"
                    "🏆 학생방 1~5등</div>",
                    unsafe_allow_html=True
                )
                rk_c1, rk_c2, rk_c3, rk_c4 = st.columns(4)
                with rk_c1:
                    _render_top5_emp_card("자녀방 계약액 1~5등", top5_jr_all, "#0f172a")
                with rk_c2:
                    _render_top5_emp_card("조이S2 수량 1~5등", top5_joy_s2, "#1d4ed8")
                with rk_c3:
                    _render_top5_emp_card("조이A 수량 1~5등", top5_joy_a, "#15803d")
                with rk_c4:
                    _render_top5_emp_card("집중팩 쿠폰 1~5등", top5_jip_emp, "#b45309")

            def _calc_coupon_summary(df_sub):
                if df_sub is None or df_sub.empty:
                    return 0.0, 0.0, 0.0, 0, 0, {}

                rm_s = df_sub['room_raw'].astype(str).str.strip()
                ig_s = df_sub['igrp_raw'].astype(str).str.strip()
                in_s = df_sub['iname_raw'].astype(str).str.strip() if 'iname_raw' in df_sub.columns else pd.Series('', index=df_sub.index)
                mg_s = df_sub['mgrp_raw'].astype(str).str.strip()
                st_s = df_sub['site_no'].astype(str).str.strip()
                sq_num = pd.to_numeric(df_sub['raw_sq'], errors='coerce').fillna(0.0)

                jd_df = df_sub[df_sub['is_joy_desk'].astype(bool)]
                joy_base_cnt = float(jd_df['qty_cnt'].sum()) if not jd_df.empty else 0.0
                if joy_base_cnt <= 0 and not jd_df.empty:
                    joy_base_cnt = float(jd_df['order_key'].nunique())

                s2_base_cnt = float(jd_df[jd_df['mgrp_raw'].astype(str).str.strip() == '조이 S2']['qty_cnt'].sum()) if not jd_df.empty else 0.0
                sa_base_cnt = float(jd_df[jd_df['mgrp_raw'].astype(str).str.strip() == '조이A']['qty_cnt'].sum()) if not jd_df.empty else 0.0

                all_desk_mask = (rm_s == '자녀방') & (ig_s == '자녀방책상') & (in_s != '자녀방 보조책상') & (st_s != '')
                all_desk_sites_set = set(df_sub.loc[all_desk_mask, 'site_no'].astype(str).str.strip().unique())

                joy_pkg_sites_set = set(df_sub.loc[
                    all_desk_mask & (mg_s.isin(['조이 S2', '조이A'])) & (sq_num > 0),
                    'site_no'
                ].astype(str).str.strip().unique())

                n_joy_pkg = len(joy_pkg_sites_set)
                n_all_pkg = len(all_desk_sites_set)

                res = {}

                c2_jd = jd_df[jd_df['coupon_tag'] == '조이단독할인쿠폰']
                c2_tot_q = float(c2_jd['qty_cnt'].sum()) if not c2_jd.empty else 0.0
                c2_s2_q = float(c2_jd[c2_jd['mgrp_raw'].astype(str).str.strip() == '조이 S2']['qty_cnt'].sum()) if not c2_jd.empty else 0.0
                c2_sa_q = float(c2_jd[c2_jd['mgrp_raw'].astype(str).str.strip() == '조이A']['qty_cnt'].sum()) if not c2_jd.empty else 0.0
                c2_sites_cnt = int(c2_jd.loc[c2_jd['site_no'].astype(str).str.strip() != '', 'site_no'].nunique()) if not c2_jd.empty else 0
                res['조이단독할인쿠폰'] = {
                    'qty': int(round(c2_tot_q)),
                    'sites': c2_sites_cnt,
                    's2_cnt': int(round(c2_s2_q)),
                    'sa_cnt': int(round(c2_sa_q)),
                    'multi_sites': 0,
                    'total_jip_cnt': 0,
                    'joy_num': 0, 'joy_pct': 0.0,
                    'all_num': 0, 'all_pct': 0.0
                }

                for t_name in ['집중팩할인', '플러스팩', '풀케어팩']:
                    sub_t = df_sub[df_sub['coupon_tag'] == t_name]
                    if sub_t.empty:
                        res[t_name] = {
                            'cnt': 0, 'multi_sites': 0, 'total_jip_cnt': 0,
                            'joy_num': 0, 'joy_pct': 0.0, 'all_num': 0, 'all_pct': 0.0
                        }
                        continue

                    if t_name == '집중팩할인':
                        ok_cnt = 0
                        multi_2plus = 0
                        coupon_site_set = set()
                        for ok, g_ok in sub_t.groupby('order_key'):
                            p_col = g_ok['pname_raw'].astype(str)
                            sq_col = pd.to_numeric(g_ok['sale_qty'], errors='coerce').fillna(0.0)

                            m_holder = p_col.str.contains('거치대', na=False)
                            m_acc = p_col.str.contains(r'책상장\s*ACC', regex=True, na=False)
                            m_light = p_col.str.contains('책상조명', na=False)

                            q_holder = float(sq_col[m_holder].sum()) if m_holder.any() else 0.0
                            q_acc = float(sq_col[m_acc].sum()) if m_acc.any() else 0.0
                            q_light = float(sq_col[m_light].sum()) if m_light.any() else 0.0

                            if q_holder >= 1 and q_acc >= 1 and q_light >= 1:
                                ok_cnt += 1
                                s_val = str(g_ok['site_no'].iloc[0]).strip()
                                if s_val:
                                    coupon_site_set.add(s_val)
                                if min(q_holder, q_acc, q_light) >= 2:
                                    multi_2plus += 1
                        total_jip_cnt = ok_cnt + multi_2plus
                    else:
                        ok_cnt = int(sub_t['order_key'].nunique())
                        coupon_site_set = set(sub_t.loc[sub_t['site_no'].astype(str).str.strip() != '', 'site_no'].unique())
                        multi_2plus = 0
                        total_jip_cnt = ok_cnt

                    j_num = len(joy_pkg_sites_set & coupon_site_set)
                    a_num = len(all_desk_sites_set & coupon_site_set)
                    j_pct = (j_num / n_joy_pkg * 100.0) if n_joy_pkg > 0 else 0.0
                    a_pct = (a_num / n_all_pkg * 100.0) if n_all_pkg > 0 else 0.0

                    res[t_name] = {
                        'cnt': ok_cnt,
                        'multi_sites': multi_2plus,
                        'total_jip_cnt': total_jip_cnt,
                        'joy_num': j_num,
                        'joy_pct': j_pct,
                        'all_num': a_num,
                        'all_pct': a_pct
                    }
                return joy_base_cnt, s2_base_cnt, sa_base_cnt, n_joy_pkg, n_all_pkg, res

            tab_coupon, tab_std, tab_joy, tab_pkg, tab_jr_matt = st.tabs([
                "🎟️ 조이 쿠폰",
                "📊 학생방 요약 비교표",
                "🧩 조이S2·조이A 세분화",
                "📦 자녀방 PKG·조합 분석",
                "🛏️ 주니어 매트"
            ])
            with tab_coupon:
                _render_coupon_tab(f_curr, f_prev)
            with tab_std:
                _render_standard_chart_and_table()
            with tab_joy:
                s2_df_c, sa_df_c, tio_df_c, s2_tv_c, sa_tv_c, tio_tv_c, s2_tbl_c, sa_tbl_c, tio_tbl_c = _build_joy_detail_breakdown(f_curr)
                s2_df_p, sa_df_p, tio_df_p, s2_tv_p, sa_tv_p, tio_tv_p, s2_tbl_p, sa_tbl_p, tio_tbl_p = _build_joy_detail_breakdown(f_prev)

                s2_q_c = float(s2_df_c['raw_sq'].sum()) if not s2_df_c.empty else 0.0
                sa_q_c = float(sa_df_c['raw_sq'].sum()) if not sa_df_c.empty else 0.0
                tio_q_c = float(tio_df_c['raw_sq'].sum()) if not tio_df_c.empty else 0.0

                s2_q_p = float(s2_df_p['raw_sq'].sum()) if not s2_df_p.empty else 0.0
                sa_q_p = float(sa_df_p['raw_sq'].sum()) if not sa_df_p.empty else 0.0
                tio_q_p = float(tio_df_p['raw_sq'].sum()) if not tio_df_p.empty else 0.0

                s2_diff_lbl, s2_diff_c = _amt_compare_badge(s2_tv_c, s2_tv_p)
                sa_diff_lbl, sa_diff_c = _amt_compare_badge(sa_tv_c, sa_tv_p)
                tio_diff_lbl, tio_diff_c = _amt_compare_badge(tio_tv_c, tio_tv_p)

                k1, k2, k3 = st.columns(3)
                with k1:
                    st.markdown(
                        f"<div class='section-card' style='background:#dbeafe;border:1.5px solid #93c5fd;border-left:6px solid #1d4ed8;min-height:92px;height:100%;'>"
                        f"<div style='font-size:13px;font-weight:900;color:#1e3a8a;'>조이S2 책상 ({c_disp} · 비교 {prev_short_lbl}: {s2_q_p:,.0f}개/{s2_tv_p:,.0f})</div>"
                        f"<div style='font-size:17.5px;font-weight:900;color:#0f172a;margin-top:4px;'>{s2_q_c:,.0f}개 · <span style='color:#1d4ed8;'>{s2_tv_c:,.0f}</span> "
                        f"<span style='font-size:12.5px;color:{s2_diff_c};'>({s2_diff_lbl})</span></div></div>",
                        unsafe_allow_html=True
                    )
                with k2:
                    st.markdown(
                        f"<div class='section-card' style='background:#dcfce7;border:1.5px solid #86efac;border-left:6px solid #16a34a;min-height:92px;height:100%;'>"
                        f"<div style='font-size:13px;font-weight:900;color:#166534;'>조이A 책상 ({c_disp} · 비교 {prev_short_lbl}: {sa_q_p:,.0f}개/{sa_tv_p:,.0f})</div>"
                        f"<div style='font-size:17.5px;font-weight:900;color:#0f172a;margin-top:4px;'>{sa_q_c:,.0f}개 · <span style='color:#15803d;'>{sa_tv_c:,.0f}</span> "
                        f"<span style='font-size:12.5px;color:{sa_diff_c};'>({sa_diff_lbl})</span></div></div>",
                        unsafe_allow_html=True
                    )
                with k3:
                    st.markdown(
                        f"<div class='section-card' style='background:#fef3c7;border:1.5px solid #fcd34d;border-left:6px solid #d97706;min-height:92px;height:100%;'>"
                        f"<div style='font-size:13px;font-weight:900;color:#92400e;'>티오2 6000 책상 ({c_disp} · 비교 {prev_short_lbl}: {tio_q_p:,.0f}개/{tio_tv_p:,.0f})</div>"
                        f"<div style='font-size:17.5px;font-weight:900;color:#0f172a;margin-top:4px;'>{tio_q_c:,.0f}개 · <span style='color:#b45309;'>{tio_tv_c:,.0f}</span> "
                        f"<span style='font-size:12.5px;color:{tio_diff_c};'>({tio_diff_lbl})</span></div></div>",
                        unsafe_allow_html=True
                    )

                sub_c1, sub_c2, sub_c3 = st.columns(3)
                with sub_c1:
                    _render_joy_compare_table(s2_tbl_c, s2_tbl_p, "📘 조이S2 세분화 (S2 전체 계약액 대비)", "#1e3a8a")
                with sub_c2:
                    _render_joy_compare_table(sa_tbl_c, sa_tbl_p, "📗 조이A 세분화 (A 전체 계약액 대비)", "#166534")
                with sub_c3:
                    _render_joy_compare_table(tio_tbl_c, tio_tbl_p, "📙 티오2 6000 세분화 (티오2 전체 계약액 대비)", "#92400e")

                p_pct_lookup = {}
                for pfx_s, tbl_p_x in [("S2", s2_tbl_p), ("A", sa_tbl_p), ("티오2 6000", tio_tbl_p)]:
                    if not tbl_p_x.empty:
                        for _, r_px in tbl_p_x[~tbl_p_x['구분'].str.endswith('전체')].iterrows():
                            p_pct_lookup[f"{pfx_s} · {r_px['구분'].replace('└ ', '')}"] = float(r_px['상위모델_계약액_비중'])

                chart_items = []
                for pfx_s, tbl_c_x in [("S2", s2_tbl_c), ("A", sa_tbl_c), ("티오2 6000", tio_tbl_c)]:
                    if not tbl_c_x.empty:
                        for _, r_cx in tbl_c_x[~tbl_c_x['구분'].str.endswith('전체')].iterrows():
                            lbl_k = f"{pfx_s} · {r_cx['구분'].replace('└ ', '')}"
                            chart_items.append((lbl_k, float(r_cx['상위모델_계약액_비중']), p_pct_lookup.get(lbl_k, 0.0), float(r_cx['계약액'])))

                if chart_items:
                    c_df = pd.DataFrame(chart_items, columns=['lbl', 'c_pct', 'p_pct', 'c_amt']).iloc[::-1]
                    fig_joy = go.Figure()
                    fig_joy.add_trace(go.Bar(
                        name=f"{prev_short_lbl}",
                        y=[f"<b>{x}</b>" for x in c_df['lbl']],
                        x=c_df['p_pct'],
                        orientation='h',
                        marker_color='#94a3b8',
                        text=[f"<b>{p:.1f}%</b>" for p in c_df['p_pct']],
                        textposition='outside',
                        cliponaxis=False,
                        textfont=dict(size=12, color='#334155')
                    ))
                    fig_joy.add_trace(go.Bar(
                        name=f"조회 ({c_disp})",
                        y=[f"<b>{x}</b>" for x in c_df['lbl']],
                        x=c_df['c_pct'],
                        orientation='h',
                        marker_color='#16a34a',
                        text=[f"<b>{p:.1f}%</b> ({a:,.0f})" for p, a in zip(c_df['c_pct'], c_df['c_amt'])],
                        textposition='outside',
                        cliponaxis=False,
                        textfont=dict(size=12.5, color='#0f172a')
                    ))
                    max_pct_x = max(float(c_df['c_pct'].max()), float(c_df['p_pct'].max()), 10.0)
                    fig_joy.update_layout(
                        title=dict(text="<b>조이S2 · 조이A · 티오2 6000 세분화 계약액 비중 (%)</b>", font=dict(size=15, color='#0f172a')),
                        barmode='group',
                        bargap=0.22,
                        bargroupgap=0.08,
                        height=max(360, 110 + len(c_df) * 48),
                        margin=dict(l=15, r=170, t=55, b=28),
                        plot_bgcolor='white',
                        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=12)),
                        xaxis=dict(range=[0, max_pct_x * 1.45], ticksuffix="%", gridcolor='#f1f5f9', tickfont=dict(size=11.5)),
                        yaxis=dict(tickfont=dict(size=13, color='#0f172a'))
                    )
                    st.plotly_chart(fig_joy, use_container_width=True)
            with tab_pkg:
                _render_child_pkg_tab(f_curr, f_prev)
            with tab_jr_matt:
                _render_junior_matt_tab(f_curr, f_prev)
        else:
            _render_standard_chart_and_table()
