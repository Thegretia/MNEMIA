import { useId, type InputHTMLAttributes, type ReactNode } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; hint?: ReactNode; aside?: ReactNode };

export function Field({ label, error, hint, aside, className = "", ...input }: Props) {
  const id = useId();
  return (
    <div className="field">
      <div className="field__row">
        <label className="label" htmlFor={id}>{label}</label>
      </div>
      <input id={id} className={`input ${error ? "input--error" : ""} ${className}`} aria-invalid={!!error}
        aria-describedby={error ? `${id}-e` : hint ? `${id}-h` : undefined} {...input} />
      {aside && <div className="field__aside">{aside}</div>}
      {error ? <div id={`${id}-e`} className="field-error" role="alert">{error}</div> : hint ? <div id={`${id}-h`} className="hint">{hint}</div> : null}
    </div>
  );
}
