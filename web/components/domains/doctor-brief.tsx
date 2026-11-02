'use client';
import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  BookOpen,
  CalendarDays,
  Clock3,
  MessageCircle,
  Send,
  Users,
  Stethoscope,
} from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import type { DoctorAssistantReply, DoctorDayBrief } from '@/lib/assistants';
import { specialtyLabel } from '@/lib/specialties';
import { Button, Message } from '../ui';
import './doctor-brief.css';
import {
  ChatMemoryControls,
  useChatMemory,
  type SavedChatMemory,
} from '../chat-memory';

type Turn = {
  role: 'user' | 'assistant';
  text: string;
  response?: DoctorAssistantReply;
};
const when = (value: string) =>
  new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    weekday: 'long',
    day: 'numeric',
    month: 'short',
  }).format(new Date(value));
export default function DoctorBrief({ date }: { date?: string }) {
  const [data, setData] = useState<DoctorDayBrief | null>(null);
  const [error, setError] = useState('');
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  const generation = useRef(0);
  const memory = useChatMemory(
    'doctor',
    data?.date || null,
    (saved) =>
      setTurns(
        saved.turns.flatMap((turn) => [
          { role: 'user' as const, text: turn.question },
          {
            role: 'assistant' as const,
            text: String(turn.response.message),
            response: turn.response as unknown as DoctorAssistantReply,
          },
        ]),
      ),
    () => {
      setTurns([]);
      setQuestion('');
    },
  );
  useEffect(() => {
    const token = ++generation.current;
    setError('');
    setData(null);
    setTurns([]);
    setBusy(false);
    api<DoctorDayBrief>(
      '/doctor/brief' + (date ? `?date=${encodeURIComponent(date)}` : ''),
    )
      .then((value) => {
        if (token === generation.current) setData(value);
      })
      .catch((e) => {
        if (token === generation.current) setError(humanError(e));
      });
    return () => {
      generation.current += 1;
    };
  }, [date, retry]);
  async function ask(value: string) {
    if (!value.trim() || busy || memory.loading) return;
    const token = generation.current;
    setQuestion('');
    setBusy(true);
    setError('');
    setTurns((previous) => [
      ...previous.slice(-23),
      { role: 'user', text: value.trim() },
    ]);
    try {
      const response = await post<DoctorAssistantReply>('/doctor/assistant', {
        message: value.trim(),
        date: data?.date || date,
        previous_intent: [
          'brief',
          'appointments',
          'patients',
          'busiest',
          'articles',
          'surgery',
        ].includes(
          turns.filter((turn) => turn.role === 'assistant').at(-1)?.response?.intent ||
            '',
        )
          ? turns.filter((turn) => turn.role === 'assistant').at(-1)?.response?.intent
          : null,
        previous_date:
          turns.filter((turn) => turn.role === 'assistant').at(-1)?.response?.brief
            ?.date || null,
        ...(memory.value.enabled
          ? { memory_version: memory.value.version, turn_id: crypto.randomUUID() }
          : {}),
      });
      if (token === generation.current) {
        setTurns((previous) => [
          ...previous.slice(-23),
          { role: 'assistant', text: response.message, response },
        ]);
        memory.accept(response.memory as unknown as SavedChatMemory);
      }
    } catch (e) {
      if (token === generation.current) {
        setError(humanError(e));
        setQuestion(value.trim());
        if (e instanceof Error && e.message.startsWith('CHAT_MEMORY_'))
          memory.refresh();
      }
    } finally {
      if (token === generation.current) setBusy(false);
    }
  }
  return (
    <section className="doctor-day-brief" aria-label="Your personalised day brief">
      <header className="day-brief-heading">
        <div>
          <p className="dashboard-eyebrow">A LITTLE CLARITY FOR YOUR DAY</p>
          <h1>Your day looks like…</h1>
          <p>
            {data
              ? `${when(`${data.date}T12:00:00+05:30`)} · ${specialtyLabel(data.doctor.specialty)}`
              : 'Preparing your assigned schedule and reading list.'}
          </p>
        </div>
        <span className="day-brief-symbol" aria-hidden="true">
          <Stethoscope size={30} />
        </span>
      </header>
      {!data && !error && <Message>Preparing your day brief…</Message>}
      {error && (
        <Message error>
          {error}
          {!data && (
            <Button variant="ghost" onClick={() => setRetry((value) => value + 1)}>
              Try again
            </Button>
          )}
        </Message>
      )}
      {data && (
        <>
          <div className="day-brief-layout">
            <div>
              <div className="day-brief-metrics">
                <article>
                  <CalendarDays size={19} />
                  <span>Appointments</span>
                  <strong>{data.appointment_count}</strong>
                  <small>
                    {data.unique_patient_count}{' '}
                    {data.unique_patient_count === 1 ? 'patient' : 'patients'} on this
                    day
                  </small>
                </article>
                <article>
                  <Users size={19} />
                  <span>Patient mix</span>
                  <strong>
                    {data.patient_mix.length ? data.patient_mix.length : '—'}
                  </strong>
                  <small>
                    {data.patient_mix.length
                      ? 'recorded condition groups'
                      : 'No recorded conditions to summarise'}
                  </small>
                </article>
                <article>
                  <Clock3 size={19} />
                  <span>Busiest hour</span>
                  <strong className="brief-hour">
                    {data.busiest_hours[0]?.label || '—'}
                  </strong>
                  <small>
                    {data.busiest_hours.length > 1
                      ? `${data.busiest_hours.length} equally busy hours`
                      : data.busiest_hours[0]
                        ? `${data.busiest_hours[0].appointment_count} appointments · IST`
                        : 'No appointments on this day'}
                  </small>
                </article>
                <article>
                  <Stethoscope size={19} />
                  <span>Surgery plans</span>
                  <strong className="brief-hour">Not tracked</strong>
                  <small>{data.surgeries.message}</small>
                </article>
              </div>
              <div className="brief-patient-mix">
                <span>Who you’ll see</span>
                {data.patient_mix.length ? (
                  data.patient_mix.map((item) => (
                    <span className="brief-mix-chip" key={item.condition}>
                      {item.condition}
                      <strong>{item.patient_count}</strong>
                    </span>
                  ))
                ) : (
                  <p>No patient history is available for this day’s appointments.</p>
                )}
              </div>
            </div>
            <section
              className={`doctor-assistant ${memory.value.text_size === 'large' ? 'chat-memory-large' : ''}`}
              aria-labelledby="doctor-assistant-title"
            >
              <div className="assistant-title">
                <MessageCircle size={20} />
                <h2 id="doctor-assistant-title">A quick question?</h2>
              </div>
              <p>Your assigned appointments and selected reading, in one place.</p>
              <ChatMemoryControls memory={memory} busy={busy} />
              <div className="doctor-chat-log" aria-live="polite" aria-busy={busy}>
                {turns.map((turn, index) => (
                  <div className={`doctor-chat-turn ${turn.role}`} key={index}>
                    <span>{turn.role === 'user' ? 'You' : 'Care assistant'}</span>
                    <p>{turn.text}</p>
                    {turn.response?.brief &&
                      ['brief', 'patients', 'busiest'].includes(
                        turn.response.intent,
                      ) && (
                        <div className="assistant-brief-result">
                          <strong>
                            {turn.response.brief.appointment_count} appointments ·{' '}
                            {turn.response.brief.unique_patient_count} patients
                          </strong>
                          {!!turn.response.brief.patient_mix.length && (
                            <div className="assistant-condition-list">
                              {turn.response.brief.patient_mix.map((group) => (
                                <span key={group.condition}>
                                  {group.condition} <b>{group.patient_count}</b>
                                </span>
                              ))}
                            </div>
                          )}
                          {!!turn.response.brief.busiest_hours.length && (
                            <p>
                              Busiest:{' '}
                              {turn.response.brief.busiest_hours
                                .map(
                                  (hour) => `${hour.label} (${hour.appointment_count})`,
                                )
                                .join(', ')}{' '}
                              IST
                            </p>
                          )}
                        </div>
                      )}
                    {turn.response?.appointments?.map((visit) => (
                      <div className="assistant-visit" key={visit.id}>
                        <strong>{visit.patient_name}</strong>
                        <small>
                          {new Intl.DateTimeFormat('en-IN', {
                            timeZone: 'Asia/Kolkata',
                            dateStyle: 'medium',
                            timeStyle: 'short',
                          }).format(new Date(visit.starts_at))}{' '}
                          IST
                        </small>
                      </div>
                    ))}
                    {turn.response?.articles?.map((article) => (
                      <a
                        key={article.id}
                        href={article.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {article.title} <ArrowUpRight size={14} />
                      </a>
                    ))}
                  </div>
                ))}
                {busy && <p className="assistant-thinking">Checking your workspace…</p>}
              </div>
              {!turns.length && (
                <div className="assistant-prompts">
                  {data.prompts.slice(0, 3).map((prompt) => (
                    <button
                      key={prompt}
                      disabled={busy || memory.loading}
                      onClick={() => void ask(prompt)}
                    >
                      {prompt}
                      <ArrowUpRight size={14} />
                    </button>
                  ))}
                </div>
              )}
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  void ask(question);
                }}
              >
                <label className="sr-only" htmlFor="doctor-assistant-question">
                  Ask about your appointments or articles
                </label>
                <input
                  id="doctor-assistant-question"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  maxLength={2000}
                  placeholder="Ask about your day…"
                  disabled={busy || memory.loading}
                />
                <button
                  type="submit"
                  disabled={busy || memory.loading || !question.trim()}
                  aria-label="Send doctor assistant question"
                >
                  <Send size={18} />
                </button>
              </form>
              <small className="assistant-scope">
                Only your assigned patients and this reading list. No clinical advice.
              </small>
            </section>
          </div>
          <section className="doctor-reading" aria-labelledby="doctor-reading-title">
            <div className="brief-reading-heading">
              <h2 id="doctor-reading-title">
                <BookOpen size={19} /> A quick read for you
              </h2>
              <span>{specialtyLabel(data.doctor.specialty)}</span>
            </div>
            <div className="doctor-reading-grid">
              {data.articles.map((article) => (
                <a href={article.url} key={article.id} target="_blank" rel="noreferrer">
                  <span>
                    {article.publisher}
                    <ArrowUpRight size={17} />
                  </span>
                  <h3>{article.title}</h3>
                  <p>{article.summary}</p>
                  <small>Read the source</small>
                </a>
              ))}
            </div>
          </section>
        </>
      )}
    </section>
  );
}
