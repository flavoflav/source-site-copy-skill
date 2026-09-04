"""Shared helpers for authoring Canvas page/region specs.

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


def emit(nodes):
    """Flatten a list of root nodes into an ordered Canvas `elements` map."""
    els = {}

    def walk(n):
        key = str(uuid.uuid4())
        entry = {"type": f"js.{n['_c']}"}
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


def write_page(path, title, url_path, nodes, description=""):
    page = {
        "title": title,
        "path": url_path,
        "description": description,
        "elements": emit(nodes),
    }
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


def write_region(path, region_name, nodes):
    """Region spec (regions/<name>.json). Chrome (header, footer) lives here,
    once, when canvas.config has a regionsDir and layout.jsx renders
    <Region name=...>. Never inline chrome into every page spec."""
    region = {"region": region_name, "elements": emit(nodes)}
    with open(path, "w") as fh:
        json.dump(region, fh, indent=2, ensure_ascii=False)
    return len(region["elements"])
