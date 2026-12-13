from fastapi import APIRouter, Depends
from app.core.auth import get_current_user
from app.models.db_models import User
from app.models.geometry import BuildingModel
from app.services.geometry_engine import reconstruct_rooms_from_walls, validate_geometry

router = APIRouter(prefix="/geometry", tags=["Geometry"])


@router.post("/validate")
def validate_model_geometry(model: BuildingModel, current_user: User = Depends(get_current_user)):
    return validate_geometry(model)


@router.post("/reconstruct-rooms")
def reconstruct_rooms(model: BuildingModel, floor_level: int = 0, current_user: User = Depends(get_current_user)):
    fl = next((f for f in model.building.floors if f.level == floor_level), model.building.floors[0])
    rooms = reconstruct_rooms_from_walls(fl.walls)
    return {"floor_level": fl.level, "rooms": [r.model_dump() for r in rooms]}
