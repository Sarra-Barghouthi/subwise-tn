# Pricing data and methodology

Collected and checked on **1 January 2027**. File: `data/seed_data.json`. Summary: **21 plans: 7 verified, 11 to verify, 3 unknown**; 2 telco bundles.

## Rules
1. A price is stored in the seller's currency for one billing period, never converted by hand.
2. `verified` = read on the seller's own page (the provider for `official`, the reseller or operator page otherwise). `to_verify` = read on a secondary source or only in a search result. `to_fill` = not found: the price is `null`, never guessed.
3. Every plan keeps its `source_url`, `verified_on` date and, when sources disagree, a `notes` line.
4. Reseller and telco prices are distinct plans with their own channel; they are never presented as official prices.
5. Prices change: users report changes (`POST /reports`), an admin approves them, and every change is kept in `price_history`.

## Normalisation (app/services/pricing.py, Decimal arithmetic)
- `price_tnd = price × reference rate` (Banque Centrale de Tunisie via Frankfurter; fallback open.er-api.com; static table as last resort)
- `fx_fee_tnd = 3% × price_tnd` only for a foreign-currency price paid by card on the official site (estimate, configurable `FX_FEE_RATE`)
- `true_monthly_tnd = (price_tnd + fx_fee_tnd) / period_months`; `per_seat_monthly_tnd = true_monthly_tnd / seats`
- `uses_cti = currency ≠ TND and channel = official`; yearly CTI use = Σ 12 × true monthly of the user's card-paid subscriptions, compared with the 1,000 TND allowance ([idaraty.tn](https://idaraty.tn/public/index.php/fr/procedures/obtenir-la-carte-technologique-internationale-la-poste-personne-physique))

A reference rate is not the rate a bank applies, and the 3% fee is not an official bank charge: both are stated in the API responses (`/rates` disclaimer, `fee_is_estimate`).

## Dataset
| Service | Plan | Channel | Price | Period | Status | Source | Notes |
|---|---|---|---|---|---|---|---|
| Spotify Premium | Premium Individual | official | 12.50 TND | 1 mo | verified | [link](https://www.spotify.com/tn/premium/) | Billed in TND by Spotify |
| Spotify Premium | Premium Duo | official | 16.50 TND | 1 mo | verified | [link](https://www.spotify.com/tn/premium/) |  |
| Spotify Premium | Premium Family | official | 19.90 TND | 1 mo | verified | [link](https://www.spotify.com/tn/premium/) |  |
| Spotify Premium | Premium Student | official | 6.50 TND | 1 mo | verified | [link](https://www.spotify.com/tn-ar/student/) | Student page; requires an accredited higher-education institution |
| Netflix | Basic | official | 3.99 USD | 1 mo | verified | [link](https://www.netflix.com/tn-en/) | Official Tunisia page: plans from USD 3.99 to USD 9.99 per month |
| Netflix | Standard | official | 7.99 USD | 1 mo | to_verify | [link](https://worldpriceindex.org/subscriptions/netflix/tunisia) | Within the official range; exact plan price from a tracker that reads help.netflix.com |
| Netflix | Premium | official | 9.99 USD | 1 mo | verified | [link](https://www.netflix.com/tn-en/) | Top of the official range (USD 9.99) |
| Netflix | Essentiel 1 month (reseller) | reseller | 18.00 TND | 1 mo | to_verify | [link](https://netflixtunisie.com.tn/erreurs-paiement-netflix-tunisie-2025) | Reseller page read through a search snippet; the reseller's pages disagree over time |
| Netflix | Standard 12 months (reseller) | reseller | 420.00 TND | 12 mo | to_verify | [link](https://netflixtunisie.com.tn/netflix-tunisia-price-2025/) | Reseller page read through a search snippet |
| Netflix | Premium 12 months (reseller) | reseller | 520.00 TND | 12 mo | to_verify | [link](https://netflixtunisie.com.tn/netflix-tunisia-price-2025/) | Reseller page read through a search snippet |
| Shahid VIP | VIP monthly | official | 11.49 USD | 1 mo | to_verify | [link](https://shahid.mbc.net/en/hub/promo/SHAHID_VIP_GEA) | Official Shahid page, but the region it applies to is not confirmed as Tunisia |
| Shahid VIP | VIP 1 month (reseller) | reseller | 25.00 TND | 1 mo | to_verify | [link](https://amazing.tn/en/p/shahid-vip-mbc) | Reseller listing seen in a search result, paid with D17 / e-DINAR |
| Shahid VIP | VIP 12 months (reseller) | reseller | 99.00 TND | 12 mo | to_verify | [link](https://barka.tn/marketplace/explore/vip-abonnement-mois) | Marketplace listing (promotional price, regular 119 TND) |
| YouTube Premium | Individual | official | 15.99 TND | 1 mo | to_verify | [link](https://ibrahimkamara.com/blog/youtube-premium-prix-avantages-alternatives) | Secondary source; youtube.com/premium shows the price only when signed in from Tunisia |
| YouTube Premium | Family | official | 23.99 TND | 1 mo | to_verify | [link](https://ibrahimkamara.com/blog/youtube-premium-prix-avantages-alternatives) | Secondary source |
| YouTube Premium | Student | official | — | 1 mo | to_fill | [link](https://www.youtube.com/premium/student) | Availability of the student plan in Tunisia not confirmed |
| YouTube Premium | Family 12 months (reseller) | reseller | 115.00 TND | 12 mo | to_verify | [link](https://barka.tn/marketplace/tunisie/youtube-premium/678238cfc8d655e24da6de2e/youtube-premium-family-12-mois/678238cfc8d655e24da6de2e_67ae110658837111ddd05912) | Marketplace listing |
| Anghami Plus | Plus monthly (Ooredoo billing) | telco | 12.00 TND | 1 mo | to_verify | [link](https://support.anghami.com/hc/en-us/articles/360019192419-Subscribe-to-Anghami-via-Ooredoo-Tunisia) | Anghami support page says 12 TND; ooredoo.tn says 10 TND: sources conflict |
| Anghami Plus | Plus monthly (card) | official | — | 1 mo | to_fill | [link](https://www.anghami.com) | Card price for Tunisia not published without an account |
| OSN+ | OSN+ monthly | official | — | 1 mo | to_fill | [link](https://osnplus.com) | Price for Tunisia not found |
| ChatGPT Plus | Plus | official | 20.00 USD | 1 mo | verified | [link](https://help.openai.com/en/articles/6950777-what-is-chatgpt-plus) | OpenAI help centre: USD 20/month, billed monthly |

## Bundles
| Operator | Offer | Price | Includes | Status | Source |
|---|---|---|---|---|---|
| Ooredoo | Shahry 55 DT (postpaid 5G) | 55.0 TND | shahid | to_verify | [link](https://www.webdo.tn/fr/actualite/national/ooredoo-lance-shahry-une-nouvelle-offre-postpayee-5g-pensee-pour-lete/379260/) |
| Orange | Shahid VIP Mobile | — | shahid | to_fill | [link](https://www.orange.tn) |

## Known gaps
- YouTube Premium prices are shown only to signed-in users in Tunisia; the 15.99 / 23.99 TND values come from a secondary source.
- Anghami via Ooredoo: Anghami's support page says 12 TND/month, ooredoo.tn says 10 TND; stored as 12 TND with a note.
- Shahid VIP: the official USD 11.49 page does not confirm it applies to Tunisia.
- OSN+, Anghami (card) and YouTube Student: no price found.
- Orange's weekly Anghami offer (2.5 TND/week) is not stored because plans are modelled in whole months.
