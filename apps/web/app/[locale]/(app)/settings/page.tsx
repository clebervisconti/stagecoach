import { auth, signOut } from "@/auth";
import { titled } from "@/lib/titles";

export function generateMetadata() {
  return titled("Settings", "Ajustes");
}
import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";
import { ConsentPanel } from "@/components/consents/consent-panel";
import { AccessibilityPanel } from "@/components/settings/accessibility-panel";
import { RetentionPanel } from "@/components/settings/retention-panel";
import { AiProvidersPanel } from "@/components/settings/ai-providers-panel";
import { ReviewPreferencePanel } from "@/components/settings/review-preference-panel";
import { AccountRightsPanel } from "@/components/settings/account-rights-panel";
import { AccountUsagePanel } from "@/components/settings/account-usage-panel";
import { AppearancePanel } from "@/components/settings/appearance-panel";

export default async function SettingsPage() {
  const session = await auth();
  const t = await getTranslations("settings");
  const locale = await getLocale();
  const prefix = locale === "en" ? "" : `/${locale}`;
  const email = session?.user?.email;

  return (
    <div className="mx-auto grid max-w-3xl gap-8">
      <header className="grid gap-2">
        <h1>{t("heading")}</h1>
        <p className="cs-measure k-sec">{t("lede")}</p>
      </header>

      <section className="grid gap-3" aria-labelledby="settings-studio">
        <h2 id="settings-studio" className="s-label">{t("groupStudio")}</h2>
        <AppearancePanel />
      </section>

      <section className="grid gap-3" aria-labelledby="settings-account">
        <h2 id="settings-account" className="s-label">{t("groupAccount")}</h2>
        <div className="cs-panel">
          <h2 className="cs-panel-title">{t("account")}</h2>
          <div className="space-y-2">
            <div className="flex justify-between gap-4">
              <span className="text-muted-foreground">{t("email")}</span>
              <span className="break-all">{email}</span>
            </div>
            <Link href={`${prefix}/account/password`} className="cs-text-link">
              {t("changePassword")}
            </Link>
          </div>
          <form
            action={async () => {
              "use server";
              await signOut();
            }}
          >
            <button type="submit" className="cs-button cs-button-ghost">
              {t("signOut")}
            </button>
          </form>
        </div>
        <AccountUsagePanel />
        <AccountRightsPanel />
      </section>

      <section className="grid gap-3" id="video-analysis" aria-labelledby="settings-coaching">
        <h2 id="settings-coaching" className="s-label">{t("groupCoaching")}</h2>
        <div className="cs-panel">
          <ConsentPanel />
        </div>
        <ReviewPreferencePanel />
        <RetentionPanel />
      </section>

      <details className="cs-disclose">
        <summary>{t("groupAdvanced")}</summary>
        <div className="grid gap-3">
          <AiProvidersPanel />
          <AccessibilityPanel />
        </div>
      </details>
    </div>
  );
}
