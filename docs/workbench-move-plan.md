# The front ends move to the Workbench - the plan

His word, 28 Dec 2026: the front end of the training assistant is moving to the Workbench and a
new daily report should show up there; the vibez monitor moves too. This plan covers both. Nothing
here runs without his go; it is the route and the shape, not the build.

## What moves

- **Training assistant:** the daily view - the four questions the North Star names (how recovered
  am I, what should I actually do today, is my calendar in sync with Garmin, are my race goals and
  weekly load moving the right way) - becomes a Workbench daily report card on the desk. The
  surface it replaces is this repo's web/ dashboard.
- **Vibez monitor:** the morning briefing - the executive view of the high-velocity communities -
  becomes its own daily report card. The vibez website retirement plan (in that repo's docs)
  already sequences this: the report lands on the Workbench before the site goes down.

## How it is built - the Workbench way

- A card is a few lines in the language the desk lists (workbench/language.json). The writer never
  invents a verb, part or field for training or community words - if a general word is missing, it
  gets added once, in the language, not in the card.
- One report page per project on the shelf; the card is judged in the bench (the record's own
  rates), never by the writer's say-so.
- The state is the app: the card points at the local data each app already produces. No copy of the
  data, no encoder layer, no second source of truth.
- The look is the Workbench's own: paper, ink, quiet grey, one accent.

## What stays

Both pipelines are untouched: Garmin sync, the plan, the gateway-bound inference here; Beeper
ingest, classification and synthesis there. Only the serving surface changes - the daily artifacts
keep being written exactly where they are written today.

## Order of operations

1. His word this morning is the go: the front ends move (28 Dec, 09:52 ET) - this plan shapes
   the route, it does not re-ask the direction.
2. Read the Workbench language, then write the smallest daily-report card - training assistant
   first (it has no takedown waiting behind it, so it proves the shape), vibez second.
3. Bench-check the card; he sees the daily report on the desk.
4. Then each old surface closes: the vibez website via its retirement plan (its own card); this
   repo's web/ dashboard comes back to him once the Workbench report is live - kept local, or
   retired the same way. That question is not asked today.

## The handoff between the lanes

The apps' lanes own the feed - each app exposes its daily state in one place (the four answers;
the briefing artifact), which both already produce locally. The Workbench bench owns the card.
Nothing crosses between them except the pointed state.

## Rollback

Nothing is deleted by the move itself. Each old surface retires only by its own plan and his word,
so the move is reversible at every step.
