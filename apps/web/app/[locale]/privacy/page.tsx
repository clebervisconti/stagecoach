import { AuthFrame } from "@/components/auth/auth-frame";
import { PrivacyDocument, loadPrivacyMarkdown } from "@/lib/privacy-doc";
import { privacyPolicy } from "@/lib/privacy-policy";
import { titled } from "@/lib/titles";
import { getLocale } from "next-intl/server";

export function generateMetadata() {
  return titled("Privacy", "Privacidade");
}

export default async function PrivacyPage() {
  const locale = await getLocale();
  const note =
    locale === "pt-BR"
      ? "Este aviso está publicado em inglês."
      : "This notice is the current engineering draft. Counsel still reviews it before launch.";
  // The browser RUM limits are also stated in Portuguese for pt-BR visitors.
  const rum = locale === "pt-BR" ? privacyPolicy("pt-BR") : null;
  return (
    <AuthFrame width="prose">
      {rum ? (
        <section className="mb-10" data-testid="privacy-rum-pt">
          {rum.paragraphs.map((paragraph) => (
            <p key={paragraph} className="mt-4 text-base leading-[26px]" data-testid="privacy-paragraph">
              {paragraph}
            </p>
          ))}
        </section>
      ) : null}
      <PrivacyDocument markdown={loadPrivacyMarkdown()} />
      <p className="mt-10 text-sm text-[color:var(--text-tertiary)]">{note}</p>
    </AuthFrame>
  );
}
