"""Testes de integracao da API CRUD de multiplos Perfis Mestres."""

import uuid

from httpx import AsyncClient


def _build_profile_payload(
    profile_name: str = "Backend",
    target_role: str = "Engenheiro Backend Python",
    is_default: bool = False,
) -> dict:
    return {
        "profile_name": profile_name,
        "target_role": target_role,
        "is_default": is_default,
        "full_name": "Joao Silva",
        "email": "Joao.Silva@Example.com",
        "phone": "+55 11 99999-1111",
        "location": "Sao Paulo, SP",
        "linkedin_url": "linkedin.com/in/joaosilva",
        "github_url": "https://github.com/joaosilva",
        "portfolio_url": "",
        "base_summary": "Engenheiro de software focado em Python, FastAPI e PostgreSQL.",
        "experiences": [
            {
                "company": "Empresa Alfa",
                "role": "Desenvolvedor Backend",
                "start_date": "2023-01",
                "end_date": "2026-01",
                "is_current": True,
                "location": "Remoto",
                "technologies": ["Python", "FastAPI", "PostgreSQL", "python"],
                "bullets": [
                    "Construiu APIs assincronas em FastAPI.",
                    "Reduziu latencia de consultas SQL em 35%.",
                ],
            }
        ],
        "education": [
            {
                "institution": "USP",
                "degree": "Bacharelado",
                "field": "Ciencia da Computacao",
                "start_date": "2018",
                "end_date": "2022",
            }
        ],
        "skills": {
            "languages": ["Python", "SQL"],
            "frameworks": ["FastAPI", "SQLAlchemy"],
            "databases": ["PostgreSQL"],
            "devops": ["Docker"],
            "tools": ["Git"],
            "soft_skills": ["Comunicacao"],
            "languages_spoken": ["Portugues (Nativo)", "Ingles (Avancado)"],
        },
        "projects": [
            {
                "name": "WorkPass",
                "role": "Criador",
                "url": "github.com/joao/workpass",
                "technologies": ["FastAPI", "React"],
                "description": "Plataforma local-first de candidaturas.",
                "highlights": ["Arquitetura 100% local e custo zero."],
            }
        ],
        "certifications": [
            {
                "name": "AWS Certified Cloud Practitioner",
                "issuer": "AWS",
                "issue_date": "2024-06",
                "credential_url": "",
            }
        ],
    }


async def test_multi_profile_crud_and_default_switching(api_client: AsyncClient) -> None:
    """Valida criacao de dois perfis (Backend e Dados), troca de padrao e exclusao."""
    create_backend = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("Backend", "Engenheiro Backend Python", is_default=False),
    )
    assert create_backend.status_code == 201
    backend_data = create_backend.json()
    assert backend_data["is_default"] is True
    assert backend_data["email"] == "joao.silva@example.com"
    assert backend_data["linkedin_url"] == "https://linkedin.com/in/joaosilva"
    assert backend_data["portfolio_url"] is None
    assert backend_data["experiences"][0]["end_date"] is None
    assert backend_data["experiences"][0]["technologies"] == ["Python", "FastAPI", "PostgreSQL"]

    create_data = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("Dados", "Engenheiro de Dados", is_default=True),
    )
    assert create_data.status_code == 201
    dados_data = create_data.json()
    assert dados_data["is_default"] is True

    listing = await api_client.get("/api/v1/master-profiles")
    assert listing.status_code == 200
    items = listing.json()
    assert len(items) == 2
    assert items[0]["id"] == dados_data["id"]
    assert items[0]["is_default"] is True
    assert items[1]["id"] == backend_data["id"]
    assert items[1]["is_default"] is False

    set_default_res = await api_client.post(
        f"/api/v1/master-profiles/{backend_data['id']}/set-default"
    )
    assert set_default_res.status_code == 200
    assert set_default_res.json()["is_default"] is True

    dados_after = await api_client.get(f"/api/v1/master-profiles/{dados_data['id']}")
    assert dados_after.status_code == 200
    assert dados_after.json()["is_default"] is False

    patch_res = await api_client.patch(
        f"/api/v1/master-profiles/{backend_data['id']}",
        json={"target_role": "Arquiteto Backend Python"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["target_role"] == "Arquiteto Backend Python"
    assert patch_res.json()["full_name"] == "Joao Silva"

    put_payload = _build_profile_payload("Backend Core", "Tech Lead Python", is_default=True)
    put_res = await api_client.put(
        f"/api/v1/master-profiles/{backend_data['id']}",
        json=put_payload,
    )
    assert put_res.status_code == 200
    assert put_res.json()["profile_name"] == "Backend Core"

    del_res = await api_client.delete(f"/api/v1/master-profiles/{backend_data['id']}")
    assert del_res.status_code == 204

    remaining = (await api_client.get("/api/v1/master-profiles")).json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == dados_data["id"]
    assert remaining[0]["is_default"] is True


async def test_duplicate_name_invalid_email_and_not_found(api_client: AsyncClient) -> None:
    """Valida conflitos 409, erros de validacao 422 e 404 para UUID inexistente."""
    res = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("Backend"),
    )
    assert res.status_code == 201

    dup_res = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("backend"),
    )
    assert dup_res.status_code == 409

    bad_payload = _build_profile_payload("Outro")
    bad_payload["email"] = "email-invalido"
    bad_res = await api_client.post("/api/v1/master-profiles", json=bad_payload)
    assert bad_res.status_code == 422

    missing_res = await api_client.get(f"/api/v1/master-profiles/{uuid.uuid4()}")
    assert missing_res.status_code == 404


async def test_unset_default_with_multiple_profiles_and_patch_null_validation(
    api_client: AsyncClient,
) -> None:
    """Garante promocao segura ao desmarcar is_default=False e rejeicao 422 para null."""
    p1_res = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("Perfil A", is_default=True),
    )
    assert p1_res.status_code == 201
    p1 = p1_res.json()

    p2_res = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("Perfil B", is_default=False),
    )
    assert p2_res.status_code == 201
    p2 = p2_res.json()

    # PATCH no perfil padrao para is_default=False deve promover o outro perfil sem UniqueViolation
    unset_patch = await api_client.patch(
        f"/api/v1/master-profiles/{p1['id']}",
        json={"is_default": False, "target_role": ""},
    )
    assert unset_patch.status_code == 200
    assert unset_patch.json()["is_default"] is False
    assert unset_patch.json()["target_role"] is None

    p2_after = await api_client.get(f"/api/v1/master-profiles/{p2['id']}")
    assert p2_after.status_code == 200
    assert p2_after.json()["is_default"] is True

    # PUT no novo padrao desmarcando is_default=False deve devolver o padrao para p1 sem erro 500
    put_payload = _build_profile_payload("Perfil B", is_default=False)
    unset_put = await api_client.put(
        f"/api/v1/master-profiles/{p2['id']}",
        json=put_payload,
    )
    assert unset_put.status_code == 200
    assert unset_put.json()["is_default"] is False

    p1_after = await api_client.get(f"/api/v1/master-profiles/{p1['id']}")
    assert p1_after.json()["is_default"] is True

    # PATCH enviando null explicito em colunas NOT NULL deve retornar 422 (nunca HTTP 500)
    for null_payload in (
        {"profile_name": None},
        {"is_default": None},
        {"full_name": None},
        {"skills": None},
        {"experiences": None},
    ):
        err_res = await api_client.patch(
            f"/api/v1/master-profiles/{p1['id']}",
            json=null_payload,
        )
        assert err_res.status_code == 422


async def test_export_and_import_json_backup_collision_and_single_default(
    api_client: AsyncClient,
) -> None:
    """Valida backup JSON, resolucao de colisao case-insensitive e unicidade de is_default."""
    p1_res = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload("Backend", "Engenheiro Backend", is_default=True),
    )
    assert p1_res.status_code == 201
    p1 = p1_res.json()

    long_name = "Perfil Especialista Muito Longo " + ("X" * 90)  # 122 chars -> truncar para 120?
    long_name_120 = long_name[:120]
    p2_res = await api_client.post(
        "/api/v1/master-profiles",
        json=_build_profile_payload(long_name_120, "Analista de Dados", is_default=False),
    )
    assert p2_res.status_code == 201
    p2 = p2_res.json()

    # 1. Exportacao completa
    export_all = await api_client.get("/api/v1/master-profiles/export.json")
    assert export_all.status_code == 200
    assert "workpass-perfis-backup.json" in export_all.headers["content-disposition"]
    bundle = export_all.json()
    assert bundle["schema_version"] == 1
    assert "exported_at" in bundle
    assert len(bundle["profiles"]) == 2
    assert {item["profile_name"] for item in bundle["profiles"]} == {"Backend", long_name_120}

    # 2. Exportacao unitaria por profile_id e 404 para UUID inexistente
    export_one = await api_client.get(
        f"/api/v1/master-profiles/export.json?profile_id={p2['id']}"
    )
    assert export_one.status_code == 200
    assert len(export_one.json()["profiles"]) == 1
    assert export_one.json()["profiles"][0]["profile_name"] == long_name_120

    export_missing = await api_client.get(
        f"/api/v1/master-profiles/export.json?profile_id={uuid.uuid4()}"
    )
    assert export_missing.status_code == 404

    # 3. Importacao com colisoes case-insensitive e is_default=True quando ja existe padrao no banco
    import_bundle = {
        "schema_version": 1,
        "exported_at": bundle["exported_at"],
        "profiles": [
            _build_profile_payload("backend", "Backend Importado 1", is_default=True),
            _build_profile_payload("BACKEND", "Backend Importado 2", is_default=True),
            _build_profile_payload(long_name_120, "Dados Longo", is_default=False),
            _build_profile_payload("Produto", "Product Manager", is_default=True),
        ],
    }
    import_res = await api_client.post(
        "/api/v1/master-profiles/import-json",
        json=import_bundle,
    )
    assert import_res.status_code == 201
    imported = import_res.json()
    assert imported["imported_count"] == 4
    assert len(imported["profiles"]) == 4

    long_renamed = next(
        p["profile_name"] for p in imported["profiles"] if p["target_role"] == "Dados Longo"
    )
    assert long_renamed.endswith(" (Importado)")
    assert len(long_renamed) <= 120

    assert imported["renamed_profiles"] == [
        "backend (Importado)",
        "BACKEND (Importado 2)",
        long_renamed,
    ]
    assert [p["profile_name"] for p in imported["profiles"]] == [
        "backend (Importado)",
        "BACKEND (Importado 2)",
        long_renamed,
        "Produto",
    ]

    # Garante que exatamente 1 perfil no banco e is_default=True (o original p1)
    all_profiles = (await api_client.get("/api/v1/master-profiles")).json()
    assert len(all_profiles) == 6
    defaults = [item for item in all_profiles if item["is_default"] is True]
    assert len(defaults) == 1
    assert defaults[0]["id"] == p1["id"]


async def test_import_json_into_empty_database_sets_single_default(
    api_client: AsyncClient,
) -> None:
    """Ao importar para banco vazio com multiplos is_default=True, apenas 1 fica padrao."""
    bundle = {
        "schema_version": 1,
        "exported_at": "2026-11-23T18:00:00Z",
        "profiles": [
            _build_profile_payload("Joao", "Desenvolvedor", is_default=False),
            _build_profile_payload("Maria", "Financeiro", is_default=True),
            _build_profile_payload("Maria", "Controladoria", is_default=True),
        ],
    }
    res = await api_client.post("/api/v1/master-profiles/import-json", json=bundle)
    assert res.status_code == 201
    data = res.json()
    assert data["imported_count"] == 3
    assert data["renamed_profiles"] == ["Maria (Importado)"]

    defaults = [item for item in data["profiles"] if item["is_default"] is True]
    assert len(defaults) == 1
    assert defaults[0]["profile_name"] == "Maria"
