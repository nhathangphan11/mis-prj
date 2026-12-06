"""Dashboard Streamlit – cảm nhận khách lưu trú Đà Nẵng theo khía cạnh.

Chạy:  streamlit run dashboard/app.py
Dữ liệu: output/tableau/*.csv (do src/predict_all.py tạo), output/models/results_test.csv.
"""
from pathlib import Path

import pandas as pd
import folium
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

GOC = Path(__file__).resolve().parents[1]
DL = GOC / "output" / "tableau"
MH = GOC / "output" / "models"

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
# bậc màu cho bản đồ (cùng thang phân kỳ)
CHU_GIAI_BD = [("≥ +60%", "#1b64be"), ("+30…60%", "#84b9f3"), ("0…+30%", "#c8c8c8"),
               ("−30…0%", "#ec8a84"), ("< −30%", "#b2302f")]


def mau_diem(x):
    for nguong, (_, m) in zip([0.6, 0.3, 0, -0.3, -9], CHU_GIAI_BD):
        if x >= nguong:
            return m


TOI_THIEU = 5   # ô có ít lượt nhắc hơn thì để trống
CHU_THICH_DR = "Điểm ròng = % tích cực − % tiêu cực (−100% … +100%)"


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
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), font=dict(size=13),
                      legend=dict(orientation="h", y=-0.15, title=None), hoverlabel=dict(font_size=13))
    return fig


def heatmap(d, hang, tieu_de):
    t = tong_hop(d, [hang, "khia_canh"])
    t.loc[t.so_luot < TOI_THIEU, "diem_rong"] = None
    z = t.pivot(index=hang, columns="khia_canh", values="diem_rong")
    n = t.pivot(index=hang, columns="khia_canh", values="so_luot").reindex_like(z)
    chu = z.map(lambda v: "" if pd.isna(v) else f"{v:+.0%}")
    fig = go.Figure(go.Heatmap(
        z=z.values, x=[c.replace("/", "/<br>") for c in z.columns], y=z.index, text=chu.values, texttemplate="%{text}",
        customdata=n.values, colorscale=THANG_PK, zmin=-1, zmax=1, xgap=2, ygap=2,
        colorbar=dict(title="Điểm ròng", tickformat="+.0%"),
        hovertemplate="%{y} · %{x}<br>Điểm ròng %{z:+.0%}<br>%{customdata} lượt nhắc<extra></extra>"))
    fig.update_layout(title=tieu_de)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(tickangle=0)
    return bo_cuc(fig, 130 + 48 * len(z))


d_all, co_so, review = nap()

# ---------------------------------------------------------------- bộ lọc
with st.sidebar:
    st.header("Bộ lọc")
    pk = st.multiselect("Phân khúc", sorted(co_so.phan_khuc.unique()), placeholder="Tất cả")
    kv = st.multiselect("Khu vực", sorted(co_so.khu_vuc.unique()), placeholder="Tất cả")
    nguon = st.radio("Nguồn nhãn", ["Tất cả", "Chỉ nhãn gán tay", "Chỉ mô hình dự đoán"])
    nam_min, nam_max = int(d_all.nam.min()), int(d_all.nam.max())
    nam = st.slider("Năm review", nam_min, nam_max, (nam_min, nam_max))
    st.caption(f"{CHU_THICH_DR}. Ô/cột có ít hơn {TOI_THIEU} lượt nhắc được để trống.")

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

st.title("Cảm nhận khách lưu trú Đà Nẵng theo khía cạnh")
st.caption(f"Phân tích cảm xúc theo khía cạnh (ABSA) trên review Google Maps · {len(d):,} lượt nhắc khía cạnh "
           f"đang hiển thị. {d.nguon_nhan.eq('Mô hình dự đoán').mean():.0%} nhãn do PhoBERT tinh chỉnh dự đoán "
           "(macro-F1 0,72 trên bộ test), còn lại gán tay.".replace(",", ".", 1))

if d.empty:
    st.warning("Không có dữ liệu với bộ lọc hiện tại.")
    st.stop()

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Tổng quan", "Phân khúc & khu vực", "Cơ sở lưu trú",
                                        "Trích dẫn review", "Mô hình"])

# ---------------------------------------------------------------- 1. tổng quan
with tab1:
    k = st.columns(5)
    k[0].metric("Cơ sở", f"{d.placeId.nunique():,}")
    k[1].metric("Review có nhắc khía cạnh", f"{d.review_id.nunique():,}")
    k[2].metric("Lượt nhắc khía cạnh", f"{len(d):,}")
    k[3].metric("Điểm ròng", pct(d.tc.mean() - d.tieu.mean()), help=CHU_THICH_DR)
    k[4].metric("Điểm TB có trọng số", f"{(d.diem_cam_xuc * d.trong_so).sum() / d.trong_so.sum():+.2f}",
                help="Thang −2…+2, có trọng số chọn mẫu phân tầng – ước lượng cho toàn thành phố")

    c1, c2 = st.columns(2)
    t = tong_hop(d, "khia_canh").sort_values("diem_rong")
    fig = px.bar(t, x="diem_rong", y="khia_canh", orientation="h", color="diem_rong",
                 color_continuous_scale=THANG_PK, range_color=(-1, 1),
                 text=t.diem_rong.map(pct), custom_data=["so_luot", "tc", "tieu"])
    fig.update_traces(hovertemplate="%{y}<br>Điểm ròng %{x:+.0%}<br>Tích cực %{customdata[1]:.0%} · "
                                    "Tiêu cực %{customdata[2]:.0%}<br>%{customdata[0]:,} lượt nhắc<extra></extra>",
                      textposition="outside", cliponaxis=False)
    fig.update_layout(title="Điểm ròng theo khía cạnh", coloraxis_showscale=False,
                      xaxis=dict(tickformat="+.0%", title=None, range=[min(0, t.diem_rong.min()) - .1, 1]),
                      yaxis_title=None)
    c1.plotly_chart(bo_cuc(fig), use_container_width=True)

    p = d.groupby(["khia_canh", "nhan"], observed=False).size().rename("n").reset_index()
    p["ty_le"] = p.n / p.groupby("khia_canh").n.transform("sum")
    p["khia_canh"] = pd.Categorical(p.khia_canh, t.khia_canh, ordered=True)
    p = p.sort_values(["khia_canh", "nhan"])
    fig = px.bar(p, x="ty_le", y="khia_canh", color="nhan", orientation="h",
                 color_discrete_map=MAU_NHAN, category_orders={"nhan": THU_TU_NHAN}, custom_data=["n"])
    fig.update_traces(hovertemplate="%{y} · %{fullData.name}<br>%{x:.0%} (%{customdata[0]:,} lượt)<extra></extra>",
                      marker_line_color="white", marker_line_width=1)
    fig.update_layout(title="Phân bố 5 mức cảm xúc", barmode="stack",
                      xaxis=dict(tickformat=".0%", title=None), yaxis_title=None)
    c2.plotly_chart(bo_cuc(fig), use_container_width=True)

    kc_chon = st.multiselect("Khía cạnh trên biểu đồ xu hướng", list(MAU_KC),
                             default=["Phòng", "Nhân viên/Dịch vụ", "Vệ sinh"])
    tn = tong_hop(d[d.nam >= 2019], ["nam", "khia_canh"])
    tn = tn[tn.khia_canh.isin(kc_chon) & (tn.so_luot >= 10)]
    fig = px.line(tn, x="nam", y="diem_rong", color="khia_canh", markers=True, color_discrete_map=MAU_KC,
                  custom_data=["so_luot"])
    fig.update_traces(line_width=2, marker_size=8,
                      hovertemplate="%{fullData.name} · %{x}<br>Điểm ròng %{y:+.0%}<br>%{customdata[0]} lượt<extra></extra>")
    fig.update_layout(title="Điểm ròng theo năm review (từ 2019, ≥10 lượt nhắc/năm)", hovermode="x unified",
                      yaxis=dict(tickformat="+.0%", title=None), xaxis=dict(dtick=1, title=None))
    st.plotly_chart(bo_cuc(fig, 340), use_container_width=True)

# ---------------------------------------------------------------- 2. phân khúc & khu vực
with tab2:
    st.plotly_chart(heatmap(d, "phan_khuc", "Điểm ròng: phân khúc × khía cạnh"), use_container_width=True)
    st.plotly_chart(heatmap(d, "khu_vuc", "Điểm ròng: khu vực × khía cạnh"), use_container_width=True)

    t = tong_hop(d, ["placeId", "title", "phan_khuc", "totalScore"])
    t = t[t.so_luot >= TOI_THIEU]
    fig = px.scatter(t, x="totalScore", y="diem_tb", size="so_luot", hover_name="title",
                     custom_data=["phan_khuc", "so_luot", "diem_rong"], size_max=28)
    fig.update_traces(marker=dict(color="#257de0", opacity=0.7, line=dict(color="white", width=1)),
                      hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]}<br>Điểm Google %{x:.1f}<br>"
                                    "Điểm cảm xúc TB %{y:+.2f}<br>Điểm ròng %{customdata[2]:+.0%}<br>"
                                    "%{customdata[1]} lượt nhắc<extra></extra>")
    fig.update_layout(title="Điểm Google so với cảm xúc trong review (mỗi chấm = 1 cơ sở, cỡ = số lượt nhắc)",
                      xaxis_title="Điểm Google Maps (1–5)", yaxis_title="Điểm cảm xúc TB (−2…+2)")
    st.plotly_chart(bo_cuc(fig, 440), use_container_width=True)
    r = t[["totalScore", "diem_tb"]].corr().iloc[0, 1]
    st.caption(f"Hệ số tương quan Pearson giữa điểm Google và điểm cảm xúc TB: r = {r:.2f} "
               f"({len(t)} cơ sở có ≥ {TOI_THIEU} lượt nhắc).")

# ---------------------------------------------------------------- 3. cơ sở
with tab3:
    kc = st.selectbox("Tô màu theo khía cạnh", ["Tất cả khía cạnh"] + list(MAU_KC))
    dk = d if kc == "Tất cả khía cạnh" else d[d.khia_canh == kc]
    t = tong_hop(dk, "placeId").merge(co_so, on="placeId")
    t = t[t.so_luot >= TOI_THIEU]
    c1, c2 = st.columns([5, 6])
    with c1:
        st.markdown(f"**Bản đồ cơ sở – {kc.lower()}** (màu = điểm ròng, cỡ = số lượt nhắc)")
        ban_do = folium.Map(location=[16.04, 108.21], zoom_start=12, tiles="OpenStreetMap")
        n_max = t.so_luot.max()
        for _, h in t.sort_values("so_luot", ascending=False).iterrows():
            folium.CircleMarker(
                [h.lat, h.lng], radius=4 + 12 * (h.so_luot / n_max) ** 0.5, color="white", weight=1,
                fill=True, fill_color=mau_diem(h.diem_rong), fill_opacity=0.9,
                tooltip=f"<b>{h.title}</b><br>{h.phan_khuc} · {h.khu_vuc}<br>"
                        f"Điểm ròng {h.diem_rong:+.0%} · {h.so_luot} lượt nhắc").add_to(ban_do)
        components.html(ban_do.get_root().render(), height=470)
        st.markdown(" ".join(f'<span style="color:{m}">●</span> {nhan}' for nhan, m in CHU_GIAI_BD),
                    unsafe_allow_html=True)

    bang = t.sort_values("diem_rong", ascending=False)[
        ["title", "phan_khuc", "khu_vuc", "totalScore", "so_luot", "diem_rong", "tc", "tieu"]]
    c2.markdown(f"**Xếp hạng cơ sở – {kc.lower()}** (≥ {TOI_THIEU} lượt nhắc)")
    c2.dataframe(bang, hide_index=True, height=480, use_container_width=True, column_config={
        "title": "Cơ sở", "phan_khuc": "Phân khúc", "khu_vuc": "Khu vực",
        "totalScore": st.column_config.NumberColumn("Google", format="%.1f"),
        "so_luot": st.column_config.NumberColumn("Lượt nhắc"),
        "diem_rong": st.column_config.ProgressColumn("Điểm ròng", min_value=-1, max_value=1, format="percent"),
        "tc": st.column_config.NumberColumn("% tích cực", format="percent"),
        "tieu": st.column_config.NumberColumn("% tiêu cực", format="percent")})

    st.divider()
    ten = st.selectbox("Xem chi tiết một cơ sở", sorted(d.title.unique()))
    dc = d[d.title == ten]
    info = co_so[co_so.title == ten].iloc[0]
    c1, c2 = st.columns([2, 3])
    with c1:
        st.subheader(ten)
        st.write(f"{info.phan_khuc} · {info.khu_vuc} · {info.address}")
        m = st.columns(3)
        m[0].metric("Điểm Google", f"{info.totalScore:.1f}")
        m[1].metric("Lượt nhắc", f"{len(dc):,}")
        m[2].metric("Điểm ròng", pct(dc.tc.mean() - dc.tieu.mean()))
        st.link_button("Mở trên Google Maps", info.url)
    tc = tong_hop(dc, "khia_canh")
    ss = tong_hop(d[d.phan_khuc == info.phan_khuc], "khia_canh")[["khia_canh", "diem_rong"]]
    tc = tc.merge(ss, on="khia_canh", suffixes=("", "_pk")).sort_values("diem_rong_pk")
    fig = go.Figure()
    fig.add_bar(x=tc.diem_rong, y=tc.khia_canh, orientation="h", name=ten[:40], marker_color="#257de0",
                text=[f"{v:+.0%}" for v in tc.diem_rong], textposition="outside", customdata=tc.so_luot,
                cliponaxis=False, hovertemplate="%{y}: %{x:+.0%} (%{customdata} lượt nhắc)<extra></extra>")
    fig.add_scatter(x=tc.diem_rong_pk, y=tc.khia_canh, mode="markers", name=f"TB phân khúc {info.phan_khuc}",
                    marker=dict(symbol="line-ns-open", size=22, color="#191919", line_width=2),
                    hovertemplate="TB phân khúc: %{x:+.0%}<extra></extra>")
    fig.update_layout(title="Điểm ròng theo khía cạnh so với trung bình phân khúc",
                      xaxis=dict(tickformat="+.0%", range=[-1.2, 1.3], title=None), yaxis_title=None)
    c2.plotly_chart(bo_cuc(fig, 360), use_container_width=True)

    c1, c2 = st.columns(2)
    cot_tt = {"khia_canh": "Khía cạnh", "nhan": "Nhãn", "ve": "Vế câu", "ngay": st.column_config.DateColumn("Ngày", format="DD/MM/YYYY")}
    c1.markdown("**Khách khen**")
    c1.dataframe(dc[dc.diem_cam_xuc > 0].sort_values("ngay", ascending=False)[["khia_canh", "nhan", "ve", "ngay"]],
                 hide_index=True, use_container_width=True, column_config=cot_tt)
    c2.markdown("**Khách chê**")
    c2.dataframe(dc[dc.diem_cam_xuc < 0].sort_values("ngay", ascending=False)[["khia_canh", "nhan", "ve", "ngay"]],
                 hide_index=True, use_container_width=True, column_config=cot_tt)

# ---------------------------------------------------------------- 4. trích dẫn
with tab4:
    c1, c2, c3 = st.columns([2, 2, 3])
    kc = c1.multiselect("Khía cạnh", list(MAU_KC), placeholder="Tất cả")
    nh = c2.multiselect("Nhãn cảm xúc", THU_TU_NHAN, placeholder="Tất cả")
    tu = c3.text_input("Tìm từ khóa trong vế câu", placeholder="ví dụ: ồn, hồ bơi, bữa sáng")
    q = d
    if kc:
        q = q[q.khia_canh.isin(kc)]
    if nh:
        q = q[q.nhan.isin(nh)]
    if tu:
        q = q[q.ve.str.contains(tu, case=False, na=False, regex=False)]
    st.caption(f"{len(q):,} vế câu")
    st.dataframe(q.sort_values("ngay", ascending=False)[
                     ["ve", "khia_canh", "nhan", "title", "phan_khuc", "ngay", "nguon_nhan"]],
                 hide_index=True, use_container_width=True, height=560, column_config={
                     "ve": st.column_config.TextColumn("Vế câu", width="large"), "khia_canh": "Khía cạnh",
                     "nhan": "Nhãn", "title": "Cơ sở", "phan_khuc": "Phân khúc",
                     "ngay": st.column_config.DateColumn("Ngày", format="DD/MM/YYYY"), "nguon_nhan": "Nguồn nhãn"})

# ---------------------------------------------------------------- 5. mô hình
with tab5:
    st.markdown("So sánh 3 mô hình phân loại cảm xúc 5 mức trên **bộ test** (1.128 cặp, người duyệt nhãn). "
                "BiLSTM và PhoBERT + BiLSTM chạy 5 seed, PhoBERT tinh chỉnh 3 seed; số liệu là trung bình ± độ lệch chuẩn.")
    kq = pd.read_csv(MH / "results_test.csv")
    ten_mh = {"bilstm": "BiLSTM", "phobert_bilstm": "PhoBERT + BiLSTM", "phobert_ft": "PhoBERT tinh chỉnh"}
    kq["Mô hình"] = kq.model.map(ten_mh)
    cs = {"macro_f1": "Macro-F1", "acc": "Accuracy", "acc_pm1": "Acc@±1", "mae": "MAE", "macro_f1_3": "F1 3 mức",
          "giay": "Giây/lần"}
    g = kq.groupby("Mô hình", sort=False)[list(cs)]
    tb, lc = g.mean(), g.std()
    bang = tb.map("{:.3f}".format) + " ± " + lc.map("{:.3f}".format)
    bang["giay"] = tb.giay.round().astype(int).astype(str)
    st.dataframe(bang.rename(columns=cs), use_container_width=True)
    c1, _ = st.columns([3, 2])
    for cot_, hinh in ((c1, "fig10_model_f1_test.png"), (st, "fig11_confusion_test.png")):
        if (GOC / "output" / "figures" / hinh).exists():
            cot_.image(str(GOC / "output" / "figures" / hinh), use_container_width=True)
    st.caption("PhoBERT tinh chỉnh khác biệt có ý nghĩa so với hai mô hình còn lại ở mọi seed (McNemar, p ≤ 0,0003); "
               "PhoBERT + BiLSTM hơn BiLSTM chỉ có ý nghĩa ở 1/3 seed. Chi tiết: notebooks/07_absa_models.ipynb.")
