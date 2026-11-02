import { api } from './api';
import type { components } from './api-schema';
import type { AppointmentPreparation } from './contracts';

export type Soap = components['schemas']['SOAP'];
export const soapLabels: Record<keyof Soap, string> = {
  subjective: 'Subjective',
  objective: 'Objective',
  assessment_as_stated: 'Assessment as discussed',
  plan_as_stated: 'Plan as discussed',
};
export type Consultation = components['schemas']['ConsultationOut'];
export type DoctorVisit = components['schemas']['DoctorAppointment'];
export type DoctorSchedule = components['schemas']['DoctorWorkspace'];
export type ConsultationRecord = components['schemas']['HistoryRecord'];
export type PatientSummary = Omit<
  components['schemas']['DoctorSummary'],
  'preparation'
> & { preparation: AppointmentPreparation };
export type SignedConsultation = components['schemas']['PatientConsultation'];
export function consultationDate(value: string, time = false) {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    ...(time
      ? { hour: 'numeric', minute: '2-digit' }
      : { day: 'numeric', month: 'short', year: 'numeric' }),
  }).format(new Date(value));
}
export function consultationError(error: unknown): string {
  const code = error instanceof Error ? error.message.split(' · ')[0] : '';
  const labels: Record<string, string> = {
    APPOINTMENT_NOT_ASSIGNED: 'This appointment is assigned to another doctor.',
    SIGNED_CONSULTATION_IMMUTABLE:
      'This signed note is read-only. Reopen it to see the final version.',
    CONSULTATION_BUSY:
      'This consultation is processing another action. Please wait and reopen it.',
    AUDIO_SIZE_LIMIT: 'This recording is too large. Record a shorter conversation.',
    WAV_AUDIO_REQUIRED:
      'The recording could not be converted to the required audio format. Try a supported browser.',
    INVALID_OR_TOO_LONG_WAV_AUDIO:
      'The audio could not be read or exceeds ten minutes. Please record a shorter conversation.',
    SOAP_REVIEW_REQUIRED: 'Confirm that you reviewed the SOAP notes before signing.',
    LIVE_TRANSCRIPTION_DISABLED:
      'Audio transcription is not enabled. You can enter a synthetic transcript below.',
    AI_MODEL_PRICING_NOT_CONFIGURED:
      'The operator needs to configure model pricing before transcription can run.',
    AI_ATTEMPT_BUDGET_TOO_SMALL:
      'The configured allowance is too small for this recording. Use a shorter recording or ask the operator to review the limit.',
    AI_DAILY_BUDGET_REACHED:
      'The daily AI spending limit has been reached. Your consultation is preserved.',
    AI_RESPONSE_INVALID:
      'The model response could not be verified. Your recording can be retried or the transcript entered manually.',
    SOAP_EVIDENCE_INVALID:
      'The draft could not be verified against the conversation. Review the transcript and try again.',
    TRANSCRIPT_TOO_LONG:
      'This transcript is too long. Split it into a shorter consultation.',
    CONSULTATION_VERSION_CONFLICT:
      'This consultation changed in another window. Close and reopen it to review the latest version.',
    CONSULTATION_ALREADY_SIGNED: 'This note has already been signed and is read-only.',
    CONSULTATION_SIGNED: 'This note has already been signed and is read-only.',
    REVIEW_REQUIRED: 'Confirm that you have reviewed the SOAP notes before signing.',
    RECORDING_CONSENT_REQUIRED:
      'Confirm recording consent before starting the consultation.',
    TRANSCRIPTION_DISABLED:
      'Recording transcription is not enabled. The operator can configure it; you can enter a synthetic transcript below.',
    AI_NOT_CONFIGURED:
      'Recording transcription is not configured. You can enter a synthetic transcript below.',
    MODEL_NOT_CONFIGURED:
      'Recording transcription is not configured. You can enter a synthetic transcript below.',
    AI_BUDGET_EXCEEDED:
      'The configured AI spending limit has been reached. Your draft is preserved.',
    AI_PROVIDER_UNAVAILABLE:
      'The AI service could not complete this step. Any saved transcript is preserved; review it below before retrying.',
    AI_OUTPUT_INVALID:
      'The model output could not be verified. Review the transcript and try again.',
    APPOINTMENT_CANCELLED:
      'This appointment was cancelled. It cannot start a consultation.',
    AUDIO_TOO_LARGE: 'This recording is too large. Please use a shorter recording.',
    UNSUPPORTED_AUDIO:
      'This audio format is not supported. Record again in a supported browser.',
    CONSULTATION_NOT_ASSIGNED: 'This appointment is assigned to another doctor.',
    SERVICE_UNAVAILABLE:
      'The service is temporarily unavailable. Your unsaved text is still here.',
  };
  return (
    labels[code] ||
    (code && !/^[A-Z_]+$/.test(code)
      ? code
      : 'This action could not be completed. Close and reopen the consultation, or try again.')
  );
}

/** Audio travels through the same authenticated API boundary as JSON requests. */
export function uploadConsultationAudio(id: string, version: number, wav: Blob) {
  return api<Consultation>(
    `/doctor/consultations/${encodeURIComponent(id)}/audio?expected_version=${version}`,
    { method: 'POST', body: wav, headers: { 'Content-Type': 'audio/wav' } },
  );
}
