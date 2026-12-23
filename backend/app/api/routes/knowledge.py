from fastapi import APIRouter

from app.api.dependencies import ServicesDep, UserDep
from app.schemas.api import KnowledgeHealthResponse, KnowledgeListResponse

router = APIRouter(prefix="/knowledge", tags=["Knowledge base"])


@router.get("/documents")
def documents(_: UserDep, services: ServicesDep) -> KnowledgeListResponse:
    return services.knowledge.documents()


@router.get("/health")
def health(_: UserDep, services: ServicesDep) -> KnowledgeHealthResponse:
    return services.knowledge.health()
