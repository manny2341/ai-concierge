from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    auth,
    billing,
    chat,
    conversations,
    documents,
    facilities,
    gdpr,
    health,
    invites,
    properties,
    rag,
    recommendations,
    reconstructions,
    rooms,
    scoring_config,
    tenants,
    viewings,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(tenants.router)
api_router.include_router(invites.router)
api_router.include_router(properties.router)
api_router.include_router(rooms.property_router)
api_router.include_router(rooms.room_router)
api_router.include_router(facilities.router)
api_router.include_router(documents.property_docs_router)
api_router.include_router(documents.doc_router)
api_router.include_router(rag.router)
api_router.include_router(chat.router)
api_router.include_router(conversations.router)
api_router.include_router(recommendations.router)
api_router.include_router(reconstructions.property_router)
api_router.include_router(reconstructions.job_router)
api_router.include_router(scoring_config.router)
api_router.include_router(viewings.chat_viewings_router)
api_router.include_router(viewings.viewings_router)
api_router.include_router(analytics.router)
api_router.include_router(billing.router)
api_router.include_router(gdpr.router)
