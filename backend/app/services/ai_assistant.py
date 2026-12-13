"""AI Architectural Assistant (English & Tamil) via Gemini Structured Outputs + Deterministic Fallback."""

from __future__ import annotations

import json
from typing import Any, Dict

from app.config import get_settings
from app.services.plan_generator import parse_natural_language_requirements


def interpret_architectural_command(command: str, language: str = "en") -> Dict[str, Any]:
    """Convert an English or Tamil natural-language architectural instruction into a validated operation."""
    settings = get_settings()

    if settings.gemini_api_key:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=settings.gemini_api_key)
            prompt = (
                "You are VastuCAD's architectural command parser. Convert the user's English or Tamil instruction "
                "into strict JSON with keys: action (one of: generate_plan, add_window, add_door, move_room_zone, "
                "check_compliance, evaluate_vastu, unknown), requires_confirmation (boolean), summary (string), "
                "and params (object). User instruction: " + command
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            parsed = json.loads(resp.text)
            parsed["provider"] = "gemini"
            return parsed
        except Exception:
            pass

    # Deterministic bilingual fallback
    lower = command.lower()
    if any(k in lower for k in ["விதிமீறல்", "compliance", "check rule", "சரிபார்க்க"]):
        return {
            "action": "check_compliance",
            "requires_confirmation": False,
            "summary": "Run Tamil Nadu CDBR 2019 & G.O. 194 compliance validation.",
            "params": {},
            "provider": "deterministic_bilingual",
        }
    if any(k in lower for k in ["ஜன்னல்", "window"]):
        return {
            "action": "add_window",
            "requires_confirmation": True,
            "summary": "Insert a standard 1200mm × 1200mm window on the selected wall.",
            "params": {"width_mm": 1200, "height_mm": 1200, "sill_mm": 900},
            "provider": "deterministic_bilingual",
        }
    if any(k in lower for k in ["சமையலறை", "kitchen", "தென்கிழக்கு", "southeast", "move"]):
        return {
            "action": "move_room_zone",
            "requires_confirmation": True,
            "summary": "Move Kitchen toward the South-East (Agni) zone if setbacks and plumbing allow.",
            "params": {"room_type": "kitchen", "target_zone": "SE"},
            "provider": "deterministic_bilingual",
        }
    if any(k in lower for k in ["வரைபடம்", "plan", "மனை", "plot", "bhk", "படுக்கையறை"]):
        parsed_params = parse_natural_language_requirements(command)
        return {
            "action": "generate_plan",
            "requires_confirmation": True,
            "summary": f"Generate building plan ({parsed_params['plot_width']}×{parsed_params['plot_length']} {parsed_params['unit']}, {parsed_params['bedrooms']} BHK).",
            "params": parsed_params,
            "provider": "deterministic_bilingual",
        }

    return {
        "action": "unknown",
        "requires_confirmation": False,
        "summary": "Could not map instruction to a specific CAD operation. Please specify plot size, room, or compliance check.",
        "params": {},
        "provider": "deterministic_bilingual",
    }
