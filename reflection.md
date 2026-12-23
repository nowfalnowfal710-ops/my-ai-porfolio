# Reflection: What AI Does in This Repository

This portfolio shows AI used in three ways: through chat assistants, through small pre-trained models run in notebooks, and through a hosted model inside an application. Not every folder uses AI.

## At a glance

| Area | AI used | What the AI does |
|---|---|---|
| `1-prompt-templates` | Claude and ChatGPT (chat) | Explains, classifies, designs and rewrites |
| `2-ai-coding` | GPT-2, DistilBERT | Generates text and classifies sentiment |
| `3-productivity` | None in the code | Plain Python automation |
| `4-ai-mini-project` | `openai/gpt-oss-20b` via Groq | Orders places into days, writes notes and a summary |

## 1. Prompt templates

Four documents of screenshots record prompting experiments.

| File | Task | Technique shown |
|---|---|---|
| Prompt 1 | Explain how a diode works (ChatGPT and Claude) | Role, audience, format, word limit, permission to say "unsure" |
| Prompt 2 | Classify lab feedback (ChatGPT and Claude) | Zero-shot compared with few-shot |
| Prompt 3 | Design a logistics poster for "SPARK" (Claude) | Generating a visual design |
| Prompt 4 | Rewrite a project email (Claude) | Friendly, formal and short tones |

In Prompt 2, both assistants answered "Positive" with and without examples. The inputs were clear-cut, so this test does not show whether the examples help. Mixed or borderline feedback would be a better test.

## 2. AI coding

- **`textgenerator.ipynb`:** GPT-2 continues "The capital of India is". The saved output says it is "the capital of the world", which is fluent but wrong. A small language model predicts likely words; it does not check facts.
- **`sentimentanalysis.ipynb`:** DistilBERT (the library's default) labels one review positive and one negative. GPT-2 then drafts a customer reply that is repetitive and not usable.
- **`Token_counts (1).ipynb`:** intended to show how text splits into tokens. It has not been run and has syntax errors.

## 3. Productivity

The notebooks build a slide deck, a sales report, a sales chart and student result emails. They use pandas, python-pptx and matplotlib with fixed rules. No model is called. For example, the email remarks come from score thresholds, not from generated text.

## 4. Mini project: Travel Itinerary Planner

This is where AI is most carefully controlled.

**Division of work**

| Python and pandas | AI model |
|---|---|
| Cleans and filters the attraction data | Chooses and orders places for each day |
| Computes all displayed costs and hours | Writes short tips for each day |
| Checks every plan against the rules | Writes an optional trip summary |

**Workflow:** filter candidates, ask the model for JSON, validate it, send any violations back for repair (up to 3 attempts), then show only a plan that passes.

The validator rejects invented places, duplicates, closed days, days over 8 hours and totals over budget. The main lesson is that a prompt asks for correct behaviour, while code enforces it.

## Limits of the current work

- The free text in the AI's notes and summary is not fact-checked. The prompts forbid invented facts, but no code enforces this.
- A plan with every day empty passes validation.
- "Use sample data" looks for `data/attractions.csv`, but the file is at the project root and the function that would create it is never called.
- `test-log.md` has no results yet, and the README's test results, improvement and live link sections are empty.
- The productivity notebooks need `slides.csv`, `sales.csv` and `students.csv`, which are not in the repository.

## Takeaway

AI is useful here for language and arrangement: explaining, rewriting, designing and planning. It is weak as a source of facts, as the GPT-2 output shows. The strongest pattern in the repository is to let code handle numbers and rules, and to check what the model returns.
