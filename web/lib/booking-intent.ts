import type { Slot } from './contracts';
const storageKey = 'sahyog.booking-intent';
export function saveBookingIntent(slot: Slot, key: string) {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify({ slot_id: slot.id, key }));
  } catch {
    /* Booking remains usable without browser storage. */
  }
}
export function readBookingIntent(): { slot_id: string; key: string } | null {
  try {
    const v = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
    return v &&
      /^slot-(?:\d{3}|[a-f0-9]{32})$/.test(v.slot_id) &&
      typeof v.key === 'string' &&
      v.key.length >= 8 &&
      v.key.length <= 100
      ? v
      : null;
  } catch {
    return null;
  }
}
export function clearBookingIntent() {
  try {
    sessionStorage.removeItem(storageKey);
  } catch {}
}
