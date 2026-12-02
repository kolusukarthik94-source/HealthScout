"""
HealthScout Export & Reporting Service
Generates PDF reports (ReportLab), Excel workbooks (openpyxl), and CSV files.
"""

import io
import csv
from typing import List, Dict, Any, Optional, Iterable
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from backend.config import config
from backend.utils.logger import logger
from backend.app.models.database import db
from backend.app.models.entities import Appointment
from backend.app.services.analyzer import analytics_engine
from backend.app.services.public_directory import public_hospitals


class ExportService:
    """Enterprise report generator for healthcare data."""

    def generate_csv_report(self) -> str:
        """Export hospitals and bed census to standard CSV string."""
        hospitals = public_hospitals()
        output = io.StringIO()
        writer = csv.writer(output)

        # Header row
        writer.writerow([
            "Hospital ID", "Name", "Code", "District", "State",
            "Phone", "Emergency Phone", "Rating", "Total ICU Beds",
            "Available ICU Beds", "Total General Beds", "Available General Beds",
            "Oxygen Available", "Ventilator Available", "Last Updated"
        ])

        for h in hospitals:
            b = h.bed_status if h.bed_status and h.bed_status.is_usable else None
            writer.writerow([self._safe_csv_cell(value) for value in [
                h.id, h.name, h.code, h.district, h.state,
                h.phone, h.emergency_phone, h.rating,
                b.total_icu_beds if b else None,
                b.available_icu_beds if b else None,
                b.total_general_beds if b else None,
                b.available_general_beds if b else None,
                "Unknown" if b is None else ("Yes" if b.oxygen_available else "No"),
                "Unknown" if b is None else ("Yes" if b.ventilator_available else "No"),
                b.last_updated if b else "",
            ]])

        return output.getvalue()

    @staticmethod
    def _safe_csv_cell(value):
        """Prevent user text from becoming a spreadsheet formula on import."""
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    def generate_appointments_csv(self, appointments: Iterable[Appointment]) -> str:
        """Export only records already scoped by the caller's authorization check."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Booking ID", "Hospital Name", "Doctor Name", "Specialty",
            "Patient Name", "Phone", "Email", "Date", "Time Slot", "Reason", "Status", "Booked At"
        ])
        for a in appointments:
            status_str = a.status.value if hasattr(a.status, "value") else str(a.status)
            writer.writerow([self._safe_csv_cell(value) for value in [
                a.id, a.hospital_name, a.doctor_name, a.doctor_specialty or "",
                a.patient_name, a.patient_phone, a.patient_email or "",
                a.appointment_date, a.time_slot, a.reason, status_str.upper(), a.created_at
            ]])
        return output.getvalue()

    def generate_appointment_qr_base64(
        self,
        appointment_id: int,
        hospital_name: str,
        doctor_name: str,
        patient_name: str,
        status: str = "pending",
    ) -> str:
        """Generate an informational snapshot linking to the protected booking.

        The QR does not authenticate a booking. Current status requires signing
        into the owner/staff account at the linked page. Patient details are not
        embedded in the QR payload.
        """
        import qrcode
        import base64

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        status_value = status.value if hasattr(status, "value") else str(status)
        if status_value not in {"pending", "confirmed", "completed", "cancelled", "expired"}:
            raise ValueError("Unknown appointment status")
        base_url = config.PUBLIC_BASE_URL.rstrip("/")
        payload = (
            "HEALTHSCOUT BOOKING RECORD\n"
            f"TOKEN: #{appointment_id}\n"
            f"STATUS: {status_value.upper()} (snapshot)\n"
            "Current status - authorized sign-in required:\n"
            f"{base_url}/appointments/{appointment_id}/slip"
        )
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#057A55", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"

    def generate_excel_workbook(self) -> io.BytesIO:
        """Generate formatted Excel workbook (.xlsx) with hospitals, bed status, and KPI summary."""
        hospitals = public_hospitals()
        kpis = {k:("Unknown" if v is None else v) for k,v in analytics_engine.get_summary_kpis().items()}

        wb = openpyxl.Workbook()
        
        # Sheet 1: Hospital Bed Census
        ws1 = wb.active
        ws1.title = "Bed Census"

        # Styles
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        center_align = Alignment(horizontal="center", vertical="center")
        thin_border = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            top=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC"),
        )

        headers = [
            "ID", "Hospital Name", "District", "Rating", "Phone",
            "Emergency Phone", "Total ICU", "Avail ICU", "ICU Occupancy %",
            "Total General", "Avail General", "Oxygen", "Ventilator"
        ]
        ws1.append(headers)

        for cell in ws1[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center_align

        for h in hospitals:
            b = h.bed_status if h.bed_status and h.bed_status.is_usable else None
            tot_icu = b.total_icu_beds if b else None
            avail_icu = b.available_icu_beds if b else None
            tot_gen = b.total_general_beds if b else None
            avail_gen = b.available_general_beds if b else None
            occ_rate = b.icu_occupancy_rate if b else None

            row = [
                h.id, h.name, h.district, h.rating, h.phone,
                h.emergency_phone, tot_icu, avail_icu, f"{occ_rate}%" if occ_rate is not None else "Unknown",
                tot_gen, avail_gen,
                "Unknown" if b is None else ("Yes" if b.oxygen_available else "No"),
                "Unknown" if b is None else ("Yes" if b.ventilator_available else "No"),
            ]
            ws1.append([self._safe_csv_cell(value) for value in row])

        for row in ws1.iter_rows(min_row=2, max_row=len(hospitals)+1, min_col=1, max_col=len(headers)):
            for cell in row:
                cell.border = thin_border
                cell.alignment = Alignment(vertical="center")

        # Auto-adjust column widths
        for col in ws1.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            ws1.column_dimensions[col_letter].width = max(max_len + 3, 12)

        # Sheet 2: Executive KPI Summary
        ws2 = wb.create_sheet(title="Executive KPIs")
        ws2.append(["Metric", "Value"])
        ws2["A1"].font = header_font
        ws2["A1"].fill = header_fill
        ws2["B1"].font = header_font
        ws2["B1"].fill = header_fill

        ws2.append(["Total Monitored Hospitals", kpis["total_hospitals"]])
        ws2.append(["Total Regional ICU Beds", kpis["total_icu_beds"]])
        ws2.append(["Available ICU Beds", kpis["available_icu_beds"]])
        ws2.append(["Occupied ICU Beds", kpis["occupied_icu_beds"]])
        ws2.append(["Average ICU Occupancy Rate", f"{kpis['avg_icu_occupancy_pct']}%"])
        ws2.append(["Total General Ward Beds", kpis["total_general_beds"]])
        ws2.append(["Available General Beds", kpis["available_general_beds"]])
        ws2.append(["Active Specialists on Roster", kpis["total_doctors"]])
        ws2.append(["Average Consultation Fee", f"₹{kpis['average_consultation_fee']}"])
        ws2.append(["Report Generated At", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])

        ws2.column_dimensions["A"].width = 30
        ws2.column_dimensions["B"].width = 25

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf

    def generate_pdf_report(self) -> io.BytesIO:
        """Generate professional PDF executive summary report using ReportLab."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        elements = []
        styles = getSampleStyleSheet()

        # Custom paragraph styles
        title_style = ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontSize=22,
            textColor=colors.HexColor("#1E3A8A"),
            spaceAfter=6,
            alignment=1,  # Center
        )
        subtitle_style = ParagraphStyle(
            "DocSubTitle",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#4B5563"),
            spaceAfter=15,
            alignment=1,
        )
        h2_style = ParagraphStyle(
            "Heading2",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#1E3A8A"),
            spaceBefore=12,
            spaceAfter=8,
        )
        body_style = ParagraphStyle(
            "Body",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#1F2937"),
        )

        # Header Title
        elements.append(Paragraph("HealthScout Regional Healthcare Report", title_style))
        elements.append(Paragraph(f"Recorded Bed Census & Resource Summary • Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')}", subtitle_style))
        if config.DEMO_MODE:
            elements.append(Paragraph("DEMONSTRATION DATA - not live hospital availability", styles["Normal"]))
        elements.append(Spacer(1, 10))

        # KPI Metrics Table
        kpis = {k:("Unknown" if v is None else v) for k,v in analytics_engine.get_summary_kpis().items()}
        kpi_data = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total Hospitals", str(kpis["total_hospitals"]), "Total ICU Capacity", str(kpis["total_icu_beds"])],
            ["Available ICU Beds", str(kpis["available_icu_beds"]), "ICU Occupancy %", f"{kpis['avg_icu_occupancy_pct']}%"],
            ["Total General Beds", str(kpis["total_general_beds"]), "Available General Beds", str(kpis["available_general_beds"])],
            ["Active Specialists", str(kpis["total_doctors"]), "Avg Consultation Fee", f"₹{kpis['average_consultation_fee']}"],
        ]
        kpi_table = Table(kpi_data, colWidths=[140, 110, 140, 110])
        kpi_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F9FAFB")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("ALIGN", (1, 1), (1, -1), "CENTER"),
            ("ALIGN", (3, 1), (3, -1), "CENTER"),
        ]))
        elements.append(Paragraph("Executive Summary & Core KPIs", h2_style))
        elements.append(kpi_table)
        elements.append(Spacer(1, 15))

        # Hospital Bed Availability Table
        hospitals = public_hospitals()
        hosp_table_data = [["Hospital Name", "District", "Rating", "Total ICU", "Avail ICU", "Avail Gen"]]
        for h in hospitals[:8]:  # Top 8 facilities to fit on clean layout
            b = h.bed_status if h.bed_status and h.bed_status.is_usable else None
            hosp_table_data.append([
                h.name[:28],
                h.district,
                f"{h.rating} ★" if h.rating is not None else "Not rated",
                str(b.total_icu_beds if b else "Unknown"),
                str(b.available_icu_beds if b else "Unknown"),
                str(b.available_general_beds if b else "Unknown"),
            ])

        hosp_table = Table(hosp_table_data, colWidths=[180, 80, 50, 60, 60, 70])
        hosp_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
            ("ALIGN", (2, 1), (-1, -1), "CENTER"),
        ]))
        elements.append(Paragraph("Hospital Bed Inventory Directory", h2_style))
        elements.append(hosp_table)

        doc.build(elements)
        buf.seek(0)
        return buf


export_service = ExportService()
