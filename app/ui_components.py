from __future__ import annotations

import html
import math
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd

from app.guided_optimizer import hover_margin_display, hover_margin_kg
from mhd_saucer.scale_domain import classify_scale


PRIMARY_NAV_SECTIONS = (
    "Start Here",
    "Compare",
    "Explore",
    "Heatmaps",
    "Candidates",
    "Measurement Plan",
    "Scientific Status",
    "Advanced",
)

PRIMARY_CANDIDATE_COLUMNS = (
    "rank",
    "feasibility_label",
    "diameter_m",
    "scale_class_label",
    "plasma_method",
    "magnetic_system",
    "current_drive",
    "power_architecture",
    "lift_mass_equivalent_kg",
    "total_power_kW",
    "estimated_build_cost_usd",
    "lift_kg_per_kW",
    "tethered_hover_margin_kg",
    "authoritative_candidate_state",
    "bottleneck",
)


DESIGN_CSS = """
<style>
:root {
  --mhd-bg: #070a0f;
  --mhd-panel: #101720;
  --mhd-panel-2: #131c28;
  --mhd-border: rgba(148, 163, 184, 0.22);
  --mhd-text: #e5edf7;
  --mhd-muted: #8ea0b8;
  --mhd-cyan: #38bdf8;
  --mhd-teal: #2dd4bf;
  --mhd-amber: #f59e0b;
  --mhd-red: #fb7185;
}
.stApp {
  background: #080d13;
  color: var(--mhd-text);
}
[data-testid="stSidebar"] {
  background: #0a1017;
  border-right: 1px solid var(--mhd-border);
}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
  color: #dbeafe;
  letter-spacing: 0;
}
[data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] label {
  font-size: 0.86rem;
}
[data-testid="stSidebar"] div[data-testid="stExpander"] {
  margin-bottom: 0.2rem;
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
  gap: 0.4rem;
}
[data-testid="stSidebar"] .stSelectbox,
[data-testid="stSidebar"] .stButton,
[data-testid="stSidebar"] .stMarkdown {
  margin-bottom: 0;
}
.block-container {
  padding-top: 4.5rem;
  padding-bottom: 3rem;
  max-width: 1540px;
}
.mhd-hero, .mhd-panel, .mhd-chart-shell, .mhd-recommendation {
  background: #101720;
  border: 1px solid var(--mhd-border);
  border-radius: 8px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.24);
}
.mhd-hero {
  padding: 0.78rem 0.9rem 0.7rem;
  margin-bottom: 0.45rem;
}
.mhd-title {
  font-size: clamp(1.5rem, 2.2vw, 2.15rem);
  line-height: 1.05;
  font-weight: 760;
  letter-spacing: 0;
  color: #f8fbff;
}
.mhd-subtitle {
  margin-top: 0.35rem;
  color: var(--mhd-muted);
  font-size: 0.9rem;
}
.mhd-badge-row, .mhd-card-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.42rem;
}
.mhd-sticky-kpi {
  margin: 0.4rem 0 0.62rem;
  padding: 0.38rem;
  border: 1px solid rgba(56, 189, 248, 0.22);
  border-radius: 8px;
  background: rgba(8, 13, 19, 0.94);
  backdrop-filter: blur(10px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
}
div[data-testid="stElementContainer"]:has(.mhd-sticky-kpi) {
  position: sticky;
  top: 4rem;
  z-index: 90;
}
.mhd-sticky-kpi .mhd-card-grid {
  gap: 0.38rem;
}
.mhd-sticky-kpi .mhd-metric-card {
  min-width: 104px;
  flex: 1 1 104px;
  padding: 0.42rem 0.52rem;
  border-radius: 6px;
}
.mhd-sticky-kpi .mhd-metric-label {
  font-size: 0.58rem;
}
.mhd-sticky-kpi .mhd-metric-value {
  font-size: clamp(0.8rem, 0.95vw, 1rem);
}
@media (max-width: 900px) {
  div[data-testid="stElementContainer"]:has(.mhd-sticky-kpi) {
    top: 4rem;
  }
  .mhd-sticky-kpi .mhd-metric-card {
    min-width: 92px;
  }
}
@media (max-width: 600px) {
  div[data-testid="stElementContainer"]:has(.mhd-sticky-kpi) {
    position: relative;
    top: auto;
    z-index: 1;
  }
  .mhd-sticky-kpi .mhd-metric-card {
    min-width: 0;
    flex: 1 1 calc(50% - 0.38rem);
  }
  .mhd-title { font-size: 1.35rem; }
  .mhd-badge { font-size: 0.68rem; }
}
.mhd-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  border-radius: 999px;
  border: 1px solid var(--mhd-border);
  padding: 0.26rem 0.52rem;
  background: rgba(15, 23, 42, 0.9);
  color: #dbeafe;
  font-size: 0.73rem;
}
.mhd-badge.good { border-color: rgba(45, 212, 191, 0.45); color: #99f6e4; }
.mhd-badge.near { border-color: rgba(56, 189, 248, 0.55); color: #bae6fd; }
.mhd-badge.warn { border-color: rgba(245, 158, 11, 0.45); color: #fde68a; }
.mhd-badge.bad { border-color: rgba(251, 113, 133, 0.45); color: #fecdd3; }
.mhd-section-header {
  margin: 1.15rem 0 0.7rem;
  display: flex;
  justify-content: space-between;
  align-items: end;
  gap: 1rem;
}
.mhd-section-header h2 {
  margin: 0;
  color: #f8fbff;
  font-size: 1.35rem;
  letter-spacing: 0;
}
.mhd-section-header p {
  margin: 0.18rem 0 0;
  color: var(--mhd-muted);
  font-size: 0.9rem;
}
.mhd-metric-card {
  flex: 1 1 150px;
  min-width: 150px;
  padding: 0.92rem 1rem;
  border-radius: 8px;
  background: #0c131c;
  border: 1px solid var(--mhd-border);
}
.mhd-metric-label {
  color: var(--mhd-muted);
  text-transform: uppercase;
  font-size: 0.68rem;
  letter-spacing: 0;
}
.mhd-metric-value {
  margin-top: 0.3rem;
  color: #f8fbff;
  font-size: clamp(1rem, 1.4vw, 1.55rem);
  line-height: 1;
  font-weight: 720;
  overflow-wrap: anywhere;
}
.mhd-metric-unit {
  color: var(--mhd-muted);
  font-size: 0.76rem;
  margin-left: 0.18rem;
}
.mhd-metric-card.good { border-color: rgba(45, 212, 191, 0.55); }
.mhd-metric-card.warn { border-color: rgba(245, 158, 11, 0.55); }
.mhd-metric-card.bad { border-color: rgba(251, 113, 133, 0.55); }
.mhd-recommendation {
  padding: 1rem 1.05rem;
  margin: 0.7rem 0 1rem;
  border-color: rgba(56, 189, 248, 0.34);
}
.mhd-cockpit-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.72rem;
  margin: 0.55rem 0 0.85rem;
}
.mhd-cockpit-card {
  min-width: 0;
  padding: 0.85rem 0.9rem;
  background: #0d151f;
  border: 1px solid var(--mhd-border);
  border-radius: 8px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
}
.mhd-cockpit-card.good { border-color: rgba(45, 212, 191, 0.48); }
.mhd-cockpit-card.near { border-color: rgba(56, 189, 248, 0.55); }
.mhd-cockpit-card.warn { border-color: rgba(245, 158, 11, 0.48); }
.mhd-cockpit-card.bad { border-color: rgba(251, 113, 133, 0.48); }
.mhd-cockpit-card h3 {
  margin: 0.22rem 0 0.58rem;
  color: #f8fbff;
  font-size: 1rem;
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.mhd-guided-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.72rem;
  margin: 0.6rem 0 1rem;
}
.mhd-guided-card {
  min-width: 0;
  height: 100%;
  padding: 0.82rem;
  background: #0d151f;
  border: 1px solid var(--mhd-border);
  border-radius: 8px;
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.2);
}
.mhd-guided-card.good { border-color: rgba(45, 212, 191, 0.55); }
.mhd-guided-card.near { border-color: rgba(56, 189, 248, 0.55); }
.mhd-guided-card.warn { border-color: rgba(245, 158, 11, 0.55); }
.mhd-guided-card.bad { border-color: rgba(244, 63, 94, 0.62); }
.mhd-guided-card.unknown { border-color: rgba(148, 163, 184, 0.38); }
.mhd-guided-card h3 {
  margin: 0.2rem 0 0.15rem;
  color: #f8fbff;
  font-size: 1rem;
  line-height: 1.2;
  overflow-wrap: anywhere;
}
.mhd-guided-best-for {
  min-height: 2.2rem;
  margin-bottom: 0.55rem;
  color: #9fb2ca;
  font-size: 0.78rem;
  line-height: 1.35;
}
.mhd-guided-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.35rem 0.55rem;
}
.mhd-guided-field span {
  display: block;
  color: var(--mhd-muted);
  font-size: 0.62rem;
  text-transform: uppercase;
}
.mhd-guided-field strong {
  display: block;
  margin-top: 0.08rem;
  color: #edf6ff;
  font-size: 0.78rem;
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.mhd-guided-explanation {
  margin-top: 0.62rem;
  padding-top: 0.55rem;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
  color: #b6c7dc;
  font-size: 0.76rem;
  line-height: 1.4;
}
.mhd-semantic-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin: 0.25rem 0 0.65rem;
}
.mhd-semantic-key {
  padding: 0.2rem 0.45rem;
  border: 1px solid var(--mhd-border);
  border-radius: 6px;
  color: #cbd5e1;
  font-size: 0.7rem;
}
.mhd-semantic-key.good { border-color: rgba(45, 212, 191, 0.55); color: #99f6e4; }
.mhd-semantic-key.warn { border-color: rgba(245, 158, 11, 0.55); color: #fde68a; }
.mhd-semantic-key.bad { border-color: rgba(244, 63, 94, 0.62); color: #fecdd3; }
.mhd-semantic-key.unknown { color: #94a3b8; }
.mhd-infographic {
  display: grid;
  grid-template-columns: minmax(300px, 0.9fr) minmax(0, 1.35fr);
  gap: 0.8rem;
  margin: 0.55rem 0 0.9rem;
  padding: 0.82rem;
  background: #0d151f;
  border: 1px solid rgba(56, 189, 248, 0.35);
  border-radius: 8px;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.24);
}
.mhd-scale-stage {
  position: relative;
  align-self: start;
  height: 250px;
  min-height: 250px;
  overflow: hidden;
  background: #09111a;
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 6px;
}
.mhd-scale-stage::after {
  content: "";
  position: absolute;
  left: 1rem;
  right: 1rem;
  bottom: 39px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.34);
}
.mhd-scale-frame-note {
  position: absolute;
  top: 8px;
  left: 10px;
  right: 10px;
  z-index: 3;
  color: #bae6fd;
  font-size: 0.68rem;
  line-height: 1.25;
  text-align: center;
}
.mhd-saucer-visual {
  position: absolute;
  left: 58%;
  bottom: 54px;
  width: var(--saucer-width);
  max-width: 235px;
  height: var(--saucer-height);
  transform: translateX(-50%);
}
.mhd-saucer-disc {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 46%;
  background: #26384a;
  border: 1px solid #67e8f9;
  border-radius: 50%;
  box-shadow: 0 6px 18px rgba(34, 211, 238, 0.16);
}
.mhd-saucer-dome {
  position: absolute;
  left: 27%;
  right: 27%;
  bottom: 36%;
  height: 52%;
  background: #172535;
  border: 1px solid #38bdf8;
  border-bottom: 0;
  border-radius: 50% 50% 20% 20%;
}
.mhd-saucer-core {
  position: absolute;
  left: 43%;
  right: 43%;
  bottom: 15%;
  height: 16%;
  background: #2dd4bf;
  border-radius: 50%;
}
.mhd-human {
  position: absolute;
  left: 30px;
  bottom: 44px;
  width: 34px;
  height: 102px;
  transform: scale(var(--human-scale));
  transform-origin: left bottom;
}
.mhd-human-head {
  position: absolute;
  left: 10px;
  top: 0;
  width: 14px;
  height: 14px;
  background: #dbeafe;
  border-radius: 50%;
}
.mhd-human-body {
  position: absolute;
  left: 12px;
  top: 16px;
  width: 10px;
  height: 43px;
  background: #94a3b8;
  border-radius: 4px;
}
.mhd-human-arm,
.mhd-human-leg {
  position: absolute;
  width: 6px;
  background: #94a3b8;
  border-radius: 3px;
  transform-origin: top center;
}
.mhd-human-arm { top: 20px; height: 38px; }
.mhd-human-arm.left { left: 11px; transform: rotate(22deg); }
.mhd-human-arm.right { right: 11px; transform: rotate(-22deg); }
.mhd-human-leg { top: 55px; height: 46px; }
.mhd-human-leg.left { left: 13px; transform: rotate(10deg); }
.mhd-human-leg.right { right: 13px; transform: rotate(-10deg); }
.mhd-human-measure {
  position: absolute;
  left: 18px;
  bottom: 44px;
  height: var(--human-height);
  min-height: 2px;
  border-left: 2px solid #e0f2fe;
}
.mhd-human-measure::before,
.mhd-human-measure::after {
  content: "";
  position: absolute;
  left: -4px;
  width: 8px;
  border-top: 1px solid #e0f2fe;
}
.mhd-human-measure::before { top: 0; }
.mhd-human-measure::after { bottom: 0; }
.mhd-saucer-measure {
  position: absolute;
  left: 58%;
  bottom: 45px;
  width: var(--saucer-width);
  max-width: 235px;
  border-bottom: 1px solid #67e8f9;
  transform: translateX(-50%);
}
.mhd-saucer-measure::before,
.mhd-saucer-measure::after {
  content: "";
  position: absolute;
  bottom: -4px;
  height: 8px;
  border-left: 1px solid #67e8f9;
}
.mhd-saucer-measure::before { left: 0; }
.mhd-saucer-measure::after { right: 0; }
.mhd-scale-label {
  position: absolute;
  bottom: 8px;
  color: #94a3b8;
  font-size: 0.66rem;
}
.mhd-scale-label.human { left: 18px; }
.mhd-scale-label.saucer { left: 43%; right: 1rem; text-align: center; }
.mhd-viewing-banner {
  margin-bottom: 0.5rem;
  padding: 0.38rem 0.5rem;
  border-left: 3px solid #38bdf8;
  background: rgba(14, 116, 144, 0.15);
  color: #dff6ff;
  font-size: 0.72rem;
  font-weight: 650;
}
.mhd-infographic-copy h3 {
  margin: 0.1rem 0 0.15rem;
  color: #f8fbff;
  font-size: 1.25rem;
}
.mhd-infographic-copy p {
  margin: 0 0 0.65rem;
  color: #9fb2ca;
  font-size: 0.82rem;
}
.mhd-hover-gauge {
  margin: 0.15rem 0 0.7rem;
  padding: 0.62rem 0.7rem;
  background: #081019;
  border: 1px solid rgba(56, 189, 248, 0.26);
  border-radius: 6px;
}
.mhd-hover-gauge-head {
  display: flex;
  justify-content: space-between;
  gap: 0.6rem;
  color: #dbeafe;
  font-size: 0.76rem;
}
.mhd-hover-track {
  position: relative;
  height: 16px;
  margin: 0.55rem 0 0.35rem;
  background: #172231;
  border-radius: 4px;
  overflow: hidden;
}
.mhd-hover-lift {
  height: 100%;
  width: var(--lift-width);
  background: #2dd4bf;
}
.mhd-hover-required {
  position: absolute;
  top: 0;
  bottom: 0;
  left: var(--required-position);
  width: 3px;
  background: #f8fafc;
}
.mhd-hover-gauge-note {
  color: #a9bad0;
  font-size: 0.72rem;
}
.mhd-hover-gauge-note.good { color: #99f6e4; }
.mhd-hover-gauge-note.near { color: #7dd3fc; }
.mhd-hover-gauge-note.warn { color: #fde68a; }
.mhd-hover-gauge-note.bad { color: #fda4af; }
.mhd-context-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0.5rem;
  margin: 0.5rem 0 0.9rem;
}
.mhd-context-item {
  min-width: 0;
  padding: 0.58rem 0.62rem;
  background: #0b131c;
  border: 1px solid var(--mhd-border);
  border-radius: 6px;
}
.mhd-context-item.good { border-color: rgba(45, 212, 191, 0.48); }
.mhd-context-item.warn { border-color: rgba(245, 158, 11, 0.48); }
.mhd-context-item.bad { border-color: rgba(244, 63, 94, 0.55); }
.mhd-context-item span, .mhd-context-item small {
  display: block;
  color: var(--mhd-muted);
  font-size: 0.64rem;
}
.mhd-context-item strong {
  display: block;
  margin: 0.12rem 0;
  color: #f8fbff;
  font-size: 0.84rem;
  overflow-wrap: anywhere;
}
.mhd-context-item p {
  margin: 0.35rem 0 0;
  color: #aebed1;
  font-size: 0.67rem;
  line-height: 1.35;
}
.mhd-infographic-specs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.48rem;
}
.mhd-infographic-spec {
  min-width: 0;
  padding: 0.45rem 0.5rem;
  background: #0a1119;
  border: 1px solid rgba(148, 163, 184, 0.17);
  border-radius: 6px;
}
.mhd-infographic-spec span {
  display: block;
  color: var(--mhd-muted);
  font-size: 0.59rem;
  text-transform: uppercase;
}
.mhd-infographic-spec strong {
  display: block;
  margin-top: 0.1rem;
  color: #eef6ff;
  font-size: 0.77rem;
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.mhd-infographic-lock {
  margin-top: 0.58rem;
  padding: 0.45rem 0.55rem;
  border: 1px solid rgba(244, 63, 94, 0.5);
  border-radius: 6px;
  color: #fecdd3;
  font-size: 0.76rem;
}
.mhd-comparison-shell {
  overflow-x: auto;
  margin: 0.45rem 0 0.8rem;
  border: 1px solid var(--mhd-border);
  border-radius: 8px;
}
.mhd-comparison-table {
  width: 100%;
  min-width: 720px;
  border-collapse: collapse;
  font-size: 0.76rem;
}
.mhd-comparison-table th,
.mhd-comparison-table td {
  padding: 0.48rem 0.55rem;
  border-bottom: 1px solid rgba(148, 163, 184, 0.15);
  border-right: 1px solid rgba(148, 163, 184, 0.12);
  text-align: left;
}
.mhd-comparison-table th {
  color: #dbeafe;
  background: #111b27;
}
.mhd-comparison-table td { color: #b9c8da; background: #0b121a; }
.mhd-comparison-table td.best { color: #99f6e4; background: rgba(13, 148, 136, 0.16); font-weight: 700; }
.mhd-comparison-table td.unknown { color: #94a3b8; }
@media (max-width: 1180px) {
  .mhd-guided-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mhd-infographic { grid-template-columns: 1fr; }
  .mhd-context-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 700px) {
  .mhd-guided-grid { grid-template-columns: 1fr; }
  .mhd-guided-fields { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mhd-infographic { grid-template-columns: 1fr; min-width: 0; }
  .mhd-infographic-specs { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mhd-context-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.mhd-card-kicker {
  color: var(--mhd-cyan);
  font-size: 0.66rem;
  text-transform: uppercase;
}
.mhd-recommendation h3 {
  margin: 0 0 0.55rem;
  font-size: 1.05rem;
  color: #e0f2fe;
}
.mhd-rec-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 0.65rem;
}
.mhd-rec-item span {
  display: block;
  color: var(--mhd-muted);
  font-size: 0.72rem;
}
.mhd-rec-item strong {
  display: block;
  margin-top: 0.15rem;
  color: #f8fbff;
  font-size: 0.92rem;
}
.mhd-note {
  margin-top: 0.75rem;
  color: #b6c7dc;
  font-size: 0.88rem;
}
.mhd-next-action {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.55rem;
  align-items: center;
  margin: 0.45rem 0 0.7rem;
  padding: 0.55rem 0.65rem;
  border: 1px solid rgba(45, 212, 191, 0.42);
  border-left: 4px solid #2dd4bf;
  border-radius: 6px;
  background: #0b171d;
}
.mhd-next-action strong {
  color: #99f6e4;
  font-size: 0.74rem;
  white-space: nowrap;
}
.mhd-next-action span {
  color: #d6e4f2;
  font-size: 0.78rem;
  line-height: 1.35;
}
.stTabs [data-baseweb="tab-list"],
.stTabs [role="tablist"] {
  gap: 0.3rem;
  background: #09111a;
  padding: 0.42rem;
  border-radius: 8px;
  border: 1px solid rgba(100, 116, 139, 0.58);
  box-shadow: 0 5px 18px rgba(0, 0, 0, 0.2);
}
.stTabs [data-baseweb="tab"],
.stTabs [role="tab"] {
  border: 1px solid rgba(100, 116, 139, 0.36);
  border-radius: 6px;
  background: #111b27;
  color: #c7d5e5;
  min-height: 2.75rem;
  padding: 0.52rem 0.78rem;
  font-size: 0.82rem;
  font-weight: 650;
  cursor: pointer;
  transition: background 120ms ease, border-color 120ms ease, color 120ms ease;
}
.stTabs [data-baseweb="tab"]:hover,
.stTabs [role="tab"]:hover {
  border-color: rgba(56, 189, 248, 0.72);
  background: #152536;
  color: #f0f9ff;
}
.stTabs [data-baseweb="tab"]:focus-visible,
.stTabs [role="tab"]:focus-visible {
  outline: 2px solid #38bdf8;
  outline-offset: 2px;
}
.stTabs [aria-selected="true"] {
  border-color: #22d3ee;
  background: #164e63;
  color: #ffffff;
  box-shadow: inset 0 -3px 0 #67e8f9;
}
div[data-testid="stExpander"] {
  border: 1px solid var(--mhd-border);
  border-radius: 8px;
  background: rgba(15, 23, 42, 0.58);
}
div[data-testid="stDataFrame"] {
  border: 1px solid var(--mhd-border);
  border-radius: 8px;
  overflow: hidden;
}
.stButton > button {
  border-radius: 8px;
  border: 1px solid rgba(56, 189, 248, 0.35);
  background: #101a27;
  color: #e0f2fe;
}
@media (max-width: 980px) {
  .mhd-cockpit-grid { grid-template-columns: 1fr; }
  .mhd-cockpit-card { min-width: 0; }
}
</style>
"""


PLOTLY_LAYOUT = {
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(8,13,20,0.82)",
    "font": {"color": "#dbeafe", "family": "Inter, Segoe UI, sans-serif"},
    "title": {"font": {"size": 18, "color": "#f8fbff"}},
    "legend": {
        "bgcolor": "rgba(8,13,20,0.55)",
        "bordercolor": "rgba(148,163,184,0.24)",
        "borderwidth": 1,
    },
    "margin": {"l": 52, "r": 28, "t": 58, "b": 48},
}


def inject_design_system(st_module: Any) -> None:
    st_module.markdown(DESIGN_CSS, unsafe_allow_html=True)


def readable_label(value: object) -> str:
    text = str(value or "").replace("_", " ").replace("-", " ").strip()
    known = {
        "B T": "Magnetic field B",
        "sigma S m": "Conductivity σ",
        "delta m": "Interaction thickness δ",
        "eta": "Coupling efficiency η",
        "lift kg per kW": "Lift per kW",
        "b odd force N": "B-odd force (secondary)",
        "tethered hover gap kg": "Legacy tethered shortfall field",
        "untethered hover gap kg": "Legacy untethered shortfall field",
        "tethered hover margin kg": "Tethered hover margin",
        "untethered hover margin kg": "Untethered hover margin",
        "real diagnostic data required": "Real diagnostic data required",
        "sensitivity only not design guidance": "Sensitivity only - not design guidance",
        "unresolved requires real data": "Unresolved - real data required",
        "robustly supported diagnostic candidate": "Robustly supported diagnostic candidate",
        "provisional pilot candidate": "Provisional pilot candidate",
        "hard constraint no go": "Hard-constraint no-go",
        "invalid or incomplete candidate": "Invalid or incomplete candidate",
        "locked not authorized": "Locked / not authorized",
        "legacy idealized exploratory not authoritative": "Legacy / idealized exploratory - not authoritative",
        "potassium seeded hot air": "Potassium-seeded hot-air MHD",
        "ndfeb halbach": "NdFeB Halbach/yoke",
        "hts superconducting": "HTS superconducting",
        "direct electrodes": "Direct Faraday electrodes",
        "tethered external": "Tethered external power",
        "rf assisted seeded": "RF-assisted seeded plasma",
    }
    return known.get(text, text.capitalize() if text else "Unknown")


def primary_navigation_sections() -> list[str]:
    return list(PRIMARY_NAV_SECTIONS)


def no_build_status_label(
    physical_build_state: object,
    physical_build_authorized: bool,
) -> str:
    if physical_build_authorized:
        return "Invalid authoritative state"
    if str(physical_build_state) == "locked_not_authorized":
        return "Locked / not authorized"
    return "Not authorized"


def legacy_disposition_label() -> str:
    return "Legacy / idealized exploratory - not authoritative"


def authoritative_status_chip_data(
    *,
    package_validated: bool,
    production_outcome: object,
    physical_build_state: object,
    physical_build_authorized: bool,
    checkout_pressure_Pa: object,
    confirmatory_state: object,
    golden_passed: int,
    golden_total: int,
) -> list[tuple[str, str, str]]:
    checkout = format_unit(checkout_pressure_Pa, "Pa", 0)
    return [
        (
            "Authority",
            "v3 package validated" if package_validated else "Validation failed",
            "good" if package_validated else "bad",
        ),
        ("Outcome", readable_label(production_outcome), "warn"),
        (
            "Physical build",
            no_build_status_label(
                physical_build_state,
                physical_build_authorized,
            ),
            "bad",
        ),
        ("Provisional checkout", checkout, "warn"),
        ("Confirmatory", readable_label(confirmatory_state), "warn"),
        (
            "Golden cases",
            f"{golden_passed}/{golden_total}",
            "good" if golden_passed == golden_total else "bad",
        ),
    ]


def candidate_card_display_data(candidate: Mapping[str, object]) -> dict[str, str]:
    tethered_margin = hover_margin_kg(candidate, "tethered")
    untethered_margin = hover_margin_kg(candidate, "untethered")
    scale = classify_scale(candidate.get("diameter_m"))
    return {
        "Candidate": str(candidate.get("design_id") or "Unknown"),
        "Diameter": format_unit(candidate.get("diameter_m"), "m"),
        "Scale class": scale.label,
        "Plasma": readable_label(candidate.get("plasma_method")),
        "Magnetic": readable_label(candidate.get("magnetic_system")),
        "Current drive": readable_label(candidate.get("current_drive")),
        "Power architecture": readable_label(candidate.get("power_architecture")),
        "Lift equivalent": format_unit(candidate.get("lift_mass_equivalent_kg"), "kg"),
        "Total power": format_power_kw(candidate.get("total_power_kW")),
        "Lift per kW": format_unit(candidate.get("lift_kg_per_kW"), "kg/kW", 3),
        "Lift per dollar": format_unit(
            candidate.get("lift_kg_per_1000_usd"), "kg/$1k", 3
        ),
        "Tethered hover margin": hover_margin_display(tethered_margin),
        "Untethered hover margin": hover_margin_display(untethered_margin),
        "Estimated cost": format_currency_usd(
            candidate.get("estimated_build_cost_usd")
        ),
        "Authoritative state": readable_label(
            candidate.get("authoritative_candidate_state")
        ),
        "Main blocker": hover_tier_label(candidate.get("bottleneck")),
    }


def _finite_number(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def candidate_infographic_data(
    candidate: Mapping[str, object],
    *,
    hover_classification: Mapping[str, object] | None = None,
    live_diameter_m: object | None = None,
    selected_diameter_m: object | None = None,
    viewing_mode: str = "selected_candidate",
) -> dict[str, object]:
    try:
        diameter = float(candidate.get("diameter_m", 0.0))
    except (TypeError, ValueError, OverflowError):
        diameter = 0.0
    if not math.isfinite(diameter) or diameter <= 0:
        diameter = 0.3
    human_height_m = 1.75
    maximum_human_height_px = 102.0
    maximum_saucer_width_px = 235.0
    pixels_per_meter = min(
        maximum_human_height_px / human_height_m,
        maximum_saucer_width_px / diameter,
    )
    visual_width_px = diameter * pixels_per_meter
    human_height_px = human_height_m * pixels_per_meter
    human_scale = human_height_px / maximum_human_height_px
    diameter_to_human_ratio = diameter / human_height_m
    live_diameter = _finite_number(live_diameter_m)
    selected_diameter = _finite_number(selected_diameter_m)
    if viewing_mode == "live_design":
        viewing_label = "Viewing: live slider design"
        if selected_diameter is None:
            subtitle = f"Currently viewing canonical live controls at {diameter:g} m."
        elif math.isclose(selected_diameter, diameter, rel_tol=1e-9, abs_tol=1e-9):
            subtitle = f"Currently viewing canonical live controls at {diameter:g} m; the selected candidate matches."
        else:
            subtitle = (
                f"Currently viewing canonical live controls at {diameter:g} m. "
                f"Selected candidate: {selected_diameter:g} m."
            )
    elif live_diameter is None:
        viewing_label = "Viewing: selected candidate"
        subtitle = "Currently viewing the selected candidate; live slider controls remain separate."
    elif math.isclose(live_diameter, diameter, rel_tol=1e-9, abs_tol=1e-9):
        viewing_label = "Viewing: selected candidate"
        subtitle = f"Currently viewing the selected candidate at {diameter:g} m; it matches the live slider diameter."
    else:
        viewing_label = "Viewing: selected candidate"
        subtitle = (
            f"Currently viewing the selected candidate at {diameter:g} m. "
            f"Live slider design: {live_diameter:g} m."
        )
    scale = classify_scale(diameter)
    lift = _finite_number(candidate.get("lift_mass_equivalent_kg"))
    margin = hover_margin_kg(candidate, "tethered")
    gap = None if margin is None else -margin
    untethered_margin = hover_margin_kg(candidate, "untethered")
    required = _finite_number(candidate.get("tethered_onboard_mass_kg"))
    if required is None and lift is not None and gap is not None:
        required = lift + gap
    gauge_max = max(lift or 0.0, required or 0.0, 1.0e-12)
    lift_percent = max(0.0, min(100.0, 100.0 * (lift or 0.0) / gauge_max))
    required_percent = max(0.0, min(99.5, 100.0 * (required or 0.0) / gauge_max))
    classification = hover_classification or {}
    class_label = str(
        classification.get("label")
        or candidate.get("hover_feasibility_class")
        or hover_tier_label(candidate.get("hover_tier"))
    )
    class_status = str(
        classification.get("status")
        or ("good" if gap is not None and gap <= 0 else "bad")
    )
    if margin is None:
        gap_label = "Tethered hover margin unavailable"
    elif margin > 0:
        gap_label = f"{margin:,.3g} kg spare tethered hover margin"
    elif math.isclose(margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12):
        gap_label = "At tethered hover threshold (0 kg margin)"
    else:
        gap_label = f"{abs(margin):,.3g} kg short of tethered hover"
    if margin is not None and margin >= 0 and scale.outside_prototype_range:
        status = (
            "Exploratory model indicates hover margin at this scale, but authoritative state remains real diagnostic "
            "data required and physical build remains locked / not authorized."
        )
    elif margin is not None and margin >= 0:
        status = "Exploratory hover margin only; real diagnostic data is required and physical build remains locked / not authorized"
    else:
        status = "Diagnostic only \u2014 not hover-capable under current assumptions. Physical build remains locked / not authorized"
    return {
        "candidate": str(candidate.get("design_id") or "Selected candidate"),
        "visual_width_px": visual_width_px,
        "human_height_px": human_height_px,
        "human_scale": human_scale,
        "diameter_to_human_ratio": diameter_to_human_ratio,
        "scale_frame_label": (
            f"Shared physical scale: {diameter:g} m diameter = "
            f"{diameter_to_human_ratio:.3g} x a 1.75 m human"
        ),
        "viewing_label": viewing_label,
        "subtitle": subtitle,
        "scale_badge": scale.label,
        "diameter_annotation": f"{diameter:g} m diameter",
        "specs": {
            "Diameter": format_unit(candidate.get("diameter_m"), "m"),
            "Scale class": scale.label,
            "Active area": format_unit(candidate.get("active_area_m2"), "m2"),
            "Plasma method": readable_label(candidate.get("plasma_method")),
            "Magnetic system": readable_label(candidate.get("magnetic_system")),
            "Current drive": readable_label(candidate.get("current_drive")),
            "Power architecture": readable_label(candidate.get("power_architecture")),
            "Magnetic field": format_unit(candidate.get("B_T"), "T"),
            "Conductivity": format_unit(candidate.get("sigma_S_m"), "S/m"),
            "Coupling efficiency": format_unit(candidate.get("eta"), ""),
            "Interaction thickness": format_unit(candidate.get("delta_m"), "m"),
            "Total power": format_power_kw(candidate.get("total_power_kW")),
            "Estimated cost": format_currency_usd(
                candidate.get("estimated_build_cost_usd")
            ),
            "Lift equivalent": format_unit(
                candidate.get("lift_mass_equivalent_kg"), "kg"
            ),
            "Lift per kW": format_unit(candidate.get("lift_kg_per_kW"), "kg/kW", 3),
            "Tethered hover margin": hover_margin_display(margin),
            "Untethered hover margin": hover_margin_display(untethered_margin),
            "Hover tier": hover_tier_label(candidate.get("hover_tier")),
            "Main bottleneck": hover_tier_label(candidate.get("bottleneck")),
        },
        "hover_gauge": {
            "lift_kg": lift,
            "required_kg": required,
            "lift_percent": lift_percent,
            "required_percent": required_percent,
            "gap_label": gap_label,
            "classification": class_label,
            "status": class_status,
        },
        "status": status,
    }


def guided_recommendation_card_html(recommendation: Mapping[str, object]) -> str:
    candidate_value = recommendation.get("candidate")
    candidate = candidate_value if isinstance(candidate_value, Mapping) else {}
    display = candidate_card_display_data(candidate) if candidate else {}
    classification_value = recommendation.get("hover_classification")
    classification = (
        classification_value if isinstance(classification_value, Mapping) else {}
    )
    closure_value = recommendation.get("closure")
    closure = closure_value if isinstance(closure_value, Mapping) else {}
    if candidate:
        status = str(
            classification.get("status")
            or ("bad" if bool(candidate.get("infeasible")) else "warn")
        )
        title = display["Candidate"]
    else:
        status = "unknown"
        title = str(recommendation.get("empty_reason") or "No candidate available")
    closure_value_kg = _finite_number(closure.get("required_lift_increase_kg"))
    closure_label = (
        "Hover threshold met"
        if closure.get("valid") and closure.get("already_closed")
        else f"Needs {closure_value_kg:,.3g} kg lift"
        if closure.get("valid") and closure_value_kg is not None
        else "Unavailable"
    )
    rank = candidate.get("rank") if candidate else None
    fields = {
        "Rank": f"#{rank}" if rank is not None else "n/a",
        "Diameter": display.get("Diameter", "n/a"),
        "Scale class": display.get("Scale class", "Unavailable"),
        "Lift equivalent": display.get("Lift equivalent", "n/a"),
        "Total power": display.get("Total power", "n/a"),
        "Estimated cost": display.get("Estimated cost", "n/a"),
        "Lift per kW": display.get("Lift per kW", "n/a"),
        "Lift per dollar": display.get("Lift per dollar", "n/a"),
        "Tethered margin": display.get("Tethered hover margin", "n/a"),
        "Untethered margin": display.get("Untethered hover margin", "n/a"),
        "Hover class": classification.get("label", "Unavailable"),
        "Closure": closure_label,
        "Nearest path": classification.get("nearest_path", "Unavailable"),
        "Diagnostic only": "Yes" if classification.get("diagnostic_only") else "No",
        "Main blocker": display.get("Main blocker", "Unavailable"),
        "Authority": display.get("Authoritative state", "Unavailable"),
    }
    field_html = "".join(
        '<div class="mhd-guided-field">'
        f"<span>{html.escape(label)}</span><strong>{html.escape(str(value))}</strong>"
        "</div>"
        for label, value in fields.items()
    )
    return (
        f'<div class="mhd-guided-card {status}">'
        f'<div class="mhd-card-kicker">{html.escape(str(recommendation.get("label") or "Recommendation"))}</div>'
        f"<h3>{html.escape(title)}</h3>"
        f'<div class="mhd-guided-best-for">Best for: {html.escape(str(recommendation.get("best_for") or "current objective"))}</div>'
        f'<div class="mhd-guided-fields">{field_html}</div>'
        f'<div class="mhd-guided-explanation">{html.escape(str(recommendation.get("explanation") or ""))}</div>'
        "</div>"
    )


def guided_recommendation_grid_html(
    recommendations: Sequence[Mapping[str, object]],
) -> str:
    return (
        '<div class="mhd-guided-grid">'
        + "".join(
            guided_recommendation_card_html(recommendation)
            for recommendation in recommendations
        )
        + "</div>"
    )


def saucer_infographic_html(data: Mapping[str, object]) -> str:
    specs_value = data.get("specs")
    specs = specs_value if isinstance(specs_value, Mapping) else {}
    spec_html = "".join(
        '<div class="mhd-infographic-spec">'
        f"<span>{html.escape(str(label))}</span><strong>{html.escape(str(value))}</strong>"
        "</div>"
        for label, value in specs.items()
    )
    gauge_value = data.get("hover_gauge")
    gauge = gauge_value if isinstance(gauge_value, Mapping) else {}
    lift_percent = _finite_number(gauge.get("lift_percent")) or 0.0
    required_percent = _finite_number(gauge.get("required_percent")) or 0.0
    gauge_status = str(gauge.get("status") or "unknown")
    gauge_html = (
        '<div class="mhd-hover-gauge">'
        '<div class="mhd-hover-gauge-head">'
        f"<strong>{html.escape(str(gauge.get('classification') or 'Hover state unavailable'))}</strong>"
        f"<span>Lift {format_unit(gauge.get('lift_kg'), 'kg')} / required {format_unit(gauge.get('required_kg'), 'kg')}</span>"
        "</div>"
        '<div class="mhd-hover-track">'
        f'<div class="mhd-hover-lift" style="--lift-width:{lift_percent:.3f}%"></div>'
        f'<div class="mhd-hover-required" style="--required-position:{required_percent:.3f}%"></div>'
        "</div>"
        f'<div class="mhd-hover-gauge-note {html.escape(gauge_status)}">{html.escape(str(gauge.get("gap_label") or "Hover margin unavailable"))}. Positive is spare lift.</div>'
        "</div>"
    )
    width = _finite_number(data.get("visual_width_px")) or 17.5
    width = max(4.0, min(width, 235.0))
    human_height = _finite_number(data.get("human_height_px")) or 102.0
    human_height = max(2.0, min(human_height, 102.0))
    human_scale = _finite_number(data.get("human_scale")) or 1.0
    human_scale = max(0.02, min(human_scale, 1.0))
    saucer_height = max(10.0, min(58.0, width * 0.22))
    scale_badge = html.escape(str(data.get("scale_badge") or "Scale unavailable"))
    return (
        '<div class="mhd-infographic">'
        '<div class="mhd-scale-stage">'
        f'<div class="mhd-scale-frame-note">{html.escape(str(data.get("scale_frame_label") or "Shared physical scale"))}</div>'
        f'<div class="mhd-human-measure" style="--human-height:{human_height:.3f}px"></div>'
        f'<div class="mhd-human" style="--human-scale:{human_scale:.6f}"><div class="mhd-human-head"></div><div class="mhd-human-body"></div>'
        '<div class="mhd-human-arm left"></div><div class="mhd-human-arm right"></div>'
        '<div class="mhd-human-leg left"></div><div class="mhd-human-leg right"></div></div>'
        f'<div class="mhd-saucer-visual" style="--saucer-width:{width:.3f}px;--saucer-height:{saucer_height:.3f}px">'
        '<div class="mhd-saucer-dome"></div><div class="mhd-saucer-disc"></div><div class="mhd-saucer-core"></div></div>'
        f'<div class="mhd-saucer-measure" style="--saucer-width:{width:.3f}px"></div>'
        '<div class="mhd-scale-label human">Human 1.75 m</div>'
        f'<div class="mhd-scale-label saucer">{html.escape(str(data.get("diameter_annotation") or specs.get("Diameter", "n/a")))}</div>'
        "</div>"
        '<div class="mhd-infographic-copy">'
        f'<div class="mhd-viewing-banner">{html.escape(str(data.get("viewing_label") or "Viewing selected candidate"))}</div>'
        f'<div class="mhd-card-kicker">{scale_badge}</div>'
        f"<h3>{html.escape(str(data.get('candidate') or 'Selected candidate'))}</h3>"
        f"<p>{html.escape(str(data.get('subtitle') or ''))}</p>"
        f"{gauge_html}"
        f'<div class="mhd-infographic-specs">{spec_html}</div>'
        f'<div class="mhd-infographic-lock">{html.escape(str(data.get("status") or "Locked / not authorized"))}</div>'
        "</div></div>"
    )


def metric_context_grid_html(contexts: Sequence[Mapping[str, object]]) -> str:
    unit_by_metric = {
        "B_T": "T",
        "sigma_S_m": "S/m",
        "delta_m": "m",
        "total_power_kW": "kW",
        "estimated_build_cost_usd": "USD",
        "lift_mass_equivalent_kg": "kg",
        "lift_kg_per_kW": "kg/kW",
        "tethered_hover_margin_kg": "kg",
        "untethered_hover_margin_kg": "kg",
    }
    items: list[str] = []
    for context in contexts:
        percentile = _finite_number(context.get("desirability_percentile"))
        status = (
            "unknown"
            if percentile is None
            else ("good" if percentile >= 80 else "warn" if percentile >= 40 else "bad")
        )
        metric = str(context.get("metric") or "")
        unit = unit_by_metric.get(metric, "")
        value = format_unit(context.get("value"), unit, 3)
        items.append(
            f'<div class="mhd-context-item {status}">'
            f"<span>{html.escape(str(context.get('label') or metric))}</span>"
            f"<strong>{html.escape(value)} | {html.escape(str(context.get('tier') or 'Unavailable'))}</strong>"
            f"<small>{html.escape(str(context.get('relative') or 'Unavailable'))}</small>"
            f"<p>{html.escape(str(context.get('explanation') or ''))}</p>"
            "</div>"
        )
    return '<div class="mhd-context-grid">' + "".join(items) + "</div>"


def comparison_table_html(comparison: Mapping[str, object]) -> str:
    candidate_ids = [str(value) for value in comparison.get("candidate_ids", [])]
    if not candidate_ids:
        return (
            '<div class="mhd-note">No finite candidates are available to compare.</div>'
        )
    header = (
        "<tr><th>Decision factor</th>"
        + "".join(
            f"<th>{html.escape(candidate_id)}</th>" for candidate_id in candidate_ids
        )
        + "</tr>"
    )
    rows_html: list[str] = []
    for row_value in comparison.get("rows", []):
        if not isinstance(row_value, Mapping):
            continue
        metric = str(row_value.get("metric") or "")
        cells = []
        for cell_value in row_value.get("values", []):
            cell = cell_value if isinstance(cell_value, Mapping) else {}
            value = cell.get("value")
            display = _comparison_display_value(metric, value)
            class_name = (
                "best"
                if cell.get("is_best")
                else ("unknown" if display == "n/a" else "")
            )
            cells.append(f'<td class="{class_name}">{html.escape(display)}</td>')
        rows_html.append(
            f"<tr><th>{html.escape(str(row_value.get('label') or metric))}</th>{''.join(cells)}</tr>"
        )
    return (
        '<div class="mhd-comparison-shell"><table class="mhd-comparison-table">'
        f"<thead>{header}</thead><tbody>{''.join(rows_html)}</tbody></table></div>"
    )


def _comparison_display_value(metric: str, value: object) -> str:
    if metric == "authoritative_candidate_state":
        return readable_label(value)
    if metric == "estimated_build_cost_usd":
        return format_currency_usd(value)
    if metric == "total_power_kW":
        return format_power_kw(value)
    if metric == "lift_kg_per_kW":
        return format_unit(value, "kg/kW", 3)
    if metric in {"tethered_hover_margin_kg", "untethered_hover_margin_kg"}:
        return hover_margin_display(value)
    if metric in {
        "lift_mass_equivalent_kg",
        "tethered_hover_gap_kg",
        "untethered_hover_gap_kg",
    }:
        return format_unit(value, "kg")
    if metric == "diameter_m":
        return format_unit(value, "m")
    return format_number(value)


def cockpit_card_html(
    eyebrow: str,
    title: str,
    items: Mapping[str, object],
    note: str = "",
    status: str = "",
) -> str:
    fields = "".join(
        '<div class="mhd-rec-item">'
        f"<span>{html.escape(str(label))}</span>"
        f"<strong>{html.escape(str(value))}</strong>"
        "</div>"
        for label, value in items.items()
    )
    note_html = f'<div class="mhd-note">{html.escape(note)}</div>' if note else ""
    status_class_name = f" {html.escape(status)}" if status else ""
    return (
        f'<div class="mhd-cockpit-card{status_class_name}">'
        f'<div class="mhd-card-kicker">{html.escape(eyebrow)}</div>'
        f"<h3>{html.escape(title)}</h3>"
        f'<div class="mhd-rec-grid">{fields}</div>'
        f"{note_html}</div>"
    )


def pilot_summary_data(
    pilot: Any,
    unresolved_fields: Sequence[str] = (),
    observed_controls: Sequence[str] = (),
) -> dict[str, object]:
    priorities = pilot.information_priorities(unresolved_fields)
    missing_controls = pilot.missing_controls(observed_controls)
    return {
        "outcome": readable_label(pilot.summary.production_outcome),
        "physical_build": no_build_status_label(
            pilot.summary.physical_build_state,
            pilot.summary.physical_build_authorized,
        ),
        "unresolved_count": len(tuple(unresolved_fields)),
        "next_measurement": (
            readable_label(priorities[0].measurement_group)
            if priorities
            else "No direct contract mapping"
        ),
        "missing_control_count": len(missing_controls),
        "measurement_group_count": len(pilot.measurement_groups),
    }


def hover_tier_label(value: object) -> str:
    text = str(value or "").replace("_", " ").replace("-", " ").strip()
    if not text:
        return "Unknown"
    if text.lower() == "force only":
        return "Force only"
    words = [word.capitalize() if word.isupper() else word for word in text.split()]
    if words:
        words[0] = words[0].capitalize()
    return " ".join(words)


def flag_label(value: object) -> str:
    labels = {
        "NUMERIC_OVERFLOW": "Numeric guardrail hit",
        "NONFINITE_RESULT": "Non-finite result",
        "REQUIRED_CURRENT_EXTREME": "Current density exceeds guardrail",
        "REQUIRED_POWER_EXTREME": "Power exceeds guardrail",
        "CURRENT_EXTREME": "Current exceeds guardrail",
        "VOLTAGE_EXTREME": "Voltage exceeds guardrail",
        "INFEASIBLE_HOVER_GAP": "Infeasible hover closure",
        "NOT_MEASURABLE": "Measurement SNR too low",
        "TETHERED_POWER": "Tethered power",
        "IDEALIZED_PRESET_USED": "Idealized preset",
    }
    return labels.get(str(value), hover_tier_label(value))


def compact_flags(flags: object, limit: int = 3) -> str:
    parts = [part.strip() for part in str(flags or "").split(",") if part.strip()]
    labels = [flag_label(part) for part in parts[:limit]]
    if len(parts) > limit:
        labels.append(f"+{len(parts) - limit} more")
    return ", ".join(labels)


def format_number(value: object, decimals: int = 2) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return "n/a"
    if not math.isfinite(number):
        return "n/a"
    if abs(number) >= 1000:
        return f"{number:,.0f}"
    if abs(number) >= 100:
        return f"{number:,.1f}"
    return f"{number:,.{decimals}f}"


def format_unit(value: object, unit: str, decimals: int = 2) -> str:
    return f"{format_number(value, decimals)} {unit}".strip()


def format_currency_usd(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return "n/a"
    return f"${number:,.0f}" if math.isfinite(number) else "n/a"


def format_power_kw(value_kw: object) -> str:
    try:
        value = float(value_kw)
    except (TypeError, ValueError, OverflowError):
        return "n/a"
    if not math.isfinite(value):
        return "n/a"
    if abs(value) >= 1000:
        return f"{value / 1000:,.2f} MW"
    return f"{value:,.2f} kW"


def status_class(value: str) -> str:
    lower = value.lower()
    if any(
        term in lower
        for term in ("infeasible", "overflow", "exceeds", "too low", "gap")
    ):
        return "bad"
    if any(term in lower for term in ("warning", "ideal", "tethered", "force-only")):
        return "warn"
    if any(term in lower for term in ("hover", "feasible", "pass", "measurable")):
        return "good"
    return ""


def badge_html(label: str, value: object, kind: str = "") -> str:
    safe_label = html.escape(label)
    safe_value = html.escape(str(value))
    return f'<span class="mhd-badge {kind}"><strong>{safe_label}</strong>{safe_value}</span>'


def hero_html(title: str, subtitle: str, badges: list[str]) -> str:
    return (
        '<div class="mhd-hero">'
        f'<div class="mhd-title">{html.escape(title)}</div>'
        f'<div class="mhd-subtitle">{html.escape(subtitle)}</div>'
        f'<div class="mhd-badge-row" style="margin-top:0.95rem;">{"".join(badges)}</div>'
        "</div>"
    )


def section_header_html(title: str, subtitle: str = "") -> str:
    return (
        '<div class="mhd-section-header">'
        f"<div><h2>{html.escape(title)}</h2><p>{html.escape(subtitle)}</p></div>"
        "</div>"
    )


def metric_card_html(
    label: str,
    value: str,
    unit: str = "",
    status: str = "",
    help_text: str = "",
) -> str:
    title = f' title="{html.escape(help_text)}"' if help_text else ""
    return (
        f'<div class="mhd-metric-card {status}"{title}>'
        f'<div class="mhd-metric-label">{html.escape(label)}</div>'
        f'<div class="mhd-metric-value">{html.escape(value)}<span class="mhd-metric-unit">{html.escape(unit)}</span></div>'
        "</div>"
    )


def next_action_html(action: str) -> str:
    return (
        '<div class="mhd-next-action">'
        "<strong>Next action</strong>"
        f"<span>{html.escape(action)}</span>"
        "</div>"
    )


def metric_grid_html(cards: list[str]) -> str:
    return f'<div class="mhd-card-grid">{"".join(cards)}</div>'


def sticky_kpi_bar_html(cards: list[str]) -> str:
    return f'<div class="mhd-sticky-kpi">{metric_grid_html(cards)}</div>'


def recommendation_card_html(best: dict[str, Any], objective_label: str) -> str:
    if not best:
        return (
            '<div class="mhd-recommendation"><h3>Legacy exploratory candidate</h3>'
            '<div class="mhd-note">No finite candidate is available under the current filters.</div></div>'
        )
    items = [
        (
            "Prototype",
            f"{best.get('prototype_scale', 'current')} / {format_unit(best.get('diameter_m'), 'm')}",
        ),
        ("Plasma", readable_label(best.get("plasma_method"))),
        ("Magnetic", readable_label(best.get("magnetic_system"))),
        ("Current drive", readable_label(best.get("current_drive"))),
        ("Power architecture", readable_label(best.get("power_architecture"))),
        ("Lift", format_unit(best.get("lift_mass_equivalent_kg"), "kg")),
        ("Total power", format_power_kw(best.get("total_power_kW"))),
        ("Lift per kW", format_unit(best.get("lift_kg_per_kW"), "kg/kW", 3)),
        (
            "Estimated build cost",
            format_currency_usd(best.get("estimated_build_cost_usd")),
        ),
        ("Lift per $1k", format_unit(best.get("lift_kg_per_1000_usd"), "kg/$1k", 4)),
        ("Cost confidence", readable_label(best.get("cost_confidence"))),
        ("Hover tier", hover_tier_label(best.get("hover_tier"))),
        ("Bottleneck", hover_tier_label(best.get("bottleneck"))),
        (
            "Authoritative state",
            readable_label(best.get("authoritative_candidate_state")),
        ),
        ("Evidence tier", readable_label(best.get("authoritative_evidence_tier"))),
        (
            "Physical build",
            readable_label(best.get("authoritative_physical_build_state")),
        ),
    ]
    grid = "".join(
        f'<div class="mhd-rec-item"><span>{html.escape(label)}</span><strong>{html.escape(value)}</strong></div>'
        for label, value in items
    )
    note = (
        f"Top legacy-model candidate optimizes {objective_label} under the selected assumptions, "
        f"but remains {hover_tier_label(best.get('hover_tier'))} because {hover_tier_label(best.get('bottleneck'))}."
    )
    return f'<div class="mhd-recommendation"><h3>Legacy exploratory candidate</h3><div class="mhd-rec-grid">{grid}</div><div class="mhd-note">{html.escape(note)}</div></div>'


def apply_plotly_style(fig: Any, height: int | None = None) -> Any:
    fig.update_layout(**PLOTLY_LAYOUT)
    if height is not None:
        fig.update_layout(height=height)
    fig.update_xaxes(
        gridcolor="rgba(148,163,184,0.16)", zerolinecolor="rgba(148,163,184,0.28)"
    )
    fig.update_yaxes(
        gridcolor="rgba(148,163,184,0.16)", zerolinecolor="rgba(148,163,184,0.28)"
    )
    return fig


DEFAULT_CANDIDATE_COLUMNS = [
    "rank",
    "diameter_m",
    "scale_class_label",
    "plasma_method",
    "magnetic_system",
    "current_drive",
    "power_architecture",
    "lift_mass_equivalent_kg",
    "total_power_kW",
    "lift_kg_per_kW",
    "estimated_build_cost_usd",
    "lift_kg_per_1000_usd",
    "cost_confidence",
    "tethered_hover_margin_kg",
    "hover_tier",
    "bottleneck",
]


def candidate_display_columns() -> list[str]:
    return list(DEFAULT_CANDIDATE_COLUMNS)


def primary_candidate_columns() -> list[str]:
    return list(PRIMARY_CANDIDATE_COLUMNS)


def _with_display_hover_margins(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    for prefix in ("tethered", "untethered"):
        margin_column = f"{prefix}_hover_margin_kg"
        gap_column = f"{prefix}_hover_gap_kg"
        if margin_column not in result and gap_column in result:
            result[margin_column] = -pd.to_numeric(result[gap_column], errors="coerce")
    return result


def prepare_primary_candidate_table(
    df: pd.DataFrame,
    *,
    limit: int = 25,
) -> pd.DataFrame:
    source = _with_display_hover_margins(df)
    available = [column for column in PRIMARY_CANDIDATE_COLUMNS if column in source]
    table = source.loc[:, available].head(max(1, int(limit))).copy()
    method_columns = [
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "power_architecture",
    ]
    for column in method_columns:
        if column in table:
            table[column] = table[column].map(readable_label)
    for column in ["feasibility_label", "authoritative_candidate_state"]:
        if column in table:
            table[column] = table[column].map(readable_label)
    if "bottleneck" in table:
        table["bottleneck"] = table["bottleneck"].map(hover_tier_label)
    for column in [
        "diameter_m",
        "lift_mass_equivalent_kg",
        "total_power_kW",
        "lift_kg_per_kW",
    ]:
        if column in table:
            table[column] = table[column].map(format_number)
    if "estimated_build_cost_usd" in table:
        table["estimated_build_cost_usd"] = table["estimated_build_cost_usd"].map(
            format_currency_usd
        )
    if "tethered_hover_margin_kg" in table:
        table["tethered_hover_margin_kg"] = table["tethered_hover_margin_kg"].map(
            hover_margin_display
        )
    return table.rename(
        columns={
            "rank": "Rank",
            "feasibility_label": "Candidate state",
            "diameter_m": "Diameter (m)",
            "scale_class_label": "Scale class",
            "plasma_method": "Plasma method",
            "magnetic_system": "Magnetic system",
            "current_drive": "Current drive",
            "power_architecture": "Power architecture",
            "lift_mass_equivalent_kg": "Lift equivalent (kg)",
            "total_power_kW": "Power (kW)",
            "estimated_build_cost_usd": "Estimated cost",
            "lift_kg_per_kW": "Lift per kW",
            "tethered_hover_margin_kg": "Tethered hover margin",
            "authoritative_candidate_state": "Authoritative state",
            "bottleneck": "Main blocker",
        }
    )


def prepare_candidate_display_table(
    df: pd.DataFrame, columns: list[str] | None = None
) -> pd.DataFrame:
    selected = columns or DEFAULT_CANDIDATE_COLUMNS
    source = _with_display_hover_margins(df)
    available = [column for column in selected if column in source.columns]
    table = source[available].copy()
    rename = {
        "selection": "Selection",
        "rank": "Rank",
        "diameter_m": "Diameter (m)",
        "scale_class_label": "Scale class",
        "plasma_method": "Plasma method",
        "magnetic_system": "Magnetic system",
        "current_drive": "Current drive",
        "power_architecture": "Power architecture",
        "lift_mass_equivalent_kg": "Lift (kg)",
        "total_power_kW": "Power (kW)",
        "lift_kg_per_kW": "Lift per kW",
        "estimated_build_cost_usd": "Estimated cost (USD)",
        "lift_kg_per_1000_usd": "Lift per $1k",
        "cost_confidence": "Cost confidence",
        "tethered_hover_margin_kg": "Tethered hover margin",
        "hover_tier": "Hover tier",
        "bottleneck": "Bottleneck",
        "flags": "Flags",
    }
    for column in [
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "power_architecture",
        "cost_confidence",
        "hover_tier",
        "bottleneck",
    ]:
        if column in table:
            table[column] = table[column].map(
                readable_label
                if column.endswith("method")
                or column.endswith("system")
                or column == "current_drive"
                else hover_tier_label
            )
    if "flags" in table:
        table["flags"] = table["flags"].map(compact_flags)
    for column in [
        "diameter_m",
        "lift_mass_equivalent_kg",
        "total_power_kW",
        "lift_kg_per_kW",
        "estimated_build_cost_usd",
        "lift_kg_per_1000_usd",
    ]:
        if column in table:
            table[column] = table[column].map(format_number)
    if "tethered_hover_margin_kg" in table:
        table["tethered_hover_margin_kg"] = table["tethered_hover_margin_kg"].map(
            hover_margin_display
        )
    return table.rename(columns=rename)
