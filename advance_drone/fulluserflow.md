# AccelUAV on Odoo 18 Enterprise – Full User Flow

One drone journey, from the first enquiry to after-sales, with every step done by the right person.
Everything below exists in the `accel_demo` database. Custom menus were built in the module `advance_drone`; everything else is standard Odoo Enterprise (configured).

> **Note – single administrator group.** The module now has ONE access group (Settings → Users → Advance Drone → Administrator).
> The 15 role users shown below (and their per-role landing pages / "only WH-1" style rules) were the earlier multi-user demo.
> In the admin-only demo, every step marked for a named user is done by the `admin` user, who sees all dashboards and all steps.
> The order of the steps and the fields to fill are unchanged.

---

## 0. Before you start

| Item | Value |
|---|---|
| URL | http://localhost:8099 |
| Database | `accel_demo` |
| Admin login | `admin` / `admin` (full access to every business model) |
| All demo users | `name@accel-demo.com` / `demo123` |
| Start the server | see `README.md` (`accel_demo.conf`, port 8099) |
| After a code change | restart the server and press **Ctrl+Shift+R** in the browser |

### Users, roles and where they land after login

| User | Role | Lands on dashboard |
|---|---|---|
| rajesh.menon | Managing Director | Management |
| priya.nair | Sales & Tender Manager | Sales & Tenders |
| suresh.reddy | Supply Chain / Purchase | Purchase & Vendors |
| anil.kumar | Stores In-charge WH-1 | Stores & Inventory |
| kavitha.rao | Stores In-charge WH-2 | Stores & Inventory |
| vikram.singh | Production Manager | Production |
| ramesh.yadav | Shop-floor Operator | Production |
| sunita.sharma | QC In-charge | Quality |
| meera.iyer | R&D Head | R&D, Engineering & Test |
| arjun.varma | R&D / Design Engineer | R&D, Engineering & Test |
| karan.malhotra | Flight Test Engineer | R&D, Engineering & Test |
| mohan.das | Service / AMC Manager | After-sales, AMC & Warranty |
| imran.sheikh | Field Engineer | After-sales, AMC & Warranty |
| deepak.joshi | Finance / Accounts Manager | Finance |
| anjali.desai | HR Manager | People & HR |

Every dashboard tile, bar, table row and alert opens the real records behind it. If a user clicks something they have no rights for, Odoo shows an access message only at that click.

### The journey at a glance

1. **Enquiry** – CRM lead → Tender (Sales)
2. **Design** – R&D prototype cost, engineering change (ECO) and BOM revision
3. **Sourcing** – RFQs, vendor price comparison, MD approval, receipts with serials
4. **Stores** – WH-1 → WH-2 transfer
5. **Build** – Manufacturing order, work orders, shop floor
6. **Quality** – checks, failure decision (rework / scrap / reuse)
7. **Flight test** – test report, certification
8. **Order** – trial passed, quotation, order, delivery with serials, GST invoice, payment
9. **Finance** – bank reconciliation, TDS vendor bill, foreign-currency bill, branch company
10. **After-sales** – AMC, tickets, recurring failure, corrective action, new ECO
11. **People** – recruitment, attendance, leave, payroll
12. **Visibility** – Traceability by Serial, 10 team dashboards

---

## 1. Sales, CRM and Tender – Priya Nair

**Login:** `priya.nair@accel-demo.com`

### 1.1 Create the lead
1. Open **CRM → New**.
2. Fill **Opportunity** (for example `WCTC – Interceptor Drone Trial`), **Customer**, **Expected Revenue**, **Salesperson**.
3. Save, then drag the card to **Qualified**.

### 1.2 Create the tender
1. On the lead click **Create Tender**. The tender opens with customer, title and value filled in. The lead now shows a **Tender** smart button.
2. Fill the tender form (**Tender / Bid Tracker**, also under Sales):

| Field | What to enter |
|---|---|
| Tender / RFP No. | The customer's own number, for example `WCTC/INT/2026/071` |
| Department / Customer | The department that floated the tender |
| CRM Opportunity | The lead you started from |
| Tender Manager | Priya Nair |
| Estimated Tender Value | Value published by the customer |
| EMD Amount / EMD Status | Earnest money deposit (about 2%) and whether it is paid |
| Published On / Bid Submission Date / Trial Date | The three dates |
| Trial / Tender Product | The drone variant offered (for example Vinashak-S Interceptor Drone, SR – 2 km) |
| Expected Order Qty | Quantity expected if the tender is won |
| Build in Warehouse | Hyderabad WH-2 |

3. Click **Save**, then **Submit Bid** (status Bid Submitted).
4. Click **Build Trial Unit & Start Trial**. One trial manufacturing order (single piece) is created and the status moves to **Trial**. The tender gets smart buttons: **CRM Lead**, **Trial Unit MO**, **Flight Tests**, **Quotation / Order**.

### 1.3 After the trial passes
1. Open the tender and click **Trial Passed**.
2. Click **Create Quotation**. Set the real order quantity, add other lines (for example software licence, AMC) and click **Confirm**.
3. Back on the tender click **Mark Won**. (Use **Trial Failed** / **Mark Lost** to show the lost path.)

The sales order has a **Tender** smart button back to the tender. New orders and their deliveries are created in WH-2 automatically (or in the warehouse chosen on the tender).

---

## 2. R&D, prototype cost and engineering change – Meera Iyer, Arjun Varma

**Logins:** `meera.iyer@accel-demo.com`, `arjun.varma@accel-demo.com`, with QC approval by `sunita.sharma@accel-demo.com`

### 2.1 Look at R&D spend and prototypes
1. Meera opens **AccelUAV Dashboards → R&D, Engineering & Test** (opens on **Year**).
2. Click a bar in **R&D spend per product**. A pivot opens (product by cost type). Switch to the list to see each cost line: date, cost type, description, engineer, project, hours, spend.
3. Open **PLM → Prototype Costing** for budget, purchase / timesheet / test cost, budget left and BOM cost per unit.
4. Other R&D views in the **PLM** app: **R&D Spend per Product**, **Certification & Test Records**, **Flight / Field Tests**, **Corrective Actions**. Engineering Workload is under **Project**.

### 2.2 Raise an engineering change (ECO)
PLM is its own app: use the app grid and click **PLM**.
1. Arjun: **PLM → Changes → Engineering Change Orders → New**. Fill **Title**, **Type** (BOM Updates), **Product**, **Bill of Materials**, **Responsible**. Save.
2. Click **Start Revision** (a draft copy of the BOM is made). Open the **Revision** smart button, change the component, save, return to the ECO.
3. Move the ECO to **Validated** in the status bar. The approvals appear.
4. Meera: open the ECO and click **Approve** under **R&D Head approval**.
5. Sunita: open the same ECO and click **Approve** under **QC approval**.
6. Arjun or admin: click **Apply Changes**. The new BOM revision becomes active (stage **Effective**).

An ECO does not change manufacturing orders that already exist; the new revision applies to the next ones.

---

## 3. Purchase and approvals – Suresh Reddy, Rajesh Menon

**Logins:** `suresh.reddy@accel-demo.com`, `rajesh.menon@accel-demo.com`

### 3.1 Buy what the build is missing
1. Suresh opens the trial MO (**Manufacturing → Operations → Manufacturing Orders**, or the **Trial Unit MO** smart button on the tender) and clicks **Confirm**. The component list appears; parts without stock show red and the component status says **Not Available**.
2. Click **Transfer from WH-1 to WH-2** first. It moves serial parts that already exist in WH-1 and leaves a note for anything not available there. (The MO shows a **WH Transfers** smart button.)
3. Click **Buy Short Components (RFQ)**. One RFQ per vendor is created for what is still short, with the receipt going to the warehouse that builds the MO (WH-2). Parts with no vendor are listed in a note on the MO. (The MO shows a **Purchase Orders** smart button.)
4. Open **Purchase → Vendor Price Comparison** to show, per component, each vendor's price converted to INR, lead time, MOQ, last PO price, rating, and the **best price** and **fastest** flags.
5. Open each RFQ and click **Confirm Order**.

### 3.2 Approval
1. A purchase order above ₹1,00,000 shows **To Approve**.
2. Rajesh opens **Purchase → Orders**, opens the PO and clicks **Approve Order**.

### 3.3 Supplier qualification
- **Purchase → Supplier Qualification** (also under Employees): audit date, validity, scores for quality, delivery, price and documentation, overall score, status.

---

## 4. Stores and receipts – Kavitha Rao (WH-2), Anil Kumar (WH-1)

**Logins:** `kavitha.rao@accel-demo.com`, `anil.kumar@accel-demo.com`

1. Open **Inventory → Operations → Receipts**. Stores users see only their own warehouse.
2. Open the PO's receipt. For serial-tracked parts (motors, batteries, sensors, positioning unit, seeker) click the serials icon on the line and type the serial numbers one per line (for example `MOT-4108-26-0301`). Click **Validate**.
3. Open the internal transfer created from the MO and click **Validate**. The parts move from WH-1 to WH-2.
4. **Stores** dashboard: stock value, reorder alerts, receipts to process, transfers in progress, serial units in stock, latest transfers.

The two warehouses are **WH-1 (Components & Stores)** and **WH-2 (Assembly & Finished Goods)**. Serial numbers exist only for high-value parts; consumables are tracked by quantity.

---

## 5. Manufacturing – Vikram Singh, Ramesh Yadav

**Logins:** `vikram.singh@accel-demo.com`, `ramesh.yadav@accel-demo.com`

1. Vikram opens the MO and clicks **Check availability**. When all parts show green, click **Plan**, then **Start**.
2. Set the **Lot/Serial Number** of the drone (for example `VNK-S-26-0001`). Serial-tracked drones are built one unit at a time; for a larger quantity Odoo creates a backorder for the rest.
3. Ramesh opens **Shop Floor** from the MO (select **All MO**), starts each work order in order and marks it done.
4. The last work order is **Final QC**: the quality checks open there (next section).
5. After the checks, Vikram clicks **Produce** (or **Produce All**), then **Mark as Done**.

If **Produce** says a serial is missing, a serial-tracked part was never received into WH-2. Receive or transfer it with its serial and click **Check availability** again.

The MO has smart buttons for **Tender**, **Purchase Orders**, **WH Transfers**, **Flight Tests** and **QC Disposition**.

---

## 6. Quality control – Sunita Sharma

**Login:** `sunita.sharma@accel-demo.com`

### 6.1 Pass the checks
1. Open the Final QC step in **Shop Floor**, or go to **Quality → Quality Checks**.
2. Click **Pass** on each check (motor spin & vibration, GNSS & compass, payload / gimbal stability, failsafe & return-to-home, pre-handover visual & labelling).

### 6.2 A failed check (failure disposition)
1. Click **Fail** on a check. A record is created in **Quality → Failure Disposition** with product, serial, quantity and what failed.
2. Open it and choose the decision with a reason: **REWORK**, **SCRAP** or **REUSE** (return to stock).
3. Confirm the decision:
   - **Rework** creates a rework manufacturing order for the same serial; after it is done, the re-check result is recorded.
   - **Scrap** creates a scrap order.
   - **Reuse** creates a return-to-stock transfer.
4. The chatter on the record is the audit trail.

The **Quality** dashboard shows checks, failure rate, decisions awaiting action and failures by check point.

---

## 7. Flight test and certification – Karan Malhotra

**Login:** `karan.malhotra@accel-demo.com`

### 7.1 Flight test
1. Open the finished MO and click **Create Flight Test** (or **Flight / Field Tests → New**). The drone and serial are filled in.
2. Fill **Test Site** and **Design Revision** (for example `Rev 2`).
3. In **Test Parameters** fill **Target / Limit** and **Actual** for each row: Endurance, Range (link), Payload carried, Wind speed (limit), Altitude reached, Battery used (limit). The **Result** turns Pass or Fail by itself (≥ rows pass when actual ≥ target; ≤ rows pass when actual ≤ limit).
4. Add observations in **Corrective Action / Notes** and attach logs or photos in **Attachments**.
5. Click **Start Test**, then **Mark Passed**. It is blocked while any parameter fails.
6. Click **Print Report (PDF)** for the flight test report.

### 7.2 If a test fails
- Click **Mark Failed**, then **Create Retest** (a linked repeat test) and/or **Raise Corrective Action** (see section 10).

### 7.3 Certification
- **Certification & Test Records** in PLM: type (EMI/EMC, environmental, battery, airworthiness, customer trial), product revision, lab, issue and validity dates, state, retest status, linked flight test, attachments. A failed record has a retest record linked to it.

---

## 8. Order, delivery, invoice and payment – Priya Nair, Kavitha Rao, Deepak Joshi

### 8.1 Confirm the order (Priya)
- Follow section 1.3: **Trial Passed → Create Quotation → Confirm → Mark Won**.

### 8.2 Deliver (Kavitha)
1. Open the delivery (**Inventory → Transfers**, reference `WH2/OUT/…`). Sales users do not see this button; Stores and admin do.
2. Set the serial number on each serial-tracked line (drone, ground control station) and click **Validate**. Choose **Create Backorder** if only some units are ready.

### 8.3 Invoice and payment (Deepak)
1. Open the sales order and click **Create Invoice** (Regular invoice), then **Confirm**. The GST lines show CGST + SGST within Telangana or IGST for other states.
2. Click **Pay** (bank journal, today's date) and **Create Payment**. The invoice shows **Paid / In payment**.
3. **Finance** dashboard: receivables, payables, cash, overdue invoices.

India e-invoice and e-way bill apps are installed; submitting to the GST portal needs the portal connection and was not run in this demo.

---

## 9. Accounting – Deepak Joshi

**Login:** `deepak.joshi@accel-demo.com`

1. **Bank reconciliation:** **Accounting → Bank**, open the statement and reconcile a line to a customer invoice or vendor bill.
2. **Vendor bills with TDS:** open a vendor bill and show the withholding (TDS) line.
3. **Foreign-currency purchases:** show a bill or order from Shenzhen AeroParts or Hamburg DroneTech (USD / EUR); the system converts to rupees.
4. **Second company:** the Bengaluru branch has its own GSTIN; switch company at the top right to show it.
5. **R&D spend per product** is also available under Accounting (**Custom**).

---

## 10. AMC, warranty and the loop back to R&D – Mohan Das, Imran Sheikh, Meera Iyer

**Logins:** `mohan.das@accel-demo.com`, `imran.sheikh@accel-demo.com`, `meera.iyer@accel-demo.com`

### 10.1 AMC contract (Mohan)
1. Open the confirmed sales order and click **Create AMC Contract**. The delivered drone serials fill the **Covered Units**. (The order gets an **AMC Contract** smart button.)
2. Set **Default Field Engineer** (Imran Sheikh), **Term (months)** (12) and, per covered unit, the **Trigger** (every 1, 3, 6 or 12 months) and the checklist.
3. Click **Save**, then **Start**. The service visits are created automatically.
4. Click **Service Visits** to see them. Open a visit and use **Print Pre-use Checklist** for the PDF.

### 10.2 Visits (Imran)
- **Field Service → AMC Due List:** open a visit, add repair notes in **Unit / Repair**, and mark the task done.

### 10.3 Customer complaint (Mohan)
1. **Helpdesk → Tickets → New.** Subject (for example `Seeker module losing lock`), customer.
2. Open the **Unit & Warranty** tab: **Product**, **Unit serial**, **Failed component**. The warranty end date comes from the serial.
3. Create a second ticket for the same failed component. The ticket shows **Recurring Failure** and a corrective action is created.
4. Or click **Raise Corrective Action to R&D** on a ticket. The ticket gets a **Corrective Action (R&D)** smart button.

### 10.4 Corrective action and ECO (Meera)
1. Open **Corrective Actions to R&D** (in PLM, Helpdesk or Field Service) and open the action. It lists the linked tickets.
2. Fill the **Root cause**, then click **Raise ECO**. The ECO opens on the affected product's BOM; it has a **Corrective Action** smart button back.
3. Approve and apply the ECO as in section 2.2.

The **After-sales** dashboard shows tickets, recurring failures, AMC visits due and warranty status.

---

## 11. People – Anjali Desai

**Login:** `anjali.desai@accel-demo.com`

1. Open **AccelUAV Dashboards → People & HR** (headcount, leave, payroll).
2. **Recruitment:** open a job and move an applicant through the pipeline stages.
3. **Attendance** and **Time Off:** show attendance records and a leave request with its approval.
4. **Payroll → Payslips:** create a payslip for an employee and click **Compute Sheet**.
5. **Employees:** open **Technician Training Matrix** (current skill level against required level, gap and the recommended course) and the eLearning courses.

---

## 12. Traceability by Serial – anyone with access

1. Open **AccelUAV Dashboards → Traceability by Serial** (also reachable from the serial number's own buttons and from the MO, PLM, Field Service and Helpdesk menus).
2. Type a serial (for example `DRN-ACE-26-0010` or `VNK-S-26-0001`) and press Enter; suggestions appear while you type.
3. The screen shows:
   - the unit: product, BOM revision, built in which MO, customer, delivery date, warranty;
   - **Components inside** (serial, vendor, PO, received date, QC) and **Used in units**;
   - a timeline: built, flight test, delivered, invoice and payment, tickets, repairs;
   - cards for **Sales & finance**, **Quality & tests** (shop-floor checks included) and **After-sales** (AMC, next visit, tickets, corrective action).
4. Click any row or event to open that record, or click a component serial to trace that component.

---

## 13. Management and dashboards – Rajesh Menon, admin

The app **AccelUAV Dashboards** holds 10 team dashboards plus Traceability. Each user sees the ones for their team.

| Dashboard | For | Shows |
|---|---|---|
| Management | MD | Sales, production, quality and cash for the whole company |
| Sales & Tenders | Sales | Pipeline, tenders, EMD, orders |
| Purchase & Vendors | Purchase | RFQs, approvals, vendor comparison |
| Stores & Inventory | Stores | Stock, reorder alerts, transfers, serial units |
| Production | Production | Manufacturing orders, work orders, delays |
| Quality | QC | Checks, failure rate, decisions, re-checks |
| R&D, Engineering & Test | R&D, flight test | R&D spend, ECOs, flight tests, certificates, workload |
| After-sales, AMC & Warranty | Service | Tickets, recurring failures, AMC visits |
| Finance | Finance | Receivables, payables, cash, overdue |
| People & HR | HR | Headcount, leave, payroll, recruitment |

- Use **This month / Quarter / Year / All time** at the top; the R&D dashboard opens on **Year**.
- The admin (`admin` / `admin`) sees all dashboards and all menus.

---

## 14. Things to know while running the flow

- **Serial numbers:** high-value parts and finished drones are serial-tracked. Type serials when receiving parts and when naming the drone. A serial must be new.
- **Trial unit:** a tender trial is a single piece. Keep the trial MO at quantity 1; build the rest of the order in a later MO.
- **Buttons chain the flow:** Create Tender, Build Trial Unit, Buy Short Components, Transfer from WH-1 to WH-2, Create Flight Test, Create AMC Contract, Raise Corrective Action and Raise ECO each create the next record and leave a smart button on both sides. If the user may not open the next record, they stay on the current form.
- **Custom menus:** everything built in this module is visible only to the Advance Drone administrator group.
- **Field help:** hover over any custom field label (or its small question mark) for a plain-language explanation.
- **Not part of this demo:** submitting e-invoice / e-way bill to the GST portal, biometric attendance devices, and a link to design software.
- **Records of changes:** every change made to the module is logged in `changes.md`.
- **Related files in this folder:** `README.md` (start / restore), `changes.md`, `AccelUAV_Flow.png` and `.html` (flow diagram), `AccelUAV Hours Estimation.xlsx`, `setup_demo.sh`, `accel_demo.dump`.
