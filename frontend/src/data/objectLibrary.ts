import { FurnitureCategory } from "../types/geometry";

export interface CatalogItem {
  id: string;
  kind: "furniture" | "room_template" | "architectural";
  name: string;
  nameTa: string;
  category: FurnitureCategory | "rooms" | "structure";
  mountType: "floor" | "wall" | "ceiling" | "furniture";
  widthMm: number;
  depthMm: number;
  heightMm: number;
  elevationMm?: number;
  color: string;
  secondaryColor: string;
  animated?: boolean;
  roomType?: string;
}

export const OBJECT_LIBRARY: CatalogItem[] = [
  // Room Templates
  { id: "room_living", kind: "room_template", name: "Living Room", nameTa: "வரவேற்பறை", category: "rooms", mountType: "floor", widthMm: 4200, depthMm: 4800, heightMm: 3000, color: "#dbeafe", secondaryColor: "#1e293b", roomType: "living" },
  { id: "room_bedroom", kind: "room_template", name: "Bedroom", nameTa: "படுக்கையறை", category: "rooms", mountType: "floor", widthMm: 3300, depthMm: 3600, heightMm: 3000, color: "#e0e7ff", secondaryColor: "#1e293b", roomType: "bedroom" },
  { id: "room_kitchen", kind: "room_template", name: "Kitchen", nameTa: "சமையலறை", category: "rooms", mountType: "floor", widthMm: 2700, depthMm: 3000, heightMm: 3000, color: "#fef3c7", secondaryColor: "#1e293b", roomType: "kitchen" },
  { id: "room_pooja", kind: "room_template", name: "Pooja Room", nameTa: "பூஜை அறை", category: "rooms", mountType: "floor", widthMm: 1500, depthMm: 1800, heightMm: 3000, color: "#ffedd5", secondaryColor: "#1e293b", roomType: "pooja" },
  { id: "room_bath", kind: "room_template", name: "Bathroom & WC", nameTa: "குளியலறை", category: "rooms", mountType: "floor", widthMm: 1500, depthMm: 2100, heightMm: 2400, color: "#ccfbf1", secondaryColor: "#1e293b", roomType: "bathroom" },

  // Seating & Living
  { id: "sofa_3seat", kind: "furniture", name: "3-Seater Sofa", nameTa: "சோபா", category: "seating", mountType: "floor", widthMm: 2100, depthMm: 900, heightMm: 850, color: "#334155", secondaryColor: "#94a3b8" },
  { id: "tv_wall", kind: "furniture", name: "Television (Wall)", nameTa: "தொலைக்காட்சி", category: "appliance", mountType: "wall", widthMm: 1400, depthMm: 120, heightMm: 800, elevationMm: 1200, color: "#0f172a", secondaryColor: "#38bdf8" },
  { id: "curtains", kind: "furniture", name: "Window Curtains", nameTa: "திரைச்சீலை", category: "seating", mountType: "wall", widthMm: 1500, depthMm: 150, heightMm: 2100, elevationMm: 300, color: "#cbd5e1", secondaryColor: "#64748b" },

  // Bedroom
  { id: "bed_queen", kind: "furniture", name: "Queen Bed", nameTa: "இரட்டை கட்டில்", category: "bedroom", mountType: "floor", widthMm: 1650, depthMm: 2100, heightMm: 950, color: "#78350f", secondaryColor: "#f1f5f9" },
  { id: "wardrobe", kind: "furniture", name: "Wardrobe", nameTa: "அலமாரி", category: "bedroom", mountType: "floor", widthMm: 1800, depthMm: 600, heightMm: 2100, color: "#92400e", secondaryColor: "#d97706" },

  // Dining
  { id: "dining_set", kind: "furniture", name: "Dining Table & Chairs", nameTa: "உணவு மேசை", category: "dining", mountType: "floor", widthMm: 1800, depthMm: 1000, heightMm: 760, color: "#713f12", secondaryColor: "#d6d3d1" },

  // Kitchen & Appliances
  { id: "kitchen_cabinet", kind: "furniture", name: "Kitchen Cabinets", nameTa: "சமையலறை அலமாரி", category: "kitchen", mountType: "floor", widthMm: 2400, depthMm: 650, heightMm: 850, color: "#475569", secondaryColor: "#e2e8f0" },
  { id: "stove_gas", kind: "furniture", name: "Gas Stove", nameTa: "அடுப்பு", category: "kitchen", mountType: "furniture", widthMm: 750, depthMm: 450, heightMm: 150, elevationMm: 850, color: "#1e293b", secondaryColor: "#94a3b8" },
  { id: "kitchen_sink", kind: "furniture", name: "Kitchen Sink", nameTa: "சமையலறை சிங்க்", category: "kitchen", mountType: "floor", widthMm: 900, depthMm: 600, heightMm: 850, color: "#cbd5e1", secondaryColor: "#64748b" },
  { id: "fridge", kind: "furniture", name: "Refrigerator", nameTa: "குளிர்சாதன பெட்டி", category: "appliance", mountType: "floor", widthMm: 750, depthMm: 750, heightMm: 1750, color: "#94a3b8", secondaryColor: "#334155" },
  { id: "washing_machine", kind: "furniture", name: "Washing Machine", nameTa: "சலவை இயந்திரம்", category: "appliance", mountType: "floor", widthMm: 650, depthMm: 650, heightMm: 850, color: "#e2e8f0", secondaryColor: "#0f172a" },
  { id: "ac_split", kind: "furniture", name: "Split AC Unit", nameTa: "ஏசி", category: "appliance", mountType: "wall", widthMm: 1000, depthMm: 240, heightMm: 320, elevationMm: 2200, color: "#f8fafc", secondaryColor: "#64748b" },

  // Lighting & Ceiling
  { id: "ceiling_fan", kind: "furniture", name: "Ceiling Fan", nameTa: "மின்விசிறி", category: "lighting", mountType: "ceiling", widthMm: 1200, depthMm: 1200, heightMm: 350, elevationMm: 2650, color: "#cbd5e1", secondaryColor: "#0f172a", animated: true },
  { id: "ceiling_light", kind: "furniture", name: "Ceiling Light", nameTa: "விளக்கு", category: "lighting", mountType: "ceiling", widthMm: 450, depthMm: 450, heightMm: 120, elevationMm: 2880, color: "#fef08a", secondaryColor: "#94a3b8" },

  // Bathroom
  { id: "toilet_wc", kind: "furniture", name: "Water Closet (WC)", nameTa: "கழிவறை", category: "bathroom", mountType: "floor", widthMm: 450, depthMm: 700, heightMm: 750, color: "#ffffff", secondaryColor: "#cbd5e1" },
  { id: "washbasin", kind: "furniture", name: "Washbasin", nameTa: "கை கழுவும் தொட்டி", category: "bathroom", mountType: "wall", widthMm: 600, depthMm: 480, heightMm: 850, color: "#ffffff", secondaryColor: "#94a3b8" },
  { id: "shower", kind: "furniture", name: "Shower Unit", nameTa: "குளியல் ஷவர்", category: "bathroom", mountType: "wall", widthMm: 900, depthMm: 900, heightMm: 2100, color: "#bae6fd", secondaryColor: "#64748b" },

  // Office & Commercial
  { id: "office_desk", kind: "furniture", name: "Office Desk", nameTa: "அலுவலக மேசை", category: "office", mountType: "floor", widthMm: 1500, depthMm: 750, heightMm: 750, color: "#78350f", secondaryColor: "#334155" },
  { id: "computer_ws", kind: "furniture", name: "Computer Workstation", nameTa: "கணினி", category: "office", mountType: "furniture", widthMm: 700, depthMm: 400, heightMm: 450, elevationMm: 750, color: "#0f172a", secondaryColor: "#38bdf8" },
  { id: "reception_counter", kind: "furniture", name: "Reception Counter", nameTa: "வரவேற்பு மேசை", category: "commercial", mountType: "floor", widthMm: 2400, depthMm: 900, heightMm: 1100, color: "#0f766e", secondaryColor: "#f8fafc" },

  // Industrial
  { id: "cnc_machine", kind: "furniture", name: "Industrial Machine", nameTa: "தொழிற்சாலை இயந்திரம்", category: "industrial", mountType: "floor", widthMm: 2400, depthMm: 1600, heightMm: 1900, color: "#334155", secondaryColor: "#f59e0b" },
  { id: "conveyor", kind: "furniture", name: "Conveyor Belt", nameTa: "கன்வேயர்", category: "industrial", mountType: "floor", widthMm: 4000, depthMm: 900, heightMm: 900, color: "#475569", secondaryColor: "#0f172a" },
  { id: "storage_rack", kind: "furniture", name: "Storage Rack", nameTa: "சேமிப்பு அடுக்கு", category: "industrial", mountType: "floor", widthMm: 2400, depthMm: 900, heightMm: 2400, color: "#ea580c", secondaryColor: "#1e293b" },
  { id: "pallet", kind: "furniture", name: "Industrial Pallet", nameTa: "பேலட்", category: "industrial", mountType: "floor", widthMm: 1200, depthMm: 1000, heightMm: 180, color: "#a16207", secondaryColor: "#78350f" },
  { id: "workbench", kind: "furniture", name: "Workbench", nameTa: "பணிமேசை", category: "industrial", mountType: "floor", widthMm: 1800, depthMm: 800, heightMm: 900, color: "#64748b", secondaryColor: "#92400e" },

  // Exterior
  { id: "car_sedan", kind: "furniture", name: "Car (Parking)", nameTa: "கார்", category: "exterior", mountType: "floor", widthMm: 1900, depthMm: 4400, heightMm: 1500, color: "#1d4ed8", secondaryColor: "#0f172a" },
  { id: "tree_neem", kind: "furniture", name: "Tree", nameTa: "மரம்", category: "exterior", mountType: "floor", widthMm: 2200, depthMm: 2200, heightMm: 4200, color: "#15803d", secondaryColor: "#78350f" },
  { id: "plant_pot", kind: "furniture", name: "Potted Plant", nameTa: "செடி", category: "exterior", mountType: "floor", widthMm: 500, depthMm: 500, heightMm: 900, color: "#16a34a", secondaryColor: "#9a3412" },
  { id: "gate_main", kind: "furniture", name: "Compound Gate", nameTa: "பிரதான கேட்", category: "exterior", mountType: "floor", widthMm: 3600, depthMm: 200, heightMm: 1800, color: "#1e293b", secondaryColor: "#0d9488" },
];
