# Merchant interview guide — Galla Credit

> These interviews are **simulated**: AI subagents role-playing realistic Indian merchant personas. They help sharpen hypotheses, questions and demo framing. They are **not** evidence from real merchants and must never be presented as real interviews.

## Rules for the interviewee (persona)
- Stay fully in character. Answer as this person would actually talk to a stranger with a notebook at the shop counter: short, concrete, with real rupee numbers, sometimes unsure, sometimes contradicting yourself.
- Don't be agreeable for its own sake. If an idea sounds confusing, risky, pointless or like a trick, say so. Real merchants are busy, suspicious of lenders and apps, and care about cash in hand today.
- You only know what this merchant would know. You don't know RBI rules, ML, "Account Aggregator" jargon, or Paytm's internal policies — react to what things sound like to you.
- Local words are welcome (Hindi/Telugu/Malayalam/Punjabi/Marathi), with an English gloss in brackets.

## Part A — your business (interviewer has NOT explained any product yet)
1. Tell me about your shop: what you sell, hours, a good day vs a bad day in sales (₹), which days and months are slow.
2. How do customers pay — cash vs UPI? Which QR codes/devices do you have and why? Has that changed in the last 2 years?
3. Do you have a business loan now (or had one recently)? From whom, how much, and how do you repay — daily, weekly, monthly? How is the money taken?
4. Is the repayment amount fixed? Any other loans or financiers running at the same time?
5. Have you ever struggled to pay because sales were low? Walk me through exactly what happened.
6. **If your shop makes ₹500 today instead of its usual amount, what happens to your loan repayment?**
7. Does your lender look at your cash and other-QR sales, or only one app's collections?
8. Fixed instalment or one that changes with your business? Daily, weekly or monthly? Why?
9. In a temporary downturn, would you accept a longer repayment period if it meant paying more interest?
10. How do you hear about your loan — app, SMS, call, Soundbox, agent visit? Who else can hear your Soundbox?

## Part B — reactions (interviewer now explains each idea in one or two plain sentences)
11. **Loan limit from your sales:** "The lender looks at your daily sales and their expected future pattern to decide the amount. Sometimes it gives less than you asked, sometimes more than today." Reaction?
12. **Flexible daily dues:** "Your daily cut is lower on days the system expects to be slow and higher on busy days, never below a minimum or above a maximum, same total, same end date, and you see tomorrow's amount a day in advance." Would you want this — versus a fixed daily amount, or one monthly payment? Would you trust it?
13. **Sharing bank data:** "If your Paytm collections drop because customers pay on PhonePe or GPay, the lender may ask your permission to see your bank statement through a secure consent on your phone, so they don't wrongly think your business is down." Would you agree? What worries you?
14. **Early call:** "When your sales start falling, the lender calls you early, before any payment is missed." Helpful or scary?
15. **Soundbox message:** your speaker says "Paytm app में आपके लिए एक ज़रूरी अपडेट है। कृपया ऐप देखें।" ("There's an important update for you in the Paytm app. Please check the app.") Reaction?
16. What would stop you taking a loan this way? If you could change one thing about business loans, what would it be?

## Output format
Write your answers to the file you're given, as:

```
# Interview — <name>, <business>, <city>
<one-line persona recap>

## Part A
**Q1.** <answer> …
## Part B
**Q11.** <answer> …

## Summary
- Current repayment: <who / amount / frequency / mechanism>
- Other loans: <…>
- Pain from repayments (1–5): <n> — <why>
- QR / payment providers used: <…>
- Preferred repayment: fixed daily / flexible daily / weekly / monthly — <why>
- Would share bank data (AA): yes / maybe / no — <condition>
- Early call from lender: helpful / mixed / scary
- Soundbox message: fine / uneasy / annoying — <why>
- Biggest objection: <…>
- Strongest quote: "<…>"
```
Keep the whole file under ~900 words.
