/** Patient-facing wording only; stored specialty values remain unchanged. */
export function specialtyLabel(value?: string | null): string {
  if (!value) return '';
  return value.trim().toLowerCase() === 'internal medicine'
    ? 'General Medicine'
    : value;
}
