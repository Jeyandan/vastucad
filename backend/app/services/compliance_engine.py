"""Tamil Nadu Government Building Compliance Engine.

Implements deterministic validation against:
1. Tamil Nadu Combined Development and Building Rules, 2019 (G.O. Ms. No. 18, 04.02.2019)
2. G.O.(Ms).No.194, dated 26.10.2026 (High-Rise threshold 18.30m -> 19.50m, setbacks, EV, accessibility)
3. G.O.(Ms).No.180, dated 08.10.2026 (Operative Para 5 delegation of approval powers - kept strictly
   separate from building design restrictions)

Every check returns:
- status: Passed | Failed | Not Applicable | Missing Information | Professional Review Required
- rule_code, source_document, page_number, effective_date
- actual_measurement, permitted_measurement, unit
- affected_object_ids
- correction_preview (optional automated geometric fix preview)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from app.models.geometry import BuildingModel
from app.services.geometry_engine import (
    building_metrics,
    room_area_sqm,
    room_dimensions_m,
    wall_length_mm,
)

RuleStatus = Literal[
    "Passed",
    "Failed",
    "Not Applicable",
    "Missing Information",
    "Professional Review Required",
]


def load_seeded_rules() -> List[Dict[str, Any]]:
    seed_path = Path(__file__).resolve().parent.parent / "data" / "tn_rules_seed.json"
    with open(seed_path, "r", encoding="utf-8") as f:
        return json.load(f)


def determine_approval_authority(model: BuildingModel, metrics: Dict[str, Any]) -> Dict[str, Any]:
    """Implement G.O.(Ms).No.180 dated 08.10.2026 Operative Paragraph 5 Table.

    Kept strictly separate from building design compliance restrictions.
    """
    lb = model.plot.local_body
    occ = model.building.occupancy_category
    fsi_area = metrics["total_fsi_area_sqm"]
    height_m = metrics["building_height_m"]
    du = model.building.dwelling_units
    floors = model.building.floors
    non_basement_floors = [f for f in floors if not f.is_basement]
    has_stilt = any(f.is_stilt for f in non_basement_floors)
    floor_count = len(non_basement_floors)

    # Check floor configuration limit: "Not exceeding 14 metres in height and upto Stilt + 3 Floors or Ground + 2 Floors"
    floor_limit_ok = (floor_count <= 4 and has_stilt) or (floor_count <= 3 and not has_stilt)
    height_ok = height_m <= 14.0

    if lb == "CMDA":
        return {
            "authority": "Chennai Metropolitan Development Authority (CMDA) / Delegated Local Body",
            "delegated_to_local_body": False,
            "citation": "TN CDBR 2019 Rule 5(1); G.O.(Ms).No.180 (08.10.2026) excludes Chennai",
            "notes": "G.O. 180 local body delegation applies outside Chennai Metropolitan Area.",
        }

    if occ == "residential":
        if lb in ("corporation", "municipality"):
            within = fsi_area <= 1500.0 and du <= 16 and height_ok and floor_limit_ok
            return {
                "authority": (
                    "Corporation / Municipality (Delegated under CMA)"
                    if within
                    else "Directorate of Town and Country Planning (DTCP)"
                ),
                "delegated_to_local_body": within,
                "limits": {
                    "max_fsi_area_sqm": 1500.0,
                    "max_fsi_area_sqft": 16140.0,
                    "max_dwelling_units": 16,
                    "max_height_m": 14.0,
                    "max_floors": "Stilt + 3 Floors or Ground + 2 Floors",
                },
                "citation": "G.O.(Ms).No.180 dated 08.10.2026, Operative Para 5 Table, Sl. No. 1 (Residential)",
            }
        else:  # town_panchayat or village_panchayat
            within = fsi_area <= 1200.0 and du <= 12 and height_ok and floor_limit_ok
            dept = "Directorate of Town Panchayats" if lb == "town_panchayat" else "Rural Development and Panchayat Raj"
            return {
                "authority": f"{lb.replace('_', ' ').title()} (Delegated under {dept})" if within else "DTCP",
                "delegated_to_local_body": within,
                "limits": {
                    "max_fsi_area_sqm": 1200.0,
                    "max_fsi_area_sqft": 12912.0,
                    "max_dwelling_units": 12,
                    "max_height_m": 14.0,
                    "max_floors": "Stilt + 3 Floors or Ground + 2 Floors",
                },
                "citation": f"G.O.(Ms).No.180 dated 08.10.2026, Operative Para 5 Table, Sl. No. {'2' if lb == 'town_panchayat' else '3'} (Residential)",
            }

    if occ == "commercial":
        within = fsi_area <= 500.0 and height_ok and floor_limit_ok
        return {
            "authority": (
                f"{lb.replace('_', ' ').title()} (Delegated)"
                if within
                else "Directorate of Town and Country Planning (DTCP)"
            ),
            "delegated_to_local_body": within,
            "limits": {
                "max_fsi_area_sqm": 500.0,
                "max_fsi_area_sqft": 5380.0,
                "max_height_m": 14.0,
                "max_floors": "Stilt + 3 Floors or Ground + 2 Floors",
            },
            "citation": "G.O.(Ms).No.180 dated 08.10.2026, Operative Para 5 Table (Commercial)",
        }

    return {
        "authority": "Directorate of Town and Country Planning (DTCP) / Special Authority",
        "delegated_to_local_body": False,
        "citation": "G.O.(Ms).No.180 dated 08.10.2026 covers Residential and Commercial delegation only.",
    }


def _make_check(
    rule_code: str,
    title: str,
    status: RuleStatus,
    source_document: str,
    page_number: str,
    actual: Any,
    permitted: Any,
    unit: str,
    message: str,
    affected_ids: Optional[List[str]] = None,
    correction_preview: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "rule_code": rule_code,
        "title": title,
        "status": status,
        "source_document": source_document,
        "page_number": page_number,
        "actual_measurement": actual,
        "permitted_measurement": permitted,
        "unit": unit,
        "message": message,
        "affected_object_ids": affected_ids or [],
        "correction_preview": correction_preview,
    }


def validate_compliance(model: BuildingModel, rule_version: str = "2026.1") -> Dict[str, Any]:
    """Validate BuildingModel deterministically against TN CDBR 2019 + G.O. 194 (2026)."""
    metrics = building_metrics(model)
    checks: List[Dict[str, Any]] = []

    hr_threshold = 19.50 if rule_version >= "2026" else 18.30
    height_m = metrics["building_height_m"]
    is_high_rise = height_m > hr_threshold
    plot_area = metrics["plot_area_sqm"]
    plot_w = metrics["plot_width_m"]
    road_w_m = model.plot.road_width_mm / 1000.0
    occ = model.building.occupancy_category
    du = model.building.dwelling_units
    achieved_fsi = metrics["achieved_fsi"]
    coverage_pct = metrics["plot_coverage_pct"]
    setbacks = metrics["setbacks_m"]

    # 1. Building Classification (G.O. 194 Amendment 1)
    checks.append(
        _make_check(
            "GO_194_2026_R2_58" if rule_version >= "2026" else "TNCDBR_2019_R2_58",
            "High-Rise Building Classification",
            "Passed",
            "G.O.(Ms).No.194 (26.10.2026) amending TN CDBR 2019 Rule 2(58)",
            "p.3 / Gaz.p.7",
            round(height_m, 2),
            hr_threshold,
            "m",
            f"Building height {height_m:.2f}m is classified as {'High-Rise' if is_high_rise else 'Non-High-Rise'} (threshold {hr_threshold:.2f}m).",
        )
    )

    # 2. Missing Plot / Road Info check
    if plot_area <= 0 or road_w_m <= 0:
        checks.append(
            _make_check(
                "INPUT_COMPLETENESS",
                "Plot Area & Road Width Verification",
                "Missing Information",
                "TN CDBR 2019 Rule 8",
                "p.15",
                {"plot_area_sqm": plot_area, "road_width_m": road_w_m},
                "> 0",
                "sq.m / m",
                "Valid plot boundary and abutting road width are required before compliance can be finalized.",
            )
        )

    # 3. Minimum Road Width & Permissible FSI
    if occ.startswith("industrial"):
        min_road = 7.0
        max_fsi = 1.50
        max_h = hr_threshold
        rule_ref = ("TNCDBR_2019_R36_IND", "TN CDBR 2019 Rule 36 & G.O. 194 (6)", "p.38")
    elif occ in ("institutional", "hospital") and not is_high_rise:
        min_road = 7.2 if model.building.building_type == "school" else 9.0
        max_fsi = 2.0
        max_h = hr_threshold
        rule_ref = ("TNCDBR_2019_R37_INST", "TN CDBR 2019 Rule 37 & G.O. 194 (7)", "p.39")
    elif is_high_rise:
        min_road = 12.0
        if road_w_m >= 18.0:
            max_fsi = 3.25
        elif road_w_m >= 15.0:
            max_fsi = 2.50
        elif road_w_m >= 12.0:
            max_fsi = 2.00
        else:
            max_fsi = 0.0
        max_h = 150.0
        rule_ref = ("GO_194_2026_R39_HR", "G.O. 194 (9) amending TN CDBR Rule 39(3)", "p.5-6 / Gaz.p.41")
    else:
        # Non-High-Rise Residential / Commercial
        commercial_area = sum(
            room_area_sqm(r)
            for f in model.building.floors
            for r in f.rooms
            if r.room_type in ("shop", "office", "commercial", "retail", "restaurant")
        )
        is_large_nhr = du > 16 or commercial_area > 300.0 or height_m > 14.0
        if is_large_nhr:
            min_road = 9.0
            max_h = hr_threshold
            rule_ref = ("GO_194_2026_R35_1B", "TN CDBR Rule 35(1)(b) & G.O. 194 (5)", "p.33 / G.O.p.4")
        else:
            if model.plot.is_continuous_building_area or model.plot.is_ews_area:
                min_road = 1.5
                max_h = 12.0
            elif du <= 8 and road_w_m < 6.0:
                min_road = 3.0
                max_h = 9.0
            else:
                min_road = 6.0
                max_h = 12.0
            rule_ref = ("TNCDBR_2019_R35_1A", "TN CDBR 2019 Rule 35(1)(a)", "p.32")
        max_fsi = 0.80 if model.plot.is_aquifer_recharge_area else 2.0

    # Road width check
    checks.append(
        _make_check(
            f"{rule_ref[0]}_ROAD",
            "Minimum Abutting Road Width",
            "Passed" if road_w_m >= min_road else "Failed",
            rule_ref[1],
            rule_ref[2],
            round(road_w_m, 2),
            min_road,
            "m",
            (
                f"Abutting road width {road_w_m:.2f}m meets minimum {min_road:.2f}m."
                if road_w_m >= min_road
                else f"Abutting road width {road_w_m:.2f}m is below required {min_road:.2f}m."
            ),
            [model.plot.id],
        )
    )

    # FSI check
    checks.append(
        _make_check(
            f"{rule_ref[0]}_FSI",
            "Floor Space Index (FSI)",
            "Passed" if (max_fsi > 0 and achieved_fsi <= max_fsi + 1e-6) else "Failed",
            rule_ref[1],
            rule_ref[2],
            round(achieved_fsi, 2),
            max_fsi,
            "ratio",
            (
                f"Achieved FSI {achieved_fsi:.2f} is within permissible {max_fsi:.2f}."
                if achieved_fsi <= max_fsi
                else f"Achieved FSI {achieved_fsi:.2f} exceeds normally permissible FSI {max_fsi:.2f}."
            ),
        )
    )

    # Height check (for Non-High-Rise)
    if not is_high_rise:
        checks.append(
            _make_check(
                f"{rule_ref[0]}_HEIGHT",
                "Maximum Building Height",
                "Passed" if height_m <= max_h + 1e-6 else "Failed",
                rule_ref[1],
                rule_ref[2],
                round(height_m, 2),
                max_h,
                "m",
                (
                    f"Building height {height_m:.2f}m is within limit {max_h:.2f}m."
                    if height_m <= max_h
                    else f"Building height {height_m:.2f}m exceeds limit {max_h:.2f}m for this road/category."
                ),
            )
        )
    else:
        # High-rise plot coverage <= 50%
        checks.append(
            _make_check(
                "GO_194_2026_R39_COV",
                "High-Rise Maximum Plot Coverage",
                "Passed" if coverage_pct <= 50.0 else "Failed",
                "TN CDBR Rule 39(3) & G.O. 194 (9)",
                "p.41 / G.O.p.5",
                round(coverage_pct, 1),
                50.0,
                "%",
                f"Plot coverage is {coverage_pct:.1f}% (max 50%).",
            )
        )

    # 4. Setbacks (Front, Side, Rear)
    req_fsb = 1.5
    req_ssb = 1.0
    req_rsb = 0.0
    if is_high_rise:
        # G.O. 194 Table (p.5-6)
        if height_m <= 30:
            req_all = 7.0
        elif height_m <= 36:
            req_all = 8.0
        elif height_m <= 51:
            req_all = 9.0
        elif height_m <= 57:
            req_all = 10.0
        elif height_m <= 63:
            req_all = 11.0
        elif height_m <= 69:
            req_all = 12.0
        elif height_m <= 75:
            req_all = 13.0
        elif height_m <= 81:
            req_all = 14.0
        elif height_m <= 87:
            req_all = 15.0
        else:
            req_all = 16.0
        req_fsb = req_ssb = req_rsb = req_all
    elif occ in ("institutional", "hospital") or model.building.building_type in ("hotel", "shopping_complex"):
        req_fsb = req_ssb = req_rsb = 6.0
    elif occ == "industrial_red":
        req_fsb = req_ssb = req_rsb = 6.0
    elif occ == "industrial_green_orange":
        req_fsb, req_ssb, req_rsb = 6.0, 3.0, 2.0
    else:
        if model.plot.is_continuous_building_area:
            req_fsb, req_ssb, req_rsb = 1.5, 0.0, 0.0
        elif model.plot.is_ews_area:
            req_fsb, req_ssb, req_rsb = 1.0, 0.0, 0.0
        else:
            if road_w_m <= 9.0:
                req_fsb = 1.5
            elif road_w_m <= 18.0:
                req_fsb = 3.0
            elif road_w_m <= 30.5:
                req_fsb = 4.5
            else:
                req_fsb = 6.0

            if height_m <= 7.0:
                req_ssb = 1.0
                req_rsb = 0.0 if du <= 16 else 1.0
            elif height_m <= 12.0:
                req_ssb = 1.0 if plot_w <= 6.0 else 1.5
                req_rsb = 1.5
            elif height_m <= 16.0:
                req_ssb = req_rsb = 2.5
            else:
                req_ssb = req_rsb = 3.0

    for side_key, req_val, label in [
        ("front", req_fsb, "Front Setback"),
        ("left", req_ssb, "Left Side Setback"),
        ("right", req_ssb if (is_high_rise or plot_w > 9.0 or occ != "residential") else 0.0, "Right Side Setback"),
        ("rear", req_rsb, "Rear Setback"),
    ]:
        actual_sb = setbacks.get(side_key)
        if actual_sb is None:
            checks.append(
                _make_check(
                    f"SETBACK_{side_key.upper()}",
                    label,
                    "Missing Information",
                    "TN CDBR 2019 Rule 35-39",
                    "p.32-41",
                    None,
                    req_val,
                    "m",
                    f"Cannot compute {label.lower()} without building rooms or walls.",
                )
            )
        else:
            ok = actual_sb + 1e-3 >= req_val
            correction = None
            if not ok and req_val > 0:
                delta_mm = round((req_val - actual_sb) * 1000.0)
                correction = {
                    "action": "shift_building_inward",
                    "edge": side_key,
                    "delta_mm": delta_mm,
                    "description": f"Shift building footprint {delta_mm}mm inward from {side_key} boundary to achieve {req_val:.2f}m setback.",
                }
            checks.append(
                _make_check(
                    f"SETBACK_{side_key.upper()}",
                    label,
                    "Passed" if ok else "Failed",
                    "TN CDBR 2019 Rule 35-39 & G.O. 194",
                    "p.32-41",
                    round(actual_sb, 2),
                    req_val,
                    "m",
                    f"{label} is {actual_sb:.2f}m (minimum required {req_val:.2f}m).",
                    [model.plot.id],
                    correction_preview=correction,
                )
            )

    # 5. Plinth Height (Rule 52(1)(a))
    plinth_m = model.building.plinth_height_mm / 1000.0
    checks.append(
        _make_check(
            "TNCDBR_2019_R52_1",
            "Minimum Plinth Height",
            "Passed" if plinth_m >= 0.45 else "Failed",
            "TN CDBR 2019 Rule 52(1)(a)",
            "p.63",
            round(plinth_m, 2),
            0.45,
            "m",
            f"Plinth height is {plinth_m:.2f}m (minimum 0.45m above ground level).",
            correction_preview=(
                None
                if plinth_m >= 0.45
                else {
                    "action": "set_plinth_height",
                    "value_mm": 450,
                    "description": "Increase plinth height to 450mm (0.45m).",
                }
            ),
        )
    )

    # 6. Room Dimensions, Kitchen, Bath/WC, Lighting & Ventilation (Rule 52(5)-(7), 52(16))
    for fl in model.building.floors:
        for r in fl.rooms:
            area = room_area_sqm(r)
            min_w, _ = room_dimensions_m(r)
            rt = r.room_type.lower()

            if rt in ("bedroom", "living", "dining", "study", "habitable"):
                ok = area >= 7.5 and min_w >= 2.4
                checks.append(
                    _make_check(
                        "TNCDBR_2019_R52_5B",
                        f"Habitable Room Size: {r.name}",
                        "Passed" if ok else "Failed",
                        "TN CDBR 2019 Rule 52(5)(b)",
                        "p.64",
                        f"{area:.2f} sq.m (min width {min_w:.2f}m)",
                        "7.50 sq.m (min width 2.40m)",
                        "sq.m",
                        f"{r.name}: {area:.2f} sq.m, width {min_w:.2f}m.",
                        [r.id],
                    )
                )
            elif rt == "kitchen":
                min_area = 5.0
                min_kw = 1.8
                ok = area >= min_area and min_w >= min_kw
                checks.append(
                    _make_check(
                        "TNCDBR_2019_R52_6B",
                        f"Kitchen Size: {r.name}",
                        "Passed" if ok else "Failed",
                        "TN CDBR 2019 Rule 52(6)(b)",
                        "p.64",
                        f"{area:.2f} sq.m (min width {min_w:.2f}m)",
                        "5.00 sq.m (min width 1.80m)",
                        "sq.m",
                        f"{r.name}: {area:.2f} sq.m, width {min_w:.2f}m.",
                        [r.id],
                    )
                )
            elif rt in ("bathroom", "bath", "wc", "toilet"):
                if rt == "wc":
                    req_a, req_w = 1.0, 0.9
                elif rt in ("bathroom", "bath"):
                    req_a, req_w = 1.4, 1.0
                else:
                    req_a, req_w = 2.4, 1.2
                ok = area >= req_a and min_w >= req_w
                checks.append(
                    _make_check(
                        "TNCDBR_2019_R52_7B",
                        f"Sanitary Room Size: {r.name}",
                        "Passed" if ok else "Failed",
                        "TN CDBR 2019 Rule 52(7)(b)",
                        "p.64",
                        f"{area:.2f} sq.m (min width {min_w:.2f}m)",
                        f"{req_a:.2f} sq.m (min width {req_w:.2f}m)",
                        "sq.m",
                        f"{r.name}: {area:.2f} sq.m, width {min_w:.2f}m.",
                        [r.id],
                    )
                )

        # Staircase checks (Rule 52(17))
        for st in fl.stairs:
            st_w_m = st.width_mm / 1000.0
            req_st_w = 0.75 if (occ == "residential" and du <= 2) else (0.90 if occ == "residential" else 1.50)
            req_tread = 250.0 if occ == "residential" else 300.0
            max_riser = 190.0 if occ == "residential" else 150.0
            st_ok = st_w_m >= req_st_w and st.tread_mm >= req_tread and st.riser_mm <= max_riser and st.headroom_mm >= 2200.0
            checks.append(
                _make_check(
                    "TNCDBR_2019_R52_17",
                    f"Staircase Dimensions ({fl.name})",
                    "Passed" if st_ok else "Failed",
                    "TN CDBR 2019 Rule 52(17)",
                    "p.66-67",
                    f"W:{st_w_m:.2f}m, T:{st.tread_mm:.0f}mm, R:{st.riser_mm:.0f}mm",
                    f"W>={req_st_w:.2f}m, T>={req_tread:.0f}mm, R<={max_riser:.0f}mm",
                    "m/mm",
                    "Staircase width, tread, riser, and 2.2m headroom check.",
                    [st.id],
                )
            )

    # 7. Rainwater Harvesting (Rule 63 & Annexure XXII)
    checks.append(
        _make_check(
            "TNCDBR_2019_R63_RWH",
            "Rainwater Harvesting Provision",
            "Passed" if model.building.has_rainwater_harvesting else "Failed",
            "TN CDBR 2019 Rule 63(1) & Annexure XXII",
            "p.73, 198",
            "Provided" if model.building.has_rainwater_harvesting else "Not Provided",
            "Mandatory",
            "boolean",
            "Rainwater harvesting is mandatory for all premises in Tamil Nadu.",
            correction_preview=(
                None
                if model.building.has_rainwater_harvesting
                else {
                    "action": "enable_rwh",
                    "description": "Enable Rainwater Harvesting sump/recharge well provision in project.",
                }
            ),
        )
    )

    # 8. OSR Check (Rule 41)
    if plot_area <= 3000.0:
        checks.append(
            _make_check(
                "TNCDBR_2019_R41_OSR",
                "Community Recreational Space (OSR)",
                "Not Applicable",
                "TN CDBR 2019 Rule 41",
                "p.46",
                round(plot_area, 1),
                "> 3000",
                "sq.m",
                "Nil OSR reservation required for plots up to 3,000 sq.m.",
            )
        )
    else:
        checks.append(
            _make_check(
                "TNCDBR_2019_R41_OSR",
                "Community Recreational Space (OSR)",
                "Professional Review Required",
                "TN CDBR 2019 Rule 41",
                "p.46",
                round(plot_area, 1),
                "10% of area excluding roads",
                "sq.m",
                "Plot exceeds 3,000 sq.m; 10% OSR reservation (or guideline value in lieu up to 10,000 sq.m) must be verified on site plan.",
            )
        )

    # 9. Accessibility Check (Rule 43 & G.O. 194)
    if occ == "residential" and du <= 2 and plot_area <= 2000.0:
        checks.append(
            _make_check(
                "TNCDBR_2019_R43_ACC",
                "Barrier-Free Accessibility",
                "Not Applicable",
                "TN CDBR 2019 Rule 43",
                "p.47-48",
                "Private residential <= 2000 sq.m",
                "> 2000 sq.m / Public",
                "sq.m",
                "Rule 43 does not apply to private single-family residential buildings.",
            )
        )
    else:
        acc_ok = model.building.has_ramp_accessible
        checks.append(
            _make_check(
                "GO_194_2026_R43",
                "Barrier-Free Accessibility & Accessible Toilet",
                "Passed" if acc_ok else "Failed",
                "TN CDBR Rule 43 & G.O. 194 (10), (20)",
                "p.48-51 / G.O.p.7",
                "Provided" if acc_ok else "Missing",
                "Ramp 1.8m (1:12), Door 0.9m, Accessible WC + Grab Bars",
                "boolean",
                "Mandatory before Completion Certificate per G.O. 194 Annexure XXIII amendment.",
                correction_preview=(
                    None
                    if acc_ok
                    else {
                        "action": "enable_accessibility",
                        "description": "Add accessible ramp (1:12) and compliant barrier-free WC specification.",
                    }
                ),
            )
        )

    # 10. Professional Sign-off & Structural Audit Notice (Rule 8(5) & Rule 51)
    checks.append(
        _make_check(
            "TNCDBR_2019_R8_5_PROF",
            "Registered Professional Certification",
            "Professional Review Required",
            "TN CDBR 2019 Rule 8(5) & Annexure XIII",
            "p.18, 116",
            f"Height {height_m:.2f}m",
            "RA/RE + RSE/RCE/RQA as applicable",
            "boolean",
            "Automated software checks do not replace mandatory sign-off by Registered Architect/Engineer/Structural Engineer.",
        )
    )

    counts = {
        "passed": sum(1 for c in checks if c["status"] == "Passed"),
        "failed": sum(1 for c in checks if c["status"] == "Failed"),
        "missing_information": sum(1 for c in checks if c["status"] == "Missing Information"),
        "professional_review": sum(1 for c in checks if c["status"] == "Professional Review Required"),
        "not_applicable": sum(1 for c in checks if c["status"] == "Not Applicable"),
    }

    overall_status = (
        "Non-Compliant (Violations Detected)"
        if counts["failed"] > 0
        else ("Incomplete Information" if counts["missing_information"] > 0 else "Preliminary Checks Passed (Professional Verification Required)")
    )

    return {
        "rule_version": rule_version,
        "overall_status": overall_status,
        "disclaimer": (
            "VastuCAD provides deterministic pre-submission checks against verified Tamil Nadu Combined Development "
            "and Building Rules 2019 and G.O.(Ms).No.194 / G.O.(Ms).No.180 (2026). This does not constitute guaranteed "
            "government approval; final sanction rests with the Competent Authority and Registered Professionals."
        ),
        "metrics": metrics,
        "approval_authority": determine_approval_authority(model, metrics),
        "counts": counts,
        "checks": checks,
    }


def apply_correction_preview(model: BuildingModel, correction: Dict[str, Any]) -> BuildingModel:
    """Apply an accepted compliance correction preview to the BuildingModel."""
    updated = model.model_copy(deep=True)
    action = correction.get("action")
    if action == "set_plinth_height":
        updated.building.plinth_height_mm = float(correction.get("value_mm", 450))
    elif action == "enable_rwh":
        updated.building.has_rainwater_harvesting = True
    elif action == "enable_accessibility":
        updated.building.has_ramp_accessible = True
    elif action == "shift_building_inward":
        edge = correction.get("edge")
        delta = float(correction.get("delta_mm", 0))
        dx, dy = 0.0, 0.0
        if edge == "left":
            dx = delta
        elif edge == "right":
            dx = -delta
        elif edge == "front":
            rd = updated.plot.road_direction
            if rd in ("S", "SE", "SW"):
                dy = delta
            elif rd == "E":
                dx = -delta
            elif rd == "W":
                dx = delta
            else:
                dy = delta
        elif edge == "rear":
            rd = updated.plot.road_direction
            if rd in ("S", "SE", "SW"):
                dy = -delta
            elif rd == "E":
                dx = delta
            elif rd == "W":
                dx = -delta
            else:
                dy = -delta

        for fl in updated.building.floors:
            for w in fl.walls:
                w.start.x += dx
                w.start.y += dy
                w.end.x += dx
                w.end.y += dy
            for r in fl.rooms:
                for p in r.polygon_mm:
                    p.x += dx
                    p.y += dy
            for s in fl.slabs:
                for p in s.polygon_mm:
                    p.x += dx
                    p.y += dy
            for st in fl.stairs:
                st.position.x += dx
                st.position.y += dy
            for c in fl.columns:
                c.position.x += dx
                c.position.y += dy
            for f in fl.furniture:
                f.position_mm.x += dx
                f.position_mm.y += dy
    return updated
