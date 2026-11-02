'use client';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, CalendarDays, Clock3, MapPin } from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import type {
  Me,
  PatientBooking,
  PatientBookings,
  Directory,
  Slot,
} from '@/lib/contracts';
import {
  Badge,
  Button,
  Card,
  ConfirmationDialog,
  Empty,
  Heading,
  Message,
  Select,
  DatePicker,
} from '../ui';
import { Guard } from '../guard';
import { slotDay } from '@/lib/format';
import { specialtyLabel } from '@/lib/specialties';

function dateTime(value: string) {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

function BookingList() {
  const [period, setPeriod] = useState('upcoming');
  useEffect(() => {
    const requested = new URLSearchParams(window.location.search).get('period');
    if (requested === 'past' || requested === 'cancelled') setPeriod(requested);
  }, []);
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<PatientBookings | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [dialog, setDialog] = useState<{
    booking: PatientBooking;
    action: 'cancel' | 'reschedule';
    key: string;
  } | null>(null);
  const [slots, setSlots] = useState<Slot[] | null>(null);
  const [slot, setSlot] = useState('');
  const [day, setDay] = useState('');
  const [busy, setBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');
  const sequence = useRef(0);
  const load = useCallback(async () => {
    const id = ++sequence.current;
    try {
      const result = await api<PatientBookings>(
        `/patient/bookings?period=${period}&offset=${offset}`,
      );
      if (sequence.current === id) {
        setData(result);
        setError('');
      }
    } catch (e) {
      if (sequence.current === id) setError(humanError(e));
    }
  }, [period, offset]);
  useEffect(() => {
    setData(null);
    void load();
    const timer = setInterval(() => void load(), 30000);
    return () => {
      ++sequence.current;
      clearInterval(timer);
    };
  }, [load]);
  async function open(booking: PatientBooking, action: 'cancel' | 'reschedule') {
    setDialog({ booking, action, key: crypto.randomUUID() });
    setDialogError('');
    setSlots(null);
    setSlot('');
    setDay('');
    if (action === 'reschedule') {
      try {
        const directory = await api<Directory>('/directory');
        const available =
          directory.items.find((d) => d.id === booking.doctor_id)?.slots || [];
        setSlots(available);
        setDay(available[0] ? slotDay(available[0].starts_at) : '');
      } catch (e) {
        setDialogError(humanError(e));
      }
    }
  }
  async function submit() {
    if (!dialog || busy) return;
    setBusy(true);
    setDialogError('');
    try {
      await post(`/bookings/${dialog.booking.id}/${dialog.action}`, {
        expected_version: dialog.booking.version,
        idempotency_key: dialog.key,
        ...(dialog.action === 'reschedule' ? { slot_id: slot } : {}),
      });
      setNotice(
        dialog.action === 'cancel'
          ? 'Your appointment has been cancelled.'
          : 'Your appointment has been rescheduled. Your preparation stays with this booking.',
      );
      setDialog(null);
      await load();
    } catch (e) {
      setDialogError(humanError(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="booking-history-tools">
        <div className="appointment-tabs" role="group" aria-label="Appointment list">
          {['upcoming', 'past', 'cancelled'].map((item) => (
            <Button
              key={item}
              variant={period === item ? 'primary' : 'ghost'}
              aria-pressed={period === item}
              onClick={() => {
                setPeriod(item);
                setOffset(0);
                setNotice('');
              }}
            >
              {item[0].toUpperCase() + item.slice(1)}
            </Button>
          ))}
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          Refresh appointments
        </Button>
      </div>
      {notice && <Message>{notice}</Message>}
      {error && <Message error>{error}</Message>}
      {!data && !error && <Message>Loading your appointments…</Message>}
      {data && (
        <>
          <p className="small-copy">
            {data.total} {period} appointment{data.total === 1 ? '' : 's'} · Times in
            IST
          </p>
          {!data.items.length && (
            <Empty title={`No ${period} appointments`}>
              {period === 'upcoming'
                ? 'Choose a doctor and a time that works for you.'
                : 'Your booking history will appear here.'}
              <p>
                <Link className="button primary" href="/doctors">
                  Book a doctor
                </Link>
              </p>
            </Empty>
          )}
          <div className="appointment-list">
            {data.items.map((booking) => (
              <Card key={booking.id} className="history-card">
                <div className="history-card-top">
                  <div>
                    <h2>{booking.doctor_name}</h2>
                    <p className="muted">{specialtyLabel(booking.specialty)}</p>
                  </div>
                  <Badge
                    tone={
                      booking.state === 'cancelled'
                        ? 'neutral'
                        : period === 'upcoming'
                          ? 'green'
                          : 'neutral'
                    }
                  >
                    {booking.state === 'cancelled'
                      ? 'Cancelled'
                      : period === 'past'
                        ? 'Past appointment'
                        : 'Confirmed'}
                  </Badge>
                </div>
                <p className="appointment-fact">
                  <Clock3 size={17} />
                  <time dateTime={booking.starts_at}>
                    {dateTime(booking.starts_at)} IST
                  </time>
                </p>
                <p className="appointment-fact">
                  <MapPin size={17} />
                  {booking.clinic_name} · {booking.city}
                </p>
                {period === 'upcoming' && (
                  <div className="mock-reminder">
                    <Bell size={18} />
                    <div>
                      <strong>Mock reminder</strong>
                      <p className="small-copy">
                        {new Date(booking.reminder_at) <= new Date(data.server_now)
                          ? 'Your appointment is coming up.'
                          : `Reminder preview for ${dateTime(booking.reminder_at)} IST.`}{' '}
                        In-app preview only; no email or SMS is sent.
                      </p>
                      <Button
                        variant="ghost"
                        onClick={() =>
                          setNotice(
                            `Mock reminder: your appointment with ${booking.doctor_name} is on ${dateTime(booking.starts_at)} IST at ${booking.clinic_name}, ${booking.city}. No message was sent.`,
                          )
                        }
                      >
                        Preview reminder
                      </Button>
                    </div>
                  </div>
                )}
                {booking.can_manage && (
                  <div className="history-actions">
                    <Button
                      variant="secondary"
                      onClick={() => void open(booking, 'reschedule')}
                    >
                      Reschedule
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() => void open(booking, 'cancel')}
                    >
                      Cancel appointment
                    </Button>
                  </div>
                )}
              </Card>
            ))}
          </div>
          {(offset > 0 || data.next_offset !== null) && (
            <div className="history-actions">
              <Button
                variant="secondary"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - 20))}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                disabled={data.next_offset === null}
                onClick={() => setOffset(data.next_offset!)}
              >
                Next
              </Button>
            </div>
          )}
        </>
      )}
      {dialog && (
        <ConfirmationDialog
          title={
            dialog.action === 'cancel'
              ? 'Cancel this appointment?'
              : 'Choose a new appointment time'
          }
          onCancel={() => {
            if (!busy) setDialog(null);
          }}
        >
          <p>
            {dialog.booking.doctor_name} · {dateTime(dialog.booking.starts_at)} IST
          </p>
          {dialog.action === 'cancel' ? (
            <p>
              Your booking stays in cancelled history. The time becomes available for
              another patient.
            </p>
          ) : (
            <>
              <p>
                Choose a new time with the same doctor. Your current time is kept until
                the change is confirmed.
              </p>
              {!slots && !dialogError && <Message>Loading available times…</Message>}
              {slots && !slots.length && (
                <Message>
                  No other times available in the next seven days. Your current booking
                  is unchanged.
                </Message>
              )}
              {!!slots?.length && (
                <>
                  <label>
                    New date
                    <DatePicker
                      aria-label="New appointment date"
                      value={day}
                      disabled={busy}
                      allowedDates={slots.map((s) => slotDay(s.starts_at))}
                      onValueChange={(value) => {
                        setDay(value);
                        setSlot('');
                      }}
                    />
                  </label>
                  <label>
                    New time
                    <Select
                      aria-label="New appointment time"
                      value={slot}
                      disabled={busy}
                      placeholder="Select a time"
                      onValueChange={setSlot}
                      options={slots
                        .filter((s) => slotDay(s.starts_at) === day)
                        .map((s) => ({
                          value: s.id,
                          label: dateTime(s.starts_at) + ' IST',
                        }))}
                    />
                  </label>
                </>
              )}
            </>
          )}
          {dialogError && <Message error>{dialogError}</Message>}
          <div className="history-actions">
            <Button variant="secondary" disabled={busy} onClick={() => setDialog(null)}>
              Keep current booking
            </Button>
            <Button
              variant={dialog.action === 'cancel' ? 'danger' : 'primary'}
              disabled={busy || (dialog.action === 'reschedule' && !slot)}
              onClick={() => void submit()}
            >
              {busy
                ? 'Saving…'
                : dialog.action === 'cancel'
                  ? 'Confirm cancellation'
                  : 'Confirm reschedule'}
            </Button>
          </div>
        </ConfirmationDialog>
      )}
    </>
  );
}

export default function Appointments({ me }: { me: Me | null }) {
  return (
    <>
      <Heading eyebrow="YOUR APPOINTMENTS" title="Care, on your calendar.">
        View upcoming visits, look back at past bookings or change your plans.
      </Heading>
      <Guard me={me}>
        {me?.role === 'patient' ? (
          <BookingList />
        ) : (
          <Empty title="Patient appointments">
            Sign in with a patient account to manage your bookings.
          </Empty>
        )}
      </Guard>
    </>
  );
}
