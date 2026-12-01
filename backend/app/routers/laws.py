from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.deps import get_current_user
from app.schemas import LawMappingOut
from app.services import law_mapping

router = APIRouter(prefix="/laws", tags=["laws"], dependencies=[Depends(get_current_user)])


@router.get("/acts")
def list_acts() -> dict[str, dict[str, str]]:
    return law_mapping.acts()


@router.get("/lookup", response_model=LawMappingOut)
def lookup(code: str = Query(pattern="^(IPC|CrPC|IEA)$"), section: str = Query(min_length=1, max_length=20)) -> dict:
    mapping = law_mapping.lookup(code, section)
    if mapping is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Section {section} {code} is not in our verified table yet. "
            "Please check the official correspondence table.",
        )
    return mapping.to_dict()


@router.get("/search", response_model=list[LawMappingOut])
def search(q: str = Query(min_length=1, max_length=100)) -> list[dict]:
    return [m.to_dict() for m in law_mapping.search(q)]
