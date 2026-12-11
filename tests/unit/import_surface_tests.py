"""The import surface is the published contract (CODING_STANDARDS.md, Public API).

Every module must import, and every public name a package's ``__init__`` exposes must stay
importable from that package. A rename or relocation that breaks either fails here before
it ships. After an intended surface change, regenerate the snapshot:

    uv run python -m tests.unit.import_surface_tests --update

A public class that still has abstract methods cannot be constructed. Intended abstract
bases are listed in ABSTRACT_BASES; the classes that are broken today are in
abstract_classes_baseline.json, which only shrinks. After fixing one, delete its line:

    uv run python -m tests.unit.import_surface_tests --update-abstract-baseline
"""

import abc
import importlib
import importlib.util
import inspect
import json
import pkgutil
import sys
import types
from pathlib import Path

import pytest

import domolibrary
from scripts.ratchet import compare

SURFACE = Path(__file__).with_name("import_surface.json")
ABSTRACT_BASELINE = Path(__file__).with_name("abstract_classes_baseline.json")

# Classes meant to be abstract (concrete subclasses implement the methods), keyed module.Class
# so a same-named class elsewhere is still checked.
ABSTRACT_BASES = {
    "domolibrary.auth.base.DomoAuth": "base of every auth flavour",
    "domolibrary.base.entities.DomoEntity": "base of every entity",
    "domolibrary.base.entities.DomoEntity_w_Lineage": "entity base that adds lineage",
    "domolibrary.base.entities.DomoManager": "base of every collection manager",
    "domolibrary.classes.subentity.Relationships.DomoRelationshipController": "base of the access, ownership and membership controllers",
    "domolibrary.classes.subentity.schedule.DomoSchedule_Base": "base of the schedule flavours",
    "domolibrary.classes.subentity.trigger.DomoTriggerEvent_Base": "base of the trigger event flavours",
    "domolibrary.classes.subentity.lineage.lineage_link.DomoLineage_Link": "base of the per-entity lineage links",
    "domolibrary.classes.DomoEverywhere.lineage.DomoLineage_Everywhere": "base of the publication and subscription lineage flavours",
    "domolibrary.integrations.graphs.converter.GraphConverter": "base of the graph exporters",
    "domolibrary.integrations.osi.converter.SemanticConverter": "base of the semantic model converters",
    "domolibrary.integrations.osi.base_converter.OsiConverter": "base of the OSI converters",
}

# Subpackages that need an optional extra; skipped when the extra is not installed.
OPTIONAL_EXTRAS = {"domolibrary.mcp_server": "fastmcp"}


def _available(name: str) -> bool:
    for prefix, dist in OPTIONAL_EXTRAS.items():
        if name.startswith(prefix) and importlib.util.find_spec(dist) is None:
            return False
    return True


def _walk():
    def fail_loudly(name: str) -> None:
        # walk_packages would otherwise skip a package that fails to import
        if _available(name):
            raise

    return pkgutil.walk_packages(
        domolibrary.__path__, "domolibrary.", onerror=fail_loudly
    )


def _all_modules() -> list[str]:
    return sorted(m.name for m in _walk())


def _packages() -> list[str]:
    names = [m.name for m in _walk() if m.ispkg]
    return sorted(["domolibrary", *names])


def public_names(package: str) -> list[str]:
    """Names a package exposes: its ``__all__``, else domolibrary objects bound in ``__init__``."""
    mod = importlib.import_module(package)
    if hasattr(mod, "__all__"):
        return sorted(mod.__all__)
    names = []
    for name, value in vars(mod).items():
        if name.startswith("_") or isinstance(value, types.ModuleType):
            continue
        origin = getattr(value, "__module__", None)
        if origin is None or origin.startswith("domolibrary"):
            names.append(name)
    return sorted(names)


def snapshot() -> dict[str, list[str]]:
    return {pkg: public_names(pkg) for pkg in _packages() if _available(pkg)}


@pytest.mark.parametrize("name", _all_modules())
def test_module_imports(name):
    if not _available(name):
        pytest.skip(f"{name} needs an optional extra")
    importlib.import_module(name)


def test_public_names_stay_importable():
    recorded = json.loads(SURFACE.read_text())
    missing = [
        f"{pkg}.{name}"
        for pkg, names in recorded.items()
        if _available(pkg)
        for name in names
        if not hasattr(importlib.import_module(pkg), name)
    ]
    assert missing == [], (
        "Public names removed or renamed (a major version bump). If intended, "
        "regenerate the snapshot; see this module's docstring."
    )


def abstract_public_classes(
    module_names: list[str], allowed: dict[str, str] = ABSTRACT_BASES
) -> dict[str, list[str]]:
    """{module: [class, ...]} for public classes defined in the modules that cannot be constructed."""
    found: dict[str, list[str]] = {}
    for module_name in module_names:
        module = importlib.import_module(module_name)
        names = sorted(
            name
            for name, value in vars(module).items()
            if inspect.isclass(value)
            and value.__module__ == module_name
            and not name.startswith("_")
            and f"{module_name}.{name}" not in allowed
            and inspect.isabstract(value)
        )
        if names:
            found[module_name] = names
    return found


def _available_modules() -> list[str]:
    return [m for m in _all_modules() if _available(m)]


def test_public_classes_are_not_abstract():
    new, gone = compare(
        abstract_public_classes(_available_modules()),
        json.loads(ABSTRACT_BASELINE.read_text()),
    )
    assert new == [], (
        "Public classes with unimplemented abstract methods cannot be constructed. Implement "
        "the methods, or allowlist an intended base in ABSTRACT_BASES with a reason."
    )
    assert gone == [], (
        "Fixed: delete these from abstract_classes_baseline.json (the baseline only shrinks): "
        "run `uv run python -m tests.unit.import_surface_tests --update-abstract-baseline`."
    )


def test_allowlisted_bases_exist_and_are_abstract():
    abstract = {
        f"{module_name}.{name}"
        for module_name in _available_modules()
        for name, value in vars(importlib.import_module(module_name)).items()
        if inspect.isclass(value)
        and value.__module__ == module_name
        and inspect.isabstract(value)
    }
    assert sorted(set(ABSTRACT_BASES) - abstract) == []


def _module_with(monkeypatch, name: str, **attrs) -> str:
    module = types.ModuleType(name)
    for attr, value in attrs.items():
        value.__module__ = name
        setattr(module, attr, value)
    monkeypatch.setitem(sys.modules, name, module)
    return name


class _Abstract(abc.ABC):
    @abc.abstractmethod
    def get(self): ...


def test_new_class_with_an_unimplemented_abstract_method_is_found(monkeypatch):
    name = _module_with(
        monkeypatch, "fake_pkg.broken", Broken=type("Broken", (_Abstract,), {})
    )
    assert abstract_public_classes([name]) == {name: ["Broken"]}


def test_concrete_private_and_allowlisted_classes_are_not_found(monkeypatch):
    concrete = type("Fine", (_Abstract,), {"get": lambda self: 1})
    name = _module_with(
        monkeypatch,
        "fake_pkg.fine",
        Fine=concrete,
        _Hidden=type("_Hidden", (_Abstract,), {}),
        Base=type("Base", (_Abstract,), {}),
    )
    assert (
        abstract_public_classes([name], allowed={f"{name}.Base": "intended base"}) == {}
    )


def test_allowlist_does_not_hide_a_same_named_class_in_another_module(monkeypatch):
    name = _module_with(
        monkeypatch, "fake_pkg.other", Base=type("Base", (_Abstract,), {})
    )
    allowed = {"domolibrary.auth.base.Base": "intended base elsewhere"}
    assert abstract_public_classes([name], allowed=allowed) == {name: ["Base"]}


def test_abstract_baseline_cli_refuses_to_grow(monkeypatch, tmp_path):
    baseline = tmp_path / "baseline.json"
    baseline.write_text("{}")
    monkeypatch.setattr(sys, "argv", ["prog", "--update-abstract-baseline"])
    monkeypatch.setattr(sys.modules[__name__], "ABSTRACT_BASELINE", baseline)
    monkeypatch.setattr(
        sys.modules[__name__],
        "abstract_public_classes",
        lambda _modules: {"m": ["New"]},
    )
    monkeypatch.setattr(sys.modules[__name__], "_available_modules", list)
    with pytest.raises(SystemExit, match="refusing to baseline"):
        main()
    assert baseline.read_text() == "{}"


def test_baseline_refuses_to_grow_and_flags_a_fixed_class():
    grown, _ = compare({"m": ["A", "B"]}, {"m": ["A"]})
    _, fixed = compare({"m": ["A"]}, {"m": ["A", "B"]})
    assert grown == ["m: B"]
    assert fixed == ["m: B"]


def main() -> None:
    if "--update" in sys.argv:
        SURFACE.write_text(json.dumps(snapshot(), indent=2) + "\n")
        print(f"wrote {SURFACE}")
    elif "--update-abstract-baseline" in sys.argv:
        current = abstract_public_classes(_available_modules())
        known = json.loads(ABSTRACT_BASELINE.read_text())
        new, _ = compare(current, known)
        if new:
            sys.exit(f"refusing to baseline new abstract classes: {new}")
        ABSTRACT_BASELINE.write_text(
            json.dumps(current, indent=2, sort_keys=True) + "\n"
        )
        print(f"wrote {ABSTRACT_BASELINE}")
    else:
        sys.exit(
            "usage: python -m tests.unit.import_surface_tests --update | --update-abstract-baseline"
        )


if __name__ == "__main__":
    main()
