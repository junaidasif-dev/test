from fastapi import APIRouter, HTTPException
from backend.data_store import data_store

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/violations")
async def get_violations(limit: int = 50):
    try:
        items = await data_store.get_violations(limit)
        return {"items": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/notifications")
async def get_notifications(limit: int = 50):
    try:
        items = await data_store.get_notifications(limit)
        return {"items": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/violations")
async def clear_violations():
    """Clear all stored violations and related notifications."""
    try:
        deleted = await data_store.clear_violations()  # type: ignore[attr-defined]
        return {"deleted": deleted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
