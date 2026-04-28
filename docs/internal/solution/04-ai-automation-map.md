# S4. AI Automation Map

**Purpose:** For every significant dealership task category, defines what AI can fully automate, partially automate, or cannot automate — along with what data access is required and where the automation boundary sits. This document is the direct input to feature and workflow design.

**Governing principle:** AI does not replace the DMS, CRM, or the dealership's staff. It handles the communication layer between customers and those systems, and surfaces the right information to the right person at the right time. The automation boundary is set by two constraints: (1) what the AI can reliably do without human judgment, and (2) what the dealership's systems support via API.

---

## Category 1: Inbound Call Handling

### What AI Can Fully Automate
- **Call answering at any time** — overflow during business hours, after-hours, and weekends. Every call gets a live response.
- **Intent detection** — determining whether the caller wants service booking, status update, sales inquiry, parts question, or general FAQ.
- **Caller identification** — matching the caller's phone number to a known customer record in DMS/CRM. Presenting relevant context (vehicle, last visit, open RO) to the conversation.
- **FAQ responses** — service hours, location, pricing tiers, what a specific service involves, whether a dealer-specific offer is active.
- **Department routing** — transferring to the correct human or queue based on detected intent.
- **Callback scheduling** — logging a callback request to CRM with customer details and preferred time.
- **After-hours message capture** — collecting caller's name, vehicle, and reason; creating a task in CRM for next-day follow-up.

### What AI Can Partially Automate
- **Service booking** — AI can book if DMS scheduler API is available (Tier 1/2). If not, AI captures the preferred times and creates a booking request for staff to confirm (Tier 3/4).
- **Complaint handling** — AI can capture and acknowledge the complaint and create a priority escalation task. It cannot resolve complaints or make concessions.

### What AI Cannot Automate
- **Technical diagnosis triage** — "my car makes a noise when turning left in the rain" requires an advisor to assess. AI can capture the symptom verbatim and create the RO note.
- **Emotionally escalated calls** — AI detects negative sentiment and transfers to a human. It does not attempt to de-escalate beyond acknowledgment.
- **Warranty eligibility assessment** — requires DMS warranty record + advisor/technical judgment.

**Data required:** Telephony integration (Twilio), DMS customer/vehicle lookup by phone number, DMS scheduler API (Tier 1/2), CRM lead/task write API.

---

## Category 2: Service Appointment Booking

### What AI Can Fully Automate (Tier 1/2)
- Read available slots from DMS scheduler
- Match service type to estimated duration (oil change: 1h, tire change: 45min, full diagnostic: 2h+)
- Offer 2–3 slot options based on customer's stated preference
- Confirm booking and write appointment to DMS
- Send confirmation SMS with date, time, drop-off instructions, and what to bring
- Handle rescheduling and cancellation via the same flow

### What AI Can Partially Automate (Tier 3/4)
- Capture customer's preferred time and service type
- Create a booking request in CRM/platform queue
- Alert service staff to confirm and call back
- Send customer an acknowledgment: "We've received your request and will confirm within X hours"

### What AI Cannot Automate
- **Capacity judgment calls** — e.g., "should we squeeze in one more car before tire season ends?" requires service manager decision.
- **Complex multi-vehicle bookings** — fleet customers booking 5+ vehicles at once.
- **First-time tire storage registration** — requires confirmation of storage availability and staff setup.

**Data required:** DMS scheduler API (slots, availability), service type catalogue and duration estimates, DMS write (appointment creation), SMS confirmation delivery.

---

## Category 3: Appointment Reminders and No-Show Management

### What AI Can Fully Automate
- **48h outbound reminder** — SMS or call. Two-way: customer can confirm, reschedule, or cancel. Response updates DMS appointment status.
- **24h outbound reminder** — final confirmation. Flag low-confidence appointments to service manager for the next day's planning.
- **No-show detection** — when appointment time passes with no check-in recorded in DMS, trigger reactivation flow within 30 minutes.
- **No-show reactivation** — "We noticed you missed your appointment. Can we rebook? Here are the next available slots." Route reply to booking flow.
- **Waitlist fill** — when a cancellation creates a slot, trigger outbound to customers on a waitlist (or recent no-shows) to offer the opening.

### What AI Cannot Automate
- **Deciding whether to hold a slot for a late customer** — requires service manager judgment based on current bay loading.
- **Interpreting ambiguous reschedule requests** ("sometime next week, maybe Thursday unless it rains") — escalate to staff for clarification.

**Data required:** DMS appointment records + check-in status, customer phone number, DMS write (appointment update), time-based trigger engine.

**Impact:** Industry data suggests 2-touch automated reminders reduce no-show rates by 20–35%. On a dealership with 40 bookings/day and 15% no-show rate, this recovers 3–4 slots per day.

---

## Category 4: Service Status Updates

### What AI Can Fully Automate
- **Proactive outbound at each key milestone** (triggered by RO status change in DMS):
  1. Vehicle received — "Your [vehicle] has been checked in. We'll update you as soon as diagnosis is complete."
  2. Diagnosis complete — "Diagnosis complete. [Description]. Your advisor will call to discuss the findings."
  3. Additional work identified — see Category 5 below
  4. Parts ordered (if delay) — "We've ordered a part for your vehicle. Estimated arrival: [date]. We'll update you when it arrives."
  5. Repair started — "Work has begun on your vehicle."
  6. Ready for pickup — "Your vehicle is ready. You can collect it anytime before [closing time]. Here's your invoice summary."

- **Inbound status query handling** — when customer calls or SMS-es "is my car ready?", AI reads current RO status from DMS and responds immediately without involving an advisor.

### What AI Cannot Automate
- **Explaining complex technical findings verbally** — the advisor must describe what was found and why it matters. AI can notify that findings are ready and prompt the advisor call.
- **Giving cost estimates beyond what DMS has confirmed** — AI must never estimate a price that has not been entered in the DMS by the advisor.

**Data required:** DMS RO status events (webhook or polling), RO data including advisor notes, customer phone number, SMS delivery.

**Impact:** Status queries account for 30–40% of all inbound service calls. Proactive outbound status updates eliminate most of these, freeing advisors from repeated interruptions.

---

## Category 5: Additional Work Approval

### What AI Can Partially Automate
- **Outbound notification** — AI sends structured SMS/call describing the additional item, the cost, and a clear yes/no choice. Works well for low-complexity, low-cost items: cabin air filter, wiper blades, brake fluid flush, tire valve replacement.
- **Response capture** — customer replies "yes" or "no"; AI logs the response to DMS RO notes and notifies the advisor.
- **Timeline impact communication** — "Approving this will add approximately 45 minutes to your repair."

### What AI Cannot Automate
- **Technical explanation for complex findings** — suspension geometry issues, timing chain wear, structural damage, hybrid battery health. These require an advisor conversation to explain safety implications and build trust before a decision is made.
- **Anything above a defined cost threshold** — dealership should configure a maximum (e.g., PLN 500 / €120) above which the advisor always calls personally.
- **Warranty eligibility assessment** — must be determined before presenting cost to customer.

**Data required:** DMS RO additional work items, pricing, advisor configuration for cost threshold, DMS write (approval status), SMS delivery.

---

## Category 6: Parts Inquiry

### What AI Can Partially Automate
- **Intake and routing** — AI captures VIN or registration number, make/model/year, and the customer's description of the needed part. Creates a structured inquiry for parts staff to action.
- **Status update when part arrives** — if part was backordered and the arrival is logged in DMS, AI can proactively notify the customer and offer to rebook the service appointment.

### What AI Cannot Automate
- **Part identification and availability lookup** — requires parts staff to confirm the exact OEM part number via TecDoc and check actual stock/order availability.
- **Fitment compatibility** — AI must not confirm that a part fits a vehicle without parts staff verification.
- **Aftermarket vs. OEM recommendation** — a policy decision requiring advisor or parts staff judgment.

**Data required:** DMS parts module API (availability, backorder status), customer contact, CRM task write for parts staff.

---

## Category 7: Post-Service Follow-Up and Declined Service Recovery

### What AI Can Fully Automate
- **Post-service check-in** (day 1–2 after pickup): "How is your [vehicle] since the service? Any concerns?" — routes positive responses toward a Google review request, negative responses to service manager escalation.
- **Declined service recovery sequence**: At 3 weeks post-visit, personalized SMS: "During your last visit, we noted your [specific item] may need attention soon. Would you like to schedule this?" → booking flow if yes.
- **Next service interval reminder**: Based on service type and mileage, schedule reminder at appropriate interval (typically 12 months or 15,000km).
- **Seasonal outreach**: Segment customers from DMS by last tire-change date → proactive outbound 6 weeks before tire season with booking offer.

### Guardrails
- Timing of internal follow-up must be coordinated with OEM CSI survey cadence to avoid importer flagging. Configure a minimum delay (e.g., 48h after OEM survey is expected to land) before sending dealership-branded follow-up.
- Declined service outreach requires prior GDPR consent for marketing communication. Transactional reminders (e.g., "your car is due for service") may be sent under legitimate interest in some interpretations, but promotional declined-service recovery messages need marketing consent.

**Data required:** DMS RO close events, declined items by RO, customer contact + consent status, CRM activity write, DMS service history for interval calculation.

---

## Category 8: Sales Lead Handling

### What AI Can Fully Automate
- **First response within 60 seconds** — for any lead from any channel (Otomoto, web form, missed call). Acknowledge, introduce the dealership, ask for the customer's preference for vehicle/appointment.
- **Lead qualification** — capture vehicle interest, new vs. used preference, budget range, leasing/financing intent (critical in Poland), trade-in, urgency, and buyer type (private/company).
- **CRM lead record creation** — create fully populated lead in CRM with all captured context, routed to correct salesperson.
- **After-hours lead holding** — continue conversation with customer until a human is available; do not let the lead go cold overnight.
- **Follow-up sequences** — day 1, 3, 7, 14 for non-converting leads. Personalized reference to their specific vehicle interest.

### What AI Can Partially Automate
- **Test drive booking** — if salesperson calendar is available via CRM API, AI can book directly. Otherwise, captures preferred time and creates task for rep.
- **Price and availability queries** — AI can confirm whether a model is generally in stock and indicate typical waiting times. It cannot give a specific price or confirm final availability without CRM/DMS data feed.

### What AI Cannot Automate
- **Negotiation** — discounts, deal structure, part-exchange value. Requires human.
- **Leasing and financing detail** — AI can flag that the customer needs financing and route to F&I specialist. It cannot process applications or give indicative rates without a live data feed from lenders.
- **Used vehicle history and condition representation** — AI must not make statements about a specific used vehicle's history, condition, or mileage unless sourced directly from a verified dealership record or CEPiK.

**Data required:** CRM lead write API, salesperson routing rules, vehicle inventory API (general availability), phone number + source attribution.

---

## Category 9: Management Visibility

### What AI Can Fully Automate
- **Real-time communication dashboard**: calls answered vs missed, AI handle rate vs human escalation, average response time by channel, booking conversion from AI interactions.
- **Daily/weekly digest** pushed to managers: volume summary, notable escalations, no-show rate, follow-up queue size.
- **Revenue attribution**: bookings confirmed through AI interactions, linked to RO outcome in DMS (at Tier 1/2 integration).

### What AI Can Partially Automate
- **Conversation quality flagging**: AI can score calls by sentiment, outcome, and whether key steps were completed (identity captured, booking offered, etc.). Useful as a filter for manager review — human review still required for coaching.

### What AI Cannot Automate
- **Strategic interpretation of KPI trends** — why utilization dropped, whether a low show rate reflects reminder timing or seasonal factors.
- **Staff performance management** — AI surfaces data; manager acts on it.

**Data required:** Platform's own interaction log, DMS booking/RO outcomes, CRM pipeline outcomes.

---

## Overlooked High-Value Automation Opportunities

These are consistently absent in Polish/EU dealerships but technically straightforward to implement:

### 1. Proactive Parts-Readiness Notification
When a backordered part arrives (detectable from DMS parts module), AI immediately notifies the customer and offers to rebook the service appointment. Current state: staff remember to call — often they don't. Impact: eliminates parts-delay complaints and captures the appointment before the customer forgets or gives up.

### 2. Post-Warranty Service Retention Campaign
At 3 years and 5 years of vehicle age, customers are at highest risk of switching to independent workshops. DMS has the vehicle age and service history data. AI can run a personalized outreach ("Your vehicle is coming out of warranty — here's why continuing your service history at an authorized center protects your residual value") and book the first post-warranty service. Current state: almost no dealer does this systematically. Impact: high — post-warranty retention is the largest single lifetime value lever.

### 3. Same-Day No-Show Reactivation (within 30 minutes)
When DMS records a no-show (appointment time passed, no check-in), AI fires immediately: "We missed you this morning — are you okay? We can rebook you for later today or this week." Most dealerships attempt zero recovery on no-shows. Impact: even 10–15% same-day recovery rate on a 15–20% no-show rate meaningfully improves daily utilization.

### 4. Leasing Renewal Intelligence
DMS holds every leasing contract end date. 9–12 months before maturity, AI triggers an outbound sequence to the driver (not the fleet manager): "Your [vehicle] lease ends in approximately 10 months. Would you like to explore options for your next vehicle?" Routes to a salesperson with the customer's current vehicle data prepopulated. Current state: dealer waits for the leasing company to initiate. Impact: extremely high — capturing the renewal conversation before competitors do is a major revenue lever.

### 5. Seasonal Pre-Booking Campaigns (6-Week Lead Time)
Six weeks before tire season, segment DMS customers by: (a) vehicle type (tires appropriate for the season), (b) last tire change date (due for changeover or storage), (c) tire storage contract. Run proactive outbound campaign with booking offer. Current state: dealerships do this inconsistently, often too late (2 weeks out), when slots are already gone. Impact: pre-booking 40–50% of seasonal appointments by week 8 eliminates the peak chaos entirely.

---

## Automation Summary Table

| Task | Full Automation | Partial Automation | Human Only |
|---|---|---|---|
| Answering inbound calls | ✓ (overflow + after-hours) | | |
| Appointment booking | ✓ (Tier 1/2) | ✓ (Tier 3/4 — request only) | |
| Appointment reminders | ✓ | | |
| No-show detection + reactivation | ✓ | | |
| Service status updates (proactive) | ✓ | | |
| Inbound status query | ✓ | | |
| Additional work notification | ✓ (simple items) | ✓ (complex items — notify only) | Complex findings explanation |
| Parts inquiry | | ✓ (capture + route) | Availability/fitment confirmation |
| Post-service follow-up | ✓ | | Negative resolution |
| Declined service recovery | ✓ | | |
| Sales first response | ✓ | | |
| Lead qualification | ✓ | | |
| Test drive booking | ✓ (Tier 1/2) | ✓ (Tier 3/4) | |
| Lead follow-up sequences | ✓ | | |
| Price negotiation | | | ✓ |
| Financing/leasing | | ✓ (triage + route) | ✓ (detail) |
| Used car history/condition | | | ✓ (verified data only) |
| Warranty eligibility | | | ✓ |
| Management reporting | ✓ | | |
| Conversation quality review | | ✓ (flagging) | ✓ (coaching) |
