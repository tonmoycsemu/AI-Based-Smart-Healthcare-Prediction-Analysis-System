"""Plotly chart helpers with one consistent look (EIR-UI-05)."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import DISEASES
from utils.feature_specs import label_of

FONT = "Avenir Next, Avenir, Segoe UI, Helvetica Neue, Arial, sans-serif"
INK = "#12343B"
MUTED = "#5E7275"
GRID = "#E3EBE9"
DISEASE_COLORS = {DISEASES[k]["label"]: v["color"] for k, v in DISEASES.items()}
ALGO_COLORS = {"Logistic Regression": "#0E7C86", "Random Forest": "#2F7D5B",
               "Support Vector Machine": "#5B4DB7", "Decision Tree": "#B45309",
               "Majority-class baseline": "#9AAAAD"}


def style(fig: go.Figure, height: int = 340, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height, font=dict(family=FONT, color=INK, size=13),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=48, b=10), showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.2, x=0, title=None),
        title=dict(font=dict(size=15, color=INK), x=0, xanchor="left"),
        hoverlabel=dict(font_family=FONT),
    )
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    return fig


def disease_bar(counts: dict, title: str = "Predictions by disease") -> go.Figure:
    rows = [{"Disease": DISEASES[d]["label"], "Predictions": counts.get(d, {}).get("total", 0)} for d in DISEASES]
    df = pd.DataFrame(rows)
    fig = px.bar(df, x="Disease", y="Predictions", color="Disease", color_discrete_map=DISEASE_COLORS,
                 text="Predictions", title=title)
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(title=None)
    return style(fig, legend=False)


def disease_pie(counts: dict, title: str = "Share of predictions") -> go.Figure:
    rows = [{"Disease": DISEASES[d]["label"], "Predictions": counts.get(d, {}).get("total", 0)} for d in DISEASES]
    df = pd.DataFrame(rows)
    fig = px.pie(df, names="Disease", values="Predictions", color="Disease",
                 color_discrete_map=DISEASE_COLORS, hole=0.55, title=title)
    fig.update_traces(textinfo="percent", textposition="inside", insidetextfont=dict(color="white"),
                      sort=False)
    return style(fig, legend=True)


def result_split_bar(counts: dict, title: str = "Results by disease") -> go.Figure:
    rows = []
    for d in DISEASES:
        c = counts.get(d, {"total": 0, "positives": 0})
        rows.append({"Disease": DISEASES[d]["label"], "Result": "Higher likelihood", "Count": c["positives"]})
        rows.append({"Disease": DISEASES[d]["label"], "Result": "Lower likelihood",
                     "Count": c["total"] - c["positives"]})
    fig = px.bar(pd.DataFrame(rows), x="Disease", y="Count", color="Result", barmode="stack",
                 color_discrete_map={"Higher likelihood": "#B45309", "Lower likelihood": "#2F7D5B"},
                 text="Count", title=title)
    fig.update_xaxes(title=None)
    return style(fig)


def monthly_line(rows: list[dict], title: str = "Monthly prediction trend") -> go.Figure:
    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame({"month": [], "disease": [], "n": []})
    df["Disease"] = df["disease"].map(lambda d: DISEASES[d]["label"])
    pivot = df.pivot_table(index="month", columns="Disease", values="n", aggfunc="sum").fillna(0)
    pivot["All diseases"] = pivot.sum(axis=1)
    long = pivot.reset_index().melt(id_vars="month", var_name="Disease", value_name="Predictions")
    colors = {**DISEASE_COLORS, "All diseases": INK}
    fig = px.line(long, x="month", y="Predictions", color="Disease", markers=True, color_discrete_map=colors,
                  title=title)
    fig.update_xaxes(title=None, type="category")
    return style(fig)


def probability_gauge(probability: float, disease: str, height: int = 250) -> go.Figure:
    pct = float(probability) * 100
    color = "#B45309" if probability >= 0.5 else "#2F7D5B"
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=pct, number={"suffix": "%", "valueformat": ".1f"},
        title={"text": f"{DISEASES[disease]['label']}: estimated probability", "font": {"size": 14}},
        gauge={"axis": {"range": [0, 100], "ticksuffix": "%"}, "bar": {"color": color, "thickness": 0.35},
               "steps": [{"range": [0, 50], "color": "#DCEBE5"}, {"range": [50, 100], "color": "#F6E3CC"}],
               "threshold": {"line": {"color": INK, "width": 3}, "value": 50}},
    ))
    fig = style(fig, height=height, legend=False)
    fig.update_layout(margin=dict(l=40, r=40, t=60, b=10))
    return fig


def feature_importance_bar(disease: str, importance: dict, method: str, top: int = 12) -> go.Figure:
    df = pd.DataFrame([{"Feature": label_of(disease, k), "Importance": v} for k, v in importance.items()])
    df = df.sort_values("Importance", ascending=True).tail(top)
    fig = px.bar(df, x="Importance", y="Feature", orientation="h", text=df["Importance"].map(lambda v: f"{v:.1%}"),
                 title=f"Feature importance ({method})")
    fig.update_traces(marker_color=DISEASES[disease]["color"], textposition="outside", cliponaxis=False)
    fig.update_xaxes(tickformat=".0%", range=[0, float(df["Importance"].max()) * 1.25 if len(df) else 1],
                     title="Share of total importance")
    fig.update_yaxes(title=None)
    return style(fig, height=max(300, 34 * len(df) + 80), legend=False)


def value_position_chart(disease: str, values: dict, stats: dict, features: list[str]) -> go.Figure:
    """Show each entered value inside the dataset range, next to the class means (FR-RSK-04)."""
    rows = []
    for f in features:
        s = stats.get(f)
        v = values.get(f)
        if not s or v is None or s["max"] == s["min"]:
            continue
        span = s["max"] - s["min"]
        pos = lambda x: (x - s["min"]) / span  # noqa: E731
        name = label_of(disease, f)
        rows += [
            {"Feature": name, "Position": pos(float(v)), "Series": "Your value", "Value": float(v)},
            {"Feature": name, "Position": pos(s["mean_negative"]), "Series": "Mean, negative class",
             "Value": s["mean_negative"]},
            {"Feature": name, "Position": pos(s["mean_positive"]), "Series": "Mean, positive class",
             "Value": s["mean_positive"]},
        ]
    df = pd.DataFrame(rows)
    fig = px.scatter(df, x="Position", y="Feature", color="Series", symbol="Series",
                     hover_data={"Value": ":.4g", "Position": False},
                     color_discrete_map={"Your value": "#12343B", "Mean, negative class": "#2F7D5B",
                                         "Mean, positive class": "#B45309"},
                     symbol_map={"Your value": "diamond", "Mean, negative class": "circle",
                                 "Mean, positive class": "circle"},
                     title="Your values within the dataset range (0 = dataset minimum, 1 = maximum)")
    fig.update_traces(marker=dict(size=12, line=dict(width=1, color="white")))
    fig.update_xaxes(range=[-0.05, 1.05], tickformat=".0%", title=None)
    fig.update_yaxes(title=None)
    return style(fig, height=max(320, 32 * df["Feature"].nunique() + 110) if not df.empty else 320)


def metric_comparison(metrics: list[dict], disease: str) -> go.Figure:
    names = {"accuracy": "Accuracy", "precision_score": "Precision", "recall_score": "Recall",
             "f1_score": "F1-score", "roc_auc": "ROC-AUC"}
    rows = []
    for m in metrics:
        for k, label in names.items():
            if m.get(k) is not None:
                rows.append({"Algorithm": m["algorithm"], "Metric": label, "Score": m[k]})
    fig = px.bar(pd.DataFrame(rows), x="Metric", y="Score", color="Algorithm", barmode="group",
                 color_discrete_map=ALGO_COLORS, text_auto=".2f",
                 title=f"{DISEASES[disease]['label']}: test-set metrics by algorithm")
    fig.update_yaxes(range=[0, 1.08], tickformat=".0%", title=None)
    fig.update_xaxes(title=None)
    fig.update_traces(textfont_size=10)
    return style(fig, height=380)


def confusion_heatmap(m: dict) -> go.Figure:
    z = [[m["tn"], m["fp"]], [m["fn"], m["tp"]]]
    fig = go.Figure(go.Heatmap(
        z=z, x=["Predicted 0", "Predicted 1"], y=["Actual 0", "Actual 1"],
        text=z, texttemplate="%{text}", textfont={"size": 18}, colorscale=[[0, "#EEF5F3"], [1, "#0E7C86"]],
        showscale=False, hovertemplate="%{y}, %{x}: %{z}<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(title=m["algorithm"] + (" (active)" if m.get("is_active") else ""))
    fig = style(fig, height=250, legend=False)
    fig.update_xaxes(side="bottom", tickangle=0)
    return fig


def roc_chart(metrics: list[dict], disease: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance",
                             line=dict(color="#9AAAAD", dash="dash")))
    for m in metrics:
        roc = m.get("roc_curve")
        if roc:
            fig.add_trace(go.Scatter(x=roc["fpr"], y=roc["tpr"], mode="lines",
                                     name=f"{m['algorithm']} (AUC {m['roc_auc']:.3f})",
                                     line=dict(color=ALGO_COLORS.get(m["algorithm"]), width=2.5)))
    fig.update_layout(title=f"{DISEASES[disease]['label']}: ROC curves (test set)")
    fig.update_xaxes(title="False positive rate", range=[0, 1])
    fig.update_yaxes(title="True positive rate", range=[0, 1.02])
    fig = style(fig, height=430)
    fig.update_layout(legend=dict(y=-0.28))
    return fig


def probability_history(rows: list[dict]) -> go.Figure:
    df = pd.DataFrame([{"Date": r["created_at"], "Probability": r["probability"],
                        "Disease": DISEASES[r["disease"]]["label"]} for r in rows if r.get("probability") is not None])
    fig = px.line(df.sort_values("Date"), x="Date", y="Probability", color="Disease", markers=True,
                  color_discrete_map=DISEASE_COLORS, title="Estimated probability over time")
    fig.add_hline(y=0.5, line_dash="dot", line_color=INK, annotation_text="50% threshold",
                  annotation_position="top left")
    fig.update_yaxes(range=[0, 1], tickformat=".0%")
    fig.update_xaxes(title=None)
    return style(fig)


def class_distribution_bar(dist: dict, disease: str) -> go.Figure:
    labels = {"0": "Negative (0)", "1": "Positive (1)"}
    df = pd.DataFrame([{"Class": labels.get(str(k), str(k)), "Rows": v} for k, v in dist.items()])
    fig = px.bar(df, x="Class", y="Rows", text="Rows", title=f"{DISEASES[disease]['label']}: class distribution",
                 color="Class", color_discrete_map={"Negative (0)": "#2F7D5B", "Positive (1)": "#B45309"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    return style(fig, height=300, legend=False)
