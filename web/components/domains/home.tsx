'use client';
import Link from 'next/link';
import { ArrowRight, CalendarDays, FileText, MapPin, Plus } from 'lucide-react';
import type { Me } from '@/lib/contracts';
import { clearBookingIntent } from '@/lib/booking-intent';
import Dashboard from './dashboard';
import Mia from './mia';
import './home-hero.css';

function CareIllustration() {
  return (
    <div className="care-hero-art" aria-hidden="true">
      <div className="care-art-orbit care-art-orbit-outer" />
      <div className="care-art-orbit care-art-orbit-inner" />
      <span className="care-art-spark">
        <Plus size={30} strokeWidth={1.6} />
      </span>
      <div className="care-art-tile care-art-tile-back" />
      <div className="care-art-tile care-art-tile-front">
        <svg viewBox="0 0 160 160" fill="none">
          <path
            d="M80 124 36 81C10 55 47 19 72 44l8 8 8-8c25-25 62 11 36 37l-44 43Z"
            stroke="currentColor"
            strokeWidth="5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M40 77h21l10-17 15 36 12-19h22"
            stroke="currentColor"
            strokeWidth="5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>
      <div className="care-art-caption">
        <span className="care-art-calendar">
          <CalendarDays size={23} strokeWidth={1.7} />
        </span>
        <span>
          <strong>A little planning.</strong>
          <small>A little peace of mind.</small>
        </span>
        <ArrowRight size={20} />
      </div>
      <span className="care-art-dot" />
    </div>
  );
}

export default function Home({ me }: { me: Me | null }) {
  if (me) return <Dashboard me={me} />;
  return (
    <div className="guest-home">
      <section className="care-home-hero" aria-labelledby="care-hero-title">
        <div className="care-hero-copy">
          <span className="care-hero-eyebrow">
            <span /> CARE THAT FITS YOUR DAY
          </span>
          <h1 id="care-hero-title">
            Good care.
            <br />
            <span>Closer to you.</span>
          </h1>
          <p>
            Find a doctor in Pune or Hyderabad. Choose a time that works for you, and
            take the next step.
          </p>
          <div className="care-hero-actions">
            <Link
              href="/doctors"
              className="care-hero-book"
              onClick={clearBookingIntent}
            >
              Book an appointment <ArrowRight size={19} aria-hidden="true" />
            </Link>
            <a href="#choose-city" className="care-hero-locations">
              Explore locations <ArrowRight size={17} aria-hidden="true" />
            </a>
          </div>
        </div>
        <CareIllustration />
      </section>
      <Mia me={null} />
      <section className="city-section" id="choose-city" aria-labelledby="city-title">
        <div className="care-section-heading">
          <div>
            <p className="care-section-kicker">LET’S START HERE</p>
            <h2 id="city-title">Your city. Your next step.</h2>
          </div>
          <p>Choose where you’d like to visit.</p>
        </div>
        <div className="city-grid">
          {['Pune', 'Hyderabad'].map((city, index) => (
            <Link
              key={city}
              href={`/doctors?city=${city}`}
              className="city-card"
              onClick={clearBookingIntent}
            >
              <span className="city-mark">
                <MapPin size={26} strokeWidth={1.6} aria-hidden="true" />
              </span>
              <span>
                <small>0{index + 1} / LOCATION</small>
                <strong>{city}</strong>
                <span>Find doctors &amp; available times</span>
              </span>
              <span className="care-city-arrow">
                <ArrowRight size={22} aria-hidden="true" />
              </span>
            </Link>
          ))}
        </div>
      </section>
      <div className="home-shortcuts">
        <Link href="/appointments">
          <CalendarDays size={20} aria-hidden="true" />
          <span>Keep up with your appointments</span>
          <ArrowRight size={17} aria-hidden="true" />
        </Link>
        <Link href="/records">
          <FileText size={20} aria-hidden="true" />
          <span>Your health history, together</span>
          <ArrowRight size={17} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
