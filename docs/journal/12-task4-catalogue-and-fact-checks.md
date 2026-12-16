# 12. Task 4: the catalogue and the fact-checking rules

Date: 2026-12-17

## What happened

An implementer agent built the "rules check the facts" half of the trust rule, test-first. It wrote an invented **catalogue** of about 76 options covering everything Hollins & Marsh makes. That means four products, each priced in five width bands, plus 19 own-brand paints, 10 stone tops, 8 basins, 8 taps, 5 wastes, 4 handles, and delivery and fitting. It also wrote three checks. The **catalogue check** tests every AI suggestion against that list. The **unit converter** turns "60cm", "24 inches" or "1.2m" into millimetres. The **quote check** makes sure the customer's exact words the AI cites really appear in the message. A further rule lists which required details are still missing on each item. The reviewer approved it first time. (This was a mechanical task, so a lighter, cheaper model built it, as the plan intended.)

## Why

- **The catalogue check:** the AI can't invent a colour or basin the company doesn't make. A value that isn't on the list is flagged, not accepted. Matches are saved in the catalogue's own spelling, so the Sheet never ends up with "hague green" and "Hague Green" side by side.
- **Code converts units, not the AI:** the factory needs exact millimetres, and fixed rules are predictable. Anything unclear ("approx 60cm", "600 x 450") is flagged for a person rather than guessed.
- **The quote check:** if the AI "quotes" words that aren't in the message, the suggestion is flagged. That makes it hard for an AI mistake to look convincing.
- **A judgement call:** a bare "120 wide" is treated as centimetres (1200 mm), because customers talk in cm. **Known limitation**, noted by the reviewer: "250 deep" meant in millimetres would be read as 250 cm and flagged as out of range. That's safe, but a person has to check it.

## Options we didn't take, and why

- **Let the AI convert measurements:** less predictable, and maths is exactly what the trust rule keeps away from AI.
- **Guess mm or cm from the product type:** hidden logic, hard to explain.
- **A units library:** too heavy for five units.

## Tools and skills used

- Claude Code
- An implementer sub-agent (a lighter model) and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest

## Files produced

- `orderdesk/rules/units.py`, `catalogue.py`, `spec.py`
- `orderdesk/seed/catalogue.py`
- `tests/rules/test_units.py`, `test_catalogue.py`, `test_spec.py`

## Say it on camera

"The AI never gets the last word on facts. If it suggests a colour you don't make, or quotes words the customer never wrote, it's flagged. Measurements are converted by plain code, and if it's not clear, say '600 by 450', it asks a person instead of guessing."
