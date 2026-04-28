# S2. Dealership Operations — Task Categories and Actor Map

**Purpose:** Maps every significant task category in a Polish/EU authorized dealership (ASO), the actors involved in each, and the current-state workflow. This is the operational baseline that defines where the platform can add value and for whom.

---

## Actor Map

| Actor | Department | Primary Responsibilities | Primary Systems |
|---|---|---|---|
| Dealership Owner / GM | Management | P&L oversight, strategy, staff, OEM relationship | Reporting layer, DMS financials |
| Fixed Ops Director / Aftersales Leader | Service | Service revenue, advisor KPIs, workshop utilization | DMS, service reports |
| Service Manager | Service | Daily schedule, bay loading, advisor workload, escalations | DMS (scheduler, RO module) |
| Service Advisor (Doradca Serwisowy) | Service | Customer intake, RO management, status updates, upsell, invoicing | DMS (primary), phone |
| Parts Staff | Parts | Parts ordering, stock, issue to RO, customer counter | DMS (parts module), OEM parts portal |
| Technician | Workshop | Diagnosis, repair, inspection, time logging | DMS (job cards), workshop tools |
| BDC / Appointment Coordinator | Service / Sales | Inbound lead handling, appointment booking, call routing | DMS scheduler, CRM, phone |
| Sales Representative | Sales | Lead qualification, test drives, offers, negotiation, handover | CRM, OEM configurator, phone |
| Sales Manager | Sales | Pipeline oversight, discount approval, team coaching | CRM, DMS (stock/financial) |
| F&I Specialist | Sales | Financing and leasing applications, insurance coordination | Leasing portals, bank portals, DMS |
| Delivery / Admin Specialist | Sales | Registration, handover, PDI, documentation | DMS, government e-registration portal |
| Cashier / Accountant | Finance | Invoicing, payment processing, VAT, accounting | DMS (financial module) |
| Customer / Vehicle Owner | External | Service, parts, sales, queries, updates | Phone, SMS, web form, Otomoto |
| Leasing Company | External | Fleet management, invoice approval, renewal coordination | Email, leasing portal |
| OEM Importer | External | Lead distribution, vehicle allocation, warranty oversight, CSI | OEM portal (Handelsplatz, DCS, etc.) |

---

## Task Category 1: Inbound Call and Communication Handling

**Who is involved:** BDC coordinator, service advisor, sales rep, receptionist
**Volume:** 40–120 inbound calls per day for a mid-size dealership; service calls dominate (60–70%)
**Current state:** All calls hit a single phone line or direct advisor numbers. During peak hours, calls queue or go unanswered. After-hours calls hit voicemail. No systematic callback tracking. No logging to CRM or DMS.

**Sub-tasks:**
- Route caller to correct department (service / sales / parts / admin)
- Handle service booking requests
- Handle status query calls ("is my car ready?")
- Handle sales inquiries from new callers
- Manage overflow when advisors are busy
- Handle after-hours calls with any form of continuity

**Pain points:** Every unanswered call is a lost touchpoint. There is no record of missed calls in DMS or CRM. Staff are interrupted constantly by calls that could be answered automatically.

---

## Task Category 2: Service Appointment Booking and Scheduling

**Who is involved:** Service advisor, BDC coordinator, service manager
**Volume:** 20–60 bookings per day depending on dealership size
**Current state:** Phone-primary. Online booking forms exist but typically don't connect to real DMS availability — they generate a callback. Scheduling is done manually in the DMS scheduler or, at smaller dealers, in a separate calendar or paper log. Workshop capacity planning is informal.

**Sub-tasks:**
- Capture customer intent (what type of service, what vehicle)
- Verify customer and vehicle identity (registration, VIN, name)
- Check available slots against bay capacity, advisor availability, service duration
- Confirm appointment and communicate details to customer
- Handle rescheduling and cancellations
- Send pre-appointment instructions (what to bring, drop-off procedure)

**Polish-specific nuances:**
- Tire season (October–November, March–April) creates 3–4x normal booking demand. Slots fill 3–4 weeks ahead. Customers who cannot book go to fast-fit chains and may not return.
- Pre-holiday inspection demand spikes before Christmas and major summer travel periods.
- Customers often don't know their service interval — the platform must be able to suggest the right service type based on mileage and vehicle history.

---

## Task Category 3: Appointment Reminders and No-Show Management

**Who is involved:** BDC coordinator, service advisor
**Current state:** Either no reminders at all, or a single automated SMS from the DMS with no response capability. No-show rate is 15–20% industry average. Missed appointments are discovered only when the customer doesn't arrive; recovery attempt is rare.

**Sub-tasks:**
- Send reminder 48h before appointment (confirm or reschedule)
- Send reminder 24h before appointment (last-chance confirm)
- Detect no-show within 30 minutes of scheduled time
- Attempt same-day reactivation of no-show customer
- Offer slot to waitlisted customers when a cancellation occurs

---

## Task Category 4: Service Status Communication

**Who is involved:** Service advisor, customer, parts staff
**Volume:** Status queries account for 30–40% of all inbound service calls
**Current state:** Customers call in for updates. The advisor must pause active work to check RO status and give a verbal answer. No proactive outbound updates exist in most dealerships. This is the most cited individual frustration in Polish dealership reviews.

**Key status milestones that matter to customers:**
1. Vehicle received and RO opened
2. Diagnosis complete, findings confirmed
3. Additional work identified → approval needed
4. Parts ordered (if delay expected)
5. Parts arrived, repair started
6. Repair complete, vehicle ready for pickup
7. Invoice ready (for business customers needing digital VAT invoice)

**Current failure:** Advisors only call for milestone 3 (approval) and milestone 6 (ready). Customers receive no information at any other stage.

---

## Task Category 5: Additional Work Approval (Upsell During Repair)

**Who is involved:** Technician, service advisor, customer
**Current state:** Technician flags additional items during inspection. Advisor calls customer verbally to describe the finding and request approval. Call often comes late in the afternoon, forcing the customer to decide without thinking time, leading to declined work. Declined items are noted in the RO but almost never followed up post-visit.

**Sub-tasks:**
- Notify customer of additional findings with clear description and cost
- Capture yes/no approval and record it in RO
- Communicate timeline impact if approved
- If declined: document for future follow-up campaign
- Post-visit: follow up on declined items within 2–4 weeks

**Guardrails:** AI can facilitate the notification and capture the response, but the technical explanation for complex findings (suspension wear, timing chain, structural issues) must come from the advisor. AI should not interpret or add context to technical diagnoses.

---

## Task Category 6: Parts Inquiry and Availability

**Who is involved:** Parts staff, service advisor, customer
**Current state:** Customer calls asking about a part. Parts staff must identify the vehicle (VIN essential), look up the part number via TecDoc catalog, check OEM stock, verify price, and communicate lead time. All manual. For non-stock items, OEM importer warehouse is the primary source (typically same-day or next-day for fast movers; 2–5 days for slower parts). Cross-border shipments from German/Czech hubs add delays.

**Sub-tasks:**
- Capture vehicle information (VIN or registration + make/model/year)
- Capture part description or symptom
- Route to parts staff for lookup and availability check
- Communicate availability and lead time to customer
- Log inquiry for follow-up when part arrives

**Polish nuance:** Customers frequently ask about aftermarket alternatives (IAM parts) for cost reasons. ASO policy varies — some allow it post-warranty, some don't. AI must not make policy decisions here; route to staff.

---

## Task Category 7: Post-Service Follow-Up and CSI

**Who is involved:** Service manager, service advisor, customer
**Current state:** Post-service communication is almost entirely OEM-triggered: an automated CSI survey SMS or email sent by the importer system, typically at day 2–3 post-visit. The dealership rarely adds its own touchpoint. Issues surfacing after the visit have no clear re-contact path for the customer.

**Sub-tasks:**
- Send a dealership-branded follow-up at day 1–2 (satisfaction check, not survey)
- Escalate negative feedback immediately to service manager
- Request Google review for positive responses
- Schedule next-service reminder based on service interval and mileage
- For declined work: trigger recovery campaign at 3–4 weeks

**Note on OEM CSI timing:** Dealerships must be careful not to pre-empt the OEM survey with their own, as this can be flagged by the importer as survey manipulation. Internal follow-up timing should be coordinated with OEM survey cadence.

---

## Task Category 8: Declined Service Recovery

**Who is involved:** Service manager, service advisor, customer
**Current state:** Almost entirely absent. Declined work is logged in the RO in most DMS systems but no outbound follow-up process exists. This is one of the highest-value untapped revenue streams in aftersales.

**Sub-tasks:**
- Extract declined work items from DMS (with customer contact and vehicle)
- Wait defined period (2–6 weeks) based on urgency of the declined item
- Send personalized outreach referencing the specific item by name
- Offer rebooking with pre-authorization of the work
- Track conversion of recovery attempts

**High-value declined items to prioritize:** Safety-adjacent (brakes, tires below threshold, suspension) as customers are more motivated by urgency/safety messaging than by promotional offers.

---

## Task Category 9: Sales Lead Handling

**Who is involved:** Sales rep, BDC coordinator, sales manager
**Lead sources in Poland:**
- Otomoto.pl (dominant for used car inquiries, public lead response time visible)
- OEM importer portal (new car leads from national OEM website and campaigns)
- Dealership website forms
- Phone calls to sales line or directly to a rep's number
- Walk-in
- WhatsApp/Messenger (informal, increasingly common)

**Current state:** No systematic first-response SLA. OEM importer requires <1h response; reality is 4–8h or next day. Leads from Otomoto are received by email and dashboard; response requires manual outreach. No automatic lead-to-CRM routing in most setups.

**Sub-tasks:**
- Capture lead from any source and create CRM record within 60 seconds
- Acknowledge customer and set expectation for callback or conversation
- Qualify intent: new vs used, model interest, budget, finance/leasing, trade-in, timeline
- Route to correct salesperson (availability, specialization, language)
- If rep unavailable: hold conversation via AI until rep is free
- Log all interactions to CRM
- Run structured follow-up for non-converting leads (day 1, 3, 7, 14)

**Polish-specific nuance:** ~60–70% of new car inquiries involve leasing or business purchase. Qualifying the buyer type (private / sole trader / company / fleet / leasing) is essential because it changes the entire offer, financing path, and invoice requirements.

---

## Task Category 10: Test Drive Scheduling

**Who is involved:** Sales rep, customer, demo fleet coordinator
**Current state:** Scheduled manually in a separate calendar or CRM. Demo car availability is loosely managed — double-bookings occur. No-show rate on test drives is 30–40%. A signed consent form (RODO/GDPR) is required before keys are handed over; this is often forgotten or done at the last minute.

**Sub-tasks:**
- Check demo vehicle availability for requested model
- Confirm salesperson availability
- Book date/time and send confirmation
- Send reminder 24h before with instructions (bring driving licence, check-in procedure)
- Detect no-shows and attempt same-day recovery
- Post-test-drive: trigger follow-up conversation and next-step offer

---

## Task Category 11: Post-Sale Follow-Up and Retention

**Who is involved:** Sales rep, service department, BDC
**Current state:** OEM-mandated satisfaction call at day 3 and day 30 post-delivery (inconsistently executed). No systematic service retention path from sales to aftersales. Leasing renewal contact is typically initiated by the leasing company, not the dealer.

**Critical retention moments:**
- First service reminder (usually at 1 year / 15,000km — whichever comes first)
- Post-warranty transition (year 3–5) — highest churn point
- Leasing renewal (6–12 months before contract end — DMS has this date)
- Seasonal service campaign outreach (tire changes, AC service)
- Declined service re-engagement

**Polish-specific nuance:** Business customers (leasing) expect invoice delivery within 24h of vehicle pickup. Delays create cash flow complications for their accounting. This is a surprisingly high-friction point that is easily solved with automation.

---

## Task Category 12: Management Visibility and Reporting

**Who is involved:** Service manager, sales manager, GM, Fixed Ops Director
**Current state:** KPI data lives in DMS and CRM separately. Consolidated reporting requires manual exports and spreadsheet consolidation. Managers see what happened last week, not what is happening now.

**KPIs that matter:**
- **Service:** Workshop utilization (target 85–90%), RO count per day, advisor handle rate, no-show rate, upsell approval rate, declined service recovery rate
- **Sales:** Lead response time (OEM KPI), lead-to-test-drive conversion, test-drive-to-sale conversion, Otomoto response ranking
- **Communication:** Calls answered vs missed, average response time, AI vs human handle split, conversations by channel
- **Revenue:** Revenue directly attributed to AI-handled bookings, recovered no-show revenue, declined service revenue recovered

---

## Summary Table

| Task Category | Primary Actor | Current Pain Level | AI Opportunity |
|---|---|---|---|
| Inbound call handling | BDC / Advisor | Critical | High — full automation for routing, booking, status |
| Appointment booking | BDC / Advisor | High | High — connect to DMS scheduler |
| Appointment reminders | BDC | High | Full automation |
| Service status updates | Advisor | Critical | High — proactive outbound from DMS events |
| Additional work approval | Advisor | Medium | Partial — notify + capture; human explains complex findings |
| Parts inquiry | Parts staff | Medium | Partial — capture + route; staff confirm |
| Post-service follow-up | Advisor / Manager | High | High — scheduled sequences |
| Declined service recovery | Manager | Very High (untapped) | Full automation of outreach sequence |
| Sales lead handling | Sales rep / BDC | Critical | High — first response + qualification |
| Test drive scheduling | Sales rep | Medium | High — full booking flow |
| Post-sale retention | Sales rep / BDC | High | High — scheduled lifecycle sequences |
| Management reporting | Manager / GM | Medium | Medium — unified dashboard, real-time |
