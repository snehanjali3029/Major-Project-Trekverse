const KEY = 'trekverse_token'
export const getToken = () => localStorage.getItem(KEY)
export const setToken = (t) => (t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY))

export class ApiError extends Error {
  constructor(message, status, data) { super(message); this.status = status; this.data = data }
}

function toMessage(data, status) {
  const d = data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.map((e) => `${(e.loc || []).slice(1).join('.') || 'input'}: ${e.msg}`).join('; ')
  if (d?.message) return d.message
  return `Request failed (${status})`
}

export async function api(path, { method = 'GET', body, form } = {}) {
  const headers = {}
  const t = getToken()
  if (t) headers.Authorization = 'Bearer ' + t
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  let res
  try { res = await fetch('/api' + path, { method, headers, body: payload }) }
  catch { throw new ApiError('Cannot reach the server. Check that the backend is running.', 0) }
  const data = (res.headers.get('content-type') || '').includes('json') ? await res.json() : null
  if (res.status === 401 && !path.startsWith('/auth/login')) { setToken(null); window.dispatchEvent(new Event('trek:logout')) }
  if (!res.ok) throw new ApiError(toMessage(data, res.status), res.status, data)
  return data
}

export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a'); a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function download(path, filename) {
  const res = await fetch('/api' + path, { headers: { Authorization: 'Bearer ' + getToken() } })
  if (!res.ok) { let d = null; try { d = await res.json() } catch {} throw new ApiError(toMessage(d, res.status), res.status) }
  saveBlob(await res.blob(), filename)
}

export function csvDownload(rows, filename) {
  const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const keys = Object.keys(rows[0] || {})
  saveBlob(new Blob([[keys.join(','), ...rows.map((r) => keys.map((k) => esc(r[k])).join(','))].join('\n')], { type: 'text/csv' }), filename)
}
