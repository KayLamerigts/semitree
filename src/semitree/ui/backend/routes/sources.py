"""Sources API routes."""

from fastapi import APIRouter

from semitree.ui.backend import services
from semitree.ui.backend.schemas import AddSourceRequest, AddSourceResponse, CandidateResponse

router = APIRouter()


@router.post("/add-url", response_model=AddSourceResponse)
def add_source_by_url(request: AddSourceRequest):
    """Add a source by openarchieven URL.

    Fetches from OA API -> parses to Source -> saves to JSON -> updates in-memory graph.
    """
    success, message, source_id = services.add_source_by_url(
        url=request.url,
        couple_id=request.couple_id,
        slot=request.slot,
    )
    return AddSourceResponse(
        success=success,
        message=message,
        source_id=source_id,
    )


@router.get("/candidates/{couple_id}/{slot}", response_model=list[CandidateResponse])
def get_candidates(couple_id: str, slot: str):
    """Search for candidate sources for a slot.

    Searches OpenArchieven for records matching the person and event type.
    Returns ranked candidates (known places first, then by date proximity).
    """
    return services.search_candidates(couple_id, slot)
