# AccelUAV Demo – Change Log (plain language)

Every change made for the AccelUAV demo is written here: **what** was done, **why**, and **what it means for you**.
Nothing in Odoo's own code was touched. Everything is in this module (`advance_drone`) or in the new database `accel_demo`.

---

## 1. New database `accel_demo` + its own config
- **What:** Created a brand-new database `accel_demo` and a separate config file `/home/csl/Desktop/odoo_18/accel_demo.conf` that runs on **port 8099** (free port).
- **Why:** The demo must not touch any other database (ibsolar, solar, etc.).
- **Impact:** Open http://localhost:8099 to see the demo. Other projects are unaffected. It reuses the existing `odoo-data` folder (only a `filestore/accel_demo` and a log `accel_demo.log` are added there).

## 2. Company set up as AccelUAV Technologies Pvt Ltd (Hyderabad, India)
- **What:** Renamed the default company, set country India / Telangana, INR currency, GSTIN, address.
- **Why:** Demo must look like the client's own company with Indian accounting and GST.
- **Impact:** India chart of accounts and GST taxes were auto-loaded when Accounting was installed.

## 3. All Odoo 18 Enterprise apps installed (331 modules)
- **What:** Sales, CRM, Purchase (+alternatives/RFQ comparison), Inventory + Barcode, Manufacturing, PLM, Shop Floor, Quality, Maintenance, Project, Timesheets, Helpdesk, Field Service, Subscriptions, Accounting, India e-invoice / e-way bill / GSTR reports, TDS/TCS, Expenses, Employees, Attendance, India Payroll, Recruitment, Time Off, Appraisals, eLearning, Skills, Documents, Sign, Knowledge, Dashboards.
- **Why:** The client wants one system for everything (replacing Excel, Tally, Spectrum).
- **Impact:** Every module in the client's wish-list exists in this Enterprise build – nothing had to be substituted.

## 4. Custom module `advance_drone` (the "20–30% customization")
Location: `/home/csl/Desktop/odoo_18/demo_modules/odoo_demo_env/advance_drone`. Custom menus no longer carry a "(Custom)" suffix (removed on request).
| Piece | What it does | Why |
|---|---|---|
| Flight / Field Test Report | Test sheet with parameters table (endurance, range, payload, wind, altitude, battery), attachments, revision, retest link, PDF | Replaces Excel flight-test sheets |
| QC Failure Disposition | When a check fails, QC team picks REWORK / SCRAP / REUSE with reason; auto-creates rework MO / scrap order / return-to-stock; chatter = audit trail | Client's "in-charge team decides" process |
| Tender / Bid Tracker | Tender no., EMD, dates, trial unit (single MO), trial result, status Bid → Trial → Won/Lost, linked to quotation | Defense tender flow |
| R&D cost tracking | One R&D cost account per product; report "Total R&D spend per product"; prototype costing | "How much did we spend on this product?" |
| Certification records | Test/cert record per product revision with reports, corrective action, retest status | Client's testing & certification wish |
| Traceability | Drone serial → all serial parts (vendor, PO, receipt date); component serial → drones; buttons on the serial number | Serial = single source of truth |
| AMC generator | Contract lines with 1 / 3 / 6 / 12-month triggers auto-create Field Service visits + printable pre-use checklist | No standard AMC SOP at client |
| Warranty → Engineering | Helpdesk ticket + field task tied to unit serial and failed component; second failure of same part auto-creates a Corrective Action (and an ECO on request) | Recurring failures go back to R&D |
| Supplier qualification, training matrix, engineering workload | Records and reports for lab & team operations | Client's lab/team ops wish |
| Vendor price comparison | Per component across vendors: price (converted to INR), lead time, MOQ, last PO price, rating, best price highlighted | Their main sourcing pain |
| Dashboards (OWL) | One dashboard app; each user only sees the sections for their own team | "Everyone sees only their own work" |
| Security | Team groups + record rules (WH-1 / WH-2 stores see only their warehouse; field engineers see only own visits) | Access control demo |

## 5. Fixes made while building
- Report files were loaded after the views that call them → reordered in the manifest.
- The workload report used a column that does not exist (`is_closed`) → now uses the task state.
- Added extra tax-withholding apps (`l10n_in_withholding`, TDS/TCS report) for TDS on vendor bills.

*(Later steps – users, master data, story data, documents – are appended below as they are done.)*

---

## 6. Master data and the complete story (seed scripts in `seed/`)
- **Users & people:** 15 demo users in 12 team roles (password `demo123`), 45 employees in 11 departments, skills and eLearning courses. *Why:* "each team sees only its own work". *Impact:* every user lands on their own dashboard; menus are role-specific.
- **Catalogue modelled on acceluav.com (names slightly changed):** ACE-V Hybrid VTOL ISR Drone (payload + battery variants), Vinashak-S Interceptor, TacSentinel Wearable, sub-systems, 70+ products, serials only on high-value parts, multi-level BOMs, work centers, DaaS / AMC / training services.
- **Vendors, prices, customers, stock:** 10 vendors (2 foreign), 140 vendor quotes, 8 customers, opening stock in both warehouses, reorder rules, QC points.
- **The full story, already run:** tender → quotation → R&D project → 4-vendor RFQ → MD approval → receipt with serials → ECO / BOM Rev 2 → sub-assemblies + trial unit → pre-handover QC fail → REWORK → re-check → flight tests + certificates → trial delivery → order (2 drones + 2 GCS) → delivery with serials → GST invoice → payments → AMC (17 visits) → tickets → recurring failure to R&D → TDS bill, IGST and Bengaluru-branch invoices → attendance, payroll, recruitment. *Impact:* a finished story to click through. Left open on purpose: PO P00007 (approve as MD), ECO-FCK-002 (approve as QC), CAPA/0002 (raise ECO), bank statement lines (reconcile).
- **Problems found and fixed while running it (all inside the module):**
  - Stores users could not finish transfers when an MO was waiting (no read access to work orders) → access added.
  - Odoo refuses to produce the same serial twice, which a rework needs → rework orders are exempt, nothing else changed.
  - Orders made by a Purchase *Manager* skip approval in Odoo → the buyer is a Purchase *User*, so orders above ₹1 L go to the MD.
  - Payments were saved without journal entries (bank journal had no Outstanding Receipts/Payments account) → accounts set, payments re-registered, receivables/payables now correct.
  - R&D accounts moved to the default analytic plan so purchases and test costs count in "R&D spend per product".

## 7. Dashboards (real Odoo screens)
- **What:** 10 team dashboards (Management, Sales, Purchase, Stores, Production, Quality, R&D, After-sales, Finance, HR) plus **Traceability by Serial** (type a serial → components, vendor, PO, QC, flight tests, delivery, invoice, AMC, tickets).
- **Impact:** numbers come from live queries; every tile, bar, table row and alert opens the exact records behind it; layout scales from phone to projector and fills the page; each user lands on their own dashboard after login.
- **Incident:** a stylesheet error briefly blanked the whole Odoo screen, and an old menu pointed to a deleted action. Both fixed.

## 8. Files added
`README.md`, `setup_demo.sh`, `accel_demo.dump` (DB backup), `AccelUAV_Flow.png`, Knowledge article "Data security & hosting".
**Not done yet:** DEMO_SCRIPT.md, REQUIREMENT_COVERAGE.md, GAPS_AND_CUSTOMIZATION.md, client Q&A list.

## 9. Admin could see only 2 dashboards (fixed)
- **What:** The Administrator user was added to the "Management" group (in `security/accel_groups.xml` and in the live DB).
- **Why:** Dashboard menus are shown by team group; admin was in none of them, so only Stores and Traceability showed.
- **Impact:** Admin now sees all 10 dashboards plus Traceability and all custom menus.

## 10. Connected flow: every form has a "next step" button and smart buttons
- **What:** New files `models/links.py` and `views/links_views.xml`. Each form now has a button that creates the next record and opens it, and the earlier form shows a smart button pointing to it (and back).
- **Why:** The demo should move from one module to the next with clicks, not by searching menus.
- **Chain:** CRM Lead → *Create Tender* → Tender → *Build Trial Unit* → Trial MO → *Buy Short Components (RFQ)* → Purchase Orders → MO *Create Flight Test* → Flight Test → *Raise Corrective Action* → Corrective Action → *Raise ECO* → ECO. Tender → *Create Quotation* → Sales Order → *Create AMC Contract* → AMC. Helpdesk Ticket → *Raise Corrective Action to R&D* → Corrective Action.
- **Impact:** Smart buttons show only when the linked record exists. No data was changed; only screens and buttons.

## 11. Plain-language help on every custom field
- **What:** Every field added by this module now has a short help text in simple words (hover the field label, or the small "?" mark, to read it).
- **Why:** So anyone in the demo can understand what to type in each box without a manual.
- **Impact:** Only tooltip text changed; no data, screens or logic were touched.

## 12. "Buy Short Components (RFQ)" now buys only what the MO really lacks
- **What:** Shortage = quantity the MO needs minus what is already reserved for it minus free stock in its source location (`_accel_short_qty` in `models/links.py`). The 3 RFQs already created for WH2/MO/00022 (P00012-P00014) were corrected to these quantities.
- **Why:** The first version counted other orders' demand and doubled the quantities (e.g. 8 ESCs instead of 4).
- **Impact:** RFQ quantities now match the MO's "To Consume" column.

## 13. "Transfer from WH-1 to WH-2" button on the Manufacturing Order
- **What:** New button + smart button ("WH Transfers") on the MO. It creates an internal transfer for the short components from the other warehouse's stock to the MO's source location and reserves the stock.
- **Why:** Purchases are received into WH-1 (stores) but the assembly MO consumes from WH-2, so the MO still said "Not Available" after receipts.
- **Impact:** After receiving POs, click the button, validate the transfer, and the MO becomes available.

## 14. RFQs from the MO now deliver into the MO's own warehouse
- **What:** "Buy Short Components (RFQ)" sets the PO's receipt type to the receipts of the warehouse building the MO (WH-2 for the drone).
- **Why:** Goods were landing in WH-1 and then needed a manual transfer to WH-2.
- **Impact:** After you validate the receipt the parts are already in WH-2 and the MO shows available. (The WH-1 → WH-2 transfer button stays for genuine stock moves between warehouses.)

## 15. Administrator linked to an employee record
- **What:** Re-activated the archived HR employee "Administrator" linked to the admin login.
- **Why:** Odoo refuses to start a work order unless the logged-in user is an employee ("link this user to an employee").
- **Impact:** Admin can now start and finish work orders on the shop floor.

## 16. WH2/MO/00022 unblocked (serials on consumed parts)
- **What:** Validated transfer WH1/INT/00009 (parts moved to WH-2 with their serials), added one serial each of Flight Controller Kit and Gimbal Camera Module to WH-2 stock, and re-reserved the MO so every serial-tracked part now carries a serial number.
- **Why:** "Close Production" said serial numbers were missing; the parts were reserved without serials and the transfer had not been validated.
- **Impact:** The MO can now be closed.

## 17. PDF reports enabled (wkhtmltopdf)
- **What:** Installed the official wkhtmltopdf 0.12.6.1 binary for the current user in `/home/csl/bin` (not system-wide; Ubuntu 26.04 no longer packages it) and restarted the server.
- **Why:** Flight test and AMC checklist reports showed as HTML because Odoo could not find wkhtmltopdf.
- **Impact:** "Print Report (PDF)" now downloads a real PDF.

## 18. Delivery for the trial order moved to WH-2
- **What:** Sales order S00006 now ships from WH-2; delivery WH1/OUT/00002 re-pointed to WH-2 Delivery Orders; two Ground Control Station serials (GCS-26-0101/0102) added to WH-2 stock.
- **Why:** The finished drone sits in WH-2 but the order defaulted to WH-1, so the delivery said "Not Available".
- **Impact:** The delivery can reserve the trial drone and be validated; the 2nd drone goes to a backorder.

## 19. Every new sales order ships from the right warehouse automatically
- **What:** `sale.order` now picks the warehouse of its tender (Build in Warehouse), otherwise the dispatch warehouse WH2 (setting `advance_drone.dispatch_warehouse_code`).
- **Why:** Finished drones are in WH-2 but orders defaulted to WH-1, so deliveries said "Not Available".
- **Impact:** New quotations, and the deliveries made from them, are created in WH-2 with no manual change.

## 20. Traceability now counts the shop-floor quality checks of a drone
- **What:** The "Quality checks" card and the timeline on Traceability by Serial now also include the checks done on the MO that built the serial.
- **Why:** Final QC checks are saved against the MO, not the serial, so the card showed "0 pass / 0 fail".
- **Impact:** DRN-ACE-26-0010 now shows its real pass/fail count.

## 21. Demo steps run from the backend (R&D loop)
- **What:** ECO0004 (second connector set on the Flight Controller Kit) was approved by QC (Sunita Sharma) and applied: BOM FCK-R1 is now revision 2 with 2 male connectors. The corrective action "Recurring failure: [GIM-3A]" had its root cause filled in and an ECO raised from it.
- **Why:** So the R&D / engineering part of the story is complete without manual clicking.
- **Impact:** ECO0004 shows Effective; the gimbal corrective action now points to its own ECO. The open items "ECO-FCK-002" and "CAPA/0002" are no longer left for a live click.

## 22. No surprise "Access Error" after a next-step button
- **What:** Every next-step button (Create Tender, Build Trial Unit, Create Quotation, Buy Short Components, Transfer, Create Flight Test, Raise ECO, Create AMC, Raise Corrective Action) now opens the new record only if the logged-in user is allowed to see it. Otherwise the user stays on the same form, which now shows the new smart button.
- **Why:** After "Build Trial Unit", a sales user was thrown into the MO screen, which reads quality checks they cannot see, and got an Access Error.
- **Impact:** The error appears only if the user clicks a smart button they have no rights for. Admin has read/write/create/delete on every business model (checked), so admin never sees it; only Odoo's internal log/wizard tables are excluded by design.

## 23. Duplicate R&D spend rows removed
- **What:** Deleted 3 duplicate cost lines (environmental test, EMI/EMC test, field test logistics) that had been created twice by the demo data loader.
- **Why:** The R&D spend list and dashboard double-counted test costs (₹7.53 L shown instead of ₹3.87 L).
- **Impact:** R&D spend is now correct: tests ₹3.66 L + engineering timesheets ₹21,600.

## 24. Purchase / Supply Chain team can open Manufacturing
- **What:** The "Supply Chain / Purchase Team" role now includes Manufacturing User.
- **Why:** The Confirm / Buy Short Components / Transfer buttons live on the Manufacturing Order, and Suresh Reddy could not even see the Manufacturing app.
- **Impact:** Suresh can open MOs, confirm them and raise RFQs and transfers.

## 25. Opening a record no longer fails because of the little counters on smart buttons
- **What:** The counters on smart buttons (flight tests, purchase orders, transfers, AMC, corrective actions, tenders, tickets) are now counted with system rights.
- **Why:** Suresh opened an MO and got "not allowed to access Flight / Field Test Report", because the form counts flight tests even though he has no right to open them.
- **Impact:** Any user can open a form; the number shows on the smart button, and the access message appears only if the user clicks a button for a record they may not see.

## 26. Flight Controller Kit serial added for WH2/MO/00023
- **What:** One serial of the Flight Controller Kit (SUB-FCK-26-0102) was added to WH-2 stock and attached to the interceptor MO.
- **Why:** The kit had no real stock in WH-2, so the MO reserved it with no serial and "Produce" failed ("You need to supply a Lot/Serial Number").
- **Impact:** The MO can be produced.

## 27. Backorder MO WH2/MO/00023-002 given Flight Controller Kit serials
- **What:** Four Flight Controller Kit serials were stocked in WH-2 for the backorder MO (4 units) and the first one is marked as consumed for the unit being produced.
- **Why:** The backorder is a new MO, so it had the same missing-serial problem as the first one.
- **Impact:** The backorder can be produced one unit at a time.

## 28. Buffer stock of in-house sub-assemblies in WH-2
- **What:** Added serial-numbered stock to WH-2: Flight Controller Kit ×25 (SUB-FCK-26-0201…0225), Gimbal Camera Module ×25 (SUB-GIM-26-0201…0225), Ground Control Station ×10 and Swarm Telemetry Link ×10.
- **Why:** These parts are made in-house and have no vendor, so the RFQ button cannot buy them; new orders failed at "Produce" with "You need to supply a Lot/Serial Number".
- **Impact:** New drone orders and deliveries can use these units without extra stock fixes.

## 29. Dashboards no longer fail for users who may open them
- **What:** Read-only access added so every dashboard a user can open also loads for them: the Flight Test team can read R&D spend, prototypes, ECOs and engineering workload; Management can read payslip batches.
- **Why:** Karan Malhotra (flight test) landed on the R&D dashboard and got "not allowed to access R&D Spend per Product".
- **Impact:** All 15 demo users' own dashboards load without an Access Error (tested by script). Read-only: no extra edit rights were given.

## 30. Flight Test team can read ECO stages (R&D dashboard landing)
- **What:** Read-only access to ECO stages, types, tags and approval templates for the Flight Test team.
- **Why:** After the previous fix Karan still got "not allowed to access ECO Stage" on login; the R&D dashboard shows ECO status.
- **Impact:** Karan's landing dashboard now loads (checked by running the dashboard as Karan). Read-only.

## 31. Traceability by Serial works for every team
- **What:** The serial lookup now reads its data with system rights (read-only).
- **Why:** Karan searched a serial and got "not allowed to access AMC covered unit"; a serial's story spans sales, purchase, quality, service and finance, and no single team can read all of it.
- **Impact:** Anyone who can open the Traceability screen sees the full story of a serial (tested for all 15 users). Opening a linked record from it still checks the user's own rights, so the access message appears only on that click.

## 32. Flow diagram corrected (AccelUAV_Flow.png / .html)
- **What:** Fixed lines that no longer matched the system: purchases now receive into WH-2 (not WH-1), RFQ wording, biometric attendance marked "planned", e-invoice marked as needing the GST portal link, trial/order wording, removed the unverified "drawing and change sheet" claim. Added a strip for the 10 role dashboards + Traceability by Serial and a "next-step buttons" note.
- **Why:** The diagram should only say what the demo really does.
- **Impact:** Picture only; no system change.

## 33. R&D spend data for more products + R&D dashboard opens on "Year"
- **What:** Added recorded R&D costs for three more products: Vinashak-S Interceptor (the three trial-unit purchase orders P00015-P00017 converted to rupees, engineering hours, field-trial logistics), Flight Controller Kit (ECO0004 design hours and validation test) and Gimbal Camera Module (root-cause hours and vibration test). Added a prototype record for the interceptor. The R&D dashboard now opens on "Year" instead of "This month".
- **Why:** On 1 December "This month" had no spend, so the R&D spend card showed ₹0 and "No data yet".
- **Impact:** R&D spend per product shows 4 bars, each clickable to its cost lines. Totals: ACE-V ₹11,28,551; Vinashak-S ₹4,00,669; Flight Controller Kit ₹36,400; Gimbal ₹31,700; all products ₹15,97,320.

## 34. Serial-less reservations removed; shortages now show up early
- **What:** When an MO is confirmed or "Check availability" is clicked, empty reservations on serial/lot-tracked parts (reserved with no serial number) are dropped. The shortage maths for "Buy Short Components" and "Transfer from WH-1 to WH-2" now counts only stock and reservations that carry a serial. The buttons also leave a note on the MO listing parts they could not move or buy. Existing open MOs were cleaned.
- **Why:** Odoo reserved serial parts without serials; the buttons believed it ("nothing to transfer / nothing to buy") and the error only came at "Produce".
- **Impact:** A new MO shows "Not Available" with a red icon for any serial part without real stock; Transfer and RFQ buttons then act on it; Produce no longer fails for missing serials unless the part truly was never received.

## 35. Hours estimation sheet
- **What:** `AccelUAV Hours Estimation.xlsx` in the module folder, in the same layout as the Kanwar Sons sheet (Milestone / Modules / Description / PM / TL / Dev / QA / Total, with totals as formulas). 20 milestones that list only what was built in this module.
- **Why:** To scope the work in the format the team already uses.
- **Impact:** Document only; the PM / TL / Dev / QA hours are estimates and can be edited.
- **Update:** The first two milestones now carry the headings "Discovery Sessions" and "Odoo Setup & Configuration", as in the shared format (21 milestones). Hours were cut to a leaner AI-assisted estimate with a small buffer: total 506 h (PM 37, TL 62, Dev 348, QA 59), down from 835 h.

## 36. fulluserflow.md added
- **What:** A step-by-step guide to every flow in the demo, user by user (sales / CRM / tender, R&D and ECO, purchase and approval, stores, manufacturing, QC, flight test, delivery / invoice / payment, accounting, AMC / warranty / corrective action, HR, traceability, dashboards), with logins and what to fill.
- **Why:** One place a new person can follow the whole journey without help.
- **Impact:** Document only.

## 37. Module renamed
Folder and technical name changed from accel_uav_demo to advance_drone (all files, database records, dashboard paths and action tags updated). Display name unchanged.

## 38. One access group for the whole module (admin-only demo)
- **What:** The 13 team groups were replaced by ONE group, **Advance Drone → Administrator** (Settings → Users, same style as the other demo modules). Menus, views, added fields/buttons/pages, report and window actions, model access rights and dashboards now belong to this group only. Every new Python method carries `@accel_only`; every overridden standard method (MO confirm / check availability, sale warehouse default, QC fail, ticket recurrence, serial-uniqueness check) first checks the group and otherwise behaves exactly like standard Odoo. Fields added to standard models (CRM lead, sale order, MO, product, ticket, task, serial, ECO, partner, skill, analytic line) are group-restricted too and are no longer copied or tracked, so other users on the shared server never hit an access error.
- **Why:** The module goes on a shared demo server with several other demos that are also group-based; users outside this demo must not see or be changed by it.
- **Impact:** The role-wise rules (WH-1 / WH-2 stores, own flight tests, own field visits) and the 15 demo users are no longer part of the module; the `admin` user gets the group on install. Old role steps in `fulluserflow.md` are all done as Administrator.
- Finance menu 'R&D Spend per Product' (menu_fin_spend, under Accounting) kept: `accountant` (the Accounting app, which brings `account_accountant`) added to the module dependencies so its parent menu always exists; the same report is also under PLM. Visible to the Advance Drone administrator group only.

## 39. Company isolation for the three SQL reports
- **What:** Engineering Workload, R&D Spend per Product and Vendor Price Comparison are database views that read every company's rows. Each now carries a `company_id` column and a company record rule (own company or shared records only).
- **Why:** With only Advance Drones selected, the R&D dashboard read an employee of another company ("Marc D", Solar Energies) and failed with an access error; Vendor Price Comparison listed other companies' products.
- **Impact:** Each report shows only the selected companies' rows. Upgrade `advance_drone` once so the views are rebuilt (restart alone is not enough).
