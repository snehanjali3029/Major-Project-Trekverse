import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Info, Inbox, X, XCircle } from 'lucide-react'

/* ---------- toasts ---------- */
const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)
export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((message, kind = 'info') => {
    const id = Math.random()
    setItems((x) => [...x, { id, message, kind }])
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), kind === 'error' ? 6500 : 3500)
  }, [])
  const api = useRef({}).current
  api.success = (m) => push(m, 'success'); api.error = (m) => push(m, 'error'); api.info = (m) => push(m)
  return (
    <ToastCtx.Provider value={api}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((i) => (
          <div key={i.id} className={'toast ' + i.kind}>
            {i.kind === 'error' ? <XCircle size={18} /> : <CheckCircle2 size={18} />}<span>{i.message}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}

/* ---------- data hook ---------- */
export function useAsync(fn, deps = []) {
  const [state, set] = useState({ data: null, error: null, loading: true })
  const run = useCallback(() => {
    set((s) => ({ ...s, loading: true, error: null }))
    return fn().then((data) => set({ data, error: null, loading: false }), (error) => set({ data: null, error, loading: false }))
    // eslint-disable-next-line
  }, deps)
  useEffect(() => { run() }, [run])
  return { ...state, reload: run, setData: (data) => set((s) => ({ ...s, data })) }
}

export function Loading({ label = 'Loading' }) { return <div className="loading"><span className="spin" />{label}…</div> }
export function ErrorBox({ error, retry }) {
  return (
    <div className="callout bad" role="alert"><XCircle size={18} />
      <div className="grow"><b>Something went wrong.</b> {error?.message}
        {retry && <div className="mt-s"><button className="btn sm" onClick={retry}>Try again</button></div>}</div></div>
  )
}
export function Async({ state, children }) {
  if (state.loading && !state.data) return <Loading />
  if (state.error) return <ErrorBox error={state.error} retry={state.reload} />
  return children(state.data)
}

/* ---------- layout bits ---------- */
export const PageHead = ({ title, sub, children }) => (
  <div className="page-head"><div><h1>{title}</h1>{sub && <p>{sub}</p>}</div><div className="row wrap">{children}</div></div>
)
export const Panel = ({ title, actions, children, flush, className = '' }) => (
  <section className={'panel ' + className}>
    {(title || actions) && <div className="panel-h"><h2>{title}</h2><div className="row">{actions}</div></div>}
    <div className={'panel-b' + (flush ? ' flush' : '')}>{children}</div>
  </section>
)
export const Kpis = ({ items }) => (
  <div className="kpis">{items.map((k) => (
    <div key={k.label} className={'kpi' + (k.warn ? ' warn' : '')}><div className="l">{k.label}</div><div className="v">{k.value ?? '–'}</div>{k.sub && <div className="s">{k.sub}</div>}</div>
  ))}</div>
)
export const Empty = ({ icon: Icon = Inbox, title, children }) => (
  <div className="empty"><Icon size={30} /><b>{title}</b>{children}</div>
)
export const Callout = ({ kind = 'info', children }) => {
  const I = { info: Info, warn: AlertTriangle, bad: XCircle, ok: CheckCircle2 }[kind]
  return <div className={'callout ' + kind} role={kind === 'bad' ? 'alert' : undefined}><I size={17} /><div>{children}</div></div>
}
export const Badge = ({ value, label }) => value ? <span className={'badge b-' + String(value).replace(' ', '.')}>{label || value}</span> : <span className="badge b-none">No data</span>
export const Avatar = ({ name, small }) => <div className={'avatar' + (small ? ' sm' : '')}>{(name || '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()}</div>

export function Field({ label, hint, children }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>
}
export const Select = ({ value, onChange, options, placeholder, ...p }) => (
  <select className="select" value={value ?? ''} onChange={(e) => onChange(e.target.value)} {...p}>
    {placeholder && <option value="">{placeholder}</option>}
    {options.map((o) => { const v = typeof o === 'object' ? o.value : o; const l = typeof o === 'object' ? o.label : o; return <option key={v} value={v}>{l}</option> })}
  </select>
)
export function Tabs({ tabs, value, onChange }) {
  return <div className="tabs" role="tablist">{tabs.map((t) => <button key={t.id} role="tab" aria-selected={value === t.id} className={value === t.id ? 'on' : ''} onClick={() => onChange(t.id)}>{t.label}</button>)}</div>
}
export function Modal({ title, onClose, children, footer }) {
  useEffect(() => { const h = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h) }, [onClose])
  return (
    <div className="modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-h"><h2>{title}</h2><button className="btn ghost sm" onClick={onClose} aria-label="Close"><X size={18} /></button></div>
        <div className="modal-b">{children}</div>
        {footer && <div className="modal-f">{footer}</div>}
      </div>
    </div>
  )
}
export const bandColor = { Low: '#2B7A4B', Moderate: '#C98A0A', High: '#B3261E' }
export const fmt = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v) ? '–' : Number(v).toFixed(d))
