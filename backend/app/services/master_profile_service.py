"""Regras de negocio para gerencimento de multiplos Perfis Mestres."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import utc_now
from app.models.master_profile import MasterProfile
from app.schemas.master_profile import (
    MasterProfileBackupBundle,
    MasterProfileCreate,
    MasterProfileImportJsonResult,
    MasterProfileRead,
    MasterProfileUpdate,
)


async def _commit_or_conflict(
    session: AsyncSession,
    *,
    profile_name: str | None = None,
) -> None:
    """Executa commit convertendo violacoes de unicidade concorrentes em HTTP 409."""
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        err_text = str(exc.orig).lower() if exc.orig is not None else str(exc).lower()
        if "profile_name" in err_text and profile_name:
            detail = f"Ja existe um Perfil Mestre cadastrado com o nome '{profile_name}'."
        else:
            detail = "Conflito concorrente ao salvar Perfil Mestre. Tente novamente."
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc


async def _ensure_unique_profile_name(
    session: AsyncSession,
    profile_name: str,
    exclude_id: uuid.UUID | None = None,
) -> None:
    """Garante unicidade de nome de perfil (case-insensitive) antes de persistir."""
    stmt = select(MasterProfile.id).where(
        func.lower(MasterProfile.profile_name) == profile_name.strip().lower()
    )
    if exclude_id is not None:
        stmt = stmt.where(MasterProfile.id != exclude_id)
    existing = await session.execute(stmt)
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ja existe um Perfil Mestre cadastrado com o nome '{profile_name}'.",
        )


async def _clear_default_flag(session: AsyncSession) -> None:
    """Remove a marcacao is_default de todos os perfis antes de promover outro."""
    await session.execute(
        update(MasterProfile)
        .where(MasterProfile.is_default.is_(True))
        .values(is_default=False)
    )
    await session.flush()


async def list_master_profiles(session: AsyncSession) -> list[MasterProfile]:
    """Lista todos os Perfis Mestres priorizando o perfil padrao."""
    stmt = select(MasterProfile).order_by(
        MasterProfile.is_default.desc(),
        MasterProfile.updated_at.desc(),
        MasterProfile.created_at.asc(),
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_master_profile_or_404(
    session: AsyncSession,
    profile_id: uuid.UUID,
) -> MasterProfile:
    """Busca Perfil Mestre por UUID ou levanta HTTP 404 em PT-BR."""
    profile = await session.get(MasterProfile, profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil Mestre nao encontrado.",
        )
    return profile


async def create_master_profile(
    session: AsyncSession,
    payload: MasterProfileCreate,
) -> MasterProfile:
    """Cria novo Perfil Mestre garantindo unicidade de nome e perfil padrao unico."""
    await _ensure_unique_profile_name(session, payload.profile_name)

    total_res = await session.execute(select(func.count(MasterProfile.id)))
    total_profiles = total_res.scalar_one()

    should_be_default = payload.is_default or total_profiles == 0
    if should_be_default and total_profiles > 0:
        await _clear_default_flag(session)

    now = utc_now()
    profile = MasterProfile(
        profile_name=payload.profile_name,
        target_role=payload.target_role,
        is_default=should_be_default,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        location=payload.location,
        linkedin_url=payload.linkedin_url,
        github_url=payload.github_url,
        portfolio_url=payload.portfolio_url,
        base_summary=payload.base_summary,
        experiences=[item.model_dump() for item in payload.experiences],
        education=[item.model_dump() for item in payload.education],
        skills=payload.skills.model_dump(),
        projects=[item.model_dump() for item in payload.projects],
        certifications=[item.model_dump() for item in payload.certifications],
        created_at=now,
        updated_at=now,
    )
    session.add(profile)
    await _commit_or_conflict(session, profile_name=payload.profile_name)
    await session.refresh(profile)
    return profile


async def replace_master_profile(
    session: AsyncSession,
    profile_id: uuid.UUID,
    payload: MasterProfileCreate,
) -> MasterProfile:
    """Substitui integralmente um Perfil Mestre existente (PUT)."""
    profile = await get_master_profile_or_404(session, profile_id)
    await _ensure_unique_profile_name(session, payload.profile_name, exclude_id=profile.id)

    was_default = profile.is_default
    if payload.is_default and not was_default:
        await _clear_default_flag(session)

    profile.profile_name = payload.profile_name
    profile.target_role = payload.target_role
    profile.is_default = payload.is_default
    profile.full_name = payload.full_name
    profile.email = payload.email
    profile.phone = payload.phone
    profile.location = payload.location
    profile.linkedin_url = payload.linkedin_url
    profile.github_url = payload.github_url
    profile.portfolio_url = payload.portfolio_url
    profile.base_summary = payload.base_summary
    profile.experiences = [item.model_dump() for item in payload.experiences]
    profile.education = [item.model_dump() for item in payload.education]
    profile.skills = payload.skills.model_dump()
    profile.projects = [item.model_dump() for item in payload.projects]
    profile.certifications = [item.model_dump() for item in payload.certifications]
    profile.updated_at = utc_now()

    if was_default and not payload.is_default:
        await _promote_fallback_default_or_keep(session, profile)

    await _commit_or_conflict(session, profile_name=payload.profile_name)
    await session.refresh(profile)
    return profile


async def update_master_profile(
    session: AsyncSession,
    profile_id: uuid.UUID,
    payload: MasterProfileUpdate,
) -> MasterProfile:
    """Atualiza parcialmente um Perfil Mestre existente (PATCH)."""
    profile = await get_master_profile_or_404(session, profile_id)
    updates = payload.model_dump(exclude_unset=True)

    if "profile_name" in updates and updates["profile_name"] is not None:
        await _ensure_unique_profile_name(
            session, updates["profile_name"], exclude_id=profile.id
        )

    was_default = profile.is_default
    if updates.get("is_default") is True and not was_default:
        await _clear_default_flag(session)

    for field_name, field_value in updates.items():
        setattr(profile, field_name, field_value)

    profile.updated_at = utc_now()

    if was_default and updates.get("is_default") is False:
        await _promote_fallback_default_or_keep(session, profile)

    await _commit_or_conflict(session, profile_name=updates.get("profile_name"))
    await session.refresh(profile)
    return profile


async def _promote_fallback_default_or_keep(
    session: AsyncSession,
    current_profile: MasterProfile,
) -> None:
    """Se o perfil padrao for desmarcado, promove outro ou mantem o atual se for unico."""
    await session.flush()
    other_res = await session.execute(
        select(MasterProfile)
        .where(MasterProfile.id != current_profile.id)
        .order_by(MasterProfile.updated_at.desc())
        .limit(1)
    )
    other = other_res.scalar_one_or_none()
    if other is None:
        current_profile.is_default = True
    else:
        other.is_default = True


async def set_default_master_profile(
    session: AsyncSession,
    profile_id: uuid.UUID,
) -> MasterProfile:
    """Define explicitamente um Perfil Mestre como perfil padrao ativo."""
    profile = await get_master_profile_or_404(session, profile_id)
    if not profile.is_default:
        await _clear_default_flag(session)
        profile.is_default = True
        profile.updated_at = utc_now()
        await _commit_or_conflict(session, profile_name=profile.profile_name)
        await session.refresh(profile)
    return profile


async def delete_master_profile(
    session: AsyncSession,
    profile_id: uuid.UUID,
) -> None:
    """Remove Perfil Mestre e promove outro como padrao caso o removido fosse o padrao."""
    profile = await get_master_profile_or_404(session, profile_id)
    was_default = profile.is_default

    await session.delete(profile)
    await session.flush()

    if was_default:
        fallback_res = await session.execute(
            select(MasterProfile)
            .order_by(MasterProfile.updated_at.desc(), MasterProfile.created_at.asc())
            .limit(1)
        )
        fallback = fallback_res.scalar_one_or_none()
        if fallback is not None:
            fallback.is_default = True

    await session.commit()


def _to_backup_profile_payload(profile: MasterProfile) -> MasterProfileCreate:
    """Converte entidade ORM MasterProfile para o formato portavel de backup JSON."""
    return MasterProfileCreate.model_validate(
        {
            "profile_name": profile.profile_name,
            "target_role": profile.target_role,
            "is_default": profile.is_default,
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "location": profile.location,
            "linkedin_url": profile.linkedin_url,
            "github_url": profile.github_url,
            "portfolio_url": profile.portfolio_url,
            "base_summary": profile.base_summary,
            "experiences": profile.experiences or [],
            "education": profile.education or [],
            "skills": profile.skills or {},
            "projects": profile.projects or [],
            "certifications": profile.certifications or [],
        }
    )


def _resolve_unique_import_name(
    original_name: str,
    used_names_lower: set[str],
) -> tuple[str, bool]:
    """Resolve colisoes case-insensitive respeitando o limite de 120 caracteres."""
    clean_name = original_name.strip()
    if clean_name.lower() not in used_names_lower:
        used_names_lower.add(clean_name.lower())
        return clean_name, False

    suffix = " (Importado)"
    max_base_len = 120 - len(suffix)
    candidate = f"{clean_name[:max_base_len].rstrip()}{suffix}"
    if candidate.lower() not in used_names_lower:
        used_names_lower.add(candidate.lower())
        return candidate, True

    counter = 2
    while True:
        suffix_n = f" (Importado {counter})"
        max_base_n = 120 - len(suffix_n)
        candidate = f"{clean_name[:max_base_n].rstrip()}{suffix_n}"
        if candidate.lower() not in used_names_lower:
            used_names_lower.add(candidate.lower())
            return candidate, True
        counter += 1


async def export_master_profiles_bundle(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID | None = None,
) -> MasterProfileBackupBundle:
    """Exporta um Perfil Mestre especifico ou todos os perfis em JSON versionado."""
    if profile_id is not None:
        profiles = [await get_master_profile_or_404(session, profile_id)]
    else:
        profiles = await list_master_profiles(session)

    return MasterProfileBackupBundle(
        schema_version=1,
        exported_at=utc_now(),
        profiles=[_to_backup_profile_payload(profile) for profile in profiles],
    )


async def import_master_profiles_bundle(
    session: AsyncSession,
    bundle: MasterProfileBackupBundle,
) -> MasterProfileImportJsonResult:
    """Importa Perfis Mestres de backup JSON resolvendo colisoes e perfil padrao unico."""
    if not bundle.profiles:
        return MasterProfileImportJsonResult(
            imported_count=0,
            profiles=[],
            renamed_profiles=[],
        )

    existing_rows = (
        await session.execute(select(MasterProfile.profile_name, MasterProfile.is_default))
    ).all()
    used_names_lower = {name.strip().lower() for name, _ in existing_rows}
    has_default_in_db = any(is_default for _, is_default in existing_rows)

    default_target_index: int | None = None
    if not has_default_in_db:
        default_target_index = next(
            (idx for idx, item in enumerate(bundle.profiles) if item.is_default),
            0,
        )

    now = utc_now()
    created_entities: list[MasterProfile] = []
    renamed_profiles: list[str] = []

    for idx, item in enumerate(bundle.profiles):
        resolved_name, was_renamed = _resolve_unique_import_name(
            item.profile_name, used_names_lower
        )
        if was_renamed:
            renamed_profiles.append(resolved_name)

        should_be_default = default_target_index == idx
        entity = MasterProfile(
            profile_name=resolved_name,
            target_role=item.target_role,
            is_default=should_be_default,
            full_name=item.full_name,
            email=item.email,
            phone=item.phone,
            location=item.location,
            linkedin_url=item.linkedin_url,
            github_url=item.github_url,
            portfolio_url=item.portfolio_url,
            base_summary=item.base_summary,
            experiences=[exp.model_dump() for exp in item.experiences],
            education=[edu.model_dump() for edu in item.education],
            skills=item.skills.model_dump(),
            projects=[proj.model_dump() for proj in item.projects],
            certifications=[cert.model_dump() for cert in item.certifications],
            created_at=now,
            updated_at=now,
        )
        session.add(entity)
        created_entities.append(entity)

    await _commit_or_conflict(
        session,
        profile_name=created_entities[0].profile_name if len(created_entities) == 1 else None,
    )
    for entity in created_entities:
        await session.refresh(entity)

    return MasterProfileImportJsonResult(
        imported_count=len(created_entities),
        profiles=[MasterProfileRead.model_validate(entity) for entity in created_entities],
        renamed_profiles=renamed_profiles,
    )
