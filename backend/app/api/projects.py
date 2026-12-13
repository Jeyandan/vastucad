from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_role
from app.db import get_db
from app.models.db_models import Project, ProjectRevision, User
from app.models.geometry import BuildingModel
from app.services.compliance_engine import validate_compliance
from app.services.vastu_engine import evaluate_vastu

router = APIRouter(prefix="/projects", tags=["Projects"])


class ProjectCreateRequest(BaseModel):
    name: str
    description: str = ""
    building_type: str = "residential_house"
    creation_method: str = "generated"
    local_body: str = "corporation"
    location: str = "Chennai, Tamil Nadu"
    geometry: Optional[Dict[str, Any]] = None


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    geometry: Optional[Dict[str, Any]] = None
    revision_note: str = "Manual save"
    create_revision: bool = True


def _get_org_project(project_id: str, org_id: str, db: Session, include_deleted: bool = False) -> Project:
    q = db.query(Project).filter(Project.id == project_id, Project.org_id == org_id)
    if not include_deleted:
        q = q.filter(Project.is_deleted.is_(False))
    proj = q.first()
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return proj


@router.get("")
def list_projects(
    search: Optional[str] = Query(None),
    building_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    include_deleted: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Project).filter(Project.org_id == current_user.org_id)
    if not include_deleted:
        q = q.filter(Project.is_deleted.is_(False))
    if search:
        q = q.filter(Project.name.ilike(f"%{search}%"))
    if building_type:
        q = q.filter(Project.building_type == building_type)
    if status_filter:
        q = q.filter(Project.status == status_filter)

    items = q.order_by(Project.updated_at.desc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "building_type": p.building_type,
            "creation_method": p.creation_method,
            "local_body": p.local_body,
            "location": p.location,
            "status": p.status,
            "is_deleted": p.is_deleted,
            "current_revision": p.current_revision,
            "compliance_summary": p.compliance_summary,
            "vastu_summary": p.vastu_summary,
            "created_at": p.created_at,
            "updated_at": p.updated_at,
        }
        for p in items
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(
    req: ProjectCreateRequest,
    current_user: User = Depends(require_role("admin", "architect", "engineer")),
    db: Session = Depends(get_db),
):
    if req.geometry:
        model = BuildingModel.model_validate(req.geometry)
        model.project_name = req.name
    else:
        model = BuildingModel(project_name=req.name)
        model.building.building_type = req.building_type  # type: ignore
        model.plot.local_body = req.local_body  # type: ignore
        model.plot.location = req.location

    comp = validate_compliance(model)
    vastu = evaluate_vastu(model)

    proj = Project(
        org_id=current_user.org_id,
        created_by=current_user.id,
        name=req.name,
        description=req.description,
        building_type=model.building.building_type,
        creation_method=req.creation_method,
        local_body=model.plot.local_body,
        location=model.plot.location,
        geometry_json=model.model_dump(),
        compliance_summary={"overall_status": comp["overall_status"], "counts": comp["counts"]},
        vastu_summary={"score": vastu.get("score")},
        current_revision=1,
    )
    db.add(proj)
    db.flush()

    model.project_id = proj.id
    proj.geometry_json = model.model_dump()

    rev = ProjectRevision(
        project_id=proj.id,
        revision_number=1,
        note="Initial creation",
        created_by=current_user.id,
        geometry_json=proj.geometry_json,
    )
    db.add(rev)
    db.commit()
    db.refresh(proj)

    return {
        "id": proj.id,
        "name": proj.name,
        "building_type": proj.building_type,
        "geometry": proj.geometry_json,
        "compliance_summary": proj.compliance_summary,
        "vastu_summary": proj.vastu_summary,
        "current_revision": proj.current_revision,
    }


@router.get("/{project_id}")
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    p = _get_org_project(project_id, current_user.org_id, db)
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "building_type": p.building_type,
        "creation_method": p.creation_method,
        "local_body": p.local_body,
        "location": p.location,
        "status": p.status,
        "current_revision": p.current_revision,
        "geometry": p.geometry_json,
        "compliance_summary": p.compliance_summary,
        "vastu_summary": p.vastu_summary,
        "created_at": p.created_at,
        "updated_at": p.updated_at,
    }


@router.put("/{project_id}")
def update_project(
    project_id: str,
    req: ProjectUpdateRequest,
    current_user: User = Depends(require_role("admin", "architect", "engineer")),
    db: Session = Depends(get_db),
):
    p = _get_org_project(project_id, current_user.org_id, db)
    if req.name is not None:
        p.name = req.name
    if req.description is not None:
        p.description = req.description
    if req.status is not None:
        p.status = req.status
    if req.geometry is not None:
        model = BuildingModel.model_validate(req.geometry)
        model.project_id = p.id
        model.project_name = p.name
        p.building_type = model.building.building_type
        p.local_body = model.plot.local_body
        p.location = model.plot.location
        p.geometry_json = model.model_dump()

        comp = validate_compliance(model)
        vastu = evaluate_vastu(model)
        p.compliance_summary = {"overall_status": comp["overall_status"], "counts": comp["counts"]}
        p.vastu_summary = {"score": vastu.get("score")}

        if req.create_revision:
            p.current_revision += 1
            db.add(
                ProjectRevision(
                    project_id=p.id,
                    revision_number=p.current_revision,
                    note=req.revision_note,
                    created_by=current_user.id,
                    geometry_json=p.geometry_json,
                )
            )

    db.commit()
    db.refresh(p)
    return {
        "id": p.id,
        "name": p.name,
        "current_revision": p.current_revision,
        "compliance_summary": p.compliance_summary,
        "vastu_summary": p.vastu_summary,
        "updated_at": p.updated_at,
    }


@router.post("/{project_id}/duplicate")
def duplicate_project(
    project_id: str,
    current_user: User = Depends(require_role("admin", "architect", "engineer")),
    db: Session = Depends(get_db),
):
    src = _get_org_project(project_id, current_user.org_id, db)
    copy_name = f"{src.name} (Copy)"
    dup = Project(
        org_id=current_user.org_id,
        created_by=current_user.id,
        name=copy_name,
        description=src.description,
        building_type=src.building_type,
        creation_method=src.creation_method,
        local_body=src.local_body,
        location=src.location,
        geometry_json=src.geometry_json,
        compliance_summary=src.compliance_summary,
        vastu_summary=src.vastu_summary,
        current_revision=1,
    )
    db.add(dup)
    db.flush()
    geom = dict(dup.geometry_json)
    geom["project_id"] = dup.id
    geom["project_name"] = copy_name
    dup.geometry_json = geom
    db.add(
        ProjectRevision(
            project_id=dup.id,
            revision_number=1,
            note=f"Duplicated from {src.name}",
            created_by=current_user.id,
            geometry_json=dup.geometry_json,
        )
    )
    db.commit()
    db.refresh(dup)
    return {"id": dup.id, "name": dup.name}


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    current_user: User = Depends(require_role("admin", "architect")),
    db: Session = Depends(get_db),
):
    p = _get_org_project(project_id, current_user.org_id, db)
    p.is_deleted = True
    db.commit()
    return {"deleted": True, "id": p.id}


@router.post("/{project_id}/restore")
def restore_deleted_project(
    project_id: str,
    current_user: User = Depends(require_role("admin", "architect")),
    db: Session = Depends(get_db),
):
    p = _get_org_project(project_id, current_user.org_id, db, include_deleted=True)
    p.is_deleted = False
    db.commit()
    return {"restored": True, "id": p.id}


@router.get("/{project_id}/revisions")
def list_revisions(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    p = _get_org_project(project_id, current_user.org_id, db)
    revs = (
        db.query(ProjectRevision)
        .filter(ProjectRevision.project_id == p.id)
        .order_by(ProjectRevision.revision_number.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "revision_number": r.revision_number,
            "note": r.note,
            "created_by": r.created_by,
            "created_at": r.created_at,
        }
        for r in revs
    ]


@router.post("/{project_id}/revisions/{revision_number}/restore")
def restore_revision(
    project_id: str,
    revision_number: int,
    current_user: User = Depends(require_role("admin", "architect", "engineer")),
    db: Session = Depends(get_db),
):
    p = _get_org_project(project_id, current_user.org_id, db)
    rev = (
        db.query(ProjectRevision)
        .filter(ProjectRevision.project_id == p.id, ProjectRevision.revision_number == revision_number)
        .first()
    )
    if not rev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Revision not found")

    p.geometry_json = rev.geometry_json
    p.current_revision += 1
    db.add(
        ProjectRevision(
            project_id=p.id,
            revision_number=p.current_revision,
            note=f"Restored from revision #{revision_number}",
            created_by=current_user.id,
            geometry_json=rev.geometry_json,
        )
    )
    db.commit()
    return {"restored_revision": revision_number, "current_revision": p.current_revision, "geometry": p.geometry_json}
