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


def export_dxf_bytes(model: BuildingModel, authority_profile: str = "TN_CMDA_DTCP") -> bytes:
    """Generate a valid, editable DXF file using ezdxf with CAD layers, north arrow, setbacks, and title block."""
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()

    # Standard architectural layers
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
    ]
    for lname, col in layers:
        if lname not in doc.layers:
            doc.layers.add(lname, color=col)

    # Plot boundary
    if len(model.plot.boundary_mm) >= 3:
        pts = [(p.x, -p.y) for p in model.plot.boundary_mm]
        pts.append(pts[0])
        msp.add_lwpolyline(pts, dxfattribs={"layer": "C-PLOT"})

    # Floors (offset horizontally if multiple floors so each floor plan is clear in DXF)
    plot_xs = [p.x for p in model.plot.boundary_mm] or [0, 12000]
    plot_ys = [p.y for p in model.plot.boundary_mm] or [0, 18000]
    plot_w = max(plot_xs) - min(plot_xs)
    plot_h = max(plot_ys) - min(plot_ys)

    for idx, fl in enumerate(model.building.floors):
        x_off = idx * (plot_w + 5000.0)
        msp.add_text(
            f"{fl.name} (Level {fl.level})",
            height=350,
            dxfattribs={"layer": "A-ANNO-TEXT", "insert": (x_off, 1000)},
        )

        for w in fl.walls:
            msp.add_line(
                (w.start.x + x_off, -w.start.y),
                (w.end.x + x_off, -w.end.y),
                dxfattribs={"layer": w.layer or "A-WALL"},
            )

        for r in fl.rooms:
            if len(r.polygon_mm) >= 3:
                rpts = [(p.x + x_off, -p.y) for p in r.polygon_mm]
                rpts.append(rpts[0])
                msp.add_lwpolyline(rpts, dxfattribs={"layer": "A-AREA"})
                cx = sum(p.x for p in r.polygon_mm) / len(r.polygon_mm) + x_off
                cy = -sum(p.y for p in r.polygon_mm) / len(r.polygon_mm)
                area = room_area_sqm(r)
                msp.add_text(
                    f"{r.name} ({area:.1f} sq.m)",
                    height=180,
                    dxfattribs={"layer": "A-ANNO-TEXT", "insert": (cx - 600, cy)},
                )

        for c in fl.columns:
            hw, hd = c.width_mm / 2.0, c.depth_mm / 2.0
            cx, cy = c.position.x + x_off, -c.position.y
            msp.add_lwpolyline(
                [(cx - hw, cy - hd), (cx + hw, cy - hd), (cx + hw, cy + hd), (cx - hw, cy + hd), (cx - hw, cy - hd)],
                dxfattribs={"layer": "S-COLS"},
            )

        for st in fl.stairs:
            sx, sy = st.position.x + x_off, -st.position.y
            msp.add_lwpolyline(
                [(sx, sy), (sx + st.width_mm, sy), (sx + st.width_mm, sy - st.length_mm), (sx, sy - st.length_mm), (sx, sy)],
                dxfattribs={"layer": "A-STRS"},
            )

    # North Arrow & Title Block
    nx, ny = -2000.0, -2000.0
    msp.add_line((nx, ny), (nx, ny + 1500), dxfattribs={"layer": "A-ANNO-TEXT"})
    msp.add_text("N", height=350, dxfattribs={"layer": "A-ANNO-TEXT", "insert": (nx - 120, ny + 1650)})

    # Title block metadata text
    metrics = building_metrics(model)
    tb_y = -(plot_h + 2500.0)
    msp.add_text(
        f"VastuCAD | {model.project_name} | Profile: {authority_profile} | Plot: {metrics['plot_area_sqm']} sq.m | FSI: {metrics['achieved_fsi']}",
        height=250,
        dxfattribs={"layer": "A-ANNO-TEXT", "insert": (0, tb_y)},
    )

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
