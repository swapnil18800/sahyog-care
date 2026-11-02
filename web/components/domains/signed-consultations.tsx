'use client';
import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import {
  consultationDate,
  consultationError,
  soapLabels,
  type SignedConsultation,
  type Soap,
} from '@/lib/consultations';
import { Badge, Button, Card, Message } from '../ui';
import './doctor-workspace.css';

export default function SignedConsultations() {
  const [items, setItems] = useState<SignedConsultation[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(true);
  const load = useCallback(async () => {
    setBusy(true);
    setError('');
    try {
      setItems(
        (await api<{ items: SignedConsultation[] }>('/patient/consultations')).items,
      );
    } catch (e) {
      setError(consultationError(e));
    } finally {
      setBusy(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  return (
    <Card className="signed-consultations">
      <div className="section-title">
        <h2>Signed consultation notes</h2>
        <Button
          variant="ghost"
          disabled={busy}
          aria-label="Refresh signed consultation notes"
          onClick={() => void load()}
        >
          <RefreshCw size={17} />
        </Button>
      </div>
      <p className="small-copy">
        Notes reviewed and shared by your doctor. Drafts stay private until signing.
      </p>
      {busy && <Message>Loading consultation notes…</Message>}
      {error && <Message error>{error}</Message>}
      {!busy && !error && !items.length && (
        <p className="doctor-empty-copy">
          Your signed consultation summaries will appear here after your doctor reviews
          and signs them.
        </p>
      )}
      {items.map((note) => (
        <details className="signed-consultation-note" key={note.id}>
          <summary>
            <CheckCircle2 size={22} aria-hidden="true" />
            <span>
              <strong>{note.doctor_name}</strong>
              <small>Signed {consultationDate(note.signed_at)}</small>
            </span>
            <Badge tone="green">Reviewed summary</Badge>
          </summary>
          <div className="signed-consultation-soap">
            {(Object.keys(soapLabels) as (keyof Soap)[]).map((field) => (
              <section key={field}>
                <h3>{soapLabels[field]}</h3>
                <p>{note.soap[field] || 'Not recorded.'}</p>
              </section>
            ))}
          </div>
          <p className="small-copy">
            Simulated clinician attestation. Medication instructions remain unavailable
            in this local workflow.
          </p>
        </details>
      ))}
    </Card>
  );
}
