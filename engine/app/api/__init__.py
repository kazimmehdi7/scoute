"""HTTP endpoints, one module per area."""
from fastapi import APIRouter

from . import account, admin, billing, monitoring, opportunities, search, workspaces

router = APIRouter(prefix="/api")
for module in (admin, account, workspaces, opportunities, search, monitoring, billing):
    router.include_router(module.router)
