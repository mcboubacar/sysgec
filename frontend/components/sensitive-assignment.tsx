"use client";

import { useState } from "react";
import type { AssignableUser, Unit } from "../lib/api";

export function SensitiveAssignment({ units, candidates, unavailableUnits = [], locale = "fr" }: {
  units: Unit[];
  candidates: Record<string, AssignableUser[]>;
  unavailableUnits?: string[];
  locale?: "fr" | "ar";
}) {
  const [unitId, setUnitId] = useState("");
  const people = candidates[unitId] ?? [];
  const unavailable = unavailableUnits.includes(unitId);
  const t = locale === "ar" ? {
    destination: "الوحدة المستلمة", chooseUnit: "اختر وحدة", person: "الموظف المخوّل المستلم",
    unavailable: "التحقق من الصلاحيات غير متاح مؤقتًا. حاول لاحقًا.", unavailableOption: "التحقق غير متاح",
    noPerson: "لا يوجد موظف مخوّل في هذه الوحدة", choosePerson: "اختر موظفًا",
  } : {
    destination: "Structure destinataire", chooseUnit: "Choisir une structure", person: "Agent habilité destinataire",
    unavailable: "La vérification des habilitations est momentanément indisponible. Réessayez plus tard.", unavailableOption: "Vérification indisponible",
    noPerson: "Aucun agent habilité dans cette structure", choosePerson: "Choisir un agent",
  };
  return <>
    <label>{t.destination}
      <select required name="organizational_unit_id" value={unitId} onChange={event => setUnitId(event.target.value)}>
        <option value="">{t.chooseUnit}</option>
        {units.map(unit => <option key={unit.id} value={unit.id}>{unit.name}</option>)}
      </select>
    </label>
    {unavailable && <p role="alert">{t.unavailable}</p>}
    <label>{t.person}
      <select required name="assigned_user_id" key={unitId} defaultValue="" disabled={!unitId || !people.length}>
        <option value="">{unavailable ? t.unavailableOption : unitId && !people.length ? t.noPerson : t.choosePerson}</option>
        {people.map(person => <option key={person.id} value={person.id}>{person.display_name}</option>)}
      </select>
    </label>
  </>;
}
