import { supabase } from './supabase-browser';
export async function api<T = unknown>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const session = await supabase()?.auth.getSession();
  const token = session?.data.session?.access_token;
  const response = await fetch('/api/v1' + path, {
    ...init,
    cache: 'no-store',
    headers: {
      ...(init.body && typeof init.body === 'string'
        ? { 'Content-Type': 'application/json' }
        : {}),
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
      ...init.headers,
    },
  });
  const data = await response.json();
  if (!response.ok) {
    const code =
      data.detail?.code ||
      (response.status === 422 ? 'INVALID_INPUT' : 'REQUEST_FAILED');
    throw new Error(
      code + ' · Trace ' + (response.headers.get('x-trace-id') || 'unavailable'),
    );
  }
  return data;
}
export const post = <T = unknown>(path: string, body: unknown) =>
  api<T>(path, { method: 'POST', body: JSON.stringify(body) });
export function humanError(error: unknown) {
  const text =
    error instanceof Error ? error.message : 'The service could not be reached.';
  const labels: Record<string, string> = {
    SERVICE_UNAVAILABLE: 'The service is temporarily unavailable. Please try again.',
    PREPARATION_VERSION_CONFLICT:
      'Your note was updated in another window. Reload the latest version, then save your draft.',
    APPOINTMENT_FINISHED:
      'This appointment has finished. Preparation can no longer be changed.',
    PATIENT_REQUIRED:
      'Sign in with your patient account to open your appointment overview.',
    ATTACHMENT_LIMIT: 'This appointment already has five prescriptions.',
    DOCUMENT_NOT_READY:
      'This prescription is still processing. Please try again shortly.',
    SIGN_IN_REQUIRED: 'Sign in or create a patient account to continue.',
    INVALID_OR_EXPIRED_SESSION: 'Your session has expired. Please sign in again.',
    ACCESS_DENIED: 'This account does not have access to that record or action.',
    SLOT_NOT_FOUND:
      'This appointment time is no longer available. Refresh the directory.',
    SLOT_CLAIMED_OR_STALE: 'This time is no longer available. Choose another slot.',
    ENCOUNTER_NOT_ASSIGNED: 'This encounter is assigned to another clinician.',
    BOOKING_REQUIRED: 'Confirm the linked patient booking first.',
    SYNTHETIC_FIXTURE_ONLY: 'Choose the supplied synthetic PDF for this patient.',
    NEW_DRAFT_REQUIRED: 'Create a new draft before making further changes.',
    NOTE_VERSION_CONFLICT: 'The note changed. Reload the encounter before retrying.',
  };
  return (
    (labels[text.split(' · ')[0]] || text.split(' · ')[0]) +
    (text.includes(' · ') ? ' · ' + text.split(' · ')[1] : '')
  );
}
