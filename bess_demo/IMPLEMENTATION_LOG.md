# Voltrak BESS Demo: implementation log

Plain-language record of what was built, why, and what it changes. Updated with every change.

**Where it runs:** database `bess_demo`, config `/home/csl/Desktop/odoo_18/voltrak_bess.conf`, web port **8811**.
**Start command:** `PYTHONPATH=/home/csl/Desktop/odoo_18/myenv_18/lib/python3.12/site-packages /usr/bin/python3.12 odoo/odoo-bin -c voltrak_bess.conf`
(The old virtualenv's Python link broke after an OS upgrade, so Python 3.12 is called directly. The venv itself was not touched.)

---

## 1. What this module is

One module, `bess_demo`, laid out like `advance_manufacturing`. It turns standard Odoo 18 Enterprise into the "enquiry to AMC" journey for a battery-storage (BESS) maker like Voltrak. **Rule used:** if standard Odoo already does it, it is just configured. Custom code is written only where a button, screen or rule does not exist in standard Odoo.

**Product names.** Voltrak sells the *Tracklink* controller family (Edge, Pro, Mini, Node) and *EMS Cloud / Enterprise* software. To avoid using their exact names, the demo uses look-alike names: **Gridlink Edge / Pro / Mini / Node** controllers and **Gridmind EMS Cloud / Enterprise** software. They are the boards Voltrak has made by a third-party factory, so they drive the PCB-subcontracting story. All vendors, customers and prices are fictional.

## 2. The 12 steps from the process-flow picture: how each is covered

| # | Step | Standard Odoo (configured) | Custom code in this module |
|---|---|---|---|
| 01 | Lead & inquiry | CRM, pipeline stages, sources, lost reasons, activities, lead to quote | none needed |
| 02 | Capacity quote | Three cabinets (100/215/500 kWh), quote template with optional EMS software, AMC, installation, online e-sign, margin shown (sale_margin) | `kWh` capacity and warranty fields on the product |
| 03 | BOM & design files | Multi-level BOMs, PLM / ECO | **Import BOM from Excel** button; **Design & Manufacturing Files** tab (Gerber, firmware, BOM sheet) |
| 04 | Stock check & shortage | Forecast on hand / incoming / demand | **Stock Check & Shortage** button on the quote: explodes every BOM level, shows what is short and the date we can promise, **Raise RFQ** in one click |
| 05 | RFQ & vendor compare | Purchase, alternatives compare, double approval above INR 5 lakh | RFQ goes to up to 3 vendors and is linked as alternatives; **landed cost** (price + duty + freight in INR) and **best-rate** flag on every vendor price; Vendor Price Comparison screen |
| 06 | PCB subcontracting | Subcontract BOMs, components sent to the assembler (Pragati EMS) | none needed |
| 07 | Incoming QC | Quality points on receipts, one check per lot (chips, cells, PCBs, PCBA) | **Auto-quarantine** of a failed lot + task for the QC owner; **Vendor Reject Rate** report |
| 08 | Assembly & EOL | Work centers, operations, insulation / burn-in / EOL sign-off checks, serial per cabinet | none needed |
| 09 | Delivery with serials | Delivery orders with serials, Shiprocket / Delhivery carriers | Delivery date and customer stamped on the serial automatically |
| 10 | GST invoice & payment | Indian GST chart, CGST/SGST/IGST, e-invoice and e-way bill (set up; the GST portal link needs real credentials), INR/USD/CNY | none needed |
| 11 | Returns, warranty & AMC | Helpdesk with SLA, Repair, Subscriptions for EMS software and AMC | **Warranty from the serial number** (start = delivery date), failed-part field on tickets |
| 12 | Trace back & improve | ECO in PLM | **Traceability by Serial** screen; **Corrective Action** raised automatically when a part fails twice (in QC or in the field); **Raise ECO** button on tickets and corrective actions |

## 3. The eight dashboards (menu: Voltrak BESS > Dashboards)

Same visual design as the Commissioning dashboard (KPI tiles, clickable charts, an attention table, light/dark aware, auto-refresh). Every tile and bar opens the exact records it counted. No hooks and no extra JavaScript per dashboard: one shared screen, one small Python method per role.

Management, Sales & CRM, Procurement & Vendors, Stores & Shortage, Production, Quality, After-sales & AMC, Finance. Each is visible only to its role group (Settings > Users > Voltrak BESS); the admin has Management, which sees all.

## 4. Change history

### Step 1: environment (2026-12-16)
- **Did:** created the folder, config file, empty database and port 8811.
- **Why:** build and test away from every existing database.
- **Impact:** nothing existing was touched.

### Step 2: standard apps installed
- **Did:** installed CRM, Sales (margin, subscriptions, e-sign), Inventory, Manufacturing (PLM, subcontracting, work orders), Quality, Purchase (alternatives), Helpdesk, Repair, Delivery (Shiprocket), Accounting, India GST + e-invoice + e-way bill.
- **Why:** the process flow is "standard Odoo Enterprise, configured".
- **Impact:** about 190 modules in `bess_demo` only.

### Step 3: custom code (`models/`, `wizard/`, `views/`, `security/`)
- `stock_lot.py`, `stock_picking.py`: vendor, receipt date, customer, delivery date, warranty end and status, quarantine flag on every serial / lot, filled automatically when receipts and deliveries are validated. *Impact:* serial numbers now carry their own history.
- `quality.py`, `corrective_action.py`: a failed check quarantines the lot, tasks the QC owner, and if the same part fails twice in 90 days opens a Corrective Action with a **Raise ECO** button. *Impact:* quality problems reach engineering without anyone remembering to tell them.
- `helpdesk.py`: failed part, warranty status, repeat-failure flag, Raise ECO button on tickets.
- `supplier_price.py`: duty %, freight %, landed cost in INR, best-rate flag. `vendor_quality_report.py`: reject rate per vendor.
- `bom.py`, `wizard/bom_import.py`: design files tab and Excel BOM import (column A = code or name, B = quantity; missing items are reported, not silently dropped).
- `sale_order.py`, `wizard/shortage.py`: Stock Check & Shortage, promise date, RFQ to up to 3 vendors.
- `wizard/serial_trace.py`: Traceability by Serial. Type a finished-cabinet serial to see parts, chip lots, PCB batches, vendors, QC results, assembly tests, delivery, invoice, tickets. Type a chip lot to see every cabinet and customer it went into.
- `dashboard_base.py`, `dashboard.py`, `static/`: the eight dashboards.
- `security/`: eight role groups. *Impact:* role-based menus.
- **Tested:** module installs cleanly; all 8 dashboards return data on an empty database; the shortage wizard exploded 3 BOM levels into 16 lines and raised 12 comparison RFQs; the trace screen opens. The dashboard *screens* still need an eyes-on check in the browser once data is seeded.

### Step 4: configuration data (`data/config_data.xml`, generated)
- Products: 3 cabinets, 4 Gridlink controllers, 5 controller boards (PCBA), 11 chips / cells / bare PCBs, 8 mechanical parts, 2 EMS software plans, AMC, installation. Serial or lot tracking on the right items.
- 13 fictional vendors (China, Hong Kong, India) with USD / CNY / INR prices, lead times, duty and freight; 4 fictional customers.
- BOMs: cabinet > rack modules > cells; boards as **subcontract BOMs**; controllers > board + housing + power supply. Work centers and operations; insulation, burn-in and EOL checks on the cabinet operations; incoming checks on every receipt.
- Quote template, subscription plans, CRM sources and lost reasons, Shiprocket and Delhivery carriers, helpdesk team and 24h SLA.
- *Why:* gives the demo a believable catalogue before any transaction exists. *Impact:* configuration only, no sales, purchases or stock.

### Step 5: company setup (`seed/01_company_setup.py`, run once)
- Company renamed "Voltrak EMS (Demo)", India / Uttar Pradesh, INR, Indian GST chart (104 accounts), sample GSTIN, USD and CNY rates (1 USD = INR 90, 1 CNY = INR 12.4), PO approval above INR 5,00,000, lots / work orders / multi-location switched on, plant renamed "Greater Noida Plant".
- *Impact:* only the demo database. Costs are now compared in INR.

### Not done yet (waiting for approval)
- **Demo transactions (seed).** Leads, quotes, orders, RFQs, receipts, QC results, builds, deliveries, invoices, tickets. A data sheet will be shown first.

## Step 6 – Traceability dashboard (same look as the Advance Drone trace screen)

**What we did:** Replaced the plain "Traceability by Serial" form with a full dashboard screen. You type a serial or lot number (suggestions appear as you type) and see: an identity card (status, customer, delivery date, warranty, quarantine and open-ticket badges), tabs for "Parts inside" (vendor, PO, received date, QC result – click a row to trace that part) and "Used in cabinets / boards", a newest-first life timeline (received, built, consumed, QC pass/fail, delivered, invoiced, tickets, corrective actions), and cards for Sales & finance, Quality & vendor, After-sales & warranty. Every line opens the real record.
**Files:** `models/trace.py`, `static/src/js/vt_trace.js`, `static/src/xml/vt_trace.xml`, `static/src/scss/vt_trace.scss`, one client action in `views/dashboard_views.xml`, manifest assets.
**Why:** You asked for a traceability dashboard like the one in advance_drone, so a customer can see "which box went to which client" and "which chip batch is inside" in one screen.
**Impact:** The menu item *Voltrak BESS → Traceability → Traceability by Serial* and the "Trace this serial" button on a serial/lot now open this screen. The old form (`vt.serial.trace`) is still in the module but no longer in the menu. Checked on an empty database only; it needs the demo data to show a real story.

## Step 7 – Demo data seeded (Jul – Dec 2026)

**What we did:** Ran `seed/02_demo_data.py` (no hooks; separate script) on database `bess_demo`. It uses the normal Odoo flows with a moving clock, so six months of history exist: 25 CRM opportunities (6 won, 6 lost), 11 confirmed orders + 2 open quotes + 1 cancelled, 28 purchase orders (cell RFQ comparison across 3 vendors, INR/USD/CNY, approvals, one late import, one awaiting approval), receipts with incoming QC (8 failures; rejected lots returned to the vendor or moved to a Quarantine shelf), PCBA boards from the contract assembler with chip lots inside, ~80 rack modules, 8 cabinet builds with insulation/burn-in/EOL tests (one on the floor with a failed insulation test), deliveries by Shiprocket/Delhivery, GST and USD invoices with part payments and an overdue balance, vendor bills, 5 EMS/AMC subscriptions, 9 helpdesk tickets (one SLA breach), 4 corrective actions and a BMS-board ECO, a 500 kWh shortage check that raised RFQs.
**Also fixed:** subscription prices were stored in USD (90x too high) – now INR (set in `01_company_setup.py`); helpdesk SLAs now exist for every priority; failed-check lot lookup also reads the move line.
**Why:** The dashboards and the Traceability screen need real history to be shown to the client.
**Impact:** All 8 dashboards return numbers (e.g. MRR ₹1.04 lakh, receivable ₹1.27 cr, overdue ₹83 lakh). Try serials BESS215-26-0001 or BESS100-26-0001 on the Traceability screen. Run the seed only once; a pre-seed copy of the database is `bess_demo_pre_seed`.

## Step 8: Fix – "Stock Check & Shortage" button crashed
- **What:** The shortage screen threw an error when opened from a quotation.
- **Why:** The list sorts by "shortage", but that number was only calculated on screen, not saved, so the database could not sort by it.
- **Fix:** The shortage number and status are now saved with each line (`wizard/shortage.py`).
- **Impact:** The button opens normally; the most-short parts show first. Needs a module upgrade (no data lost).

## Step 9: Customer order now links to its RFQs and Purchase Orders
- **What:** Two new buttons on the sales order: **RFQs** (quotes still being compared) and **Purchase Orders** (confirmed buying). Each shows a count and opens the list.
- **Why:** After "Raise RFQ for shortage" there was no way to get from the customer order to the purchases raised for it.
- **How:** Each purchase now stores which customer order it was raised for (`vt_sale_order_id`). When an RFQ is confirmed it moves from the RFQs button to the Purchase Orders button by itself.
- **Impact:** Needs a module upgrade. Existing RFQs P00048/P00049 were linked to S00018 once by their "Source Document".

## Step 10: Confirming a cabinet sale now creates the Manufacturing Order by itself
- **What:** BESS Cabinet 100/215/500 now use "Make to Order" together with "Manufacture". Confirming the sales order raises a Manufacturing Order, shown on the order's **Manufacturing** button, and the delivery waits for it.
- **Why:** The process flow says assembly starts from the signed sale. Before, nobody was told to build, and the delivery just sat there.
- **Scope:** Only the finished cabinets. Circuit boards are bought as a subcontract job from Pragati (step 06 of the flow); the cabinet itself is assembled in-house.
- **Impact:** Applied to the live DB and to `data/config_data.xml` (for a fresh install). Order S00018 was cancelled and re-confirmed once, so its MO is WH/MO/00115.

## Step 11: Demo cabinet order (WH/MO/00116) could not be finished – parts were already promised elsewhere
- **What:** "Produce All" said a serial/lot was missing on five parts (battery modules, BMS board, Node controller, power module, cooling unit).
- **Why:** The stock check counts everything on the shelf, but those parts were already reserved for other open builds (cabinet BESS215-26-0003 and the 500 kWh order). The new order had no free serial-numbered parts, so Odoo reserved "blank" stock.
- **Fix (data only):** Added serial-numbered top-up stock (lots named `<code>-TOPUP-n`) for the shortfall and re-reserved the order against real lots.
- **Open point:** The Stock Check & Shortage screen should compare against *free* stock (on hand minus reserved). Not changed yet; awaiting a decision.

## Step 12: Plenty of stock added so a live demo never runs out of parts
- **What:** Every part used in any bill of materials was topped up in the Greater Noida stock room: serial-numbered parts to at least 60 free (battery modules 120), lot-tracked chips/PCBs/cells to at least 500, plain parts (housings, kits, PSU) to at least 200. Serial parts got real serial numbers (`<code>-STK-nnnn`).
- **Why:** Other open jobs had reserved the existing stock, so new demo orders hit "supply a Lot/Serial Number" errors.
- **Impact:** Data only; no code changed. Stock check shows "Available" for several cabinets in a row. Uses the standard cost, so stock value on the dashboards goes up.

## Step 13: Stock Check & Shortage now counts only FREE stock
- **What:** The check used to count everything on the shelf. It now counts on-hand minus what other jobs (open builds, other deliveries) have already reserved. Stock reserved for the same order is given back, so re-checking a confirmed order stays correct. The column is now called "Free Stock".
- **Made-in-house parts** (battery modules, boards, cabinets): free stock of the part is used first; only the missing quantity is broken down into the chips/cells/parts to buy. So a shortage always points to something with a vendor to order from.
- **Impact:** `wizard/shortage.py` only. Needs a restart/upgrade; no data changed.

## Step 14: HSN / SAC codes on the products
- **What:** Added tax classification codes: cabinets 85076000, Gridlink controllers 85371000, EMS software 997331, AMC 998719, installation 998732.
- **Why:** The GST invoice showed a yellow warning "Ensure that the HSN/SAC Code consists of 4, 6 or 8 digits", and e-invoice / e-way bill need these codes.
- **Impact:** New invoices no longer show the warning. Invoices already posted keep it. Codes are demo values; the client's accountant should confirm the real ones.

## Step 15 – Subscription ↔ cabinet order, and ticket ↔ customer order links
- **What:** (a) A subscription/AMC now has a "Cabinet Order" field (auto-filled with the customer's latest confirmed cabinet sale) and a "Cabinet Order" smart button; the cabinet order shows "Subscriptions / AMC" and "Support Tickets" smart buttons. (b) The helpdesk ticket form now shows Serial No., Cabinet and Customer Order; picking the serial fills cabinet, customer and customer order by itself; a "Sale Order" smart button opens the order. (c) Failed Part is now mandatory and only offers the parts that went into that serial.
- **Why:** the demo showed no trail from cabinet sale → AMC → support ticket, and the ticket never asked for the serial or failed part.
- **Impact:** existing subscriptions and tickets were linked in the live DB by script. Nothing else changes.

## Step 16 – Separate AMC smart button
- **What:** the cabinet order now has one button for software Subscriptions and a separate one for AMC contracts (orders containing the AMC product).
- **Why:** AMC and software subscriptions are different contracts to the client.
- **Impact:** view only; no data change.

## Step 17 – Subcontract parts go out automatically (standard Resupply route)
- **What:** the chips and bare boards used in every subcontract BOM now carry the standard route "Resupply Subcontractor on Order".
- **Why:** without it, confirming a PO to Pragati did not create the transfer sending parts to Pragati, so there was no Resupply button.
- **Impact:** confirming a subcontract PO now creates the Resupply transfer by itself and the standard Resupply button appears on the PO.

## Step 18 – Subcontracting button on the sale order
- **What:** a purchase order now has a "Customer Order" field; a PO to a subcontractor (e.g. PCBA to Pragati) linked to a sale order shows under a new **Subcontracting** smart button on that order, separate from normal RFQs / Purchase Orders.
- **Why:** so the sale order shows the outsourced work directly, without hunting in Purchase.
- **Impact:** view and link only; normal RFQs/POs buttons now exclude subcontract orders.

## Step 19 – "Subcontract PCBA" button on the sale order
- **What:** a confirmed cabinet order has a **Subcontract PCBA** button. It works out which parts of the order are made by a subcontractor (the BMS board etc.), creates the PO to that vendor with the right quantity, links it to the order and opens it.
- **Why:** so the whole subcontract flow starts from the sale order, with no need to go to Purchase and re-key anything.
- **Impact:** the PO is a draft RFQ; you still confirm it. It then shows under the order's Subcontracting button.

## Step 20 – Newest boards are used first for the cabinet
- **What:** the "Sub-assemblies" product category now takes the newest stock first (LIFO) instead of the oldest.
- **Why:** the boards that just came back from Pragati were being skipped in favour of older top-up stock, so the cabinet's trace did not show the Pragati story and the user had to swap lots by hand.
- **Impact:** a cabinet build now picks the latest PCBA boards automatically. MO WH/MO/00117 was re-reserved so it uses PCBA-BMS-LIVE-001 and -002.

## Step 21 – "Create AMC" and "Create Subscription" buttons on the sale order
- **What:** a confirmed cabinet order has **Create AMC** (AMC product, yearly, one per cabinet) and **Create Subscription** (Gridmind EMS Enterprise, yearly, 1 site). Each opens a draft subscription for the same customer, already linked to the cabinet order.
- **Why:** so after-sales contracts start from the sale order without re-keying customer and product.
- **Impact:** creates a draft only; confirm it to start the contract. It shows under the order's AMC / Subscriptions buttons.

## Step 22 – "Create Ticket" replaces "Create AMC"; BOM import gets a sample template
- **What:** (1) the header button **Create AMC** on the sale order is now **Create Ticket**: it opens a new helpdesk ticket with the customer, the order and the cabinet already filled. Contracts are still made with **Create Subscription**, and the AMC / Subscriptions / Support Tickets smart buttons stay. (2) The **Import BOM from Excel** pop-up now has **Download Sample Template**. The sheet has the exact columns the import reads (Component Code | Name | Quantity) with sample rows from the BOM, plus a "How to fill" tab. The import reads the Quantity column by its heading.
- **Why:** after-sales on a delivered cabinet starts with a support ticket; and users should not guess the Excel layout.
- **Impact:** the import accepts the same sheet that was downloaded; old two-column sheets still work.

## Step 23 – Fix: "Download Sample Template" asked for a file first
- **What:** the Excel file is no longer a required field in the import pop-up; the check "please upload a file" now happens only when you click Import.
- **Why:** clicking Download Sample Template showed "Invalid fields: Excel file" because the pop-up insisted on a file before doing anything.
- **Impact:** the template downloads straight away; Import still refuses to run without a file.

## Step 24 – AMC Contract with service visits (same as the drone demo)
- **What:** a real **AMC Contract** (copied from the drone demo, renamed for BESS, nothing depends on that module). The confirmed order has **Create AMC Contract**: the delivered cabinet serials fill **Covered Units**. Per cabinet you set the visit gap (1/3/6/12 months) and a service checklist. **Start & Generate Service Visits** creates a Field Service visit for each due date, with the checklist inside. Menus under Voltrak BESS → After-sales: AMC Contracts, AMC Due List, Service Checklists. A printable checklist PDF and a BESS checklist (battery balance, BMS firmware, cooling, fire kit, torque/thermal scan, enclosure) are included. The visit form has a Unit / Repair tab (serial, failed component, repair notes).
- **Why:** the earlier "AMC" was only a yearly fee subscription, with no visits or serial coverage.
- **Impact:** needs the standard Field Service app (industry_fsm), now in the module's depends, so it is installed on upgrade. The old fee subscription button on the order is now labelled **AMC Fee**; the new one is **AMC Contract**. Create Ticket and Create Subscription are unchanged.

## Step 25 – "Create Subscription" button removed from the sale order
- **What:** the Create Subscription (software) header button and its code are removed.
- **Why:** the discovery notes never mention subscriptions or a software subscription, so it was not shown in the demo. If asked, Odoo's standard Subscriptions can be shown.
- **Impact:** Create AMC Contract, Create Ticket and Subcontract PCBA stay. Existing subscriptions and the Subscriptions / AMC Fee smart buttons are unchanged.

## Step 26 – Quarantined boards no longer counted as free stock
- **What:** the Stock Check & Shortage now counts only the main stock location, and ignores any lot flagged Quarantined. The Quarantine location is left out.
- **Why:** a quarantined PCBA-BMS board (lot BMS26-0009) was counted as available, so a one-cabinet quote showed "all available" when it should show a shortage.
- **Impact:** free stock on the quote is now the usable stock only. Nothing else changes.

## Step 27 – Fix: Manufacturing screen error "time zone Asia/Calcutta not recognized"
- **What:** the users' time zone was changed from "Asia/Calcutta" to "Asia/Kolkata" (same place, newer name) in this database.
- **Why:** opening Manufacturing (work centers) crashed because the database server only knows the name Asia/Kolkata.
- **Impact:** no code change. If it ever repeats on another database, set the user's Time Zone (Preferences) to Asia/Kolkata.

## Step 28 – Time-zone code workaround tried, then removed
- **What:** a small code rule that renamed "Asia/Calcutta" to "Asia/Kolkata" was added and then removed again.
- **Why:** the real cause was the users' saved time zone in this database (Asia/Calcutta, a name this database server does not know). Step 27 fixes that, so the code is not needed.
- **Impact:** none. If Manufacturing ever fails again with "time zone Asia/Calcutta not recognized", set the user's Time Zone to Asia/Kolkata.

## Step 29 – Stock of 4 resupply items raised to 500 (data only, no code change)
- **What:** In GNP/Stock, on-hand of PCB-BMS-6L, IC-MCU32, IC-MON16 and IC-CAN485 set to 500 each (using the existing STK-0001 lots; PCB-BMS-6L = 490 + 10 in lot PCBB-CH-2607). Empty lot-less placeholder quants were removed. Resupply WH/RES/00014 was re-reserved so every line carries a lot.
- **Why:** The resupply to Pragati failed with "You need to supply a Lot/Serial number" because the chips had no lot-wise stock (earlier reduced for the shortage demo).
- **Impact:** Validate on the resupply picking now works directly. The Stock Check will no longer show these 3 chips as short until stock is reduced again.

## Step 30 – Dashboard top cards redesigned (Option A, all 8 dashboards)
- **What:** The KPI tiles at the top of every Voltrak dashboard now have the icon and label on the first row, the big number alone on one line below, then the note. Big money amounts are shown short ("₹ 19.09 Cr", "₹ 1.37 Cr"; M/K for non-rupee currencies); the exact amount shows on hover. Tiles are equal in size and fill each row evenly (7 tiles = 4 + 3, 6 = 3 + 3). The number shrinks with the tile width so it never breaks across lines.
- **Why:** Long amounts like "₹ 164,250,000.00" were breaking into two lines and the last tile sat alone.
- **Files:** `static/src/js/vt_dashboard.js` (compactMoney, fullKpi, kpiCols), `static/src/xml/vt_dashboard.xml` (tile markup), `static/src/scss/vt_dashboard.scss` (tile layout). No Python or data change.
- **Impact:** Look only; clicking a tile still opens its list. Browser needs Ctrl+Shift+R.

## Step 31 – Traceability by Serial screen redesigned (dark identity panel + results)
- **What:** The Traceability result page now has a dark navy "passport" panel on the left (serial, product, status badges, BOM, built-in MO, customer, delivered, warranty, purchase). Next to it sit the "Life of this serial" timeline and a new "Test results" list (the PASS/FAIL quality checks, each clickable). The Parts-inside / Used-in table is below, full width. The 3 summary cards (Sales & finance, Quality & vendor, After-sales & warranty) stay at the bottom.
- **Why:** The old identity strip and parts table looked plain; the client should see the serial's identity, its tests and its life at a glance. Chosen as "Option 3" from the 3 design mock-ups.
- **Files:** `static/src/xml/vt_trace.xml` (layout), `static/src/scss/vt_trace.scss` (styles). No Python, no data change – the test results come from the same timeline data already loaded.
- **Impact:** Look only. Search, suggestions, row clicks, tabs and links work as before. Browser needs Ctrl+Shift+R.

## Step 32 – Subcontractor portal, PCB process steps, receipt gate, due-date alert, scorecard
- **What:**
  1. **Portal login for the subcontractor** (Pragati EMS): `production@pragati-ems.example`. They see only their own orders (My Account → Manufacturing Orders). Change the password before sharing outside the demo.
  2. **PCB process steps** (our own checklist, because Odoo does not allow work orders on a subcontract BOM): kit check, solder-paste printing, pick & place, reflow, AOI, through-hole soldering, firmware flash + functional test, final inspection and ESD packing. Can be set per PCB on the BOM (tab *PCB Process Steps*); empty = standard list. The subcontractor presses Start / Done / Undo in the portal. Voltrak sees progress on the PO, the receipt (tab *Subcontractor Progress*), the MO and the Production dashboard.
  3. **Receipt gate:** Validate on a subcontract receipt is refused until all steps are Done and the subcontractor has recorded the finished boards (serial / batch). The message says what is pending.
  4. **Due date and late alert:** PO receipt date = due date. Late orders get a red banner on the receipt, a red *PCBA overdue* tile and a progress chart on the Production dashboard, a "Late at Subcontractor" filter, and a Late badge in the portal.
  5. **Subcontractor Scorecard** (Sourcing menu): orders, on-time %, average delay, boards checked / failed, reject %, open and overdue orders.
  6. **Incoming QC** already existed (PCBA functional test on receipts, failed board quarantined); tested again with this flow.
- **Why:** the client wants to see the PCB being made at the subcontractor and to receive boards only after the work is complete.
- **Files:** `models/subcontract.py`, `controllers/portal.py`, `views/subcontract_views.xml`, `models/dashboard.py`, `security/*`, `__manifest__.py`, `__init__.py`.
- **Data:** portal user and contact created in this DB; open subcontract order WH/SBC/00008 given its steps. No hook; seed not run.
- **Impact:** subcontract receipts can no longer be validated directly; the subcontractor (portal) or the *Record Components* button on the receipt must be used first. Tested end to end on a copy of this DB.

## Step 33 – Subcontractor portal order page redesigned (summary panel + timeline)
- **What:** The subcontractor's order page now has a summary card on the left (progress ring, order, purchase order, deliver-by date, status, and a "Register finished boards" button that unlocks when all steps are done) and the production steps as a vertical timeline on the right (green tick when done, next step highlighted, Start / Mark done / Undo buttons).
- **Why:** The first version was a plain table; this is cleaner and shows at a glance what to press next. Chosen as "Option 4" from 5 design mock-ups.
- **Files:** only the portal template in `views/subcontract_views.xml`. No Python, no data, no style file. The buttons use the same routes as before.
- **Impact:** Look only. Tested on a copy of this DB first (page opens, ring and steps show, button locked until all steps are done).

## Step 34 – Subcontractor portal order list redesigned (welcome banner + table)
- **What:** The "Productions" page the subcontractor sees after login now opens with a dark welcome banner ("N orders need your attention", the next due order, and counts of Open / Completed / Late), followed by a cleaner table: Order, Purchase order, Deliver by (red when late), a progress bar, a status pill (Not started / In progress / Late / Completed) and an "Open →" link. Open orders have a light highlight.
- **Why:** The first version was a plain list with only a % column. Chosen as "Option 5" from 5 design mock-ups.
- **Files:** only the portal list template in `views/subcontract_views.xml`. No Python, no data. Sorting, filters and paging of the page are unchanged (standard Odoo).
- **Impact:** Look only. Tested on a copy of this DB first (list page, sort/filter and order page all open with no error).

## Step 35 - Portal list: clickable banner, 10 per page, honest progress
- **What:** Banner tiles (Open / Completed / Late) and the "due on" order name are now links. Tiles filter the list; the active tile is highlighted and "Show all" clears it. The list shows 10 orders per page with the normal pager. Progress no longer stops at 95%: it is 100% when all steps are done, and the status pill then says "Register boards" until the finished boards are recorded.
- **Why:** The tiles looked clickable but were not; long lists were hard to read; 95% with all steps done confused the user.
- **Impact:** `controllers/portal.py` (list route with Open/Late/Completed filters), `models/subcontract.py` (progress number only), `views/subcontract_views.xml`. No data change. The receipt gate is unchanged: it still needs boards recorded.

## Step 36 - Portal order page: tick after boards are registered
- **What:** The left card button now has 3 states: disabled "Register finished boards" while steps are open; active while all steps are done but boards are not yet recorded (badge "Register boards"); green tick "Boards registered and sent to Voltrak" (badge "Boards sent to Voltrak") once all boards are recorded or the receipt is done.
- **Why:** At 100% the button looked the same, so the subcontractor could not tell the job was finished.
- **Impact:** Only the portal template `portal_vt_steps`. No Python or data change.

## Step 37 - Free stock set to zero for 3 products (demo data, on user request)
- **What:** Using normal inventory adjustments in GNP/Stock, removed all unreserved stock of MOD-143 (5 serials), PCBA-BMS (3 serials: BMS26-0007, BMS26-0008, CV2) and GL-PRO (53 serials). Reserved units and the Quarantine lot were left alone.
- **Why:** So that Stock Check on a quotation finds these parts short every time and shows the RFQ / best-vendor-price comparison for their components.
- **Impact:** Data only, no code. Stock moves are recorded as inventory adjustments. The removed serial list is saved in the scratchpad file removed_stock.txt, so it can be added back if needed.

## Step 38 - Leaf components made short so the RFQ / best-vendor demo shows
- **What:** After Step 37 the Stock Check still said "Available", because the wizard breaks the made-in-house parts down to buyable components and those had plenty of stock. Free stock (GNP/Stock, unreserved only) was reduced by inventory adjustment: CELL-280 to 100 (3 vendors), PCB-BMS-6L to 0 (2 vendors), PSU-24V to 0 (2 vendors).
- **Why:** So a BESS cabinet quotation shows real shortages and the Raise RFQ button compares up to 3 vendors.
- **Impact:** Data only. The removed lots and quantities are in the scratchpad file removed_stock2.txt, for restoring later.

## Step 39 - Receipt gate shows a small warning pop-up (Design C), not an error
- **What:** When a PCB receipt is validated before the subcontractor has finished, a small pop-up "Waiting for <subcontractor>" opens instead of the red "Invalid Operation" error. It shows "N of M steps done", the next open step (+ how many more) and "Finished boards not recorded", with a "Got it" button. New helper model `vt.subcon.warning` (temporary data only).
- **Why:** The long red error looked like a system fault; the client should see a calm, short warning.
- **Impact:** `models/subcontract.py` (gate returns the pop-up; the rule itself is unchanged: the receipt still cannot be validated), access line, one form view. No change to existing data.

## Step 40 - Data fix: component lots on GNP/IN/00046 (no code change)
- **What:** Receipt GNP/IN/00046 failed with "You must enter a serial number for each line of PCB-BMS-6L". Cause: its Resupply picking WH/RES/00018 (Stock -> Subcontracting Location, the parts Voltrak sends to Pragati) was never validated, so the PCB and IC components had no lot on the subcontract MO. Validated WH/RES/00018 and set the same lots on the MO component lines (PCB-BMS-6L: Check1, IC-MCU32/IC-MON16/IC-CAN485: -STK-0001).
- **Why:** Odoo needs a lot on every tracked component the subcontractor used, for traceability.
- **Impact:** Data only. Correct order for any PCB order: 1) validate the Resupply picking, 2) subcontractor completes steps and records boards, 3) validate the receipt.

## Step 41 - Data fix: lots on MO WH/MO/00127 (no code change)
- **What:** "Produce All" on WH/MO/00127 (BESS-215) said "You need to supply a Lot/Serial Number: MOD-143, GL-PRO". Cause: Step 37 had set free stock of MOD-143 and GL-PRO to 0, so the MO consumed components that had no serial. Put back the MOD-143 (5) and GL-PRO (53) serials removed in Step 37, and put lots on the MO lines. The 215 kWh cabinet needs 15 MOD-143 but only 5 existed, so 10 more MOD-143 serials (M143-26-0079 onwards) were added by inventory adjustment and used on the MO.
- **Why:** serial-tracked parts need a serial when consumed; the shortage demo is already served by the buyable components (Step 38), so Step 37 was not needed.
- **Impact:** Data only. Step 37 is reverted for MOD-143 and GL-PRO (PCBA-BMS left as is).

## Step 42 - Manufacturing orders pick serial / lot numbers by themselves
- **What:** When "Produce All" / "Mark Done" is pressed on an MO, every serial or lot tracked component line that has no number now gets one automatically (new file `models/mrp_autolot.py`). Free lots in stock are used first, oldest first. Serial products are split into one line per unit. If no free lot is left, a new number `<code>-AUTO-nnnn` is created with one unit added to stock for it, so stock does not go negative.
- **Why:** MOs for the 215 kWh cabinet stopped with "You need to supply a Lot/Serial Number" whenever MOD-143 / GL-PRO stock was short. The user wants the MO to just go through.
- **Impact:** Only MOs not yet done. Nothing changes when lots are already chosen. Code only (server restart needed, no module upgrade).

## Step 43 - Portal wording: "the company" instead of "Voltrak"
- **What:** On the subcontractor order page the status badges and the green button now say "Received by the company", "Boards sent to the company", "Boards registered and sent to the company" and "The company will receive and test them".
- **Why:** The portal is used by the subcontractor, so it should speak neutrally about the customer company.
- **Impact:** Only text in the portal template.
