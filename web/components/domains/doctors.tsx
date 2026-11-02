'use client';
import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight,
  ChevronDown,
  RefreshCw,
  MapPin,
  Search,
  Stethoscope,
} from 'lucide-react';
import { api, post, humanError, requestCorrelation } from '@/lib/api';
import type { RequestCorrelation } from '@/lib/api';
import type { Me, Slot, Directory, Booking } from '@/lib/contracts';
import { Button, Input, Badge, Card, Message, Empty, Select, DatePicker } from '../ui';
import { formatSlot, slotDay } from '@/lib/format';
import { specialtyLabel } from '@/lib/specialties';
import {
  saveBookingIntent,
  readBookingIntent,
  clearBookingIntent,
} from '@/lib/booking-intent';
export default function Doctors({ me }: { me: Me | null }) {
  const [directory, setDirectory] = useState<Directory | null>(null),
    [city, setCity] = useState(''),
    [q, setQ] = useState(''),
    [specialty, setSpecialty] = useState('All specialties'),
    [day, setDay] = useState('');
  const [selected, setSelected] = useState<Slot | null>(null),
    [patient, setPatient] = useState(me?.patients[0]?.id || ''),
    [confirmed, setConfirmed] = useState<Booking | null>(null),
    [key, setKey] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const review = useRef<HTMLElement>(null);
  const bookingCorrelation = useRef<RequestCorrelation | undefined>(undefined);
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const requestedCity = params.get('city');
    if (params.get('doctor')) setQ(params.get('doctor')!.slice(0, 100));
    if (requestedCity === 'Pune' || requestedCity === 'Hyderabad') {
      setCity(requestedCity);
    }
  }, []);
  useEffect(() => {
    if (selected && window.matchMedia('(max-width: 900px)').matches) {
      review.current?.focus({ preventScroll: true });
      review.current?.scrollIntoView({
        block: 'start',
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
          ? 'instant'
          : 'smooth',
      });
    }
  }, [selected?.id]);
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
          setCity(result.items.find((d) => d.id === slot.doctor_id)?.city || '');
          setSelected(slot);
          setKey(intent.key);
          bookingCorrelation.current = intent.correlation;
          setDay(slotDay(slot.starts_at));
        } else {
          clearBookingIntent();
          bookingCorrelation.current = undefined;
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
      bookingCorrelation.current = requestCorrelation(
        bookingCorrelation.current?.workflowId,
      );
      const result = await post<Booking>(
        '/bookings',
        {
          patient_id: patient,
          slot_id: selected.id,
          idempotency_key: key,
          front_desk_override: false,
        },
        bookingCorrelation.current,
      );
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
      d.city === city &&
      (
        d.display_name +
        ' ' +
        d.specialty +
        ' ' +
        specialtyLabel(d.specialty) +
        ' ' +
        d.credential_label +
        ' ' +
        d.clinic_name
      )
        .toLowerCase()
        .includes(q.toLowerCase()) &&
      (specialty === 'All specialties' || d.specialty === specialty),
  );
  const availableDates = useMemo(
    () =>
      [
        ...new Set(
          directory?.items
            .filter(
              (d) =>
                d.city === city &&
                (specialty === 'All specialties' || d.specialty === specialty),
            )
            .flatMap((d) => d.slots)
            .map((s) => slotDay(s.starts_at)),
        ),
      ].sort(),
    [directory, city, specialty],
  );
  const datesKey = availableDates.join(',');
  useEffect(() => {
    if (!availableDates.includes(day)) setDay(availableDates[0] || '');
  }, [datesKey, day]);
  function chooseCity(value: string) {
    setCity(value);
    setSelected(null);
    setConfirmed(null);
    setKey('');
    clearBookingIntent();
    bookingCorrelation.current = undefined;
    setError('');
  }
  function slotButton(slot: Slot) {
    return (
      <button
        key={slot.id}
        aria-pressed={selected?.id === slot.id}
        className={`slot ${selected?.id === slot.id ? 'selected' : ''}`}
        onClick={() => {
          setSelected(slot);
          setConfirmed(null);
          const newKey = crypto.randomUUID();
          setKey(newKey);
          bookingCorrelation.current = requestCorrelation();
          saveBookingIntent(slot, newKey, bookingCorrelation.current);
          setError('');
        }}
      >
        {new Intl.DateTimeFormat('en-IN', {
          timeZone: 'Asia/Kolkata',
          hour: '2-digit',
          minute: '2-digit',
        }).format(new Date(slot.starts_at))}
      </button>
    );
  }
  const chosenDoctor = directory?.items.find((d) => d.id === selected?.doctor_id);
  return (
    <>
      <div className="booking-title">
        <div>
          <h1>Book a doctor</h1>
          <p className="muted">Choose a location, then a time that suits you.</p>
        </div>
        <Button
          variant="ghost"
          className="refresh-directory"
          aria-label="Refresh availability"
          title="Refresh availability"
          onClick={() => void load()}
        >
          <RefreshCw size={18} aria-hidden="true" />
        </Button>
      </div>
      <section className="booking-controls" aria-label="Find an appointment">
        <label>
          Location
          <Select
            id="booking-city"
            aria-label="Location"
            value={city}
            placeholder="Select a city"
            onValueChange={chooseCity}
            options={['Pune', 'Hyderabad'].map((value) => ({ value, label: value }))}
          />
        </label>
        <label>
          Specialty
          <Select
            aria-label="Filter specialty"
            value={specialty}
            onValueChange={setSpecialty}
            options={[
              'All specialties',
              ...new Set(directory?.items.map((d) => d.specialty)),
            ].map((value) => ({ value, label: specialtyLabel(value) }))}
          />
        </label>
        <label>
          Date
          <DatePicker
            aria-label="Appointment date"
            value={day}
            onValueChange={(value) => {
              setDay(value);
              setSelected(null);
              setConfirmed(null);
              setKey('');
              clearBookingIntent();
              setError('');
            }}
            allowedDates={availableDates}
            disabled={!city}
            today={directory ? slotDay(directory.server_now) : undefined}
          />
        </label>
        <label className="booking-search">
          Search
          <span className="search">
            <Search size={17} aria-hidden="true" />
            <Input
              aria-label="Search doctors"
              placeholder="Search doctors"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </span>
        </label>
      </section>
      {error && !selected && <Message error>{error}</Message>}
      {!city ? (
        <section className="choose-city" aria-label="Choose your city">
          <p>Where would you like to visit?</p>
          <div>
            {['Pune', 'Hyderabad'].map((item) => (
              <Button key={item} variant="secondary" onClick={() => chooseCity(item)}>
                <MapPin size={17} aria-hidden="true" />
                {item}
                <ArrowRight size={16} aria-hidden="true" />
              </Button>
            ))}
          </div>
        </section>
      ) : (
        <>
          <div className="directory-caption">
            <h2>Doctors in {city}</h2>
            <span className="small-copy">
              {doctors?.length || 0} doctors · Times in IST
            </span>
          </div>
          <div className={`booking-layout ${selected ? 'has-selection' : ''}`}>
            {selected && (
              <aside
                ref={review}
                className="booking-summary"
                tabIndex={-1}
                aria-label="Review appointment"
              >
                <Card>
                  <p className="selection-label">Your appointment</p>
                  <h2>{chosenDoctor?.display_name}</h2>
                  <p className="muted">{specialtyLabel(chosenDoctor?.specialty)}</p>
                  <p className="summary-time">{formatSlot(selected.starts_at)} IST</p>
                  <p className="small-copy">{chosenDoctor?.clinic_name}</p>
                  <hr />
                  {me ? (
                    <>
                      <label>
                        Booking for
                        <Select
                          aria-label="Booking patient"
                          value={patient}
                          onValueChange={setPatient}
                          options={me.patients.map((p) => ({
                            value: p.id,
                            label: p.display_name,
                          }))}
                        />
                      </label>
                      <Button onClick={confirm} disabled={busy || !patient}>
                        {busy
                          ? 'Confirming…'
                          : confirmed
                            ? 'Retry same booking'
                            : 'Confirm appointment'}
                        <ArrowRight size={17} aria-hidden="true" />
                      </Button>
                    </>
                  ) : (
                    <>
                      <Link className="button primary" href="/sign-in?next=booking">
                        Sign in to confirm
                        <ArrowRight size={17} aria-hidden="true" />
                      </Link>
                      <p className="small-copy">
                        New here?{' '}
                        <Link href="/sign-up?next=booking">Create an account</Link>
                      </p>
                    </>
                  )}
                  {error && <Message error>{error}</Message>}
                  {confirmed && (
                    <Message>
                      <strong>Appointment confirmed</strong>
                      <p>Your appointment is saved.</p>
                      <Link href="/appointments">View my appointments →</Link>
                    </Message>
                  )}
                  <Button
                    variant="ghost"
                    onClick={() => {
                      setSelected(null);
                      setConfirmed(null);
                      clearBookingIntent();
                    }}
                  >
                    Choose a different time
                  </Button>
                </Card>
              </aside>
            )}
            <div className="booking-results">
              {!directory && <Message>Loading doctors…</Message>}
              {doctors?.length === 0 && (
                <Empty title="No matching doctors">
                  Try a different name or specialty.
                </Empty>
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
                          <Stethoscope size={27} aria-hidden="true" />
                        </span>
                        <div>
                          <h3>{doctor.display_name}</h3>
                          <p>{specialtyLabel(doctor.specialty)}</p>
                        </div>
                      </div>
                      <p className="doctor-focus">{doctor.credential_label}</p>
                      <p className="doctor-clinic">
                        <MapPin size={14} aria-hidden="true" />
                        {doctor.clinic_name}
                      </p>
                      <div className="doctor-times-heading">
                        <span>Available times</span>
                        <Badge tone="green">{slots.length} available</Badge>
                      </div>
                      <div className="slots">{slots.slice(0, 4).map(slotButton)}</div>
                      {slots.length > 4 && (
                        <details className="more-times">
                          <summary>
                            More times ({slots.length - 4}){' '}
                            <ChevronDown size={14} aria-hidden="true" />
                          </summary>
                          <div className="slots">{slots.slice(4).map(slotButton)}</div>
                        </details>
                      )}
                      {!slots.length && (
                        <p className="muted">No times available. Try another date.</p>
                      )}
                    </Card>
                  );
                })}
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
}
