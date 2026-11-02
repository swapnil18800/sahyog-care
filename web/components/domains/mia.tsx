'use client';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  LoaderCircle,
  MapPin,
  MessageCircle,
  PhoneCall,
  Send,
  Stethoscope,
  X,
} from 'lucide-react';
import { useRouter } from 'next/navigation';
import type { Booking, Me, Slot } from '@/lib/contracts';
import type { MiaContext, MiaResponse } from '@/lib/assistants';
import { api, post, humanError, requestCorrelation } from '@/lib/api';
import type { RequestCorrelation } from '@/lib/api';
import { saveBookingIntent, clearBookingIntent } from '@/lib/booking-intent';
import { specialtyLabel } from '@/lib/specialties';
import { formatSlot, slotDay } from '@/lib/format';
import { Button, ConfirmationDialog, DatePicker, Message } from '../ui';
import './mia.css';

type Turn = { role: 'user' | 'assistant'; text: string };
type ScreeningAnswer = 'yes' | 'no' | 'unsure';
type ScreeningAnswers = Record<'urgent' | 'adult' | 'complex_context', ScreeningAnswer>;
type ScreeningRequest = {
  screening_token?: string;
  screening_answers?: ScreeningAnswers;
};
function MiaConversation({ me, onClose }: { me: Me | null; onClose: () => void }) {
  const router = useRouter();
  const [turns, setTurns] = useState<Turn[]>([
    {
      role: 'assistant',
      text: 'Hi, I’m Mia. Tell me what’s bothering you, or browse doctors directly. I’ll ask a few questions and help you explore care options. I can’t diagnose symptoms or rule out an emergency.',
    },
  ]);
  const [response, setResponse] = useState<MiaResponse | null>(null);
  const [context, setContext] = useState<MiaContext>({});
  const [input, setInput] = useState('');
  const [day, setDay] = useState('');
  const [screeningAnswers, setScreeningAnswers] = useState<Partial<ScreeningAnswers>>(
    {},
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [locked, setLocked] = useState(false);
  const [key, setKey] = useState('');
  const [confirmed, setConfirmed] = useState<Booking | null>(null);
  const [confirmationUncertain, setConfirmationUncertain] = useState(false);
  const [errorAction, setErrorAction] = useState<
    'retry_message' | 'find_time' | 'none'
  >('none');
  const lastRequest = useRef<{
    message: string;
    update: MiaContext;
    label?: string;
    screening?: ScreeningRequest;
  } | null>(null);
  const active = useRef(true);
  const flow = useRef<RequestCorrelation | null>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const conversation = useRef<HTMLDivElement>(null);
  const nextStep = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const field = composer.current;
    if (!field) return;
    field.style.height = '44px';
    field.style.height = `${Math.min(Math.max(field.scrollHeight, 44), 140)}px`;
  }, [input]);
  useEffect(() => {
    if (conversation.current)
      conversation.current.scrollTop = conversation.current.scrollHeight;
  }, [turns]);
  useEffect(() => {
    if (response || confirmed)
      nextStep.current?.scrollIntoView({ block: 'nearest', behavior: 'instant' });
  }, [response, confirmed]);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);
  async function send(
    message: string,
    update: MiaContext = context,
    label?: string,
    screening: ScreeningRequest = {},
  ) {
    if (busy || confirmationUncertain || !message.trim()) return;
    const nextContext = { navigation_token: context.navigation_token, ...update };
    lastRequest.current = { message, update: nextContext, label, screening };
    setScreeningAnswers({});
    setBusy(true);
    setError('');
    setInput('');
    setConfirmed(null);
    setTurns((previous) => [
      ...previous.slice(-11),
      { role: 'user', text: label || message },
    ]);
    // A fresh request hides prior cards immediately; health input cannot leave a stale Confirm button.
    setResponse(null);
    try {
      flow.current = requestCorrelation(flow.current?.workflowId);
      const value = await api<MiaResponse>(
        '/mia/message',
        {
          method: 'POST',
          body: JSON.stringify({ message, ...nextContext, ...screening }),
        },
        flow.current,
      );
      if (!active.current) return;
      const blocked = ['emergency', 'handoff'].includes(value.action);
      setLocked(blocked);
      setResponse(value);
      setContext(blocked ? {} : value.context || nextContext);
      setKey(crypto.randomUUID());
      if (value.slots?.length)
        setDay(value.slots.map((slot) => slotDay(slot.starts_at)).sort()[0]);
      setTurns((previous) => [
        ...previous.slice(-11),
        { role: 'assistant', text: value.message },
      ]);
    } catch (e) {
      if (active.current) {
        setError(humanError(e));
        setErrorAction('retry_message');
      }
    } finally {
      if (active.current) setBusy(false);
    }
  }
  async function confirm() {
    const booking = response?.booking;
    if (!booking || locked || busy) return;
    const selected: Slot = {
      id: booking.slot_id,
      doctor_id: booking.doctor_id,
      clinic_id:
        response.slots?.find((slot) => slot.id === booking.slot_id)?.clinic_id || '',
      starts_at: booking.starts_at,
      ends_at: booking.ends_at,
    };
    if (!me) {
      saveBookingIntent(selected, key, flow.current || undefined);
      onClose();
      router.push('/sign-in?next=booking');
      return;
    }
    if (me.role !== 'patient' || !me.patients[0]) {
      setError('Sign in with your patient account to confirm this appointment.');
      return;
    }
    saveBookingIntent(selected, key, flow.current || undefined);
    setBusy(true);
    setError('');
    try {
      flow.current = requestCorrelation(flow.current?.workflowId);
      const value = await post<Booking>(
        '/bookings',
        {
          patient_id: me.patients[0].id,
          slot_id: booking.slot_id,
          idempotency_key: key,
          front_desk_override: false,
        },
        flow.current,
      );
      if (!active.current) return;
      setConfirmed(value);
      setConfirmationUncertain(false);
      setResponse(null);
      clearBookingIntent();
    } catch (e) {
      if (active.current) {
        setError(humanError(e));
        const code = e instanceof Error ? e.message.split(' · ')[0] : '';
        if (['SLOT_CLAIMED_OR_STALE', 'SLOT_NOT_FOUND'].includes(code)) {
          setConfirmationUncertain(false);
          clearBookingIntent();
          setErrorAction('find_time');
          setResponse(null);
          setContext((previous) => ({ ...previous, slot_id: undefined }));
        } else {
          // A lost response may follow a committed booking. Keep the review and
          // its idempotency key; a retry must never create a second intent.
          setConfirmationUncertain(true);
          setErrorAction('none');
        }
      }
    } finally {
      if (active.current) setBusy(false);
    }
  }
  function newBooking() {
    flow.current = null;
    setLocked(false);
    setContext({});
    setResponse(null);
    setError('');
    void send('Book an appointment', { navigation_token: null }, 'Start a new booking');
  }
  const slots = response?.slots || [];
  const dates = [...new Set(slots.map((slot) => slotDay(slot.starts_at)))].sort();
  const choicesVisible = !locked && !busy && !confirmed;
  return (
    <ConfirmationDialog title="Talk to Mia" onCancel={onClose}>
      <div className="mia-panel">
        <header className="mia-panel-header">
          <div>
            <span className="mia-avatar" aria-hidden="true">
              <MessageCircle size={23} />
            </span>
            <div>
              <h2>Mia</h2>
              <p>A little help with your next appointment.</p>
            </div>
          </div>
          <Button variant="ghost" aria-label="Close Mia" onClick={onClose}>
            <X size={19} />
          </Button>
        </header>
        <div
          ref={conversation}
          className="mia-conversation"
          aria-live="polite"
          aria-busy={busy}
        >
          {turns.map((turn, index) => (
            <div className={`mia-turn ${turn.role}`} key={index}>
              <span>{turn.role === 'user' ? 'You' : 'Mia'}</span>
              <p>{turn.text}</p>
            </div>
          ))}
        </div>
        {busy && (
          <p className="mia-thinking" role="status">
            Checking the next step…
          </p>
        )}
        <div ref={nextStep} />
        {response?.call112 && (
          <div className="mia-urgent" role="alert">
            <strong>
              {response.action === 'emergency'
                ? 'Call 112 now for urgent help'
                : 'Need urgent help?'}
            </strong>
            <p>Mia cannot assess symptoms or rule out an emergency.</p>
            <a href="tel:112">
              <PhoneCall size={18} />
              Call emergency · 112
            </a>
          </div>
        )}
        {locked && (
          <div className="mia-handoff">
            <p>
              Booking choices are paused in this conversation. Get help for your concern
              before starting a separate direct booking.
            </p>
            <Button variant="secondary" onClick={newBooking}>
              Start a new booking
            </Button>
          </div>
        )}
        {choicesVisible && response && (
          <div className="mia-generated-ui">
            {response.action === 'check_symptoms' && response.screening && (
              <form
                className="mia-screening"
                onSubmit={(event) => {
                  event.preventDefault();
                  const urgent = screeningAnswers.urgent;
                  if (
                    !urgent ||
                    (urgent !== 'yes' && Object.keys(screeningAnswers).length !== 3)
                  )
                    return;
                  void send(
                    'Continue to care options',
                    context,
                    'Continue to care options',
                    {
                      screening_token: response.screening?.token,
                      screening_answers: {
                        urgent,
                        adult: screeningAnswers.adult || 'unsure',
                        complex_context: screeningAnswers.complex_context || 'unsure',
                      },
                    },
                  );
                }}
              >
                <span className="dashboard-eyebrow">BEFORE WE EXPLORE OPTIONS</span>
                <h3>A few quick questions</h3>
                <p>
                  This helps Mia choose the next step. It is not a medical assessment.
                </p>
                {(
                  [
                    ['urgent', response.screening.question],
                    ['adult', response.screening.scope_question],
                    ['complex_context', response.screening.complex_question],
                  ] as const
                ).map(([id, question]) => (
                  <fieldset key={id}>
                    <legend>{question}</legend>
                    {id === 'urgent' && (
                      <ul className="mia-concerns">
                        {response.screening?.concerns.map((concern) => (
                          <li key={concern}>{concern}</li>
                        ))}
                      </ul>
                    )}
                    <div className="mia-answer-options">
                      {(['yes', 'no', 'unsure'] as const).map((answer) => (
                        <label key={answer}>
                          <input
                            type="radio"
                            name={`mia-screen-${id}`}
                            value={answer}
                            checked={screeningAnswers[id] === answer}
                            onChange={() =>
                              setScreeningAnswers((previous) => ({
                                ...previous,
                                [id]: answer,
                              }))
                            }
                          />
                          <span>
                            {answer === 'yes'
                              ? 'Yes'
                              : answer === 'no'
                                ? 'No'
                                : 'Not sure'}
                          </span>
                        </label>
                      ))}
                    </div>
                  </fieldset>
                ))}
                {screeningAnswers.urgent === 'yes' && (
                  <p className="mia-screen-urgent">
                    For urgent help, <a href="tel:112">call 112 now</a>. Do not wait to
                    finish these questions.
                  </p>
                )}
                <Button
                  type="submit"
                  disabled={
                    busy ||
                    !screeningAnswers.urgent ||
                    (screeningAnswers.urgent !== 'yes' &&
                      Object.keys(screeningAnswers).length !== 3)
                  }
                >
                  {screeningAnswers.urgent === 'yes'
                    ? 'Get urgent help'
                    : 'Continue to care options'}
                  <ArrowRight size={17} aria-hidden="true" />
                </Button>
                <small>Choose “Not sure” if you cannot answer confidently.</small>
              </form>
            )}
            {!!response.cities?.length && response.action === 'choose_city' && (
              <div className="mia-choice-grid">
                {response.cities?.map((city) => (
                  <button
                    key={city}
                    onClick={() => void send('Book an appointment', { city }, city)}
                  >
                    <MapPin size={18} />
                    {city}
                    <ArrowRight size={16} />
                  </button>
                ))}
              </div>
            )}
            {!!response.specialties?.length &&
              (response.action === 'choose_specialty' ||
                (context.navigation_token && response.action === 'choose_doctor')) && (
                <div
                  className={`mia-specialties${context.navigation_token ? ' mia-care-options' : ''}`}
                >
                  <p>
                    {context.navigation_token
                      ? 'Care options to discuss with a doctor. These are not a diagnosis.'
                      : 'Browse all doctors, or choose a specialty you already have in mind.'}
                  </p>
                  {!context.navigation_token && (
                    <button
                      onClick={() =>
                        void send(
                          'All specialties',
                          { city: context.city, specialty: 'all' },
                          'Browse all doctors',
                        )
                      }
                    >
                      Browse all doctors <ArrowRight size={15} />
                    </button>
                  )}
                  {response.specialties?.map((specialty) => (
                    <button
                      key={specialty.value}
                      aria-pressed={
                        context.navigation_token
                          ? context.specialty === specialty.value
                          : undefined
                      }
                      onClick={() =>
                        void send(
                          'Book an appointment',
                          { city: context.city, specialty: specialty.value },
                          specialty.label,
                        )
                      }
                    >
                      {specialty.label}
                      <ArrowRight size={15} />
                    </button>
                  ))}
                </div>
              )}
            {!!response.doctors?.length && response.action === 'choose_doctor' && (
              <div className="mia-doctors">
                {response.doctors?.map((doctor) => (
                  <button
                    key={doctor.id}
                    onClick={() =>
                      void send(
                        'Book an appointment',
                        {
                          city: doctor.city,
                          specialty: doctor.specialty,
                          doctor_id: doctor.id,
                        },
                        `Choose ${doctor.display_name}`,
                      )
                    }
                  >
                    <span className="mia-doctor-mark">
                      <Stethoscope size={21} />
                    </span>
                    <span>
                      <strong>{doctor.display_name}</strong>
                      <small>
                        {specialtyLabel(doctor.specialty)} · {doctor.city}
                      </small>
                    </span>
                    <ArrowRight size={17} />
                  </button>
                ))}
              </div>
            )}
            {response.action === 'choose_slot' && !!slots.length && (
              <div className="mia-slots">
                <DatePicker
                  aria-label="Mia appointment date"
                  value={day}
                  onValueChange={setDay}
                  allowedDates={dates}
                />
                <div>
                  {slots
                    .filter((slot) => slotDay(slot.starts_at) === day)
                    .map((slot) => (
                      <button
                        key={slot.id}
                        onClick={() =>
                          void send(
                            'Review this appointment',
                            {
                              ...context,
                              date: slotDay(slot.starts_at),
                              slot_id: slot.id,
                            },
                            formatSlot(slot.starts_at),
                          )
                        }
                      >
                        {new Intl.DateTimeFormat('en-IN', {
                          timeZone: 'Asia/Kolkata',
                          hour: 'numeric',
                          minute: '2-digit',
                        }).format(new Date(slot.starts_at))}
                      </button>
                    ))}
                </div>
                <small>
                  Appointment times in IST. Availability is checked again at
                  confirmation.
                </small>
              </div>
            )}
            {response.action === 'review' && response.booking && (
              <section className="mia-booking-review">
                <span className="dashboard-eyebrow">REVIEW YOUR APPOINTMENT</span>
                <h3>{response.booking.doctor_name}</h3>
                <p>
                  {specialtyLabel(response.booking.specialty)} · {response.booking.city}
                </p>
                <p>
                  <CalendarDays size={17} />
                  {formatSlot(response.booking.starts_at)} IST
                </p>
                <p>{response.booking.clinic_name}</p>
                <Button disabled={busy} onClick={() => void confirm()}>
                  {confirmationUncertain
                    ? 'Retry confirmation'
                    : me
                      ? 'Confirm appointment'
                      : 'Sign in to confirm'}
                  <ArrowRight size={17} />
                </Button>
                <small>
                  {confirmationUncertain
                    ? 'Retrying uses the same booking request.'
                    : 'No booking is made until you confirm.'}
                </small>
              </section>
            )}
          </div>
        )}
        {choicesVisible &&
          !confirmationUncertain &&
          response &&
          ['choose_specialty', 'choose_doctor', 'choose_slot', 'review'].includes(
            response.action,
          ) && (
            <div className="mia-change-choices">
              <Button
                variant="ghost"
                onClick={() =>
                  void send(
                    'Book an appointment',
                    {
                      city: context.city || undefined,
                      specialty: context.specialty || undefined,
                    },
                    'Change doctor',
                  )
                }
              >
                Change doctor
              </Button>
              <Button
                variant="ghost"
                onClick={() =>
                  void send(
                    'Book an appointment',
                    { navigation_token: context.navigation_token },
                    'Change location',
                  )
                }
              >
                Change location
              </Button>
            </div>
          )}
        {!!response?.sources?.length && !busy && (
          <details className="mia-sources">
            <summary>About these care options</summary>
            <p>
              General information used for navigation. Your doctor will assess your
              symptoms.
            </p>
            {response.sources.map((source) => (
              <a key={source.url} href={source.url} target="_blank" rel="noreferrer">
                {source.title}
                <ArrowRight size={13} aria-hidden="true" />
              </a>
            ))}
          </details>
        )}
        {confirmed && (
          <div className="mia-confirmed" role="status">
            <CheckCircle2 size={25} />
            <h3>Your appointment is booked.</h3>
            <p>You can view, cancel or reschedule it in your appointments.</p>
            <Link className="button primary" href="/appointments" onClick={onClose}>
              View my appointments
              <ArrowRight size={16} />
            </Link>
          </div>
        )}
        {error && (
          <Message error>
            {error}
            {confirmationUncertain && (
              <>
                <p>
                  The response may have been interrupted after booking. Retry this same
                  confirmation, or check your appointments first.
                </p>
                <Link href="/appointments" onClick={onClose}>
                  Check my appointments
                </Link>
              </>
            )}
            {errorAction === 'find_time' && (
              <Button
                variant="ghost"
                disabled={busy}
                onClick={() =>
                  void send(
                    'Book an appointment',
                    {
                      city: context.city,
                      specialty: context.specialty,
                      doctor_id: context.doctor_id,
                    },
                    'Find another available time',
                  )
                }
              >
                Find another time
              </Button>
            )}
            {errorAction === 'retry_message' && (
              <div className="mia-error-actions">
                <Button
                  variant="ghost"
                  disabled={busy}
                  onClick={() => {
                    const last = lastRequest.current;
                    if (last)
                      void send(last.message, last.update, last.label, last.screening);
                  }}
                >
                  Try again
                </Button>
                <Link href="/doctors" onClick={onClose}>
                  Browse doctors directly
                </Link>
              </div>
            )}
          </Message>
        )}
        {((!response && turns.length === 1) ||
          response?.action === 'clarify' ||
          response?.action === 'boundary') && (
          <div className="mia-starters">
            <button onClick={() => void send('Book an appointment')}>
              Help me book an appointment
              <ArrowRight size={15} />
            </button>
            <button onClick={() => void send('I keep sneezing and have an itchy nose')}>
              Sneezing or an itchy nose
              <ArrowRight size={15} />
            </button>
            <button onClick={() => void send('I have been feeling tired')}>
              Feeling tired
              <ArrowRight size={15} />
            </button>
          </div>
        )}
        <form
          className="mia-form"
          aria-busy={busy}
          onSubmit={(event) => {
            event.preventDefault();
            void send(input);
          }}
        >
          <label className="sr-only" htmlFor="mia-message">
            Message Mia
          </label>
          <textarea
            id="mia-message"
            ref={composer}
            rows={1}
            enterKeyHint="send"
            aria-describedby="mia-composer-help"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (
                event.key === 'Enter' &&
                !event.shiftKey &&
                !event.nativeEvent.isComposing
              ) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            maxLength={2000}
            disabled={busy || locked || confirmationUncertain}
            placeholder={
              confirmationUncertain
                ? 'Resolve the current confirmation first.'
                : locked
                  ? 'Get help for your concern first.'
                  : 'Tell Mia what you’d like help with…'
            }
          />
          <button
            aria-label="Send message to Mia"
            disabled={busy || locked || confirmationUncertain || !input.trim()}
            type="submit"
          >
            {busy ? (
              <LoaderCircle className="mia-send-spinner" size={18} aria-hidden="true" />
            ) : (
              <Send size={18} aria-hidden="true" />
            )}
          </button>
        </form>
        <span className="sr-only" id="mia-composer-help">
          Press Enter to send. Press Shift and Enter for a new line.
        </span>
        <p className="mia-scope-note">
          Mia helps with booking, not diagnosis or treatment.{' '}
          <a href="https://112.gov.in/" target="_blank" rel="noreferrer">
            Emergency help in India
          </a>
        </p>
      </div>
    </ConfirmationDialog>
  );
}
export default function Mia({ me }: { me: Me | null }) {
  const [open, setOpen] = useState(false);
  if (me && me.role !== 'patient') return null;
  return (
    <>
      <section className="mia-entry">
        <span className="mia-avatar" aria-hidden="true">
          <MessageCircle size={25} />
        </span>
        <div>
          <h2>Not sure which doctor can help you?</h2>
          <p>Describe what’s bothering you. Mia can help you explore care options.</p>
        </div>
        <Button onClick={() => setOpen(true)}>
          Talk to Mia
          <ArrowRight size={18} />
        </Button>
      </section>
      {open && (
        <MiaConversation
          key={me?.id || 'guest'}
          me={me}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}
