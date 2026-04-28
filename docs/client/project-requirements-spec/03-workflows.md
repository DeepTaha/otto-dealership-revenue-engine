# **3\. Workflow Document**

**Title:** Operational Workflows – Service Center Communications

## **Workflow 1: Inbound Service Appointment Booking**

### **Current State**

Customer calls or messages the dealership to book a service appointment. During busy periods, calls go unanswered or customers wait too long. Booking quality depends on staff availability and consistency.

### **Desired Future State**

AI answers immediately, identifies the customer need, gathers necessary details, checks scheduling rules or availability inputs, and books or proposes appointment slots. If confidence is low or a complex issue is detected, the conversation is escalated to a human.

### **Key Steps**

* customer initiates call/SMS/chat  
* AI identifies service intent  
* AI collects vehicle and customer details  
* AI determines appointment type  
* AI offers available times or captures request  
* AI confirms booking  
* AI sends confirmation and reminder sequence  
* AI logs conversation and outcome

## **Workflow 2: Missed Call Recovery**

### **Current State**

Missed inbound calls may never be returned, or call-backs happen too late. This causes lost bookings and poor customer perception.

### **Desired Future State**

Any missed call triggers an automatic SMS follow-up within minutes, offering the customer a path to book, request a callback, or continue through chat.

### **Key Steps**

* missed call detected  
* system sends branded follow-up SMS  
* customer selects booking / callback / message option  
* AI continues conversation  
* unresolved cases route to staff queue

## **Workflow 3: Appointment Reminder and Confirmation**

### **Current State**

Reminders may be manual, inconsistent, or limited. No-shows reduce bay utilization and advisor productivity.

### **Desired Future State**

The system automatically sends reminders, obtains confirmations, supports rescheduling, and flags likely no-shows.

### **Key Steps**

* appointment scheduled  
* reminder sequence triggered based on timing rules  
* customer confirms / reschedules / asks question  
* system updates status  
* staff alerted when intervention is needed

## **Workflow 4: Service Status Updates**

### **Current State**

Customers call repeatedly for updates. Advisors spend time replying manually, often inconsistently.

### **Desired Future State**

The platform sends proactive updates at key service milestones and answers basic status questions automatically.

### **Key Steps**

* service order status changes  
* event triggers outbound update  
* customer receives SMS/chat update  
* customer can ask follow-up questions  
* escalations go to advisor if needed

## **Workflow 5: Parts Inquiry and Purchase**

### **Current State**

Parts requests are often handled manually by phone, leading to delays and missed opportunities.

### **Desired Future State**

AI captures parts requests, verifies basic details, communicates availability or next steps, and initiates purchase or handoff workflows.

### **Key Steps**

* customer requests part  
* AI captures vehicle/part context  
* system checks rules or inventory feed if available  
* AI responds with availability / next steps  
* purchase or staff handoff initiated

## **Workflow 6: Post-Service Follow-Up**

### **Current State**

After-service communication is inconsistent, limiting retention and review generation.

### **Desired Future State**

The system sends follow-up messages, collects feedback, prompts review requests, and triggers future maintenance workflows.

### **Key Steps**

* repair order closed  
* post-service message sent  
* feedback collected  
* issues escalated if negative  
* future outreach or next-service reminder scheduled

## **Workflow 7: Declined Service Recovery**

### **Current State**

Recommended but declined work often goes unmonitored and unrecovered.

### **Desired Future State**

Customers receive structured follow-up messaging reminding them of deferred work and encouraging rebooking.

### **Key Steps**

* declined work recorded  
* timed follow-up campaign triggered  
* AI explains relevance and urgency  
* customer books or requests more info  
* unresolved opportunities remain in nurture flow

## **Workflow 8: Sales Lead – Missed Call Recovery**

### **Current State**

Customer calls a sales rep. If not answered, the lead is often lost.

### **Future State**

Missed calls trigger immediate AI SMS follow-up.

### **Steps**

* missed call detected  
* SMS sent instantly  
* AI engages conversation  
* qualifies intent  
* books appointment or schedules callback  
* logs lead

---

## **Workflow 9: Sales Lead – AI Call Fallback**

### **Current State**

Unanswered calls \= dead end.

### **Future State**

Call routes to AI voice agent if rep unavailable.

### **Steps**

* call not answered  
* AI picks up  
* greets customer  
* identifies intent  
* captures lead info  
* offers next steps (test drive, callback)  
* escalates if needed

---

## **Workflow 10: Sales SMS / Chat Continuation**

### **Steps**

* customer messages dealership or replies  
* AI continues conversation  
* qualifies lead  
* schedules test drive or callback  
* syncs with rep

---

## **Workflow 11: Sales Rep Status Routing**

### **Rep States**

* available  
* busy  
* meeting  
* test drive  
* after hours  
* do not disturb

### **Behavior**

* AI adapts routing based on status  
* ensures no conversation is dropped

