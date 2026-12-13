from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.core.auth import get_current_user
from app.models.db_models import User
from app.models.geometry import BuildingModel
from app.services.cad_export import (
    SheetSize,
    export_dxf_bytes,
    export_glb_bytes,
    export_pdf_bytes,
    export_png_bytes,
    export_svg_bytes,
    generate_approval_checklist,
)

router = APIRouter(prefix="/exports", tags=["Exports"])


@router.post("/dxf")
def export_dxf(
    model: BuildingModel,
    authority_profile: str = Query("TN_CMDA_DTCP"),
    current_user: User = Depends(get_current_user),
):
    data = export_dxf_bytes(model, authority_profile=authority_profile)
    return Response(
        content=data,
        media_type="application/dxf",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}.dxf"'},
    )


@router.post("/dwg")
def export_dwg_info(model: BuildingModel, current_user: User = Depends(get_current_user)):
    raise HTTPException(
        status_code=501,
        detail=(
            "Native DWG export requires a licensed ODA File Converter / Teigha integration. "
            "VastuCAD never renames DXF files to DWG. Please export DXF or configure ODA_CONVERTER_PATH."
        ),
    )


@router.post("/pdf")
def export_pdf(
    model: BuildingModel,
    sheet_size: SheetSize = Query("A3"),
    current_user: User = Depends(get_current_user),
):
    data = export_pdf_bytes(model, sheet_size=sheet_size)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}_{sheet_size}.pdf"'},
    )


@router.post("/svg")
def export_svg(
    model: BuildingModel,
    floor_level: int = Query(0),
    current_user: User = Depends(get_current_user),
):
    data = export_svg_bytes(model, floor_level=floor_level)
    return Response(
        content=data,
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}.svg"'},
    )


@router.post("/png")
def export_png(
    model: BuildingModel,
    floor_level: int = Query(0),
    current_user: User = Depends(get_current_user),
):
    data = export_png_bytes(model, floor_level=floor_level)
    return Response(
        content=data,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}.png"'},
    )


@router.post("/glb")
def export_glb(model: BuildingModel, current_user: User = Depends(get_current_user)):
    data = export_glb_bytes(model, binary=True)
    return Response(
        content=data,
        media_type="model/gltf-binary",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}.glb"'},
    )


@router.post("/gltf")
def export_gltf(model: BuildingModel, current_user: User = Depends(get_current_user)):
    data = export_glb_bytes(model, binary=False)
    return Response(
        content=data,
        media_type="model/gltf+json",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}.gltf"'},
    )


@router.post("/json")
def export_json(model: BuildingModel, current_user: User = Depends(get_current_user)):
    return Response(
        content=model.model_dump_json(indent=2).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{model.project_name}.vastucad.json"'},
    )


@router.post("/approval-checklist")
def approval_checklist(model: BuildingModel, current_user: User = Depends(get_current_user)):
    return generate_approval_checklist(model)
