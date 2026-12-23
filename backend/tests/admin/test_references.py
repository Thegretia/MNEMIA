from uuid import UUID

from sqlalchemy import select

from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.reference import Teacher
from backend.domain.enums import ParticipantType
from backend.tests.admin.helpers import (
    create_user,
    login,
    login_super_admin,
    seed_super_admin,
)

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


def test_teacher_list_hides_contact_data_from_non_managers(client, session):
    seed_super_admin(session)
    account = create_user(session, "nana@example.org", "teacher")
    student = create_user(session, "awa@example.org", "student")
    session.commit()
    headers = login_super_admin(client)
    shown = client.post(
        f"{BASE}/teachers",
        json={"full_name": "Dr Eric Nana", "email": "nana@example.org", "grade": "MC", "user_id": str(account.id)},
        headers=headers,
    ).json()
    hidden = client.post(f"{BASE}/teachers", json={"full_name": "Dr Paul Inactif", "email": "p@example.org"}, headers=headers).json()
    client.request("PATCH", f"{BASE}/teachers/{hidden['id']}", json={"is_active": False}, headers=headers)

    full = client.get(f"{BASE}/teachers", params={"include_inactive": "true"}).json()
    assert {item["id"] for item in full} == {shown["id"], hidden["id"]}
    assert full[0]["email"] and "supervised_count" in full[0]

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": client.cookies.get("mnemia_csrf")})
    login(client, student.email)
    public = client.get(f"{BASE}/teachers", params={"include_inactive": "true"}).json()
    assert [item["id"] for item in public] == [shown["id"]]
    assert set(public[0]) == {"id", "person_id", "full_name", "grade"}
