"use client";

import Link from "next/link";
import { useState } from "react";
import { useFormStatus } from "react-dom";
import { SessionRecovery } from "../session-recovery";
import { useFormReady } from "../use-form-ready";
import { outgoingFormTranslations } from "../../../lib/form-translations";
import type { UiLocale } from "../../../lib/locale-url";

type InitialFields = {
  subject: string;
  recipient_name: string;
  recipient_organization: string;
  recipient_email: string;
};

type Fields = InitialFields & { letter_date: string; summary: string; draft_text: string };
type ContactFields = { id: string; name: string; organization: string; email: string };

type Props = {
  initialFields: InitialFields;
  initialStatus: number;
  backPath: string;
  reply: boolean;
  locale?: UiLocale;
  createAction: (data: FormData) => Promise<number>;
  verifyAction: () => Promise<number>;
};

function FormFields({ values, reply, backPath, locale = "fr", extraRecipients, copies, updateContact, addContact, removeContact }: Pick<Props, "reply" | "backPath" | "locale"> & {
  values: Fields;
  extraRecipients: ContactFields[];
  copies: ContactFields[];
  updateContact: (kind: "recipient" | "copy", id: string, field: "name" | "organization" | "email", value: string) => void;
  addContact: (kind: "recipient" | "copy") => void;
  removeContact: (kind: "recipient" | "copy", id: string) => void;
}) {
  const { pending } = useFormStatus();
  const t = outgoingFormTranslations[locale];
  const ready = useFormReady();
  function field(name: keyof Fields) {
    return { name, defaultValue: values[name], readOnly: !ready || pending };
  }

  function contactRows(kind: "recipient" | "copy", contacts: ContactFields[]) {
    const label = kind === "recipient" ? t.additionalRecipient : t.copy;
    const prefix = kind === "recipient" ? "extra_recipient" : "copy";
    return <section className="contact-list" aria-label={kind === "recipient" ? t.otherRecipients : t.copies}>
      {contacts.map((contact, index) => <div className="contact-row" key={contact.id}>
        <div className="form-grid">
          <label>{label} {index + 1}<input name={`${prefix}_name`} value={contact.name} required maxLength={300}
            readOnly={!ready || pending} onChange={(event) => updateContact(kind, contact.id, "name", event.target.value)} /></label>
          <label>{t.organization}<input name={`${prefix}_organization`} value={contact.organization} maxLength={300}
            readOnly={!ready || pending} onChange={(event) => updateContact(kind, contact.id, "organization", event.target.value)} /></label>
          <label>{t.email}<input name={`${prefix}_email`} type="email" value={contact.email} maxLength={320}
            readOnly={!ready || pending} onChange={(event) => updateContact(kind, contact.id, "email", event.target.value)} /></label>
        </div>
        <button type="button" className="secondary-button" disabled={!ready || pending} onClick={() => removeContact(kind, contact.id)}>{kind === "recipient" ? t.removeRecipient : t.removeCopy}</button>
      </div>)}
      <button type="button" className="secondary-button" disabled={!ready || pending || contacts.length >= (kind === "recipient" ? 49 : 50)}
        onClick={() => addContact(kind)}>{kind === "recipient" ? t.addRecipient : t.addCopy}</button>
    </section>;
  }

  return <>
    <div className="form-grid">
      <label>{t.subject}<input {...field("subject")} required maxLength={500} /></label>
      <label>{t.date}<input {...field("letter_date")} type="datetime-local" required /></label>
      <label>{t.recipient}<input {...field("recipient_name")} required maxLength={300} /></label>
      <label>{t.organization}<input {...field("recipient_organization")} maxLength={300} /></label>
      <label>{t.email}<input {...field("recipient_email")} type="email" maxLength={320} /></label>
    </div>
    {contactRows("recipient", extraRecipients)}
    {contactRows("copy", copies)}
    <label>{t.summary}<textarea {...field("summary")} rows={3} maxLength={10000} /></label>
    <label>{t.draft}<textarea {...field("draft_text")} rows={10} required maxLength={100000} /></label>
    <div className="form-actions">
      <Link className="secondary-button" href={backPath}>{t.cancel}</Link>
      <button className="primary-button dark" type="submit" disabled={!ready || pending}>
        {reply ? t.createReply : t.create}
      </button>
    </div>
    {pending && <span role="status">{t.creating}</span>}
  </>;
}

export function OutgoingForm({ initialFields, initialStatus, reply, backPath, locale = "fr", createAction, verifyAction }: Props) {
  const t = outgoingFormTranslations[locale];
  const [values, setValues] = useState<Fields>({ ...initialFields, letter_date: "", summary: "", draft_text: "" });
  const [status, setStatus] = useState(initialStatus);
  const [extraRecipients, setExtraRecipients] = useState<ContactFields[]>([]);
  const [copies, setCopies] = useState<ContactFields[]>([]);
  function updateContact(kind: "recipient" | "copy", id: string, field: "name" | "organization" | "email", value: string) {
    const setter = kind === "recipient" ? setExtraRecipients : setCopies;
    setter((contacts) => contacts.map((contact) => contact.id === id ? { ...contact, [field]: value } : contact));
  }
  function addContact(kind: "recipient" | "copy") {
    const setter = kind === "recipient" ? setExtraRecipients : setCopies;
    setter((contacts) => [...contacts, { id: crypto.randomUUID(), name: "", organization: "", email: "" }]);
  }
  function removeContact(kind: "recipient" | "copy", id: string) {
    const setter = kind === "recipient" ? setExtraRecipients : setCopies;
    setter((contacts) => contacts.filter((contact) => contact.id !== id));
  }

  if (status === 401 || status === 412) {
    return <SessionRecovery status={status} verifyAction={verifyAction} onVerified={() => setStatus(0)} locale={locale} />;
  }

  async function submit(data: FormData) {
    // Inclure le remplissage automatique sans mémoriser d’autres champs du formulaire.
    const submitted = { ...values };
    for (const key of Object.keys(submitted) as (keyof Fields)[]) {
      submitted[key] = String(data.get(key) ?? "");
    }
    const result = await createAction(data);
    setValues(submitted);
    setStatus(result);
  }

  return <form className="entry-form panel" action={submit} autoComplete="off">
    {status !== 0 && <p className="form-error" role="alert">
      {status === 403 ? t.deniedCreate
        : status === 409 ? t.changed
        : status >= 500 ? t.uncertain
        : t.error}
    </p>}
    <FormFields reply={reply} backPath={backPath} locale={locale} values={values} extraRecipients={extraRecipients} copies={copies}
      updateContact={updateContact} addContact={addContact} removeContact={removeContact} />
  </form>;
}
