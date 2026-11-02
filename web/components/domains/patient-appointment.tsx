'use client';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  Check,
  Clock3,
  Heart,
  MapPin,
  Paperclip,
  PenLine,
  ShieldCheck,
  Stethoscope,
  Upload,
} from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import { uploadRecord } from '@/lib/upload';
import { specialtyLabel } from '@/lib/specialties';
import type {
  PatientOverview,
  UpcomingAppointment,
  AppointmentPreparation,
} from '@/lib/contracts';
import { Badge, Button, Card, Message } from '../ui';
import PreparationDocuments from './preparation-documents';

function AppointmentCard({
  appointment,
  onPending,
}: {
  appointment: UpcomingAppointment;
  onPending: (pending: boolean) => void;
}) {
  const [preparation, setPreparation] = useState(appointment.preparation),
    [note, setNote] = useState(appointment.preparation.note),
    [saving, setSaving] = useState(false),
    [uploading, setUploading] = useState(false),
    [saved, setSaved] = useState(false),
    [error, setError] = useState(''),
    [uploadError, setUploadError] = useState(''),
    [progress, setProgress] = useState(''),
    [pendingDocument, setPendingDocument] = useState('');
  const dirty = note !== preparation.note;
  useEffect(() => {
    onPending(dirty || saving || uploading || !!pendingDocument);
    return () => onPending(false);
  }, [dirty, saving, uploading, pendingDocument, onPending]);
  useEffect(() => {
    const fresh = appointment.preparation;
    if (!dirty && !saving && fresh.version >= preparation.version) {
      setPreparation(fresh);
      setNote(fresh.note);
    } else setPreparation((previous) => ({ ...previous, documents: fresh.documents }));
  }, [appointment.preparation]);
  async function save() {
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      const result = await api<AppointmentPreparation>(
        `/bookings/${appointment.id}/preparation`,
        {
          method: 'PUT',
          body: JSON.stringify({ note, expected_version: preparation.version }),
        },
      );
      setPreparation(result);
      setNote(result.note);
      setSaved(true);
    } catch (e) {
      setError(humanError(e));
    } finally {
      setSaving(false);
    }
  }
  async function reloadNote() {
    setError('');
    try {
      const result = await api<AppointmentPreparation>(
        `/bookings/${appointment.id}/preparation`,
      );
      setPreparation((previous) => ({
        ...previous,
        version: result.version,
        note: result.note,
        updated_at: result.updated_at,
        documents: result.documents,
      }));
      setSaved(false);
    } catch (e) {
      setError(humanError(e));
    }
  }
  async function share(file?: File) {
    setUploading(true);
    setUploadError('');
    try {
      const id =
        pendingDocument ||
        (await uploadRecord(file!, appointment.patient_id, setProgress));
      setPendingDocument(id);
      setProgress('Adding to your appointment…');
      const result = await post<AppointmentPreparation>(
        `/bookings/${appointment.id}/documents`,
        { document_id: id },
      );
      setPreparation((previous) => ({ ...previous, documents: result.documents }));
      setPendingDocument('');
      setProgress(
        'Prescription added. You and your clinician can open it once processing finishes.',
      );
    } catch (e) {
      setUploadError(humanError(e));
      setProgress('');
    } finally {
      setUploading(false);
    }
  }
  const date = new Date(appointment.starts_at),
    tz = appointment.time_zone;
  const day = new Intl.DateTimeFormat('en-IN', { timeZone: tz, day: '2-digit' }).format(
    date,
  );
  const month = new Intl.DateTimeFormat('en-IN', {
    timeZone: tz,
    month: 'short',
  }).format(date);
  const fullDate = new Intl.DateTimeFormat('en-IN', {
    timeZone: tz,
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(date);
  const time = new Intl.DateTimeFormat('en-IN', {
    timeZone: tz,
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
  return (
    <section className="next-appointment" aria-labelledby="next-appointment-title">
      <div className="appointment-intro">
        <div>
          <span className="appointment-kicker">
            <Heart size={15} /> A LITTLE SUPPORT FOR YOUR NEXT STEP
          </span>
          <h2 id="next-appointment-title">Your next appointment is in place.</h2>
          <p>
            Care can feel like a lot. Let’s make your next conversation a little easier.
          </p>
        </div>
        <Badge tone="green">
          <Check size={13} /> Confirmed
        </Badge>
      </div>
      <div className="appointment-detail">
        <div className="appointment-date" aria-hidden="true">
          <span>{month}</span>
          <strong>{day}</strong>
          <span>
            {new Intl.DateTimeFormat('en-IN', {
              timeZone: tz,
              weekday: 'short',
            }).format(date)}
          </span>
        </div>
        <div className="appointment-clinician">
          <span className="small-copy">YOUR NEXT APPOINTMENT</span>
          <h3>{appointment.doctor_name}</h3>
          <p>
            {specialtyLabel(appointment.specialty)}{' '}
            <span>· {appointment.patient_name}</span>
          </p>
          <div className="appointment-facts">
            <span>
              <Clock3 size={15} />
              <time dateTime={appointment.starts_at}>
                {fullDate} · {time} IST
              </time>
            </span>
            <span>
              <MapPin size={15} />
              {appointment.clinic_name}
            </span>
          </div>
        </div>
        <Stethoscope className="appointment-emblem" size={54} strokeWidth={1} />
      </div>
      <div className="appointment-prep">
        <div className="appointment-note">
          <div className="prep-heading">
            <PenLine size={18} />
            <h3>A note for your doctor</h3>
            <Badge>Optional</Badge>
          </div>
          <p className="small-copy">
            Questions, changes you’ve noticed, or anything you’d like to talk about.
          </p>
          <label className="sr-only" htmlFor="appointment-note">
            Details to share with your doctor
          </label>
          <textarea
            id="appointment-note"
            aria-describedby="appointment-note-help"
            rows={4}
            maxLength={2000}
            value={note}
            disabled={saving}
            placeholder="What would you like your doctor to know?"
            onChange={(e) => {
              setNote(e.target.value);
              setSaved(false);
            }}
          />
          <div className="note-footer">
            <span className="small-copy" id="appointment-note-help">
              {note.length.toLocaleString()} / 2,000 ·{' '}
              {dirty
                ? 'Unsaved changes'
                : preparation.updated_at
                  ? 'Saved for this appointment'
                  : 'Only saved when you choose'}
            </span>
            <Button
              variant="secondary"
              disabled={saving || !dirty}
              onClick={() => void save()}
            >
              {saving ? (
                'Saving…'
              ) : saved ? (
                <>
                  <Check size={15} />
                  Saved
                </>
              ) : (
                'Save note'
              )}
            </Button>
          </div>
          {saved && (
            <p role="status" className="note-saved">
              <Check size={14} /> Your note is saved for your clinician.
            </p>
          )}
          {error && (
            <>
              <Message error>{error}</Message>
              {error.includes('Reload') && (
                <Button variant="ghost" onClick={() => void reloadNote()}>
                  Load latest version, keep my draft
                </Button>
              )}
            </>
          )}
        </div>
        <div className="appointment-prescription">
          <div className="prep-heading">
            <Paperclip size={18} />
            <h3>Bring your prescription</h3>
          </div>
          <p className="small-copy">
            Keep the prescription you want to discuss right here, alongside your
            appointment.
          </p>
          <PreparationDocuments preparation={preparation} />
          {preparation.documents.length < 5 && !pendingDocument && (
            <label className={`prescription-picker ${uploading ? 'uploading' : ''}`}>
              <span className="icon-tile">
                <Upload size={20} />
              </span>
              <strong>
                {uploading ? 'Adding your prescription…' : 'Add prescription PDF'}
              </strong>
              <span className="small-copy">
                Supplied patient-owned PDF · Up to 1 MB · {preparation.documents.length}
                /5 added
              </span>
              <input
                className="sr-only"
                aria-label="Add prescription PDF"
                type="file"
                accept="application/pdf"
                disabled={uploading}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (file) void share(file);
                }}
              />
            </label>
          )}
          {pendingDocument && !uploading && (
            <Button variant="secondary" onClick={() => void share()}>
              Retry adding uploaded prescription
            </Button>
          )}
          {progress && (
            <p role="status" className="small-copy">
              {progress}
            </p>
          )}
          {uploadError && <Message error>{uploadError}</Message>}
          <Link className="records-shortcut" href="/records">
            Open my records <ArrowRight size={14} />
          </Link>
        </div>
      </div>
      <div className="appointment-privacy">
        <ShieldCheck size={15} />
        <p>
          Saved notes and attached prescriptions are shared only with the clinician for
          this appointment. They are not a consultation or an emergency message.
        </p>
      </div>
    </section>
  );
}

export default function PatientAppointment() {
  const [data, setData] = useState<PatientOverview | null>(null),
    [error, setError] = useState('');
  const pending = useRef(false),
    sequence = useRef(0);
  const onPending = useCallback((value: boolean) => {
    pending.current = value;
  }, []);
  const load = useCallback(async () => {
    if (pending.current) return;
    const request = ++sequence.current;
    try {
      const result = await api<PatientOverview>('/patient/overview');
      if (request === sequence.current) {
        setData(result);
        setError('');
      }
    } catch (e) {
      if (request === sequence.current) setError(humanError(e));
    }
  }, []);
  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 30000);
    const visible = () => {
      if (document.visibilityState === 'visible') void load();
    };
    document.addEventListener('visibilitychange', visible);
    return () => {
      ++sequence.current;
      clearInterval(timer);
      document.removeEventListener('visibilitychange', visible);
    };
  }, [load]);
  if (error && !data)
    return (
      <Card>
        <Message error>{error}</Message>
        <Button variant="secondary" onClick={() => void load()}>
          Try again
        </Button>
      </Card>
    );
  if (!data)
    return (
      <Card className="appointment-loading">
        <CalendarDays size={26} />
        <p role="status">Finding your next appointment…</p>
      </Card>
    );
  return (
    <>
      {error && <Message error>{error}</Message>}
      {data.appointment ? (
        <AppointmentCard
          key={data.appointment.id}
          appointment={data.appointment}
          onPending={onPending}
        />
      ) : (
        <Card className="appointment-empty">
          <span className="icon-tile">
            <CalendarDays />
          </span>
          <div>
            <h2>Your next step, at your pace.</h2>
            <p className="muted">
              No upcoming appointment yet. Find a clinician and a time that feels right.
            </p>
          </div>
          <Link className="button primary" href="/doctors">
            Book an appointment <ArrowRight size={17} />
          </Link>
        </Card>
      )}
    </>
  );
}
