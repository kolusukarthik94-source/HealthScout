"""
HealthScout Domain Entities and Data Transfer Objects
Implements Python Enums, Dataclasses, and Pydantic schemas with full type hints.
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel, Field, model_validator, computed_field
from backend.config import config


class UserRole(str, Enum):
    CITIZEN = "citizen"
    HOSPITAL_ADMIN = "hospital_admin"
    SUPERADMIN = "superadmin"
    BED_OPERATOR = "bed_operator"
    RECEPTIONIST = "receptionist"


class SpecialtyCategory(str, Enum):
    CARDIOLOGY = "Cardiology"
    ORTHOPEDICS = "Orthopedics"
    OPHTHALMOLOGY = "Ophthalmology"
    PEDIATRICS = "Pediatrics"
    NEUROLOGY = "Neurology"
    GENERAL_MEDICINE = "General Medicine"
    PULMONOLOGY = "Pulmonology"
    GYNECOLOGY = "Gynecology"
    EMERGENCY_CARE = "Emergency Care"


class AppointmentStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


# ==========================================
# Domain Schemas (Pydantic / Dataclasses)
# ==========================================

class BedStatus(BaseModel):
    id: Optional[int] = None
    hospital_id: int
    total_icu_beds: int = Field(default=0, ge=0)
    available_icu_beds: int = Field(default=0, ge=0)
    total_general_beds: int = Field(default=0, ge=0)
    available_general_beds: int = Field(default=0, ge=0)
    cleaning_icu_beds: int = Field(default=0, ge=0)
    cleaning_general_beds: int = Field(default=0, ge=0)
    maintenance_icu_beds: int = Field(default=0, ge=0)
    maintenance_general_beds: int = Field(default=0, ge=0)
    oxygen_available: bool = True
    ventilator_available: bool = True
    last_updated: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    data_source: str = "unknown"

    @model_validator(mode="after")
    def validate_capacity(self):
        if self.available_icu_beds > self.total_icu_beds or self.available_general_beds > self.total_general_beds:
            raise ValueError("Available beds cannot exceed total capacity")
        for kind in ("icu", "general"):
            if sum(getattr(self, f"{state}_{kind}_beds") for state in ("available", "cleaning", "maintenance")) > getattr(self, f"total_{kind}_beds"):
                raise ValueError("Bed categories exceed total capacity")
        return self

    @computed_field
    @property
    def is_fresh(self) -> bool:
        try:
            observed = datetime.fromisoformat(self.last_updated)
            if observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - observed).total_seconds()
            return 0 <= age <= config.BED_MAX_AGE_MINUTES * 60
        except (ValueError, TypeError):
            return False

    @computed_field
    @property
    def is_usable(self) -> bool:
        allowed = {"staff", "scrape"} | ({"demo"} if config.DEMO_MODE else set())
        return self.is_fresh and self.data_source in allowed

    @property
    def expires_at(self) -> float:
        if not self.is_usable:
            return 0
        observed = datetime.fromisoformat(self.last_updated)
        if observed.tzinfo is None:
            observed = observed.replace(tzinfo=timezone.utc)
        return observed.timestamp() + config.BED_MAX_AGE_MINUTES * 60

    @property
    def icu_occupancy_rate(self) -> float:
        if self.total_icu_beds <= 0:
            return 0.0
        occupied = self.total_icu_beds - self.available_icu_beds - self.cleaning_icu_beds - self.maintenance_icu_beds
        return round((occupied / self.total_icu_beds) * 100, 1)

    @property
    def general_occupancy_rate(self) -> float:
        if self.total_general_beds <= 0:
            return 0.0
        occupied = self.total_general_beds - self.available_general_beds - self.cleaning_general_beds - self.maintenance_general_beds
        return round((occupied / self.total_general_beds) * 100, 1)


class Doctor(BaseModel):
    id: Optional[int] = None
    hospital_id: int
    name: str
    specialty: str
    qualification: str = "MBBS, MD"
    experience_years: int = Field(default=5, ge=0)
    consultation_fee: float = Field(default=500.0, ge=0.0)
    available_days: str = "Mon - Sat"
    contact_phone: Optional[str] = None
    is_active: bool = True
    schedule_json: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class Hospital(BaseModel):
    id: Optional[int] = None
    name: str
    code: str
    address: str
    district: str
    state: str = "Telangana"
    latitude: float
    longitude: float
    phone: str
    emergency_phone: str
    email: Optional[str] = None
    rating: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    website: Optional[str] = None
    is_verified: bool = True
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    @computed_field
    @property
    def directory_source(self) -> Optional[Dict[str, Any]]:
        from backend.app.services.official_directory import source_for
        return source_for(self.code)

    # Associated runtime relations
    bed_status: Optional[BedStatus] = None
    doctors: List[Doctor] = Field(default_factory=list)

    @property
    def has_icu_available(self) -> bool:
        if self.bed_status and self.bed_status.available_icu_beds > 0:
            return True
        return False


class User(BaseModel):
    id: Optional[int] = None
    username: str
    email: str
    password_hash: str
    full_name: str
    is_active: bool = True
    role: UserRole = UserRole.CITIZEN
    hospital_id: Optional[int] = None
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class Appointment(BaseModel):
    id: Optional[int] = None
    expires_at: Optional[int] = None
    user_id: Optional[int] = None
    consultation_fee: Optional[float] = Field(default=None, ge=0)
    hospital_id: int
    doctor_id: int
    patient_name: str
    patient_phone: str
    patient_email: Optional[str] = None
    appointment_date: str
    time_slot: str
    reason: str
    status: AppointmentStatus = AppointmentStatus.PENDING
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    # Joined helper fields
    hospital_name: Optional[str] = None
    doctor_name: Optional[str] = None
    doctor_specialty: Optional[str] = None

    @property
    def specialty(self) -> Optional[str]:
        return self.doctor_specialty



class TriageResult(BaseModel):
    """Result of emergency 1-tap SOS triage query."""
    hospital: Hospital
    distance_km: float
    eta_minutes: int
    has_icu: bool
    available_icu_beds: int
    direct_call_url: str
    google_maps_url: str
