# Typed Element Hierarchy Pattern

> Last updated: 2026-04-21

## Overview

The **typed element hierarchy pattern** models a heterogeneous list of objects that share a common structure but have type-specific fields. A single base dataclass defines shared attributes and the `from_dict` / `to_dict` contract; typed subclasses extend it; a factory function dispatches on a type discriminator; an owning Subentity (one facet of its parent, see `GLOSSARY.md`) holds the element list and provides spatial or analytical helpers.

This pattern appears in two places in domolibrary:

| Usage | Base | Subtypes | Owning Subentity |
|-------|------|----------|---------|
| Magic ETL actions | `DomoDataflow_Action_Base` | `Action_LoadFromVault`, `Action_Filter`, … | `DomoDataflow_Actions` |
| Canvas layout elements | `CanvasElement` | `CanvasTile`, `CanvasComment`, `CanvasSection` | `CanvasElements` |

## Structure

```
Base dataclass
  ├── Common fields (id, raw, …)
  ├── from_dict(obj) classmethod      ← populates common fields, calls _extract_fields
  ├── to_dict() → dict               ← serialises back to API format
  └── _extract_fields(dd)            ← hook for subclass-specific extraction

Typed subclass A     @register_foo("TypeA")
  ├── type-specific fields
  ├── from_dict(obj) override        ← or rely on base + _extract_fields
  └── to_dict() override

Typed subclass B     @register_foo("TypeB")
  └── …

Registry factory
  foo_from_dict(obj) → Base | A | B | …   ← dispatches on obj["type"]

Owning Subentity
  ├── elements: list[Base]
  ├── from_dict(raw)                 ← parses full payload, builds element list
  ├── to_dict() → dict              ← round-trips back to API format
  ├── typed accessors (tiles, comments, sections)
  └── domain helpers (layout, next_free_position, …)
```

## Implementing the Pattern

### 1. Base dataclass

```python
@dataclass
class FooElement:
    id: str
    element_type: str
    raw: dict = field(default=None, repr=False)

    @classmethod
    def from_dict(cls, obj: dict) -> "FooElement":
        instance = cls(
            id=obj.get("id", ""),
            element_type=obj.get("type", "Unknown"),
            raw=obj,
        )
        instance._extract_fields(obj)
        return instance

    def _extract_fields(self, obj: dict) -> None:
        """Override in subclasses for type-specific fields."""

    def to_dict(self) -> dict:
        return dict(self.raw) if self.raw else {"id": self.id, "type": self.element_type}
```

### 2. Registry and decorator

```python
_FOO_REGISTRY: dict[str, type[FooElement]] = {}

def register_foo(type_key: str):
    def decorator(cls):
        _FOO_REGISTRY[type_key] = cls
        return cls
    return decorator

def foo_from_dict(obj: dict) -> FooElement:
    cls = _FOO_REGISTRY.get(obj.get("type", ""), FooElement)
    return cls.from_dict(obj)
```

### 3. Typed subclass

```python
@register_foo("Bar")
@dataclass
class FooBar(FooElement):
    color: str | None = None
    element_type: str = field(default="Bar", init=False)

    @classmethod
    def from_dict(cls, obj: dict) -> "FooBar":
        return cls(id=obj.get("id", ""), color=obj.get("color"), raw=obj)

    def to_dict(self) -> dict:
        return {"id": self.id, "type": "Bar", "color": self.color}
```

### 4. Owning Subentity class

```python
@dataclass
class FooElements:
    elements: list[FooElement] = field(default_factory=list)

    @classmethod
    def from_dict(cls, payload: dict | None) -> "FooElements":
        if not payload:
            return cls()
        raw_elements = payload.get("elements") or []
        return cls(elements=[foo_from_dict(el) for el in raw_elements])

    def to_dict(self) -> dict:
        return {"elements": [el.to_dict() for el in self.elements]}

    @property
    def bars(self) -> list[FooBar]:
        return [e for e in self.elements if isinstance(e, FooBar)]

    def get(self, element_id: str) -> FooElement | None:
        return next((e for e in self.elements if e.id == element_id), None)

    def add(self, element: FooElement) -> None:
        self.elements.append(element)

    def remove(self, element_id: str) -> bool:
        before = len(self.elements)
        self.elements = [e for e in self.elements if e.id != element_id]
        return len(self.elements) < before
```

## to_dict / from_dict Round-Trip Contract

Every element in the hierarchy must satisfy:

```
obj == FooBar.from_dict(obj).to_dict()   # structural equality
```

When `raw` is preserved, `to_dict()` can return `dict(self.raw)` as a safe default; typed subclasses override to emit only canonical fields (never expose internal state that wasn't in the original payload).

## Factory classmethod vs create()

For **reading** API data → use `from_dict(obj: dict)`.

For **creating new** instances in code (not from API) → use a named factory classmethod:

```python
@classmethod
def create(cls, text: str, x: int, y: int, ...) -> "CanvasComment":
    return cls(id=str(uuid.uuid4()), text_blocks=[...], x=x, y=y, raw=None)
```

Never hand-craft raw dicts outside the class. Always use `create()` or `from_action()` so the invariants stay in one place.

## Bridging to Parent Objects

When a subtype's id matches a parent object's id (e.g. `CanvasTile.id == DomoDataflow_Action_Base.id`), the parent object should produce the typed element:

```python
# On DomoDataflow_Action_Base
def to_canvas_tile(self, x=None, y=None) -> CanvasTile:
    return CanvasTile.from_action(
        action_id=self.id,
        x=x if x is not None else (self.gui or {}).get("x", 0),
        y=y if y is not None else (self.gui or {}).get("y", 0),
        color=(self.gui or {}).get("color"),
    )
```

`to_canvas_tile()` must return the **typed** `CanvasTile`, not a raw dict. The factory classmethod (`CanvasTile.from_action`) is the single construction point.

## Fallback for Unknown Types

The base class acts as the unknown-type fallback. Preserve `raw` so the payload round-trips correctly even for unregistered types:

```python
def foo_from_dict(obj: dict) -> FooElement:
    cls = _FOO_REGISTRY.get(obj.get("type", ""), FooElement)   # FooElement = fallback
    return cls.from_dict(obj)
```

Log or warn in the fallback so unknown types are discoverable.

## Anti-Patterns

### ❌ Hand-crafted dicts at call sites

```python
# BAD: bypasses the type system
new_comment = {"id": str(uuid.uuid4()), "type": "Comment", "x": 400, ...}
elements.append(new_comment)
```

```python
# GOOD
comment = CanvasComment.create("My note", x=400, y=next_y)
canvas.add(comment)
```

### ❌ Returning dict from a typed factory

```python
# BAD: caller receives a dict, not a CanvasTile
def to_canvas_tile(self) -> dict:
    return {"id": self.id, "type": "Tile", ...}
```

```python
# GOOD
def to_canvas_tile(self, x=None, y=None) -> CanvasTile:
    return CanvasTile.from_action(self.id, x=x or ..., y=y or ...)
```

### ❌ Subentity importing sibling Subentity types

The owning Subentity should be a pure data structure. Cross-domain joins (e.g. computing edges using both canvas tiles and action `dependsOn`) belong on the parent entity that owns both Subentities.

## Related Patterns

- [Register Pattern](./register-pattern.md): the registry/decorator mechanism this pattern reuses
- [Subentity Pattern](./subentity-pattern.md): how the owning Subentity fits into the entity hierarchy
