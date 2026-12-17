from fastapi import APIRouter, HTTPException
from services.location_service import search_locations

router = APIRouter(prefix="/api/locations", tags=["locations"])

@router.get("/search")
def search(query: str):
    if not query or len(query.strip()) < 2:
        raise HTTPException(422, "query must contain at least two characters")
    return search_locations(query.strip())
