'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import {
  Activity,
  CalendarDays,
  FileText,
  Heart,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  Stethoscope,
  ClipboardList,
} from 'lucide-react';
import { supabase } from '@/lib/supabase-browser';
import { api, humanError } from '@/lib/api';
import { Button, Badge, Message } from './ui';
import type { Me } from '@/lib/contracts';
import Home from './domains/home';
import SignIn from './domains/signin';
import Doctors from './domains/doctors';
import Records from './domains/records';
import Clinician from './domains/clinician';
import Symptoms from './domains/symptoms';
import Audit from './domains/audit';
import Reception from './domains/reception';
const patientRoutes = [
  { href: '/', label: 'Overview', icon: LayoutDashboard },
  { href: '/doctors', label: 'Book a doctor', icon: Stethoscope },
  { href: '/records', label: 'My records', icon: FileText },
  { href: '/symptoms', label: 'Describe symptoms', icon: Heart },
  { href: '/clinician', label: 'Clinician workspace', icon: ClipboardList },
];
const receptionRoutes = [
  { href: '/front-desk', label: 'Reception desk', icon: ClipboardList },
  { href: '/front-desk#new-booking', label: 'Book appointment', icon: CalendarDays },
];
export default function CareApp() {
  const path = usePathname(),
    router = useRouter();
  const [me, setMe] = useState<Me | null>(null),
    [authReady, setAuthReady] = useState(false),
    [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const session = await supabase()?.auth.getSession();
        if (session?.data.session) {
          const profile = await api<Me>('/me');
          if (active) {
            setMe(profile);
            setError('');
          }
        } else if (active) setMe(null);
      } catch (e) {
        if (active) setError(humanError(e));
      } finally {
        if (active) setAuthReady(true);
      }
    };
    void refresh();
    const sub = supabase()?.auth.onAuthStateChange(() => {
      setTimeout(() => void refresh(), 0);
    });
    return () => {
      active = false;
      sub?.data.subscription.unsubscribe();
    };
  }, []);
  const reception = me?.role === 'front_desk';
  const receptionSurface = reception || (!me && path === '/front-desk');
  const movingToReception =
    reception && path !== '/front-desk' && path !== '/sign-in' && path !== '/sign-up';
  useEffect(() => {
    if (movingToReception) router.replace('/front-desk');
  }, [movingToReception, router]);
  const routes = !authReady ? [] : receptionSurface ? receptionRoutes : patientRoutes;
  return (
    <div className="shell">
      <a href="#content" className="skip">
        Skip to content
      </a>
      <aside className="sidebar">
        <Link href={receptionSurface ? '/front-desk' : '/'} className="brand">
          <span className="brand-mark">
            <Activity size={23} />
          </span>
          <span>
            sahyog<span className="brand-care">care</span>
          </span>
        </Link>
        <p className="nav-caption">
          {receptionSurface ? 'RECEPTION WORKSPACE' : 'YOUR CARE, CONNECTED'}
        </p>
        <nav aria-label="Main navigation">
          {routes.map((route) => (
            <Link
              aria-current={path === route.href ? 'page' : undefined}
              key={route.href}
              href={route.href}
              className={`nav-link ${path === route.href ? 'active' : ''}`}
            >
              <route.icon size={20} />
              <span>{route.label}</span>
            </Link>
          ))}
        </nav>
        <div className="sidebar-note">
          <ShieldCheck size={24} />
          <h3>
            {receptionSurface ? 'A clear view of the day' : 'Your care, connected'}
          </h3>
          <p>
            {receptionSurface
              ? 'Find assigned patients, review appointments and book the next visit.'
              : 'Appointments, records and consultation notes in one place.'}
          </p>
          <Badge tone="green">
            {receptionSurface ? 'Reception' : 'Local workspace'}
          </Badge>
        </div>
        <div className="sidebar-foot">
          <span className="avatar small">SC</span>
          <div>
            Sahyog Care
            <span>
              {receptionSurface
                ? 'Appointment operations'
                : 'Patient & clinician workspace'}
            </span>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div>
            <span className="desktop-label">
              {!authReady
                ? 'Workspace'
                : receptionSurface
                  ? 'Reception area'
                  : path === '/clinician'
                    ? 'Clinician area'
                    : 'Patient area'}
            </span>
            <Badge>{receptionSurface ? 'Appointment desk' : 'Local workspace'}</Badge>
          </div>
          <div className="account">
            {me ? (
              <>
                <span className="account-name">
                  {reception ? 'Front desk' : me.role.replace('_', ' ')}
                  <small>Signed in</small>
                </span>
                <Button
                  variant="ghost"
                  aria-label="Sign out"
                  onClick={async () => {
                    await supabase()?.auth.signOut();
                    setMe(null);
                    router.replace('/sign-in');
                  }}
                >
                  <LogOut size={18} />
                </Button>
              </>
            ) : (
              <div>
                <Link className="button ghost" href="/sign-in">
                  Sign in
                </Link>
                {path !== '/front-desk' && (
                  <Link className="button secondary" href="/sign-up">
                    Create account
                  </Link>
                )}
              </div>
            )}
          </div>
        </header>
        <main id="content">
          {error && <Message error>{error}</Message>}
          {!authReady ? (
            <Message>Checking session…</Message>
          ) : movingToReception ? (
            <Message>Opening the reception desk…</Message>
          ) : path === '/sign-in' ? (
            <SignIn />
          ) : path === '/sign-up' ? (
            <SignIn signUp />
          ) : path === '/front-desk' ? (
            <Reception me={me} />
          ) : path === '/doctors' ? (
            <Doctors me={me} />
          ) : path === '/records' ? (
            <Records me={me} />
          ) : path === '/clinician' ? (
            <Clinician me={me} />
          ) : path === '/symptoms' ? (
            <Symptoms me={me} />
          ) : path === '/audit' ? (
            <Audit me={me} />
          ) : (
            <Home me={me} />
          )}
        </main>
        <footer>
          Sahyog Care <span>Appointment times shown in IST · Asia/Kolkata</span>
        </footer>
      </div>
    </div>
  );
}
