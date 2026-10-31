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
  Empty,
  CitationLink,
} from '../ui';
import { Guard } from '../guard';
import { formatSlot } from '@/lib/format';
import PatientAppointment from './patient-appointment';
export default function Home({ me }: { me: Me | null }) {
  return (
    <>
      <Heading
        eyebrow="A LITTLE CLARITY. A LITTLE CARE."
        title={
          me?.role === 'patient'
            ? `Welcome back, ${me.patients[0]?.display_name.split(' ')[0] || 'you'}.`
            : me
              ? 'Welcome back.'
              : 'Your care, all together.'
        }
      >
        Find a doctor, keep your records close, and prepare for your next conversation.
      </Heading>
      {me?.role === 'patient' ? (
        <PatientAppointment />
      ) : (
        <div className="hero">
          <div>
            <Badge tone="green">A simpler path to care</Badge>
            <h2>
              One place.
              <br />
              Your next step.
            </h2>
            <p>
              Choose a clinician and an available time.
              <br />
              No symptom assessment needed.
            </p>
            <Link href="/doctors" className="button primary">
              Book a doctor <ArrowRight size={18} />
            </Link>
          </div>
          <div className="hero-art" aria-hidden="true">
            <div className="orbit one" />
            <div className="orbit two" />
            <div className="heart">
              <Heart size={65} strokeWidth={1.4} />
            </div>
            <span className="art-pill">
              <ShieldCheck size={17} /> Thoughtfully connected
            </span>
            <span className="art-cross">+</span>
          </div>
        </div>
      )}
      <div className="quick-grid">
        <Link href="/doctors" className="quick card">
          <span className="icon-tile">
            <CalendarDays />
          </span>
          <h2>Book a doctor</h2>
          <p>Browse the directory and choose a time that works.</p>
          <span>
            Find an appointment <ArrowRight size={17} />
          </span>
        </Link>
        <Link href="/records" className="quick card">
          <span className="icon-tile peach">
            <FileText />
          </span>
          <h2>My records</h2>
          <p>Your documents, their status, and answers with sources.</p>
          <span>
            Open my records <ArrowRight size={17} />
          </span>
        </Link>
      </div>
      <div className="section-title">
        <h2>From appointment to follow-up</h2>
        <Badge>4 conditions · Connected care</Badge>
      </div>
      <Card>
        <div className="journey">
          {[
            'Choose & confirm a slot',
            'Upload & ask with citations',
            'Review a consultation draft',
          ].map((s, i) => (
            <div key={s}>
              <span>{String(i + 1).padStart(2, '0')}</span>
              <p>{s}</p>
            </div>
          ))}
        </div>
      </Card>
      <div className="safety-note">
        <LockKeyhole size={19} />
        <p>
          Medication instructions stay unavailable until qualified clinical approval and
          a real signature exist. Review and sign-off are simulated in this local
          workspace.
        </p>
      </div>
    </>
  );
}
