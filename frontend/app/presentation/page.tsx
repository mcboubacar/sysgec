import type { Metadata } from "next";
import { withUiLocale, type UiLocale } from "../../lib/locale-url";
import { presentationCopy } from "./copy";
import { LandingPage } from "./landing-page";

type PresentationProps = { searchParams: Promise<{ lang?: string }> };

async function getLocale(searchParams: PresentationProps["searchParams"]): Promise<UiLocale> {
  return (await searchParams).lang === "ar" ? "ar" : "fr";
}

export async function generateMetadata({ searchParams }: PresentationProps): Promise<Metadata> {
  const locale = await getLocale(searchParams);
  const { category, description } = presentationCopy[locale];
  return { title: `SYSGEC | ${category}`, description };
}

export default async function Presentation({ searchParams }: PresentationProps) {
  const locale = await getLocale(searchParams);
  return (
    <LandingPage
      locale={locale}
      languageLinks={{ fr: "/presentation", ar: withUiLocale("/presentation", "ar") }}
      loginHref={withUiLocale("/connexion", locale)}
    />
  );
}
