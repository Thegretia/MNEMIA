import { Link } from 'react-router-dom'

export default function PageIntrouvable() {
  return (
    <>
      <h1>Page introuvable</h1>
      <p>
        <Link to="/catalogue">Retour au catalogue</Link>
      </p>
    </>
  )
}
