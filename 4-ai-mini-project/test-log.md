# Test Log

| Test # | Input | Expected | Actual (Pass/Fail) | Notes |
|---|---|---|---|---|
| 1 | Sample data, Chennai, 3 days, budget 2000, no interests, start on a Wednesday | Valid 3-day plan; each day <= 8 h; total cost <= 2000; checks table shows all passed | To be filled after running | Normal |
| 2 | Sample data, Mumbai, 2 days, budget 1500, interests: Beach + Museum | Only Beach/Museum places; plan validated; summary button works | To be filled after running | Normal |
| 3 | Sample data, Jaipur, 4 days, budget 3000, interests: Fort + Market | Day cards show date/weekday, per-day cost and hours computed from CSV | To be filled after running | Normal |
| 4 | Sample data, Goa, 3 days, budget 0 (only free places) | Only entry_fee = 0 places used; grand total 0; budget remaining 0 | To be filled after running | Normal; free attractions |
| 5 | Sample data, Delhi, 5 days, budget 5000, then click "Generate trip summary" and download txt | 3-5 sentence summary; txt contains days, places, costs, notes, summary | To be filled after running | Normal |
| 6 | Sample data, Chennai, 1 day, budget 5000, all 6 interests selected | Day total <= 8 h; extra places left out; no crash | To be filled after running | Edge: 1-day trip with many interests |
| 7 | Sample data, Kochi (3 Beach places only), interests: Fort | st.warning "no attractions of the selected type(s)"; no AI call made | To be filled after running | Edge: no matching attractions |
| 8 | Upload an empty file (0 bytes) | st.error "The file is empty."; app stops | To be filled after running | Invalid input |
| 9 | Upload a CSV with wrong columns (e.g. name, price) | st.error listing the missing required columns; app stops | To be filled after running | Invalid input |
| 10 | Temporarily force a bad plan (e.g. edit the stub/prompt so the AI returns > 8 hours or a place closed on that weekday) | validate_plan rejects it; st.info shows next attempt; repair prompt lists violations; after 3 failures st.error and no itinerary shown | To be filled after running | AI-rule test |
