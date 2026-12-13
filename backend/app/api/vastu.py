from fastapi import APIRouter, Depends, Query
from app.core.auth import get_current_user
from app.models.db_models import User
from app.models.geometry import BuildingModel
from app.services.vastu_engine import evaluate_vastu

router = APIRouter(prefix="/vastu", tags=["Vastu"])


@router.post("/evaluate")
def evaluate(
    model: BuildingModel,
    enabled: bool = Query(True),
    current_user: User = Depends(get_current_user),
):
    return evaluate_vastu(model, enabled=enabled)
