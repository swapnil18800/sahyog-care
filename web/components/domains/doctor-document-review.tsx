'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { FileCheck2, FileText, RefreshCw, ShieldCheck } from 'lucide-react';
import { api, post, humanError } from '@/lib/api';
import type { Page } from '@/lib/contracts';
import { Badge, Button, Card, ConfirmationDialog, Message } from '../ui';
import './records.css';

type ReviewDocument = {
  id: string;
  patient_id: string;
  patient_name: string;
  mime: string;
  size_bytes: number;
  created_at: string;
  state: string;
  reason: string | null;
  scan_state: string;
  review_state: string;
  version: number;
  can_approve: boolean;
};
type Preview = {
  id: string;
  version: number;
  items: Page[];
  images?: { page: number; image_data_url: string }[];
};

/** The API owns assignment and source-review permission; this UI never grants access. */
export default function DoctorDocumentReview() {
  const [items, setItems] = useState<ReviewDocument[]>([]);
  const [selected, setSelected] = useState<ReviewDocument | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [sourceChecked, setSourceChecked] = useState(false);
  const [syntheticChecked, setSyntheticChecked] = useState(false);
  const [error, setError] = useState('');
  const [detailError, setDetailError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const previewRequest = useRef(0);
  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(
        (await api<{ items: ReviewDocument[] }>('/doctor/documents/review')).items,
      );
      setError('');
    } catch (e) {
      setError(humanError(e));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  async function open(item: ReviewDocument) {
    const request = ++previewRequest.current;
    setSelected(item);
    setPreview(null);
    setSourceChecked(false);
    setSyntheticChecked(false);
    setDetailError('');
    setBusy(true);
    try {
      const value = await api<Preview>(`/documents/${item.id}/review-preview`);
      if (request === previewRequest.current) setPreview(value);
    } catch (e) {
      if (request === previewRequest.current) setDetailError(humanError(e));
    } finally {
      if (request === previewRequest.current) setBusy(false);
    }
  }
  async function decide(decision: 'approve' | 'reject') {
    if (
      !selected ||
      busy ||
      (decision === 'approve' &&
        (!preview ||
          preview.id !== selected.id ||
          !sourceChecked ||
          !syntheticChecked ||
          !selected.can_approve))
    )
      return;
    setBusy(true);
    setDetailError('');
    try {
      await post(`/documents/${selected.id}/review`, {
        expected_version: preview?.version ?? selected.version,
        decision,
        source_verified: sourceChecked,
        synthetic_confirmed: syntheticChecked,
      });
      setSelected(null);
      setPreview(null);
      await load();
    } catch (e) {
      setDetailError(humanError(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="doctor-document-review">
      <div className="section-title">
        <div>
          <p className="eyebrow">SHARED WITH YOUR APPOINTMENTS</p>
          <h2>
            <FileCheck2 size={20} aria-hidden="true" /> Document source review
          </h2>
        </div>
        <Button
          variant="ghost"
          onClick={() => void load()}
          disabled={loading}
          aria-label="Refresh document review queue"
        >
          <RefreshCw size={17} />
        </Button>
      </div>
      <p>
        Review synthetic uploads explicitly shared with your assigned appointments
        before the patient can use extracted details or chat.
      </p>
      {items.map((item) => (
        <button
          className="doctor-review-row"
          disabled={busy}
          key={item.id}
          onClick={() => void open(item)}
        >
          <FileText size={20} aria-hidden="true" />
          <span>
            <strong>{item.patient_name}</strong>
            <small>
              {item.mime === 'application/pdf' ? 'PDF document' : 'Prescription image'}{' '}
              · {Math.ceil(item.size_bytes / 1000)} KB
            </small>
          </span>
          <Badge tone="amber">
            {item.can_approve ? 'Ready for review' : 'Checks incomplete'}
          </Badge>
        </button>
      ))}
      {!loading && !items.length && (
        <p className="record-empty">
          No shared documents are awaiting your source review.
        </p>
      )}
      {error && <Message error>{error}</Message>}
      {selected && (
        <ConfirmationDialog
          title="Review shared document"
          onCancel={() => {
            if (!busy) setSelected(null);
          }}
        >
          <div className="doctor-review-dialog">
            <p className="eyebrow">SOURCE REVIEW</p>
            <h2>{selected.patient_name}</h2>
            <p>
              This review does not certify forensic authenticity or create clinical
              approval. Check the original source before allowing document explanations.
            </p>
            {busy && !preview && (
              <Message>Checking review access and opening the source…</Message>
            )}
            {preview?.images
              ?.filter((image) =>
                image.image_data_url.startsWith('data:image/png;base64,'),
              )
              .map((image) => (
                <figure key={image.page} className="doctor-review-figure">
                  <img
                    className="doctor-review-image"
                    src={image.image_data_url}
                    alt={`Sanitised preview of shared synthetic prescription page ${image.page}`}
                  />
                  <figcaption>Source preview · Page {image.page}</figcaption>
                </figure>
              ))}
            {preview?.items.map((page) => (
              <article className="doctor-review-page" key={page.page}>
                <h3>Page {page.page}</h3>
                <pre>{page.text}</pre>
              </article>
            ))}
            {!selected.can_approve && (
              <Message>
                Required checks have not completed successfully. Approval is
                unavailable.
              </Message>
            )}
            <label className="record-checkbox">
              <input
                type="checkbox"
                checked={sourceChecked}
                onChange={(event) => setSourceChecked(event.target.checked)}
                disabled={busy || !selected.can_approve || !preview}
              />
              <span>
                I checked the original source and found it appropriate to use for this
                synthetic document explanation.
              </span>
            </label>
            <label className="record-checkbox">
              <input
                type="checkbox"
                checked={syntheticChecked}
                onChange={(event) => setSyntheticChecked(event.target.checked)}
                disabled={busy || !selected.can_approve || !preview}
              />
              <span>I confirm that this file contains fictional demo data only.</span>
            </label>
            {detailError && <Message error>{detailError}</Message>}
            <div className="doctor-review-actions">
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() => void decide('reject')}
              >
                Reject document
              </Button>
              <Button
                disabled={
                  busy ||
                  !preview ||
                  !selected.can_approve ||
                  !sourceChecked ||
                  !syntheticChecked
                }
                onClick={() => void decide('approve')}
              >
                {busy ? 'Saving…' : 'Approve source for explanation'}
                <ShieldCheck size={17} aria-hidden="true" />
              </Button>
            </div>
          </div>
        </ConfirmationDialog>
      )}
    </Card>
  );
}
