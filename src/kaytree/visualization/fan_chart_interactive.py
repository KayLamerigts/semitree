"""Interactive fan chart visualization using Plotly."""

from pathlib import Path

import plotly.graph_objects as go

from kaytree.graph.models import Graph
from kaytree.visualization.fan_chart import AncestorInfo, collect_ancestors, get_max_generation

# Color schemes for paternal (blue) and maternal (red/pink) lineages
PATERNAL_COLORS = [
  "#4a90d9",  # Blue
  "#5da5e8",
  "#70b8f0",
  "#83cbf8",
  "#96deff",
  "#a9f1ff",
  "#bcfeff",
  "#cfffff",
]

MATERNAL_COLORS = [
  "#d94a6a",  # Pink/Red
  "#e85d7d",
  "#f07090",
  "#f883a3",
  "#ff96b6",
  "#ffa9c9",
  "#ffbcdc",
  "#ffcfef",
]

UNKNOWN_COLOR = "#e0e0e0"  # Gray for unknown ancestors
CENTER_COLOR = "#f5f5f5"  # Light gray for reference person


def _get_color(ancestor: AncestorInfo) -> str:
  """Get color for an ancestor based on lineage and generation."""
  if ancestor.is_paternal is None:
    return CENTER_COLOR
  if ancestor.person_id is None:
    return UNKNOWN_COLOR

  colors = PATERNAL_COLORS if ancestor.is_paternal else MATERNAL_COLORS
  # Use generation to pick shade (darker = closer to reference)
  idx = min(ancestor.generation - 1, len(colors) - 1)
  return colors[idx]


def _format_label(ancestor: AncestorInfo) -> str:
  """Format a short label for display in the chart segment."""
  if ancestor.person_id is None:
    return "Unknown"

  if ancestor.name:
    # Shorten to first name + last name initial for outer generations
    name_parts = ancestor.name.split()
    if ancestor.generation >= 4 and len(name_parts) >= 2:
      return f"{name_parts[0]} {name_parts[-1][0]}."
    return ancestor.name

  return ancestor.person_id


def _format_hover_text(ancestor: AncestorInfo) -> str:
  """Format detailed hover text for an ancestor."""
  if ancestor.person_id is None:
    return "<b>Unknown Ancestor</b><br>No records found"

  lines = []

  # Name
  if ancestor.name:
    lines.append(f"<b>{ancestor.name}</b>")
  else:
    lines.append(f"<b>{ancestor.person_id}</b>")

  # Lineage indicator
  if ancestor.is_paternal is True:
    lines.append("<i>Paternal line</i>")
  elif ancestor.is_paternal is False:
    lines.append("<i>Maternal line</i>")

  lines.append("")  # Spacer

  # Birth info
  if ancestor.birth_year or ancestor.birth_place:
    birth_parts = ["<b>Birth:</b>"]
    if ancestor.birth_year:
      birth_parts.append(str(ancestor.birth_year))
    if ancestor.birth_place:
      birth_parts.append(f"in {ancestor.birth_place}")
    lines.append(" ".join(birth_parts))

  # Death info
  if ancestor.death_year or ancestor.death_place:
    death_parts = ["<b>Death:</b>"]
    if ancestor.death_year:
      death_parts.append(str(ancestor.death_year))
    if ancestor.death_place:
      death_parts.append(f"in {ancestor.death_place}")
    lines.append(" ".join(death_parts))

  # Marriage info
  if ancestor.marriage_year or ancestor.marriage_place:
    marriage_parts = ["<b>Marriage:</b>"]
    if ancestor.marriage_year:
      marriage_parts.append(str(ancestor.marriage_year))
    if ancestor.marriage_place:
      marriage_parts.append(f"in {ancestor.marriage_place}")
    lines.append(" ".join(marriage_parts))

  # Lifespan calculation
  if ancestor.birth_year and ancestor.death_year:
    age = ancestor.death_year - ancestor.birth_year
    lines.append(f"<b>Age:</b> {age} years")

  # Source links
  if ancestor.source_urls:
    lines.append("")  # Spacer
    lines.append(f"<b>Sources:</b> {len(ancestor.source_urls)} record(s)")
    # Show first few URLs
    for url in ancestor.source_urls[:3]:
      # Truncate long URLs for display
      display_url = url[:50] + "..." if len(url) > 50 else url
      lines.append(f"  • {display_url}")
    if len(ancestor.source_urls) > 3:
      lines.append(f"  • ... and {len(ancestor.source_urls) - 3} more")

  return "<br>".join(lines)


def _get_parent_id(position: int) -> str:
  """Get the parent ID for a given ahnentafel position."""
  if position == 1:
    return ""  # Root has no parent
  return f"pos_{position // 2}"


def render_fan_chart_interactive(
  graph: Graph,
  reference_id: str,
  output_path: Path,
  max_generations: int | None = None,
) -> None:
  """Render an interactive fan chart with hover details using Plotly.

  Args:
    graph: The family tree graph
    reference_id: Person ID to start from (center of fan)
    output_path: Path to save the HTML file
    max_generations: Maximum generations to display (None = all available)
  """
  # Collect ancestors
  ancestors = collect_ancestors(graph, reference_id, max_generations)

  if not ancestors:
    print("No ancestors found")
    return

  max_gen = get_max_generation(ancestors)
  print(f"Found {len(ancestors)} ancestors across {max_gen + 1} generations")

  # Build data for sunburst chart
  ids = []
  labels = []
  parents = []
  colors = []
  hover_texts = []

  for ancestor in ancestors:
    ids.append(f"pos_{ancestor.position}")
    labels.append(_format_label(ancestor))
    parents.append(_get_parent_id(ancestor.position))
    colors.append(_get_color(ancestor))
    hover_texts.append(_format_hover_text(ancestor))

  # Create sunburst chart
  fig = go.Figure(
    go.Sunburst(
      ids=ids,
      labels=labels,
      parents=parents,
      marker=dict(colors=colors, line=dict(color="white", width=2)),
      hovertemplate="%{customdata}<extra></extra>",
      customdata=hover_texts,
      insidetextorientation="radial",
      branchvalues="total",
    )
  )

  # Get reference person name for title
  ref_ancestor = next((a for a in ancestors if a.position == 1), None)
  title = "Ancestor Fan Chart"
  if ref_ancestor and ref_ancestor.name:
    title = f"Ancestors of {ref_ancestor.name}"

  # Update layout
  fig.update_layout(
    title=dict(text=title, font=dict(size=20), x=0.5, xanchor="center"),
    margin=dict(t=60, l=10, r=10, b=10),
    hoverlabel=dict(
      bgcolor="white",
      font_size=12,
      font_family="Arial",
    ),
  )

  # Save to HTML
  output_path.parent.mkdir(parents=True, exist_ok=True)
  fig.write_html(str(output_path), include_plotlyjs=True, full_html=True)

  print(f"Interactive fan chart saved to {output_path}")
