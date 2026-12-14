"""CAD, PDF, SVG, PNG, GLTF/GLB, and Approval Checklist Export Engine."""

from __future__ import annotations

import io
import json
import math
from pathlib import Path
from typing import Any, Dict, Literal

import ezdxf
import numpy as np
import svgwrite
import trimesh
from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import A1, A2, A3, A4, landscape
from reportlab.lib.units import mm as rl_mm
from reportlab.pdfgen import canvas as rl_canvas

from app.models.geometry import BuildingModel
from app.services.compliance_engine import validate_compliance
from app.services.geometry_engine import building_metrics, room_area_sqm

SheetSize = Literal["A4", "A3", "A2", "A1"]

SHEET_MAP = {
    "A4": landscape(A4),
    "A3": landscape(A3),
    "A2": landscape(A2),
    "A1": landscape(A1),
}


def _mm_to_ft_in_str(mm_val: float) -> str:
    total_inches = mm_val / 25.4
    feet = int(total_inches // 12)
    inches = round(total_inches % 12)
    if inches == 12:
        feet += 1
        inches = 0
    return f"{feet}'-{inches}\""


def _add_rect(msp, x: float, y: float, w: float, h: float, layer: str, color: int | None = None):
    pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    attribs: Dict[str, Any] = {"layer": layer}
    if color is not None:
        attribs["color"] = color
    return msp.add_lwpolyline(pts, dxfattribs=attribs)


def _add_table(
    msp,
    x: float,
    top_y: float,
    col_widths: list[float],
    row_height: float,
    rows: list[list[str]],
    layer: str = "A-ANNO-TEXT",
    text_height: float = 220.0,
    header_rows: int = 1,
):
    total_w = sum(col_widths)
    total_h = row_height * len(rows)
    _add_rect(msp, x, top_y - total_h, total_w, total_h, layer)

    # Column dividers
    cx = x
    for cw in col_widths[:-1]:
        cx += cw
        msp.add_line((cx, top_y), (cx, top_y - total_h), dxfattribs={"layer": layer})

    # Row dividers and cell text
    for r_idx, row in enumerate(rows):
        ry = top_y - r_idx * row_height
        if r_idx > 0:
            msp.add_line((x, ry), (x + total_w, ry), dxfattribs={"layer": layer})
        cx = x
        for c_idx, cell in enumerate(row):
            cw = col_widths[c_idx]
            ty = ry - row_height * 0.68
            tx = cx + 180.0
            txt = str(cell)
            if r_idx < header_rows and not txt.startswith("%%U"):
                pass
            msp.add_text(
                txt,
                height=text_height,
                dxfattribs={"layer": layer, "insert": (tx, ty)},
            )
            cx += cw
    return top_y - total_h


def _classify_joinery(model: BuildingModel) -> list[list[str]]:
    """Group doors and windows into standard TN Joinery Schedule rows (MD, D1, D2, W, W1, W2, V)."""
    groups: Dict[tuple[str, float, float], list[str]] = {}
    for fl in model.building.floors:
        for d in fl.doors:
            if d.door_type == "main_entrance" or d.width_mm >= 1050:
                tag = "MD"
                desc = "MAIN DOOR"
            elif d.width_mm <= 800:
                tag = "D2"
                desc = "TOILET DOOR"
            else:
                tag = "D1"
                desc = "DOOR"
            key = (tag, round(d.width_mm / 1000.0, 2), round(d.height_mm / 1000.0, 2))
            groups.setdefault(key, [desc])

        for w in fl.windows:
            if w.window_type == "ventilator" or w.height_mm <= 750:
                tag = "V"
                desc = "VENTILATOR"
            elif w.width_mm >= 1500:
                tag = "W"
                desc = "WINDOW"
            elif w.width_mm >= 1100:
                tag = "W1"
                desc = "WINDOW"
            else:
                tag = "W2"
                desc = "WINDOW"
            key = (tag, round(w.width_mm / 1000.0, 2), round(w.height_mm / 1000.0, 2))
            groups.setdefault(key, [desc])

    rows: list[list[str]] = [
        ["", "%%UJOINERY DETAILS", ""],
        ["TAG", "DESCRIPTION", "IN METER"],
    ]
    if not groups:
        rows.extend([
            ["MD", "MAIN DOOR", "1.05 X 2.10"],
            ["D1", "DOOR", "0.90 X 2.10"],
            ["D2", "TOILET DOOR", "0.75 X 2.10"],
            ["W", "WINDOW", "1.50 X 1.20"],
            ["W1", "WINDOW", "1.20 X 1.20"],
            ["V", "VENTILATOR", "0.60 X 0.60"],
        ])
    else:
        for (tag, wm, hm), descs in sorted(groups.items(), key=lambda x: x[0][0]):
            rows.append([tag, descs[0], f"{wm:.2f} X {hm:.2f}"])
    return rows


def _draw_floor_in_cell(
    msp,
    model: BuildingModel,
    fl,
    cell_x: float,
    cell_y: float,
    cell_w: float,
    cell_h: float,
    title: str,
    is_ground: bool = False,
):
    """Draw a complete architectural floor plan (with plot, setbacks, walls, openings, stairs, labels) inside a sheet cell."""
    plot_xs = [p.x for p in model.plot.boundary_mm] or [0.0, 12000.0]
    plot_ys = [p.y for p in model.plot.boundary_mm] or [0.0, 18000.0]
    minx, maxx = min(plot_xs), max(plot_xs)
    miny, maxy = min(plot_ys), max(plot_ys)
    pw = max(1000.0, maxx - minx)
    ph = max(1000.0, maxy - miny)

    # Leave margin inside cell for dimensions, road, and title
    avail_w = cell_w - 3000.0
    avail_h = cell_h - 4500.0
    scale = min(1.0, avail_w / pw, avail_h / ph)

    ox = cell_x + (cell_w - pw * scale) / 2.0
    oy = cell_y + 2600.0 + (avail_h - ph * scale) / 2.0

    def tx(x: float) -> float:
        return ox + (x - minx) * scale

    def ty(y: float) -> float:
        return oy + (maxy - y) * scale

    # Plot boundary (closed LWPOLYLINE for PreDCR / AutoDCR compatibility)
    if len(model.plot.boundary_mm) >= 3:
        ppts = [(tx(p.x), ty(p.y)) for p in model.plot.boundary_mm]
        ppts.append(ppts[0])
        msp.add_lwpolyline(ppts, dxfattribs={"layer": "_PlotBoundary", "color": 7})
        msp.add_lwpolyline(ppts, dxfattribs={"layer": "C-PLOT", "color": 3})

    # Plot dimensions (top, bottom, left, right)
    pw_m = pw / 1000.0
    ph_m = ph / 1000.0
    msp.add_text(
        f"(AS PER DOCUMENT {pw_m:.2f} M ({_mm_to_ft_in_str(pw)}))",
        height=200,
        dxfattribs={"layer": "A-ANNO-DIMS", "insert": (ox + pw * scale * 0.12, oy + ph * scale + 450)},
    )
    msp.add_text(
        f"(AS PER DOCUMENT {ph_m:.2f} M ({_mm_to_ft_in_str(ph)}))",
        height=200,
        dxfattribs={"layer": "A-ANNO-DIMS", "insert": (ox - 650, oy + ph * scale * 0.25), "rotation": 90},
    )

    if is_ground:
        road_w_m = model.plot.road_width_mm / 1000.0
        # Road strip at bottom (front)
        road_y = oy - 1600
        msp.add_line((ox - 1200, oy - 300), (ox + pw * scale + 1200, oy - 300), dxfattribs={"layer": "_Road", "color": 3})
        msp.add_line((ox - 1200, road_y), (ox + pw * scale + 1200, road_y), dxfattribs={"layer": "_Road", "color": 3})
        msp.add_text(
            f"STREET {road_w_m:.2f} M WIDE",
            height=240,
            dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ox + pw * scale * 0.28, road_y + 500)},
        )

    # Section cut line 'A' -- 'B'
    sec_y = oy + ph * scale * 0.52
    msp.add_line((ox - 900, sec_y), (ox + pw * scale + 900, sec_y), dxfattribs={"layer": "A-ANNO-DIMS", "color": 1})
    msp.add_text("'A'", height=300, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ox - 1350, sec_y - 120)})
    msp.add_text("'B'", height=300, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ox + pw * scale + 1000, sec_y - 120)})

    # Walls (double-line wall thickness)
    wall_map = {w.id: w for w in fl.walls}
    for w in fl.walls:
        x1, y1 = tx(w.start.x), ty(w.start.y)
        x2, y2 = tx(w.end.x), ty(w.end.y)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < 1e-3:
            continue
        nx, ny = -dy / length, dx / length
        ht = (w.thickness_mm * scale) / 2.0
        poly = [
            (x1 + nx * ht, y1 + ny * ht),
            (x2 + nx * ht, y2 + ny * ht),
            (x2 - nx * ht, y2 - ny * ht),
            (x1 - nx * ht, y1 - ny * ht),
            (x1 + nx * ht, y1 + ny * ht),
        ]
        msp.add_lwpolyline(poly, dxfattribs={"layer": "_Wall", "color": 1})

    # Doors & tags
    for d in fl.doors:
        w = wall_map.get(d.wall_id)
        if not w:
            continue
        wx, wy = w.end.x - w.start.x, w.end.y - w.start.y
        wlen = math.hypot(wx, wy)
        if wlen < 1e-3:
            continue
        ux, uy = wx / wlen, wy / wlen
        cx = w.start.x + ux * d.offset_mm
        cy = w.start.y + uy * d.offset_mm
        px, py = tx(cx), ty(cy)
        dw = d.width_mm * scale
        tag = "MD" if (d.door_type == "main_entrance" or d.width_mm >= 1050) else ("D2" if d.width_mm <= 800 else "D1")
        msp.add_circle((px, py), radius=max(120.0, dw * 0.45), dxfattribs={"layer": "A-DOOR", "color": 30})
        msp.add_text(tag, height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (px - 100, py + 120)})

    # Windows & tags
    for win in fl.windows:
        w = wall_map.get(win.wall_id)
        if not w:
            continue
        wx, wy = w.end.x - w.start.x, w.end.y - w.start.y
        wlen = math.hypot(wx, wy)
        if wlen < 1e-3:
            continue
        ux, uy = wx / wlen, wy / wlen
        cx = w.start.x + ux * win.offset_mm
        cy = w.start.y + uy * win.offset_mm
        hw = win.width_mm / 2.0
        p1 = (tx(cx - ux * hw), ty(cy - uy * hw))
        p2 = (tx(cx + ux * hw), ty(cy + uy * hw))
        msp.add_line(p1, p2, dxfattribs={"layer": "_Window", "color": 4})
        tag = "V" if (win.window_type == "ventilator" or win.height_mm <= 750) else ("W" if win.width_mm >= 1500 else "W1")
        msp.add_text(tag, height=170, dxfattribs={"layer": "A-ANNO-TEXT", "insert": ((p1[0] + p2[0]) / 2 - 80, (p1[1] + p2[1]) / 2 + 120)})

    # Rooms
    for r in fl.rooms:
        if len(r.polygon_mm) >= 3:
            rpts = [(tx(p.x), ty(p.y)) for p in r.polygon_mm]
            rpts.append(rpts[0])
            msp.add_lwpolyline(rpts, dxfattribs={"layer": "_FSI", "color": 2})
            rcx = sum(p[0] for p in rpts[:-1]) / (len(rpts) - 1)
            rcy = sum(p[1] for p in rpts[:-1]) / (len(rpts) - 1)
            area_sqm = room_area_sqm(r)
            area_sqft = area_sqm * 10.7639
            msp.add_text(r.name.upper(), height=190, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (rcx - 650, rcy + 80)})
            msp.add_text(f"{area_sqm:.1f}m² ({area_sqft:.0f}ft²)", height=150, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (rcx - 650, rcy - 180)})

    # Columns
    for c in fl.columns:
        hw, hd = (c.width_mm * scale) / 2.0, (c.depth_mm * scale) / 2.0
        cx, cy = tx(c.position.x), ty(c.position.y)
        _add_rect(msp, cx - hw, cy - hd, hw * 2, hd * 2, "S-COLS", color=1)

    # Stairs
    for st in fl.stairs:
        sx, sy = tx(st.position.x), ty(st.position.y)
        sw, sl = st.width_mm * scale, st.length_mm * scale
        _add_rect(msp, sx, sy - sl, sw, sl, "_Stair", color=5)
        steps = max(4, min(14, st.riser_count // 2))
        for i in range(1, steps):
            sy_line = sy - (sl * i / steps)
            msp.add_line((sx, sy_line), (sx + sw, sy_line), dxfattribs={"layer": "_Stair", "color": 5})
        msp.add_text("UP", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sx + sw * 0.3, sy - sl * 0.5)})

    # Title at bottom of cell
    msp.add_text(title, height=340, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (cell_x + cell_w * 0.18, cell_y + 400)})


def export_dxf_bytes(model: BuildingModel, authority_profile: str = "TN_CMDA_DTCP") -> bytes:
    """Generate a complete Tamil Nadu Government Approval Drawing DXF sheet (matching CMDA/DTCP/Municipality submission format)."""
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()

    # Architectural + PreDCR/AutoDCR compatible layers
    layers = [
        ("C-PLOT", 3),
        ("C-SETBACK", 1),
        ("A-WALL", 7),
        ("A-DOOR", 30),
        ("A-GLAZ", 4),
        ("A-AREA", 2),
        ("A-STRS", 5),
        ("S-COLS", 1),
        ("A-FURN", 8),
        ("A-ANNO-DIMS", 2),
        ("A-ANNO-TEXT", 7),
        ("_PlotBoundary", 7),
        ("_PropBldg", 1),
        ("_Road", 3),
        ("_Setback", 1),
        ("_Wall", 1),
        ("_Door", 30),
        ("_Window", 4),
        ("_Stair", 5),
        ("_FSI", 2),
        ("_NonFSI", 6),
        ("_RWH", 4),
        ("_SepticTank", 3),
    ]
    for lname, col in layers:
        if lname not in doc.layers:
            doc.layers.add(lname, color=col)

    # Sheet Borders (A1 Landscape 1:100 in mm: 84100 x 59400)
    _add_rect(msp, 0, 0, 84100, 59400, "A-ANNO-TEXT", color=7)
    _add_rect(msp, 1000, 1000, 82100, 57400, "A-ANNO-TEXT", color=7)
    msp.add_line((66500, 1000), (66500, 58400), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})

    metrics = building_metrics(model)
    plot_area_sqm = metrics["plot_area_sqm"]
    plot_area_sqft = plot_area_sqm * 10.7639
    floors = model.building.floors or []
    num_floors = max(1, len(floors))

    # 1. FRONT ELEVATION (Top-Left: x=2500..18500, y=35500..55500)
    ex, ey = 4000.0, 38500.0
    bldg_w = 9000.0
    plinth_h = model.building.plinth_height_mm or 450.0
    floor_h = 3000.0
    total_bldg_h = plinth_h + num_floors * floor_h
    parapet_h = 1200.0
    headroom_h = 2400.0

    # Ground line
    msp.add_line((ex - 1500, ey), (ex + bldg_w + 1500, ey), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})
    msp.add_text("GL", height=200, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ex - 1300, ey + 150)})
    # Main building outline + floors
    _add_rect(msp, ex, ey, bldg_w, total_bldg_h + parapet_h, "_PropBldg", color=7)
    for fi in range(num_floors):
        fy = ey + plinth_h + fi * floor_h
        msp.add_line((ex, fy), (ex + bldg_w, fy), dxfattribs={"layer": "A-WALL", "color": 7})
        # Windows & doors on facade
        if fi == 0:
            _add_rect(msp, ex + 1200, fy + 900, 1800, 1200, "A-GLAZ", color=4)
            _add_rect(msp, ex + 3900, fy, 1200, 2100, "A-DOOR", color=30)
            _add_rect(msp, ex + 6000, fy + 900, 1800, 1200, "A-GLAZ", color=4)
        else:
            _add_rect(msp, ex + 1200, fy + 900, 1800, 1200, "A-GLAZ", color=4)
            _add_rect(msp, ex + 6000, fy + 900, 1800, 1200, "A-GLAZ", color=4)
    # Staircase headroom & Water Tank
    _add_rect(msp, ex + 5200, ey + total_bldg_h + parapet_h, 3200, headroom_h, "A-WALL", color=7)
    _add_rect(msp, ex + 5400, ey + total_bldg_h + parapet_h + headroom_h, 2400, 1500, "A-WALL", color=4)
    msp.add_text("WATERTANK", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ex + 2200, ey + total_bldg_h + parapet_h + 2800)})
    msp.add_text("SCIENTIFICALLY CLOSED", height=160, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ex + 1800, ey + total_bldg_h + parapet_h + 2500)})
    msp.add_text("STAIRCASE HEAD ROOM", height=160, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ex + 5350, ey + total_bldg_h + parapet_h + 1100)})
    # Vertical height dimension line
    msp.add_line((ex + bldg_w + 900, ey), (ex + bldg_w + 900, ey + total_bldg_h + parapet_h), dxfattribs={"layer": "A-ANNO-DIMS", "color": 2})
    msp.add_text(f"{(total_bldg_h + parapet_h)/1000:.2f} M", height=200, dxfattribs={"layer": "A-ANNO-DIMS", "insert": (ex + bldg_w + 1150, ey + total_bldg_h / 2), "rotation": 90})
    msp.add_text("FRONT ELEVATION.", height=340, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (ex + 2400, 35500)})

    # 2. SECTION "A-B" (Top-Center-Left: x=20000..33000, y=35500..55500)
    sx, sy = 21500.0, 38500.0
    sec_w = 8500.0
    msp.add_line((sx - 1200, sy), (sx + sec_w + 1200, sy), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})
    msp.add_text("GL", height=200, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sx - 1000, sy + 150)})
    # Foundation & earth filling
    _add_rect(msp, sx, sy - 1200, sec_w, 1200 + plinth_h, "S-COLS", color=1)
    msp.add_text("EARTH FILLING", height=170, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sx + 2500, sy - 400)})
    msp.add_text("FOUNDATION TO DETAIL", height=160, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sx + 2200, sy - 1600)})
    for fi in range(num_floors):
        fy = sy + plinth_h + fi * floor_h
        _add_rect(msp, sx, fy, sec_w, floor_h, "A-WALL", color=7)
        # Roof slab thickness
        _add_rect(msp, sx, fy + floor_h - 150, sec_w, 150, "S-COLS", color=1)
        # Staircase flight representation inside section
        for step_i in range(8):
            st_x1 = sx + 5500 + step_i * 250
            st_y1 = fy + step_i * (floor_h / 8.0)
            msp.add_line((st_x1, st_y1), (st_x1 + 250, st_y1), dxfattribs={"layer": "A-STRS", "color": 5})
            msp.add_line((st_x1 + 250, st_y1), (st_x1 + 250, st_y1 + floor_h / 8.0), dxfattribs={"layer": "A-STRS", "color": 5})
    # Parapet, weathering course, headroom, tank
    _add_rect(msp, sx, sy + total_bldg_h, sec_w, parapet_h, "A-WALL", color=7)
    _add_rect(msp, sx + 5300, sy + total_bldg_h + parapet_h, 3000, headroom_h, "A-WALL", color=7)
    _add_rect(msp, sx + 5500, sy + total_bldg_h + parapet_h + headroom_h, 2200, 1400, "A-WALL", color=4)
    msp.add_text("WEATHERING COURSE", height=160, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sx + 500, sy + total_bldg_h + 250)})
    msp.add_text('%%USECTION "A-B"', height=340, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sx + 2200, 35500)})

    # 3. APPROVAL / AUTHORITY INFO BOX + FOUNDATION DETAILS + DWARF WALL (Top-Center: x=34000..47500)
    _add_rect(msp, 34200, 50800, 13200, 5800, "A-ANNO-TEXT", color=7)
    msp.add_text(f"PLANNING AUTHORITY: {model.plot.planning_authority.upper()}", height=200, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (34600, 55400)})
    msp.add_text(f"LOCAL BODY: {model.plot.local_body.upper()} | LAND USE: {model.plot.land_use.upper()}", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (34600, 54300)})
    msp.add_text(f"LOCATION: {model.plot.location.upper()}", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (34600, 53200)})
    msp.add_text(f"SURVEY NO: {model.plot.survey_number or 'TO BE VERIFIED'}", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (34600, 52100)})

    # Foundation Detail (Scale 1:50)
    fx, fy = 38500.0, 44000.0
    _add_rect(msp, fx, fy, 4200, 450, "S-COLS", color=7)  # PCC bed
    _add_rect(msp, fx + 600, fy + 450, 3000, 750, "S-COLS", color=1)  # Footing pad
    _add_rect(msp, fx + 1700, fy + 1200, 800, 3200, "S-COLS", color=1)  # Column/pier
    msp.add_line((fx - 1000, fy + 2800), (fx + 5200, fy + 2800), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})
    msp.add_text("GL", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (fx - 900, fy + 2950)})
    msp.add_text("%%UFOUNDATION DETAILS", height=260, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (36800, 42600)})
    msp.add_text("%%USCALE : 1:50.", height=220, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (37800, 41700)})

    # Dwarf Wall / Compound Wall & Gate Details
    dx, dy = 35000.0, 36500.0
    msp.add_line((dx, dy), (dx + 11500, dy), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})
    _add_rect(msp, dx + 1000, dy, 3500, 1500, "A-WALL", color=1)
    _add_rect(msp, dx + 4500, dy, 3500, 1500, "A-DOOR", color=30)
    _add_rect(msp, dx + 8000, dy, 2500, 1500, "A-WALL", color=1)
    msp.add_text("COMPOUND WALL & GATE", height=200, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (dx + 3200, dy + 2000)})
    msp.add_text("%%UDwarf Wall Details", height=260, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (37500, 34500)})

    # 4. KEY PLAN (Top-Right of main area: x=49000..65500, y=34000..56600)
    _add_rect(msp, 49000, 34000, 16500, 22600, "A-ANNO-TEXT", color=7)
    # Schematic street network & highlighted SITE
    _add_rect(msp, 55800, 39000, 1400, 14500, "_Road", color=7)
    for ry in (41500, 45500, 49500):
        _add_rect(msp, 51500, ry, 10500, 1100, "_Road", color=7)
    _add_rect(msp, 58200, 46600, 1800, 1400, "_PropBldg", color=1)
    msp.add_text("SITE", height=220, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (60300, 47000)})
    # North arrow in Key Plan
    msp.add_line((63200, 51500), (63200, 54200), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})
    msp.add_text("N", height=420, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (63000, 54500)})
    msp.add_text("%%UKEY PLAN", height=280, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (55200, 36000)})
    msp.add_text("%%USCALE : NTS", height=240, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (54800, 35000)})

    # 5. FLOOR PLANS (Bottom Row: y=2500..32500)
    # Ground Floor Plan (Bottom-Left)
    _draw_floor_in_cell(
        msp, model, floors[0],
        cell_x=2000.0, cell_y=2500.0, cell_w=19500.0, cell_h=30000.0,
        title="%%UPRO. GROUND FLOOR PLAN.", is_ground=True,
    )
    # North arrow beside Ground Floor Plan
    msp.add_line((19500, 29000), (19500, 31500), dxfattribs={"layer": "A-ANNO-TEXT", "color": 7})
    msp.add_text("N", height=400, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (19300, 31700)})

    # Upper Floors / Terrace Plan (Bottom-Center)
    if len(floors) > 1:
        cell_w = min(14500.0, 26000.0 / (len(floors) - 1))
        for idx, fl in enumerate(floors[1:]):
            _draw_floor_in_cell(
                msp, model, fl,
                cell_x=22000.0 + idx * cell_w, cell_y=2500.0, cell_w=cell_w, cell_h=30000.0,
                title=f"%%UPRO. {fl.name.upper()} PLAN.", is_ground=False,
            )
    else:
        _draw_floor_in_cell(
            msp, model, floors[0],
            cell_x=23000.0, cell_y=2500.0, cell_w=19500.0, cell_h=30000.0,
            title="%%UTERRACE / HEAD ROOM PLAN.", is_ground=False,
        )

    # 6. SEPTIC TANK & RAIN WATER HARVESTING DETAILS (Bottom-Right of main area: x=49000..65500, y=2500..32500)
    st_x, st_y = 54500.0, 17500.0
    _add_rect(msp, st_x, st_y, 7000, 4200, "_SepticTank", color=3)
    msp.add_line((st_x + 4200, st_y), (st_x + 4200, st_y + 3200), dxfattribs={"layer": "_SepticTank", "color": 3})
    msp.add_text("INLET", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (st_x - 1400, st_y + 3000)})
    msp.add_text("BAFFLE WALL", height=160, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (st_x + 4350, st_y + 1500)})
    msp.add_text("OUTLET TO SOAK PIT", height=160, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (st_x + 7200, st_y + 2800)})
    msp.add_text("SECTION OF SEPTIC TANK", height=220, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (st_x + 800, st_y - 1000)})

    # Plan of Septic Tank below
    _add_rect(msp, st_x, 8500, 7000, 4200, "_SepticTank", color=3)
    msp.add_line((st_x + 4200, 8500), (st_x + 4200, 12700), dxfattribs={"layer": "_SepticTank", "color": 3})
    msp.add_text("PLAN SEPTIC TANK", height=220, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (st_x + 1400, 7400)})

    # Rain Water Harvesting Pit
    _add_rect(msp, 50000, 4000, 3200, 3200, "_RWH", color=4)
    msp.add_text("R.W.H. PIT", height=200, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (50300, 3100)})

    # 7. RIGHT SIDEBAR (x=67000..82600, width=15600)
    sb_x = 67000.0
    sb_w = 15600.0

    # 7a. SPECIFICATIONS (y=47000..57800)
    _add_rect(msp, sb_x, 47000, sb_w, 10800, "A-ANNO-TEXT", color=7)
    msp.add_text("SPECIFICATIONS:", height=250, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sb_x + 300, 57100)})
    specs = [
        "1. R.C.C. FOOTINGS FOR FOUNDATION IN M20 MIX.",
        "2. R.C.C. COLUMNS IN M20 MIX.",
        "3. R.C.C. ROOF SLAB AND BEAMS IN M20 MIX.",
        "4. 9\" BRICK WORK IN C.M 1:5 IN SUPER STRUCTURE.",
        "5. COUNTRY WOOD DOORS WITH FLUSH SHUTTERS.",
        "6. COUNTRY WOOD GLAZED WINDOWS.",
        "7. INTERNAL PLASTERING IN C.M 1:4.",
        "8. EXTERNAL PLASTERING IN C.M 1:5.",
        "9. WEATHERING COURSE IN BRICK JELLY LIME CONCRETE 1:3.",
        "10. WEATHERING TILES IN 9\"x9\" BURNT CLAY TILES.",
    ]
    for i, sp in enumerate(specs):
        msp.add_text(sp, height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sb_x + 300, 56100 - i * 850)})

    # 7b. AREA STATEMENT (y=32500..46500)
    area_rows: list[list[str]] = [
        ["%%UAREA STATEMENT", "SQ.FT", "SQ.MT"],
        ["PLOT AREA (AS PER DOC)", f"{plot_area_sqft:.2f}", f"{plot_area_sqm:.2f}"],
        ["PLOT AREA (AS PER PATTA)", f"{plot_area_sqft:.2f}", f"{plot_area_sqm:.2f}"],
        ["PLOT AREA (AS PER SITE)", f"{plot_area_sqft:.2f}", f"{plot_area_sqm:.2f}"],
    ]
    total_fsi_sqm = 0.0
    for fl in floors:
        fl_sqm = sum(room_area_sqm(r) for r in fl.rooms)
        total_fsi_sqm += fl_sqm
        area_rows.append([f"PRO. {fl.name.upper()}", f"{fl_sqm * 10.7639:.2f}", f"{fl_sqm:.2f}"])
    if total_fsi_sqm == 0.0:
        total_fsi_sqm = metrics["total_fsi_area_sqm"]
    area_rows.append(["TOTAL FSI AREA", f"{total_fsi_sqm * 10.7639:.2f}", f"{total_fsi_sqm:.2f}"])
    headroom_sqm = 11.70
    non_fsi_sqm = headroom_sqm
    net_total_sqm = total_fsi_sqm + non_fsi_sqm
    area_rows.append(["PRO. HEAD ROOM (NON-FSI)", f"{headroom_sqm * 10.7639:.2f}", f"{headroom_sqm:.2f}"])
    area_rows.append(["NET TOTAL FSI & NON-FSI", f"{net_total_sqm * 10.7639:.2f}", f"{net_total_sqm:.2f}"])
    area_rows.append(["PLOT COVERAGE", f"{metrics['plot_coverage_pct']:.2f} %", "-"])
    area_rows.append(["FLOOR SPACE INDEX (FSI)", f"{metrics['achieved_fsi']:.2f}", "-"])

    next_y = _add_table(
        msp, sb_x, 46500,
        col_widths=[9600, 3000, 3000],
        row_height=1050,
        rows=area_rows,
        text_height=190,
    )

    # 7c. JOINERY DETAILS
    joinery_rows = _classify_joinery(model)
    next_y = _add_table(
        msp, sb_x, next_y - 600,
        col_widths=[2600, 7500, 5500],
        row_height=950,
        rows=joinery_rows,
        text_height=190,
    )

    # 7d. COLOUR INDEX
    colour_rows = [
        ["%%UCOLOUR INDEX", "LAYER / COLOR"],
        ["PROPOSED BUILDING", "RED (_PropBldg / ACI 1)"],
        ["EXISTING ROAD", "GREEN (_Road / ACI 3)"],
        ["BOUNDARY LINE", "BLACK (_PlotBoundary / ACI 7)"],
        ["RAIN WATER / SEPTIC", "CYAN / GREEN (_RWH / _SepticTank)"],
    ]
    next_y = _add_table(
        msp, sb_x, next_y - 600,
        col_widths=[8600, 7000],
        row_height=900,
        rows=colour_rows,
        text_height=180,
    )

    # 7e. TITLE & SIGN-OFF BLOCK (Bottom-Right)
    _add_rect(msp, sb_x, 1400, sb_w, max(3500, next_y - 2000), "A-ANNO-TEXT", color=7)
    owner = model.metadata.get("owner_name") or "__________________________"
    eng = model.metadata.get("engineer_name") or "__________________________"
    msp.add_text(f"PROJECT: {model.project_name.upper()}", height=200, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sb_x + 300, 6200)})
    msp.add_text(f"PROFILE: {authority_profile} | SCALE: 1:100", height=180, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sb_x + 300, 5400)})
    msp.add_text(f"OWNER / POWER AGENT: {owner}", height=190, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sb_x + 300, 3800)})
    msp.add_text(f"%%UREGISTERED ENGINEER: {eng}", height=190, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (sb_x + 300, 2200)})

    stream = io.StringIO()
    doc.write(stream)
    return stream.getvalue().encode("utf-8")


def export_svg_bytes(model: BuildingModel, floor_level: int = 0) -> bytes:
    """Export the selected floor plan as a clean architectural SVG."""
    plot_xs = [p.x for p in model.plot.boundary_mm] or [0, 12000]
    plot_ys = [p.y for p in model.plot.boundary_mm] or [0, 18000]
    minx, maxx = min(plot_xs), max(plot_xs)
    miny, maxy = min(plot_ys), max(plot_ys)
    pad = 1500.0
    w_mm = (maxx - minx) + 2 * pad
    h_mm = (maxy - miny) + 2 * pad

    scale = 800.0 / max(1.0, w_mm)
    dwg = svgwrite.Drawing(size=(f"{w_mm * scale:.0f}px", f"{h_mm * scale:.0f}px"))

    def tx(x: float) -> float:
        return (x - minx + pad) * scale

    def ty(y: float) -> float:
        return (y - miny + pad) * scale

    # Plot
    if len(model.plot.boundary_mm) >= 3:
        dwg.add(
            dwg.polygon(
                [(tx(p.x), ty(p.y)) for p in model.plot.boundary_mm],
                fill="#f8fafc",
                stroke="#0d9488",
                stroke_width=2,
                stroke_dasharray="6,4",
            )
        )

    fl = next((f for f in model.building.floors if f.level == floor_level), model.building.floors[0])
    for r in fl.rooms:
        if len(r.polygon_mm) >= 3:
            dwg.add(
                dwg.polygon(
                    [(tx(p.x), ty(p.y)) for p in r.polygon_mm],
                    fill="#e2e8f0",
                    stroke="none",
                    opacity=0.65,
                )
            )
            cx = sum(p.x for p in r.polygon_mm) / len(r.polygon_mm)
            cy = sum(p.y for p in r.polygon_mm) / len(r.polygon_mm)
            dwg.add(dwg.text(r.name, insert=(tx(cx) - 20, ty(cy)), fill="#0f172a", font_size="11px"))

    for w in fl.walls:
        dwg.add(
            dwg.line(
                start=(tx(w.start.x), ty(w.start.y)),
                end=(tx(w.end.x), ty(w.end.y)),
                stroke="#0f172a",
                stroke_width=max(2, w.thickness_mm * scale),
            )
        )

    return dwg.tostring().encode("utf-8")


def export_png_bytes(model: BuildingModel, floor_level: int = 0) -> bytes:
    """Render a crisp 2D floor plan PNG via Pillow."""
    W, H = 1400, 1000
    img = Image.new("RGB", (W, H), "#ffffff")
    draw = ImageDraw.Draw(img)

    plot_xs = [p.x for p in model.plot.boundary_mm] or [0, 12000]
    plot_ys = [p.y for p in model.plot.boundary_mm] or [0, 18000]
    minx, maxx = min(plot_xs), max(plot_xs)
    miny, maxy = min(plot_ys), max(plot_ys)
    scale = min((W - 160) / max(1.0, maxx - minx), (H - 160) / max(1.0, maxy - miny))

    def pt(x: float, y: float):
        return (80 + (x - minx) * scale, 80 + (y - miny) * scale)

    if len(model.plot.boundary_mm) >= 3:
        draw.polygon([pt(p.x, p.y) for p in model.plot.boundary_mm], outline="#0d9488", width=3)

    fl = next((f for f in model.building.floors if f.level == floor_level), model.building.floors[0])
    for r in fl.rooms:
        if len(r.polygon_mm) >= 3:
            draw.polygon([pt(p.x, p.y) for p in r.polygon_mm], fill="#f1f5f9", outline="#94a3b8")
            cx = sum(p.x for p in r.polygon_mm) / len(r.polygon_mm)
            cy = sum(p.y for p in r.polygon_mm) / len(r.polygon_mm)
            draw.text(pt(cx - 500, cy), r.name, fill="#0f172a")

    for w in fl.walls:
        draw.line([pt(w.start.x, w.start.y), pt(w.end.x, w.end.y)], fill="#0f172a", width=max(2, int(w.thickness_mm * scale)))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def export_pdf_bytes(model: BuildingModel, sheet_size: SheetSize = "A3") -> bytes:
    """Generate a multi-section architectural PDF sheet (A4/A3/A2/A1) using ReportLab."""
    pagesize = SHEET_MAP.get(sheet_size, landscape(A3))
    pw, ph = pagesize
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=pagesize)

    # Outer border
    margin = 12 * rl_mm
    c.setStrokeColor(colors.HexColor("#0f172a"))
    c.setLineWidth(1.5)
    c.rect(margin, margin, pw - 2 * margin, ph - 2 * margin)

    # Title Block on right
    tb_w = 85 * rl_mm
    c.line(pw - margin - tb_w, margin, pw - margin - tb_w, ph - margin)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(pw - margin - tb_w + 5 * rl_mm, ph - margin - 12 * rl_mm, "VastuCAD")
    c.setFont("Helvetica", 8)
    c.drawString(pw - margin - tb_w + 5 * rl_mm, ph - margin - 17 * rl_mm, "Design Smart. Build Right.")
    c.drawString(pw - margin - tb_w + 5 * rl_mm, ph - margin - 25 * rl_mm, f"Project: {model.project_name[:28]}")
    c.drawString(pw - margin - tb_w + 5 * rl_mm, ph - margin - 30 * rl_mm, f"Location: {model.plot.location[:28]}")
    c.drawString(pw - margin - tb_w + 5 * rl_mm, ph - margin - 35 * rl_mm, f"Local Body: {model.plot.local_body.upper()}")
    c.drawString(pw - margin - tb_w + 5 * rl_mm, ph - margin - 40 * rl_mm, f"Sheet: {sheet_size} | Units: mm")

    # Metrics & Area Statement
    comp = validate_compliance(model)
    m = comp["metrics"]
    y_cursor = ph - margin - 55 * rl_mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(pw - margin - tb_w + 5 * rl_mm, y_cursor, "AREA STATEMENT")
    c.setFont("Helvetica", 8)
    for line in [
        f"Plot Area: {m['plot_area_sqm']} sq.m",
        f"Ground Coverage: {m['ground_footprint_sqm']} sq.m ({m['plot_coverage_pct']}%)",
        f"Total FSI Area: {m['total_fsi_area_sqm']} sq.m",
        f"Achieved FSI: {m['achieved_fsi']}",
        f"Building Height: {m['building_height_m']} m",
        f"Floors: {m['floor_count']}",
        f"Status: {comp['overall_status'][:32]}",
    ]:
        y_cursor -= 5 * rl_mm
        c.drawString(pw - margin - tb_w + 5 * rl_mm, y_cursor, line)

    y_cursor -= 10 * rl_mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(pw - margin - tb_w + 5 * rl_mm, y_cursor, "APPROVAL AUTHORITY (G.O. 180)")
    c.setFont("Helvetica", 7.5)
    y_cursor -= 5 * rl_mm
    c.drawString(pw - margin - tb_w + 5 * rl_mm, y_cursor, comp["approval_authority"]["authority"][:42])

    # Disclaimer
    c.setFont("Helvetica-Oblique", 6.5)
    c.drawString(pw - margin - tb_w + 5 * rl_mm, margin + 8 * rl_mm, "Requires Registered Architect/Engineer")
    c.drawString(pw - margin - tb_w + 5 * rl_mm, margin + 4 * rl_mm, "sign-off per TN CDBR 2019 Rule 8(5).")

    # Draw Floor Plan in main viewport
    draw_w = pw - 2 * margin - tb_w - 20 * rl_mm
    draw_h = ph - 2 * margin - 20 * rl_mm
    plot_xs = [p.x for p in model.plot.boundary_mm] or [0, 12000]
    plot_ys = [p.y for p in model.plot.boundary_mm] or [0, 18000]
    minx, maxx = min(plot_xs), max(plot_xs)
    miny, maxy = min(plot_ys), max(plot_ys)
    scale = min(draw_w / max(1.0, maxx - minx), draw_h / max(1.0, maxy - miny))
    ox = margin + 10 * rl_mm
    oy = margin + 10 * rl_mm

    def px(x: float) -> float:
        return ox + (x - minx) * scale

    def py(y: float) -> float:
        return oy + (maxy - y) * scale

    # Plot dashed
    c.setStrokeColor(colors.HexColor("#0d9488"))
    c.setDash(4, 3)
    if len(model.plot.boundary_mm) >= 3:
        p = c.beginPath()
        p.moveTo(px(model.plot.boundary_mm[0].x), py(model.plot.boundary_mm[0].y))
        for pt in model.plot.boundary_mm[1:]:
            p.lineTo(px(pt.x), py(pt.y))
        p.close()
        c.drawPath(p, stroke=1, fill=0)
    c.setDash()

    fl = model.building.floors[0]
    c.setStrokeColor(colors.HexColor("#0f172a"))
    for w in fl.walls:
        c.setLineWidth(max(1.0, w.thickness_mm * scale))
        c.line(px(w.start.x), py(w.start.y), px(w.end.x), py(w.end.y))

    c.setFont("Helvetica", 7)
    for r in fl.rooms:
        if r.polygon_mm:
            cx = sum(p.x for p in r.polygon_mm) / len(r.polygon_mm)
            cy = sum(p.y for p in r.polygon_mm) / len(r.polygon_mm)
            c.drawCentredString(px(cx), py(cy), f"{r.name} ({room_area_sqm(r):.1f} m2)")

    c.showPage()
    c.save()
    return buf.getvalue()


def export_glb_bytes(model: BuildingModel, binary: bool = True) -> bytes:
    """Generate a real 3D GLB/GLTF mesh from the canonical BuildingModel using trimesh."""
    scene = trimesh.Scene()

    for fl in model.building.floors:
        z_base = fl.elevation_mm / 1000.0
        for w in fl.walls:
            length_m = math.hypot(w.end.x - w.start.x, w.end.y - w.start.y) / 1000.0
            if length_m < 0.05:
                continue
            thick_m = w.thickness_mm / 1000.0
            height_m = w.height_mm / 1000.0
            box = trimesh.creation.box(extents=[length_m, height_m, thick_m])
            mx = ((w.start.x + w.end.x) / 2.0) / 1000.0
            mz = ((w.start.y + w.end.y) / 2.0) / 1000.0
            ang = math.atan2(w.end.y - w.start.y, w.end.x - w.start.x)
            rot = trimesh.transformations.rotation_matrix(-ang, [0, 1, 0])
            trans = trimesh.transformations.translation_matrix([mx, z_base + height_m / 2.0, mz])
            box.apply_transform(trans @ rot)
            scene.add_geometry(box, node_name=w.id)

        for s in fl.slabs:
            if len(s.polygon_mm) >= 3:
                xs = [p.x / 1000.0 for p in s.polygon_mm]
                zs = [p.y / 1000.0 for p in s.polygon_mm]
                sw = max(0.2, max(xs) - min(xs))
                sd = max(0.2, max(zs) - min(zs))
                st = s.thickness_mm / 1000.0
                slab_box = trimesh.creation.box(extents=[sw, st, sd])
                slab_box.apply_translation([(min(xs) + max(xs)) / 2.0, z_base - st / 2.0, (min(zs) + max(zs)) / 2.0])
                scene.add_geometry(slab_box, node_name=s.id)

    if len(scene.geometry) == 0:
        scene.add_geometry(trimesh.creation.box(extents=[1.0, 0.2, 1.0]), node_name="empty_placeholder")

    file_type = "glb" if binary else "gltf"
    data = scene.export(file_type=file_type)
    if isinstance(data, str):
        return data.encode("utf-8")
    if isinstance(data, dict):
        return json.dumps(data).encode("utf-8")
    return data


def generate_approval_checklist(model: BuildingModel) -> Dict[str, Any]:
    """Generate Tamil Nadu Planning Permission / Building Permit preparation checklist."""
    comp = validate_compliance(model)
    m = comp["metrics"]
    height_m = m["building_height_m"]
    is_hr = height_m > 19.50

    docs = [
        {"item": "Form-A / Form-B Application (TN CDBR 2019 Rule 6(7)-(8))", "required": True},
        {"item": "Form-C Undertaking by Owner & Registered Professionals (Rule 6(9))", "required": True},
        {"item": "Proof of Ownership (Sale Deed, Patta, TSLR / FMB Sketch)", "required": True},
        {"item": "Key Plan (1:10,000), Topo Plan (1:5,000, 500m radius), Site Plan (1:500)", "required": True},
        {"item": "Building Plan, Sections, Elevations & Terrace Drainage Plan (1:100)", "required": True},
        {"item": "Rainwater Harvesting Details (Rule 63 / Annexure XXII)", "required": True},
        {"item": "Structural Design Basis Report (Form 1) & Soil Test Report", "required": height_m > 12.0},
        {"item": "Directorate of Fire & Rescue Services (DF&RS) NOC", "required": is_hr or model.building.occupancy_category in ("assembly", "hospital")},
        {"item": "Registered Quality Auditor (RQA) Undertaking (Rule 51(7))", "required": is_hr},
        {"item": "Accessibility Compliance Verification (Rule 43 & G.O. 194)", "required": m["plot_area_sqm"] > 2000 or model.building.occupancy_category != "residential"},
    ]
    return {
        "project_name": model.project_name,
        "approval_authority": comp["approval_authority"],
        "compliance_status": comp["overall_status"],
        "checklist": docs,
        "disclaimer": comp["disclaimer"],
    }
