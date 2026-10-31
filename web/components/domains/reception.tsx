'use client';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  Clock3,
  Search,
  ShieldCheck,
  Stethoscope,
  Users,
} from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import type { Booking, Directory, Me, ReceptionWorkspace, Slot } from '@/lib/contracts';
import { formatSlot, slotDay } from '@/lib/format';
import {
  clearBookingIntent,
  readBookingIntent,
  saveBookingIntent,
} from '@/lib/booking-intent';
import { Badge, Button, Card, Empty, Heading, Input, Message } from '../ui';

const time = (value: string) =>
  new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
const dateLabel = (value: string) =>
  new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(new Date(value + 'T12:00:00+05:30'));
export default function Reception({ me }: { me: Me | null }) {
  const [workspace, setWorkspace] = useState<ReceptionWorkspace | null>(null),
    [directory, setDirectory] = useState<Directory | null>(null);
  const [boardDate, setBoardDate] = useState(''),
    [rosterQuery, setRosterQuery] = useState(''),
    [patientQuery, setPatientQuery] = useState('');
  const [patientId, setPatientId] = useState(''),
    [doctorId, setDoctorId] = useState(''),
    [bookingDate, setBookingDate] = useState(''),
    [slot, setSlot] = useState<Slot | null>(null),
    [key, setKey] = useState('');
  const [loading, setLoading] = useState(true),
    [saving, setSaving] = useState(false),
    [error, setError] = useState(''),
    [bookingError, setBookingError] = useState(''),
    [confirmed, setConfirmed] = useState<Booking | null>(null),
    [refresh, setRefresh] = useState(0);
  const sequence = useRef(0),
    restored = useRef(false);
  const load = useCallback(async () => {
    if (me?.role !== 'front_desk') return;
    const request = ++sequence.current;
    setLoading(true);
    try {
      const [desk, doctors] = await Promise.all([
        api<ReceptionWorkspace>(
          '/front-desk/workspace' +
            (boardDate ? '?date=' + encodeURIComponent(boardDate) : ''),
        ),
        api<Directory>('/directory'),
      ]);
      if (request !== sequence.current) return;
      setWorkspace(desk);
      setDirectory(doctors);
      setError('');
      setPatientId((old) =>
        desk.patients.some((p) => p.id === old) ? old : desk.patients[0]?.id || '',
      );
      setDoctorId((old) =>
        doctors.items.some((d) => d.id === old) ? old : doctors.items[0]?.id || '',
      );
      if (!restored.current) {
        restored.current = true;
        const intent = readBookingIntent();
        const chosen = intent
          ? doctors.items.flatMap((d) => d.slots).find((s) => s.id === intent.slot_id)
          : null;
        if (chosen && intent) {
          setDoctorId(chosen.doctor_id);
          setBookingDate(slotDay(chosen.starts_at));
          setSlot(chosen);
          setKey(intent.key);
        } else if (intent) {
          clearBookingIntent();
          setBookingError(
            'The selected time is no longer available. Choose another time.',
          );
        }
      }
    } catch (e) {
      if (request === sequence.current) setError(humanError(e));
    } finally {
      if (request === sequence.current) setLoading(false);
    }
  }, [me?.role, boardDate]);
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
  }, [load, refresh]);
  const doctor = directory?.items.find((d) => d.id === doctorId);
  const dates = [...new Set(doctor?.slots.map((s) => slotDay(s.starts_at)))].sort();
  const activeBookingDate = dates.includes(bookingDate) ? bookingDate : dates[0] || '';
  const slots =
    doctor?.slots.filter((s) => slotDay(s.starts_at) === activeBookingDate) || [];
  const patient = workspace?.patients.find((p) => p.id === patientId);
  useEffect(() => {
    if (
      slot &&
      !confirmed &&
      directory &&
      !directory.items.some((d) => d.slots.some((s) => s.id === slot.id))
    ) {
      setSlot(null);
      clearBookingIntent();
      setBookingError(
        'This time was claimed or has passed. Choose another available time.',
      );
    }
  }, [directory, slot, confirmed]);
  function clearSelection() {
    setSlot(null);
    setKey('');
    setConfirmed(null);
    setBookingError('');
    clearBookingIntent();
  }
  async function confirm() {
    if (!patient || !slot || !key) return;
    setSaving(true);
    setBookingError('');
    try {
      const appointment = await post<Booking>('/bookings', {
        patient_id: patient.id,
        slot_id: slot.id,
        idempotency_key: key,
        front_desk_override: true,
      });
      setConfirmed(appointment);
      clearBookingIntent();
      setBoardDate(slotDay(slot.starts_at));
      setRefresh((v) => v + 1);
    } catch (e) {
      setBookingError(humanError(e));
      setRefresh((v) => v + 1);
    } finally {
      setSaving(false);
    }
  }
  if (!me)
    return (
      <Empty title="Sign in to reception">
        Use the front-desk account provided for this workspace.
        <p>
          <Link className="button primary" href="/sign-in">
            Sign in to reception <ArrowRight size={17} />
          </Link>
        </p>
      </Empty>
    );
  if (me.role !== 'front_desk')
    return (
      <Empty title="Reception access required">
        Sign in with a front-desk account to open the appointment desk.
      </Empty>
    );
  const currentBoard = workspace && (!boardDate || workspace.date === boardDate);
  const appointments = currentBoard ? workspace.appointments : [];
  const filtered = appointments.filter((a) =>
    (a.patient_name + ' ' + a.doctor_name + ' ' + a.clinic_name)
      .toLowerCase()
      .includes(rosterQuery.toLowerCase()),
  );
  const upcoming = appointments.filter(
    (a) => new Date(a.starts_at) >= new Date(workspace?.server_now || ''),
  ).length;
  const patients =
    workspace?.patients.filter((p) =>
      (p.display_name + ' ' + p.id).toLowerCase().includes(patientQuery.toLowerCase()),
    ) || [];
  return (
    <>
      <Heading eyebrow="RECEPTION" title="Keep the day moving.">
        Manage appointments and book on behalf of your assigned patients.
      </Heading>
      <div className="reception-stats">
        {[
          {
            label: 'Scheduled appointments',
            value: appointments.length,
            icon: CalendarDays,
          },
          { label: 'Still upcoming', value: upcoming, icon: Clock3 },
          {
            label: 'Assigned patients',
            value: workspace?.patients.length || 0,
            icon: Users,
          },
          {
            label: 'Clinicians in directory',
            value: directory?.items.length || 0,
            icon: Stethoscope,
          },
        ].map((item) => (
          <Card key={item.label}>
            <item.icon size={19} />
            <strong>{item.value}</strong>
            <span>{item.label}</span>
          </Card>
        ))}
      </div>
      {error && <Message error>{error}</Message>}
      <div className="reception-layout">
        <div>
          <Card className="reception-schedule">
            <div className="section-title">
              <div>
                <h2>Appointment desk</h2>
                <p className="small-copy">
                  {workspace
                    ? dateLabel(boardDate || workspace.date)
                    : 'Loading schedule…'}{' '}
                  · IST
                </p>
              </div>
              <Badge>Reception</Badge>
            </div>
            <div className="reception-toolbar">
              <label>
                Schedule date
                <Input
                  type="date"
                  aria-label="Schedule date"
                  value={boardDate || workspace?.date || ''}
                  onChange={(e) => {
                    if (e.target.value) setBoardDate(e.target.value);
                  }}
                />
              </label>
              <Button
                variant="secondary"
                onClick={() => {
                  if (workspace) setBoardDate(workspace.today);
                  setRefresh((v) => v + 1);
                }}
              >
                Today
              </Button>
              <Button
                variant="ghost"
                disabled={loading}
                onClick={() => setRefresh((v) => v + 1)}
              >
                {loading ? 'Refreshing…' : 'Refresh schedule'}
              </Button>
            </div>
            <label className="search">
              <Search size={18} />
              <Input
                aria-label="Find appointment"
                placeholder="Find a patient, clinician or clinic"
                value={rosterQuery}
                onChange={(e) => setRosterQuery(e.target.value)}
              />
            </label>
            {loading && !currentBoard ? (
              <Message>Loading the appointment list…</Message>
            ) : filtered.length ? (
              <table className="reception-table">
                <caption className="sr-only">
                  Appointments for assigned patients on {boardDate || workspace?.date}
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Time</th>
                    <th scope="col">Patient</th>
                    <th scope="col">Clinician / clinic</th>
                    <th scope="col">Booking</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((a) => (
                    <tr key={a.id}>
                      <td>
                        <span className="reception-cell-label">Time</span>
                        <strong>{time(a.starts_at)}</strong>
                        <small>{time(a.ends_at)}</small>
                      </td>
                      <td>
                        <span className="reception-cell-label">Patient</span>
                        <strong>{a.patient_name}</strong>
                      </td>
                      <td>
                        <span className="reception-cell-label">Clinician / clinic</span>
                        <strong>{a.doctor_name}</strong>
                        <small>{a.clinic_name}</small>
                      </td>
                      <td>
                        <span className="reception-cell-label">Booking</span>
                        <Badge tone="green">Confirmed</Badge>
                        <small>{a.booked_via}</small>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="empty">
                <CalendarDays size={32} />
                <h3>
                  {rosterQuery
                    ? 'No matching appointments'
                    : 'No appointments on this date'}
                </h3>
                <p>
                  {rosterQuery
                    ? 'Try another patient or clinician name.'
                    : 'Choose a time in the booking panel to schedule a patient.'}
                </p>
              </div>
            )}
            {workspace?.truncated && (
              <Message>Showing the first 500 appointments for this date.</Message>
            )}
            <p className="small-copy">
              Includes patient and reception bookings for your assigned patients.
              Refreshes every 30 seconds.
            </p>
          </Card>
          <Card>
            <div className="section-title">
              <h2>Patient lookup</h2>
              <Badge>{workspace?.patients.length || 0} assigned</Badge>
            </div>
            <label>
              Find an assigned patient
              <Input
                aria-label="Find an assigned patient"
                placeholder="Name or patient reference"
                value={patientQuery}
                onChange={(e) => setPatientQuery(e.target.value)}
              />
            </label>
            <div className="reception-patients">
              {patients.map((p) => (
                <button
                  key={p.id}
                  className={`reception-patient ${patientId === p.id ? 'chosen' : ''}`}
                  aria-pressed={patientId === p.id}
                  disabled={saving}
                  onClick={() => {
                    setPatientId(p.id);
                    clearSelection();
                    document
                      .getElementById('new-booking')
                      ?.scrollIntoView({ block: 'start' });
                  }}
                >
                  <span className="avatar small">
                    <Users size={18} />
                  </span>
                  <span>
                    <strong>{p.display_name}</strong>
                    <small>Patient reference · {p.id}</small>
                  </span>
                  <ArrowRight size={17} />
                </button>
              ))}
            </div>
            {workspace && !patients.length && (
              <p className="muted">No assigned patients match this search.</p>
            )}
          </Card>
        </div>
        <Card className="reception-booking">
          <div id="new-booking" className="section-title">
            <div>
              <p className="eyebrow">ASSISTED BOOKING</p>
              <h2>Book for a patient</h2>
            </div>
            <CalendarDays size={23} />
          </div>
          <p className="muted">Choose the patient, clinician and appointment time.</p>
          <label>
            Patient
            <select
              aria-label="Reception booking patient"
              disabled={saving || !workspace?.patients.length}
              value={patientId}
              onChange={(e) => {
                setPatientId(e.target.value);
                clearSelection();
              }}
            >
              {workspace?.patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Clinician
            <select
              aria-label="Reception booking clinician"
              disabled={saving || !directory}
              value={doctorId}
              onChange={(e) => {
                setDoctorId(e.target.value);
                setBookingDate('');
                clearSelection();
              }}
            >
              {directory?.items.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.display_name}
                </option>
              ))}
            </select>
          </label>
          {doctor && (
            <p className="small-copy">
              {doctor.clinic_name} · {doctor.specialty}
            </p>
          )}
          <label>
            Appointment date
            <select
              aria-label="Reception booking date"
              disabled={saving || !dates.length}
              value={activeBookingDate}
              onChange={(e) => {
                setBookingDate(e.target.value);
                clearSelection();
              }}
            >
              {dates.length ? (
                dates.map((date) => (
                  <option key={date} value={date}>
                    {dateLabel(date)}
                  </option>
                ))
              ) : (
                <option value="">No available dates</option>
              )}
            </select>
          </label>
          <p className="small-copy">Available times · IST</p>
          <div className="slots reception-slots">
            {slots.map((s) => (
              <button
                key={s.id}
                disabled={saving}
                aria-pressed={slot?.id === s.id}
                className={'slot ' + (slot?.id === s.id ? 'selected' : '')}
                onClick={() => {
                  setSlot(s);
                  const nextKey = crypto.randomUUID();
                  setKey(nextKey);
                  setConfirmed(null);
                  setBookingError('');
                  saveBookingIntent(s, nextKey);
                }}
              >
                {time(s.starts_at)}
              </button>
            ))}
          </div>
          {directory && !slots.length && (
            <Message>
              No times are available for this clinician. Choose another clinician or
              refresh the schedule.
            </Message>
          )}
          {slot && patient && (
            <div className="reception-review">
              <strong>{patient.display_name}</strong>
              <p>{doctor?.display_name}</p>
              <p>{formatSlot(slot.starts_at)} · IST</p>
              <span className="small-copy">
                This booking will be attributed to your reception account.
              </span>
            </div>
          )}
          {bookingError && <Message error>{bookingError}</Message>}
          <Button disabled={saving || !slot || !patient} onClick={() => void confirm()}>
            {saving
              ? 'Confirming…'
              : confirmed
                ? 'Retry same booking'
                : 'Confirm assisted booking'}{' '}
            <ArrowRight size={17} />
          </Button>
          {confirmed && (
            <Message>
              <strong>Appointment confirmed</strong>
              <p>
                The appointment is saved and shown in the schedule. Retrying returns
                this same booking.
              </p>
            </Message>
          )}
          <p className="small-copy reception-boundary">
            <ShieldCheck size={16} /> Reception can manage booking details. Clinical
            records and consultation notes remain private.
          </p>
        </Card>
      </div>
    </>
  );
}
