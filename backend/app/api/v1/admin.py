from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import AICallLog, User, UserRole
from app.schemas.admin import AICallLogOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/ai-logs", response_model=list[AICallLogOut])
async def list_ai_call_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    rows = await db.scalars(select(AICallLog).order_by(AICallLog.created_at.desc()).limit(limit))
    return list(rows)
