import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalPage";

export const metadata: Metadata = { title: "Terms" };

// DRAFT: have a lawyer review this, and add your business name, address and governing law, before taking payments.
const SECTIONS: [string, string][] = [
  ["What Scoute does", "Scoute estimates the profit of selling a product from marketplace prices, supplier prices, duty tables, platform fees and the numbers you enter. It is a calculator for making decisions, not financial, legal, tax or customs advice."],
  ["Estimates can be wrong", "Prices change, supplier matches can be mistaken, and duty, fee and return rates are estimates. Confirm duty with a customs broker, and prices, quality and rights to sell with your supplier, before you order. You are responsible for what you buy and sell."],
  ["Your account", "Keep your password private and your email address current. One person or business per account. You may not resell access, copy the product data in bulk, or try to disrupt the service."],
  ["Plans and payment", "Paid plans renew monthly until you cancel. You can cancel at any time under Settings, Manage billing, and keep access until the end of the period you paid for. Payments are handled by Stripe."],
  ["Affiliate links", "Some links to Amazon may be affiliate links. We may earn a commission when you buy through them, at no extra cost to you. This never changes a product's verdict."],
  ["Availability", "We work to keep Scoute running and accurate but can't promise it will always be available or free of errors. To the extent the law allows, our liability is limited to what you paid in the last three months."],
  ["Ending the agreement", "You can delete your account in Settings at any time. We may suspend accounts that break these terms."],
];

export default function Terms() {
  return <LegalPage title="Terms of service" updated="December 26, 2026" sections={SECTIONS} />;
}
