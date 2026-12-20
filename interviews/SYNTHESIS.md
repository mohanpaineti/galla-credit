# Merchant persona interviews — synthesis

> **Simulated research.** 8 AI subagents role-played realistic Indian merchant personas, using [GUIDE.md](GUIDE.md). The interviews sharpen hypotheses, product rules and the demo story. They are **not evidence from real merchants**. On a slide, label them "simulated merchant personas (AI role-play)" and never present the counts as survey results.

## Personas
| # | Merchant | City | Business type | Current repayment | Pain 1–5 | Prefers | Would share bank data (AA) |
|---|---|---|---|---|---|---|---|
| 1 | [Srinivas, kirana](01_srinivas_kirana_hyderabad.md) | Hyderabad | steady, PhonePe ~half of UPI | Paytm loan, ₹520/day from settlement | 2 | fixed now; flex daily if notified a day ahead, written, min/max | maybe |
| 2 | [Fatima, tea stall](02_fatima_teastall_hyderabad.md) | Hyderabad | cash-heavy, rain/Ramzan swings | local financier ₹300/day, cash | 4 | flex daily (weekly OK) if total is fixed upfront | maybe |
| 3 | [Rajesh, saree shop](03_rajesh_clothing_jaipur.md) | Jaipur | extreme seasonality | Paytm loan ~₹1,000/day + bank CC | 4 | monthly with seasonal shape | maybe |
| 4 | [Anil, mobile shop](04_anil_mobileshop_lucknow.md) | Lucknow | thin margin, 3 stacked loans, moved customers to PhonePe | ₹1,750/day across 3 lenders | 5 | flex daily with notice + cap | maybe |
| 5 | [Lakshmi, bakery](05_lakshmi_bakery_kochi.md) | Kochi | Onam/Christmas peaks, monsoon | gold loan + SHG, monthly | 2 | monthly | no (maybe) |
| 6 | [Gurpreet, dhaba](06_gurpreet_dhaba_ludhiana.md) | Ludhiana | steady, repeat Paytm borrower | Paytm loan #2, daily from settlement | 1 | fixed daily | no |
| 7 | [Sunita, salon](07_sunita_salon_pune.md) | Pune | over-indebted, lumpy | NBFC ₹18,000/month + card + relative | 5 | monthly, lower in slow months | maybe |
| 8 | [Irfan, hardware](08_irfan_hardware_bhopal.md) | Bhopal | big NEFT receivables, small QR | Paytm loan daily + bank CC | 3 | monthly; flex daily if formula visible | maybe |

## What the personas said (8 of 8 unless stated)

1. **"The lender only sees one app" is the loudest pain (5/8).** Rajesh: "My business isn't down — only Paytm's share is." Irfan's big money arrives by NEFT, so the daily cut takes most of his small QR money. Anil: "Sirf ek app ki sales dekh ke mat kato, poori dukaan ko dekho." ("Don't cut based on one app's sales, look at the whole shop.")
2. **Nobody knows what happens on a short day (4/8 unsure).** Asked "if you make ₹500 today?", Srinivas said "Nobody told me", Gurpreet "pakka nahi pata" ("not sure"), Irfan "I don't know exactly". The repayment rule itself isn't understood.
3. **Pain sits with seasonal, lumpy and over-borrowed merchants, not steady ones.** Pain was 4–5 for Fatima, Rajesh, Anil and Sunita, and 1–2 for Gurpreet, Srinivas and Lakshmi. Gurpreet: "I don't even feel it."
4. **Frequency preference splits roughly in half.**
   - Flexible daily (some conditionally): Fatima, Anil, Srinivas.
   - Monthly, or monthly with a seasonal shape: Rajesh, Lakshmi, Sunita, Irfan.
   - Fixed daily: Gurpreet.

   Lumpy, high-ticket or receivable-heavy businesses want monthly. Small cash-flow shops accept daily if it bends.
5. **Seasonal shape matters more than day-to-day wiggle.** Rajesh, Irfan, Sunita and Lakshmi want dues to know that July is dead and Diwali is huge — and to see that schedule in advance.
6. **Trust conditions are the same for everyone:**
   - the total fixed and shown at the start;
   - tomorrow's amount a day ahead, in writing;
   - a visible minimum and maximum;
   - no hidden charges.

   Gurpreet: "Aaj kam, kal zyada… mujhe shak hai, kahin total na badha dein." ("Less today, more tomorrow… I suspect they'll raise the total.") Fatima: "Tell me the total rupees at the start, no surprises."
7. **Bounces and collection calls cause shame.** Rajesh had bounce charges and many calls in front of staff. Sunita fears the 5th of every month. Fatima's financier is rude in front of customers. Anil's AutoPay bounces.
8. **Every persona disliked the Soundbox loan message (8/8 annoying or uneasy).** Even the neutral "important update" line makes customers and staff think the merchant is in trouble. All prefer SMS or the app.
9. **Early lender calls get a mixed reaction (7 mixed, 1 scary).** A call is welcome only if it's private, helpful and offers an adjustment. A recovery tone, or a call in front of customers, is feared. Most want an SMS or app message first.
10. **Willingness to share bank data is conditional (6 maybe, 2 no).** Conditions:
    - one-time and time-limited;
    - sales credits only, not all spending;
    - revocable;
    - inside the Paytm app;
    - a family member can help;
    - never used to cut other limits or to penalise.

    Fears are OTP fraud, relatives seeing, and (Anil) being punished for moving customers to PhonePe.
11. **Over-borrowed merchants want more money, not less.** Anil wants one big loan to close all three. Sunita: "Who is a machine to say my business is small?" A decline without explanation will feel like an insult.
12. **The diversion behaviour is real in this cast.** Anil moved customers to PhonePe so the Paytm deduction wouldn't eat the day's cash. That's the stress-driven channel shift already modelled in §2.6 of the plan.

## Product decisions taken from this
| # | Decision | Driven by |
|---|---|---|
| D1 | **Drop loan messages on the Soundbox entirely.** Merchant communication goes only through private channels (in-app card + SMS/WhatsApp mock). | 8/8 disliked the speaker |
| D2 | **"Same total, guaranteed."** Interest follows the contract's reference schedule. Flex changes *when* you pay, not *how much*. The KFS shows one total repayable. The lender's small carry cost of bounded deferral is measured in the backtest. | trust condition #6, Gurpreet's suspicion |
| D3 | **Explain the shortfall rule in plain words** on the merchant card. Example: "If today's Paytm money is less than today's due, we take what's there; the rest is collected from your bank tomorrow; no penalty for the first X days." | 4/8 didn't know |
| D4 | **Sweep cap:** never take more than 50% of a day's Paytm settlement. The rest comes by AutoPay from the bank account, where NEFT and other-UPI money lands. | Irfan, Anil |
| D5 | **Seasonal schedule view:** the merchant sees the next 3 months of expected dues by week (low in monsoon, higher before Diwali), plus tomorrow's exact amount. | Rajesh, Irfan, Lakshmi, Sunita |
| D6 | **Flex is opt-in; frequency is a choice.** Fixed daily stays the default for steady merchants. Offer flexible daily or a **seasonal monthly** plan, both using the same rule (monthly = sum of the flex daily dues for that month, collected once). | split preference; Gurpreet |
| D7 | **Target segment for the pitch:** seasonal, volatile and multi-channel merchants — where pain is 4–5. Not "all merchants". | pain distribution |
| D8 | **AA consent design:** optional, one-time, purpose-limited (sales credits only), revocable, in the Paytm app, with a plain-language screen. Copy says "never used to penalise you". Declining consent keeps the signal "unverified", never "bad". | condition list #10, Anil's fear |
| D9 | **Outreach is private and helpful.** An app/SMS message comes first, offering options. A lender call happens only by appointment, from a script that opens with help, never in front of customers. | #9 |
| D10 | **Explainable decline or reduction for the merchant:** plain reasons (e.g. "your daily loan payments already take ₹1,750 of about ₹9,000 sales"), what they *can* get, when to reapply, and human review on request. Consolidation is a lender decision outside Galla. | Anil, Sunita |
| D11 | **New KPIs:** bounces and bounce charges avoided; collection calls avoided. | #7 |

## Open questions (real-world validation still needed)
- Is the monthly preference real for Paytm's own merchant base, or an artefact of the personas we chose?
- Would merchants actually opt in to flex, or stay with fixed out of suspicion (Gurpreet)?
- Does the lender accept "same total" (it absorbs the time value of deferral)? This needs lender economics.
