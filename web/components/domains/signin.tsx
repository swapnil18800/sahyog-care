'use client';
import Link from 'next/link';
import { useEffect, useState, type FormEvent } from 'react';
import { ArrowRight, LockKeyhole } from 'lucide-react';
import { supabase } from '@/lib/supabase-browser';
import type { Me } from '@/lib/contracts';
import { api, humanError } from '@/lib/api';
import { Button, Input, Card, Message, Heading } from '../ui';

export default function SignIn({ signUp = false }: { signUp?: boolean }) {
  const [email, setEmail] = useState(''),
    [password, setPassword] = useState(''),
    [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [notice, setNotice] = useState('');
  const [resumeBooking, setResumeBooking] = useState(false),
    [accountCreated, setAccountCreated] = useState(false);
  useEffect(() => {
    setResumeBooking(
      new URLSearchParams(window.location.search).get('next') === 'booking',
    );
  }, []);
  const suffix = resumeBooking ? '?next=booking' : '';
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    let authenticated = accountCreated;
    try {
      const client = supabase();
      if (!client)
        throw new Error(
          'Authentication is not configured. Start the Docker stack using README.md.',
        );
      if (!accountCreated) {
        if (signUp && password !== confirmation)
          throw new Error('Passwords do not match. Please check both fields.');
        const result = signUp
          ? await client.auth.signUp({ email, password })
          : await client.auth.signInWithPassword({ email, password });
        if (result.error)
          throw new Error(
            signUp
              ? 'Could not create this account. Use a valid email and a password of at least 8 characters. If you already have an account, sign in instead.'
              : 'Sign-in failed. Check your email and password and try again.',
          );
        setPassword('');
        setConfirmation('');
        if (!result.data.session) {
          setNotice(
            'Check your email to confirm your account, then sign in to continue.',
          );
          return;
        }
        authenticated = true;
        setAccountCreated(true);
      }
      // Profile is provisioned from the provider-verified subject. Client metadata never grants roles.
      const profile = await api<Me>('/me');
      window.location.assign(
        profile.role === 'front_desk'
          ? '/front-desk'
          : resumeBooking
            ? '/doctors'
            : '/',
      );
    } catch (e) {
      setError(
        authenticated
          ? 'Your login is saved, but account setup could not finish. Retry below, or sign in again if your session expired.'
          : humanError(e),
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Heading
        eyebrow={signUp ? 'PATIENT ACCOUNT' : 'SIGN IN'}
        title={signUp ? 'Create your patient account.' : 'Welcome to your workspace.'}
      />
      <Card className="auth-card">
        <span className="icon-tile">
          <LockKeyhole />
        </span>
        <h2>{signUp ? 'Sign up' : 'Sign in'}</h2>
        <p className="muted">
          {signUp
            ? 'Create a patient account to book appointments. Staff accounts are provisioned separately.'
            : 'Sign in to open the workspace assigned to your account.'}
        </p>
        {resumeBooking && (
          <Message>
            Your selected appointment will be restored after{' '}
            {signUp ? 'signup' : 'sign-in'}. The time is checked again when you confirm.
          </Message>
        )}
        <form onSubmit={submit}>
          <label>
            Email
            <Input
              type="email"
              autoComplete="username"
              required
              value={email}
              disabled={busy || accountCreated}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          {!accountCreated && (
            <>
              <label>
                Password
                <Input
                  type="password"
                  autoComplete={signUp ? 'new-password' : 'current-password'}
                  minLength={signUp ? 8 : undefined}
                  required
                  disabled={busy}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </label>
              {signUp && (
                <>
                  <p className="small-copy">Use at least 8 characters.</p>
                  <label>
                    Confirm password
                    <Input
                      type="password"
                      autoComplete="new-password"
                      minLength={8}
                      required
                      disabled={busy}
                      value={confirmation}
                      onChange={(e) => setConfirmation(e.target.value)}
                    />
                  </label>
                </>
              )}
            </>
          )}
          {error && <Message error>{error}</Message>}
          {notice && <Message>{notice}</Message>}
          <Button disabled={busy}>
            {busy
              ? signUp
                ? 'Creating account…'
                : 'Signing in…'
              : accountCreated
                ? 'Finish account setup'
                : signUp
                  ? 'Create patient account'
                  : 'Sign in'}{' '}
            <ArrowRight size={17} />
          </Button>
        </form>
        <p>
          {signUp ? 'Already have an account?' : 'New here?'}{' '}
          <Link href={(signUp ? '/sign-in' : '/sign-up') + suffix}>
            {signUp ? 'Sign in' : 'Create a patient account'}
          </Link>
        </p>
        <p className="small-copy">
          Use a test email and keep real health information out of this local workspace.
          Local signup signs you in immediately without sending an email.
        </p>
      </Card>
    </>
  );
}
