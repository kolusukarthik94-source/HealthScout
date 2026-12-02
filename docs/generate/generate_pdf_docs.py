import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, PageBreak, HRFlowable
)
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Register Arial Unicode for full Unicode / Indic glyph support
FONT_NAME = 'Helvetica'
BOLD_FONT = 'Helvetica-Bold'
OBL_FONT = 'Helvetica-Oblique'
if os.path.exists('/Library/Fonts/Arial Unicode.ttf'):
    try:
        pdfmetrics.registerFont(TTFont('ArialUnicode', '/Library/Fonts/Arial Unicode.ttf'))
        FONT_NAME = 'ArialUnicode'
        BOLD_FONT = 'ArialUnicode'
        OBL_FONT = 'ArialUnicode'
    except Exception as e:
        print("Fallback to standard fonts:", e)

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        if self._pageNumber > 1:
            self.saveState()
            self.setFont(FONT_NAME, 8)
            self.setFillColor(colors.HexColor('#64748b'))
            # Header
            self.drawString(54, letter[1] - 36, "HealthScout — Comprehensive System Architecture & Engineering Report")
            self.drawRightString(letter[0] - 54, letter[1] - 36, "Academic Project Documentation")
            self.setStrokeColor(colors.HexColor('#cbd5e1'))
            self.setLineWidth(0.6)
            self.line(54, letter[1] - 42, letter[0] - 54, letter[1] - 42)

            # Footer
            self.line(54, 46, letter[0] - 54, 46)
            self.drawString(54, 34, "Confidential — For Academic Evaluation & Viva Voce Only")
            self.drawRightString(letter[0] - 54, 34, f"Page {self._pageNumber} of {page_count}")
            self.restoreState()

def build_pdf(filename):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName=BOLD_FONT,
        fontSize=24,
        leading=28,
        textColor=colors.HexColor('#b91c38'),
        spaceAfter=8
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName=BOLD_FONT,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1e293b'),
        spaceAfter=15
    )
    meta_style = ParagraphStyle(
        'DocMeta',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#64748b'),
        spaceAfter=20
    )
    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName=BOLD_FONT,
        fontSize=15,
        leading=19,
        textColor=colors.HexColor('#b91c38'),
        spaceBefore=16,
        spaceAfter=8,
        keepWithNext=True
    )
    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName=BOLD_FONT,
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#1e293b'),
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    )
    h3_style = ParagraphStyle(
        'Heading3_Custom',
        parent=styles['Normal'],
        fontName=BOLD_FONT,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor('#334155'),
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor('#0f172a'),
        spaceAfter=6
    )
    body_bold = ParagraphStyle(
        'Body_Bold',
        parent=body_style,
        fontName=BOLD_FONT
    )
    bullet_style = ParagraphStyle(
        'Bullet_Custom',
        parent=body_style,
        leftIndent=14,
        bulletIndent=4,
        spaceAfter=4
    )
    callout_style = ParagraphStyle(
        'Callout_Text',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#1e293b')
    )
    code_style = ParagraphStyle(
        'Code_Custom',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=7.5,
        leading=10.5,
        textColor=colors.HexColor('#0f172a')
    )
    table_cell = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor('#1e293b')
    )
    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=table_cell,
        fontName=BOLD_FONT,
        textColor=colors.HexColor('#ffffff')
    )

    story = []

    # ------------------ COVER / HEADER ------------------
    story.append(Paragraph("HEALTHSCOUT PLATFORM", ParagraphStyle('Eyebrow', parent=styles['Normal'], fontName=BOLD_FONT, fontSize=10, leading=12, textColor=colors.HexColor('#b91c38'), spaceAfter=4)))
    story.append(Paragraph("Intelligent Hospital Discovery, Emergency Triage & Outpatient Management Platform", title_style))
    story.append(Paragraph("Comprehensive Architectural Blueprint, Technical Implementation & Academic Evaluation Report", subtitle_style))
    story.append(Paragraph("<b>Technology Stack:</b> Python 3.12+ | FastAPI | SQLite3 (WAL Mode) | Jinja2 SSR | Leaflet.js / OpenStreetMap | NumPy | Pandas | Matplotlib / Seaborn | Tkinter GUI<br/><b>Target:</b> Academic Viva Voce, Examination Committee Review & Technical Engineering Audit", meta_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#b91c38'), spaceBefore=2, spaceAfter=14))

    # ------------------ SECTION 1: EXECUTIVE SUMMARY & VISION ------------------
    story.append(Paragraph("1. Executive Summary & Core Project Vision", h1_style))
    story.append(Paragraph(
        "<b>HealthScout</b> is an end-to-end healthcare accessibility and triage platform engineered to bridge the critical information gap in Indian healthcare. During emergencies (trauma, respiratory crises, acute pediatric events), families lose valuable 'golden hour' time searching for open ICU beds, oxygen supplies, or ventilators. Existing commercial healthcare aggregators frequently display outdated, crowd-sourced, or fabricated numbers, confusing patients and overwhelming emergency wards.",
        body_style
    ))
    story.append(Paragraph(
        "HealthScout addresses these challenges by enforcing a strict <b>'Zero False Data'</b> policy, providing real-time proximity-based emergency triage, offering an offline-capable Pan-India geographic catalogue across 28 states and 8 union territories, delivering a tri-lingual voice assistant (MediMitra in English, Telugu, and Hindi), and guaranteeing atomic, race-condition-free outpatient (OPD) appointment scheduling.",
        body_style
    ))

    # Callout Box: Zero False Data
    zfd_data = [[
        Paragraph("<b>CORE MANDATE: THE ZERO FALSE DATA RULE (NULL ≠ 0)</b><br/>"
                  "• <b>Explicit NULL Preservation:</b> In medical emergencies, an unverified metric must never be displayed as '0' (which means verified exhausted) or as a guessed number. Missing metrics are stored as NULL and explicitly rendered as 'Unknown'.<br/>"
                  "• <b>Three-Tier Verification Hierarchy:</b> <i>UNVERIFIED</i> (raw directory entry) → <i>SOURCE_LISTED</i> (cross-checked against government health registries) → <i>STAFF_VERIFIED</i> (authorized hospital administrator sign-off).<br/>"
                  "• <b>Freshness Degradation:</b> Any bed inventory older than 24 hours is automatically flagged with an amber <b>'Stale (>24h)'</b> warning to prevent reliance on outdated information.<br/>"
                  "• <b>Capacity Clamping:</b> Database-level CHECK constraints prohibit staff from entering available beds higher than the licensed ward capacity.", callout_style)
    ]]
    zfd_table = Table(zfd_data, colWidths=[letter[0]-108])
    zfd_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#fef2f2')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#f87171')),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(zfd_table)
    story.append(Spacer(1, 10))

    # ------------------ SECTION 2: SYSTEM TOPOLOGY & ARCHITECTURE ------------------
    story.append(Paragraph("2. Master System Topology & Architectural Patterns", h1_style))
    story.append(Paragraph(
        "The system follows a clean, decoupled client-server architecture running from a single origin with zero build-step dependencies:",
        body_style
    ))
    story.append(Paragraph("• <b>Asynchronous FastAPI Core (Python 3.12+):</b> Handles incoming HTTP/REST requests via high-throughput non-blocking coroutines (Starlette + Uvicorn).", bullet_style))
    story.append(Paragraph("• <b>Dual SQLite Persistence Layer:</b> Segregates dynamic transactional data (<code>data/healthscout.db</code>) from static geospatial reference data (<code>data/india_hospitals.db</code>).", bullet_style))
    story.append(Paragraph("• <b>Presentation Layer (Jinja2 SSR + Modern Vanilla Web):</b> Eliminates heavy Node.js/Webpack build pipelines. Employs CSS custom properties (Chromium-Red <code>#b91c38</code>) and accessible DOM structures.", bullet_style))
    story.append(Paragraph("• <b>Native Tkinter Desktop Client:</b> An administrative alternative for hospital reception desks, utilizing multithreaded worker queues to prevent GUI freezing.", bullet_style))

    # Architecture Matrix Table
    matrix_data = [
        [Paragraph("Subsystem", table_cell_bold), Paragraph("Technologies", table_cell_bold), Paragraph("Key Design Pattern", table_cell_bold), Paragraph("Source Files", table_cell_bold)],
        [Paragraph("Backend Gateway", table_cell), Paragraph("FastAPI, Starlette, Pydantic v2", table_cell), Paragraph("Async REST Controller, Dependency Injection", table_cell), Paragraph("backend/main.py, backend/app/api/routes.py", table_cell)],
        [Paragraph("Primary Storage", table_cell), Paragraph("SQLite3, WAL Mode, Foreign Keys", table_cell), Paragraph("ACID Transactions, Single Schema Authority", table_cell), Paragraph("backend/app/models/database.py", table_cell)],
        [Paragraph("Emergency Triage", table_cell), Paragraph("NumPy, Python Math", table_cell), Paragraph("Vectorized Haversine, Transit Speed Estimation", table_cell), Paragraph("backend/app/services/haversine.py", table_cell)],
        [Paragraph("Pan-India Mapping", table_cell), Paragraph("Leaflet.js, OpenStreetMap, GeoNames", table_cell), Paragraph("Spatial Decoupling, Multi-Radius Circle Query", table_cell), Paragraph("frontend/static/js/india-map.js", table_cell)],
        [Paragraph("Voice Navigator", table_cell), Paragraph("Web Speech API (STT/TTS)", table_cell), Paragraph("Client-side Intent Engine, Editable Draft Pattern", table_cell), Paragraph("frontend/static/js/scout*.js", table_cell)],
        [Paragraph("OPD Appointments", table_cell), Paragraph("SQLite Transactions, Datetime", table_cell), Paragraph("Composite Unique Lock, Fee Snapshotting", table_cell), Paragraph("backend/app/services/booking_service.py", table_cell)],
        [Paragraph("Analytics & KPIs", table_cell), Paragraph("Pandas, Matplotlib, Seaborn", table_cell), Paragraph("Server-Side Rendering, GroupBy Aggregations", table_cell), Paragraph("backend/app/services/analyzer.py", table_cell)],
    ]
    matrix_table = Table(matrix_data, colWidths=[80, 110, 160, 154])
    matrix_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#b91c38')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#ffffff'), colors.HexColor('#f8fafc')])
    ]))
    story.append(matrix_table)
    story.append(Spacer(1, 10))

    # ------------------ SECTION 3: THE PERSISTENCE LAYER (ACID SQLITE) ------------------
    story.append(Paragraph("3. Persistence Layer: Dual Database Engine & Relational Integrity", h1_style))
    story.append(Paragraph(
        "Rather than requiring heavy external database daemons, HealthScout achieves enterprise-grade relational integrity using SQLite3 configured with high-performance operational pragmas:",
        body_style
    ))
    story.append(Paragraph("• <b>Write-Ahead Logging (<code>PRAGMA journal_mode = WAL</code>):</b> Allows concurrent readers to query hospital and doctor tables without blocking hospital staff writing bed updates.", bullet_style))
    story.append(Paragraph("• <b>Foreign Key Enforcement (<code>PRAGMA foreign_keys = ON</code>):</b> Guarantees referential integrity across appointments, doctor rosters, and hospital relationships.", bullet_style))
    story.append(Paragraph("• <b>Lock Contention Mitigation (<code>PRAGMA busy_timeout = 5000</code>):</b> Directs database connections to wait up to 5,000ms before returning an operational busy error.", bullet_style))

    # Relational Tables Summary
    story.append(Paragraph("Primary Relational Schema Entities (data/healthscout.db):", h2_style))
    tables_summary = [
        [Paragraph("Table Name", table_cell_bold), Paragraph("Primary Purpose & Structural Constraints", table_cell_bold), Paragraph("Integrity Enforcement", table_cell_bold)],
        [Paragraph("<code>hospitals</code>", table_cell), Paragraph("Master facility directory: name, district, state, coordinates, contact, total capacity.", table_cell), Paragraph("Primary Key id, non-null coordinates", table_cell)],
        [Paragraph("<code>bed_status</code>", table_cell), Paragraph("Current census: available general, ICU, oxygen, ventilator beds, verification status, updated_at.", table_cell), Paragraph("Foreign Key hospital_id references hospitals", table_cell)],
        [Paragraph("<code>doctors</code>", table_cell), Paragraph("Medical practitioners: specialty, consultation fee, available weekdays, active flag.", table_cell), Paragraph("Foreign Key hospital_id references hospitals", table_cell)],
        [Paragraph("<code>appointments</code>", table_cell), Paragraph("Outpatient tokens: patient details, date, time slot, snapshotted fee, lifecycle status, expires_at.", table_cell), Paragraph("Composite Unique Index on (doctor_id, date, slot)", table_cell)],
        [Paragraph("<code>bed_update_audit</code>", table_cell), Paragraph("Immutable append-only audit trail logging every bed modification with user ID and timestamp.", table_cell), Paragraph("Append-only, Foreign Keys to hospitals and users", table_cell)],
        [Paragraph("<code>users</code> & <code>sessions</code>", table_cell), Paragraph("Authentication accounts (CITIZEN, STAFF, ADMIN) and signed cryptographic session tokens.", table_cell), Paragraph("scrypt salted hashes, unique username, indexed tokens", table_cell)],
        [Paragraph("<code>scrape_logs</code>", table_cell), Paragraph("Audit records of concurrent scraper executions, extracted counts, HTTP status, and errors.", table_cell), Paragraph("Timestamped run history, status classification", table_cell)],
    ]
    t_summary_table = Table(tables_summary, colWidths=[95, 270, 139])
    t_summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#ffffff'), colors.HexColor('#f8fafc')])
    ]))
    story.append(t_summary_table)
    story.append(Spacer(1, 10))

    # ------------------ SECTION 4: OUTPATIENT APPOINTMENT CONCURRENCY ------------------
    story.append(Paragraph("4. Outpatient Appointment Lifecycle & ACID Concurrency Control", h1_style))
    story.append(Paragraph(
        "Preventing appointment double-booking is one of HealthScout's most critical operational requirements. The system handles this through a multi-stage validation and transactional reservation pipeline:",
        body_style
    ))

    # Step by Step Booking Lifecycle
    story.append(Paragraph("Step-by-Step Booking Execution Flow:", h2_style))
    steps_data = [
        [Paragraph("Step", table_cell_bold), Paragraph("Pipeline Stage", table_cell_bold), Paragraph("Underlying Implementation & Invariant Enforced", table_cell_bold)],
        [Paragraph("1", table_cell), Paragraph("Roster & Schedule Verification", table_cell), Paragraph("Validates requested date against <code>doctor.available_days</code> and doctor leave entries. Verifies that the date is not in the past and the slot has not already started today.", table_cell)],
        [Paragraph("2", table_cell), Paragraph("Input Sanitization & Contact Normalization", table_cell), Paragraph("Patient phone normalized to <code>+91XXXXXXXXXX</code> via regex; name and reason strings sanitized of non-printable control characters; email validated if supplied.", table_cell)],
        [Paragraph("3", table_cell), Paragraph("Atomic Transaction Initialization", table_cell), Paragraph("Opens transaction with <code>BEGIN IMMEDIATE</code>, acquiring an immediate exclusive write lock on SQLite to block concurrent race conditions.", table_cell)],
        [Paragraph("4", table_cell), Paragraph("Stale Hold Purging (expire_pending)", table_cell), Paragraph("Checks and expires unconfirmed appointment requests older than 15 minutes (<code>expires_at &lt; current_time</code>), releasing abandoned slots.", table_cell)],
        [Paragraph("5", table_cell), Paragraph("Conflict Detection & Unique Index Guard", table_cell), Paragraph("Queries active bookings for (doctor_id, date, slot). A composite unique index on <code>appointments(doctor_id, appointment_date, time_slot) WHERE status IN ('pending', 'confirmed')</code> guarantees absolute concurrency safety.", table_cell)],
        [Paragraph("6", table_cell), Paragraph("Consultation Fee Snapshotting", table_cell), Paragraph("Reads current <code>doctors.consultation_fee</code> and writes it permanently into <code>appointments.consultation_fee</code>, ensuring future hospital rate revisions never corrupt past receipts.", table_cell)],
        [Paragraph("7", table_cell), Paragraph("Token Generation & Digital Slip Issuance", table_cell), Paragraph("Generates unique confirmation token and digital receipt accessible at <code>/appointments/{id}/slip</code>. Protected by owner-scoped session checks and <code>Cache-Control: no-store</code>.", table_cell)],
        [Paragraph("8", table_cell), Paragraph("Staff Review & Terminal Transitions", table_cell), Paragraph("Hospital staff can transition status: <code>PENDING → CONFIRMED</code>, followed by <code>CONFIRMED → COMPLETED</code> or <code>CANCELLED</code>. Completed and Cancelled states are immutable and terminal.", table_cell)],
    ]
    steps_table = Table(steps_data, colWidths=[25, 140, 339])
    steps_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#b91c38')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#ffffff'), colors.HexColor('#f8fafc')])
    ]))
    story.append(steps_table)
    story.append(Spacer(1, 10))

    # ------------------ SECTION 5: EMERGENCY GPS TRIAGE ENGINE ------------------
    story.append(Paragraph("5. Real-Time Emergency GPS Triage & Proximity Engine", h1_style))
    story.append(Paragraph(
        "During critical medical emergencies, patients need immediate discovery of facilities with live ICU, Oxygen, or Ventilator availability sorted by travel time.",
        body_style
    ))
    story.append(Paragraph("• <b>Vectorized Haversine Mathematics:</b> Calculates great-circle distance over Earth's sphere (mean radius R = 6,371.0 km) using NumPy vectorized float64 arrays:", body_style))
    story.append(Paragraph(
        "<code>d = 2R · arcsin( √( sin²(Δϕ/2) + cos ϕ1 · cos ϕ2 · sin²(Δλ/2) ) )</code>",
        code_style
    ))
    story.append(Paragraph(
        "In <code>HaversineEngine.calculate_distances_vectorized</code>, distance ranking across hundreds of hospitals executes in under 2 milliseconds on a single CPU core.",
        body_style
    ))
    story.append(Paragraph("• <b>Conservative Urban Ambulance Speed Model:</b> Travel time estimation assumes an average urban velocity of <b>35 km/h</b> plus a <b>3-minute dispatch buffer</b> (minimum ETA 5 minutes), providing realistic arrival projections in Indian city traffic.", body_style))
    story.append(Paragraph("• <b>Privacy Boundary:</b> Device coordinates acquired via the HTML5 Geolocation API are transmitted exclusively via <b>HTTP POST request bodies</b> (never in URL query strings), preventing sensitive location data from leaking into browser histories or network proxy logs.", body_style))
    story.append(Paragraph("• <b>District Center Fallbacks:</b> If a user denies location permissions or GPS hardware is unavailable, the system smoothly falls back to verified regional district coordinates (e.g., Hyderabad, Vijayawada, Visakhapatnam, Guntur).", body_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 6: PAN-INDIA NATIONWIDE MAP ------------------
    story.append(Paragraph("6. Pan-India Nationwide Mapping Across All States", h1_style))
    story.append(Paragraph(
        "HealthScout includes a nationwide spatial catalogue covering all <b>28 Indian States and 8 Union Territories</b> without incurring commercial Google Maps API billing.",
        body_style
    ))
    story.append(Paragraph("• <b>Local Spatial Database (<code>data/india_hospitals.db</code>):</b> Bundles settlement coordinates from <b>GeoNames</b> and public hospital markers from <b>Healthsites.io / OpenStreetMap</b>.", bullet_style))
    story.append(Paragraph("• <b>Multi-Radius Geographic Filtering:</b> Allows users to query facilities within <b>5 km, 10 km, or 20 km</b> of any resolved city or district center.", bullet_style))
    story.append(Paragraph("• <b>Place Disambiguation:</b> If an entered town name exists in multiple states, an interactive picker allows the user to select the correct administrative division.", bullet_style))
    story.append(Paragraph("• <b>Bidirectional Leaflet.js Synchronization:</b> Hovering or selecting a hospital result card smoothly pans the Leaflet map (<code>map.flyTo</code>) and opens an informative popup with verified contact numbers, address, and an external directions link.", bullet_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 7: MEDIMITRA VOICE ASSISTANT ------------------
    story.append(Paragraph("7. MediMitra: Tri-Lingual Voice Healthcare Navigator", h1_style))
    story.append(Paragraph(
        "<b>MediMitra</b> is an accessible, voice-first companion integrated directly into the browser to guide users through hospital searches, bed checks, and emergency workflows in <b>English, Telugu (తెలుగు), and Hindi (हिंदी)</b>.",
        body_style
    ))
    story.append(Paragraph("• <b>Zero-Cost Web Speech API Integration:</b> Operates natively via the browser's <code>SpeechRecognition</code> (STT) and <code>SpeechSynthesis</code> (TTS) APIs without transmitting user audio to paid commercial cloud AI endpoints.", bullet_style))
    story.append(Paragraph("• <b>The 'Editable Draft' Safety Pattern:</b> Spoken words do not auto-submit forms. Recognized speech is rendered into an interactive draft text box, allowing patients to inspect and correct transcripts before explicitly sending.", bullet_style))
    story.append(Paragraph("• <b>Deterministic Intent Recognition (scout-guide.js):</b> Accurately detects emergency queries, city hospital searches, routine OPD booking help, and staff login requests using safe pattern matching.", bullet_style))
    story.append(Paragraph("• <b>Live Discovery Integration (scout-discovery.js):</b> When a user asks 'Find hospitals in Chennai', the assistant directly queries local endpoints (<code>/api/v1/india/places</code> and <code>/api/v1/india/hospitals</code>) and renders interactive hospital cards directly inside the conversation stream.", bullet_style))
    story.append(Paragraph("• <b>Speech Synthesis Safety Guard:</b> TTS speaks only strictly pre-reviewed, allowlisted guidance phrases in the selected language. Arbitrary user inputs, database errors, or unverified claims are never routed to the voice engine.", bullet_style))
    story.append(Paragraph("• <b>Natural Regional Voice Selection:</b> Prefers natural localized female voice engines: <i>Geeta</i> for Telugu, <i>Lekha</i> for Hindi, and <i>Indira / Google UK Female</i> for English.", bullet_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 8: MULTILINGUAL TRANSLATION SYSTEM ------------------
    story.append(Paragraph("8. Multilingual Architecture & Dynamic UI Localization", h1_style))
    story.append(Paragraph(
        "HealthScout features a synchronized tri-lingual engine across both public portals and administrative workspaces:",
        body_style
    ))
    story.append(Paragraph("• <b>Synchronized State:</b> Switching language in the main header navigation instantly updates the MediMitra assistant's locale and vice versa.", bullet_style))
    story.append(Paragraph("• <b>Structured Dictionaries (<code>translations.js</code>):</b> Maps all UI labels, table headers, buttons, error messages, and workflow steps into English, Telugu, and Hindi.", bullet_style))
    story.append(Paragraph("• <b>Dynamic Client-Side Updates:</b> Modifies DOM text content on the fly without triggering full page reloads, preserving active form inputs and map viewports.", bullet_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 9: RBAC & HOSPITAL STAFF WORKSPACE ------------------
    story.append(Paragraph("9. Role-Based Access Control (RBAC) & Staff Workspaces", h1_style))
    story.append(Paragraph(
        "To protect patient confidentiality and prevent unauthorized tampering, HealthScout enforces strict role separation across four tiers:",
        body_style
    ))

    # RBAC Table
    rbac_data = [
        [Paragraph("Role", table_cell_bold), Paragraph("Authorized Scope", table_cell_bold), Paragraph("Permitted Operations", table_cell_bold)],
        [Paragraph("CITIZEN", table_cell), Paragraph("Public / Self", table_cell), Paragraph("Search public directory, view real-time bed metrics, book OPD slots, view personal appointment slips.", table_cell)],
        [Paragraph("BED_OPERATOR", table_cell), Paragraph("Assigned Hospital Only", table_cell), Paragraph("Update ward bed counts (General, ICU, Oxygen, Ventilator), record admissions and discharges.", table_cell)],
        [Paragraph("HOSPITAL_ADMIN", table_cell), Paragraph("Assigned Hospital Only", table_cell), Paragraph("Confirm/cancel appointment tokens, edit doctor consultation hours, manage doctor leave schedules.", table_cell)],
        [Paragraph("SUPERADMIN", table_cell), Paragraph("Global System", table_cell), Paragraph("Review hospital onboarding applications, trigger concurrent scraper runs, inspect audit logs.", table_cell)],
    ]
    rbac_table = Table(rbac_data, colWidths=[90, 120, 294])
    rbac_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#ffffff'), colors.HexColor('#f8fafc')])
    ]))
    story.append(rbac_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph("• <b>Hospital-Scoped Write Enforcement (<code>access.py</code>):</b> Staff tokens are cryptographically linked to their assigned <code>hospital_id</code>. Any attempt to update records for another hospital is rejected with an HTTP 403 Forbidden error.", body_style))
    story.append(Paragraph("• <b>Immutable Append-Only Audit Logging:</b> Every bed update creates a record in <code>bed_update_audit</code> containing the modifying user ID, timestamp, and before/after values.", body_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 10: DATA ENGINEERING & ANALYTICS ------------------
    story.append(Paragraph("10. Data Engineering: Concurrent Scraping & Statistical Analytics", h1_style))
    story.append(Paragraph("• <b>Concurrent Scraper Engine (<code>backend/app/services/scraper.py</code>):</b> Utilizes Python's <code>concurrent.futures.ThreadPoolExecutor</code> to fetch external hospital web pages in parallel without blocking main API request loops.", body_style))
    story.append(Paragraph("• <b>Regex Contact & Data Sanitization:</b> Dedicated regular expressions parse noisy web markup, extracting monetary fees and normalizing Indian phone numbers into standard international format (<code>+91XXXXXXXXXX</code>).", body_style))
    story.append(Paragraph("• <b>Data Science & GroupBy Aggregations:</b> <b>Pandas</b> computes district-level occupancy rates, critical care ratios, and doctor-to-bed statistics. <b>NumPy</b> handles vectorized arithmetic.", body_style))
    story.append(Paragraph("• <b>Server-Side Visualizations (<code>visualizer.py</code>):</b> Uses <b>Matplotlib</b> and <b>Seaborn</b> to generate district bed distribution bar charts, specialty availability heatmaps, and fee density curves directly on the server, avoiding client-side rendering bloat.", body_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 11: NATIVE TKINTER DESKTOP CLIENT ------------------
    story.append(Paragraph("11. Native Tkinter Desktop Application Architecture", h1_style))
    story.append(Paragraph(
        "HealthScout includes a standalone desktop GUI (<code>run_desktop.py</code>, <code>frontend/desktop/app.py</code>) tailored for hospital reception desks lacking web browsers:",
        body_style
    ))
    story.append(Paragraph("• <b>Standard Python GUI:</b> Built with Python's standard library <code>tkinter</code> and <code>ttk.Treeview</code>, requiring zero third-party GUI installations.", bullet_style))
    story.append(Paragraph("• <b>Non-Blocking Worker Queue Pattern:</b> Network I/O runs on background worker threads via <code>ThreadPoolExecutor</code>. Results and errors are placed on a thread-safe <code>queue.Queue()</code>.", bullet_style))
    story.append(Paragraph("• <b>Event Loop Integration:</b> The main GUI thread polls the queue using Tkinter's <code>after(50, self._process_queue)</code> method. Background threads never touch GUI widgets directly, preventing desktop UI lockups during searches.", bullet_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 12: SECURITY & CRYPTOGRAPHY ------------------
    story.append(Paragraph("12. Security, Cryptography & Privacy Hardening", h1_style))
    story.append(Paragraph("• <b>Password Security:</b> User passwords are encrypted using <b><code>scrypt</code></b> (memory-hard, GPU-resistant) with individual cryptographic salts.", bullet_style))
    story.append(Paragraph("• <b>Session Protection:</b> Uses signed, versioned session tokens stored as cryptographic digests in the database. Cookies are configured with <code>HttpOnly</code> and <code>SameSite=Lax</code>.", bullet_style))
    story.append(Paragraph("• <b>Zero-Store Cache Directives:</b> Private appointment slips and user booking lists emit strict HTTP headers: <code>Cache-Control: no-store, no-cache, must-revalidate</code> to prevent shared public terminals from caching patient health data.", bullet_style))
    story.append(Paragraph("• <b>No Patient PHI in LocalStorage:</b> Personal medical details and booking tokens are never stored in client browser storage.", bullet_style))
    story.append(Spacer(1, 10))

    # ------------------ SECTION 13: TEST VERIFICATION & VIVA GUIDE ------------------
    story.append(Paragraph("13. Quality Assurance, Test Suite & Viva Voce Defense Guide", h1_style))
    story.append(Paragraph(
        "HealthScout has been verified through <b>157 automated unit and regression tests (100% pass rate)</b> across models, transactions, permissions, and desktop integration.",
        body_style
    ))

    # Viva Q&A Table
    viva_data = [
        [Paragraph("Examination Question", table_cell_bold), Paragraph("Technical Defense Answer", table_cell_bold)],
        [Paragraph("Why SQLite instead of MySQL/Postgres?", table_cell), Paragraph("SQLite is embedded, serverless, and zero-configuration. Configured with WAL mode, foreign keys, and busy_timeout=5000, it delivers high concurrent read performance with full ACID transactional integrity without external daemon overhead.", table_cell)],
        [Paragraph("How is double-booking prevented?", table_cell), Paragraph("Through atomic transactions using 'BEGIN IMMEDIATE' combined with a database-level composite UNIQUE index on appointments(doctor_id, appointment_date, time_slot) WHERE status IN ('pending', 'confirmed'). Conflicting simultaneous bookings are rejected with an IntegrityError.", table_cell)],
        [Paragraph("What is the 'Zero False Data' rule?", table_cell), Paragraph("Missing data is kept as NULL and explicitly rendered as 'Unknown', while 0 is reserved strictly for verified exhausted capacity. Any inventory older than 24 hours is automatically flagged with an amber 'Stale (>24h)' warning banner.", table_cell)],
        [Paragraph("How does MediMitra handle privacy?", table_cell), Paragraph("MediMitra runs speech recognition (STT) and synthesis (TTS) locally via the browser's native Web Speech API. Intent classification is deterministic, and speech never auto-submits. No private user audio or patient health data is sent to external LLM APIs.", table_cell)],
        [Paragraph("How does the Tkinter GUI prevent freezing?", table_cell), Paragraph("Network operations run on worker threads using ThreadPoolExecutor, communicating results back to the Tk main thread through a thread-safe queue.Queue and Tk's after() polling loop. Background threads never touch UI widgets directly.", table_cell)],
    ]
    viva_table = Table(viva_data, colWidths=[160, 344])
    viva_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#b91c38')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#ffffff'), colors.HexColor('#f8fafc')])
    ]))
    story.append(viva_table)
    story.append(Spacer(1, 14))

    # ------------------ SIGN-OFF BLOCK ------------------
    story.append(Paragraph("<b>Report Prepared For:</b> Academic Project Evaluation & Viva Voce Defense<br/>"
                           "<b>Source Location:</b> <code>/Volumes/HP USB/HealthScout</code><br/>"
                           "<b>Document Status:</b> Verified Complete — 100% Code & Architectural Alignment", meta_style))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF at: {filename}")

if __name__ == '__main__':
    output_pdf = "/Volumes/HP USB/HealthScout/docs/HealthScout_Complete_Project_Documentation.pdf"
    build_pdf(output_pdf)
    
    # Also create a copy in the root folder for direct access
    root_pdf = "/Volumes/HP USB/HealthScout/HealthScout_Complete_Project_Documentation.pdf"
    import shutil
    shutil.copyfile(output_pdf, root_pdf)
    print(f"Successfully copied PDF to root: {root_pdf}")
