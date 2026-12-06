"""Reusable Plotly chart builders for ResistAI."""

from __future__ import annotations

import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

SCIENTIFIC_PALETTE = [
    "#06B6D4",  # cyan
    "#14B8A6",  # teal
    "#3B82F6",  # blue
    "#0EA5E9",  # sky
    "#6366F1",  # indigo
    "#22D3EE",  # light cyan
    "#2DD4BF",  # mint teal
    "#60A5FA",  # soft blue
]


def _apply_scientific_layout(fig: go.Figure, title: str, height: int = 380) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#E2E8F0")),
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        font=dict(color="#CBD5E1", size=12),
        height=height,
        margin=dict(l=16, r=16, t=48, b=16),
    )
    fig.update_xaxes(gridcolor="rgba(148, 163, 184, 0.15)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.15)", zeroline=False)
    return fig


def build_horizontal_bar_chart(
    counts_df: pd.DataFrame,
    label_col: str,
    title: str,
    *,
    color: str = "#06B6D4",
    height: int = 380,
) -> go.Figure:
    """Create a sorted horizontal bar chart from a (label_col, count) DataFrame."""
    ordered = counts_df.sort_values("count", ascending=True)
    fig = px.bar(
        ordered,
        x="count",
        y=label_col,
        orientation="h",
        text="count",
        color_discrete_sequence=[color],
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title="Detections", yaxis_title="")
    return _apply_scientific_layout(fig, title, height=height)


def build_donut_chart(
    counts_df: pd.DataFrame,
    label_col: str,
    title: str,
    *,
    height: int = 380,
) -> go.Figure:
    """Create a donut chart from a (label_col, count) DataFrame."""
    fig = px.pie(
        counts_df,
        names=label_col,
        values="count",
        hole=0.48,
        color_discrete_sequence=SCIENTIFIC_PALETTE,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return _apply_scientific_layout(fig, title, height=height)


def build_identity_coverage_histogram(
    df: pd.DataFrame,
    title: str = "Sequence Identity (%) Distribution",
    *,
    height: int = 360,
) -> go.Figure:
    """Create a histogram of alignment identity percentages."""
    vals = pd.to_numeric(df["identity_pct"], errors="coerce").dropna()
    fig = px.histogram(
        x=vals,
        nbins=20,
        color_discrete_sequence=["#14B8A6"],
    )
    fig.update_layout(xaxis_title="Identity (%)", yaxis_title="Detections")
    return _apply_scientific_layout(fig, title, height=height)


def build_gene_class_heatmap(
    matrix_df: pd.DataFrame,
    title: str = "Gene-to-Drug-Class Relationship Matrix",
    *,
    x_label: str = "Drug Class",
    y_label: str = "Gene Symbol",
    color_label: str = "Detections",
    height: int = 440,
) -> go.Figure:
    """Create a heatmap from a 2D matrix DataFrame."""
    fig = px.imshow(
        matrix_df,
        labels=dict(x=x_label, y=y_label, color=color_label),
        color_continuous_scale="Teal",
        aspect="auto",
        text_auto=True,
    )
    return _apply_scientific_layout(fig, title, height=height)


def build_grouped_bar_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    color_col: str,
    title: str,
    *,
    height: int = 380,
) -> go.Figure:
    """Create a grouped bar chart for multi-category comparisons."""
    fig = px.bar(
        df,
        x=x_col,
        y=y_col,
        color=color_col,
        barmode="group",
        color_discrete_sequence=SCIENTIFIC_PALETTE,
    )
    return _apply_scientific_layout(fig, title, height=height)


def build_line_trend_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    *,
    color_col: str | None = None,
    height: int = 360,
) -> go.Figure:
    """Create a temporal trend line chart with markers."""
    fig = px.line(
        df,
        x=x_col,
        y=y_col,
        color=color_col,
        markers=True,
        color_discrete_sequence=SCIENTIFIC_PALETTE,
    )
    fig.update_xaxes(type="category")
    return _apply_scientific_layout(fig, title, height=height)


def build_network_graph_figure(
    graph: nx.Graph,
    *,
    title: str = "AMR Gene Co-occurrence Network",
    height: int = 520,
) -> go.Figure:
    """Render a NetworkX graph interactively with Plotly."""
    if graph.number_of_nodes() == 0:
        return _apply_scientific_layout(go.Figure(), title, height=height)

    pos = nx.spring_layout(graph, seed=42, k=0.8)

    edge_x: list[float | None] = []
    edge_y: list[float | None] = []
    for u, v in graph.edges():
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    edge_trace = go.Scatter(
        x=edge_x,
        y=edge_y,
        line=dict(width=1.4, color="rgba(56, 189, 248, 0.42)"),
        hoverinfo="none",
        mode="lines",
    )

    node_x: list[float] = []
    node_y: list[float] = []
    node_text: list[str] = []
    node_hover: list[str] = []
    node_degrees: list[int] = []

    for node, attrs in graph.nodes(data=True):
        x, y = pos[node]
        deg = int(graph.degree(node))
        node_x.append(x)
        node_y.append(y)
        node_text.append(str(node))
        node_degrees.append(deg)
        node_hover.append(
            f"<b>{node}</b><br>"
            f"Degree: {deg}<br>"
            f"Samples: {attrs.get('sample_count', 0)}<br>"
            f"Gene Family: {attrs.get('gene_family', 'N/A')}<br>"
            f"Drug Class: {attrs.get('drug_class', 'N/A')}"
        )

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=node_text,
        textposition="top center",
        textfont=dict(size=10, color="#E2E8F0"),
        hovertext=node_hover,
        hoverinfo="text",
        marker=dict(
            size=[12 + min(deg * 3, 24) for deg in node_degrees],
            color=node_degrees,
            colorscale="Teal",
            showscale=True,
            colorbar=dict(title="Degree"),
            line=dict(width=1.2, color="#38BDF8"),
        ),
    )

    fig = go.Figure(data=[edge_trace, node_trace])
    fig.update_layout(showlegend=False)
    fig.update_xaxes(showgrid=False, zeroline=False, showticklabels=False)
    fig.update_yaxes(showgrid=False, zeroline=False, showticklabels=False)
    return _apply_scientific_layout(fig, title, height=height)
