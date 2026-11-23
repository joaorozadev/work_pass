"""Rotas REST para roteador LLM gratuito, Estudio de Adaptacao e exportacao ATS."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.models.application import Application
from app.models.job_posting import JobPosting
from app.schemas.tailored_resume import (
    LLMProvidersStatusResponse,
    TailoredContentSchema,
    TailoredResumeRead,
    TailoredResumeUpdate,
    TailorGenerateRequest,
    TailorOptimizeAtsRequest,
    TailorPromoteSkillRequest,
)
from app.services import tailor_service
from app.services.llm_router import get_llm_providers_status
from app.services.resume_exporter import export_tailored_resume_files

router = APIRouter(prefix="/tailor", tags=["Estúdio de Currículo"])
DbSession = Annotated[AsyncSession, Depends(get_db_session)]

_MEDIA_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@router.get(
    "/providers-status",
    response_model=LLMProvidersStatusResponse,
    summary="Consulta o status da cadeia gratuita Gemini -> Groq -> Ollama",
)
async def get_providers_status() -> LLMProvidersStatusResponse:
    """Retorna configuracao, alcançabilidade do Ollama e telemetria dos provedores."""
    return await get_llm_providers_status()


@router.get(
    "",
    response_model=list[TailoredResumeRead],
    summary="Lista curriculos adaptados ordenados do mais recente",
)
async def list_tailored_resumes(
    session: DbSession,
    job_posting_id: Annotated[uuid.UUID | None, Query()] = None,
    application_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[TailoredResumeRead]:
    """Lista versoes adaptadas filtrando opcionalmente por vaga ou candidatura."""
    return await tailor_service.list_tailored_resumes(
        session,
        job_posting_id=job_posting_id,
        application_id=application_id,
        limit=limit,
    )


@router.post(
    "/generate",
    response_model=TailoredResumeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Gera curriculo adaptado anti-alucinacao + arquivos ATS PDF/DOCX",
)
async def generate_tailored_resume(
    payload: TailorGenerateRequest,
    session: DbSession,
) -> TailoredResumeRead:
    """Executa adaptacao factual ancorada no MasterProfile via cadeia LLM custo zero."""
    return await tailor_service.generate_tailored_resume(session, payload)


@router.get(
    "/{resume_id}",
    response_model=TailoredResumeRead,
    summary="Busca detalhes de um curriculo adaptado",
)
async def get_tailored_resume(
    resume_id: uuid.UUID,
    session: DbSession,
) -> TailoredResumeRead:
    """Retorna conteudo estruturado, score ATS antes/depois, mensagens e previa HTML."""
    return await tailor_service.get_tailored_resume_detail(session, resume_id)


@router.patch(
    "/{resume_id}",
    response_model=TailoredResumeRead,
    summary="Salva edicoes manuais no Estudio, recalcula Score ATS e atualiza PDF/DOCX",
)
async def update_tailored_resume(
    resume_id: uuid.UUID,
    payload: TailoredResumeUpdate,
    session: DbSession,
) -> TailoredResumeRead:
    """Atualiza resumo, bullets, pitch e resposta 'por que essa empresa' com recalculo ATS."""
    return await tailor_service.update_tailored_resume(session, resume_id, payload)


@router.post(
    "/{resume_id}/optimize-ats",
    response_model=TailoredResumeRead,
    summary="Otimiza os 4 pilares do Score ATS mantendo 100% de fidelidade ao Perfil Mestre",
)
async def optimize_tailored_resume_ats(
    resume_id: uuid.UUID,
    session: DbSession,
    payload: Annotated[TailorOptimizeAtsRequest | None, Body()] = None,
) -> TailoredResumeRead:
    """Analisa os 4 pilares ATS atuais e reotimiza o curriculo com grounding estrito."""
    effective_payload = payload or TailorOptimizeAtsRequest()
    return await tailor_service.optimize_tailored_resume_ats(session, resume_id, effective_payload)


@router.post(
    "/{resume_id}/promote-skill",
    response_model=TailoredResumeRead,
    summary="Promove competencia real confirmada para o curriculo adaptado e Perfil Mestre",
)
async def promote_skill_to_tailored_resume(
    resume_id: uuid.UUID,
    payload: TailorPromoteSkillRequest,
    session: DbSession,
) -> TailoredResumeRead:
    """Adiciona competencia mediante confirmacao humana explicita e recalcula Score ATS."""
    return await tailor_service.promote_skill_to_tailored_resume(session, resume_id, payload)


@router.post(
    "/{resume_id}/restore-ai-version",
    response_model=TailoredResumeRead,
    summary="Restaura a versao original gerada pela IA para este curriculo",
)
async def restore_ai_version(
    resume_id: uuid.UUID,
    session: DbSession,
) -> TailoredResumeRead:
    """Restaura o snapshot inicial da IA, recalcula Score ATS e re-exporta PDF/DOCX."""
    return await tailor_service.restore_ai_version(session, resume_id)


@router.get(
    "/{resume_id}/download/{file_format}",
    summary="Faz download do curriculo ATS-Clean em PDF ou DOCX",
)
async def download_tailored_resume(
    resume_id: uuid.UUID,
    file_format: Literal["pdf", "docx"],
    session: DbSession,
) -> FileResponse:
    """Entrega o arquivo PDF ou DOCX validado dentro de RESUMES_OUTPUT_DIR."""
    entity = await tailor_service.get_tailored_resume_entity_or_404(session, resume_id)
    base_dir = settings.resumes_output_path.resolve()
    raw_path = entity.pdf_path if file_format == "pdf" else entity.docx_path

    target_path: Path | None = None
    if raw_path:
        candidate = Path(raw_path).resolve()
        if not candidate.is_relative_to(base_dir):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Caminho de arquivo invalido fora do diretorio autorizado.",
            )
        if candidate.is_file():
            target_path = candidate

    if target_path is None:
        application = await session.get(Application, entity.application_id)
        job = (
            await session.get(JobPosting, entity.job_posting_id) if entity.job_posting_id else None
        )
        company_name = (
            job.company_name
            if job is not None
            else (application.company_name if application is not None else "vaga")
        )
        content = TailoredContentSchema.model_validate(entity.tailored_content)
        pdf_path, docx_path, _ = await asyncio.to_thread(
            export_tailored_resume_files,
            resume_id=entity.id,
            company_name=company_name,
            content=content,
            target_language=content.target_language,
        )
        entity.pdf_path = pdf_path
        entity.docx_path = docx_path
        await session.commit()
        target_path = Path(pdf_path if file_format == "pdf" else docx_path).resolve()

    return FileResponse(
        path=str(target_path),
        media_type=_MEDIA_TYPES[file_format],
        filename=target_path.name,
    )
