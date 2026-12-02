"""
HealthScout Data Analysis Engine
Fulfills syllabus requirement for Pandas DataFrames and NumPy numerical analysis.
Extracts SQL data, performs statistical aggregation, data imputation, and metric computation.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

from backend.utils.logger import logger
from backend.app.models.database import db
from backend.config import config
from backend.app.services.public_directory import public_hospitals


class AnalyticsEngine:
    """Pandas and NumPy analytics pipeline for regional healthcare metrics."""

    def load_hospitals_dataframe(self) -> pd.DataFrame:
        """Load hospitals joined with bed statuses into a Pandas DataFrame."""
        with db.get_connection() as conn:
            query = """
                SELECT 
                    h.id, h.name, h.district, h.state, h.latitude, h.longitude,
                    h.rating, b.total_icu_beds, b.available_icu_beds,
                    b.total_general_beds, b.available_general_beds,
                    b.oxygen_available, b.ventilator_available,
                    b.cleaning_icu_beds,b.cleaning_general_beds,b.maintenance_icu_beds,b.maintenance_general_beds
                FROM hospitals h
                LEFT JOIN bed_status b ON h.id = b.hospital_id;
            """
            df = pd.read_sql_query(query, conn)

        if not config.SHOW_DEMO_DIRECTORY:
            ids={h.id for h in public_hospitals()}
            df=df[df["id"].isin(ids)].copy()
            df["rating"]=np.nan

        # Impute missing values using Pandas (fulfilling syllabus requirement)
        df["total_icu_beds"] = df["total_icu_beds"].fillna(0)
        df["available_icu_beds"] = df["available_icu_beds"].fillna(0)
        df["total_general_beds"] = df["total_general_beds"].fillna(0)
        df["available_general_beds"] = df["available_general_beds"].fillna(0)

        # Compute derived metrics
        df["occupied_icu_beds"] = df["total_icu_beds"] - df["available_icu_beds"] - df["cleaning_icu_beds"].fillna(0) - df["maintenance_icu_beds"].fillna(0)
        df["occupied_general_beds"] = df["total_general_beds"] - df["available_general_beds"] - df["cleaning_general_beds"].fillna(0) - df["maintenance_general_beds"].fillna(0)
        
        # NumPy vectorized condition to prevent division by zero
        df["icu_occupancy_pct"] = np.where(
            df["total_icu_beds"] > 0,
            np.round((df["occupied_icu_beds"] / df["total_icu_beds"]) * 100.0, 1),
            0.0
        )
        df["general_occupancy_pct"] = np.where(
            df["total_general_beds"] > 0,
            np.round((df["occupied_general_beds"] / df["total_general_beds"]) * 100.0, 1),
            0.0
        )

        if not config.SHOW_DEMO_DIRECTORY:
            usable_ids={h.id for h in public_hospitals() if h.bed_status and h.bed_status.is_usable}
            columns=[name for name in df.columns if name.endswith(('_beds','_occupancy_pct'))]
            df.loc[~df['id'].isin(usable_ids),columns]=np.nan
        return df

    def load_doctors_dataframe(self) -> pd.DataFrame:
        """Load doctor rosters joined with hospital metadata into a Pandas DataFrame."""
        with db.get_connection() as conn:
            query = """
                SELECT 
                    d.id, d.name as doctor_name, d.specialty, d.qualification,
                    d.experience_years, d.consultation_fee,
                    h.id as hospital_id, h.name as hospital_name, h.district
                FROM doctors d
                JOIN hospitals h ON d.hospital_id = h.id WHERE d.is_active=1;
            """
            df = pd.read_sql_query(query, conn)

        if not config.SHOW_DEMO_DIRECTORY:
            ids={h.id for h in public_hospitals()}
            df=df[df["hospital_id"].isin(ids)].copy()

        # Impute any missing consultation fees with median fee of that specialty
        df["consultation_fee"] = df.groupby("specialty")["consultation_fee"].transform(
            lambda x: x.fillna(x.median())
        )
        return df

    def get_summary_kpis(self) -> Dict[str, Any]:
        """Compute high-level executive KPI indicators across all facilities."""
        df_hosp = self.load_hospitals_dataframe()
        df_docs = self.load_doctors_dataframe()

        total_hospitals = int(len(df_hosp))
        total_icu = int(df_hosp["total_icu_beds"].sum())
        available_icu = int(df_hosp["available_icu_beds"].sum())
        total_gen = int(df_hosp["total_general_beds"].sum())
        available_gen = int(df_hosp["available_general_beds"].sum())
        
        avg_icu_occupancy = float(np.round(df_hosp["icu_occupancy_pct"].mean(), 1)) if total_hospitals > 0 else 0.0
        total_doctors = int(len(df_docs))
        avg_fee = float(np.round(df_docs["consultation_fee"].mean(), 1)) if total_doctors > 0 else 0.0

        usable = [h.bed_status for h in public_hospitals()
                  if h.bed_status and h.bed_status.is_usable]
        result = {
            "usable_available_icu_beds": sum(b.available_icu_beds for b in usable),
            "census_expires_at": min((b.expires_at for b in usable), default=None),
            "hospitals_with_usable_census": len(usable),
            "total_hospitals": total_hospitals,
            "total_icu_beds": total_icu,
            "available_icu_beds": available_icu,
            "occupied_icu_beds": int(df_hosp["occupied_icu_beds"].sum()),
            "total_general_beds": total_gen,
            "available_general_beds": available_gen,
            "occupied_general_beds": int(df_hosp["occupied_general_beds"].sum()),
            "avg_icu_occupancy_pct": avg_icu_occupancy,
            "total_doctors": total_doctors,
            "average_consultation_fee": avg_fee,
        }

        if not config.SHOW_DEMO_DIRECTORY:
            for kind in ('icu','general'):
                for category in ('total','available'):
                    result[f'{category}_{kind}_beds']=sum(getattr(b,f'{category}_{kind}_beds') for b in usable) if usable else None
                result[f'occupied_{kind}_beds']=sum(getattr(b,f'total_{kind}_beds')-sum(getattr(b,f'{s}_{kind}_beds') for s in ('available','cleaning','maintenance')) for b in usable) if usable else None
            result['usable_available_icu_beds']=result['available_icu_beds']
            result['avg_icu_occupancy_pct']=round(float(np.mean([b.icu_occupancy_rate for b in usable])),1) if usable else None
            result['average_consultation_fee']=avg_fee if total_doctors else None
        return result

    def get_district_aggregation(self) -> List[Dict[str, Any]]:
        """Group hospital data by district using Pandas groupby."""
        df = self.load_hospitals_dataframe()
        if df.empty:
            return []

        grouped = df.groupby("district").agg(
            hospital_count=("id", "count"),
            total_icu=("total_icu_beds", lambda values: values.sum(min_count=1)),
            available_icu=("available_icu_beds", lambda values: values.sum(min_count=1)),
            occupied_icu=("occupied_icu_beds", lambda values: values.sum(min_count=1)),
            total_gen=("total_general_beds", lambda values: values.sum(min_count=1)),
            available_gen=("available_general_beds", lambda values: values.sum(min_count=1)),
            avg_rating=("rating", "mean"),
        ).reset_index()

        grouped["avg_rating"] = grouped["avg_rating"].round(2)
        grouped["icu_occupancy_pct"] = np.where(grouped["total_icu"] > 0,
            np.round(grouped["occupied_icu"] /
                     grouped["total_icu"].replace(0, np.nan) * 100.0, 1), 0.0)
        grouped.loc[grouped["total_icu"].isna(),"icu_occupancy_pct"]=np.nan
        # Unrated newly registered hospitals must serialize as null, not NaN.
        return grouped.astype(object).where(pd.notnull(grouped), None).to_dict(orient="records")

    def get_specialty_breakdown(self) -> List[Dict[str, Any]]:
        """Group doctors by specialty computing averages and price ranges."""
        df = self.load_doctors_dataframe()
        if df.empty:
            return []

        grouped = df.groupby("specialty").agg(
            doctor_count=("id", "count"),
            avg_fee=("consultation_fee", "mean"),
            min_fee=("consultation_fee", "min"),
            max_fee=("consultation_fee", "max"),
            avg_exp=("experience_years", "mean"),
        ).reset_index()

        grouped["avg_fee"] = grouped["avg_fee"].round(0)
        grouped["avg_exp"] = grouped["avg_exp"].round(1)
        return grouped.sort_values(by="doctor_count", ascending=False).to_dict(orient="records")

    def get_predictive_bed_forecast(self) -> Dict[str, Any]:
        """
        Illustrative scenario: adds a fixed 2.2 occupancy percentage points per hour.
        This demonstration is not a trained model and is not a clinical prediction.
        """
        df = self.load_hospitals_dataframe()
        if not config.SHOW_DEMO_DIRECTORY:df=df.dropna(subset=["available_icu_beds","total_icu_beds"])
        if df.empty:
            return {"forecasts": [], "surge_status": "UNKNOWN", "current_rate": None}

        tot_icu = int(df["total_icu_beds"].sum())
        avail_icu = int(df["available_icu_beds"].sum())
        occ_icu = int(df["occupied_icu_beds"].sum())
        current_rate = round((occ_icu / tot_icu * 100.0) if tot_icu > 0 else 0.0, 1)

        forecasts = []
        for hours in [2, 4, 6]:
            surge_delta = round(hours * 2.2, 1)
            projected_rate = min(100.0, round(current_rate + surge_delta, 1))
            projected_avail = max(0, int(tot_icu * (1.0 - projected_rate / 100.0)))
            forecasts.append({
                "horizon_hours": hours,
                "label": f"+{hours} Hours",
                "projected_occupancy_pct": projected_rate,
                "projected_avail_icu": projected_avail,
                "risk_level": "CRITICAL" if projected_rate >= 85 else ("WARNING" if projected_rate >= 70 else "STABLE"),
            })

        surge_status = "MODERATE SURGE" if current_rate >= 70 else "STABLE"
        if current_rate >= 85:
            surge_status = "CRITICAL PEAK SURGE"

        return {
            "current_rate": current_rate,
            "total_icu": tot_icu,
            "current_available_icu": avail_icu,
            "surge_status": surge_status,
            "forecasts": forecasts,
        }


# Singleton instance
analytics_engine = AnalyticsEngine()
