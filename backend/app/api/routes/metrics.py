from fastapi import APIRouter, Depends

from app.api.deps import get_user_reader

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/", dependencies=[Depends(get_user_reader)])
def read_metrics() -> dict[str, str]:
    return {"status": "Metrics are coming soon"}
