# Advance Drone (AccelUAV) – Odoo 18 Enterprise customization

Drone manufacturing story on top of standard Odoo: CRM → Tender → trial build → purchase → stores → manufacturing → QC → flight test →
delivery → invoice → AMC / warranty → corrective action → engineering change, plus 10 dashboards and Traceability by Serial.
All custom menus belong to the Advance Drone administrator group.

## Access: one group only
Settings → Users → open a user → **Advance Drone** dropdown → **Administrator**.

* Users **with** the group see every menu, dashboard, field, smart button and next-step button this module adds, and get its
  automatic behaviour (WH-2 as default delivery warehouse, serial-less reservation clean-up, QC failure decision, recurring-failure alert).
* Users **without** the group see none of it and standard Odoo behaves exactly as before, so other demos on the same server are not affected.
* The group is applied on: menus, views (every added field / button / page), report and window actions, model access rights,
  every new Python method (`@accel_only`), every overridden standard method (checked inside) and the dashboards' data calls.
  The group definition is in `security/accel_groups.xml`, the helper in `models/group.py`.

## Install
1. Create a database (company country India so the GST chart loads), install the module **Advance Drone**.
2. Settings → Users → give your user *Advance Drone → Administrator* (the `admin` user gets it automatically).
3. Open the app **AccelUAV Dashboards**, or follow `fulluserflow.md`.

Other files: `changes.md` (every change in plain words), `fulluserflow.md` (step-by-step story), `AccelUAV_Flow.html` / `newAccelUAV_Flow.png` (flow diagram).
