import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { presentationCopy } from "../../../app/presentation/copy";
import { LandingPage } from "../../../app/presentation/landing-page";

type PageProps = { params: Promise<{ locale: string }> };

async function getLocale({ params }: PageProps) {
  const { locale } = await params;
  if (locale !== "fr" && locale !== "ar") notFound();
  return locale;
}

export async function generateMetadata(props: PageProps): Promise<Metadata> {
  const { category, description } = presentationCopy[await getLocale(props)];
  return { title: `SYSGEC | ${category}`, description };
}

export default async function Page(props: PageProps) {
  const locale = await getLocale(props);
  const configuredLogin = process.env.SYSGEC_PAGES_LOGIN_URL;
  const login = configuredLogin ? new URL(configuredLogin) : undefined;
  if (locale === "ar") login?.searchParams.set("lang", "ar");

  return (
    <LandingPage
      locale={locale}
      languageLinks={{ fr: "/fr/", ar: "/ar/" }}
      assetPrefix={process.env.SYSGEC_PAGES_BASE_PATH ?? "/sysgec"}
      loginHref={login?.href}
    />
  );
}
