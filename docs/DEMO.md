# Demo script: 4 minutes, then 4 minutes of questions

The guide's order is problem, solution, live demo, scaling. The timer cuts you off at 4:00.

**Slides:** [pitch deck on Google Slides](https://docs.google.com/presentation/d/1doPiiUikXa4Syew56vxS1DajmexpGaMTEwdbazOCWVE/edit?usp=sharing) (speaker notes carry the timings; [PowerPoint copy](Mseto_Lab_Pitch_Deck.pptx)).

**Recorded version:** [2-minute demo video](https://youtu.be/-L3B26m9-9M). It follows this click path and is the backup if the live demo fails.

## Before you go on stage
- [ ] App running (AWS URL or laptop), opened on the **Design** tab, run once on the venue Wi-Fi.
- [ ] Real Taste Partner ratings loaded, with synthetic rows removed or clearly labelled.
- [ ] A tender sheet already printed to PDF, as a backup.
- [ ] Pitch deck open in presenter view, placeholders filled in ([Team name], [Taste Partner], processor fee): [Google Slides](https://docs.google.com/presentation/d/1doPiiUikXa4Syew56vxS1DajmexpGaMTEwdbazOCWVE/edit?usp=sharing)
- [x] A backup screen recording of this click path: [https://youtu.be/-L3B26m9-9M](https://youtu.be/-L3B26m9-9M)
- [ ] Every team member has filled in the post-hackathon form.

## Script

| Time | Who | Say | Click |
| --- | --- | --- | --- |
| 0:00–0:35 | Pitch lead | "Kenyan schools feed children githeri: beans and maize. It has protein, but it is incomplete. Its protein-quality score is 0.63, and it takes 12 hours to soak and 2 hours to cook. Processors who want to make better legume products develop them by trial and error." | Design tab already shows the githeri diamond |
| 0:35–1:00 | Pitch lead | "Mseto Lab designs complete-protein legume blends from Kenyan ingredients, and learns from real eaters which ones they like." | — |
| 1:00–1:40 | Demo lead | Ask a judge for a cost limit. "Every dot meets protein, quality and cost targets. Colour is predicted liking for children." | Set cost to the judge's number → **Design blends** → point at the chart and KPIs |
| 1:40–2:10 | Demo lead | "The best blend: +54% quality protein vs githeri, 20 minutes to cook, data straight from the Kenya Food Composition Tables. It is honest about minerals: phytate blocks iron here, so we recommend soaking or germinating before milling." | Blend card: amino-acid bars, phytate flags |
| 2:10–2:50 | Partnerships lead | "The AI picks the next 3 blends to taste: a best bet, a safe choice and a learning blend it is unsure about. We ran a blind tasting at [partner] with coded samples and serving orders rotated per taster." | Tasting round tab: code sheet, then the Swahili cooking card |
| 2:50–3:20 | Demo lead | "After the round, the model's uncertainty shrank by X%, and here is how the ranking changed." | Learning tab: before/after table |
| 3:20–3:45 | Pitch lead | "For 1,000 learners: +X kg of quality protein a year for KES X more per child per day. The tender sheet goes straight into a procurement file." | Impact tab, then tender sheet |
| 3:45–4:00 | Pitch lead | "Processors pay per tender-ready formulation. Every tasting round grows a Kenyan taste dataset nobody else has. Next: Nairobi county schools, then East Africa." | — |

## Questions to rehearse
- **"Isn't this just linear programming?"** The nutrition maths is deliberately deterministic. The AI is the taste model, which reports its uncertainty honestly, plus active learning that decides what to cook next. Show the Learning tab.
- **"How accurate is the taste model?"** Read the cross-validated error from the Taste model card. Say how many ratings it rests on and how many of them are measured.
- **"Where do the numbers come from?"** Open the Sources tab. Each ingredient shows its Kenya Food Composition Tables code. Prices are labelled sourced or assumed.
- **"Did children taste it?"** Answer exactly. If they did: state the consent and the panel size. If not: "Adults so far. Children only with school and parent consent."
- **"Iron absorption?"** Phytate:iron is above 1 for every unprocessed legume-grain blend. That is a real finding. Soaking, germination or fermentation lowers it, and the app flags it instead of hiding it.
