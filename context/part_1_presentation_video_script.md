# Part 1 Video Script: Automated Missed-Appointment & NCD Cohort Tracker (Blueprint)
**Target Runtime:** 10–13 Minutes  
**Presentation Deck:** `part1_blueprint_presentation.html` (Synced with `↓` / `→` step-by-step reveals)

---

## SLIDE 1: Title & Series Context
* **[Visual Action — Step 0]:** Start with the centered hero title on screen.
* **Presenter:**
  "If you’ve ever worked as a Data Officer in a busy, high-volume clinic or service facility, you know that Monday morning feeling. Before the clinical team can even pick up the phone to follow up with clients, you are buried under massive spreadsheet exports—trying to figure out who missed their visit last week, who is due next week, who belongs to the NCD cohort, and who needs to be excluded.

  Welcome back to the channel. Today, we are kicking off **Part 1** of a two-part build series where we replace that fragile manual routine with an automated, local-first data pipeline and interactive dashboard."

* **[Press `↓` — Step 1: Subtitle reveals]**
* **Presenter:**
  "Over these two parts, we are going to walk through how to take slow, error-prone appointment and Non-Communicable Disease—or NCD—follow-up routines and turn them into a structured star warehouse, deterministic cohort rules, and a fast coordinator dashboard."

* **[Press `↓` — Step 2: Today · Part 1 Card reveals]**
* **Presenter:**
  "In **Part 1—Today**, we are focusing entirely on the **Logical Design and Data Architecture**. Before we write a single line of production code, we need to map how our tables connect, how our exclusion rules work, and what the end-user interface will look like."

* **[Press `↓` — Step 3: Next Video · Part 2 Card reveals]**
* **Presenter:**
  "Then in **Part 2**, we move straight into the live build—running our Python ETL script, populating our SQLite warehouse, testing live cohort filters, logging outreach actions, and exporting clean CSV call lists."

* **[Press `↓` — Step 4: Disclaimer Banner reveals]**
* **Presenter:**
  "Before we dive in, one quick note: every patient ID, name, phone number, and dataset you see in this presentation and in our upcoming demo is **100% synthetic**. No real facility or patient records are used at any point."

---

## SLIDE 2: The Legacy Excel Bottleneck (High-Volume Facility Scenario)
* **[Press `↓` — Step 0: Slide 2 Hero Title docks]**
* **Presenter:**
  "Let’s ground this in a real-world scenario. Imagine a Data Officer working at a high-volume facility managing thousands of active clients across general care and chronic Non-Communicable Disease clinics like Hypertension and Diabetes. Every week, every month, and every quarter, leadership and outreach coordinators need two critical lists: **Missed Appointments** and **Upcoming Appointments**. And right now, the only tool available for reporting and ETL is **Microsoft Excel**."

* **[Press `↓` — Step 1: Subtitle reveals]**
* **Presenter:**
  "Now, when a facility only has a hundred records, exporting one big flat spreadsheet and filtering it by hand feels manageable. But at high volume, that 'One Big Excel Export' quickly turns into an invisible operational drain."

* **[Press `↓` — Step 2: Card 01 — Version Drift & File Chaos reveals]**
* **Presenter:**
  "First, you hit **Version Drift and File Chaos**. Every week, a fresh export gets downloaded and saved as `export_weekly_final.xlsx`, then `export_monthly_v2_revised.xlsx`. Within weeks, nobody is 100% sure which workbook contains the latest return dates or which sheet has the outreach team’s call notes."

* **[Press `↓` — Step 3: Card 02 — Human Filtering & Exclusion Errors reveals]**
* **Presenter:**
  "Second, you face **Human Filtering and Exclusion Errors**. In a real clinic, you can't just filter a date column and hand out the list. You have to isolate NCD patients, cross-match an external quarterly list of private-wing clients using VLOOKUP or XLOOKUP, and strip out clients who have transferred out or passed away. Doing that manually under time pressure is an open invitation for broken formulas, shifted ranges, or missed filters.

  Now, some of you might be thinking: *'Can’t we just use Power Query, Power Pivot, and PivotTables inside Excel to automate this?'* And it’s a fair question—Power Query and Power Pivot are great for ad-hoc exploration. **However, they still fall short of a truly automated, resilient ETL solution in a high-volume facility:**
  1. **Brittle Path & Schema Dependencies:** The moment a colleague renames a folder directory, moves a source file, or changes a worksheet tab name from `Sheet1` to `Export_Dec`, Power Query throws a `DataSource.Error` or `Expression.Error` and the entire refresh pipeline halts.
  2. **Manual Triggering & Memory Bottlenecks:** Excel still requires someone to physically open the workbook, click *Refresh All*, and wait while Power Pivot crunches hundreds of thousands of rows in RAM—often freezing mid-refresh on standard office laptops.
  3. **No Write-Back or Audit Trail:** PivotTables are read-only summaries. Coordinators can’t log whether they called or sent an SMS to a patient inside a PivotTable without breaking the layout, and Excel doesn't keep an automated audit log of how many duplicates or private records were excluded on each run."

* **[Press `↓` — Step 4: Card 03 — Hours Lost Before Outreach Starts reveals]**
* **Presenter:**
  "Which leads to the third pain point: **Hours Lost Before Outreach Starts**. Instead of spending Monday morning calling clients who missed their medication refill on Friday, data staff spend hours wrangling columns, fixing broken Power Query links, and slicing lists."

* **[Press `↓` — Step 5: Legacy vs. Target Comparison Strip reveals]**
* **Presenter:**
  "So our goal is to replace that fragile chain—*Manual Export → Copy-Paste → VLOOKUP → Filter → Save New Workbook*—with a deterministic pipeline: **Automated ETL → Central Star Warehouse → Instant Cohort Toggle & 1-Click CSV Export**."

---

## SLIDE 3: Unified Star Schema
* **[Press `↓` — Step 0: Slide 3 Hero Title docks]**
* **Presenter:**
  "To solve the limitations of flat spreadsheets and brittle Excel links, we start by organizing our data into a **Relational Star Schema** stored locally in SQLite (`data_warehouse.db`)."

* **[Press `↓` — Step 1: Subtitle reveals]**
* **Presenter:**
  "A common misconception when people look at raw clinic exports is thinking that General Patients, NCD Patients, and Private Patients are three separate, disconnected datasets. In our architecture, every single record revolves around **one central client identity** (`clinic_no`)."

* **[Press `↓` — Step 2: Star Schema SVG Diagram reveals]**
* **Presenter:**
  "Let’s trace how everything connects in this diagram:
  * Right in the center is our single source of truth for client demographics: **`dim_patient`**. Every client gets one row, anchored by a unique `clinic_no` and an internal primary key `patient_key`.
  * Up on the top left, we ingest our external quarterly **`private_patients.csv`**. During ETL, we join it against `dim_patient` using `clinic_no` and flip a clean binary flag: `is_private = 1`.
  * Over on the top right is **`fact_encounters`**. This holds visit dates, return visit dates, current regimens, and our **NCD cohort flags** (`is_ncd` and `ncd_condition`). Notice that NCD isn't a separate silo of people—it's an attribute on the client's encounter record.
  * On the bottom right is **`fact_disposals`**, which tracks terminal outcomes: whether a client has died or transferred out to another facility.
  * And on the bottom left, we have two operational tables that Excel simply cannot match: **`etl_runs`**, which records audit metrics for every pipeline execution, and **`follow_up_logs`**, which stores outreach actions like SMS reminders or rescheduled calls."

* **[Press `↓` — Step 3: 3 Key Takeaways Strip reveals]**
* **Presenter:**
  "This gives us three massive advantages over Excel: a **Single Identity Key** across all tables, **NCD modeled cleanly as a cohort tag**, and **indexed SQL views** that slice General versus NCD lists in milliseconds—even as patient volume scales into the tens of thousands."

---

## SLIDE 4: Deterministic Filtering & Cohort Rules
* **[Press `↓` — Step 0: Slide 4 Hero Title docks]**
* **Presenter:**
  "Once our data sits cleanly in the star schema, we eliminate human guesswork by encoding our business rules directly into SQL views."

* **[Press `↓` — Step 1: Subtitle reveals]**
* **Presenter:**
  "Every time the pipeline runs, it passes all records through a universal exclusion gate first, and then splits active clients into two clear operational lists—each automatically divided into **Missed** and **Upcoming** appointments."

* **[Press `↓` — Step 2: Step 1 · Universal Exclusion Gate Card reveals]**
* **Presenter:**
  "First, **who gets excluded from all follow-up lists?**
  * **Private Clients (`is_private = 1`):** Anyone matched from `private_patients.csv` is excluded automatically—even if they are enrolled in NCD care.
  * **Deceased Clients (`died = 1`):** Immediately removed so coordinators never make distressing follow-up calls to grieving families.
  * **Transferred-Out Clients (`transferred_out = 1`):** Removed because their clinical care has formally moved elsewhere.
  
  And every eligible row that passes this gate outputs the exact standardized columns coordinators need: *Clinic No, Names, Sex, Age, Contact, Last Visit Date, and Return Visit Date*."

* **[Press `↓` — Step 3: General Lists Card reveals]**
* **Presenter:**
  "Next, our **General Lists** capture **all eligible active clients**—meaning both general care clients and NCD clients—split cleanly into **Missed** (where the return visit date is before today's run date) and **Upcoming** (where the return visit date is today or within our selected future window)."

* **[Press `↓` — Step 4: NCD Lists Card reveals]**
* **Presenter:**
  "Meanwhile, our **NCD Lists** apply one additional filter—`is_ncd = 1`—to strictly isolate Hypertension, Diabetes, and combined NCD clients who passed the exclusion gate, leaving out non-NCD general patients."

* **[Press `↓` — Step 5: Auditability Strip reveals]**
* **Presenter:**
  "Best of all, there are **zero silent row drops**. Every run logs the exact count of raw rows ingested, duplicates removed, private exclusions, and disposal exclusions."

---

## SLIDE 5: End-to-End Architecture & Production Bridge
* **[Press `↓` — Step 0: Slide 5 Hero Title docks]**
* **Presenter:**
  "Now let’s look at the full end-to-end architecture and why this design is both safe to demonstrate today and sustainable for real-world deployment."

* **[Press `↓` — Step 1: Subtitle reveals]**
* **Presenter:**
  "By decoupling our extraction layer from our local data warehouse, the exact same SQLite schema and dashboard work seamlessly whether we feed it simulated CSVs or connect it to a live relational database."

* **[Press `↓` — Step 2: Architecture Flowchart SVG reveals]**
* **Presenter:**
  "Look at Stage 1 on the left:
  * **For our public demo today**, `etl.py` ingests `simulated_emr_export.csv` alongside `private_patients.csv`.
  * **In a live production environment**, we simply swap that input adapter to a **read-only (`SELECT`-only) MySQL connection** using SQLAlchemy and PyMySQL.
  
  From there, **Stage 2 (`etl.py`)** standardizes mixed date formats, deduplicates records by `clinic_no`—no matter what folder or file name changes happen upstream—joins the private exclusion list, flags NCD and disposal statuses, and writes audit stats.
  
  **Stage 3** loads everything into **`data_warehouse.db`**, and **Stage 4** serves those clean SQL views to our **Streamlit web application**."

* **[Press `↓` — Step 3: Why Read-Only SQL & Scheduled Automation Cards reveal]**
* **Presenter:**
  "Why use a direct read-only SQL connection in production instead of REST APIs or manual Excel exports? Because direct `SELECT` queries avoid API pagination limits, timeout failures, and deeply nested JSON parsing, while guaranteeing zero write risk to the hospital server. And once scheduled via Windows Task Scheduler or Cron, `etl.py` runs silently at 6:00 AM before the clinic opens—no manual *Refresh All* clicks required."

---

## SLIDE 6: Streamlit Coordinator Dashboard Wireframe
* **[Press `↓` — Step 0: Slide 6 Hero Title docks]**
* **Presenter:**
  "So what does the coordinator actually see when they open their browser in the morning? Let’s look at our interactive wireframe."

* **[Press `↓` — Step 1: Interactive Wireframe reveals]**
* **Presenter:**
  *(Click the interactive buttons right inside the slide during recording!)*
  "At the top, instead of hunting through workbook tabs, the user has two simple controls:
  * First, a **Cohort Toggle** to switch instantly between the **General List (including NCD)** and **NCD Cohort Only** *(click `NCD Cohort Only` on the slide to show the table and KPIs update live)*.
  * Second, a **Time Horizon selector**—**7 Days**, **1 Month (30d)**, or **1 Quarter (90d)** *(switch the dropdown to `1 Month (30d)` to show the expanded upcoming appointments)*.
  
  Right below that, the KPI strip gives instant situational awareness: total eligible cohort, missed overdue visits, upcoming visits in the selected window, and an exact audit count of excluded private and disposed records.
  
  And at the bottom, coordinators have a built-in **Outreach Logger** to record whether they sent an SMS or rescheduled a call—plus a **1-Click CSV Export** button to download a clean call list ready for immediate action."

---

## SLIDE 7: Part 2 Roadmap & Next Steps
* **[Press `↓` — Step 0: Slide 7 Hero Title docks]**
* **Presenter:**
  "That wraps up our Part 1 Blueprint—and sets us up directly for the hands-on build in Part 2."

* **[Press `↓` — Step 1: Subtitle reveals]**
* **Presenter:**
  "In the next video, we will open our code editor and run this entire architecture live from start to finish."

* **[Press `↓` — Step 2: Step 1 · ETL Pipeline Card reveals]**
* **Presenter:**
  "First, we will walk through `etl.py`—watching it ingest messy simulated exports with mixed date formats and duplicates, match `private_patients.csv`, and flag NCD clients cleanly."

* **[Press `↓` — Step 3: Step 2 · SQLite Star Schema Card reveals]**
* **Presenter:**
  "Second, we will inspect `data_warehouse.db` to verify our dimension, fact, and audit tables and test our General vs. NCD SQL views."

* **[Press `↓` — Step 4: Step 3 · Streamlit App & Exports Card reveals]**
* **Presenter:**
  "And third, we will launch `app.py`, filter cohorts across multiple time horizons, log live follow-up outreach notes, and export ready-to-use CSVs."

* **[Press `↓` — Step 5: CTA Banner reveals]**
* **Presenter:**
  "If your team is still wrestling with fragile spreadsheets, broken Power Query refreshes, or manual reporting bottlenecks—and you want to build reliable, automated data pipelines and custom dashboards—head over to **reynalds.net** to explore architecture blueprints or book a strategy call.

  Make sure you subscribe so you don’t miss **Part 2** when it drops. Thanks for watching, and I’ll see you in the build!"