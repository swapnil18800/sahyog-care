import { supabase } from './supabase-browser';

export type RequestCorrelation = { workflowId: string; turnId: string };
const uuidPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
export function requestCorrelation(workflowId?: string): RequestCorrelation {
  return {
    workflowId:
      workflowId && uuidPattern.test(workflowId) ? workflowId : crypto.randomUUID(),
    turnId: crypto.randomUUID(),
  };
}
export class ApiError extends Error {
  constructor(
    public readonly code: string,
    public readonly status: number,
    public readonly correlation: RequestCorrelation,
    public readonly traceId?: string,
    public readonly otelTraceId?: string,
  ) {
    super(code);
    this.name = 'ApiError';
  }
}
export async function api<T = unknown>(
  path: string,
  init: RequestInit = {},
  correlation: RequestCorrelation = requestCorrelation(),
): Promise<T> {
  let body = init.body;
  if (typeof body === 'string') {
    try {
      const parsed = JSON.parse(body);
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed))
        body = JSON.stringify({ ...parsed, tracking_id: correlation.turnId });
    } catch {
      /* Domain validation handles malformed bodies. */
    }
  }
  const session = await supabase()?.auth.getSession();
  const token = session?.data.session?.access_token;
  const headers = new Headers(init.headers);
  if (init.body && typeof init.body === 'string')
    headers.set('Content-Type', 'application/json');
  if (token) headers.set('Authorization', 'Bearer ' + token);
  headers.set('X-Workflow-ID', correlation.workflowId);
  headers.set('X-Turn-ID', correlation.turnId);
  let response: Response;
  try {
    response = await fetch('/api/v1' + path, {
      ...init,
      body,
      cache: 'no-store',
      headers,
    });
  } catch {
    throw new ApiError('NETWORK_UNAVAILABLE', 0, correlation);
  }
  const trace = response.headers.get('x-trace-id');
  const traceId = trace && uuidPattern.test(trace) ? trace : undefined;
  const otel = response.headers.get('x-otel-trace-id');
  const otelTraceId = otel && /^[0-9a-f]{32}$/i.test(otel) ? otel : undefined;
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    const proposed = data?.detail?.code;
    const code =
      typeof proposed === 'string' && /^[A-Z][A-Z0-9_]{0,79}$/.test(proposed)
        ? proposed
        : response.status === 422
          ? 'INVALID_INPUT'
          : 'REQUEST_FAILED';
    throw new ApiError(code, response.status, correlation, traceId, otelTraceId);
  }
  return data;
}
export const post = <T = unknown>(
  path: string,
  body: unknown,
  correlation?: RequestCorrelation,
) => api<T>(path, { method: 'POST', body: JSON.stringify(body) }, correlation);
export function humanError(error: unknown) {
  const text =
    error instanceof Error ? error.message : 'The service could not be reached.';
  const labels: Record<string, string> = {
    CHAT_MEMORY_CONFLICT:
      'This saved chat changed in another window. Refresh chat memory to recover the latest conversation.',
    CHAT_MEMORY_EXPIRED:
      'Saved memory expired or was forgotten. Refresh chat memory to continue without it.',
    CHAT_MEMORY_SOURCE_CHANGED:
      'This prescription changed. Refresh chat memory before asking another question.',
    CHAT_MEMORY_TURN_REUSED:
      'This message conflicts with an earlier request. Refresh chat memory and retry.',
    CHAT_MEMORY_LIMIT:
      'You have reached the saved-chat limit. Forget an unused saved chat before enabling another.',
    BOOKING_VERSION_CONFLICT:
      'This booking changed in another window. Close this panel and refresh your appointments.',
    BOOKING_NOT_CHANGEABLE:
      'Only confirmed appointments that have not started can be changed.',
    SAME_DOCTOR_NEW_SLOT_REQUIRED:
      'Choose a different available time with the same doctor.',
    IDEMPOTENCY_CONFLICT:
      'This request conflicts with an earlier change. Refresh and try again.',
    SERVICE_UNAVAILABLE: 'The service is temporarily unavailable. Please try again.',
    NETWORK_UNAVAILABLE:
      'We could not reach the service. Check your connection and try again.',
    INVALID_INPUT: 'Please check your choices and try again.',
    REQUEST_FAILED: 'We could not complete this request. Please try again.',
    AI_PROVIDER_UNAVAILABLE:
      'The assistant is having trouble connecting. Please try again.',
    AI_RESPONSE_INVALID:
      'The assistant could not confirm the next step. Please try again.',
    AI_DAILY_BUDGET_REACHED:
      'The assistant is unavailable for now. Please try again later.',
    AI_ATTEMPT_BUDGET_TOO_SMALL:
      'The assistant is unavailable for now. Please try again later.',
    AI_MODEL_PRICING_NOT_CONFIGURED:
      'The assistant is not ready yet. Please try again later.',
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
  const code = error instanceof ApiError ? error.code : text.split(' · ')[0];
  const message =
    labels[code] ||
    (/^[A-Z][A-Z0-9_]+$/.test(code)
      ? 'We could not complete this request. Please try again.'
      : text);
  const reference =
    error instanceof ApiError ? error.traceId || error.correlation.turnId : undefined;
  return message + (reference ? ` Reference: ${reference.slice(0, 8)}.` : '');
}
