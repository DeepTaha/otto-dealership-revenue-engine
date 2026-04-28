# S3. Data Systems Architecture

**Purpose:** Explains how data is structured, stored, and flows across a typical Polish/EU authorized dealership. This is the integration reality the platform must be designed around — what data is available where, what can be read or written, and where the gaps and failure points are.

---

## System Overview

A Polish authorized dealership (ASO) operates across three distinct system layers. None of them were designed to talk to each other seamlessly.

```
┌─────────────────────────────────────┐
│          OEM PORTAL LAYER           │  ← Importer-controlled, closed ecosystem
│  (Handelsplatz, BMW DCS, Ulysse)    │
└──────────────┬──────────────────────┘
               │ one-way or batch
┌──────────────┴──────────────────────┐
│      DMS (Dealer Management         │  ← Operational backbone, strongest data
│           System)                   │    on service/parts/vehicles/finance
└──────────────┬──────────────────────┘
               │ manual or custom middleware
┌──────────────┴──────────────────────┐
│      CRM (Customer Relationship     │  ← Sales/marketing layer, lead pipeline
│           Management)               │    consent records
└─────────────────────────────────────┘
```

The communication platform must integrate with all three layers while functioning usefully even when API access to one or more of them is unavailable.

---

## Layer 1: DMS (Dealer Management System)

### What It Is
The DMS is the dealership's system of operational record — the equivalent of an ERP in a manufacturing business. It handles every transactional event: opening and closing a repair order, issuing a VAT invoice, managing parts stock, recording technician labor, processing warranty claims. Under Polish fiscal and commercial law, many of these records are legally required to exist in a traceable system.

### Data Held in DMS

| Domain | Specific Data |
|---|---|
| Customers | Name, address, PESEL/NIP (Polish tax IDs), phone, email, vehicle ownership history, GDPR consent records (basic) |
| Vehicles | VIN, registration plate, make/model/year/engine, mileage at each visit, ownership chain, warranty status |
| Repair Orders (ROs) | RO number, open/close date, symptoms, diagnosis notes, labor lines, technician ID, actual vs. flagged hours |
| Parts | OEM part numbers, aftermarket alternatives (via TecDoc), stock levels, bin locations, supplier lead times, reorder points, pricing |
| Technician Labor | Clock-in/out, flat-rate vs actual hours, efficiency, job codes, bay assignment |
| Invoices | VAT invoices (faktura VAT), proforma, credit notes — all legally required under Polish fiscal law |
| Warranty Claims | OEM claim submissions, approval status, reimbursement rate, goodwill authorizations |
| Appointments | Scheduled ROs, advisor assignment, estimated duration, bay allocation, status |
| Vehicle Stock (new/used) | Age-on-lot, funding cost, reserve/sold status, location |
| Accounting | GL entries, accounts payable/receivable, cost of sales |
| Finance/Leasing | Contract reference, maturity date, leasing company name (critical for renewal outreach) |

### Data That Exists But Is Chronically Unused
- **Leasing contract maturity dates** — dealerships know exactly when every leasing contract ends. Almost none proactively initiate renewal contact.
- **Declined service items** — logged in every RO but never systematically actioned post-visit.
- **Service interval data** — DMS knows when a customer is due for service based on last visit mileage and typical interval. Not used for proactive outreach.
- **Mileage trends** — DMS captures mileage at every visit. Unusual patterns (high mileage, long gaps) signal customers at risk of lapse.

### Common DMS Providers in Poland/EU

| Provider | Market Presence | Notes |
|---|---|---|
| **Incadea (CDK Global Europe)** | Dominant in Poland for VW Group, BMW, Mercedes ASOs | SAP-based backend; web client on modern installs, thick Windows client on older; has REST API layer but access is licensed separately |
| **Keyloop (formerly CDK International / Kerridge)** | Western Europe, some Polish multi-brand groups | Cloud-first architecture; more modern API capabilities |
| **Reynolds & Reynolds** | Rare in Poland | Predominantly US; some Western EU presence |
| **OEM-native modules** | VW Group, BMW, Stellantis, Toyota | DMS features embedded in OEM portals (e.g., VW Handelsplatz for stock/ordering, BMW DCS for operations); these are overlays, not complete DMS replacements |
| **Local/legacy systems** | Smaller independent dealers | Polish-market systems (Quatro, DealerDesk) with limited API exposure |

### API and Integration Reality

**What is accessible:**
- Repair order status reads — available in most Incadea/Keyloop installs via API, though real-time webhooks are rare; polling (every 5–15 minutes) is more common
- Appointment schedule reads — available but capacity details may be excluded
- Vehicle/customer lookup by VIN or registration — available
- Parts availability queries — available but data freshness varies

**What is restricted or unavailable:**
- Write operations to DMS (creating ROs, updating appointment status) require elevated integration agreements and are contractually restricted by most vendors to avoid data integrity liability
- Financial data (margins, cost of sales) — almost never exposed to third parties
- Real-time inventory availability — batch sync is norm; actual stock may differ from reported
- Direct customer data export — restricted by vendor contract and GDPR

**Practical constraint:** DMS API access is licensed separately from the DMS software itself. Many dealerships have not purchased API access. Integrations using file-based exchange (nightly CSV/SFTP exports) are common and must be supported as a fallback.

---

## Layer 2: CRM (Customer Relationship Management)

### What It Is
The CRM manages the customer relationship layer — pre-sale lead nurturing, pipeline tracking, communication history, and marketing campaigns. It is the operational hub for sales reps and BDC teams, not for service advisors or parts staff.

### Data Held in CRM

| Domain | Specific Data |
|---|---|
| Sales Leads | Source (OEM portal, Otomoto, web form, phone), stage, assigned salesperson, vehicle interest, budget, leasing/finance intent, trade-in interest, urgency, next action |
| Pipeline | Deal stage, deal value, expected close date, discount approvals |
| Communication History | Call logs (manual entries), email threads, SMS records, meeting notes |
| Follow-up Tasks | Scheduled callbacks, outstanding actions, overdue items |
| Customer Profiles | Contact details, preferences, GDPR consent by channel and purpose |
| Marketing Campaigns | Campaign membership, outreach history, engagement metrics |
| Test Drives | Scheduled test drives, vehicle assigned, outcome |
| CSI Feedback | Survey responses (often pulled from OEM portal into CRM) |

### Common CRM Solutions in Polish ASOs

| Provider | Situation | Notes |
|---|---|---|
| **OEM-mandated CRMs** | Used by all authorized dealers — non-optional | VW Group mandates CROSS/VW CRM; BMW mandates iLead/NWBA; Stellantis has its own. These receive importer-routed leads. Closed APIs, controlled by OEM. |
| **Salesforce** | Larger multi-brand dealer groups | Open API, highly configurable; requires custom DMS integration work |
| **Microsoft Dynamics 365** | Enterprise dealer groups | Strong in groups with Microsoft infrastructure; DMS connector ecosystem exists |
| **HubSpot** | Smaller independent dealers | Rare in authorized networks |
| **GetResponse** | Email marketing layer | Polish-headquartered, widely used in Poland for campaign emails alongside the CRM |

### API Reality for CRM
- OEM-mandated CRMs: third-party API access requires OEM-level certification, which is a lengthy and brand-specific process. Practically inaccessible without OEM partnership.
- Independent CRMs (Salesforce, Dynamics): full API access available; well-documented; reliable write operations for lead creation, task creation, activity logging.
- Lead ingestion (write to CRM) is the most reliable integration path regardless of CRM type.

---

## Layer 3: OEM Portal Layer

### What It Is
OEM brand portals sit between the national importer and the dealership. They are not DMS or CRM replacements — they are data exchange layers that enforce OEM standards, distribute leads, manage vehicle allocation, and control warranty and compliance data.

Examples: VW Group Handelsplatz, BMW DCS (Dealer Communication System), Stellantis Ulysse, Toyota Dealer Portal.

### Data Flowing Down to Dealership (OEM → Dealer)
- Vehicle allocation lists and order confirmations
- Recall and Technical Service Bulletin (TSB) notices
- Warranty labor time schedules and reimbursement rates
- OEM-generated leads (from national OEM websites and brand campaigns)
- CSI survey results and scores
- Campaign materials, pricing updates, dealer-specific bonus structure

### Data Flowing Up from Dealership (Dealer → OEM)
- Warranty claims (submitted through portal, validated against DMS RO data)
- Vehicle registration/sales reports (feeds OEM national sales statistics)
- Service campaign completion reports
- Customer satisfaction responses

### Third-Party Access
OEM portals are closed ecosystems by design. Direct third-party API access requires formal OEM partner certification — a months-long, brand-specific, and often expensive process. For this platform, OEM portal integration is a post-V1 consideration. Near-term, the platform should capture what data the dealership manually receives from OEM portals (e.g., recall notifications, CSI scores) without attempting to access portals directly.

---

## The Integration Gap: DMS and CRM Do Not Talk

This is the most significant structural weakness in Polish/EU dealership data architecture, and the one that most directly affects the platform's design.

### What This Means in Practice

| Question | Reality |
|---|---|
| Is customer data duplicated? | Yes — universally. Customer exists in DMS (as a payer/vehicle owner) and CRM (as a lead/contact) as separate, unlinked records |
| How is identity resolved? | Manually, using phone number or name as a fuzzy match. PESEL/NIP rarely synced. Duplicates common. |
| Do service records sync to CRM? | Not automatically. Some groups run nightly batch exports. Real-time sync requires custom middleware. |
| Do CRM leads connect to service history? | Almost never. A sales rep cannot see a customer's service history without switching to a completely different system. |
| What data is reliably siloed? | RO history, parts purchases, warranty, mileage → DMS only. Lead source, pipeline stage, campaign history → CRM only. |

### Common Failure Patterns
- Customer changes phone number with service advisor → CRM never updated → marketing SMS fails delivery
- Sold vehicle still assigned to previous owner in CRM → wrong owner receives service reminders
- Marketing sends seasonal tire campaign to a customer whose car was written off six months prior
- Leasing renewal contact sent to fleet manager instead of driver (because the DMS leasing company field was populated but the driver contact wasn't)
- Customer phones about their repair order (visible in DMS) after sales rep logged a CRM activity → neither the advisor nor the rep has a complete picture

---

## Additional Systems

### Parts Catalog (TecDoc)
TecDoc is the pan-European standard for aftermarket parts lookup, maintained by TecAlliance. It maps vehicle applications (by make/model/engine) to part numbers across hundreds of suppliers. DMS parts modules in EU typically have a TecDoc integration for cross-referencing OEM part numbers with aftermarket alternatives. Access is via licensed API or local database sync. Relevant for the platform when handling parts inquiry workflows.

### Scheduling Systems
Usually embedded in the DMS service module. Some dealers use standalone tools (myCloudDoor, AutoIDentity) that integrate with DMS to enable genuine online booking. Quality varies significantly. For the platform, the scheduler is the critical write target for appointment creation.

### Telephony / PBX
Largely unintegrated with DMS or CRM. Most Polish ASOs use VoIP PBX systems (hosted providers like Thulium, Zadarma, or Asterisk-based). Calls are not automatically logged to either system. Call recordings exist on the PBX but require manual effort to associate with a customer record. This is why the platform must own the call record — it cannot rely on the existing telephony infrastructure to do it.

### SMS and Email Providers
- Transactional SMS: DMS-native modules or SMS gateways (SMSAPI.pl, SerwerSMS — both widely used in Poland)
- Marketing email: GetResponse (Polish, widely used locally), Mailchimp, or OEM CRM email
- The platform replaces or augments these for AI-handled interactions; does not need to replace them for DMS-native transactional messages

### Lead Marketplaces

| Platform | Market Share (Poland) | Lead Delivery Method |
|---|---|---|
| Otomoto.pl | Dominant — ~80% of used car inquiries | Email notification + portal dashboard; CRM connectors available via API for some CRMs |
| AutoScout24 | Smaller, growing | Email + API lead push |
| Mobile.de | Niche (cross-border, German-used cars) | Email + API |
| OEM national websites | New car leads | Routed through OEM importer portal → dealer CRM |

Lead deduplication across these sources is a persistent problem — the same customer inquiring via Otomoto, the OEM website, and phone generates three separate records with no automatic consolidation.

---

## Integration Architecture for This Platform

Given the fragmentation above, the platform must support multiple integration tiers and function usefully at every level.

### Tiered Integration Model

| Tier | DMS Integration | CRM Integration | Platform Behavior |
|---|---|---|---|
| **Tier 1 (Full)** | Read + Write via API | Read + Write via API | Confirmed bookings, live status, auto lead creation, full sync |
| **Tier 2 (DMS Read + CRM Write)** | Read-only API | Write API | Status answers + proactive updates; booking requests (not confirmed); lead capture |
| **Tier 3 (CRM Write Only)** | File sync or none | Write API | Lead capture, task creation; no DMS visibility; AI operates on captured context only |
| **Tier 4 (Standalone)** | None | None | All interactions captured to platform's own data store; staff review queue for all actions |

Every workflow must degrade gracefully to Tier 4 without breaking the customer experience. The difference between tiers is the quality of information available and the degree of automation achievable — not whether the platform works at all.

### Customer Identity Resolution Strategy
Given duplicate records across DMS and CRM, the platform should maintain its own identity layer using:
- **Primary key:** Phone number (most reliably consistent across systems in Poland)
- **Secondary keys:** Email, VIN/registration, name
- **Composite match:** Phone + VIN for service context; Phone + lead source for sales context
- **Conflict resolution:** When records conflict, present both to staff with a merge suggestion; never auto-merge without human confirmation

### What the Platform Will Own
The platform becomes the authoritative record for:
- Every AI-handled conversation (voice transcript + SMS thread)
- AI-attributed bookings and outcomes
- Consent records for platform-initiated outreach
- Real-time communication state per customer

This data should be queryable for the reporting dashboard independently of DMS or CRM availability.
