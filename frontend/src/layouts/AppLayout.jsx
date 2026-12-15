import { NavLink, Outlet } from 'react-router-dom'
import styles from './AppLayout.module.css'

// À filtrer selon les rôles quand l'authentification sera branchée.
const liens = [
  { to: '/catalogue', label: 'Catalogue' },
  { to: '/recherche-par-page', label: 'Recherche par page' },
  { to: '/encadrements', label: 'Mes encadrements' },
  { to: '/import', label: 'Import' },
  { to: '/gestion-memoires', label: 'Gestion des mémoires' },
  { to: '/administration', label: 'Administration' },
  { to: '/profil', label: 'Profil' },
  { to: '/connexion', label: 'Connexion' },
]

export default function AppLayout() {
  return (
    <>
      <header className={styles.header}>
        <span className={styles.marque}>MNEMIA</span>
        <nav className={styles.nav} aria-label="Navigation principale">
          {liens.map(({ to, label }) => (
            <NavLink key={to} to={to} className={styles.lien}>
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className={styles.contenu}>
        <Outlet />
      </main>
    </>
  )
}
