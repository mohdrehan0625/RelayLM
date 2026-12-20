"""Prompt optimization route."""

from fastapi import APIRouter, HTTPException, status

from app.models.schemas import OptimizeRequest, OptimizeResponse
from app.services.prompt_engine import optimize_prompt

router = APIRouter(tags=["optimize"])


@router.post("/optimize", response_model=OptimizeResponse)
async def optimize(request: OptimizeRequest) -> OptimizeResponse:
    """Optimize a prompt for the requested provider, model, and effort setting."""
    try:
        return await optimize_prompt(request)
    except NotImplementedError as error:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(error),
        ) from error
