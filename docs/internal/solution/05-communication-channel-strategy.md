# S5. Communication Channel Strategy

**Purpose:** Defines which communication channels are supported, in what phases, for which use cases, and why. Also establishes the "no missed calls" coverage model that is the platform's primary value proposition.

---

## The Core Coverage Problem

Dealerships lose revenue not because they lack communication tools — they have phones, SMS, email, and increasingly WhatsApp. They lose revenue because these tools are operated by humans who have limited hours and limited bandwidth. Every call that arrives when an advisor is on another call, every SMS that arrives at 7pm, every Otomoto inquiry that sits unread on Saturday is a revenue event that goes unhandled.

The platform's channel strategy is not about adding more channels — it is about ensuring every customer interaction on every channel gets a response, immediately, at any time.

---

## V1 Channels: Phone (Voice + SMS)

### Why Phone First
Phone is the dominant channel for both service and sales interactions in Poland. Customers who call are higher-intent than those who fill in a web form. A call that goes unanswered is a stronger negative signal to the customer than a form that isn't replied to for 2 hours. Phone also carries the highest automation payoff: a single AI voice agent can handle the calls that would otherwise require 1–2 dedicated BDC staff.

### Voice (Inbound AI Answering)

**Scenarios covered:**
- Overflow: human staff busy, call would otherwise ring out
- After-hours: dealership closed, call would go to voicemail
- Concurrent peaks: tire season, Monday morning rush when multiple calls arrive simultaneously
- Sales rep unavailable: rep is on a test drive, in a meeting, or has set DND status

**What the voice agent handles:**
- Service appointment booking and rescheduling
- Service status queries ("is my car ready?")
- FAQ (hours, location, services offered, pricing)
- Sales inquiry triage and lead capture
- Callback scheduling
- After-hours message capture with next-day follow-up task creation
- Escalation trigger when caller needs immediate human assistance (emergency, complex complaint)

**Escalation design:**
The voice agent should attempt to handle the query first. If intent is unclear after one clarification attempt, or if sentiment is negative, or if the customer explicitly asks for a human, the agent:
1. During business hours: transfers to appropriate staff (service desk, sales line, or specific advisor/rep)
2. After hours: offers to schedule a callback at opening time, or takes a message for priority follow-up

**Language:** Polish-first. English as secondary (readily achievable via voice AI). Ukrainian as a future phase (meaningful in several Polish cities). The voice agent should detect language from the first utterance and adapt.

### SMS (Outbound and Inbound)

**Outbound use cases (platform-initiated):**
- Appointment confirmation (immediately after booking)
- 48h appointment reminder with confirm/reschedule prompt
- 24h appointment reminder
- Same-day no-show reactivation
- Service status updates at key milestones (vehicle received, diagnosis ready, repair complete, ready for pickup)
- Additional work notification (structured approval request)
- Post-service follow-up (day 1–2)
- Declined service recovery (3–6 weeks post-visit)
- Sales lead acknowledgment (when rep is unavailable)
- Parts arrival notification
- Seasonal campaign outreach (with valid consent)
- Leasing renewal outreach (9–12 months before maturity)

**Inbound SMS (customer-initiated replies):**
- All outbound messages should be two-way by default
- Customer replies are handled by the AI agent in context (e.g., a "reschedule" reply to a reminder opens the booking flow)
- Any reply that cannot be handled automatically creates a task for staff with full conversation context

**SMS considerations for Poland:**
- SMS is a well-accepted channel for transactional messages in Poland (appointment reminders, delivery notifications)
- Marketing SMS requires explicit opt-in consent under the 2024 Electronic Communications Law (Article 398)
- Transactional SMS (confirming an action the customer requested) does not require marketing consent but must be clearly from the dealership

---

## V1.5 Channel: Email

### Why Email Is Not V1 But Is Required Before V2
Email is not the fastest channel for customer communication, but it is legally and operationally required for certain dealership workflows in Poland. It cannot be treated as a "nice to have" — it is a compliance and business necessity.

**Non-negotiable email use cases for Polish dealerships:**
- Formal service quotation and invoice delivery (VAT invoice / faktura VAT — often required as a digital document by business customers)
- Service report / RO summary (fleet managers and leasing companies request these)
- GDPR consent requests and rights responses
- Used car sales: vehicle inspection reports, purchase documentation
- New car sales: offer confirmation, financing/leasing documentation, delivery instructions
- OEM warranty correspondence documentation
- Recall notices (some OEMs send these via dealer email to customers)

**Why it's V1.5 not V1:**
Email handling requires considerably more complexity than SMS — threading, HTML rendering, attachment handling, formatting for legal documents. It also has lower urgency impact than voice and SMS for the highest-ROI use cases (missed calls, appointment booking, status updates). The correct sequencing is to capture maximum value from voice and SMS first, then add email once the core engine is stable.

**V1.5 email scope:**
- Automated post-service invoice/receipt forwarding (triggered by DMS invoice close event)
- Appointment confirmation email as a supplement to SMS (for customers who prefer email)
- Formal quote delivery for sales customers
- GDPR consent management emails

---

## Later Phase: WhatsApp

### Why WhatsApp Matters for Poland
WhatsApp penetration in Poland is approximately 70–80% among smartphone users. Many Polish customers already use WhatsApp informally to contact specific advisors or salespeople they know personally. The problem this creates: those conversations happen outside any system, creating untracked, uncompliant, inconsistent communication. Some dealerships officially ban WhatsApp use for customer contact; others turn a blind eye.

For the platform, WhatsApp represents the opportunity to bring those informal conversations into a structured, logged, compliant workflow — not to add a new channel, but to capture one that already exists informally.

**Practical consideration:** WhatsApp Business API access requires Meta Business verification and a registered phone number per dealership. At scale (multi-location), number management becomes complex. This is why it's a later-phase channel rather than V1.

**When WhatsApp makes sense:**
- As a customer-preferred alternative to SMS for dealerships where informal WhatsApp use is already established
- For multimedia interactions (customer sends a photo of a warning light, advisor replies with context)
- For multi-turn conversations that feel more natural in a messaging app format

---

## The "No Missed Calls" Coverage Model

This is the central design principle for the V1 voice channel.

### Current State (the problem)
A missed call is not just an unanswered inquiry — it is a failure event with measurable downstream consequences:
- Service: 15–30% of callers who don't reach someone do not call back; they either book elsewhere or delay service (and potentially miss safety-critical maintenance)
- Sales: lead intent drops sharply after 5 minutes without contact; a high-intent buyer who calls a sales rep and gets voicemail will call a competitor within minutes

### Target State (the solution)
Zero missed calls. Every inbound call to any dealership number (service, sales, parts, reception) is answered — either by a human or by the AI agent. The caller experiences no voicemail, no ringing-out, no dead end.

### How Coverage Works

```
Customer calls dealership number
        │
        ▼
Is a human agent available?
   YES → Route to human (advisor, rep, BDC)
   NO (busy or after-hours)
        │
        ▼
AI voice agent answers immediately
        │
        ├─► Service intent → book, status, FAQ, or capture + callback
        ├─► Sales intent → qualify, book test drive, or capture + rep notification
        ├─► Parts intent → capture details, create parts staff task
        ├─► Unclear intent → one clarification attempt → escalate or capture
        └─► Negative sentiment / human request → escalate or schedule callback
```

### Configurable Routing Rules
The platform must support per-dealership routing configuration:
- **Hours of operation** by department (service and sales often have different hours)
- **Rep availability states** (available, busy, meeting, test drive, DND, after-hours) — AI adapts routing based on rep-set status
- **Holiday and seasonal overrides** (different routing on Polish public holidays, during tire season, during OEM campaigns)
- **Escalation thresholds** — maximum number of AI turns before forcing human handoff or callback

### What "Missed Call Recovery" Becomes
In the post-deployment state, missed call SMS recovery (sending an automatic text after a missed call) becomes an edge-case fallback, not a primary workflow:
- Technical failure: call drops before AI answers → SMS recovery fires
- Transition period: before full AI coverage is deployed across all numbers → SMS recovery bridges the gap
- Customer preference: customer hangs up quickly before intent is captured → SMS follow-up offers a text-based continuation

The platform should still support SMS recovery for these cases. But the product narrative is: **we eliminate missed calls, not just recover them**.

---

## Channel-to-Use-Case Matrix

| Use Case | Voice (V1) | SMS (V1) | Email (V1.5) | WhatsApp (Later) |
|---|---|---|---|---|
| Inbound call answering | Primary | | | |
| Appointment booking | ✓ (primary) | ✓ (SMS-initiated booking) | | ✓ |
| Appointment reminder | | ✓ (primary) | Supplement | ✓ |
| Service status updates | | ✓ (primary) | | ✓ |
| Additional work approval | ✓ or SMS | ✓ (primary) | | ✓ |
| Post-service follow-up | | ✓ (primary) | | ✓ |
| Invoice / receipt delivery | | | ✓ (required) | |
| Sales lead first response | ✓ (missed call) | ✓ (form leads) | | ✓ |
| Lead qualification | ✓ (voice) | ✓ (SMS conversation) | | ✓ |
| Test drive booking | ✓ or SMS | ✓ | Email confirm | ✓ |
| Leasing renewal outreach | | ✓ (primary) | ✓ (formal offer) | |
| GDPR consent management | | | ✓ (required) | |
| Formal documentation | | | ✓ (required) | |

---

## Consent Architecture

Every outbound communication must respect Polish and EU consent requirements.

### Two Types of Outbound Communication

**Transactional (no marketing consent required):**
- Confirming an appointment the customer requested
- Service status updates for an active repair order
- Answering a customer's direct question
- Invoice delivery after a completed transaction
- Requesting information needed to complete an active service

**Marketing / Commercial (explicit consent required under Article 398, Electronic Communications Law 2024):**
- Declined service recovery outreach
- Seasonal campaign offers
- Leasing renewal offers
- Post-warranty retention campaigns
- Any promotional pricing communication

### Consent Data Requirements
The platform must store for each customer and channel:
- Consent status (yes/no/withdrawn)
- Consent purpose (transactional / marketing / both)
- Consent timestamp
- Consent source (how it was obtained — service visit, web form, verbal)
- Opt-out timestamp and method if applicable

This must be queryable before every outbound marketing communication is triggered.
