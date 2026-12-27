from fastapi import APIRouter

from app.agents.catalog import AGENT_CATALOG
from app.schemas.common import AgentCatalogItem

router = APIRouter(tags=["meta"])


@router.get("/agents", response_model=list[AgentCatalogItem])
async def list_agents() -> list[AgentCatalogItem]:
    """Return the versioned Cognify agent catalogue.

    Note: Auth dependency will be enforced across all /v1 routes in Phase 3.
    """
    return AGENT_CATALOG

