import { useEffect, useRef, useState, useTransition } from "react";
import { sessionRecoveryTranslations } from "../../lib/form-translations";
import type { UiLocale } from "../../lib/locale-url";

type Props = {
  status: number;
  verifyAction: () => Promise<number>;
  onVerified: () => void;
  locale?: UiLocale;
};

export function SessionRecovery({ status, verifyAction, onVerified, locale = "fr" }: Props) {
  const t = sessionRecoveryTranslations[locale];
  const [result, setResult] = useState(status);
  const [pending, startTransition] = useTransition();
  const notice = useRef<HTMLElement>(null);

  useEffect(() => {
    notice.current?.focus();
    notice.current?.scrollIntoView({ block: "start" });
  }, []);

  function verify() {
    startTransition(async () => {
      const current = await verifyAction().catch(() => 503);
      if (current === 200) onVerified();
      else setResult(current);
    });
  }

  return <section ref={notice} tabIndex={-1} className="entry-form panel" aria-label={t.label}>
    <div className="form-error" role="alert">
      <strong>{result === 401 ? t.expired
        : result === 412 ? t.switched
        : result === 403 ? t.denied
        : t.unavailable}</strong>
      <p><strong>{t.caution}</strong></p>
      <p>{t.preserved}</p>
      {result === 412 && <p>{t.logout}</p>}
      <p>{t.instructions}</p>
    </div>
    <div>
      <a className="secondary-button" href={`/api/auth/login?returnTo=${encodeURIComponent(locale === "ar" ? "/?lang=ar" : "/")}`} target="_blank" rel="noopener noreferrer">
        {t.reconnect}
      </a>{" "}
      <button className="primary-button dark" type="button" disabled={pending} onClick={verify}>
        {pending ? t.checking : t.check}
      </button>
    </div>
  </section>;
}
