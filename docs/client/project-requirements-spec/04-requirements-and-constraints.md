# **4\. Requirements and Constraints Document**

**Title:** Functional Constraints and Integration Assumptions

## **Functional Requirements**

The platform must:

* support inbound and outbound communication across phone, SMS, and chat  
* automate appointment booking, reminders, updates, and follow-ups  
* escalate to humans when needed  
* capture and log interaction outcomes  
* support configurable dealership workflows  
* provide reporting on booking and communication KPIs

## **Business Constraints**

* dealership processes differ by location and brand  
* service hours and staffing vary by day  
* appointment availability may depend on bay capacity, advisor assignment, service type, or shop rules  
* some interactions require human approval  
* upsell and declined service messaging must be carefully timed and branded

## **Integration Assumptions**

The system may need to integrate with:

* DMS  
* service scheduling systems  
* CRM  
* telephony providers  
* SMS provider  
* website chat  
* parts/inventory systems  
* reporting / BI layer

Where direct integrations are unavailable, the system should support operational fallback modes such as lead capture, callback requests, manual review queues, or semi-automated workflows.

## **Compliance and Consent**

The product should support:

* opt-in / opt-out messaging controls  
* compliant SMS practices  
* communication logging  
* configurable message templates  
* auditability of key customer interactions

## **Escalation Rules**

The system must hand off to humans when:

* customer sentiment is negative or frustrated  
* request involves unusual repair complexity  
* pricing, warranty, or liability questions exceed predefined scope  
* live availability or system confidence is insufficient  
* the customer explicitly asks for a human

## **Brand and Tone Constraints**

The assistant should:

* sound professional, helpful, and concise  
* avoid robotic language  
* be dealership-specific where possible  
* never overpromise on timing, repair completion, or part availability  
* clearly distinguish between confirmed facts and pending confirmation

## **Edge Cases**

The product must account for:

* after-hours requests  
* emergency breakdown or towing situations  
* recall-related inquiries  
* warranty questions  
* unavailable parts  
* duplicate appointment attempts  
* customer with incomplete vehicle data  
* rescheduling close to appointment time  
* multilingual customers  
* poor call audio / partial information

## **Non-Functional Expectations**

The platform should aim for:

* fast response times  
* high uptime  
* conversation traceability  
* configurable business rules  
* secure handling of customer information  
* easy deployment across dealership groups and single rooftops

## **Sales Communication Constraints (NEW)**

* AI must not misrepresent:  
  * vehicle availability  
  * pricing  
  * financing  
* AI must clearly represent dealership (not fake human identity unless configured)  
* AI must log all conversations per lead  
* rep escalation must be instant and seamless  
* rep availability states must be configurable  
* system must support lead routing logic  
* follow-ups must respect customer consent

## **Additional Requirements**

* support both service AND sales workflows  
* unified conversation history across channels  
* prioritization of high-intent leads  
* CRM sync where available 

