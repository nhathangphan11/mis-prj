"""Tạo dự án Power BI (.pbip) cho dashboard cảm xúc theo khía cạnh.

Chạy:  python3 src/build_powerbi.py
Kết quả: thư mục powerbi/ — mở powerbi/DaNang_ABSA.pbip bằng Power BI Desktop.

Mô hình đọc 3 file CSV trong output/tableau/ (do src/predict_all.py tạo).
Mặc định đọc từ GitHub (raw); đổi tham số ThuMucDuLieu sang thư mục máy nếu muốn.
"""
import json
import shutil
import uuid
from pathlib import Path


def tag(*x):
    """lineageTag cố định giữa các lần chạy."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "mis-prj/" + "/".join(x)))

GOC = Path(__file__).resolve().parents[1]
RA = GOC / "powerbi"
TEN = "DaNang_ABSA"
URL_MAC_DINH = "https://raw.githubusercontent.com/nhathangphan11/mis-prj/main/output/tableau/"

F, C, R = "Cảm xúc", "Cơ sở", "Review"   # tên bảng trong mô hình

# ---------------------------------------------------------------- mô hình dữ liệu
def cot(ten, nguon, kieu="string", an=False, **them):
    d = {"name": ten, "dataType": kieu, "sourceColumn": nguon,
         "summarizeBy": "none", "lineageTag": tag("cot", nguon, ten)}
    if an:
        d["isHidden"] = True
    d.update(them)
    return d


def bang(ten, cols, m, do_luong=()):
    return {"name": ten, "lineageTag": tag("bang", ten),
            "columns": cols, "measures": list(do_luong),
            "partitions": [{"name": ten, "mode": "import",
                            "source": {"type": "m", "expression": m.split("\n")}}]}


M_FACT = """let
    Nguon = Csv.Document(DocNguon("fact_khia_canh.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    TieuDe = Table.PromoteHeaders(Nguon, [PromoteAllScalars = true]),
    Kieu = Table.TransformColumnTypes(TieuDe, {{"diem_cam_xuc", Int64.Type}, {"do_tin_cay", type number}}, "en-US"),
    ThuTu = Table.AddColumn(Kieu, "nhan_thu_tu", each [diem_cam_xuc] + 3, Int64.Type)
in
    ThuTu"""

M_COSO = """let
    Nguon = Csv.Document(DocNguon("dim_co_so.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    TieuDe = Table.PromoteHeaders(Nguon, [PromoteAllScalars = true]),
    Kieu = Table.TransformColumnTypes(TieuDe, {{"totalScore", type number}, {"reviewsCount", Int64.Type}, {"trong_so", type number}, {"lat", type number}, {"lng", type number}}, "en-US")
in
    Kieu"""

M_REVIEW = """let
    Nguon = Csv.Document(DocNguon("dim_review.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    TieuDe = Table.PromoteHeaders(Nguon, [PromoteAllScalars = true]),
    Kieu = Table.TransformColumnTypes(TieuDe, {{"ngay", type date}, {"diem", Int64.Type}, {"diem_phong", type number}, {"diem_dich_vu", type number}, {"diem_vi_tri", type number}, {"so_tu", Int64.Type}}, "en-US"),
    Nam = Table.AddColumn(Kieu, "nam_so", each if [ngay] = null then null else List.Max({Date.Year([ngay]), 2018}), Int64.Type),
    NhomNam = Table.AddColumn(Nam, "nam_nhom", each if [nam_so] = null then null else if [nam_so] = 2018 then "≤2018" else Text.From([nam_so]), type text)
in
    NhomNam"""


def do(ten, bt, fmt=None, thu_muc=None, mo_ta=None):
    d = {"name": ten, "expression": bt.split("\n"), "lineageTag": tag("do", ten)}
    if fmt:
        d["formatString"] = fmt
    if thu_muc:
        d["displayFolder"] = thu_muc
    if mo_ta:
        d["description"] = mo_ta
    return d


Q = f"'{F}'"
DO_LUONG = [
    do("Số lượt nhắc", f"COUNTROWS({Q})", "#,0", "Đếm", "Số cặp (vế câu, khía cạnh)"),
    do("Số cơ sở", f"DISTINCTCOUNT({Q}[placeId])", "#,0", "Đếm"),
    do("Số review", f"DISTINCTCOUNT({Q}[review_id])", "#,0", "Đếm"),
    do("Điểm cảm xúc TB", f"AVERAGE({Q}[Điểm cảm xúc])", "+0.00;-0.00;0.00", "Cảm xúc",
       "Trung bình thang −2 (rất tiêu cực) … +2 (rất tích cực)"),
    do("% Tích cực", f"DIVIDE(CALCULATE(COUNTROWS({Q}), {Q}[Cực tính] = \"Tích cực\"), [Số lượt nhắc])",
       "0.0%", "Cảm xúc"),
    do("% Tiêu cực", f"DIVIDE(CALCULATE(COUNTROWS({Q}), {Q}[Cực tính] = \"Tiêu cực\"), [Số lượt nhắc])",
       "0.0%", "Cảm xúc"),
    do("Điểm ròng", "[% Tích cực] - [% Tiêu cực]", "+0%;-0%;0%", "Cảm xúc",
       "Net sentiment score = %tích cực − %tiêu cực, từ −100% đến +100%"),
    do("Điểm ròng (đủ dữ liệu)", "IF([Số lượt nhắc] >= 5, [Điểm ròng])", "+0%;-0%;0%", "Cảm xúc",
       "Điểm ròng, để trống nếu ít hơn 5 lượt nhắc"),
    do("Điểm TB có trọng số",
       f"DIVIDE(\n    SUMX({Q}, {Q}[Điểm cảm xúc] * RELATED('{C}'[Trọng số])),\n"
       f"    SUMX({Q}, RELATED('{C}'[Trọng số]))\n)",
       "+0.00;-0.00;0.00", "Cảm xúc", "Ước lượng toàn thành phố theo trọng số mẫu phân tầng"),
    do("Điểm Google TB", f"AVERAGE('{C}'[Điểm Google])", "0.0", "Cảm xúc"),
    do("% do mô hình dự đoán",
       f"DIVIDE(CALCULATE(COUNTROWS({Q}), {Q}[Nguồn nhãn] = \"Mô hình dự đoán\"), [Số lượt nhắc])",
       "0%", "Đếm"),
    do("Màu cột", "VAR x = [Điểm ròng]\nRETURN\n    IF(NOT ISBLANK(x),\n        SWITCH(TRUE(),\n"
       "            x >= 0.6, \"#1A9850\",\n            x >= 0.3, \"#66BD63\",\n            x >= 0, \"#A6D96A\",\n"
       "            x >= -0.3, \"#F46D43\",\n            \"#D73027\"))", None, "Định dạng"),
    do("Màu ô", "VAR x = [Điểm ròng (đủ dữ liệu)]\nRETURN\n    IF(NOT ISBLANK(x),\n        SWITCH(TRUE(),\n"
       "            x >= 0.6, \"#66BD63\",\n            x >= 0.4, \"#A6D96A\",\n            x >= 0.2, \"#D9EF8B\",\n"
       "            x >= 0, \"#FFFFBF\",\n            x >= -0.2, \"#FEE08B\",\n            x >= -0.4, \"#FDAE61\",\n"
       "            \"#F46D43\"))", None, "Định dạng"),
]

BANG = [
    bang(F, [
        cot("pair_id", "pair_id", an=True), cot("clause_id", "clause_id", an=True),
        cot("review_id", "review_id", an=True), cot("placeId", "placeId", an=True),
        cot("Khía cạnh", "khia_canh"), cot("Vế câu", "ve"),
        cot("Nhãn cảm xúc", "nhan", sortByColumn="Thứ tự nhãn"),
        cot("Điểm cảm xúc", "diem_cam_xuc", "int64", summarizeBy="average"),
        cot("Cực tính", "cuc_tinh"), cot("Nguồn nhãn", "nguon_nhan"),
        cot("Nhãn dự đoán", "nhan_du_doan"), cot("Độ tin cậy", "do_tin_cay", "double", formatString="0%"),
        cot("Thứ tự nhãn", "nhan_thu_tu", "int64", an=True),
    ], M_FACT, DO_LUONG),
    bang(C, [
        cot("placeId", "placeId", an=True), cot("Cơ sở", "title"),
        cot("Phân khúc", "phan_khuc"), cot("Khu vực", "khu_vuc"), cot("Phường", "phuong"),
        cot("Loại hình Google", "categoryName"), cot("Hạng sao", "hotelStars"),
        cot("Điểm Google", "totalScore", "double"), cot("Số review Google", "reviewsCount", "int64"),
        cot("Trọng số", "trong_so", "double"),
        cot("Vĩ độ", "lat", "double", dataCategory="Latitude"),
        cot("Kinh độ", "lng", "double", dataCategory="Longitude"),
        cot("Địa chỉ", "address"), cot("Link Google Maps", "url", dataCategory="WebUrl"),
    ], M_COSO),
    bang(R, [
        cot("review_id", "review_id", an=True), cot("placeId", "placeId", an=True),
        cot("Ngày", "ngay", "dateTime", formatString="dd/MM/yyyy"),
        cot("Năm", "nam_nhom", sortByColumn="Năm (số)"),
        cot("Năm (số)", "nam_so", "int64", an=True),
        cot("Sao review", "diem", "int64", summarizeBy="average"),
        cot("Điểm phòng", "diem_phong", "double", summarizeBy="average"),
        cot("Điểm dịch vụ", "diem_dich_vu", "double", summarizeBy="average"),
        cot("Điểm vị trí", "diem_vi_tri", "double", summarizeBy="average"),
        cot("Số từ", "so_tu", "int64"), cot("Nội dung review", "text"),
    ], M_REVIEW),
]

MO_HINH = {
    "name": "SemanticModel",
    "compatibilityLevel": 1567,
    "model": {
        "culture": "vi-VN",
        "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
        "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "sourceQueryCulture": "en-US",
        "tables": BANG,
        "relationships": [
            {"name": "cx_coso", "fromTable": F, "fromColumn": "placeId", "toTable": C, "toColumn": "placeId"},
            {"name": "cx_review", "fromTable": F, "fromColumn": "review_id", "toTable": R, "toColumn": "review_id"},
        ],
        "expressions": [
            {"name": "ThuMucDuLieu", "kind": "m", "lineageTag": tag("thamso"),
             "description": "URL GitHub raw hoặc thư mục trên máy (kết thúc bằng / hoặc \\) chứa các file CSV",
             "expression": f'"{URL_MAC_DINH}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]'},
            {"name": "DocNguon", "kind": "m", "lineageTag": tag("ham"),
             "expression": [
                 "(ten as text) as binary =>",
                 "    if Text.StartsWith(ThuMucDuLieu, \"http\")",
                 "    then Web.Contents(ThuMucDuLieu, [RelativePath = ten])",
                 "    else File.Contents(ThuMucDuLieu & ten)"]},
        ],
        "annotations": [
            {"name": "PBI_QueryOrder", "value": json.dumps(["ThuMucDuLieu", "DocNguon", F, C, R])},
            {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
        ],
    },
}

# ---------------------------------------------------------------- báo cáo
BI_DANH = {F: "f", C: "c", R: "r"}
MAU_NHAN = {"Rất tiêu cực": "#D73027", "Tiêu cực": "#FC8D59", "Trung tính": "#BDBDBD",
            "Tích cực": "#91CF60", "Rất tích cực": "#1A9850"}


def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + v.replace("'", "''") + "'"}}}


def ref_do(ten):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": F}}, "Property": ten}}


class Visual:
    dem = 0

    def __init__(self, loai, x, y, w, h, vai_tro=None, tieu_de=None, objects=None, sap_xep=None, z=0):
        Visual.dem += 1
        self.loai, self.vt, self.tieu_de = loai, vai_tro or {}, tieu_de
        self.vi_tri = dict(x=x, y=y, width=w, height=h, z=z)
        self.objects, self.sap_xep = objects or {}, sap_xep

    def build(self):
        tu, chon, proj = {}, [], {}
        for vai, cac_truong in self.vt.items():
            proj[vai] = []
            for (bang_, truong, kieu) in cac_truong:
                bd = BI_DANH[bang_]
                tu[bd] = {"Name": bd, "Entity": bang_, "Type": 0}
                nguon = {"Expression": {"SourceRef": {"Source": bd}}, "Property": truong}
                if kieu == "do":
                    bt, ten = {"Measure": nguon}, f"{bang_}.{truong}"
                elif kieu == "tb":
                    bt, ten = {"Aggregation": {"Expression": {"Column": nguon}, "Function": 1}}, f"Avg({bang_}.{truong})"
                else:
                    bt, ten = {"Column": nguon}, f"{bang_}.{truong}"
                if not any(s["Name"] == ten for s in chon):
                    chon.append({**bt, "Name": ten})
                proj[vai].append({"queryRef": ten})
        sv = {"visualType": self.loai, "projections": proj,
              "prototypeQuery": {"Version": 2, "From": list(tu.values()), "Select": chon},
              "drillFilterOtherVisuals": True}
        if self.sap_xep:
            bang_, truong, huong = self.sap_xep
            sv["prototypeQuery"]["OrderBy"] = [{"Direction": 2 if huong == "giam" else 1, "Expression": {
                "Measure": {"Expression": {"SourceRef": {"Source": BI_DANH[bang_]}}, "Property": truong}}}]
        if self.objects:
            sv["objects"] = self.objects
        vc = {}
        if self.tieu_de:
            vc["title"] = [{"properties": {"show": lit(True), "text": lit(self.tieu_de)}}]
        if vc:
            sv["vcObjects"] = vc
        name = uuid.uuid5(uuid.NAMESPACE_URL, f"mis-prj/visual/{Visual.dem}").hex[:20]
        cfg = {"name": name, "layouts": [{"id": 0, "position": self.vi_tri}], "singleVisual": sv}
        if not proj:
            cfg["singleVisual"].pop("prototypeQuery")
        return {**{k: self.vi_tri[k] for k in ("x", "y", "z", "width", "height")},
                "config": json.dumps(cfg, ensure_ascii=False), "filters": "[]"}


def textbox(x, y, w, h, dong):
    """dong: list (chữ, cỡ, đậm)."""
    para = [{"textRuns": [{"value": t, "textStyle": {"fontSize": f"{s}pt", **({"fontWeight": "bold"} if b else {})}}]}
            for t, s, b in dong]
    return Visual("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": para}}]})


def slicer(x, y, w, h, bang_, truong):
    return Visual("slicer", x, y, w, h, {"Values": [(bang_, truong, "cot")]},
                  objects={"data": [{"properties": {"mode": lit("Dropdown")}}]})


def the(x, y, w, h, ten_do):
    return Visual("card", x, y, w, h, {"Values": [(F, ten_do, "do")]})


TAT_CA = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
TO_COT = {"dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": ref_do("Màu cột")}}}},
                         "selector": TAT_CA}],
          "labels": [{"properties": {"show": lit(True)}}]}


def to_o(ten_do):
    return {"values": [{"properties": {"backColor": {"solid": {"color": {"expr": ref_do("Màu ô")}}}},
                        "selector": {**TAT_CA, "metadata": f"{F}.{ten_do}"}}]}


TO_NHAN = {"dataPoint": [
    {"properties": {"fill": {"solid": {"color": lit(mau)}}},
     "selector": {"data": [{"scopeId": {"Comparison": {
         "ComparisonKind": 0,
         "Left": {"Column": {"Expression": {"SourceRef": {"Entity": F}}, "Property": "Nhãn cảm xúc"}},
         "Right": {"Literal": {"Value": f"'{nhan}'"}}}}}]}}
    for nhan, mau in MAU_NHAN.items()]}


def tieu_de_trang(ten):
    return textbox(20, 8, 900, 44, [(ten, 18, True)])


GHI_CHU = textbox(20, 690, 1240, 26, [(
    "Điểm ròng = %tích cực − %tiêu cực. 69% cặp do PhoBERT tinh chỉnh dự đoán (macro-F1 0,72 trên bộ test), "
    "còn lại là nhãn gán tay. Ô trống: ít hơn 5 lượt nhắc.", 9, False)])

TRANG = [
    ("Tổng quan", [
        tieu_de_trang("Cảm nhận khách lưu trú Đà Nẵng theo khía cạnh"),
        slicer(20, 56, 300, 56, C, "Phân khúc"),
        slicer(335, 56, 300, 56, C, "Khu vực"),
        slicer(650, 56, 300, 56, F, "Nguồn nhãn"),
        the(20, 120, 236, 84, "Số cơ sở"),
        the(271, 120, 236, 84, "Số review"),
        the(522, 120, 236, 84, "Số lượt nhắc"),
        the(773, 120, 236, 84, "Điểm ròng"),
        the(1024, 120, 236, 84, "Điểm TB có trọng số"),
        Visual("clusteredBarChart", 20, 214, 610, 300,
               {"Category": [(F, "Khía cạnh", "cot")], "Y": [(F, "Điểm ròng", "do")]},
               "Điểm ròng theo khía cạnh", TO_COT, (F, "Điểm ròng", "giam")),
        Visual("hundredPercentStackedBarChart", 650, 214, 610, 300,
               {"Category": [(F, "Khía cạnh", "cot")], "Series": [(F, "Nhãn cảm xúc", "cot")],
                "Y": [(F, "Số lượt nhắc", "do")]},
               "Phân bố 5 mức cảm xúc theo khía cạnh", TO_NHAN),
        Visual("lineChart", 20, 524, 1240, 160,
               {"Category": [(R, "Năm", "cot")], "Y": [(F, "Điểm ròng", "do")]},
               "Điểm ròng theo năm review", {"labels": [{"properties": {"show": lit(True)}}]}),
        GHI_CHU,
    ]),
    ("Phân khúc & khu vực", [
        tieu_de_trang("So sánh phân khúc và khu vực"),
        slicer(960, 8, 300, 56, F, "Nguồn nhãn"),
        Visual("pivotTable", 20, 70, 760, 300,
               {"Rows": [(C, "Phân khúc", "cot")], "Columns": [(F, "Khía cạnh", "cot")],
                "Values": [(F, "Điểm ròng (đủ dữ liệu)", "do")]},
               "Điểm ròng: phân khúc × khía cạnh", to_o("Điểm ròng (đủ dữ liệu)")),
        Visual("pivotTable", 20, 380, 760, 300,
               {"Rows": [(C, "Khu vực", "cot")], "Columns": [(F, "Khía cạnh", "cot")],
                "Values": [(F, "Điểm ròng (đủ dữ liệu)", "do")]},
               "Điểm ròng: khu vực × khía cạnh", to_o("Điểm ròng (đủ dữ liệu)")),
        Visual("scatterChart", 800, 70, 460, 610,
               {"Category": [(C, "Cơ sở", "cot")], "Series": [(C, "Phân khúc", "cot")],
                "X": [(F, "Điểm Google TB", "do")], "Y": [(F, "Điểm cảm xúc TB", "do")],
                "Size": [(F, "Số lượt nhắc", "do")]},
               "Điểm Google so với cảm xúc trong review (mỗi chấm = 1 cơ sở)"),
        GHI_CHU,
    ]),
    ("Chi tiết cơ sở", [
        tieu_de_trang("Chi tiết từng cơ sở"),
        slicer(20, 56, 300, 56, F, "Khía cạnh"),
        slicer(335, 56, 300, 56, C, "Phân khúc"),
        slicer(650, 56, 610, 56, C, "Cơ sở"),
        Visual("map", 20, 120, 480, 330,
               {"Category": [(C, "Cơ sở", "cot")], "Series": [(C, "Phân khúc", "cot")],
                "Y": [(C, "Vĩ độ", "tb")], "X": [(C, "Kinh độ", "tb")],
                "Size": [(F, "Số lượt nhắc", "do")], "Tooltips": [(F, "Điểm ròng", "do")]},
               "Bản đồ cơ sở (cỡ = số lượt nhắc)"),
        Visual("pivotTable", 515, 120, 745, 330,
               {"Rows": [(C, "Cơ sở", "cot")], "Columns": [(F, "Khía cạnh", "cot")],
                "Values": [(F, "Điểm ròng (đủ dữ liệu)", "do")]},
               "Điểm ròng: cơ sở × khía cạnh", to_o("Điểm ròng (đủ dữ liệu)")),
        Visual("tableEx", 20, 460, 1240, 224,
               {"Values": [(C, "Cơ sở", "cot"), (F, "Khía cạnh", "cot"), (F, "Nhãn cảm xúc", "cot"),
                           (F, "Vế câu", "cot"), (R, "Ngày", "cot"), (F, "Nguồn nhãn", "cot")]},
               "Trích dẫn từ review"),
        GHI_CHU,
    ]),
]


def kiem_tra():
    """Đối chiếu mọi trường dùng trong báo cáo với mô hình."""
    co = {(b["name"], c["name"]) for b in BANG for c in b["columns"]}
    co |= {(F, d["name"]) for d in DO_LUONG}
    for _, vs in TRANG:
        for v in vs:
            for cac in v.vt.values():
                for b, t, _ in cac:
                    assert (b, t) in co, f"thiếu trường {b}.{t}"
    for b in BANG:
        for c in b["columns"]:
            if "sortByColumn" in c:
                assert any(x["name"] == c["sortByColumn"] for x in b["columns"])


def main():
    kiem_tra()
    if RA.exists():
        shutil.rmtree(RA)
    sm, rp = RA / f"{TEN}.SemanticModel", RA / f"{TEN}.Report"
    sm.mkdir(parents=True)
    rp.mkdir(parents=True)

    def ghi(p, obj):
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) if not isinstance(obj, str) else obj,
                     encoding="utf-8")

    ghi(RA / f"{TEN}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{TEN}.Report"}}],
                             "settings": {"enableAutoRecovery": True}})
    ghi(sm / "definition.pbism", {"version": "4.0", "settings": {}})
    ghi(sm / "model.bim", MO_HINH)
    ghi(rp / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{TEN}.SemanticModel"}}})
    for thu_muc, loai in ((sm, "SemanticModel"), (rp, "Report")):
        ghi(thu_muc / ".platform", {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": loai, "displayName": TEN},
            "config": {"version": "2.0", "logicalId": "00000000-0000-0000-0000-00000000000" + ("1" if loai == "Report" else "2")}})

    sections = []
    for i, (ten, vs) in enumerate(TRANG):
        sections.append({"name": f"Trang{i + 1}", "displayName": ten, "displayOption": 1, "ordinal": i,
                         "width": 1280, "height": 720, "config": "{}", "filters": "[]",
                         "visualContainers": [v.build() for v in vs]})
    bao_cao = {"config": json.dumps({"version": "5.43", "themeCollection": {}, "activeSectionIndex": 0,
                                     "defaultDrillFilterOtherVisuals": True,
                                     "settings": {"useStylableVisualContainerHeader": True}}),
               "layoutOptimization": 0, "filters": "[]", "sections": sections}
    ghi(rp / "report.json", bao_cao)
    ghi(RA / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print("Xong:", RA / f"{TEN}.pbip", "–", sum(len(s["visualContainers"]) for s in sections), "visual")


if __name__ == "__main__":
    main()
