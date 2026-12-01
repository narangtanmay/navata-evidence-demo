# Every answer needs evidence (DFC #7, ING use case, team NaVaTa)

Local prototype: an AI-written mortgage memo where every figure links back to its source line and the rule behind it. All borrower documents are synthetic.

Run:

```
python3 -I claude_demo.py      # then open http://127.0.0.1:8768/
```

"Write memo with Claude" needs the `claude` CLI logged in; without it, the other buttons still work. Opening `index.html` directly also works (no live Claude).

What it does:
- Claude reads the text extracted from the synthetic payslip and bank statement (`claude_fixture.json`) and returns the income figure with the evidence ID it was given.
- A local check compares the figure with the payslip, the bank deposits and ING's published criteria (§ 2.1.1: expense refunds are not income) and flags a changed amount or a dropped evidence link.
- Every memo statement is typed (source, calculated, inference) and lists what it uses. Inferences always need a person.
- Applicant view: disputing the €380 line reopens only the statements built on it and blocks sign-off.

ING's documents are linked from ing.de, not included. `build_demo.py` expects `documents/ING_Herauslagekriterien.pdf` downloaded from https://www.ing.de/dokumente/partner/herauslagekriterien/ .

Limits: one test case, statements set up by hand, "Amount changed" / "Evidence dropped" simulate a bad handoff, not connected to any ING system.

Rebuild after editing `demo.html`: `uv run --no-project --with pymupdf python -I build_demo.py`
URL presets: `?memo=correct|changed|missing`, `&dispute=1`, `&view=applicant`.
