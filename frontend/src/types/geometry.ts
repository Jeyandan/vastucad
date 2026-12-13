export type BuildingType =
  | "residential_house"
  | "villa"
  | "apartment"
  | "commercial"
  | "office"
  | "shopping_complex"
  | "hotel"
  | "factory"
  | "warehouse"
  | "industrial"
  | "school"
  | "college"
  | "hospital"
  | "public_building"
  | "mixed_use";

export type LocalBodyType =
  | "CMDA"
  | "corporation"
  | "municipality"
  | "town_panchayat"
  | "village_panchayat";

export type LandUseZone =
  | "primary_residential"
  | "mixed_residential"
  | "commercial"
  | "industrial"
  | "special_hazardous_industrial"
  | "institutional"
  | "open_space_recreational"
  | "urbanisable"
  | "agricultural";

export type Direction = "N" | "NE" | "E" | "SE" | "S" | "SW" | "W" | "NW";
export type LengthUnit = "mm" | "m" | "ft" | "in";

export interface Point2D {
  x: number;
  y: number;
}

export interface Wall {
  id: string;
  start: Point2D;
  end: Point2D;
  thickness_mm: number;
  height_mm: number;
  is_exterior: boolean;
  is_load_bearing: boolean;
  material_id?: string | null;
  color: string;
  layer: string;
  locked: boolean;
}

export interface Door {
  id: string;
  wall_id: string;
  offset_mm: number;
  width_mm: number;
  height_mm: number;
  sill_mm: number;
  swing: "left_in" | "right_in" | "left_out" | "right_out" | "sliding" | "double";
  door_type: "single" | "double" | "sliding" | "main_entrance" | "fire_exit" | "roller_shutter";
  material_color: string;
  open_angle_deg: number;
  layer: string;
  locked: boolean;
}

export interface WindowOpening {
  id: string;
  wall_id: string;
  offset_mm: number;
  width_mm: number;
  height_mm: number;
  sill_mm: number;
  window_type: "casement" | "sliding" | "fixed" | "ventilator" | "louvered";
  openable_ratio: number;
  frame_color: string;
  layer: string;
  locked: boolean;
}

export interface Room {
  id: string;
  name: string;
  name_ta?: string | null;
  room_type: string;
  polygon_mm: Point2D[];
  ceiling_height_mm: number;
  floor_material_id?: string | null;
  floor_color: string;
  wall_color: string;
  is_habitable: boolean;
  is_air_conditioned: boolean;
  is_open_kitchen: boolean;
  occupant_load?: number | null;
  layer: string;
  locked: boolean;
}

export interface Staircase {
  id: string;
  position: Point2D;
  width_mm: number;
  length_mm: number;
  rotation_deg: number;
  stair_type: "straight" | "l_shaped" | "u_shaped" | "spiral";
  tread_mm: number;
  riser_mm: number;
  riser_count: number;
  headroom_mm: number;
  handrail_both_sides: boolean;
  layer: string;
  locked: boolean;
}

export interface Column {
  id: string;
  position: Point2D;
  width_mm: number;
  depth_mm: number;
  height_mm: number;
  shape: "rectangular" | "circular";
  rotation_deg: number;
  layer: string;
  locked: boolean;
}

export interface Slab {
  id: string;
  polygon_mm: Point2D[];
  thickness_mm: number;
  elevation_mm: number;
  slab_type: "floor" | "plinth" | "balcony" | "terrace" | "podium";
  material_color: string;
  layer: string;
}

export interface Roof {
  id: string;
  polygon_mm: Point2D[];
  roof_type: "flat_rcc" | "pitched" | "gable" | "hip" | "shed";
  thickness_mm: number;
  parapet_height_mm: number;
  pitch_deg: number;
  solar_reserved_area_sqm: number;
  rainwater_harvesting: boolean;
  material_color: string;
  layer: string;
}

export type FurnitureCategory =
  | "seating"
  | "bedroom"
  | "dining"
  | "kitchen"
  | "bathroom"
  | "appliance"
  | "lighting"
  | "office"
  | "commercial"
  | "industrial"
  | "exterior"
  | "accessibility";

export interface FurnitureObject {
  id: string;
  catalog_id: string;
  name: string;
  name_ta?: string | null;
  category: FurnitureCategory;
  mount_type: "floor" | "wall" | "ceiling" | "furniture";
  host_id?: string | null;
  position_mm: Point2D;
  elevation_mm: number;
  width_mm: number;
  depth_mm: number;
  height_mm: number;
  rotation_deg: number;
  color: string;
  secondary_color: string;
  animated: boolean;
  layer: string;
  locked: boolean;
}

export interface DimensionAnnotation {
  id: string;
  start: Point2D;
  end: Point2D;
  offset_mm: number;
  label?: string | null;
  layer: string;
}

export interface TextAnnotation {
  id: string;
  position: Point2D;
  text: string;
  font_size_mm: number;
  rotation_deg: number;
  color: string;
  layer: string;
}

export interface Floor {
  id: string;
  level: number;
  name: string;
  name_ta: string;
  elevation_mm: number;
  floor_to_floor_height_mm: number;
  is_stilt: boolean;
  is_basement: boolean;
  walls: Wall[];
  rooms: Room[];
  doors: Door[];
  windows: WindowOpening[];
  stairs: Staircase[];
  columns: Column[];
  slabs: Slab[];
  furniture: FurnitureObject[];
  dimensions: DimensionAnnotation[];
  annotations: TextAnnotation[];
}

export interface PlotMetadata {
  id: string;
  boundary_mm: Point2D[];
  survey_number: string;
  location: string;
  local_body: LocalBodyType;
  planning_authority: string;
  land_use: LandUseZone;
  plot_shape: "rectangular" | "irregular" | "corner";
  road_width_mm: number;
  road_direction: Direction;
  secondary_road_width_mm?: number | null;
  secondary_road_direction?: Direction | null;
  north_angle_deg: number;
  is_continuous_building_area: boolean;
  is_ews_area: boolean;
  is_aquifer_recharge_area: boolean;
  is_crz_area: boolean;
  is_heritage_zone: boolean;
  is_hill_station: boolean;
  site_restrictions: string[];
}

export interface ReferenceLayer {
  asset_id?: string | null;
  file_url?: string | null;
  opacity: number;
  visible: boolean;
  calibrated: boolean;
  mm_per_pixel: number;
  offset_x_mm: number;
  offset_y_mm: number;
  rotation_deg: number;
}

export interface LayerConfig {
  name: string;
  visible: boolean;
  locked: boolean;
  color: string;
}

export interface BuildingModel {
  schema_version: string;
  project_id: string;
  project_name: string;
  display_unit: LengthUnit;
  plot: PlotMetadata;
  building: {
    id: string;
    name: string;
    building_type: BuildingType;
    occupancy_category: string;
    dwelling_units: number;
    plinth_height_mm: number;
    parking_car_spaces: number;
    parking_two_wheeler_spaces: number;
    parking_lorry_spaces: number;
    ev_charging_ready: boolean;
    has_rainwater_harvesting: boolean;
    has_solar_water_heater: boolean;
    has_solar_pv: boolean;
    has_lift: boolean;
    has_ramp_accessible: boolean;
    sewage_system: "municipal_sewer" | "septic_tank" | "stp";
    roof?: Roof | null;
    floors: Floor[];
  };
  materials: any[];
  layers: LayerConfig[];
  reference_layer?: ReferenceLayer | null;
  metadata: Record<string, any>;
}
