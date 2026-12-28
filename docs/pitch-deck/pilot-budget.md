# Docktally — Pilot Budget (Demo Day, 4 Dec 2026)

## Recommended Slide Call-to-Action

> **A meeting with Smovengo’s maintenance lead, and €15,000 for a pilot: engineering, Paris cloud hosting, blind field walks, and a data agreement over 3 months.**

- **Recommended headline cash ask:** **€15,000** (expected cash cost **€14,834**, rounded +1.1%)
- **One-liner ("what the money pays for", 14 words):** `engineering, Paris cloud hosting, blind field walks, and a data agreement over 3 months`
- **Cash ask range (Low / Expected / High):** **€5,057 / €14,834 / €33,003** (~€5.1k – €33k)
- **Smovengo in-kind contribution (not in the cash ask):** **€2,609** expected (**€1,485 – €4,596**), representing **94 staff-hours** (~7.8 h/week) of existing Smovengo personnel
- **Full economic cost (Cash + Smovengo in-kind):** **€17,442** expected (**€6,542 – €37,598**)

---

## 1. Pilot Scope & Stage-Gate Structure

**Geography & duration:** **12 weeks (3 months)** on **central Paris** (`config.REGION`: arrondissements 1–11, **292 stations**, ~19% of Vélib’s 1,524-station / 49,198-dock network), while continuing to poll **Lyon (465 stations)** as a labelled regression benchmark.

Why this scope rather than all 1,524 stations:
1. Central Paris is already built into `velib-explorer/` with October and late-November baseline snapshots, and station density (~250–350 m spacing) lets a mechanic or walker inspect 20 stations on foot in a single ~3.5-hour morning round without a van.
2. Recording all 1,524 Paris stations in the background costs almost nothing in storage (<1 GB over 90 days) and is included in the storage allowance for offline backtesting.

**Three-stage design with a Week-4 kill gate** (directly testing the pitch’s riskiest assumption — whether Smovengo already knows which bikes are broken):

| Phase | Weeks | Activities | Deliverable / Gate |
|---|---|---|---|
| **Gate 0** *(pre-pilot, €0)* | Before kickoff | Score the frozen rule on unseen 26–30 Nov snapshots already collected in the repo (`velib-explorer/data/snapshots/`). | Confirm ≥1.5× lift on held-out Lyon days before spending pilot cash. |
| **Phase 1: Setup & Blind Calibration** | Weeks 1–2 | Deploy 24/7 collector + app to Scaleway Paris (`fr-par`), sign NDA + POC data-sharing agreement, walk **6 blind Paris rounds** (20 stations each = 120 checks; shuffled top-ranked, off-round Kaspi signals, and random controls with no scores shown). | First non-circular Paris hit rate + measurement of the "broken but shown available" blind spot. |
| **Phase 2: Workshop Reconciliation** | Weeks 3–4 | Ingest 4–8 weeks of anonymised Smovengo workshop repair records (station ID, fault type, timestamps — no rider PII); compare Docktally flags against repairs and internal detection timestamps. | **Week-4 Go/No-Go gate.** If Smovengo already flags these bikes equally early, stop here (~€7,550 spent, preserving ~€7,450 for a pivot to riders or smaller cities). |
| **Phase 3: Live Operational Trial & Model R&D** | Weeks 5–12 | Daily weekday ranked morning round (40 mornings) for central-Paris field mechanics, **1 blind audit walk/week** (8 walks = 160 checks; **14 blind walks / 280 station checks total**), weekly maintenance-lead reviews, and ML/signal R&D (LightGBM ranking, re-testing floor & bounce-back signals on Paris repair labels). | Pilot evaluation report (bikes repaired, lead-time gain, false-flag rate) and per-station licence pricing proposal. |

---

## 2. Core Assumptions & Accounting Rules

- **Currency & VAT:** Commercial quotes (cloud, legal, freelance) are listed **HT (excl. 20% VAT)**; consumer transit passes (Navigo, Vélib’) are **TTC**. If the student team executes the pilot before registering for VAT recovery, 20% VAT on external commercial invoices (Scaleway €231 + legal €1,350 + printing €80 = €1,661 HT) adds **€332**, easily absorbed inside the 15% contingency.
- **Cash ask vs. Smovengo in-kind:** Jurors/grants fund the **cash ask** (developer time, Paris cloud compute, field logistics, legal agreement, contingency). Smovengo contributes **staff time in kind** — and we count only *incremental* pilot time (blind walks, daily feedback logging, meetings, data export), not mechanics’ existing repair shifts.
- **Effective working hours (France):** Annual employer labour cost (*superbrut*) is divided by **1,607 statutory effective hours/year** (accounting for 5 weeks’ paid leave and public holidays, rather than 1,820 paid hours) for hourly rates, and **218 working days/year** (*forfait jours*) for *cadre* daily rates.
- **Snapshot data volume (measured from repo):** Full-day 60 s Parquet files in `velib-explorer/data/snapshots/` measure **0.66–0.93 MB/day** for central Paris (292 stations) and **1.67–1.92 MB/day** for Lyon (465 stations) — **~2.8 MB/day** combined (~0.25 GB over 90 days). Unclipped full Paris (1,524 stations, ~5.2×) + Lyon + workshop exports + feature tables stay well under **5 GB**; we budget **50 GB** conservatively.

---

## 3. Detailed Cost Breakdown (Expected Case, 3 Months)

### A. Cash Ask — Funded by Grant / Pilot Sponsor

| Category & Line Item | Quantity & Arithmetic | Unit Price | Expected (€) | Source / Basis |
|---|---|---|---:|---|
| **1. Compute, Storage & Hosting (Scaleway Paris `fr-par`)** | | | **€231.40** | |
| 24/7 app + poller server (`PLAY2-MICRO`, 4 vCPU / 8 GB RAM) | `€0.05508/h × 730 h × 3 mo` | €40.21/mo | €120.63 | [Scaleway Virtual Instances][s1] |
| Persistent root/data SSD (40 GB Block Storage 5K) | `40 GB × €0.095/GB/mo × 3 mo` | €0.095/GB/mo | €11.40 | [Scaleway Storage][s2] |
| Public Flexible IPv4 address | `€0.005/h × 730 h × 3 mo` | €3.65/mo | €10.95 | [Scaleway IP Billing][s3] |
| Snapshot archive (50 GB Object Storage Standard Multi-AZ; <75 GB egress free) | `50 GB × €0.01606/GB/mo × 3 mo` | €0.01606/GB/mo | €2.41 | [Scaleway Storage][s2] |
| Automated volume snapshots (40 GB) | `40 GB × €0.0357/GB/mo × 3 mo` | €0.0357/GB/mo | €4.28 | [Scaleway Storage][s2] |
| Burst ML & backtesting compute (`GP1-S` 8 vCPU/32 GB, powered off between runs) | `120 h (10 h/wk × 12) × €0.19074/h` | €0.19074/h | €22.89 | [Scaleway Virtual Instances][s1] |
| Full-network backtesting bursts (`GP1-M` 16 vCPU/64 GB) | `40 h × €0.38350/h` | €0.38350/h | €15.34 | [Scaleway Virtual Instances][s1] |
| Scratch SSD for ML features/backtests (100 GB Block Storage 5K) | `100 GB × €0.095/GB/mo × 3 mo` | €0.095/GB/mo | €28.50 | [Scaleway Storage][s2] |
| `.fr` domain (TLS via Let’s Encrypt & uptime alerts on free tier) | `1 domain/yr` *(assumption)* | €15.00 | €15.00 | Assumption (standard `.fr` registrar) |
| **2. Coder / Data Scientist Time (45 person-days across 12 weeks)** | | | **€10,716.75** | |
| Production hardening, Scaleway deploy, auth, CI & stall alerts | `9 days × €238.15/day` | €238.15/day | €2,143.35 | [Paris Junior Data Eng][s10] + [URSSAF][s7] |
| Smovengo workshop-data pipeline & Week-4 reconciliation | `8 days × €238.15/day` | €238.15/day | €1,905.20 | Same |
| Blind field-walk prep (14 packs), walk support & ground-truth QA | `8 days × €238.15/day` | €238.15/day | €1,905.20 | Same |
| ML ranking, floor/bounce-back re-test on Paris labels & backtests | `15 days × €238.15/day` | €238.15/day | €3,572.25 | Same |
| Weekly Smovengo ops syncs & final readout/pricing report | `5 days × €238.15/day` | €238.15/day | €1,190.75 | Same |
| **3. Field Operations Logistics** | | | **€600.60** | |
| Vélib’ V-Max passes (needed to test bike unlock/rentability on blind walks; 12-mo minimum commitment) | `2 passes × €111.60/yr` (€9.30/mo) | €111.60/yr | €223.20 | [Vélib’ Métropole][s14] |
| E-bike unlock test fees during blind walks | `50 tests × €0.50/ride` *(assumption)* | €0.50/ride | €25.00 | [Vélib’ Métropole][s14] |
| Paris transit (50% statutory employer share of Navigo Mois, 2 team members) | `2 × €45.40/mo × 3 mo` (50% of €90.80) | €45.40/mo | €272.40 | [Service-Public][s13] / [IDFM][s13b] |
| Printed blind sheets (~200 pages), clipboards, weatherproof folders | Lump sum *(assumption)* | €80.00 | €80.00 | Assumption |
| **4. Legal & Data-Sharing Agreement** | | | **€1,350.00** | |
| Mutual NDA (startup lawyer median fixed fee) | `1 agreement` | €360.00 HT | €360.00 | [Swim Legal][s15] |
| Pilot / POC data-sharing agreement (IP + non-PII RGPD clause) | `1 agreement` | €990.00 HT | €990.00 | [Swim Legal][s15] |
| **Subtotal — Direct Cash Costs** | | | **€12,898.75** | |
| **5. Contingency (15% on direct cash)** | `15% × €12,898.75` | 15% | **€1,934.81** | Buffers winter weather delays, schema cleanup, or non-recoverable VAT (~€332) |
| **TOTAL CASH ASK (Expected)** | | | **€14,833.56** | **→ Slide headline: €15,000** |

*Coder rate derivation:* Bottom of the Paris Junior Data Engineer range (**€38,000/yr gross** = €3,166.67/mo, [Lity 2025–2026][s10]) run through the official URSSAF simulator ([mon-entreprise.urssaf.fr][s7], small SAS <11 employees, *cadre*) gives **€4,326.42/mo** total employer cost (*superbrut*) = €51,917.04/yr ÷ 218 effective working days = **€238.15/day**. 45 person-days over 12 weeks equals ~3.75 person-days/week (two ESILV engineers working ~2 days/week each, or one full-time junior developer for ~2 months). Tabular ML on <1 GB of Parquet runs comfortably on CPU (`GP1-S`/`GP1-M`), avoiding unnecessary GPU spend.

*RGPD note:* GBFS contains zero personal data, and workshop records only require `station_id`, hashed/internal `bike_id`, `fault_type`, and timestamps — **no rider identities or trip traces**. Explicitly excluding PII in the POC agreement avoids a full GDPR DPIA (*AIPD*).

---

### B. Smovengo In-Kind Contribution — Existing Staff Time (Not in Cash Ask)

| Smovengo Role | Gross Salary Basis | URSSAF Superbrut (400-staff Paris firm) | Effective Hourly Rate (÷ 1,607 h/yr) | Pilot Hours (12 wks) | In-Kind Value (€) |
|---|---|---:|---:|---:|---:|
| **Field Mechanic / Cycle Technician** | €1,950/mo *(just above 1 Dec 2026 SMIC of €1,897.35; matches Smovengo ads)* ([SMIC][s4], [Smovengo][s8]) | €2,179.78/mo *(incl. 2026 RGDU reduction)* ([RGDU][s6], [URSSAF][s7]) | **€16.28/h** *(~€18/h w/ meal & Navigo)* | **60 h** (5.0 h/wk: 14 blind walks × 3.5 h + 40 × 15 min logging) | **€976.63** |
| **Maintenance Lead** (*Responsable maintenance*) | €55,000/yr (€4,583.33/mo, IDF midpoint €50k–€60k) ([Travail-Industrie][s9]) | €6,604.13/mo (*cadre*) ([URSSAF][s7]) | **€49.32/h** (€363.53/day) | **18 h** (1.5 h/wk: kickoff, Gate 2, closeout + 12 weekly 30-min syncs) | **€887.67** |
| **Data / IT Engineer** | €52,000/yr (€4,333.33/mo, IDF midpoint €46k–€59k) ([Lity][s10]) | €6,229.10/mo (*cadre*) ([URSSAF][s7]) | **€46.51/h** (€342.89/day) | **16 h** (~2 days: anonymised workshop export setup + refreshes) | **€744.24** |
| **TOTAL SMOVENGO IN-KIND** | | | | **94 h (~7.8 h/wk)** | **€2,608.54** |

---

## 4. Sensitivity Range: Low / Expected / High

| Cost Line | Low (€) | Expected (€) | High (€) | Key Driver of Variation |
|---|---:|---:|---:|---|
| **Compute, Storage & Hosting** | €67 | €231 | €480 | Low: `DEV1-M` + 50 h `GP1-S`. Exp: `PLAY2-MICRO` + Block SSD + 160 h `GP1-S/M`. High: `GP1-XS` SLA + 300 h `GP1-M/L`. |
| **Coder / Data Scientist Time** | €3,969 | €10,717 | €24,750 | Low: 2 × 3-mo student interns at 2026 legal floor (`2 × 441 h × €4.50/h`, 0% charges, [Service-Public][s5]). Exp: 45 d @ €238.15/d junior salaried cost. High: 55 d @ €450/d HT Paris junior freelance TJM ([FreelanceClair][s11], full-network + GMAO API). |
| **Field Logistics** | €162 | €601 | €968 | Low: 1 V-Max pass + €50 print (existing Imagine R). Exp: 2 V-Max + 50% Navigo + kit. High: full Navigo × 2 + 100 e-bike tests + kit. |
| **Legal & Data Agreement** | €200 | €1,350 | €2,500 | Low: automated Legaltech templates ([Legalstart][s15b]). Exp: lawyer NDA + POC medians (€360 + €990, [Swim Legal][s15]). High: custom SaaS/IP POC + external DPO check. |
| **Contingency (15% on cash)** | €660 | €1,935 | €4,305 | 15% of direct cash costs. |
| **TOTAL CASH ASK** | **€5,057** | **€14,834** | **€33,003** | **Recommended slide ask: €15,000** |
| *Smovengo In-Kind (Staff Time)* | *€1,485* (52 h) | *€2,609* (94 h) | *€4,596* (162 h) | Low: 8 blind walks, 1 d IT. Exp: 14 walks, 2 d IT. High: 20 walks, 4 d IT. |
| **FULL ECONOMIC COST** | **€6,542** | **€17,442** | **€37,598** | Cash ask + Smovengo staff value |

*Why we recommend **€15,000** rather than €5,100 or €33,000:*
- **€5,100 (Low)** assumes two engineering students work full-time in Paris on the €4.50/h legal internship floor (~€683/mo) with unreviewed legal templates — fragile if the pilot runs outside a formal academic internship convention.
- **€33,000 (High)** prices external Paris freelance contractors (€450/day HT; note CNJE Junior-Entreprise client billing caps at €500 HT/day ([CNJE][s12]) and Malt’s Paris Data Scientist median across all seniorities is €539–€558/day ([Malt][s11b])) plus full-network API integration — premature before Gate 2 proves Smovengo does not already catch these bikes.
- **€15,000 (Expected, rounded from €14,834)** honestly prices the team’s 45 person-days at true Paris junior engineer employer cost (€238/day), funds sovereign Paris cloud hosting and lawyer-reviewed IP/data terms, and limits downside to **~€7,550** if the Week-4 kill gate triggers.

---

## 5. Sources (All Accessed 2 December 2026)

- **[s1]** Scaleway Virtual Instances pricing (`fr-par` DEV1, PLAY2, GP1): https://www.scaleway.com/en/pricing/virtual-instances/
- **[s2]** Scaleway Object Storage & Block Storage pricing (`fr-par`): https://www.scaleway.com/en/pricing/storage/
- **[s3]** Scaleway Flexible IPv4 billing (€0.005/h ≈ €3.65/mo): https://www.scaleway.com/en/docs/ipam/reference-content/understanding-ip-billing/
- **[s4]** Service-Public.gouv.fr — French SMIC effective 1 Dec 2026 (€12.51/h, €1,897.35/mo gross): https://www.service-public.gouv.fr/particuliers/vosdroits/F2300?lang=en
- **[s5]** Service-Public.gouv.fr — Minimum internship gratification 2026 (€4.50/h = 15% × €30 PHSS): https://www.service-public.gouv.fr/particuliers/actualites/A18709?lang=en
- **[s6]** Service-Public Entreprendre — 2026 RGDU employer social contribution reduction: https://entreprendre.service-public.gouv.fr/actualites/A18448
- **[s7]** URSSAF `mon-entreprise` official employer-cost simulator & RGDU documentation (queried live 2026-12-02 for 400-staff Paris firm & <11-staff SAS): https://mon-entreprise.urssaf.fr/simulateurs/salaire-brut-net and https://mon-entreprise.urssaf.fr/documentation/salari%C3%A9/cotisations/exon%C3%A9rations/RGDU
- **[s8]** Smovengo cycle mechanic & field station technician job postings (~SMIC to €1,950/mo gross): https://cdn.paris.fr/paris/2024/01/24/recrutement-mecanicien-ne-cycles-en-atelier-fitJ.pdf and https://www.lejobvelo.fr/detail/emploi+velo-technicienne-technicien+support+stations-v%26eacute%3Blos-smovengo-%26icirc%3Ble-de-france-interim/r/rec9KVo1XO5bEIJmp
- **[s9]** *Responsable maintenance* Île-de-France salary benchmarks (€50k–€60k confirmed): https://travail-industrie.com/fiche-salaire/responsable-maintenance
- **[s10]** Data Engineer Paris / Île-de-France salary benchmarks (€38k–€50k junior; €46k–€59k confirmed): https://lity.so/ressources/salaire-data-engineer-remuneration-facteurs-devolution-et-perspectives/
- **[s11]** Paris junior Data Science / Python freelance TJM (€350–€480 HT/day): https://www.freelanceclair.fr/tjm-par-metier.html
- **[s11b]** Malt Paris Data Scientist TJM benchmark (€539–€558/day across all seniorities): https://www.malt.fr/a/freelance/expert-data/data-scientist/paris
- **[s12]** CNJE Junior-Entreprise JEH caps (€320 gross student / €500 HT client): https://junior-atlantique.fr/blog/junior-entreprise-definition
- **[s13]** Service-Public.gouv.fr — Île-de-France Navigo Mois 2026 fare (€90.80/mo; 50% employer share = €45.40/mo): https://www.service-public.gouv.fr/particuliers/actualites/A18679?lang=en
- **[s13b]** Île-de-France Mobilités — Navigo 2026 fare announcement: https://www.iledefrance-mobilites.fr/actualites/passe-navigo-augmentation-pourquoi
- **[s14]** Vélib’ Métropole subscription offers (V-Max €9.30/mo = €111.60/yr; €0.50 first two e-bike rides/day): https://www.velib-metropole.fr/fr_FR/offers
- **[s15]** Legal contract fees in France — lawyer medians (NDA €360 HT, partnership/POC €990 HT): https://www.swim.legal/blog/tarif-avocat-contrat-commercial
- **[s15b]** Legalstart automated contract templates (<€100 HT/doc): https://www.legalstart.fr/

[s1]: https://www.scaleway.com/en/pricing/virtual-instances/
[s2]: https://www.scaleway.com/en/pricing/storage/
[s3]: https://www.scaleway.com/en/docs/ipam/reference-content/understanding-ip-billing/
[s4]: https://www.service-public.gouv.fr/particuliers/vosdroits/F2300?lang=en
[s5]: https://www.service-public.gouv.fr/particuliers/actualites/A18709?lang=en
[s6]: https://entreprendre.service-public.gouv.fr/actualites/A18448
[s7]: https://mon-entreprise.urssaf.fr/simulateurs/salaire-brut-net
[s8]: https://cdn.paris.fr/paris/2024/01/24/recrutement-mecanicien-ne-cycles-en-atelier-fitJ.pdf
[s9]: https://travail-industrie.com/fiche-salaire/responsable-maintenance
[s10]: https://lity.so/ressources/salaire-data-engineer-remuneration-facteurs-devolution-et-perspectives/
[s11]: https://www.freelanceclair.fr/tjm-par-metier.html
[s11b]: https://www.malt.fr/a/freelance/expert-data/data-scientist/paris
[s12]: https://junior-atlantique.fr/blog/junior-entreprise-definition
[s13]: https://www.service-public.gouv.fr/particuliers/actualites/A18679?lang=en
[s13b]: https://www.iledefrance-mobilites.fr/actualites/passe-navigo-augmentation-pourquoi
[s14]: https://www.velib-metropole.fr/fr_FR/offers
[s15]: https://www.swim.legal/blog/tarif-avocat-contrat-commercial
[s15b]: https://www.legalstart.fr/
