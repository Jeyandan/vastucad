from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.models.db_models import User
from app.services.ai_assistant import interpret_architectural_command

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


class CommandRequest(BaseModel):
    command: str
    language: str = "en"


@router.post("/interpret")
def interpret_command(req: CommandRequest, current_user: User = Depends(get_current_user)):
    return interpret_architectural_command(req.command, language=req.language)
