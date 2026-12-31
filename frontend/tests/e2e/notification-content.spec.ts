import { expect, test } from "@playwright/test";
import { notificationContent } from "../../lib/notification-content";

test("les notifications connues traduisent la bande sans perdre la référence", () => {
  expect(notificationContent({
    notification_type: "ASSIGNMENT",
    title: "Nouveau courrier affecté",
    message: "Le courrier ARR-2026-000029 vous a été affecté.",
  }, "ar")).toEqual({
    title: "مراسلة جديدة مُسندة",
    message: "أُسندت إليك المراسلة ARR-2026-000029.",
    language: "ar",
  });
  expect(notificationContent({
    notification_type: "OVERDUE",
    title: "Échéance dépassée",
    message: "Le courrier ARR-2026-000029 a dépassé son échéance.",
  }, "ar").message).toContain("ARR-2026-000029");
  expect(notificationContent({
    notification_type: "DEMO_ASSIGNMENT",
    title: "Courrier à examiner",
    message: "Le courrier ARR-DEMO-0001 attend une orientation.",
  }, "ar").language).toBe("ar");
});

test("un message inconnu conserve son texte exact et sa langue", () => {
  const unknown = { notification_type: "CUSTOM_NOTICE", title: "Notification de recette", message: "Texte libre de recette." };
  expect(notificationContent(unknown, "ar")).toEqual({ title: unknown.title, message: unknown.message, language: "fr" });
});
