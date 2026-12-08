*Lee Jerusalmy*

# Goals documentation: 2026-08-19 vs 2026-10-02

This is the working record. It is not the Slack page. The group canvas is the tables only, after the numbers are approved and the layout is designed. Nothing here has been posted.

## Formulas

- Adjusted goal = raw goal × (1 − organic). Raw goal = day dollars / day-120 dollars.
- Goal changed uses the day among 7, 30, and 60 with the largest move. Under 2 points is Barely changed. 2 to 5 is Slightly decreased or Slightly increased. 5 to 10 is Decreased or Increased. 10 or more is Much decreased or Much increased. Increased means a larger share of the day-120 dollars has arrived by that day.
- Spend room holds deposits fixed. It is the previous goal divided by the new goal, minus one, on that same day. A lower goal allows more spend.
- Organic effect = raw before × (organic before − organic after). Shape effect = (raw after − raw before) × (1 − organic after). The Excel check is `audit.xlsx`, sheet `bridge_h120`.
- Day 1 is pooled dollars divided by pooled users. Later days compound that anchor by the growth steps. A patch multiple is dollars at the end of the patch divided by dollars at the start.
- On Web, CPA is first deposits divided by registrations. Verified registrations are not the denominator. App and Affiliate CPA in this file is spend per registered user.

## Files in this folder

- `audit.xlsx` — the checkable calculations.
- `sql_scale.sql`, `sql_mix.sql`, `sql_sources.sql`, `sql_campaigns.sql`, `sql_affids.sql`, `sql_deals.sql`, `sql_app_duplicates.sql`, `sql_studio_2026-09-07.sql` — the queries behind the notes.
- `liveops.json` — the Labor Day row that was read.
- `canvas_brief.md` — the table draft for the later Slack canvas.
- Google Doc, same notes: https://docs.google.com/document/d/1XJmYkn7C2Y6tUUokeNXJuqD6HGu0xwY-6XRGTpdGT58/edit

## Cohorts

A cohort is the users acquired on one cost date. Each patch uses the cost dates that were old enough for that patch when the run was built. Day 1 and day 120 are different users. The first run is as of 19 Aug 2026. The second is as of 2 Oct 2026.

| Patch | 19 Aug run | 2 Oct run |
|---|---|---|
| Days 1–7, including day 1 | 9 Jul – 12 Aug | 22 Aug – 25 Sep |
| Days 7–14 | 2 Jul – 5 Aug | 15 Aug – 18 Sep |
| Days 14–30 | 16 Jun – 20 Jul | 30 Jul – 2 Sep |
| Days 30–60 | 17 May – 20 Jun | 30 Jun – 3 Aug |
| Days 60–90 | 17 Apr – 21 May | 31 May – 4 Jul |
| Days 90–120, including day 120 | 18 Mar – 21 Apr | 1 May – 4 Jun |

About 30 cost dates are kept in each window. LoneStar App counts only from 5 Aug. In the 19 Aug run, days 1–7 keep 7 cost dates and days 7–14 keep the single date 5 Aug. Later LoneStar App days are borrowed from RealPrize App.

## RealPrize

| Population | Goal changed | Spend room | Reason |
|---|---|---|---|
| Web | Barely changed | Spend +3.3% | • Day-1 goal: 8.7% → 7.4%<br>• Day 1: $7 → $3<br>• Day 120: $38 → $19<br>• Organic still about 53%<br>• Day 1 and day 120 both fell by about half, so 8.7% stayed close to 7.4%<br>• Day 1 to day 7 grew faster: 1.93x → 2.19x |
| App | Slightly decreased | Spend +7.7% | • Users grew their deposits more slowly<br>• Fewer organic users, which raises the goal<br>• Day 30 to day 60 grew slower: 1.42x → 1.25x |
| Affiliate | Barely changed | Spend −6.0% | • Day-1 goal: 9.8% → 10.2%<br>• Day 1: $7 → $8<br>• Day 120: $33 → $38<br>• Organic still about 53%<br>• Day 1 and day 120 both rose a little, so 9.8% stayed close to 10.2% |
| Blended | Decreased | Spend +11.5% | • Users grew their deposits more slowly |

## LoneStar

| Population | Goal changed | Spend room | Reason |
|---|---|---|---|
| Web | Much decreased | Spend +40.5% | • More organic users, which lowers the goal<br>• Users grew their deposits more slowly<br>• Day 1 to day 7 grew faster: 2.28x → 2.78x<br>• Day 7 to day 14 grew faster: 1.36x → 1.55x |
| App | Increased | Spend −27.5% | • Users grew their deposits faster<br>• Day 7 to day 14 grew slower: 2.01x → 1.34x<br>• Day 1 to day 7 grew slower: 2.91x → 2.49x |
| Affiliate | Much decreased | Spend +33.2% | • More organic users, which lowers the goal<br>• Users grew their deposits more slowly |
| Blended | Decreased | Spend +12.1% | • Users grew their deposits more slowly |

LoneStar App's early goal is measured. Later days borrow RealPrize App growth after day 14 in the August run and after day 30 in the October run.


## How to read each row

Goal changed is a scale for the goal percent on the day, among day 7, day 30, and day 60, that moved the most. Under 2 points is Barely changed. 2 to 5 is Slightly decreased or Slightly increased. 5 to 10 is Decreased or Increased. 10 or more is Much decreased or Much increased. Increased means a larger share of the day-120 dollars has arrived by that day. On Web, CPA is first deposits divided by registrations. Verified registrations are not the denominator. First-week dollars are deposits in the 7 days after signup, per registration.

### RealPrize Web — Barely changed

Day 60 went from 37.6% to 36.4%.

Day 1: $7 → $3
- This is dollars deposited on the signup day, per registered user.
- Almost all Web spend is affid 5048. On RealPrize that affid is Facebook web. On LoneStar the same number is Snapchat web.
- Facebook web was 87% of Web spend, then 94%.
- Cohort spend rose, $635k → $804k. Facebook web itself rose, $555k → $752k.
- Facebook web registered 4,469 users, then 8,611. First deposits were 1,443, then 1,200. FTDs per registration fell from 32% to 14%.
- Four new Facebook registration tests were not in the August window: rp_fb_web_us_270826_reg_cw7_test_lp1, lp2, lp3, and rp_fb_web_us_010926_reg_cw7_test_original_lp4.
- Together they registered 4,332 users, half of Facebook web, on about $53k. First deposits were 105, which is 2%. Only 15 deposited on the signup day. In the first week, 31 deposited, $970 in total.
- The other Facebook campaigns stayed near the old level. Their first week was about $19 per registration, close to the earlier $20. Their signup day fell from about $9 to $7.
- Without those four tests, Web signup-day dollars would be about $5.50 instead of $3. The rest of the drop, from $7 to $5.50, is the older Facebook purchase and FTD campaigns depositing a bit less often.
- Taboola, affid 4971, stayed a small share and was already depositing on about 3% of signup days. It is not this drop.
- On the signup day overall, 13% of Web registrations deposited, then 6%. The deposit stayed about $55, then $50.
- Day 120 on this curve is that signup-day level carried forward by the growth steps. The signup day fell by about half, and the steps did not change enough to offset it, so day 120 fell by about half too.

Day 120: $38 → $19
- On this curve, day 120 is the signup-day dollars carried forward by the later growth steps.
- The signup day fell by about half, so day 120 fell by about half too, $38 → $19.
- Organic stayed about 53%.
- The day-1 goal divides signup-day dollars by day-120 dollars. $7 out of $38 is close to $3 out of $19, so the goal stayed close, 8.7% → 7.4%.

Day 1 to day 7 grew faster: 1.93x → 2.19x
- This multiple is day-7 dollars divided by day-1 dollars.
- Day 1 fell from $7 to $3, about 56%. Day 7 fell from $14 to $7, about 50%.
- Day 7 fell by less, so $7 / $3 is a bigger multiple than $14 / $7. Players still deposit less on both days.
- The four registration tests have almost no dollars, so they do not make this multiple faster.
- The faster multiple is the other Facebook web campaigns. Their signup-day dollars fell about 24%. Their day-7 dollars fell about 10%.
- Labor Day, 7 Sep, sits in the first week only for registrations from 1 Sep to 7 Sep. Those users grew 2.74x, and the rest of the window grew 2.56x. Studio revenue that day was +1%. The product day is not this change.

### RealPrize App — Slightly decreased

Day 60 went from 54.5% to 50.6%. About 4 points.

Day 1: $5 → $7
- Dollars per user on the first day rose.
- Spend rose $2.1m → $2.6m. Users fell 24,860 → 22,053. CPA rose $83 → $117.
- Facebook Ads is still about a third of App spend, 33% then 31%. Its first-week dollars stayed about $19 → $21.
- The day-1 goal barely moved, 7.8% → 8.2%, because day 120 rose too.

Day 60: $38 → $46. Day 120: $50 → $70
- Day 60 dollars rose. Day 120 dollars rose more, about 20% versus 41%.
- A smaller share of the day-120 dollars had arrived by day 60, 76.3% → 64.8% before organic.
- Organic fell 28.5% → 22%, which raises the goal, and not enough to offset that.
- The adjusted goal went 54.5% → 50.6%.

Day 30 to day 60 grew slower: 1.42x → 1.25x
- Day 30 rose $27 → $36, about 36%.
- Day 60 rose $38 → $46, about 20%.
- This multiple is day-60 dollars divided by day-30 dollars. Day 60 rose by less than day 30, so 1.25x is smaller than 1.42x. Players still deposit more on both days.
- Facebook Ads stayed at 1.45x, then 1.46x. It is not the slower patch.
- Organic users in this window fell from 2,979 to 1,433, and their multiple fell from 1.50x to 1.12x.
- Liftoff fell from 1.69x to 1.29x while its users rose from 1,467 to 3,082.
- Labor Day sits inside days 30–60 for most of the later cohort. Studio revenue that day was +1%. That is too small to explain the slower patch.

### RealPrize Affiliate — Barely changed

Day 30 went from 26.6% to 28.3%. Under 2 points.

Day 1: $7 → $8
- Spend rose $643k → $764k. Users rose 18,664 → 21,373. CPA stayed about $34 → $36.
- The largest affiliate is growthleads, affid 582, about 25% then 24% of spend.
- The day-1 goal went 9.8% → 10.2%.

Day 120: $33 → $38
- Organic stayed about 53%.
- The day-1 goal divides signup-day dollars by day-120 dollars. Both rose a little, so 9.8% stayed close to 10.2%.
- No patch moved by 10% or more, so there is no patch to tie to a product day. growthleads stayed about a quarter of spend.

No patch grew 10% faster or slower.

### RealPrize Blended — Decreased

Day 60 went from 68.1% to 61.1%. About 7 points.

Day 1: $7 → $9
- Blended has no organic haircut. The goal percent is the pace only.
- Spend rose $3.3m → $4.2m. Users rose 69,226 → 72,930. CPA rose $48 → $57.
- The mix barely moved. App stayed about 62% of spend.

Day 60: $49 → $57. Day 120: $73 → $94
- Day 60 dollars rose about 16%. Day 120 dollars rose about 29%.
- Day 120 rose more, so the share that had arrived by day 60 fell, 68.1% → 61.1%.
- No patch moved by 10% or more. The slower day-60 share follows App, which is about 62% of spend.

### LoneStar Web — Much decreased

Day 60 went from 46.1% to 32.8%. About 13 points.

Day 1: $8 → $7
- Spend rose $2.3m → $2.9m. Users rose 17,905 → 20,895. CPA stayed about $130 → $137.
- Most of this spend is Facebook web, affid 7253, 72% then 74%. Its spend rose $1.7m → $2.1m. Users rose 12,029 → 15,512. CPA stayed about $139 → $136. First-week dollars rose $20 → $26.
- Snapchat web, affid 5048, is the rest, 27% then 24%. Its CPA rose $130 → $188. Users fell 4,762 → 3,690.
- Organic, shared with Affiliate, rose 33% → 45%. That lowers the goal.

Day 60: $58 → $74. Day 120: $85 → $123
- Day 60 dollars rose about 26%. Day 120 dollars rose about 45%.
- Day 120 rose more, and organic rose, so the adjusted goal fell 46.1% → 32.8%.
- At day 120 the raw goal is 100%, so the adjusted goal is 1 minus organic: 66.7% → 54.8%.

Day 1 to day 7 grew faster: 2.28x → 2.78x
- Day 1 dollars fell a little, $8 → $7.
- Day 7 dollars rose, $18 → $21.
- This multiple is day-7 dollars divided by day-1 dollars. Day 7 rose while day 1 fell, so the multiple went from 2.28x to 2.78x.
- Facebook web, affid 7253, went from 2.63x to 3.15x on raw deposits. Its day-7 dollars rose more than its day-1 dollars.
- Snapchat web, affid 5048, went from 2.47x to 3.13x. Its day 1 fell, and day 7 fell by less.
- Registrations that had Labor Day in the first week grew 3.20x. The rest grew 3.13x. Studio revenue that day fell 53% for all players. The new-user patch did not slow, so the product day is not this change.

Day 7 to day 14 grew faster: 1.36x → 1.55x
- Day 7 rose about 13%, $18 → $21.
- Day 14 rose about 29%, $25 → $32.
- This multiple is day-14 dollars divided by day-7 dollars. Day 14 rose by more than day 7, so the multiple went from 1.36x to 1.55x.
- Facebook web went from 1.56x to 1.64x. Snapchat web went from 1.58x to 1.67x. Both moved a little. Not one campaign.
- Labor Day covers about a week of the acquisition dates inside this patch. That is too small a share to explain the faster curve.

### LoneStar App — Increased

Day 7 went from 18.2% to 25.1%. About 7 points. Later days are extrapolated. Day 7 is before both splices, so this read is measured.

Day 1: $4 → $6
- Spend jumped $282k → $3.1m. Users rose 8,020 → 33,516. CPA rose $35 → $92.
- TikTok is new, 0% then 26% of App spend, about $793k, 4,270 users, CPA $186, first-week dollars $32.
- The day-1 goal rose 6.3% → 10.1%. App has no organic haircut.

Day 7: $11 → $16. Day 120 stayed about $63 → $64
- Day 7 dollars rose about 40%. The horizon dollars barely moved, and that horizon is extrapolated.
- A larger share had arrived by day 7: 18.2% → 25.1%. That is the increase.

Day 1 to day 7 grew slower: 2.91x → 2.49x
- Day 1 rose about 63%, $4 → $6.
- Day 7 rose about 40%, $11 → $16.
- This multiple is day-7 dollars divided by day-1 dollars. Day 7 rose by less than day 1, so 2.49x is smaller than 2.91x. Players still deposit more on both days.
- The August window is only 5–12 Aug, because App starts on 5 Aug. A few small sources had very high multiples on a small signup day.
- The October window adds TikTok at 2.86x and a much larger Applovin, also about 2.86x. The slower multiple is that wider mix, not one source collapsing.

Day 7 to day 14 grew slower: 2.01x → 1.34x
- Day 7 rose $11 → $16.
- Day 14 fell $23 → $22.
- This multiple is day-14 dollars divided by day-7 dollars. Day 14 fell while day 7 rose, so the multiple went from 2.01x to 1.34x.
- The August side of this patch is the single cost date 5 Aug. That 2.01x is a thin day, not a campaign change.
- In the October window the sources sit around 1.3x to 1.6x, including TikTok at 1.56x.
- Labor Day is one day inside part of this patch. Even with the studio drop that day, it is too small a share of the patch to explain 2.01x to 1.34x.

### LoneStar Affiliate — Much decreased

Day 30 went from 42.1% to 31.6%. About 10 points.

Day 1: $5.0 → $5.3
- Spend fell $2.0m → $1.7m. Users fell 47,560 → 39,025. CPA stayed about $43 → $45.
- growthleads, affid 582, is still about a quarter of spend, 25% then 26%.
- clickout media, affid 4999, rose from 6% to 15% of spend, $116k → $253k.
- Organic, shared with Web, rose 33% → 45%. That lowers the goal.
- The day-1 goal fell 14.4% → 9.9%, mostly from that organic rise.

Day 30: $15 → $17. Day 120: $23 → $30
- Day 30 dollars rose about 17%. Day 120 dollars rose about 28%.
- Organic rose, so the adjusted goal fell 42.1% → 31.6%.
- At day 120 the adjusted goal is 1 minus organic: 66.7% → 54.8%.
- No patch moved by 10% or more, so there is no patch to tie to a product day. The decrease is the shared organic rate, the same 33% to 45% as Web.

### LoneStar Blended — Decreased

Day 60 went from 66.8% to 59.6%. About 7 points.

Day 1: $7 → $8
- Blended has no organic haircut.
- Spend rose $4.6m → $7.7m. Users rose 94,943 → 119,079. CPA rose $49 → $64.
- The mix moved. App went from 6% to 40% of spend. Affiliate went from 44% to 23%. Web went from 50% to 37%.

Day 60: $60 → $70. Day 120: $89 → $117
- Day 60 dollars rose about 17%. Day 120 dollars rose about 31%.
- Day 120 rose more, so the share by day 60 fell, 66.8% → 59.6%.
- App's later days borrow RealPrize App growth, and App is now a much larger share of this blend, so part of the day-60 dollars includes that method.
- No patch moved by 10% or more. The decrease is the mix: App went from 6% to 40% of spend, led by App TikTok (`tiktokglobal_int`). Web TikTok affids 4866 and 7127 are already excluded. It is not a product day.

## What else moved

| Brand | Population | Kind | What |
|---|---|---|---|
| RealPrize | Web | Winsor | 1->7 winsor 1.0% → 2.0%; 30->60 winsor 2.0% → 1.0% |
| RealPrize | Web | Source | affid 5048: CPA -30%; D7 ARPU -53% |
| RealPrize | Web | Campaign | rp_fb_web_us_180626_pur: ongoing, purchase, CPA +172%, D7 ARPU +22% |
| RealPrize | Web | Campaign | rp_fb_web_us_030626_ftd: ongoing, purchase, CPA +26% |
| RealPrize | Web | Campaign | rp_fb_web_us_22072026_roas_cw7: ongoing, purchase, CPA +166%, D7 ARPU +55% |
| RealPrize | App | Winsor | 1->7 winsor 0.0% → 0.5% |
| RealPrize | App | Source | Apple Search Ads / (blank agency): D7 ARPU -26% |
| RealPrize | App | Campaign | RP_ASA_iOS_US_030526_MAI_CW7_Discovery_MaxConv: ongoing, install, users +29% |
| RealPrize | App | Campaign | RP_ASA_iOS_US_250126_MAI_CW7_Brand: ongoing, install, users +52% |
| RealPrize | Affiliate | Source | affid 855: D7 ARPU +26% |
| RealPrize | Affiliate | Source | affid 239: CPA +27%; D7 ARPU +42% |
| RealPrize | Affiliate | Source | affid 582: D7 ARPU -21% |
| RealPrize | Affiliate | Deal | affid 239 deal changed (CPA): CPA base 0 → 5, unqual days 60 → 45 |
| RealPrize | Affiliate | Deal | affid 582 deal changed (FTD postback): unqual days 45 → 60 |
| RealPrize | Affiliate | Deal | affid 855 deal changed (CPA): CPA base 0 → 4, unqual days 50 → 35 |
| RealPrize | Holiday | Labor Day | 2026-09-07, after window only. Notes say Labor Day. Promo 1 is Advent Calendar Day 5, Labor Day Rewards. The sheet's revenue cell is 623k. |
| LoneStar | Web | Winsor | 30->60 winsor 0.0% → 0.5%; 7->14 winsor 0.5% → 0.0% |
| LoneStar | Web | Source | affid 5048: CPA +45% |
| LoneStar | Web | Source | affid 7253: D7 ARPU +28% |
| LoneStar | Web | Campaign | LS_Snap_Web_US_2062026_ROAS_Test: ongoing, purchase, D7 ARPU -59% |
| LoneStar | Web | Campaign | LS_FB_Web_US_100526_PUR_CWD1: ongoing, purchase, CPA +44%, D7 ARPU +202% |
| LoneStar | App | Source | tiktokglobal_int / (blank agency): new; spend share 0.0% → 25.8% |
| LoneStar | App | Source | Facebook Ads / (blank agency): spend share 19.7% → 5.6%; D7 ARPU -49% |
| LoneStar | App | Source | liftoff_int / (blank agency): CPA +206%; D7 ARPU -23% |
| LoneStar | App | Campaign | LS_Tiktok_iOS_US_03092026_ROAS: started, purchase |
| LoneStar | App | Campaign | LS_Applovin_iOS_US_220726_FTD: started, purchase, CPA +48% |
| LoneStar | App | Campaign | LoneStar Casino: started, unknown |
| LoneStar | Affiliate | Source | affid 4999: CPA +29% |
| LoneStar | Affiliate | Source | affid 62: D7 ARPU +37% |
| LoneStar | Affiliate | Deal | affid 62 deal changed (CPA): unqual days 50 → 45 |
| LoneStar | Affiliate | Deal | affid 582 deal changed (FTD postback): unqual days 35 → 70 |
| LoneStar | Affiliate | Deal | affid 855 deal changed (CPA): CPA base 3 → 0 |
| LoneStar | Blended | Mix | Affiliate 43.8% → 22.6%; App 6.1% → 40.1%; Web 50.1% → 37.3% |
| LoneStar | Web + Affiliate | Organic | Shared rate 33.3% → 45.2% |
| LoneStar | Holiday | Labor Day | 2026-09-07, after window only. Promo 1 is 3 Oaks. Theme, notes, and the revenue cell are blank. |

## Studio on the holiday

All players that day, versus the same weekday a week earlier. This is not the new-user cohort.

| Brand | Revenue | Largest move | Read |
|---|---|---|---|
| Realprize | $614k → $623k (+1%) | depositor rate +12% | Too small to explain the goals |
| Lonestar | $689k → $325k (-53%) | DAU -33% | Moved, and still is not the new-user goal |

