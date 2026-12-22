"""Public checklist endpoints stay closed until expert verification."""
from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/checklists")
async def list_checklists():
    return {"checklists": [], "status": "pending_expert_review"}


@router.get("/checklists/{checklist_id}")
async def get_checklist(checklist_id: str):
    raise HTTPException(status_code=404, detail="No reviewed checklist available")
