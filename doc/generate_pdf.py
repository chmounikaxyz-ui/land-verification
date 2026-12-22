import os
import shutil
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    BaseDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
    Frame, PageTemplate, FrameBreak, NextPageTemplate, KeepTogether
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT


def make_table(data, col_widths, pad_lr=0.9, pad_tb=1.3):
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#94a3b8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), pad_lr),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad_lr),
        ("TOPPADDING", (0, 0), (-1, -1), pad_tb),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_tb),
    ]))
    return t


def generate_paper_pdf():
    pdf_path = r"c:\Users\HP\Desktop\mypro\land verification\doc\RESEARCH_PAPER.pdf"
    root_pdf_path = r"c:\Users\HP\Desktop\mypro\land verification\RESEARCH_PAPER.pdf"
    root_my_paper_path = r"c:\Users\HP\Desktop\mypro\land verification\MY_PAPER.pdf"
    doc_my_paper_path = r"c:\Users\HP\Desktop\mypro\land verification\doc\MY_PAPER.pdf"

    title_str = (
        "Spatial-Block and Cross-Regional Benchmarking of "
        "Peri-Urban Land-Use Models Across Andhra Pradesh"
    )

    doc = BaseDocTemplate(
        pdf_path,
        pagesize=letter,
        leftMargin=45,
        rightMargin=45,
        topMargin=45,
        bottomMargin=45,
        title=title_str,
    )

    page_width, page_height = letter
    content_width = page_width - 90  # 522 pt
    col_width = (content_width - 16) / 2.0  # 253 pt
    gutter = 16

    header_h = 182
    header_frame = Frame(45, page_height - 45 - header_h, content_width, header_h, id="header_frame", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)
    p1_col1 = Frame(45, 45, col_width, page_height - 90 - header_h, id="p1_col1", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)
    p1_col2 = Frame(45 + col_width + gutter, 45, col_width, page_height - 90 - header_h, id="p1_col2", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)
    col1 = Frame(45, 45, col_width, page_height - 90, id="col1", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)
    col2 = Frame(45 + col_width + gutter, 45, col_width, page_height - 90, id="col2", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)

    doc.addPageTemplates([
        PageTemplate(id="FirstPage", frames=[header_frame, p1_col1, p1_col2]),
        PageTemplate(id="LaterPages", frames=[col1, col2]),
    ])

    title_style = ParagraphStyle("PaperTitle", fontName="Times-Bold", fontSize=16.0, leading=19.2, alignment=TA_CENTER, spaceAfter=5)
    author_name_style = ParagraphStyle("AuthorName", fontName="Times-Bold", fontSize=9.2, leading=11.0, alignment=TA_CENTER)
    author_inst_style = ParagraphStyle("AuthorInst", fontName="Times-Italic", fontSize=7.8, leading=9.4, alignment=TA_CENTER)
    corr_style = ParagraphStyle("CorrNote", fontName="Times-Italic", fontSize=7.6, leading=9.0, alignment=TA_CENTER, spaceAfter=3)
    abstract_style = ParagraphStyle("Abstract", fontName="Times-Bold", fontSize=8.8, leading=10.6, alignment=TA_JUSTIFY, spaceAfter=4.5)
    sec_heading_style = ParagraphStyle("SecHeading", fontName="Times-Bold", fontSize=10.5, leading=12.4, alignment=TA_CENTER, spaceBefore=7.2, spaceAfter=3.0)
    subsec_heading_style = ParagraphStyle("SubSecHeading", fontName="Times-BoldItalic", fontSize=9.5, leading=11.2, alignment=TA_LEFT, spaceBefore=5.0, spaceAfter=2.2)
    table_title_style = ParagraphStyle("TableTitle", fontName="Times-Bold", fontSize=8.0, leading=9.5, alignment=TA_CENTER, spaceBefore=4.5, spaceAfter=2.0)
    body_style = ParagraphStyle("BodyTextCustom", fontName="Times-Roman", fontSize=9.5, leading=11.3, alignment=TA_JUSTIFY, spaceAfter=3.6)
    footnote_style = ParagraphStyle("FootnoteCustom", fontName="Times-Italic", fontSize=7.6, leading=9.0, alignment=TA_JUSTIFY, spaceAfter=3.2)
    caption_style = ParagraphStyle("Caption", fontName="Times-Roman", fontSize=8.0, leading=9.5, alignment=TA_CENTER, spaceBefore=2.0, spaceAfter=4.0)
    ref_style = ParagraphStyle("ReferenceText", fontName="Times-Roman", fontSize=7.15, leading=8.2, alignment=TA_JUSTIFY, leftIndent=15, firstLineIndent=-15, spaceAfter=0.75)
    tbl_hdr_style = ParagraphStyle("TblHdr", fontName="Times-Bold", fontSize=6.7, leading=7.9, alignment=TA_CENTER, textColor=colors.HexColor("#0f172a"))
    tbl_cell_style = ParagraphStyle("TblCell", fontName="Times-Roman", fontSize=6.7, leading=7.9, alignment=TA_CENTER, textColor=colors.HexColor("#0f172a"))
    tbl_cell_left = ParagraphStyle("TblCellLeft", fontName="Times-Roman", fontSize=6.7, leading=7.9, alignment=TA_LEFT, textColor=colors.HexColor("#0f172a"))
    t2_hdr_style = ParagraphStyle("T2Hdr", fontName="Times-Bold", fontSize=5.8, leading=7.0, alignment=TA_CENTER, textColor=colors.HexColor("#0f172a"))
    t2_cell_style = ParagraphStyle("T2Cell", fontName="Times-Roman", fontSize=5.8, leading=7.0, alignment=TA_CENTER, textColor=colors.HexColor("#0f172a"))
    t2_cell_left = ParagraphStyle("T2CellLeft", fontName="Times-Roman", fontSize=5.8, leading=7.0, alignment=TA_LEFT, textColor=colors.HexColor("#0f172a"))

    story = []

    story.append(Paragraph(
        "Spatial-Block and Cross-Regional Benchmarking of<br/>"
        "Peri-Urban Land-Use Models Across Andhra Pradesh",
        title_style,
    ))
    story.append(Spacer(1, 2))

    col_w = content_width / 6.0
    inst_fac = "Department of Computer Science and Engineering,<br/>Dr. RVR NRI Institute of Technology, Deemed to be University,<br/>Agiripalli-521212, Vijayawada, Andhra Pradesh."
    inst_stu = "Department of Computer Science and Engineering,<br/>NRI Institute of Technology, Agiripalli-521212,<br/>Vijayawada, Andhra Pradesh."
    authors_data = [
        [Paragraph("G. Shobana<sup>1,*</sup>", author_name_style), "", Paragraph("Vipparla Aruna<sup>2,*</sup>", author_name_style), "", Paragraph("Chennuboina Mounika<sup>3</sup>", author_name_style), ""],
        [Paragraph(f"<i>Professor, {inst_fac}<br/>drgshobana@gmail.com</i>", author_inst_style), "", Paragraph(f"<i>Professor, {inst_fac}<br/>Arunavipparla5@gmail.com</i>", author_inst_style), "", Paragraph(f"<i>B.Tech Student, {inst_stu}<br/>chmounikaxyz@gmail.com</i>", author_inst_style), ""],
        ["", Paragraph("Arepalli Kalpana<sup>4</sup>", author_name_style), "", Paragraph("Achi Pavan Kumar<sup>5</sup>", author_name_style), "", ""],
        ["", Paragraph(f"<i>B.Tech Student, {inst_stu}<br/>kalpanaarepalli295@gmail.com</i>", author_inst_style), "", Paragraph(f"<i>B.Tech Student, {inst_stu}<br/>pavankumarachioo7@gmail.com</i>", author_inst_style), "", ""],
    ]
    author_table = Table(authors_data, colWidths=[col_w] * 6)
    author_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("SPAN", (0, 0), (1, 0)), ("SPAN", (2, 0), (3, 0)), ("SPAN", (4, 0), (5, 0)),
        ("SPAN", (0, 1), (1, 1)), ("SPAN", (2, 1), (3, 1)), ("SPAN", (4, 1), (5, 1)),
        ("SPAN", (1, 2), (2, 2)), ("SPAN", (3, 2), (4, 2)), ("SPAN", (1, 3), (2, 3)), ("SPAN", (3, 3), (4, 3)),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1),
    ]))
    story.append(author_table)
    story.append(Paragraph("*Corresponding authors (equal senior supervision and corresponding contacts).", corr_style))
    story.append(NextPageTemplate("LaterPages"))
    story.append(FrameBreak())

    # ABSTRACT & KEYWORDS
    story.append(Paragraph(
        "<b><i>Abstract—</i> Peri-urban land transitions in South India—especially graded dirt-road plot subdivisions (plotted layouts) and seasonal "
        "village tanks—lack regionally validated aerial benchmarks. We introduce a dual-annotated morphology dataset of 1,132 Esri zoom-18 tiles across "
        "six targeted Andhra Pradesh corridors spanning five land-use classes, jointly adjudicated without model predictions into 1,128 Agreed labels "
        "(unweighted κ = 0.6672; 91.61% Pass-2 match) and checked via a balanced 250-tile independent-rater audit (κ = 0.7950). This study "
        "evaluates morphological land-use classification rather than legal cadastral verification. Under historical unbuffered 5-fold spatial "
        "cross-validation—overoptimistic due to Fold 1–4 learning-rate tuning leakage and spatial proximity—fine-tuned networks and fusions reach "
        "75.1%–82.0% macro-F1: Swin-Tiny (80.5%) leads 2021 ESA WorldCover probes (71.1%, with 51.1% of that gap arising from unrepresented plotted "
        "layouts), while modern backbones (79.0%–82.0%) are not statistically separated. Applying a 1.5 km spatial exclusion buffer cuts frozen probes "
        "to 71.2%–72.8% (within 2.6 percentage points of buffered WorldCover) and leaves WorldCover+CopDEM below WorldCover Linear. Under unseen-region "
        "transfer, plotted-layout F1 remains modest for learned models (40.1%–59.7%, vs. 4.7% zero-parameter rule), and EfficientNet-B0 executes in "
        "71.4 ms on CPU inside an unvalidated screening prototype.</b>",
        abstract_style,
    ))
    story.append(Paragraph(
        "<b><i>Keywords—Peri-Urban Land Use, Spatial-Block Cross-Validation, Inter-Annotator Agreement, Swin Transformer, ConvNeXt, ESA WorldCover, Andhra Pradesh.</i></b>",
        abstract_style,
    ))
    story.append(Spacer(1, 2))

    # SECTION I
    story.append(Paragraph("I. INTRODUCTION", sec_heading_style))
    story.append(Paragraph(
        "Rapid peri-urban growth across Andhra Pradesh (AP) converts paddy farmland into graded dirt-road subdivisions (PLOTTED_LAYOUT) and "
        "alters seasonal village tanks (<i>cheruvus</i>) and coastal wetlands (WATER_WETLAND). Global Sentinel-2 benchmarks [1], [2], 10 m "
        "land-cover products [3], and econometric land-registry studies [4] do not evaluate sub-hectare peri-urban plot subdivisions in South India, "
        "where binary roof-presence checks miss vacant plotted grids. Because single-timestamp aerial tiles cannot verify legal layout approval or "
        "cadastral tank encroachment, a strictly morphological land-use benchmark is needed alongside open terrain priors such as Copernicus GLO-30 "
        "Digital Elevation Model (DEM) [5].",
        body_style,
    ))
    story.append(Paragraph(
        "We make three reproducible contributions (audit bundle at https://github.com/chmounikaxyz-ui/land-verification/tree/main/reviewer_audit_bundle): (1) a 5-class benchmark across six AP "
        "corridors dual-annotated independently by two authors (κ = 0.6672), jointly adjudicated without model predictions across all 295 "
        "contested/single-skip tiles into 1,128 Agreed valid tiles alongside Pass-1 (n = 1,126) and Pass-2 (n = 1,127), and checked by one "
        "non-author (n = 250 balanced tiles, κ = 0.7950); (2) a 120-block spatial cross-validation (CV) audit pairing a 1.5 km exclusion buffer and "
        "5-seed size-matched random-drop control with 5.0 km blocks, ≥1.0 km interior/border splits, and 3-seed 6-region leave-one-region-out "
        "(LORO) transfer; and (3) a 3-way (Pass-1, Pass-2, Agreed) evaluation across handcrafted features, ESA WorldCover + DEM baselines, frozen "
        "ImageNet probes, five fine-tuned neural backbones plus YOLOv8n-cls, and multimodal meta-stackers, accompanied by an unvalidated "
        "engineering integration note.",
        body_style,
    ))

    # SECTION II
    story.append(Paragraph("II. RELATED WORK", sec_heading_style))
    story.append(Paragraph(
        "High-resolution aerial scene benchmarks such as AID [6], NWPU-RESISC45 [7], and Functional Map of the World (fMoW) [8] cover coarse "
        "global categories, while dedicated UAV/aerial studies target visible cadastral boundary delineation [9]–[12] and building footprint "
        "extraction [13], [14] and Sentinel-2 benchmarks [1], [2] operate at 10–20 m scale. In India, national 1:50,000 NRSC/Bhuvan thematic maps "
        "[15] track decadal land cover yet merge emerging peri-urban layouts into agricultural fallow; global 10 m products such as 2021 ESA "
        "WorldCover [3] and near-real-time Dynamic World [16] (unbenchmarked here alongside Open Buildings [14]), paired with Copernicus DEM [5], "
        "are constrained by coarse 10 m pixels, historical 2021 baseline vintage relative to later Esri fetches, and no plotted-layout class. Because random splits "
        "leak spatially autocorrelated neighboring tiles across folds [17], spatially blocked CV and unseen-city LORO holdouts are essential.",
        body_style,
    ))
    story.append(Paragraph(
        "While remote-sensing self-supervised transformers such as SatMAE [18] and Prithvi [19] pretrain on multispectral or global Earth "
        "observation archives (left for future work alongside native 640 px evaluation), we benchmark accessible handcrafted Excess Green color "
        "indices (ExG) [20] and ImageNet-pretrained backbones spanning ResNet-18 [21], DenseNet-121 [22], EfficientNet-B0 [23], YOLO/YOLOv8 [24], "
        "[25], Swin Transformer (Swin-Tiny) [26], and ConvNeXt-Tiny [27], trained with AdamW [28] and single-cycle PyTorch CosineAnnealingLR [29] "
        "following the cosine schedule in [30] without warm restarts. Agreement uses unweighted and weighted Cohen's κ [31], [32], multiclass "
        "imbalance evaluation uses Matthews correlation coefficient (MCC) [33], grouped CV and linear/histogram-gradient-boosting (HGBT) models "
        "use scikit-learn [34], calibration follows Guo et al. [35], multiplicity control follows Holm [36], secondary per-block rank tests use "
        "Wilcoxon [37], and block-clustered bootstrap intervals [38] replace independent-tile McNemar tests [39].",
        body_style,
    ))

    # SECTION III
    story.append(Paragraph("III. DATASET &amp; ANNOTATION PROTOCOL", sec_heading_style))
    story.append(Paragraph("A. Six-Corridor Sampling, Class Precedence &amp; Reconciliation", subsec_heading_style))
    story.append(Paragraph(
        "We gathered 1,132 Esri World Imagery zoom-18 tiles (640 × 640 px, ~364.8 m × 364.8 m or ~13.31 ha at 0.57 m/px, ~500 m grid spacing; <i>fetch_date</i> "
        "in <i>manifest.csv</i> recorded as 2026-12-16 for 764 tiles and blank for 368) across 17 author-chosen sub-grids in six corridors: Vja–Amaravati–Guntur (380), Visakhapatnam (243), "
        "Rajahmundry–Kakinada (164), Tirupati (136), Eluru–Kolleru (109), and Kurnool (100). Corridor proportions reflect targeted sampling "
        "rather than statewide prevalence, Esri capture dates vary per tile without cadastral ground truth, and dry seasonal tanks appear "
        "visually as OPEN_AGR.",
        body_style,
    ))
    story.append(Paragraph(
        "Qualitative class definitions existed before annotation, whereas exact Table I numeric thresholds and top-down precedence rules were "
        "finalized during post-Pass-2 reconciliation—contributing to initial disagreement on borderline layouts. Independently and blind to each "
        "other's labels, Annotator 1 skipped 6 cloudy/artifact tiles (n = 1,126 valid; 308 PLOTTED_LAYOUT) while Annotator 2 skipped 5 (n = 1,127 "
        "valid; 200 PLOTTED_LAYOUT—a 108-tile gap). All 308 Pass-1 PLOTTED_LAYOUT tiles partition against Annotator 2 into <b>306 dual-valid "
        "outcomes</b> (157 PLOTTED_LAYOUT, 77 OPEN_AGR, 64 SPARSE_BUILT, 5 DENSE_URBAN, 3 WATER_WETLAND) plus <b>2 tiles marked SKIPPED by "
        "Annotator 2</b> (306 + 2 = 308).",
        body_style,
    ))
    story.append(Paragraph(
        "Across the 1,132 tiles, 837 reached unanimous consensus (834 dual-valid class matches plus 3 mutual SKIPPED tiles), and <b>295 required joint "
        "adjudication</b> (1,132 − 837 = 295)—comprising <b>290 dual-valid disagreements</b> (1,124 − 834) plus <b>5 single-annotator skips</b> (3 Pass-1 "
        "and 2 Pass-2 skips). Both authoring annotators (senior faculty Annotator 2 and student Annotator 1) inspected each of the 295 contested tiles "
        "side-by-side in <i>label_tool.py</i> without model predictions and resolved labels by joint agreement after Pass-2 completion, adopting 81 "
        "Pass-1, 200 Pass-2, and 14 third-class labels (recovering 3 Pass-1 skips and moving 1 Pass-1 tile to SKIPPED) for n = 1,128 Agreed valid tiles "
        "(4 SKIPPED). On n = 1,124 dual-valid tiles, exact agreement is 834/1,124 = 74.20%, yielding our primary nominal statistic unweighted κ = 0.6672 "
        "[31] (expected agreement p<sub>e</sub> ≈ 0.2245); per-class one-vs-rest κ spans 0.8478 (DENSE_URBAN) and 0.8112 (WATER_WETLAND) down to 0.6370 "
        "(OPEN_AGR), 0.5505 (SPARSE_BUILT), and 0.5185 on focal PLOTTED_LAYOUT. Because the five morphological classes are non-ordinal, we report "
        "weighted κ<sub>w</sub> only as a secondary sensitivity check under an imposed approximate density order on n = 1,023 non-water tiles "
        "(quadratic 0.8888 [32], linear 0.7922, which flatters boundary drift relative to nominal κ = 0.6672). Final Agreed labels align closely with "
        "faculty Pass-2 (1,037/1,132 = 91.61% full-set match; 1,033/1,128 = 91.58% on Agreed valid tiles) versus Pass-1 (918/1,132 = 81.10%; "
        "915/1,128 = 81.12%).",
        body_style,
    ))
    story.append(Paragraph(
        "To assess rubric reproducibility outside the authoring team, one independent non-author blindly labeled n = 250 filename- and location-masked "
        "tiles sampled via <b>balanced equal-allocation class stratification</b> (50 tiles per Agreed class across all 6 corridors). Because this balanced "
        "sample does not reflect natural statewide prevalence or cadastral truth, it serves strictly as an independent-rater rubric agreement "
        "assessment: external-vs-Agreed agreement is 209/250 = 83.60% (κ = 0.7950, 95% CI [0.7344, 0.8497]; secondary non-water κ<sub>w</sub> = "
        "0.9307)—higher than external-vs-Pass-1 (185/249 = 74.30%, κ = 0.6770, excluding 1 Pass-1 skip) or external-vs-Pass-2 (199/250 = 79.60%, "
        "κ = 0.7454)—with PLOTTED_LAYOUT κ = 0.6793. Because this single-rater audit samples Agreed strata equally using the finalized post-Pass-2 "
        "rubric, it checks rubric transfer rather than independent contested-tile arbitration.",
        body_style,
    ))

    t1_data = [
        [Paragraph("Class (Abbrev., Prio.)", tbl_hdr_style), Paragraph("Morphological Rule (Top-Down Precedence)", tbl_hdr_style), Paragraph("P1 / P2 / Agreed", tbl_hdr_style)],
        [Paragraph("WATER_WETLAND (WA, #1)", tbl_cell_left), Paragraph("Surface water ≥ 25% or dominant tank/pond/river", tbl_cell_left), Paragraph("80 / 93 / 98", tbl_cell_style)],
        [Paragraph("DENSE_URBAN (DE, #2)", tbl_cell_left), Paragraph("Contiguous blocks or industrial sheds (≥ 40% roofs)", tbl_cell_left), Paragraph("323 / 368 / 359", tbl_cell_style)],
        [Paragraph("SPARSE_BUILT (SP, #3)", tbl_cell_left), Paragraph("Scattered buildings/hamlets (~5%–40% roofs; overrides grid)", tbl_cell_left), Paragraph("201 / 210 / 216", tbl_cell_style)],
        [Paragraph("PLOTTED_LAYOUT (PL, #4)", tbl_cell_left), Paragraph("Graded dirt/tar street grids or pegs (&lt; 5% roofs; visual only)", tbl_cell_left), Paragraph("308 / 200 / 205", tbl_cell_style)],
        [Paragraph("OPEN_AGR (OP, #5)", tbl_cell_left), Paragraph("Cropland/fallow/scrub (&lt; 5%, typ. &lt; 1% roofs; no grid)", tbl_cell_left), Paragraph("214 / 256 / 250", tbl_cell_style)],
        [Paragraph("SKIPPED (Excluded)", tbl_cell_left), Paragraph("Heavy cloud occlusion or tile artifact (of 1,132 total)", tbl_cell_left), Paragraph("6 / 5 / 4", tbl_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE I. Class Definitions, Top-Down Precedence &amp; Tile Counts (N = 1,132)", table_title_style),
        make_table(t1_data, [72, 130, 48], pad_lr=1.0, pad_tb=1.6),
        Paragraph("Valid totals: Pass-1 = 1,126, Pass-2 = 1,127, Agreed = 1,128 (+ 6/5/4 skipped = 1,132). 295 adjudicated = 290 dual-valid conflicts + 5 single-author skips; 308 Pass-1 PL = 306 dual-valid + 2 Pass-2 skips.", footnote_style),
    ]))

    fig1_path = r"c:\Users\HP\Desktop\mypro\land verification\doc\images\fig_v2_sample_tiles.png"
    if os.path.exists(fig1_path):
        story.append(KeepTogether([
            Image(fig1_path, width=246, height=96),
            Paragraph("Fig. 1. Representative Esri zoom-18 AP tiles across all five morphological classes (Agreed n = 1,128).", caption_style),
        ]))

    # SECTION IV
    story.append(Paragraph("IV. METHODOLOGY &amp; EXPERIMENTAL SETUP", sec_heading_style))
    story.append(Paragraph("A. Spatial-Block CV, 1.5 km Buffer Audit &amp; LORO Protocol", subsec_heading_style))
    story.append(Paragraph(
        "Tiles are partitioned into 120 spatial blocks of 0.018° × 0.018° (approximately 2.0 km north–south × 1.9 km east–west at ~16.5° N) using StratifiedGroupKFold(5) [34] (fold sizes "
        "224–226 Pass-1; 222–229 Agreed). For fine-tuned neural backbones (Table II), each outer test fold k ∈ {0..4} (~226 tiles) pairs with "
        "inner validation fold (k + 1) mod 5 (~226 tiles) for early stopping and three remaining training folds (~677 tiles). For linear, "
        "frozen-probe, and HGBT models evaluated via nested or fixed-C 5-fold CV and 1.5 km buffering, the inner validation fold merges into the "
        "candidate training set of 4 non-test folds (~902 tiles). Because minimum cross-fold centroid spacing is 476.3 m (476.3 − 364.8 = 111.5 m ≈ 112 m "
        "edge-to-edge along aligned centroids), the deterministic 1.5 km exclusion-buffer CV removes every training tile within &lt; 1.5 km (Haversine distance) of any "
        "test tile in fold k (~394.2 / 902 dropped per fold), paired with 5-seed (seeds 42–46) size-matched random-drop controls, a 5.0 km (0.045°, "
        "44-block) CV, and fine-tuned (FT) interior (≥ 1.0 km from fold boundary) vs. border (&lt; 1.0 km) out-of-fold (OOF) splits.",
        body_style,
    ))
    story.append(Paragraph(
        "Unseen-city transfer is evaluated via 6-region LORO CV (3 seeds 42–44 for top fine-tuned architectures, holding out 15% of training "
        "blocks for validation per held-out corridor). Because corridors differ sharply in class presence (Tirupati contains 0 WATER_WETLAND tiles "
        "and Eluru_Kolleru contains only 2 PLOTTED_LAYOUT tiles), per-region LORO Macro-F1 computes scikit-learn "
        "<i>f1_score(..., average='macro', zero_division=0)</i> over classes present in <i>y_true ∪ y_pred</i> for that corridor (so Tirupati averages "
        "4 classes when zero water false positives occur, or 5 with a water false positive, while missed rare corridor classes contribute 0.0).",
        body_style,
    ))
    story.append(Paragraph("B. Baselines, Feature Sets &amp; Neural Training", subsec_heading_style))
    story.append(Paragraph(
        "Handcrafted ExG+Grad (6 features) computes Excess Green ExG = 2G − R − B [20] (mean, SD, fraction &gt; 0.05), 3 × 3 Sobel |grad| "
        "(mean, fraction &gt; 0.15), and gray SD. Spectral+Edge (18) appends RGB means, HSV hue mean, saturation mean/SD, (G − R)/(G + R + "
        "10<sup>−4</sup>) mean/SD, 3 × 3 Laplacian mean(|L|)/SD(L), 90th-percentile |grad|, and horizontal/vertical edge anisotropy. Because ESA "
        "WorldCover 10 m 2021 v200 [3] has 11 global classes of which Snow/Ice (class 70) and Moss/Lichen (class 100) are identically zero across "
        "AP, we extract the 9 tropical AP class fractions (trees, shrub, grass, crop, built, bare, water, wetland, mangrove). WorldCover Zero-Param "
        "applies [water+wetland+mangrove ≥ 0.25 → WA; built ≥ 0.40 → DE; built ≥ 0.05 → SP; bare ≥ 0.05 &amp; veg &gt; 0.20 → PL; else OP]; "
        "WorldCover Linear fits L2-regularized LogisticRegression on those 9 fractions; WorldCover+CopDEM adds 3 Copernicus GLO-30 DEM [5] "
        "statistics (elev_m, relief_m, elev_sd_m) inside a balanced HGBT classifier (max_depth ∈ {2,3,4,6}, max_iter = 120, lr = 0.06, seed 42). "
        "All linear and frozen ImageNet probes standardize features (StandardScaler; L2-normalized embeddings) with balanced LogisticRegression "
        "(max_iter = 1500) and nested inner-fold C ∈ {0.01,0.05,0.2,1,5,25}.",
        body_style,
    ))
    story.append(Paragraph(
        "Five ImageNet backbones (ResNet-18, DenseNet-121, EfficientNet-B0, ConvNeXt-Tiny, Swin-Tiny) downsample 640 px tiles to 224 × 224 px "
        "(no remote-sensing self-supervised models such as SatMAE [18] or Prithvi [19] are evaluated) and train 15 epochs (batch 32) using AdamW "
        "(weight decay 10<sup>−2</sup>) [28], single-cycle PyTorch CosineAnnealingLR (T<sub>max</sub> = 15, η<sub>min</sub> = 10<sup>−6</sup>, no "
        "warm restarts) [29], [30], inverse-frequency class weights N/(5 n<sub>c</sub>), label smoothing 0.05, horizontal/vertical flips, 90° "
        "rotations, brightness (±0.08)/contrast (0.88–1.12) jitter, and seed 42 + fold. YOLOv8n-cls [25] uses Ultralytics defaults (25 epochs, "
        "lr<sub>0</sub> = 10<sup>−3</sup>, unweighted cross-entropy), confounding architecture with training recipe. Late-fusion meta-stackers fit "
        "LogisticRegression (C ∈ {0.05,0.2,0.5,1,3,10}) on clipped log-probabilities (10<sup>−4</sup>) plus WorldCover+CopDEM.",
        body_style,
    ))
    story.append(Paragraph(
        "<b>Hyperparameter Leakage Audit &amp; Statistical Testing:</b> Inspecting <i>train_v2_spatial_cv.py</i> confirms that legacy fine-tuned LR "
        "selection (lr ∈ {10<sup>−4</sup>, 3 × 10<sup>−4</sup>}) trained on Folds {2, 3, 4} and validated on Fold 1; thus outer Fold 0 (the "
        "deployed EfficientNet-B0 checkpoint) was never used during LR tuning, whereas Fold 1 subsequently served as an outer test fold (peaking at "
        "81.37%–87.35% MF1 across all five models) and training fold for Folds 2–4. We updated <i>train_v2_spatial_cv.py</i> to default to nested "
        "inner-fold LR tuning for future GPU re-runs, while reporting the historical T4 GPU spatial-CV runs transparently alongside leak-free "
        "nested linear/frozen probes. All pairwise ΔMF1 tests run 10,000 block-cluster resamples (120 blocks [38], two-sided floor p<sub>boot</sub> "
        "&lt; 0.0002) with step-down Holm adjustment (p<sub>holm</sub>) [36]. Every MF1 value is computed from exact unrounded per-class F1 scores "
        "before table rounding.",
        body_style,
    ))

    # SECTION V
    story.append(Paragraph("V. RESULTS", sec_heading_style))
    story.append(Paragraph("A. Five-Fold Spatial-Block CV &amp; Calibration", subsec_heading_style))
    story.append(Paragraph(
        "Table II and Fig. 2 summarize unbuffered spatial-CV OOF performance on Pass-1 (n = 1,126) and Agreed (n = 1,128). ExG+Grad reaches "
        "68.66% Agreed MF1 and 2021 WorldCover Linear reaches 71.12%. Across all neural and fusion models, Agreed MF1 spans 75.1%–82.0%, with "
        "Swin-Tiny + WorldCover + CopDEM reaching 82.71% Acc / 81.99% MF1 and Dual (Swin+ConvNeXt) leading Pass-1 at 82.77% / 82.31%. On "
        "calibration, fine-tuned Swin-Tiny (ECE = 0.048, Brier = 0.265) closely matches Frozen Swin-Tiny (ECE = 0.051, Brier = 0.287), whereas "
        "ConvNeXt-Tiny (ECE = 0.030, Brier = 0.268), ResNet-18 (0.032, 0.314), and logistic late-fusion models across all four combinations "
        "(EffNet/ConvNeXt/Swin+WC+DEM and Dual Swin+ConvNeXt) yield lower ECEs of 0.017–0.028 and Brier scores of 0.245–0.266, with Dual "
        "achieving the lowest overall Brier (0.2454) and Swin-Tiny+WC+DEM the lowest ECE (0.0168).",
        body_style,
    ))

    t2_data = [
        [Paragraph("Model / Paradigm", t2_hdr_style), Paragraph("P1 Ac/F1", t2_hdr_style), Paragraph("AgA", t2_hdr_style), Paragraph("MF1", t2_hdr_style), Paragraph("MCC", t2_hdr_style), Paragraph("ECE", t2_hdr_style), Paragraph("Bri", t2_hdr_style),
         Paragraph("OP", t2_hdr_style), Paragraph("PL", t2_hdr_style), Paragraph("SP", t2_hdr_style), Paragraph("DE", t2_hdr_style), Paragraph("WA", t2_hdr_style)],
        [Paragraph("ExG+Grad (6 RGB/edge)", t2_cell_left), Paragraph("72.1/70.5", t2_cell_style), Paragraph("71.0", t2_cell_style), Paragraph("68.7", t2_cell_style), Paragraph(".629", t2_cell_style), Paragraph(".021", t2_cell_style), Paragraph(".394", t2_cell_style),
         Paragraph("65", t2_cell_style), Paragraph("58", t2_cell_style), Paragraph("64", t2_cell_style), Paragraph("88", t2_cell_style), Paragraph("68", t2_cell_style)],
        [Paragraph("Spectral+Edge (18-feat)", t2_cell_left), Paragraph("76.6/76.2", t2_cell_style), Paragraph("75.8", t2_cell_style), Paragraph("73.9", t2_cell_style), Paragraph(".688", t2_cell_style), Paragraph(".028", t2_cell_style), Paragraph(".336", t2_cell_style),
         Paragraph("72", t2_cell_style), Paragraph("61", t2_cell_style), Paragraph("70", t2_cell_style), Paragraph("91", t2_cell_style), Paragraph("75", t2_cell_style)],
        [Paragraph("ESA WorldCover (9 Lin.)", t2_cell_left), Paragraph("72.6/72.7", t2_cell_style), Paragraph("72.3", t2_cell_style), Paragraph("71.1", t2_cell_style), Paragraph(".642", t2_cell_style), Paragraph(".044", t2_cell_style), Paragraph(".377", t2_cell_style),
         Paragraph("70", t2_cell_style), Paragraph("45", t2_cell_style), Paragraph("61", t2_cell_style), Paragraph("90", t2_cell_style), Paragraph("89", t2_cell_style)],
        [Paragraph("WC + CopDEM (12 HGBT)", t2_cell_left), Paragraph("76.5/77.8", t2_cell_style), Paragraph("75.7", t2_cell_style), Paragraph("75.3", t2_cell_style), Paragraph(".686", t2_cell_style), Paragraph(".105", t2_cell_style), Paragraph(".358", t2_cell_style),
         Paragraph("76", t2_cell_style), Paragraph("58", t2_cell_style), Paragraph("65", t2_cell_style), Paragraph("88", t2_cell_style), Paragraph("89", t2_cell_style)],
        [Paragraph("Frozen EffNet-B0 Probe", t2_cell_left), Paragraph("77.0/77.2", t2_cell_style), Paragraph("79.2", t2_cell_style), Paragraph("78.3", t2_cell_style), Paragraph(".730", t2_cell_style), Paragraph(".062", t2_cell_style), Paragraph(".305", t2_cell_style),
         Paragraph("81", t2_cell_style), Paragraph("66", t2_cell_style), Paragraph("69", t2_cell_style), Paragraph("90", t2_cell_style), Paragraph("86", t2_cell_style)],
        [Paragraph("Frozen Swin-Tiny Probe", t2_cell_left), Paragraph("80.2/80.4", t2_cell_style), Paragraph("80.0", t2_cell_style), Paragraph("79.0", t2_cell_style), Paragraph(".741", t2_cell_style), Paragraph(".051", t2_cell_style), Paragraph(".287", t2_cell_style),
         Paragraph("83", t2_cell_style), Paragraph("63", t2_cell_style), Paragraph("70", t2_cell_style), Paragraph("92", t2_cell_style), Paragraph("87", t2_cell_style)],
        [Paragraph("YOLOv8n-cls (FT, 25ep)", t2_cell_left), Paragraph("77.2/76.5", t2_cell_style), Paragraph("77.8", t2_cell_style), Paragraph("76.2", t2_cell_style), Paragraph(".712", t2_cell_style), Paragraph(".088", t2_cell_style), Paragraph(".332", t2_cell_style),
         Paragraph("78", t2_cell_style), Paragraph("64", t2_cell_style), Paragraph("66", t2_cell_style), Paragraph("90", t2_cell_style), Paragraph("83", t2_cell_style)],
        [Paragraph("ResNet-18 (FT, 15ep)", t2_cell_left), Paragraph("78.9/78.5", t2_cell_style), Paragraph("76.6", t2_cell_style), Paragraph("75.1", t2_cell_style), Paragraph(".697", t2_cell_style), Paragraph(".032", t2_cell_style), Paragraph(".314", t2_cell_style),
         Paragraph("75", t2_cell_style), Paragraph("60", t2_cell_style), Paragraph("67", t2_cell_style), Paragraph("91", t2_cell_style), Paragraph("83", t2_cell_style)],
        [Paragraph("DenseNet-121 (FT, 15ep)", t2_cell_left), Paragraph("79.0/78.9", t2_cell_style), Paragraph("79.6", t2_cell_style), Paragraph("79.1", t2_cell_style), Paragraph(".737", t2_cell_style), Paragraph(".038", t2_cell_style), Paragraph(".285", t2_cell_style),
         Paragraph("80", t2_cell_style), Paragraph("65", t2_cell_style), Paragraph("70", t2_cell_style), Paragraph("91", t2_cell_style), Paragraph("90", t2_cell_style)],
        [Paragraph("ConvNeXt-Tiny (FT, 15ep)", t2_cell_left), Paragraph("80.5/80.3", t2_cell_style), Paragraph("80.9", t2_cell_style), Paragraph("80.3", t2_cell_style), Paragraph(".753", t2_cell_style), Paragraph(".030", t2_cell_style), Paragraph(".268", t2_cell_style),
         Paragraph("83", t2_cell_style), Paragraph("68", t2_cell_style), Paragraph("72", t2_cell_style), Paragraph("91", t2_cell_style), Paragraph("88", t2_cell_style)],
        [Paragraph("Swin-Tiny (FT, 15ep)", t2_cell_left), Paragraph("81.6/81.1", t2_cell_style), Paragraph("81.5", t2_cell_style), Paragraph("80.5", t2_cell_style), Paragraph(".760", t2_cell_style), Paragraph(".048", t2_cell_style), Paragraph(".265", t2_cell_style),
         Paragraph("83", t2_cell_style), Paragraph("69", t2_cell_style), Paragraph("73", t2_cell_style), Paragraph("92", t2_cell_style), Paragraph("86", t2_cell_style)],
        [Paragraph("EfficientNet-B0 (FT, 15ep)", t2_cell_left), Paragraph("80.0/79.5", t2_cell_style), Paragraph("81.7", t2_cell_style), Paragraph("80.5", t2_cell_style), Paragraph(".763", t2_cell_style), Paragraph(".041", t2_cell_style), Paragraph(".275", t2_cell_style),
         Paragraph("81", t2_cell_style), Paragraph("70", t2_cell_style), Paragraph("73", t2_cell_style), Paragraph("92", t2_cell_style), Paragraph("87", t2_cell_style)],
        [Paragraph("EffNet-B0 + WC + DEM", t2_cell_left), Paragraph("81.5/80.9", t2_cell_style), Paragraph("82.1", t2_cell_style), Paragraph("81.4", t2_cell_style), Paragraph(".768", t2_cell_style), Paragraph(".026", t2_cell_style), Paragraph(".266", t2_cell_style),
         Paragraph("81", t2_cell_style), Paragraph("68", t2_cell_style), Paragraph("75", t2_cell_style), Paragraph("<b>93</b>", t2_cell_style), Paragraph("90", t2_cell_style)],
        [Paragraph("ConvNeXt-T + WC + DEM", t2_cell_left), Paragraph("81.2/80.6", t2_cell_style), Paragraph("82.2", t2_cell_style), Paragraph("81.7", t2_cell_style), Paragraph(".769", t2_cell_style), Paragraph(".025", t2_cell_style), Paragraph(".250", t2_cell_style),
         Paragraph("<b>84</b>", t2_cell_style), Paragraph("68", t2_cell_style), Paragraph("74", t2_cell_style), Paragraph("92", t2_cell_style), Paragraph("<b>92</b>", t2_cell_style)],
        [Paragraph("Dual (Swin+ConvNeXt)", t2_cell_left), Paragraph("<b>82.8/82.3</b>", t2_cell_style), Paragraph("82.3", t2_cell_style), Paragraph("81.6", t2_cell_style), Paragraph(".771", t2_cell_style), Paragraph(".028", t2_cell_style), Paragraph("<b>.245</b>", t2_cell_style),
         Paragraph("<b>84</b>", t2_cell_style), Paragraph("<b>71</b>", t2_cell_style), Paragraph("74", t2_cell_style), Paragraph("91", t2_cell_style), Paragraph("87", t2_cell_style)],
        [Paragraph("<b>Swin-T + WC + CopDEM</b>", t2_cell_left), Paragraph("80.5/79.8", t2_cell_style), Paragraph("<b>82.7</b>", t2_cell_style), Paragraph("<b>82.0</b>", t2_cell_style), Paragraph("<b>.776</b>", t2_cell_style), Paragraph("<b>.017</b>", t2_cell_style), Paragraph(".255", t2_cell_style),
         Paragraph("83", t2_cell_style), Paragraph("69", t2_cell_style), Paragraph("<b>76</b>", t2_cell_style), Paragraph("92", t2_cell_style), Paragraph("90", t2_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE II. 5-Fold Unbuffered Spatial-Block CV (Optimistic): Pass-1 (n = 1,126) vs. Agreed (n = 1,128)", table_title_style),
        make_table(t2_data, [69, 28, 17, 17, 17, 17, 17, 13, 13, 14, 14, 14], pad_lr=0.45, pad_tb=1.4),
        Paragraph("Bold marks peak Agreed column only; all neural/fusion entries span 75.1%–82.0% Agreed MF1 (covering all Table III entries). Probes use nested inner-fold C; ExG+Grad ECE (0.021) reflects prior confidence despite 68.7% MF1.", footnote_style),
    ]))

    fig2_path = r"c:\Users\HP\Desktop\mypro\land verification\doc\images\fig_v2_benchmark_bars.png"
    if os.path.exists(fig2_path):
        story.append(KeepTogether([
            Image(fig2_path, width=246, height=91),
            Paragraph("Fig. 2. (a) 5-Fold Spatial-CV Macro-F1 (±95% CI) on Agreed vs. Pass-1 and (b) Per-class F1 complementarity.", caption_style),
        ]))

    story.append(Paragraph("B. Block-Clustered Hypothesis Tests &amp; Significance vs. Practical Gain", subsec_heading_style))
    story.append(Paragraph(
        "Table III reports 10,000-resample 120-block bootstrap ΔMF1 CIs [38] across k = 9 family contrasts (seven pre-specified contrasts anchored "
        "on Swin-Tiny FT plus two post-review contrasts against WC+CopDEM) using step-down Holm adjustment [36]. Significant unbuffered gains "
        "appear over ExG+Grad (+11.85, p<sub>holm</sub> &lt; 0.0018), WorldCover Linear (+9.38, p<sub>holm</sub> &lt; 0.0018), WC+CopDEM (+5.21, "
        "p<sub>holm</sub> = 0.0360), and default YOLOv8n-cls (+4.26, p<sub>holm</sub> = 0.0056; Wilcoxon per-block accuracy gives p<sub>holm</sub> = "
        "0.1035 [37]). Practically, however, PLOTTED_LAYOUT (68.64% vs. 44.68%, Δ = +23.96) contributes +4.79 percentage points (51.1%) of the overall +9.38-point 5-class Macro-F1 gain; recomputing Macro-F1 across "
        "the four static classes alone shows a separate +5.74 percentage-point difference (83.47% vs. 77.73%, CI [+2.16, +8.90], p<sub>boot</sub> = 0.0027, subject to post-2021 land-cover change between the 2021 baseline and later Esri imagery fetches). Meanwhile, modern fine-tuned backbones, frozen Swin-Tiny, and fusions (79.0%–82.0%) are not statistically separated "
        "(p<sub>holm</sub> ≥ 0.5699)—note that with ±3-pt CIs, single-seed CV, and no training-seed variance in block resampling, non-significance "
        "does not establish equivalence—and ResNet-18 (75.1%) trails WC+CopDEM (−0.20, p<sub>holm</sub> = 1.0000).",
        body_style,
    ))

    t3_data = [
        [Paragraph("Comparison (Model A vs. Model B)", tbl_hdr_style), Paragraph("Pt ΔMF1 [95% Block CI]", tbl_hdr_style), Paragraph("p<sub>boot</sub>", tbl_hdr_style), Paragraph("p<sub>holm</sub>", tbl_hdr_style)],
        [Paragraph("Swin-Tiny (FT) vs. ExG+Grad (6-feat)", tbl_cell_left), Paragraph("+11.85 [+8.31, +15.98]", tbl_cell_style), Paragraph("&lt;0.0002", tbl_cell_style), Paragraph("<b>&lt;0.0018</b>", tbl_cell_style)],
        [Paragraph("Swin-Tiny (FT) vs. WorldCover (Linear)", tbl_cell_left), Paragraph("+9.38 [+5.83, +12.58]", tbl_cell_style), Paragraph("&lt;0.0002", tbl_cell_style), Paragraph("<b>&lt;0.0018</b>", tbl_cell_style)],
        [Paragraph("Swin-Tiny (FT) vs. WC+CopDEM (HGBT)", tbl_cell_left), Paragraph("+5.21 [+1.72, +8.47]", tbl_cell_style), Paragraph("0.0060", tbl_cell_style), Paragraph("<b>0.0360</b>", tbl_cell_style)],
        [Paragraph("Swin-Tiny (FT) vs. YOLOv8n-cls (FT, 25ep)", tbl_cell_left), Paragraph("+4.26 [+1.79, +6.83]", tbl_cell_style), Paragraph("0.0008", tbl_cell_style), Paragraph("<b>0.0056</b>", tbl_cell_style)],
        [Paragraph("Swin-Tiny (FT) vs. Frozen Swin-T Probe", tbl_cell_left), Paragraph("+1.54 [−1.08, +4.06]", tbl_cell_style), Paragraph("0.2536", tbl_cell_style), Paragraph("0.7607", tbl_cell_style)],
        [Paragraph("EfficientNet-B0 (FT) vs. Swin-Tiny (FT)", tbl_cell_left), Paragraph("+0.01 [−3.05, +3.07]", tbl_cell_style), Paragraph("0.9945", tbl_cell_style), Paragraph("1.0000", tbl_cell_style)],
        [Paragraph("Dual (Swin+ConvNeXt) vs. Swin-Tiny (FT)", tbl_cell_left), Paragraph("+1.06 [−0.31, +2.38]", tbl_cell_style), Paragraph("0.1246", tbl_cell_style), Paragraph("0.5699", tbl_cell_style)],
        [Paragraph("Swin-T (FT)+WC+DEM vs. Swin-Tiny (FT)", tbl_cell_left), Paragraph("+1.49 [−0.34, +3.57]", tbl_cell_style), Paragraph("0.1140", tbl_cell_style), Paragraph("0.5699", tbl_cell_style)],
        [Paragraph("ResNet-18 (FT) vs. WC+CopDEM (HGBT)", tbl_cell_left), Paragraph("−0.20 [−4.09, +3.19]", tbl_cell_style), Paragraph("0.8905", tbl_cell_style), Paragraph("1.0000", tbl_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE III. 120-Block Same-Metric ΔMF1 Bootstrap Family (k = 9 Contrasts, 10,000 Resamples)", table_title_style),
        make_table(t3_data, [104, 82, 32, 32], pad_lr=0.8, pad_tb=1.5),
        Paragraph("In each of 10,000 resamples, 120 blocks are sampled with replacement and ΔMF1 = MF1(A) − MF1(B) is recomputed on concatenated resampled tiles. Step-down Holm monotonicity assigns 1.0000 to rank-9 EffNet vs. Swin because rank-8 ResNet-18 vs. WC+DEM caps at 1.0000.", footnote_style),
    ]))

    story.append(Paragraph("C. 2×2 / 3-Way Label Isolation, Spatial Buffer &amp; Interior Audits", subsec_heading_style))
    story.append(Paragraph(
        "Tables IV and V separate the 2 × 2 Pass-1/Agreed cross-label evaluation on shared valid tiles (n = 1,125) from the 3-way "
        "Pass-1/Pass-2/Agreed matrix on dual-valid tiles (n = 1,124, excluding 1 Pass-2 skip). Unlike Table II's nested inner-fold C on full "
        "valid splits (where Frozen Swin-Tiny Pass-1 reaches 80.4% MF1 on n = 1,126), Tables IV and V fix C = 1.0 across linear and frozen models "
        "to hold regularization constant across label sets (giving 76.97% Pass-1 Spatial-CV on n = 1,124). Similarly, exact Frozen Swin-Tiny LORO "
        "yields 71.63% Agreed MF1 (matching Table X fixed-C per-class F1 mean) and ΔTrain = +13.06 on n = 1,125 (Table IV), versus 71.45% and "
        "ΔTrain = +13.13 when omitting the Pass-2 skip on n = 1,124 (Table V). In Table IV, matching protocols (Ag→Ag − P1→P1) show no "
        "significant gap (p<sub>holm</sub> ≥ 0.7295), though wide CIs (±3.7 to ±4.5 pts) preclude equivalence, whereas training alignment on "
        "Agreed targets (ΔTrain = Ag→Ag − P1→Ag) adds +4.49 to +5.43 MF1 points (p<sub>holm</sub> = 0.0012 in EfficientNet-B0, 0.0490 in "
        "DenseNet-121). In Table V, Agreed-trained models also outperform raw Pass-2 evaluation (Ag→Ag &gt; Ag→P2) and Pass-2-trained models "
        "evaluated on Agreed (+3.64 Spatial-CV and +5.10 LORO cleaning gains), supporting joint adjudication cleaning over copying raw Pass-2 "
        "labels; across the three individual fine-tuned backbones on n = 1,124, P1→Ag = 75.00–75.87, Ag→P2 = 77.02–77.58, and Ag→Ag = 80.29–80.52 "
        "(+2.94 to +3.39 over Ag→P2).",
        body_style,
    ))

    t4_data = [
        [Paragraph("Model (C=1.0 Probes)", t2_hdr_style), Paragraph("P1→P1", t2_hdr_style), Paragraph("P1→Ag", t2_hdr_style), Paragraph("Ag→Ag", t2_hdr_style), Paragraph("Ag−P1 [CI, pH]", t2_hdr_style), Paragraph("ΔTr [CI, pH]", t2_hdr_style)],
        [Paragraph("EffNet-B0 (FT SCV)", t2_cell_left), Paragraph("79.46", t2_cell_style), Paragraph("75.03", t2_cell_style), Paragraph("80.46", t2_cell_style), Paragraph("+1.00 [−2.7,+5.0], 1.0", t2_cell_style), Paragraph("<b>+5.43 [+2.5,+8.5], .001</b>", t2_cell_style)],
        [Paragraph("ConvNeXt-T (FT SCV)", t2_cell_left), Paragraph("80.25", t2_cell_style), Paragraph("75.59", t2_cell_style), Paragraph("80.22", t2_cell_style), Paragraph("−0.03 [−3.7,+4.0], 1.0", t2_cell_style), Paragraph("+4.63 [+0.9,+8.4], .057", t2_cell_style)],
        [Paragraph("Swin-Tiny (FT SCV)", t2_cell_left), Paragraph("81.12", t2_cell_style), Paragraph("75.90", t2_cell_style), Paragraph("80.44", t2_cell_style), Paragraph("−0.68 [−4.4,+3.3], 1.0", t2_cell_style), Paragraph("+4.54 [+0.9,+8.4], .057", t2_cell_style)],
        [Paragraph("DenseNet-121 (FT SCV)", t2_cell_left), Paragraph("78.90", t2_cell_style), Paragraph("74.51", t2_cell_style), Paragraph("79.00", t2_cell_style), Paragraph("+0.10 [−3.8,+4.4], 1.0", t2_cell_style), Paragraph("<b>+4.49 [+1.1,+8.1], .049</b>", t2_cell_style)],
        [Paragraph("YOLOv8n-cls (FT SCV)", t2_cell_left), Paragraph("76.50", t2_cell_style), Paragraph("71.09", t2_cell_style), Paragraph("76.17", t2_cell_style), Paragraph("−0.33 [−4.6,+4.0], 1.0", t2_cell_style), Paragraph("+5.08 [+0.8,+9.5], .057", t2_cell_style)],
        [Paragraph("ResNet-18 (FT SCV)", t2_cell_left), Paragraph("78.51", t2_cell_style), Paragraph("73.38", t2_cell_style), Paragraph("75.02", t2_cell_style), Paragraph("−3.49 [−7.7,+1.0], .73", t2_cell_style), Paragraph("+1.64 [−2.3,+5.5], .412", t2_cell_style)],
        [Paragraph("LORO: WC Lin (C=1)", t2_cell_left), Paragraph("64.11", t2_cell_style), Paragraph("63.63", t2_cell_style), Paragraph("69.34", t2_cell_style), Paragraph("+5.23", t2_cell_style), Paragraph("+5.71", t2_cell_style)],
        [Paragraph("LORO: ExG+Grad (C=1)", t2_cell_left), Paragraph("56.76", t2_cell_style), Paragraph("56.73", t2_cell_style), Paragraph("59.67", t2_cell_style), Paragraph("+2.91", t2_cell_style), Paragraph("+2.94", t2_cell_style)],
        [Paragraph("LORO: Frz Swin (C=1)", t2_cell_left), Paragraph("56.41", t2_cell_style), Paragraph("58.57", t2_cell_style), Paragraph("<b>71.63</b>", t2_cell_style), Paragraph("+15.22", t2_cell_style), Paragraph("<b>+13.06</b>", t2_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE IV. 2 × 2 Cross-Label Isolation Matrix on Shared P1 ∩ Ag Tiles (n = 1,125; MF1 %)", table_title_style),
        make_table(t4_data, [64, 22, 22, 22, 60, 60], pad_lr=0.4, pad_tb=1.4),
        Paragraph("Differences in sample size arise from excluding skipped tiles and requiring valid labels across compared sets; Tables IV–V fix C = 1.0 (unlike Table II's nested C). All columns match headers (P1 = Pass-1, Ag = Agreed; n = 1,125). Zero-Param WC on n = 1,125: TeP1 = 54.38 vs. TeAg = 61.68 (+7.30; 61.63 on n = 1,128 in Table VIII). CIs: 10,000 block resamples (k = 6 Holm).", footnote_style),
    ]))

    t5_data = [
        [Paragraph("Model (Fixed C = 1.0)", t2_hdr_style), Paragraph("P1→Ag", t2_hdr_style), Paragraph("P2→P2", t2_hdr_style), Paragraph("P2→Ag", t2_hdr_style), Paragraph("Ag→P2", t2_hdr_style), Paragraph("Ag→Ag", t2_hdr_style), Paragraph("Clean (Ag−P2→Ag)", t2_hdr_style)],
        [Paragraph("EffNet-B0 (FT SCV)", t2_cell_left), Paragraph("75.00", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("77.58", t2_cell_style), Paragraph("80.52", t2_cell_style), Paragraph("+2.94 vs Ag→P2", t2_cell_style)],
        [Paragraph("ConvNeXt-T (FT SCV)", t2_cell_left), Paragraph("75.56", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("77.35", t2_cell_style), Paragraph("80.29", t2_cell_style), Paragraph("+2.94 vs Ag→P2", t2_cell_style)],
        [Paragraph("Swin-Tiny (FT SCV)", t2_cell_left), Paragraph("75.87", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("77.02", t2_cell_style), Paragraph("80.41", t2_cell_style), Paragraph("+3.39 vs Ag→P2", t2_cell_style)],
        [Paragraph("Frz Swin-T (SCV)", t2_cell_left), Paragraph("72.22", t2_cell_style), Paragraph("71.77", t2_cell_style), Paragraph("74.46", t2_cell_style), Paragraph("75.53", t2_cell_style), Paragraph("<b>78.10</b>", t2_cell_style), Paragraph("<b>+3.64</b> (P1→P1 76.97)", t2_cell_style)],
        [Paragraph("Frz Swin-T (LORO)", t2_cell_left), Paragraph("58.32", t2_cell_style), Paragraph("62.28", t2_cell_style), Paragraph("66.35", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("<b>71.45</b>", t2_cell_style), Paragraph("<b>+5.10</b> (ΔTr +13.13)", t2_cell_style)],
        [Paragraph("WC Linear (LORO)", t2_cell_left), Paragraph("63.97", t2_cell_style), Paragraph("63.46", t2_cell_style), Paragraph("65.06", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("69.30", t2_cell_style), Paragraph("+4.24 (ΔTr +5.33)", t2_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE V. 3-Way P1 / P2 / Agreed Cleaning Check (n = 1,124 Dual-Valid Tiles; MF1 %)", table_title_style),
        make_table(t5_data, [62, 23, 23, 23, 23, 23, 73], pad_lr=0.4, pad_tb=1.4),
        Paragraph("Differences in sample size arise from excluding 1 Pass-2-skipped tile in dual-valid n = 1,124 (shifting Frozen Swin-T LORO Ag→Ag from 71.63% in Table IV to 71.45% here, and SCV Ag→Ag to 78.10% vs. 78.3% on n = 1,128 in Table VI). Table II Frozen Swin-T P1 (80.4%) uses n = 1,126 with nested C.", footnote_style),
    ]))

    story.append(Paragraph(
        "Tables VI and VII audit spatial proximity leakage on Agreed (n = 1,128). Under a 1.5 km exclusion buffer (Table VI) at matching fixed "
        "settings (C = 1.0; HGBT max_depth = 3), frozen probes and WC+CopDEM drop 4.4–6.8 MF1 points relative to unbuffered 2 km CV (78.30 → "
        "72.81, i.e., −5.5 pts for Frozen Swin-Tiny; 76.04 → 69.27, i.e., −6.8 pts unrounded for WC+CopDEM; and 6.0–7.2 pts relative to Table "
        "II's nested-C 2 km CV), corresponding to 3.6–5.5 points beyond 5-seed size-matched random-drop controls, whereas WorldCover Linear "
        "drops only −1.3 points (−0.8 beyond random-drop). Crucially, under buffering WC+CopDEM (69.3%) falls below WorldCover Linear (70.2%), "
        "and Frozen Swin-Tiny (72.8%) leads WorldCover Linear by only +2.6 points. Because fine-tuned backbones were not retrained buffered on "
        "CPU, their +9.38 unbuffered lead carries proximity optimism; in Table VII, Interior OOF tiles score 3.0–5.6 points lower than Border "
        "tiles (confounded by 12.5% vs. 7.5% wetland share).",
        body_style,
    ))

    t6_data = [
        [Paragraph("Model (C = 1.0 / HGBT d=3)", tbl_hdr_style), Paragraph("2km CV", tbl_hdr_style), Paragraph("5-Seed Drop", tbl_hdr_style), Paragraph("1.5km Buf", tbl_hdr_style), Paragraph("5.0km Blk", tbl_hdr_style)],
        [Paragraph("ExG+Grad (6-feat Linear)", tbl_cell_left), Paragraph("66.9", tbl_cell_style), Paragraph("66.4 ± 0.8", tbl_cell_style), Paragraph("62.2", tbl_cell_style), Paragraph("64.9", tbl_cell_style)],
        [Paragraph("ESA WorldCover 10m (Linear)", tbl_cell_left), Paragraph("71.5", tbl_cell_style), Paragraph("71.0 ± 0.5", tbl_cell_style), Paragraph("70.2", tbl_cell_style), Paragraph("71.8", tbl_cell_style)],
        [Paragraph("WorldCover + CopDEM (HGBT)", tbl_cell_left), Paragraph("76.0", tbl_cell_style), Paragraph("74.7 ± 1.1", tbl_cell_style), Paragraph("69.3", tbl_cell_style), Paragraph("73.0", tbl_cell_style)],
        [Paragraph("Frozen EfficientNet-B0 Probe", tbl_cell_left), Paragraph("76.8", tbl_cell_style), Paragraph("75.9 ± 1.1", tbl_cell_style), Paragraph("71.2", tbl_cell_style), Paragraph("75.2", tbl_cell_style)],
        [Paragraph("Frozen ConvNeXt-Tiny Probe", tbl_cell_left), Paragraph("76.0", tbl_cell_style), Paragraph("75.3 ± 1.2", tbl_cell_style), Paragraph("71.6", tbl_cell_style), Paragraph("73.9", tbl_cell_style)],
        [Paragraph("Frozen Swin-Tiny Probe", tbl_cell_left), Paragraph("78.3", tbl_cell_style), Paragraph("76.7 ± 1.1", tbl_cell_style), Paragraph("72.8", tbl_cell_style), Paragraph("75.0", tbl_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE VI. Spatial-CV 1.5 km Buffer &amp; 5.0 km Block Sensitivity (Agreed n = 1,128; MF1 %)", table_title_style),
        make_table(t6_data, [96, 32, 48, 37, 37], pad_lr=0.8, pad_tb=1.5),
        Paragraph("All columns use fixed settings (C = 1.0; HGBT max_depth = 3) on Agreed n = 1,128 (so 2km CV differs from Table II nested scores and n = 1,124 Frozen Swin-T 78.1% in Table V). 5-Seed Drop removes ~394.2 / 902 candidate training tiles randomly per fold. Drop vs. fixed 2 km CV is 4.4–6.8 pts (3.6–5.5 pts beyond random-drop; 6.0–7.2 pts vs. Table II nested 2 km CV) for frozen/WC+DEM models.", footnote_style),
    ]))

    t7_data = [
        [Paragraph("Fine-Tuned Model", tbl_hdr_style), Paragraph("Interior (≥ 1.0 km, n = 271)", tbl_hdr_style), Paragraph("Border (&lt; 1.0 km, n = 857)", tbl_hdr_style)],
        [Paragraph("EfficientNet-B0 (FT)", tbl_cell_left), Paragraph("76.17% [70.75, 81.30]", tbl_cell_style), Paragraph("81.80% [78.85, 84.39]", tbl_cell_style)],
        [Paragraph("Swin-Tiny (FT)", tbl_cell_left), Paragraph("76.80% [70.99, 81.30]", tbl_cell_style), Paragraph("81.49% [78.66, 84.06]", tbl_cell_style)],
        [Paragraph("Swin-Tiny (FT) + WC + DEM", tbl_cell_left), Paragraph("79.60% [74.82, 84.05]", tbl_cell_style), Paragraph("82.59% [79.85, 85.20]", tbl_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE VII. Fine-Tuned OOF Proximity Splits (Agreed MF1 % [95% CI])", table_title_style),
        make_table(t7_data, [82, 84, 84], pad_lr=0.8, pad_tb=1.5),
        Paragraph("Interior (WA = 12.5%, OP = 19.2%) and Border (WA = 7.5%, OP = 23.1%) subsets differ in class mix; thus this split comparison is descriptive and potentially confounded.", footnote_style),
    ]))

    story.append(Paragraph("D. Unseen-City LORO Transfer, Water-Region Confusion &amp; External Audit", subsec_heading_style))
    story.append(Paragraph(
        "Tables VIII–X and Fig. 3 report unseen-city LORO transfer across our six targeted corridors (not a statewide prevalence sample). In Table "
        "VIII, Ag MF1 is pooled across all 1,128 concatenated held-out predictions, whereas Reg Mean±SD averages the six regional Macro-F1 scores "
        "equally (over y_true ∪ y_pred per region). To equalize denominators where Tirupati contains 0 true water tiles, Table VIII also reports "
        "Fix5 Mean (fixed 5-class Macro-F1 with zero_division = 0): Swin-T Frz + WC + DEM shifts from 66.40% (union) to 63.84% (Tirupati 76.7 → "
        "61.3) and WorldCover Linear shifts from 64.30% to 62.48% (54.8 → 43.8), while ConvNeXt-T Frz + WC + DEM (65.83%), Frozen ConvNeXt-T "
        "(65.15%), and Frozen Swin-T (64.47%) remain unchanged. ConvNeXt-Tiny (3s FT) obtains 77.25% pooled MF1 (69.59 ± 7.33% union mean), though "
        "wide SDs across 6 regions preclude claiming superiority; unlike Table II's single-seed spatial CV, Table VIII pairs 3-seed FT LORO runs with deterministic/single-run probes. Across learned CV-tuned Agreed LORO models with archived predictions, PLOTTED_LAYOUT "
        "stays modest (40.1%–59.7% F1, vs. 4.7% zero-parameter rule and 48.6% fixed C = 1.0 Frozen Swin-T in Table X). Table IX gives regional "
        "counts and Frozen Swin-T water confusion (n = 1,125): under Pass-1, holding out Eluru_Kolleru (46/80 Pass-1 water tiles) collapses coastal "
        "recall (Eluru 3/46, Rajahmundry 3/23, Visakhapatnam 3/10) and raises inland FPs (Vja 9), yielding 16.5% water F1 vs. 75.7% on Agreed. Table XI "
        "summarizes unanimous consensus (n = 834), Pass-2 match (n = 1,124), balanced independent-rater audit (n = 250; Dual = 0.50/0.50 average of "
        "Swin-T + ConvNeXt-T; Agreed labels match the external rater 209/250 = 83.60% vs. Dual model predictions 212/250 = 84.80%, without establishing a human-performance ceiling), and CPU latency.",
        body_style,
    ))

    t7_data = [
        [Paragraph("Model (LORO)", t2_hdr_style), Paragraph("P1 MF1", t2_hdr_style), Paragraph("Ag MF1", t2_hdr_style), Paragraph("Ag Acc", t2_hdr_style), Paragraph("Reg Mean±SD", t2_hdr_style), Paragraph("Fix5", t2_hdr_style), Paragraph("Ag PL", t2_hdr_style)],
        [Paragraph("<b>ConvNeXt-Tiny (3s FT)</b>", t2_cell_left), Paragraph("65.7±1.3", t2_cell_style), Paragraph("<b>77.25±.53</b>", t2_cell_style), Paragraph("<b>78.2±.9</b>", t2_cell_style), Paragraph("<b>69.59±7.33</b>", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style)],
        [Paragraph("EfficientNet-B0 (3s FT)", t2_cell_left), Paragraph("<b>67.6±3.7</b>", t2_cell_style), Paragraph("74.12±1.6", t2_cell_style), Paragraph("75.7±1.3", t2_cell_style), Paragraph("68.17±5.32", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style)],
        [Paragraph("Swin-Tiny (3s FT)", t2_cell_left), Paragraph("64.0±1.4", t2_cell_style), Paragraph("73.70±2.9", t2_cell_style), Paragraph("77.4±1.8", t2_cell_style), Paragraph("69.20±7.31", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style)],
        [Paragraph("ConvNeXt-T Frz+WC+DEM*", t2_cell_left), Paragraph("—", t2_cell_style), Paragraph("73.64", t2_cell_style), Paragraph("76.33", t2_cell_style), Paragraph("65.83±9.09", t2_cell_style), Paragraph("<b>65.83</b>", t2_cell_style), Paragraph("57.5", t2_cell_style)],
        [Paragraph("Frozen ConvNeXt-T Probe*", t2_cell_left), Paragraph("58.49", t2_cell_style), Paragraph("72.51", t2_cell_style), Paragraph("75.53", t2_cell_style), Paragraph("65.15±8.16", t2_cell_style), Paragraph("65.15", t2_cell_style), Paragraph("55.6", t2_cell_style)],
        [Paragraph("Frozen Swin-Tiny Probe*", t2_cell_left), Paragraph("59.60", t2_cell_style), Paragraph("72.19", t2_cell_style), Paragraph("74.82", t2_cell_style), Paragraph("64.47±10.35", t2_cell_style), Paragraph("64.47", t2_cell_style), Paragraph("52.2", t2_cell_style)],
        [Paragraph("Swin-T Frz+WC+DEM*", t2_cell_left), Paragraph("—", t2_cell_style), Paragraph("70.54", t2_cell_style), Paragraph("73.94", t2_cell_style), Paragraph("66.40±12.53", t2_cell_style), Paragraph("63.84", t2_cell_style), Paragraph("50.9", t2_cell_style)],
        [Paragraph("ESA WorldCover (Linear)*", t2_cell_left), Paragraph("63.18", t2_cell_style), Paragraph("69.80", t2_cell_style), Paragraph("71.72", t2_cell_style), Paragraph("64.30±8.18", t2_cell_style), Paragraph("62.48", t2_cell_style), Paragraph("40.1", t2_cell_style)],
        [Paragraph("Frozen EffNet-B0 Probe*", t2_cell_left), Paragraph("—", t2_cell_style), Paragraph("68.11", t2_cell_style), Paragraph("71.81", t2_cell_style), Paragraph("60.58±11.83", t2_cell_style), Paragraph("60.58", t2_cell_style), Paragraph("<b>59.7</b>", t2_cell_style)],
        [Paragraph("Frozen ResNet-18 Probe*", t2_cell_left), Paragraph("—", t2_cell_style), Paragraph("64.77", t2_cell_style), Paragraph("68.71", t2_cell_style), Paragraph("57.83±5.38", t2_cell_style), Paragraph("57.83", t2_cell_style), Paragraph("51.7", t2_cell_style)],
        [Paragraph("Zero-Param WC Rule*", t2_cell_left), Paragraph("54.38", t2_cell_style), Paragraph("61.63", t2_cell_style), Paragraph("69.59†", t2_cell_style), Paragraph("58.54±4.17", t2_cell_style), Paragraph("56.61", t2_cell_style), Paragraph("4.7", t2_cell_style)],
        [Paragraph("ExG+Grad (Linear)*", t2_cell_left), Paragraph("55.42", t2_cell_style), Paragraph("58.39", t2_cell_style), Paragraph("61.35", t2_cell_style), Paragraph("49.46±16.70", t2_cell_style), Paragraph("47.25", t2_cell_style), Paragraph("53.4", t2_cell_style)],
        [Paragraph("Spectral+Edge (Linear)*", t2_cell_left), Paragraph("61.24", t2_cell_style), Paragraph("57.04", t2_cell_style), Paragraph("66.05", t2_cell_style), Paragraph("48.44±10.34", t2_cell_style), Paragraph("48.44", t2_cell_style), Paragraph("53.0", t2_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE VIII. 6-Region Unseen-City LORO CV: All Restored Models (Agreed n = 1,128, %)", table_title_style),
        make_table(t7_data, [68, 26, 29, 25, 48, 26, 28], pad_lr=0.35, pad_tb=1.4),
        Paragraph("Ag MF1 pools all 1,128 OOF tiles; Reg Mean±SD averages 6 regions over y_true ∪ y_pred; Fix5 averages over fixed 5 classes (zero_division=0). Zero-Param WC: 61.63% on n = 1,128 (vs. 61.68% on n = 1,125 in Table IV). Dashed (—): 3s FT per-class/per-tile LORO unarchived. †785/1,128 = 69.59% Acc.", footnote_style),
    ]))

    t9_data = [
        [Paragraph("Corridor (Total)", t2_hdr_style), Paragraph("WATER P1/P2/Ag", t2_hdr_style), Paragraph("PLOT P1/P2/Ag", t2_hdr_style), Paragraph("P1 WA TP/FN/FP", t2_hdr_style), Paragraph("Ag WA TP/FN/FP", t2_hdr_style)],
        [Paragraph("Eluru_Kolleru (109)", t2_cell_left), Paragraph("<b>46/41/46</b>", t2_cell_style), Paragraph("2/2/2", t2_cell_style), Paragraph("3/43/1", t2_cell_style), Paragraph("<b>35/11/3</b>", t2_cell_style)],
        [Paragraph("Visakhapatnam (243)", t2_cell_left), Paragraph("<b>10/21/20</b>", t2_cell_style), Paragraph("48/42/39", t2_cell_style), Paragraph("3/7/6", t2_cell_style), Paragraph("<b>11/9/1</b>", t2_cell_style)],
        [Paragraph("Rajahmundry_Kak (164)", t2_cell_left), Paragraph("23/27/26", t2_cell_style), Paragraph("20/8/13", t2_cell_style), Paragraph("3/20/0", t2_cell_style), Paragraph("<b>18/7/1</b>", t2_cell_style)],
        [Paragraph("Vja_Amr_Gnt (380)", t2_cell_left), Paragraph("0/2/2", t2_cell_style), Paragraph("166/120/121", t2_cell_style), Paragraph("0/0/9", t2_cell_style), Paragraph("0/2/7", t2_cell_style)],
        [Paragraph("Kurnool (100)", t2_cell_left), Paragraph("1/2/4", t2_cell_style), Paragraph("16/11/9", t2_cell_style), Paragraph("0/1/4", t2_cell_style), Paragraph("3/1/0", t2_cell_style)],
        [Paragraph("Tirupati (136)", t2_cell_left), Paragraph("0/0/0", t2_cell_style), Paragraph("56/17/21", t2_cell_style), Paragraph("0/0/0", t2_cell_style), Paragraph("0/0/1", t2_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE IX. Regional Counts &amp; Frozen Swin-T (C = 1.0) LORO Water Confusion (n = 1,125)", table_title_style),
        make_table(t9_data, [72, 46, 48, 42, 42], pad_lr=0.45, pad_tb=1.4),
        Paragraph("TP/FN/FP on n = 1,125 shared tiles matching Table IV/X fixed C = 1.0 (P1 WA F1 = 16.5%, Ag WA F1 = 75.7%; 1 Ag water tile in Rajahmundry was skipped in P1).", footnote_style),
    ]))

    t10_data = [
        [Paragraph("Frozen Swin-Tiny LORO Protocol", tbl_hdr_style), Paragraph("OP", tbl_hdr_style), Paragraph("PL", tbl_hdr_style), Paragraph("SP", tbl_hdr_style), Paragraph("DE", tbl_hdr_style), Paragraph("WA", tbl_hdr_style)],
        [Paragraph("Pass-1 Labels (fixed C = 1.0, n=1,125)", tbl_cell_left), Paragraph("66.0", tbl_cell_style), Paragraph("61.9", tbl_cell_style), Paragraph("54.2", tbl_cell_style), Paragraph("83.5", tbl_cell_style), Paragraph("16.5", tbl_cell_style)],
        [Paragraph("Pass-1 Labels (CV-tuned C, n=1,126)", tbl_cell_left), Paragraph("66.4", tbl_cell_style), Paragraph("64.6", tbl_cell_style), Paragraph("59.9", tbl_cell_style), Paragraph("85.7", tbl_cell_style), Paragraph("21.4", tbl_cell_style)],
        [Paragraph("Agreed Labels (fixed C = 1.0, n=1,125)", tbl_cell_left), Paragraph("76.8", tbl_cell_style), Paragraph("48.6", tbl_cell_style), Paragraph("65.8", tbl_cell_style), Paragraph("91.2", tbl_cell_style), Paragraph("<b>75.7</b>", tbl_cell_style)],
        [Paragraph("Agreed Labels (CV-tuned C, n=1,128)", tbl_cell_left), Paragraph("77.6", tbl_cell_style), Paragraph("52.2", tbl_cell_style), Paragraph("64.0", tbl_cell_style), Paragraph("90.7", tbl_cell_style), Paragraph("<b>76.6</b>", tbl_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE X. Frozen Swin-Tiny LORO Per-Class F1 (%): Pass-1 vs. Agreed", table_title_style),
        make_table(t10_data, [120, 26, 26, 26, 26, 26], pad_lr=0.5, pad_tb=1.4),
        Paragraph("Unrounded Agreed C = 1.0 F1s (76.84, 48.65, 65.77, 91.19, 75.71) average to 71.63%, matching Table IV (rounded 1-decimal entries sum/5 to 71.62%); n = 1,124 yields 71.45% (Table V).", footnote_style),
    ]))

    t11_data = [
        [Paragraph("Model", t2_hdr_style), Paragraph("Cons Ac/MF1", t2_hdr_style), Paragraph("A2", t2_hdr_style), Paragraph("Ext Ac/MF1", t2_hdr_style), Paragraph("MCC/PL", t2_hdr_style), Paragraph("CPU ms", t2_hdr_style)],
        [Paragraph("ExG+Grad (6)", t2_cell_left), Paragraph("77.34/74.63", t2_cell_style), Paragraph("66.1", t2_cell_style), Paragraph("70.4/70.4", t2_cell_style), Paragraph(".630/60.9", t2_cell_style), Paragraph("&lt; 2", t2_cell_style)],
        [Paragraph("WorldCover Lin.", t2_cell_left), Paragraph("79.26/77.87", t2_cell_style), Paragraph("69.0", t2_cell_style), Paragraph("72.0/71.8", t2_cell_style), Paragraph(".653/54.7", t2_cell_style), Paragraph("N/A†", t2_cell_style)],
        [Paragraph("Frozen Swin-T", t2_cell_left), Paragraph("86.09/85.23", t2_cell_style), Paragraph("72.3", t2_cell_style), Paragraph("81.2/81.1", t2_cell_style), Paragraph(".768/73.5", t2_cell_style), Paragraph("297.3*", t2_cell_style)],
        [Paragraph("<b>EffNet-B0 (FT)</b>", t2_cell_left), Paragraph("86.81/85.45", t2_cell_style), Paragraph("72.9", t2_cell_style), Paragraph("80.0/79.7", t2_cell_style), Paragraph(".752/75.2", t2_cell_style), Paragraph("<b>71.4±7.8</b>", t2_cell_style)],
        [Paragraph("ConvNeXt-T (FT)", t2_cell_left), Paragraph("86.21/85.22", t2_cell_style), Paragraph("71.9", t2_cell_style), Paragraph("81.6/81.6", t2_cell_style), Paragraph(".771/76.5", t2_cell_style), Paragraph("152.2±10", t2_cell_style)],
        [Paragraph("Swin-Tiny (FT)", t2_cell_left), Paragraph("87.89/86.74", t2_cell_style), Paragraph("<b>73.5</b>", t2_cell_style), Paragraph("83.2/83.1", t2_cell_style), Paragraph(".794/82.1", t2_cell_style), Paragraph("297.3±21", t2_cell_style)],
        [Paragraph("Swin+WC+DEM", t2_cell_left), Paragraph("—", t2_cell_style), Paragraph("—", t2_cell_style), Paragraph("82.4/82.2", t2_cell_style), Paragraph(".783/76.2", t2_cell_style), Paragraph("—", t2_cell_style)],
        [Paragraph("<b>Dual (Sw+Cnx)</b>", t2_cell_left), Paragraph("<b>88.61/87.67</b>", t2_cell_style), Paragraph("73.2", t2_cell_style), Paragraph("<b>84.8/84.7</b>", t2_cell_style), Paragraph("<b>.812/82.6</b>", t2_cell_style), Paragraph("~449.5", t2_cell_style)],
    ]
    story.append(KeepTogether([
        Paragraph("TABLE XI. Consensus (n = 834), Pass-2 Match, External Audit (n = 250) &amp; CPU ms", table_title_style),
        make_table(t11_data, [62, 44, 24, 40, 40, 40], pad_lr=0.45, pad_tb=1.4),
        Paragraph("Dual (Sw+Cnx): 0.50/0.50 average of Swin-T &amp; ConvNeXt-T; Cons: agreed on n=834 unanimous subset (P1-trained); A2: Annotator 2 match (n=1,124, P1-trained); Ext &amp; MCC/PL: balanced 50-per-class independent-rater agreement (n=250, Agreed-trained; non-statewide: Agreed labels match external rater 209/250 = 83.60%, Dual model matches external rater 212/250 = 84.80%); CPU ms: 10 threads, Core 5 120U. *Shares Swin CPU. †Pre-extracted 10 m COG fractions (CNN latency N/A).", footnote_style),
    ]))

    fig3_path = r"c:\Users\HP\Desktop\mypro\land verification\doc\images\fig_v2_confusion_loro.png"
    if os.path.exists(fig3_path):
        story.append(KeepTogether([
            Image(fig3_path, width=246, height=96),
            Paragraph("Fig. 3. (a) Swin-T+WC+DEM row-normalized (true-class recall) Agreed OOF confusion matrix (n = 1,128) and (b) 6-Region Agreed LORO Macro-F1 (3-seed mean ± SD).", caption_style),
        ]))

    # SECTION VI
    story.append(Paragraph("VI. DISCUSSION, PROTOTYPE INTEGRATION &amp; LIMITATIONS", sec_heading_style))
    story.append(Paragraph("A. Practical Interpretation of Benchmark Findings", subsec_heading_style))
    story.append(Paragraph(
        "Three practical conclusions emerge from Sections III–V. First, statistically significant gains over 2021 WorldCover (+9.38 percentage points) depend "
        "heavily on newly graded PLOTTED_LAYOUT subdivisions (+4.79 percentage points, 51.1% of the 5-class gain; +5.74 percentage points on four static "
        "classes alone), and modern backbones plateau near 79%–82% unbuffered MF1; moreover, under 1.5 km buffering WorldCover+CopDEM (69.3%) drops 0.9 percentage points below "
        "WorldCover Linear (70.2%) and Frozen Swin-Tiny (72.8%) leads WorldCover Linear by only +2.6 percentage points. Second, separating Pass-1, Pass-2, and Agreed "
        "evaluations shows that explicit boundary rules and 295-tile conflict resolution matter at least as much as architecture choice. Third, "
        "unseen-city PLOTTED_LAYOUT F1 stays modest for learned models (40.1%–59.7%, vs. 4.7% zero-parameter rule), indicating that regional dirt-road textures require multi-city training "
        "diversity and higher-resolution representations.",
        body_style,
    ))
    story.append(Paragraph("B. Engineering Integration Note (Unvalidated Screening Prototype)", subsec_heading_style))
    story.append(Paragraph(
        "As a non-evaluated engineering deployment, we serve Fold-0 validation-selected Agreed EfficientNet-B0 "
        "(<i>python_ml/landuse_v2_agreed_5cls.pth</i>; Table II pooled OOF ECE = 0.0413, Brier = 0.2750) inside our AI Insight web prototype. "
        "EfficientNet-B0 achieves approximately 4.2× faster CPU inference than Swin-Tiny under the tested configuration (71.4 ± 7.8 ms vs. 297.3 ± 20.6 ms on Intel Core 5 120U, torch_threads = 10, 224 × 224). Tile "
        "ingestion requests satellite imagery (<i>maptype=satellite</i> with Esri fallback, refusing rendered OSM road-map tiles in <i>main.py</i>). "
        "The rule-based screening score excludes CNN outputs cleanly, displaying class probabilities solely as contextual risk flags; downstream deed "
        "matching and hydrologic overlays remain unvalidated against ground-truth field outcomes.",
        body_style,
    ))
    story.append(Paragraph("C. Methodological Limitations", subsec_heading_style))
    story.append(Paragraph(
        "(1) <i>Unbuffered Fine-Tuned Headline CV &amp; Fold-1 LR Selection:</i> Headline fine-tuned spatial-CV scores (75.1%–82.0%) are historical unbuffered results affected by Fold 1–4 hyperparameter-tuning leakage "
        "(Fold 0 deployed weights remained unleaked) and must not be read as leakage-free performance; unbuffered CV, 1.5 km buffered CV (frozen/WC+DEM dropping 4.4–6.8 pts vs. fixed 2 km CV; 3.6–5.5 pts beyond random-drop controls), 5.0 km blocks, and unseen-region LORO remain distinct evaluation regimes. (2) <i>Label Independence &amp; Single-Rater External Audit:</i> Finalized "
        "Table I thresholds followed Pass-2 (91.61% Agreed–Pass-2 match) with no external ground-truth cadastral survey, authors acted as "
        "adjudicators, and focal PLOTTED_LAYOUT has κ = 0.5185; in the balanced 250-tile audit, Agreed labels match the external rater on 209/250 = 83.60% while Dual model predictions match on 212/250 = 84.80%, and agreement with one external rater does not establish statewide accuracy or a strict human-performance ceiling. (3) <i>Temporal Baseline Mismatch &amp; Resolution:</i> 2021 WorldCover provides a fixed historical baseline while Esri World Imagery tiles "
        "(fetched through December 2026 where logged) have unrecorded, tile-varying acquisition dates at 10 m vs. sub-meter resolution without PLOTTED_LAYOUT, Dynamic World [16] / Open Buildings [14] remain unbenchmarked, "
        "and 224 px resizing omits remote-sensing SSL backbones [18], [19]. (4) <i>Single-seed Spatial CV vs. 3-Seed LORO &amp; Scope:</i> Table II spatial CV uses single-seed runs (so block bootstrap omits training-seed variance), whereas Table VIII pairs 3-seed FT LORO means with deterministic/single-run probes across small regional sample sizes.",
        body_style,
    ))

    # SECTION VII
    story.append(Paragraph("VII. ETHICS STATEMENT &amp; DATA AVAILABILITY", sec_heading_style))
    story.append(Paragraph(
        "All satellite tiles depict public overhead morphology without personally identifiable ground-level imagery or private cadastral owner records. "
        "Satellite pixels remain governed by Esri World Imagery terms of use, which restrict redistribution and evolve across imagery refreshes; "
        "accordingly, we release classification code, spatial block definitions, anonymized coordinates, fetch dates, zoom-18 tile (x, y) coordinates, "
        "Agreed/external label manifests, frozen embedding caches, OOF/LORO predictions, and checkpoints in the repository audit bundle (https://github.com/chmounikaxyz-ui/land-verification/tree/main/reviewer_audit_bundle) without redistributing raw "
        "proprietary imagery tiles, and recommend logging Esri Wayback release tags and pixel checksums in future collections.",
        body_style,
    ))

    # SECTION VIII
    story.append(Paragraph("VIII. CONCLUSION", sec_heading_style))
    story.append(Paragraph(
        "Curating 1,132 5-class AP tiles across six corridors with dual annotation (κ = 0.6672; 837 unanimous consensus of 834 dual-valid + 3 mutual skips) and joint adjudication of all 295 conflicts "
        "(290 disagreements + 5 single skips) into 1,128 Agreed labels, a balanced external audit (n = 250, κ = 0.7950), and separate spatial/LORO audits yields a reproducible regional "
        "benchmark. Under historical unbuffered single-seed CV (subject to proximity optimism and Fold 1–4 tuning leakage, not leakage-free), Swin-Tiny outperforms handcrafted ExG+Grad (+11.85 percentage points), 2021 WorldCover (+9.38 percentage points, 51.1% from unrepresented "
        "PLOTTED_LAYOUT), WC+CopDEM (+5.21 percentage points), and default YOLOv8n-cls (+4.26 percentage points), while modern neural/fusion models (79.0%–82.0%) are not statistically "
        "separated. Kept distinct from unbuffered CV, 1.5 km buffering shrinks Frozen Swin-Tiny's lead over WorldCover Linear to +2.6 percentage points and drops WorldCover+CopDEM (69.3%) 0.9 percentage points below WorldCover Linear (70.2%); under 3-seed/probe LORO, unseen-city transfer stays "
        "modest (ConvNeXt-Tiny 69.6% vs. WorldCover 64.3% region mean; learned plotted-layout F1 40.1%–59.7% vs. 4.7% zero-parameter rule), and EfficientNet-B0 executes in 71.4 ms on CPU under tested settings.",
        body_style,
    ))

    story.append(Paragraph("ACKNOWLEDGMENT", sec_heading_style))
    story.append(Paragraph(
        "The authors thank the non-author external auditor who blindly labeled the 250 masked verification tiles, and NRI Institute of Technology for "
        "institutional computing support.",
        body_style,
    ))

    refs = [
        '[1] P. Helber, B. Bischke, A. Dengel, and D. Borth, "EuroSAT: A novel dataset and deep learning benchmark for land use and land cover classification," <i>IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens.</i>, vol. 12, no. 7, pp. 2217–2226, Jul. 2019, doi: 10.1109/JSTARS.2019.2918242.',
        '[2] G. Sumbul, M. Charfuelan, B. Demir, and V. Markl, "BigEarthNet: A large-scale benchmark archive for remote sensing image understanding," in <i>Proc. IEEE IGARSS</i>, Jul. 2019, pp. 5901–5904, doi: 10.1109/IGARSS.2019.8900532.',
        '[3] D. Zanaga et al., <i>ESA WorldCover 10 m 2021 v200</i>, Zenodo, Oct. 2022, doi: 10.5281/zenodo.7254221.',
        '[4] K. Deininger and A. Goyal, "Going digital: Credit effects of land registry computerization in India," <i>J. Dev. Econ.</i>, vol. 99, no. 2, pp. 236–243, Nov. 2012, doi: 10.1016/j.jdeveco.2012.02.007.',
        '[5] European Space Agency, <i>Copernicus Global Digital Elevation Model (GLO-30)</i>, OpenTopography, 2024, doi: 10.5069/G9028PQB.',
        '[6] G.-S. Xia et al., "AID: A benchmark data set for performance evaluation of aerial scene classification," <i>IEEE Trans. Geosci. Remote Sens.</i>, vol. 55, no. 7, pp. 3965–3981, Jul. 2017, doi: 10.1109/TGRS.2017.2685945.',
        '[7] G. Cheng, J. Han, and X. Lu, "Remote sensing image scene classification: Benchmark and state of the art," <i>Proc. IEEE</i>, vol. 105, no. 10, pp. 1865–1883, Oct. 2017, doi: 10.1109/JPROC.2017.2675998.',
        '[8] G. Christie, N. Fendley, J. Wilson, and R. Mukherjee, "Functional map of the world," in <i>Proc. IEEE/CVF CVPR</i>, Jun. 2018, pp. 6172–6180, doi: 10.1109/CVPR.2018.00646.',
        '[9] B. Fetai, M. Racic, and A. Lisec, "Deep learning for detection of visible land boundaries from UAV imagery," <i>Remote Sens.</i>, vol. 13, no. 11, Art. no. 2077, May 2021, doi: 10.3390/rs13112077.',
        '[10] S. Crommelinck, M. Koeva, M. Y. Yang, and G. Vosselman, "Application of deep learning for delineation of visible cadastral boundaries from remote sensing imagery," <i>Remote Sens.</i>, vol. 11, no. 21, Art. no. 2505, Oct. 2019, doi: 10.3390/rs11212505.',
        '[11] M. T. Metaferia, R. M. Bennett, B. K. Alemie, and M. Koeva, "Furthering automatic feature extraction for fit-for-purpose cadastral updating," <i>Remote Sens.</i>, vol. 15, no. 17, Art. no. 4155, Aug. 2023, doi: 10.3390/rs15174155.',
        '[12] R. Hong et al., "Development of a parcel-level land boundary extraction algorithm for aerial imagery of regularly arranged agricultural areas," <i>Remote Sens.</i>, vol. 13, no. 6, Art. no. 1167, Mar. 2021, doi: 10.3390/rs13061167.',
        '[13] Z. Song et al., "Building footprint extraction from aerial images using an edge-aware YOLO-v8 network," <i>Int. Arch. Photogramm. Remote Sens. Spatial Inf. Sci.</i>, vol. XLVIII-1-2024, pp. 605–611, May 2024, doi: 10.5194/isprs-archives-XLVIII-1-2024-605-2024.',
        '[14] W. Sirko et al., "Continental-scale building detection from high resolution satellite imagery," <i>arXiv:2107.12283</i>, Jul. 2021, doi: 10.48550/arXiv.2107.12283.',
        '[15] National Remote Sensing Centre (NRSC/ISRO), <i>Natural Resource Census – Land Use / Land Cover Analysis – Third Cycle: Technical Document on Land Use / Land Cover Database for Dissemination through Bhuvan</i>, Tech. Rep. NRSC-RSA-LRUMG-JUN-2019-TR-1320-V1.0, Hyderabad, Jun. 2019.',
        '[16] C. F. Brown et al., "Dynamic World, Near real-time global 10 m land use land cover mapping," <i>Sci. Data</i>, vol. 9, Art. no. 251, Jun. 2022, doi: 10.1038/s41597-022-01307-4.',
        '[17] D. R. Roberts et al., "Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure," <i>Ecography</i>, vol. 40, no. 8, pp. 913–929, Aug. 2017, doi: 10.1111/ecog.02881.',
        '[18] Y. Cong et al., "SatMAE: Pre-training transformers for temporal and multi-spectral satellite imagery," in <i>Adv. Neural Inf. Process. Syst.</i>, vol. 35, Dec. 2022.',
        '[19] J. Jakubik et al., "Foundation models for generalist geospatial artificial intelligence," <i>arXiv:2310.18660</i>, Oct. 2023, doi: 10.48550/arXiv.2310.18660.',
        '[20] D. M. Woebbecke, G. E. Meyer, K. Von Bargen, and D. A. Mortensen, "Color indices for weed identification under various soil, residue, and lighting conditions," <i>Trans. ASAE</i>, vol. 38, no. 1, pp. 259–269, Jan. 1995, doi: 10.13031/2013.27838.',
        '[21] K. He, X. Zhang, S. Ren, and J. Sun, "Deep residual learning for image recognition," in <i>Proc. IEEE CVPR</i>, Jun. 2016, pp. 770–778, doi: 10.1109/CVPR.2016.90.',
        '[22] G. Huang, Z. Liu, L. van der Maaten, and K. Q. Weinberger, "Densely connected convolutional networks," in <i>Proc. IEEE CVPR</i>, Jul. 2017, pp. 4700–4708, doi: 10.1109/CVPR.2017.243.',
        '[23] M. Tan and Q. V. Le, "EfficientNet: Rethinking model scaling for convolutional neural networks," in <i>Proc. ICML</i> (PMLR, vol. 97), Jun. 2019, pp. 6105–6114.',
        '[24] J. Redmon, S. Divvala, R. Girshick, and A. Farhadi, "You Only Look Once: Unified, real-time object detection," in <i>Proc. IEEE CVPR</i>, Jun. 2016, pp. 779–788, doi: 10.1109/CVPR.2016.91.',
        '[25] G. Jocher, A. Chaurasia, and J. Qiu, <i>Ultralytics YOLOv8</i>, v8.0.0, Software, Jan. 2023. [Online]. Available: https://github.com/ultralytics/ultralytics',
        '[26] Z. Liu et al., "Swin Transformer: Hierarchical Vision Transformer using Shifted Windows," in <i>Proc. IEEE/CVF ICCV</i>, Oct. 2021, pp. 9992–10002, doi: 10.1109/ICCV48922.2021.00986.',
        '[27] Z. Liu et al., "A ConvNet for the 2020s," in <i>Proc. IEEE/CVF CVPR</i>, Jun. 2022, pp. 11966–11976, doi: 10.1109/CVPR52688.2022.01167.',
        '[28] I. Loshchilov and F. Hutter, "Decoupled weight decay regularization," in <i>Proc. ICLR</i>, May 2019, doi: 10.48550/arXiv.1711.05101.',
        '[29] A. Paszke et al., "PyTorch: An imperative style, high-performance deep learning library," in <i>Adv. Neural Inf. Process. Syst.</i>, vol. 32, Dec. 2019, pp. 8024–8035, doi: 10.48550/arXiv.1912.01703, and PyTorch <i>CosineAnnealingLR</i> Documentation (torch.optim.lr_scheduler).',
        '[30] I. Loshchilov and F. Hutter, "SGDR: Stochastic gradient descent with warm restarts," in <i>Proc. ICLR</i>, Apr. 2017, doi: 10.48550/arXiv.1608.03983.',
        '[31] J. Cohen, "A coefficient of agreement for nominal scales," <i>Educ. Psychol. Meas.</i>, vol. 20, no. 1, pp. 37–46, Apr. 1960, doi: 10.1177/001316446002000104.',
        '[32] J. Cohen, "Weighted kappa: Nominal scale agreement provision for scaled disagreement or partial credit," <i>Psychol. Bull.</i>, vol. 70, no. 4, pp. 213–220, Oct. 1968, doi: 10.1037/h0026256.',
        '[33] B. W. Matthews, "Comparison of the predicted and observed secondary structure of T4 phage lysozyme," <i>Biochim. Biophys. Acta (BBA) - Protein Struct.</i>, vol. 405, no. 2, pp. 442–451, Oct. 1975, doi: 10.1016/0005-2795(75)90109-9.',
        '[34] F. Pedregosa et al., "Scikit-learn: Machine learning in Python," <i>J. Mach. Learn. Res.</i>, vol. 12, pp. 2825–2830, Oct. 2011.',
        '[35] C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, "On calibration of modern neural networks," in <i>Proc. ICML</i> (PMLR, vol. 70), Aug. 2017, pp. 1321–1330, doi: 10.48550/arXiv.1706.04599.',
        '[36] S. Holm, "A simple sequentially rejective multiple test procedure," <i>Scand. J. Stat.</i>, vol. 6, no. 2, pp. 65–70, 1979, doi: 10.2307/4615733.',
        '[37] F. Wilcoxon, "Individual comparisons by ranking methods," <i>Biometrics Bull.</i>, vol. 1, no. 6, pp. 80–83, Dec. 1945, doi: 10.2307/3001968.',
        '[38] H. R. Künsch, "The jackknife and the bootstrap for general stationary observations," <i>Ann. Stat.</i>, vol. 17, no. 3, pp. 1217–1261, Sep. 1989, doi: 10.1214/aos/1176347265.',
        '[39] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," <i>Psychometrika</i>, vol. 12, no. 2, pp. 153–157, Jun. 1947, doi: 10.1007/BF02295996.',
    ]
    story.append(KeepTogether([Paragraph("REFERENCES", sec_heading_style), Paragraph(refs[0], ref_style)]))
    for ref in refs[1:]:
        story.append(Paragraph(ref, ref_style))

    doc.build(story)
    print(f"PDF generated successfully at {pdf_path}")
    for dest in (root_pdf_path, root_my_paper_path, doc_my_paper_path):
        try:
            shutil.copy2(pdf_path, dest)
            print(f"Successfully copied to: {dest}")
        except Exception as e:
            print(f"Copy warning for {dest}: {e}")


if __name__ == "__main__":
    generate_paper_pdf()
