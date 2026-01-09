from fastapi import APIRouter, HTTPException, Depends

from semitree.ui.backend import services
from semitree.ui.backend.services import GraphService
from semitree.ui.backend.schemas import CoupleListItem, CoupleDetail

router = APIRouter()


@router.get("", response_model=list[CoupleListItem])
def list_couples(svc: GraphService = Depends(services.get_service)):
    return services.list_couples(svc)


@router.get("/{couple_id}", response_model=CoupleDetail)
def get_couple(couple_id: str, svc: GraphService = Depends(services.get_service)):
    result = services.get_couple(svc, couple_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Couple not found")
    return result
