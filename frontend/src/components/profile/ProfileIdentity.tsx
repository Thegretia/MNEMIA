import type { User } from "../../api/auth";
import { initials } from "../../auth/AuthContext";
import { roleLabels, statusLabel } from "../../utils/userLabels";

/** En-tête de la carte « Informations » : initiales, nom, rôles (cumul possible) et statut du compte. */
export function ProfileIdentity({ user }: { user: User }) {
  return (
    <div className="profile-id">
      <span className="profile-id__avatar" aria-hidden="true">{initials(user.full_name)}</span>
      <div className="profile-id__text">
        <p className="profile-id__name">{user.full_name}</p>
        <ul className="chips profile-id__chips" aria-label="Rôles et statut du compte">
          {roleLabels(user.roles).map((r) => <li key={r} className="pill pill--ok">{r}</li>)}
          <li className="pill pill--ok">{statusLabel(user.status)}</li>
        </ul>
      </div>
    </div>
  );
}
