import type { Slot } from './contracts';
import type { RequestCorrelation } from './api';
type BookingIntent = { slot_id: string; key: string; correlation?: RequestCorrelation };
const uuid =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const storageKey = 'sahyog.booking-intent';
export function saveBookingIntent(
  slot: Slot,
  key: string,
  correlation?: RequestCorrelation,
) {
  try {
    sessionStorage.setItem(
      storageKey,
      JSON.stringify({ slot_id: slot.id, key, correlation }),
    );
  } catch {
    /* Booking remains usable without browser storage. */
  }
}
export function readBookingIntent(): BookingIntent | null {
  try {
    const v = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
    return v &&
      /^slot-(?:\d{3}|[a-f0-9]{32})$/.test(v.slot_id) &&
      typeof v.key === 'string' &&
      v.key.length >= 8 &&
      v.key.length <= 100
      ? {
          slot_id: v.slot_id,
          key: v.key,
          ...(v.correlation &&
          uuid.test(v.correlation.workflowId) &&
          uuid.test(v.correlation.turnId)
            ? {
                correlation: {
                  workflowId: v.correlation.workflowId,
                  turnId: v.correlation.turnId,
                },
              }
            : {}),
        }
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
