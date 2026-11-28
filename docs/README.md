# Mseto Lab documentation

Mseto Lab is an AI blend-design tool for affordable, complete-protein legume products, built for Hack the Fork Nairobi 2026 (Track 2). It searches bean, cowpea, pigeon pea, groundnut, soy and grain blends, predicts how each will taste with honest uncertainty, and tells a Taste Partner which blends to cook next. Every rating retrains the taste model.

Live demo: https://mseto-lab.onrender.com

Pitch deck: [Google Slides](https://docs.google.com/presentation/d/1doPiiUikXa4Syew56vxS1DajmexpGaMTEwdbazOCWVE/edit?usp=sharing) · [PowerPoint copy](Mseto_Lab_Pitch_Deck.pptx)

Demo video (2 minutes): [watch on YouTube](https://youtu.be/-L3B26m9-9M)

[![Mseto Lab product demo](https://img.youtube.com/vi/-L3B26m9-9M/hqdefault.jpg)](https://youtu.be/-L3B26m9-9M)

## Where to start

| I want to… | Read |
| --- | --- |
| See the pitch | [Pitch deck (Google Slides)](https://docs.google.com/presentation/d/1doPiiUikXa4Syew56vxS1DajmexpGaMTEwdbazOCWVE/edit?usp=sharing) |
| See the product working in two minutes | [Demo video](https://youtu.be/-L3B26m9-9M) |
| Understand the project in two minutes | [Project README](../README.md) |
| Use the dashboard or run a tasting | [User guide](user-guide.md) |
| Understand how the numbers are calculated and how far to trust them | [Methodology](methodology.md) |
| Call the API from another tool | [API reference](api.md) |
| Deploy it, or fix a deployment | [Deployment](deployment.md) |
| Run it locally, run tests, change the code | [Development guide](development.md) |
| See how the code is organised | [Architecture](architecture.md) |
| Check or replace the data | [Data and labels](../data/README.md) |

## Documents

| Document | Contents |
| --- | --- |
| [User guide](user-guide.md) | The developer dashboard, the Taste Partner rating form, running a tasting round, safety at tastings, FAQ |
| [Methodology](methodology.md) | Nutrition and cost formulas, PDCAAS, the NSGA-II optimiser, the Gaussian-process taste model, the next-trial picker, the explainer, known limits |
| [API reference](api.md) | Every endpoint with request and response fields, examples, errors, environment variables |
| [Architecture](architecture.md) | Components, request flows, state and persistence, concurrency limits, front end |
| [Deployment](deployment.md) | Render (live), AWS EC2 (planned), Bedrock, persistence, troubleshooting |
| [Development guide](development.md) | Set-up, project layout, tests, adding ingredients, tuning the models, contributing |
| [Data and labels](../data/README.md) | The four data labels, column dictionary, ratings schema, pre-pitch checklist |

## Key ideas

- **Every number is labelled** measured, sourced, assumed or synthetic. Never present an assumed value as sourced.
- **The LLM only writes; it never computes.** Spec-sheet numbers come from deterministic code. The LLM is optional, and the app falls back to a template.
- **Honest uncertainty.** The taste model reports a ± range, and with no ratings it says so (3.0 ± 1.0) instead of guessing.
- **Plant-based, for human food.** No insects and no animal feed.

## Status at a glance

| Area | Status |
| --- | --- |
| Hosted demo | Live on Render (free plan, sleeps when idle) |
| Design speed on the hosted demo | About 70 seconds per "Design blends" run on the free plan |
| Ratings on the hosted demo | Reset on every redeploy or restart |
| Data values | Assumed or reference values, not yet verified against KenFCT 2018 or market data |
| Taste ratings in the repository | 32 synthetic, 0 measured |
| AWS EC2 deployment | Not deployed. Needs an account with EC2 permissions. |
| Bedrock explanations | Optional, not enabled on the hosted demo |
