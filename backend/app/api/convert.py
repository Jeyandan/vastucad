import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.auth import get_current_user
from app.db import get_db
from app.models.db_models import UploadedAsset, User
from app.models.geometry import BuildingModel
from app.services.drawing_converter import calibrate_model_scale, convert_uploaded_drawing

router = APIRouter(prefix="/convert", tags=["Drawing Conversion"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf", ".svg", ".dxf", ".dwg"}


class CalibrationRequest(BaseModel):
    model: BuildingModel
    pixel_distance: float
    real_distance_mm: float


@router.post("/upload-and-convert")
async def upload_and_convert(
    file: UploadFile = File(...),
    mm_per_pixel: Optional[float] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename missing")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    settings = get_settings()
    org_dir = Path(settings.upload_dir) / current_user.org_id
    org_dir.mkdir(parents=True, exist_ok=True)

    asset_id = f"asset_{uuid.uuid4().hex[:12]}"
    safe_name = f"{asset_id}{ext}"
    dest = org_dir / safe_name

    with open(dest, "wb") as out:
        shutil.copyfileobj(file.file, out)

    size_bytes = dest.stat().st_size
    asset = UploadedAsset(
        id=asset_id,
        org_id=current_user.org_id,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        file_path=str(dest),
        size_bytes=size_bytes,
        uploaded_by=current_user.id,
    )
    db.add(asset)
    db.commit()

    file_url = f"/api/v1/convert/assets/{asset_id}"
    try:
        result = convert_uploaded_drawing(
            file_path=str(dest),
            filename=file.filename,
            asset_id=asset_id,
            file_url=file_url,
            mm_per_pixel=mm_per_pixel,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    return {
        "asset_id": asset_id,
        "filename": file.filename,
        **result,
    }


@router.post("/calibrate")
def calibrate_scale(req: CalibrationRequest, current_user: User = Depends(get_current_user)):
    try:
        updated = calibrate_model_scale(req.model, req.pixel_distance, req.real_distance_mm)
        return {"model": updated.model_dump()}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/assets/{asset_id}")
def get_asset(
    asset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = (
        db.query(UploadedAsset)
        .filter(UploadedAsset.id == asset_id, UploadedAsset.org_id == current_user.org_id)
        .first()
    )
    if not asset or not os.path.exists(asset.file_path):
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(asset.file_path, media_type=asset.content_type, filename=asset.filename)
