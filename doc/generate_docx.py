import os
import shutil
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


def set_columns(section, num=2, space_pt=18):
    sectPr = section._sectPr
    cols = sectPr.xpath("./w:cols")
    col_el = cols[0] if cols else OxmlElement("w:cols")
    if not cols:
        sectPr.append(col_el)
    col_el.set(qn("w:num"), str(num))
    if num > 1:
        col_el.set(qn("w:space"), str(int(space_pt * 20)))
    elif qn("w:space") in col_el.attrib:
        del col_el.attrib[qn("w:space")]


def switch_section(doc, cols=2, space_pt=18):
    sec = doc.add_section(WD_SECTION.CONTINUOUS)
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11.0)
    sec.left_margin = Inches(0.625)
    sec.right_margin = Inches(0.625)
    sec.top_margin = Inches(0.625)
    sec.bottom_margin = Inches(0.625)
    set_columns(sec, num=cols, space_pt=space_pt)
    return sec


def set_cell_shading(cell, fill_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_fixed_table_xml(table, col_widths_in, borders=True, cell_pad_lr_dxa=32, cell_pad_tb_dxa=26):
    total_twips = sum(int(round(w * 1440)) for w in col_widths_in)
    tblPr = table._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:tblCellMar", "w:tblBorders"):
        for el in tblPr.xpath(f"./{tag}"):
            tblPr.remove(el)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_twips}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        f'<w:top w:w="{cell_pad_tb_dxa}" w:type="dxa"/>'
        f'<w:bottom w:w="{cell_pad_tb_dxa}" w:type="dxa"/>'
        f'<w:left w:w="{cell_pad_lr_dxa}" w:type="dxa"/>'
        f'<w:right w:w="{cell_pad_lr_dxa}" w:type="dxa"/>'
        '</w:tblCellMar>'
    ))
    if borders:
        tblPr.append(parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="64748B"/>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="64748B"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="none"/><w:right w:val="none"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
            '</w:tblBorders>'
        ))
    else:
        tblPr.append(parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:bottom w:val="none"/>'
            '<w:left w:val="none"/><w:right w:val="none"/>'
            '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
            '</w:tblBorders>'
        ))

    tblGrid = table._tbl.tblGrid
    for gc in list(tblGrid):
        tblGrid.remove(gc)
    for w_in in col_widths_in:
        tw = int(round(w_in * 1440))
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(tw))
        tblGrid.append(gc)

    for r_idx, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        if borders and r_idx == 0:
            trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
        for c_idx, cell in enumerate(row.cells):
            if c_idx < len(col_widths_in):
                tw = int(round(col_widths_in[c_idx] * 1440))
                tcPr = cell._tc.get_or_add_tcPr()
                for el in tcPr.xpath("./w:tcW"):
                    tcPr.remove(el)
                tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{tw}" w:type="dxa"/>'))


def add_formatted_runs(p, parts, font_size=9.5):
    for item in parts:
        txt = item[0]
        b = item[1] if len(item) > 1 else False
        i = item[2] if len(item) > 2 else False
        sub = item[3] if len(item) > 3 else False
        sup = item[4] if len(item) > 4 else False
        r = p.add_run(txt)
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        r.bold = b
        r.italic = i
        if sub:
            r.font.subscript = True
        if sup:
            r.font.superscript = True
    return p


def add_body(doc, text_or_parts, space_after=3.6, font_size=9.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.12
    if isinstance(text_or_parts, str):
        add_formatted_runs(p, [(text_or_parts, False, False)], font_size=font_size)
    else:
        add_formatted_runs(p, text_or_parts, font_size=font_size)
    return p


def add_footnote(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(1.0)
    p.paragraph_format.space_after = Pt(3.6)
    if isinstance(text, str):
        add_formatted_runs(p, [(text, False, True)], font_size=7.8)
    else:
        add_formatted_runs(p, text, font_size=7.8)


def add_sec_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(7.5)
    p.paragraph_format.space_after = Pt(3.0)
    p.paragraph_format.keep_with_next = True
    add_formatted_runs(p, [(text, True, False)], font_size=10.5)


def add_sub_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(5.2)
    p.paragraph_format.space_after = Pt(2.2)
    p.paragraph_format.keep_with_next = True
    add_formatted_runs(p, [(text, True, True)], font_size=9.5)


def add_fig(doc, img_path, caption_text, width_in=3.40):
    if not os.path.exists(img_path):
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(3.0)
    p_img.paragraph_format.space_after = Pt(1.8)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(4.0)
    add_formatted_runs(p_cap, [(caption_text, False, False)], font_size=8.0)


def cell_runs(cell, val, bold=False, font_size=7.2, align=WD_ALIGN_PARAGRAPH.CENTER):
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(1.2)
    p.paragraph_format.space_after = Pt(1.2)
    if isinstance(val, list):
        add_formatted_runs(p, val, font_size=font_size)
    else:
        add_formatted_runs(p, [(str(val), bold, False)], font_size=font_size)


def add_ieee_table(doc, title, headers, rows, col_widths_in, footnote=None, bold_rows=None, tbl_font=7.1, bold_cols=(0, 2, 3)):
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(4.5)
    p_title.paragraph_format.space_after = Pt(1.8)
    p_title.paragraph_format.keep_with_next = True
    if isinstance(title, list):
        add_formatted_runs(p_title, title, font_size=8.2)
    else:
        add_formatted_runs(p_title, [(title, True, False)], font_size=8.2)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_fixed_table_xml(tbl, col_widths_in, borders=True)

    for j, hdr in enumerate(headers):
        cell = tbl.cell(0, j)
        set_cell_shading(cell, "F1F5F9")
        cell_runs(cell, hdr, bold=True, font_size=tbl_font, align=WD_ALIGN_PARAGRAPH.CENTER)

    bold_rows = bold_rows or ()
    for i, row in enumerate(rows):
        row_bold = i in bold_rows
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            align = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            cell_runs(cell, val, bold=(row_bold and j in bold_cols), font_size=tbl_font, align=align)

    if footnote:
        add_footnote(doc, footnote)
    else:
        p_sp = doc.add_paragraph()
        p_sp.paragraph_format.space_after = Pt(2.8)


def generate_paper_docx():
    out_doc = r"c:\Users\HP\Desktop\mypro\land verification\doc\RESEARCH_PAPER.docx"
    root_doc = r"c:\Users\HP\Desktop\mypro\land verification\RESEARCH_PAPER.docx"
    root_my = r"c:\Users\HP\Desktop\mypro\land verification\MY_PAPER.docx"
    doc_my = r"c:\Users\HP\Desktop\mypro\land verification\doc\MY_PAPER.docx"

    doc = Document()
    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.left_margin = Inches(0.625)
    sec0.right_margin = Inches(0.625)
    sec0.top_margin = Inches(0.625)
    sec0.bottom_margin = Inches(0.625)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(5)
    add_formatted_runs(p_title, [(
        "Spatial-Block and Cross-Regional Benchmarking of Peri-Urban Land-Use Models Across Andhra Pradesh",
        True, False,
    )], font_size=16.0)

    inst_fac = "Department of Computer Science and Engineering,\nDr. RVR NRI Institute of Technology, Deemed to be University,\nAgiripalli-521212, Vijayawada, Andhra Pradesh."
    inst_stu = "Department of Computer Science and Engineering,\nNRI Institute of Technology, Agiripalli-521212,\nVijayawada, Andhra Pradesh."
    # Row 1: 3 centered equal columns (total 7.20 in = 10368 twips <= 7.25 in printable width)
    auth_tbl1 = doc.add_table(rows=1, cols=3)
    auth_tbl1.alignment = WD_TABLE_ALIGNMENT.CENTER
    auth_tbl1.autofit = False
    set_fixed_table_xml(auth_tbl1, [2.40, 2.40, 2.40], borders=False, cell_pad_lr_dxa=20, cell_pad_tb_dxa=15)
    for col_i, nm, sup_t, det in [
        (0, "G. Shobana", "1,*", f"Professor, {inst_fac}\ndrgshobana@gmail.com"),
        (1, "Vipparla Aruna", "2,*", f"Professor, {inst_fac}\nArunavipparla5@gmail.com"),
        (2, "Chennuboina Mounika", "3", f"B.Tech Student, {inst_stu}\nchmounikaxyz@gmail.com"),
    ]:
        p = auth_tbl1.cell(0, col_i).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        add_formatted_runs(p, [(nm, True, False), (sup_t, True, False, False, True), ("\n" + det, False, True)], font_size=8.0)

    # Row 2: Separate centered 2-column table (4.80 in) so Authors 4 & 5 sit dead-center beneath Row 1
    auth_tbl2 = doc.add_table(rows=1, cols=2)
    auth_tbl2.alignment = WD_TABLE_ALIGNMENT.CENTER
    auth_tbl2.autofit = False
    set_fixed_table_xml(auth_tbl2, [2.40, 2.40], borders=False, cell_pad_lr_dxa=20, cell_pad_tb_dxa=15)
    for col_i, nm, sup_t, det in [
        (0, "Arepalli Kalpana", "4", f"B.Tech Student, {inst_stu}\nkalpanaarepalli295@gmail.com"),
        (1, "Achi Pavan Kumar", "5", f"B.Tech Student, {inst_stu}\npavankumarachioo7@gmail.com"),
    ]:
        p = auth_tbl2.cell(0, col_i).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        add_formatted_runs(p, [(nm, True, False), (sup_t, True, False, False, True), ("\n" + det, False, True)], font_size=8.2)

    p_corr = doc.add_paragraph()
    p_corr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_corr.paragraph_format.space_before = Pt(0)
    p_corr.paragraph_format.space_after = Pt(4)
    add_formatted_runs(p_corr, [("*Corresponding authors (equal senior supervision and corresponding contacts).", False, True)], font_size=7.8)

    # Two-column body (each column = 3.50 in = 5040 twips; gutter = 0.25 in = 18 pt)
    switch_section(doc, cols=2, space_pt=18)

    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.space_after = Pt(4.5)
    add_formatted_runs(p_abs, [
        ("Abstract— ", True, True),
        (
            "Peri-urban land transitions in South India—especially graded dirt-road plot subdivisions (plotted layouts) and seasonal village tanks—lack "
            "regionally validated aerial benchmarks. We introduce a dual-annotated morphology dataset of 1,132 Esri zoom-18 tiles across six targeted "
            "Andhra Pradesh corridors spanning five land-use classes, jointly adjudicated without model predictions into 1,128 Agreed labels (unweighted κ = "
            "0.6672; 91.61% Pass-2 match) and checked via a balanced 250-tile independent-rater audit (κ = 0.7950). This study evaluates morphological "
            "land-use classification rather than legal cadastral verification. Under historical unbuffered 5-fold spatial cross-validation—overoptimistic "
            "due to Fold 1–4 learning-rate tuning leakage and spatial proximity—fine-tuned networks and fusions reach 75.1%–82.0% macro-F1: Swin-Tiny (80.5%) "
            "leads 2021 ESA WorldCover probes (71.1%, with 51.1% of that gap arising from unrepresented plotted layouts), while modern backbones (79.0%–82.0%) "
            "are not statistically separated. Applying a 1.5 km spatial exclusion buffer cuts frozen probes to 71.2%–72.8% (within 2.6 percentage points of "
            "buffered WorldCover) and leaves WorldCover+CopDEM below WorldCover Linear. Under unseen-region transfer, plotted-layout F1 remains modest for "
            "learned models (40.1%–59.7%, vs. 4.7% zero-parameter rule), and EfficientNet-B0 executes in 71.4 ms on CPU inside an unvalidated screening prototype.",
            True, False,
        ),
    ], font_size=9.0)

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.space_after = Pt(4.5)
    add_formatted_runs(p_kw, [(
        "Keywords—Peri-Urban Land Use, Spatial-Block Cross-Validation, Inter-Annotator Agreement, Swin Transformer, ConvNeXt, ESA WorldCover, Andhra Pradesh.",
        True, True,
    )], font_size=9.0)

    add_sec_heading(doc, "I. INTRODUCTION")
    add_body(doc, "Rapid peri-urban growth across Andhra Pradesh (AP) converts paddy farmland into graded dirt-road subdivisions (PLOTTED_LAYOUT) and alters seasonal village tanks (cheruvus) and coastal wetlands (WATER_WETLAND). Global Sentinel-2 benchmarks [1], [2], 10 m land-cover products [3], and econometric land-registry studies [4] do not evaluate sub-hectare peri-urban plot subdivisions in South India, where binary roof-presence checks miss vacant plotted grids. Because single-timestamp aerial tiles cannot verify legal layout approval or cadastral tank encroachment, a strictly morphological land-use benchmark is needed alongside open terrain priors such as Copernicus GLO-30 Digital Elevation Model (DEM) [5].")
    add_body(doc, "We make three reproducible contributions (code, label manifests, and audit bundle at https://github.com/chmounikaxyz-ui/land-verification/tree/main/reviewer_audit_bundle): (1) a 5-class benchmark across six AP corridors dual-annotated independently by two authors (κ = 0.6672), jointly adjudicated without model predictions across all 295 contested/single-skip tiles into 1,128 Agreed valid tiles alongside Pass-1 (n = 1,126) and Pass-2 (n = 1,127), and checked by one non-author (n = 250 balanced tiles, κ = 0.7950); (2) a 120-block spatial cross-validation (CV) audit pairing a 1.5 km exclusion buffer and 5-seed size-matched random-drop control with 5.0 km blocks, ≥1.0 km interior/border splits, and 3-seed 6-region leave-one-region-out (LORO) transfer; and (3) a 3-way (Pass-1, Pass-2, Agreed) evaluation across handcrafted features, ESA WorldCover + DEM baselines, frozen ImageNet probes, five fine-tuned neural backbones plus YOLOv8n-cls, and multimodal meta-stackers, accompanied by an unvalidated engineering integration note.")

    add_sec_heading(doc, "II. RELATED WORK")
    add_body(doc, "High-resolution aerial scene benchmarks such as AID [6], NWPU-RESISC45 [7], and Functional Map of the World (fMoW) [8] cover coarse global categories, while dedicated UAV/aerial studies target visible cadastral boundary delineation [9]–[12] and building footprint extraction [13], [14] and Sentinel-2 benchmarks [1], [2] operate at 10–20 m scale. In India, national 1:50,000 NRSC/Bhuvan thematic maps [15] track decadal land cover yet merge emerging peri-urban layouts into agricultural fallow; global 10 m products such as 2021 ESA WorldCover [3] and near-real-time Dynamic World [16] (unbenchmarked here alongside Open Buildings [14]), paired with Copernicus DEM [5], are constrained by coarse 10 m pixels, historical 2021 baseline vintage relative to later Esri fetches, and no plotted-layout class. Because random splits leak spatially autocorrelated neighboring tiles across folds [17], spatially blocked CV and unseen-city LORO holdouts are essential.")
    add_body(doc, "While remote-sensing self-supervised transformers such as SatMAE [18] and Prithvi [19] pretrain on multispectral or global Earth observation archives (left for future work alongside native 640 px evaluation), we benchmark accessible handcrafted Excess Green color indices (ExG) [20] and ImageNet-pretrained backbones spanning ResNet-18 [21], DenseNet-121 [22], EfficientNet-B0 [23], YOLO/YOLOv8 [24], [25], Swin Transformer (Swin-Tiny) [26], and ConvNeXt-Tiny [27], trained with AdamW [28] and single-cycle PyTorch CosineAnnealingLR [29] following the cosine schedule in [30] without warm restarts. Agreement uses unweighted and weighted Cohen's κ [31], [32], multiclass imbalance evaluation uses Matthews correlation coefficient (MCC) [33], grouped CV and linear/histogram-gradient-boosting (HGBT) models use scikit-learn [34], calibration follows Guo et al. [35], multiplicity control follows Holm [36], secondary per-block rank tests use Wilcoxon [37], and block-clustered bootstrap intervals [38] replace independent-tile McNemar tests [39].")

    add_sec_heading(doc, "III. DATASET & ANNOTATION PROTOCOL")
    add_sub_heading(doc, "A. Six-Corridor Sampling, Class Precedence & Reconciliation")
    add_body(doc, "We gathered 1,132 Esri World Imagery zoom-18 tiles (640 × 640 px, ~364.8 m × 364.8 m or ~13.31 ha at 0.57 m/px, ~500 m grid spacing; fetch_date in manifest.csv recorded as 2026-12-16 for 764 tiles and blank for 368) across 17 author-chosen sub-grids in six corridors: Vja–Amaravati–Guntur (380), Visakhapatnam (243), Rajahmundry–Kakinada (164), Tirupati (136), Eluru–Kolleru (109), and Kurnool (100). Corridor proportions reflect targeted sampling rather than statewide prevalence, Esri capture dates vary per tile without cadastral ground truth, and dry seasonal tanks appear visually as OPEN_AGR.")
    add_body(doc, "Qualitative class definitions existed before annotation, whereas exact Table I numeric thresholds and top-down precedence rules were finalized during post-Pass-2 reconciliation—contributing to initial disagreement on borderline layouts. Independently and blind to each other's labels, Annotator 1 skipped 6 cloudy/artifact tiles (n = 1,126 valid; 308 PLOTTED_LAYOUT) while Annotator 2 skipped 5 (n = 1,127 valid; 200 PLOTTED_LAYOUT—a 108-tile gap). All 308 Pass-1 PLOTTED_LAYOUT tiles partition against Annotator 2 into 306 dual-valid outcomes (157 PLOTTED_LAYOUT, 77 OPEN_AGR, 64 SPARSE_BUILT, 5 DENSE_URBAN, 3 WATER_WETLAND) plus 2 tiles marked SKIPPED by Annotator 2 (306 + 2 = 308).")
    add_body(doc, [
        ("Across the 1,132 tiles, 837 reached unanimous consensus (834 dual-valid class matches plus 3 mutual SKIPPED tiles), and 295 required joint adjudication (1,132 − 837 = 295)—comprising 290 dual-valid disagreements (1,124 − 834) plus 5 single-annotator skips (3 Pass-1 and 2 Pass-2 skips). Both authoring annotators (senior faculty Annotator 2 and student Annotator 1) inspected each of the 295 contested tiles side-by-side in label_tool.py without model predictions and resolved labels by joint agreement after Pass-2 completion, adopting 81 Pass-1, 200 Pass-2, and 14 third-class labels (recovering 3 Pass-1 skips and moving 1 Pass-1 tile to SKIPPED) for n = 1,128 Agreed valid tiles (4 SKIPPED). On n = 1,124 dual-valid tiles, exact agreement is 834/1,124 = 74.20%, yielding our primary nominal statistic unweighted κ = 0.6672 [31] (expected agreement p", False, False),
        ("e", False, False, True),
        (" ≈ 0.2245); per-class one-vs-rest κ spans 0.8478 (DENSE_URBAN) and 0.8112 (WATER_WETLAND) down to 0.6370 (OPEN_AGR), 0.5505 (SPARSE_BUILT), and 0.5185 on focal PLOTTED_LAYOUT. Because the five morphological classes are non-ordinal, we report weighted κ", False, False),
        ("w", False, False, True),
        (" only as a secondary sensitivity check under an imposed approximate density order on n = 1,023 non-water tiles (quadratic 0.8888 [32], linear 0.7922, which flatters boundary drift relative to nominal κ = 0.6672). Final Agreed labels align closely with faculty Pass-2 (1,037/1,132 = 91.61% full-set match; 1,033/1,128 = 91.58% on valid Agreed tiles) versus Pass-1 (918/1,132 = 81.10%; 915/1,128 = 81.12%).", False, False),
    ])
    add_body(doc, [
        ("To assess rubric reproducibility outside the authoring team, one independent non-author blindly labeled n = 250 filename- and location-masked tiles sampled via balanced equal-allocation class stratification (50 tiles per Agreed class across all 6 corridors). Because this balanced sample does not reflect natural statewide prevalence or cadastral truth, it serves strictly as an independent-rater rubric agreement assessment: external-vs-Agreed agreement is 209/250 = 83.60% (κ = 0.7950, 95% CI [0.7344, 0.8497]; secondary non-water κ", False, False),
        ("w", False, False, True),
        (" = 0.9307)—higher than external-vs-Pass-1 (185/249 = 74.30%, κ = 0.6770, excluding 1 Pass-1 skip) or external-vs-Pass-2 (199/250 = 79.60%, κ = 0.7454)—with PLOTTED_LAYOUT κ = 0.6793. Because this single-rater audit samples Agreed strata equally using the finalized post-Pass-2 rubric, it checks rubric transfer rather than independent contested-tile arbitration.", False, False),
    ])

    add_ieee_table(
        doc,
        "TABLE I. Class Definitions, Top-Down Precedence & Tile Counts (N = 1,132)",
        ["Class (Abbrev., Priority)", "Morphological Rule (Top-Down Precedence)", "P1 / P2 / Agreed"],
        [
            ["WATER_WETLAND (WA, #1)", "Surface water ≥ 25% or dominant tank/pond/river", "80 / 93 / 98"],
            ["DENSE_URBAN (DE, #2)", "Contiguous blocks or industrial sheds (≥ 40% roofs)", "323 / 368 / 359"],
            ["SPARSE_BUILT (SP, #3)", "Scattered buildings/hamlets (~5%–40% roofs; overrides grid)", "201 / 210 / 216"],
            ["PLOTTED_LAYOUT (PL, #4)", "Graded dirt/tar street grids or pegs (< 5% roofs; visual only)", "308 / 200 / 205"],
            ["OPEN_AGR (OP, #5)", "Cropland/fallow/scrub (< 5%, typ. < 1% roofs; no grid)", "214 / 256 / 250"],
            ["SKIPPED (Excluded)", "Heavy cloud occlusion or tile artifact (of 1,132 total)", "6 / 5 / 4"],
        ],
        [0.98, 1.82, 0.70],
        footnote="Valid totals: Pass-1 = 1,126, Pass-2 = 1,127, Agreed = 1,128 (+ 6/5/4 skipped = 1,132). 295 adjudicated = 290 dual-valid conflicts + 5 single-author skips; 308 Pass-1 PL = 306 dual-valid + 2 Pass-2 skips.",
        tbl_font=6.8,
        bold_cols=(0,),
    )
    add_fig(doc, r"c:\Users\HP\Desktop\mypro\land verification\doc\images\fig_v2_sample_tiles.png", "Fig. 1. Representative Esri zoom-18 AP tiles across all five morphological classes (Agreed n = 1,128).", width_in=3.40)

    add_sec_heading(doc, "IV. METHODOLOGY & EXPERIMENTAL SETUP")
    add_sub_heading(doc, "A. Spatial-Block CV, 1.5 km Buffer Audit & LORO Protocol")
    add_body(doc, "Tiles are partitioned into 120 spatial blocks of 0.018° × 0.018° (approximately 2.0 km north–south × 1.9 km east–west at ~16.5° N) using StratifiedGroupKFold(5) [34] (fold sizes 224–226 Pass-1; 222–229 Agreed). For fine-tuned neural backbones (Table II), each outer test fold k ∈ {0..4} (~226 tiles) pairs with inner validation fold (k + 1) mod 5 (~226 tiles) for early stopping and three remaining training folds (~677 tiles). For linear, frozen-probe, and HGBT models evaluated via nested or fixed-C 5-fold CV and 1.5 km buffering, the inner validation fold merges into the candidate training set of 4 non-test folds (~902 tiles). Because minimum cross-fold centroid spacing is 476.3 m (476.3 − 364.8 = 111.5 m ≈ 112 m edge-to-edge along aligned centroids), the deterministic 1.5 km exclusion-buffer CV removes every training tile within < 1.5 km (Haversine distance) of any test tile in fold k (~394.2 / 902 dropped per fold), paired with 5-seed (seeds 42–46) size-matched random-drop controls, a 5.0 km (0.045°, 44-block) CV, and fine-tuned (FT) interior (≥ 1.0 km from fold boundary) vs. border (< 1.0 km) out-of-fold (OOF) splits.")
    add_body(doc, "Unseen-city transfer is evaluated via 6-region LORO CV (3 seeds 42–44 for top fine-tuned architectures, holding out 15% of training blocks for validation per held-out corridor). Because corridors differ sharply in class presence (Tirupati contains 0 WATER_WETLAND tiles and Eluru_Kolleru contains only 2 PLOTTED_LAYOUT tiles), per-region LORO Macro-F1 computes scikit-learn f1_score(..., average='macro', zero_division=0) over classes present in y_true ∪ y_pred for that corridor (so Tirupati averages 4 classes when zero water false positives occur, or 5 with a water false positive, while missed rare corridor classes contribute 0.0).")

    add_sub_heading(doc, "B. Baselines, Feature Sets & Neural Training")
    add_body(doc, [
        ("Handcrafted ExG+Grad (6 features) computes Excess Green ExG = 2G − R − B [20] (mean, SD, fraction > 0.05), 3 × 3 Sobel gradient magnitude |grad| (mean, fraction > 0.15), and gray SD. Spectral+Edge (18) appends RGB means, HSV hue mean, saturation mean/SD, (G − R)/(G + R + 10", False, False),
        ("-4", False, False, False, True),
        (") mean/SD, 3 × 3 Laplacian mean(|L|)/SD(L), 90th-percentile |grad|, and horizontal/vertical edge anisotropy. Because ESA WorldCover 10 m 2021 v200 [3] has 11 global classes of which Snow/Ice (class 70) and Moss/Lichen (class 100) are identically zero across AP, we extract the 9 tropical AP class fractions (trees, shrub, grass, crop, built, bare, water, wetland, mangrove). WorldCover Zero-Param applies [water+wetland+mangrove ≥ 0.25 → WA; built ≥ 0.40 → DE; built ≥ 0.05 → SP; bare ≥ 0.05 & veg > 0.20 → PL; else OP]; WorldCover Linear fits L2-regularized LogisticRegression on those 9 fractions; WorldCover+CopDEM adds 3 Copernicus GLO-30 DEM [5] statistics (elev_m, relief_m, elev_sd_m) inside a balanced HGBT classifier (max_depth ∈ {2,3,4,6}, max_iter = 120, lr = 0.06, seed 42). All linear and frozen ImageNet probes standardize features (StandardScaler; L2-normalized embeddings) with balanced LogisticRegression (max_iter = 1500) and nested inner-fold C ∈ {0.01,0.05,0.2,1,5,25}.", False, False),
    ])
    add_body(doc, [
        ("Five ImageNet backbones (ResNet-18, DenseNet-121, EfficientNet-B0, ConvNeXt-Tiny, Swin-Tiny) downsample 640 px tiles to 224 × 224 px (no remote-sensing self-supervised models such as SatMAE [18] or Prithvi [19] are evaluated) and train 15 epochs (batch 32) using AdamW (weight decay 10", False, False),
        ("-2", False, False, False, True),
        (") [28], single-cycle PyTorch CosineAnnealingLR (T", False, False),
        ("max", False, False, True),
        (" = 15, η", False, False),
        ("min", False, False, True),
        (" = 10", False, False),
        ("-6", False, False, False, True),
        (", no warm restarts) [29], [30], inverse-frequency class weights N/(5 n", False, False),
        ("c", False, False, True),
        ("), label smoothing 0.05, horizontal/vertical flips, 90° rotations, brightness (±0.08)/contrast (0.88–1.12) jitter, and seed 42 + fold. YOLOv8n-cls [25] uses Ultralytics defaults (25 epochs, lr", False, False),
        ("0", False, False, True),
        (" = 10", False, False),
        ("-3", False, False, False, True),
        (", unweighted cross-entropy), confounding architecture with training recipe. Late-fusion meta-stackers fit LogisticRegression (C ∈ {0.05,0.2,0.5,1,3,10}) on clipped log-probabilities (10", False, False),
        ("-4", False, False, False, True),
        (") plus WorldCover+CopDEM.", False, False),
    ])
    add_body(doc, [
        ("Hyperparameter Leakage Audit & Statistical Testing: Inspecting train_v2_spatial_cv.py confirms that legacy fine-tuned LR selection (lr ∈ {10", False, False),
        ("-4", False, False, False, True),
        (", 3 × 10", False, False),
        ("-4", False, False, False, True),
        ("}) trained on Folds {2, 3, 4} and validated on Fold 1; thus outer Fold 0 (the deployed EfficientNet-B0 checkpoint) was never used during LR tuning, whereas Fold 1 subsequently served as an outer test fold (peaking at 81.37%–87.35% MF1 across all five models) and training fold for Folds 2–4. We updated train_v2_spatial_cv.py to default to nested inner-fold LR tuning for future GPU re-runs, while reporting the historical T4 GPU spatial-CV runs transparently alongside leak-free nested linear/frozen probes. All pairwise ΔMF1 tests run 10,000 block-cluster resamples (120 blocks [38], two-sided floor p", False, False),
        ("boot", False, False, True),
        (" < 0.0002) with step-down Holm adjustment (p", False, False),
        ("holm", False, False, True),
        (") [36]. Every MF1 value is computed from exact unrounded per-class F1 scores before table rounding.", False, False),
    ])

    add_sec_heading(doc, "V. RESULTS")
    add_sub_heading(doc, "A. Five-Fold Spatial-Block CV & Calibration")
    add_body(doc, "Table II (spanning both columns) and Fig. 2 summarize unbuffered spatial-CV OOF performance on Pass-1 (n = 1,126) and Agreed (n = 1,128). ExG+Grad reaches 68.66% Agreed MF1 and 2021 WorldCover Linear reaches 71.12%. Across all neural and fusion models, Agreed MF1 spans 75.1%–82.0%, with Swin-Tiny + WorldCover + CopDEM reaching 82.71% Acc / 81.99% MF1 and Dual (Swin+ConvNeXt) leading Pass-1 at 82.77% / 82.31%. On calibration, fine-tuned Swin-Tiny (ECE = 0.048, Brier = 0.265) closely matches Frozen Swin-Tiny (ECE = 0.051, Brier = 0.287), whereas ConvNeXt-Tiny (ECE = 0.030, Brier = 0.268), ResNet-18 (0.032, 0.314), and logistic late-fusion models across all four combinations (EffNet/ConvNeXt/Swin+WC+DEM and Dual Swin+ConvNeXt) yield lower ECEs of 0.017–0.028 and Brier scores of 0.245–0.266, with Dual achieving the lowest overall Brier (0.2454) and Swin-Tiny+WC+DEM the lowest ECE (0.0168).")

    # Full-width section ONLY for wide TABLE II (12 columns)
    switch_section(doc, cols=1)
    add_ieee_table(
        doc,
        "TABLE II. 5-Fold Unbuffered Spatial-Block CV (Optimistic): Pass-1 (n = 1,126) vs. Agreed (n = 1,128)",
        ["Model / Paradigm (Full Name)", "P1 Ac/F1", "Ag Ac", "Ag MF1", "MCC", "ECE", "Brier", "OP", "PL", "SP", "DE", "WA"],
        [
            ["ExG+Grad (6 handcrafted RGB/edge feats)", "72.1 / 70.5", "71.0", "68.7", ".629", ".021", ".394", "65", "58", "64", "88", "68"],
            ["Spectral+Edge (18 handcrafted feats)", "76.6 / 76.2", "75.8", "73.9", ".688", ".028", ".336", "72", "61", "70", "91", "75"],
            ["ESA WorldCover 10m (9-feat Linear)", "72.6 / 72.7", "72.3", "71.1", ".642", ".044", ".377", "70", "45", "61", "90", "89"],
            ["WorldCover + CopDEM (12-feat HGBT)", "76.5 / 77.8", "75.7", "75.3", ".686", ".105", ".358", "76", "58", "65", "88", "89"],
            ["Frozen EfficientNet-B0 Linear Probe", "77.0 / 77.2", "79.2", "78.3", ".730", ".062", ".305", "81", "66", "69", "90", "86"],
            ["Frozen Swin-Tiny Linear Probe", "80.2 / 80.4", "80.0", "79.0", ".741", ".051", ".287", "83", "63", "70", "92", "87"],
            ["YOLOv8n-cls (FT, 25 epochs default)", "77.2 / 76.5", "77.8", "76.2", ".712", ".088", ".332", "78", "64", "66", "90", "83"],
            ["ResNet-18 (FT, 15 epochs AdamW)", "78.9 / 78.5", "76.6", "75.1", ".697", ".032", ".314", "75", "60", "67", "91", "83"],
            ["DenseNet-121 (FT, 15 epochs AdamW)", "79.0 / 78.9", "79.6", "79.1", ".737", ".038", ".285", "80", "65", "70", "91", "90"],
            ["ConvNeXt-Tiny (FT, 15 epochs AdamW)", "80.5 / 80.3", "80.9", "80.3", ".753", ".030", ".268", "83", "68", "72", "91", "88"],
            ["Swin-Tiny (FT, 15 epochs AdamW)", "81.6 / 81.1", "81.5", "80.5", ".760", ".048", ".265", "83", "69", "73", "92", "86"],
            ["EfficientNet-B0 (FT, 15 epochs AdamW)", "80.0 / 79.5", "81.7", "80.5", ".763", ".041", ".275", "81", "70", "73", "92", "87"],
            ["EfficientNet-B0 (FT) + WC + CopDEM", "81.5 / 80.9", "82.1", "81.4", ".768", ".026", ".266", "81", "68", "75", "93", "90"],
            ["ConvNeXt-Tiny (FT) + WC + CopDEM", "81.2 / 80.6", "82.2", "81.7", ".769", ".025", ".250", "84", "68", "74", "92", "92"],
            ["Dual-Backbone (Swin-Tiny + ConvNeXt-Tiny)", "82.8 / 82.3", "82.3", "81.6", ".771", ".028", ".245", "84", "71", "74", "91", "87"],
            ["Swin-Tiny (FT) + WC + CopDEM", "80.5 / 79.8", "82.7", "82.0", ".776", ".017", ".255", "83", "69", "76", "92", "90"],
        ],
        [2.05, 0.72, 0.44, 0.48, 0.44, 0.44, 0.44, 0.42, 0.42, 0.42, 0.42, 0.42],
        footnote="Bold row marks overall Agreed peak only; all neural/fusion entries span 75.1%–82.0% Agreed MF1 (covering all Table III contrasts). Probes use nested inner-fold C; ExG+Grad ECE (0.021) reflects prior confidence despite 68.7% MF1. OP..WA are Agreed per-class F1 (%) rounded after computing exact unrounded MF1.",
        bold_rows=(15,),
        tbl_font=7.4,
    )

    switch_section(doc, cols=2, space_pt=18)
    add_fig(doc, r"c:\Users\HP\Desktop\mypro\land verification\doc\images\fig_v2_benchmark_bars.png", "Fig. 2. (a) 5-Fold Spatial-CV Macro-F1 (±95% CI) on Agreed vs. Pass-1 and (b) Per-class F1 complementarity.", width_in=3.40)

    add_sub_heading(doc, "B. Block-Clustered Hypothesis Tests & Significance vs. Practical Gain")
    add_body(doc, [
        ("Table III reports 10,000-resample 120-block bootstrap ΔMF1 CIs [38] across k = 9 family contrasts (seven pre-specified contrasts anchored on Swin-Tiny FT plus two post-review contrasts against WC+CopDEM) using step-down Holm adjustment [36]. Significant unbuffered gains appear over ExG+Grad (+11.85, p", False, False),
        ("holm", False, False, True),
        (" < 0.0018), WorldCover Linear (+9.38, p", False, False),
        ("holm", False, False, True),
        (" < 0.0018), WC+CopDEM (+5.21, p", False, False),
        ("holm", False, False, True),
        (" = 0.0360), and default YOLOv8n-cls (+4.26, p", False, False),
        ("holm", False, False, True),
        (" = 0.0056; Wilcoxon per-block accuracy gives p", False, False),
        ("holm", False, False, True),
        (" = 0.1035 [37]). Practically, however, PLOTTED_LAYOUT (68.64% vs. 44.68%, Δ = +23.96) contributes +4.79 percentage points (51.1%) of the overall +9.38-point 5-class Macro-F1 gain over WorldCover; recomputing Macro-F1 across the four static classes alone shows a separate +5.74 percentage-point difference (83.47% vs. 77.73%, CI [+2.16, +8.90], p", False, False),
        ("boot", False, False, True),
        (" = 0.0027, subject to post-2021 land-cover change between the 2021 baseline and later Esri imagery fetches). Meanwhile, modern fine-tuned backbones, frozen Swin-Tiny, and fusions (79.0%–82.0%) are not statistically separated (p", False, False),
        ("holm", False, False, True),
        (" ≥ 0.5699)—note that with ±3-pt CIs, single-seed CV, and no training-seed variance in block resampling, non-significance does not establish equivalence—and ResNet-18 (75.1%) trails WC+CopDEM (−0.20, p", False, False),
        ("holm", False, False, True),
        (" = 1.0000).", False, False),
    ])

    add_ieee_table(
        doc,
        "TABLE III. 120-Block Same-Metric ΔMF1 Bootstrap Family (k = 9 Contrasts, 10,000 Resamples)",
        ["Comparison (Model A vs. Model B)", "Pt ΔMF1 [95% Block CI]", "p_boot", "p_holm"],
        [
            ["Swin-Tiny (FT) vs. ExG+Grad (6-feat)", "+11.85 [+8.31, +15.98]", "<0.0002", "<0.0018"],
            ["Swin-Tiny (FT) vs. WorldCover (Linear)", "+9.38 [+5.83, +12.58]", "<0.0002", "<0.0018"],
            ["Swin-Tiny (FT) vs. WC+CopDEM (HGBT)", "+5.21 [+1.72, +8.47]", "0.0060", "0.0360"],
            ["Swin-Tiny (FT) vs. YOLOv8n-cls (FT, 25ep)", "+4.26 [+1.79, +6.83]", "0.0008", "0.0056"],
            ["Swin-Tiny (FT) vs. Frozen Swin-Tiny Probe", "+1.54 [−1.08, +4.06]", "0.2536", "0.7607"],
            ["EfficientNet-B0 (FT) vs. Swin-Tiny (FT)", "+0.01 [−3.05, +3.07]", "0.9945", "1.0000"],
            ["Dual (Swin+ConvNeXt) vs. Swin-Tiny (FT)", "+1.06 [−0.31, +2.38]", "0.1246", "0.5699"],
            ["Swin-Tiny (FT)+WC+DEM vs. Swin-Tiny (FT)", "+1.49 [−0.34, +3.57]", "0.1140", "0.5699"],
            ["ResNet-18 (FT) vs. WC+CopDEM (HGBT)", "−0.20 [−4.09, +3.19]", "0.8905", "1.0000"],
        ],
        [1.42, 1.18, 0.44, 0.46],
        footnote="In each of 10,000 resamples, 120 spatial blocks are sampled with replacement and paired ΔMF1 = MF1(A) − MF1(B) is computed on concatenated resampled tiles. Step-down Holm monotonicity assigns 1.0000 to rank-9 EffNet vs. Swin because rank-8 ResNet-18 vs. WC+DEM caps at 1.0000.",
        tbl_font=6.8,
        bold_cols=(0, 3),
    )

    add_sub_heading(doc, "C. 2×2 / 3-Way Label Isolation, Spatial Buffer & Interior Audits")
    add_body(doc, [
        ("Tables IV and V separate the 2 × 2 Pass-1/Agreed cross-label evaluation on shared valid tiles (n = 1,125) from the 3-way Pass-1/Pass-2/Agreed matrix on dual-valid tiles (n = 1,124, excluding 1 Pass-2 skip). Unlike Table II's nested inner-fold C on full valid splits (where Frozen Swin-Tiny Pass-1 reaches 80.4% MF1 on n = 1,126), Tables IV and V fix C = 1.0 across linear and frozen models to hold regularization constant across label sets (giving 76.97% Pass-1 Spatial-CV on n = 1,124). Similarly, exact Frozen Swin-Tiny LORO yields 71.63% Agreed MF1 (matching Table X fixed-C per-class F1 mean) and ΔTrain = +13.06 on n = 1,125 (Table IV), versus 71.45% and ΔTrain = +13.13 when omitting the Pass-2 skip on n = 1,124 (Table V). In Table IV, matching protocols (Ag→Ag − P1→P1) show no significant gap (p", False, False),
        ("holm", False, False, True),
        (" ≥ 0.7295), though wide CIs (±3.7 to ±4.5 pts) preclude equivalence, whereas training alignment on Agreed targets (ΔTrain = Ag→Ag − P1→Ag) adds +4.49 to +5.43 MF1 points (p", False, False),
        ("holm", False, False, True),
        (" = 0.0012 in EfficientNet-B0, 0.0490 in DenseNet-121). In Table V, Agreed-trained models also outperform raw Pass-2 evaluation (Ag→Ag > Ag→P2) and Pass-2-trained models evaluated on Agreed (+3.64 Spatial-CV and +5.10 LORO cleaning gains), supporting joint adjudication cleaning over copying raw Pass-2 labels; across the three individual fine-tuned backbones on n = 1,124, P1→Ag = 75.00–75.87, Ag→P2 = 77.02–77.58, and Ag→Ag = 80.29–80.52 (+2.94 to +3.39 over Ag→P2).", False, False),
    ])

    # Span clean Table IV and Table V across 2 columns so NO column header is ever overloaded
    switch_section(doc, cols=1)
    add_ieee_table(
        doc,
        "TABLE IV. 2 × 2 Cross-Label Isolation Matrix on Shared Pass-1 ∩ Agreed Tiles (Train → Test MF1 %, n = 1,125)",
        ["Model / Regime (Fixed C = 1.0 Probes)", "P1→P1", "P1→Ag", "Ag→Ag", "Ag→Ag − P1→P1 [CI, p_holm]", "ΔTrain (Ag→Ag − P1→Ag) [CI, p_holm]"],
        [
            ["EfficientNet-B0 (FT, Spatial-CV)", "79.46", "75.03", "80.46", "+1.00 [−2.74, +5.03], 1.000", "+5.43 [+2.45, +8.48], 0.0012"],
            ["ConvNeXt-Tiny (FT, Spatial-CV)", "80.25", "75.59", "80.22", "−0.03 [−3.69, +4.02], 1.000", "+4.63 [+0.88, +8.41], 0.0568"],
            ["Swin-Tiny (FT, Spatial-CV)", "81.12", "75.90", "80.44", "−0.68 [−4.35, +3.31], 1.000", "+4.54 [+0.85, +8.44], 0.0568"],
            ["DenseNet-121 (FT, Spatial-CV)", "78.90", "74.51", "79.00", "+0.10 [−3.75, +4.39], 1.000", "+4.49 [+1.07, +8.06], 0.0490"],
            ["YOLOv8n-cls (FT, Spatial-CV)", "76.50", "71.09", "76.17", "−0.33 [−4.58, +4.00], 1.000", "+5.08 [+0.76, +9.45], 0.0568"],
            ["ResNet-18 (FT, Spatial-CV)", "78.51", "73.38", "75.02", "−3.49 [−7.69, +0.97], 0.730", "+1.64 [−2.34, +5.48], 0.4116"],
            ["LORO: WorldCover Linear (C = 1.0)", "64.11", "63.63", "69.34", "+5.23", "+5.71"],
            ["LORO: ExG+Grad Linear (C = 1.0)", "56.76", "56.73", "59.67", "+2.91", "+2.94"],
            ["LORO: Frozen Swin-Tiny (C = 1.0)", "56.41", "58.57", "71.63", "+15.22", "+13.06"],
        ],
        [1.92, 0.58, 0.58, 0.58, 1.72, 1.73],
        footnote="Differences in sample size across tables arise from excluding skipped tiles and requiring valid labels across compared sets; Tables IV–V fix C = 1.0 (unlike Table II's nested C). All columns strictly match headers (P1 = Pass-1, Ag = Agreed; n = 1,125). Zero-Param WorldCover on n = 1,125: TeP1 = 54.38 vs. TeAg = 61.68 (+7.30; evaluates 61.63 on all n = 1,128 in Table VIII). CIs: 10,000 block resamples (k = 6 Holm).",
        tbl_font=7.2,
        bold_cols=(0, 5),
    )

    add_ieee_table(
        doc,
        "TABLE V. 3-Way Pass-1 / Pass-2 / Agreed Adjudication-Cleaning Check on Dual-Valid Tiles (n = 1,124; MF1 %)",
        ["Model / Regime (Fixed C = 1.0 Probes)", "P1→Ag", "P2→P2", "P2→Ag", "Ag→P2", "Ag→Ag", "Cleaning Gain (Ag→Ag − P2→Ag)"],
        [
            ["EfficientNet-B0 (FT, Spatial-CV)", "75.00", "—", "—", "77.58", "80.52", "— (+2.94 vs. Ag→P2)"],
            ["ConvNeXt-Tiny (FT, Spatial-CV)", "75.56", "—", "—", "77.35", "80.29", "— (+2.94 vs. Ag→P2)"],
            ["Swin-Tiny (FT, Spatial-CV)", "75.87", "—", "—", "77.02", "80.41", "— (+3.39 vs. Ag→P2)"],
            ["Frozen Swin-Tiny Probe (Spatial-CV, C = 1.0)", "72.22", "71.77", "74.46", "75.53", "78.10", "+3.64 (P1→P1 = 76.97)"],
            ["Frozen Swin-Tiny Probe (LORO, C = 1.0)", "58.32", "62.28", "66.35", "—", "71.45", "+5.10 (ΔTrain vs. P1→Ag = +13.13)"],
            ["ESA WorldCover 10m Linear (LORO, C = 1.0)", "63.97", "63.46", "65.06", "—", "69.30", "+4.24 (ΔTrain vs. P1→Ag = +5.33)"],
        ],
        [2.16, 0.56, 0.56, 0.56, 0.56, 0.56, 2.15],
        footnote="Differences in sample size arise from excluding 1 Pass-2-skipped tile in dual-valid n = 1,124 (shifting Frozen Swin-T LORO Ag→Ag from 71.63% in Table IV to 71.45% here, and SCV Ag→Ag to 78.10% vs. 78.3% on n = 1,128 in Table VI). Table II Frozen Swin-T P1 (80.4%) uses n = 1,126 with nested C.",
        tbl_font=7.1,
        bold_cols=(0, 5, 6),
    )

    switch_section(doc, cols=2, space_pt=18)
    add_body(doc, "Tables VI and VII audit spatial proximity leakage on Agreed (n = 1,128). Under a 1.5 km exclusion buffer (Table VI) at matching fixed settings (C = 1.0; HGBT max_depth = 3), frozen probes and WC+CopDEM drop 4.4–6.8 MF1 points relative to unbuffered 2 km CV (78.30 → 72.81, i.e., −5.5 pts for Frozen Swin-Tiny; 76.04 → 69.27, i.e., −6.8 pts unrounded for WC+CopDEM; and 6.0–7.2 pts relative to Table II's nested-C 2 km CV), corresponding to 3.6–5.5 points beyond 5-seed size-matched random-drop controls, whereas WorldCover Linear drops only −1.3 points (−0.8 beyond random-drop). Crucially, under buffering WC+CopDEM (69.3%) falls below WorldCover Linear (70.2%), and Frozen Swin-Tiny (72.8%) leads WorldCover Linear by only +2.6 points. Because fine-tuned backbones were not retrained buffered on CPU, their +9.38 unbuffered lead carries proximity optimism; in Table VII, Interior OOF tiles score 3.0–5.6 points lower than Border tiles (confounded by 12.5% vs. 7.5% wetland share).")

    add_ieee_table(
        doc,
        "TABLE VI. Spatial-CV 1.5 km Buffer & 5.0 km Block Sensitivity (Agreed n = 1,128; MF1 %)",
        ["Model (C = 1.0 / HGBT d=3)", "2km CV", "5-Seed Drop", "1.5km Buf", "5.0km Blk"],
        [
            ["ExG+Grad (6-feat Linear)", "66.9", "66.4 ± 0.8", "62.2", "64.9"],
            ["ESA WorldCover 10m (Linear)", "71.5", "71.0 ± 0.5", "70.2", "71.8"],
            ["WorldCover + CopDEM (HGBT)", "76.0", "74.7 ± 1.1", "69.3", "73.0"],
            ["Frozen EfficientNet-B0 Probe", "76.8", "75.9 ± 1.1", "71.2", "75.2"],
            ["Frozen ConvNeXt-Tiny Probe", "76.0", "75.3 ± 1.2", "71.6", "73.9"],
            ["Frozen Swin-Tiny Probe", "78.3", "76.7 ± 1.1", "72.8", "75.0"],
        ],
        [1.34, 0.44, 0.68, 0.52, 0.52],
        footnote="All columns use fixed settings (C = 1.0; HGBT max_depth = 3) on Agreed n = 1,128 (so 2km CV differs from Table II nested scores and n = 1,124 Frozen Swin-T 78.1% in Table V). 5-Seed Drop removes ~394.2 / 902 candidate training tiles randomly per fold. Drop vs. fixed 2 km CV is 4.4–6.8 pts (3.6–5.5 pts beyond random-drop; 6.0–7.2 pts vs. Table II nested 2 km CV) for frozen/WC+DEM models.",
        tbl_font=6.8,
        bold_cols=(0,),
    )
    add_ieee_table(
        doc,
        "TABLE VII. Fine-Tuned OOF Proximity Splits (Agreed MF1 % [95% CI])",
        ["Fine-Tuned Model", "Interior (≥ 1.0 km, n = 271)", "Border (< 1.0 km, n = 857)"],
        [
            ["EfficientNet-B0 (FT)", "76.17% [70.75, 81.30]", "81.80% [78.85, 84.39]"],
            ["Swin-Tiny (FT)", "76.80% [70.99, 81.30]", "81.49% [78.66, 84.06]"],
            ["Swin-Tiny (FT) + WC + DEM", "79.60% [74.82, 84.05]", "82.59% [79.85, 85.20]"],
        ],
        [1.14, 1.18, 1.18],
        footnote="Interior (WA = 12.5%, OP = 19.2%) and Border (WA = 7.5%, OP = 23.1%) subsets differ in class mix; therefore, this comparison is descriptive and potentially confounded.",
        tbl_font=6.8,
        bold_cols=(0,),
    )

    add_sub_heading(doc, "D. Unseen-City LORO Transfer, Water-Region Confusion & External Audit")
    add_body(doc, "Tables VIII–X and Fig. 3 report unseen-city LORO transfer across our six targeted corridors (not a statewide prevalence sample). In Table VIII, Ag MF1 is pooled across all 1,128 concatenated held-out predictions, whereas Reg Mean±SD averages the six regional Macro-F1 scores equally (using classes present in y_true ∪ y_pred per region). To equalize denominators where Tirupati contains 0 true water tiles, Table VIII also reports Fix5 Mean (fixed 5-class Macro-F1 with zero_division = 0): Swin-T Frz + WC + DEM drops from 66.40% (union) to 63.84% (Tirupati 76.7 → 61.3) and WorldCover Linear drops from 64.30% to 62.48% (54.8 → 43.8), while ConvNeXt-T Frz + WC + DEM (65.83%), Frozen ConvNeXt-T (65.15%), and Frozen Swin-T (64.47%) remain unchanged. ConvNeXt-Tiny (3-seed FT) obtains 77.25% pooled MF1 (69.59 ± 7.33% union mean), though wide cross-region SDs across only 6 regions preclude claiming superiority; unlike Table II's single-seed spatial CV, Table VIII pairs 3-seed FT LORO runs with deterministic/single-run linear and frozen LORO probes. Across learned CV-tuned Agreed LORO models with archived predictions, PLOTTED_LAYOUT remains modest (40.1%–59.7% F1, while the zero-parameter WorldCover rule achieves 4.7% and fixed C = 1.0 Frozen Swin-Tiny scores 48.6% in Table X). Table IX gives both regional class counts and per-region Frozen Swin-Tiny water confusion (n = 1,125): under Pass-1, holding out Eluru_Kolleru (46/80 Pass-1 water tiles) collapses coastal recall everywhere (Eluru TP = 3/46, Rajahmundry 3/23, Visakhapatnam 3/10, where Pass-1 also under-labeled 10 vs. 20 Agreed coastal water tiles) while raising inland false positives (Vja FP = 9), yielding 16.5% water F1 vs. 75.7% on Agreed. Table XI summarizes unanimous consensus (n = 834), Pass-2 match (n = 1,124), balanced independent-rater audit (n = 250; Dual = 0.50/0.50 probability average of Swin-Tiny + ConvNeXt-Tiny; Agreed labels match the external rater 209/250 = 83.60% vs. Dual model predictions 212/250 = 84.80%, without establishing a human-performance ceiling), and CPU latency.")

    add_ieee_table(
        doc,
        "TABLE VIII. 6-Region Unseen-City LORO CV: All Restored Models (Agreed n = 1,128, %)",
        ["Model (CV-tuned LORO)", "P1 MF1", "Ag MF1", "Ag Acc", "Reg Mean±SD", "Fix5 Mean", "Ag PL"],
        [
            ["ConvNeXt-Tiny (3s FT)", "65.7 ± 1.3", "77.25 ± .53", "78.2 ± .9", "69.59 ± 7.33", "—", "—"],
            ["EfficientNet-B0 (3s FT)", "67.6 ± 3.7", "74.12 ± 1.6", "75.7 ± 1.3", "68.17 ± 5.32", "—", "—"],
            ["Swin-Tiny (3s FT)", "64.0 ± 1.4", "73.70 ± 2.9", "77.4 ± 1.8", "69.20 ± 7.31", "—", "—"],
            ["ConvNeXt-T Frz + WC + DEM*", "—", "73.64", "76.33", "65.83 ± 9.09", "65.83", "57.5"],
            ["Frozen ConvNeXt-Tiny Probe*", "58.49", "72.51", "75.53", "65.15 ± 8.16", "65.15", "55.6"],
            ["Frozen Swin-Tiny Probe*", "59.60", "72.19", "74.82", "64.47 ± 10.35", "64.47", "52.2"],
            ["Swin-T Frz + WC + DEM*", "—", "70.54", "73.94", "66.40 ± 12.53", "63.84", "50.9"],
            ["ESA WorldCover 10m (Lin.)*", "63.18", "69.80", "71.72", "64.30 ± 8.18", "62.48", "40.1"],
            ["Frozen EffNet-B0 Probe*", "—", "68.11", "71.81", "60.58 ± 11.83", "60.58", "59.7"],
            ["Frozen ResNet-18 Probe*", "—", "64.77", "68.71", "57.83 ± 5.38", "57.83", "51.7"],
            ["Zero-Param WorldCover Rule*", "54.38", "61.63", "69.59†", "58.54 ± 4.17", "56.61", "4.7"],
            ["ExG+Grad (Linear)*", "55.42", "58.39", "61.35", "49.46 ± 16.70", "47.25", "53.4"],
            ["Spectral+Edge (Linear)*", "61.24", "57.04", "66.05", "48.44 ± 10.34", "48.44", "53.0"],
        ],
        [0.98, 0.37, 0.40, 0.37, 0.65, 0.38, 0.35],
        footnote="Ag MF1 pools all 1,128 OOF tiles; Reg Mean±SD averages 6 regions over y_true ∪ y_pred; Fix5 Mean averages 6 regions over fixed 5 classes (zero_division=0). Zero-Param WC scores 61.63% on n = 1,128 (vs. 61.68% on n = 1,125 in Table IV). Dashed (—): 3s FT per-class/per-tile LORO unarchived; P1 FT ran for top 3 models without WC+DEM. †785/1,128 = 69.59% Acc (distinct from ConvNeXt mean 69.588%).",
        bold_rows=(0,),
        tbl_font=6.1,
        bold_cols=(0, 2, 4, 5),
    )
    add_ieee_table(
        doc,
        "TABLE IX. Regional Counts & Frozen Swin-T (C = 1.0) LORO Water Confusion (n = 1,125)",
        ["Corridor (Total)", "WATER (P1/P2/Ag)", "PLOT (P1/P2/Ag)", "P1 WA TP/FN/FP", "Ag WA TP/FN/FP"],
        [
            ["Eluru_Kolleru (109)", "46 / 41 / 46", "2 / 2 / 2", "3 / 43 / 1", "35 / 11 / 3"],
            ["Visakhapatnam (243)", "10 / 21 / 20", "48 / 42 / 39", "3 / 7 / 6", "11 / 9 / 1"],
            ["Rajahmundry_Kak. (164)", "23 / 27 / 26", "20 / 8 / 13", "3 / 20 / 0", "18 / 7 / 1"],
            ["Vja_Amaravati_Gnt (380)", "0 / 2 / 2", "166 / 120 / 121", "0 / 0 / 9", "0 / 2 / 7"],
            ["Kurnool (100)", "1 / 2 / 4", "16 / 11 / 9", "0 / 1 / 4", "3 / 1 / 0"],
            ["Tirupati (136)", "0 / 0 / 0", "56 / 17 / 21", "0 / 0 / 0", "0 / 0 / 1"],
        ],
        [1.06, 0.63, 0.65, 0.58, 0.58],
        footnote="Water TP/FN/FP evaluated on n = 1,125 shared tiles matching Table IV/X fixed C = 1.0 (P1 WA F1 = 16.5%, Ag WA F1 = 75.7%; 1 Ag water tile in Rajahmundry was skipped in P1).",
        tbl_font=6.3,
        bold_cols=(0, 4),
    )
    add_ieee_table(
        doc,
        "TABLE X. Frozen Swin-Tiny LORO Per-Class F1 (%): Pass-1 vs. Agreed",
        ["Frozen Swin-Tiny LORO Protocol", "OP", "PL", "SP", "DE", "WA"],
        [
            ["Pass-1 Labels (fixed C = 1.0, n = 1,125)", "66.0", "61.9", "54.2", "83.5", "16.5"],
            ["Pass-1 Labels (CV-tuned C, n = 1,126)", "66.4", "64.6", "59.9", "85.7", "21.4"],
            ["Agreed Labels (fixed C = 1.0, n = 1,125)", "76.8", "48.6", "65.8", "91.2", "75.7"],
            ["Agreed Labels (CV-tuned C, n = 1,128)", "77.6", "52.2", "64.0", "90.7", "76.6"],
        ],
        [1.50, 0.40, 0.40, 0.40, 0.40, 0.40],
        footnote="Unrounded Agreed fixed C = 1.0 per-class F1s (76.84, 48.65, 65.77, 91.19, 75.71) average to 71.63%, matching Table IV (rounded 1-decimal entries sum/5 to 71.62%); n = 1,124 dual-valid yields 71.45% (Table V).",
        tbl_font=6.7,
        bold_cols=(0, 5),
    )
    add_ieee_table(
        doc,
        "TABLE XI. Consensus (n = 834), Pass-2 Match, External Audit (n = 250) & CPU Latency",
        ["Model", "Cons Ac/MF1", "A2 Mat.", "Ext Ac/MF1", "MCC / PL", "CPU ms"],
        [
            ["ExG+Grad (6-feat)", "77.34 / 74.63", "66.10", "70.4 / 70.4", ".630 / 60.9", "< 2"],
            ["WorldCover (Linear)", "79.26 / 77.87", "68.95", "72.0 / 71.8", ".653 / 54.7", "N/A†"],
            ["Frozen Swin-Tiny", "86.09 / 85.23", "72.33", "81.2 / 81.1", ".768 / 73.5", "297.3*"],
            ["EfficientNet-B0 (FT)", "86.81 / 85.45", "72.86", "80.0 / 79.7", ".752 / 75.2", "71.4 ± 7.8"],
            ["ConvNeXt-Tiny (FT)", "86.21 / 85.22", "71.89", "81.6 / 81.6", ".771 / 76.5", "152.2 ± 10.0"],
            ["Swin-Tiny (FT)", "87.89 / 86.74", "73.49", "83.2 / 83.1", ".794 / 82.1", "297.3 ± 20.6"],
            ["Swin-T+WC+DEM", "—", "—", "82.4 / 82.2", ".783 / 76.2", "—"],
            ["Dual (Swin+Cnx)", "88.61 / 87.67", "73.22", "84.8 / 84.7", ".812 / 82.6", "~449.5"],
        ],
        [0.90, 0.62, 0.36, 0.56, 0.54, 0.52],
        footnote="Dual (Swin+Cnx): 0.50/0.50 probability average of Swin-Tiny & ConvNeXt-Tiny; Cons Ac/MF1: unanimous subset (n = 834, P1-trained); A2 Mat.: Annotator 2 match (n = 1,124, P1-trained); Ext Ac/MF1 & MCC/PL: balanced 50-per-class independent-rater rubric agreement (n = 250, Agreed-trained; non-statewide: Agreed labels match external rater 209/250 = 83.60%, Dual model matches external rater 212/250 = 84.80%); CPU ms: 10 threads, Intel Core 5 120U. *Shares Swin inference. †Tabular 10 m COG fractions (CNN latency N/A).",
        bold_rows=(3, 7),
        tbl_font=6.4,
        bold_cols=(0, 3, 4, 5),
    )
    add_fig(doc, r"c:\Users\HP\Desktop\mypro\land verification\doc\images\fig_v2_confusion_loro.png", "Fig. 3. (a) Swin-T+WC+DEM row-normalized (true-class recall) Agreed OOF confusion matrix (n = 1,128) and (b) 6-Region Agreed LORO Macro-F1 (3-seed mean ± SD).", width_in=3.40)

    add_sec_heading(doc, "VI. DISCUSSION, PROTOTYPE INTEGRATION & LIMITATIONS")
    add_sub_heading(doc, "A. Practical Interpretation of Benchmark Findings")
    add_body(doc, "Three practical conclusions emerge from Sections III–V. First, statistically significant gains over 2021 WorldCover (+9.38 percentage points) depend heavily on newly graded PLOTTED_LAYOUT subdivisions (+4.79 percentage points, 51.1% of the 5-class gain; +5.74 percentage points on four static classes alone), and modern backbones plateau near 79%–82% unbuffered MF1; moreover, under 1.5 km buffering WorldCover+CopDEM (69.3%) drops 0.9 percentage points below WorldCover Linear (70.2%) and Frozen Swin-Tiny (72.8%) leads WorldCover Linear by only +2.6 percentage points. Second, separating Pass-1, Pass-2, and Agreed evaluations shows that explicit boundary rules and 295-tile conflict resolution matter at least as much as architecture choice. Third, unseen-city PLOTTED_LAYOUT F1 stays modest for learned models (40.1%–59.7%, vs. 4.7% zero-parameter rule), indicating that regional dirt-road textures require multi-city training diversity and higher-resolution representations.")

    add_sub_heading(doc, "B. Engineering Integration Note (Unvalidated Screening Prototype)")
    add_body(doc, "As a non-evaluated engineering deployment, we serve Fold-0 validation-selected Agreed EfficientNet-B0 (python_ml/landuse_v2_agreed_5cls.pth; Table II pooled OOF ECE = 0.0413, Brier = 0.2750) inside our AI Insight web prototype. EfficientNet-B0 achieves approximately 4.2× faster CPU inference than Swin-Tiny under the tested configuration (71.4 ± 7.8 ms vs. 297.3 ± 20.6 ms on Intel Core 5 120U, torch_threads = 10, 224 × 224). Tile ingestion requests satellite imagery (maptype=satellite with Esri fallback, refusing rendered OSM road-map tiles in main.py). The rule-based screening score excludes CNN outputs cleanly, displaying class probabilities solely as contextual risk flags; downstream deed matching and hydrologic overlays remain unvalidated against ground-truth field outcomes.")

    add_sub_heading(doc, "C. Methodological Limitations")
    add_body(doc, "(1) Unbuffered Fine-Tuned Headline CV & Fold-1 LR Selection: Headline fine-tuned spatial-CV scores (75.1%–82.0%) are historical unbuffered results affected by Fold 1–4 hyperparameter-tuning leakage (Fold 0 deployed weights remained unleaked) and must not be interpreted as leakage-free or buffer-equivalent performance; unbuffered spatial CV, 1.5 km buffered CV (dropping frozen/WC+DEM models 4.4–6.8 percentage points vs. fixed 2 km CV and 3.6–5.5 points beyond random-drop controls), 5.0 km block sensitivity, and unseen-region LORO remain distinct evaluation regimes. (2) Label Independence & Single-Rater External Audit: Finalized Table I thresholds followed Pass-2 (91.61% Agreed–Pass-2 match) with no external ground-truth cadastral survey, authors acted as adjudicators, and focal PLOTTED_LAYOUT has κ = 0.5185; in the balanced 250-tile external audit, Agreed labels match the external rater on 209/250 = 83.60% while Dual model predictions match the external rater on 212/250 = 84.80%, and agreement with one external rater does not establish statewide accuracy or a strict human-performance ceiling. (3) Temporal Baseline Mismatch & Resolution: 2021 WorldCover provides a fixed historical baseline while Esri World Imagery tiles (fetched through December 2026 where logged) have unrecorded, tile-varying acquisition dates at 10 m vs. sub-meter resolution without PLOTTED_LAYOUT, Dynamic World [16] / Open Buildings [14] remain unbenchmarked, and 224 px resizing omits remote-sensing SSL backbones [18], [19]. (4) Single-seed Spatial CV vs. 3-Seed LORO & Sample Scope: Table II spatial CV uses single-seed runs (so block bootstrap omits training-seed variance), whereas Table VIII reports 3-seed FT LORO means alongside deterministic linear/frozen probes across small regional sample sizes.")

    add_sec_heading(doc, "VII. ETHICS STATEMENT & DATA AVAILABILITY")
    add_body(doc, "All satellite tiles depict public overhead morphology without personally identifiable ground-level imagery or private cadastral owner records. Satellite pixels remain governed by Esri World Imagery terms of use, which restrict redistribution and evolve across imagery refreshes; accordingly, we release classification code, spatial block definitions, anonymized coordinates, fetch dates, zoom-18 tile (x, y) coordinates, Agreed/external label manifests, frozen embedding caches, OOF/LORO predictions, and checkpoints in the repository audit bundle (https://github.com/chmounikaxyz-ui/land-verification/tree/main/reviewer_audit_bundle) without redistributing raw proprietary imagery tiles, and recommend logging Esri Wayback release tags and pixel checksums in future collections.")

    add_sec_heading(doc, "VIII. CONCLUSION")
    add_body(doc, "Curating 1,132 5-class AP tiles across six corridors with dual annotation (κ = 0.6672; 837 unanimous consensus comprising 834 dual-valid matches and 3 mutual skips) and joint adjudication of all 295 conflicts (290 disagreements plus 5 single-annotator skips) into 1,128 Agreed labels, a balanced external audit (n = 250, κ = 0.7950), and separate spatial/LORO audits yields a reproducible regional benchmark. Under historical unbuffered single-seed CV (subject to proximity optimism and Fold 1–4 hyperparameter-tuning leakage, not leakage-free), Swin-Tiny outperforms handcrafted ExG+Grad (+11.85 percentage points), 2021 WorldCover (+9.38 percentage points, 51.1% from unrepresented PLOTTED_LAYOUT), WC+CopDEM (+5.21 percentage points), and default YOLOv8n-cls (+4.26 percentage points), while modern neural/fusion models (79.0%–82.0%) are not statistically separated. Kept distinct from unbuffered CV, 1.5 km buffering shrinks Frozen Swin-Tiny's lead over WorldCover Linear to +2.6 percentage points and drops WorldCover+CopDEM (69.3%) 0.9 percentage points below WorldCover Linear (70.2%); under 3-seed/probe LORO, unseen-city transfer stays modest (ConvNeXt-Tiny 69.6% vs. WorldCover 64.3% region mean; learned plotted-layout F1 40.1%–59.7% vs. 4.7% zero-parameter rule), and EfficientNet-B0 executes in 71.4 ms on CPU inside an unvalidated prototype.")

    add_sec_heading(doc, "ACKNOWLEDGMENT")
    add_body(doc, "The authors thank the non-author external auditor who blindly labeled the 250 masked verification tiles, and NRI Institute of Technology for institutional computing support.")

    add_sec_heading(doc, "REFERENCES")
    refs = [
        '[1] P. Helber, B. Bischke, A. Dengel, and D. Borth, "EuroSAT: A novel dataset and deep learning benchmark for land use and land cover classification," IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens., vol. 12, no. 7, pp. 2217–2226, Jul. 2019, doi: 10.1109/JSTARS.2019.2918242.',
        '[2] G. Sumbul, M. Charfuelan, B. Demir, and V. Markl, "BigEarthNet: A large-scale benchmark archive for remote sensing image understanding," in Proc. IEEE IGARSS, Jul. 2019, pp. 5901–5904, doi: 10.1109/IGARSS.2019.8900532.',
        '[3] D. Zanaga et al., ESA WorldCover 10 m 2021 v200, Zenodo, Oct. 2022, doi: 10.5281/zenodo.7254221.',
        '[4] K. Deininger and A. Goyal, "Going digital: Credit effects of land registry computerization in India," J. Dev. Econ., vol. 99, no. 2, pp. 236–243, Nov. 2012, doi: 10.1016/j.jdeveco.2012.02.007.',
        '[5] European Space Agency, Copernicus Global Digital Elevation Model (GLO-30), OpenTopography, 2024, doi: 10.5069/G9028PQB.',
        '[6] G.-S. Xia et al., "AID: A benchmark data set for performance evaluation of aerial scene classification," IEEE Trans. Geosci. Remote Sens., vol. 55, no. 7, pp. 3965–3981, Jul. 2017, doi: 10.1109/TGRS.2017.2685945.',
        '[7] G. Cheng, J. Han, and X. Lu, "Remote sensing image scene classification: Benchmark and state of the art," Proc. IEEE, vol. 105, no. 10, pp. 1865–1883, Oct. 2017, doi: 10.1109/JPROC.2017.2675998.',
        '[8] G. Christie, N. Fendley, J. Wilson, and R. Mukherjee, "Functional map of the world," in Proc. IEEE/CVF CVPR, Jun. 2018, pp. 6172–6180, doi: 10.1109/CVPR.2018.00646.',
        '[9] B. Fetai, M. Racic, and A. Lisec, "Deep learning for detection of visible land boundaries from UAV imagery," Remote Sens., vol. 13, no. 11, Art. no. 2077, May 2021, doi: 10.3390/rs13112077.',
        '[10] S. Crommelinck, M. Koeva, M. Y. Yang, and G. Vosselman, "Application of deep learning for delineation of visible cadastral boundaries from remote sensing imagery," Remote Sens., vol. 11, no. 21, Art. no. 2505, Oct. 2019, doi: 10.3390/rs11212505.',
        '[11] M. T. Metaferia, R. M. Bennett, B. K. Alemie, and M. Koeva, "Furthering automatic feature extraction for fit-for-purpose cadastral updating," Remote Sens., vol. 15, no. 17, Art. no. 4155, Aug. 2023, doi: 10.3390/rs15174155.',
        '[12] R. Hong et al., "Development of a parcel-level land boundary extraction algorithm for aerial imagery of regularly arranged agricultural areas," Remote Sens., vol. 13, no. 6, Art. no. 1167, Mar. 2021, doi: 10.3390/rs13061167.',
        '[13] Z. Song et al., "Building footprint extraction from aerial images using an edge-aware YOLO-v8 network," Int. Arch. Photogramm. Remote Sens. Spatial Inf. Sci., vol. XLVIII-1-2024, pp. 605–611, May 2024, doi: 10.5194/isprs-archives-XLVIII-1-2024-605-2024.',
        '[14] W. Sirko et al., "Continental-scale building detection from high resolution satellite imagery," arXiv:2107.12283, Jul. 2021, doi: 10.48550/arXiv.2107.12283.',
        '[15] National Remote Sensing Centre (NRSC/ISRO), Natural Resource Census – Land Use / Land Cover Analysis – Third Cycle: Technical Document on Land Use / Land Cover Database for Dissemination through Bhuvan, Tech. Rep. NRSC-RSA-LRUMG-JUN-2019-TR-1320-V1.0, Hyderabad, Jun. 2019.',
        '[16] C. F. Brown et al., "Dynamic World, Near real-time global 10 m land use land cover mapping," Sci. Data, vol. 9, Art. no. 251, Jun. 2022, doi: 10.1038/s41597-022-01307-4.',
        '[17] D. R. Roberts et al., "Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure," Ecography, vol. 40, no. 8, pp. 913–929, Aug. 2017, doi: 10.1111/ecog.02881.',
        '[18] Y. Cong et al., "SatMAE: Pre-training transformers for temporal and multi-spectral satellite imagery," in Adv. Neural Inf. Process. Syst., vol. 35, Dec. 2022.',
        '[19] J. Jakubik et al., "Foundation models for generalist geospatial artificial intelligence," arXiv:2310.18660, Oct. 2023, doi: 10.48550/arXiv.2310.18660.',
        '[20] D. M. Woebbecke, G. E. Meyer, K. Von Bargen, and D. A. Mortensen, "Color indices for weed identification under various soil, residue, and lighting conditions," Trans. ASAE, vol. 38, no. 1, pp. 259–269, Jan. 1995, doi: 10.13031/2013.27838.',
        '[21] K. He, X. Zhang, S. Ren, and J. Sun, "Deep residual learning for image recognition," in Proc. IEEE CVPR, Jun. 2016, pp. 770–778, doi: 10.1109/CVPR.2016.90.',
        '[22] G. Huang, Z. Liu, L. van der Maaten, and K. Q. Weinberger, "Densely connected convolutional networks," in Proc. IEEE CVPR, Jul. 2017, pp. 4700–4708, doi: 10.1109/CVPR.2017.243.',
        '[23] M. Tan and Q. V. Le, "EfficientNet: Rethinking model scaling for convolutional neural networks," in Proc. ICML (PMLR, vol. 97), Jun. 2019, pp. 6105–6114.',
        '[24] J. Redmon, S. Divvala, R. Girshick, and A. Farhadi, "You Only Look Once: Unified, real-time object detection," in Proc. IEEE CVPR, Jun. 2016, pp. 779–788, doi: 10.1109/CVPR.2016.91.',
        '[25] G. Jocher, A. Chaurasia, and J. Qiu, Ultralytics YOLOv8, v8.0.0, Software, Jan. 2023. [Online]. Available: https://github.com/ultralytics/ultralytics',
        '[26] Z. Liu et al., "Swin Transformer: Hierarchical Vision Transformer using Shifted Windows," in Proc. IEEE/CVF ICCV, Oct. 2021, pp. 9992–10002, doi: 10.1109/ICCV48922.2021.00986.',
        '[27] Z. Liu et al., "A ConvNet for the 2020s," in Proc. IEEE/CVF CVPR, Jun. 2022, pp. 11966–11976, doi: 10.1109/CVPR52688.2022.01167.',
        '[28] I. Loshchilov and F. Hutter, "Decoupled weight decay regularization," in Proc. ICLR, May 2019, doi: 10.48550/arXiv.1711.05101.',
        '[29] A. Paszke et al., "PyTorch: An imperative style, high-performance deep learning library," in Adv. Neural Inf. Process. Syst., vol. 32, Dec. 2019, pp. 8024–8035, doi: 10.48550/arXiv.1912.01703, and PyTorch CosineAnnealingLR Documentation (torch.optim.lr_scheduler).',
        '[30] I. Loshchilov and F. Hutter, "SGDR: Stochastic gradient descent with warm restarts," in Proc. ICLR, Apr. 2017, doi: 10.48550/arXiv.1608.03983.',
        '[31] J. Cohen, "A coefficient of agreement for nominal scales," Educ. Psychol. Meas., vol. 20, no. 1, pp. 37–46, Apr. 1960, doi: 10.1177/001316446002000104.',
        '[32] J. Cohen, "Weighted kappa: Nominal scale agreement provision for scaled disagreement or partial credit," Psychol. Bull., vol. 70, no. 4, pp. 213–220, Oct. 1968, doi: 10.1037/h0026256.',
        '[33] B. W. Matthews, "Comparison of the predicted and observed secondary structure of T4 phage lysozyme," Biochim. Biophys. Acta (BBA) - Protein Struct., vol. 405, no. 2, pp. 442–451, Oct. 1975, doi: 10.1016/0005-2795(75)90109-9.',
        '[34] F. Pedregosa et al., "Scikit-learn: Machine learning in Python," J. Mach. Learn. Res., vol. 12, pp. 2825–2830, Oct. 2011.',
        '[35] C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, "On calibration of modern neural networks," in Proc. ICML (PMLR, vol. 70), Aug. 2017, pp. 1321–1330, doi: 10.48550/arXiv.1706.04599.',
        '[36] S. Holm, "A simple sequentially rejective multiple test procedure," Scand. J. Stat., vol. 6, no. 2, pp. 65–70, 1979, doi: 10.2307/4615733.',
        '[37] F. Wilcoxon, "Individual comparisons by ranking methods," Biometrics Bull., vol. 1, no. 6, pp. 80–83, Dec. 1945, doi: 10.2307/3001968.',
        '[38] H. R. Künsch, "The jackknife and the bootstrap for general stationary observations," Ann. Stat., vol. 17, no. 3, pp. 1217–1261, Sep. 1989, doi: 10.1214/aos/1176347265.',
        '[39] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," Psychometrika, vol. 12, no. 2, pp. 153–157, Jun. 1947, doi: 10.1007/BF02295996.',
    ]
    for r in refs:
        p_r = doc.add_paragraph()
        p_r.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_r.paragraph_format.left_indent = Inches(0.22)
        p_r.paragraph_format.first_line_indent = Inches(-0.22)
        p_r.paragraph_format.space_after = Pt(1.3)
        add_formatted_runs(p_r, [(r, False, False)], font_size=8.0)

    doc.save(out_doc)
    print(f"DOCX generated successfully at {out_doc}")
    for dest in (root_doc, root_my, doc_my):
        try:
            shutil.copy2(out_doc, dest)
            print(f"Successfully copied to: {dest}")
        except Exception as e:
            print(f"Copy warning for {dest}: {e}")


if __name__ == "__main__":
    generate_paper_docx()
