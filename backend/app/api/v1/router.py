from fastapi import APIRouter

from app.api.v1 import auth, calls, contacts, languages, system, users

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(auth.router)
api_router.include_router(languages.router)
api_router.include_router(users.router)
api_router.include_router(contacts.router)
api_router.include_router(calls.router)
