import { useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Download, FileSpreadsheet, UploadCloud } from 'lucide-react'
import { api, csvDownload, download } from '../api'
import { Callout, Panel, Select, useToast } from './ui'

const STEPS = ['Upload file', 'Match columns', 'Check data', 'Import']

export default function ImportWizard({ kind, fields, onDone, confirmLabel = 'Import data' }) {
  const t = useToast(); const inp = useRef()
  const [step, setStep] = useState(0); const [file, setFile] = useState(null); const [over, setOver] = useState(false)
  const [pre, setPre] = useState(null); const [map, setMap] = useState({}); const [val, setVal] = useState(null)
  const [ok, setOk] = useState(false); const [busy, setBusy] = useState(false); const [res, setRes] = useState(null)

  const reset = () => { setStep(0); setFile(null); setPre(null); setMap({}); setVal(null); setOk(false); setRes(null); if (inp.current) inp.current.value = '' }
  const form = (extra = {}) => { const f = new FormData(); f.append('kind', kind); f.append('file', file); f.append('mapping', JSON.stringify(map)); Object.entries(extra).forEach(([k, v]) => f.append(k, v)); return f }

  const pick = async (f) => {
    if (!f) return
    if (!/\.(csv|xlsx)$/i.test(f.name)) { t.error('Choose a .csv or .xlsx file'); return }
    setBusy(true)
    try {
      const fd = new FormData(); fd.append('kind', kind); fd.append('file', f)
      const p = await api('/imports/preview', { method: 'POST', form: fd })
      setFile(f); setPre(p); setMap(p.suggested_mapping); setVal(null); setStep(1)
    } catch (e) { t.error(e.message) } finally { setBusy(false) }
  }
  const missing = fields.filter((f) => f.required && !map[f.name])
  const check = async () => {
    setBusy(true)
    try { setVal(await api('/imports/validate', { method: 'POST', form: form() })); setStep(2) } catch (e) { t.error(e.message) } finally { setBusy(false) }
  }
  const commit = async () => {
    setBusy(true)
    try { const r = await api('/imports/commit', { method: 'POST', form: form({ authorized: true }) }); setRes(r); setStep(3); onDone?.(r); t.success('Import complete') }
    catch (e) { t.error(e.message); if (e.data?.detail?.errors) setVal({ ...val, valid: false, errors: e.data.detail.errors, error_count: e.data.detail.errors.length }) } finally { setBusy(false) }
  }

  return (
    <div>
      <div className="stepper" aria-label="Import steps">{STEPS.map((s, i) => <div key={s} className={'step ' + (i === step ? 'on' : i < step ? 'done' : '')}><i>{i < step ? '✓' : i + 1}</i>{s}</div>)}</div>

      {step === 0 && (
        <div className="stack">
          <div className={'drop' + (over ? ' over' : '')} onClick={() => inp.current.click()} onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]) }} role="button" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && inp.current.click()}>
            <UploadCloud size={34} /><div><b>{busy ? 'Reading file…' : 'Drop a file here or click to browse'}</b></div><div className="small muted">CSV or Excel (.xlsx), up to 10 MB</div>
            <input ref={inp} type="file" accept=".csv,.xlsx" hidden onChange={(e) => pick(e.target.files[0])} /></div>
          <div className="row between wrap"><span className="small muted">Expected columns: {fields.map((f) => f.name + (f.required ? '' : ' (optional)')).join(', ')}</span>
            <button className="btn sm" onClick={() => download(`/imports/template/${kind}.csv`, `${kind}_template.csv`).catch((e) => t.error(e.message))}><Download size={14} />Download template</button></div>
        </div>)}

      {step === 1 && pre && (
        <div className="stack">
          <div className="row"><FileSpreadsheet size={20} color="var(--teal)" /><b>{file.name}</b><span className="muted small">{pre.rows} rows · {pre.columns.length} columns</span></div>
          <Panel title="Match your columns to TREKVERSE fields" flush><div className="tbl-wrap"><table className="tbl dense"><thead><tr><th>TREKVERSE field</th><th>Column in your file</th></tr></thead><tbody>
            {fields.map((f) => <tr key={f.name}><td><b>{f.name}</b> {f.required ? <span className="chip">required</span> : <span className="chip">optional</span>}</td>
              <td style={{ width: 280 }}><Select value={map[f.name] || ''} onChange={(v) => { setMap({ ...map, [f.name]: v }); setVal(null) }} placeholder={f.required ? 'Choose column…' : 'Skip'} options={pre.columns} aria-label={`Column for ${f.name}`} /></td></tr>)}</tbody></table></div></Panel>
          <Panel title="Preview of first rows" flush><div className="tbl-wrap"><table className="tbl dense"><thead><tr>{pre.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead><tbody>
            {pre.sample.map((r, i) => <tr key={i}>{pre.columns.map((c) => <td key={c}>{r[c]}</td>)}</tr>)}</tbody></table></div></Panel>
          {missing.length > 0 && <Callout kind="warn">Match a column for: <b>{missing.map((m) => m.name).join(', ')}</b></Callout>}
          <div className="row"><button className="btn" onClick={reset}>Choose another file</button><button className="btn primary" disabled={missing.length > 0 || busy} onClick={check}>{busy ? 'Checking…' : 'Check data'}</button></div>
        </div>)}

      {step === 2 && val && (
        <div className="stack">
          {val.valid ? <Callout kind="ok"><b>All {val.rows} rows passed validation.</b>{val.new_students != null && <> {val.new_students} new student(s) will be created and {val.updates} existing record(s) updated.</>} Nothing has been saved yet.</Callout>
            : <Callout kind="bad"><b>{val.error_count} problem(s) found. Nothing was imported.</b> Fix the file and upload it again, or adjust the column matching.</Callout>}
          {!val.valid && <Panel title={`Row-level errors${val.error_count > val.errors.length ? ` (first ${val.errors.length})` : ''}`} flush
            actions={<button className="btn sm" onClick={() => csvDownload(val.errors, `${kind}_errors.csv`)}><Download size={14} />Download errors</button>}>
            <div className="tbl-wrap" style={{ maxHeight: 320, overflow: 'auto' }}><table className="tbl dense"><thead><tr><th>Row</th><th>Field</th><th>Problem</th></tr></thead><tbody>
              {val.errors.map((e, i) => <tr key={i}><td className="num">{e.row || '–'}</td><td>{e.field}</td><td>{e.message}</td></tr>)}</tbody></table></div></Panel>}
          {val.valid && <label className="check"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} />
            <span><b>I am authorised to import this data.</b><br /><span className="small muted">It is institutional student data processed for academic support only. The raw file is not stored.</span></span></label>}
          <div className="row"><button className="btn" onClick={() => setStep(1)}>Back</button><button className="btn" onClick={reset}>Start over</button>
            {val.valid && <button className="btn primary" disabled={!ok || busy} onClick={commit}>{busy ? 'Working…' : confirmLabel}</button>}</div>
        </div>)}

      {step === 3 && res && (
        <div className="stack">
          <Callout kind="ok"><CheckCircle2 size={0} />
            {res.model_version ? <><b>Model {res.model_version} trained and activated</b> ({res.algorithm}) on {res.rows} rows. See the AI model page for metrics.</>
              : <><b>Import complete.</b> {res.created} created, {res.updated} updated.</>}</Callout>
          {res.credentials?.length > 0 && <Callout kind="warn"><AlertTriangle size={0} /><b>Temporary passwords were generated for {res.credentials.length} new student(s).</b> This is the only time they are shown. Download and share them securely.
            <div className="mt-s"><button className="btn sm" onClick={() => csvDownload(res.credentials, 'new_student_credentials.csv')}><Download size={14} />Download credentials</button></div></Callout>}
          <div><button className="btn primary" onClick={reset}>Import another file</button></div>
        </div>)}
    </div>
  )
}
