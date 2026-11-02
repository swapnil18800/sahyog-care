import { api, post } from './api';

/** Shared private intake: appointment preparation and My records use one path. */
export async function uploadRecord(
  file: File,
  patientId: string,
  progress: (message: string) => void,
  options: { syntheticDataConfirmed?: boolean } = {},
) {
  const accepted = options.syntheticDataConfirmed
    ? ['application/pdf', 'image/png', 'image/jpeg']
    : ['application/pdf'];
  if (!accepted.includes(file.type))
    throw new Error(
      options.syntheticDataConfirmed
        ? 'Choose a PDF, PNG or JPEG file.'
        : 'Choose a PDF file.',
    );
  if (!file.size || file.size > 1_000_000)
    throw new Error('Choose a document smaller than 1 MB.');
  progress('Checking your document…');
  const hash = Array.from(
    new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer())),
  )
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
  const r = await post<{
    id: string;
    url: string;
    method: string;
    direct: boolean;
    object_key: string;
  }>('/uploads', {
    patient_id: patientId,
    mime: file.type,
    size_bytes: file.size,
    sha256: hash,
    ...(options.syntheticDataConfirmed ? { synthetic_data_confirmed: true } : {}),
  });
  progress('Uploading to private storage…');
  if (r.direct) {
    const response = await fetch(r.url, {
      method: r.method,
      body: file,
      headers: { 'Content-Type': file.type },
    });
    if (!response.ok) throw new Error('Private upload failed. Please try again.');
  } else await api('/uploads/' + r.object_key, { method: 'PUT', body: file });
  await post('/documents/' + r.id + '/complete', {});
  return r.id;
}
