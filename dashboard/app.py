"""Dashboard Streamlit – cảm nhận khách lưu trú Đà Nẵng theo khía cạnh.

Chạy:  streamlit run dashboard/app.py
Dữ liệu: output/tableau/*.csv (do src/predict_all.py tạo).
"""
from pathlib import Path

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
.kpi-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .8rem; margin: .3rem 0 1rem;}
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


def kpi(o):
    html = "".join(f'<div class="kpi" style="--c:{c}" title="{g}"><div class="lb">{lb}</div>'
                   f'<div class="vl">{vl}</div><div class="sb">{sb}</div></div>' for lb, vl, sb, c, g in o)
    st.markdown(f'<div class="kpi-grid">{html}</div>', unsafe_allow_html=True)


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
with tab3:
    kc = st.selectbox("Tô màu theo khía cạnh", ["Tất cả khía cạnh"] + list(MAU_KC))
    dk = d if kc == "Tất cả khía cạnh" else d[d.khia_canh == kc]
    t = tong_hop(dk, "placeId").merge(co_so, on="placeId")
    t = t[t.so_luot >= TOI_THIEU].copy()
    t["muc"] = t.diem_rong.map(muc_diem)
    c1, c2 = st.columns([5, 6], gap="medium")
    with c1:
        k = the(f"Bản đồ cơ sở – {kc.lower()}", "Màu = điểm ròng, cỡ = số lượt nhắc · cuộn để phóng to/thu nhỏ")
        fig = px.scatter_map(t.sort_values("so_luot", ascending=False), lat="lat", lon="lng", size="so_luot",
                             color="muc", color_discrete_map=dict(CHU_GIAI_BD),
                             category_orders={"muc": [n for n, _ in CHU_GIAI_BD]}, size_max=22,
                             hover_name="title", custom_data=["phan_khuc", "khu_vuc", "diem_rong", "so_luot"],
                             center=dict(lat=16.045, lon=108.2), zoom=10.6, map_style="carto-positron")
        fig.update_traces(marker=dict(opacity=0.85, sizemin=5),
                          hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]} · %{customdata[1]}<br>"
                                        "Điểm ròng %{customdata[2]:+.0%} · %{customdata[3]} lượt nhắc<extra></extra>")
        fig.update_layout(height=470, margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
                          paper_bgcolor="rgba(0,0,0,0)")
        ve(k, fig, scrollZoom=True)
        k.markdown('<div class="legend">' + "".join(f'<span><i style="background:{m}"></i>{n}</span>'
                                                     for n, m in CHU_GIAI_BD) + "</div>", unsafe_allow_html=True)

    bang = t.sort_values("diem_rong", ascending=False)[
        ["title", "phan_khuc", "khu_vuc", "totalScore", "so_luot", "diem_rong", "tc", "tieu"]]
    with c2:
        the(f"Xếp hạng cơ sở – {kc.lower()}", f"Cơ sở có ≥ {TOI_THIEU} lượt nhắc, sắp theo điểm ròng").dataframe(
            bang, hide_index=True, height=490, use_container_width=True, column_config={
                "title": "Cơ sở", "phan_khuc": "Phân khúc", "khu_vuc": "Khu vực",
                "totalScore": st.column_config.NumberColumn("Google", format="%.1f"),
                "so_luot": st.column_config.NumberColumn("Lượt nhắc"),
                "diem_rong": st.column_config.ProgressColumn("Điểm ròng", min_value=-1, max_value=1, format="percent"),
                "tc": st.column_config.NumberColumn("% tích cực", format="percent"),
                "tieu": st.column_config.NumberColumn("% tiêu cực", format="percent")})

    st.markdown("#### Hồ sơ cơ sở")
    ten = st.selectbox("Chọn cơ sở", sorted(d.title.unique()))
    dc = d[d.title == ten]
    info = co_so[co_so.title == ten].iloc[0]
    c1, c2 = st.columns([2, 3], gap="medium")
    with c1:
        k = the(ten, f"{info.phan_khuc} · {info.khu_vuc}<br>{info.address}")
        with k:
            drc = dc.tc.mean() - dc.tieu.mean()
            kpi([("Điểm Google", f"{info.totalScore:.1f}", "trên 5", "#f2a600", ""),
                 ("Lượt nhắc", f"{len(dc):,}", "khía cạnh", "#84b9f3", ""),
                 ("Điểm ròng", pct(drc), "khen − chê", mau_diem(drc) if pd.notna(drc) else "#c8c8c8", "")])
            st.link_button("📍 Mở trên Google Maps", info.url, use_container_width=True)
    tc = tong_hop(dc, "khia_canh")
    ss = tong_hop(d[d.phan_khuc == info.phan_khuc], "khia_canh")[["khia_canh", "diem_rong"]]
    tc = tc.merge(ss, on="khia_canh", suffixes=("", "_pk")).sort_values("diem_rong_pk")
    fig = go.Figure()
    fig.add_bar(x=tc.diem_rong, y=tc.khia_canh, orientation="h", name=ten[:40],
                marker_color=[mau_diem(v) for v in tc.diem_rong],
                text=[f"{v:+.0%}" for v in tc.diem_rong], textposition="outside", customdata=tc.so_luot,
                cliponaxis=False, hovertemplate="%{y}: %{x:+.0%} (%{customdata} lượt nhắc)<extra></extra>")
    fig.add_scatter(x=tc.diem_rong_pk, y=tc.khia_canh, mode="markers", name=f"TB phân khúc {info.phan_khuc}",
                    marker=dict(symbol="line-ns-open", size=22, color="#191919", line_width=2),
                    hovertemplate="TB phân khúc: %{x:+.0%}<extra></extra>")
    fig.update_layout(bargap=0.35, xaxis=dict(tickformat="+.0%", range=[-1.2, 1.3], title=None), yaxis_title=None)
    with c2:
        ve(the("Điểm ròng theo khía cạnh", f"Cột = cơ sở này, vạch đen = trung bình phân khúc {info.phan_khuc}"),
           bo_cuc(fig, 340))

    c1, c2 = st.columns(2, gap="medium")
    cot_tt = {"khia_canh": "Khía cạnh", "nhan": "Nhãn", "ve": st.column_config.TextColumn("Vế câu", width="large"),
              "ngay": st.column_config.DateColumn("Ngày", format="DD/MM/YYYY")}
    with c1:
        the("👍 Khách khen", "Mới nhất trước").dataframe(
            dc[dc.diem_cam_xuc > 0].sort_values("ngay", ascending=False)[["ve", "khia_canh", "nhan", "ngay"]],
            hide_index=True, use_container_width=True, column_config=cot_tt)
    with c2:
        the("👎 Khách chê", "Mới nhất trước").dataframe(
            dc[dc.diem_cam_xuc < 0].sort_values("ngay", ascending=False)[["ve", "khia_canh", "nhan", "ngay"]],
            hide_index=True, use_container_width=True, column_config=cot_tt)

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
