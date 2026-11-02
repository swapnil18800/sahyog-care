'use client';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Clock3,
  FileText,
  Mic,
  RefreshCw,
  Square,
  Stethoscope,
  X,
} from 'lucide-react';
import { api, post } from '@/lib/api';
import type { Me } from '@/lib/contracts';
import {
  consultationDate,
  consultationError,
  soapLabels,
  uploadConsultationAudio,
  type Consultation,
  type ConsultationRecord,
  type DoctorSchedule,
  type PatientSummary,
  type Soap,
} from '@/lib/consultations';
import { recordingToWav, useAudioRecorder } from '@/lib/use-audio-recorder';
import { Badge, Button, Card, ConfirmationDialog, Input, Message } from '../ui';
import PreparationDocuments from './preparation-documents';
import './doctor-workspace.css';
import DoctorBrief from './doctor-brief';
import DoctorDocumentReview from './doctor-document-review';

function RecordList({
  records,
  empty,
}: {
  records: ConsultationRecord[];
  empty: string;
}) {
  if (!records.length) return <p className="doctor-empty-copy">{empty}</p>;
  return (
    <div className="doctor-records">
      {records.map((record) => (
        <details key={record.id}>
          <summary>
            <FileText size={17} aria-hidden="true" />
            <span>
              {record.title}
              {record.recorded_on && <small>{record.recorded_on}</small>}
            </span>
          </summary>
          {record.pages.length ? (
            record.pages.map((page, index) => (
              <article key={index}>
                <small>Source page {page.page_number || index + 1}</small>
                <pre>{page.text}</pre>
              </article>
            ))
          ) : (
            <p>No source page text is available.</p>
          )}
        </details>
      ))}
    </div>
  );
}

function ConsultationPanel({
  summary,
  enabled,
  onClose,
  onSaved,
}: {
  summary: PatientSummary;
  enabled: boolean;
  onClose: () => void;
  onSaved: (value: Consultation) => void;
}) {
  const [consultation, setConsultation] = useState<Consultation | null>(
    summary.consultation,
  );
  const [consent, setConsent] = useState(false);
  const [transcript, setTranscript] = useState(summary.consultation?.transcript || '');
  const [soap, setSoap] = useState<Soap | null>(summary.consultation?.soap || null);
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [audio, setAudio] = useState<Blob | null>(null);
  const mounted = useRef(true);
  const current = useRef(consultation);
  current.current = consultation;
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const accept = (value: Consultation) => {
    if (!mounted.current) return;
    setConsultation(value);
    setTranscript(value.transcript);
    setSoap(value.soap);
    setReviewed(false);
    onSaved(value);
  };
  async function transcribe(raw: Blob, isWav = false) {
    const active = current.current;
    if (!active || active.state === 'signed') return;
    setBusy('Preparing audio…');
    setError('');
    try {
      const wav = isWav ? raw : await recordingToWav(raw);
      if (!mounted.current) return;
      setAudio(wav);
      setBusy('Transcribing and drafting SOAP…');
      accept(await uploadConsultationAudio(active.id, active.version, wav));
      if (mounted.current) setAudio(null);
    } catch (e) {
      if (!mounted.current) return;
      let message = consultationError(e);
      try {
        const latest = await api<Consultation>(`/doctor/consultations/${active.id}`);
        if (mounted.current && latest.version > active.version) {
          accept(latest);
          if (latest.transcript) {
            setAudio(null);
            message +=
              ' The transcript was saved. Review it and create the SOAP draft below.';
          }
        }
      } catch {
        /* Keep the original recovery message and in-memory recording. */
      }
      if (mounted.current) setError(message);
    } finally {
      if (mounted.current) setBusy('');
    }
  }
  const recorder = useAudioRecorder((blob) => {
    void transcribe(blob);
  });
  const recording = recorder.status !== 'idle';
  const signed = consultation?.state === 'signed';
  const soapDirty = JSON.stringify(soap) !== JSON.stringify(consultation?.soap || null);
  const transcriptDirty = transcript !== (consultation?.transcript || '');
  async function begin() {
    if (!consent || busy) return;
    setBusy('Starting…');
    setError('');
    try {
      accept(
        await post<Consultation>(
          `/doctor/appointments/${summary.appointment.id}/consultations/start`,
          { recording_consent: true },
        ),
      );
    } catch (e) {
      setError(consultationError(e));
    } finally {
      setBusy('');
    }
  }
  async function draft() {
    if (!consultation || !transcript.trim() || busy) return;
    setBusy('Creating SOAP draft…');
    setError('');
    try {
      accept(
        await post<Consultation>(`/doctor/consultations/${consultation.id}/draft`, {
          transcript,
          expected_version: consultation.version,
        }),
      );
    } catch (e) {
      try {
        const latest = await api<Consultation>(
          `/doctor/consultations/${consultation.id}`,
        );
        if (
          mounted.current &&
          latest.version > consultation.version &&
          latest.transcript === transcript
        )
          accept(latest);
      } catch {
        /* Preserve the locally entered transcript for retry. */
      }
      if (mounted.current) setError(consultationError(e));
    } finally {
      if (mounted.current) setBusy('');
    }
  }
  async function save() {
    if (!consultation || !soap || busy) return;
    setBusy('Saving changes…');
    setError('');
    try {
      accept(
        await api<Consultation>(`/doctor/consultations/${consultation.id}/soap`, {
          method: 'PUT',
          body: JSON.stringify({ soap, expected_version: consultation.version }),
        }),
      );
    } catch (e) {
      setError(consultationError(e));
    } finally {
      setBusy('');
    }
  }
  async function sign() {
    if (!consultation || !reviewed || busy || soapDirty || transcriptDirty) return;
    setBusy('Signing…');
    setError('');
    try {
      accept(
        await post<Consultation>(`/doctor/consultations/${consultation.id}/sign`, {
          reviewed: true,
          expected_version: consultation.version,
        }),
      );
    } catch (e) {
      setError(consultationError(e));
    } finally {
      setBusy('');
    }
  }
  function close() {
    recorder.discard();
    onClose();
  }
  return (
    <ConfirmationDialog
      title={`Consultation · ${summary.patient.display_name}`}
      onCancel={close}
    >
      <div className="consultation-panel">
        <div className="consultation-topline">
          <p>
            {consultationDate(summary.appointment.starts_at)} ·{' '}
            {consultationDate(summary.appointment.starts_at, true)} IST
          </p>
          <Button variant="ghost" aria-label="Close consultation" onClick={close}>
            <X size={19} />
          </Button>
        </div>
        {signed ? (
          <div className="consultation-signed">
            <CheckCircle2 size={22} />
            <div>
              <strong>Signed and shared with the patient</strong>
              <p>
                {consultation.signed_at
                  ? `${consultationDate(consultation.signed_at)} · `
                  : ''}
                This reviewed note is read-only. Medication instructions remain
                withheld.
              </p>
            </div>
          </div>
        ) : (
          <>
            <div className="consultation-step">
              <span>01</span>
              <div>
                <h3>Record the conversation</h3>
                <p>
                  This app does not keep the recording. When enabled, audio is sent to
                  the configured transcription provider. Use fictional conversations
                  only.
                </p>
              </div>
            </div>
            <label className="consultation-checkbox">
              <input
                type="checkbox"
                checked={consent}
                disabled={recording || !!busy}
                onChange={(e) => setConsent(e.target.checked)}
              />
              <span>
                I confirm the patient agreed to recording and transcription of this
                consultation.
              </span>
            </label>
            {!consultation && (
              <Button onClick={() => void begin()} disabled={!consent || !!busy}>
                Begin consultation <ArrowRight size={17} />
              </Button>
            )}
            {!enabled && (
              <Message>
                Audio transcription is not enabled yet. The operator can configure it.
                You can still enter a synthetic transcript and review a source-based
                draft below.
              </Message>
            )}
            {consultation && (
              <div className="recording-controls">
                {recorder.status === 'recording' ? (
                  <>
                    <span className="recording-live">
                      <span />
                      Recording {Math.floor(recorder.seconds / 60)}:
                      {String(recorder.seconds % 60).padStart(2, '0')}
                    </span>
                    <Button variant="danger" onClick={recorder.stop}>
                      <Square size={16} />
                      Stop recording
                    </Button>
                  </>
                ) : (
                  <Button
                    variant="secondary"
                    disabled={
                      !enabled ||
                      !consent ||
                      !recorder.supported ||
                      soapDirty ||
                      transcriptDirty ||
                      !!busy ||
                      recording
                    }
                    onClick={() => void recorder.start()}
                  >
                    <Mic size={17} />
                    {recorder.status === 'requesting'
                      ? 'Allow microphone access…'
                      : recorder.status === 'stopping'
                        ? 'Stopping…'
                        : 'Start recording'}
                  </Button>
                )}
                <small>Up to 10 minutes · Stops automatically at the limit</small>
              </div>
            )}
            {consultation && !recorder.supported && (
              <p className="doctor-empty-copy">
                Microphone recording is unavailable in this browser. Use a supported
                browser on localhost or HTTPS, or enter the transcript manually.
              </p>
            )}
            {recorder.error && <Message error>{recorder.error}</Message>}
            {audio && !busy && (
              <Button variant="secondary" onClick={() => void transcribe(audio, true)}>
                Retry audio transcription
              </Button>
            )}
          </>
        )}
        {consultation && (
          <>
            <div className="consultation-step">
              <span>02</span>
              <div>
                <h3>Review the transcript</h3>
                <p>
                  Check speaker names and medical terms before generating or reviewing
                  the note.
                </p>
              </div>
            </div>
            <label>
              Conversation transcript
              <textarea
                aria-label="Conversation transcript"
                value={transcript}
                disabled={signed || recording || !!busy}
                maxLength={30000}
                rows={7}
                placeholder="Doctor: …\nPatient: …"
                onChange={(e) => {
                  setTranscript(e.target.value);
                  setReviewed(false);
                }}
              />
            </label>
            {!signed && (
              <div className="consultation-draft-actions">
                <Button
                  variant="secondary"
                  disabled={!transcript.trim() || recording || !!busy}
                  onClick={() => void draft()}
                >
                  {soap ? 'Regenerate SOAP draft' : 'Create SOAP draft'}
                </Button>
                <span>
                  {consultation?.mode === 'manual_extractive_provider_fallback'
                    ? 'AI drafting unavailable · Local extractive draft · Review and complete each section'
                    : enabled
                      ? 'Source-grounded draft · Doctor review required'
                      : 'Extractive draft from the transcript · No model call'}
                </span>
              </div>
            )}
            {soap && (
              <>
                <div className="consultation-step">
                  <span>03</span>
                  <div>
                    <h3>Review and sign SOAP</h3>
                    <p>
                      Confirm each section against the conversation. Edit anything that
                      needs correction.
                    </p>
                  </div>
                </div>
                <div className="soap-editor">
                  {(Object.keys(soapLabels) as (keyof Soap)[]).map((field) => (
                    <label key={field}>
                      {soapLabels[field]}
                      <textarea
                        aria-label={soapLabels[field]}
                        value={soap[field]}
                        rows={4}
                        maxLength={12000}
                        disabled={signed || recording || !!busy}
                        onChange={(e) => {
                          setSoap({ ...soap, [field]: e.target.value });
                          setReviewed(false);
                        }}
                      />
                    </label>
                  ))}
                </div>
                {!signed && (
                  <>
                    {soapDirty && (
                      <Button
                        variant="secondary"
                        disabled={!!busy || recording}
                        onClick={() => void save()}
                      >
                        Save SOAP changes
                      </Button>
                    )}
                    {transcriptDirty && (
                      <p className="doctor-empty-copy">
                        Your transcript changed. Regenerate and review the draft before
                        signing.
                      </p>
                    )}
                    <label className="consultation-checkbox consultation-review">
                      <input
                        type="checkbox"
                        checked={reviewed}
                        disabled={!!busy || recording || soapDirty || transcriptDirty}
                        onChange={(e) => setReviewed(e.target.checked)}
                      />
                      <span>
                        I agree that I have reviewed the transcript and SOAP notes, made
                        the necessary corrections, and am ready to sign.
                      </span>
                    </label>
                    <Button
                      disabled={
                        !reviewed || !!busy || recording || soapDirty || transcriptDirty
                      }
                      onClick={() => void sign()}
                    >
                      Sign consultation <CheckCircle2 size={17} />
                    </Button>
                    <p className="consultation-disclosure">
                      Signing shares the reviewed summary with this patient, never
                      Frontdesk. This is a simulated attestation; medication
                      instructions and clinical approval remain withheld.
                    </p>
                  </>
                )}
              </>
            )}
          </>
        )}
        {busy && <Message>{busy}</Message>}
        {error && <Message error>{error}</Message>}
        <div className="consultation-close">
          <Button variant="ghost" onClick={close}>
            {signed
              ? 'Close note'
              : recording
                ? 'Discard recording and close'
                : 'Close consultation'}
          </Button>
        </div>
      </div>
    </ConfirmationDialog>
  );
}

export default function DoctorWorkspace({ me }: { me: Me }) {
  const [period, setPeriod] = useState('today');
  const [date, setDate] = useState('');
  const [schedule, setSchedule] = useState<DoctorSchedule | null>(null);
  const [selected, setSelected] = useState('');
  const [summary, setSummary] = useState<PatientSummary | null>(null);
  const [error, setError] = useState('');
  const [summaryError, setSummaryError] = useState('');
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const request = useRef(0);
  const panel = useRef<HTMLDivElement>(null);
  const load = useCallback(async () => {
    const token = ++request.current;
    setLoading(true);
    setError('');
    try {
      const query = new URLSearchParams({ period });
      if (date) query.set('date', date);
      const value = await api<DoctorSchedule>(`/doctor/workspace?${query}`);
      if (token !== request.current) return;
      setSchedule(value);
      setSelected((current) =>
        value.appointments.some((item) => item.id === current) ? current : '',
      );
    } catch (e) {
      if (token === request.current) setError(consultationError(e));
    } finally {
      if (token === request.current) setLoading(false);
    }
  }, [period, date, me.id]);
  useEffect(() => {
    void load();
    return () => {
      request.current += 1;
    };
  }, [load]);
  useEffect(() => {
    setSummary(null);
    setSummaryError('');
    if (!selected) return;
    let current = true;
    api<PatientSummary>(`/doctor/appointments/${selected}/summary`)
      .then((value) => {
        if (!current) return;
        setSummary(value);
        if (window.innerWidth < 950)
          window.setTimeout(
            () =>
              panel.current?.scrollIntoView({ behavior: 'instant', block: 'start' }),
            50,
          );
      })
      .catch((e) => {
        if (current) setSummaryError(consultationError(e));
      });
    return () => {
      current = false;
    };
  }, [selected]);
  function filter(value: string) {
    setSelected('');
    setSummary(null);
    setDate('');
    setPeriod(value);
  }
  const range = date
    ? consultationDate(`${date}T12:00:00+05:30`)
    : period === 'today'
      ? 'Today'
      : period === 'tomorrow'
        ? 'Tomorrow'
        : 'Upcoming';
  return (
    <div className="doctor-workspace">
      <DoctorBrief key={me.id} date={date || schedule?.date} />
      <DoctorDocumentReview key={`review-${me.id}`} />
      <div className="doctor-schedule-toolbar">
        <div className="doctor-periods" aria-label="Appointment period">
          {[
            ['today', 'Today'],
            ['tomorrow', 'Tomorrow'],
            ['upcoming', 'Upcoming'],
          ].map(([value, label]) => (
            <Button
              key={value}
              variant="ghost"
              aria-pressed={period === value && !date}
              onClick={() => filter(value)}
            >
              {label}
            </Button>
          ))}
        </div>
        <label className="doctor-filter-date">
          Choose a date
          <Input
            aria-label="Filter appointment date"
            type="date"
            value={date}
            onChange={(e) => {
              setDate(e.target.value);
              setSelected('');
              setSummary(null);
            }}
          />
        </label>
        <Button
          variant="ghost"
          disabled={loading}
          onClick={() => void load()}
          aria-label="Refresh doctor schedule"
        >
          <RefreshCw size={18} />
        </Button>
      </div>
      {error && (
        <Message error>
          {error}
          <Button variant="ghost" onClick={() => void load()}>
            Try again
          </Button>
        </Message>
      )}
      <div className="doctor-clinic-layout">
        <section className="doctor-schedule" aria-labelledby="doctor-schedule-title">
          <div className="doctor-schedule-heading">
            <h2 id="doctor-schedule-title">
              {date
                ? `Appointments · ${range}`
                : period === 'upcoming'
                  ? 'Upcoming appointments'
                  : `${range}'s appointments`}
            </h2>
            <Badge>
              {loading ? 'Loading…' : `${schedule?.appointments.length || 0} bookings`}
            </Badge>
          </div>
          <p className="doctor-empty-copy">
            Select a patient to prepare for their consultation. Times in IST.
          </p>
          {!loading && !schedule?.appointments.length && (
            <div className="doctor-no-appointments">
              <CalendarDays size={32} />
              <h3>No appointments for this view</h3>
              <p>Try Tomorrow, Upcoming or choose another date.</p>
              <Button variant="secondary" onClick={() => filter('upcoming')}>
                View upcoming appointments <ArrowRight size={16} />
              </Button>
            </div>
          )}
          {schedule?.appointments.map((visit) => (
            <button
              key={visit.id}
              className={`doctor-visit ${selected === visit.id ? 'selected' : ''}`}
              aria-pressed={selected === visit.id}
              aria-controls="doctor-patient-summary"
              onClick={() => setSelected(visit.id)}
            >
              <span className="doctor-visit-time">
                <Clock3 size={16} />
                {consultationDate(visit.starts_at, true)}
                <small>{consultationDate(visit.starts_at)}</small>
              </span>
              <span className="doctor-visit-patient">
                <strong>{visit.patient_name}</strong>
                <small>{visit.clinic_name}</small>
                {visit.consultation_state && (
                  <Badge
                    tone={visit.consultation_state === 'signed' ? 'green' : 'neutral'}
                  >
                    {visit.consultation_state === 'signed'
                      ? 'Signed consultation'
                      : 'Consultation in progress'}
                  </Badge>
                )}
              </span>
              <ArrowRight size={17} aria-hidden="true" />
            </button>
          ))}
          <div className="doctor-fixture-link">
            <Link href="/clinician">
              Open supplied consultation review <ArrowRight size={14} />
            </Link>
          </div>
        </section>
        <div ref={panel} id="doctor-patient-summary" className="doctor-patient-panel">
          {summaryError ? (
            <Message error>{summaryError}</Message>
          ) : !selected ? (
            <Card className="doctor-summary-empty">
              <Stethoscope size={36} />
              <h2>
                A little preparation.
                <br />A better conversation.
              </h2>
              <p>
                Choose an appointment to see the patient&apos;s notes, medical history
                and prescriptions.
              </p>
            </Card>
          ) : !summary ? (
            <Card>
              <Message>Loading the patient summary…</Message>
            </Card>
          ) : (
            <Card className="doctor-patient-summary">
              <div className="doctor-summary-name">
                <span className="doctor-patient-avatar">
                  {summary.patient.display_name
                    .split(' ')
                    .map((part) => part[0])
                    .slice(0, 2)
                    .join('')}
                </span>
                <div>
                  <p className="dashboard-eyebrow">PATIENT SUMMARY</p>
                  <h2>{summary.patient.display_name}</h2>
                  <p>
                    {consultationDate(summary.appointment.starts_at)} ·{' '}
                    {consultationDate(summary.appointment.starts_at, true)} IST
                  </p>
                </div>
              </div>
              <Button
                className="doctor-start-consultation"
                onClick={() => setOpen(true)}
              >
                {summary.consultation?.state === 'signed'
                  ? 'View signed consultation'
                  : summary.consultation
                    ? 'Continue consultation'
                    : 'Start consultation'}
                <ArrowRight size={17} />
              </Button>
              <section className="doctor-summary-section">
                <h3>Patient notes</h3>
                <p className="doctor-patient-note">
                  {summary.preparation.note ||
                    'The patient has not added a note for this appointment.'}
                </p>
                <PreparationDocuments preparation={summary.preparation} />
              </section>
              <section className="doctor-summary-section">
                <h3>Past medical history</h3>
                {summary.conditions.length ? (
                  <div className="doctor-condition-tags">
                    {summary.conditions.map((condition) => (
                      <div className="doctor-condition-history" key={condition.id}>
                        <strong>{condition.condition}</strong>
                        {condition.history && <p>{condition.history}</p>}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="doctor-empty-copy">
                    No condition history has been recorded.
                  </p>
                )}
                <RecordList
                  records={summary.records.filter(
                    (record) =>
                      !summary.prescriptions.some((rx) => rx.id === record.id),
                  )}
                  empty="No historical records are available."
                />
              </section>
              <section className="doctor-summary-section">
                <h3>Prescriptions</h3>
                <p className="doctor-empty-copy">
                  Historical source records; these are not new medication instructions.
                </p>
                <RecordList
                  records={summary.prescriptions}
                  empty="No prescription records are available."
                />
              </section>
            </Card>
          )}
        </div>
      </div>
      {open && summary && (
        <ConsultationPanel
          summary={summary}
          enabled={!!schedule?.transcription_enabled}
          onClose={() => setOpen(false)}
          onSaved={(value) => {
            setSummary((previous) =>
              previous ? { ...previous, consultation: value } : previous,
            );
            setSchedule((previous) =>
              previous
                ? {
                    ...previous,
                    appointments: previous.appointments.map((visit) =>
                      visit.id === value.appointment_id
                        ? {
                            ...visit,
                            consultation_id: value.id,
                            consultation_state: value.state,
                          }
                        : visit,
                    ),
                  }
                : previous,
            );
          }}
        />
      )}
    </div>
  );
}
