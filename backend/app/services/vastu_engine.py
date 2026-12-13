"""Configurable Vastu Shastra Optimization & Scoring Engine.

Uses confirmed north_angle_deg from PlotMetadata.
Treats Vastu strictly as an optional traditional preference:
Government regulations, accessibility, and safety take priority.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List
from shapely.geometry import Polygon

from app.models.geometry import BuildingModel, Room
from app.services.geometry_engine import polygon_from_points


VASTU_ZONE_PREFERENCES: Dict[str, Dict[str, Any]] = {
    "pooja": {"preferred": ["NE", "E", "N"], "avoid": ["S", "SW"], "weight": 15, "label_ta": "பூஜை அறை"},
    "kitchen": {"preferred": ["SE", "NW"], "avoid": ["NE", "SW"], "weight": 18, "label_ta": "சமையலறை"},
    "master_bedroom": {"preferred": ["SW", "S", "W"], "avoid": ["NE", "SE"], "weight": 16, "label_ta": "முதன்மை படுக்கையறை"},
    "bedroom": {"preferred": ["SW", "S", "W", "NW"], "avoid": ["NE"], "weight": 12, "label_ta": "படுக்கையறை"},
    "living": {"preferred": ["N", "NE", "E", "NW"], "avoid": ["SW"], "weight": 14, "label_ta": "வரவேற்பறை"},
    "dining": {"preferred": ["W", "E", "N"], "avoid": ["SW"], "weight": 10, "label_ta": "உணவருந்தும் அறை"},
    "bathroom": {"preferred": ["NW", "W", "E"], "avoid": ["NE", "SW", "CENTER"], "weight": 14, "label_ta": "குளியலறை"},
    "wc": {"preferred": ["NW", "W", "S"], "avoid": ["NE", "SW", "CENTER"], "weight": 14, "label_ta": "கழிவறை"},
    "staircase": {"preferred": ["S", "SW", "W"], "avoid": ["NE", "CENTER"], "weight": 10, "label_ta": "படிக்கட்டு"},
    "entrance": {"preferred": ["N", "NE", "E"], "avoid": ["SW", "SE"], "weight": 16, "label_ta": "நுழைவாயில்"},
}


def _compass_sector(dx: float, dy: float, north_angle_deg: float) -> str:
    """Determine 8-wind Vastu sector (N, NE, E, SE, S, SW, W, NW) relative to plot center.

    Canvas convention: +X is East, -Y is North (top of screen) when north_angle_deg == 0.
    """
    if math.hypot(dx, dy) < 1e-3:
        return "CENTER"
    # Angle clockwise from screen-up (-Y)
    angle_from_up = math.degrees(math.atan2(dx, -dy)) % 360.0
    bearing = (angle_from_up - north_angle_deg) % 360.0
    sectors = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = int(((bearing + 22.5) % 360.0) / 45.0)
    return sectors[idx]


def evaluate_vastu(model: BuildingModel, enabled: bool = True) -> Dict[str, Any]:
    if not enabled:
        return {
            "enabled": False,
            "score": None,
            "note": "Vastu preference evaluation is disabled. Government compliance rules remain active.",
            "zones": [],
            "suggestions": [],
        }

    plot_poly = polygon_from_points(model.plot.boundary_mm)
    if plot_poly is None or not plot_poly.is_valid:
        return {
            "enabled": True,
            "score": 0,
            "note": "Invalid plot boundary for Vastu zone calculation.",
            "zones": [],
            "suggestions": [],
        }

    centroid = plot_poly.centroid
    north_deg = model.plot.north_angle_deg

    total_weight = 0.0
    earned_weight = 0.0
    evaluations: List[Dict[str, Any]] = []
    suggestions: List[Dict[str, Any]] = []

    for fl in model.building.floors:
        for room in fl.rooms:
            rp = polygon_from_points(room.polygon_mm)
            if rp is None or not rp.is_valid:
                continue
            rc = rp.centroid
            zone = _compass_sector(rc.x - centroid.x, rc.y - centroid.y, north_deg)
            rt = room.room_type.lower()
            pref = VASTU_ZONE_PREFERENCES.get(rt)
            if not pref:
                continue

            w = pref["weight"]
            total_weight += w
            if zone in pref["preferred"]:
                status = "auspicious"
                earned_weight += w
            elif zone in pref["avoid"]:
                status = "inauspicious"
                suggestions.append({
                    "object_id": room.id,
                    "room_name": room.name,
                    "current_zone": zone,
                    "recommended_zones": pref["preferred"],
                    "message": f"Consider relocating {room.name} from {zone} to {'/'.join(pref['preferred'])} (traditional Vastu preference; subject to TN CDBR setback/ventilation rules).",
                })
            else:
                status = "neutral"
                earned_weight += w * 0.65

            evaluations.append({
                "object_id": room.id,
                "floor": fl.level,
                "room_name": room.name,
                "room_type": room.room_type,
                "zone": zone,
                "status": status,
                "preferred_zones": pref["preferred"],
            })

        for st in fl.stairs:
            zone = _compass_sector(st.position.x - centroid.x, st.position.y - centroid.y, north_deg)
            pref = VASTU_ZONE_PREFERENCES["staircase"]
            w = pref["weight"]
            total_weight += w
            if zone in pref["preferred"]:
                status = "auspicious"
                earned_weight += w
            elif zone in pref["avoid"]:
                status = "inauspicious"
                suggestions.append({
                    "object_id": st.id,
                    "room_name": "Staircase",
                    "current_zone": zone,
                    "recommended_zones": pref["preferred"],
                    "message": f"Staircase in {zone}; South/South-West/West is traditionally preferred.",
                })
            else:
                status = "neutral"
                earned_weight += w * 0.65
            evaluations.append({
                "object_id": st.id,
                "floor": fl.level,
                "room_name": "Staircase",
                "room_type": "staircase",
                "zone": zone,
                "status": status,
                "preferred_zones": pref["preferred"],
            })

    score = round((earned_weight / total_weight) * 100) if total_weight > 0 else 100

    return {
        "enabled": True,
        "north_angle_deg": north_deg,
        "score": score,
        "priority_notice": "Vastu is treated as an optional traditional preference. Tamil Nadu Building Rules, safety, and accessibility always take precedence.",
        "zones": evaluations,
        "suggestions": suggestions,
    }
