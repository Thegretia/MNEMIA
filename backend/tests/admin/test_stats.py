from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.domain.enums import (
    AccessLevel,
    AccountStatus,
    ParticipantType,
    PublicationStatus,
    ReviewStatus,
)
from backend.tests.admin.helpers import (
    create_user,
    login,
    login_super_admin,
    seed_super_admin,
)


def _catalog(session):
    sdia = Program(code="SDIA", name="Science des données et IA")
    glo = Program(code="GLO", name="Génie logiciel")
    nana = Person(full_name="Dr Nana", normalized_name="dr nana")
    bassa = Person(full_name="Mme Bassa", normalized_name="mme bassa")
    session.add_all([sdia, glo, nana, bassa])
    session.flush()

    def memory(year, program, published, supervisors, access=AccessLevel.NORMAL):
        item = Memory(
            theme=f"Mémoire {year}",
            year=year,
            program_id=program.id if program else None,
            access_level=access,
            review_status=ReviewStatus.APPROVED if published else ReviewStatus.NOT_REVIEWED,
            publication_status=PublicationStatus.PUBLISHED if published else PublicationStatus.NEEDS_REVIEW,
        )
        session.add(item)
        session.flush()
        for position, person in enumerate(supervisors):
            session.add(
                MemoryParticipant(
                    memory_id=item.id,
                    person_id=person.id,
                    participant_type=ParticipantType.SUPERVISOR,
                    position=position,
                )
            )

    memory(2025, sdia, True, [nana])
    memory(2026, sdia, True, [nana, bassa])
    memory(2026, glo, False, [bassa], AccessLevel.CONFIDENTIAL)
    memory(None, None, False, [])
    session.commit()
    return sdia


def test_admin_staff_sees_statistics(client, session):
    seed_super_admin(session)
    create_user(session, "staff@example.org", "admin_staff")
    create_user(session, "awa@example.org", "student", status=AccountStatus.PENDING)
    _catalog(session)
    login(client, "staff@example.org")

    response = client.get("/api/v1/stats/overview")
    assert response.status_code == 200, response.text
    body = response.json()
    memories = body["memories"]
    assert memories["total"] == 4
    assert {"key": "published", "count": 2} in memories["by_publication_status"]
    assert {"key": "confidential", "count": 1} in memories["by_access_level"]
    assert memories["by_year"][0] == {"year": 2026, "total": 2, "published": 1}
    sdia = next(item for item in memories["by_program"] if item["code"] == "SDIA")
    assert (sdia["total"], sdia["published"]) == (2, 2)
    assert any(item["program_id"] is None for item in memories["by_program"])
    assert [(item["full_name"], item["total"]) for item in memories["by_supervisor"]] == [
        ("Dr Nana", 2),
        ("Mme Bassa", 2),
    ]
    assert body["accounts"]["total"] == 3
    assert {"key": "pending", "count": 1} in body["accounts"]["by_status"]
    assert {"key": "student", "count": 1} in body["accounts"]["by_role"]


def test_statistics_filters(client, session):
    seed_super_admin(session)
    sdia = _catalog(session)
    login_super_admin(client)

    only_2026 = client.get("/api/v1/stats/overview", params={"year_from": 2026}).json()
    assert only_2026["memories"]["total"] == 2
    by_program = client.get("/api/v1/stats/overview", params={"program_id": str(sdia.id)}).json()
    assert by_program["memories"]["total"] == 2
    assert client.get("/api/v1/stats/overview", params={"year_from": 2026, "year_to": 2020}).status_code == 422


def test_students_and_teachers_cannot_see_statistics(client, session):
    seed_super_admin(session)
    create_user(session, "prof@example.org", "teacher")
    login(client, "prof@example.org")
    assert client.get("/api/v1/stats/overview").status_code == 403
