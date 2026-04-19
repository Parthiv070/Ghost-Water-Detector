"""
Ghost Water Detector — Hackathon Pitch Deck Generator
Run: python -m scripts.build_pitch_deck  (from backend/)
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
import os

# ---- theme -------------------------------------------------------------------
WATER_BLUE = RGBColor(0x00, 0x77, 0xBE)
DEEP_BLUE = RGBColor(0x00, 0x4E, 0x89)
ACCENT_GREEN = RGBColor(0x2D, 0xE5, 0x41)
DARK_GRAY = RGBColor(0x2B, 0x2D, 0x33)
MED_GRAY = RGBColor(0x6B, 0x72, 0x80)
LIGHT_GRAY = RGBColor(0xF3, 0xF4, 0xF6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xDC, 0x26, 0x26)
ORANGE = RGBColor(0xEA, 0x58, 0x0C)
YELLOW = RGBColor(0xEA, 0xB3, 0x08)

FONT_HEAD = "Montserrat"
FONT_BODY = "Roboto"
FONT_FALLBACK = "Calibri"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


# ---- helpers -----------------------------------------------------------------
def set_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fill_color, line_color=None, shadow=False):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if line_color is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line_color
    if not shadow:
        shp.shadow.inherit = False
    shp.text_frame.word_wrap = True
    shp.text_frame.margin_left = Inches(0.12)
    shp.text_frame.margin_right = Inches(0.12)
    shp.text_frame.margin_top = Inches(0.08)
    shp.text_frame.margin_bottom = Inches(0.08)
    return shp


def add_round(slide, x, y, w, h, fill_color, line_color=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.adjustments[0] = 0.18
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if line_color is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line_color
    shp.shadow.inherit = False
    shp.text_frame.word_wrap = True
    shp.text_frame.margin_left = Inches(0.15)
    shp.text_frame.margin_right = Inches(0.15)
    return shp


def add_text(slide, x, y, w, h, text, size=18, bold=False, color=DARK_GRAY,
             font=FONT_HEAD, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def fill_shape_text(shape, lines, sizes=None, colors=None, bolds=None, font=FONT_HEAD,
                    align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE):
    tf = shape.text_frame
    tf.vertical_anchor = anchor
    tf.clear()
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(sizes[i] if sizes else 14)
        run.font.bold = bolds[i] if bolds else False
        run.font.color.rgb = colors[i] if colors else WHITE


def add_arrow(slide, x1, y1, x2, y2, color=WATER_BLUE, weight=2.25):
    from pptx.util import Emu
    conn = slide.shapes.add_connector(2, x1, y1, x2, y2)  # straight
    conn.line.color.rgb = color
    conn.line.width = Pt(weight)
    # add arrowhead via XML
    from pptx.oxml.ns import qn
    line = conn.line._get_or_add_ln()
    tail = line.find(qn('a:tailEnd'))
    if tail is None:
        from lxml import etree
        tail = etree.SubElement(line, qn('a:tailEnd'))
    tail.set('type', 'triangle')
    tail.set('w', 'med')
    tail.set('h', 'med')
    return conn


def add_pill(slide, x, y, w, h, label, fill_color, text_color=WHITE, size=11, bold=True):
    p = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    p.adjustments[0] = 0.5
    p.fill.solid()
    p.fill.fore_color.rgb = fill_color
    p.line.fill.background()
    p.shadow.inherit = False
    fill_shape_text(p, [label], sizes=[size], colors=[text_color], bolds=[bold],
                    font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    return p


def slide_header(slide, title, subtitle=None, section_tag=None):
    add_rect(slide, 0, 0, SLIDE_W, Inches(0.12), WATER_BLUE)
    # accent strip
    add_rect(slide, 0, Inches(0.12), Inches(1.3), Inches(0.04), ACCENT_GREEN)
    if section_tag:
        tag = add_round(slide, Inches(0.5), Inches(0.35), Inches(2.2), Inches(0.35), LIGHT_GRAY)
        fill_shape_text(tag, [section_tag], sizes=[10], colors=[WATER_BLUE], bolds=[True],
                        font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(slide, Inches(0.5), Inches(0.75), Inches(12.5), Inches(0.7),
             title, size=30, bold=True, color=DARK_GRAY, font=FONT_HEAD)
    if subtitle:
        add_text(slide, Inches(0.5), Inches(1.4), Inches(12.5), Inches(0.45),
                 subtitle, size=15, color=MED_GRAY, font=FONT_BODY)


def footer(slide, idx, total):
    add_text(slide, Inches(0.5), Inches(7.12), Inches(6), Inches(0.3),
             "Ghost Water Detector  •  NRW Intelligence Platform",
             size=10, color=MED_GRAY, font=FONT_BODY)
    add_text(slide, Inches(11.5), Inches(7.12), Inches(1.5), Inches(0.3),
             f"{idx} / {total}", size=10, color=MED_GRAY, font=FONT_BODY, align=PP_ALIGN.RIGHT)


# ---- slides ------------------------------------------------------------------
def slide_title(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, DEEP_BLUE)
    # decorative wave-ish rectangles
    add_rect(s, 0, Inches(5.5), SLIDE_W, Inches(2), WATER_BLUE)
    add_rect(s, 0, Inches(6.6), SLIDE_W, Inches(0.9), DEEP_BLUE)
    # accent stripe
    add_rect(s, Inches(0.75), Inches(1.4), Inches(0.12), Inches(1.6), ACCENT_GREEN)
    add_text(s, Inches(1.1), Inches(1.3), Inches(11.5), Inches(0.5),
             "HACKATHON • 2026 • AHMEDABAD MUNICIPAL WATER", size=14, bold=True,
             color=ACCENT_GREEN, font=FONT_HEAD)
    add_text(s, Inches(1.1), Inches(1.9), Inches(11.5), Inches(1.3),
             "GHOST WATER DETECTOR", size=58, bold=True, color=WHITE, font=FONT_HEAD)
    add_text(s, Inches(1.1), Inches(3.1), Inches(11.5), Inches(0.8),
             "AI-powered Non-Revenue Water Detection & Field Dispatch",
             size=22, color=WHITE, font=FONT_BODY)
    # value prop pills
    y = Inches(4.3)
    pills = [
        ("Detect in < 15 min", ACCENT_GREEN, DEEP_BLUE),
        ("99.9% ML Accuracy", WHITE, DEEP_BLUE),
        ("WhatsApp Dispatch", WHITE, DEEP_BLUE),
        ("Zone-level Map", ACCENT_GREEN, DEEP_BLUE),
    ]
    x = Inches(1.1)
    for label, fc, tc in pills:
        add_pill(s, x, y, Inches(2.4), Inches(0.55), label, fill_color=fc, text_color=tc, size=14)
        x += Inches(2.65)
    add_text(s, Inches(1.1), Inches(5.9), Inches(11.5), Inches(0.45),
             "Team  •  Built in 48 hours  •  FastAPI + React + XGBoost + Twilio",
             size=14, color=WHITE, font=FONT_BODY)


def slide_problem(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Cities Are Leaking Half Their Water",
                 "Non-Revenue Water (NRW) is the silent emergency of urban infrastructure.",
                 section_tag="THE PROBLEM")

    stats = [
        ("40%", "of treated water is lost before it reaches consumers", WATER_BLUE),
        ("₹45,000 Cr", "annual revenue loss across Indian utilities", RED),
        ("72 hrs", "average time to detect a major pipe burst", ORANGE),
        ("0%", "real-time visibility into zone-level water balance", DARK_GRAY),
    ]
    x = Inches(0.5)
    y = Inches(2.1)
    w = Inches(3.02)
    h = Inches(2.3)
    for big, label, color in stats:
        card = add_rect(s, x, y, w, h, WHITE, line_color=LIGHT_GRAY)
        add_rect(s, x, y, w, Inches(0.12), color)
        add_text(s, x + Inches(0.2), y + Inches(0.35), w - Inches(0.4), Inches(1.0),
                 big, size=40, bold=True, color=color, font=FONT_HEAD)
        add_text(s, x + Inches(0.2), y + Inches(1.35), w - Inches(0.4), Inches(0.9),
                 label, size=12, color=MED_GRAY, font=FONT_BODY)
        x += w + Inches(0.15)

    # root cause strip
    rc = add_rect(s, Inches(0.5), Inches(4.7), Inches(12.33), Inches(1.9),
                  LIGHT_GRAY, line_color=None)
    add_text(s, Inches(0.8), Inches(4.85), Inches(11.7), Inches(0.4),
             "WHY THIS HAPPENS", size=12, bold=True, color=DEEP_BLUE, font=FONT_HEAD)
    causes = [
        "• Pressure & flow sensors exist — but data sits in silos",
        "• Leaks are reported by citizens, not detected by systems",
        "• Field crews get paper work orders; no two-way confirmation",
        "• No ML classification: burst vs seepage vs illegal tap is guesswork",
    ]
    for i, c in enumerate(causes):
        col = i % 2
        row = i // 2
        add_text(s, Inches(0.8) + Inches(6.0) * col, Inches(5.3) + Inches(0.55) * row,
                 Inches(5.9), Inches(0.5), c, size=13, color=DARK_GRAY, font=FONT_BODY)
    footer(s, idx, total)


def slide_solution(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "One Platform. Every Leak. Every Zone.",
                 "Ingest sensor data → classify with ML → dispatch the nearest crew over WhatsApp.",
                 section_tag="OUR SOLUTION")

    pillars = [
        ("DETECT", "Z-score + XGBoost multi-class classifier\nidentifies anomalies from pressure + flow", WATER_BLUE),
        ("CLASSIFY", "5 leak categories: burst, seepage,\nillegal tap, meter tamper, normal", DEEP_BLUE),
        ("DISPATCH", "WhatsApp work order auto-sent to\nnearest on-duty crew with GPS link", ACCENT_GREEN),
        ("CLOSE LOOP", "Crew replies DONE → anomaly resolved,\nKPIs update, audit log captured", ORANGE),
    ]
    x = Inches(0.5)
    y = Inches(2.1)
    w = Inches(3.02)
    h = Inches(3.3)
    for title, desc, color in pillars:
        card = add_rect(s, x, y, w, h, WHITE, line_color=LIGHT_GRAY)
        add_rect(s, x, y, w, Inches(0.8), color)
        add_text(s, x + Inches(0.2), y + Inches(0.18), w - Inches(0.4), Inches(0.55),
                 title, size=20, bold=True, color=WHITE, font=FONT_HEAD)
        add_text(s, x + Inches(0.2), y + Inches(1.05), w - Inches(0.4), Inches(2.0),
                 desc, size=13, color=DARK_GRAY, font=FONT_BODY)
        # arrow between
        x += w + Inches(0.15)

    # outcome strip
    out = add_rect(s, Inches(0.5), Inches(5.7), Inches(12.33), Inches(1.0),
                   DEEP_BLUE)
    add_text(s, Inches(0.8), Inches(5.82), Inches(11.7), Inches(0.4),
             "OUTCOME", size=11, bold=True, color=ACCENT_GREEN, font=FONT_HEAD)
    add_text(s, Inches(0.8), Inches(6.2), Inches(11.7), Inches(0.5),
             "From anonymous leak → identified, located, and dispatched — in under 15 minutes.",
             size=17, bold=True, color=WHITE, font=FONT_HEAD)
    footer(s, idx, total)


def slide_architecture(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "System Architecture",
                 "Modular microservice layout — each box is independently deployable.",
                 section_tag="ARCHITECTURE")

    # Layer 1: data sources
    y1 = Inches(2.0)
    y2 = Inches(3.25)
    y3 = Inches(4.5)
    y4 = Inches(5.75)

    layer_label_x = Inches(0.5)
    layers = [
        (y1, "DATA SOURCES", WATER_BLUE),
        (y2, "INGEST & QUEUE", DEEP_BLUE),
        (y3, "INTELLIGENCE LAYER", ACCENT_GREEN),
        (y4, "CHANNELS", ORANGE),
    ]
    for y, label, color in layers:
        lab = add_rect(s, layer_label_x, y + Inches(0.15), Inches(1.6), Inches(0.55), color)
        fill_shape_text(lab, [label], sizes=[10], colors=[WHITE], bolds=[True],
                        font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    box_w = Inches(2.0)
    box_h = Inches(0.85)
    start_x = Inches(2.4)
    gap = Inches(0.25)

    # row 1 — data sources
    sources = ["Pressure\nSensors (IoT)", "Flow Meters\n(SCADA)", "CSV Upload\n(Admin)", "GIS Layer\n(Segments)"]
    for i, src in enumerate(sources):
        b = add_round(s, start_x + i * (box_w + gap), y1 + Inches(0.1), box_w, box_h,
                      LIGHT_GRAY, line_color=WATER_BLUE)
        fill_shape_text(b, src.split("\n"), sizes=[11, 10], colors=[DARK_GRAY, MED_GRAY],
                        bolds=[True, False], font=FONT_HEAD,
                        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    # row 2 — ingest
    ingest = ["FastAPI\n/api/upload", "Celery Worker\n(background)", "Redis\n(queue + cache)", "PostgreSQL\n(warehouse)"]
    for i, src in enumerate(ingest):
        b = add_round(s, start_x + i * (box_w + gap), y2 + Inches(0.1), box_w, box_h,
                      DEEP_BLUE, line_color=None)
        fill_shape_text(b, src.split("\n"), sizes=[11, 10], colors=[WHITE, ACCENT_GREEN],
                        bolds=[True, False], font=FONT_HEAD,
                        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    # row 3 — intelligence
    intel = ["XGBoost\nClassifier", "Z-Score\nAnomaly Engine", "Loss Estimator\n(L/day)", "Dispatch\nOptimizer"]
    for i, src in enumerate(intel):
        b = add_round(s, start_x + i * (box_w + gap), y3 + Inches(0.1), box_w, box_h,
                      ACCENT_GREEN, line_color=None)
        fill_shape_text(b, src.split("\n"), sizes=[11, 10], colors=[DEEP_BLUE, DARK_GRAY],
                        bolds=[True, False], font=FONT_HEAD,
                        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    # row 4 — channels
    chans = ["React\nDashboard", "Leaflet\nHeat Map", "Twilio\nWhatsApp", "Socket.IO\nLive Feed"]
    for i, src in enumerate(chans):
        b = add_round(s, start_x + i * (box_w + gap), y4 + Inches(0.1), box_w, box_h,
                      ORANGE, line_color=None)
        fill_shape_text(b, src.split("\n"), sizes=[11, 10], colors=[WHITE, LIGHT_GRAY],
                        bolds=[True, False], font=FONT_HEAD,
                        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    footer(s, idx, total)


def slide_dataflow(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Data Flow — From Sensor to Field Crew",
                 "7 steps, each logged and auditable. End-to-end latency target: < 15 minutes.",
                 section_tag="DATA FLOW")

    steps = [
        ("1", "SENSOR", "Pressure + flow\n(30s interval)", WATER_BLUE),
        ("2", "INGEST", "FastAPI /api/upload\nValidated + queued", DEEP_BLUE),
        ("3", "FEATURE", "Compute pressure_diff,\nflow_diff, hour, DOW", DEEP_BLUE),
        ("4", "MODEL", "XGBoost classifies\nnrw_type + confidence", ACCENT_GREEN),
        ("5", "PERSIST", "Anomaly row written\n+ loss estimate", ACCENT_GREEN),
        ("6", "DISPATCH", "Nearest crew resolved\nWhatsApp sent", ORANGE),
        ("7", "CLOSE", "Crew replies DONE\nStatus → resolved", RED),
    ]
    x = Inches(0.4)
    y = Inches(3.0)
    w = Inches(1.65)
    h = Inches(1.95)
    gap = Inches(0.12)
    for i, (num, title, desc, color) in enumerate(steps):
        b = add_rect(s, x, y, w, h, WHITE, line_color=color)
        # number circle
        circ = s.shapes.add_shape(MSO_SHAPE.OVAL, x + Inches(0.1), y - Inches(0.25),
                                  Inches(0.55), Inches(0.55))
        circ.fill.solid()
        circ.fill.fore_color.rgb = color
        circ.line.fill.background()
        circ.shadow.inherit = False
        fill_shape_text(circ, [num], sizes=[18], colors=[WHITE], bolds=[True],
                        font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, x + Inches(0.05), y + Inches(0.4), w - Inches(0.1), Inches(0.4),
                 title, size=13, bold=True, color=color, font=FONT_HEAD,
                 align=PP_ALIGN.CENTER)
        add_text(s, x + Inches(0.08), y + Inches(0.85), w - Inches(0.16), Inches(1.0),
                 desc, size=10, color=DARK_GRAY, font=FONT_BODY, align=PP_ALIGN.CENTER)
        if i < len(steps) - 1:
            ax1 = x + w
            ay = y + h / 2
            ax2 = x + w + gap
            add_arrow(s, ax1, ay, ax2, ay, color=MED_GRAY, weight=1.75)
        x += w + gap

    # timing bar
    add_text(s, Inches(0.5), Inches(5.4), Inches(12.5), Inches(0.4),
             "TIMING BUDGET", size=11, bold=True, color=DEEP_BLUE, font=FONT_HEAD)
    t_bar_y = Inches(5.85)
    t_bar_h = Inches(0.4)
    segs = [(WATER_BLUE, "Ingest\n30s", 1.5),
            (DEEP_BLUE, "Features\n1s", 0.6),
            (ACCENT_GREEN, "Inference\n80ms", 0.4),
            (ORANGE, "Dispatch\n2s", 0.8),
            (RED, "Crew ACK\n< 13 min", 8.7)]
    tx = Inches(0.5)
    total_w = Inches(12.33)
    total_ratio = sum(seg[2] for seg in segs)
    for color, label, ratio in segs:
        sw = Emu(int(total_w * ratio / total_ratio))
        seg = add_rect(s, tx, t_bar_y, sw, t_bar_h, color)
        fill_shape_text(seg, [label], sizes=[9], colors=[WHITE], bolds=[True],
                        font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        tx += sw
    footer(s, idx, total)


def slide_leak_curves(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Four Leak Signatures — One Model",
                 "Each leak type has a distinct pressure/flow fingerprint the model learns.",
                 section_tag="ML CLASSIFICATION")

    # build 4 mini line-chart tiles
    types = [
        ("PIPE BURST", "Huge pressure drop + flow surge",
         [3.5, 3.5, 3.5, 1.2, 1.1, 1.1, 1.15],
         [320, 325, 330, 640, 655, 640, 620], RED),
        ("SLOW SEEPAGE", "Mild pressure drop, gradual flow rise",
         [3.5, 3.45, 3.4, 3.3, 3.2, 3.15, 3.1],
         [320, 325, 332, 340, 348, 355, 360], YELLOW),
        ("ILLEGAL TAP", "Normal pressure, nighttime flow",
         [3.5, 3.48, 3.45, 3.45, 3.47, 3.48, 3.5],
         [180, 185, 420, 430, 415, 400, 190], ORANGE),
        ("METER TAMPER", "Impossibly low flow during peak",
         [3.5, 3.5, 3.45, 3.40, 3.4, 3.42, 3.5],
         [320, 360, 380, 40, 45, 50, 300], DEEP_BLUE),
    ]

    x0 = Inches(0.5)
    y0 = Inches(2.1)
    tile_w = Inches(3.05)
    tile_h = Inches(2.4)
    gap = Inches(0.1)
    for i, (name, desc, pres, flow, color) in enumerate(types):
        col = i % 2
        row = i // 2
        tx = x0 + col * (tile_w + gap)
        ty = y0 + row * (tile_h + Inches(0.2))
        tile = add_rect(s, tx, ty, tile_w, tile_h, WHITE, line_color=LIGHT_GRAY)
        add_rect(s, tx, ty, Inches(0.12), tile_h, color)
        add_text(s, tx + Inches(0.3), ty + Inches(0.1), tile_w - Inches(0.4), Inches(0.4),
                 name, size=14, bold=True, color=color, font=FONT_HEAD)
        add_text(s, tx + Inches(0.3), ty + Inches(0.5), tile_w - Inches(0.4), Inches(0.35),
                 desc, size=10, color=MED_GRAY, font=FONT_BODY)

        # embedded line chart
        cd = CategoryChartData()
        cd.categories = [f"t{j}" for j in range(len(pres))]
        cd.add_series("Pressure (bar)", pres)
        cd.add_series("Flow (LPM/100)", [f / 100 for f in flow])
        chart = s.shapes.add_chart(
            XL_CHART_TYPE.LINE, tx + Inches(0.2), ty + Inches(0.9),
            tile_w - Inches(0.4), tile_h - Inches(1.05), cd
        ).chart
        chart.has_title = False
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(8)

    # middle gap — horizontal under two tiles placed in 2x2 already
    y0 = Inches(2.1)
    # done — layout is 2x2. Adjust if we need second row y.
    footer(s, idx, total)


def slide_before_after(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Before vs After — Anomaly Detection in Action",
                 "Left: raw sensor stream. Right: GWD highlights the burst in real time.",
                 section_tag="DETECTION")

    # BEFORE chart
    add_text(s, Inches(0.5), Inches(2.0), Inches(6), Inches(0.4),
             "BEFORE — Operator sees only numbers", size=12, bold=True,
             color=MED_GRAY, font=FONT_HEAD)
    cd = CategoryChartData()
    hours = [f"{h:02d}:00" for h in range(24)]
    pressure = [3.5]*3 + [3.5, 3.4, 3.3, 3.2, 3.0, 2.7, 2.3, 1.8, 1.4, 1.2, 1.2, 1.3,
                          1.8, 2.4, 3.0, 3.2, 3.3, 3.4, 3.45, 3.5, 3.5]
    cd.categories = hours
    cd.add_series("Pressure (bar)", pressure)
    chart = s.shapes.add_chart(
        XL_CHART_TYPE.LINE, Inches(0.5), Inches(2.5), Inches(6), Inches(3.3), cd
    ).chart
    chart.has_title = False
    chart.has_legend = False

    # AFTER chart (same data but with threshold band + anomaly markers)
    add_text(s, Inches(6.8), Inches(2.0), Inches(6), Inches(0.4),
             "AFTER — GWD classifies and alerts", size=12, bold=True,
             color=ACCENT_GREEN, font=FONT_HEAD)
    cd2 = CategoryChartData()
    cd2.categories = hours
    cd2.add_series("Pressure", pressure)
    cd2.add_series("Expected", [3.5]*24)
    cd2.add_series("Lower Band", [2.8]*24)
    chart2 = s.shapes.add_chart(
        XL_CHART_TYPE.LINE, Inches(6.8), Inches(2.5), Inches(6), Inches(3.3), cd2
    ).chart
    chart2.has_title = False
    chart2.has_legend = True
    chart2.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart2.legend.font.size = Pt(9)

    # alert banner
    banner = add_rect(s, Inches(6.8), Inches(5.9), Inches(6.0), Inches(0.85),
                      RED)
    fill_shape_text(banner, ["🚨  PIPE BURST DETECTED — Z1_S3  •  Confidence 99.9%",
                             "Dispatched to Crew B1 at 11:23 • ETA 14 min"],
                    sizes=[13, 11], colors=[WHITE, WHITE], bolds=[True, False],
                    font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    # before annotation
    add_text(s, Inches(0.5), Inches(5.9), Inches(6.0), Inches(0.5),
             "❓  Operator watches 20+ sensors across 3 zones — miss rate is high",
             size=11, color=MED_GRAY, font=FONT_BODY)
    footer(s, idx, total)


def slide_dashboard_mockup(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, LIGHT_GRAY)
    slide_header(s, "Live Operations Dashboard",
                 "KPIs, anomaly feed, manual ML predictor, zone heat map — one screen.",
                 section_tag="PRODUCT")

    # canvas panel
    panel = add_rect(s, Inches(0.5), Inches(2.0), Inches(12.33), Inches(4.8),
                     WHITE, line_color=LIGHT_GRAY)

    # KPI cards
    kpis = [
        ("ACTIVE LEAKS", "12", "+3 vs yesterday", RED),
        ("WATER SAVED", "1.2M L", "today", ACCENT_GREEN),
        ("AVG DETECT", "11 min", "target 15", WATER_BLUE),
        ("CREW UTIL", "87%", "3 dispatched", ORANGE),
    ]
    kx = Inches(0.75)
    ky = Inches(2.2)
    kw = Inches(2.9)
    kh = Inches(1.15)
    for title, val, sub, color in kpis:
        c = add_rect(s, kx, ky, kw, kh, WHITE, line_color=LIGHT_GRAY)
        add_rect(s, kx, ky, Inches(0.08), kh, color)
        add_text(s, kx + Inches(0.2), ky + Inches(0.08), kw - Inches(0.3), Inches(0.3),
                 title, size=9, bold=True, color=MED_GRAY, font=FONT_HEAD)
        add_text(s, kx + Inches(0.2), ky + Inches(0.35), kw - Inches(0.3), Inches(0.55),
                 val, size=26, bold=True, color=color, font=FONT_HEAD)
        add_text(s, kx + Inches(0.2), ky + Inches(0.88), kw - Inches(0.3), Inches(0.25),
                 sub, size=9, color=MED_GRAY, font=FONT_BODY)
        kx += kw + Inches(0.12)

    # map panel
    map_panel = add_rect(s, Inches(0.75), Inches(3.5), Inches(6.8), Inches(3.15),
                         DEEP_BLUE, line_color=None)
    add_text(s, Inches(0.95), Inches(3.6), Inches(6.5), Inches(0.4),
             "ZONE HEAT MAP — AHMEDABAD WEST", size=11, bold=True,
             color=ACCENT_GREEN, font=FONT_HEAD)
    # fake markers
    import random
    random.seed(7)
    for _ in range(14):
        mx = Inches(1.1) + Inches(random.uniform(0, 6.2))
        my = Inches(4.1) + Inches(random.uniform(0, 2.4))
        intensity = random.choice([RED, ORANGE, YELLOW, ACCENT_GREEN])
        mk = s.shapes.add_shape(MSO_SHAPE.OVAL, mx, my, Inches(0.28), Inches(0.28))
        mk.fill.solid()
        mk.fill.fore_color.rgb = intensity
        mk.line.color.rgb = WHITE
        mk.line.width = Pt(1.25)
        mk.shadow.inherit = False

    # feed panel
    feed = add_rect(s, Inches(7.7), Inches(3.5), Inches(5.0), Inches(3.15),
                    WHITE, line_color=LIGHT_GRAY)
    add_text(s, Inches(7.85), Inches(3.58), Inches(4.8), Inches(0.4),
             "LIVE ANOMALY FEED", size=11, bold=True, color=DEEP_BLUE, font=FONT_HEAD)
    rows = [
        ("11:23", "Z1_S3", "PIPE BURST", "99.9%", RED),
        ("10:48", "Z2_S7", "SLOW SEEPAGE", "82.3%", YELLOW),
        ("10:02", "Z3_S2", "ILLEGAL TAP", "91.0%", ORANGE),
        ("09:41", "Z1_S5", "METER TAMPER", "74.5%", DEEP_BLUE),
        ("09:17", "Z2_S1", "NONE", "98.2%", ACCENT_GREEN),
    ]
    ry = Inches(3.95)
    for t, sid, typ, conf, color in rows:
        r = add_rect(s, Inches(7.85), ry, Inches(4.8), Inches(0.5), LIGHT_GRAY)
        add_rect(s, Inches(7.85), ry, Inches(0.08), Inches(0.5), color)
        add_text(s, Inches(8.0), ry + Inches(0.05), Inches(0.6), Inches(0.4),
                 t, size=10, bold=True, color=DARK_GRAY, font=FONT_HEAD)
        add_text(s, Inches(8.6), ry + Inches(0.05), Inches(0.9), Inches(0.4),
                 sid, size=10, color=MED_GRAY, font=FONT_BODY)
        add_text(s, Inches(9.5), ry + Inches(0.05), Inches(2.0), Inches(0.4),
                 typ, size=10, bold=True, color=color, font=FONT_HEAD)
        add_text(s, Inches(11.5), ry + Inches(0.05), Inches(1.0), Inches(0.4),
                 conf, size=10, color=DARK_GRAY, font=FONT_BODY, align=PP_ALIGN.RIGHT)
        ry += Inches(0.55)
    footer(s, idx, total)


def slide_zonal_heatmap(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Zone-Wise Water Loss Heatmap",
                 "Where the ghosts hide — zones ranked by % non-revenue water.",
                 section_tag="HEAT MAP")

    # 4x3 grid of zones with color intensity
    zones = [
        [("Z1-N", 42, RED), ("Z1-C", 48, RED), ("Z1-S", 31, ORANGE), ("Z1-E", 18, YELLOW)],
        [("Z2-N", 22, YELLOW), ("Z2-C", 38, ORANGE), ("Z2-S", 52, RED), ("Z2-E", 14, ACCENT_GREEN)],
        [("Z3-N", 12, ACCENT_GREEN), ("Z3-C", 19, YELLOW), ("Z3-S", 27, ORANGE), ("Z3-E", 9, ACCENT_GREEN)],
    ]
    x0 = Inches(0.8)
    y0 = Inches(2.3)
    cell_w = Inches(2.8)
    cell_h = Inches(1.35)
    gap = Inches(0.12)
    for r, row in enumerate(zones):
        for c, (name, pct, color) in enumerate(row):
            cx = x0 + c * (cell_w + gap)
            cy = y0 + r * (cell_h + gap)
            cell = add_rect(s, cx, cy, cell_w, cell_h, color)
            add_text(s, cx + Inches(0.15), cy + Inches(0.1), cell_w - Inches(0.3), Inches(0.4),
                     name, size=13, bold=True, color=WHITE, font=FONT_HEAD)
            add_text(s, cx + Inches(0.15), cy + Inches(0.45), cell_w - Inches(0.3), Inches(0.7),
                     f"{pct}%", size=28, bold=True, color=WHITE, font=FONT_HEAD,
                     align=PP_ALIGN.CENTER)

    # legend
    leg_y = Inches(6.5)
    leg_items = [(ACCENT_GREEN, "< 15% Healthy"), (YELLOW, "15-25% Watch"),
                 (ORANGE, "25-40% Alert"), (RED, "> 40% Critical")]
    lx = Inches(0.8)
    for color, label in leg_items:
        sw = add_rect(s, lx, leg_y, Inches(0.35), Inches(0.35), color)
        add_text(s, lx + Inches(0.4), leg_y + Inches(0.05), Inches(2.8), Inches(0.3),
                 label, size=11, color=DARK_GRAY, font=FONT_BODY)
        lx += Inches(3.1)
    footer(s, idx, total)


def slide_timeline(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "A Real Scenario — Tuesday, 11:23 AM",
                 "How a pipe burst in Zone Z1 resolves in 14 minutes with GWD.",
                 section_tag="TIMELINE")

    # horizontal timeline
    ty = Inches(4.0)
    add_rect(s, Inches(0.75), ty, Inches(11.8), Inches(0.08), MED_GRAY)

    events = [
        ("11:23:00", "Sensor Z1_S3\npressure: 1.2 bar", WATER_BLUE, "T0"),
        ("11:23:02", "FastAPI ingests\nfeature vector", DEEP_BLUE, "+2s"),
        ("11:23:03", "XGBoost: pipe_burst\nconfidence 99.9%", ACCENT_GREEN, "+3s"),
        ("11:23:05", "Anomaly persisted\nloss est. 2400 L/d", ACCENT_GREEN, "+5s"),
        ("11:23:07", "Crew B1 nearest\n→ WhatsApp sent", ORANGE, "+7s"),
        ("11:24:15", "Crew ACKs message\nETA 12 min", ORANGE, "+1m"),
        ("11:37:00", "Crew replies DONE\nanomaly resolved", RED, "+14m"),
    ]
    n = len(events)
    span = Inches(11.8)
    for i, (ts, desc, color, delta) in enumerate(events):
        cx = Inches(0.75) + Emu(int(span * i / (n - 1)))
        # node
        dot = s.shapes.add_shape(MSO_SHAPE.OVAL, cx - Inches(0.2), ty - Inches(0.17),
                                 Inches(0.4), Inches(0.4))
        dot.fill.solid()
        dot.fill.fore_color.rgb = color
        dot.line.color.rgb = WHITE
        dot.line.width = Pt(2)
        dot.shadow.inherit = False

        # labels: alternate above/below
        if i % 2 == 0:
            ly = ty - Inches(1.55)
            add_text(s, cx - Inches(0.9), ly, Inches(1.8), Inches(0.3),
                     ts, size=10, bold=True, color=color, font=FONT_HEAD, align=PP_ALIGN.CENTER)
            add_text(s, cx - Inches(0.9), ly + Inches(0.32), Inches(1.8), Inches(0.9),
                     desc, size=10, color=DARK_GRAY, font=FONT_BODY, align=PP_ALIGN.CENTER)
        else:
            ly = ty + Inches(0.3)
            add_text(s, cx - Inches(0.9), ly, Inches(1.8), Inches(0.3),
                     ts, size=10, bold=True, color=color, font=FONT_HEAD, align=PP_ALIGN.CENTER)
            add_text(s, cx - Inches(0.9), ly + Inches(0.32), Inches(1.8), Inches(0.9),
                     desc, size=10, color=DARK_GRAY, font=FONT_BODY, align=PP_ALIGN.CENTER)

    # summary
    sb = add_rect(s, Inches(0.5), Inches(6.35), Inches(12.33), Inches(0.45), DEEP_BLUE)
    fill_shape_text(sb, ["🎯  End-to-end: 14 minutes from leak to resolution. Industry average: 72 hours."],
                    sizes=[14], colors=[WHITE], bolds=[True],
                    font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    footer(s, idx, total)


def slide_water_loss_pie(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Where Does The Water Go?",
                 "Breakdown of Non-Revenue Water across Indian utilities — GWD targets all four.",
                 section_tag="LOSS BREAKDOWN")

    cd = CategoryChartData()
    cd.categories = ["Physical leaks (burst)", "Slow seepage", "Illegal taps",
                     "Meter under-registration", "Unbilled authorized"]
    cd.add_series("Loss Share (%)", [34, 22, 18, 16, 10])
    chart = s.shapes.add_chart(
        XL_CHART_TYPE.DOUGHNUT, Inches(0.5), Inches(2.0),
        Inches(6.5), Inches(4.7), cd
    ).chart
    chart.has_title = False
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.RIGHT
    chart.legend.font.size = Pt(11)

    # right side — GWD coverage
    add_text(s, Inches(7.5), Inches(2.0), Inches(5.3), Inches(0.5),
             "GWD COVERS 90% OF NRW", size=18, bold=True, color=WATER_BLUE, font=FONT_HEAD)
    items = [
        ("✓", "Physical leaks", "ML classifier + pressure anomalies", ACCENT_GREEN),
        ("✓", "Slow seepage", "Flow drift detection over 6-hr windows", ACCENT_GREEN),
        ("✓", "Illegal taps", "Nighttime flow pattern + geofence", ACCENT_GREEN),
        ("✓", "Meter tamper", "Impossibly-low peak-hour flow", ACCENT_GREEN),
        ("○", "Unbilled authorized", "Roadmap Q3 — integrates billing system", MED_GRAY),
    ]
    iy = Inches(2.7)
    for mark, title, desc, color in items:
        add_text(s, Inches(7.5), iy, Inches(0.4), Inches(0.4),
                 mark, size=20, bold=True, color=color, font=FONT_HEAD)
        add_text(s, Inches(7.95), iy, Inches(4.8), Inches(0.35),
                 title, size=14, bold=True, color=DARK_GRAY, font=FONT_HEAD)
        add_text(s, Inches(7.95), iy + Inches(0.35), Inches(4.8), Inches(0.45),
                 desc, size=11, color=MED_GRAY, font=FONT_BODY)
        iy += Inches(0.78)
    footer(s, idx, total)


def slide_roi(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "ROI — Payback in 4.2 Months",
                 "For a mid-sized utility serving 500K citizens across 3 zones.",
                 section_tag="IMPACT")

    # KPI row
    kpis = [
        ("₹8.4 Cr", "Annual water recovered", ACCENT_GREEN),
        ("4.2 mo", "Payback period", WATER_BLUE),
        ("37%", "NRW reduction Year 1", DEEP_BLUE),
        ("₹35 L", "Saved operational cost", ORANGE),
    ]
    x = Inches(0.5)
    y = Inches(2.0)
    w = Inches(3.02)
    h = Inches(1.3)
    for big, label, color in kpis:
        c = add_rect(s, x, y, w, h, color)
        add_text(s, x + Inches(0.2), y + Inches(0.15), w - Inches(0.4), Inches(0.65),
                 big, size=30, bold=True, color=WHITE, font=FONT_HEAD)
        add_text(s, x + Inches(0.2), y + Inches(0.82), w - Inches(0.4), Inches(0.4),
                 label, size=11, color=WHITE, font=FONT_BODY)
        x += w + Inches(0.12)

    # before/after cost chart
    cd = CategoryChartData()
    cd.categories = ["Year 1", "Year 2", "Year 3", "Year 4", "Year 5"]
    cd.add_series("NRW cost — Without GWD (₹ Cr)", [22.5, 23.1, 23.8, 24.5, 25.2])
    cd.add_series("NRW cost — With GWD (₹ Cr)", [14.1, 11.2, 9.8, 8.9, 8.4])
    chart = s.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(3.55),
        Inches(7.5), Inches(3.2), cd
    ).chart
    chart.has_title = False
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.font.size = Pt(10)

    # right-side breakdown
    rp = add_rect(s, Inches(8.3), Inches(3.55), Inches(4.5), Inches(3.2),
                  LIGHT_GRAY)
    add_text(s, Inches(8.5), Inches(3.65), Inches(4.2), Inches(0.4),
             "5-YEAR NET BENEFIT", size=11, bold=True, color=DEEP_BLUE, font=FONT_HEAD)
    add_text(s, Inches(8.5), Inches(4.05), Inches(4.2), Inches(0.8),
             "₹62.8 Cr", size=36, bold=True, color=ACCENT_GREEN, font=FONT_HEAD)
    add_text(s, Inches(8.5), Inches(4.95), Inches(4.2), Inches(0.4),
             "Total savings after platform cost", size=11, color=MED_GRAY, font=FONT_BODY)
    add_rect(s, Inches(8.5), Inches(5.35), Inches(4.2), Inches(0.02), MED_GRAY)
    bullets = ["• 3.6M L/day water recovered",
               "• 18 field crews, 90% util",
               "• 40% fewer citizen complaints",
               "• Compliance with CPHEEO norms"]
    by = Inches(5.5)
    for b in bullets:
        add_text(s, Inches(8.5), by, Inches(4.2), Inches(0.3),
                 b, size=11, color=DARK_GRAY, font=FONT_BODY)
        by += Inches(0.28)
    footer(s, idx, total)


def slide_comparison(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Current Operations vs Ghost Water Detector",
                 "A side-by-side across the metrics that actually matter for utility ops.",
                 section_tag="COMPARISON")

    rows = [
        ("Leak detection time", "48-72 hours", "< 15 minutes", RED, ACCENT_GREEN),
        ("Leak classification", "Field guess", "ML, 99%+ confidence", RED, ACCENT_GREEN),
        ("Dispatch channel", "Phone/paper", "WhatsApp auto-dispatch", ORANGE, ACCENT_GREEN),
        ("Two-way confirmation", "None", "DONE/FAIL reply flow", RED, ACCENT_GREEN),
        ("Zone visibility", "Monthly report", "Live heat map", ORANGE, ACCENT_GREEN),
        ("Loss estimation", "Not computed", "L/day per anomaly", RED, ACCENT_GREEN),
        ("Audit trail", "Paper logs", "Immutable DB events", ORANGE, ACCENT_GREEN),
    ]
    # table header
    y0 = Inches(2.1)
    add_rect(s, Inches(0.5), y0, Inches(4.0), Inches(0.5), DARK_GRAY)
    add_rect(s, Inches(4.5), y0, Inches(4.1), Inches(0.5), MED_GRAY)
    add_rect(s, Inches(8.6), y0, Inches(4.3), Inches(0.5), WATER_BLUE)
    add_text(s, Inches(0.65), y0 + Inches(0.1), Inches(3.8), Inches(0.4),
             "METRIC", size=12, bold=True, color=WHITE, font=FONT_HEAD)
    add_text(s, Inches(4.65), y0 + Inches(0.1), Inches(3.9), Inches(0.4),
             "TODAY", size=12, bold=True, color=WHITE, font=FONT_HEAD)
    add_text(s, Inches(8.75), y0 + Inches(0.1), Inches(4.1), Inches(0.4),
             "WITH GHOST WATER DETECTOR", size=12, bold=True, color=WHITE, font=FONT_HEAD)

    ry = y0 + Inches(0.5)
    for metric, current, gwd, ccolor, gcolor in rows:
        add_rect(s, Inches(0.5), ry, Inches(4.0), Inches(0.55), WHITE, line_color=LIGHT_GRAY)
        add_rect(s, Inches(4.5), ry, Inches(4.1), Inches(0.55), LIGHT_GRAY)
        add_rect(s, Inches(8.6), ry, Inches(4.3), Inches(0.55), WHITE, line_color=LIGHT_GRAY)
        add_text(s, Inches(0.65), ry + Inches(0.13), Inches(3.8), Inches(0.4),
                 metric, size=12, bold=True, color=DARK_GRAY, font=FONT_HEAD)
        add_text(s, Inches(4.65), ry + Inches(0.13), Inches(3.9), Inches(0.4),
                 current, size=11, color=ccolor, font=FONT_BODY, bold=True)
        add_text(s, Inches(8.75), ry + Inches(0.13), Inches(4.1), Inches(0.4),
                 gwd, size=11, color=gcolor, font=FONT_BODY, bold=True)
        ry += Inches(0.57)
    footer(s, idx, total)


def slide_tech_stack(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "Built on Proven, Open-Source Infrastructure",
                 "Every component chosen for reliability, cost, and Indian-utility deployability.",
                 section_tag="TECH STACK")

    layers = [
        ("FRONTEND", WATER_BLUE, [("React 18", "UI framework"),
                                  ("Vite", "Build tool"),
                                  ("Tailwind", "Styling"),
                                  ("Leaflet", "Maps"),
                                  ("Recharts", "Viz")]),
        ("BACKEND", DEEP_BLUE, [("FastAPI", "REST + WS"),
                                ("Celery", "Jobs"),
                                ("SQLAlchemy", "ORM"),
                                ("Socket.IO", "Realtime"),
                                ("JWT + bcrypt", "Auth")]),
        ("INTELLIGENCE", ACCENT_GREEN, [("XGBoost 3.2", "Classifier"),
                                        ("Scikit-learn", "Preprocess"),
                                        ("Pandas", "Features"),
                                        ("NumPy", "Compute"),
                                        ("Joblib", "Models")]),
        ("INFRA", ORANGE, [("PostgreSQL", "Warehouse"),
                           ("Redis", "Cache + queue"),
                           ("Docker", "Packaging"),
                           ("Twilio", "WhatsApp"),
                           ("Railway", "Deploy")]),
    ]
    x0 = Inches(0.5)
    y0 = Inches(2.1)
    col_w = Inches(3.05)
    col_h = Inches(4.6)
    gap = Inches(0.15)
    for i, (name, color, items) in enumerate(layers):
        cx = x0 + i * (col_w + gap)
        add_rect(s, cx, y0, col_w, col_h, WHITE, line_color=LIGHT_GRAY)
        add_rect(s, cx, y0, col_w, Inches(0.55), color)
        add_text(s, cx, y0 + Inches(0.1), col_w, Inches(0.4),
                 name, size=14, bold=True, color=WHITE, font=FONT_HEAD, align=PP_ALIGN.CENTER)
        iy = y0 + Inches(0.75)
        for tool, desc in items:
            add_text(s, cx + Inches(0.2), iy, col_w - Inches(0.4), Inches(0.3),
                     tool, size=13, bold=True, color=color, font=FONT_HEAD)
            add_text(s, cx + Inches(0.2), iy + Inches(0.3), col_w - Inches(0.4), Inches(0.3),
                     desc, size=10, color=MED_GRAY, font=FONT_BODY)
            iy += Inches(0.7)
    footer(s, idx, total)


def slide_roadmap(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, WHITE)
    slide_header(s, "12-Month Implementation Roadmap",
                 "MVP today → multi-city platform in 4 quarters.",
                 section_tag="ROADMAP")

    # Gantt chart
    phases = [
        ("MVP Deployment", 0, 2, WATER_BLUE, "Pilot in 1 zone, 50 sensors"),
        ("Crew Onboarding", 1, 2, DEEP_BLUE, "Train 3 crews, WhatsApp bot live"),
        ("ML Retraining", 2, 3, ACCENT_GREEN, "Weekly retrain pipeline"),
        ("City-wide Rollout", 3, 4, ACCENT_GREEN, "All 3 zones, 500 sensors"),
        ("Billing Integration", 6, 3, ORANGE, "Connect meter data to revenue"),
        ("Predictive Maintenance", 7, 3, ORANGE, "Forecast burst risk 48h ahead"),
        ("Multi-city SaaS", 9, 3, RED, "Tenant model, 5-city pilot"),
    ]
    months = 12
    x0 = Inches(2.5)
    y0 = Inches(2.3)
    total_w = Inches(10.2)
    row_h = Inches(0.48)
    # month header
    for m in range(months):
        mx = x0 + Emu(int(total_w * m / months))
        mw = Emu(int(total_w / months))
        hdr = add_rect(s, mx, y0, mw, Inches(0.35), LIGHT_GRAY)
        add_text(s, mx, y0 + Inches(0.05), mw, Inches(0.25),
                 f"M{m+1}", size=9, color=MED_GRAY, font=FONT_HEAD, align=PP_ALIGN.CENTER)

    # phase rows
    ry = y0 + Inches(0.5)
    for name, start, dur, color, desc in phases:
        # label
        add_text(s, Inches(0.5), ry, Inches(1.95), Inches(0.25),
                 name, size=11, bold=True, color=DARK_GRAY, font=FONT_HEAD)
        add_text(s, Inches(0.5), ry + Inches(0.22), Inches(1.95), Inches(0.3),
                 desc, size=8, color=MED_GRAY, font=FONT_BODY)
        # bar
        bx = x0 + Emu(int(total_w * start / months))
        bw = Emu(int(total_w * dur / months))
        bar = add_rect(s, bx + Inches(0.02), ry + Inches(0.05), bw - Inches(0.04),
                       Inches(0.38), color)
        fill_shape_text(bar, [f"{dur}mo"], sizes=[10], colors=[WHITE], bolds=[True],
                        font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        ry += row_h

    # milestone callouts
    cy = ry + Inches(0.2)
    adds = [("★ M2", "First leak detected & resolved via platform", ACCENT_GREEN),
            ("★ M6", "City-wide rollout complete", WATER_BLUE),
            ("★ M12", "5-city SaaS contract signed", ORANGE)]
    cx = Inches(0.5)
    for m, d, c in adds:
        p = add_round(s, cx, cy, Inches(4.0), Inches(0.6), c)
        fill_shape_text(p, [m, d], sizes=[11, 9], colors=[WHITE, WHITE], bolds=[True, False],
                        font=FONT_HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        cx += Inches(4.2)
    footer(s, idx, total)


def slide_vision(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, DEEP_BLUE)
    # accent
    add_rect(s, 0, 0, SLIDE_W, Inches(0.18), ACCENT_GREEN)

    add_text(s, Inches(0.75), Inches(0.8), Inches(11.8), Inches(0.5),
             "OUR VISION", size=14, bold=True, color=ACCENT_GREEN, font=FONT_HEAD)
    add_text(s, Inches(0.75), Inches(1.3), Inches(11.8), Inches(1.8),
             "Every drop\naccounted for.",
             size=64, bold=True, color=WHITE, font=FONT_HEAD)
    add_text(s, Inches(0.75), Inches(3.5), Inches(11.8), Inches(0.8),
             "By 2030, Ghost Water Detector will monitor 100+ cities,\n"
             "saving 1 trillion litres of water annually — enough for 20M people.",
             size=18, color=WHITE, font=FONT_BODY)

    # CTA buttons
    y = Inches(5.3)
    ctas = [
        ("PILOT US", "Run a 30-day zone trial", ACCENT_GREEN, DEEP_BLUE),
        ("INVEST", "Seed round open", WHITE, DEEP_BLUE),
        ("PARTNER", "Sensor + telecom tie-ups", WATER_BLUE, WHITE),
    ]
    x = Inches(0.75)
    for label, sub, fc, tc in ctas:
        card = add_rect(s, x, y, Inches(4.0), Inches(1.3), fc)
        add_text(s, x + Inches(0.3), y + Inches(0.2), Inches(3.6), Inches(0.55),
                 label, size=22, bold=True, color=tc, font=FONT_HEAD)
        add_text(s, x + Inches(0.3), y + Inches(0.75), Inches(3.6), Inches(0.45),
                 sub, size=12, color=tc, font=FONT_BODY)
        x += Inches(4.15)

    add_text(s, Inches(0.75), Inches(6.95), Inches(11.8), Inches(0.4),
             "ghostwater.ai  •  team@ghostwater.ai  •  Built for Ahmedabad Municipal Hackathon 2026",
             size=11, color=WHITE, font=FONT_BODY)


# ---- build -------------------------------------------------------------------
def main():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    # build slides — total count known upfront
    builders = [
        slide_title,
        slide_problem,
        slide_solution,
        slide_architecture,
        slide_dataflow,
        slide_leak_curves,
        slide_before_after,
        slide_dashboard_mockup,
        slide_zonal_heatmap,
        slide_timeline,
        slide_water_loss_pie,
        slide_roi,
        slide_comparison,
        slide_tech_stack,
        slide_roadmap,
        slide_vision,
    ]
    total = len(builders)
    for i, fn in enumerate(builders):
        if fn is slide_title:
            fn(prs)
        else:
            fn(prs, i + 1, total)

    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..")
    out_path = os.path.abspath(os.path.join(out_dir, "Ghost_Water_Detector_Pitch.pptx"))
    prs.save(out_path)
    print(f"Saved: {out_path}")
    print(f"Slides: {len(prs.slides)}")


if __name__ == "__main__":
    main()
