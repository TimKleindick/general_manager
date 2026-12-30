# Chat business definitions and conversational choices

The same numerical question can have different legitimate meanings: gross or
net revenue, a calendar or fiscal year, known values or all competitors, pieces
or mass. Define application conventions once, preserve the user's scope and ask
only for choices that remain open. Tool/schema evidence still supplies record
facts. See [architecture](chat.md) for the complete request flow.

## Resolve relative dates

Planned reads include `request_local_date` (ISO calendar date) in the planner,
executor and synthesis reference data. It is captured once in the active Django
time zone when planning starts. It keeps expressions such as “today” consistent
across retries and midnight. Use explicit periods supplied by the user and
the application's fiscal calendar where appropriate. Get the reporting cutoff
and record freshness from the selected source. The date of the request alone
cannot establish either.

## Review evidence and percentages

The planned executor receives literal evidence identifiers in `read_review`.
Use the returned identifiers unchanged when selecting evidence. The final
response schema also carries the literal identifiers eligible for citation.
Projection can still compact other reference data.

A percentage belongs to a specific population and time window. Preserve
the sign of a verified change and identify its base. When the denominator
is missing or zero, describe the unavailable rate in words. A zero rate
requires a defined measurement with that value. Answer validation still
checks numerical claims against the selected evidence.

## Supply business definitions

`GENERAL_MANAGER["CHAT"]["system_prompt"]` adds application context. Describe
what a metric means, which manager/fields it applies to, relevant calendars,
handling of missing values and genuine defaults. Avoid rules that falsely imply
all data is known or override native permissions. For example:

```python
GENERAL_MANAGER["CHAT"]["system_prompt"] = """
For quantity comparisons, use pieces unless the user asks for another unit.
Our reporting year is a calendar year. Missing prices remain unknown, not zero.
A quantity forecast does not require a future price assumption.
""".strip()
```

This text is a business convention for the example application, not an automatic
framework default. A different application's definitions must match its actual
data and reporting rules. A definition for one metric does not resolve another.
Storage units and available years alone do not select a requested unit or horizon.

With nonempty configured context, a read planner returns a contextual envelope
containing `plan`, `choices`, `clarification_requests` and `definition_bindings`,
including on the first turn. Each definition binding quotes the actual application
context and latest user scope for a closed analytical topic. The validator checks
source membership, unique topics and consistency with open questions. Applicability
is still a model judgment; a valid quote alone does not prove the interpretation.

`plan_request()` defaults to configured application context. Custom callers may
select an explicit `configured_context`; the response must follow the published
schema for that input. Without application context or previous runtime questions,
the ordinary first-turn plan remains valid. Explicit write requests retain their
mutation intent and confirmation path.

## Retain recent dialogue across tool-intensive reads

A single read can store many schema and query rows. For Planned chat,
`max_recent_messages` prioritizes recent questions and replies once the
conversation exceeds `summarize_after`. The remaining slots hold the most
recent tool rows. All retained rows keep their original order. As before,
the latest tool result and the rest of a selected tool exchange can require
extra rows. A cached summary is used only when its watermark matches the
prefix before the selected messages. This projection writes no history
and makes no summarization call. Legacy provider continuations keep the
contiguous window used when generating their summaries.

The retained conversation supplies scope for a follow-up. Obtain current
evidence for the requested measures, including both sides of any comparison.
No historical message confers access to a record.

## Preserve original quote sources

The planner's `user_sources` contains each eligible original USER message's
`index` and `content`. Indices refer to the complete conversation context,
counting all roles, rather than a USER-only ordinal. A definition or new question
must quote the latest eligible user source. A reply to an earlier question must
quote a real user message after that question.

Do not rewrite indices or invent source text in a custom adapter. Standalone
callers without any user message receive the original request as a user source;
a mismatching current user message is not silently replaced. Tool observations,
assistant objectives and application instructions cannot impersonate user quotes.

## Ask analytical questions

The analytical clarification branch accepts a closed JSON shape:

```json
{
  "clarification": {
    "language": "en",
    "requirements": ["forecast_method", "reporting_currency"]
  }
}
```

Supported topics are `criterion`, `metric`, `horizon`, `population`,
`customer_identity`, `record_selector`, `unit`, `forecast_method`, `future_pricing`
`reporting_currency`, `source_edition` and `threshold_period`.
Only the last two topics can be asked directly by the planner. A plan with
`intent="clarification"` has no tasks and requests exactly one topic. Use
`source_edition` for an unspecified publication and `threshold_period` when
an annual comparison could instead mean reaching a threshold in any month.
These choices need no database read. Languages are `en`, `de` and `fr`. The runtime renders
fixed questions. This branch accepts no arbitrary question prose, numbers,
entity names, factual claims or evidence IDs. Mixed answers and questions belong
to the grounded answer branch and still need eligible evidence.

For elapsed time, retrieve a duration supplied by the source together with its
dates and definition. Check the unit and distinguish completed intervals from
delays as of a given day. Numeric calculations cannot subtract date strings.
Without an applicable duration field, keep verified dates visible and state
the limitation.

When the user asks for an observation in a new period, retain the established
entity and measure. Read that period without making a difference to the last
period mandatory. A request to repeat the prior comparison should preserve
the operation. An absent observation is insufficient for a calculation.

For a quantitative comparison involving several measures, give each numeric
path its own baseline, target and signed difference. A shared dated query can
supply those separate reductions. Express differences of rates in percentage
points. An incomplete calculation cannot prove the underlying records are
absent. Describe the part of the analysis that could not be completed while
keeping eligible results.

For a ranking with a known source and population but an open measurement,
check the candidate measures for that scope and period. A complete current
query can establish which options are available. Name those options in a
grounded answer with evidence IDs and ask the user to choose before giving
ranks or shares. If only a schema is available, use the closed question.
Carry a confirmed choice forward until the user changes it.

If a request for one record still has several materially different matches,
identify the readable alternatives and ask which one to use. The grounded
answer can combine verified labels and the question. Skip that choice for an
explicit comparison or an answer that is identical across matches.

When the question concerns the evidence needed for a specific analysis,
inspect the actual records and the required inputs. A schema describes
possible fields. It cannot establish whether the records contain values.
Explain which missing observations preclude the requested conclusion. Ask
about an unresolved standard only when the answer still depends on it.

Use `criterion` for the missing standard of an evaluative question and `metric`
for the missing measurement of an already defined analysis. Ask for future
pricing only if it affects the requested metric; a quantity forecast does not
need it. Definitions may resolve analytical topics, but cannot decide concrete
customer/record identity or create mutation permission.

Persisted question metadata binds the exact rendered assistant question, topic,
original user request and history position. The next planner classifies every
relevant question as `answered`, `open` or `conflicting`, with `same_scope`,
`changed_scope` or `unrelated` applicability. It must use eligible original user
quotes. Partial replies do not automatically close a choice.

Synthesis authenticates these choices against the original transcript, including
prior tool messages. Only after verification does it replace eligible historical
schema payloads with compact references for the model. The same references are
used on a fallback attempt. A modified conversation still fails verification.

An answered same-scope topic cannot be asked again under a new question ID. A
changed entity, period or analysis may need a new source-bound choice. Validated
choice context reaches execution and synthesis; synthesis cannot reopen a topic
outside its permitted schema. A rejected response uses the existing bounded
fallback and does not create another round/deadline allowance.

## Ask concrete record questions

When a query finds ambiguous records, `clarify_selector` selects one current
same-task query requirement and its actually linked evidence. The renderer
requires 2–20 complete rows, an exact integer `total_count`, `complete=true`,
`has_more=false` and distinct nonempty names, designations or business codes.
Internal database IDs remain usable in queries and joins but cannot be rendered
as choices and should not be used as labels in ordinary answers. Read the
visible labels and requested facts together when possible. If the answer is the
same for every matching record, answer without asking the user to select one.
Every option comes from that query. The executor queries the relevant
population first. It continues with one unambiguous result and gathers
additional evidence for a single uncertain match. The validation message
states the number of required labels without copying any business data.

The task waits for clarification rather than pretending to complete. Dependent
work pauses and the terminal coverage lists `clarification_required`, including
when no task resolved. A failed question-persistence callback produces a failure
rather than publishing an unbound question. User selection is conversational
scope; the next executor re-queries the current identity before dependent reads.

Only exact supported runtime question renderings/metadata are restored from
history. Quoted examples, arbitrary assistant prose or summarized-away choices
are not reconstructed by assumption. Decisions remain turn-local; the persisted
question is not a cross-conversation cache of permissions or facts.

## Population and dates

A displayed list can identify a user-selected set. When the user changes the
criteria that produced the list, evaluate membership again from current
authorized evidence and retain any separate user restrictions. Follow-up totals
use that revised scope. State any coverage gaps.

An authorized query can contain a null field, including inside a linked
record. A null is unavailable to this answer. Its presence does not establish
whether data was never entered, removed or withheld. Explain a cause only
when separate authorized evidence establishes it. Keep zero and false values
distinct from null. An empty matching search and an unavailable field in
another result can both be relevant to the same reply.

When the user requests all records visible to them, apply the server's
authorization and preserve any explicit filters. A separate active screen
filter is unnecessary for that request. A named on-screen selection must
itself be available as evidence or clarified with the user. A complete
visible list cannot support a broader claim about undisclosed records.

An unqualified ranking with a clear metric, period and entity uses accessible
records of that entity. Explicit current and unchanged prior user filters remain
binding. That rule does not resolve an ambiguous metric or entity. Named targets
require eligible identity-query evidence, including a correctly empty result.
Explanatory comparison entities do not replace selected result entities.
A top list limits the displayed results. A new condition on the original
population can match entities outside that list. When a follow-up explicitly
refers to those results or to a specific rank, keep the selected members
and any ties. Use the same rule during planning and synthesis.

Every root and requirement is normally a completion obligation. For an
ambiguous identity, check the candidate roles before planning a single
applicable read. Scheduling every possible branch can leave an irrelevant
branch blocked even when the answer is known. A scoped read can check
membership and retrieve the requested values together. Recheck a prior
empty lookup, explain its limits and keep distinct requested comparisons
separate. An empty visible population cannot establish an external total.

Explicit periods and later corrections take precedence over a completed-calendar-
year default. The current year remains queryable. If the supplied business clock
shows an included calendar year is still running, identify it as incomplete.
Keep application fiscal calendars distinct from calendar-year conventions.

Match the requested time resolution to the source. When a monthly report
aggregates exactly the requested months, give its reported figures and
identify those months. Explain if the period is still open or if the last
refresh is unknown. A matching monthly report does not establish a daily
cutoff or that every posting has arrived. An explicit day or a question
about completeness needs its own evidence. Ask before offering figures
from a shorter period.

For a request to summarize a previous comparison, preserve its measures and
periods unless the user narrows the request. Recheck the endpoints against
current evidence. A coincident date can help locate the records. It does not
explain the cause of the change.

## Comparisons and subtotals

Every calculation declared in a task is required. Describe the requested
quantity separately from facts that explain possible gaps. A comparison of
one recorded measure does not imply a second comparison of each component.
Keep additional context in the source query. If the application provides a
comparison directly, verify the definition, period, population, direction
and unit before quoting it. The model still needs calculation evidence
for any new arithmetic.

For a subtotal across selected root groups, read the unit as a direct field
of each row and bind `unit_path`. For nested groups, use an explicit child
path and select the parent keys with the child keys. A null or empty child
list can only be excluded when a complete, type-consistent parent key puts
that parent outside every selected group. A missing field, unknown parent,
incomplete page or missing selected child still prevents the subtotal.
Repeated parent rows require a value for the selected child on each row.
Preserve original indices and show the selection boundary with the result.

## Answer presentation

A manager catalog entry may include a short `answer_guidance` note. Use it for
domain conventions such as distinguishing unit mass from an assembly total.
Keep source selection, schema hints and retrieval steps in `use_when`.

The synthesizer receives each applicable note as reference data alongside its
matching evidence IDs. Only eligible query records whose canonical tool arguments
and provenance agree on the root manager can supply those links. A related
field, a schema lookup or an unresolved task cannot add a note for another
manager. These notes grant no access, establish no facts and cannot be cited.
Explicit user choices take precedence over presentation preferences.

### Showing the terms of a reported sum

For a small additive breakdown, a manager may declare
`"reported_sum": {"total": "cost.total", "terms": "cost.lines.*.amount"}`.
The two paths start inside the same query row. They select a total measurement
and a sibling list of entries with one measurement each. Each measurement
must already contain a numeric `value` and the same `unit`.

The answer stage receives a display equation only when one eligible query
for a configured source returns exactly one complete row. It preserves order
and repeated occurrences. It accepts two to twelve nonnegative decimal terms
with at most twelve integer and twelve fractional digits and a short alphabetic
unit. The terms must add up exactly to the reported total. Missing values,
partial pages, mixed units and discrepancies leave the ordinary query evidence
unchanged and supply no equation. The display never reconstructs a missing
total, converts a unit or authorizes a new calculation.

When reporting the sum, include the equation with its unit and cite the
linked query. Omit the equation for an unrelated answer or when the user
requests only the result. The equation has no separate evidence ID.

### Equivalent mass displays

For a framework calculation with a complete scope in kilograms, the
answer stage can supply the same result in metric tonnes. Each entry in
`mass_displays` points to the original calculation and requires its source
query in the same resolved task. The measurement library preserves decimal
precision and the sign. Use the requested unit and cite the calculation.
The equivalent value is a display of one result. Never add it to the
kilogram amount or treat it as a new calculation operand. This display
does not convert pieces to mass, authorize a conversion factor or infer
the unit of a workbook revenue figure.

### Response format

The first response must open the JSON object before writing user-facing
text. Data answers place all prose in the answer field with JSON escaping
and list eligible evidence IDs in the same object. Only current rows or
calculations activate the explicit prefix reminder. Pure clarifications
retain their separate schema. The parser rejects unenclosed prose.

If a response violates the format, the existing fallback receives a fixed
instruction to rebuild the complete JSON object. It places user-facing prose
and Markdown inside the `answer` string and keeps `evidence_ids` in the same
object. A pure clarification uses its own permitted schema branch. The rejected
text stays out of the instructions and the evidence. A paragraph followed by
a separate citation fragment still fails validation. The first attempt and
corrections for other validation errors retain their usual instructions.

### Optional checks for reported percentages

Use `percentage_paths` only for scalar fields whose unit is always percent.
Each path starts inside a root result row. The entry
`("months.*.utilizationPercent",)` follows the members of the `months` list.
Specify nested lists explicitly. Omit the option for mixed units. These paths
do not add query fields or select records.

Use `percentage_change_paths` for the subset of those fields that express
signed relative changes. The same rounding and citation checks apply.
For example, a cited change of −8 percent can support either “−8 %” or
“8 % unter dem Vorjahreswert”. Phrases like “sank um 8 %” also indicate
a decrease. “Mit 72 % darunter” states an observed level below a threshold
and needs level evidence. “72 % darunter” and “mit 72 % weniger” express
a relative decrease. A directional change or an explicit change label such
as “Veränderung” needs a cited change field. A transition such as
“von 72 % auf 65 %” needs evidence for both observed levels. A utilization
level on its own, a user-supplied threshold, or an
uncited value cannot provide that evidence. An unsigned value without
direction still represents a positive number. Do not combine a minus
sign with a second indication of a decrease.

When the eligible query contains a configured field, including a null, displayed
percentages need numerical support in the cited results or an eligible framework
calculation. This check recognizes common German and English percent notation
and allows rounding to the displayed precision. Zero requires explicit support.
Comparison language may repeat a user threshold or the conventional 100 percent
boundary. A follow-up can refer to the most recent user percentage comparison.
Assistant history cannot supply a new measurement.

If a selected percentage field is present and neither the checked fields
nor an eligible calculation supply a numeric rate, answer in words. When
rejecting a proposed value, refer to it without quoting the number. Cite the
underlying quantities and distinguish a missing rate from a measured zero.
The fallback uses the same rule and the same numerical check.

On a mismatch the existing synthesis fallback receives a fixed correction
instruction with the same eligible evidence. It does not receive the rejected
answer. A second unsupported value fails validation. This is a numerical check
only. A matching value does not establish row identity, period, denominator,
completeness, correct attribution, or the truth of a comparison. Check those
conditions separately in application tests and reviews.

## Check what the available evidence can establish

Choose the smallest applicable read that can test a claim about a known
subject and period. An objective that describes a limitation can still help
answer whether a conclusion follows from the records. For example, two
editions of a calculation can show which inputs changed without establishing
why an outcome changed. Resolve the scope again under current permissions.
Use the general planner when the claim needs additional sources or the
requested subject cannot be resolved.

When an offered read requires clarification, ask for the missing distinction
before retrieving data. For an explicit scope change, keep only the earlier
constraints compatible with the new request. Preserve validation of the
actual evidence before making any factual statement.

## Validate changes

Review definitions, exact source roles, question rendering and multi-turn scope
with deterministic tests. Then evaluate representative whole conversations with
the actual provider/model and source revision. Structural validation cannot prove
that a model interprets a definition or partial reply correctly. Keep historical
requests and scores unchanged; see [evaluation concepts](chat_evaluation.md) and
[the evaluation how-to](../howto/run_chat_evals.md).
