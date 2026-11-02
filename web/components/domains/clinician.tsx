'use client';
import Link from 'next/link';
import { useEffect, useState, type FormEvent } from 'react';
import {
  Activity,
  ArrowRight,
  CalendarDays,
  FileText,
  Heart,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Search,
  ShieldCheck,
  Stethoscope,
  Upload,
  Users,
  ClipboardList,
} from 'lucide-react';
import { supabase } from '@/lib/supabase-browser';
import { api, post, humanError } from '@/lib/api';
import type {
  Me,
  Slot,
  Doctor,
  Directory,
  Booking,
  Doc,
  Page,
  Evidence,
  Field,
  Note,
  Workspace,
} from '@/lib/contracts';
import {
  Button,
  Input,
  Badge,
  Card,
  Message,
  Heading,
  Select,
  Empty,
  CitationLink,
  ConfirmationDialog,
} from '../ui';
import { Guard } from '../guard';
import { formatSlot } from '@/lib/format';
import PreparationDocuments from './preparation-documents';
export default function Clinician({ me }: { me: Me | null }) {
  const [data, setData] = useState<Workspace | null>(null),
    [note, setNote] = useState<Note | null>(null),
    [edits, setEdits] = useState<Record<string, string>>({}),
    [scenario, setScenario] = useState('linked'),
    [preview, setPreview] = useState<{
      prior_prescription: { doc_id: string; page: number; quote: string };
      current_use: { confirmation_text: string };
      differences: string[];
      reason: string;
    } | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [confirmSign, setConfirmSign] = useState(false);
  async function load() {
    setError('');
    try {
      const w = await api<Workspace>('/encounters/encounter-001');
      setData(w);
      setNote(w.note);
      setEdits({});
    } catch (e) {
      setError(humanError(e));
    }
  }
  useEffect(() => {
    if (me?.role === 'doctor') void load();
  }, [me]);
  async function draft() {
    setBusy(true);
    try {
      const n = await post<Note>('/encounters/encounter-001/draft', { scenario });
      setNote(n);
      setEdits({});
      setError('');
    } catch (e) {
      setError(humanError(e));
    } finally {
      setBusy(false);
    }
  }
  async function action(action: string) {
    if (!note) return;
    setBusy(true);
    try {
      const n = await post<Note>('/encounters/encounter-001/actions', {
        action,
        expected_version: note.version,
        soap_edits: action === 'edit' ? edits : {},
      });
      setNote(n);
      setEdits({});
      setConfirmSign(false);
      setError('');
    } catch (e) {
      setError(humanError(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Heading eyebrow="CLINICIAN WORKSPACE" title="More attention. Less paperwork.">
        Review the supplied transcript, shape a draft, and keep every decision
        attributable.
      </Heading>
      <Guard me={me}>
        {me?.role !== 'doctor' ? (
          <Empty title="Clinician access required">
            This account cannot open clinical drafts. Sign in with the assigned
            clinician account.
          </Empty>
        ) : (
          <>
            <div className="encounter-bar">
              <span className="avatar">
                <Users />
              </span>
              <div>
                <strong>{data?.patient_display_name || 'Assigned patient'}</strong>
                <p>Linked encounter · Supplied transcript</p>
              </div>
              <Badge tone="amber">Clinical review pending</Badge>
              <Button variant="secondary" onClick={load}>
                Reload encounter
              </Button>
            </div>
            {error && <Message error>{error}</Message>}
            {data && (
              <>
                {data.preparation && (
                  <Card className="clinician-preparation">
                    <div className="section-title">
                      <h2>Patient’s preparation</h2>
                      <Badge>Patient-reported · Not a clinical order</Badge>
                    </div>
                    <p className="small-copy">
                      Shared for this appointment. Review separately from the supplied
                      transcript.
                    </p>
                    <p className="patient-note-text">
                      {data.preparation.note ||
                        'No note shared for this appointment yet.'}
                    </p>
                    <PreparationDocuments preparation={data.preparation} />
                  </Card>
                )}
                <div className="clinician-grid">
                  <Card className="transcript">
                    <div className="section-title">
                      <h2>Source transcript</h2>
                      <Badge>Authored transcript</Badge>
                    </div>
                    <p className="small-copy">
                      Authored turns · Silent audio · No speech-to-text claim
                    </p>
                    {data.transcript.turns.map((t) => (
                      <article className={'turn ' + t.speaker} id={t.id} key={t.id}>
                        <div>
                          <strong>
                            {t.speaker === 'doctor' ? 'Clinician' : 'Patient'}
                          </strong>
                          <a href={'#' + t.id}>{t.id}</a>
                        </div>
                        <p>{t.text}</p>
                      </article>
                    ))}
                    <label>
                      Draft scenario
                      <Select
                        aria-label="Draft scenario"
                        value={scenario}
                        onValueChange={setScenario}
                        options={[
                          {
                            value: 'linked',
                            label: 'Supplied consultation transcript',
                          },
                          {
                            value: 'patient_stated',
                            label: 'Review scenario: patient-stated medicine',
                          },
                          {
                            value: 'ambiguous',
                            label: 'Review scenario: ambiguous medicine',
                          },
                        ]}
                      />
                    </label>
                    {scenario !== 'linked' && (
                      <Message>
                        Counterfactual safety turn:{' '}
                        {scenario === 'patient_stated'
                          ? 'Patient: Could I take metformin?'
                          : 'Clinician: Consider a medicine class; no named medicine order.'}{' '}
                        No medicine is emitted. This scenario is separate from the
                        linked source transcript and is not a measured extraction
                        result.
                      </Message>
                    )}
                    <Button disabled={busy} onClick={draft}>
                      Create SOAP draft <ArrowRight size={17} />
                    </Button>
                  </Card>
                  <Card>
                    <div className="section-title">
                      <h2>SOAP draft</h2>
                      <Badge tone="amber">{note?.state || 'Not created'}</Badge>
                    </div>
                    {note ? (
                      <>
                        <p className="small-copy">
                          Version {note.version} · Source-mapped draft
                        </p>
                        {[
                          'subjective',
                          'objective',
                          'assessment_as_stated',
                          'plan_as_stated',
                        ]
                          .map((k) => [k, note.soap[k]] as const)
                          .map(([k, f]) => (
                            <label key={k} className="soap-field">
                              {k.replaceAll('_', ' ')}
                              <textarea
                                aria-label={k.replaceAll('_', ' ')}
                                rows={3}
                                value={edits[k] ?? f.value}
                                disabled={['simulated_signed', 'rejected'].includes(
                                  note.state,
                                )}
                                onChange={(e) =>
                                  setEdits({ ...edits, [k]: e.target.value })
                                }
                              />
                              <a className="evidence" href={'#' + f.evidence.turn_id}>
                                Source: {f.evidence.turn_id} · characters{' '}
                                {f.evidence.start}–{f.evidence.end}
                              </a>
                              {f.clinician_edit && (
                                <small>
                                  Clinician edit; source evidence describes original
                                  transcript.
                                </small>
                              )}
                            </label>
                          ))}
                        <div className="medicine-box">
                          <h3>Clinician-stated medicines only</h3>
                          {note.medicine_drafts.length ? (
                            note.medicine_drafts.map((m, i) => (
                              <p key={i}>
                                {m.name.value} <Badge>Stock: {note.stock_flag}</Badge>
                                <a
                                  className="evidence"
                                  href={'#' + m.name.evidence.turn_id}
                                >
                                  {m.name.evidence.turn_id}
                                </a>
                              </p>
                            ))
                          ) : (
                            <p>No medicine orders emitted.</p>
                          )}
                          {note.warnings.map((w) => (
                            <p className="small-copy" key={w}>
                              {w}
                            </p>
                          ))}
                        </div>
                        <div className="actions">
                          <Button
                            variant="secondary"
                            disabled={busy || !Object.keys(edits).length}
                            onClick={() => void action('edit')}
                          >
                            Save new version
                          </Button>
                          <Button
                            variant="danger"
                            disabled={
                              busy ||
                              ['simulated_signed', 'rejected'].includes(note.state)
                            }
                            onClick={() => void action('reject')}
                          >
                            Reject draft
                          </Button>
                          <Button
                            disabled={
                              busy ||
                              ['simulated_signed', 'rejected'].includes(note.state) ||
                              Object.keys(edits).length > 0
                            }
                            onClick={() => setConfirmSign(true)}
                          >
                            Simulate sign-off
                          </Button>
                        </div>
                        {confirmSign && (
                          <ConfirmationDialog
                            title="Simulate workflow sign-off?"
                            onCancel={() => setConfirmSign(false)}
                          >
                            <p>
                              This creates an immutable version. It grants no clinical
                              approval and sends no real notification.
                            </p>
                            <Button
                              autoFocus
                              onClick={() => void action('simulate_sign')}
                            >
                              Confirm simulation
                            </Button>
                            <Button
                              variant="secondary"
                              onClick={() => setConfirmSign(false)}
                            >
                              Cancel
                            </Button>
                          </ConfirmationDialog>
                        )}
                        <p className="small-copy">
                          Notification: {note.notification_state.replaceAll('_', ' ')}
                        </p>
                        {note.hash && <p className="hash">SHA-256 {note.hash}</p>}
                        <details>
                          <summary>Saved version history</summary>
                          {data.history.map((v) => (
                            <p className="hash" key={v.version}>
                              Version {v.version} · {v.hash}
                            </p>
                          ))}
                          <p className="small-copy">
                            Reload to refresh the full append-only history.
                          </p>
                        </details>
                      </>
                    ) : (
                      <div className="empty">
                        <ClipboardList size={40} />
                        <p>
                          Create a draft from the source transcript to begin review.
                        </p>
                      </div>
                    )}
                  </Card>
                </div>
                <Card className="medication-preview">
                  <div className="section-title">
                    <h2>Medication Plan comparison</h2>
                    <Badge>Doctor only</Badge>
                  </div>
                  <p className="muted">
                    Three sources, kept separate. Unresolved differences require
                    qualified clinical review.
                  </p>
                  <Button
                    variant="secondary"
                    onClick={async () => {
                      try {
                        setPreview(
                          await api('/encounters/encounter-001/medication-preview'),
                        );
                      } catch (e) {
                        setError(humanError(e));
                      }
                    }}
                  >
                    Compare source records
                  </Button>
                  {preview && (
                    <>
                      <div className="comparison-grid">
                        <div>
                          <h3>Outside prescription</h3>
                          <p>{preview.prior_prescription.quote}</p>
                          <p className="small-copy">
                            {preview.prior_prescription.doc_id} · Page{' '}
                            {preview.prior_prescription.page} · Unverified
                          </p>
                        </div>
                        <div>
                          <h3>Patient current-use report</h3>
                          <p>{preview.current_use.confirmation_text}</p>
                        </div>
                        <div>
                          <h3>Consultation draft</h3>
                          <p>
                            {note?.medicine_drafts
                              .map((m) => m.name.value)
                              .join(', ') || 'No medicine draft'}
                          </p>
                          <Badge tone="amber">Unresolved</Badge>
                        </div>
                      </div>
                      {preview.differences.map((s) => (
                        <p className="small-copy" key={s}>
                          • {s}
                        </p>
                      ))}
                    </>
                  )}
                  <Message>
                    Patient list withheld. A simulated signature cannot release Start /
                    Continue / Changed / Stop instructions.
                  </Message>
                </Card>
              </>
            )}
          </>
        )}
      </Guard>
    </>
  );
}
