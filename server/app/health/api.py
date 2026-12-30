"""The public health check for uptime monitors and deploys."""

from fastapi import APIRouter, Request, Response

from app.health.models import Health

router = APIRouter(prefix="/api", tags=["health"])


@router.head("/health")  # what many uptime monitors send
@router.get("/health")
async def health(request: Request, response: Response) -> Health:
    """200 when the database answers, 503 when it does not."""
    works = await request.app.state.database_check.works()
    response.status_code = 200 if works else 503
    response.headers["Cache-Control"] = "no-store"
    state = "ok" if works else "unavailable"
    return Health(status=state, database=state, commit=request.app.state.settings.commit)
