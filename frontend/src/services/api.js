const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers)
  const method = (options.method ?? 'GET').toUpperCase()
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const cookieName = import.meta.env.VITE_CSRF_COOKIE_NAME ?? 'mnemia_csrf'
    const csrfCookie = document.cookie
      .split('; ')
      .find((cookie) => cookie.startsWith(`${cookieName}=`))
    if (csrfCookie) headers.set('X-CSRF-Token', decodeURIComponent(csrfCookie.slice(cookieName.length + 1)))
  }

  const response = await fetch(`${apiBaseUrl}${path}`, {
    credentials: 'include',
    ...options,
    headers,
  })

  let payload = null
  if (response.headers.get('content-type')?.includes('application/json')) {
    payload = await response.json().catch(() => null)
  }

  if (!response.ok) {
    const detail = payload?.detail
    throw new ApiError(
      payload?.message ?? detail?.message ?? (typeof detail === 'string' ? detail : 'Le service est momentanément indisponible.'),
      response.status,
      payload?.code ?? detail?.code,
    )
  }

  return payload
}

export function rechercherParPage(file, { signal } = {}) {
  const formData = new FormData()
  formData.append('page', file)

  return request('/api/v1/recherche-par-page', {
    method: 'POST',
    body: formData,
    signal,
  })
}

export async function rechercherMemoires(terme, { signal } = {}) {
  const params = new URLSearchParams({ recherche: terme })
  const payload = await request(`/api/v1/memoires?${params.toString()}`, { signal })
  return payload?.memoires ?? []
}

export function obtenirMemoire(id, { signal } = {}) {
  return request(`/api/v1/memoires/${encodeURIComponent(id)}`, { signal })
}

export function urlPdfMemoire(id) {
  return `${apiBaseUrl}/api/v1/memoires/${encodeURIComponent(id)}/pdf`
}
