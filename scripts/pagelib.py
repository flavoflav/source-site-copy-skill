"""Shared helpers for authoring Canvas page and page template specs.

The one rule that bites: a page spec's `elements` map is ORDER SENSITIVE. A
parent must be inserted before any element it references from a slot, or
validation fails with "references unknown or out-of-order parent". Build trees
with `node()` + `emit()` rather than assembling the dict by hand.
"""
import json
import uuid


def node(component, props=None, slots=None):
    """A tree node. `slots` maps slot name -> list of child nodes."""
    return {"_c": component, "_p": props or {}, "_s": slots or {}}


def page_content():
    """Where the page goes inside a page template. Exactly one per template."""
    return node("marker.page_content")


def emit(nodes):
    """Flatten a list of root nodes into an ordered Canvas `elements` map."""
    els = {}

    def walk(n):
        key = str(uuid.uuid4())
        marker = n["_c"].startswith("marker.")
        entry = {"type": n["_c"] if marker else f"js.{n['_c']}"}
        if n["_p"]:
            entry["props"] = n["_p"]
        # Insert the parent BEFORE recursing so it precedes its children.
        els[key] = entry
        if n["_s"]:
            slots = {}
            for slot_name, children in n["_s"].items():
                slots[slot_name] = [walk(c) for c in children]
            entry["slots"] = slots
        return key

    for n in nodes:
        walk(n)
    return els


def write_page(path, title, url_path, nodes, description="", page_variant=None):
    """`page_variant` names a page-templates/<id>.json other than the default."""
    page = {
        "title": title,
        "path": url_path,
        "description": description,
        "elements": emit(nodes),
    }
    if page_variant:
        page["pageVariant"] = page_variant
    with open(path, "w") as fh:
        json.dump(page, fh, indent=2, ensure_ascii=False)
    return len(page["elements"])


def img(src, alt="", width=None, height=None):
    """Canvas image-schema object. Local served path, never an external URL."""
    o = {"src": src, "alt": alt}
    if width:
        o["width"] = width
    if height:
        o["height"] = height
    return o


def write_page_template(path, label, nodes, default=False, description=""):
    """Page template (page-templates/<id>.json): the header and footer around
    every page that uses it. `nodes` holds page_content() exactly once, at any
    depth. One template is the site default; the others are named by the pages
    that use them (write_page's page_variant)."""
    elements = emit(nodes)
    markers = sum(e["type"] == "marker.page_content" for e in elements.values())
    if markers != 1:
        raise ValueError(f"{path}: needs page_content() exactly once, has {markers}")
    template = {"label": label, "status": True, "default": default, "elements": elements}
    if description:
        template["description"] = description
    with open(path, "w") as fh:
        json.dump(template, fh, indent=2, ensure_ascii=False)
    return len(elements)


def write_region(path, nodes, status=True):
    """LEGACY region (regions/<name>.json): only for a project on Canvas CLI
    0.23 or older. Newer CLIs ignore region files; use write_page_template."""
    region = {"status": status, "elements": emit(nodes)}
    with open(path, "w") as fh:
        json.dump(region, fh, indent=2, ensure_ascii=False)
    return len(region["elements"])
