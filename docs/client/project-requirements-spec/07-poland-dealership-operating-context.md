# 7. Poland Dealership Operating Context

**Title:** Real-World Dealership Workflows and Poland-Specific Operating Context

## Purpose

This document explains how an automotive dealership typically works in Poland and Europe, especially around customer communication, sales, aftersales, service, registration, insurance, and dealer management systems.

It is intended to give the product team enough real-world context to design workflows, dashboards, KPIs, and AI handoff behavior for the Polish market.

This is a product and workflow document, not legal advice. Compliance-sensitive flows should be reviewed with Polish counsel before production.

## Executive Summary

A Polish dealership is usually not just a showroom. It is a combined business made of:

* new vehicle sales
* used vehicle sales
* financing, leasing, and insurance coordination
* aftersales service
* warranty and recall handling
* parts sales and parts logistics
* customer communication across phone, email, SMS, website forms, marketplace leads, and in-person visits

For the dealership owner or general manager, the dealership is a revenue machine with several leak points:

* missed sales calls
* slow lead follow-up
* poor test-drive conversion
* poor service booking conversion
* lost customers after warranty or first service
* low workshop utilization
* advisors overwhelmed by phone calls
* customers chasing status updates
* weak visibility into why leads or service opportunities were lost

The Customer Revenue Engine should therefore act as a communication, conversion, and operational visibility layer across the dealership.

## Key Polish Market Concepts

### Dealer Management System

A Dealer Management System, or DMS, is the dealership's operational system of record. In real dealerships, it may be a single integrated platform or a patchwork of tools connected to OEM systems, accounting, parts, CRM, and scheduling.

Typical DMS data includes:

* customers
* vehicles
* VINs
* service history
* repair orders
* invoices
* parts inventory
* technician labor
* warranty claims
* appointment records
* vehicle stock
* customer consents and communication history, depending on setup

In practice, the DMS is often strongest for invoicing, repair orders, parts, and service history. CRM systems are often stronger for leads, sales pipeline, campaigns, and follow-up tasks. Scheduling may be inside the DMS, inside an OEM tool, or handled separately.

Product implication: the platform should not assume every dealer has clean real-time API access to one perfect system. It needs integration modes:

* direct read/write integration
* read-only integration
* file import/export
* email or staff task fallback
* manual dashboard workflow
* semi-automated booking request rather than confirmed booking

### ASO and Independent Service

In Poland, authorized service centers are often referred to as **ASO** from "Autoryzowana Stacja Obslugi." These are OEM-authorized workshops connected to a brand's standards, warranty rules, diagnostic tools, and service campaigns.

ASO workflows are usually more structured than independent workshops because they must follow OEM requirements for:

* warranty repair approvals
* recall campaigns
* maintenance intervals
* labor codes
* original parts
* quality checks
* customer satisfaction surveys

Product implication: an AI assistant should be careful with warranty, recall, repair timing, and pricing questions. It can collect context and explain next steps, but should escalate when a confirmed technical or commercial decision is needed.

### CEPiK

CEPiK is Poland's central vehicle and driver records system. It supports public and administrative services related to registered vehicles, technical inspections, insurance status, and vehicle history.

Important product implications:

* Vehicle identity matters. VIN, registration number, make, model, and year should be captured cleanly.
* Used-car customers may ask about vehicle history, mileage, inspection, accident, theft, or insurance signals.
* Dealership staff may rely on government and insurer data alongside internal records.
* The product should distinguish between dealership-owned records and external official records.

### OC Insurance

OC is mandatory motor third-party liability insurance. A vehicle generally cannot be driven legally without valid OC, and for dealer-assisted registration the vehicle must be insured before or at registration.

Product implication: during new vehicle delivery, registration, handover, or test-drive discussions, the assistant must not imply that a customer can drive away without registration and insurance readiness.

### Dealer-Assisted Registration

Poland allows a buyer to register a new vehicle through the selling dealership when the dealer has the required authorization and access to the relevant government electronic registration process. An authorized dealership representative may submit the registration application and handle temporary registration outputs depending on the selected flow.

Product implication: registration is part of the delivery workflow, not just a government task outside the dealership. A dealership AI assistant may need to collect missing customer details, remind staff about documents, and update the customer on registration status, but should avoid promising timing unless the dealership has confirmed it.

### Leasing and Company Buyers

Poland has a strong company-car and leasing culture. Many new vehicles are purchased or used by businesses, with the leasing company often being the legal owner.

Product implication: the sales workflow must support:

* private buyer
* sole trader / business buyer
* leasing company as owner
* fleet buyer
* company decision-maker separate from end driver

This affects registration authority, invoicing, delivery, insurance, consent, and who receives status updates.

## Real-World Customer Communication Patterns

### Common Channels

Polish dealership customers commonly communicate through:

* phone calls to reception, sales, service, or a named advisor
* website contact forms
* importer or OEM campaign lead forms
* third-party or marketplace leads for used cars and in-stock vehicles, where relevant
* email for formal quotes, documents, invoices, and confirmations
* SMS for reminders and quick updates
* in-person visits
* chat widgets, Messenger, or WhatsApp in some dealerships

Phone remains highly important for urgent service questions, appointment scheduling, parts availability, and sales inquiries. Email is important for offers and documents. SMS is practical for reminders and simple status updates.

Product implication: the system should treat phone, SMS, chat, and email as parts of one conversation rather than separate threads.

### Language Expectations

The default customer-facing language should be Polish. However, many dealerships may also encounter:

* English-speaking customers
* Ukrainian-speaking customers
* German-speaking import/export or used-car customers

Product implication: multilingual support is not only a nice-to-have. For Polish dealerships, at least Polish and English should be considered early, with Ukrainian likely valuable in many cities.

### Consent and Marketing Contact

Transactional communication is different from marketing communication.

Examples of transactional communication:

* confirming an appointment requested by the customer
* reminding about a booked service visit
* answering a customer question
* sending a status update for an active repair order
* requesting missing information needed to complete a transaction

Examples of marketing or commercial outreach:

* promotional service campaigns
* sales nurturing without an active customer request
* trade-in campaigns
* declined-service recovery campaigns
* seasonal tire campaigns
* new-model offers

Product implication: the platform needs a consent and preference layer before outbound marketing, not only a generic "send SMS" capability. It should store channel, purpose, timestamp, source of consent, and opt-out status.

## New Car Sales Workflow in Poland

### Actors

* customer or company buyer
* sales representative
* sales manager
* finance and insurance specialist
* leasing provider or bank
* registration/admin staff
* delivery specialist
* OEM/importer systems
* CRM and DMS

### Typical Flow

1. Lead arrives

   A customer contacts the dealership through phone, website form, OEM/importer lead, marketplace ad, email, chat, referral, or walk-in.

2. Lead qualification

   The salesperson identifies:

   * model and trim interest
   * new stock vs factory order
   * budget
   * finance or leasing interest
   * trade-in vehicle
   * purchase timeline
   * private vs company buyer
   * test-drive need

3. Availability and offer

   The dealer checks stock, demo cars, incoming pipeline, OEM allocation, or factory-order availability. The salesperson prepares an offer, often including:

   * vehicle price
   * optional equipment
   * discount or campaign terms
   * financing or leasing estimate
   * insurance package
   * trade-in estimate
   * expected delivery date

4. Test drive

   The customer may book a test drive. This needs car availability, staff availability, driver's license validation by staff, and sometimes demo-car insurance rules.

5. Negotiation and reservation

   The customer may reserve a stock vehicle or place an order. The dealer may request a deposit or signed order form depending on dealership policy.

6. Financing, leasing, and documents

   If financing or leasing is involved, the dealership coordinates bank/leasing approval, company documents, identity details, invoice data, and contract paperwork.

7. Registration and insurance readiness

   For a new car bought from a Polish showroom, the vehicle should be registered before the customer drives away. The dealership may assist with registration if authorized. OC insurance must be arranged before road use.

8. Delivery and handover

   The dealership prepares the car, completes pre-delivery inspection, confirms payment/financing, verifies registration and insurance, schedules handover, explains vehicle features, and collects signatures.

9. Post-sale follow-up

   The dealership may ask for feedback, trigger OEM satisfaction surveys, introduce service plans, and remind the customer about first service or seasonal tire needs.

### AI Opportunities

* immediate lead response
* missed sales call recovery
* test-drive scheduling
* lead qualification before salesperson callback
* document checklist reminders
* delivery readiness updates
* financing handoff reminders
* post-sale service retention messaging

### AI Guardrails

The assistant should not independently confirm:

* final vehicle availability
* final price
* financing approval
* exact delivery date
* registration completion
* insurance coverage
* trade-in value

It can say that the dealership will confirm these items, or that the latest confirmed dealership record says a certain status.

## Used Car Sales Workflow

### Typical Flow

1. Vehicle sourcing

   Used vehicles may come from trade-ins, lease returns, buy-ins, auctions, demonstrators, or dealer group transfers.

2. Intake and appraisal

   Staff inspect the vehicle, verify documents, check VIN, assess technical condition, estimate reconditioning cost, and set pricing.

3. Reconditioning

   The car may need mechanical work, detailing, tires, inspection, photos, or warranty package preparation.

4. Listing and lead generation

   The vehicle is listed on the dealer website and marketplaces. Leads arrive by phone, email, forms, or chat.

5. Customer qualification

   The salesperson captures budget, trade-in interest, finance need, urgency, and whether the customer wants a viewing or test drive.

6. Viewing and test drive

   The customer visits the dealership, inspects the vehicle, asks about history, technical condition, warranty, financing, and trade-in.

7. Sale, payment, registration, and insurance

   The flow depends on whether the car is already registered in Poland, whether plates stay with the vehicle, whether the buyer is private or company, and whether financing/leasing is involved.

### AI Opportunities

* answer common listing questions
* capture customer intent
* schedule viewing or test drive
* remind salesperson about hot leads
* send vehicle details and documents that are approved for sharing
* recover missed calls on high-intent listings

### AI Guardrails

The assistant should not invent:

* accident history
* mileage claims
* service history
* ownership history
* warranty scope
* technical condition

It should use only verified dealership records or route the question to staff.

## Service Department Workflow

### Actors

* customer
* receptionist or BDC
* service advisor
* service manager
* technician
* parts department
* warranty administrator
* cashier/invoicing
* DMS / scheduler / OEM service system

### Typical Booking Flow

1. Customer contacts dealership

   The customer calls, messages, submits a form, or visits in person.

2. Customer and vehicle identification

   Staff capture phone number, name, registration number, VIN if available, vehicle model, mileage, and service history.

3. Intent classification

   Common intents include:

   * periodic maintenance
   * warranty repair
   * diagnostic issue
   * recall or service campaign
   * tire change or storage
   * inspection before travel
   * bodywork or accident repair
   * repair status question
   * parts inquiry

4. Availability check

   Availability depends on:

   * opening hours
   * advisor capacity
   * technician skill
   * bay capacity
   * service duration
   * parts availability
   * loaner or replacement car availability
   * customer waiting vs drop-off
   * seasonal demand, especially tire season

5. Appointment confirmation

   The customer receives date, time, location, expected duration, drop-off instructions, documents needed, and whether the appointment is confirmed or only requested.

6. Reminder sequence

   The dealership sends reminders by SMS, phone, email, or app depending on consent and workflow.

### AI Opportunities

* answer calls during peak periods
* recover missed service calls by SMS
* collect vehicle and issue details before staff review
* suggest appointment slots when system authority allows
* create appointment requests when full booking authority is unavailable
* send reminders and pre-visit instructions
* route complex, warranty, or upset-customer cases to staff

## Repair Order and Workshop Flow

1. Vehicle arrival

   Customer drops off the vehicle. Advisor confirms the concern, mileage, contact details, authorization scope, and communication preference.

2. Repair order creation

   Advisor opens a repair order in the DMS/OEM service system.

3. Diagnosis or maintenance

   Technician performs inspection, maintenance, diagnosis, or repair.

4. Additional work approval

   If extra work is found, the advisor contacts the customer for approval. This may include price, parts availability, safety urgency, warranty coverage, and timing.

5. Parts handling

   If parts are unavailable, staff may order them and reschedule or keep the vehicle depending on the case.

6. Status updates

   Customers often call because they have not received updates. This creates major advisor workload.

7. Completion and payment

   Customer is notified, invoice is prepared, payment is made, and the vehicle is released.

8. Follow-up

   The dealership may collect feedback, ask for review, send satisfaction survey reminders, or schedule future service.

### AI Opportunities

* proactive status updates when repair order status changes
* answer "is my car ready?" using confirmed DMS status
* request approval for clearly structured work only when business rules allow
* collect customer responses for advisor review
* reduce inbound calls to advisors

### AI Guardrails

The assistant should not independently approve:

* safety-critical repair advice
* warranty eligibility
* final repair cost
* completion promises
* legal liability questions
* technical diagnosis beyond approved scripts

## Parts Workflow

### Typical Flow

1. Customer asks for a part by phone, message, email, or in person.
2. Staff identifies the vehicle using VIN or registration number.
3. Parts staff confirms the exact part number through OEM catalog or DMS.
4. Staff checks availability, price, delivery date, and whether prepayment is required.
5. Customer orders, collects, or schedules installation.

### AI Opportunities

* collect VIN, vehicle model, and part description
* create structured inquiry for parts staff
* send pickup or availability updates
* route technical fitment questions to staff

### AI Guardrails

The assistant should not guarantee part fitment or availability unless that comes from a confirmed parts system response.

## Seasonal Polish Service Patterns

The platform should support seasonal peaks, especially:

* winter/summer tire change periods
* pre-holiday travel checks
* winter battery and heating issues
* air-conditioning service before summer
* inspection and maintenance before long trips
* recall/service campaign bursts

Product implication: appointment availability and staffing pressure are not constant. The dashboard should show demand spikes and missed-call spikes by service category.

## Integration and Fallback Modes

Because dealerships vary widely, every core workflow should have an authority level.

### Booking Authority Levels

* **Confirmed booking:** the system can create or update an appointment in the scheduling system.
* **Tentative booking:** the system can hold or propose a slot pending staff confirmation.
* **Booking request:** the system captures preferred dates and sends a task to staff.
* **Callback only:** the system captures intent and routes to a person.

### Status Authority Levels

* **Live DMS status:** the system can read current repair order status.
* **Advisor-updated status:** staff update status manually in dashboard.
* **Message capture only:** the system captures the customer's question and asks staff to respond.

### Sales Authority Levels

* **CRM write:** the system can create/update a lead and task.
* **CRM read/write plus stock:** the system can verify inventory and lead state.
* **Manual lead queue:** the system captures lead details for staff review.

Product implication: the UI should always tell staff and managers what level of automation was used. This prevents the dashboard from claiming "bookings created" when the system only created "booking requests."

## Data the Platform Should Capture

### Customer

* name
* phone
* email
* preferred language
* preferred channel
* consent by channel and purpose
* private or company context

### Vehicle

* registration number
* VIN
* make
* model
* year
* mileage
* ownership or user relationship
* service history reference

### Sales Lead

* source
* vehicle interest
* budget
* financing/leasing interest
* trade-in interest
* urgency
* test-drive request
* assigned salesperson
* next action
* status

### Service Request

* service type
* symptoms or reason
* requested dates
* appointment status
* advisor
* parts dependency
* warranty/recall flag
* escalation reason

### Conversation

* channel
* language
* intent
* summary
* transcript
* outcome
* handoff owner
* unresolved tasks
* customer sentiment
* compliance state

## Workflow Table

| Workflow | Real-world owner | Systems involved | Common failure | AI/product opportunity |
| --- | --- | --- | --- | --- |
| Inbound sales lead | Sales rep / sales manager | CRM, telephony, website forms | Missed call or slow reply | Immediate response, qualification, callback/test-drive booking |
| New car order | Sales rep / sales admin | CRM, OEM system, DMS, finance/leasing | Poor delivery visibility | Document reminders, status updates, handover preparation |
| Test drive | Sales rep | CRM, calendar, stock/demo vehicle list | No-show or car unavailable | Booking confirmation, reminders, staff alerts |
| Service booking | Service advisor / BDC | Scheduler, DMS, telephony | Call overload, wrong slot | Intent capture, slot proposal, booking request or confirmed booking |
| Missed service call | Service manager / BDC | Telephony, SMS, CRM/DMS | Customer calls competitor | Automatic SMS recovery within minutes |
| Repair status | Service advisor | DMS, repair order system | Advisors interrupted by calls | Proactive updates and basic status answers |
| Additional repair approval | Service advisor | DMS, parts, pricing | Customer delay, missed approval | Structured approval request, advisor handoff |
| Parts inquiry | Parts department | Parts catalog, DMS, inventory | Missing VIN, wrong part | Collect VIN/details, route clean task |
| Post-service follow-up | Service manager | DMS, CRM, SMS/email | No feedback loop | CSAT, issue escalation, next-service reminders |
| Declined service recovery | Service manager / owner | DMS, CRM, consent system | Deferred revenue lost | Timed compliant outreach and rebooking |

## Product Design Consequences

The Poland version of the platform should be designed around these principles:

1. **Polish-first communication**

   Polish should be the default operating language. English support should be available. Ukrainian should be considered for later expansion.

2. **Clear booking authority**

   The customer and staff must know whether an appointment is confirmed, tentative, requested, or waiting for callback.

3. **Consent-aware outbound messaging**

   Transactional messages and marketing messages should be handled differently.

4. **DMS and CRM realism**

   The system should work even if a dealership has incomplete integrations.

5. **Manager visibility**

   Every automated interaction should produce a measurable outcome: recovered call, booked appointment, lead qualified, handoff created, customer updated, or lost opportunity.

6. **Human handoff as a first-class workflow**

   Staff queues, ownership, SLA, and unresolved issues should be visible. Handoff should not mean "send an email and hope."

7. **Do not overpromise**

   The assistant should separate confirmed facts from pending confirmation, especially for vehicle availability, prices, financing, registration, parts, warranty, and repair completion.

## Open Questions for Poland Discovery

These should be validated with one or more Polish dealership operators:

* Which DMS platforms are most common in the target dealerships?
* Is scheduling handled inside the DMS, OEM portal, external calendar, or manually?
* Do dealers already use SMS reminders, and through which provider?
* Do dealers have central BDC teams or does each advisor answer calls directly?
* What share of sales leads come from website forms, importer/OEM campaigns, phone calls, and walk-ins?
* How often do dealers assist with registration through the government electronic dealer-registration process?
* Do staff use WhatsApp or Messenger officially, informally, or not at all?
* What consent records already exist, and where are they stored?
* Which customer languages matter most for the target region?
* What KPIs does the dealership owner already review weekly?

## Source Notes

* Gov.pl: vehicle registration by a dealership representative, including required buyer/vehicle data, authorization, temporary registration, and insurance before registration: https://www.gov.pl/web/gov/zarejestruj-pojazd-za-posrednictwem-salonu-sprzedazy
* Gov.pl: general vehicle registration process, required ownership documents, technical inspection context, temporary registration, and registration obligations: https://www.gov.pl/web/gov/zarejestruj-pojazd
* Gov.pl / CEPiK: Central Vehicle and Driver Register, vehicle data, public services, vehicle history, technical inspection, insurance, and APIs/statistics: https://www.gov.pl/web/cepik and https://www.gov.pl/web/cyfryzacja/system-informatyczny-centralnej-ewidencji-pojazdow-i-kierowcow-si-cepik-
* UODO: GDPR legal basis and right to object context for direct marketing and contract-related processing: https://uodo.gov.pl/en/553/1986
* Sejm official legal text: Electronic Communications Law, Article 398, covering prior consent for sending commercial information, including direct marketing, through automatic calling systems or telecommunications terminal equipment: https://api.sejm.gov.pl/eli/acts/DU/2024/1221/text.html
* Electronic Communications Law commentary: plain-language overview of the Article 398 consent change, effective from November 10, 2024: https://kancelariamadejczyk.biz/en/commercial-information-under-the-new-electronic-communications-law/
* PZPM/KPMG reports page: Polish automotive market reports based on recent registrations, statistics, financial services, retail, and production data: https://www.pzpm.org.pl/en%2C/Automotive-market/Reports
