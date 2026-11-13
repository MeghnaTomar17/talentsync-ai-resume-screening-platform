import { useState } from 'react';
import { ArrowLeftRight, X } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';

/**
 * Editable list of skills (chips). Recruiters confirm or correct every
 * suggested requirement here; `onMove` sends a skill to the other list
 * (required <-> preferred) so the two always stay separate.
 */
export function SkillEditor({
  label,
  skills,
  onChange,
  onMove,
  moveLabel,
  hint,
}: {
  label: string;
  skills: string[];
  onChange: (skills: string[]) => void;
  onMove?: (skill: string) => void;
  moveLabel?: string;
  hint?: string;
}) {
  const [draft, setDraft] = useState('');
  const id = label.toLowerCase().replace(/\W+/g, '-');

  function add() {
    const values = draft.split(',').map((v) => v.trim()).filter(Boolean);
    const next = [...skills];
    for (const value of values) {
      if (!next.some((s) => s.toLowerCase() === value.toLowerCase())) next.push(value);
    }
    onChange(next);
    setDraft('');
  }

  return (
    <fieldset className="skill-editor">
      <legend>{label}</legend>
      {hint && <p className="muted-cell">{hint}</p>}
      <ul aria-label={label} className="chip-list">
        {skills.length === 0 && <li className="muted-cell">None yet.</li>}
        {skills.map((skill) => (
          <li className="chip" key={skill}>
            <span>{skill}</span>
            {onMove && (
              <button aria-label={`${moveLabel ?? 'Move'}: ${skill}`} onClick={() => onMove(skill)} title={moveLabel} type="button">
                <ArrowLeftRight size={14} />
              </button>
            )}
            <button aria-label={`Remove ${skill}`} onClick={() => onChange(skills.filter((s) => s !== skill))} type="button">
              <X size={14} />
            </button>
          </li>
        ))}
      </ul>
      <div className="inline-form">
        <label className="sr-only" htmlFor={`${id}-add`}>Add to {label}</label>
        <Input
          id={`${id}-add`}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              add();
            }
          }}
          placeholder="Add skills, comma separated"
          value={draft}
        />
        <Button disabled={!draft.trim()} onClick={add} size="sm" type="button" variant="outline">Add</Button>
      </div>
    </fieldset>
  );
}
