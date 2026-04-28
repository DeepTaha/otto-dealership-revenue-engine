# S1. Market Reality and Problem Space

**Purpose:** Establishes the real-world context for why this platform is being built, grounded in actual dealership and customer pain rather than assumed requirements. This document is the "why we exist" foundation that all solution decisions should trace back to.

---

## The Core Dysfunction

A Polish authorized dealership (ASO) is operationally a multi-department business — new car sales, used car sales, leasing and finance, aftersales service, parts, and administration — but it communicates with customers as if it were a single phone line staffed by whoever picks up first. The result is that a high-intent customer calling about a service status update, a lead inquiring about a test drive, or a customer trying to rebook after a missed appointment all experience the same failure: no answer, no follow-up, no continuity.

The DMS holds the data. The OEM provides mandated tools. The staff are often skilled. The breakdown is almost always at the communication layer between systems and humans — the unreturned call, the unlogged declined service, the unread Otomoto inquiry.

---

## Revenue Leakage Map

Before categorizing by grievance, this is where money actually leaks out of a typical Polish/EU dealership:

| Leakage Point | Type | Estimated Impact |
|---|---|---|
| Unanswered inbound calls (service + sales) | Lost demand | High — 15–30% of bookings never happen |
| Leads older than 48h without follow-up | Lost sales pipeline | High — 30–40% of digital leads abandoned |
| No-shows on service appointments | Lost workshop capacity | Medium — 15–20% no-show rate typical |
| Declined service items never re-contacted | Lost upsell revenue | High — most dealerships recover <5% of declined work |
| Customers lost at warranty expiry | Lost lifetime value | Very High — service retention drops sharply at year 3–4 |
| Slow response to Otomoto/marketplace leads | Lost used car deals | High — lead intent decays within minutes |
| Tire season overflow → customers go to fast-fit chains | Lost seasonal revenue + brand damage | Very High — 3–4 week peak, competitors capture permanently |
| Post-warranty customers never proactively contacted | Lost repeat service | High — DMS has the data; nobody uses it |
| Leasing renewal not initiated by dealer | Lost vehicle sales | Very High — dealer knows the renewal date; rarely acts on it |
| Poor CSI scores from communication failures | Lost importer bonus payouts | Financial — directly impacts quarterly bonus structure |

---

## Customer Grievances

Organized by the touchpoint at which the failure occurs.

### When Booking a Service

- **Cannot reach anyone by phone.** Service calls go to a single advisor line. During peak hours it rings unanswered or goes to voicemail. Callbacks are inconsistent or never happen. The customer either gives up or calls a competitor.

- **Online booking is cosmetic.** Where an online booking form exists, it typically doesn't connect to real availability. The customer fills it in and waits for a manual confirmation call — negating the point of self-service entirely.

- **No upfront transparency on parts.** Customers are not told at booking whether the required parts are in stock. They drop off the vehicle and discover mid-repair it will take an extra 2–4 days due to a backorder. Polish customers, who are more price-sensitive than Western EU peers, perceive this as a trust failure rather than a logistics issue.

### During the Service Visit

- **No proactive updates.** The single most cited frustration in Polish consumer reviews for dealership service. Customers leave the car expecting a midday call. Nothing comes. They call in, get transferred, receive a vague answer. The uncertainty is the problem, not just the delay.

- **Opaque pricing.** Labor rates and diagnostic fees are rarely communicated proactively at booking or check-in. The invoice at pickup contains line items the customer doesn't recognize. Unexplained charges are perceived as dishonesty.

- **Courtesy vehicle unavailability.** Treated as a premium perk in Central Europe, not a standard. Customers traveling from outside the city are left without transport with no pre-warning.

### After the Service

- **No meaningful follow-up.** Post-service contact is typically an automated OEM satisfaction survey, not a human touchpoint. When quality issues emerge days later, there is no clear re-contact path. The customer defaults to an online review.

- **Paper-heavy invoicing.** Many Polish ASOs still issue only printed VAT invoices at pickup. Business customers (a majority of premium segment buyers given Poland's leasing culture) need digital records for tax and fleet management. Getting a digital copy requires a separate request.

### When Buying a Car

- **Slow response to initial inquiry.** OEM importer SLAs require under 1-hour response; reality is 4–8 hours or next day. By then the customer has moved on to a competing dealer.

- **Sales pressure misaligned with modern buyer behavior.** Polish car buyers, especially under 40, research exhaustively online before visiting. They arrive informed and resist high-pressure scripts. Salespeople trained on legacy tactics create friction rather than trust.

- **Registration and paperwork delays are not communicated.** New car registration (handled by the dealer at the Starostwo) routinely takes 4–8 weeks depending on model origin and OC insurance readiness. Customers are given optimistic timelines and then hear nothing until they chase.

### Post-Purchase

- **Warranty friction.** Warranty claim approval often requires an extended (and sometimes charged) diagnostic period. Polish customers are often unaware of their EU consumer rights protection (2-year statutory guarantee, right to repair or replacement), and dealers rarely volunteer this information.

- **The post-warranty cliff.** After the warranty period ends (typically year 3–5), the dealership stops proactively contacting the customer. The customer's mental model shifts — "the ASO is expensive, I'll go independent." No one makes the case for staying. This is the largest single retention failure.

---

## Dealership Operator Grievances

### Service Manager / Fixed Ops Director

- **Service advisor overload is structural, not exceptional.** A single advisor manages 20–30 active repair orders simultaneously while answering inbound calls, chasing parts, and managing technician queries. The inevitable result: missed callbacks, inconsistent status updates, lost upsell conversations. Revenue leakage from upsell alone is estimated at 15–25% of potential per RO.

- **Tire season is a crisis that repeats every six months.** October–November (winter) and March–April (summer) create a 3–4 week window where the workshop runs at 130–150% capacity. Customers who can't book 3–4 weeks ahead go to fast-fit chains — and often don't return. Dealers know this recurs but lack systematic tools to pre-book capacity or run targeted reminder campaigns early enough.

- **No-show waste.** 15–20% of booked appointments result in no-shows. Without a two-way reminder system, the advisor has no advance warning, the bay sits empty, and there is no systematic attempt to rebook.

- **Workshop utilization is invisible in real time.** Target is 85–90% of available technician hours billed. Most service managers discover their utilization weekly from a DMS report, not in time to act on gaps in the current day's schedule.

### Sales Manager / General Manager

- **BDC infrastructure is largely absent in Poland.** Business Development Centers — dedicated lead-handling teams common in US dealerships — are rare in Polish single-point dealers. Inbound digital leads fall to salespeople who prioritize showroom floor traffic. Leads older than 48 hours are routinely abandoned.

- **No visibility into where deals are lost.** Managers see closed deals. They do not have a structured view of how many prospects entered the funnel, where they dropped, and why. Coaching conversations are anecdotal. Marketing ROI is unverifiable.

- **Leasing renewal is a reactive scramble.** The DMS contains every leasing contract maturity date. Dealers almost universally fail to initiate contact until the leasing company itself does — at which point the customer is already comparing three other dealers.

- **Otomoto response time publicly visible.** The platform displays average dealer response time. Dealers with slow response lose listing ranking and buyer confidence simultaneously. Most dealers have no systematic response process.

### Service Advisor

- **Phone is the primary bottleneck.** The advisor's day is defined by inbound calls: "is my car ready?", "how much will it cost?", "can I come at 2pm?" Each call takes 3–6 minutes and interrupts active work with a customer in front of them. This is the most consistently cited pain across every market.

- **DMS is the system of record but hostile to use.** Thick-client Windows applications, slow to load between modules, no mobile access on the service floor. Status updates require navigating multiple screens. Advisors maintain parallel WhatsApp threads or sticky notes to manage what they need quickly.

- **No way to see the whole customer.** The advisor sees only what's in front of them: the current RO. Service history is a few clicks away. The customer's sales relationship, recent CRM interactions, or leasing situation are invisible — on a completely different system they may not even have access to.

### Dealership Owner / Group Manager

- **CRM and DMS do not talk.** The two operational systems in every dealership share no automatic data sync. A customer exists in both as separate unlinked records. Reporting across sales and service requires manual consolidation. The owner's view of customer lifetime value is incomplete by design.

- **OEM bonus structure creates perverse incentives.** CSI survey scores directly affect quarterly bonus payouts from the importer. This means the dealership is incentivized to manage survey perception, not necessarily the underlying experience. It also means communication failures that don't show up in CSI (e.g., abandoned digital leads) are invisible to the bonus model.

- **ROI on new tools is impossible to prove.** Dealerships have been pitched dozens of tools. The universal complaint: no before/after measurement, no attribution. Any new platform must prove its impact in revenue terms from week one.

---

## Summary: What This Platform Must Address

The problems above are not exotic. They are consistent, structural, and measurable. The platform's job is to close the communication gap between the data that already exists in the dealership's systems and the customer who needs information — and to do so without requiring dealers to replace or overhaul their existing infrastructure.

The highest-leverage interventions are:
1. Make every call get answered (overflow + after-hours AI coverage)
2. Send status updates before customers have to ask
3. Follow up on declined services, no-shows, and lapsed customers systematically
4. Respond to marketplace leads within seconds, not hours
5. Give managers real-time visibility into what's happening across all channels
