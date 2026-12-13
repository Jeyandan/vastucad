from typing import Any, Dict
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.models.db_models import User
from app.services.plan_generator import (
    generate_plan_alternatives,
    parse_natural_language_requirements,
)

router = APIRouter(prefix="/generate", tags=["Plan Generation"])


class PromptParseRequest(BaseModel):
    prompt: str


@router.post("/plans")
def generate_plans(params: Dict[str, Any], current_user: User = Depends(get_current_user)):
    return generate_plan_alternatives(params)


@router.post("/parse-prompt")
def parse_prompt(req: PromptParseRequest, current_user: User = Depends(get_current_user)):
    return parse_natural_language_requirements(req.prompt)
