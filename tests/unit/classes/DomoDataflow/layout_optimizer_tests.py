"""Unit tests for the dataflow canvas layout optimizer.

Tests topological_layout, standardize_tile_colors, auto_section,
and the optimize_canvas entry point using synthetic data.
"""

from __future__ import annotations

from dataclasses import dataclass, field


from domolibrary.classes.DomoDataflow.gui import (
    TILE_H,
    TILE_W,
    CanvasElements,
    CanvasTile,
)
from domolibrary.classes.DomoDataflow.layout_optimizer import (
    auto_section,
    optimize_canvas,
    standardize_tile_colors,
    topological_layout,
)


# ---------------------------------------------------------------------------
# Helpers — lightweight action stub
# ---------------------------------------------------------------------------


@dataclass
class _StubAction:
    """Minimal action object with the attributes the optimizer needs."""

    id: str
    name: str = ""
    depends_on: list[str] | None = None

    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []


@dataclass
class _StubDefinition:
    """Minimal definition stub with the attributes optimize_canvas needs."""

    Actions: _StubActions
    Canvas: CanvasElements | None = None

    def canvas_edges(self) -> list[tuple[str, str]]:
        if not self.Canvas:
            return []
        tile_ids = {t.id for t in self.Canvas.tiles}
        return [
            (dep_id, action.id)
            for action in self.Actions.actions
            for dep_id in (action.depends_on or [])
            if dep_id in tile_ids and action.id in tile_ids
        ]


@dataclass
class _StubActions:
    actions: list[_StubAction] = field(default_factory=list)


# ---------------------------------------------------------------------------
# topological_layout
# ---------------------------------------------------------------------------


class TestTopologicalLayout:
    """Tests for topological_layout()."""

    def test_linear_chain(self):
        """A → B → C should place A at layer 0, B at layer 1, C at layer 2."""
        actions = [
            _StubAction("A"),
            _StubAction("B", depends_on=["A"]),
            _StubAction("C", depends_on=["B"]),
        ]
        edges = [("A", "B"), ("B", "C")]
        positions = topological_layout(actions, edges)

        assert positions["A"][0] == 0
        assert positions["B"][0] == TILE_W + 64
        assert positions["C"][0] == 2 * (TILE_W + 64)

    def test_diamond_shape(self):
        """Diamond: A → B, A → C, B → D, C → D.
        D should be at layer 2, B and C at layer 1.
        """
        actions = [
            _StubAction("A"),
            _StubAction("B", depends_on=["A"]),
            _StubAction("C", depends_on=["A"]),
            _StubAction("D", depends_on=["B", "C"]),
        ]
        edges = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")]
        positions = topological_layout(actions, edges)

        # A at layer 0
        assert positions["A"][0] == 0
        # B and C at layer 1
        assert positions["B"][0] == TILE_W + 64
        assert positions["C"][0] == TILE_W + 64
        # D at layer 2
        assert positions["D"][0] == 2 * (TILE_W + 64)

    def test_single_root(self):
        """Single node with no edges should be at (0, 0)."""
        actions = [_StubAction("Solo")]
        positions = topological_layout(actions, [])

        assert positions["Solo"] == (0, 0)

    def test_empty_actions(self):
        """Empty action list should return empty dict."""
        positions = topological_layout([], [])
        assert positions == {}

    def test_multiple_roots(self):
        """Two disconnected roots should both be at layer 0, stacked vertically."""
        actions = [_StubAction("R1"), _StubAction("R2")]
        positions = topological_layout(actions, [])

        assert positions["R1"][0] == 0
        assert positions["R2"][0] == 0
        assert positions["R1"][1] == 0
        assert positions["R2"][1] == TILE_H + 32

    def test_cycle_graceful(self):
        """A cycle A → B → C → A should not infinite loop.
        Cycle nodes should still get positions.
        """
        actions = [
            _StubAction("A", depends_on=["C"]),
            _StubAction("B", depends_on=["A"]),
            _StubAction("C", depends_on=["B"]),
        ]
        edges = [("A", "B"), ("B", "C"), ("C", "A")]
        positions = topological_layout(actions, edges)

        # All nodes should have positions
        assert "A" in positions
        assert "B" in positions
        assert "C" in positions

    def test_vertical_stacking(self):
        """Multiple nodes in the same layer should stack vertically."""
        actions = [
            _StubAction("A"),
            _StubAction("B"),
            _StubAction("C"),
        ]
        positions = topological_layout(actions, [])

        # All at x=0, stacked vertically
        assert positions["A"][0] == 0
        assert positions["B"][0] == 0
        assert positions["C"][0] == 0
        assert positions["A"][1] == 0
        assert positions["B"][1] == TILE_H + 32
        assert positions["C"][1] == 2 * (TILE_H + 32)

    def test_edges_filtered_by_action_ids(self):
        """Edges referencing non-existent action IDs should be ignored."""
        actions = [_StubAction("A"), _StubAction("B", depends_on=["A"])]
        edges = [("A", "B"), ("A", "Ghost"), ("Ghost", "B")]
        positions = topological_layout(actions, edges)

        assert positions["A"][0] == 0
        assert positions["B"][0] == TILE_W + 64


# ---------------------------------------------------------------------------
# standardize_tile_colors
# ---------------------------------------------------------------------------


class TestStandardizeTileColors:
    """Tests for standardize_tile_colors()."""

    def test_applies_known_color(self):
        """LoadFromVault tiles should get the standard blue colour."""
        canvas = CanvasElements()
        tile = CanvasTile.from_action("LoadFromVault-abc123", 0, 0)
        canvas.add(tile)

        standardize_tile_colors(canvas)

        assert tile.color == "#4A90D9"
        assert tile.color_source == "#4A90D9"

    def test_applies_default_color_for_unknown(self):
        """Unknown action types should get the default colour."""
        canvas = CanvasElements()
        tile = CanvasTile.from_action("UnknownType-xyz", 0, 0)
        canvas.add(tile)

        standardize_tile_colors(canvas)

        assert tile.color == "#7F8C8D"
        assert tile.color_source == "#7F8C8D"

    def test_multiple_tiles(self):
        """Each tile type should get its own colour."""
        canvas = CanvasElements()
        t1 = CanvasTile.from_action("LoadFromVault-a", 0, 0)
        t2 = CanvasTile.from_action("Filter-b", 0, 0)
        t3 = CanvasTile.from_action("PublishToVault-c", 0, 0)
        canvas.add(t1)
        canvas.add(t2)
        canvas.add(t3)

        standardize_tile_colors(canvas)

        assert t1.color == "#4A90D9"
        assert t2.color == "#E74C3C"
        assert t3.color == "#27AE60"

    def test_empty_canvas(self):
        """Empty canvas should not raise."""
        canvas = CanvasElements()
        standardize_tile_colors(canvas)  # should not raise


# ---------------------------------------------------------------------------
# auto_section
# ---------------------------------------------------------------------------


class TestAutoSection:
    """Tests for auto_section()."""

    def test_two_roots_create_two_sections(self):
        """Two disconnected roots should create two sections."""
        actions = [
            _StubAction("LoadFromVault-a", name="Load A"),
            _StubAction("Filter-b", name="Filter B", depends_on=["LoadFromVault-a"]),
            _StubAction("LoadFromVault-c", name="Load C"),
            _StubAction("Filter-d", name="Filter D", depends_on=["LoadFromVault-c"]),
        ]
        edges = [
            ("LoadFromVault-a", "Filter-b"),
            ("LoadFromVault-c", "Filter-d"),
        ]

        canvas = CanvasElements()
        for a in actions:
            canvas.add(CanvasTile.from_action(a.id, 0, 0))

        # Set positions manually
        canvas.tiles[0].x, canvas.tiles[0].y = 0, 0
        canvas.tiles[1].x, canvas.tiles[1].y = 224, 0
        canvas.tiles[2].x, canvas.tiles[2].y = 0, 96
        canvas.tiles[3].x, canvas.tiles[3].y = 224, 96

        auto_section(canvas, actions, edges)

        sections = canvas.sections
        assert len(sections) == 2

    def test_single_root_no_section(self):
        """A single root with all tiles downstream should NOT create sections."""
        actions = [
            _StubAction("LoadFromVault-a", name="Load A"),
            _StubAction("Filter-b", name="Filter B", depends_on=["LoadFromVault-a"]),
        ]
        edges = [("LoadFromVault-a", "Filter-b")]

        canvas = CanvasElements()
        for a in actions:
            canvas.add(CanvasTile.from_action(a.id, 0, 0))

        auto_section(canvas, actions, edges)

        sections = canvas.sections
        assert len(sections) == 0

    def test_no_tiles_no_sections(self):
        """Empty canvas should not create sections."""
        canvas = CanvasElements()
        auto_section(canvas, [], [])
        assert len(canvas.sections) == 0

    def test_tiles_get_parent_id(self):
        """Tiles placed in sections should have parent_id set."""
        actions = [
            _StubAction("LoadFromVault-a", name="Load A"),
            _StubAction("Filter-b", name="Filter B", depends_on=["LoadFromVault-a"]),
            _StubAction("LoadFromVault-c", name="Load C"),
            _StubAction("Filter-d", name="Filter D", depends_on=["LoadFromVault-c"]),
        ]
        edges = [
            ("LoadFromVault-a", "Filter-b"),
            ("LoadFromVault-c", "Filter-d"),
        ]

        canvas = CanvasElements()
        for a in actions:
            canvas.add(CanvasTile.from_action(a.id, 0, 0))

        auto_section(canvas, actions, edges)

        # All tiles should have a parent_id
        for tile in canvas.tiles:
            assert tile.parent_id is not None

    def test_section_encompasses_tiles(self):
        """Section dimensions should be large enough to contain all tiles."""
        actions = [
            _StubAction("LoadFromVault-a", name="Load A"),
            _StubAction("Filter-b", name="Filter B", depends_on=["LoadFromVault-a"]),
            _StubAction("LoadFromVault-c", name="Load C"),
            _StubAction("Filter-d", name="Filter D", depends_on=["LoadFromVault-c"]),
        ]
        edges = [
            ("LoadFromVault-a", "Filter-b"),
            ("LoadFromVault-c", "Filter-d"),
        ]

        canvas = CanvasElements()
        for a in actions:
            canvas.add(CanvasTile.from_action(a.id, 0, 0))

        # Set positions
        canvas.tiles[0].x, canvas.tiles[0].y = 0, 0
        canvas.tiles[1].x, canvas.tiles[1].y = 224, 0
        canvas.tiles[2].x, canvas.tiles[2].y = 0, 96
        canvas.tiles[3].x, canvas.tiles[3].y = 224, 96

        auto_section(canvas, actions, edges)

        for section in canvas.sections:
            assert section.width > 0
            assert section.height > 0


# ---------------------------------------------------------------------------
# optimize_canvas (integration)
# ---------------------------------------------------------------------------


class TestOptimizeCanvas:
    """Tests for the optimize_canvas() entry point."""

    def _make_definition(
        self,
        actions: list[_StubAction],
        canvas: CanvasElements | None = None,
    ) -> _StubDefinition:
        stub_actions = _StubActions(actions=actions)
        defn = _StubDefinition(Actions=stub_actions, Canvas=canvas)
        return defn

    def test_creates_canvas_if_none(self):
        """If Canvas is None, optimize_canvas should create one."""
        actions = [_StubAction("LoadFromVault-a")]
        defn = self._make_definition(actions, canvas=None)

        result = optimize_canvas(defn)

        assert result is not None
        assert len(result.tiles) == 1

    def test_applies_topological_positions(self):
        """Tiles should be positioned according to topological layout."""
        actions = [
            _StubAction("LoadFromVault-a"),
            _StubAction("Filter-b", depends_on=["LoadFromVault-a"]),
        ]
        canvas = CanvasElements()
        canvas.add(CanvasTile.from_action("LoadFromVault-a", 999, 999))
        canvas.add(CanvasTile.from_action("Filter-b", 999, 999))
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=False)

        # Root should be at x=0
        root_tile = result.get("LoadFromVault-a")
        assert root_tile is not None
        assert root_tile.x == 0
        assert root_tile.y == 0

        # Filter should be at next layer
        filter_tile = result.get("Filter-b")
        assert filter_tile is not None
        assert filter_tile.x == TILE_W + 64

    def test_standardizes_colors(self):
        """optimize_canvas should standardize tile colours."""
        actions = [_StubAction("LoadFromVault-a")]
        canvas = CanvasElements()
        canvas.add(CanvasTile.from_action("LoadFromVault-a", 0, 0))
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=False)

        tile = result.get("LoadFromVault-a")
        assert tile.color == "#4A90D9"

    def test_creates_missing_tiles(self):
        """Actions without tiles should get new tiles created."""
        actions = [
            _StubAction("LoadFromVault-a"),
            _StubAction("Filter-b", depends_on=["LoadFromVault-a"]),
        ]
        # Canvas only has one tile — Filter-b is missing
        canvas = CanvasElements()
        canvas.add(CanvasTile.from_action("LoadFromVault-a", 0, 0))
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=False)

        assert result.get("Filter-b") is not None
        assert len(result.tiles) == 2

    def test_removes_stale_tiles(self):
        """Tiles for actions that no longer exist should be removed."""
        actions = [_StubAction("LoadFromVault-a")]
        canvas = CanvasElements()
        canvas.add(CanvasTile.from_action("LoadFromVault-a", 0, 0))
        canvas.add(CanvasTile.from_action("DeletedAction-xyz", 0, 0))
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=False)

        assert result.get("DeletedAction-xyz") is None
        assert len(result.tiles) == 1

    def test_with_sections(self):
        """optimize_canvas with add_sections=True should create sections."""
        actions = [
            _StubAction("LoadFromVault-a", name="Load A"),
            _StubAction("Filter-b", name="Filter B", depends_on=["LoadFromVault-a"]),
            _StubAction("LoadFromVault-c", name="Load C"),
            _StubAction("Filter-d", name="Filter D", depends_on=["LoadFromVault-c"]),
        ]
        canvas = CanvasElements()
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=True)

        assert len(result.sections) == 2

    def test_without_sections(self):
        """optimize_canvas with add_sections=False should not create sections."""
        actions = [
            _StubAction("LoadFromVault-a", name="Load A"),
            _StubAction("Filter-b", name="Filter B", depends_on=["LoadFromVault-a"]),
            _StubAction("LoadFromVault-c", name="Load C"),
            _StubAction("Filter-d", name="Filter D", depends_on=["LoadFromVault-c"]),
        ]
        canvas = CanvasElements()
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=False)

        assert len(result.sections) == 0

    def test_complex_diamond(self):
        """Diamond graph: A → B, A → C, B → D, C → D."""
        actions = [
            _StubAction("A"),
            _StubAction("B", depends_on=["A"]),
            _StubAction("C", depends_on=["A"]),
            _StubAction("D", depends_on=["B", "C"]),
        ]
        canvas = CanvasElements()
        defn = self._make_definition(actions, canvas)

        result = optimize_canvas(defn, add_sections=False)

        # A at layer 0
        assert result.get("A").x == 0
        # B and C at layer 1
        assert result.get("B").x == TILE_W + 64
        assert result.get("C").x == TILE_W + 64
        # D at layer 2
        assert result.get("D").x == 2 * (TILE_W + 64)

    def test_cycle_does_not_hang(self):
        """A cyclic graph should not cause infinite loop."""
        actions = [
            _StubAction("A", depends_on=["C"]),
            _StubAction("B", depends_on=["A"]),
            _StubAction("C", depends_on=["B"]),
        ]
        canvas = CanvasElements()
        defn = self._make_definition(actions, canvas)

        # Should complete without hanging
        result = optimize_canvas(defn, add_sections=False)

        assert len(result.tiles) == 3
