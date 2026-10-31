'use client';
import { useState } from 'react';
import { FileText, ChevronDown } from 'lucide-react';
import { api, humanError } from '@/lib/api';
import type { AppointmentPreparation, Page } from '@/lib/contracts';
import { Badge, Button, Message } from '../ui';

export default function PreparationDocuments({
  preparation,
}: {
  preparation: AppointmentPreparation;
}) {
  const [pages, setPages] = useState<Page[]>([]),
    [open, setOpen] = useState(''),
    [busy, setBusy] = useState(''),
    [error, setError] = useState('');
  async function view(id: string) {
    if (id === open) {
      setOpen('');
      setPages([]);
      return;
    }
    setBusy(id);
    setError('');
    try {
      const data = await api<{ items: Page[] }>(
        `/bookings/${preparation.appointment_id}/documents/${id}/pages`,
      );
      setPages(data.items);
      setOpen(id);
    } catch (e) {
      setError(humanError(e));
    } finally {
      setBusy('');
    }
  }
  return (
    <>
      {preparation.documents.map((doc, index) => (
        <div className="prepared-document" key={doc.id}>
          <FileText size={18} />
          <span>
            Prescription {index + 1}
            <small>
              Added{' '}
              {new Intl.DateTimeFormat('en-IN', {
                timeZone: 'Asia/Kolkata',
                day: 'numeric',
                month: 'short',
              }).format(new Date(doc.added_at))}
            </small>
          </span>
          <Badge tone={doc.state === 'ready' ? 'green' : 'amber'}>
            {doc.state.replaceAll('_', ' ')}
          </Badge>
          {doc.state === 'ready' && (
            <Button
              variant="ghost"
              disabled={!!busy}
              aria-expanded={open === doc.id}
              onClick={() => void view(doc.id)}
            >
              {busy === doc.id ? 'Opening…' : open === doc.id ? 'Close' : 'View'}
              <ChevronDown size={14} />
            </Button>
          )}
        </div>
      ))}
      {open && (
        <div className="prepared-pages">
          {pages.map((page) => (
            <article key={page.page}>
              <h3>Prescription · Page {page.page}</h3>
              <pre>{page.text}</pre>
            </article>
          ))}
        </div>
      )}
      {error && <Message error>{error}</Message>}
    </>
  );
}
