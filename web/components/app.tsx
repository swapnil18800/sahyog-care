'use client';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import {
  Activity,
  CalendarDays,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  PhoneCall,
  X,
  ShieldCheck,
  Stethoscope,
  ClipboardList,
} from 'lucide-react';
import { supabase } from '@/lib/supabase-browser';
import { api, humanError } from '@/lib/api';
import { Button, Message } from './ui';
import type { Me } from '@/lib/contracts';
import Home from './domains/home';
import SignIn from './domains/signin';
import Doctors from './domains/doctors';
import Records from './domains/records';
import Clinician from './domains/clinician';
import DoctorWorkspace from './domains/doctor-workspace';
import Mia from './domains/mia';
import Audit from './domains/audit';
import Reception from './domains/reception';
import Appointments from './domains/appointments';
const patientRoutes = [
  { href: '/', label: 'Home', icon: LayoutDashboard },
  { href: '/doctors', label: 'Book a doctor', icon: Stethoscope },
  { href: '/appointments', label: 'Appointments', icon: CalendarDays },
  { href: '/records', label: 'Records', icon: FileText },
];
const receptionRoutes = [
  { href: '/', label: 'Home', icon: LayoutDashboard },
  { href: '/front-desk', label: 'Appointments', icon: ClipboardList },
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
  const [scrolled, setScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const header = useRef<HTMLElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const scroll = () => setScrolled(window.scrollY > 24);
    scroll();
    window.addEventListener('scroll', scroll, { passive: true });
    return () => window.removeEventListener('scroll', scroll);
  }, []);
  useEffect(() => {
    if (!menuOpen) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMenuOpen(false);
        menuButton.current?.focus();
      }
    };
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !header.current?.contains(event.target))
        setMenuOpen(false);
    };
    const focusOutside = (event: FocusEvent) => {
      if (event.target instanceof Node && !header.current?.contains(event.target))
        setMenuOpen(false);
    };
    document.addEventListener('keydown', escape);
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', focusOutside);
    header.current?.querySelector<HTMLAnchorElement>('nav a')?.focus();
    return () => {
      document.removeEventListener('keydown', escape);
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', focusOutside);
    };
  }, [menuOpen]);
  const reception = me?.role === 'front_desk';
  const receptionSurface = reception || (!me && path === '/front-desk');
  const movingToReception =
    reception && !['/', '/front-desk', '/sign-in', '/sign-up'].includes(path);
  useEffect(() => {
    if (movingToReception) router.replace('/front-desk');
  }, [movingToReception, router]);
  const routes = receptionSurface
    ? receptionRoutes
    : me?.role === 'doctor'
      ? [
          { href: '/', label: 'Home', icon: LayoutDashboard },
          { href: '/doctor', label: 'Consultations', icon: ClipboardList },
        ]
      : me?.role === 'compliance'
        ? [{ href: '/audit', label: 'Audit', icon: ShieldCheck }]
        : patientRoutes;
  const home = '/';
  return (
    <div className="care-shell">
      <a href="#content" className="skip">
        Skip to content
      </a>
      <header ref={header} className={`site-header ${scrolled ? 'is-scrolled' : ''}`}>
        <div className="emergency-strip">
          <span>Need urgent help?</span>
          <a href="tel:112" aria-label="Call emergency services on 112">
            <PhoneCall size={15} aria-hidden="true" />
            <span>Emergency</span>
            <strong>112</strong>
          </a>
        </div>
        <div className="site-nav-shell">
          <div className="site-nav">
            <Link
              href={home}
              className="care-brand"
              aria-label="Sahyog Care home"
              onClick={() => setMenuOpen(false)}
            >
              <span className="care-brand-mark">
                <Activity size={22} aria-hidden="true" />
              </span>
              <span>
                sahyog<span className="care-brand-light">care</span>
              </span>
            </Link>
            <nav
              id="primary-navigation"
              className={`primary-nav ${menuOpen ? 'is-open' : ''}`}
              aria-label="Main navigation"
            >
              {routes.map((route) => (
                <Link
                  key={route.href}
                  href={route.href}
                  aria-current={path === route.href ? 'page' : undefined}
                  className={`primary-link ${path === route.href ? 'is-active' : ''}`}
                  onClick={() => setMenuOpen(false)}
                >
                  <route.icon size={17} aria-hidden="true" />
                  <span>{route.label}</span>
                </Link>
              ))}
            </nav>
            <div className="nav-account">
              {authReady &&
                (me ? (
                  <>
                    <div
                      className="account-identity"
                      title={`${me.display_name} · ${me.role_label}`}
                    >
                      <span className="account-avatar" aria-hidden="true">
                        {me.display_name
                          .replace('Dr ', '')
                          .split(' ')
                          .map((s) => s[0])
                          .slice(0, 2)
                          .join('')
                          .toUpperCase()}
                      </span>
                      <span>
                        <strong>{me.display_name}</strong>
                        <small>{me.role_label}</small>
                      </span>
                    </div>
                    <Button
                      variant="ghost"
                      className="signout-button"
                      aria-label="Sign out"
                      onClick={async () => {
                        await supabase()?.auth.signOut();
                        setMe(null);
                        setMenuOpen(false);
                        router.replace('/sign-in');
                      }}
                    >
                      <LogOut size={18} aria-hidden="true" />
                      <span>Sign out</span>
                    </Button>
                  </>
                ) : (
                  <>
                    <Link
                      className="button ghost"
                      href="/sign-in"
                      onClick={() => setMenuOpen(false)}
                    >
                      Sign in
                    </Link>
                    {!receptionSurface && (
                      <Link
                        className="button primary nav-signup"
                        href="/sign-up"
                        onClick={() => setMenuOpen(false)}
                      >
                        Create account
                      </Link>
                    )}
                  </>
                ))}
              <button
                ref={menuButton}
                className="nav-menu-button"
                aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
                aria-expanded={menuOpen}
                aria-controls="primary-navigation"
                onClick={() => setMenuOpen(!menuOpen)}
              >
                {menuOpen ? (
                  <X size={21} aria-hidden="true" />
                ) : (
                  <Menu size={21} aria-hidden="true" />
                )}
              </button>
            </div>
          </div>
        </div>
      </header>
      <main id="content" className="care-main" tabIndex={-1}>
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
        ) : path === '/appointments' ? (
          <Appointments me={me} />
        ) : path === '/records' ? (
          <Records me={me} />
        ) : path === '/doctor' ? (
          me?.role === 'doctor' ? (
            <DoctorWorkspace key={me.id} me={me} />
          ) : (
            <Message>Sign in with a doctor account to open consultations.</Message>
          )
        ) : path === '/clinician' ? (
          <Clinician me={me} />
        ) : path === '/symptoms' ? (
          <Mia key={me?.id || 'guest'} me={me} />
        ) : path === '/audit' ? (
          <Audit me={me} />
        ) : (
          <Home me={me} />
        )}
      </main>
      <footer className="site-footer">
        <div className="footer-main">
          <div>
            <Link href="/" className="care-brand">
              <span className="care-brand-mark">
                <Activity size={21} aria-hidden="true" />
              </span>
              <span>
                sahyog<span className="care-brand-light">care</span>
              </span>
            </Link>
            <p>Appointments, records and the people who care for you.</p>
          </div>
          <div>
            <h2>Explore care</h2>
            {routes.map((route) => (
              <Link key={route.href} href={route.href}>
                {route.label}
              </Link>
            ))}
          </div>
          <div>
            <h2>Here when it matters</h2>
            <a className="footer-emergency" href="tel:112">
              <PhoneCall size={17} />
              Emergency · 112
            </a>
            <p>For urgent help in India, call emergency services directly.</p>
            <a href="https://112.gov.in/" target="_blank" rel="noreferrer">
              About India's emergency service ↗
            </a>
          </div>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} Sahyog Care</span>
          <span>Pune · Hyderabad</span>
          <span>Appointment times in IST</span>
        </div>
      </footer>
    </div>
  );
}
