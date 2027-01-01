"use client";

import { useState } from "react";
import type { PresentationCopy } from "./copy";
import styles from "./presentation.module.css";

const scenarioIcons = [
  "M2 9h20L12 3 2 9Zm2 10h16M2 22h20M6 9v10m4-10v10m4-10v10m4-10v10",
  "M3 22V3h12v19m0-12h6v12M1 22h22M7 7h1m3 0h1M7 11h1m3 0h1M7 15h1m3 0h1M8 22v-3h2v3",
  "M4 11v10h16V11M2 8l2-5h16l2 5M2 8a2.5 3 0 0 0 5 0 2.5 3 0 0 0 5 0 2.5 3 0 0 0 5 0 2.5 3 0 0 0 5 0M9 21v-6h6v6",
  "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2a16 16 0 0 0 0 20 16 16 0 0 0 0-20Z",
];

export function Scenarios({ copy }: { copy: Pick<PresentationCopy, "scenarios" | "challenges" | "audience" | "problem"> }) {
  const { scenarios, challenges, audience, problem } = copy;
  const [active, setActive] = useState(0);
  return (
    <section id="enjeux" aria-label={challenges}>
      <div className={styles.audiences}>
        <div className={styles.wrap} role="group" aria-label={audience}>
          {scenarios.map(({ name }, index) => (
            <button key={name} type="button" aria-pressed={active === index} onClick={() => setActive(index)}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d={scenarioIcons[index]}/></svg>
              {name}
            </button>
          ))}
        </div>
      </div>
      <div className={styles.problem}>
        <h2>{problem}</h2>
        <div aria-live="polite" aria-atomic="true">
          <h3>{scenarios[active].question}</h3>
          <p>{scenarios[active].story}</p>
        </div>
      </div>
    </section>
  );
}

export function Demo({ label }: { label: string }) {
  return (
    <button type="button" className={styles.cta} aria-haspopup="dialog" aria-controls="demande"
      onClick={() => document.querySelector<HTMLDialogElement>("#demande")?.showModal()}>
      {label}
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h17m-7-7 7 7-7 7"/></svg>
    </button>
  );
}

export function DemoDraft({ copy }: { copy: PresentationCopy["demo"] }) {
  const { subject, template } = copy;
  const [message, setMessage] = useState(template);
  const [feedback, setFeedback] = useState("");

  async function copyDraft() {
    try {
      await navigator.clipboard.writeText(subject + "\n\n" + message);
      setFeedback(copy.copied);
    } catch {
      setFeedback(copy.copyError);
    }
  }

  return (
      <dialog id="demande" className={styles.dialog} aria-label={subject} onClose={() => setFeedback("")}>
        <form method="dialog"><button aria-label={copy.close}>×</button></form>
        <h3>{subject}</h3>
        <p>{copy.instructions}</p>
        <textarea aria-label={copy.message} value={message} onChange={(event) => {
          setMessage(event.target.value);
          setFeedback("");
        }}/>
        <div className={styles.actions}>
          <a className={styles.cta} href={`mailto:?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(message.replaceAll("\n", "\r\n"))}`}>{copy.open}</a>
          <button type="button" onClick={copyDraft}>{copy.copy}</button>
        </div>
        <div role="status">{feedback}</div>
      </dialog>
  );
}
