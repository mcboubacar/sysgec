"use client";

import { useState, useTransition } from "react";
import { SessionRecovery } from "./session-recovery";
import { useFormReady } from "./use-form-ready";
import { draftFormTranslations } from "../../lib/form-translations";
import type { UiLocale } from "../../lib/locale-url";

type Props = {
  initialText: string;
  documentVersion: number;
  currentUrl: string;
  locale?: UiLocale;
  verifyAction: () => Promise<number>;
  saveAction: (data: FormData) => Promise<number>;
};

export function DraftEditor({ initialText, documentVersion, currentUrl, locale = "fr", verifyAction, saveAction }: Props) {
  const t = draftFormTranslations[locale];
  const [text, setText] = useState(initialText);
  const [error, setError] = useState(0);
  const [pending, startTransition] = useTransition();
  const ready = useFormReady();
  const dirty = text !== initialText;
  const conflict = error === 409;

  function action(data: FormData) {
    if (pending || conflict) return;
    startTransition(async () => {
      setError(await saveAction(data));
    });
  }

  if (error === 401 || error === 412) {
    return <SessionRecovery status={error} verifyAction={verifyAction} onVerified={() => setError(0)} locale={locale} />;
  }

  return (
    <form className="entry-form" action={action}>
      <label>
        {t.text} {documentVersion}
        <textarea name="content_text" required maxLength={100000} rows={10}
          value={text} readOnly={!ready || pending} onChange={(event) => setText(event.target.value)} />
      </label>
      {conflict ? (
        <p role="alert">
          {t.conflict}{" "}
          <a href={currentUrl} target="_blank" rel="noopener noreferrer">
            {t.compare}
          </a>{" "}
          {t.compareEnd}
        </p>
      ) : error ? (
        <p role="alert">{error === 403 ? t.denied
          : error === 422 ? t.invalid
          : t.uncertain}</p>
      ) : null}
      {dirty && !conflict && <small>{t.dirty}</small>}
      <button className="primary-button dark" name="command" value="versions"
        disabled={pending || conflict || !dirty || !text.trim()}>{t.save}</button>
      <button className="primary-button dark" name="command" value="submit"
        disabled={!ready || pending || conflict || dirty || !text.trim()}>{t.submit}</button>
      {pending && <span role="status">{t.pending}</span>}
    </form>
  );
}
