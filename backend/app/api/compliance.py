from typing import Any, Dict
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.db import get_db
from app.models.db_models import RegulatoryRule, User
from app.models.geometry import BuildingModel
from app.services.compliance_engine import apply_correction_preview, validate_compliance

router = APIRouter(prefix="/compliance", tags=["Compliance"])


class ApplyCorrectionRequest(BaseModel):
    model: BuildingModel
    correction: Dict[str, Any]


@router.post("/validate")
def check_compliance(
    model: BuildingModel,
    rule_version: str = Query("2026.1"),
    current_user: User = Depends(get_current_user),
):
    return validate_compliance(model, rule_version=rule_version)


@router.post("/apply-correction")
def apply_correction(req: ApplyCorrectionRequest, current_user: User = Depends(get_current_user)):
    updated = apply_correction_preview(req.model, req.correction)
    report = validate_compliance(updated)
    return {"model": updated.model_dump(), "compliance": report}


@router.get("/rules")
def list_rules(
    include_superseded: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(RegulatoryRule)
    if not include_superseded:
        q = q.filter(RegulatoryRule.is_active.is_(True))
    rules = q.all()
    return [
        {
            "id": r.id,
            "rule_code": r.rule_code,
            "version": r.version,
            "source_document": r.source_document,
            "page_number": r.page_number,
            "effective_date": r.effective_date,
            "jurisdiction": r.jurisdiction,
            "occupancy": r.occupancy,
            "applicability": r.applicability,
            "parameter_name": r.parameter_name,
            "permitted_value": r.permitted_value,
            "unit": r.unit,
            "exceptions": r.exceptions,
            "verification_status": r.verification_status,
            "is_active": r.is_active,
            "supersedes_rule_code": r.supersedes_rule_code,
        }
        for r in rules
    ]
