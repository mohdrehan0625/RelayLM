"""Context compression route."""

from fastapi import APIRouter, HTTPException, status

from app.models.schemas import CompressContextRequest, CompressContextResponse
from app.services.context_comp import prune_context

router = APIRouter(tags=["context"])


@router.post(
    "/compress-context",
    response_model=CompressContextResponse,
)
async def compress_context(request: CompressContextRequest) -> CompressContextResponse:
    """Prepare a reduced context that targets the requested token budget."""
    try:
        compressed = await prune_context(request.context, request.target_tokens)
    except NotImplementedError as error:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(error),
        ) from error
    return CompressContextResponse(
        compressed_context=compressed,
        target_tokens=request.target_tokens,
    )
