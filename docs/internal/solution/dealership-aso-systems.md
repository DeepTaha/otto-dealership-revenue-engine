# Dealership + ASO Systems Overview (Poland / Europe)

## Core Concept

Modern dealership and ASO (Authorized Service Organization) setups are **not built around a single system**. Instead, they rely on multiple specialized systems:

- **DMS (Dealer Management System)** → Operational truth
- **CRM (Customer Relationship Management)** → Customer interaction layer
- **OEM Systems** → Warranty, recalls, technical data
- **Insurance Systems** → Damage/accident claims

---

# 1. Key System Responsibilities

## DMS (Dealer Management System)
**Primary system of record for operations and vehicles**

Handles:
- Vehicle data (VIN, mileage, service history)
- Repair Orders (RO)
- Workshop operations
- Technician scheduling
- Parts inventory and ordering
- Billing and invoices
- Warranty claim submissions (to OEM)

👉 Think: **“What is happening to the car?”**

---

## CRM (Customer Relationship Management)
**Manages customer lifecycle and communication**

Handles:
- Leads and customer profiles
- Appointment booking interfaces (call/web/chat)
- Reminders (service due, appointment, follow-ups)
- Campaigns (upsell, retention)
- Call center / voice agent workflows
- Customer communication history

👉 Think: **“How do we interact with the customer?”**

---

## OEM Systems (Manufacturer)
Handles:
- Warranty validation and approvals
- Recall campaigns
- Technical service bulletins
- Official labor operations
- Parts catalog integration

👉 Think: **“Is this covered by the manufacturer?”**

---

## Insurance Systems
Handles:
- Accident/damage claims
- Policy validation
- Adjuster decisions
- Payout approvals

👉 Think: **“Is this damage covered financially?”**

---

# 2. Correct Responsibility Mapping

| Use Case | System |
|----------|--------|
| Part availability | DMS |
| Part ETA / order status | DMS |
| Service due / overdue | DMS (source), CRM (follow-up) |
| Appointment scheduling | DMS (execution), CRM (interface) |
| Appointment reminders | CRM |
| Warranty claim | DMS + OEM |
| Insurance claim | Insurance + DMS (execution) |

---

# 3. Key Distinctions (Critical)

## Warranty vs Insurance

**Warranty**
- Covers defects/failures
- Managed via OEM
- Submitted through DMS

**Insurance**
- Covers damage/loss (accidents, theft, etc.)
- Managed by insurer
- Dealer/ASO executes repairs

---

# 4. Data Model Overview

## Core Entities

### Customer
- Customer ID
- Contact details
- Preferences
- Role (retail, fleet, leasing contact)

### Vehicle
- VIN
- Registration
- Make/model
- Mileage
- Warranty status
- Service schedule

### Customer-Vehicle Relationship
- Owner / driver / lessee
- Time-based relationship

---

## Operational Entities

### Appointment
- Customer + Vehicle
- Scheduled time
- Service request
- Status

### Repair Order (RO)
- Central operational object
- Links customer + vehicle + work
- Tracks:
  - diagnosis
  - labor
  - parts
  - billing

---

## Workshop Execution

### Repair Operations
- Tasks within a repair order
- Labor time
- Technician assigned

### Technician
- Skills
- Certifications
- Availability

### Workshop Resources
- Bays
- Equipment

---

## Parts System

### Part
- Part number
- Stock level
- Location
- Compatibility

### Repair Order Parts
- Parts used in repair
- Quantity and cost
- Source (stock/order)

---

## Claims

### Warranty Claim
- Linked to repair order
- Submitted to OEM
- Approval status

### Insurance Claim
- Linked to vehicle (and often RO)
- Managed by insurer
- Approval/payout status

---

## CRM Layer

### CRM Case / Follow-up
- Triggered by DMS events
- Examples:
  - service due
  - missed appointment
  - post-service feedback
  - upsell opportunity

---

# 5. System Interaction Flow

## Appointment Flow

1. Customer contacts (CRM)
2. Appointment created → stored in DMS
3. Workshop executes (DMS)
4. CRM sends reminders and follow-ups

---

## Parts Flow

1. Part required (DMS / Repair Order)
2. Check stock (DMS)
3. Order if needed (DMS + OEM)
4. CRM may notify customer

---

## Warranty Flow

1. Issue diagnosed (DMS)
2. Repair order created
3. Claim submitted (OEM system)
4. Approval → repair completed

---

## Insurance Flow

1. Incident occurs
2. Claim filed (insurance)
3. Dealer/ASO estimates + repairs (DMS)
4. Insurer approves and pays

---

# 6. Architecture Summary
