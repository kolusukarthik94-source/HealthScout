"""Notification previews and user-initiated WhatsApp sharing.

No provider is configured in this project: the send_* compatibility methods
simulate a message and never report actual delivery or log patient details.
"""

import re
import urllib.parse
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from backend.config import config
from backend.utils.logger import logger
from backend.app.models.entities import Appointment


class NotificationService:
    """Create previews and share links without claiming a message was sent."""

    @staticmethod
    def _status(appointment: Appointment) -> str:
        return appointment.status.value if hasattr(appointment.status, "value") else str(appointment.status)

    @staticmethod
    def _fee(appointment: Appointment, fallback: float) -> float:
        recorded_fee = getattr(appointment, "consultation_fee", None)
        return float(recorded_fee if recorded_fee is not None else fallback)

    @staticmethod
    def send_sms_confirmation(
        appointment: Appointment,
        hospital_name: str,
        doctor_name: str,
        fee: float,
    ) -> Dict[str, Any]:
        """Return an explicitly simulated SMS preview; do not contact a provider."""
        timestamp = datetime.now(timezone.utc).isoformat()
        state = NotificationService._status(appointment)
        sms_text = (
            f"HealthScout: Booking #{appointment.id} status: {state}. "
            f"Patient: {appointment.patient_name}. "
            f"Doctor: {doctor_name}. Hospital: {hospital_name}. "
            f"Date: {appointment.appointment_date} ({appointment.time_slot}). "
            f"Recorded fee: Rs. {NotificationService._fee(appointment, fee):g}. "
            "A pending request is not a hospital-confirmed appointment."
        )
        logger.info("SMS preview generated; no message sent (simulation)")
        return {
            "status": "SIMULATED",
            "delivery_attempted": False,
            "gateway_txn_id": f"SIM-SMS-{appointment.id}",
            "timestamp": timestamp,
            "content": sms_text,
        }

    @staticmethod
    def generate_whatsapp_share_url(
        appointment: Appointment,
        hospital_name: str,
        doctor_name: str,
        specialty: str,
        fee: float,
        base_url: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> str:
        """Prepare a chat message for the user to review and send themselves.

        The linked booking remains protected by owner/staff authorization. The
        message may be shared intentionally, but sharing the URL grants no access.
        """
        base_url = (base_url or config.PUBLIC_BASE_URL).rstrip("/")
        slip_link = f"{base_url}/appointments/{appointment.id}/slip"
        state = NotificationService._status(appointment)
        msg = (
            "🏥 *HealthScout Consultation Request*\n\n"
            f"📋 *Token ID:* #{appointment.id}\n"
            f"*Status:* {state.upper()}\n"
            f"👤 *Patient:* {appointment.patient_name}\n"
            f"👨‍⚕️ *Doctor:* {doctor_name} ({specialty})\n"
            f"🏥 *Hospital:* {hospital_name}\n"
            f"📅 *Date & Slot:* {appointment.appointment_date} ({appointment.time_slot})\n"
            f"💰 *Recorded consultation fee:* ₹{NotificationService._fee(appointment, fee):g}\n\n"
            f"📱 *View booking (authorized sign-in required):*\n{slip_link}\n\n"
            "Pending requests require confirmation from the hospital."
        )
        encoded_text = urllib.parse.quote(msg)
        if phone:
            clean_digits = re.sub(r"[^0-9]", "", str(phone))
            if len(clean_digits) == 10:
                clean_digits = "91" + clean_digits
            if not re.fullmatch(r"[1-9]\d{7,14}", clean_digits):
                raise ValueError("Invalid WhatsApp recipient phone number")
            return f"https://api.whatsapp.com/send?phone={clean_digits}&text={encoded_text}"
        return f"https://api.whatsapp.com/send?text={encoded_text}"

    @staticmethod
    def send_whatsapp_confirmation(
        appointment: Appointment,
        hospital_name: str,
        doctor_name: str,
        specialty: str,
        fee: float,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Simulate a provider integration; no automatic message is delivered."""
        direct_url = NotificationService.generate_whatsapp_share_url(
            appointment, hospital_name, doctor_name, specialty, fee,
            base_url=base_url, phone=appointment.patient_phone,
        )
        share_url = NotificationService.generate_whatsapp_share_url(
            appointment, hospital_name, doctor_name, specialty, fee,
            base_url=base_url,
        )
        logger.info("WhatsApp preview generated; no message sent (simulation)")
        return {
            "status": "SIMULATED",
            "delivery_attempted": False,
            "gateway_txn_id": f"SIM-WA-{appointment.id}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "direct_url": direct_url,
            "share_url": share_url,
        }


notification_service = NotificationService()
