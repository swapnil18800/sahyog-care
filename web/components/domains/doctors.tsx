'use client';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  Heart,
  Search,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import type { Me, Slot, Directory, Booking } from '@/lib/contracts';
import { Button, Input, Badge, Card, Message, Heading, Empty } from '../ui';
import { formatSlot, slotDay } from '@/lib/format';
import {
  saveBookingIntent,
  readBookingIntent,
  clearBookingIntent,
} from '@/lib/booking-intent';
export default function Doctors({ me }: { me: Me | null }) {
  const [directory, setDirectory] = useState<Directory | null>(null),
    [q, setQ] = useState(''),
    [specialty, setSpecialty] = useState('All specialties'),
    [day, setDay] = useState('');
  const [selected, setSelected] = useState<Slot | null>(null),
    [patient, setPatient] = useState(me?.patients[0]?.id || ''),
    [confirmed, setConfirmed] = useState<Booking | null>(null),
    [key, setKey] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try {
      const result = await api<Directory>('/directory');
      setDirectory(result);
      const dates = [
        ...new Set(
          result.items.flatMap((d) => d.slots).map((s) => slotDay(s.starts_at)),
        ),
      ].sort();
      setDay((previous) =>
        dates.includes(previous) ? previous : dates[0] || slotDay(result.server_now),
      );
      const intent = readBookingIntent();
      if (intent) {
        const slot = result.items
          .flatMap((d) => d.slots)
          .find((s) => s.id === intent.slot_id);
        if (slot) {
          setSelected(slot);
          setKey(intent.key);
          setDay(slotDay(slot.starts_at));
        } else {
          clearBookingIntent();
          setSelected(null);
          setError(
            'Your selected time is no longer available. Please choose another slot.',
          );
        }
      }
    } catch (e) {
      setError(humanError(e));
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
      clearInterval(timer);
      document.removeEventListener('visibilitychange', visible);
    };
  }, [load]);
  useEffect(() => {
    setPatient(me?.patients[0]?.id || '');
  }, [me]);
  async function confirm() {
    if (!selected) return;
    setBusy(true);
    setError('');
    try {
      const result = await post<Booking>('/bookings', {
        patient_id: patient,
        slot_id: selected.id,
        idempotency_key: key,
        front_desk_override: false,
      });
      setConfirmed(result);
      clearBookingIntent();
      void load();
    } catch (e) {
      setError(humanError(e));
      void load();
    } finally {
      setBusy(false);
    }
  }
  const doctors = directory?.items.filter(
    (d) =>
      (
        d.display_name +
        ' ' +
        d.specialty +
        ' ' +
        d.credential_label +
        ' ' +
        d.clinic_name
      )
        .toLowerCase()
        .includes(q.toLowerCase()) &&
      (specialty === 'All specialties' || d.specialty === specialty),
  );
  const dates = [
    ...new Set(
      directory?.items.flatMap((d) => d.slots).map((s) => slotDay(s.starts_at)),
    ),
  ].sort();
  return (
    <>
      <Heading eyebrow="DIRECT BOOKING" title="Make time for your care.">
        Find a clinician, choose a date and confirm an available appointment.
      </Heading>
      <div className="booking-layout">
        <div>
          <div className="filter-bar">
            <label className="search">
              <Search size={19} />
              <Input
                aria-label="Search doctors"
                placeholder="Search doctors, specialties or clinics"
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
            </label>
            <select
              aria-label="Filter specialty"
              value={specialty}
              onChange={(e) => setSpecialty(e.target.value)}
            >
              <option>All specialties</option>
              {Array.from(new Set(directory?.items.map((d) => d.specialty))).map(
                (s) => (
                  <option key={s}>{s}</option>
                ),
              )}
            </select>
          </div>
          <div className="section-title">
            <label>
              Appointment date
              <select
                aria-label="Appointment date"
                value={day}
                onChange={(e) => {
                  setDay(e.target.value);
                  setSelected(null);
                  setConfirmed(null);
                  setKey('');
                  clearBookingIntent();
                  setError('');
                }}
              >
                {dates.map((date) => (
                  <option key={date} value={date}>
                    {new Intl.DateTimeFormat('en-IN', {
                      timeZone: 'Asia/Kolkata',
                      weekday: 'short',
                      day: 'numeric',
                      month: 'short',
                    }).format(new Date(date + 'T12:00:00+05:30'))}
                  </option>
                ))}
              </select>
            </label>
            <Button variant="ghost" onClick={() => void load()}>
              Refresh availability
            </Button>
          </div>
          <p className="small-copy">
            Next 7 days · Times in IST · Availability refreshes automatically
          </p>
          <div className="section-title">
            <h2>Meet the clinicians</h2>
            <span className="muted">{doctors?.length || 0} profiles</span>
          </div>
          {!directory && <Message>Loading the directory…</Message>}
          {doctors?.length === 0 && (
            <Empty title="No matching profiles">Try another name or specialty.</Empty>
          )}
          <div className="doctor-grid">
            {doctors?.map((doctor, index) => {
              const slots = doctor.slots.filter(
                (slot) => slotDay(slot.starts_at) === day,
              );
              return (
                <Card key={doctor.id} className="doctor-card">
                  <div className="doctor-top">
                    <span className={`doctor-avatar color-${index % 3}`}>
                      <Stethoscope size={30} />
                    </span>
                    <div>
                      <h3>{doctor.display_name}</h3>
                      <p>{doctor.specialty}</p>
                      <span className="small-copy">
                        {doctor.languages
                          .map((l) =>
                            l === 'en' ? 'English' : l === 'hi' ? 'Hindi' : l,
                          )
                          .join(' · ')}
                      </span>
                    </div>
                  </div>
                  <div className="doctor-divider" />
                  <p className="small-copy">{doctor.credential_label}</p>
                  <p className="small-copy">{doctor.clinic_name}</p>
                  <div className="section-title">
                    <span className="small-copy">Available appointments · IST</span>
                    <Badge tone="green">{slots.length} slots</Badge>
                  </div>
                  <div className="slots">
                    {slots.map((slot) => (
                      <button
                        key={slot.id}
                        aria-pressed={selected?.id === slot.id}
                        className={`slot ${selected?.id === slot.id ? 'selected' : ''}`}
                        onClick={() => {
                          setSelected(slot);
                          setConfirmed(null);
                          const newKey = crypto.randomUUID();
                          setKey(newKey);
                          saveBookingIntent(slot, newKey);
                          setError('');
                        }}
                      >
                        {formatSlot(slot.starts_at)}
                      </button>
                    ))}
                  </div>
                  {!slots.length && (
                    <p className="muted">
                      No times left on this date. Choose another date.
                    </p>
                  )}
                  <details>
                    <summary>Profile details</summary>
                    <p className="small-copy">
                      {doctor.credential_label} · {doctor.clinic_name}
                    </p>
                  </details>
                </Card>
              );
            })}
          </div>
        </div>
        <aside className="booking-summary">
          <Card>
            <span className="icon-tile">
              <CalendarDays />
            </span>
            <h2>Your appointment</h2>
            {selected ? (
              <>
                <p className="summary-time">{formatSlot(selected.starts_at)}</p>
                <p className="muted">
                  {
                    directory?.items.find((d) => d.id === selected.doctor_id)
                      ?.display_name
                  }
                </p>
                <hr />
                {me ? (
                  <>
                    <label>
                      Booking for
                      <select
                        aria-label="Booking patient"
                        value={patient}
                        onChange={(e) => setPatient(e.target.value)}
                      >
                        {me.patients.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.display_name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <Button onClick={confirm} disabled={busy || !patient}>
                      {busy
                        ? 'Confirming…'
                        : confirmed
                          ? 'Retry same booking'
                          : 'Confirm appointment'}{' '}
                      <ArrowRight size={17} />
                    </Button>
                  </>
                ) : (
                  <>
                    <Link className="button primary" href="/sign-up?next=booking">
                      Create patient account
                    </Link>
                    <Link className="button secondary" href="/sign-in?next=booking">
                      Already registered? Sign in
                    </Link>
                  </>
                )}
              </>
            ) : (
              <p className="muted">
                Select an available time to review and confirm your booking.
              </p>
            )}
            {error && <Message error>{error}</Message>}
            {confirmed && (
              <Message>
                <strong>Appointment confirmed</strong>
                <p>Your appointment is saved. Retrying returns the same booking.</p>
                <span className="small-copy">{confirmed.id}</span>
                <p>
                  <Link href="/records">My records →</Link>
                </p>
              </Message>
            )}
            <p className="small-copy">
              <ShieldCheck size={14} /> Availability and confirmation are checked by the
              server.
            </p>
          </Card>
          <div className="safety-note">
            <Heart size={20} />
            <p>
              Symptom concerns are reviewed by a person. You can book an appointment
              directly.
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
