# AccelUAV Odoo 18 Enterprise demo

- **URL:** http://localhost:8099 · **Database:** `accel_demo` · **Config:** `/home/csl/Desktop/odoo_18/accel_demo.conf`
- **Start server:** `cd /home/csl/Desktop/odoo_18 && PYTHONPATH=myenv_18/lib/python3.12/site-packages /usr/bin/python3.12 -s odoo/odoo-bin -c accel_demo.conf`
- **Restore from backup:** `dropdb --if-exists accel_demo && createdb accel_demo && pg_restore -d accel_demo accel_demo.dump` (file is in this folder; attachments live in `odoo-data/filestore/accel_demo`).
- **Rebuild from scratch:** `./setup_demo.sh` (long run; applies the scripts in `seed/` in order).
- **Change log (what / why / impact):** `changes.md` · **Flow diagram:** `AccelUAV_Flow.png`

## Logins (password for all demo users: `demo123`)
| Team | Login | Lands on |
|---|---|---|
| Administrator | admin / admin | full access |
| Managing Director | rajesh.menon@accel-demo.com | Management dashboard |
| Sales & Tender Manager | priya.nair@accel-demo.com | Sales & Tenders |
| Supply Chain / Purchase | suresh.reddy@accel-demo.com | Purchase & Vendors |
| Stores In-charge WH-1 | anil.kumar@accel-demo.com | Stores (WH-1 only) |
| Stores In-charge WH-2 | kavitha.rao@accel-demo.com | Stores (WH-2 only) |
| R&D / Design Engineer | arjun.varma@accel-demo.com | R&D |
| R&D Head (ECO approver) | meera.iyer@accel-demo.com | R&D |
| Production Manager | vikram.singh@accel-demo.com | Production |
| Shop-floor operator | ramesh.yadav@accel-demo.com | Production |
| QC In-charge | sunita.sharma@accel-demo.com | Quality |
| Flight Test Engineer | karan.malhotra@accel-demo.com | R&D |
| Finance Manager | deepak.joshi@accel-demo.com | Finance |
| HR Manager | anjali.desai@accel-demo.com | People & HR |
| Service / AMC Manager | mohan.das@accel-demo.com | After-sales |
| Field Engineer | imran.sheikh@accel-demo.com | After-sales |

## Suggested run order (story)
1. Sales: tender TSRSC/UAV/2026/114 (won) → quotation → order S00002.
2. Purchase: P00003 (4-vendor RFQ, cheapest picked), P00006/P00008 (MD approvals), **P00007 waiting approval** (approve live as rajesh.menon).
3. PLM: ECO-ACE-001 (motor swap, BOM Rev 2 effective); **ECO-FCK-002 waiting QC approval** (approve live as sunita.sharma).
4. Manufacturing: trial MO WH2/MO/00011 and the order MOs; Quality → Failure Disposition QCD/0004 (REWORK).
5. Flight tests FTR/2026/0001 (fail) → 0002 (retest pass); Certification records.
6. AccelUAV Dashboards → **Traceability by Serial**: try `DRN-ACE-26-0002`, `MOT-U8-26-0005`.
7. After-sales: AMC/2026/0002 (17 visits), gimbal tickets, **CAPA/0002** (raise ECO live).
8. Finance: INV/26-27/0001 (CGST+SGST, 60% paid), IGST invoice, Bengaluru branch invoice (switch company), TDS bill, bank statement lines to reconcile.
9. HR: attendance (biometric-style), payroll batch, recruitment "Flight Test Engineer".

## Known limits (be upfront in the demo)
- **E-invoice (IRN) and e-way bill** need the GST portal / Odoo IAP connection; data and buttons are ready, nothing is submitted offline.
- Biometric device and the design-software link are not integrated (described only).
- Sign (NDA) and Documents are installed but not pre-filled.
- Not written yet: DEMO_SCRIPT.md, REQUIREMENT_COVERAGE.md, GAPS_AND_CUSTOMIZATION.md, client Q&A list.
