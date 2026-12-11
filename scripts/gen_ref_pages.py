"""Generate the API reference pages and navigation for the mkdocs site.

Runs as an mkdocs-gen-files plugin script on every `mkdocs build`/`mkdocs serve`.
Nothing it writes lands on disk: one page per module (`::: dotted.module.path`,
rendered by mkdocstrings), plus a `SUMMARY.md` nav consumed by
mkdocs-literate-nav, so the reference tree always matches the package layout.
"""

from pathlib import Path

import mkdocs_gen_files

nav = mkdocs_gen_files.Nav()

root = Path(__file__).parent.parent
src = root / "src"
package = "domolibrary"

pages: list[tuple[tuple[str, ...], Path, Path, Path]] = []
for path in sorted((src / package).rglob("*.py")):
    module_path = path.relative_to(src).with_suffix("")
    doc_path = path.relative_to(src).with_suffix(".md")
    full_doc_path = Path("reference", doc_path)

    parts = tuple(module_path.parts)

    if parts[-1] == "__init__":
        parts = parts[:-1]
        doc_path = doc_path.with_name("index.md")
        full_doc_path = full_doc_path.with_name("index.md")
    elif parts[-1] == "__main__":
        continue

    if not parts:
        continue

    pages.append((parts, path, doc_path, full_doc_path))

# A package's page renders only its own docstring, which is usually one line,
# so it also lists its direct children; otherwise the section looks empty.
children: dict[tuple[str, ...], list[tuple[str, str]]] = {}
for parts, _path, doc_path, _full in pages:
    if len(parts) > 1:
        is_package = doc_path.name == "index.md"
        link = f"{parts[-1]}/index.md" if is_package else f"{parts[-1]}.md"
        children.setdefault(parts[:-1], []).append((parts[-1], link))

for parts, path, doc_path, full_doc_path in pages:
    nav[parts] = doc_path.as_posix()

    with mkdocs_gen_files.open(full_doc_path, "w") as fd:
        ident = ".".join(parts)
        fd.write(f"::: {ident}\n")
        if doc_path.name == "index.md" and parts in children:
            fd.write("\n## Modules\n\n")
            for name, link in sorted(children[parts]):
                fd.write(f"- [`{name}`]({link})\n")

    mkdocs_gen_files.set_edit_path(full_doc_path, path.relative_to(root))

with mkdocs_gen_files.open("reference/SUMMARY.md", "w") as nav_file:
    nav_file.writelines(nav.build_literate_nav())
