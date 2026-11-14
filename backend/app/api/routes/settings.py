"""Rotas REST para consulta mascarada e configuracao de IA, IMAP e Coleta."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.settings_schema import AppSettingsRead, AppSettingsUpdate
from app.services.settings_service import get_masked_settings, update_app_settings_async

router = APIRouter(prefix="/settings", tags=["Configurações"])


@router.get(
    "",
    response_model=AppSettingsRead,
    summary="Consulta configuracoes atuais com segredos mascarados",
)
async def read_settings() -> AppSettingsRead:
    """Retorna preferencias, estado do IMAP/LLM e chaves mascaradas com seguranca."""
    return get_masked_settings()


@router.put(
    "",
    response_model=AppSettingsRead,
    summary="Atualiza configuracoes de IA, IMAP e preferencias de busca",
)
async def save_settings(payload: AppSettingsUpdate) -> AppSettingsRead:
    """Atualiza preferencias em memoria, no .env local e reconfigura intervalos."""
    return await update_app_settings_async(payload)
