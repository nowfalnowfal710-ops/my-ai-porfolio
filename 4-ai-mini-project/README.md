# Travel Itinerary Planner (Assignment AI-21)

## Problem and Dataset Source
<!-- Describe the problem: travellers need a realistic day-wise plan within budget and opening days. -->
<!-- Dataset: synthetic data/attractions.csv created by generate_data.py (columns: place_id, city, attraction, type, entry_fee, visit_hours, open_days). -->

## AI Workflow and Prompts
<!-- 1. Upload/validate CSV  2. Filter in pandas  3. Parse open_days, build allowed places per day
     4. Groq returns JSON plan  5. validate_plan in Python, up to 3 attempts with REPAIR_PROMPT
     6. Show plan (all numbers from pandas)  7. Optional AI summary. Prompts: see prompts/prompts.md -->

## Model Used
openai/gpt-oss-20b via Groq API

## Test Results
<!-- Paste the filled table from test-log.md and add a short summary. -->

## Improvement and Re-test
<!-- ONE prompt change: what you changed, which test you re-ran, before/after result,
     and an honest note on whether it helped. -->

## Responsible AI Checks
- Do not invent attractions, timings or fees: the AI may only use place_ids from the uploaded data, and Python rejects anything else.
- Verify timings and fees before travel.
- No real personal data: use synthetic data only.

## Live App Link
<!-- Streamlit Community Cloud URL. The API key is added in the app's Secrets, not in code. -->
