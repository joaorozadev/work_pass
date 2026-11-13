"""Endpoints REST para gerenciamento de multiplos Perfis Mestres."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.schemas.master_profile import (
    MasterProfileCreate,
    MasterProfileImportPreview,
    MasterProfileRead,
    MasterProfileUpdate,
)
from app.services import master_profile_service, resume_importer

router = APIRouter(prefix="/master-profiles", tags=["Perfis Mestres"])


@router.post("/import", response_model=MasterProfileImportPreview)
async def import_profile_from_resume(
    file: UploadFile = File(...),  # noqa: B008
    profile_name: str = Form(default="Importado"),
) -> MasterProfileImportPreview:
    """Extrai dados deterministicamente de um curriculo PDF/DOCX para revisao."""
    return await resume_importer.import_resume_file(file, profile_name=profile_name)


@router.get("", response_model=list[MasterProfileRead])
async def list_profiles(
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> list[MasterProfileRead]:
    """Lista todos os Perfis Mestres cadastrados."""
    profiles = await master_profile_service.list_master_profiles(session)
    return [MasterProfileRead.model_validate(profile) for profile in profiles]


@router.get("/{profile_id}", response_model=MasterProfileRead)
async def get_profile(
    profile_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> MasterProfileRead:
    """Retorna os detalhes completos de um Perfil Mestre."""
    profile = await master_profile_service.get_master_profile_or_404(session, profile_id)
    return MasterProfileRead.model_validate(profile)


@router.post("", response_model=MasterProfileRead, status_code=status.HTTP_201_CREATED)
async def create_profile(
    payload: MasterProfileCreate,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> MasterProfileRead:
    """Cria um novo Perfil Mestre."""
    profile = await master_profile_service.create_master_profile(session, payload)
    return MasterProfileRead.model_validate(profile)


@router.put("/{profile_id}", response_model=MasterProfileRead)
async def replace_profile(
    profile_id: uuid.UUID,
    payload: MasterProfileCreate,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> MasterProfileRead:
    """Substitui integralmente os dados de um Perfil Mestre."""
    profile = await master_profile_service.replace_master_profile(
        session, profile_id, payload
    )
    return MasterProfileRead.model_validate(profile)


@router.patch("/{profile_id}", response_model=MasterProfileRead)
async def update_profile(
    profile_id: uuid.UUID,
    payload: MasterProfileUpdate,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> MasterProfileRead:
    """Atualiza parcialmente os campos de um Perfil Mestre."""
    profile = await master_profile_service.update_master_profile(
        session, profile_id, payload
    )
    return MasterProfileRead.model_validate(profile)


@router.post("/{profile_id}/set-default", response_model=MasterProfileRead)
async def set_default_profile(
    profile_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> MasterProfileRead:
    """Define o Perfil Mestre informado como perfil padrao."""
    profile = await master_profile_service.set_default_master_profile(session, profile_id)
    return MasterProfileRead.model_validate(profile)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    profile_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> Response:
    """Remove um Perfil Mestre cadastrado."""
    await master_profile_service.delete_master_profile(session, profile_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
