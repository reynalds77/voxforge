If you've ever worked as a Data Officer in a busy, high-volume clinic or service facility, you know that Monday morning feeling. Before the clinical team can even pick up the phone to follow up with clients, you are buried under massive spreadsheet exports—trying to figure out who missed their visit last week, who is due next week, who belongs to the NCD cohort, and who needs to be excluded.

Welcome back to the channel. Today, we are kicking off Part 1 of a two-part build series where we replace that fragile manual routine with an automated, local-first data pipeline and interactive dashboard.

Over these two parts, we are going to walk through how to take slow, error-prone appointment and Non-Communicable Disease—or NCD—follow-up routines and turn them into a structured star warehouse, deterministic cohort rules, and a fast coordinator dashboard.

In Part 1—Today, we are focusing entirely on the Logical Design and Data Architecture. Before we write a single line of production code, we need to map how our tables connect, how our exclusion rules work, and what the end-user interface will look like.

Then in Part 2, we move straight into the live build—running our Python ETL script, populating our SQLite warehouse, testing live cohort filters, logging outreach actions, and exporting clean CSV call lists.

Before we dive in, one quick note: every patient ID, name, phone number, and dataset you see in this presentation and in our upcoming demo is 100% synthetic. No real facility or patient records are used at any point.
