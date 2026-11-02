import type { components } from './api-schema';
export type Me = components['schemas']['MeOut'];
export type PatientDashboardData = components['schemas']['PatientDashboard'];
export type StaffDashboardData = components['schemas']['StaffDashboard'];
export type Slot = {
  id: string;
  starts_at: string;
  clinic_id: string;
  doctor_id: string;
  ends_at: string;
};
export type Doctor = {
  id: string;
  display_name: string;
  specialty: string;
  slots: Slot[];
  credential_label: string;
  languages: string[];
  clinic_name: string;
  time_zone: string;
  city: string;
};
export type Directory = {
  items: Doctor[];
  linked_slot_id: string | null;
  total: number;
  server_now: string;
  time_zone: string;
};
export type Booking = components['schemas']['AppointmentOut'];
export type Doc = {
  id: string;
  title: string;
  state: string;
  page_count: number;
  reason: string;
};
export type Page = { document_id: string; page: number; text: string };
export type Evidence = { quote: string; turn_id: string; start: number; end: number };
export type Field = { value: string; evidence: Evidence; clinician_edit?: boolean };
export type Note = {
  version: number;
  state: string;
  soap: Record<string, Field>;
  medicine_drafts: {
    name: { value: string; evidence: Evidence };
    timing: unknown;
    duration: unknown;
  }[];
  warnings: string[];
  stock_flag: string;
  hash?: string;
  notification_state: string;
};
export type Workspace = {
  preparation: AppointmentPreparation;
  patient_display_name: string;
  encounter: { patient_id: string; appointment_id: string };
  transcript: { turns: { id: string; speaker: string; text: string }[] };
  note: Note | null;
  history: { version: number; hash: string }[];
};

export type ReceptionWorkspace = components['schemas']['ReceptionWorkspace'];

export type PatientOverview = components['schemas']['PatientOverview'];
export type UpcomingAppointment = components['schemas']['UpcomingAppointment'];
export type AppointmentPreparation = components['schemas']['AppointmentPreparation'];
export type PatientBookings = components['schemas']['PatientBookings'];
export type PatientBooking = components['schemas']['PatientBooking'];
