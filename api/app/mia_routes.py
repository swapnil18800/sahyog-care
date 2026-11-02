"""Anonymous read-only Mia route; booking writes reuse the protected booking API."""

from fastapi import APIRouter
from .mia_schemas import MiaMessage, MiaResponse
from .services import mia

router = APIRouter(prefix="/api/v1")


@router.post("/mia/message", response_model=MiaResponse)
def message(request: MiaMessage):
    return mia.message(request)
