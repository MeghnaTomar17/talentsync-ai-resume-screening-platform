import { useState } from 'react';
import type { ReactNode } from 'react';
import Button from '@/components/ui/Button';

/** Two-step destructive action: first click asks, second click confirms. */
export function ConfirmButton({
  children,
  confirmLabel = 'Yes, delete',
  question = 'Delete permanently?',
  disabled,
  onConfirm,
}: {
  children: ReactNode;
  confirmLabel?: string;
  question?: string;
  disabled?: boolean;
  onConfirm: () => void;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <Button disabled={disabled} onClick={() => setAsking(true)} size="sm" type="button" variant="outline">
        {children}
      </Button>
    );
  }
  return (
    <span className="confirm-inline" role="group" aria-label={question}>
      <span>{question}</span>
      <Button
        disabled={disabled}
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
        size="sm"
        type="button"
        variant="danger"
      >
        {confirmLabel}
      </Button>
      <Button onClick={() => setAsking(false)} size="sm" type="button" variant="ghost">
        Cancel
      </Button>
    </span>
  );
}
