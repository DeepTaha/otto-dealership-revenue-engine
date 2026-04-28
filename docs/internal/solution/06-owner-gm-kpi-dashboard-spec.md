# S6. KPI Dashboard Specification — Owner / GM View (V1)

**Purpose:** Define the Key Performance Indicators the dealership owner / General Manager should see on their dashboard after the Customer Revenue Engine (AI voice/SMS + service/sales automation) is deployed. This document specifies scope, the full KPI catalogue, filter model, hero view, secondary tabs, data sources (with proxy rules), and open risks.

**Scope:** V1 only. Service Manager and Sales Manager operational dashboards are out of scope here and will be specified separately.

**Companion artefact:** `S6_dashboard_sketch.html` — a static visual mockup that implements the hero view and one secondary tab for design iteration.

---

## 1. V1 Scope Decisions

These are the fixed constraints the V1 dashboard is built under.

| Decision | Choice |
|---|---|
| **Primary audience** | Dealership Owner / General Manager. |
| **Attribution rule** | AI is credited when AI makes first contact during after-hours or overflow (i.e. the call/message would have been lost without the AI) and engages the customer. AI attribution persists downstream — if a human closes the lead or completes the service, the AI still gets credit for that revenue. |
| **Baseline data** | No pre-deployment historical baseline. Day-1 of deployment onward is the baseline. Trends emerge from accumulated data; no "before vs. after" comparisons in V1. |
| **Benchmarking** | Dealer-internal only. No OEM CSI/warranty data ingest. "Benchmarking" means self-trend (this month vs. prior months) and cross-department comparison within the dealership. |
| **Financials** | Where clean revenue feeds from the DMS are not yet available, estimate via proxy (e.g. RO count × average ticket × category mix). Do not block on pristine data. |
| **Persona** | Owner sees the *whole* dealership — money, customer flow, risk, operations — not one department's queue. |

---

## 2. Cross-Cutting Filter Model

Every KPI in the dashboard respects a shared filter bar. Default filter is "last 30 days, all departments, all channels."

| Filter | Options |
|---|---|
| **Date range** | Open date-range picker + presets: Today, 7d, 30d, Quarter, YTD, Custom. |
| **Department** | All, Service, Sales, Parts, Body Shop, F&I. |
| **Channel** | All, Voice, SMS, Email (V1.5), WhatsApp (later). |
| **Customer type** | All, B2C Retail, B2B Leasing, Fleet. |
| **Vehicle age cohort** | All, 0–2y (warranty), 3–5y (post-warranty cliff), 6y+. |
| **Lead source** | All, Otomoto, Web form, Phone, Walk-in, OEM tool, Referral. |
| **Staff member** | (Drill-down views only) individual rep / advisor / technician. |

The filter bar is sticky at the top of the dashboard while scrolling.

---

## 3. KPI Catalogue

Each KPI is tagged as **V1 must**, **V1 stretch**, or **later**. Data sources abbreviate: **DMS** (Dealer Management System), **CRM**, **AI** (AI platform event stream), **SRV** (post-interaction survey), **DER** (derived).

### 3.1 Business Health Overview — "Is the dealership winning?"

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 1.1 | Gross profit (trailing 30d) | Revenue − COGS; proxy = RO count × avg margin, vehicle sold × avg front+back gross | DMS (DER) | V1 must |
| 1.2 | Revenue by department | Sum of invoice amounts per department per window | DMS | V1 must |
| 1.3 | Revenue per active customer | Total revenue / unique customers transacting in window | DER | V1 must |
| 1.4 | Active customer count | Distinct customer IDs with a transaction in window | DMS + CRM | V1 must |
| 1.5 | Returning customer share | % of revenue from customers with >1 transaction within last 24m | DER | V1 must |
| 1.6 | Service-to-sales attachment | % of new-vehicle buyers returning for 1st paid service at the dealer within 12m | DER | V1 stretch |

### 3.2 Contact Reasons — "Why are customers reaching out?"

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 2.1 | Top contact categories (volume share) | Count of conversations classified into each category / total | AI | V1 must |
| 2.2 | Category trend | Category volume over time (stacked) | AI | V1 must |
| 2.3 | Category × channel heatmap | Category volume split by voice / SMS / email | AI | V1 must |
| 2.4 | Category × department | Category volume split by receiving department | AI + DER | V1 stretch |
| 2.5 | Category × resolution path | % AI-resolved / escalated / dropped per category | AI | V1 must |

**Category taxonomy draft** (see §6 for the canonical list).

### 3.3 Customer Capture — "Are we catching every opportunity?"

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 3.1 | Inbound answer rate (all channels) | Conversations handled / total attempts | AI | V1 must |
| 3.2 | After-hours call volume trend | Count of inbound calls received outside dealership hours, monthly | AI | V1 must |
| 3.3 | After-hours capture rate | AI-handled after-hours conversations / total after-hours contacts | AI | V1 must |
| 3.4 | Missed-call recovery rate | Missed calls recovered via AI callback/SMS / total missed | AI | V1 must |
| 3.5 | Sub-60s sales lead response rate | % sales leads with AI first response ≤60s | AI | V1 must |
| 3.6 | First-response time (p50 / p95) | Percentile of response latency, split service vs. sales | AI | V1 must |

### 3.4 AI Autonomy & Staff Hours Saved

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 4.1 | AI autonomous resolution rate | Conversations closed by AI without human touch / total AI conversations | AI | V1 must |
| 4.2 | Autonomous rate by contact category | 4.1 disaggregated by category | AI + DER | V1 must |
| 4.3 | Staff hours saved (estimate) | Σ (AI-handled conversations × avg human handle time per category) | DER | V1 must |
| 4.4 | Calls/SMS deflected from advisors | Proactive status updates sent / proxy for inbound status calls eliminated | AI | V1 must |
| 4.5 | Escalation rate by reason | Escalations / total AI conversations, split by trigger | AI | V1 stretch |

### 3.5 Service Funnel Health

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 5.1 | Inquiry → booking conversion | Bookings created / service inquiries received | AI + DMS | V1 must |
| 5.2 | Appointment show rate | Appointments attended / scheduled | DMS | V1 must |
| 5.3 | Same-day no-show recovery rate | No-shows re-booked same or next day via AI / total no-shows | AI + DMS | V1 must |
| 5.4 | RO completion rate | Closed ROs / opened ROs in window | DMS | V1 stretch |
| 5.5 | Average RO value | Total RO revenue / RO count | DMS | V1 must |
| 5.6 | Declined-service recovery rate | Previously declined lines rebooked within 90d / total declined lines | AI + DMS | V1 must |
| 5.7 | Parts-backorder rebooking lag | Avg days from part arrival to customer rebook | AI + DMS | V1 stretch |

### 3.6 Sales Funnel Health

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 6.1 | Lead volume by source | Leads captured per channel per window | AI + CRM | V1 must |
| 6.2 | Lead → qualification rate | Qualified leads (budget/vehicle/intent captured) / total leads | AI + CRM | V1 must |
| 6.3 | Qualification → test-drive booking rate | Test drives booked / qualified leads | CRM | V1 must |
| 6.4 | Test-drive show rate | Test drives attended / scheduled | CRM | V1 must |
| 6.5 | Test-drive → sale (30 / 60 / 90d) | Sales within window / test drives attended | DER | V1 must |
| 6.6 | Sales cycle days by buyer type | Avg days lead → sale, split B2C / B2B-leasing / fleet | DER | V1 stretch |

### 3.7 Retention & Repeat Customers

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 7.1 | Repeat-customer count (flexible window) | Distinct customers with >1 transaction in user-picked window | DMS | V1 must |
| 7.2 | Repeat customers with positive intent | Subset of 7.1 whose most recent AI/human interaction sentiment is non-negative | DMS + AI | V1 must |
| 7.3 | Repeat visit cadence | Avg days between transactions per customer, trended | DER | V1 stretch |
| 7.4 | Post-warranty retention rate | % of customers still servicing in year 4 / year 5 post-purchase | DER | V1 stretch |
| 7.5 | Leasing renewal capture rate | Leasing customers re-signed at this dealer / maturing contracts | DMS | Later |
| 7.6 | Seasonal campaign capture | % of eligible tire customers pre-booked ≥6 weeks before season | AI + DMS | V1 stretch |
| 7.7 | Lapsed customer count | Customers overdue for next service by 90+ days | DMS | V1 must |
| 7.8 | Reactivation rate | Rebooked lapsed customers / outreach attempts | AI + DMS | V1 must |

### 3.8 Customer Experience & Risk Signals

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 8.1 | NPS / CSAT trend | Avg score from post-interaction micro-surveys | SRV | V1 must |
| 8.2 | Sentiment score — AI interactions | Inferred from transcripts (positive / neutral / negative) | AI | V1 must |
| 8.3 | Sentiment score — human interactions | Sampled recorded calls scored by AI | AI | V1 stretch |
| 8.4 | At-risk customer list | Customers with recent negative interaction OR survey score ≤ threshold | DER | V1 must |
| 8.5 | Risk trend count | At-risk customer count over time (week over week) | DER | V1 must |
| 8.6 | Complaint category breakdown | Complaints grouped by theme (wait, quality, pricing, communication, staff) | AI | V1 must |
| 8.7 | Google review rating + volume | Pull from Google Business Profile public API | External | V1 stretch |
| 8.8 | Negative-review early-warning | Private negative score before public post, surfaced as alert | DER | V1 must |

### 3.9 Department & Individual Performance

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 9.1 | Department load balance | Contact volume + handle time by department | AI + DMS | V1 must |
| 9.2 | Department conversion performance | Booking rate / close rate / attach rate per department | DER | V1 must |
| 9.3 | Individual sales leaderboard | Deals closed, test drives handled, avg cycle, avg sentiment | CRM + AI | V1 must |
| 9.4 | Individual service leaderboard | ROs closed, avg RO value, reschedules, avg sentiment | DMS + AI | V1 must |
| 9.5 | Individual technician leaderboard | Jobs completed, comeback rate, hours billed vs. available, feedback | DMS + AI | V1 stretch |
| 9.6 | Customer feedback per staff member | Avg NPS / sentiment of customers served by that individual | SRV + AI | V1 must |
| 9.7 | Workload vs. satisfaction scatter | Handle volume (x) vs. avg sentiment (y) per staff member | DER | V1 stretch |

### 3.10 Service & Revenue Mix — "Which services are accounting for most?"

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 10.1 | Revenue by service category | Revenue by category (maintenance / diagnostic / repair / tires / body / warranty / recall), stacked | DMS | V1 must |
| 10.2 | Warranty vs. customer-pay mix | Warranty revenue / total service revenue | DMS | V1 must |
| 10.3 | Labor vs. parts split | Labor revenue vs. parts revenue | DMS | V1 must |
| 10.4 | Parts attachment rate | Parts revenue / RO | DMS (DER) | V1 stretch |
| 10.5 | Hours sold per RO | Flagged/actual labour hours / RO | DMS | V1 stretch |
| 10.6 | High-margin service share | Revenue from oil / brakes / tires / diagnostics / total service revenue | DER | V1 must |

### 3.11 AI-Attributable Revenue & ROI

| # | KPI | Formula / Proxy | Source | Tag |
|---|---|---|---|---|
| 11.1 | Revenue from AI-originated customers (MTD) | Sum of downstream revenue from customers whose first contact was AI after-hours / overflow | DER | V1 must |
| 11.2 | Breakdown by origin lever | After-hours / overflow / declined-recovery / reactivation / leasing renewal / post-warranty | DER | V1 must |
| 11.3 | Revenue preserved (proxy) | Missed calls recovered × conversion rate × avg ticket (S1 baseline: 15–30% of missed callers never return) | DER | V1 stretch |
| 11.4 | Cost per AI-booked appointment | Platform cost / AI-originated appointments | DER | Later |
| 11.5 | Cost per AI-qualified lead | Platform cost / AI-qualified sales leads | DER | Later |
| 11.6 | Cumulative AI ROI | Attributable revenue − platform cost, running total | DER | V1 stretch |

### 3.12 Proactive Outreach Programs

The AI runs several outbound campaigns via voice / SMS / email. Each is measured as a funnel: **Sent → Replied → Converted**, plus an outcome metric.

| # | Program | What it does | Trigger | Outcome |
|---|---|---|---|---|
| 12.1 | **Next-service reminders** | Offers the customer a booking slot for upcoming service | DMS service-interval overdue or approaching | Appointments generated · PLN revenue |
| 12.2 | **Post-service feedback ask** | NPS micro-survey sent 24h after visit via SMS | RO closed | Surveys captured · NPS score |
| 12.3 | **Winback (lost-customer)** | Re-engages customers who stopped coming | 90+ days past expected next visit | Rebookings · PLN preserved |
| 12.4 | **Declined-service follow-ups** | Rebooking offer on items the customer had declined | 3–6 weeks after a visit with declined RO lines | Rebookings · PLN recovered |
| 12.5 | **Leasing renewal outreach** | Opens the renewal conversation before competitors | 9–12 months before contract maturity | Pipeline engagements · renewals |
| 12.6 | **Post-warranty check-ins** | Retention touch after warranty expiry | Year 3 and year 5 of vehicle ownership | Rebookings · PLN retained |

All programs track: **Sent / Replied / Converted** counts and percentages, plus an outcome (revenue, surveys, pipeline). Opt-outs tracked for RODO / Article 398 compliance. Revenue from programs rolls up into §11.2 (Breakdown by origin lever) and §11.1 (AI-attributable revenue).

---

## 4. Hero View — Owner's Home Screen

**Principle.** The Overview is *not* a general BI dashboard. It surfaces only what the AI is doing to the business: revenue the AI brought in, workflows the AI is augmenting, and signals the AI is surfacing from its analysis of calls / SMS / email. Generic business stats (gross profit, sales funnel mechanics, service pipeline volumes) live in the DMS, not here.

### Section 1 — Revenue the AI brought in (§3.11)

| # | Tile | KPI |
|---|---|---|
| 1 | **AI-attributable revenue (MTD)** — headline, with per-lever breakdown bar | 11.1 / 11.2 |
| 2 | **Declined work rebooked** — count + estimated revenue recovered | 5.6 |
| 3 | **Customers won back** — count from reactivation funnel + estimated revenue preserved | 7.8 |
| 4 | **Revenue preserved from missed calls** — proxy estimate | 11.3 |

### Section 2 — How the AI is augmenting workflows (§3.3 + §3.4)

| # | Tile | KPI |
|---|---|---|
| 5 | **Inbound answered** — all-channel answer rate | 3.1 |
| 6 | **After-hours calls captured** — count + trend sparkline | 3.2 / 3.3 |
| 7 | **Autonomous resolution** — % + staff hours saved beneath | 4.1 / 4.3 |
| 8 | **Response speed p95** — vs. 60s SLA | 3.5 / 3.6 |

### Section 3 — What the AI is hearing · customer signals (§3.8)

| # | Tile | KPI |
|---|---|---|
| 9 | **Customers needing attention** — at-risk count, red when rising | 8.4 / 8.5 |
| 10 | **NPS · 30d** — trend | 8.1 |
| 11 | **AI interaction sentiment** — positive / neutral / negative stacked bar | 8.2 |

### Below the hero grid (in order)

1. **Proactive outreach the AI is running** (§3.12) — a card showing each outbound campaign as a funnel row: Sent → Replied → Converted with a reply/conversion percentage and the outcome value. Six programs: next-service reminders, post-service feedback ask, winback, declined-service follow-ups, leasing renewal outreach, post-warranty check-ins. This is where the owner sees the AI's *outbound* work (the Workflow section above covers inbound).
2. **Loyalty the AI is maintaining** — the repeat-customer counter (§7.1 / §7.2) with a flexible date-window toggle (week / month / quarter / custom). Shows total repeat customers and the share with positive intent.
3. **AI noticed these patterns this week** — a live insights feed with 4–6 rows surfacing specific observations from AI analysis of customer communications (complaint spikes, pre-churn language, channel performance shifts, staff-level findings). Each row has an icon (risk / warn / ok / ai), a plain-English observation, meta context, and an action button. This is the "deeper insights" layer — the reason the AI is listening to every interaction, not just answering them.

### What's intentionally NOT on the Overview

- **Gross profit / general P&L** — the DMS already shows this; the dashboard is for AI value.
- **Service funnel mechanics** (inquiries → bookings → arrivals → ROs) — the AI contribution is surfaced via §3.11 tiles above and per-stage details live in AI Performance.
- **Sales funnel mechanics** (leads → qualified → TD → sale) — the AI-driven piece (sub-60s response) is on the hero; drill-down is not in V1.
- **Risk queue preview** — the full at-risk queue lives on the Retention & Risk tab; the tile on the Overview is a counter that opens that tab. No preview rows on Overview to avoid duplication.

---

## 5. Secondary Tabs

Each tab is a drill-down into a category cluster. All tabs respect the same filter bar.

| Tab | Covers |
|---|---|
| **Contact Reasons** | §3.2 in full — taxonomy volume share, trend, heatmap, resolution path |
| **AI Performance** | §3.3 + §3.4 — capture metrics, autonomy, escalation diagnostics, hours saved |
| **Retention & Risk** | §3.7 + §3.8 — repeat customers, reactivation funnel (merged lapsed + reactivation), sentiment, at-risk queue, post-warranty loyalty |
| **Departments & People** | §3.9 — department snapshot cards, radar comparison, 8-week trend, sortable individual leaderboards, staff-attention list |

**Tabs intentionally omitted from V1 dashboard (KPIs still tracked, surfaced elsewhere):**
- *Sales Funnel* — sales KPIs (§3.6) show on the Overview hero (sub-60s response). A full sales drilldown is deferred to the Sales Manager dashboard.
- *Service Funnel* — the per-stage AI contribution flavour of the service funnel did not land with the owner ("doesn't show AI-driven metrics helping"). The AI's impact on service is now concentrated on the Overview's Section 1 tiles (declined work rebooked, customers won back, revenue preserved) and the AI Insights feed. Service-operational detail (show rate, RO value, revenue mix by category) belongs in a Service Manager dashboard, not the owner view.
- *ROI & Attribution* — AI revenue attribution (§3.11) is surfaced inline on Overview Section 1; a dedicated ROI tab is unnecessary for V1.
- *Compliance* — RODO/Article 398 consent hygiene remains out of the owner hero view; may appear as a settings-adjacent panel later.

---

## 6. Contact Reason Taxonomy (Draft)

The contact-reason taxonomy is the backbone of §3.2, §3.4, and §3.9. Every AI or human-handled inbound conversation is classified into exactly one primary reason; optional sub-reasons allowed later.

| Category | Examples |
|---|---|
| **Booking request** | New service appointment, test drive booking, body-shop estimate request |
| **Status query** | "Is my car ready?", parts order status, claim status |
| **Reschedule / cancel** | Change time, cancel appointment, move test drive |
| **Price inquiry** | Service price list, vehicle price, parts price, trade-in value |
| **Vehicle availability** | "Do you have X in stock?", demo availability |
| **Billing / invoice** | Invoice copy, payment question, discrepancy |
| **Warranty / recall** | Warranty status, recall campaign, goodwill request |
| **Complaint** | Quality of work, wait time, staff, communication, pricing dispute |
| **Parts availability** | Specific part in stock, aftermarket alternative, fitment question |
| **Service recommendation** | "Should I do X?", additional work approval, safety concern |
| **Leasing / finance** | Renewal inquiry, financing options, contract question |
| **General info** | Hours, directions, brand info, promotions |
| **Other / unclassified** | Must stay small (<5%); spikes here signal taxonomy drift |

Classification is done by the AI platform in real time; the dashboard consumes the label.

---

## 7. Data Sources & Proxy Rules

Data-availability risk follows the S3 integration reality. DMS API access is *licensed separately* and may be absent. CRM varies by brand/OEM. The AI platform is always fully observable.

| Source | Availability | Proxy when missing |
|---|---|---|
| **AI platform events** | Always available | — |
| **DMS — read (RO, appointment, customer, parts)** | Often polled 5–15 min; sometimes batch/CSV only (S3) | Use AI-side event proxies: bookings created via AI, AI-detected no-shows, AI-estimated ticket values. Mark numbers as "estimated" in UI. |
| **DMS — write** | Contractually restricted | AI creates booking *requests* that human confirms in DMS; count the request, not the confirmed RO, when DMS write is absent. |
| **DMS — financial** | Rarely exposed | Proxy revenue = RO count × avg ticket × category mix factor. Margin uses OEM/industry defaults until real margins wire in. |
| **CRM — lead / pipeline** | Usually readable | — |
| **CRM — communication history** | Sometimes one-way writable | AI is authoritative for AI-handled communication; CRM is authoritative for human-handled. |
| **Post-interaction survey (SRV)** | Built into AI platform | — |
| **Google Business Profile (reviews)** | Public API | — |
| **OEM CSI data** | Not in V1 scope | — |

**UI rule:** any number that is proxy-estimated rather than DMS-authoritative carries a small "~" or "estimated" label so the owner can trust the difference.

---

## 8. Open Risks & Questions

- **Sentiment accuracy in Polish.** Sentiment inference must be validated on Polish-language transcripts; mis-scored customers polluting the at-risk queue is a credibility killer.
- **Attribution disputes.** If sales reps perceive AI attribution as "stealing" their credit, adoption suffers. The rule (AI = first contact during after-hours / overflow only) must be visibly fair and surfaced in tooltips.
- **DMS write access.** If the dealer has not licensed DMS write access, §3.5 (Service Funnel) metrics depend on booking *requests* rather than confirmed ROs. This needs per-dealer confirmation at onboarding.
- **Taxonomy drift.** "Other / unclassified" growing > 5% signals the contact-reason taxonomy is out of date and must be reviewed.
- **Privacy / GDPR.** The at-risk queue surfaces customer names + interaction snippets; RODO role-based access controls must restrict this view to authorized personnel (owner, GM, managers).
- **OEM CSI pre-emption.** Internal surveys must not land before OEM-mandated CSI surveys, or importers may flag this as survey manipulation (S1 risk). Timing rules required.

---

## 9. Next Steps

1. Review this spec with the dealer stakeholder; trim or confirm V1-must vs. V1-stretch tags.
2. Iterate on the HTML sketch (`S6_dashboard_sketch.html`) — visual design, tile ordering, chart types.
3. Lock the Contact Reason taxonomy (§6) before AI-platform classifier training.
4. Author S7 — Data Source Contract: per-KPI exact query / event / proxy formula and refresh cadence, tied to DMS/CRM vendor integration tier.
5. Role-based access rules for privacy-sensitive views (at-risk queue, individual-staff leaderboards).
