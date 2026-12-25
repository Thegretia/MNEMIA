from uuid import UUID

from sqlalchemy import select

from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.reference import Teacher
from backend.domain.enums import ParticipantType
from backend.tests.admin.helpers import create_user, login, login_super_admin, seed_super_admin

BASE = "/api/v1/references"


def test_reference_lists_are_readable_by_students_but_not_writable(client, session):
    seed_super_admin(session)
    create_user(session, "awa@example.org", "student")
    headers = login(client, "awa@example.org")

    for path in ("programs", "years", "teachers"):
        assert client.get(f"{BASE}/{path}").status_code == 200
    assert client.post(f"{BASE}/programs", json={"code": "X", "name": "Xx"}, headers=headers).status_code == 403


def test_reference_lists_require_a_session(client):
    assert client.get(f"{BASE}/programs").status_code == 401


def test_program_lifecycle(client, session):
    seed_super_admin(session)
    headers = login_super_admin(client)

    created = client.post(
        f"{BASE}/programs", json={"code": " sdia ", "name": "Science des données et IA"}, headers=headers
    )
    assert created.status_code == 201, created.text
    program = created.json()
    assert program["code"] == "SDIA"
    duplicate = client.post(f"{BASE}/programs", json={"code": "Sdia", "name": "Autre"}, headers=headers)
    assert duplicate.status_code == 409

    disabled = client.request("PATCH", f"{BASE}/programs/{program['id']}", json={"is_active": False}, headers=headers)
    assert disabled.json()["is_active"] is False
    assert client.get(f"{BASE}/programs").json() == []
    assert len(client.get(f"{BASE}/programs", params={"include_inactive": True}).json()) == 1

    session.add(Memory(theme="Un mémoire", program_id=UUID(program["id"])))
    session.commit()
    used = client.request("DELETE", f"{BASE}/programs/{program['id']}", headers=headers)
    assert used.status_code == 409

    free = client.post(f"{BASE}/programs", json={"code": "GLO", "name": "Génie logiciel"}, headers=headers).json()
    assert client.request("DELETE", f"{BASE}/programs/{free['id']}", headers=headers).status_code == 204
    assert session.scalar(select(Program).where(Program.code == "GLO")) is None


def test_year_lifecycle(client, session):
    seed_super_admin(session)
    headers = login_super_admin(client)

    created = client.post(f"{BASE}/years", json={"year": 2026}, headers=headers)
    assert created.status_code == 201
    assert created.json()["label"] == "2025-2026"
    assert client.post(f"{BASE}/years", json={"year": 2026}, headers=headers).status_code == 409
    assert client.post(f"{BASE}/years", json={"year": 1800}, headers=headers).status_code == 422
    client.post(f"{BASE}/years", json={"year": 2025}, headers=headers)
    assert [item["year"] for item in client.get(f"{BASE}/years").json()] == [2026, 2025]

    year_id = created.json()["id"]
    renamed = client.request("PATCH", f"{BASE}/years/{year_id}", json={"label": "Promotion 2026"}, headers=headers)
    assert renamed.json()["label"] == "Promotion 2026"
    session.add(Memory(theme="Un mémoire", year=2026))
    session.commit()
    assert client.request("DELETE", f"{BASE}/years/{year_id}", headers=headers).status_code == 409


def test_teacher_links_existing_supervisor_and_account(client, session):
    seed_super_admin(session)
    account = create_user(session, "nana@example.org", "teacher")
    student = create_user(session, "awa@example.org", "student")
    supervisor = Person(full_name="Dr Éric NANA", normalized_name="dr eric nana")
    memory = Memory(theme="Classification de pages de garde", year=2026)
    session.add_all([supervisor, memory])
    session.flush()
    session.add(
        MemoryParticipant(
            memory_id=memory.id,
            person_id=supervisor.id,
            participant_type=ParticipantType.SUPERVISOR,
        )
    )
    session.commit()
    headers = login_super_admin(client)

    not_teacher = client.post(
        f"{BASE}/teachers",
        json={"full_name": "dr eric nana", "user_id": str(student.id)},
        headers=headers,
    )
    assert not_teacher.status_code == 409

    created = client.post(
        f"{BASE}/teachers",
        json={
            "full_name": "  Dr  Eric Nana ",
            "email": "Nana@Example.org",
            "grade": "Maître de conférences",
            "user_id": str(account.id),
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    teacher = created.json()
    assert teacher["person_id"] == str(supervisor.id)
    assert teacher["supervised_count"] == 1
    assert teacher["email"] == "nana@example.org"
    assert session.scalar(select(Person).where(Person.normalized_name == "dr eric nana")) is not None
    assert client.post(f"{BASE}/teachers", json={"full_name": "DR ERIC NANA"}, headers=headers).status_code == 409

    search = client.get(f"{BASE}/teachers", params={"q": "éric"})
    assert [item["id"] for item in search.json()] == [teacher["id"]]

    detached = client.request("PATCH", f"{BASE}/teachers/{teacher['id']}", json={"user_id": None}, headers=headers)
    assert detached.json()["user_id"] is None
    assert client.request("DELETE", f"{BASE}/teachers/{teacher['id']}", headers=headers).status_code == 409
    deactivated = client.request("PATCH", f"{BASE}/teachers/{teacher['id']}", json={"is_active": False}, headers=headers)
    assert deactivated.json()["is_active"] is False
    assert client.get(f"{BASE}/teachers").json() == []


def test_delete_unused_teacher(client, session):
    seed_super_admin(session)
    headers = login_super_admin(client)
    created = client.post(f"{BASE}/teachers", json={"full_name": "Mme Ngo Bassa"}, headers=headers).json()

    assert client.request("DELETE", f"{BASE}/teachers/{created['id']}", headers=headers).status_code == 204
    session.expire_all()
    assert session.scalar(select(Teacher)) is None
    assert session.scalar(select(Person)) is None


def test_student_references_hide_private_teacher_fields_and_inactive_entries(client, session):
    from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus

    seed_super_admin(session)
    account = create_user(session, "prof.prive@example.org", "teacher")
    create_user(session, "etudiant.ref@example.org", "student")
    person = Person(
        full_name="Dr Secret",
        normalized_name="dr secret",
        email="prof.prive@example.org",
    )
    active_teacher = Teacher(person=person, user_id=account.id, grade="MC", is_active=True)
    inactive_person = Person(full_name="Dr Ancien", normalized_name="dr ancien")
    inactive_teacher = Teacher(person=inactive_person, is_active=False)
    hidden_memory = Memory(
        theme="Mémoire confidentiel",
        publication_status=PublicationStatus.PUBLISHED,
        review_status=ReviewStatus.APPROVED,
        access_level=AccessLevel.CONFIDENTIAL,
    )
    public_memory = Memory(
        theme="Mémoire public",
        publication_status=PublicationStatus.PUBLISHED,
        review_status=ReviewStatus.APPROVED,
        access_level=AccessLevel.NORMAL,
    )
    session.add_all([person, active_teacher, inactive_person, inactive_teacher, hidden_memory, public_memory])
    session.flush()
    session.add_all(
        [
            MemoryParticipant(
                memory_id=hidden_memory.id,
                person_id=person.id,
                participant_type=ParticipantType.SUPERVISOR,
            ),
            MemoryParticipant(
                memory_id=public_memory.id,
                person_id=person.id,
                participant_type=ParticipantType.SUPERVISOR,
            ),
        ]
    )
    session.add(Program(code="OLD", name="Ancienne", is_active=False))
    session.commit()

    # Admin sees full metadata, inactive records, and total supervised_count.
    login_super_admin(client)
    admin_teachers = client.get(f"{BASE}/teachers", params={"include_inactive": True}).json()
    assert len(admin_teachers) == 2
    admin_secret = next(t for t in admin_teachers if t["full_name"] == "Dr Secret")
    assert admin_secret["email"] == "prof.prive@example.org"
    assert admin_secret["user_id"] == str(account.id)
    assert admin_secret["supervised_count"] == 2
    assert len(client.get(f"{BASE}/programs", params={"include_inactive": True}).json()) == 1

    # Student cannot enumerate inactive entries, private email/user_id, or confidential counts.
    login(client, "etudiant.ref@example.org")
    student_teachers = client.get(f"{BASE}/teachers", params={"include_inactive": True}).json()
    assert [t["full_name"] for t in student_teachers] == ["Dr Secret"]
    assert student_teachers[0]["email"] is None
    assert student_teachers[0]["user_id"] is None
    assert student_teachers[0]["supervised_count"] == 1
    assert client.get(f"{BASE}/programs", params={"include_inactive": True}).json() == []
