from backend.db.models.identity import User


def effective_role_codes(user: User) -> set[str]:
    """Return assigned roles and their inherited parent roles, guarding against cycles."""
    effective: set[str] = set()
    for assignment in user.role_assignments:
        if not assignment.is_active:
            continue
        role = assignment.role
        visited: set[str] = set()
        while role is not None and role.code not in visited:
            effective.add(role.code)
            visited.add(role.code)
            role = role.parent_role
    return effective
