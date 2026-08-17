#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KCN dual calculator v2.0:
- Calibrated patient-level out-of-fold probability
- Automatic plain-language top reasons directly below the score
- Baseline and two-scan calculators in one public app
"""
from pathlib import Path
import mimetypes
import shutil
import tempfile
from io import BytesIO
from datetime import datetime
import html
import json

import numpy as np
import pandas as pd
import streamlit as st
import joblib
import streamlit.components.v1 as components
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

st.set_page_config(
    page_title="Northwestern KCN Decision Support Tool",
    page_icon="🟣",
    layout="centered",
)

PURPLE = "#4E2A84"
PURPLE_DARK = "#32145F"
PURPLE_LIGHT = "#EDE5F5"
BG = "#F7F6FA"
CARD = "#FFFFFF"
TEXT = "#25222A"
GREEN = "#2E7D32"
AMBER = "#B26A00"
RED = "#B3261E"

st.markdown(
    f"""
    <style>
    .stApp {{
        background: {BG};
        color: {TEXT};
    }}
    .block-container {{
        max-width: 980px;
        padding-top: 1.2rem;
        padding-bottom: 3rem;
    }}
    h1, h2, h3 {{
        color: {PURPLE_DARK};
        letter-spacing: -0.02em;
    }}
    .hero {{
        background: linear-gradient(135deg, {PURPLE_DARK}, {PURPLE});
        color: white;
        border-radius: 22px;
        padding: 1.4rem 1.5rem;
        margin-bottom: 1rem;
        box-shadow: 0 10px 26px rgba(78,42,132,.18);
    }}
    .hero h1 {{
        color: white;
        font-size: 1.9rem;
        margin: 0 0 .25rem 0;
    }}
    .hero p {{
        margin: 0;
        opacity: .92;
    }}
    .clinical-card {{
        background: {CARD};
        border: 1px solid rgba(78,42,132,.14);
        border-radius: 20px;
        padding: 1.1rem 1.25rem;
        margin: .75rem 0;
        box-shadow: 0 8px 22px rgba(31,23,45,.06);
    }}
    .score-label {{
        color: {PURPLE};
        font-weight: 800;
        font-size: .88rem;
        letter-spacing: .08em;
        text-transform: uppercase;
        text-align: center;
    }}
    .score-number {{
        text-align: center;
        font-size: 4rem;
        line-height: 1;
        font-weight: 850;
        color: {PURPLE_DARK};
        margin: .35rem 0;
    }}
    .score-sub {{
        text-align: center;
        font-size: 1.05rem;
        font-weight: 700;
        color: #5D5368;
    }}
    .gauge-labels {{
        display: flex;
        justify-content: space-between;
        font-size: .82rem;
        color: #61576B;
        margin-bottom: .35rem;
    }}
    .gauge {{
        position: relative;
        height: 18px;
        border-radius: 999px;
        background: linear-gradient(90deg, #2E7D32 0%, #8DBB53 28%, #F4C95D 55%, #E58A45 75%, #B3261E 100%);
        box-shadow: inset 0 1px 3px rgba(0,0,0,.18);
        margin: .45rem 0 1.4rem 0;
    }}
    .marker {{
        position: absolute;
        top: -8px;
        width: 4px;
        height: 34px;
        background: #1E1428;
        border-radius: 3px;
        transform: translateX(-2px);
    }}
    .marker::after {{
        content: "This eye";
        position: absolute;
        top: 37px;
        left: 50%;
        transform: translateX(-50%);
        white-space: nowrap;
        font-size: .75rem;
        font-weight: 700;
        color: #1E1428;
    }}
    .confidence-track {{
        height: 11px;
        border-radius: 999px;
        background: #E7E1EC;
        overflow: hidden;
    }}
    .confidence-fill {{
        height: 100%;
        border-radius: 999px;
        background: {PURPLE};
    }}
    .reason-up {{
        border-left: 5px solid {RED};
        background: #FFF4F3;
        padding: .75rem .9rem;
        border-radius: 12px;
        margin: .45rem 0;
    }}
    .reason-down {{
        border-left: 5px solid {GREEN};
        background: #F1FAF3;
        padding: .75rem .9rem;
        border-radius: 12px;
        margin: .45rem 0;
    }}
    .interpretation {{
        background: {PURPLE_LIGHT};
        border-radius: 14px;
        padding: .9rem 1rem;
        color: {PURPLE_DARK};
        font-weight: 600;
    }}
    .small-muted {{
        color: #6D6474;
        font-size: .82rem;
    }}
    div.stButton > button, div.stDownloadButton > button {{
        border-radius: 999px;
        border: 1px solid {PURPLE};
        min-height: 44px;
        font-weight: 700;
    }}
    div.stButton > button:hover, div.stDownloadButton > button:hover {{
        color: white;
        background: {PURPLE};
        border-color: {PURPLE};
    }}
    [data-testid="stMetric"] {{
        background: white;
        border-radius: 16px;
        padding: .8rem;
        border: 1px solid rgba(78,42,132,.12);
    }}
    @media (max-width: 640px) {{
        .score-number {{ font-size: 3.25rem; }}
        .hero h1 {{ font-size: 1.55rem; }}
        .block-container {{ padding-left: .8rem; padding-right: .8rem; }}
    }}

    /* Force a consistent light, readable widget theme on phones and dark-mode browsers. */
    :root {{
        color-scheme: light !important;
    }}
    html, body, .stApp, [data-testid="stAppViewContainer"] {{
        background-color: {BG} !important;
        color: {TEXT} !important;
        color-scheme: light !important;
    }}
    [data-testid="stHeader"] {{
        background-color: rgba(247,246,250,.94) !important;
    }}
    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] p,
    [data-testid="stNumberInput"] label,
    [data-testid="stNumberInput"] label p {{
        color: {TEXT} !important;
        -webkit-text-fill-color: {TEXT} !important;
        opacity: 1 !important;
        font-weight: 750 !important;
    }}
    [data-testid="stNumberInput"] div[data-baseweb="input"],
    [data-testid="stNumberInput"] div[data-baseweb="base-input"] {{
        background: #FFFFFF !important;
        border: 1px solid #D8CEE5 !important;
        border-radius: 14px !important;
        box-shadow: 0 3px 10px rgba(50,20,95,.05) !important;
        overflow: hidden !important;
    }}
    [data-testid="stNumberInput"] input {{
        background: #FFFFFF !important;
        color: {TEXT} !important;
        -webkit-text-fill-color: {TEXT} !important;
        caret-color: {PURPLE} !important;
        font-size: 1rem !important;
        font-weight: 650 !important;
        min-height: 48px !important;
    }}
    [data-testid="stNumberInput"] button {{
        background: #F2EDF7 !important;
        color: {PURPLE} !important;
        border-color: #D8CEE5 !important;
        min-width: 44px !important;
        min-height: 48px !important;
    }}
    [data-testid="stNumberInput"] button:hover {{
        background: {PURPLE_LIGHT} !important;
        color: {PURPLE_DARK} !important;
    }}
    [data-testid="stNumberInput"] button svg {{
        color: {PURPLE} !important;
        fill: {PURPLE} !important;
    }}
    .stTabs [data-baseweb="tab"] {{
        color: #4E4654 !important;
        font-weight: 700 !important;
    }}
    .stTabs [aria-selected="true"] {{
        color: {PURPLE} !important;
    }}

    @media (max-width: 768px) {{
        .block-container {{
            width: 100% !important;
            max-width: 100% !important;
            padding: .55rem .8rem 5rem .8rem !important;
        }}
        .hero {{
            border-radius: 16px !important;
            padding: 1rem 1.05rem !important;
            margin: .2rem 0 .8rem 0 !important;
        }}
        .hero h1 {{
            font-size: 1.35rem !important;
            line-height: 1.2 !important;
        }}
        .hero p {{
            font-size: .88rem !important;
            line-height: 1.35 !important;
        }}
        .clinical-card {{
            border-radius: 16px !important;
            padding: .9rem .9rem !important;
            margin: .55rem 0 !important;
        }}
        .score-number {{
            font-size: 3.1rem !important;
        }}
        .score-label {{
            font-size: .77rem !important;
            letter-spacing: .06em !important;
        }}
        .gauge {{
            margin-bottom: 1.8rem !important;
        }}
        .gauge-labels {{
            font-size: .76rem !important;
        }}
        .marker::after {{
            font-size: .68rem !important;
        }}
        [data-testid="stHorizontalBlock"] {{
            flex-wrap: wrap !important;
            gap: .2rem !important;
        }}
        [data-testid="column"] {{
            flex: 1 1 100% !important;
            width: 100% !important;
            min-width: 100% !important;
        }}
        [data-testid="stNumberInput"] {{
            margin-bottom: .35rem !important;
        }}
        [data-testid="stNumberInput"] input {{
            font-size: 1.05rem !important;
        }}
        .stTabs [data-baseweb="tab-list"] {{
            overflow-x: auto !important;
            overflow-y: hidden !important;
            white-space: nowrap !important;
            gap: .15rem !important;
            scrollbar-width: none !important;
        }}
        .stTabs [data-baseweb="tab-list"]::-webkit-scrollbar {{
            display: none !important;
        }}
        .stTabs [data-baseweb="tab"] {{
            flex: 0 0 auto !important;
            padding: .65rem .72rem !important;
            font-size: .88rem !important;
        }}
        div.stButton > button,
        div.stDownloadButton > button {{
            width: 100% !important;
            min-height: 48px !important;
            white-space: normal !important;
        }}
        [data-testid="stDataFrame"] {{
            max-width: 100% !important;
            overflow-x: auto !important;
        }}
        [data-testid="stExpander"] details {{
            border-radius: 14px !important;
        }}
    }}

    </style>
    """,
    unsafe_allow_html=True,
)

BASELINE_BUNDLE = joblib.load(
    Path(__file__).with_name("kcn_baseline_calibrated_model_bundle.joblib")
)
TWO_SCAN_BUNDLE = joblib.load(
    Path(__file__).with_name("kcn_two_scan_calibrated_model_bundle.joblib")
)

COMPONENT_DIR = Path(tempfile.gettempdir()) / "nkpi_pentacam_component_v9_3"
COMPONENT_DIR.mkdir(parents=True, exist_ok=True)

COMPONENT_ASSETS = {
    "pentacam_component_index.html": "index.html",
    "pentacam_component_styles.css": "styles.css",
    "pentacam_component_app.js": "app.js",
    "pentacam_component_bridge.js": "streamlit_bridge.js",
}
for source_name, target_name in COMPONENT_ASSETS.items():
    source_path = Path(__file__).with_name(source_name)
    target_path = COMPONENT_DIR / target_name
    if (
        not target_path.exists()
        or target_path.stat().st_size != source_path.stat().st_size
        or target_path.stat().st_mtime < source_path.stat().st_mtime
    ):
        shutil.copy2(source_path, target_path)

pentacam_local_extractor = components.declare_component(
    "pentacam_local_extractor_v9_3",
    path=str(COMPONENT_DIR),
)


def clip_probability(prob):
    return np.clip(np.asarray(prob, dtype=float), 1e-6, 1 - 1e-6)


def logit(prob):
    prob = clip_probability(prob)
    return np.log(prob / (1 - prob))


def predict_model_object(model_object, X):
    if isinstance(model_object, dict) and model_object.get("type") == "ensemble":
        probs = [
            model.predict_proba(X)[:, 1]
            for _, model in model_object["models"]
        ]
        return np.mean(np.vstack(probs), axis=0)
    return model_object.predict_proba(X)[:, 1]


def raw_probability(bundle, feature_row):
    fold_probabilities = []
    for _, model_object in bundle["cv_models"]:
        fold_probabilities.append(
            predict_model_object(model_object, feature_row)
        )
    return float(np.mean(np.vstack(fold_probabilities), axis=0)[0])


def calibrated_probability(bundle, feature_row):
    raw = raw_probability(bundle, feature_row)
    if not bundle.get("use_calibration", True):
        return raw
    calibrated = bundle["calibrator"].predict_proba(
        logit([raw]).reshape(-1, 1)
    )[:, 1]
    return float(calibrated[0])


def risk_category(bundle, probability):
    low_upper = bundle["risk_bands"]["low_upper"]
    high_lower = bundle["risk_bands"]["high_lower"]
    if probability < low_upper:
        return (
            "Low",
            "Below the model's high-sensitivity screening boundary.",
        )
    if probability < high_lower:
        return (
            "Intermediate",
            "Falls in the model's uncertainty zone.",
        )
    return (
        "High",
        "Above the model's high-specificity boundary.",
    )


def score_impact_explanation(bundle, feature_row):
    current = calibrated_probability(bundle, feature_row)
    rows = []
    for feature in bundle["features"]:
        ranges = bundle["training_feature_ranges"].get(feature)
        if not ranges:
            continue
        median_value = ranges["median"]
        reference_row = feature_row.copy()
        reference_row.loc[:, feature] = median_value
        reference_probability = calibrated_probability(
            bundle,
            reference_row,
        )
        impact = current - reference_probability
        rows.append({
            "feature_key": feature,
            "feature": bundle["feature_display_names"].get(feature, feature),
            "current": float(feature_row.iloc[0][feature]),
            "median": float(median_value),
            "impact": float(impact),
            "absolute_impact": float(abs(impact)),
        })
    return pd.DataFrame(rows).sort_values(
        "absolute_impact",
        ascending=False,
    )


def feature_phrase(row):
    feature = row["feature"]
    current = row["current"]
    median = row["median"]
    direction = "higher" if current > median else "lower"

    if "C / thinnest" in feature or feature == "Baseline C":
        clinical = (
            "a thicker cornea"
            if current > median
            else "a thinner cornea"
        )
    elif "ARTmax" in feature:
        clinical = (
            "a higher ARTmax"
            if current > median
            else "a lower ARTmax"
        )
    elif "Kmax" in feature:
        clinical = (
            "greater anterior steepening"
            if current > median
            else "less anterior steepening"
        )
    elif "BAD-D" in feature:
        clinical = (
            "a higher BAD-D"
            if current > median
            else "a lower BAD-D"
        )
    elif "Baseline B" in feature:
        clinical = (
            "a flatter posterior radius"
            if current > median
            else "a steeper posterior radius"
        )
    elif "Baseline A" in feature:
        clinical = (
            "a flatter anterior radius"
            if current > median
            else "a steeper anterior radius"
        )
    elif "worsening/year" in feature:
        clinical = (
            "more annualized worsening"
            if current > median
            else "less annualized worsening"
        )
    elif feature == "Age":
        clinical = (
            "older age"
            if current > median
            else "younger age"
        )
    else:
        clinical = f"a {direction} value"

    return (
        f"**{feature}** ({current:.2f} vs training median {median:.2f}): "
        f"{clinical}"
    )


def show_top_reasons(bundle, feature_row):
    explanation = score_impact_explanation(bundle, feature_row)
    upward = explanation[explanation["impact"] > 0].head(2)
    downward = explanation[explanation["impact"] < 0].head(2)

    st.markdown("#### Main reasons for this score")

    if len(upward):
        text = []
        for _, row in upward.iterrows():
            text.append(
                feature_phrase(row)
                + f" pushed the calibrated score **up by {100*row['impact']:.1f} points**."
            )
        st.markdown("**Pushing the score higher:**  \n" + "  \n".join(text))
    else:
        st.markdown("**Pushing the score higher:** No strong upward contributor was identified.")

    if len(downward):
        text = []
        for _, row in downward.iterrows():
            text.append(
                feature_phrase(row)
                + f" pushed the calibrated score **down by {100*abs(row['impact']):.1f} points**."
            )
        st.markdown("**Pushing the score lower:**  \n" + "  \n".join(text))
    else:
        st.markdown("**Pushing the score lower:** No strong downward contributor was identified.")

    st.caption(
        "Reasons are patient-specific model explanations generated by returning one feature "
        "at a time to the training median. They describe model behavior, not causality."
    )


def show_detailed_explanation(bundle, feature_row, key_prefix="details"):
    with st.expander(
        "See the full feature-impact explanation",
        expanded=False,
    ):
        explanation = score_impact_explanation(bundle, feature_row)
        displayed = explanation.copy()
        displayed["Score impact (points)"] = 100 * displayed["impact"]
        table = displayed[[
            "feature",
            "current",
            "median",
            "Score impact (points)",
        ]].rename(columns={
            "feature": "Feature",
            "current": "Current value",
            "median": "Training median",
        })
        st.dataframe(
            table,
            width="stretch",
            hide_index=True,
        )
        st.caption(
            "Positive values pushed the displayed model output higher; negative values "
            "pushed it lower. This is a model-behavior explanation, not a causal claim."
        )


def show_range_warnings(bundle, feature_row):
    messages = []
    for feature in bundle["features"]:
        ranges = bundle["training_feature_ranges"].get(feature)
        if not ranges:
            continue
        value = float(feature_row.iloc[0][feature])
        display = bundle["feature_display_names"].get(feature, feature)
        if value < ranges["min"] or value > ranges["max"]:
            messages.append(
                f"**{display}** is outside the full training range "
                f"({ranges['min']:.2f}–{ranges['max']:.2f})."
            )
        elif value < ranges["p01"] or value > ranges["p99"]:
            messages.append(
                f"**{display}** is outside the 1st–99th percentile training range "
                f"({ranges['p01']:.2f}–{ranges['p99']:.2f})."
            )
    if messages:
        st.warning(
            "Some values are outside the range well represented by the model:\n\n"
            + "\n\n".join(messages)
        )


def show_model_details(bundle, label="Model and calibration details"):
    with st.expander(label, expanded=False):
        summary = bundle["training_summary"]
        st.write("Model:", bundle["model_name"])
        st.write("Feature set:", bundle["feature_set"])
        st.write(
            "Patient-level five-fold CV AUC:",
            round(summary["calibrated_patient_level_5fold_auc"], 3),
        )
        st.write(
            "Raw out-of-fold Brier score:",
            round(summary["raw_oof_brier_score"], 3),
        )
        st.write(
            "Deployed out-of-fold Brier score:",
            round(summary.get("deployed_oof_brier_score", summary["calibrated_oof_brier_score"]), 3),
        )
        st.write("Calibration method:", bundle["calibration_method"])
        st.write("Training eyes:", summary["n_eyes"])
        st.write("CXL/progression-like eyes:", summary["n_cxl"])
        st.write("Control eyes:", summary["n_control"])
        st.info(bundle["calibration_note"])



def show_reference_comparison(bundle, probability):
    ref = bundle.get("reference_scores")
    if not ref:
        return

    control_avg = ref["control"]["mean"]
    cxl_avg = ref["cxl"]["mean"]

    st.markdown("#### Compared with validation cohort averages")

    comparison = pd.DataFrame(
        {
            "Reference group": [
                f"Stable/control average (n={ref['control']['n']})",
                "This eye",
                f"CXL/progression-like average (n={ref['cxl']['n']})",
            ],
            "Displayed probability (%)": [
                100 * control_avg,
                100 * probability,
                100 * cxl_avg,
            ],
        }
    ).set_index("Reference group")

    st.bar_chart(comparison, width="stretch")

    distance_to_control = abs(probability - control_avg)
    distance_to_cxl = abs(probability - cxl_avg)

    if distance_to_control < distance_to_cxl:
        closer_text = (
            f"This eye's score is **closer to the stable/control average "
            f"({100*control_avg:.1f}%)** than to the CXL/progression-like average "
            f"({100*cxl_avg:.1f}%)."
        )
    elif distance_to_cxl < distance_to_control:
        closer_text = (
            f"This eye's score is **closer to the CXL/progression-like average "
            f"({100*cxl_avg:.1f}%)** than to the stable/control average "
            f"({100*control_avg:.1f}%)."
        )
    else:
        closer_text = (
            "This eye's score falls approximately halfway between the stable/control "
            "and CXL/progression-like validation averages."
        )

    st.write(closer_text)
    st.caption(
        "These averages come from patient-level out-of-fold validation. "
        "They help interpret the score visually; they do not define treatment thresholds."
    )




def nkpi_score(bundle, probability):
    """Distribution-anchored 0–100 progression phenotype index."""
    ref = bundle["reference_scores"]
    anchors = bundle.get("nkpi_anchors", {})
    stable_anchor = anchors.get(
        "stable_anchor",
        ref["control"].get("p05", ref["control"].get("p01", ref["control"]["min"])),
    )
    cxl_anchor = anchors.get(
        "cxl_anchor",
        ref["cxl"].get("p95", ref["cxl"].get("p99", ref["cxl"]["max"])),
    )
    denominator = max(cxl_anchor - stable_anchor, 1e-8)
    score = 100 * (np.asarray(probability, dtype=float) - stable_anchor) / denominator
    clipped = np.clip(score, 0, 100)
    if np.ndim(clipped) == 0:
        return float(clipped)
    return clipped


def likeness_category(score):
    if score < 20:
        return "Very stable phenotype"
    if score < 40:
        return "Mild progression phenotype"
    if score < 60:
        return "Moderate progression phenotype"
    if score < 80:
        return "High progression phenotype"
    return "Very high progression phenotype"


def fold_displayed_probabilities(bundle, feature_row):
    probabilities = []
    for _, model_object in bundle["cv_models"]:
        raw = float(predict_model_object(model_object, feature_row)[0])
        if bundle.get("use_calibration", True):
            probability = float(
                bundle["calibrator"].predict_proba(
                    logit([raw]).reshape(-1, 1)
                )[:, 1][0]
            )
        else:
            probability = raw
        probabilities.append(probability)
    return np.asarray(probabilities, dtype=float)


def prediction_reliability(bundle, feature_row):
    reference = bundle["reliability_reference"]

    # 50%: agreement across the five fold models
    fold_probabilities = fold_displayed_probabilities(bundle, feature_row)
    fold_nkpi = nkpi_score(bundle, fold_probabilities)
    fold_sd = float(np.std(fold_nkpi, ddof=0))
    model_agreement = float(100 * np.exp(-((fold_sd / 20.0) ** 2)))

    # 30%: agreement among the 20 most similar development-cohort eyes
    transformed = reference["transformer"].transform(feature_row)
    validation_X = np.asarray(reference["standardized_features"], dtype=float)
    distances = np.sqrt(np.sum((validation_X - transformed[0]) ** 2, axis=1))
    k = min(int(reference.get("n_neighbors", 20)), len(distances))
    nearest_indices = np.argsort(distances)[:k]
    nearest_distances = distances[nearest_indices]
    nearest_outcomes = np.asarray(reference["outcomes"])[nearest_indices]

    weights = 1.0 / np.maximum(nearest_distances, 0.05)
    weighted_cxl_fraction = float(np.sum(weights * nearest_outcomes) / np.sum(weights))
    similar_case_agreement = 100 * max(weighted_cxl_fraction, 1 - weighted_cxl_fraction)

    # 20%: representation of the feature profile in the development cohort
    nearest_patient_distance = float(nearest_distances[0])
    median_distance = float(reference["nearest_distance_median"])
    p95_distance = float(reference["nearest_distance_p95"])

    if nearest_patient_distance <= median_distance:
        data_representation = 100.0
    elif nearest_patient_distance <= p95_distance:
        fraction = (
            (nearest_patient_distance - median_distance)
            / max(p95_distance - median_distance, 1e-8)
        )
        data_representation = 100.0 - 40.0 * fraction
    else:
        excess = (
            (nearest_patient_distance - p95_distance)
            / max(p95_distance, 1e-8)
        )
        data_representation = max(20.0, 60.0 - 40.0 * excess)

    reliability = (
        0.50 * model_agreement
        + 0.30 * similar_case_agreement
        + 0.20 * data_representation
    )
    reliability = float(np.clip(reliability, 0, 100))

    if reliability >= 85:
        label = "High"
    elif reliability >= 70:
        label = "Moderate"
    else:
        label = "Low"

    details = {
        "model_agreement": model_agreement,
        "similar_case_agreement": similar_case_agreement,
        "data_representation": data_representation,
        "model_range": (
            float(np.percentile(fold_nkpi, 10)),
            float(np.percentile(fold_nkpi, 90)),
        ),
    }
    return reliability, label, details


def reason_rows(bundle, feature_row):
    explanation = score_impact_explanation(bundle, feature_row)
    upward = explanation[explanation["impact"] > 0].head(2)
    downward = explanation[explanation["impact"] < 0].head(2)
    return upward, downward


def compact_reason(row, direction):
    phrase = feature_phrase(row).split(":")[0]
    points = 100 * abs(row["impact"])
    verb = "increased" if direction == "up" else "lowered"
    return f"{phrase} {verb} the displayed probability by about {points:.1f} points."


def clinical_interpretation(bundle, probability, likeness, category):
    control_avg = bundle["reference_scores"]["control"]["mean"]
    cxl_avg = bundle["reference_scores"]["cxl"]["mean"]
    if abs(probability - control_avg) < abs(probability - cxl_avg):
        relation = "closer to the stable/control cohort"
    else:
        relation = "closer to the CXL/progression-like cohort"
    return (
        f"This eye is {relation} in the internal validation data. "
        f"Its Northwestern KCN Progression Index is {likeness:.0f}/100 ({category})."
    )


def make_pdf_report(bundle, feature_row, probability, raw, likeness, category, reliability, reliability_label, reliability_details):
    upward, downward = reason_rows(bundle, feature_row)
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=42,
        leftMargin=42,
        topMargin=42,
        bottomMargin=42,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitlePurple",
        parent=styles["Title"],
        textColor=colors.HexColor("#4E2A84"),
        alignment=TA_CENTER,
        fontSize=18,
        leading=22,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#5D5368"),
        fontSize=9,
    )
    story = [
        Paragraph("Northwestern Keratoconus Decision Support Tool", title_style),
        Paragraph("KCN Progression Index Assessment • Research Prototype • Version 9.3", subtitle_style),
        Spacer(1, 16),
    ]

    summary_data = [
        ["Northwestern KCN Progression Index", f"{likeness:.0f}/100"],
        ["Category", category],
        ["Displayed probability", f"{100*probability:.1f}%"],
        ["Prediction Reliability", f"{reliability:.0f}/100 ({reliability_label})"],
        ["Model range", f"{reliability_details['model_range'][0]:.0f}–{reliability_details['model_range'][1]:.0f}"],
        ["Stable/control validation average", f"{100*bundle['reference_scores']['control']['mean']:.1f}%"],
        ["CXL/progression-like validation average", f"{100*bundle['reference_scores']['cxl']['mean']:.1f}%"],
    ]
    table = Table(summary_data, colWidths=[250, 220])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#EDE5F5")),
        ("TEXTCOLOR", (0,0), (-1,-1), colors.HexColor("#25222A")),
        ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#D7CBE5")),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("PADDING", (0,0), (-1,-1), 8),
    ]))
    story += [table, Spacer(1, 14)]

    story.append(Paragraph("<b>Interpretation</b>", styles["Heading3"]))
    story.append(Paragraph(
        clinical_interpretation(bundle, probability, likeness, category),
        styles["BodyText"],
    ))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Main reasons pushing the score higher</b>", styles["Heading3"]))
    if len(upward):
        for _, row in upward.iterrows():
            story.append(Paragraph("• " + compact_reason(row, "up"), styles["BodyText"]))
    else:
        story.append(Paragraph("• No major upward contributor identified.", styles["BodyText"]))

    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>Main reasons pushing the score lower</b>", styles["Heading3"]))
    if len(downward):
        for _, row in downward.iterrows():
            story.append(Paragraph("• " + compact_reason(row, "down"), styles["BodyText"]))
    else:
        story.append(Paragraph("• No major downward contributor identified.", styles["BodyText"]))

    story.append(Spacer(1, 14))
    story.append(Paragraph("<b>Patient inputs</b>", styles["Heading3"]))
    rows = [["Variable", "Value"]]
    for feature in bundle["features"]:
        label = bundle["feature_display_names"].get(feature, feature)
        rows.append([label, f"{float(feature_row.iloc[0][feature]):.3f}"])
    input_table = Table(rows, colWidths=[300, 170])
    input_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#4E2A84")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#D9D3DE")),
        ("PADDING", (0,0), (-1,-1), 6),
    ]))
    story.append(input_table)
    story.append(Spacer(1, 14))
    story.append(Paragraph(
        "Research use only. This tool estimates similarity to CXL/progression-like eyes "
        "in the internal development cohort. It is not an externally validated probability "
        "of future biological progression and should not determine whether CXL is performed.",
        ParagraphStyle("Disclaimer", parent=styles["BodyText"], fontSize=8, textColor=colors.HexColor("#6D6474")),
    ))
    story.append(Paragraph(
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        ParagraphStyle("Timestamp", parent=styles["BodyText"], fontSize=8, textColor=colors.HexColor("#6D6474")),
    ))
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def reset_app():
    st.session_state.clear()
    st.rerun()



def render_score(bundle, feature_row, title, key_prefix):
    raw = raw_probability(bundle, feature_row)
    probability = calibrated_probability(bundle, feature_row)
    likeness = nkpi_score(bundle, probability)
    category = likeness_category(likeness)
    reliability, reliability_label, reliability_details = prediction_reliability(bundle, feature_row)
    upward, downward = reason_rows(bundle, feature_row)

    st.markdown(
        f"""
        <div class="clinical-card">
            <div class="score-label">Northwestern KCN Progression Index</div>
            <div class="score-number">{likeness:.0f}<span style="font-size:1.6rem;color:#6D6474"> / 100</span></div>
            <div class="score-sub">{category}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="clinical-card">
            <div class="gauge-labels"><span>Stable eye</span><span>CXL-like eye</span></div>
            <div class="gauge">
                <div class="marker" style="left:{likeness:.1f}%"></div>
            </div>
            <div class="small-muted" style="text-align:center">
                Higher scores indicate a more concerning progression-associated phenotype.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    model_low, model_high = reliability_details["model_range"]
    st.markdown(
        f"""
        <div class="clinical-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:.45rem">
                <b style="color:{PURPLE_DARK}">Prediction Reliability</b>
                <b>{reliability:.0f} / 100 — {reliability_label}</b>
            </div>
            <div class="confidence-track"><div class="confidence-fill" style="width:{reliability:.1f}%"></div></div>
            <div class="small-muted" style="margin-top:.55rem">
                Model range: <b>{model_low:.0f}–{model_high:.0f}</b>.
                Reliability reflects agreement across model versions, similar validation eyes,
                and development-cohort representation—not certainty of future progression.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    interpretation = clinical_interpretation(bundle, probability, likeness, category)
    st.markdown(
        f'<div class="clinical-card"><div class="score-label" style="text-align:left">Clinical interpretation</div>'
        f'<div class="interpretation">{html.escape(interpretation)}</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="clinical-card"><div class="score-label" style="text-align:left">Main reasons</div>', unsafe_allow_html=True)
    if len(upward):
        for _, row in upward.iterrows():
            st.markdown(f'<div class="reason-up">↑ {html.escape(compact_reason(row, "up"))}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="reason-up">↑ No major upward contributor was identified.</div>', unsafe_allow_html=True)
    if len(downward):
        for _, row in downward.iterrows():
            st.markdown(f'<div class="reason-down">↓ {html.escape(compact_reason(row, "down"))}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="reason-down">↓ No major downward contributor was identified.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    if reliability < 70:
        st.warning(
            "Interpret with caution: this result has low prediction reliability because "
            "the model versions, similar validation eyes, or cohort representation do not "
            "strongly support one consistent estimate."
        )
    elif reliability < 85:
        st.info(
            "This result has moderate prediction reliability and should be interpreted "
            "together with serial tomography and clinical judgment."
        )
    else:
        st.success(
            "This result has high prediction reliability within the internal development cohort."
        )


    pdf_bytes = make_pdf_report(
        bundle, feature_row, probability, raw, likeness, category, reliability, reliability_label, reliability_details
    )
    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            "Download one-page PDF report",
            data=pdf_bytes,
            file_name=f"KCN_CXL_Likeness_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
            width="stretch",
            key=f"{key_prefix}_pdf_download",
        )
    with col2:
        st.button("Reset patient", on_click=reset_app, width="stretch", key=f"{key_prefix}_reset")

    with st.expander("Advanced model details", expanded=False):
        ref = bundle["reference_scores"]
        st.write(f"Displayed probability: **{100*probability:.1f}%**")
        st.write(f"Raw model score: **{100*raw:.1f}/100**")
        st.write(f"Stable/control validation average (reference only): **{100*ref['control']['mean']:.1f}%**")
        st.write(f"CXL/progression-like validation average (reference only): **{100*ref['cxl']['mean']:.1f}%**")
        st.write(f"Prediction Reliability: **{reliability:.0f}/100 ({reliability_label})**")
        st.write(f"Model agreement: **{reliability_details['model_agreement']:.0f}/100**")
        st.write(f"Similar-case agreement: **{reliability_details['similar_case_agreement']:.0f}/100**")
        st.write(f"Data representation: **{reliability_details['data_representation']:.0f}/100**")
        st.caption(
            "Prediction Reliability is a stability/support index. It is not the probability "
            "that the NKPI is correct and not the probability of future progression."
        )
        anchors = bundle["nkpi_anchors"]
        st.write(
            f"Stable/control anchor (5th percentile): **{100*anchors['stable_anchor']:.1f}%**"
        )
        st.write(
            f"CXL/progression-like anchor (95th percentile): **{100*anchors['cxl_anchor']:.1f}%**"
        )
        st.write(
            "NKPI calculation: the displayed model probability is positioned between the "
            "5th percentile of stable/control validation scores and the 95th percentile of "
            "CXL/progression-like validation scores, then rescaled from 0 to 100."
        )
        show_detailed_explanation(bundle, feature_row, key_prefix=key_prefix)
        show_model_details(bundle, label=f"{key_prefix.replace('_', ' ').title()} model and calibration details")

    st.caption(
        "Research prototype only. The Northwestern KCN Progression Index is a relative progression-phenotype index, "
        "not a literal percentage chance of future progression or a treatment recommendation."
    )



# ---------------------------------------------------------------------
# Version 8: Deidentified JSON import from the local offline extractor
# ---------------------------------------------------------------------

def longitudinal_feature_row(bundle, baseline_values, followup_values, interval_days, age):
    years = float(interval_days) / 365.25
    if years <= 0:
        raise ValueError("Scan interval must be greater than zero.")

    def worsening(first, final, decrease_is_worse):
        slope = (float(final) - float(first)) / years
        return -slope if decrease_is_worse else slope

    values = {
        "baseline_A": baseline_values["A"],
        "baseline_B": baseline_values["B"],
        "baseline_C": baseline_values["C"],
        "baseline_Kmax": baseline_values["Kmax"],
        "baseline_BAD_D": baseline_values["BAD_D"],
        "baseline_ARTmax": baseline_values["ARTmax"],
        "A_worse_per_year": worsening(baseline_values["A"], followup_values["A"], True),
        "B_worse_per_year": worsening(baseline_values["B"], followup_values["B"], True),
        "C_worse_per_year": worsening(baseline_values["C"], followup_values["C"], True),
        "Kmax_worse_per_year": worsening(baseline_values["Kmax"], followup_values["Kmax"], False),
        "BAD_D_worse_per_year": worsening(baseline_values["BAD_D"], followup_values["BAD_D"], False),
        "ARTmax_worse_per_year": worsening(baseline_values["ARTmax"], followup_values["ARTmax"], True),
        "age": age,
    }
    return pd.DataFrame([{feature: values[feature] for feature in bundle["features"]}])


def baseline_feature_row(bundle, eye_values, age):
    values = {
        "baseline_A": eye_values["A"],
        "baseline_B": eye_values["B"],
        "baseline_C": eye_values["C"],
        "baseline_Kmax": eye_values["Kmax"],
        "baseline_BAD_D": eye_values["BAD_D"],
        "baseline_ARTmax": eye_values["ARTmax"],
        "age": age,
    }
    return pd.DataFrame([{feature: values[feature] for feature in bundle["features"]}])


def validate_eye_values(values):
    required = ["A", "B", "C", "Kmax", "BAD_D", "ARTmax"]
    missing = [field for field in required if field not in values]
    if missing:
        raise ValueError("Missing eye value(s): " + ", ".join(missing))
    return {field: float(values[field]) for field in required}



def clean_json_text(raw_text):
    """Accept plain JSON or JSON copied with Markdown code fences."""
    text = str(raw_text or "").strip()
    if not text:
        return ""

    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    first = text.find("{")
    last = text.rfind("}")
    if first >= 0 and last > first:
        text = text[first:last + 1]
    return text.strip()


def normalize_eye_values(values):
    aliases = {
        "A": ["A", "a", "ARC", "arc"],
        "B": ["B", "b", "PRC", "prc"],
        "C": ["C", "c", "Pachy", "pachy", "thinnest_pachymetry"],
        "Kmax": ["Kmax", "KMAX", "kmax", "K_max"],
        "BAD_D": ["BAD_D", "BAD-D", "bad_d", "bad-d", "BADD"],
        "ARTmax": ["ARTmax", "ARTMAX", "artmax", "ART_max"],
    }
    normalized = {}
    for canonical, candidates in aliases.items():
        for candidate in candidates:
            if candidate in values:
                normalized[canonical] = values[candidate]
                break
    return normalized


def normalize_import_payload(payload):
    normalized = dict(payload)
    mode = str(normalized.get("mode", "")).strip().lower()
    normalized["mode"] = mode

    if mode == "baseline":
        source_eyes = normalized.get("eyes", {})
        normalized["eyes"] = {
            str(eye).upper(): normalize_eye_values(values)
            for eye, values in source_eyes.items()
            if str(eye).upper() in {"OD", "OS"} and isinstance(values, dict)
        }
    elif mode == "longitudinal":
        for section in ("baseline", "followup"):
            source_eyes = normalized.get(section, {})
            normalized[section] = {
                str(eye).upper(): normalize_eye_values(values)
                for eye, values in source_eyes.items()
                if str(eye).upper() in {"OD", "OS"} and isinstance(values, dict)
            }
    return normalized


def validate_import_payload(payload):
    if payload.get("nkpi_import_version") != "1.0":
        raise ValueError("Unsupported or missing nkpi_import_version. Expected 1.0.")

    mode = payload.get("mode")
    if mode not in {"baseline", "longitudinal"}:
        raise ValueError("Mode must be 'baseline' or 'longitudinal'.")

    age = float(payload["age"])
    if not 1 <= age <= 100:
        raise ValueError("Age must be between 1 and 100.")

    if mode == "baseline" and not payload.get("eyes"):
        raise ValueError("No OD or OS measurements were found.")

    if mode == "longitudinal":
        interval_days = int(payload["interval_days"])
        if interval_days < 1:
            raise ValueError("interval_days must be greater than zero.")
        common_eyes = set(payload.get("baseline", {})).intersection(
            payload.get("followup", {})
        )
        if not common_eyes:
            raise ValueError("No eye is present in both baseline and follow-up data.")
    return payload


def clear_json_import():
    st.session_state.pop("v81_import_payload", None)
    st.session_state.pop("v81_import_error", None)
    st.session_state["v81_json_paste"] = ""
    st.session_state["v81_json_uploader_nonce"] = (
        st.session_state.get("v81_json_uploader_nonce", 0) + 1
    )



def render_payload_results(payload, key_namespace):
    mode = payload["mode"]
    age = float(payload["age"])
    case_id = str(payload.get("case_id", "Deidentified case"))

    summary_columns = st.columns(4)
    summary_columns[0].metric("Case", case_id)
    summary_columns[1].metric("Mode", "Baseline" if mode == "baseline" else "Longitudinal")
    summary_columns[2].metric("Age", f"{age:.0f}")
    if mode == "longitudinal":
        summary_columns[3].metric("Interval", f"{int(payload['interval_days'])} days")
    else:
        summary_columns[3].metric("Eyes detected", str(len(payload.get("eyes", {}))))

    st.caption("The random case code is not used by the prediction model.")
    st.markdown("---")
    st.markdown("## NKPI results")

    if mode == "baseline":
        eyes = payload.get("eyes", {})
        valid_rows = {}
        for eye in ("OD", "OS"):
            if eye not in eyes:
                continue
            try:
                vals = validate_eye_values(eyes[eye])
                valid_rows[eye] = baseline_feature_row(BASELINE_BUNDLE, vals, age)
            except Exception as exc:
                st.warning(f"{eye}: {exc}")

        if not valid_rows:
            st.error("No valid OD or OS measurements were found.")
            return

        containers = st.columns(2) if len(valid_rows) == 2 else [st.container()]
        for container, eye in zip(containers, sorted(valid_rows)):
            with container:
                st.markdown(f"## {'Right eye — OD' if eye == 'OD' else 'Left eye — OS'}")
                render_score(
                    BASELINE_BUNDLE,
                    valid_rows[eye],
                    f"Imported {eye} Baseline NKPI",
                    key_prefix=f"{key_namespace}_baseline_{eye.lower()}",
                )
    else:
        interval_days = int(payload["interval_days"])
        baseline = payload.get("baseline", {})
        followup = payload.get("followup", {})
        valid_rows = {}
        common_eyes = [eye for eye in ("OD", "OS") if eye in baseline and eye in followup]

        for eye in common_eyes:
            try:
                first = validate_eye_values(baseline[eye])
                second = validate_eye_values(followup[eye])
                valid_rows[eye] = longitudinal_feature_row(
                    TWO_SCAN_BUNDLE, first, second, interval_days, age
                )
            except Exception as exc:
                st.warning(f"{eye}: {exc}")

        if not valid_rows:
            st.error("No complete eye was found in both visits.")
            return

        containers = st.columns(2) if len(valid_rows) == 2 else [st.container()]
        for container, eye in zip(containers, sorted(valid_rows)):
            with container:
                st.markdown(f"## {'Right eye — OD' if eye == 'OD' else 'Left eye — OS'}")
                render_score(
                    TWO_SCAN_BUNDLE,
                    valid_rows[eye],
                    f"Imported {eye} Longitudinal NKPI",
                    key_prefix=f"{key_namespace}_longitudinal_{eye.lower()}",
                )


def render_integrated_pentacam_workflow():
    st.header("Pentacam ZIP → NKPI")
    st.write(
        "Select one Continuum ZIP for a baseline calculation or two ZIPs for a longitudinal calculation. "
        "The source images are processed inside the browser component. Only confirmed numeric model inputs "
        "are returned to the Python calculator."
    )
    st.info(
        "Privacy boundary: the original ZIP and report images remain inside the browser component and are not "
        "returned to the Streamlit Python backend. Names, MRNs, DOBs, exact dates, filenames, and images are "
        "excluded from the returned payload."
    )

    component_result = pentacam_local_extractor(
        reset_token=st.session_state.get("pentacam_reset_token", 0),
        last_case_id=(st.session_state.get("integrated_payload") or {}).get("case_id"),
        default=None,
        key="pentacam_local_extractor_v9",
    )

    if isinstance(component_result, dict):
        action = component_result.get("action")
        nonce = component_result.get("nonce")
        event_key = f"{action}:{nonce}"
        if event_key != st.session_state.get("last_component_event"):
            st.session_state["last_component_event"] = event_key
            if action == "submit":
                try:
                    payload = normalize_import_payload(component_result.get("payload", {}))
                    payload = validate_import_payload(payload)
                    st.session_state["integrated_payload"] = payload
                    st.session_state.pop("integrated_error", None)
                except Exception as exc:
                    st.session_state.pop("integrated_payload", None)
                    st.session_state["integrated_error"] = str(exc)
            elif action == "clear":
                st.session_state.pop("integrated_payload", None)
                st.session_state.pop("integrated_error", None)
                st.session_state["pentacam_reset_token"] = (
                    st.session_state.get("pentacam_reset_token", 0) + 1
                )

    if st.session_state.get("integrated_error"):
        st.error("The confirmed Pentacam measurements could not be processed: " + st.session_state["integrated_error"])

    payload = st.session_state.get("integrated_payload")
    if payload:
        st.success("Confirmed Pentacam measurements received. The NKPI results are shown below.")
        render_payload_results(payload, key_namespace="integrated")

def render_deidentified_import():
    st.header("Paste JSON and Calculate")
    st.write(
        "Copy the deidentified JSON from the NKPI Browser Pentacam Extractor, "
        "paste it below, and calculate OD and OS together. You may also upload "
        "the downloaded .json file."
    )
    st.success(
        "Fast workflow: Continuum ZIP → browser extractor → Copy JSON → "
        "paste here → Calculate both eyes."
    )
    st.warning(
        "Paste or upload only the deidentified JSON. Do not upload the original "
        "Continuum ZIP or Pentacam report images to this public website."
    )

    if "v81_json_uploader_nonce" not in st.session_state:
        st.session_state["v81_json_uploader_nonce"] = 0

    with st.expander("What should the pasted text look like?", expanded=False):
        example_payload = {
            "nkpi_import_version": "1.0",
            "case_id": "NKPI-A1B2C3D4",
            "mode": "baseline",
            "age": 25,
            "eyes": {
                "OD": {"A": 7.49, "B": 6.06, "C": 533, "Kmax": 46.5, "BAD_D": 1.97, "ARTmax": 330},
                "OS": {"A": 7.53, "B": 5.95, "C": 535, "Kmax": 46.4, "BAD_D": 2.07, "ARTmax": 316},
            },
        }
        st.code(json.dumps(example_payload, indent=2), language="json")

    with st.form("v81_json_import_form", clear_on_submit=False):
        pasted = st.text_area(
            "Paste deidentified JSON",
            height=310,
            key="v81_json_paste",
            placeholder="Paste the full JSON copied from the browser extractor here.",
        )
        uploaded_json = st.file_uploader(
            "Or upload the deidentified .json file",
            type=["json"],
            key=f"v81_json_upload_{st.session_state['v81_json_uploader_nonce']}",
        )
        submitted = st.form_submit_button(
            "Calculate NKPI for both eyes",
            width="stretch",
        )

    if submitted:
        st.session_state.pop("v81_import_error", None)
        try:
            raw_text = pasted.strip()
            if not raw_text and uploaded_json is not None:
                raw_text = uploaded_json.getvalue().decode("utf-8")
            if not raw_text:
                raise ValueError("Paste JSON or upload a .json file first.")

            payload = json.loads(clean_json_text(raw_text))
            payload = normalize_import_payload(payload)
            payload = validate_import_payload(payload)
            st.session_state["v81_import_payload"] = payload
        except Exception as exc:
            st.session_state.pop("v81_import_payload", None)
            st.session_state["v81_import_error"] = str(exc)

    if st.session_state.get("v81_import_error"):
        st.error("The JSON could not be processed: " + st.session_state["v81_import_error"])

    payload = st.session_state.get("v81_import_payload")
    if not payload:
        st.info(
            "Paste the JSON and click **Calculate NKPI for both eyes**. "
            "The calculator will automatically select the baseline or longitudinal model."
        )
        return

    mode = payload["mode"]
    age = float(payload["age"])
    case_id = str(payload.get("case_id", "Deidentified case"))

    summary_columns = st.columns(4)
    summary_columns[0].metric("Case", case_id)
    summary_columns[1].metric("Mode", "Baseline" if mode == "baseline" else "Longitudinal")
    summary_columns[2].metric("Age", f"{age:.0f}")
    if mode == "longitudinal":
        summary_columns[3].metric("Interval", f"{int(payload['interval_days'])} days")
    else:
        summary_columns[3].metric("Eyes detected", str(len(payload.get("eyes", {}))))

    st.caption("The case code is deidentified and is not used as a model predictor.")

    st.button(
        "Clear imported case",
        key="v81_clear_import",
        on_click=clear_json_import,
        width="stretch",
    )

    st.markdown("---")
    st.markdown("## NKPI results")

    if mode == "baseline":
        eyes = payload.get("eyes", {})
        valid_rows = {}
        for eye in ("OD", "OS"):
            if eye not in eyes:
                continue
            try:
                vals = validate_eye_values(eyes[eye])
                valid_rows[eye] = baseline_feature_row(BASELINE_BUNDLE, vals, age)
            except Exception as exc:
                st.warning(f"{eye}: {exc}")

        if not valid_rows:
            st.error("No valid OD or OS measurements were found.")
            return

        containers = st.columns(2) if len(valid_rows) == 2 else [st.container()]
        for container, eye in zip(containers, sorted(valid_rows)):
            with container:
                st.markdown(f"## {'Right eye — OD' if eye == 'OD' else 'Left eye — OS'}")
                render_score(
                    BASELINE_BUNDLE,
                    valid_rows[eye],
                    f"Imported {eye} Baseline NKPI",
                    key_prefix=f"v81_import_baseline_{eye.lower()}",
                )

    else:
        interval_days = int(payload["interval_days"])
        baseline = payload.get("baseline", {})
        followup = payload.get("followup", {})
        valid_rows = {}
        common_eyes = [eye for eye in ("OD", "OS") if eye in baseline and eye in followup]

        for eye in common_eyes:
            try:
                first = validate_eye_values(baseline[eye])
                second = validate_eye_values(followup[eye])
                valid_rows[eye] = longitudinal_feature_row(
                    TWO_SCAN_BUNDLE, first, second, interval_days, age
                )
            except Exception as exc:
                st.warning(f"{eye}: {exc}")

        if not valid_rows:
            st.error("No complete eye was found in both visits.")
            return

        containers = st.columns(2) if len(valid_rows) == 2 else [st.container()]
        for container, eye in zip(containers, sorted(valid_rows)):
            with container:
                st.markdown(f"## {'Right eye — OD' if eye == 'OD' else 'Left eye — OS'}")
                render_score(
                    TWO_SCAN_BUNDLE,
                    valid_rows[eye],
                    f"Imported {eye} Longitudinal NKPI",
                    key_prefix=f"v81_import_longitudinal_{eye.lower()}",
                )


def render_baseline():
    bundle = BASELINE_BUNDLE
    st.header("Baseline / First-Visit Calculator")
    st.write(
        "Use this calculator when only the patient's first Pentacam examination is available."
    )
    show_model_details(bundle, label="Baseline model and calibration details")

    age = st.number_input(
        "Patient age at baseline scan",
        min_value=1.0,
        max_value=100.0,
        value=25.0,
        step=1.0,
        key="baseline_age",
    )

    columns = st.columns(3)
    with columns[0]:
        A = st.number_input("Baseline A", value=7.50, step=0.01, format="%.2f")
        Kmax = st.number_input("Baseline Kmax", value=50.0, step=0.1)
    with columns[1]:
        B = st.number_input("Baseline B", value=6.20, step=0.01, format="%.2f")
        BAD_D = st.number_input("Baseline BAD-D", value=5.0, step=0.1)
    with columns[2]:
        C = st.number_input("Baseline C / thinnest pachy", value=470.0, step=1.0)
        ARTmax = st.number_input("Baseline ARTmax", value=300.0, step=1.0)

    values = {
        "baseline_A": A,
        "baseline_B": B,
        "baseline_C": C,
        "baseline_Kmax": Kmax,
        "baseline_BAD_D": BAD_D,
        "baseline_ARTmax": ARTmax,
        "age": age,
    }
    feature_row = pd.DataFrame([
        {feature: values[feature] for feature in bundle["features"]}
    ])
    render_score(
        bundle,
        feature_row,
        "Baseline KCN Progression Index Assessment",
        key_prefix="baseline",
    )


def render_two_scan():
    bundle = TWO_SCAN_BUNDLE
    st.header("Two-Scan Longitudinal Calculator")
    st.write(
        "Use this calculator when baseline and follow-up Pentacam examinations are available. "
        "Annualized worsening is calculated automatically."
    )
    show_model_details(bundle, label="Two-scan model and calibration details")

    age = st.number_input(
        "Patient age at first scan",
        min_value=1.0,
        max_value=100.0,
        value=25.0,
        step=1.0,
        key="two_scan_age",
    )
    years = st.number_input(
        "Years between scans",
        min_value=0.05,
        max_value=10.0,
        value=1.0,
        step=0.1,
    )

    columns = st.columns(3)
    with columns[0]:
        A_first = st.number_input("A first scan", value=7.50, step=0.01, format="%.2f")
        A_final = st.number_input("A final scan", value=7.40, step=0.01, format="%.2f")
    with columns[1]:
        B_first = st.number_input("B first scan", value=6.20, step=0.01, format="%.2f")
        B_final = st.number_input("B final scan", value=6.10, step=0.01, format="%.2f")
    with columns[2]:
        C_first = st.number_input("C first scan", value=470.0, step=1.0)
        C_final = st.number_input("C final scan", value=462.0, step=1.0)

    columns = st.columns(3)
    with columns[0]:
        K_first = st.number_input("Kmax first scan", value=50.0, step=0.1)
        K_final = st.number_input("Kmax final scan", value=51.0, step=0.1)
    with columns[1]:
        BAD_first = st.number_input("BAD-D first scan", value=5.0, step=0.1)
        BAD_final = st.number_input("BAD-D final scan", value=5.5, step=0.1)
    with columns[2]:
        ART_first = st.number_input("ARTmax first scan", value=300.0, step=1.0)
        ART_final = st.number_input("ARTmax final scan", value=285.0, step=1.0)

    def worsening(first, final, interval, decrease_is_worse):
        slope = (final - first) / interval
        return -slope if decrease_is_worse else slope

    values = {
        "baseline_A": A_first,
        "baseline_B": B_first,
        "baseline_C": C_first,
        "baseline_Kmax": K_first,
        "baseline_BAD_D": BAD_first,
        "baseline_ARTmax": ART_first,
        "A_worse_per_year": worsening(A_first, A_final, years, True),
        "B_worse_per_year": worsening(B_first, B_final, years, True),
        "C_worse_per_year": worsening(C_first, C_final, years, True),
        "Kmax_worse_per_year": worsening(K_first, K_final, years, False),
        "BAD_D_worse_per_year": worsening(BAD_first, BAD_final, years, False),
        "ARTmax_worse_per_year": worsening(ART_first, ART_final, years, True),
        "age": age,
    }
    feature_row = pd.DataFrame([
        {feature: values[feature] for feature in bundle["features"]}
    ])

    with st.expander("Auto-calculated annualized worsening", expanded=False):
        st.dataframe(pd.DataFrame({
            "Variable": [
                "A worsening/year",
                "B worsening/year",
                "C worsening/year",
                "Kmax worsening/year",
                "BAD-D worsening/year",
                "ARTmax worsening/year",
            ],
            "Value": [
                values["A_worse_per_year"],
                values["B_worse_per_year"],
                values["C_worse_per_year"],
                values["Kmax_worse_per_year"],
                values["BAD_D_worse_per_year"],
                values["ARTmax_worse_per_year"],
            ],
        }), width="stretch")

    render_score(
        bundle,
        feature_row,
        "Two-scan KCN Progression Index Assessment",
        key_prefix="two_scan",
    )


st.markdown(
    """
    <div class="hero">
        <h1>Northwestern Keratoconus Decision Support Tool</h1>
        <p>KCN Progression Index Assessment • Research Prototype • Version 9.3</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.info(
    "Upload Pentacam ZIP files directly in the first tab. Extraction occurs locally inside the browser "
    "component, and the confirmed numeric measurements feed the NKPI model on this same page. The NKPI "
    "is a progression-phenotype index, not a validated probability of future progression."
)

tab0, tab1, tab2, tab3 = st.tabs([
    "Pentacam ZIP → NKPI",
    "JSON backup",
    "Manual baseline",
    "Manual longitudinal",
])
with tab0:
    render_integrated_pentacam_workflow()
with tab1:
    render_deidentified_import()
with tab2:
    render_baseline()
with tab3:
    render_two_scan()

st.markdown(
    """
    <div style="text-align:center;color:#746B7B;font-size:.78rem;margin-top:2.5rem">
        Northwestern Keratoconus Decision Support Tool • Research Prototype • Version 9.3
    </div>
    """,
    unsafe_allow_html=True,
)
