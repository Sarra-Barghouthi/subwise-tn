# Existing APIs and services: landscape and reuse decisions

Checked on 1 January 2027. Rule applied: **reuse an existing API when it exists and its licence allows it; build only the Tunisia-specific data and logic that no API provides.**

| Solution | What it provides | API? | Access | Coverage | Licence / attribution | SubWise decision |
|---|---|---|---|---|---|---|
| [TMDB](https://www.themoviedb.org/) | Movie/series metadata; `watch/providers` per country (data by JustWatch) | Yes, REST | Free key, personal / non-commercial plan | Region TN supported | Attribution to TMDB and JustWatch | **Used** (`/watch`) |
| [JustWatch Partner API](https://apis.justwatch.com/docs/api) | Availability and offers per country | Yes | Contract only (partner token) | 100+ countries | Partner terms | Not accessible; reached indirectly via TMDB |
| [Watchmode](https://api.watchmode.com/) | Availability, 436 services, 54 countries | Yes, REST | Free 2,500 credits/month; paid from $349/month | Tunisia not confirmed | Terms on site | Possible alternative to TMDB |
| [Streaming Availability (Movie of the Night)](https://github.com/movieofthenight/streaming-availability-api) | Availability and deep links, ~60 countries | Yes, via RapidAPI | Freemium | Tunisia not confirmed | Terms in repo | Not needed |
| [Aristocles Subscription Pricing API](https://dev.to/john_yesh38/i-built-a-subscription-pricing-api-because-every-ai-agent-gives-you-wrong-prices-for-netflix-517j) | Subscription prices for 75+ services | Yes | Paid key | 6 countries (AU, US, UK, NZ, CA, IN) | Commercial | Benchmark only: same idea, other markets, no payment channels |
| Price-by-country sites (NetflixIndex, World Price Index, Subscription Land) | Netflix and other prices per country | No public API found | Websites | Include Tunisia for some services | Website terms | Secondary sources for `to_verify` prices |
| [Frankfurter](https://frankfurter.dev/providers/bct/) | Exchange rates; provider **BCT** = Banque Centrale de Tunisie reference rates since 2004 | Yes, REST | Free, no key, open source | TND | Free | **Used** (primary rate source) |
| open.er-api.com (ExchangeRate-API) | Daily rates incl. TND | Yes, REST | Free, no key | 160+ currencies | Attribution requested | **Used** (fallback) |
| Banque Centrale de Tunisie website | Daily reference rates | No documented public API found | Website | TND | Public | Reused through Frankfurter |
| Bank card fees | Conditions per bank | No API | Bank documents | — | — | Modelled as a configurable estimate |
| [Flouci](https://docs.flouci.com/) | Payment facilitator licensed by the BCT: wallet, bank card, post-office card | Yes | Registered businesses | TND | Merchant contract | Future: local payment, out of scope |
| Konnect | Tunisian payment gateway licensed by the BCT ([Wamda](https://www.wamda.com/index.php/2024/12/tunisia-konnect-secures-undisclosed-funding-renew-capital)) | Yes | Merchants | TND (EUR, USD) | Merchant contract | Future, out of scope |
| Ooredoo, Orange, Tunisie Telecom | Bundles and carrier billing (Shahid, Anghami) | No public offers API found | Websites, press | Tunisia | — | Collected manually (`channel: telco`) |
| Local resellers (netflixtunisie.com.tn, barka.tn, amazing.tn…) | TND prices for foreign services | No API | Websites | Tunisia | — | Collected manually (`channel: reseller`) |
| [FlixPatrol](https://flixpatrol.com/streaming-services/subscribers/tunisia/) | Subscriber estimates by country | Premium data | Paid | Tunisia | — | Market figures in the report only |

## The gap SubWise fills
Existing APIs answer **what is available** (TMDB, Watchmode) and **what a currency is worth** (Frankfurter, open.er-api). No API found answers **what a subscription costs a person in Tunisia, per payment channel, including the card fee and the CTI allowance**. SubWise is the integration layer that combines the first two with its own dataset and rules. It does not claim to be the first service of its kind; it claims a specific, documented combination for one market.
