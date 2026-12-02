import calendar
import json
import math
import re
import time
from datetime import datetime, timedelta

import gspread
from google.oauth2.service_account import Credentials
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="충청호남팀 VDT / 상품 종합관리",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

SHEET_URL = "https://docs.google.com/spreadsheets/d/1yZdc4BL5CHLwBQ2QGp8zD5_ov7LDKsEcnrONdQvDyHI/edit"

REGION_MAP = {
    "충청상권": ["둔산", "세종", "목포", "충주"],
    "호남상권": ["광양", "익산", "여수"]
}
ALL_DEALERS = ["둔산", "세종", "목포", "충주", "광양", "익산", "여수"]
EXCLUDED_HCS = {"장재형", "강지인", "이민호"}

st.markdown("""
<style>
    .block-container {
        padding-top: 2.6rem;
        padding-bottom: 2.2rem;
        max-width: 100%;
    }
    div[data-testid="stButton"] > button {
        font-weight: 800;
        border-radius: 7px;
        padding: 0.35rem 0.55rem;
        font-size: 13px;
    }
    .top-header-bar {
        background: linear-gradient(90deg, #1d4ed8 0%, #1e40af 100%);
        color: #ffffff;
        padding: 12px 18px;
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
        margin-bottom: 8px;
    }
    .top-header-title {
        font-size: 19px;
        font-weight: 900;
        letter-spacing: -0.3px;
    }
    .top-header-meta {
        font-size: 12.5px;
        font-weight: 700;
        color: #dbeafe;
    }
    .vdt-table-container {
        overflow-x: auto;
        overflow-y: auto;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        background: #ffffff;
    }
    table.wow-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 12.5px;
    }
    table.wow-table th {
        padding: 6px 6px;
        font-weight: 900;
        border: 1px solid #64748b;
        text-align: center;
    }
    table.wow-table th.sub-th {
        background: #1e293b;
        color: #f8fafc;
        font-size: 12px;
    }
    table.wow-table td {
        padding: 5px 6px;
        border: 1px solid #e2e8f0;
        vertical-align: middle;
    }
    table.wow-table td.sub-td {
        font-size: 12px;
    }
    .wow-same {
        color: #64748b;
        font-weight: 800;
    }
</style>
""", unsafe_allow_html=True)


def _extract_sa_dict():
    if "gcp_service_account" in st.secrets:
        return dict(st.secrets["gcp_service_account"])
    if "gcp" in st.secrets:
        gcp_sec = st.secrets["gcp"]
        if "key" in gcp_sec:
            raw_k = gcp_sec["key"]
            if isinstance(raw_k, dict):
                return dict(raw_k)
            if isinstance(raw_k, str):
                return json.loads(raw_k)
        return dict(gcp_sec)
    raise KeyError("st.secrets에 'gcp_service_account' 또는 'gcp' 설정이 없습니다.")


def get_gspread_client_with_diag():
    diag = {
        "has_secrets_key": ("gcp_service_account" in st.secrets) or ("gcp" in st.secrets),
        "client_ok": False,
        "client_err": ""
    }
    try:
        sa_info = _extract_sa_dict()
        if "private_key" in sa_info and isinstance(sa_info["private_key"], str):
            sa_info["private_key"] = sa_info["private_key"].replace("\\n", "\n")
        creds = Credentials.from_service_account_info(
            sa_info,
            scopes=[
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive"
            ]
        )
        gc = gspread.authorize(creds)
        diag["client_ok"] = True
        return gc, diag
    except Exception as e:
        diag["client_err"] = f"{type(e).__name__}: {e}"
        return None, diag


client, client_diag = get_gspread_client_with_diag()


def safe_api_call(fn, *args, **kwargs):
    last_err = None
    for attempt in range(3):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            last_err = e
            time.sleep(0.5 * (attempt + 1))
    if last_err:
        raise last_err


def get_prev_month_date(ref_d, months_back=1):
    y = ref_d.year
    m = ref_d.month - months_back
    while m <= 0:
        m += 12
        y -= 1
    last_day = calendar.monthrange(y, m)[1]
    return datetime(y, m, min(ref_d.day, last_day)).date()


@st.cache_data(ttl=600, show_spinner=False)
def fetch_sheets_diag(has_client):
    info = {"tabs": [], "daily_rows": 0, "hc_rows": 0, "err": ""}
    if not has_client or not client:
        info["err"] = client_diag.get("client_err") or "client 없음"
        return [], [], [], info
    try:
        sh = safe_api_call(client.open_by_url, SHEET_URL)
        ws_objs = safe_api_call(sh.worksheets)
        info["tabs"] = [ws.title.strip() for ws in ws_objs]
        ws_map = {ws.title.strip(): ws for ws in ws_objs}
        daily_ws = ws_map.get("일보모음") or next((w for t, w in ws_map.items() if "일보" in t and "상품" not in t), None)
        hc_ws = ws_map.get("대리점 및 영업사원(HC) 정보") or next((w for t, w in ws_map.items() if "HC" in t or "영업사원" in t), None)
        tgt_ws = ws_map.get("주차별 목표 세팅") or next((w for t, w in ws_map.items() if "목표" in t), None)
        r_daily = safe_api_call(daily_ws.get_all_values) if daily_ws else []
        r_hc = safe_api_call(hc_ws.get_all_values) if hc_ws else []
        r_tgt = safe_api_call(tgt_ws.get_all_values) if tgt_ws else []
        info["daily_rows"] = len(r_daily)
        info["hc_rows"] = len(r_hc)
        return r_hc, r_daily, r_tgt, info
    except Exception as e:
        info["err"] = f"{type(e).__name__}: {e}"
        return [], [], [], info


def fetch_sheets():
    r_hc, r_daily, r_tgt, _ = fetch_sheets_diag(client is not None)
    return r_hc, r_daily, r_tgt


def _parse_num_val(val):
    s = str(val).strip().replace(",", "").replace("원", "")
    if not s or s in ["-", "None", "nan", "NULL", "null"]:
        return 0.0
    m = re.search(r"[-+]?\d*\.?\d+", s)
    if not m:
        return 0.0
    try:
        num = float(m.group(0))
        return 0.0 if math.isnan(num) or math.isinf(num) else num
    except Exception:
        return 0.0


def _map_dealer_vdt(raw_txt):
    s = str(raw_txt).strip()
    if any(k in s for k in ["둔산", "이원"]): return "둔산"
    if any(k in s for k in ["세종", "한밭", "가온디자인", "701347"]): return "세종"
    if "목포" in s: return "목포"
    if "충주" in s: return "충주"
    if "광양" in s or "엘에프" in s: return "광양"
    if "익산" in s: return "익산"
    if "여수" in s: return "여수"
    return ""


@st.cache_data(ttl=600, show_spinner=False)
def parse_vdt_daily_df(raw_hc, raw_daily):
    cols = ["dt", "channel", "dealer", "hc", "contract_k", "sales_k"]
    if not raw_daily:
        return pd.DataFrame(columns=cols)

    hc_to_dealer = {}
    if raw_hc and len(raw_hc) > 1:
        for r in raw_hc[1:]:
            if len(r) >= 2:
                d_nm = _map_dealer_vdt(r[0])
                h_nm = re.sub(r"\s+", "", str(r[1]).split("(")[0])
                if d_nm and h_nm and h_nm not in EXCLUDED_HCS:
                    hc_to_dealer[h_nm] = d_nm

    records = []
    curr_dt = None
    for r in raw_daily:
        if not r or not any(str(c).strip() for c in r):
            continue
        first_blob = "".join([str(c) for c in r[:5]])
        rh = re.sub(r"\s+", "", first_blob)
        m_dt = re.search(r"(?:(20\d{2})[년/.-]\s*)?([01]?\d)[월/.-]\s*([0-3]?\d)일?", rh)
        if m_dt and ("일반" in rh or "입주" in rh or "점별" in rh or "계약" in rh or "매출" in rh):
            ys, ms, ds = m_dt.groups()
            try:
                curr_dt = datetime(int(ys) if ys else datetime.now().year, int(ms), int(ds)).date()
            except Exception:
                pass
        if curr_dt is None:
            continue

        ch = "입주" if "입주" in rh else ("일반" if "일반" in rh else "일반")
        hc_raw = str(r[1]).strip() if len(r) > 1 else ""
        hc_clean = re.sub(r"\d+", "", re.sub(r"\s+", "", hc_raw.split("(")[0]))
        dlr = _map_dealer_vdt(r[0]) if len(r) > 0 else ""
        if not dlr and hc_clean in hc_to_dealer:
            dlr = hc_to_dealer[hc_clean]
        if not dlr or not hc_clean or hc_clean in EXCLUDED_HCS:
            continue

        c_val = _parse_num_val(r[2]) if len(r) > 2 else 0.0
        s_val = _parse_num_val(r[3]) if len(r) > 3 else 0.0
        if c_val == 0.0 and s_val == 0.0:
            continue

        records.append({
            "dt": curr_dt,
            "channel": ch,
            "dealer": dlr,
            "hc": hc_clean,
            "contract_k": c_val,
            "sales_k": s_val
        })

    if not records:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(records, columns=cols)


if "active_main_screen" not in st.session_state:
    st.session_state["active_main_screen"] = "PROD"
if "p_main_mode_val" not in st.session_state:
    st.session_state["p_main_mode_val"] = "CONTRACT"


def _set_main_screen(scr_code):
    st.session_state["active_main_screen"] = scr_code


def _set_prod_mode(mode_code):
    st.session_state["p_main_mode_val"] = mode_code


cur_screen = st.session_state["active_main_screen"]
cur_pmode = st.session_state["p_main_mode_val"]

st.markdown(
    "<div class='top-header-bar'>"
    "<div class='top-header-title'>📊 충청호남팀 VDT / 상품 종합관리</div>"
    "<div class='top-header-meta'>(26년 12월 02일 기준 · 단위: 천원)</div>"
    "</div>",
    unsafe_allow_html=True
)

if cur_screen == "PROD":
    sw_cols = st.columns([2.2, 2.2, 1.0, 1.0, 5.6])
    with sw_cols[0]:
        st.button("○ VDT 종합관리", key="sw_to_vdt", on_click=_set_main_screen, args=("VDT",), use_container_width=True)
    with sw_cols[1]:
        st.button("🟠 상품 종합관리", key="sw_to_prod", type="primary", on_click=_set_main_screen, args=("PROD",), use_container_width=True)
    with sw_cols[2]:
        st.button("✓ 계약" if cur_pmode == "CONTRACT" else "계약", key="sw_mode_c", type="primary" if cur_pmode == "CONTRACT" else "secondary", on_click=_set_prod_mode, args=("CONTRACT",), use_container_width=True)
    with sw_cols[3]:
        st.button("✓ 매출" if cur_pmode == "SALES" else "매출", key="sw_mode_s", type="primary" if cur_pmode == "SALES" else "secondary", on_click=_set_prod_mode, args=("SALES",), use_container_width=True)
else:
    sw_cols = st.columns([2.4, 2.4, 7.2])
    with sw_cols[0]:
        st.button("🟠 VDT 종합관리", key="sw_to_vdt_act", type="primary", on_click=_set_main_screen, args=("VDT",), use_container_width=True)
    with sw_cols[1]:
        st.button("○ 상품 종합관리", key="sw_to_prod_inact", on_click=_set_main_screen, args=("PROD",), use_container_width=True)


# ==============================================================================
# 1부: VDT 종합관리 화면
# ==============================================================================
if cur_screen == "VDT":
    r_hc, r_daily, _, v_diag = fetch_sheets_diag(client is not None)
    df_vdt = parse_vdt_daily_df(r_hc, r_daily)

    st.caption(
        f"[진단] secrets={client_diag['has_secrets_key']} | client={client is not None} | "
        f"일보모음={v_diag['daily_rows']}행 | HC={v_diag['hc_rows']}행 | "
        f"파싱={len(df_vdt)}행 | 오류={v_diag['err'] or client_diag['client_err'] or '없음'}"
    )

    if df_vdt.empty:
        st.info("ℹ️ `일보모음` 시트 데이터를 불러오지 못했거나 표시할 실적이 없습니다.")
    else:
        v_max_d = df_vdt["dt"].max()
        v_min_d = df_vdt["dt"].min()

        if "v_ref_date" not in st.session_state:
            st.session_state["v_ref_date"] = v_max_d
        if "v_target" not in st.session_state:
            st.session_state["v_target"] = "충청호남팀 전체"
        if "v_metric" not in st.session_state:
            st.session_state["v_metric"] = "계약"

        v_c1, v_c2, v_c3, v_c4 = st.columns([2.2, 2.2, 2.4, 5.2])
        with v_c1:
            st.button("✓ 계약" if st.session_state["v_metric"] == "계약" else "계약", key="v_m_c", type="primary" if st.session_state["v_metric"] == "계약" else "secondary", on_click=lambda: st.session_state.update({"v_metric": "계약"}), use_container_width=True)
        with v_c2:
            st.button("✓ 매출" if st.session_state["v_metric"] == "매출" else "매출", key="v_m_s", type="primary" if st.session_state["v_metric"] == "매출" else "secondary", on_click=lambda: st.session_state.update({"v_metric": "매출"}), use_container_width=True)
        with v_c3:
            v_cal_dt = st.date_input("VDT 기준일 달력", value=st.session_state["v_ref_date"], min_value=v_min_d, max_value=v_max_d, key="v_ref_date", label_visibility="collapsed")
        with v_c4:
            st.selectbox("VDT 조직 선택", ["충청호남팀 전체", "충청팀 통합", "호남팀 통합"] + [f"{d} 대리점" for d in ALL_DEALERS], key="v_target", label_visibility="collapsed")

        m_col = "contract_k" if st.session_state["v_metric"] == "계약" else "sales_k"
        vtgt = st.session_state["v_target"]

        def _v_flt(sd, ed):
            sub = df_vdt[(df_vdt["dt"] >= sd) & (df_vdt["dt"] <= ed)]
            if vtgt == "충청호남팀 전체": return sub
            if vtgt == "충청팀 통합": return sub[sub["dealer"].isin(REGION_MAP["충청상권"])]
            if vtgt == "호남팀 통합": return sub[sub["dealer"].isin(REGION_MAP["호남상권"])]
            return sub[sub["dealer"] == vtgt.replace(" 대리점", "").strip()]

        curr_s, curr_e = v_cal_dt.replace(day=1), v_cal_dt
        prev_ref = get_prev_month_date(v_cal_dt, 1)
        prev_s, prev_e = prev_ref.replace(day=1), prev_ref

        df_vc = _v_flt(curr_s, curr_e)
        df_vp = _v_flt(prev_s, prev_e)

        c_tot = float(df_vc[m_col].sum())
        p_tot = float(df_vp[m_col].sum())
        diff_tot = c_tot - p_tot
        pct_tot = f" ({diff_tot / abs(p_tot) * 100:+.1f}%)" if p_tot > 0 else ""

        st.markdown(
            f"<div style='background:#0f172a;color:#ffffff;padding:11px 16px;border-radius:8px;margin:8px 0 10px 0;font-size:14px;font-weight:900;'>"
            f"📌 {vtgt} ({st.session_state['v_metric']} 누적 {curr_s}~{curr_e}): "
            f"<span style='color:#fde047;font-size:16px;'>{c_tot:,.0f}</span> &nbsp;|&nbsp; "
            f"전월동일({prev_s}~{prev_e}): <b>{p_tot:,.0f}</b> &nbsp;|&nbsp; "
            f"<span style='color:{'#fca5a5' if diff_tot >= 0 else '#93c5fd'};'>차이 {diff_tot:+,.0f}{pct_tot}</span></div>",
            unsafe_allow_html=True
        )

        g_c = df_vc.groupby(["dealer", "hc", "channel"])[m_col].sum().unstack(fill_value=0.0).reset_index()
        if "일반" not in g_c.columns: g_c["일반"] = 0.0
        if "입주" not in g_c.columns: g_c["입주"] = 0.0
        g_c["합계"] = g_c["일반"] + g_c["입주"]
        g_c = g_c.sort_values("합계", ascending=False)

        if not g_c.empty:
            fig_v = go.Figure()
            fig_v.add_trace(go.Bar(name="일반", x=g_c["hc"], y=g_c["일반"], marker_color="#2563eb"))
            fig_v.add_trace(go.Bar(name="입주", x=g_c["hc"], y=g_c["입주"], marker_color="#0d9488"))
            fig_v.update_layout(
                title=dict(text=f"<b>{vtgt} 인원별 {st.session_state['v_metric']} 실적 ({curr_s}~{curr_e})</b>", font=dict(size=15, color="#0f172a")),
                barmode="stack", height=420, plot_bgcolor="white",
                margin=dict(l=20, r=20, t=55, b=35),
                yaxis=dict(gridcolor="#f1f5f9")
            )
            st.plotly_chart(fig_v, use_container_width=True)
            st.dataframe(g_c[["dealer", "hc", "일반", "입주", "합계"]], use_container_width=True, hide_index=True)
        else:
            st.warning("선택하신 조건에 해당하는 VDT 실적이 없습니다.")


# ==============================================================================
# 2부: 상품 종합관리 화면
# ==============================================================================
if cur_screen == "PROD":
    PROD_CAT1_9 = [
        '붙박이장', '드레스룸', '침실침대', '매트리스',
        '소파', '주방(식탁·의자)', '학생방', '서재', '기타'
    ]

    COUPON_6_MAP = {
        '[신학기 OFF] 조이 책상 구매시 단품 할인': '조이책상+단품할인',
        '[OFF 신학기] 조이시리즈 특가': '조이책상할인',
        '[신학기] 조이 집중팩 특가': '조이책상+집중팩할인',
        '[OFF] 조이 집중팩 구매시 의자 20%할인': '집중팩+의자할인',
        '[OFF] 조이 책상 구매시 의자 10% 할인': '조이책상+의자할인',
        '[OFF] 집중팩+의자 구매시 단품 할인': '조이책상+집중팩+단품할인'
    }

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
            'pname_raw', 'igrp_raw', 'mgrp_raw', 'mname_raw', 'umodel_raw', 'mdiv_raw',
            'raw_sq', 'qty_cnt', 'sale_qty', 'is_amt_only', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4',
            'coupon_tag', 'is_fourseason', 'is_fs_567', 'is_bed_q_up', 'is_matt_q_up',
            'is_on_biz', 'is_on_order', 'is_joy_desk', 'is_basic_grp', 'is_sig_grp', 'is_milan_wardrobe'
        ])

    def _find_ae_biz_col_index(df, uniq_headers):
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
            if ('계약현장번호' in r_joined) or ('품목군명' in r_joined and '모델 개발조직' in r_joined):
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

        store_col = '판매처명' if '판매처명' in df.columns else uniq_headers[min(9, max_len-1)]
        hc_col = '대리점영업사원명(SAP)' if '대리점영업사원명(SAP)' in df.columns else uniq_headers[min(10, max_len-1)]

        qty_col = '세트 수량' if '세트 수량' in df.columns else uniq_headers[min(27, max_len-1)]
        sale_qty_col = next((c for c in df.columns if '판매 수량' in c or '판매수량' in c), None)

        if is_sales:
            amt_col = next((c for c in df.columns if '매출액(' in c), None)
            if amt_col is None:
                q_pos = uniq_headers.index(qty_col) if qty_col in uniq_headers else 27
                amt_col = uniq_headers[min(q_pos + 2, max_len - 1)]
        else:
            amt_col = next((c for c in df.columns if '소비자가' in c or 'OMS' in c), None)
            if amt_col is None:
                q_pos = uniq_headers.index(qty_col) if qty_col in uniq_headers else 27
                amt_col = uniq_headers[min(q_pos + 3, max_len - 1)]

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

        p_cls = _col_str_safe(df, '상품분류명', 12)
        pname = _col_str_safe(df, '상품명', 13)
        coupon_col = _col_str_safe(df, '상품쿠폰 혜택명', 15)
        room = _col_str_safe(df, '실구분명', 16)
        igrp = _col_str_safe(df, '품목군명', 17)
        iname = _col_str_safe(df, '품목명', 18)
        mgrp = _col_str_safe(df, '모델그룹명', 19)
        mname = _col_str_safe(df, '모델명', 20)
        umodel = _col_str_safe(df, '상위모델명', 21)
        mdiv = _col_str_safe(df, '모델구분명(수납)', 22)
        set_mgrp = _col_str_safe(df, '세트 모델그룹명', 25)
        set_mname = _col_str_safe(df, '세트 모델명', 26)

        biz_idx = _find_ae_biz_col_index(df, uniq_headers)
        if biz_idx >= 0:
            biz_s = df.iloc[:, biz_idx].astype(str).str.strip()
            df['is_on_biz'] = (biz_s == '온라인사업부') | biz_s.str.contains('온라인사업부', na=False)
        else:
            df['is_on_biz'] = False

        on_keys = set(df.loc[df['is_on_biz'], 'order_key'].unique())
        on_sites = set(df.loc[df['is_on_biz'], 'site_no'].unique())
        df['is_on_order'] = df['order_key'].isin(on_keys) | df['site_no'].isin(on_sites)

        cat1 = pd.Series('기타', index=df.index)
        cat1[room == '서재'] = '서재'
        cat1[igrp == '서재침대'] = '서재'
        cat1[room.isin(['자녀방', '학생방'])] = '학생방'
        cat1[room == '주방'] = '주방(식탁·의자)'
        cat1[igrp.str.contains('소파|리클라이너', na=False)] = '소파'
        cat1[igrp.str.contains('매트리스', na=False)] = '매트리스'
        cat1[igrp == '침실침대'] = '침실침대'
        is_st = (p_cls == '수납')
        is_dr = is_st & (mdiv.str.contains('드레스룸', na=False) | (room == '드레스룸'))
        cat1[is_st & ~is_dr] = '붙박이장'
        cat1[is_dr] = '드레스룸'

        df['cat1'] = cat1
        df['pname_raw'] = pname
        df['igrp_raw'] = igrp
        df['mgrp_raw'] = mgrp
        df['mname_raw'] = mname
        df['umodel_raw'] = umodel
        df['mdiv_raw'] = mdiv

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
            (cat1 == '학생방') &
            igrp.str.contains('책상', na=False) &
            (~igrp.str.contains('의자', na=False)) &
            (mgrp.str.contains('조이', case=False, na=False) | mname.str.contains('조이', case=False, na=False))
        )

        for st_cat, is_d in [('붙박이장', False), ('드레스룸', True)]:
            mask = (df['cat1'] == st_cat)
            if mask.any():
                idx_m = df.index[mask]
                sub_t = pd.DataFrame({
                    'okey': df.loc[idx_m, 'order_key'],
                    'igrp': igrp.loc[idx_m], 'mgrp': mgrp.loc[idx_m],
                    'mname': mname.loc[idx_m], 'umodel': umodel.loc[idx_m],
                    'set_mgrp': set_mgrp.loc[idx_m], 'set_mname': set_mname.loc[idx_m]
                })
                okey_cat2 = {}
                for ok, g in sub_t.groupby('okey', sort=False):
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
                    elif is_d:
                        cands = [x for x in (pure_b['mname'].tolist() + g['mname'].tolist()) if x and 'ACC' not in x]
                        dn = cands[0] if cands else '기타 드레스룸'
                    else:
                        dp = g[g['igrp'].str.contains('도어|SRD', na=False) & ~g['igrp'].str.contains('ACC', na=False)]
                        rc = dp['mname'].tolist() + dp['umodel'].tolist() + g['umodel'].tolist() + g['mname'].tolist()
                        cands = [x.replace(' 판넬', '').strip() for x in rc if x and 'ACC' not in x and x not in ['베이직', '시그니처', 'EURO', 'MILAN', 'BACH']]
                        dn = cands[0] if cands else '기타 붙박이장'
                    okey_cat2[ok] = _norm_storage_name(dn, bg)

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

        kd_mask = (df['cat1'] == '학생방')
        if kd_mask.any():
            idx_kd = df.index[kd_mask]
            ig_kd = igrp.loc[idx_kd]
            in_kd = iname.loc[idx_kd]
            mg_kd = mgrp.loc[idx_kd].str.replace(r'^(자녀방|학생방)\s*', '', regex=True).str.strip()
            mn_kd = mname.loc[idx_kd].str.replace(r'^(자녀방|학생방)\s*', '', regex=True).str.strip()

            is_desk = ig_kd.str.contains('책상', na=False) & ~ig_kd.str.contains('의자', na=False)
            is_aux_desk = is_desk & (in_kd.str.contains('보조', na=False) | mn_kd.str.contains('보조', na=False))
            is_chair = ig_kd.str.contains('의자', na=False)
            is_bed = ig_kd.str.contains('침대', na=False)

            c2_kd = pd.Series('기타', index=idx_kd)
            c2_kd[is_desk] = '책상'
            c2_kd[is_chair] = '의자'
            c2_kd[is_bed] = '침대'

            desk_type = np.where(in_kd.str.contains('일자', na=False), '일자책상',
                        np.where(in_kd.str.contains('단독', na=False), '단독책상',
                        np.where(is_aux_desk, '보조책상(금액만)', '일반책상')))
            prod_d = np.where(mg_kd != '', mg_kd, mn_kd.replace('', '책상'))
            c3_kd = np.where(is_desk, prod_d + ' ' + desk_type,
                    np.where(is_chair | is_bed, mn_kd.replace('', '기본'), '기타'))

            df.loc[idx_kd, 'cat2'] = c2_kd
            df.loc[idx_kd, 'cat3'] = c3_kd
            df.loc[idx_kd, 'qty_cnt'] = np.where(is_desk & ~is_aux_desk, df.loc[idx_kd, 'raw_sq'],
                                   np.where(is_chair | is_bed, df.loc[idx_kd, 'raw_sq'], 0.0))
            df.loc[idx_kd, 'is_amt_only'] = (~is_desk & ~is_chair & ~is_bed) | is_aux_desk

        st_mask = (df['cat1'] == '서재')
        if st_mask.any():
            idx_st = df.index[st_mask]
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
                   'pname_raw', 'igrp_raw', 'mgrp_raw', 'mname_raw', 'umodel_raw', 'mdiv_raw',
                   'raw_sq', 'qty_cnt', 'sale_qty', 'is_amt_only', 'val_k', 'cat1', 'cat2', 'cat3', 'cat4',
                   'coupon_tag', 'is_fourseason', 'is_fs_567', 'is_bed_q_up', 'is_matt_q_up',
                   'is_on_biz', 'is_on_order', 'is_joy_desk', 'is_basic_grp', 'is_sig_grp', 'is_milan_wardrobe']]

    @st.cache_data(ttl=600, show_spinner=False)
    def fetch_product_bundle_v7(has_client):
        info = {"tabs": [], "c_raw_rows": 0, "s_raw_rows": 0, "pc_rows": 0, "ps_rows": 0, "err": ""}
        if not has_client or not client:
            info["err"] = client_diag.get("client_err") or "client 없음"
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

    with st.spinner("📦 상품계약일보 · 상품매출일보 데이터를 불러오는 중입니다..."):
        df_pc, df_ps, p_diag = fetch_product_bundle_v7(client is not None)

    st.caption(
        f"[진단] secrets={client_diag['has_secrets_key']} | client={client is not None} | "
        f"계약원본={p_diag['c_raw_rows']}행(파싱={p_diag['pc_rows']}) | "
        f"매출원본={p_diag['s_raw_rows']}행(파싱={p_diag['ps_rows']}) | "
        f"탭={','.join(p_diag['tabs'][:8])} | 오류={p_diag['err'] or client_diag['client_err'] or '없음'}"
    )

    if df_pc.empty and df_ps.empty:
        msg_extra = f" (시트 탭: {', '.join(p_diag['tabs'])})" if p_diag["tabs"] else ""
        err_extra = f" — 오류: {p_diag['err'] or client_diag['client_err']}" if (p_diag["err"] or client_diag["client_err"]) else ""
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

        if 'p_ref_date' not in st.session_state:
            st.session_state['p_ref_date'] = p_max_d
        if st.session_state['p_ref_date'] < p_min_d: st.session_state['p_ref_date'] = p_min_d
        if st.session_state['p_ref_date'] > p_max_d: st.session_state['p_ref_date'] = p_max_d
        ref_dt = st.session_state['p_ref_date']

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

        all_dts = pd.concat([
            df_pc['dt'] if not df_pc.empty else pd.Series(dtype='object'),
            df_ps['dt'] if not df_ps.empty else pd.Series(dtype='object')
        ]).dropna()
        p_m_lbls = sorted(
            [f"📊 [월마감] {y%100}년 {m}월" for y, m in set((d.year, d.month) for d in all_dts if d <= datetime.now().date())],
            key=lambda s: tuple(map(int, re.findall(r'\d+', s)[:2])),
            reverse=True
        )

        if is_sales_mode:
            p_curr_opts = ref_mtd_opts + p_m_lbls
            p_prev_opts = ["전월동일누적분", "전전월동일누적분", "전년동일누적분", ref_custom_opt] + p_m_lbls
        else:
            p_curr_opts = ref_mtd_opts + p_m_lbls + list(reversed(p_wk_labels))
            p_prev_opts = ["전월동일누적분", "전전월동일누적분", "전년동일누적분", ref_custom_opt] + p_m_lbls + list(reversed(p_wk_labels))

        for pk, pv_i in {
            'p_view_target': '충청호남팀 전체', 'p_hc_dealer_filter': '전체 대리점',
            'p_hc_selector': '✨ 인원별 상세 실적 (선택하세요)',
            'p_curr': ref_curr_mtd, 'p_prev': '전월동일누적분',
            'p_custom_prev_dt': def_c_prev, 'p_custom_curr_dt': ref_dt,
            'p_drill_c1': '🏠 전체 9대 품목',
            'p_drill_c2': '전체', 'p_drill_c3': '전체'
        }.items():
            if pk not in st.session_state: st.session_state[pk] = pv_i

        if st.session_state['p_curr'] not in p_curr_opts:
            st.session_state['p_curr'] = p_curr_opts[0]
        if st.session_state['p_prev'] not in p_prev_opts:
            st.session_state['p_prev'] = p_prev_opts[0]

        def _on_p_curr_change():
            cur_v = st.session_state['p_curr']
            if "[월마감]" in str(cur_v) and cur_v in p_m_lbls:
                idx_m = p_m_lbls.index(cur_v)
                if idx_m + 1 < len(p_m_lbls) and p_m_lbls[idx_m + 1] in p_prev_opts:
                    st.session_state['p_prev'] = p_m_lbls[idx_m + 1]
            elif cur_v in p_wk_labels:
                rev_wk = list(reversed(p_wk_labels))
                idx_w = rev_wk.index(cur_v)
                if idx_w + 1 < len(rev_wk) and rev_wk[idx_w + 1] in p_prev_opts:
                    st.session_state['p_prev'] = rev_wk[idx_w + 1]
            elif cur_v in ref_mtd_opts:
                if "전월동일누적분" in p_prev_opts:
                    st.session_state['p_prev'] = "전월동일누적분"

        def _psv(t): st.session_state['p_view_target'] = t; st.session_state['p_hc_selector'] = '✨ 인원별 상세 실적 (선택하세요)'
        def _poh():
            if st.session_state['p_hc_selector'] != '✨ 인원별 상세 실적 (선택하세요)': st.session_state['p_view_target'] = st.session_state['p_hc_selector']
        def _pbt(t): return "primary" if st.session_state.get('p_view_target') == t else "secondary"

        pvt = st.session_state['p_view_target']
        pt_o, pt_h = st.tabs(["🏢 조직별 비교", "👤 인원별 비교"])
        with pt_o:
            po = st.columns([12, 1.5, 12, 9, 9, 9, 9, 1.5, 12, 9, 9, 9])
            for idx, (lbl, tgt) in enumerate([("전체통합","충청호남팀 전체"), ("|",""), ("충청통합","충청팀 통합"), ("둔산","둔산 대리점"), ("세종","세종 대리점"), ("목포","목포 대리점"), ("충주","충주 대리점"), ("|",""), ("호남통합","호남팀 통합"), ("광양","광양 대리점"), ("익산","익산 대리점"), ("여수","여수 대리점")]):
                with po[idx]:
                    if lbl == "|": st.markdown("<div style='text-align:center;padding-top:5px;color:#cbd5e1;'>|</div>", unsafe_allow_html=True)
                    else: st.button(f"✓ {lbl}" if pvt == tgt else lbl, key=f"ps_o_{idx}", type=_pbt(tgt), on_click=_psv, args=(tgt,), use_container_width=True)
        with pt_h:
            ph_df = pd.concat([
                df_pc[['dealer','hc']] if not df_pc.empty else pd.DataFrame(columns=['dealer','hc']),
                df_ps[['dealer','hc']] if not df_ps.empty else pd.DataFrame(columns=['dealer','hc'])
            ]).drop_duplicates()
            ph_df = ph_df[(ph_df['hc']!='') & (~ph_df['hc'].isin(EXCLUDED_HCS))].sort_values(['dealer','hc'])
            hc_c1, hc_c2 = st.columns([3.5, 8.5])
            with hc_c1: p_df_sel = st.selectbox("대리점", ["전체 대리점","둔산","세종","목포","충주","광양","익산","여수"], key="p_hc_dealer_filter", label_visibility="collapsed")
            with hc_c2:
                h_opts = ["✨ 인원별 상세 실적 (선택하세요)"] + [f"👤 {r['dealer']} - {r['hc']}" for _, r in ph_df.iterrows() if p_df_sel=="전체 대리점" or r['dealer']==p_df_sel]
                if st.session_state['p_hc_selector'] not in h_opts: st.session_state['p_hc_selector'] = h_opts[0]
                st.selectbox("인원", h_opts, key="p_hc_selector", on_change=_poh, label_visibility="collapsed")

        is_cp = (st.session_state['p_prev'] == ref_custom_opt)
        if is_cp:
            cols_q = st.columns([1.8, 3.0, 1.7, 3.3, 2.2])
            with cols_q[0]:
                st.markdown("<div style='padding-top:26px;font-weight:800;font-size:13.5px;color:#334155;'>📅 기간 비교</div>", unsafe_allow_html=True)
            with cols_q[1]:
                st.markdown("<div style='color:#475569;font-size:12px;font-weight:800;margin-bottom:4px;'>⬅️ 비교 기준</div>", unsafe_allow_html=True)
                p_sp = st.selectbox("비교", p_prev_opts, index=p_prev_opts.index(st.session_state['p_prev']), key="p_prev", label_visibility="collapsed")
            with cols_q[2]:
                st.markdown("<div style='color:#1e3a8a;font-size:12px;font-weight:800;margin-bottom:4px;'>비교일 지정</div>", unsafe_allow_html=True)
                p_cdt = st.date_input("비교일", value=st.session_state['p_custom_prev_dt'], min_value=p_min_d, max_value=p_max_d, key="p_custom_prev_dt", label_visibility="collapsed")
            with cols_q[3]:
                st.markdown("<div style='color:#991b1b;font-size:12px;font-weight:800;margin-bottom:4px;'>➡️ 조회 기준</div>", unsafe_allow_html=True)
                p_sc = st.selectbox("조회", p_curr_opts, index=p_curr_opts.index(st.session_state['p_curr']), key="p_curr", on_change=_on_p_curr_change, label_visibility="collapsed")
            with cols_q[4]:
                st.markdown("<div style='color:#0f172a;font-size:12px;font-weight:800;margin-bottom:4px;'>📅 조회일 달력</div>", unsafe_allow_html=True)
                p_qdt = st.date_input("조회일", value=st.session_state['p_custom_curr_dt'], min_value=p_min_d, max_value=p_max_d, key="p_custom_curr_dt", label_visibility="collapsed")
        else:
            p_cdt = st.session_state['p_custom_prev_dt']
            cols_q = st.columns([1.8, 3.8, 4.0, 2.4])
            with cols_q[0]:
                st.markdown("<div style='padding-top:26px;font-weight:800;font-size:13.5px;color:#334155;'>📅 기간 비교</div>", unsafe_allow_html=True)
            with cols_q[1]:
                st.markdown("<div style='color:#475569;font-size:12px;font-weight:800;margin-bottom:4px;'>⬅️ 비교 기준</div>", unsafe_allow_html=True)
                p_sp = st.selectbox("비교", p_prev_opts, index=p_prev_opts.index(st.session_state['p_prev']), key="p_prev", label_visibility="collapsed")
            with cols_q[2]:
                st.markdown("<div style='color:#991b1b;font-size:12px;font-weight:800;margin-bottom:4px;'>➡️ 조회 기준</div>", unsafe_allow_html=True)
                p_sc = st.selectbox("조회", p_curr_opts, index=p_curr_opts.index(st.session_state['p_curr']), key="p_curr", on_change=_on_p_curr_change, label_visibility="collapsed")
            with cols_q[3]:
                st.markdown("<div style='color:#0f172a;font-size:12px;font-weight:800;margin-bottom:4px;'>📅 조회일 달력</div>", unsafe_allow_html=True)
                p_qdt = st.date_input("조회일", value=st.session_state['p_custom_curr_dt'], min_value=p_min_d, max_value=p_max_d, key="p_custom_curr_dt", label_visibility="collapsed")

        prev_qdt = st.session_state.get('_prev_p_custom_curr_dt', ref_dt)
        if p_qdt != prev_qdt:
            st.session_state['_prev_p_custom_curr_dt'] = p_qdt
            st.session_state['p_use_custom_curr_dt'] = (p_qdt != ref_dt)
        elif p_sc != ref_curr_mtd:
            st.session_state['p_use_custom_curr_dt'] = False

        def _rng(lbl, custom_d=None):
            if lbl == ref_curr_mtd:
                if custom_d is not None and st.session_state.get('p_use_custom_curr_dt', False):
                    return custom_d.replace(day=1), custom_d
                return ref_dt.replace(day=1), ref_dt
            if lbl == "전월동일누적분": d = get_prev_month_date(ref_dt, 1); return d.replace(day=1), d
            if lbl == "전전월동일누적분": d = get_prev_month_date(ref_dt, 2); return d.replace(day=1), d
            if lbl == "전년동일누적분":
                try: d = datetime(ref_dt.year-1, ref_dt.month, ref_dt.day).date()
                except: d = datetime(ref_dt.year-1, ref_dt.month, ref_dt.day-1).date()
                return d.replace(day=1), d
            if lbl == ref_custom_opt: return p_cdt.replace(day=1), p_cdt
            if lbl in p_wk_labels: i = p_wk_labels.index(lbl); return p_wk_ranges[i][0], p_wk_ranges[i][1]
            nums = re.findall(r'\d+', str(lbl))
            if len(nums) >= 2: yy, mm = 2000+int(nums[0]), int(nums[1]); return datetime(yy, mm, 1).date(), datetime(yy, mm, calendar.monthrange(yy, mm)[1]).date()
            return ref_dt.replace(day=1), ref_dt

        ps_d, pe_d = _rng(p_sp)
        cs_d, ce_d = _rng(p_sc, p_qdt)
        p_disp = f"[{p_cdt.month}/{p_cdt.day}일]지정누적" if p_sp == ref_custom_opt else str(p_sp)
        c_disp = f"[{p_qdt.month}/{p_qdt.day}일]지정누적" if (p_sc == ref_curr_mtd and st.session_state.get('p_use_custom_curr_dt', False)) else str(p_sc)
        pvt = st.session_state['p_view_target']

        def _flt(src, sd, ed):
            if src is None or src.empty: return _empty_prod_df()
            sub = src[(src['dt']>=sd) & (src['dt']<=ed)]
            if pvt == "충청호남팀 전체": return sub
            if pvt == "충청팀 통합": return sub[sub['dealer'].isin(REGION_MAP["충청상권"])]
            if pvt == "호남팀 통합": return sub[sub['dealer'].isin(REGION_MAP["호남상권"])]
            if "대리점" in pvt: return sub[sub['dealer']==pvt.replace(" 대리점","").strip()]
            return sub[sub['hc']==pvt.replace("👤 ","").split(" - ")[-1].strip()]

        src_active = df_ps if is_sales_mode else df_pc
        f_prev = _flt(src_active, ps_d, pe_d)
        f_curr = _flt(src_active, cs_d, ce_d)

        st.markdown(
            "<div style='border-top:1.5px solid #cbd5e1;padding-top:8px;margin-top:8px;margin-bottom:6px;display:flex;align-items:center;flex-wrap:wrap;gap:10px;'>"
            "<span style='font-size:15px;font-weight:900;color:#0f172a;'>🛋️ 9대 품목 및 하위카테고리</span>"
            f"<span style='color:#1e3a8a;font-size:12.5px;font-weight:800;'>| 조회: {cs_d} ~ {ce_d}</span>"
            f"<span style='color:#065f46;font-size:12.5px;font-weight:800;'>| 비교: {ps_d} ~ {pe_d}</span></div>",
            unsafe_allow_html=True
        )

        def _select_cat1(c1_val):
            st.session_state['p_drill_c1'] = c1_val
            st.session_state['p_drill_c2'] = '전체'
            st.session_state['p_drill_c3'] = '전체'

        cat1_btn_list = ['🏠 전체 9대 품목'] + PROD_CAT1_9
        c1_cols = st.columns(5)
        for idx_b, b_lbl in enumerate(cat1_btn_list):
            with c1_cols[idx_b % 5]:
                is_act_b = (st.session_state['p_drill_c1'] == b_lbl)
                st.button(
                    f"✓ {b_lbl}" if is_act_b else b_lbl,
                    key=f"p_c1_btn_{idx_b}",
                    type="primary" if is_act_b else "secondary",
                    on_click=_select_cat1,
                    args=(b_lbl,),
                    use_container_width=True
                )

        dc1, dc2, dc3 = st.session_state['p_drill_c1'], st.session_state['p_drill_c2'], st.session_state['p_drill_c3']

        if dc1 != '🏠 전체 9대 품목':
            u1 = pd.concat([f_curr[f_curr['cat1']==dc1], f_prev[f_prev['cat1']==dc1]], ignore_index=True)
            if dc1 in ['매트리스', '침실침대']:
                c2_l = ['Q↑', 'SS']
            elif dc1 == '소파':
                c2_l = ['일반소파', '리클라이너']
            elif dc1 == '학생방':
                c2_l = ['책상', '의자', '침대', '기타']
            elif dc1 == '서재':
                c2_l = ['책상', '의자', '서재침대', '기타']
            else:
                c2_l = [k for k in u1.groupby('cat2')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()]

            n1, n2, n3 = st.columns([5.2, 3.2, 1.6])
            with n1:
                c2_o = ['전체'] + c2_l
                if dc2 not in c2_o: st.session_state['p_drill_c2'] = '전체'
                dc2 = st.selectbox("2단계 하위카테고리", c2_o, key="p_drill_c2", on_change=lambda: st.session_state.update({'p_drill_c3':'전체'}), label_visibility="collapsed")
            with n2:
                if dc2 != '전체' and dc1 in ['매트리스', '침실침대']:
                    u2 = u1[u1['cat2']==dc2] if not u1.empty else pd.DataFrame()
                    c3_base = ['포시즌 5', '포시즌 6', '포시즌 7', '그외 매트리스'] if dc1 == '매트리스' else []
                    c3_dyn = [k for k in u2.groupby('cat3')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()] if not u2.empty else []
                    c3_o = ['전체'] + [x for x in c3_base if x in c3_dyn or dc1=='매트리스'] + [x for x in c3_dyn if x not in c3_base]
                    if dc3 not in c3_o: st.session_state['p_drill_c3'] = '전체'
                    dc3 = st.selectbox("3단계 세부라인", c3_o, key="p_drill_c3", label_visibility="collapsed")
                elif dc2 != '전체' and dc1 == '소파':
                    u2 = u1[u1['cat2']==dc2] if not u1.empty else pd.DataFrame()
                    c3_o = ['전체'] + ([k for k in u2.groupby('cat3')['val_k'].sum().sort_values(ascending=False).index.tolist() if str(k).strip()] if not u2.empty else [])
                    if dc3 not in c3_o: st.session_state['p_drill_c3'] = '전체'
                    dc3 = st.selectbox("3단계(제품선택)", c3_o, key="p_drill_c3", label_visibility="collapsed")
                else:
                    dc3 = '전체'
            with n3:
                b1, b2 = st.columns(2)
                with b1: st.button("↩️ 상위", on_click=lambda: st.session_state.update({'p_drill_c3':'전체'} if st.session_state['p_drill_c3']!='전체' else ({'p_drill_c2':'전체'} if st.session_state['p_drill_c2']!='전체' else {'p_drill_c1':'🏠 전체 9대 품목'})), use_container_width=True)
                with b2: st.button("🏠 전체", on_click=lambda: st.session_state.update({'p_drill_c1':'🏠 전체 9대 품목','p_drill_c2':'전체','p_drill_c3':'전체'}), use_container_width=True, type="primary")

            path_txt = f"전체 9대 품목 > {dc1}" + (f" > {dc2}" if dc2 != '전체' else "") + (f" > {dc3}" if dc3 != '전체' else "")
            st.markdown(f"<div style='font-size:12.5px;font-weight:800;color:#334155;margin:2px 0 6px 2px;'>📂 현재 경로: <span style='color:#0f172a;'>{path_txt}</span></div>", unsafe_allow_html=True)

        def _slc_prod(df_x):
            if df_x is None or df_x.empty:
                return _empty_prod_df(), 0.0
            if dc1 == '🏠 전체 9대 품목':
                out = df_x.copy()
                out['grp_key'] = out['cat1']
                return out, float(df_x['val_k'].sum())
            d1 = df_x[df_x['cat1']==dc1].copy()
            den = float(d1['val_k'].sum())
            if dc2 == '전체':
                d1['grp_key'] = d1['cat2']
                return d1, den
            d2 = d1[d1['cat2']==dc2].copy()
            if dc3 != '전체' and dc1 in ['매트리스', '침실침대', '소파']:
                d3 = d2[d2['cat3']==dc3].copy()
                d3['grp_key'] = d3['cat4']
                return d3, den
            d2['grp_key'] = d2['cat3']
            return d2, den

        sp_df, den_p = _slc_prod(f_prev)
        sc_df, den_c = _slc_prod(f_curr)

        def _ag_prod(df_g):
            if df_g is None or df_g.empty:
                return pd.DataFrame(columns=['q','st','v','amt_only'])
            return df_g.groupby('grp_key').agg(
                q=('qty_cnt','sum'),
                st=('order_key','nunique'),
                v=('val_k','sum'),
                amt_only=('is_amt_only','all')
            )

        ap, ac = _ag_prod(sp_df), _ag_prod(sc_df)

        def _cmp_str(a, b):
            d = a - b
            if abs(d) < 0.05:
                return "비교 -", "#475569"
            pct_s = f" ({d/abs(b)*100:+.0f}%)" if b > 0 else ""
            if d > 0:
                return f"비교 +{d:,.0f}{pct_s} ▲", "#dc2626"
            return f"비교 {d:,.0f}{pct_s} ▼", "#2563eb"

        extra_summary_rows = []
        if dc1 == '🏠 전체 9대 품목':
            keys_show = PROD_CAT1_9
        elif dc1 == '학생방' and dc2 == '전체':
            order_kd = ['책상', '의자', '침대', '기타']
            all_k = set(ac.index)|set(ap.index)
            keys_show = [x for x in order_kd if x in all_k] + [x for x in all_k if x not in order_kd]
        elif dc1 == '매트리스' and dc2 == '전체':
            all_k = set(ac.index)|set(ap.index)
            keys_show = [x for x in ['Q↑', 'SS'] if x in all_k] + [x for x in all_k if x not in ['Q↑', 'SS']]
        elif dc1 == '매트리스' and dc2 != '전체' and dc3 == '전체':
            all_k = set(ac.index)|set(ap.index)
            fs_ord = ['포시즌 5', '포시즌 6', '포시즌 7']
            keys_show = [x for x in fs_ord if x in all_k] + ([x for x in all_k if x not in fs_ord and x != '그외 매트리스']) + (['그외 매트리스'] if '그외 매트리스' in all_k else [])

            def _sum_fs(sl_d, is_fs_target):
                if sl_d is None or sl_d.empty or 'is_fourseason' not in sl_d.columns: return 0.0, 0.0
                sub_f = sl_d[sl_d['is_fourseason'].astype(bool) == is_fs_target]
                return float(sub_f['qty_cnt'].sum()), float(sub_f['val_k'].sum())

            fs_pq, fs_pv = _sum_fs(f_prev[f_prev['cat1']=='매트리스'] if not f_prev.empty else _empty_prod_df(), True)
            fs_cq, fs_cv = _sum_fs(f_curr[f_curr['cat1']=='매트리스'] if not f_curr.empty else _empty_prod_df(), True)
            ot_pq, ot_pv = _sum_fs(f_prev[f_prev['cat1']=='매트리스'] if not f_prev.empty else _empty_prod_df(), False)
            ot_cq, ot_cv = _sum_fs(f_curr[f_curr['cat1']=='매트리스'] if not f_curr.empty else _empty_prod_df(), False)

            for lbl_s, pq_s, pv_s, cq_s, cv_s in [
                ("★ 포시즌 합계", fs_pq, fs_pv, fs_cq, fs_cv),
                ("★ 그외 매트 합계", ot_pq, ot_pv, ot_cq, ot_cv)
            ]:
                cu_s = (cv_s/(cq_s*10.0)) if cq_s > 0 else 0.0
                csh_s = (cv_s/den_c*100.0) if den_c > 0 else 0.0
                psh_s = (pv_s/den_p*100.0) if den_p > 0 else 0.0
                dtg_s, _ = _cmp_str(cv_s, pv_s)
                extra_summary_rows.append({
                    'item': lbl_s, 'amt_only': False,
                    'pq': pq_s, 'pv': pv_s, 'psh': psh_s,
                    'cq': cq_s, 'cv': cv_s, 'csh': csh_s, 'cu': cu_s,
                    'diff_v': cv_s - pv_s, 'diff_tag': dtg_s, 'is_sum_row': True
                })
        else:
            keys_show = sorted(list(set(ac.index)|set(ap.index)), key=lambda k: (ac.loc[k,'v'] if k in ac.index else 0.0), reverse=True)

        sh_lbl = "9대 품목 전체 대비" if dc1 == '🏠 전체 9대 품목' else f"[{dc1}] 전체 대비"

        rows_p = []
        for k in keys_show:
            pq, pv_v = (float(ap.loc[k,'q']), float(ap.loc[k,'v'])) if k in ap.index else (0.0, 0.0)
            cq, cst, cv_v = (float(ac.loc[k,'q']), int(ac.loc[k,'st']), float(ac.loc[k,'v'])) if k in ac.index else (0.0, 0, 0.0)
            ao_flag = bool(ac.loc[k,'amt_only']) if k in ac.index else (bool(ap.loc[k,'amt_only']) if k in ap.index else False)

            cu = (cv_v/(cq*10.0)) if cq>0 else ((cv_v/(cst*10.0)) if cst>0 else 0.0)
            p_sh = (pv_v/den_p*100.0) if den_p>0 else 0.0
            c_sh = (cv_v/den_c*100.0) if den_c>0 else 0.0
            diff_tag, _ = _cmp_str(cv_v, pv_v)

            rows_p.append({
                'item': k, 'amt_only': ao_flag,
                'pq': pq, 'pv': pv_v, 'psh': p_sh,
                'cq': cq, 'cv': cv_v, 'csh': c_sh, 'cu': cu,
                'diff_v': cv_v - pv_v, 'diff_tag': diff_tag, 'is_sum_row': False
            })
        rows_p.extend(extra_summary_rows)
        dp_tbl = pd.DataFrame(rows_p)

        cur_view_q = float(dp_tbl[~dp_tbl['is_sum_row']]['cq'].sum()) if not dp_tbl.empty else 0.0
        cur_view_v = float(dp_tbl[~dp_tbl['is_sum_row']]['cv'].sum()) if not dp_tbl.empty else 0.0
        cur_view_u = (cur_view_v/(cur_view_q*10.0)) if cur_view_q > 0 else 0.0

        prev_view_q = float(dp_tbl[~dp_tbl['is_sum_row']]['pq'].sum()) if not dp_tbl.empty else 0.0
        prev_view_v = float(dp_tbl[~dp_tbl['is_sum_row']]['pv'].sum()) if not dp_tbl.empty else 0.0
        prev_view_u = (prev_view_v/(prev_view_q*10.0)) if prev_view_q > 0 else 0.0

        scope_curr = f_curr if dc1 == '🏠 전체 9대 품목' else f_curr[f_curr['cat1']==dc1]
        scope_prev = f_prev if dc1 == '🏠 전체 9대 품목' else f_prev[f_prev['cat1']==dc1]

        on_v, on_q = 0.0, 0.0
        if not scope_curr.empty and 'is_on_biz' in scope_curr.columns:
            for _, r_on in scope_curr[scope_curr['is_on_biz'].astype(bool)].iterrows():
                on_v += float(r_on['val_k'])
                on_q += float(r_on['raw_sq'])
        on_pct = (on_v / cur_view_v * 100.0) if cur_view_v > 0 else 0.0

        on_pv, on_pq = 0.0, 0.0
        if not scope_prev.empty and 'is_on_biz' in scope_prev.columns:
            for _, r_op in scope_prev[scope_prev['is_on_biz'].astype(bool)].iterrows():
                on_pv += float(r_op['val_k'])
                on_pq += float(r_op['raw_sq'])
        on_ppct = (on_pv / prev_view_v * 100.0) if prev_view_v > 0 else 0.0

        view_loc = "전체 9대 품목 총합" if dc1 == '🏠 전체 9대 품목' else f"{dc1}" + (f" > {dc2}" if dc2!='전체' else "") + (f" > {dc3}" if dc3!='전체' else "") + " 총합"
        mode_kr = "매출" if is_sales_mode else "계약"
        v_cmp_s, v_cmp_c = _cmp_str(cur_view_v, prev_view_v)
        on_cmp_s, on_cmp_c = _cmp_str(on_v, on_pv)

        st.markdown(
            f"<div style='background:#0f172a;color:white;padding:11px 16px;border-radius:8px;margin:8px 0 10px 0;line-height:1.55;'>"
            f"<div style='font-size:14.5px;font-weight:900;'>📦 {view_loc}({mode_kr}): "
            f"<span style='color:#fde047;font-size:16px;'>{cur_view_v:,.0f}</span> "
            f"<span style='color:#93c5fd;font-size:13.5px;'>({cur_view_q:,.0f}개 · 객단가 {cur_view_u:,.0f}만)</span>"
            f" &nbsp;<span style='color:#7dd3fc;font-size:13.5px;font-weight:900;'>| ON: {on_v:,.0f} ({on_pct:.1f}% · {on_q:,.0f}개)</span>"
            f" &nbsp;·&nbsp; 비교기준({p_disp}): <span style='color:#e2e8f0;font-weight:900;'>{prev_view_v:,.0f} ({prev_view_q:,.0f}개 · 객단가 {prev_view_u:,.0f}만)</span>"
            f" &nbsp;·&nbsp; <span style='color:{v_cmp_c};font-weight:900;'>{v_cmp_s}</span></div>"
            f"<div style='font-size:12.5px;color:#cbd5e1;margin-top:3px;'>비교 ON: {on_pv:,.0f} ({on_ppct:.1f}% · {on_pq:,.0f}개) &nbsp;|&nbsp; ON {on_cmp_s}</div></div>",
            unsafe_allow_html=True
        )

        if dc1 == '소파':
            sf_c = f_curr[f_curr['cat1']=='소파'].copy() if not f_curr.empty else _empty_prod_df()
            sf_p = f_prev[f_prev['cat1']=='소파'].copy() if not f_prev.empty else _empty_prod_df()
            sf_tot_v = float(sf_c['val_k'].sum()) if not sf_c.empty else 0.0
            norm_sf_v = float(sf_c[sf_c['cat2']=='일반소파']['val_k'].sum()) if not sf_c.empty else 0.0
            recl_sf_v = float(sf_c[sf_c['cat2']=='리클라이너']['val_k'].sum()) if not sf_c.empty else 0.0
            norm_sf_pct = (norm_sf_v / sf_tot_v * 100.0) if sf_tot_v > 0 else 0.0
            recl_sf_pct = (recl_sf_v / sf_tot_v * 100.0) if sf_tot_v > 0 else 0.0

            sf_ptot_v = float(sf_p['val_k'].sum()) if not sf_p.empty else 0.0
            norm_sf_pv = float(sf_p[sf_p['cat2']=='일반소파']['val_k'].sum()) if not sf_p.empty else 0.0
            recl_sf_pv = float(sf_p[sf_p['cat2']=='리클라이너']['val_k'].sum()) if not sf_p.empty else 0.0
            norm_sf_ppct = (norm_sf_pv / sf_ptot_v * 100.0) if sf_ptot_v > 0 else 0.0
            recl_sf_ppct = (recl_sf_pv / sf_ptot_v * 100.0) if sf_ptot_v > 0 else 0.0

            st.markdown(
                f"<div style='border-left:3px solid #6366f1;padding:4px 0 4px 12px;margin:4px 0 10px 0;font-size:13.5px;font-weight:800;color:#0f172a;'>"
                f"🛋️ 하위구분 비중 — 일반소파 <b>{norm_sf_v:,.0f} ({norm_sf_pct:.1f}%)</b> [비교 {norm_sf_ppct:.1f}%] · "
                f"리클라이너 <b>{recl_sf_v:,.0f} ({recl_sf_pct:.1f}%)</b> [비교 {recl_sf_ppct:.1f}%]</div>",
                unsafe_allow_html=True
            )

        if dc1 == '붙박이장' and not is_sales_mode:
            b_curr = f_curr[f_curr['cat1']=='붙박이장'].copy() if not f_curr.empty else _empty_prod_df()
            b_prev = f_prev[f_prev['cat1']=='붙박이장'].copy() if not f_prev.empty else _empty_prod_df()
            b_tot_v = float(b_curr['val_k'].sum()) if not b_curr.empty else 0.0
            bp_tot_v = float(b_prev['val_k'].sum()) if not b_prev.empty else 0.0

            def _sig_order_amt(df_b):
                if df_b.empty: return 0.0
                s_ords = set()
                for ok, g in df_b.groupby('order_key'):
                    has_s = g['is_sig_grp'].astype(bool).any()
                    has_bd = g['mdiv_raw'].str.contains('붙박이장|도어', na=False).any() or g['igrp_raw'].str.contains('도어|SRD', na=False).any()
                    if has_s and has_bd:
                        s_ords.add(ok)
                return float(df_b[df_b['order_key'].isin(s_ords)]['val_k'].sum())

            sig_ord_v = _sig_order_amt(b_curr)
            sig_ord_pct = (sig_ord_v / b_tot_v * 100.0) if b_tot_v > 0 else 0.0
            sig_p_ord_v = _sig_order_amt(b_prev)
            sig_p_ord_pct = (sig_p_ord_v / bp_tot_v * 100.0) if bp_tot_v > 0 else 0.0

            bas_v = float(b_curr[b_curr['is_basic_grp'].astype(bool)]['val_k'].sum()) if not b_curr.empty else 0.0
            sg_v = float(b_curr[b_curr['is_sig_grp'].astype(bool)]['val_k'].sum()) if not b_curr.empty else 0.0
            ml_v = float(b_curr[b_curr['is_milan_wardrobe'].astype(bool)]['val_k'].sum()) if not b_curr.empty else 0.0

            bas_pct = (bas_v / b_tot_v * 100.0) if b_tot_v > 0 else 0.0
            sg_pct = (sg_v / b_tot_v * 100.0) if b_tot_v > 0 else 0.0
            ml_pct = (ml_v / b_tot_v * 100.0) if b_tot_v > 0 else 0.0

            st.markdown(
                f"<div style='border-left:3px solid #2563eb;padding:4px 0 4px 12px;margin:4px 0 10px 0;line-height:1.55;'>"
                f"<div style='font-size:13.5px;font-weight:900;color:#0f172a;'>🗄️ 시그니처 붙박이장(도어포함) 오더 비중: "
                f"<span style='color:#1d4ed8;font-size:15px;'>{sig_ord_pct:.1f}%</span> "
                f"<span style='font-size:12.5px;color:#334155;'>({sig_ord_v:,.0f} / 전체 {b_tot_v:,.0f} · 비교 {sig_p_ord_pct:.1f}%)</span></div>"
                f"<div style='font-size:13px;font-weight:800;color:#1e293b;'>"
                f"베이직 <b>{bas_v:,.0f} ({bas_pct:.1f}%)</b> · "
                f"시그니처 <b>{sg_v:,.0f} ({sg_pct:.1f}%)</b> · "
                f"밀란옷장 <b>{ml_v:,.0f} ({ml_pct:.1f}%)</b></div></div>",
                unsafe_allow_html=True
            )

        if dc1 == '매트리스' and not is_sales_mode:
            m_curr_sub = f_curr[f_curr['cat1']=='매트리스'] if not f_curr.empty else _empty_prod_df()
            fs567_c = m_curr_sub[m_curr_sub['is_fs_567'].astype(bool)] if not m_curr_sub.empty else _empty_prod_df()
            fs567_q = float(fs567_c['qty_cnt'].sum()) if not fs567_c.empty else 0.0
            fs567_v = float(fs567_c['val_k'].sum()) if not fs567_c.empty else 0.0

            def _calc_combo_rate(df_src):
                if df_src is None or df_src.empty:
                    return 0.0, 0.0, 0.0
                req = {'is_bed_q_up', 'is_matt_q_up', 'order_key', 'qty_cnt'}
                if not req.issubset(set(df_src.columns)):
                    return 0.0, 0.0, 0.0
                bed_q_ord = df_src[df_src['is_bed_q_up'].astype(bool)].groupby('order_key')['qty_cnt'].sum()
                matt_q_ord = df_src[df_src['is_matt_q_up'].astype(bool)].groupby('order_key')['qty_cnt'].sum()
                tot_b_q = float(bed_q_ord.sum()) if not bed_q_ord.empty else 0.0
                orders_with_mq = set(matt_q_ord[matt_q_ord > 0].index) if not matt_q_ord.empty else set()
                matched_b_q = float(bed_q_ord[bed_q_ord.index.isin(orders_with_mq)].sum()) if not bed_q_ord.empty else 0.0
                pct_r = (matched_b_q / tot_b_q * 100.0) if tot_b_q > 0 else 0.0
                return pct_r, matched_b_q, tot_b_q

            c_combo_pct, c_matched_q, c_tot_b_q = _calc_combo_rate(f_curr)
            p_combo_pct, _, _ = _calc_combo_rate(f_prev)
            st.markdown(
                f"<div style='border-left:3px solid #16a34a;padding:4px 0 4px 12px;margin:4px 0 10px 0;font-size:13.5px;font-weight:900;color:#0f172a;'>"
                f"포시즌 5·6·7 합산: <span style='color:#15803d;'>{fs567_v:,.0f} ({fs567_q:,.0f}개)</span> &nbsp;|&nbsp; "
                f"침실침대(Q↑) + 매트리스(Q↑) 동시 구매율: <span style='color:#15803d;font-size:15px;'>{c_combo_pct:.1f}%</span> "
                f"<span style='font-size:12.5px;color:#334155;'>(침대 Q↑ {c_tot_b_q:,.0f}개 중 매트 Q↑ 동반 {c_matched_q:,.0f}개 · 비교 {p_combo_pct:.1f}%)</span></div>",
                unsafe_allow_html=True
            )

        if dc1 == '학생방' and not is_sales_mode:
            def _calc_coupon_summary(df_sub):
                if df_sub is None or df_sub.empty:
                    return 0.0, {}
                jd_df = df_sub[df_sub['is_joy_desk'].astype(bool)]
                joy_base_cnt = float(jd_df['qty_cnt'].sum()) if not jd_df.empty else 0.0
                if joy_base_cnt <= 0 and not jd_df.empty:
                    joy_base_cnt = float(jd_df['order_key'].nunique())

                res = {}
                c2_df = df_sub[df_sub['coupon_tag'] == '조이책상할인']
                res['조이책상할인'] = {
                    'cnt': int(c2_df['order_key'].nunique()) if not c2_df.empty else 0,
                    'qty': float(c2_df['qty_cnt'].sum()) if not c2_df.empty else 0.0,
                    'pct': None,
                    'multi_sets': 0
                }

                for t_name in ['조이책상+집중팩할인', '집중팩+의자할인', '조이책상+집중팩+단품할인']:
                    sub_t = df_sub[df_sub['coupon_tag'] == t_name]
                    if sub_t.empty:
                        res[t_name] = {'cnt': 0, 'qty': 0.0, 'pct': 0.0, 'multi_sets': 0}
                        continue
                    ok_cnt = 0
                    multi_2plus = 0
                    for ok, g_ok in sub_t.groupby('order_key'):
                        ok_cnt += 1
                        p_col = g_ok['pname_raw'].astype(str)
                        c_holder = int(p_col.str.contains('거치대', na=False).sum())
                        c_acc = int(p_col.str.contains(r'책상장\s*ACC', regex=True, na=False).sum())
                        c_light = int(p_col.str.contains('책상조명', na=False).sum())
                        pos_c = [x for x in [c_holder, c_acc, c_light] if x > 0]
                        set_est = max(pos_c) if pos_c else max(1, int(round(float(g_ok['sale_qty'].sum()))))
                        if set_est >= 2:
                            multi_2plus += 1
                    pct_val = (ok_cnt / joy_base_cnt * 100.0) if joy_base_cnt > 0 else 0.0
                    res[t_name] = {'cnt': ok_cnt, 'qty': float(ok_cnt), 'pct': pct_val, 'multi_sets': multi_2plus}
                return joy_base_cnt, res

            jb_c, cp_c = _calc_coupon_summary(f_curr)
            jb_p, cp_p = _calc_coupon_summary(f_prev)
            is_wk_view = ("▪️" in str(p_sc)) or ("▪️" in str(p_sp))

            cp_lines = []
            if is_wk_view:
                w_cn = p_sc.split("(")[0].replace("▪️", "").strip()
                w_pn = p_sp.split("(")[0].replace("▪️", "").strip()
                wk_badge_2 = (
                    f"<span style='background:#dbeafe;color:#1e3a8a;border:1px solid #60a5fa;padding:1px 7px;border-radius:5px;font-weight:900;'>{w_cn} {cp_c['조이책상할인']['cnt']}개</span>"
                    f" / "
                    f"<span style='background:#e2e8f0;color:#0f172a;border:1px solid #94a3b8;padding:1px 7px;border-radius:5px;font-weight:900;'>{w_pn} {cp_p['조이책상할인']['cnt']}개</span>"
                )
                cp_lines.append(f"<b>조이책상할인</b>: {wk_badge_2}")
            else:
                cp_lines.append(f"<b>조이책상할인</b>: <span style='background:#dbeafe;color:#1e3a8a;padding:1px 7px;border-radius:5px;font-weight:900;'>{cp_c['조이책상할인']['cnt']}개</span>")

            for k_cp in ['조이책상+집중팩할인', '집중팩+의자할인', '조이책상+집중팩+단품할인']:
                info_c = cp_c[k_cp]
                info_p = cp_p[k_cp]
                m_note = f" <span style='color:#c2410c;font-weight:900;'>(2set 구매 {info_c['multi_sets']}개)</span>" if info_c['multi_sets'] > 0 else ""
                if is_wk_view:
                    w_cn = p_sc.split("(")[0].replace("▪️", "").strip()
                    w_pn = p_sp.split("(")[0].replace("▪️", "").strip()
                    wk_badge_k = (
                        f"<span style='background:#fee2e2;color:#991b1b;border:1px solid #f87171;padding:1px 7px;border-radius:5px;font-weight:900;'>{w_cn} {info_c['cnt']}개 ({info_c['pct']:.1f}%)</span>"
                        f" / "
                        f"<span style='background:#e2e8f0;color:#0f172a;border:1px solid #94a3b8;padding:1px 7px;border-radius:5px;font-weight:900;'>{w_pn} {info_p['cnt']}개 ({info_p['pct']:.1f}%)</span>"
                    )
                    cp_lines.append(f"<b>{k_cp}</b>: {wk_badge_k}{m_note}")
                else:
                    cp_lines.append(f"<b>{k_cp}</b>: <span style='background:#fee2e2;color:#991b1b;padding:1px 7px;border-radius:5px;font-weight:900;'>{info_c['cnt']}개 ({info_c['pct']:.1f}%)</span>{m_note}")

            st.markdown(
                f"<div style='border-left:3px solid #f97316;padding:4px 0 4px 12px;margin:4px 0 8px 0;'>"
                f"<div style='font-size:13px;font-weight:900;color:#9a3412;'>🎟️ 학생방 조이 쿠폰 현황 (조이책상 기준 {jb_c:,.0f}개)</div>"
                f"<div style='font-size:12.5px;color:#0f172a;margin-top:3px;line-height:1.55;'>" + " &nbsp;·&nbsp; ".join(cp_lines) + "</div></div>",
                unsafe_allow_html=True
            )

            if dc2 == '책상':
                desk_c = f_curr[
                    (f_curr['cat1']=='학생방') &
                    (f_curr['cat2']=='책상')
                ].copy() if not f_curr.empty else _empty_prod_df()
                if not desk_c.empty:
                    desk_c['series_lbl'] = desk_c['mgrp_raw'].replace('', '기타책상')
                    d_grp = desk_c.groupby('series_lbl').agg(
                        q=('qty_cnt', 'sum'),
                        v=('val_k', 'sum')
                    ).sort_values('v', ascending=False)
                    d_items = [
                        f"<b>{idx_s}</b> {row_s['v']:,.0f} ({row_s['q']:,.0f}개)"
                        for idx_s, row_s in d_grp.iterrows()
                    ]
                    st.markdown(
                        f"<div style='border-left:3px solid #ea580c;padding:3px 0 3px 12px;margin:2px 0 10px 0;font-size:12.5px;color:#0f172a;'>"
                        f"<span style='font-weight:900;color:#7c2d12;'>🪑 책상 품목별 합계:</span> " + " &nbsp;·&nbsp; ".join(d_items) + "</div>",
                        unsafe_allow_html=True
                    )

        show_c_only = not is_sales_mode

        def _diff_txt_and_color(a, b):
            d = a - b
            if abs(d) < 0.05:
                return "비교 -", "#475569"
            pct_s = f" ({d/abs(b)*100:+.0f}%)" if b > 0 else ""
            if d > 0:
                return f"비교 +{d:,.0f}{pct_s} ▲", "#dc2626"
            return f"비교 {d:,.0f}{pct_s} ▼", "#2563eb"

        if not dp_tbl.empty and (dp_tbl['cv'].sum() != 0 or dp_tbl['pv'].sum() != 0):
            plot_p = dp_tbl[~dp_tbl['is_sum_row']].head(10).copy()
            if plot_p.empty:
                plot_p = dp_tbl.head(10).copy()

            mx_v = max(plot_p['pv'].max(), plot_p['cv'].max(), 1.0)
            mn_v = min(plot_p['pv'].min(), plot_p['cv'].min(), 0.0)

            curr_hovers, curr_annots = [], []
            for _, pr_row in plot_p.iterrows():
                dt_str, dt_col = _diff_txt_and_color(pr_row['cv'], pr_row['pv'])
                q_str = "-" if pr_row['amt_only'] else f"{pr_row['cq']:,.0f}개"
                pq_str = "-" if pr_row['amt_only'] else f"{pr_row['pq']:,.0f}개"
                u_str = "-" if pr_row['amt_only'] else f"{pr_row['cu']:,.0f}만"
                curr_hovers.append(
                    f"<b>{pr_row['item']}</b><br>"
                    f"조회({c_disp}): <b>{pr_row['cv']:,.0f}</b> ({pr_row['csh']:.1f}% · {q_str} · 객단가 {u_str})<br>"
                    f"비교({p_disp}): <b>{pr_row['pv']:,.0f}</b> ({pr_row['psh']:.1f}% · {pq_str})<br>"
                    f"<span style='color:{dt_col};'><b>{dt_str}</b></span>"
                )
                curr_annots.append((dt_str, dt_col))

            if dc1 == '🏠 전체 9대 품목':
                fig_p = go.Figure()
                fig_p.add_trace(go.Bar(
                    name=f"비교 ({p_disp})",
                    x=[f"<b>{x}</b>" for x in plot_p['item']],
                    y=plot_p['pv'],
                    marker_color='#94a3b8',
                    text=[f"<b>{v:,.0f}</b><br>{sh:.1f}%·{'-' if ao else f'{q:,.0f}개'}" if v != 0 else "" for v, sh, q, ao in zip(plot_p['pv'], plot_p['psh'], plot_p['pq'], plot_p['amt_only'])],
                    textposition='outside', cliponaxis=False,
                    textfont=dict(size=12, color='#1e293b'),
                    hoverinfo='skip'
                ))
                fig_p.add_trace(go.Bar(
                    name=f"조회 ({c_disp})",
                    x=[f"<b>{x}</b>" for x in plot_p['item']],
                    y=plot_p['cv'],
                    marker_color='#2563eb' if show_c_only else '#059669',
                    text=[f"<b>{v:,.0f}</b><br>{sh:.1f}%·{'-' if ao else f'{q:,.0f}개'}" if v != 0 else "0개" for v, sh, q, ao in zip(plot_p['cv'], plot_p['csh'], plot_p['cq'], plot_p['amt_only'])],
                    textposition='outside', cliponaxis=False,
                    textfont=dict(size=12.5, color='#0f172a'),
                    hovertext=curr_hovers,
                    hovertemplate="%{hovertext}<extra></extra>"
                ))
                for idx_x, x_lbl in enumerate(plot_p['item']):
                    dt_s, dt_c = curr_annots[idx_x]
                    top_y = max(float(plot_p['pv'].iloc[idx_x]), float(plot_p['cv'].iloc[idx_x]), 0.0)
                    fig_p.add_annotation(
                        x=f"<b>{x_lbl}</b>",
                        y=top_y + mx_v * 0.14,
                        text=f"<span style='color:{dt_c};font-size:11.5px;font-weight:900;'>{dt_s}</span>",
                        showarrow=False, yshift=6
                    )
                fig_p.update_layout(
                    title=dict(text=f"<b>{mode_kr} 9대 품목 비교 — {pvt} ({sh_lbl})</b>", font=dict(size=16, color='#0f172a')),
                    barmode='group', bargap=0.22, bargroupgap=0.08,
                    height=530,
                    margin=dict(l=25, r=25, t=95, b=45),
                    plot_bgcolor='white',
                    hoverlabel=dict(font=dict(size=14, family='Noto Sans KR'), bgcolor='#ffffff', bordercolor='#1e293b'),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=12.5)),
                    xaxis=dict(tickfont=dict(size=13, color='#0f172a'), showgrid=False),
                    yaxis=dict(range=[mn_v * 1.2 if mn_v < 0 else 0, mx_v * 1.48], gridcolor='#f1f5f9', tickfont=dict(size=12))
                )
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
                        f"비교({p_disp}): <b>{pr_row['pv']:,.0f}</b> ({pr_row['psh']:.1f}% · {pq_str})<br>"
                        f"<span style='color:{dt_col};'><b>{dt_str}</b></span>"
                    )
                fig_p = go.Figure()
                fig_p.add_trace(go.Bar(
                    name=f"비교 ({p_disp})",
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
                    marker_color='#2563eb' if show_c_only else '#059669',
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
                    title=dict(text=f"<b>{mode_kr} 비교 — {pvt} ({sh_lbl})</b>", font=dict(size=16, color='#0f172a')),
                    barmode='group', bargap=0.22, bargroupgap=0.08,
                    height=max(420, 120 + len(plot_h)*48),
                    margin=dict(l=15, r=285, t=54, b=28),
                    plot_bgcolor='white',
                    hoverlabel=dict(font=dict(size=14, family='Noto Sans KR'), bgcolor='#ffffff', bordercolor='#1e293b'),
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=12.5)),
                    xaxis=dict(range=[mn_v * 1.2 if mn_v < 0 else 0, mx_v * 1.72], gridcolor='#f1f5f9', tickfont=dict(size=12)),
                    yaxis=dict(tickfont=dict(size=13.5, color='#0f172a'))
                )

            st.plotly_chart(fig_p, use_container_width=True)

            st.markdown(f"<div style='font-size:17px;font-weight:900;color:#0f172a;margin:8px 0 4px 0;'>📋 {mode_kr} 상세 비교표 — {pvt} ({sh_lbl})</div>", unsafe_allow_html=True)

            def _dfm_p(a, b):
                d = a - b
                if abs(d) < 0.05: return "<span class='wow-same'>비교 -</span>"
                pct_s = f" ({d/abs(b)*100:+.0f}%)" if b > 0 else ""
                if d > 0:
                    return f"<span style='color:#dc2626;font-weight:900;'>비교 +{d:,.0f}{pct_s} <span style='color:#dc2626;'>▲</span></span>"
                return f"<span style='color:#2563eb;font-weight:900;'>비교 {d:,.0f}{pct_s} <span style='color:#2563eb;'>▼</span></span>"

            th = [
                "<div class='vdt-table-container' style='max-height:58vh;'><table class='wow-table'><thead>",
                f"<tr style='background:#0f172a;color:white;'><th rowspan='2' style='width:22%;border-right:2px solid #94a3b8;'>품목 / 모델<br><span style='font-size:11px;color:#fde047;'>({sh_lbl})</span></th>",
                f"<th colspan='3' style='background:#475569;border-right:2px solid #94a3b8;'>⬅️ 비교 ({p_disp})</th>",
                f"<th colspan='3' style='background:{'#1e3a8a' if show_c_only else '#065f46'};border-right:2px solid #94a3b8;'>➡️ 조회 ({c_disp})</th>",
                "<th colspan='3' style='background:#334155;'>📊 비교 및 객단가</th></tr>",
                "<tr>",
                "<th class='sub-th'>수량</th><th class='sub-th'>금액</th><th class='sub-th' style='border-right:2px solid #94a3b8;'>비중</th>",
                "<th class='sub-th'>수량</th><th class='sub-th'>금액</th><th class='sub-th' style='border-right:2px solid #94a3b8;'>비중</th>",
                "<th class='sub-th'>금액비교</th><th class='sub-th'>수량비교</th><th class='sub-th'>객단가</th>",
                "</tr></thead><tbody>"
            ]
            for _, r in dp_tbl.iterrows():
                is_sr = bool(r.get('is_sum_row', False))
                tr_bg = "background:#fef9c3;border-top:2px solid #ca8a04;" if is_sr else ""
                pq_s = "-" if r['amt_only'] else f"<b>{r['pq']:,.0f}개</b>"
                cq_s = "-" if r['amt_only'] else f"<span style='color:#1d4ed8;font-weight:900;font-size:13px;'>{r['cq']:,.0f}개</span>"
                q_diff = r['cq'] - r['pq']
                qdiff_s = "-" if r['amt_only'] else (f"<span style='color:#dc2626;'>{q_diff:+,.0f}개 ▲</span>" if q_diff > 0.05 else (f"<span style='color:#2563eb;'>{q_diff:+,.0f}개 ▼</span>" if q_diff < -0.05 else "-"))
                u_s = "-" if r['amt_only'] else f"<b style='color:#0f172a;font-size:13px;'>{r['cu']:,.0f}만</b>"
                th.append(
                    f"<tr style='{tr_bg}'>"
                    f"<td style='text-align:left;padding:4px 8px;font-weight:900;color:#0f172a;border-right:2px solid #94a3b8;'>{r['item']}</td>"
                    f"<td class='sub-td' style='text-align:center;'>{pq_s}</td>"
                    f"<td class='sub-td' style='text-align:right;padding-right:6px;color:#0f172a;font-weight:900;'>{r['pv']:,.0f}</td>"
                    f"<td class='sub-td' style='text-align:center;border-right:2px solid #94a3b8;color:#0f172a;'><b>{r['psh']:.1f}%</b></td>"
                    f"<td style='text-align:center;'>{cq_s}</td>"
                    f"<td style='text-align:right;padding-right:6px;font-weight:900;color:#0f172a;font-size:13px;'>{r['cv']:,.0f}</td>"
                    f"<td style='text-align:center;border-right:2px solid #94a3b8;'><span style='color:#dc2626;font-weight:900;font-size:13px;'>{r['csh']:.1f}%</span></td>"
                    f"<td style='text-align:center;background:#f8fafc;'>{_dfm_p(r['cv'], r['pv'])}</td>"
                    f"<td style='text-align:center;font-weight:900;'>{qdiff_s}</td>"
                    f"<td style='text-align:center;'>{u_s}</td>"
                    "</tr>"
                )
            th.append("</tbody></table></div>")
            st.markdown("".join(th), unsafe_allow_html=True)
        else:
            st.warning("선택하신 조건에 해당하는 상품 실적이 없습니다.")
