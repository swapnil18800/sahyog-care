'use client';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  FileText,
  LockKeyhole,
  RefreshCw,
  Send,
  ShieldCheck,
  Upload,
} from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import type {
  Me,
  Doc,
  Page,
  PatientOverview,
  AppointmentPreparation,
} from '@/lib/contracts';
import { Badge, Button, Card, CitationLink, Heading, Message } from '../ui';
import { Guard } from '../guard';
import { uploadRecord } from '@/lib/upload';
import SignedConsultations from './signed-consultations';
import './records.css';

type RecordDocument = Doc & {
  authenticity?: string;
  integrity_state?: string;
  scan_state?: string;
  review_state?: string;
  version?: number;
};
type PrescriptionField = {
  field: string;
  value: string | null;
  line_id: string;
  evidence: { page: number };
  uncertainty: boolean;
};
type RecordAnswer = {
  action: string;
  answer: string | null;
  citations: { document_id: string; page: number }[];
};
type Turn = { question: string; result: RecordAnswer };
const labels: Record<string, string> = {
  received: 'Received',
  validating: 'Checking file',
  processing: 'Reading document',
  needs_review: 'Review needed',
  ready: 'Ready',
  rejected: 'Not accepted',
  blocked: 'Not accepted',
  quarantined: 'Held for review',
  failed: 'Could not process',
};
function stateLabel(value: string) {
  return labels[value] || value.replaceAll('_', ' ');
}
function holdMessage(doc: RecordDocument) {
  if (
    ['rejected', 'blocked', 'failed'].includes(doc.state) ||
    doc.integrity_state === 'failed' ||
    doc.scan_state === 'blocked' ||
    doc.review_state === 'rejected'
  )
    return 'This file was not accepted. Its contents cannot be viewed or explained. Upload an original, unmodified synthetic document or ask your clinician for help.';
  if (doc.scan_state === 'unavailable')
    return 'The file safety check could not complete. The document stays private and unavailable for explanation until the check and review are complete.';
  if (
    doc.state === 'needs_review' ||
    doc.review_state === 'pending' ||
    doc.state === 'quarantined'
  )
    return 'Your upload needs review by your assigned doctor. Extracted details and chat stay unavailable until the required checks and source review are complete.';
  return 'Your file is being checked and processed. Details and chat become available only after the required checks are complete.';
}
const recovery: Record<string, string> = {
  clinician_handoff:
    'This question needs your clinician. I can help locate facts in the document, but cannot recommend treatment or explain which dose you should take.',
  insufficient_evidence:
    'I could not find enough information in this document. Try a specific question about the recorded details, or ask your clinician.',
  blocked_content:
    'Please ask a factual question about this document using respectful, non-explicit language. Relevant medical terms are welcome.',
  guardrail_unavailable:
    'The message safety check could not complete. Please try again later; no explanation was generated.',
  document_review_required:
    'This document has not completed the required checks and review. Its contents cannot be explained yet.',
};

function PatientRecords({ me }: { me: Me }) {
  const pid = me.patients[0]?.id;
  const [docs, setDocs] = useState<RecordDocument[]>([]);
  const [id, setId] = useState('');
  const [pages, setPages] = useState<Page[]>([]);
  const [fields, setFields] = useState<PrescriptionField[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState('');
  const [error, setError] = useState('');
  const [uploadError, setUploadError] = useState('');
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [viewing, setViewing] = useState(false);
  const [uploadState, setUploadState] = useState('');
  const [synthetic, setSynthetic] = useState(false);
  const [overview, setOverview] = useState<PatientOverview | null>(null);
  const [sharing, setSharing] = useState(false);
  const readVersion = useRef(0);
  const sourceDetails = useRef<HTMLDetailsElement>(null);
  const active = useRef(true);
  const chosen = docs.find((doc) => doc.id === id);
  const ready = chosen?.state === 'ready';
  const load = useCallback(async () => {
    if (!pid) return;
    setLoading(true);
    try {
      const result = await api<{ items: RecordDocument[] }>(
        `/patients/${pid}/documents`,
      );
      if (active.current) {
        setDocs(result.items);
        setError('');
      }
      if (me.role === 'patient') {
        const next = await api<PatientOverview>('/patient/overview');
        if (active.current) setOverview(next);
      }
    } catch (e) {
      if (active.current) setError(humanError(e));
    } finally {
      if (active.current) setLoading(false);
    }
  }, [pid, me.role]);
  useEffect(() => {
    active.current = true;
    void load();
    const timer = setInterval(() => void load(), 10000);
    return () => {
      active.current = false;
      readVersion.current++;
      clearInterval(timer);
    };
  }, [load]);
  useEffect(() => {
    if (chosen && !ready) {
      readVersion.current++;
      setPages([]);
      setFields([]);
      setTurns([]);
    }
  }, [chosen?.state, ready]);
  async function view(doc: RecordDocument, keepConversation = false) {
    const version = ++readVersion.current;
    setId(doc.id);
    setPages([]);
    setFields([]);
    setError('');
    if (!keepConversation) setTurns([]);
    if (doc.state !== 'ready') return;
    setViewing(true);
    try {
      const source = await api<{ items: Page[] }>(`/documents/${doc.id}/pages`);
      const extracted = await api<{ fields: PrescriptionField[] }>(
        `/documents/${doc.id}/prescription`,
      );
      if (active.current && version === readVersion.current) {
        setPages(source.items);
        setFields(extracted.fields);
      }
    } catch (e) {
      if (active.current && version === readVersion.current) setError(humanError(e));
    } finally {
      if (active.current && version === readVersion.current) setViewing(false);
    }
  }
  async function showCitation(page: number) {
    if (!chosen || chosen.state !== 'ready') return;
    await view(chosen, true);
    requestAnimationFrame(() => {
      if (sourceDetails.current) sourceDetails.current.open = true;
      document
        .getElementById(`record-page-${page}`)
        ?.scrollIntoView({ block: 'nearest' });
    });
  }
  async function ask(value = question) {
    const text = value.trim();
    if (!ready || !text || busy || viewing) return;
    const sourceId = id;
    const version = readVersion.current;
    setBusy(true);
    setError('');
    setQuestion('');
    try {
      const result = await post<RecordAnswer>('/questions', {
        document_id: sourceId,
        question: text,
      });
      if (active.current && version === readVersion.current)
        setTurns((previous) => [...previous.slice(-5), { question: text, result }]);
    } catch (e) {
      if (active.current && version === readVersion.current) {
        setError(humanError(e));
        setQuestion(text);
      }
    } finally {
      if (active.current) setBusy(false);
    }
  }
  async function retryValidation() {
    if (!chosen || chosen.version === undefined || sharing) return;
    setSharing(true);
    setError('');
    try {
      await post(`/documents/${chosen.id}/retry-validation`, {
        expected_version: chosen.version,
      });
      await load();
    } catch (e) {
      if (active.current) setError(humanError(e));
    } finally {
      if (active.current) setSharing(false);
    }
  }
  async function shareForReview() {
    const appointment = overview?.appointment;
    if (!appointment || !chosen || sharing) return;
    setSharing(true);
    setError('');
    try {
      const preparation = await post<AppointmentPreparation>(
        `/bookings/${appointment.id}/documents`,
        { document_id: chosen.id },
      );
      if (active.current)
        setOverview((previous) =>
          previous?.appointment
            ? { ...previous, appointment: { ...previous.appointment, preparation } }
            : previous,
        );
    } catch (e) {
      if (active.current) setError(humanError(e));
    } finally {
      if (active.current) setSharing(false);
    }
  }
  async function upload(file: File) {
    if (!pid || !synthetic || uploading) return;
    setUploading(true);
    setUploadError('');
    try {
      const uploaded = await uploadRecord(file, pid, setUploadState, {
        syntheticDataConfirmed: true,
      });
      if (!active.current) return;
      readVersion.current++;
      setId(uploaded);
      setPages([]);
      setFields([]);
      setTurns([]);
      setUploadState(
        'Upload received. Safety checks and any required doctor review come before details or chat.',
      );
      await load();
    } catch (e) {
      if (active.current) {
        setUploadError(humanError(e));
        setUploadState('');
      }
    } finally {
      if (active.current) setUploading(false);
    }
  }
  return (
    <>
      {me.role === 'patient' && <SignedConsultations key={me.id} />}
      <div className="records-workspace">
        <aside className="records-library">
          <Card>
            <div className="section-title">
              <h2>Your documents</h2>
              <Button
                variant="ghost"
                aria-label="Refresh document status"
                disabled={loading}
                onClick={() => void load()}
              >
                <RefreshCw size={17} />
              </Button>
            </div>
            <p className="small-copy">
              {me.patients[0]?.display_name || 'Your profile'} · Private records
            </p>
            {loading && !docs.length && <Message>Loading your documents…</Message>}
            {docs.map((doc) => (
              <button
                key={doc.id}
                className={`record-library-item ${id === doc.id ? 'is-selected' : ''}`}
                aria-pressed={id === doc.id}
                onClick={() => void view(doc)}
              >
                <FileText size={21} aria-hidden="true" />
                <span>
                  <strong>{doc.title}</strong>
                  <small>
                    {doc.page_count} page{doc.page_count === 1 ? '' : 's'}
                  </small>
                  <Badge tone={doc.state === 'ready' ? 'green' : 'amber'}>
                    {stateLabel(doc.state)}
                  </Badge>
                </span>
                <ArrowRight size={16} aria-hidden="true" />
              </button>
            ))}
            {!loading && !docs.length && (
              <p className="record-empty">
                Your documents will appear here after upload.
              </p>
            )}
          </Card>
          {me.role === 'patient' && (
            <Card className="record-upload-card">
              <span className="record-feature-icon">
                <Upload size={22} aria-hidden="true" />
              </span>
              <h2>Add a prescription</h2>
              <p>PDF, PNG or JPEG · Up to 1 MB</p>
              <label className="record-checkbox">
                <input
                  type="checkbox"
                  checked={synthetic}
                  onChange={(event) => setSynthetic(event.target.checked)}
                  disabled={uploading}
                />
                <span>This file contains fictional demo data only.</span>
              </label>
              <label
                className={`record-upload-control ${!synthetic || uploading ? 'is-disabled' : ''}`}
              >
                <Upload size={18} aria-hidden="true" />
                {uploading ? 'Uploading…' : 'Choose a document'}
                <input
                  aria-label="Upload synthetic prescription"
                  type="file"
                  accept="application/pdf,image/png,image/jpeg"
                  disabled={!synthetic || uploading}
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) void upload(file);
                    event.target.value = '';
                  }}
                />
              </label>
              <p className="record-upload-help">
                Original, unmodified files only. Unknown sources need safety checks and
                assigned-doctor review before explanation.
              </p>
              {uploadState && <Message>{uploadState}</Message>}
              {uploadError && <Message error>{uploadError}</Message>}
            </Card>
          )}
        </aside>
        <div className="records-detail">
          {!chosen && (
            <Card className="records-welcome">
              <span className="record-feature-icon">
                <FileText size={30} aria-hidden="true" />
              </span>
              <h2>A clearer view of your care.</h2>
              <p>
                Choose a document to read the source, see extracted prescription details
                and ask factual questions with page citations.
              </p>
              <div>
                <ShieldCheck size={18} aria-hidden="true" />
                <span>Files that fail checks stay unavailable for explanation.</span>
              </div>
            </Card>
          )}
          {chosen && !ready && (
            <Card className="record-held">
              <span className="record-feature-icon">
                <LockKeyhole size={27} aria-hidden="true" />
              </span>
              <Badge tone="amber">{stateLabel(chosen.state)}</Badge>
              <h2>Checks come before answers.</h2>
              <p>{holdMessage(chosen)}</p>
              <Button
                variant="secondary"
                onClick={() => void load()}
                disabled={loading}
              >
                {loading ? 'Checking status…' : 'Refresh status'}
              </Button>
              {me.role === 'patient' &&
                chosen.scan_state === 'unavailable' &&
                chosen.version !== undefined && (
                  <Button
                    variant="secondary"
                    onClick={() => void retryValidation()}
                    disabled={sharing}
                  >
                    {sharing ? 'Requesting checks…' : 'Retry file safety check'}
                  </Button>
                )}
              {me.role === 'patient' && chosen.state === 'needs_review' && (
                <div className="record-share-review">
                  {overview?.appointment ? (
                    <>
                      <h3>Choose who can review this file</h3>
                      <p>
                        Share this upload with {overview.appointment.doctor_name}, the
                        doctor for your next appointment. Only that assigned clinician
                        can review it.
                      </p>
                      {overview.appointment.preparation.documents.some(
                        (document) => document.id === chosen.id,
                      ) ? (
                        <Badge tone="green">Shared with your appointment doctor</Badge>
                      ) : (
                        <Button
                          variant="secondary"
                          onClick={() => void shareForReview()}
                          disabled={sharing}
                        >
                          {sharing ? 'Sharing…' : 'Share with my appointment doctor'}
                        </Button>
                      )}
                    </>
                  ) : (
                    <>
                      <p>
                        Book an appointment first, then share this upload with its
                        assigned doctor for source review.
                      </p>
                      <Link className="button secondary" href="/doctors">
                        Find a doctor <ArrowRight size={16} />
                      </Link>
                    </>
                  )}
                </div>
              )}
              <p className="record-upload-help">
                File checks and manual source review cannot guarantee forensic
                authenticity. A known integrity failure cannot be overridden here.
              </p>
            </Card>
          )}
          {chosen && ready && (
            <>
              <Card className="record-source-card">
                <div className="section-title">
                  <div>
                    <p className="eyebrow">YOUR SOURCE DOCUMENT</p>
                    <h2>{chosen.title}</h2>
                  </div>
                  <Badge tone="green">Ready</Badge>
                </div>
                {viewing && <Message>Opening your document…</Message>}
                {!viewing && !pages.length && (
                  <Button variant="secondary" onClick={() => void view(chosen)}>
                    Open source document
                  </Button>
                )}
                {fields.length > 0 && (
                  <div className="record-extracted">
                    <h3>Details recorded in this document</h3>
                    <p>
                      Transcribed source information. This does not authorise treatment,
                      a dose or dispensing.
                    </p>
                    <dl>
                      {fields.map((field, index) => (
                        <div key={`${field.line_id}-${index}`}>
                          <dt>{field.field.replaceAll('_', ' ')}</dt>
                          <dd>
                            {field.uncertainty
                              ? 'Unclear — clinician review needed'
                              : field.value || 'Not recorded'}
                            <small>Page {field.evidence.page}</small>
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                )}
                {pages.length > 0 && (
                  <details className="record-source-pages" ref={sourceDetails}>
                    <summary>Read source pages ({pages.length})</summary>
                    {pages.map((page) => (
                      <article key={page.page} id={`record-page-${page.page}`}>
                        <h3>Page {page.page}</h3>
                        <pre>{page.text}</pre>
                      </article>
                    ))}
                  </details>
                )}
              </Card>
              <Card className="record-chat">
                <div className="section-title">
                  <h2>Ask this prescription</h2>
                  <FileText size={20} aria-hidden="true" />
                </div>
                <p>
                  Answers stay within the selected document. Medical decisions and
                  treatment questions belong with your clinician.
                </p>
                {!turns.length && (
                  <div className="record-question-starters">
                    {[
                      'Summarise this prescription',
                      'Which medicines are recorded?',
                      'What follow-up is recorded?',
                    ].map((text) => (
                      <button
                        key={text}
                        disabled={busy || viewing || !pages.length}
                        onClick={() => void ask(text)}
                      >
                        {text}
                        <ArrowRight size={15} aria-hidden="true" />
                      </button>
                    ))}
                  </div>
                )}
                <div className="record-chat-turns" aria-live="polite">
                  {turns.map((turn, index) => (
                    <article key={index}>
                      <p className="record-chat-question">{turn.question}</p>
                      <div className="record-chat-answer">
                        <p>
                          {turn.result.answer ||
                            recovery[turn.result.action] ||
                            'No explanation was generated. Please ask your clinician or try a factual question about the source.'}
                        </p>
                        {turn.result.citations.map((citation) => (
                          <CitationLink
                            key={`${citation.document_id}-${citation.page}`}
                            document={citation.document_id}
                            label="Source"
                            page={citation.page}
                            onClick={() => void showCitation(citation.page)}
                          />
                        ))}
                      </div>
                    </article>
                  ))}
                  {busy && (
                    <p className="record-chat-thinking">Checking your source…</p>
                  )}
                </div>
                <form
                  className="record-chat-form"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void ask();
                  }}
                >
                  <label htmlFor="record-question">
                    Your question about this document
                  </label>
                  <div>
                    <textarea
                      id="record-question"
                      rows={2}
                      maxLength={2000}
                      placeholder="Ask about this prescription…"
                      value={question}
                      disabled={busy || !pages.length}
                      onChange={(event) => setQuestion(event.target.value)}
                    />
                    <Button
                      type="submit"
                      disabled={busy || !question.trim() || !pages.length}
                      aria-label="Ask prescription question"
                    >
                      <Send size={18} aria-hidden="true" />
                    </Button>
                  </div>
                </form>
              </Card>
            </>
          )}
          {error && (
            <Message error>
              {error}
              <Button variant="ghost" onClick={() => void load()}>
                Refresh documents
              </Button>
            </Message>
          )}
        </div>
      </div>
    </>
  );
}

export default function Records({ me }: { me: Me | null }) {
  return (
    <>
      <Heading eyebrow="MY RECORDS" title="Your records. Clearer answers.">
        Read your source documents and ask factual questions with citations.
      </Heading>
      <Guard me={me}>{me && <PatientRecords key={me.id} me={me} />}</Guard>
    </>
  );
}
