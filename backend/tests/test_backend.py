import io
import cv2
import numpy as np
import ezdxf

from app.models.geometry import (
    BuildingMetadata,
    BuildingModel,
    Door,
    Floor,
    PlotMetadata,
    Point2D,
    Room,
    Wall,
    Window,
)
from app.services.compliance_engine import apply_correction_preview, validate_compliance
from app.services.geometry_engine import validate_geometry
from app.services.plan_generator import generate_plan_alternatives, parse_natural_language_requirements
from app.services.vastu_engine import evaluate_vastu
from app.services.cad_export import export_dxf_bytes, export_glb_bytes, export_pdf_bytes


def _sample_compliant_model() -> BuildingModel:
    return BuildingModel(
        project_name="Test Villa",
        plot=PlotMetadata(
            boundary_mm=[
                Point2D(x=0, y=0),
                Point2D(x=12192, y=0),
                Point2D(x=12192, y=18288),
                Point2D(x=0, y=18288),
            ],
            local_body="corporation",
            road_width_mm=9000,
            road_direction="N",
        ),
        building=BuildingMetadata(
            building_type="residential_house",
            occupancy_category="residential",
            dwelling_units=1,
            plinth_height_mm=450,
            has_rainwater_harvesting=True,
            floors=[
                Floor(
                    level=0,
                    name="Ground Floor",
                    walls=[
                        Wall(id="w1", start=Point2D(x=2000, y=2000), end=Point2D(x=10000, y=2000)),
                        Wall(id="w2", start=Point2D(x=10000, y=2000), end=Point2D(x=10000, y=12000)),
                        Wall(id="w3", start=Point2D(x=10000, y=12000), end=Point2D(x=2000, y=12000)),
                        Wall(id="w4", start=Point2D(x=2000, y=12000), end=Point2D(x=2000, y=2000)),
                    ],
                    rooms=[
                        Room(
                            id="r1",
                            name="Living Hall",
                            room_type="living",
                            polygon_mm=[
                                Point2D(x=2000, y=2000),
                                Point2D(x=10000, y=2000),
                                Point2D(x=10000, y=12000),
                                Point2D(x=2000, y=12000),
                            ],
                        )
                    ],
                    doors=[Door(id="d1", wall_id="w1", offset_mm=3000, width_mm=1000)],
                    windows=[Window(id="win1", wall_id="w2", offset_mm=4000, width_mm=1500)],
                )
            ],
        ),
    )


def test_geometry_validation_detects_overlapping_rooms_and_invalid_openings():
    m = _sample_compliant_model()
    assert validate_geometry(m)["valid"] is True

    # Add overlapping room & out-of-bounds door
    m.building.floors[0].rooms.append(
        Room(
            id="r2",
            name="Overlap Room",
            room_type="bedroom",
            polygon_mm=[
                Point2D(x=3000, y=3000),
                Point2D(x=7000, y=3000),
                Point2D(x=7000, y=7000),
                Point2D(x=3000, y=7000),
            ],
        )
    )
    m.building.floors[0].doors.append(Door(id="d_bad", wall_id="w1", offset_mm=7900, width_mm=1000))
    res = validate_geometry(m)
    assert res["valid"] is False
    codes = {e["code"] for e in res["errors"]}
    assert "OVERLAPPING_ROOMS" in codes
    assert "DOOR_OUTSIDE_WALL" in codes


def test_compliance_go_194_high_rise_threshold_and_go_180_delegation():
    m = _sample_compliant_model()
    # 19.0m is Non-High-Rise under G.O. 194 (2026.1) but High-Rise under 2019.1 (18.30m)
    m.building.floors[0].floor_to_floor_height_mm = 18600.0  # + 450mm plinth = 19.05m
    comp_2026 = validate_compliance(m, rule_version="2026.1")
    comp_2019 = validate_compliance(m, rule_version="2019.1")
    assert "Non-High-Rise" in comp_2026["checks"][0]["message"]
    assert "High-Rise" in comp_2019["checks"][0]["message"]

    # G.O. 180 delegation check
    m2 = _sample_compliant_model()
    comp_del = validate_compliance(m2)
    assert comp_del["approval_authority"]["delegated_to_local_body"] is True
    assert "Corporation / Municipality" in comp_del["approval_authority"]["authority"]


def test_compliance_violation_and_correction_preview():
    m = _sample_compliant_model()
    m.building.plinth_height_mm = 200.0  # Violates 0.45m Rule 52(1)
    m.building.has_rainwater_harvesting = False  # Violates Rule 63
    comp = validate_compliance(m)
    assert comp["counts"]["failed"] >= 2

    for chk in comp["checks"]:
        if chk["status"] == "Failed" and chk["correction_preview"]:
            m = apply_correction_preview(m, chk["correction_preview"])

    comp_after = validate_compliance(m)
    assert comp_after["counts"]["failed"] == 0


def test_plan_generator_feasible_and_impossible_layouts():
    res = generate_plan_alternatives({
        "plot_width": 40,
        "plot_length": 60,
        "unit": "ft",
        "bedrooms": 3,
        "bathrooms": 2,
        "road_width": 30,
        "floors": 1,
    })
    assert res["feasible"] is True
    assert 3 <= res["count"] <= 5

    # Impossible tiny plot
    imp = generate_plan_alternatives({
        "plot_width": 8,
        "plot_length": 10,
        "unit": "ft",
        "bedrooms": 3,
        "road_width": 30,
    })
    assert imp["feasible"] is False
    assert "setback" in imp["reason"].lower() or "envelope" in imp["reason"].lower()


def test_tamil_natural_language_parsing():
    parsed = parse_natural_language_requirements(
        "எனக்கு 40 × 60 அடி மனையில் மூன்று படுக்கையறைகள் கொண்ட வீட்டு வரைபடம் வேண்டும்."
    )
    assert parsed["plot_width"] == 40.0
    assert parsed["plot_length"] == 60.0
    assert parsed["unit"] == "ft"
    assert parsed["bedrooms"] == 3


def test_vastu_evaluation():
    m = _sample_compliant_model()
    v = evaluate_vastu(m, enabled=True)
    assert v["enabled"] is True
    assert 0 <= v["score"] <= 100


def test_dxf_pdf_glb_exports():
    import ezdxf

    m = _sample_compliant_model()
    dxf_b = export_dxf_bytes(m)
    assert b"SECTION" in dxf_b and b"A-WALL" in dxf_b

    doc = ezdxf.read(io.StringIO(dxf_b.decode("utf-8")))
    texts = [e.dxf.text for e in doc.modelspace().query("TEXT")]
    joined = "\n".join(texts)
    for expected in (
        "FRONT ELEVATION.",
        '%%USECTION "A-B"',
        "%%UFOUNDATION DETAILS",
        "%%UKEY PLAN",
        "%%UPRO. GROUND FLOOR PLAN.",
        "%%UAREA STATEMENT",
        "%%UJOINERY DETAILS",
        "%%UCOLOUR INDEX",
        "SPECIFICATIONS:",
        "PLAN SEPTIC TANK",
        "R.W.H. PIT",
    ):
        assert expected in joined, f"Missing expected TN approval sheet section: {expected}"
    assert "_PlotBoundary" in doc.layers and "_PropBldg" in doc.layers

    pdf_b = export_pdf_bytes(m, sheet_size="A3")
    assert pdf_b.startswith(b"%PDF")

    glb_b = export_glb_bytes(m, binary=True)
    assert glb_b.startswith(b"glTF")


def test_api_auth_org_isolation_and_crud(client):
    # Unauthorized access must be rejected
    r_unauth = client.get("/api/v1/projects")
    assert r_unauth.status_code == 401

    # Login with seeded demo architect
    r_login = client.post(
        "/api/v1/auth/login",
        json={"email": "architect@vastucad.in", "password": "VastuCAD@2026"},
    )
    assert r_login.status_code == 200
    token = r_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create project
    r_create = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Madurai Residence", "building_type": "residential_house"},
    )
    assert r_create.status_code == 201
    proj_id = r_create.json()["id"]

    # Register user in a second org and verify org isolation
    r_reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@studio.in",
            "password": "Password123!",
            "full_name": "Other Architect",
            "organization_name": "Other Studio",
        },
    )
    assert r_reg2.status_code == 200
    headers2 = {"Authorization": f"Bearer {r_reg2.json()['access_token']}"}
    r_iso = client.get(f"/api/v1/projects/{proj_id}", headers=headers2)
    assert r_iso.status_code == 404

    # Upload a synthetic floorplan PNG and convert
    img = np.ones((300, 400, 3), dtype=np.uint8) * 255
    cv2.rectangle(img, (40, 40), (360, 260), (0, 0, 0), 4)
    cv2.line(img, (200, 40), (200, 260), (0, 0, 0), 3)
    _, buf = cv2.imencode(".png", img)
    r_conv = client.post(
        "/api/v1/convert/upload-and-convert",
        headers=headers,
        files={"file": ("plan.png", io.BytesIO(buf.tobytes()), "image/png")},
    )
    assert r_conv.status_code == 200
    assert r_conv.json()["detected_counts"]["walls"] >= 2
    assert r_conv.json()["needs_calibration"] is True
