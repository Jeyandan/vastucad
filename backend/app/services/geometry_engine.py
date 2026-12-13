"""Computational Geometry Engine using Shapely.

All coordinates are in millimetres (mm).
Provides:
- Plot polygon validity & area calculation
- Wall connectivity & intersection detection
- Host-wall opening (door/window) validation & auto-clamping
- Room boundary reconstruction & area/width calculations
- Building footprint / coverage / FSI / total height calculations
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

from app.models.geometry import (
    BuildingModel,
    Door,
    Floor,
    Point2D,
    Room,
    Wall,
    Window,
    new_id,
)


def polygon_from_points(pts: List[Point2D]) -> Optional[Polygon]:
    if len(pts) < 3:
        return None
    coords = [(p.x, p.y) for p in pts]
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    poly = Polygon(coords)
    return poly


def wall_length_mm(wall: Wall) -> float:
    return math.hypot(wall.end.x - wall.start.x, wall.end.y - wall.start.y)


def wall_angle_deg(wall: Wall) -> float:
    return math.degrees(math.atan2(wall.end.y - wall.start.y, wall.end.x - wall.start.x))


def room_area_sqm(room: Room) -> float:
    poly = polygon_from_points(room.polygon_mm)
    if poly is None or not poly.is_valid:
        return 0.0
    return poly.area / 1_000_000.0


def room_dimensions_m(room: Room) -> Tuple[float, float]:
    """Return (min_width_m, max_length_m) from oriented or axis-aligned bounding box."""
    poly = polygon_from_points(room.polygon_mm)
    if poly is None or not poly.is_valid or poly.area <= 0:
        return (0.0, 0.0)
    mrr = poly.minimum_rotated_rectangle
    coords = list(mrr.exterior.coords)
    if len(coords) < 4:
        minx, miny, maxx, maxy = poly.bounds
        w = (maxx - minx) / 1000.0
        h = (maxy - miny) / 1000.0
        return (min(w, h), max(w, h))
    e1 = math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1]) / 1000.0
    e2 = math.hypot(coords[2][0] - coords[1][0], coords[2][1] - coords[1][1]) / 1000.0
    return (min(e1, e2), max(e1, e2))


def plot_area_sqm(model: BuildingModel) -> float:
    poly = polygon_from_points(model.plot.boundary_mm)
    if poly is None or not poly.is_valid:
        return 0.0
    return poly.area / 1_000_000.0


def plot_dimensions_m(model: BuildingModel) -> Tuple[float, float]:
    poly = polygon_from_points(model.plot.boundary_mm)
    if poly is None or not poly.is_valid:
        return (0.0, 0.0)
    minx, miny, maxx, maxy = poly.bounds
    return ((maxx - minx) / 1000.0, (maxy - miny) / 1000.0)


def floor_covered_area_sqm(floor: Floor) -> float:
    """Compute covered area of a floor from rooms or slabs or exterior wall envelope."""
    if floor.slabs:
        polys = [polygon_from_points(s.polygon_mm) for s in floor.slabs]
        valid = [p for p in polys if p is not None and p.is_valid]
        if valid:
            return unary_union(valid).area / 1_000_000.0
    if floor.rooms:
        polys = [polygon_from_points(r.polygon_mm) for r in floor.rooms]
        valid = [p for p in polys if p is not None and p.is_valid]
        if valid:
            return unary_union(valid).area / 1_000_000.0
    if floor.walls:
        lines = [
            LineString([(w.start.x, w.start.y), (w.end.x, w.end.y)]).buffer(w.thickness_mm / 2.0)
            for w in floor.walls
            if wall_length_mm(w) > 1
        ]
        if lines:
            u = unary_union(lines)
            return u.area / 1_000_000.0
    return 0.0


def building_metrics(model: BuildingModel) -> Dict[str, Any]:
    """Compute canonical building metrics for compliance & UI display."""
    p_area = plot_area_sqm(model)
    p_w, p_d = plot_dimensions_m(model)

    total_fsi_area = 0.0
    ground_footprint = 0.0
    total_height_mm = 0.0

    for fl in model.building.floors:
        fl_area = floor_covered_area_sqm(fl)
        if fl.level == 0:
            ground_footprint = fl_area
        if not fl.is_stilt and not fl.is_basement:
            total_fsi_area += fl_area
        if fl.level >= 0:
            total_height_mm += fl.floor_to_floor_height_mm

    building_height_m = (model.building.plinth_height_mm + total_height_mm) / 1000.0
    achieved_fsi = (total_fsi_area / p_area) if p_area > 0 else 0.0
    plot_coverage_pct = (ground_footprint / p_area * 100.0) if p_area > 0 else 0.0

    # Setbacks: measure distance from plot bounding box to building bounding box
    plot_poly = polygon_from_points(model.plot.boundary_mm)
    setbacks_m = {"front": None, "rear": None, "left": None, "right": None}
    if plot_poly is not None and plot_poly.is_valid:
        pminx, pminy, pmaxx, pmaxy = plot_poly.bounds
        b_polys = []
        for fl in model.building.floors:
            for r in fl.rooms:
                rp = polygon_from_points(r.polygon_mm)
                if rp is not None and rp.is_valid:
                    b_polys.append(rp)
            for w in fl.walls:
                if wall_length_mm(w) > 1:
                    b_polys.append(
                        LineString([(w.start.x, w.start.y), (w.end.x, w.end.y)]).buffer(w.thickness_mm / 2.0)
                    )
        if b_polys:
            bu = unary_union(b_polys)
            bminx, bminy, bmaxx, bmaxy = bu.bounds
            # Assume road_direction determines which edge is front
            left_m = max(0.0, (bminx - pminx) / 1000.0)
            right_m = max(0.0, (pmaxx - bmaxx) / 1000.0)
            bottom_m = max(0.0, (bminy - pminy) / 1000.0)
            top_m = max(0.0, (pmaxy - bmaxy) / 1000.0)
            rd = model.plot.road_direction
            if rd in ("S", "SE", "SW"):
                setbacks_m = {"front": bottom_m, "rear": top_m, "left": left_m, "right": right_m}
            elif rd in ("E",):
                setbacks_m = {"front": right_m, "rear": left_m, "left": top_m, "right": bottom_m}
            elif rd in ("W",):
                setbacks_m = {"front": left_m, "rear": right_m, "left": bottom_m, "right": top_m}
            else:  # N, NE, NW -> top or y=0 depending on convention; in CAD y=0 is top (North) or bottom.
                # In our CAD canvas: y=0 is top (North), y increases Southward.
                setbacks_m = {"front": bottom_m if rd == "S" else top_m, "rear": top_m if rd == "S" else bottom_m, "left": left_m, "right": right_m}

    return {
        "plot_area_sqm": round(p_area, 2),
        "plot_width_m": round(p_w, 2),
        "plot_depth_m": round(p_d, 2),
        "ground_footprint_sqm": round(ground_footprint, 2),
        "total_fsi_area_sqm": round(total_fsi_area, 2),
        "achieved_fsi": round(achieved_fsi, 3),
        "plot_coverage_pct": round(plot_coverage_pct, 2),
        "building_height_m": round(building_height_m, 2),
        "floor_count": len([f for f in model.building.floors if not f.is_basement]),
        "setbacks_m": {k: (round(v, 2) if v is not None else None) for k, v in setbacks_m.items()},
    }


def validate_geometry(model: BuildingModel) -> Dict[str, Any]:
    """Run deterministic geometric validity checks on the BuildingModel."""
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    plot_poly = polygon_from_points(model.plot.boundary_mm)
    if plot_poly is None or not plot_poly.is_valid or plot_poly.area <= 0:
        errors.append({
            "code": "INVALID_PLOT_POLYGON",
            "message": "Plot boundary polygon is invalid or self-intersecting.",
            "object_id": model.plot.id,
        })

    for fl in model.building.floors:
        wall_map = {w.id: w for w in fl.walls}

        # Check zero-length walls & intersections
        wall_lines: List[Tuple[str, LineString]] = []
        for w in fl.walls:
            length = wall_length_mm(w)
            if length < 50.0:
                warnings.append({
                    "code": "SHORT_WALL",
                    "message": f"Wall {w.id} is shorter than 50mm ({length:.1f}mm).",
                    "object_id": w.id,
                    "floor": fl.level,
                })
            else:
                wall_lines.append((w.id, LineString([(w.start.x, w.start.y), (w.end.x, w.end.y)])))

        # Check crossing walls (interior X-crossings without split)
        for i in range(len(wall_lines)):
            id1, l1 = wall_lines[i]
            for j in range(i + 1, len(wall_lines)):
                id2, l2 = wall_lines[j]
                if l1.crosses(l2):
                    warnings.append({
                        "code": "CROSSING_WALLS",
                        "message": f"Walls {id1} and {id2} cross without a shared junction node.",
                        "object_id": id1,
                        "floor": fl.level,
                    })

        # Validate Doors on host walls
        for d in fl.doors:
            if d.wall_id not in wall_map:
                errors.append({
                    "code": "ORPHAN_DOOR",
                    "message": f"Door {d.id} references missing wall {d.wall_id}.",
                    "object_id": d.id,
                    "floor": fl.level,
                })
                continue
            wlen = wall_length_mm(wall_map[d.wall_id])
            if d.offset_mm - d.width_mm / 2.0 < -1.0 or d.offset_mm + d.width_mm / 2.0 > wlen + 1.0:
                errors.append({
                    "code": "DOOR_OUTSIDE_WALL",
                    "message": f"Door {d.id} extends beyond host wall {d.wall_id} (length {wlen:.0f}mm).",
                    "object_id": d.id,
                    "floor": fl.level,
                })

        # Validate Windows on host walls
        for win in fl.windows:
            if win.wall_id not in wall_map:
                errors.append({
                    "code": "ORPHAN_WINDOW",
                    "message": f"Window {win.id} references missing wall {win.wall_id}.",
                    "object_id": win.id,
                    "floor": fl.level,
                })
                continue
            wlen = wall_length_mm(wall_map[win.wall_id])
            if win.offset_mm - win.width_mm / 2.0 < -1.0 or win.offset_mm + win.width_mm / 2.0 > wlen + 1.0:
                errors.append({
                    "code": "WINDOW_OUTSIDE_WALL",
                    "message": f"Window {win.id} extends beyond host wall {win.wall_id} (length {wlen:.0f}mm).",
                    "object_id": win.id,
                    "floor": fl.level,
                })

        # Validate Rooms: polygon validity, overlaps, and plot containment
        room_polys: List[Tuple[Room, Polygon]] = []
        for r in fl.rooms:
            rp = polygon_from_points(r.polygon_mm)
            if rp is None or not rp.is_valid or rp.area <= 0:
                errors.append({
                    "code": "INVALID_ROOM_POLYGON",
                    "message": f"Room '{r.name}' ({r.id}) has an invalid polygon.",
                    "object_id": r.id,
                    "floor": fl.level,
                })
                continue
            room_polys.append((r, rp))
            if plot_poly is not None and plot_poly.is_valid:
                if not plot_poly.buffer(5.0).contains(rp):
                    errors.append({
                        "code": "ROOM_OUTSIDE_PLOT",
                        "message": f"Room '{r.name}' extends outside plot boundary.",
                        "object_id": r.id,
                        "floor": fl.level,
                    })

        for i in range(len(room_polys)):
            r1, p1 = room_polys[i]
            for j in range(i + 1, len(room_polys)):
                r2, p2 = room_polys[j]
                inter = p1.intersection(p2)
                if inter.area > 5000.0:  # > 0.005 sq.m overlap
                    errors.append({
                        "code": "OVERLAPPING_ROOMS",
                        "message": f"Rooms '{r1.name}' and '{r2.name}' overlap by {inter.area / 1_000_000.0:.2f} sq.m.",
                        "object_id": r1.id,
                        "floor": fl.level,
                    })

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": building_metrics(model),
    }


def reconstruct_rooms_from_walls(walls: List[Wall]) -> List[Room]:
    """Reconstruct closed room polygons from wall centerlines using Shapely polygonize."""
    lines = [
        LineString([(round(w.start.x, 1), round(w.start.y, 1)), (round(w.end.x, 1), round(w.end.y, 1))])
        for w in walls
        if wall_length_mm(w) > 50.0
    ]
    if not lines:
        return []
    noded = unary_union(lines)
    polys = list(polygonize(noded))
    rooms: List[Room] = []
    for idx, poly in enumerate(polys):
        if poly.area < 500_000.0:  # ignore tiny slivers < 0.5 sq.m
            continue
        pts = [Point2D(x=float(x), y=float(y)) for x, y in list(poly.exterior.coords)[:-1]]
        rooms.append(
            Room(
                id=new_id("room"),
                name=f"Room {idx + 1}",
                room_type="living" if idx == 0 else "bedroom",
                polygon_mm=pts,
            )
        )
    return rooms
