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
} from '../ui';
import { Guard } from '../guard';
import { formatSlot } from '@/lib/format';
import { uploadRecord } from '@/lib/upload';
import SignedConsultations from './signed-consultations';
export default function Records({ me }: { me: Me | null }) {
  const pid = me?.patients[0]?.id || 'patient-001';
  const [docs, setDocs] = useState<Doc[]>([]),
    [id, setId] = useState('document-101'),
    [pages, setPages] = useState<Page[]>([]),
    [question, setQuestion] = useState(
      'What status is recorded for the historical encounter?',
    ),
    [answer, setAnswer] = useState<{
      action: string;
      answer: string | null;
      citations: { document_id: string; page: number }[];
    } | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [uploadState, setUploadState] = useState(''),
    [loading, setLoading] = useState(false),
    [fields, setFields] = useState<
      {
        field: string;
        value: string | null;
        line_id: string;
        evidence: { page: number };
        uncertainty: boolean;
      }[]
    >([]);
  const load = () => {
    if (me) {
      setLoading(true);
      api<{ items: Doc[] }>(`/patients/${pid}/documents`)
        .then((r) => {
          setDocs(r.items);
          if (!r.items.some((d) => d.id === id)) {
            setId(r.items[0]?.id || '');
            setPages([]);
            setFields([]);
            setAnswer(null);
          }
        })
        .catch((e) => setError(humanError(e)))
        .finally(() => setLoading(false));
    }
  };
  useEffect(() => {
    load();
  }, [me, pid]);
  async function view(docid: string, keepAnswer = false) {
    setFields([]);
    setId(docid);
    if (!keepAnswer) setAnswer(null);
    setError('');
    try {
      setPages((await api<{ items: Page[] }>(`/documents/${docid}/pages`)).items);
      setFields(
        (await api<{ fields: typeof fields }>(`/documents/${docid}/prescription`))
          .fields,
      );
    } catch (e) {
      setPages([]);
      setError(humanError(e));
    }
  }
  async function ask() {
    setBusy(true);
    setError('');
    try {
      setAnswer(await post('/questions', { document_id: id, question }));
    } catch (e) {
      setError(humanError(e));
    } finally {
      setBusy(false);
    }
  }
  async function upload(file: File) {
    setBusy(true);
    setError('');
    try {
      await uploadRecord(file, pid, setUploadState);
      setUploadState('Received. Processing is queued; refresh status shortly.');
      load();
    } catch (e) {
      setError(humanError(e));
      setUploadState('Upload not completed. Your existing records are preserved.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Heading eyebrow="MY RECORDS" title="Your records. Clearer answers.">
        Private documents and factual answers with the exact source page.
      </Heading>
      <Guard me={me}>
        {me?.role === 'patient' && <SignedConsultations key={me.id} />}
        <div className="records-layout">
          <div>
            <Card>
              <div className="section-title">
                <h2>Patient documents</h2>
                <Button variant="ghost" onClick={load} disabled={loading}>
                  {loading ? 'Refreshing…' : 'Refresh status'}
                </Button>
              </div>
              <p className="small-copy">
                {me?.patients.find((p) => p.id === pid)?.display_name || 'Your profile'}{' '}
                · Private records
              </p>
              {docs.map((d) => (
                <button
                  key={d.id}
                  className={`document-row ${id === d.id ? 'chosen' : ''}`}
                  onClick={() => void view(d.id)}
                >
                  <span className="icon-tile">
                    <FileText size={21} />
                  </span>
                  <span>
                    <strong>{d.title}</strong>
                    <small>
                      {d.id} · {d.page_count} pages
                    </small>
                  </span>
                  <Badge tone={d.state === 'ready' ? 'green' : 'amber'}>
                    {d.state}
                  </Badge>
                </button>
              ))}
              {!loading && !docs.length && <p>No accessible documents.</p>}
              <label className="upload">
                <Upload size={25} />
                <strong>{busy ? 'Please wait…' : 'Upload a synthetic record'}</strong>
                <span>Supplied patient-owned PDF only · Up to 1 MB locally</span>
                <input
                  aria-label="Upload synthetic PDF"
                  disabled={busy}
                  type="file"
                  accept="application/pdf"
                  onChange={(e) => {
                    if (e.target.files?.[0]) void upload(e.target.files[0]);
                  }}
                />
              </label>
              {uploadState && <Message>{uploadState}</Message>}
            </Card>
            <Card>
              <h2>Ask your record</h2>
              <p className="muted">
                Source lookup currently answers the recorded encounter status. Diagnosis
                and dose questions go to a clinician.
              </p>
              <label>
                Source document
                <Select
                  aria-label="Question source document"
                  value={id}
                  disabled={!docs.length}
                  placeholder="Choose a record"
                  onValueChange={(value) => {
                    setId(value);
                    setAnswer(null);
                  }}
                  options={docs.map((d) => ({ value: d.id, label: d.title }))}
                />
              </label>
              <label>
                Your question
                <textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  rows={3}
                />
              </label>
              <Button disabled={busy} onClick={ask}>
                {busy ? 'Checking source…' : 'Ask with sources'}{' '}
                <ArrowRight size={17} />
              </Button>
              {answer && (
                <div className="answer">
                  <Badge tone={answer.answer ? 'green' : 'amber'}>
                    {answer.action.replaceAll('_', ' ')}
                  </Badge>
                  <p>
                    {answer.answer ||
                      'The record cannot support a medical answer. Please ask a clinician.'}
                  </p>
                  {answer.citations.map((c) => (
                    <CitationLink
                      key={c.document_id + c.page}
                      document={c.document_id}
                      page={c.page}
                      onClick={() => void view(c.document_id, true)}
                    />
                  ))}
                </div>
              )}
            </Card>
          </div>
          <div>
            <Card className="document-viewer">
              <div className="section-title">
                <h2>Document viewer</h2>
                <FileText size={20} />
              </div>
              <p className="small-copy">{id} · Exact mapped page text</p>
              {pages.length ? (
                pages.map((p) => (
                  <article key={p.page} id={'page-' + p.page} className="paper">
                    <div className="paper-head">
                      <span>SAHYOG CARE</span>
                      <Badge>Clinical record</Badge>
                    </div>
                    <h3>Page {p.page}</h3>
                    <pre>{p.text}</pre>
                  </article>
                ))
              ) : (
                <div className="empty">
                  <FileText size={40} />
                  <p>Select a document to view its source pages.</p>
                </div>
              )}
              {fields.length > 0 && (
                <div className="medicine-box">
                  <h3>Prescription details from the source</h3>
                  <p className="small-copy">
                    Recorded generic names and strengths. These entries transcribe the
                    source; they do not authorise treatment or dispensing.
                  </p>
                  {fields.map((f, i) => (
                    <p key={i}>
                      <strong>{f.field.replaceAll('_', ' ')}</strong>:{' '}
                      {f.uncertainty
                        ? 'Unreadable / review required'
                        : f.value || 'Not supplied'}{' '}
                      <span className="small-copy">
                        · {f.line_id} · Page {f.evidence.page}
                      </span>
                    </p>
                  ))}
                </div>
              )}
            </Card>
            <div className="safety-note">
              <LockKeyhole size={20} />
              <p>
                Start / Continue / Changed / Stop instructions are unavailable. Clinical
                approval and a real signature are absent.
              </p>
            </div>
          </div>
        </div>
        {error && <Message error>{error}</Message>}
      </Guard>
    </>
  );
}
