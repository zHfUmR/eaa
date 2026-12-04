from fastapi import APIRouter

from app.api.v1 import admin, auth, chat, tickets, tools

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(tickets.router)
api_router.include_router(admin.router)
api_router.include_router(tools.router)
