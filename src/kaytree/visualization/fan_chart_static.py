"""Static fan chart visualization using Matplotlib."""

import math
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from kaytree.graph.models import Graph
from kaytree.visualization.fan_chart import AncestorInfo, collect_ancestors, get_max_generation

# Fan chart configuration
FAN_DEGREES = 210  # Total angular span of the fan
PAD_DEGREES = 1  # Padding between wedges

# Color schemes for paternal (blue) and maternal (red/pink) lineages
PATERNAL_COLORS = [
  "#3a7bc8",  # Blue - darker for inner
  "#4a90d9",
  "#5da5e8",
  "#70b8f0",
  "#83cbf8",
  "#96deff",
  "#a9f1ff",
  "#bcfeff",
]

MATERNAL_COLORS = [
  "#c83a5a",  # Pink/Red - darker for inner
  "#d94a6a",
  "#e85d7d",
  "#f07090",
  "#f883a3",
  "#ff96b6",
  "#ffa9c9",
  "#ffbcdc",
]

CENTER_COLOR = "#f5f5f5"  # Light gray for reference person


def _get_color(ancestor: AncestorInfo) -> str:
  """Get color for an ancestor based on lineage and generation."""
  if ancestor.is_paternal is None:
    return CENTER_COLOR

  colors = PATERNAL_COLORS if ancestor.is_paternal else MATERNAL_COLORS
  idx = min(ancestor.generation - 1, len(colors) - 1)
  return colors[idx]


def _format_label(ancestor: AncestorInfo, max_chars: int = 20) -> str:
  """Format a label for an ancestor."""
  if ancestor.person_id is None:
    return ""

  parts = []

  # Name
  if ancestor.name:
    name = ancestor.name
    if len(name) > max_chars:
      # Shorten: first name + last name initial
      name_parts = name.split()
      if len(name_parts) >= 2:
        name = f"{name_parts[0]} {name_parts[-1][0]}."
    parts.append(name)

  # Lifespan
  if ancestor.birth_year or ancestor.death_year:
    birth = str(ancestor.birth_year) if ancestor.birth_year else "?"
    death = str(ancestor.death_year) if ancestor.death_year else ""
    if death:
      parts.append(f"{birth}-{death}")
    else:
      parts.append(f"*{birth}")

  return "\n".join(parts) if parts else ""


def _calculate_wedge_params(ancestor: AncestorInfo) -> dict | None:
  """Calculate wedge parameters for an ancestor.

  Fan chart layout (210° fan, centered pointing up):
  - Reference person: small arc at center bottom of fan
  - Generation 1: 2 wedges (father left, mother right)
  - Generation N: 2^N wedges spanning 210°

  Angles in matplotlib: 0°=right, 90°=top, 180°=left, 270°=bottom
  Fan spans from 195° (upper-left) to -15° (lower-right), centered at 90° (top)
  """
  gen = ancestor.generation

  if gen == 0:
    # Reference person: small wedge at bottom center of fan
    # This is the "root" - a small arc spanning maybe 30° at the center
    return {
      "is_center": True,
      "center": (0, 0),
      "radius": 0.9,
      "theta1": 90 - 15,  # 75°
      "theta2": 90 + 15,  # 105°
    }

  # Skip unknown ancestors (don't draw them)
  if ancestor.person_id is None:
    return None

  # Ring parameters - inner generations thinner, outer thicker
  base_radius = 1.0
  ring_height = 0.8 if gen <= 2 else 1.0  # Thinner inner rings

  inner_radius = base_radius + sum(0.8 if g <= 2 else 1.0 for g in range(1, gen))
  outer_radius = inner_radius + ring_height - 0.05  # Small gap

  # Angular parameters
  num_wedges = 2**gen
  wedge_span = FAN_DEGREES / num_wedges - PAD_DEGREES

  # Position within this generation (0-indexed)
  position_in_gen = ancestor.position - 2**gen

  # Calculate start angle
  # Fan starts at 90 + FAN_DEGREES/2 = 195° and goes clockwise
  fan_start = 90 + FAN_DEGREES / 2  # 195°
  wedge_total = FAN_DEGREES / num_wedges

  # theta2 is the start (outer edge), theta1 is the end
  theta2 = fan_start - position_in_gen * wedge_total - PAD_DEGREES / 2
  theta1 = theta2 - wedge_span

  return {
    "is_center": False,
    "center": (0, 0),
    "inner_radius": inner_radius,
    "outer_radius": outer_radius,
    "theta1": theta1,
    "theta2": theta2,
  }


def _add_wedge(ax: Axes, ancestor: AncestorInfo, params: dict, color: str) -> None:
  """Add a wedge to the axes."""
  gen = ancestor.generation

  if params["is_center"]:
    # Center wedge for reference person
    wedge = mpatches.Wedge(
      params["center"],
      params["radius"],
      params["theta1"],
      params["theta2"],
      facecolor=color,
      edgecolor="white",
      linewidth=2,
    )
    ax.add_patch(wedge)

    # Add label below the center wedge
    label = _format_label(ancestor, max_chars=30)
    ax.text(0, -0.3, label, ha="center", va="top", fontsize=11, fontweight="bold")
  else:
    # Annular wedge for ancestor
    inner_r = params["inner_radius"]
    outer_r = params["outer_radius"]
    theta1 = params["theta1"]
    theta2 = params["theta2"]

    wedge = mpatches.Wedge(
      params["center"],
      outer_r,
      theta1,
      theta2,
      width=outer_r - inner_r,
      facecolor=color,
      edgecolor="white",
      linewidth=0.5,
    )
    ax.add_patch(wedge)

    # Add label at midpoint of wedge
    mid_angle = (theta1 + theta2) / 2
    mid_radius = (inner_r + outer_r) / 2
    label_x = mid_radius * math.cos(math.radians(mid_angle))
    label_y = mid_radius * math.sin(math.radians(mid_angle))

    # Font size decreases with generation
    fontsize = max(5, 11 - gen)

    # Text rotation: follow the arc, readable from outside
    # Normalize angle to 0-360
    norm_angle = mid_angle % 360

    # For text on the left side of the chart (90° to 270°), flip it 180°
    rotation = mid_angle + 180 if 90 < norm_angle < 270 else mid_angle

    # Max characters decreases with generation
    max_chars = max(8, 25 - gen * 3)
    label = _format_label(ancestor, max_chars=max_chars)

    if label:
      ax.text(
        label_x,
        label_y,
        label,
        ha="center",
        va="center",
        fontsize=fontsize,
        rotation=rotation,
        rotation_mode="anchor",
      )


def render_fan_chart_static(
  graph: Graph,
  reference_id: str,
  output_path: Path,
  max_generations: int | None = None,
) -> None:
  """Render a static fan chart showing ancestors in a 210° arc.

  Args:
    graph: The family tree graph
    reference_id: Person ID to start from (center of fan)
    output_path: Path to save the image (PNG, SVG, or PDF based on extension)
    max_generations: Maximum generations to display (None = all available)
  """
  # Collect ancestors
  ancestors = collect_ancestors(graph, reference_id, max_generations)

  if not ancestors:
    print("No ancestors found")
    return

  # Filter to only known ancestors
  known_ancestors = [a for a in ancestors if a.person_id is not None]
  max_gen = get_max_generation(known_ancestors)
  print(f"Found {len(known_ancestors)} ancestors across {max_gen + 1} generations")

  # Create figure - wider than tall for fan shape
  fig_width = 12 + max_gen
  fig_height = 8 + max_gen * 0.7
  fig, ax = plt.subplots(figsize=(fig_width, fig_height))
  ax.set_aspect("equal")

  # Draw wedges from outermost to innermost (so inner ones are on top)
  for ancestor in sorted(known_ancestors, key=lambda a: -a.generation):
    params = _calculate_wedge_params(ancestor)
    if params is None:
      continue
    color = _get_color(ancestor)
    _add_wedge(ax, ancestor, params, color)

  # Calculate extent based on max generation
  max_radius = 1.0 + sum(0.8 if g <= 2 else 1.0 for g in range(1, max_gen + 1)) + 1

  # Set axis limits - fan opens upward, so show more of top
  ax.set_xlim(-max_radius, max_radius)
  ax.set_ylim(-max_radius * 0.3, max_radius)

  # Hide axes
  ax.axis("off")

  # Add title
  ref_ancestor = next((a for a in ancestors if a.position == 1), None)
  if ref_ancestor and ref_ancestor.name:
    fig.suptitle(f"Ancestors of {ref_ancestor.name}", fontsize=16, fontweight="bold", y=0.98)

  # Add legend
  legend_elements = [
    mpatches.Patch(facecolor=PATERNAL_COLORS[0], edgecolor="white", label="Paternal line"),
    mpatches.Patch(facecolor=MATERNAL_COLORS[0], edgecolor="white", label="Maternal line"),
  ]
  ax.legend(handles=legend_elements, loc="lower right", fontsize=10)

  # Save figure
  output_path.parent.mkdir(parents=True, exist_ok=True)
  plt.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")
  plt.close()

  print(f"Fan chart saved to {output_path}")
