"""Intelligent Architectural Plan Generator using OR-Tools CP-SAT + Shapely.

Generates 3 to 5 feasible architectural layout alternatives in canonical BuildingModel
format (millimetres, stable IDs) with real walls, doors, windows, stairs, columns, slabs,
and roofs. Explains infeasible requirements clearly instead of forcing invalid layouts.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple
from ortools.sat.python import cp_model
from shapely.geometry import Polygon

from app.core.units import LengthUnit, to_mm
from app.models.geometry import (
    BuildingMetadata,
    BuildingModel,
    BuildingType,
    Column,
    Direction,
    Door,
    Floor,
    FurnitureObject,
    LandUseZone,
    LocalBodyType,
    OccupancyCategory,
    PlotMetadata,
    Point2D,
    Roof,
    Room,
    Slab,
    Staircase,
    Wall,
    Window,
    new_id,
)
from app.services.compliance_engine import validate_compliance
from app.services.vastu_engine import evaluate_vastu


def _occupancy_for_building_type(btype: BuildingType) -> OccupancyCategory:
    mapping: Dict[str, OccupancyCategory] = {
        "residential_house": "residential",
        "villa": "residential",
        "apartment": "residential",
        "commercial": "commercial",
        "office": "commercial",
        "shopping_complex": "commercial",
        "hotel": "commercial",
        "factory": "industrial_green_orange",
        "warehouse": "industrial_green_orange",
        "industrial": "industrial_green_orange",
        "school": "institutional",
        "college": "institutional",
        "hospital": "hospital",
        "public_building": "assembly",
        "mixed_use": "mixed",
    }
    return mapping.get(btype, "residential")


def _default_rooms_for_request(
    building_type: BuildingType,
    bedrooms: int,
    bathrooms: int,
    include_pooja: bool = True,
    include_dining: bool = True,
    custom_rooms: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    if custom_rooms:
        return custom_rooms

    if building_type in ("residential_house", "villa", "apartment"):
        rooms: List[Dict[str, Any]] = [
            {"name": "Living Hall", "name_ta": "வரவேற்பறை", "type": "living", "min_w_mm": 3600, "min_h_mm": 4200, "pref_zone": "NE", "habitable": True},
            {"name": "Kitchen", "name_ta": "சமையலறை", "type": "kitchen", "min_w_mm": 2400, "min_h_mm": 2700, "pref_zone": "SE", "habitable": False},
        ]
        if include_dining:
            rooms.append({"name": "Dining", "name_ta": "உணவருந்தும் அறை", "type": "dining", "min_w_mm": 2700, "min_h_mm": 3000, "pref_zone": "W", "habitable": True})
        if include_pooja:
            rooms.append({"name": "Pooja Room", "name_ta": "பூஜை அறை", "type": "pooja", "min_w_mm": 1500, "min_h_mm": 1800, "pref_zone": "NE", "habitable": False})
        for i in range(max(1, bedrooms)):
            is_master = i == 0
            rooms.append({
                "name": "Master Bedroom" if is_master else f"Bedroom {i + 1}",
                "name_ta": "முதன்மை படுக்கையறை" if is_master else f"படுக்கையறை {i + 1}",
                "type": "master_bedroom" if is_master else "bedroom",
                "min_w_mm": 3300 if is_master else 3000,
                "min_h_mm": 3600 if is_master else 3000,
                "pref_zone": "SW" if is_master else ("NW" if i == 1 else "S"),
                "habitable": True,
            })
        for i in range(max(1, bathrooms)):
            rooms.append({
                "name": f"Bath & WC {i + 1}",
                "name_ta": f"குளியலறை {i + 1}",
                "type": "bathroom",
                "min_w_mm": 1500,
                "min_h_mm": 2100,
                "pref_zone": "NW",
                "habitable": False,
            })
        return rooms

    if building_type in ("office", "commercial", "shopping_complex"):
        return [
            {"name": "Reception & Lobby", "name_ta": "வரவேற்பு", "type": "living", "min_w_mm": 4000, "min_h_mm": 4000, "pref_zone": "NE", "habitable": True},
            {"name": "Main Work Hall", "name_ta": "அலுவலக கூடம்", "type": "office", "min_w_mm": 5000, "min_h_mm": 6000, "pref_zone": "N", "habitable": True},
            {"name": "Manager Cabin", "name_ta": "மேலாளர் அறை", "type": "office", "min_w_mm": 3000, "min_h_mm": 3600, "pref_zone": "SW", "habitable": True},
            {"name": "Pantry", "name_ta": "சமையல் அறை", "type": "kitchen", "min_w_mm": 2100, "min_h_mm": 2400, "pref_zone": "SE", "habitable": False},
            {"name": "Restroom", "name_ta": "கழிவறை", "type": "bathroom", "min_w_mm": 1800, "min_h_mm": 2400, "pref_zone": "NW", "habitable": False},
        ]

    if building_type in ("factory", "warehouse", "industrial"):
        return [
            {"name": "Production / Warehouse Bay", "name_ta": "உற்பத்தி கூடம்", "type": "factory_floor", "min_w_mm": 6000, "min_h_mm": 8000, "pref_zone": "SW", "habitable": True},
            {"name": "Site Office", "name_ta": "அலுவலகம்", "type": "office", "min_w_mm": 3000, "min_h_mm": 3600, "pref_zone": "NE", "habitable": True},
            {"name": "Worker Restroom", "name_ta": "தொழிலாளர் கழிவறை", "type": "bathroom", "min_w_mm": 2400, "min_h_mm": 2400, "pref_zone": "NW", "habitable": False},
        ]

    if building_type in ("school", "college"):
        return [
            {"name": "Classroom 1", "name_ta": "வகுப்பறை 1", "type": "classroom", "min_w_mm": 6000, "min_h_mm": 6000, "pref_zone": "N", "habitable": True},
            {"name": "Classroom 2", "name_ta": "வகுப்பறை 2", "type": "classroom", "min_w_mm": 6000, "min_h_mm": 6000, "pref_zone": "E", "habitable": True},
            {"name": "Principal / Staff Room", "name_ta": "ஆசிரியர் அறை", "type": "office", "min_w_mm": 3600, "min_h_mm": 4000, "pref_zone": "SW", "habitable": True},
            {"name": "Student Restroom", "name_ta": "கழிவறை", "type": "bathroom", "min_w_mm": 2400, "min_h_mm": 3000, "pref_zone": "NW", "habitable": False},
        ]

    if building_type == "hospital":
        return [
            {"name": "Reception & Waiting", "name_ta": "வரவேற்பு", "type": "living", "min_w_mm": 4000, "min_h_mm": 4500, "pref_zone": "NE", "habitable": True},
            {"name": "Consultation Room", "name_ta": "மருத்துவ ஆலோசனை அறை", "type": "office", "min_w_mm": 3600, "min_h_mm": 3600, "pref_zone": "N", "habitable": True},
            {"name": "General Ward", "name_ta": "நோயாளி பிரிவு", "type": "ward", "min_w_mm": 5000, "min_h_mm": 6000, "pref_zone": "SW", "habitable": True},
            {"name": "Accessible Restroom", "name_ta": "கழிவறை", "type": "bathroom", "min_w_mm": 2000, "min_h_mm": 2200, "pref_zone": "NW", "habitable": False},
        ]

    return [
        {"name": "Main Hall", "name_ta": "முதன்மை கூடம்", "type": "living", "min_w_mm": 4500, "min_h_mm": 5000, "pref_zone": "N", "habitable": True},
        {"name": "Utility / Office", "name_ta": "அலுவலகம்", "type": "office", "min_w_mm": 3000, "min_h_mm": 3600, "pref_zone": "SW", "habitable": True},
        {"name": "Restroom", "name_ta": "கழிவறை", "type": "bathroom", "min_w_mm": 1800, "min_h_mm": 2400, "pref_zone": "NW", "habitable": False},
    ]


def _compute_required_setbacks_mm(
    road_width_mm: float,
    floors_count: int,
    occupancy: OccupancyCategory,
    is_cba: bool,
    is_ews: bool,
) -> Tuple[float, float, float, float]:
    """Return (front_mm, rear_mm, left_mm, right_mm) per TN CDBR 2019 + G.O. 194."""
    if is_cba or is_ews:
        return (1500.0 if is_cba else 1000.0, 0.0, 0.0, 0.0)

    road_m = road_width_mm / 1000.0
    est_height_m = 0.45 + floors_count * 3.0

    if est_height_m > 19.5:
        return (7000.0, 7000.0, 7000.0, 7000.0)
    if occupancy in ("institutional", "hospital", "assembly"):
        return (6000.0, 6000.0, 6000.0, 6000.0)
    if occupancy == "industrial_red":
        return (6000.0, 6000.0, 6000.0, 6000.0)
    if occupancy == "industrial_green_orange":
        return (6000.0, 2000.0, 3000.0, 3000.0)

    if road_m <= 9.0:
        fsb = 1500.0
    elif road_m <= 18.0:
        fsb = 3000.0
    elif road_m <= 30.5:
        fsb = 4500.0
    else:
        fsb = 6000.0

    if est_height_m <= 7.0:
        ssb, rsb = 1000.0, 0.0
    elif est_height_m <= 12.0:
        ssb, rsb = 1500.0, 1500.0
    elif est_height_m <= 16.0:
        ssb, rsb = 2500.0, 2500.0
    else:
        ssb, rsb = 3000.0, 3000.0

    return (fsb, rsb, ssb, ssb)


def _solve_floor_layout_cpsat(
    env_w_mm: float,
    env_h_mm: float,
    rooms_spec: List[Dict[str, Any]],
    variant_idx: int,
    vastu_weight: int,
) -> Optional[List[Dict[str, Any]]]:
    """Pack rooms inside (env_w_mm x env_h_mm) using OR-Tools CP-SAT with 100mm grid."""
    GRID = 100  # 100mm = 10cm
    W = int(env_w_mm // GRID)
    H = int(env_h_mm // GRID)
    if W < 24 or H < 24:
        return None

    model = cp_model.CpModel()
    n = len(rooms_spec)
    x_vars, y_vars, dx_vars, dy_vars = [], [], [], []
    x_intervals, y_intervals = [], []

    # Scale up slightly if space allows
    total_min_area = sum((r["min_w_mm"] // GRID) * (r["min_h_mm"] // GRID) for r in rooms_spec)
    if total_min_area > W * H:
        return None

    for i, r in enumerate(rooms_spec):
        min_w = max(12, int(math.ceil(r["min_w_mm"] / GRID)))
        min_h = max(12, int(math.ceil(r["min_h_mm"] / GRID)))
        max_w = min(W, int(min_w * 1.8) + (variant_idx * 3))
        max_h = min(H, int(min_h * 1.8) + ((3 - variant_idx) * 3))
        if min_w > W or min_h > H:
            return None

        dx = model.NewIntVar(min_w, max(min_w, max_w), f"dx_{i}")
        dy = model.NewIntVar(min_h, max(min_h, max_h), f"dy_{i}")
        x = model.NewIntVar(0, W - min_w, f"x_{i}")
        y = model.NewIntVar(0, H - min_h, f"y_{i}")
        x_end = model.NewIntVar(min_w, W, f"xe_{i}")
        y_end = model.NewIntVar(min_h, H, f"ye_{i}")

        model.Add(x + dx == x_end)
        model.Add(y + dy == y_end)

        xi = model.NewIntervalVar(x, dx, x_end, f"xi_{i}")
        yi = model.NewIntervalVar(y, dy, y_end, f"yi_{i}")

        x_vars.append(x)
        y_vars.append(y)
        dx_vars.append(dx)
        dy_vars.append(dy)
        x_intervals.append(xi)
        y_intervals.append(yi)

    model.AddNoOverlap2D(x_intervals, y_intervals)

    # Objective: maximize utilized area + Vastu zone alignment + variant diversification
    obj_terms = []
    for i, r in enumerate(rooms_spec):
        # Reward larger rooms up to a point
        obj_terms.append(dx_vars[i] * 2 + dy_vars[i] * 2)

        # Vastu directional pull (top=-Y is North, right=+X is East)
        zone = r.get("pref_zone", "N")
        if vastu_weight > 0:
            if "E" in zone:
                obj_terms.append(x_vars[i] * vastu_weight)
            elif "W" in zone:
                obj_terms.append((W - x_vars[i]) * vastu_weight)
            if "S" in zone:
                obj_terms.append(y_vars[i] * vastu_weight)
            elif "N" in zone:
                obj_terms.append((H - y_vars[i]) * vastu_weight)

        # Variant perturbation so each of the 3-5 alternatives explores distinct layouts
        if variant_idx == 1:
            obj_terms.append((x_vars[i] if i % 2 == 0 else -x_vars[i]) * 2)
        elif variant_idx == 2:
            obj_terms.append((y_vars[i] if i % 2 == 0 else -y_vars[i]) * 2)
        elif variant_idx == 3:
            obj_terms.append((W - x_vars[i]) * 3)

    model.Maximize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2.0
    solver.parameters.random_seed = 42 + variant_idx * 17
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    placed = []
    for i, r in enumerate(rooms_spec):
        placed.append({
            **r,
            "x_mm": solver.Value(x_vars[i]) * GRID,
            "y_mm": solver.Value(y_vars[i]) * GRID,
            "w_mm": solver.Value(dx_vars[i]) * GRID,
            "h_mm": solver.Value(dy_vars[i]) * GRID,
        })
    return placed


def _starter_furniture_for_room(room: Room) -> List[FurnitureObject]:
    xs = [p.x for p in room.polygon_mm]
    ys = [p.y for p in room.polygon_mm]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    rw = max(xs) - min(xs)
    rd = max(ys) - min(ys)
    rt = room.room_type.lower()
    items: List[FurnitureObject] = []

    if rt in ("bedroom", "master_bedroom") and rw >= 2400 and rd >= 2400:
        items.append(
            FurnitureObject(
                id=new_id("furn"),
                catalog_id="bed_queen",
                name="Queen Bed",
                name_ta="இரட்டை கட்டில்",
                category="bedroom",
                mount_type="floor",
                host_id=room.id,
                position_mm=Point2D(x=cx, y=cy),
                width_mm=min(1650.0, rw * 0.65),
                depth_mm=min(2100.0, rd * 0.65),
                height_mm=950.0,
                color="#78350f",
                secondary_color="#f1f5f9",
            )
        )
    elif rt == "living" and rw >= 2800 and rd >= 2800:
        items.append(
            FurnitureObject(
                id=new_id("furn"),
                catalog_id="sofa_3seat",
                name="3-Seater Sofa",
                name_ta="சோபா",
                category="seating",
                mount_type="floor",
                host_id=room.id,
                position_mm=Point2D(x=cx, y=cy),
                width_mm=min(2100.0, rw * 0.65),
                depth_mm=900.0,
                height_mm=850.0,
                color="#334155",
                secondary_color="#94a3b8",
            )
        )
    elif rt == "kitchen" and rw >= 1800 and rd >= 1800:
        items.append(
            FurnitureObject(
                id=new_id("furn"),
                catalog_id="kitchen_cabinet",
                name="Kitchen Cabinets",
                name_ta="சமையலறை அலமாரி",
                category="kitchen",
                mount_type="floor",
                host_id=room.id,
                position_mm=Point2D(x=cx, y=min(ys) + 400.0),
                width_mm=min(2000.0, rw * 0.75),
                depth_mm=650.0,
                height_mm=850.0,
                color="#475569",
                secondary_color="#e2e8f0",
            )
        )
    elif rt in ("bathroom", "wc") and rw >= 1200 and rd >= 1200:
        items.append(
            FurnitureObject(
                id=new_id("furn"),
                catalog_id="toilet_wc",
                name="Water Closet (WC)",
                name_ta="கழிவறை",
                category="bathroom",
                mount_type="floor",
                host_id=room.id,
                position_mm=Point2D(x=cx, y=cy),
                width_mm=450.0,
                depth_mm=700.0,
                height_mm=750.0,
                color="#ffffff",
                secondary_color="#cbd5e1",
            )
        )
    elif rt == "office" and rw >= 2400 and rd >= 2400:
        items.append(
            FurnitureObject(
                id=new_id("furn"),
                catalog_id="office_desk",
                name="Office Desk",
                name_ta="அலுவலக மேசை",
                category="office",
                mount_type="floor",
                host_id=room.id,
                position_mm=Point2D(x=cx, y=cy),
                width_mm=1500.0,
                depth_mm=750.0,
                height_mm=750.0,
                color="#78350f",
                secondary_color="#334155",
            )
        )
    return items


def _build_walls_and_openings(
    placed_rooms: List[Dict[str, Any]],
    origin_x_mm: float,
    origin_y_mm: float,
    env_w_mm: float,
    env_h_mm: float,
) -> Tuple[List[Room], List[Wall], List[Door], List[Window], List[Column]]:
    rooms: List[Room] = []
    edge_map: Dict[Tuple[float, float, float, float], Wall] = {}

    for pr in placed_rooms:
        x1 = origin_x_mm + pr["x_mm"]
        y1 = origin_y_mm + pr["y_mm"]
        x2 = x1 + pr["w_mm"]
        y2 = y1 + pr["h_mm"]
        pts = [
            Point2D(x=x1, y=y1),
            Point2D(x=x2, y=y1),
            Point2D(x=x2, y=y2),
            Point2D(x=x1, y=y2),
        ]
        rooms.append(
            Room(
                id=new_id("room"),
                name=pr["name"],
                name_ta=pr.get("name_ta"),
                room_type=pr["type"],
                polygon_mm=pts,
                is_habitable=pr.get("habitable", True),
            )
        )

        edges = [
            (x1, y1, x2, y1),
            (x2, y1, x2, y2),
            (x2, y2, x1, y2),
            (x1, y2, x1, y1),
        ]
        for ax, ay, bx, by in edges:
            p_a = (round(ax, 1), round(ay, 1))
            p_b = (round(bx, 1), round(by, 1))
            key = (min(p_a, p_b)[0], min(p_a, p_b)[1], max(p_a, p_b)[0], max(p_a, p_b)[1])
            if key not in edge_map:
                is_ext = (
                    abs(ax - origin_x_mm) < 1 and abs(bx - origin_x_mm) < 1
                    or abs(ax - (origin_x_mm + env_w_mm)) < 1 and abs(bx - (origin_x_mm + env_w_mm)) < 1
                    or abs(ay - origin_y_mm) < 1 and abs(by - origin_y_mm) < 1
                    or abs(ay - (origin_y_mm + env_h_mm)) < 1 and abs(by - (origin_y_mm + env_h_mm)) < 1
                )
                edge_map[key] = Wall(
                    id=new_id("wall"),
                    start=Point2D(x=key[0], y=key[1]),
                    end=Point2D(x=key[2], y=key[3]),
                    thickness_mm=230.0 if is_ext else 115.0,
                    height_mm=3000.0,
                    is_exterior=is_ext,
                )

    walls = list(edge_map.values())
    doors: List[Door] = []
    windows: List[Window] = []

    # Place main entrance door on first exterior wall >= 1500mm, and interior doors on interior walls
    main_door_placed = False
    for w in walls:
        wlen = math.hypot(w.end.x - w.start.x, w.end.y - w.start.y)
        if w.is_exterior and not main_door_placed and wlen >= 1500.0:
            doors.append(
                Door(
                    id=new_id("door"),
                    wall_id=w.id,
                    offset_mm=wlen / 2.0,
                    width_mm=1050.0,
                    height_mm=2100.0,
                    door_type="main_entrance",
                )
            )
            main_door_placed = True
        elif w.is_exterior and wlen >= 1800.0:
            windows.append(
                Window(
                    id=new_id("win"),
                    wall_id=w.id,
                    offset_mm=wlen / 2.0,
                    width_mm=min(1500.0, wlen - 400.0),
                    height_mm=1200.0,
                    sill_mm=900.0,
                )
            )
        elif not w.is_exterior and wlen >= 1200.0:
            doors.append(
                Door(
                    id=new_id("door"),
                    wall_id=w.id,
                    offset_mm=wlen / 2.0,
                    width_mm=900.0,
                    height_mm=2100.0,
                    door_type="single",
                )
            )

    # Columns at outer corners of the buildable footprint
    col_pts = [
        (origin_x_mm, origin_y_mm),
        (origin_x_mm + env_w_mm, origin_y_mm),
        (origin_x_mm + env_w_mm, origin_y_mm + env_h_mm),
        (origin_x_mm, origin_y_mm + env_h_mm),
    ]
    columns = [
        Column(id=new_id("col"), position=Point2D(x=cx, y=cy), width_mm=300.0, depth_mm=300.0)
        for cx, cy in col_pts
    ]

    return rooms, walls, doors, windows, columns


def generate_plan_alternatives(params: Dict[str, Any]) -> Dict[str, Any]:
    """Generate 3 to 5 feasible BuildingModel alternatives or explain infeasibility."""
    unit: LengthUnit = params.get("unit", "ft")
    plot_length_mm = to_mm(float(params.get("plot_length", 60)), unit)
    plot_width_mm = to_mm(float(params.get("plot_width", 40)), unit)
    road_width_mm = to_mm(float(params.get("road_width", 30)), unit)
    road_direction: Direction = params.get("road_direction", "N")
    north_angle_deg = float(params.get("north_angle_deg", 0.0))
    floors_count = max(1, int(params.get("floors", 1)))
    building_type: BuildingType = params.get("building_type", "residential_house")
    occupancy = _occupancy_for_building_type(building_type)
    local_body: LocalBodyType = params.get("local_body", "corporation")
    land_use: LandUseZone = params.get("land_use", "primary_residential")
    is_cba = bool(params.get("is_continuous_building_area", False))
    is_ews = bool(params.get("is_ews_area", False))
    vastu_enabled = bool(params.get("vastu_enabled", True))
    bedrooms = int(params.get("bedrooms", 3))
    bathrooms = int(params.get("bathrooms", 2))

    # Plot polygon (custom or rectangular)
    custom_poly = params.get("polygon_boundary_mm")
    if custom_poly and len(custom_poly) >= 3:
        plot_pts = [Point2D(x=float(p["x"]), y=float(p["y"])) for p in custom_poly]
        poly = Polygon([(p.x, p.y) for p in plot_pts])
        if not poly.is_valid or poly.area <= 0:
            return {
                "feasible": False,
                "reason": "The provided plot boundary polygon is self-intersecting or has zero area.",
                "alternatives": [],
            }
        minx, miny, maxx, maxy = poly.bounds
        plot_width_mm = maxx - minx
        plot_length_mm = maxy - miny
    else:
        plot_pts = [
            Point2D(x=0, y=0),
            Point2D(x=plot_width_mm, y=0),
            Point2D(x=plot_width_mm, y=plot_length_mm),
            Point2D(x=0, y=plot_length_mm),
        ]

    fsb_mm, rsb_mm, lsb_mm, rsb_side_mm = _compute_required_setbacks_mm(
        road_width_mm, floors_count, occupancy, is_cba, is_ews
    )

    # Map front/rear setbacks to top/bottom based on road_direction (canvas: top=N, bottom=S)
    top_sb = fsb_mm if road_direction in ("N", "NE", "NW") else rsb_mm
    bottom_sb = rsb_mm if road_direction in ("N", "NE", "NW") else fsb_mm

    env_w_mm = plot_width_mm - lsb_mm - rsb_side_mm
    env_h_mm = plot_length_mm - top_sb - bottom_sb

    if env_w_mm < 3000.0 or env_h_mm < 3000.0:
        return {
            "feasible": False,
            "reason": (
                f"Plot dimensions ({plot_width_mm/1000:.2f}m × {plot_length_mm/1000:.2f}m) minus mandatory "
                f"Tamil Nadu CDBR setbacks (Front {fsb_mm/1000:.2f}m, Rear {rsb_mm/1000:.2f}m, Sides {lsb_mm/1000:.2f}m/{rsb_side_mm/1000:.2f}m) "
                f"leave a buildable envelope of only {max(0, env_w_mm)/1000:.2f}m × {max(0, env_h_mm)/1000:.2f}m, "
                "which is below the 3.0m minimum habitable building width."
            ),
            "alternatives": [],
        }

    all_rooms = _default_rooms_for_request(
        building_type=building_type,
        bedrooms=bedrooms,
        bathrooms=bathrooms,
        custom_rooms=params.get("rooms"),
    )

    # Split rooms across floors if multi-storey
    floor_rooms_list: List[List[Dict[str, Any]]] = [[] for _ in range(floors_count)]
    if floors_count == 1:
        floor_rooms_list[0] = all_rooms
    else:
        for idx, r in enumerate(all_rooms):
            if r["type"] in ("living", "kitchen", "dining", "pooja") or idx < 2:
                floor_rooms_list[0].append(r)
            else:
                floor_rooms_list[1 % floors_count].append(r)

    alternatives: List[Dict[str, Any]] = []
    variant_names = [
        ("Vastu-Balanced Layout", "வாஸ்து சமநிலை வடிவமைப்பு", 10 if vastu_enabled else 0),
        ("East-Morning Light Focus", "கிழக்கு ஒளி வடிவமைப்பு", 6 if vastu_enabled else 0),
        ("Compact Circulation Plan", "சிக்கன சுழற்சி வரைபடம்", 3 if vastu_enabled else 0),
        ("Spacious Living & Core", "விசாலமான வடிவமைப்பு", 8 if vastu_enabled else 0),
    ]

    for v_idx, (v_name, v_name_ta, v_weight) in enumerate(variant_names):
        floors: List[Floor] = []
        failed_floor = False
        for f_idx in range(floors_count):
            spec = floor_rooms_list[f_idx] or floor_rooms_list[0]
            placed = _solve_floor_layout_cpsat(env_w_mm, env_h_mm, spec, v_idx, v_weight)
            if placed is None:
                failed_floor = True
                break
            rooms, walls, doors, windows, columns = _build_walls_and_openings(
                placed, lsb_mm, top_sb, env_w_mm, env_h_mm
            )
            slab_poly = [
                Point2D(x=lsb_mm, y=top_sb),
                Point2D(x=lsb_mm + env_w_mm, y=top_sb),
                Point2D(x=lsb_mm + env_w_mm, y=top_sb + env_h_mm),
                Point2D(x=lsb_mm, y=top_sb + env_h_mm),
            ]
            stairs = []
            if floors_count > 1:
                stairs.append(
                    Staircase(
                        id=new_id("stair"),
                        position=Point2D(x=lsb_mm + 400.0, y=top_sb + env_h_mm - 2600.0),
                        width_mm=1000.0,
                        length_mm=2400.0,
                    )
                )
            floors.append(
                Floor(
                    id=new_id("floor"),
                    level=f_idx,
                    name="Ground Floor" if f_idx == 0 else f"Floor {f_idx}",
                    name_ta="தரை தளம்" if f_idx == 0 else f"தளம் {f_idx}",
                    elevation_mm=450.0 + f_idx * 3000.0,
                    floor_to_floor_height_mm=3000.0,
                    walls=walls,
                    rooms=rooms,
                    doors=doors,
                    windows=windows,
                    stairs=stairs,
                    columns=columns,
                    furniture=[f for r in rooms for f in _starter_furniture_for_room(r)],
                    slabs=[Slab(id=new_id("slab"), polygon_mm=slab_poly, elevation_mm=450.0 + f_idx * 3000.0)],
                )
            )

        if failed_floor:
            continue

        model = BuildingModel(
            project_name=params.get("project_name", f"VastuCAD {building_type.replace('_', ' ').title()}"),
            display_unit=unit,
            plot=PlotMetadata(
                boundary_mm=plot_pts,
                survey_number=params.get("survey_number", ""),
                location=params.get("location", "Chennai, Tamil Nadu"),
                local_body=local_body,
                planning_authority=params.get("planning_authority", "CMDA / DTCP"),
                land_use=land_use,
                plot_shape=params.get("plot_shape", "rectangular"),
                road_width_mm=road_width_mm,
                road_direction=road_direction,
                north_angle_deg=north_angle_deg,
                is_continuous_building_area=is_cba,
                is_ews_area=is_ews,
            ),
            building=BuildingMetadata(
                building_type=building_type,
                occupancy_category=occupancy,
                dwelling_units=int(params.get("dwelling_units", 1)),
                plinth_height_mm=450.0,
                parking_car_spaces=int(params.get("parking_car_spaces", 1)),
                has_rainwater_harvesting=True,
                roof=Roof(
                    polygon_mm=[
                        Point2D(x=lsb_mm, y=top_sb),
                        Point2D(x=lsb_mm + env_w_mm, y=top_sb),
                        Point2D(x=lsb_mm + env_w_mm, y=top_sb + env_h_mm),
                        Point2D(x=lsb_mm, y=top_sb + env_h_mm),
                    ]
                ),
                floors=floors,
            ),
        )

        comp = validate_compliance(model)
        vastu = evaluate_vastu(model, enabled=vastu_enabled)
        alternatives.append({
            "alternative_id": f"alt_{v_idx + 1}",
            "name": v_name,
            "name_ta": v_name_ta,
            "vastu_score": vastu.get("score"),
            "compliance_status": comp["overall_status"],
            "compliance_counts": comp["counts"],
            "metrics": comp["metrics"],
            "model": model.model_dump(),
        })

    if not alternatives:
        return {
            "feasible": False,
            "reason": (
                f"Requested {len(all_rooms)} rooms could not be packed inside the {env_w_mm/1000:.2f}m × {env_h_mm/1000:.2f}m "
                f"buildable envelope across {floors_count} floor(s) while meeting TN CDBR Rule 52 minimum room sizes. "
                "Try increasing the number of floors or reducing room count."
            ),
            "alternatives": [],
        }

    return {
        "feasible": True,
        "count": len(alternatives),
        "alternatives": alternatives,
    }


def parse_natural_language_requirements(text: str) -> Dict[str, Any]:
    """Parse English or Tamil natural language prompt into structured plan generation params."""
    lower = text.lower()
    # Extract dimensions like 40 x 60 or 40 × 60
    dim_match = re.search(r"(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)", lower)
    plot_w = float(dim_match.group(1)) if dim_match else 40.0
    plot_l = float(dim_match.group(2)) if dim_match else 60.0

    unit: LengthUnit = "ft"
    if any(k in lower for k in ["metre", "meter", "மீட்டர்", " m "]):
        unit = "m"

    bedrooms = 3
    if any(k in lower for k in ["1 bhk", "1bhk", "one bedroom", "ஒரு படுக்கை"]):
        bedrooms = 1
    elif any(k in lower for k in ["2 bhk", "2bhk", "two bedroom", "இரண்டு படுக்கை"]):
        bedrooms = 2
    elif any(k in lower for k in ["4 bhk", "4bhk", "four bedroom", "நான்கு படுக்கை"]):
        bedrooms = 4

    btype: BuildingType = "residential_house"
    if any(k in lower for k in ["office", "அலுவலகம்"]):
        btype = "office"
    elif any(k in lower for k in ["shop", "commercial", "வணிக"]):
        btype = "commercial"
    elif any(k in lower for k in ["hospital", "மருத்துவமனை"]):
        btype = "hospital"
    elif any(k in lower for k in ["school", "பள்ளி"]):
        btype = "school"
    elif any(k in lower for k in ["factory", "தொழிற்சாலை"]):
        btype = "factory"

    return {
        "plot_width": plot_w,
        "plot_length": plot_l,
        "unit": unit,
        "bedrooms": bedrooms,
        "bathrooms": max(1, bedrooms - 1),
        "building_type": btype,
        "floors": 2 if "2 floor" in lower or "g+1" in lower or "இரண்டு தளம்" in lower else 1,
    }
