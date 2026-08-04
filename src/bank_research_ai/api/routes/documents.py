"""Document catalogue endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from bank_research_ai.api.dependencies import require_api_key
from bank_research_ai.document_registry import load_registry

router = APIRouter(prefix="/api/v1", tags=["documents"], dependencies=[Depends(require_api_key)])


@router.get("/documents")
def documents():
    return [record.model_dump() for record in load_registry()]


@router.get("/documents/{document_id}")
def document(document_id: str):
    match = next((record for record in load_registry() if record.document_id == document_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Document not found")
    return match.model_dump()


@router.get("/companies")
def companies():
    return [
        {"slug": "barclays", "name": "Barclays"},
        {"slug": "hsbc", "name": "HSBC Holdings"},
        {"slug": "lloyds", "name": "Lloyds Banking Group"},
        {"slug": "natwest", "name": "NatWest Group"},
        {"slug": "standard_chartered", "name": "Standard Chartered"},
    ]


@router.get("/years")
def years():
    return [2023, 2024, 2025]
