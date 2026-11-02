'use client';
import { useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import { Button, Message } from './ui';
import './chat-memory.css';

export type SavedChatMemory = {
  enabled: boolean;
  version: number;
  expires_at: string | null;
  text_size: 'standard' | 'large';
  source_changed?: boolean;
  source_unavailable?: boolean;
  turns: { id: string; question: string; response: Record<string, unknown> }[];
  episodes: { id: string; at: string; label: string }[];
};
const empty: SavedChatMemory = {
  enabled: false,
  version: 0,
  expires_at: null,
  text_size: 'standard',
  turns: [],
  episodes: [],
};

export function useChatMemory(
  flow: 'doctor' | 'prescription',
  context: string | null,
  restore: (value: SavedChatMemory) => void,
  clear: () => void,
) {
  const [value, setValue] = useState<SavedChatMemory>(empty);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const sequence = useRef(0);
  const callbacks = useRef({ restore, clear });
  callbacks.current = { restore, clear };
  const path = context ? `/chat-memory/${flow}/${encodeURIComponent(context)}` : null;
  useEffect(() => {
    const token = ++sequence.current;
    setValue(empty);
    setError('');
    if (!path) {
      setLoading(false);
      return;
    }
    setLoading(true);
    api<SavedChatMemory>(path)
      .then((next) => {
        if (sequence.current !== token) return;
        setValue(next);
        if (next.enabled) callbacks.current.restore(next);
        if (next.source_changed)
          setError(
            'The prescription changed. Saved conversation content was cleared; answers use the current source.',
          );
      })
      .catch(() => {
        if (sequence.current === token) {
          callbacks.current.clear();
          setError(
            'Saved memory could not be checked. Refresh memory before resuming a saved conversation.',
          );
        }
      })
      .finally(() => {
        if (sequence.current === token) setLoading(false);
      });
    return () => {
      sequence.current++;
    };
  }, [path, revision]);
  useEffect(() => {
    if (!value.enabled || !value.expires_at) return;
    const timer = setTimeout(
      () => {
        callbacks.current.clear();
        setValue(empty);
        setRevision((n) => n + 1);
      },
      Math.max(0, Date.parse(value.expires_at) - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [value.enabled, value.expires_at]);
  async function change(
    method: 'PUT' | 'DELETE',
    suffix = '',
    textSize = value.text_size,
  ) {
    if (!path || loading) return;
    const token = sequence.current;
    setLoading(true);
    setError('');
    try {
      const next = await api<SavedChatMemory>(path + suffix, {
        method,
        body: JSON.stringify({
          expected_version: value.version,
          ...(method === 'PUT' ? { text_size: textSize } : {}),
        }),
      });
      if (sequence.current !== token) return;
      setValue(next);
      if (next.enabled) callbacks.current.restore(next);
      else callbacks.current.clear();
    } catch {
      if (sequence.current === token)
        setError('Memory changed or could not be saved. Refresh memory and retry.');
    } finally {
      if (sequence.current === token) setLoading(false);
    }
  }
  return {
    value,
    loading,
    error,
    available: !!path,
    refresh: () => setRevision((n) => n + 1),
    enable: () => change('PUT'),
    preference: (size: 'standard' | 'large') => change('PUT', '', size),
    forget: () => change('DELETE'),
    forgetTurn: (id: string) => change('DELETE', `/turns/${encodeURIComponent(id)}`),
    clearUnsaved: () => callbacks.current.clear(),
    accept: (next?: SavedChatMemory | null) => {
      if (next) setValue(next);
    },
  };
}

export function ChatMemoryControls({
  memory,
  busy = false,
}: {
  memory: ReturnType<typeof useChatMemory>;
  busy?: boolean;
}) {
  if (!memory.available || (memory.value.source_unavailable && !memory.value.enabled))
    return null;
  const disabled = busy || memory.loading;
  return (
    <details className="chat-memory-controls">
      <summary>
        Chat memory · {memory.value.enabled ? 'Saved for 7 days' : 'Off'}
      </summary>
      <p>
        Fictional demo conversations only. Opt in to save up to 12 exchanges, a topic
        timeline and text-size preference privately in this local installation. Enabling
        starts a new saved conversation; earlier unsaved exchanges are not imported.
        Memory expires seven days after enabling. It does not become a medical record.
      </p>
      <p>
        Doctor answers refresh from the current assigned schedule. Prescription answers
        recheck the selected source. No chat memory is shared between accounts or
        prescriptions.
      </p>
      <p>
        New prescription questions may use the configured external moderation service.
        Restoring saved history runs locally.
      </p>
      {memory.loading && <Message>Checking memory…</Message>}
      {memory.error && <Message error>{memory.error}</Message>}
      {memory.value.source_unavailable && (
        <Message>
          Source checks prevent loading saved content. You can still forget this saved
          chat.
        </Message>
      )}
      <div className="chat-memory-actions">
        {!memory.value.enabled && !memory.value.source_unavailable ? (
          <>
            <Button
              variant="secondary"
              disabled={disabled}
              onClick={() => void memory.enable()}
            >
              Enable 7-day memory
            </Button>
            <Button variant="ghost" disabled={disabled} onClick={memory.clearUnsaved}>
              Clear unsaved conversation
            </Button>
          </>
        ) : memory.value.enabled ? (
          <>
            <label>
              Text size
              <select
                aria-label="Chat text size"
                value={memory.value.text_size}
                disabled={disabled || memory.value.source_unavailable}
                onChange={(e) =>
                  void memory.preference(e.target.value as 'standard' | 'large')
                }
              >
                <option value="standard">Standard</option>
                <option value="large">Larger</option>
              </select>
            </label>
            <Button
              variant="secondary"
              disabled={disabled}
              onClick={() => void memory.forget()}
            >
              Forget saved chat
            </Button>
          </>
        ) : null}
        <Button variant="ghost" disabled={disabled} onClick={memory.refresh}>
          Refresh memory
        </Button>
      </div>
      {memory.value.expires_at && (
        <p>
          Expires{' '}
          {new Date(memory.value.expires_at).toLocaleString('en-IN', {
            timeZone: 'Asia/Kolkata',
          })}{' '}
          IST. Preferences do not extend this expiry.
        </p>
      )}
      {!!memory.value.episodes.length && (
        <ol aria-label="Saved topic timeline">
          {memory.value.episodes.map((episode) => (
            <li key={episode.id}>
              <span>
                {episode.label}
                <small>
                  {new Date(episode.at).toLocaleString('en-IN', {
                    timeZone: 'Asia/Kolkata',
                  })}{' '}
                  IST
                </small>
              </span>
              <Button
                variant="ghost"
                disabled={disabled}
                onClick={() => void memory.forgetTurn(episode.id)}
              >
                Forget exchange
              </Button>
            </li>
          ))}
        </ol>
      )}
    </details>
  );
}
