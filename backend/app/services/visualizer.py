"""
HealthScout Data Visualization Engine
Fulfills syllabus requirement for Matplotlib and Seaborn data visualization.
Generates publication-quality charts saved to in-memory base64 buffers for web rendering.
"""

import io
import base64
import threading
from functools import wraps
from typing import Dict, Any, Optional
import matplotlib
matplotlib.use("Agg")  # Set headless backend before importing pyplot
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np

from backend.utils.logger import logger
from backend.app.services.analyzer import analytics_engine


_PLOT_LOCK = threading.RLock()


def serialized_plot(method):
    """Matplotlib global state is shared by the server's worker threads."""
    @wraps(method)
    def wrapped(*args, **kwargs):
        with _PLOT_LOCK:
            return method(*args, **kwargs)
    return wrapped


class VisualizerEngine:
    """Matplotlib and Seaborn chart generator for web dashboards and PDF reports."""

    def __init__(self):
        # Configure standard styling
        sns.set_theme(style="whitegrid", palette="muted")
        plt.rcParams.update({
            "font.family": "sans-serif",
            "figure.autolayout": True,
            "figure.titlesize": 14,
            "axes.titlesize": 12,
            "axes.labelsize": 11,
        })

    def _fig_to_base64(self, fig: plt.Figure) -> str:
        """Encode a Matplotlib figure into a Base64 PNG data URI string."""
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)
        encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{encoded}"

    @serialized_plot
    def generate_district_heatmap(self) -> str:
        """
        Generate a Seaborn Heatmap showing Bed Occupancy Rates by District.
        Visualizes regional hospital crowding bottlenecks.
        """
        df = analytics_engine.load_hospitals_dataframe()
        if df.empty:
            return ""

        pivot = df.pivot_table(
            index="district",
            values=["icu_occupancy_pct", "general_occupancy_pct"],
            aggfunc="mean",
        ).rename(columns={
            "icu_occupancy_pct": "ICU Occupancy %",
            "general_occupancy_pct": "General Ward Occupancy %"
        })

        fig, ax = plt.subplots(figsize=(7, 3.8))
        sns.heatmap(
            pivot,
            annot=True,
            fmt=".1f",
            cmap="YlOrRd",
            cbar_kws={"label": "Occupancy Rate (%)"},
            linewidths=1.0,
            linecolor="white",
            ax=ax,
        )
        ax.set_title("Regional Healthcare Occupancy & Crowding Heatmap", fontsize=13, weight="bold", pad=12)
        ax.set_xlabel("Department", fontsize=11, labelpad=8)
        ax.set_ylabel("District", fontsize=11, labelpad=8)

        return self._fig_to_base64(fig)

    @serialized_plot
    def generate_specialty_fee_barplot(self) -> str:
        """
        Generate a Seaborn Barplot comparing average consultation fees across specialties.
        Visualizes healthcare cost transparency.
        """
        df = analytics_engine.load_doctors_dataframe()
        if df.empty:
            return ""

        fig, ax = plt.subplots(figsize=(8, 4.2))
        order = df.groupby("specialty")["consultation_fee"].mean().sort_values(ascending=False).index

        sns.barplot(
            data=df,
            x="consultation_fee",
            y="specialty",
            order=order,
            hue="specialty",
            legend=False,
            palette="Blues_r",
            errorbar=None,
            ax=ax,
        )

        ax.set_title("Average Consultation Fee by Specialty (INR ₹)", fontsize=13, weight="bold", pad=12)
        ax.set_xlabel("Consultation Fee (₹)", fontsize=11, labelpad=8)
        ax.set_ylabel("Medical Specialty", fontsize=11, labelpad=8)

        # Annotate bars with values
        for p in ax.patches:
            width = p.get_width()
            ax.annotate(
                f"₹{int(width)}",
                xy=(width, p.get_y() + p.get_height() / 2),
                xytext=(6, 0),
                textcoords="offset points",
                ha="left",
                va="center",
                fontsize=9,
                weight="bold",
                color="#333333",
            )

        return self._fig_to_base64(fig)

    @serialized_plot
    def generate_bed_census_pie(self) -> str:
        """
        Generate a Matplotlib Donut / Pie Chart showing Available vs Occupied Beds.
        """
        kpis = analytics_engine.get_summary_kpis()
        avail_icu = kpis["available_icu_beds"]
        occ_icu = kpis["occupied_icu_beds"]
        avail_gen = kpis["available_general_beds"]
        occ_gen = kpis["occupied_general_beds"]

        if any(value is None for value in (avail_icu,occ_icu,avail_gen,occ_gen,kpis["total_icu_beds"],kpis["total_general_beds"])):
            return ""
        other = kpis["total_icu_beds"] + kpis["total_general_beds"] - avail_icu - occ_icu - avail_gen - occ_gen
        if avail_icu + occ_icu + avail_gen + occ_gen + other <= 0:
            return ""
        fig, ax = plt.subplots(figsize=(5.5, 4))
        labels = [
            f"Avail ICU ({avail_icu})",
            f"Occupied ICU ({occ_icu})",
            f"Avail General ({avail_gen})",
            f"Occupied General ({occ_gen})",
        ]
        sizes = [avail_icu, occ_icu, avail_gen, occ_gen]
        colors = ["#10B981", "#EF4444", "#3B82F6", "#F59E0B"]
        if other:
            labels.append(f"Cleaning / maintenance ({other})")
            sizes.append(other)
            colors.append("#94A3B8")

        wedges, texts, autotexts = ax.pie(
            sizes,
            autopct="%1.1f%%",
            startangle=140,
            colors=colors,
            pctdistance=0.75,
            wedgeprops=dict(width=0.45, edgecolor="white", linewidth=2),
        )

        ax.legend(wedges, labels, loc="upper center", bbox_to_anchor=(0.5, -0.04), fontsize=8, ncol=2)
        for autotext in autotexts:
            autotext.set_fontsize(9)
            autotext.set_weight("bold")

        ax.set_title("Regional Bed Census Distribution", fontsize=12, weight="bold", pad=10)
        return self._fig_to_base64(fig)

    @serialized_plot
    def generate_forecast_trend_chart(self) -> str:
        """
        Generate a Line Plot showing actual vs projected ICU occupancy rate for the next 6 hours.
        """
        forecast_data = analytics_engine.get_predictive_bed_forecast()
        forecasts = forecast_data.get("forecasts", [])
        if not forecasts:
            return ""

        fig, ax = plt.subplots(figsize=(6, 3.8))
        hours = [0] + [f["horizon_hours"] for f in forecasts]
        rates = [forecast_data["current_rate"]] + [f["projected_occupancy_pct"] for f in forecasts]

        ax.plot(hours, rates, marker="o", color="#057A55", linewidth=2.5, label="Projected Occupancy %")
        ax.axhline(85, color="#DC2626", linestyle="--", alpha=0.7, label="Critical Surge Threshold (85%)")
        ax.fill_between(hours, rates, alpha=0.15, color="#057A55")

        for h, r in zip(hours, rates):
            ax.annotate(f"{r}%", (h, r), textcoords="offset points", xytext=(0, 7), ha="center", weight="bold", fontsize=9)

        ax.set_title("Illustrative ICU Occupancy Scenario (Next 6 Hours)", fontsize=11, weight="bold", pad=10)
        ax.set_xlabel("Time Horizon (Hours Ahead)", fontsize=10)
        ax.set_ylabel("Occupancy Rate (%)", fontsize=10)
        ax.set_ylim(0, 105)
        ax.legend(loc="lower right", fontsize=8)
        return self._fig_to_base64(fig)

    @serialized_plot
    def generate_current_report(self, data, kind):
        """Generate a downloadable snapshot only when requested, from live-report data."""
        if kind == 'beds':
            rows=sorted([r for r in data['hospitals'] if r['current']],key=lambda r:r['available'],reverse=True)[:25]
            labels=[r['name'] for r in rows];values=[r['available'] for r in rows]
            title=f"Reported ready {data['filters']['ward'].upper()} beds (up to 25 hospitals)"
        else:
            labels=[r['specialty'] for r in data['fees']];values=[r['average'] for r in data['fees']]
            title='Recorded average consultation fees (INR)'
        if not labels:return None
        fig,ax=plt.subplots(figsize=(9,max(3,len(labels)*.42)))
        try:
            sns.barplot(x=values,y=labels,color='#B91C38',errorbar=None,ax=ax)
            ax.set_title(title);ax.set_xlabel('Beds' if kind=='beds' else 'INR');ax.set_ylabel('')
            stamp=pd.to_datetime(data['generated_at'],unit='s',utc=True).strftime('%Y-%m-%d %H:%M UTC')
            fig.text(.02,.01,('Sample data · ' if data['demo_mode'] else '')+'Generated '+stamp,fontsize=8)
            output=io.BytesIO();fig.savefig(output,format='png',dpi=130,bbox_inches='tight')
            return output.getvalue()
        finally:plt.close(fig)

    def get_all_dashboard_charts(self) -> Dict[str, str]:
        """Generate all required visual charts for the analytics dashboard."""
        return {
            "heatmap": self.generate_district_heatmap(),
            "fee_chart": self.generate_specialty_fee_barplot(),
            "census_pie": self.generate_bed_census_pie(),
            "forecast_chart": self.generate_forecast_trend_chart(),
        }


# Singleton visualizer instance
visualizer_engine = VisualizerEngine()
