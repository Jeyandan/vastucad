"""Canonical Architectural Geometry Model for VastuCAD.

All coordinates, lengths, widths, heights, thicknesses, and offsets are stored
strictly in millimetres (mm) with stable string object IDs.
This single data model powers:
- AI drawing conversion
- Intelligent plan generation (OR-Tools CP-SAT + Shapely)
- 2D CAD Editor (React Konva)
- 3D Building Studio (Three.js / React Three Fiber)
- Vastu optimization engine
- Tamil Nadu Government Compliance Engine
- DXF / PDF / SVG / GLTF / GLB / JSON exports
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


def new_id(prefix: str = "obj") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


BuildingType = Literal[
    "residential_house",
    "villa",
    "apartment",
    "commercial",
    "office",
    "shopping_complex",
    "hotel",
    "factory",
    "warehouse",
    "industrial",
    "school",
    "college",
    "hospital",
    "public_building",
    "mixed_use",
]

LocalBodyType = Literal[
    "CMDA",
    "corporation",
    "municipality",
    "town_panchayat",
    "village_panchayat",
]

LandUseZone = Literal[
    "primary_residential",
    "mixed_residential",
    "commercial",
    "industrial",
    "special_hazardous_industrial",
    "institutional",
    "open_space_recreational",
    "urbanisable",
    "agricultural",
]

OccupancyCategory = Literal[
    "residential",
    "commercial",
    "industrial_cottage",
    "industrial_green_orange",
    "industrial_red",
    "institutional",
    "assembly",
    "hospital",
    "transport_terminal",
    "mixed",
]

Direction = Literal["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


class Point2D(BaseModel):
    x: float
    y: float


class MaterialSpec(BaseModel):
    id: str = Field(default_factory=lambda: new_id("mat"))
    name: str
    category: Literal["wall", "floor", "roof", "door", "window", "metal", "glass", "concrete", "wood"] = "wall"
    color: str = "#e2e8f0"
    roughness: float = 0.7
    metalness: float = 0.05
    texture_url: Optional[str] = None


class PlotMetadata(BaseModel):
    id: str = Field(default_factory=lambda: new_id("plot"))
    boundary_mm: List[Point2D] = Field(
        default_factory=lambda: [
            Point2D(x=0, y=0),
            Point2D(x=12192, y=0),
            Point2D(x=12192, y=18288),
            Point2D(x=0, y=18288),
        ]
    )
    survey_number: str = ""
    location: str = "Chennai, Tamil Nadu"
    local_body: LocalBodyType = "corporation"
    planning_authority: str = "CMDA / DTCP"
    land_use: LandUseZone = "primary_residential"
    plot_shape: Literal["rectangular", "irregular", "corner"] = "rectangular"
    road_width_mm: float = 9000.0
    road_direction: Direction = "N"
    secondary_road_width_mm: Optional[float] = None
    secondary_road_direction: Optional[Direction] = None
    north_angle_deg: float = 0.0  # 0 = +Y or top of canvas is North; clockwise degrees
    is_continuous_building_area: bool = False
    is_ews_area: bool = False
    is_aquifer_recharge_area: bool = False
    is_crz_area: bool = False
    is_heritage_zone: bool = False
    is_hill_station: bool = False
    near_waterbody_m: Optional[float] = None
    near_asi_monument_m: Optional[float] = None
    near_quarry_crusher_m: Optional[float] = None
    near_ht_lt_line_m: Optional[float] = None
    site_restrictions: List[str] = Field(default_factory=list)


class Wall(BaseModel):
    id: str = Field(default_factory=lambda: new_id("wall"))
    start: Point2D
    end: Point2D
    thickness_mm: float = 230.0
    height_mm: float = 3000.0
    is_exterior: bool = True
    is_load_bearing: bool = True
    material_id: Optional[str] = None
    color: str = "#f1f5f9"
    layer: str = "A-WALL"
    locked: bool = False


class Door(BaseModel):
    id: str = Field(default_factory=lambda: new_id("door"))
    wall_id: str
    offset_mm: float  # distance along wall from wall.start to door center
    width_mm: float = 900.0
    height_mm: float = 2100.0
    sill_mm: float = 0.0
    swing: Literal["left_in", "right_in", "left_out", "right_out", "sliding", "double"] = "left_in"
    door_type: Literal["single", "double", "sliding", "main_entrance", "fire_exit", "roller_shutter"] = "single"
    material_color: str = "#8b5a2b"
    open_angle_deg: float = 0.0
    layer: str = "A-DOOR"
    locked: bool = False


class Window(BaseModel):
    id: str = Field(default_factory=lambda: new_id("win"))
    wall_id: str
    offset_mm: float  # distance along wall from wall.start to window center
    width_mm: float = 1200.0
    height_mm: float = 1200.0
    sill_mm: float = 900.0
    window_type: Literal["casement", "sliding", "fixed", "ventilator", "louvered"] = "sliding"
    openable_ratio: float = 0.5  # For TN CDBR Rule 52(16) openable area calculation
    frame_color: str = "#475569"
    layer: str = "A-GLAZ"
    locked: bool = False


class Room(BaseModel):
    id: str = Field(default_factory=lambda: new_id("room"))
    name: str
    name_ta: Optional[str] = None
    room_type: str = "living"  # living, bedroom, kitchen, bathroom, wc, pooja, dining, office, classroom, ward, factory_floor, parking, etc.
    polygon_mm: List[Point2D]
    ceiling_height_mm: float = 3000.0
    floor_material_id: Optional[str] = None
    floor_color: str = "#e2e8f0"
    wall_color: str = "#f8fafc"
    is_habitable: bool = True
    is_air_conditioned: bool = False
    is_open_kitchen: bool = False
    occupant_load: Optional[int] = None
    layer: str = "A-AREA"
    locked: bool = False


class Staircase(BaseModel):
    id: str = Field(default_factory=lambda: new_id("stair"))
    position: Point2D
    width_mm: float = 1000.0
    length_mm: float = 3200.0
    rotation_deg: float = 0.0
    stair_type: Literal["straight", "l_shaped", "u_shaped", "spiral"] = "u_shaped"
    tread_mm: float = 250.0
    riser_mm: float = 175.0
    riser_count: int = 17
    headroom_mm: float = 2200.0
    handrail_both_sides: bool = True
    layer: str = "A-STRS"
    locked: bool = False


class Column(BaseModel):
    id: str = Field(default_factory=lambda: new_id("col"))
    position: Point2D
    width_mm: float = 300.0
    depth_mm: float = 300.0
    height_mm: float = 3000.0
    shape: Literal["rectangular", "circular"] = "rectangular"
    rotation_deg: float = 0.0
    layer: str = "S-COLS"
    locked: bool = False


class Slab(BaseModel):
    id: str = Field(default_factory=lambda: new_id("slab"))
    polygon_mm: List[Point2D]
    thickness_mm: float = 150.0
    elevation_mm: float = 0.0
    slab_type: Literal["floor", "plinth", "balcony", "terrace", "podium"] = "floor"
    material_color: str = "#cbd5e1"
    layer: str = "S-SLAB"


class Roof(BaseModel):
    id: str = Field(default_factory=lambda: new_id("roof"))
    polygon_mm: List[Point2D]
    roof_type: Literal["flat_rcc", "pitched", "gable", "hip", "shed"] = "flat_rcc"
    thickness_mm: float = 150.0
    parapet_height_mm: float = 1200.0
    pitch_deg: float = 0.0
    solar_reserved_area_sqm: float = 0.0
    rainwater_harvesting: bool = True
    material_color: str = "#94a3b8"
    layer: str = "A-ROOF"


class FurnitureObject(BaseModel):
    id: str = Field(default_factory=lambda: new_id("furn"))
    catalog_id: str
    name: str
    name_ta: Optional[str] = None
    category: Literal[
        "seating",
        "bedroom",
        "dining",
        "kitchen",
        "bathroom",
        "appliance",
        "lighting",
        "office",
        "commercial",
        "industrial",
        "exterior",
        "accessibility",
    ] = "seating"
    mount_type: Literal["floor", "wall", "ceiling", "furniture"] = "floor"
    host_id: Optional[str] = None  # wall_id or room_id
    position_mm: Point2D
    elevation_mm: float = 0.0
    width_mm: float = 1800.0
    depth_mm: float = 900.0
    height_mm: float = 850.0
    rotation_deg: float = 0.0
    color: str = "#475569"
    secondary_color: str = "#cbd5e1"
    animated: bool = False
    layer: str = "A-FURN"
    locked: bool = False


class DimensionAnnotation(BaseModel):
    id: str = Field(default_factory=lambda: new_id("dim"))
    start: Point2D
    end: Point2D
    offset_mm: float = 400.0
    label: Optional[str] = None
    layer: str = "A-ANNO-DIMS"


class TextAnnotation(BaseModel):
    id: str = Field(default_factory=lambda: new_id("txt"))
    position: Point2D
    text: str
    font_size_mm: float = 200.0
    rotation_deg: float = 0.0
    color: str = "#0f172a"
    layer: str = "A-ANNO-TEXT"


class Floor(BaseModel):
    id: str = Field(default_factory=lambda: new_id("floor"))
    level: int  # 0 = Ground/Stilt, 1 = First, -1 = Basement
    name: str = "Ground Floor"
    name_ta: str = "தரை தளம்"
    elevation_mm: float = 450.0  # Plinth height default 450mm per Rule 52(1)
    floor_to_floor_height_mm: float = 3000.0
    is_stilt: bool = False
    is_basement: bool = False
    walls: List[Wall] = Field(default_factory=list)
    rooms: List[Room] = Field(default_factory=list)
    doors: List[Door] = Field(default_factory=list)
    windows: List[Window] = Field(default_factory=list)
    stairs: List[Staircase] = Field(default_factory=list)
    columns: List[Column] = Field(default_factory=list)
    slabs: List[Slab] = Field(default_factory=list)
    furniture: List[FurnitureObject] = Field(default_factory=list)
    dimensions: List[DimensionAnnotation] = Field(default_factory=list)
    annotations: List[TextAnnotation] = Field(default_factory=list)


class ReferenceLayer(BaseModel):
    asset_id: Optional[str] = None
    file_url: Optional[str] = None
    opacity: float = 0.45
    visible: bool = True
    calibrated: bool = False
    mm_per_pixel: float = 10.0
    offset_x_mm: float = 0.0
    offset_y_mm: float = 0.0
    rotation_deg: float = 0.0


class BuildingMetadata(BaseModel):
    id: str = Field(default_factory=lambda: new_id("bldg"))
    name: str = "Main Building"
    building_type: BuildingType = "residential_house"
    occupancy_category: OccupancyCategory = "residential"
    dwelling_units: int = 1
    plinth_height_mm: float = 450.0
    parking_car_spaces: int = 1
    parking_two_wheeler_spaces: int = 2
    parking_lorry_spaces: int = 0
    ev_charging_ready: bool = False
    has_rainwater_harvesting: bool = True
    has_solar_water_heater: bool = False
    has_solar_pv: bool = False
    has_lift: bool = False
    has_ramp_accessible: bool = False
    sewage_system: Literal["municipal_sewer", "septic_tank", "stp"] = "septic_tank"
    roof: Optional[Roof] = None
    floors: List[Floor] = Field(default_factory=lambda: [Floor(level=0, name="Ground Floor", name_ta="தரை தளம்")])


class LayerConfig(BaseModel):
    name: str
    visible: bool = True
    locked: bool = False
    color: str = "#0f172a"


class BuildingModel(BaseModel):
    schema_version: str = "1.0.0"
    project_id: str = Field(default_factory=lambda: new_id("proj"))
    project_name: str = "Untitled VastuCAD Project"
    display_unit: Literal["mm", "m", "ft", "in"] = "ft"
    plot: PlotMetadata = Field(default_factory=PlotMetadata)
    building: BuildingMetadata = Field(default_factory=BuildingMetadata)
    materials: List[MaterialSpec] = Field(default_factory=list)
    layers: List[LayerConfig] = Field(
        default_factory=lambda: [
            LayerConfig(name="A-WALL", visible=True, color="#1e293b"),
            LayerConfig(name="A-DOOR", visible=True, color="#8b5a2b"),
            LayerConfig(name="A-GLAZ", visible=True, color="#0284c7"),
            LayerConfig(name="A-AREA", visible=True, color="#0d9488"),
            LayerConfig(name="A-STRS", visible=True, color="#6366f1"),
            LayerConfig(name="S-COLS", visible=True, color="#dc2626"),
            LayerConfig(name="A-FURN", visible=True, color="#475569"),
            LayerConfig(name="A-ANNO-DIMS", visible=True, color="#0f766e"),
            LayerConfig(name="A-ANNO-TEXT", visible=True, color="#0f172a"),
        ]
    )
    reference_layer: Optional[ReferenceLayer] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
