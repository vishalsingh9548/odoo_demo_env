# Landing page per user + Knowledge article for the security / hosting question
HOME = {'rajesh.menon': 'mgmt', 'priya.nair': 'sales', 'suresh.reddy': 'purchase', 'anil.kumar': 'stores', 'kavitha.rao': 'stores',
        'arjun.varma': 'rnd', 'meera.iyer': 'rnd', 'vikram.singh': 'production', 'ramesh.yadav': 'production', 'sunita.sharma': 'quality',
        'karan.malhotra': 'rnd', 'deepak.joshi': 'finance', 'anjali.desai': 'hr', 'mohan.das': 'service', 'imran.sheikh': 'service'}
for login, key in HOME.items():
    u = user(login)
    if u:
        u.action_id = env.ref('accel_uav_demo.action_accel_dash_%s' % key).id
commit()

body = """
<h1>Data security &amp; hosting – answers to the questions asked in the discovery call</h1>
<p><em>Plain-language summary for AccelUAV. Everything below describes standard Odoo 18 Enterprise capabilities and the two hosting options discussed. No certifications are claimed; ask us for the current documents of the chosen hosting provider.</em></p>
<h2>1. Who can see what</h2>
<ul>
<li><b>Access rights by team:</b> every user belongs to one or more team groups (Sales &amp; Tenders, Purchase, Stores WH-1 / WH-2, R&amp;D, Production, QC, Flight Test, Finance, HR, Service). Menus a user may not use do not appear.</li>
<li><b>Record rules:</b> the Stores In-charge of WH-1 sees only WH-1 transfers and stock; field engineers see only their own visits; flight test engineers edit only their own reports; salespeople see their own quotations.</li>
<li><b>Approvals:</b> purchases above ₹1,00,000 need Management approval; engineering changes (ECO) need R&amp;D Head and QC approval.</li>
</ul>
<h2>2. Audit trail</h2>
<p>Every important record keeps a log (chatter) of who changed what and when – tender status, QC decisions (REWORK / SCRAP / REUSE with the reason), ECO approvals, price changes on purchase orders, serial-number movements.</p>
<h2>3. Login protection</h2>
<ul><li>Two-factor authentication (authenticator app) can be enforced per user.</li><li>Password policy and session timeout are configurable. Users can be deactivated instantly when someone leaves.</li></ul>
<h2>4. Backups and recovery</h2>
<ul><li>Full database + attachments backup (scheduled, kept off-site). A tested restore procedure is part of go-live.</li><li>On-premise or own cloud: backups are controlled by AccelUAV's IT; on Odoo-hosted plans backups are done by the hosting provider.</li></ul>
<h2>5. Encryption</h2>
<ul><li><b>In transit:</b> HTTPS / TLS for all browser and API traffic.</li><li><b>At rest:</b> depends on where it is hosted – disk-level encryption on the server or cloud volume (standard practice, configured at hosting level).</li></ul>
<h2>6. Where the system can live (your choice)</h2>
<table border="1" cellpadding="6"><tr><th>Option</th><th>How it works</th><th>Good for</th></tr>
<tr><td><b>A. Odoo-hosted</b></td><td>Hosted on the vendor's servers under a signed NDA / data-protection contract.</td><td>Fast start, no server to maintain.</td></tr>
<tr><td><b>B. On-premise / own server</b></td><td>You buy the licence; the system runs on your physical server inside your network, even offline from the internet.</td><td>Defence-sensitive data, full control.</td></tr>
<tr><td><b>C. Own cloud server</b></td><td>Your own account on a cloud provider (for example DigitalOcean, which our implementation team already uses); you hold the keys and access.</td><td>Control with less hardware effort.</td></tr></table>
<h2>7. Data ownership</h2>
<p>The data belongs to AccelUAV. It can be exported at any time (Excel/CSV and a full database dump) so there is no lock-in. Source documents (drawings, reports, certificates) are stored as attachments you can download.</p>
<h2>8. Third-party tools and your design software</h2>
<p>Integrations (design software, biometric devices) are possible through Odoo's API; each link is scoped to the minimum data needed and can be switched off. See <i>GAPS_AND_CUSTOMIZATION.md</i> for effort and approach.</p>
"""
Art = env['knowledge.article']
if not Art.search([('name', '=', 'Data security & hosting')]):
    Art.create({'name': 'Data security & hosting', 'body': body, 'icon': '🔒', 'is_published': True if 'is_published' in Art._fields else False,
                'internal_permission': 'write'})
commit()
print('home actions set; article:', Art.search([('name', '=', 'Data security & hosting')]).id)
