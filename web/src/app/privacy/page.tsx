import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalPage";

export const metadata: Metadata = { title: "Privacy" };

// DRAFT: have a lawyer review this, and add your business details and a contact address, before you launch.
const SECTIONS: [string, string][] = [
  ["What we store", "Your email address, name, a hashed password we can't read, your settings and preferences, the products you check, watch and track, any client names and logo links you add, and the plan you are on."],
  ["What we use it for", "To calculate profit with your numbers, send the alerts and account emails you ask for, enforce plan limits and take payment. We don't sell your data or use it for advertising."],
  ["Who else handles it", "Stripe processes payments, and we never see your card number. Resend delivers our emails. Our hosting provider stores the database. Product titles, never your personal details, may be sent to OpenAI to verify prices and suggest keywords."],
  ["Cookies and tracking", "Scoute uses no tracking cookies or analytics. Your browser stores a login token and your selected workspace so you stay signed in."],
  ["How long we keep it", "Checks you run are removed after a few weeks unless you are tracking the product. Everything else stays until you delete your account, which removes it from our database right away. Backups expire on their own schedule, and Stripe keeps payment records as the law requires."],
  ["Your rights", "You can change your details and delete your account in Settings. Depending on where you live you may also ask for a copy of your data or a correction."],
];

export default function Privacy() {
  return <LegalPage title="Privacy policy" updated="December 26, 2026" sections={SECTIONS} />;
}
