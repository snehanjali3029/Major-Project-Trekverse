import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { RefreshCw } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import ImportWizard from '../components/ImportWizard'
import { Async, Badge, Callout, Kpis, PageHead, Panel, Tabs, fmt, useAsync, useToast } from '../components/ui'
import { C } from './Dashboard'

const TRAIN_FIELDS = ['attendance', 'prev_cgpa', 'backlogs', 'internal', 'quiz', 'assignment', 'final_marks'].map((name) => ({ name, required: true }))

export default function ModelPage() {
  const { user } = useAuth(); const t = useToast(); const admin = user.role === 'admin'
  const s = useAsync(() => api('/model'), []); const [tab, setTab] = useState('perf'); const [busy, setBusy] = useState(false)
  const act = (p, msg) => { setBusy(true); return api(p, { method: 'POST' }).then(() => { t.success(msg); s.reload() }).catch((e) => t.error(e.message)).finally(() => setBusy(false)) }
  return (
    <>
      <PageHead title="AI model" sub="How the performance estimate is built, how well it works on held-out data, and where its limits are." />
      <Async state={s}>{(m) => {
        const a = m.active; const mt = a.metrics; const best = mt.table.find((r) => r.Model === mt.winner); const base = mt.table.find((r) => r.Model.startsWith('Baseline'))
        const tabs = [{ id: 'perf', label: 'Performance' }, { id: 'versions', label: 'Versions' }, ...(admin ? [{ id: 'train', label: 'Train on your data' }] : [])]
        const cm = mt.classification?.confusion
        return (
          <div className="stack">
            {m.synthetic && <Callout kind="warn"><b>The active model is trained on synthetic demo data.</b> These metrics show that the pipeline works, not how accurate it is on real students. Use "Train on your data" with institutional records.</Callout>}
            <Kpis items={[{ label: 'Active model', value: a.algorithm, sub: a.version }, { label: 'Holdout MAE', value: fmt(best['Test MAE'], 2), sub: `baseline ${fmt(base['Test MAE'], 2)} marks` }, { label: 'Holdout R²', value: fmt(best['Test R2'], 3), sub: `RMSE ${fmt(best['Test RMSE'], 2)}` },
              { label: 'Training split', value: `${mt.split.train} / ${mt.split.holdout}`, sub: `train / holdout, ${mt.split.cv_folds}-fold CV` }]} />
            <Tabs tabs={tabs} value={tab} onChange={setTab} />
            {tab === 'perf' && <>
              <Panel title="Model comparison" flush><div className="tbl-wrap"><table className="tbl dense"><thead><tr><th>Model</th><th className="r">CV MAE</th><th className="r">Test MAE</th><th className="r">Test RMSE</th><th className="r">Test R²</th><th>Tuned parameters</th></tr></thead><tbody>
                {mt.table.map((r) => <tr key={r.Model}><td><b>{r.Model}</b> {r.Model === mt.winner && <Badge value="Low" label="selected" />}</td><td className="r">{fmt(r['CV MAE'], 2)}</td><td className="r">{fmt(r['Test MAE'], 2)}</td><td className="r">{fmt(r['Test RMSE'], 2)}</td><td className="r">{fmt(r['Test R2'], 3)}</td><td className="small muted">{r.Params || '-'}</td></tr>)}</tbody></table></div>
                <p className="small muted" style={{ padding: '10px 16px' }}>The model is chosen by cross-validated MAE on the training split. The holdout set was never used for tuning.</p></Panel>
              <div className="grid g2">
                <Panel title="Error by model (lower is better)"><ResponsiveContainer width="100%" height={240}><BarChart data={mt.table} margin={{ left: -10 }}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="Model" fontSize={11} /><YAxis fontSize={12} /><Tooltip /><Legend />
                  <Bar isAnimationActive={false} dataKey="CV MAE" fill={C.glow} radius={[3, 3, 0, 0]} /><Bar isAnimationActive={false} dataKey="Test MAE" fill={C.ink} radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer></Panel>
                <Panel title="Feature importance"><ResponsiveContainer width="100%" height={240}><BarChart data={mt.importance.map((x) => ({ ...x, importance: +(x.importance * 100).toFixed(1) }))} layout="vertical" margin={{ left: 30 }}><CartesianGrid stroke={C.grid} horizontal={false} />
                  <XAxis type="number" fontSize={12} unit="%" /><YAxis type="category" dataKey="feature" fontSize={12} width={110} /><Tooltip /><Bar isAnimationActive={false} dataKey="importance" name="Importance" radius={3}>{mt.importance.map((_, i) => <Cell key={i} fill={C.teal} />)}</Bar></BarChart></ResponsiveContainer></Panel>
              </div>
              {mt.classification && <Panel title="Support classifier (optional)" actions={<span className="small muted">label: {mt.classification.label}</span>}>
                <div className="grid g2"><div><table className="tbl dense"><tbody>{[['Precision', mt.classification.precision], ['Recall', mt.classification.recall], ['F1 score', mt.classification.f1], ['ROC-AUC', mt.classification.roc_auc], ['PR-AUC', mt.classification.pr_auc]].map(([k, v]) => <tr key={k}><td>{k}</td><td className="r"><b>{fmt(v, 3)}</b></td></tr>)}</tbody></table></div>
                  <div><table className="tbl dense"><thead><tr><th></th><th className="r">Predicted OK</th><th className="r">Predicted support</th></tr></thead><tbody>
                    <tr><td>Actually OK</td><td className="r">{cm.tn}</td><td className="r">{cm.fp}</td></tr><tr><td>Actually needed support</td><td className="r">{cm.fn}</td><td className="r">{cm.tp}</td></tr></tbody></table>
                    <p className="small muted mt-s">Confusion matrix on the holdout set. False negatives are students who may be missed, which is why faculty review matters.</p></div></div></Panel>}
              <div className="grid g2">
                <Panel title="Error analysis"><ul className="list"><li>Typical error (MAE): <b>{fmt(best['Test MAE'], 2)}</b> marks</li><li>90% of errors are within <b>±{fmt(mt.error.q90_abs_error, 1)}</b> marks</li><li>Largest error on holdout: <b>{fmt(mt.error.worst_case_error, 1)}</b> marks</li><li>Average bias: <b>{fmt(mt.error.bias, 2)}</b> marks</li></ul></Panel>
                <Panel title="Safeguards"><ul className="list"><li>Leakage review: {mt.leakage_review}</li><li>Inputs: {m.active.features.join(', ')}</li><li>SHAP shows how the model reasons; it does not prove cause.</li><li>Estimates support discussion. Faculty review every consequential flag.</li></ul></Panel>
              </div></>}
            {tab === 'versions' && <Panel flush title="Model versions" actions={admin && <button className="btn sm" disabled={busy} onClick={() => act('/model/retrain-demo', 'New demo model trained')}><RefreshCw size={14} />Retrain on demo data</button>}>
              <div className="tbl-wrap"><table className="tbl"><thead><tr><th>Version</th><th>Algorithm</th><th>Trained on</th><th className="r">Rows</th><th className="r">Holdout MAE</th><th>Trained</th><th></th></tr></thead><tbody>
                {m.versions.map((v) => <tr key={v.version}><td><b>{v.version}</b> {v.active && <Badge value="Low" label="active" />}</td><td>{v.algorithm}</td><td className="small">{v.source}</td><td className="r">{v.rows}</td><td className="r">{fmt(v.mae, 2)}</td><td className="small">{v.trained_at.replace('T', ' ')}<div className="muted">{v.trained_by}</div></td>
                  <td className="r">{admin && !v.active && <button className="btn sm" disabled={busy} onClick={() => act(`/model/activate/${v.version}`, `${v.version} is now active`)}>Activate</button>}</td></tr>)}</tbody></table></div></Panel>}
            {tab === 'train' && admin && <Panel title="Train on institutional data">
              <div className="stack"><Callout kind="info">Upload historical records that include the final marks. Final marks are used only as the <b>target</b>, never as an input. Include only authorised data, from students who have already completed the exam.</Callout>
                <ImportWizard kind="training" fields={TRAIN_FIELDS} confirmLabel="Train and activate model" onDone={s.reload} /></div></Panel>}
          </div>)
      }}</Async>
    </>
  )
}
