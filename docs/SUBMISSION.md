# Phase 2 Submission Guide

**Recipient:** csci5120@cse.cuhk.edu.hk  
**Email subject:** CSCI5120 project results (Group 16)

## Links

- GitHub: https://github.com/jiawu123/adaptive-personalized-memory
- Google Slides: https://docs.google.com/presentation/d/1a5pTOx4QCdMIZqwuw67qRyKOL8parKTq3f9gzPT08gE/edit?usp=sharing

Google Slides access: **Anyone with the link — Viewer**, verified with an unauthenticated request.

The online Google Slides deck is synchronized with the local 13-page PPTX/PDF, including the product-positioning slide. The final online save status was verified as **Saved to Drive**.

## Included materials

- Complete Python source code under `src/apm/`.
- PreferenceShift data under `data/` and policies under `configs/`.
- One-command reproduction and result-summary scripts under `scripts/`.
- Raw result JSON files and `results/summary.md`.
- Final project report at `docs/FINAL_REPORT.md`.
- Editable slide deck at `materials/CSCI5120_Group16_Final_Presentation.pptx`.
- Thirteen-page PDF export at `materials/CSCI5120_Group16_Final_Presentation.pdf`.
- Presentation notes and architecture/result figures under `materials/`.
- TA demonstration steps at `docs/DEMO_GUIDE.md`.
- Setup, CLI, model-backed experiments, and external-dataset instructions in `README.md`.

## Submission package

Attach `CSCI5120_Group16_Phase2_Submission.zip` to the course email. The ZIP contains the repository materials needed to reproduce the submitted offline results. Large external datasets, API keys, local caches, and SQLite working databases are excluded.

## Suggested email body

Dear TAs,

Please find attached the Phase 2 project materials for Group 16 (Jia WU, 1155270173).

Project: Adaptive Personalized Memory for Long-Horizon LLM Agents

GitHub: https://github.com/jiawu123/adaptive-personalized-memory
Google Slides: https://docs.google.com/presentation/d/1a5pTOx4QCdMIZqwuw67qRyKOL8parKTq3f9gzPT08gE/edit?usp=sharing

The ZIP includes all source code, synthetic data, configurations, raw offline results, the final report, presentation materials, and a README with exact reproduction commands. Run `scripts/reproduce_offline.sh` from the repository root to reproduce the submitted tables.

Best regards,
Jia WU

## Final checks

- Clone or unzip into a clean directory and run `scripts/reproduce_offline.sh`.
- Confirm that both links open in a logged-out browser.
- Schedule the TA demonstration using the TA scheduling message.
- Attach the ZIP before sending; links alone do not replace the requested code/data submission.
