"""Dashboard Streamlit – cảm nhận khách lưu trú Đà Nẵng theo khía cạnh.

Chạy:  streamlit run dashboard/app.py
Dữ liệu: output/tableau/*.csv (do src/predict_all.py tạo).
"""
import html
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

GOC = Path(__file__).resolve().parents[1]
DL = GOC / "output" / "tableau"

st.set_page_config(page_title="Cảm nhận khách lưu trú Đà Nẵng", page_icon="🏨", layout="wide")

THU_TU_NHAN = ["Rất tiêu cực", "Tiêu cực", "Trung tính", "Tích cực", "Rất tích cực"]
# thang phân kỳ đỏ ↔ xám ↔ xanh dương
MAU_NHAN = {"Rất tiêu cực": "#b2302f", "Tiêu cực": "#ec8a84", "Trung tính": "#c8c8c8",
            "Tích cực": "#84b9f3", "Rất tích cực": "#1b64be"}
THANG_PK = [[0, "#b2302f"], [0.25, "#ec8a84"], [0.5, "#efefef"], [0.75, "#84b9f3"], [1, "#1b64be"]]
# màu cố định theo khía cạnh (không đổi khi lọc)
MAU_KC = dict(zip(["Phòng", "Nhân viên/Dịch vụ", "Vệ sinh", "Giá cả", "Vị trí", "Tiện ích", "Ăn uống",
                   "Không gian/Cảnh quan"],
                  ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]))
# bậc màu cho bản đồ (cùng thang phân kỳ), từ cao xuống thấp
CHU_GIAI_BD = [("≥ +60%", "#1b64be"), ("+30…60%", "#84b9f3"), ("0…+30%", "#b9b9b9"),
               ("−30…0%", "#ec8a84"), ("< −30%", "#b2302f")]
TOI_THIEU = 5   # ô có ít lượt nhắc hơn thì để trống
CHU_THICH_DR = "Điểm ròng = % tích cực − % tiêu cực (−100% … +100%)"
CHU = "#1e293b"
CHU_PHU = "#64748b"

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px;}
header[data-testid="stHeader"] {background: transparent;}
/* phần đầu trang */
.hero {background: linear-gradient(120deg, #0f3d7a 0%, #1b64be 60%, #3d8be0 100%); color: #fff;
       border-radius: 16px; padding: 1.4rem 1.8rem 1.3rem; margin-bottom: 1.1rem;}
.hero .kicker {font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; opacity: .8;}
.hero h1 {color: #fff; font-size: 1.9rem; line-height: 1.25; margin: .2rem 0 .35rem; padding: 0;}
.hero p {margin: 0; opacity: .9; font-size: .95rem;}
.hero .chip {display: inline-block; background: rgba(255,255,255,.16); border-radius: 999px;
             padding: .15rem .7rem; margin: .55rem .35rem 0 0; font-size: .8rem;}
/* thẻ KPI */
.kpi-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(var(--w, 170px), 1fr)); gap: .8rem; margin: .3rem 0 1rem;}
.kpi {background: #fff; border: 1px solid #e3e8ef; border-radius: 14px; padding: .85rem 1.1rem;
      border-left: 4px solid var(--c, #1b64be);}
.kpi .lb {font-size: .82rem; color: #64748b;}
.kpi .vl {font-size: 1.75rem; font-weight: 700; color: #1e293b; line-height: 1.2; margin-top: .15rem;}
.kpi .sb {font-size: .76rem; color: #94a3b8; margin-top: .1rem;}
/* thẻ biểu đồ */
[data-testid="stVerticalBlockBorderWrapper"] {background: #fff; border-radius: 14px;}
.card-title {font-weight: 650; font-size: 1.02rem; color: #1e293b; margin-bottom: .1rem;}
.card-sub {font-size: .8rem; color: #64748b; margin-bottom: .2rem;}
/* tab */
.stTabs [data-baseweb="tab-list"] {gap: .3rem; border-bottom: 1px solid #e3e8ef;}
.stTabs [data-baseweb="tab"] {padding: .55rem 1rem; border-radius: 10px 10px 0 0; font-weight: 600;}
.stTabs [aria-selected="true"] {background: #fff;}
/* chú giải bản đồ */
.legend {display: flex; flex-wrap: wrap; gap: .3rem 1rem; font-size: .82rem; color: #475569; margin-top: .3rem;}
.legend i {display: inline-block; width: .8rem; height: .8rem; border-radius: 50%; margin-right: .3rem;
           vertical-align: -1px;}
.sb-note {font-size: .8rem; color: #64748b; line-height: 1.45;}
.section {font-size: 1.25rem; font-weight: 700; color: #1e293b; margin: 1.2rem 0 .2rem;}
.insight p {margin: .25rem 0 .55rem; font-size: .93rem; line-height: 1.5;}
.insight .up {color: #1b64be; font-weight: 600;} .insight .down {color: #b2302f; font-weight: 600;}
.qbox {max-height: 430px; overflow-y: auto; padding-right: .3rem;}
.quote {border-left: 3px solid #ccc; background: #f8fafc; border-radius: 0 8px 8px 0; padding: .45rem .7rem;
        margin-bottom: .45rem; font-size: .9rem; color: #1e293b;}
.quote .qmeta {font-size: .74rem; color: #94a3b8; margin-top: .15rem;}
</style>
""", unsafe_allow_html=True)


def mau_diem(x):
    for nguong, (_, m) in zip([0.6, 0.3, 0, -0.3, -9], CHU_GIAI_BD):
        if x >= nguong:
            return m


def muc_diem(x):
    for nguong, (nhan, _) in zip([0.6, 0.3, 0, -0.3, -9], CHU_GIAI_BD):
        if x >= nguong:
            return nhan


@st.cache_data
def nap():
    f = pd.read_csv(DL / "fact_khia_canh.csv")
    c = pd.read_csv(DL / "dim_co_so.csv")
    r = pd.read_csv(DL / "dim_review.csv", parse_dates=["ngay"])
    d = (f.merge(c[["placeId", "title", "phan_khuc", "khu_vuc", "trong_so", "totalScore"]], on="placeId")
          .merge(r[["review_id", "ngay", "diem"]], on="review_id", how="left"))
    d["nam"] = d.ngay.dt.year
    d["tc"] = d.cuc_tinh.eq("Tích cực")
    d["tieu"] = d.cuc_tinh.eq("Tiêu cực")
    d["nhan"] = pd.Categorical(d.nhan, THU_TU_NHAN, ordered=True)
    return d, c, r


def tong_hop(d, theo):
    g = d.groupby(theo, observed=True)
    t = pd.DataFrame({"so_luot": g.size(), "tc": g.tc.mean(), "tieu": g.tieu.mean(),
                      "diem_tb": g.diem_cam_xuc.mean()})
    t["diem_rong"] = t.tc - t.tieu
    return t.reset_index()


def pct(x):
    return "–" if pd.isna(x) else f"{x:+.0%}"


def bo_cuc(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=12, b=8), title=None,
                      font=dict(family="Source Sans Pro, Segoe UI, sans-serif", size=13, color=CHU),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-0.12, title=None), hoverlabel=dict(font_size=13))
    fig.update_xaxes(gridcolor="#eef1f5", zerolinecolor="#cbd5e1")
    fig.update_yaxes(gridcolor="#eef1f5", zerolinecolor="#cbd5e1")
    return fig


def the(tieu_de, phu=""):
    """Khung trắng bo góc có tiêu đề – dùng cho mỗi biểu đồ/bảng."""
    k = st.container(border=True)
    k.markdown(f'<div class="card-title">{tieu_de}</div>' + (f'<div class="card-sub">{phu}</div>' if phu else ""),
               unsafe_allow_html=True)
    return k


def ve(k, fig, **kw):
    k.plotly_chart(fig, use_container_width=True, config={"displaylogo": False, **kw})


def kpi(o, w=170):
    html = "".join(f'<div class="kpi" style="--c:{c}" title="{g}"><div class="lb">{lb}</div>'
                   f'<div class="vl">{vl}</div><div class="sb">{sb}</div></div>' for lb, vl, sb, c, g in o)
    st.markdown(f'<div class="kpi-grid" style="--w:{w}px">{html}</div>', unsafe_allow_html=True)


def heatmap(d, hang):
    t = tong_hop(d, [hang, "khia_canh"])
    t.loc[t.so_luot < TOI_THIEU, "diem_rong"] = None
    z = t.pivot(index=hang, columns="khia_canh", values="diem_rong")
    n = t.pivot(index=hang, columns="khia_canh", values="so_luot").reindex_like(z)
    chu = z.map(lambda v: "" if pd.isna(v) else f"{v:+.0%}")
    fig = go.Figure(go.Heatmap(
        z=z.values, x=[c.replace("/", "/<br>") for c in z.columns], y=z.index, text=chu.values, texttemplate="%{text}",
        customdata=n.values, colorscale=THANG_PK, zmin=-1, zmax=1, xgap=3, ygap=3,
        colorbar=dict(title="Điểm ròng", tickformat="+.0%", thickness=12),
        hovertemplate="%{y} · %{x}<br>Điểm ròng %{z:+.0%}<br>%{customdata} lượt nhắc<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(tickangle=0, showgrid=False, side="top")
    return bo_cuc(fig, 90 + 48 * len(z))


d_all, co_so, review = nap()

# ---------------------------------------------------------------- bộ lọc
with st.sidebar:
    st.markdown("### 🔎 Bộ lọc")
    pk = st.multiselect("Phân khúc", sorted(co_so.phan_khuc.unique()), placeholder="Tất cả")
    kv = st.multiselect("Khu vực", sorted(co_so.khu_vuc.unique()), placeholder="Tất cả")
    nguon = st.radio("Nguồn nhãn", ["Tất cả", "Chỉ nhãn gán tay", "Chỉ mô hình dự đoán"])
    nam_min, nam_max = int(d_all.nam.min()), int(d_all.nam.max())
    nam = st.slider("Năm review", nam_min, nam_max, (nam_min, nam_max))
    st.divider()
    st.markdown(f'<div class="sb-note"><b>Cách đọc</b><br>{CHU_THICH_DR}.<br>Ô/cơ sở có ít hơn {TOI_THIEU} '
                'lượt nhắc được để trống.<br><br>' + "".join(
                    f'<span style="color:{MAU_NHAN[n]}">●</span> {n}<br>' for n in THU_TU_NHAN) + "</div>",
                unsafe_allow_html=True)

d = d_all
if pk:
    d = d[d.phan_khuc.isin(pk)]
if kv:
    d = d[d.khu_vuc.isin(kv)]
if nguon == "Chỉ nhãn gán tay":
    d = d[d.nguon_nhan.str.startswith("Gán nhãn")]
elif nguon == "Chỉ mô hình dự đoán":
    d = d[d.nguon_nhan.eq("Mô hình dự đoán")]
d = d[d.nam.between(*nam)]

ty_le_md = d.nguon_nhan.eq("Mô hình dự đoán").mean() if len(d) else 0
st.markdown(f"""
<div class="hero">
  <div class="kicker">Phân tích cảm xúc theo khía cạnh · Review Google Maps</div>
  <h1>Cảm nhận khách lưu trú Đà Nẵng</h1>
  <p>Khách khen – chê điều gì ở phòng, dịch vụ, vệ sinh, giá cả… theo phân khúc, khu vực và từng cơ sở.</p>
  <span class="chip">{len(d):,} lượt nhắc khía cạnh</span>
  <span class="chip">{ty_le_md:.0%} nhãn do PhoBERT tinh chỉnh dự đoán (macro-F1 0.72)</span>
  <span class="chip">8 khía cạnh · 5 mức cảm xúc</span>
</div>""", unsafe_allow_html=True)

if d.empty:
    st.warning("Không có dữ liệu với bộ lọc hiện tại.")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs(["📊 Tổng quan", "🗂️ Phân khúc & khu vực", "🏨 Cơ sở lưu trú", "💬 Trích dẫn review"])

# ---------------------------------------------------------------- 1. tổng quan
with tab1:
    dr = d.tc.mean() - d.tieu.mean()
    kpi([("Cơ sở lưu trú", f"{d.placeId.nunique():,}", "có lượt nhắc khía cạnh", "#1b64be", ""),
         ("Review", f"{d.review_id.nunique():,}", "có nhắc ít nhất 1 khía cạnh", "#3d8be0", ""),
         ("Lượt nhắc khía cạnh", f"{len(d):,}", "cặp (vế câu, khía cạnh)", "#84b9f3", ""),
         ("Điểm ròng", pct(dr), f"{d.tc.mean():.0%} tích cực · {d.tieu.mean():.0%} tiêu cực",
          mau_diem(dr), CHU_THICH_DR),
         ("Điểm TB có trọng số", f"{(d.diem_cam_xuc * d.trong_so).sum() / d.trong_so.sum():+.2f}",
          "thang −2 … +2, ước lượng toàn thành phố", "#0f3d7a",
          "Có trọng số chọn mẫu phân tầng")])

    c1, c2 = st.columns(2, gap="medium")
    t = tong_hop(d, "khia_canh").sort_values("diem_rong")
    fig = px.bar(t, x="diem_rong", y="khia_canh", orientation="h", color="diem_rong",
                 color_continuous_scale=THANG_PK, range_color=(-1, 1),
                 text=t.diem_rong.map(pct), custom_data=["so_luot", "tc", "tieu"])
    fig.update_traces(hovertemplate="%{y}<br>Điểm ròng %{x:+.0%}<br>Tích cực %{customdata[1]:.0%} · "
                                    "Tiêu cực %{customdata[2]:.0%}<br>%{customdata[0]:,} lượt nhắc<extra></extra>",
                      textposition="outside", cliponaxis=False, marker_line_width=0)
    fig.update_layout(coloraxis_showscale=False, bargap=0.35,
                      xaxis=dict(tickformat="+.0%", title=None, range=[min(0, t.diem_rong.min()) - .1, 1.12]),
                      yaxis_title=None)
    with c1:
        ve(the("Điểm ròng theo khía cạnh", "Khía cạnh nào được khen nhiều hơn chê"), bo_cuc(fig))

    p = d.groupby(["khia_canh", "nhan"], observed=False).size().rename("n").reset_index()
    p["ty_le"] = p.n / p.groupby("khia_canh").n.transform("sum")
    p["khia_canh"] = pd.Categorical(p.khia_canh, t.khia_canh, ordered=True)
    p = p.sort_values(["khia_canh", "nhan"])
    fig = px.bar(p, x="ty_le", y="khia_canh", color="nhan", orientation="h",
                 color_discrete_map=MAU_NHAN, category_orders={"nhan": THU_TU_NHAN}, custom_data=["n"])
    fig.update_traces(hovertemplate="%{y} · %{fullData.name}<br>%{x:.0%} (%{customdata[0]:,} lượt)<extra></extra>",
                      marker_line_color="white", marker_line_width=1)
    fig.update_layout(barmode="stack", bargap=0.35, xaxis=dict(tickformat=".0%", title=None), yaxis_title=None)
    with c2:
        ve(the("Phân bố 5 mức cảm xúc", "Tỷ lệ lượt nhắc theo từng mức, trong mỗi khía cạnh"), bo_cuc(fig))

    k = the("Xu hướng điểm ròng theo năm", "Từ 2019, chỉ hiện năm có ≥ 10 lượt nhắc")
    kc_chon = k.multiselect("Khía cạnh", list(MAU_KC), default=["Phòng", "Nhân viên/Dịch vụ", "Vệ sinh"],
                            label_visibility="collapsed")
    tn = tong_hop(d[d.nam >= 2019], ["nam", "khia_canh"])
    tn = tn[tn.khia_canh.isin(kc_chon) & (tn.so_luot >= 10)]
    fig = px.line(tn, x="nam", y="diem_rong", color="khia_canh", markers=True, color_discrete_map=MAU_KC,
                  custom_data=["so_luot"])
    fig.update_traces(line_width=2.5, marker_size=8,
                      hovertemplate="%{fullData.name} · %{x}<br>Điểm ròng %{y:+.0%}<br>%{customdata[0]} lượt<extra></extra>")
    fig.update_layout(hovermode="x unified", yaxis=dict(tickformat="+.0%", title=None), xaxis=dict(dtick=1, title=None))
    ve(k, bo_cuc(fig, 340))

# ---------------------------------------------------------------- 2. phân khúc & khu vực
with tab2:
    ve(the("Phân khúc × khía cạnh", "Điểm ròng; ô trống = dưới 5 lượt nhắc"), heatmap(d, "phan_khuc"))
    ve(the("Khu vực × khía cạnh", "Điểm ròng; ô trống = dưới 5 lượt nhắc"), heatmap(d, "khu_vuc"))

    t = tong_hop(d, ["placeId", "title", "phan_khuc", "totalScore"])
    t = t[t.so_luot >= TOI_THIEU]
    r = t[["totalScore", "diem_tb"]].corr().iloc[0, 1]
    fig = px.scatter(t, x="totalScore", y="diem_tb", size="so_luot", hover_name="title", color="phan_khuc",
                     custom_data=["phan_khuc", "so_luot", "diem_rong"], size_max=28,
                     color_discrete_sequence=["#1b64be", "#f47230", "#00b894", "#6a4ce2", "#ee7fac", "#f2a600"])
    fig.update_traces(marker=dict(opacity=0.75, line=dict(color="white", width=1)),
                      hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]}<br>Điểm Google %{x:.1f}<br>"
                                    "Điểm cảm xúc TB %{y:+.2f}<br>Điểm ròng %{customdata[2]:+.0%}<br>"
                                    "%{customdata[1]} lượt nhắc<extra></extra>")
    fig.update_layout(xaxis_title="Điểm Google Maps (1–5)", yaxis_title="Điểm cảm xúc TB (−2…+2)")
    ve(the("Điểm Google so với cảm xúc trong review",
           f"Mỗi chấm = 1 cơ sở, cỡ = số lượt nhắc · tương quan Pearson r = {r:.2f} ({len(t)} cơ sở có ≥ {TOI_THIEU} "
           "lượt nhắc)"), bo_cuc(fig, 440))

# ---------------------------------------------------------------- 3. cơ sở
NHAN_NGAN = {"Rất tiêu cực": "−2", "Tiêu cực": "−1", "Trung tính": "0", "Tích cực": "+1", "Rất tích cực": "+2"}
TOI_THIEU_KC = 3   # số lượt nhắc tối thiểu để tính điểm ròng của 1 khía cạnh trong 1 cơ sở


def nen_diem(v):
    """Màu nền nhạt cho ô điểm ròng trong bảng."""
    if pd.isna(v):
        return "color: #cbd5e1"
    for nguong, mau in [(0.6, "#cfe1f7"), (0.3, "#e3eefb"), (0, "#f1f3f6"), (-0.3, "#fbe3e1"), (-9, "#f6c9c6")]:
        if v >= nguong:
            return f"background-color: {mau}"


def km(lat1, lng1, lat2, lng2):
    p = np.pi / 180
    a = (np.sin((lat2 - lat1) * p / 2) ** 2
         + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lng2 - lng1) * p / 2) ** 2)
    return 12742 * np.arcsin(np.sqrt(a))


def ma_tran_kc(dd):
    """Điểm ròng theo (cơ sở × khía cạnh); ô có < TOI_THIEU_KC lượt nhắc để trống."""
    t = tong_hop(dd, ["placeId", "khia_canh"])
    t.loc[t.so_luot < TOI_THIEU_KC, "diem_rong"] = np.nan
    return t.pivot(index="placeId", columns="khia_canh", values="diem_rong").reindex(columns=list(MAU_KC))


HE_SO_CO = 5   # số "lượt nhắc ảo" kéo điểm về trung bình thành phố – tránh cơ sở ít lượt nhắc đạt ±100%


def ma_tran_hc(dd):
    """Điểm ròng đã hiệu chỉnh: (n·điểm + k·TB thành phố) / (n + k)."""
    t = tong_hop(dd, ["placeId", "khia_canh"])
    tb = tong_hop(dd, "khia_canh").set_index("khia_canh").diem_rong
    t["hc"] = (t.so_luot * t.diem_rong + HE_SO_CO * t.khia_canh.map(tb)) / (t.so_luot + HE_SO_CO)
    t.loc[t.so_luot < TOI_THIEU_KC, "hc"] = np.nan
    return t.pivot(index="placeId", columns="khia_canh", values="hc").reindex(columns=list(MAU_KC))


def bang_mau(df, cot_diem, dinh_dang=None):
    """Chuỗi hiển thị (– cho ô trống) + nền màu theo điểm ròng."""
    so = df.copy()
    hien = df.copy()
    for c in cot_diem:
        hien[c] = so[c].map(lambda v: "–" if pd.isna(v) else f"{v:+.0%}")
    for c, f in (dinh_dang or {}).items():
        hien[c] = so[c].map(lambda v, f=f: "–" if pd.isna(v) else f.format(v))
    return hien.style.apply(lambda col: [nen_diem(v) for v in so[col.name]], subset=cot_diem)


def trich(dong, mau):
    """Danh sách câu trích dạng thẻ nhỏ."""
    if dong.empty:
        return '<div class="card-sub">Chưa có câu nào.</div>'
    return "".join(
        f'<div class="quote" style="border-left-color:{mau}"><div>“{html.escape(str(r.ve))}”</div>'
        f'<div class="qmeta">{r.khia_canh} · {r.nhan} · {r.ngay:%m/%Y}</div></div>'
        for r in dong.itertuples())


def tab_co_so():
    tong = tong_hop(d, "placeId").merge(co_so, on="placeId")
    mt = ma_tran_kc(d)
    mh = ma_tran_hc(d)

    # ---- A. tìm cơ sở phù hợp
    k = the("🎯 Tìm cơ sở phù hợp với điều bạn quan tâm",
            "Chọn các khía cạnh quan trọng với bạn. Điểm phù hợp = trung bình điểm ròng của các khía cạnh đó, "
            f"đã hiệu chỉnh theo số lượt nhắc (cơ sở ít review bị kéo về mức trung bình thành phố, nên 3/3 khen "
            f"không xếp trên 90/100 khen). Bộ lọc phân khúc, khu vực ở thanh bên vẫn áp dụng.")
    c1, c2, c3 = k.columns([4, 2, 2])
    quan_tam = c1.multiselect("Khía cạnh bạn quan tâm", list(MAU_KC),
                              default=["Phòng", "Vệ sinh", "Nhân viên/Dịch vụ"])
    toi_thieu = c2.slider("Tối thiểu lượt nhắc / cơ sở", 5, 100, 15, step=5,
                          help="Cơ sở ít lượt nhắc thì điểm kém tin cậy")
    google_min = c3.slider("Điểm Google tối thiểu", 1.0, 5.0, 1.0, step=0.1)
    quan_tam = quan_tam or list(MAU_KC)

    t = tong[(tong.so_luot >= toi_thieu) & (tong.totalScore.fillna(0) >= google_min)].copy()
    sub = mh.reindex(t.placeId)[quan_tam]
    t["phu_hop"] = sub.mean(axis=1).values
    t["du_kc"] = sub.notna().sum(axis=1).values
    t = t[t.du_kc >= max(1, int(np.ceil(len(quan_tam) / 2)))]          # có điểm ở ít nhất nửa số khía cạnh chọn
    hang = mh.reindex(t.placeId)
    t["manh"] = hang.idxmax(axis=1).values
    t["yeu"] = hang.idxmin(axis=1).values
    t = t.sort_values(["phu_hop", "so_luot"], ascending=False).reset_index(drop=True)
    t["hang"] = np.arange(1, len(t) + 1)
    t["muc"] = t.phu_hop.map(muc_diem)

    if t.empty:
        st.info("Không có cơ sở nào thỏa điều kiện – hãy giảm số lượt nhắc tối thiểu hoặc điểm Google.")
        return

    if True:
        k = the(f"Xếp hạng {len(t)} cơ sở theo điểm phù hợp",
                "👆 Bấm vào một dòng để xem hồ sơ chi tiết bên dưới · Phù hợp = điểm đã hiệu chỉnh · "
                "các cột khía cạnh = điểm ròng thực tế")
        hien = t[["hang", "title", "phu_hop"]].copy()
        for c in quan_tam:
            hien[c] = mt.reindex(t.placeId)[c].values
        hien = pd.concat([hien, t[["manh", "yeu", "totalScore", "so_luot", "phan_khuc", "khu_vuc"]]], axis=1)
        kieu = bang_mau(hien, ["phu_hop"] + quan_tam, {"totalScore": "{:.1f}"})
        chon = k.dataframe(kieu, hide_index=True, height=400, use_container_width=True, on_select="rerun",
                           selection_mode="single-row", key="bang_co_so", column_config={
                               "hang": st.column_config.NumberColumn("#", width="small", pinned=True),
                               "title": st.column_config.TextColumn("Cơ sở", width="medium", pinned=True),
                               "phan_khuc": "Phân khúc", "khu_vuc": "Khu vực",
                               "totalScore": st.column_config.NumberColumn("Google", width="small"),
                               "so_luot": st.column_config.NumberColumn("Lượt nhắc", width="small"),
                               "phu_hop": st.column_config.NumberColumn("Phù hợp", width="small"),
                               "manh": "Mạnh nhất", "yeu": "Yếu nhất"})
    # ---- B. hồ sơ cơ sở
    dong_chon = chon.selection.rows if chon is not None else []
    mac_dinh = t.title.iloc[dong_chon[0]] if dong_chon else t.title.iloc[0]
    ds_ten = sorted(tong.title.unique())
    st.markdown('<div class="section">🏨 Hồ sơ cơ sở</div>', unsafe_allow_html=True)
    ten = st.selectbox("Cơ sở (bấm vào bảng ở trên hoặc chọn/gõ tên tại đây)", ds_ten, index=ds_ten.index(mac_dinh))
    dc = d[d.title == ten]
    info = co_so[co_so.title == ten].iloc[0]
    d_pk = d[d.phan_khuc == info.phan_khuc]
    tong_pk = tong[(tong.phan_khuc == info.phan_khuc) & (tong.so_luot >= TOI_THIEU)].sort_values("diem_rong",
                                                                                                ascending=False)
    drc = dc.tc.mean() - dc.tieu.mean()
    hang_pk = (tong_pk.placeId.tolist().index(info.placeId) + 1) if info.placeId in set(tong_pk.placeId) else None

    tc = tong_hop(dc, "khia_canh")
    ss = tong_hop(d_pk, "khia_canh")[["khia_canh", "diem_rong"]]
    tc = tc.merge(ss, on="khia_canh", suffixes=("", "_pk"))
    tc["chenh"] = tc.diem_rong - tc.diem_rong_pk
    tc_du = tc[tc.so_luot >= TOI_THIEU]

    # nhận định tự động
    y = []
    manh = tc_du[tc_du.chenh >= 0.10].sort_values("chenh", ascending=False).head(3)
    yeu = tc_du[(tc_du.chenh <= -0.10) | (tc_du.diem_rong < 0)].sort_values("chenh").head(3)
    if len(manh):
        y.append("✅ <b>Điểm mạnh</b> (cao hơn TB phân khúc): " + ", ".join(
            f"{r.khia_canh} {r.diem_rong:+.0%} <span class='up'>(+{r.chenh * 100:.0f} điểm)</span>" for r in manh.itertuples()))
    if len(yeu):
        y.append("⚠️ <b>Cần cải thiện</b> (thấp hơn TB phân khúc): " + ", ".join(
            f"{r.khia_canh} {r.diem_rong:+.0%} <span class='down'>({r.chenh * 100:+.0f} điểm)</span>" for r in yeu.itertuples()))
    if not len(manh) and not len(yeu) and len(tc_du):
        y.append("➖ Các khía cạnh đều xấp xỉ trung bình phân khúc (chênh dưới 10 điểm %).")
    am = dc[dc.diem_cam_xuc < 0]
    if len(am) >= 3:
        top = am.khia_canh.value_counts()
        y.append(f"💬 <b>Phàn nàn nhiều nhất</b>: {top.index[0]} – {top.iloc[0]}/{len(am)} lượt chê "
                 f"({top.iloc[0] / len(am):.0%})" + (f", tiếp theo là {top.index[1]} ({top.iloc[1]})" if len(top) > 1 else "") + ".")
    moc = d.ngay.max() - pd.DateOffset(months=12)
    gan, cu = dc[dc.ngay >= moc], dc[dc.ngay < moc]
    if len(gan) >= 10 and len(cu) >= 10:
        a, b = gan.tc.mean() - gan.tieu.mean(), cu.tc.mean() - cu.tieu.mean()
        xu = "📈 tăng" if a - b >= 0.05 else ("📉 giảm" if a - b <= -0.05 else "➡️ ổn định")
        y.append(f"<b>Xu hướng 12 tháng gần nhất</b>: {xu} – điểm ròng {a:+.0%} ({len(gan)} lượt) "
                 f"so với {b:+.0%} trước đó ({len(cu)} lượt).")
    elif len(gan) < 10:
        y.append(f"🕒 Chỉ có {len(gan)} lượt nhắc trong 12 tháng gần nhất – dữ liệu gần đây còn ít.")
    if hang_pk and pd.notna(info.totalScore) and len(tong_pk) >= 5:
        pg = (tong_pk.totalScore < info.totalScore).mean()
        pr = (tong_pk.diem_rong < drc).mean()
        if pg - pr >= 0.3:
            y.append("🔎 Điểm Google xếp khá cao trong phân khúc nhưng cảm xúc trong review thấp hơn – "
                     "nên đọc kỹ các câu chê bên dưới.")
        elif pr - pg >= 0.3:
            y.append("💎 Cảm xúc trong review tốt hơn so với thứ hạng điểm Google – có thể là lựa chọn bị đánh giá thấp.")
    quy = dc.ngay.dt.to_period("Q").value_counts()
    if len(dc) >= 20 and len(quy) and quy.iloc[0] / len(dc) >= 0.6:
        y.append(f"⏱️ {quy.iloc[0] / len(dc):.0%} lượt nhắc dồn vào một quý ({str(quy.index[0]).replace('Q', ' Q')}) – "
                 "review tập trung trong thời gian ngắn, nên xem thêm nguồn khác khi đánh giá.")
    if len(dc) < 20:
        y.append(f"ℹ️ Cơ sở chỉ có {len(dc)} lượt nhắc – các nhận định trên mang tính tham khảo.")

    # đối thủ gần nhất cùng phân khúc
    dt = tong_pk[tong_pk.placeId != info.placeId].copy()
    dt["km"] = km(info.lat, info.lng, dt.lat, dt.lng)
    dt = pd.concat([tong[tong.placeId == info.placeId].assign(km=0.0), dt.nsmallest(5, "km")])
    c_tt, c_bd = st.columns([5, 6], gap="medium")
    with c_bd:
        k = the("Vị trí & đối thủ gần nhất", "★ = cơ sở đang xem, vòng đen = 5 đối thủ gần nhất cùng phân khúc · màu = điểm phù hợp · cuộn để phóng to/thu nhỏ")
        fig = px.scatter_map(t.sort_values("so_luot", ascending=False), lat="lat", lon="lng", size="so_luot",
                             color="muc", color_discrete_map=dict(CHU_GIAI_BD),
                             category_orders={"muc": [n for n, _ in CHU_GIAI_BD]}, size_max=20,
                             hover_name="title", custom_data=["phan_khuc", "khu_vuc", "phu_hop", "so_luot", "hang"],
                             center=dict(lat=info.lat, lon=info.lng), zoom=12.3, map_style="carto-positron")
        fig.update_traces(marker=dict(opacity=0.85, sizemin=5),
                          hovertemplate="<b>#%{customdata[4]} %{hovertext}</b><br>%{customdata[0]} · %{customdata[1]}"
                                        "<br>Phù hợp %{customdata[2]:+.0%} · %{customdata[3]} lượt nhắc<extra></extra>")
        fig.update_layout(height=470, margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
                          paper_bgcolor="rgba(0,0,0,0)")
        dtt = dt.iloc[1:]
        fig.add_scattermap(lat=dtt.lat, lon=dtt.lng, mode="markers", marker=dict(size=30, color="#1e293b", opacity=0.25),
                           hoverinfo="skip", showlegend=False)
        fig.add_scattermap(lat=[info.lat], lon=[info.lng], mode="markers+text", text=["★ " + ten[:30]],
                           textposition="top center", textfont=dict(size=13, color="#1e293b"),
                           marker=dict(size=20, color="#f2a600"), hoverinfo="skip", showlegend=False)
        ve(k, fig, scrollZoom=True)
        k.markdown('<div class="legend">' + "".join(f'<span><i style="background:{m}"></i>{n}</span>'
                                                     for n, m in CHU_GIAI_BD) + "</div>", unsafe_allow_html=True)

    with c_tt:
        k = the(ten, f"{info.phan_khuc} · {info.khu_vuc}<br>{info.address}")
        with k:
            kpi([("Google", f"{info.totalScore:.1f}" if pd.notna(info.totalScore) else "–",
                  f"{int(info.reviewsCount):,} đánh giá" if pd.notna(info.reviewsCount) else "", "#f2a600", ""),
                 ("Điểm ròng", pct(drc), f"{dc.tc.mean():.0%} khen · {dc.tieu.mean():.0%} chê",
                  mau_diem(drc) if pd.notna(drc) else "#c8c8c8", CHU_THICH_DR),
                 ("Hạng", f"#{hang_pk}" if hang_pk else "–",
                  f"/ {len(tong_pk)} {info.phan_khuc.lower()}", "#1b64be", "Hạng trong phân khúc theo điểm ròng chung")],
                w=115)
            st.link_button("📍 Mở trên Google Maps", info.url, use_container_width=True)
    with c_tt:
        the("💡 Nhận định nhanh", f"Tự động rút ra từ {len(dc)} lượt nhắc, so với TB phân khúc {info.phan_khuc}").markdown(
            '<div class="insight">' + "".join(f"<p>{x}</p>" for x in y) + "</div>", unsafe_allow_html=True)

    c1, c2 = st.columns(2, gap="medium")
    tcv = tc.sort_values("diem_rong_pk")
    fig = go.Figure()
    fig.add_bar(x=tcv.diem_rong, y=tcv.khia_canh, orientation="h", name="Cơ sở này",
                marker_color=[mau_diem(v) for v in tcv.diem_rong],
                marker_opacity=[1 if n >= TOI_THIEU else 0.35 for n in tcv.so_luot],
                text=[f"{v:+.0%}" for v in tcv.diem_rong], textposition="outside", customdata=tcv.so_luot,
                cliponaxis=False, hovertemplate="%{y}: %{x:+.0%} (%{customdata} lượt nhắc)<extra></extra>")
    fig.add_scatter(x=tcv.diem_rong_pk, y=tcv.khia_canh, mode="markers", name=f"TB phân khúc",
                    marker=dict(symbol="line-ns-open", size=22, color="#191919", line_width=2),
                    hovertemplate="TB phân khúc: %{x:+.0%}<extra></extra>")
    fig.update_layout(bargap=0.35, xaxis=dict(tickformat="+.0%", range=[-1.2, 1.45], title=None), yaxis_title=None)
    with c1:
        ve(the("So với trung bình phân khúc",
               f"Cột = cơ sở này, vạch đen = TB {info.phan_khuc}; cột mờ = dưới {TOI_THIEU} lượt nhắc"), bo_cuc(fig, 340))

    # ít năm dữ liệu → xem theo quý cho chi tiết hơn
    theo_quy = dc.nam.nunique() < 3
    dcq = dc.assign(ky=dc.ngay.dt.to_period("Q").astype(str).str.replace("Q", " Q") if theo_quy else dc.nam.astype(str))
    nam_cs = tong_hop(dcq, "ky").rename(columns={"ky": "nam"})
    nam_cs = nam_cs[nam_cs.so_luot >= 3]
    fig = go.Figure()
    fig.add_bar(x=nam_cs.nam, y=nam_cs.so_luot, name="Lượt nhắc", marker_color="#dbe6f4",
                hovertemplate="%{x}: %{y} lượt nhắc<extra></extra>")
    fig.add_scatter(x=nam_cs.nam, y=nam_cs.diem_rong, name="Điểm ròng", mode="lines+markers+text",
                    line=dict(color="#1b64be", width=2.5), marker_size=8, yaxis="y2", cliponaxis=False,
                    text=[pct(v) for v in nam_cs.diem_rong], textposition="top center",
                    hovertemplate="%{x}: điểm ròng %{y:+.0%}<extra></extra>")
    fig.update_layout(yaxis2=dict(tickformat="+.0%", range=[-1.1, 1.3], tickvals=[-1, -0.5, 0, 0.5, 1], title=None,
                                  overlaying="y", side="left",
                                  gridcolor="#eef1f5", zerolinecolor="#cbd5e1"),
                      yaxis=dict(side="right", showgrid=False, title=None, range=[0, nam_cs.so_luot.max() * 2.2]),
                      xaxis=dict(type="category", title=None), hovermode="x unified")
    with c2:
        k = the("Diễn biến theo " + ("quý" if theo_quy else "năm"),
                "Đường = điểm ròng, cột nhạt = số lượt nhắc (chỉ hiện kỳ có ≥ 3 lượt)")
        if len(nam_cs) >= 2:
            ve(k, bo_cuc(fig, 340))
        else:
            k.info("Lượt nhắc của cơ sở này nằm gọn trong 1 kỳ" + (f" ({nam_cs.nam.iloc[0]})" if len(nam_cs) else "")
                   + " – chưa đủ để xem diễn biến theo thời gian.")

    so = dt[["title", "km", "totalScore", "so_luot", "diem_rong"]].copy()
    for c in MAU_KC:
        so[c] = mt.reindex(dt.placeId)[c].values
    so["title"] = ["▶ " + so.title.iloc[0]] + so.title.iloc[1:].tolist()
    kieu = (bang_mau(so, ["diem_rong"] + list(MAU_KC), {"km": "{:.1f}", "totalScore": "{:.1f}"})
            .apply(lambda r: ["font-weight: 700" if r.name == so.index[0] else "" for _ in r], axis=1))
    the("📍 So với 5 đối thủ gần nhất cùng phân khúc",
        f"Khoảng cách theo đường chim bay · ô trống = dưới {TOI_THIEU_KC} lượt nhắc").dataframe(
        kieu, hide_index=True, use_container_width=True, column_config={
            "title": st.column_config.TextColumn("Cơ sở", width="medium", pinned=True), "km": "Cách (km)", "totalScore": "Google",
            "so_luot": "Lượt nhắc", "diem_rong": "Điểm ròng chung"})

    # câu trích
    k = the("🗣️ Khách nói gì", "Câu mới nhất trước · chọn khía cạnh để lọc")
    co_kc = [c for c in MAU_KC if c in set(dc.khia_canh)]
    loc_kc = k.segmented_control("Khía cạnh", ["Tất cả"] + co_kc, default="Tất cả", label_visibility="collapsed",
                                 key="loc_kc_cs")
    dq = dc if loc_kc in (None, "Tất cả") else dc[dc.khia_canh == loc_kc]
    khen = dq[dq.diem_cam_xuc > 0].sort_values("ngay", ascending=False)
    che = dq[dq.diem_cam_xuc < 0].sort_values("ngay", ascending=False)
    c1, c2 = k.columns(2, gap="medium")
    c1.markdown(f"**👍 Khen ({len(khen)})**")
    c1.markdown(f'<div class="qbox">{trich(khen.head(30), "#1b64be")}</div>', unsafe_allow_html=True)
    c2.markdown(f"**👎 Chê ({len(che)})**")
    c2.markdown(f'<div class="qbox">{trich(che.head(30), "#b2302f")}</div>', unsafe_allow_html=True)


with tab3:
    tab_co_so()

# ---------------------------------------------------------------- 4. trích dẫn
with tab4:
    k = the("Tìm câu khách viết", "Lọc theo khía cạnh, nhãn cảm xúc và từ khóa")
    c1, c2, c3 = k.columns([2, 2, 3])
    kc = c1.multiselect("Khía cạnh", list(MAU_KC), placeholder="Tất cả")
    nh = c2.multiselect("Nhãn cảm xúc", THU_TU_NHAN, placeholder="Tất cả")
    tu = c3.text_input("Từ khóa trong vế câu", placeholder="ví dụ: ồn, hồ bơi, bữa sáng")
    q = d
    if kc:
        q = q[q.khia_canh.isin(kc)]
    if nh:
        q = q[q.nhan.isin(nh)]
    if tu:
        q = q[q.ve.str.contains(tu, case=False, na=False, regex=False)]
    k.caption(f"{len(q):,} vế câu")
    k.dataframe(q.sort_values("ngay", ascending=False)[
                    ["ve", "khia_canh", "nhan", "title", "phan_khuc", "ngay", "nguon_nhan"]],
                hide_index=True, use_container_width=True, height=560, column_config={
                    "ve": st.column_config.TextColumn("Vế câu", width="large"), "khia_canh": "Khía cạnh",
                    "nhan": "Nhãn", "title": "Cơ sở", "phan_khuc": "Phân khúc",
                    "ngay": st.column_config.DateColumn("Ngày", format="DD/MM/YYYY"), "nguon_nhan": "Nguồn nhãn"})
