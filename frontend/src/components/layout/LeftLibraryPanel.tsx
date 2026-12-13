import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronLeft, ChevronRight, Search, Box } from "lucide-react";
import { OBJECT_LIBRARY, CatalogItem } from "../../data/objectLibrary";
import { useProjectStore } from "../../store/useProjectStore";

export const LeftLibraryPanel: React.FC = () => {
  const { t, i18n } = useTranslation();
  const { model, setDraggingCatalogItem, addFurnitureFromCatalog } = useProjectStore();
  const [collapsed, setCollapsed] = useState(false);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<string>("all");

  const categories = [
    "all",
    "rooms",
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
  ];

  const filtered = OBJECT_LIBRARY.filter((item) => {
    const matchCat = category === "all" || item.category === category;
    const q = search.toLowerCase();
    const matchSearch =
      !q ||
      item.name.toLowerCase().includes(q) ||
      item.nameTa.toLowerCase().includes(q) ||
      item.category.toLowerCase().includes(q);
    return matchCat && matchSearch;
  });

  const handleQuickAdd = (item: CatalogItem) => {
    if (!model) return;
    const xs = model.plot.boundary_mm.map((p) => p.x);
    const ys = model.plot.boundary_mm.map((p) => p.y);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    addFurnitureFromCatalog(item, { x: cx, y: cy });
  };

  if (collapsed) {
    return (
      <div className="w-9 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col items-center py-2">
        <button onClick={() => setCollapsed(false)} className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    );
  }

  return (
    <aside className="w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col shrink-0">
      <div className="px-3 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-200">
          {t("workspace.library")}
        </span>
        <button onClick={() => setCollapsed(true)} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <ChevronLeft className="w-4 h-4" />
        </button>
      </div>

      <div className="p-2.5 space-y-2 border-b border-slate-200 dark:border-slate-800">
        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("workspace.searchLibrary")}
            className="w-full pl-8 pr-2 py-1.5 text-xs border rounded-md bg-slate-50 dark:bg-slate-800 dark:border-slate-700"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="w-full px-2 py-1.5 text-xs border rounded-md bg-slate-50 dark:bg-slate-800 dark:border-slate-700 capitalize"
        >
          {categories.map((c) => (
            <option key={c} value={c}>
              {c === "all" ? t("workspace.allCategories") : c}
            </option>
          ))}
        </select>
      </div>

      <div className="flex-1 overflow-y-auto p-2 grid grid-cols-2 gap-2 content-start">
        {filtered.map((item) => (
          <div
            key={item.id}
            draggable
            onDragStart={() => setDraggingCatalogItem(item)}
            onClick={() => handleQuickAdd(item)}
            title="Drag onto 2D/3D canvas or click to place"
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:border-teal-500 bg-slate-50/60 dark:bg-slate-800/50 cursor-grab active:cursor-grabbing flex flex-col items-center text-center gap-1.5 transition"
          >
            <div
              className="w-9 h-9 rounded flex items-center justify-center border border-slate-300 dark:border-slate-600"
              style={{ backgroundColor: item.color }}
            >
              <Box className="w-4 h-4 text-white drop-shadow" />
            </div>
            <div className="text-[11px] font-medium leading-tight text-slate-800 dark:text-slate-100">
              {i18n.language === "ta" ? item.nameTa : item.name}
            </div>
            <div className="text-[9px] text-slate-400">
              {(item.widthMm / 1000).toFixed(1)}×{(item.depthMm / 1000).toFixed(1)}m
            </div>
          </div>
        ))}
      </div>
    </aside>
  );
};
