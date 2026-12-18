import { useState } from 'react'
import { CalendarCheck, ClipboardList, Users } from 'lucide-react'
import { api } from '../api'
import ImportWizard from '../components/ImportWizard'
import { Async, PageHead, Panel, useAsync } from '../components/ui'

const ICON = { students: Users, marks: ClipboardList, attendance: CalendarCheck }

export default function ImportCenter() {
  const s = useAsync(() => api('/imports/kinds'), [])
  const [kind, setKind] = useState('marks')
  return (
    <>
      <PageHead title="Import data" sub="Upload CSV or Excel files. Every file is checked row by row, and nothing is saved until all rows are valid and you confirm." />
      <Async state={s}>{(kinds) => {
        const list = kinds.filter((k) => k.kind !== 'training'); const cur = list.find((k) => k.kind === kind) || list[0]
        return (
          <div className="grid" style={{ gridTemplateColumns: 'minmax(0,280px) minmax(0,1fr)', alignItems: 'start' }}>
            <div className="stack-s" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {list.map((k) => { const I = ICON[k.kind]; return <button key={k.kind} className={'kind' + (k.kind === cur.kind ? ' on' : '')} onClick={() => setKind(k.kind)}><I size={20} /><div><b style={{ textTransform: 'capitalize' }}>{k.kind}</b><span>{k.description}</span></div></button> })}
              <p className="small muted">Training data for the AI model is uploaded under <b>AI model</b>.</p>
            </div>
            <Panel title={`Import ${cur.kind}`}><ImportWizard key={cur.kind} kind={cur.kind} fields={cur.fields} /></Panel>
          </div>)
      }}</Async>
    </>
  )
}
