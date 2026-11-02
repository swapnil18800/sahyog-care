'use client';
import Link from 'next/link';
import './dashboard-design.css';
import { useCallback, useEffect, useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  FileText,
  HeartPulse,
  Stethoscope,
  Clock3,
  MapPin,
} from 'lucide-react';
import { api, humanError } from '@/lib/api';
import { specialtyLabel } from '@/lib/specialties';
import type {
  Me,
  PatientDashboardData,
  StaffDashboardData,
  AppointmentPreparation,
} from '@/lib/contracts';
import { Badge, Button, Card, ConfirmationDialog, Message } from '../ui';
import PreparationDocuments from './preparation-documents';
import PatientAppointment from './patient-appointment';
import DoctorWorkspace from './doctor-workspace';
import Mia from './mia';

const dateTime = (value: string) =>
  new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));

function CareDashboard({ me }: { me: Me }) {
  const [patient, setPatient] = useState<PatientDashboardData | null>(null);
  const [staff, setStaff] = useState<StaffDashboardData | null>(null);
  const [error, setError] = useState('');
  const [preparation, setPreparation] = useState<AppointmentPreparation | null>(null);
  const load = useCallback(async () => {
    try {
      if (me.role === 'patient')
        setPatient(await api<PatientDashboardData>('/patient/dashboard'));
      else if (['doctor', 'front_desk'].includes(me.role))
        setStaff(await api<StaffDashboardData>('/staff/dashboard'));
      setError('');
    } catch (e) {
      setError(humanError(e));
    }
  }, [me.id, me.role]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 30000);
    return () => clearInterval(timer);
  }, [load]);
  const first = me.display_name.split(' ')[0];
  if (!['patient', 'doctor', 'front_desk'].includes(me.role))
    return (
      <>
        <div className="dashboard-heading">
          <h1>{me.role_label} home</h1>
          <p className="muted">Welcome, {me.display_name}.</p>
        </div>
        <Card>
          <h2>Your care</h2>
          <p>Open the information available to your verified account.</p>
          <Link
            className="button primary"
            href={me.role === 'compliance' ? '/audit' : '/records'}
          >
            Continue
            <ArrowRight size={17} />
          </Link>
        </Card>
      </>
    );
  return (
    <div className={`role-dashboard role-dashboard--${me.role}`}>
      <div className="dashboard-heading dashboard-hero">
        <span className="dashboard-hero-orbit" aria-hidden="true">
          <HeartPulse strokeWidth={1.4} />
          <span className="dashboard-orbit-dot" />
        </span>
        <div>
          <p className="dashboard-eyebrow">
            {me.role === 'patient'
              ? 'A LITTLE CARE, EVERY DAY'
              : me.role === 'doctor'
                ? 'YOUR CLINIC'
                : 'KEEP THE DAY MOVING'}
          </p>
          <h1>
            {me.role === 'patient' ? (
              <>
                Hello, {first}.<br />
                <span>Let’s care for you.</span>
              </>
            ) : me.role === 'doctor' ? (
              <>
                Welcome, {me.display_name}.<br />
                <span>Your day, in focus.</span>
              </>
            ) : (
              <>
                A smoother day.
                <br />
                <span>A better welcome.</span>
              </>
            )}
          </h1>
          <p className="muted">
            {me.role === 'patient'
              ? 'Your appointments, familiar doctors and health records, together.'
              : me.role === 'doctor'
                ? 'Your schedule and assigned patients, ready for the day.'
                : 'Appointments and assisted bookings for your assigned patients.'}
          </p>
        </div>
        <div className="dashboard-hero-action">
          <Link
            className="button primary"
            href={
              me.role === 'patient'
                ? '/doctors'
                : me.role === 'doctor'
                  ? '#your-schedule'
                  : '/front-desk#new-booking'
            }
          >
            {me.role === 'patient'
              ? 'Book appointment'
              : me.role === 'doctor'
                ? 'View schedule'
                : 'Book for a patient'}
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
          <span className="dashboard-hero-caption">
            <CalendarDays size={15} aria-hidden="true" />
            {me.role === 'patient'
              ? 'Care that fits your day'
              : me.role === 'doctor'
                ? 'Your assigned appointments'
                : 'Every appointment, thoughtfully arranged'}
          </span>
        </div>
      </div>
      {me.role === 'patient' && <Mia me={me} />}
      {error && (
        <Message error>
          {error}
          <Button variant="ghost" onClick={() => void load()}>
            Try again
          </Button>
        </Message>
      )}
      {!patient && !staff && !error && <Message>Loading your dashboard…</Message>}
      {patient && (
        <>
          <div className="dashboard-stats">
            {[
              {
                label: 'Upcoming bookings',
                value: patient.upcoming_count,
                href: '/appointments',
              },
              {
                label: 'Past bookings',
                value: patient.past_count,
                href: '/appointments?period=past',
              },
              { label: 'My records', value: patient.record_count, href: '/records' },
              {
                label: 'Recorded conditions',
                value: patient.conditions.length,
                href: '#my-conditions',
              },
            ].map((item) => (
              <Link key={item.label} href={item.href} className="dashboard-stat">
                <span>{item.label}</span>
                <strong>{item.value}</strong>
                <ArrowRight size={16} aria-hidden="true" />
              </Link>
            ))}
          </div>
          {patient.visit_support?.map((support) => (
            <Card className="visit-support-card" key={support.appointment_id}>
              <div className="visit-support-heading">
                <span className="icon-tile">
                  <HeartPulse size={23} aria-hidden="true" />
                </span>
                <div>
                  <p className="dashboard-eyebrow">FOR YOUR NEXT VISIT</p>
                  <h2>{support.title}</h2>
                  <p>
                    Based on your upcoming {specialtyLabel(support.specialty)}{' '}
                    appointment.
                  </p>
                </div>
              </div>
              <ul>
                {support.tips.map((tip) => (
                  <li key={tip}>{tip}</li>
                ))}
              </ul>
              <div className="visit-support-footer">
                <span>
                  General education. Your appointment does not establish a diagnosis.
                </span>
                <a href={support.source_url} target="_blank" rel="noreferrer">
                  Read the NHS guide <ArrowRight size={14} aria-hidden="true" />
                </a>
              </div>
            </Card>
          ))}
          <div className="patient-dashboard-grid">
            <Card className="upcoming-widget">
              <div className="widget-heading">
                <h2>
                  <CalendarDays size={19} aria-hidden="true" />
                  Upcoming bookings
                </h2>
                <Link href="/appointments">
                  View all
                  <ArrowRight size={14} />
                </Link>
              </div>
              {patient.upcoming.length ? (
                patient.upcoming.map((visit) => (
                  <div className="dashboard-appointment" key={visit.id}>
                    <div className="visit-date">
                      <strong>
                        {new Intl.DateTimeFormat('en-IN', {
                          timeZone: 'Asia/Kolkata',
                          day: '2-digit',
                        }).format(new Date(visit.starts_at))}
                      </strong>
                      <span>
                        {new Intl.DateTimeFormat('en-IN', {
                          timeZone: 'Asia/Kolkata',
                          month: 'short',
                        }).format(new Date(visit.starts_at))}
                      </span>
                    </div>
                    <div>
                      <h3>{visit.doctor_name}</h3>
                      <p>{specialtyLabel(visit.specialty)}</p>
                      <span className="small-copy">
                        <Clock3 size={13} />
                        {dateTime(visit.starts_at)} IST
                      </span>
                      <span className="small-copy">
                        <MapPin size={13} />
                        {visit.clinic_name}
                      </span>
                    </div>
                    <Badge tone="green">Confirmed</Badge>
                  </div>
                ))
              ) : (
                <div className="dashboard-empty">
                  <p>No upcoming booking yet.</p>
                  <Link href="/doctors">Find a doctor →</Link>
                </div>
              )}
              {patient.upcoming.length > 0 && (
                <details className="dashboard-preparation">
                  <summary>Prepare for your next appointment</summary>
                  <PatientAppointment />
                </details>
              )}
              {patient.upcoming.length > 0 && (
                <p className="dashboard-widget-foot">
                  Reminder previews, rescheduling and cancellation are in{' '}
                  <Link href="/appointments">My appointments</Link>.
                </p>
              )}
            </Card>
            <Card className="conditions-widget">
              <div className="widget-heading">
                <h2 id="my-conditions">
                  <HeartPulse size={19} aria-hidden="true" />
                  My health conditions
                </h2>
                <Badge>From your records</Badge>
              </div>
              <p className="small-copy">
                A little support for the conditions recorded in your care history.
              </p>
              {patient.conditions.map((condition) => (
                <article key={condition.id} className="condition-card">
                  <h3>{condition.condition}</h3>
                  <p className="condition-support-title">{condition.support_title}</p>
                  <ul>
                    {condition.tips.map((tip) => (
                      <li key={tip}>{tip}</li>
                    ))}
                  </ul>
                  {condition.source_url && (
                    <a href={condition.source_url} target="_blank" rel="noreferrer">
                      NHS general information (UK) ↗
                    </a>
                  )}
                </article>
              ))}
              {!patient.conditions.length && (
                <p className="dashboard-empty">
                  No conditions recorded. Your clinician's recorded history will appear
                  here.
                </p>
              )}
              <p className="dashboard-widget-foot">
                General education, not a personal treatment plan. Your clinician can
                tailor advice to your needs. Medicine instructions remain unavailable.
              </p>
            </Card>
            <Card>
              <div className="widget-heading">
                <h2>
                  <Stethoscope size={19} aria-hidden="true" />
                  Familiar doctors
                </h2>
              </div>
              <p className="small-copy">Based on your past bookings.</p>
              <div className="familiar-doctors">
                {patient.doctors.map((doctor) => (
                  <Link
                    key={doctor.id}
                    href={`/doctors?city=${encodeURIComponent(doctor.city)}&doctor=${encodeURIComponent(doctor.display_name)}`}
                  >
                    <span className="doctor-initials">
                      {doctor.display_name
                        .replace('Dr ', '')
                        .split(' ')
                        .map((s) => s[0])
                        .slice(0, 2)
                        .join('')}
                    </span>
                    <span>
                      <strong>{doctor.display_name}</strong>
                      <small>
                        {specialtyLabel(doctor.specialty)} · {doctor.past_bookings} past
                        bookings
                      </small>
                    </span>
                    <ArrowRight size={17} />
                  </Link>
                ))}
                {!patient.doctors.length && (
                  <p className="dashboard-empty">
                    Your frequently booked doctors will appear here.
                  </p>
                )}
              </div>
            </Card>
            <Card>
              <div className="widget-heading">
                <h2>
                  <Clock3 size={19} aria-hidden="true" />
                  Past bookings
                </h2>
                <Link href="/appointments?period=past">
                  View history
                  <ArrowRight size={14} />
                </Link>
              </div>
              {patient.past.map((visit) => (
                <div className="past-visit" key={visit.id}>
                  <div>
                    <h3>{visit.doctor_name}</h3>
                    <p className="small-copy">
                      {dateTime(visit.starts_at)} IST · {visit.city}
                    </p>
                  </div>
                  <Badge>Past</Badge>
                </div>
              ))}
              {!patient.past.length && (
                <p className="dashboard-empty">Your past bookings will appear here.</p>
              )}
            </Card>
            <Card>
              <div className="widget-heading">
                <h2>
                  <FileText size={19} aria-hidden="true" />
                  My records
                </h2>
                <Link href="/records">
                  View all
                  <ArrowRight size={14} />
                </Link>
              </div>
              {patient.documents.map((doc) => (
                <Link key={doc.id} className="dashboard-record" href="/records">
                  <FileText size={18} />
                  <span>
                    {doc.title}
                    <small>
                      {doc.page_count} page{doc.page_count === 1 ? '' : 's'} ·{' '}
                      {doc.state.replaceAll('_', ' ')}
                    </small>
                  </span>
                  <ArrowRight size={15} />
                </Link>
              ))}
              {!patient.documents.length && (
                <p className="dashboard-empty">
                  Your private records will appear here.
                </p>
              )}
            </Card>
          </div>
        </>
      )}
      {staff && (
        <>
          <div className="dashboard-stats staff-stats">
            {staff.stats.map((stat) => (
              <div className="dashboard-stat" key={stat.label}>
                <span>{stat.label}</span>
                <strong>{stat.value}</strong>
              </div>
            ))}
          </div>
          <div className="staff-dashboard-grid" id="your-schedule">
            <Card className="staff-schedule-widget">
              <div className="widget-heading">
                <h2>
                  {staff.role === 'doctor'
                    ? 'Your upcoming appointments'
                    : 'Next appointments'}
                </h2>
                <Badge>
                  {staff.role === 'doctor'
                    ? 'Assigned to you'
                    : 'Assigned patients only'}
                </Badge>
              </div>
              {staff.appointments.map((visit) => (
                <div className="staff-visit" key={visit.id}>
                  <div>
                    <h3>{visit.patient_name}</h3>
                    <p>
                      {staff.role === 'front_desk'
                        ? visit.doctor_name
                        : visit.clinic_name}
                    </p>
                    <p className="small-copy">{dateTime(visit.starts_at)} IST</p>
                  </div>
                  {staff.role === 'doctor' ? (
                    <Button
                      variant="secondary"
                      onClick={async () => {
                        try {
                          setPreparation(
                            await api(`/bookings/${visit.id}/preparation`),
                          );
                        } catch (e) {
                          setError(humanError(e));
                        }
                      }}
                    >
                      Preparation
                    </Button>
                  ) : (
                    <Badge tone={visit.state === 'booked' ? 'green' : 'neutral'}>
                      {visit.state}
                    </Badge>
                  )}
                </div>
              ))}
              {!staff.appointments.length && (
                <p className="dashboard-empty">
                  No appointments to show for this view.
                </p>
              )}
            </Card>
            <Card className="staff-work-card">
              <span className="icon-tile">
                {staff.role === 'doctor' ? <Stethoscope /> : <CalendarDays />}
              </span>
              <h2>
                {staff.role === 'doctor' ? 'Consultation review' : 'Reception desk'}
              </h2>
              <p>
                {staff.role === 'doctor'
                  ? 'Review supplied consultation transcripts, drafts and source evidence in your clinical workspace.'
                  : 'Find assigned patients, review the daily schedule and make an attributed assisted booking.'}
              </p>
              <Link
                className="button secondary"
                href={staff.role === 'doctor' ? '/clinician' : '/front-desk'}
              >
                {staff.role === 'doctor' ? 'Open consultations' : 'Open reception desk'}
                <ArrowRight size={16} />
              </Link>
              <p className="small-copy">
                {staff.role === 'doctor'
                  ? 'Simulated sign-off never releases patient medication instructions.'
                  : 'Administrative access only. Clinical records and notes stay private.'}
              </p>
            </Card>
          </div>
        </>
      )}
      {preparation && (
        <ConfirmationDialog
          title="Patient preparation"
          onCancel={() => setPreparation(null)}
        >
          <p className="preparation-note-preview">
            {preparation.note || 'No note shared for this appointment.'}
          </p>
          <PreparationDocuments preparation={preparation} />
          <Button variant="secondary" onClick={() => setPreparation(null)}>
            Close
          </Button>
        </ConfirmationDialog>
      )}
    </div>
  );
}

export default function Dashboard({ me }: { me: Me }) {
  return me.role === 'doctor' ? <DoctorWorkspace me={me} /> : <CareDashboard me={me} />;
}
