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
export default function Audit({ me }: { me: Me | null }) {
  const [data, setData] = useState<{
      items: {
        id: number;
        action: string;
        resource_id: string;
        outcome: string;
        trace_id: string;
      }[];
    } | null>(null),
    [error, setError] = useState('');
  return (
    <>
      <Heading eyebrow="PLATFORM" title="Activity, with privacy built in." />
      <Guard me={me}>
        <Button
          onClick={async () => {
            try {
              setData(await api('/audit'));
            } catch (e) {
              setError(humanError(e));
            }
          }}
        >
          Load metadata audit
        </Button>
        {error && <Message error>{error}</Message>}
        <Card>
          {data?.items.map((r) => (
            <div key={r.id} className="audit-row">
              <strong>{r.action}</strong>
              <span>{r.resource_id}</span>
              <Badge>{r.outcome}</Badge>
              <small>{r.trace_id}</small>
            </div>
          ))}
        </Card>
      </Guard>
    </>
  );
}
