"""Couples API routes."""

from fastapi import APIRouter, HTTPException

from semitree.ui.backend import services
from semitree.ui.backend.schemas import CoupleListItem, CoupleDetail

router = APIRouter()


@router.get("", response_model=list[CoupleListItem])
def list_couples():
    """List all couples with their source completion status."""
    return services.list_couples()


@router.get("/{couple_id}", response_model=CoupleDetail)
def get_couple(couple_id: str):
    """Get detailed view of a couple with all sources."""
    result = services.get_couple(couple_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Couple not found")
    return result
