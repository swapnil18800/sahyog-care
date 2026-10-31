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
export default function Symptoms({ me }: { me: Me | null }) {
  const [text, setText] = useState(''),
    [result, setResult] = useState<{
      message: string;
      sources: { title: string; url: string }[];
    } | null>(null),
    [error, setError] = useState('');
  return (
    <>
      <Heading
        eyebrow="SYMPTOM ENTRY · HUMAN REVIEW"
        title="Tell us what’s on your mind."
      >
        Request a clinician review for diabetes, hypertension, hypothyroidism or
        allergic rhinitis.
      </Heading>
      <Guard me={me}>
        <Card>
          <label>
            Describe your concern
            <textarea
              rows={5}
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={1000}
            />
          </label>
          <Button
            disabled={!text.trim()}
            onClick={async () => {
              try {
                setResult(
                  await post('/symptoms', { patient_id: me?.patients[0]?.id, text }),
                );
              } catch (e) {
                setError(humanError(e));
              }
            }}
          >
            Request human review <ArrowRight size={17} />
          </Button>
          {result && (
            <Message>
              <strong>Human review requested</strong>
              <p>{result.message}</p>
              {result.sources.map((s) => (
                <p key={s.title}>
                  <a href={s.url} target="_blank" rel="noreferrer">
                    Policy context: {s.title} ↗
                  </a>
                </p>
              ))}
            </Message>
          )}
          {error && <Message error>{error}</Message>}
        </Card>
        <div className="safety-note">
          <ShieldCheck />
          <p>
            This screen records a review request. It does not diagnose symptoms,
            recommend medicines or select a clinician for you.
          </p>
        </div>
        <Link href="/doctors" className="button secondary">
          Browse direct booking separately <ArrowRight size={17} />
        </Link>
      </Guard>
    </>
  );
}
