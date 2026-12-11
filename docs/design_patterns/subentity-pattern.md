# Subentity Pattern

> Last updated: 2026-10-06

## Overview

The **Subentity pattern** is how domolibrary structures an entity that owns complex sub-domains. Instead of putting all
behaviour on the entity class, each sub-domain is a **Subentity**: one facet of the parent (definition, schema, tags,
certification), stored as a PascalCase attribute and built from the parent in `__post_init__` (or `from_parent`).

The vocabulary comes from `GLOSSARY.md`. A class that edits access, ownership or membership is a Relationship
controller first; otherwise the axis is what `get()` hands back:

| Term | `get()` returns | Example |
|------|-----------------|---------|
| Manager | many entities of one type | `DomoDatasets`, `Card.Datasets` |
| Instance setting | that facet's data (fills it in or returns it), never a list of entities | `DomoInstanceConfig.SSO`, `.MFA` |
| Subentity | that facet's data (fills it in or returns it), never a list of entities | `DomoDataflow.Definition`, `DomoDataset.Tags` |
| Relationship controller | any shape; editing access, ownership or membership decides it | `DomoCard_OwnerManager` |

This doc covers Subentities. A class whose `get()` returns a list of entities is a Manager, even when it hangs off a
parent; it is not covered here. Some existing Subentities and Relationship controllers still carry a `*Manager`
suffix in their class name; the name is historical, the concept is the one in the table.

## Anatomy

```
DomoFoo (DomoEntity)               <- top-level entity, owns auth + id
  ├── Bar: DomoFoo_Bar             <- Subentity, built via from_parent()
  │     ├── from_parent(parent)    <- creates the Subentity, carries auth + parent ref
  │     ├── get()                  <- async, fetches and refreshes this facet's data
  │     └── update(new_def)        <- async, writes back to the API
  └── Baz: DomoFoo_Baz             <- second Subentity, same pattern
```

## When to Use

Make a sub-domain a Subentity when:

- It has its own **get / update** lifecycle (separate API call or separate parse path)
- It owns a **list of typed children** (actions, tiles, schema columns)
- Several methods belong together conceptually and would clutter the root entity
- It needs its own **computed properties** (`has_datascience_tiles`, `input_datasets`)

Do NOT create a Subentity for simple scalar attributes that come in the same API response and need no separate
lifecycle.

## Implementing a Subentity

### 1. The Subentity class

```python
from dataclasses import dataclass, field
from ..protocols import DomoFooProtocol   # typed Protocol, not the concrete class

@dataclass
class DomoFoo_Bar:
    auth: DomoAuth = field(repr=False)
    parent: DomoFooProtocol = field(repr=False)
    parent_id: str

    items: list[BarItem] = field(default_factory=list)

    @classmethod
    def from_parent(cls, parent: DomoFooProtocol) -> "DomoFoo_Bar":
        """Create the Subentity from a parent entity instance."""
        return cls(
            auth=parent.auth,
            parent=parent,
            parent_id=parent.id,
        )

    async def get(self) -> "DomoFoo_Bar":
        res = await foo_routes.get_bar(auth=self.auth, foo_id=self.parent_id)
        self.items = [BarItem.from_dict(obj) for obj in res.response]
        return self

    async def update(self, new_bar: dict):
        await foo_routes.update_bar(
            auth=self.auth, foo_id=self.parent_id, body=new_bar
        )
        return await self.get()
```

`get()` fills in or returns this facet's data. The shape varies in domolibrary (`DomoDataset.Tags.get()` returns a
list of tag strings, `Certification.get()` a dict); what it never returns is a list of entities. If it did, the class
would be a Manager.

### 2. Wire into the entity

```python
@dataclass
class DomoFoo(DomoEntity):
    id: str
    auth: DomoAuth = field(repr=False)

    Bar: DomoFoo_Bar | None = None

    def __post_init__(self):
        self.Bar = DomoFoo_Bar.from_parent(parent=self)
```

### 3. Delegation properties for nested Subentities

When a Subentity is nested inside another (e.g. `Definition.Actions`), and callers routinely need it, expose it as a
delegation property on the root entity to avoid deep chaining:

```python
# In DomoFoo
@property
def Actions(self):
    """Shorthand for self.Definition.Actions."""
    return self.Definition.Actions if self.Definition else None

@property
def Canvas(self):
    return self.Definition.Canvas if self.Definition else None
```

This gives callers `df.Canvas.tiles` instead of `df.Definition.Canvas.tiles` without moving canonical ownership.

**Rule**: expose at most one level of shorthand. Do not duplicate the Subentity's API on the root entity.

## from_parent vs from_dict

| Factory | When to use |
|---------|-------------|
| `from_parent(parent)` | The Subentity needs a live back-reference (auth, parent ref, parent id). Used in `__post_init__`. |
| `from_dict(raw_dict)` | The Subentity is purely data-driven; no auth or parent reference needed. Used when parsing a sub-payload that was already fetched. |

`CanvasElements.from_dict(gui)` is a data-driven Subentity: it parses a sub-payload and needs no auth or parent
reference. `DomoDataflow_Actions.from_parent(parent)` is a lifecycle Subentity: it carries auth and a parent ref so it
can call `get()` independently.

## Ownership Rules

1. **Each piece of data has exactly one Subentity that owns it.** If both `Canvas` and `Actions` need to be written
   together, that write belongs at the `Definition` level, not on both nested Subentities.

2. **Subentities do not know about their siblings.** `CanvasElements` does not import or reference
   `DomoDataflow_Actions`. Cross-domain joins (like enriching tile labels with action names, or computing edges from
   `dependsOn`) belong on the parent (`Definition.canvas_layout`, `Definition.canvas_edges`).

3. **Typed children belong on the Subentity, not the entity.** `Definition.Canvas` owns `CanvasElement` instances.
   `DomoFoo.Canvas` is a delegation property, not a separate copy.

## Anti-Patterns

### Duplicate ownership

```python
# BAD: both hold the same data
df.gui: dict           # raw dict on entity
df.Definition.Canvas   # typed Subentity on Definition
```

Pick one. The typed Subentity wins; the raw dict becomes a `@property` wrapper for backwards compatibility only.

### Sibling cross-reference

```python
# BAD: CanvasElements should not import action objects
class CanvasElements:
    def edges(self, actions: list[DomoDataflow_Action_Base]) -> ...:
```

This makes `CanvasElements` depend on the action module. Push the join up to `Definition.canvas_edges()`, which
already has both.

### Parent typed with the concrete class

```python
# BAD: concrete class used as type hint for parent
class DomoFoo_Bar:
    parent: DomoFoo    # circular import risk
```

Use a `Protocol` or forward reference:

```python
from .protocols import DomoFooProtocol

class DomoFoo_Bar:
    parent: DomoFooProtocol
```

### Calling a Subentity a Manager

A class that is one facet of its parent is a Subentity, whatever its `get()` signature looks like. Calling it a
Manager (in a class docstring, an issue or a test name) tells the reader its `get()` returns a list of entities, and
they iterate over something that is not a list.

## Live Examples in domolibrary

| Entity | Subentity | Notes |
|--------|-----------|-------|
| `DomoDataflow` | `Definition` | owns `get()` / `update()`; nested Subentities `Actions`, `Canvas` |
| `DomoDataflow_Definition` | `Actions: DomoDataflow_Actions` | action list + computed properties |
| `DomoDataflow_Definition` | `Canvas: CanvasElements` | layout, data-driven (`from_dict`) |
| `DomoDataset` | `Tags`, `Lineage`, `Certification` | composition via `from_parent`, no separate get |

## Related Patterns

- [Register Pattern](./register-pattern.md): how to build extensible type dispatching within a Subentity
- [Typed Element Hierarchy](./typed-element-hierarchy.md): how to model a heterogeneous element list owned by a
  Subentity
