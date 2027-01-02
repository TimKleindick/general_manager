# Chat evidence and verified calculations

Evidence makes the distinction between discovering a schema, reading data and
answering the user's question explicit. A successful observation becomes an
immutable record with task ownership, call identity and provenance. The store
links only compatible records to declared requirements. Synthesis receives
selected eligible records from resolved work, not every tool message that ever
appeared in a conversation.

## Observation, linking and completion

Schema, path, query and calculation records have different meanings. An unlinked
schema observation can guide discovery without satisfying a schema requirement.
An empty successful query remains a real observation. Query pages and corrected
queries remain immutable even when a requirement already has a result. Final
`complete` explicitly selects evidence; validators recompute scope, freshness,
links and coverage. A guessed evidence name or raw tool success cannot replace
those checks.

Tool history retains ordered paired calls/results and actionable validation
feedback. Scheduler-only arguments such as `requirement_id` and category bindings
remain in that operational history but do not enter backend/cache identities.
`last_tool_round` reports whether evidence or links changed; it grants no new
completion authority. The scheduler stops with `manager_unresolved` after two
consecutive rounds that each include a successful read but repeat only
previously observed calls and results without progress. New evidence and new
compatible links count as progress. A task with a schema requirement also
makes progress when an identical read restores its own matching schema
evidence and the snapshot remains current. See the
[repeated-read example](../examples/planned_chat_orchestration.md#bind-a-planned-query-to-an-ordered-field).

A complete search with no visible matches can resolve the lookup itself.
It leaves the identity needed for a dependent read unknown. The answer should
describe the search scope without claiming that the entity does not exist or
that it has zero related records. An error, a partial page or a null response
cannot establish an empty result.

### Conditional reads of a registered source

An application may add `availability` to a catalog entry. For example, a
published report can name a registry manager, its direct report key and
its boolean publication flag. These three GraphQL names are pinned in the
catalog fingerprint and remain outside model-authored plans.

A terminal read of one declared manager can depend on one independent registry
lookup. Before dispatch, the scheduler checks the single current, linked,
selected query result. It must filter the registry key by the exact target
manager name and select just the key and flag. One complete row that repeats
the key and explicitly returns boolean false establishes that the dependent
source is unavailable. An empty page, another key, a null flag, a partial
page, an unrelated query, a missing declaration or an error cannot do so.
Multiple source managers and additional dependencies leave the original
tasks intact.

The audit event `task_not_applicable` marks a read that was never dispatched.
The private result records its status and the prerequisite evidence ID.
Terminal coverage counts applicable root tasks. The check remains a required
task and synthesis must cite its own query evidence, including on fallback.
An unavailable source supplies no amount. A positive flag requires the
ordinary read and all its evidence. A failed or previously blocked task keeps
its outcome.

Large prompts can represent repeated schema descriptions and rectangular
result rows compactly. Each supported representation must expand to the original
structure, including ordered rows, source metadata and evidence IDs. A compact
historical result has the same authority as its original. Synthesis must cite
the literal eligible IDs from the current answer contract.

An executor may receive an upstream manager's overview as ordered rows in
`gm.reference-data/8`. Each such overview has its own verified call, task,
evidence ID and snapshot. Its fields can be reconstructed from those rows
alone. A repeated manager can only share the same page table when the full
descriptions agree. Any query payload and its visibility stay independent.
Before dispatch the decoder checks the compact rows against the bound source
and verifies the complete reconstructed input.

For a category, color or severity, a related key links a record to its
definition. Select the readable label with the record or verify the mapping
through a separate authorized lookup. When a warning or milestone could be
mistaken for the requested condition, explain the difference briefly. Keep
each date and owner with the finding that supports it.

## Evidence from a server-defined read

A planner selection identifies a sequence of queries. It supplies no data
and satisfies no requirements by itself. Each step uses the ordinary query
tool and binds an exact manager and field. Before deriving a new filter,
the server verifies a single linked record for each previous requirement,
its schema witness and its complete page. An ambiguous identity, partial
page or changed schema leaves further investigation to the executor.
The executor must still select the supporting evidence for every required
read. Synthesis uses those selections even when a turn repeats an earlier
lookup.

## Earlier schema observations

Before a planned read uses earlier messages, the planner, executor and
synthesizer can refer to an earlier native schema by its recorded origin,
view, snapshot and hashes. The reference includes how to reload the schema.
It replaces an older description only if the stored bytes match the source
and the reference is shorter. The stored conversation, earlier query results,
user choices and units remain intact. A historical reference cannot satisfy
a current task. Inspect the current schema to obtain current evidence.

Building a request counts against the remaining time. Before dispatch, the
executor checks the deadline again after preparing the provider payload. If
that work used up the time, the request ends without starting another call.
A deadline during an in-flight call can still leave usage unreported.

## Exact query fields

A planned query requirement can declare `query_field` with the exact root
`manager` and scalar `field`. Select a direct field at the top level using a
string or a structured selection. For a field on one named to-one relation,
include `relation` in the binding and select the scalar inside that relation.
For example, `{"manager": "Project", "relation": "owner", "field": "code"}`
accepts either `{"owner": ["code"]}` or `{"field": "owner", "fields": ["code"]}`
in the selection. Each returned row must contain a non-null scalar at the
declared path.

Only a direct field can specify `direction` (`ASC` or `DESC`). The first native
`orderBy` term must then match the declared field and direction. GraphQL treats a single `orderBy`
object as a one-item list and uses `ASC` when the term omits `direction`. A
complete empty read is still evidence. Results with another field, sort, or a
missing value can guide the executor but cannot satisfy that requirement. A
parent task can reuse a selected child read only if the read itself meets the
parent's declared field and order.

A plan that must include dated and undated records requests the complete
inventory and selects the optional dates alongside the record identity. It
can compare records with evidenced dates while keeping the other rows in
the source population. An optional date cannot serve as a required field for
this inventory. A task that explicitly requires a primary sort must preserve
the sort and its scope. Filtering away missing values to satisfy that
requirement would change the question.

For example, a plan that explicitly requires the creation timestamp cannot
use a row ordered by ID as proof of the most recently created project. This
guard binds the criterion the planner actually declared. It does not infer a
date from application data, validate the planner's initial interpretation of
the user's wording, or prove that a limited page covers the requested
population.

## Category lookups and business queries

Category feedback distinguishes a partial lookup (`gather_complete_lookup`), a
complete lookup ready for a bound business query (`bind_business_query`), partial
business data (`gather_complete_business_query`) and complete observed business
data (`check_requirements_and_complete`). The executor still selects observed
values, gathers missing output/filter definitions and executes the query.

A later complete business observation supersedes an earlier partial window in
feedback only for the same manager, exposed root, exact field projection,
filters, non-pagination arguments and before/after schema witnesses. Native page
arguments are identified through resolver roles. Different populations keep
their own missing work. A later partial result requires gathering again. Stored
evidence does not change, and all other requirements/calculations remain binding.

## Calculation bindings

`calculate()` is numeric arithmetic. `calculate_evidence()` additionally checks
source-backed requirements, paths, scopes and lineage. A numerical coincidence
cannot establish compatible units or source populations. Supported operations
and complete binding shapes are listed in the [API reference](../api/chat.md#planned-task-and-validation-types).

Arithmetic uses an explicit local Decimal context, independent of the caller's
precision, rounding, exponent limits, traps and status flags. Finite `sum`,
`difference`, `multiply` and `sum_products` retain exact numeric values, with
precision sized for the input coefficients, exponent span and addition carries.
Exact subnormal values also retain the precision their exponents require.
`average` first sums exactly. Its final division, `ratio` and `percentage` use
28 significant digits with round-half-even; percentage scales its numerator
exactly before division. These are significant digits, not a fixed number of
decimal places or a currency rounding rule. Arithmetic, including intermediate
products and sums, requires at most 4,300 digits of working precision, including
the conservative addition-carry allowance. Larger requests or values beyond
Decimal's supported exponent range raise `CalculationError` before expansion;
they are not rounded to fit. Compact extreme exponents remain supported by
`calculate()`. Before `calculate_evidence()` expands a result into an integer or
fixed-point string, it also limits that representation to 4,300 numeric digits,
including fractional zero padding. Numeric zero does not expand its exponent.
These fixed resource limits leave the rounding policy unchanged. Stored values
use the same policy when their derivations are verified again.


An explicit calculation requirement with `binding=null` is valid pending work.
It requires an exact binding before calculating. Use
`bind_calculation` on its own or pass the binding to `calculate_groups` for an
ordinary direct query sum. The executor context includes `deferred_calculations` and
`deferred_calculation_context_version=gm.deferred-calculations/1` while such work
exists.

One task may complete without binding or computing its aggregate when the
sole filtered query proves an empty population (`data=[]`, `total_count=0`,
`complete=true` and `has_more=false`). This applies to one direct `sum`,
`average`, `minimum` or `maximum` with no selected groups, conversion or
cross-query operation. Select the linked query and any required schema
evidence. Report that no records matched. Absence supplies no numeric value.
A `count` still requires a calculation.

Each entry identifies the declared requirement and operation, the required
binding action, and earlier same-task query/calculation requirements with their
actually linked evidence IDs. These are possible source requirements, not
chosen or automatically compatible sources. `binding_validated=false` gives no
field, population, group, unit or completion authority. Full original evidence
remains in `task_evidence`; the executor must inspect it, gather missing reads,
choose the appropriate binding and pass the unchanged validator.

After binding, the executor still must request the declared calculation and
complete using eligible linked evidence covering every requirement. The runtime
does not auto-bind or calculate, select quantity fields or units, or prevent a
legitimate block. Requirements without an explicit binding obligation retain their compatible
behavior. This default context addition applies to planned Python, HTTP and
WebSocket paths through the shared scheduler and makes no new business claim.



An invalid binding stays unassigned. Feedback can list actual linked query IDs
and observed scalar paths so the executor can correct its query or binding;
collections are not flattened into scalar operands and feedback chooses no
source. Ordinary queried scalars need no aggregate unless a declared requirement
asks for one.

## Complete grouped sums


An executor can calculate every observed group of an already bound direct query
sum requirement without enumerating its operand paths. It must select the
requirement and the exact query evidence explicitly:

```json
{
  "action": "calculate_groups",
  "requests": [
    {"requirement_id": "annual_actuals", "query_evidence_id": "task:query:2"},
    {"requirement_id": "annual_plans", "query_evidence_id": "task:query:3"}
  ]
}
```

Each requirement appears once and retains its immutable binding. Its sole
source must be an earlier query requirement of the same task, and the selected
query must already be linked to that source. The runtime chooses no query,
field, unit or binding. For a deferred ordinary direct query sum, a request
may include the exact `binding` alongside `requirement_id` and
`query_evidence_id`. The runtime applies the same binding and calculation
checks in that order. If any request fails, neither a new binding nor a
calculation receipt from the action is retained. An already bound requirement
cannot be bound again. Other deferred calculations still use
`bind_calculation` separately. An ordinary queried scalar only needs an
aggregate when a declared requirement requests one.

Recalculating the exact same bound operands reuses the already linked
receipt, after running the original validation. If a completion is missing
groups and the task already owns an unambiguous set of verified receipts
for those groups from the same query population, the diagnostic may return
their IDs in `available_evidence_ids`. The executor must explicitly select
them and pass the ordinary completion checks. No receipts are adopted
automatically, and a partial query cannot create a missing receipt.

The root `data` array must be nonempty, have `complete=true` and `has_more=false`,
and have an integer `total_count` equal to the number of rows. Group keys use
the declared `group_by` values followed by `utc_year_by` values. A UTC year
from a child date can be the child dimension of a subtotal. A `rollup_prefix`
requires at least one child dimension. A combined root sum requires a unit
field on each row. When supplying explicit operands for either a rollup or
a combined group, supply every leaf path. Individual group anchors do not
stand for multiple groups.
Groups keep first-observed order, and their generated operands keep original
row order. Each row contributes exactly once to its observed group. Typed
group values retain the existing JSON identity rules, including null values.

Generated ordinary `calculate` actions pass the existing calculator and scope
validator. They preserve each group's query identity, numeric leaf paths and
explicit unit. Unknown units remain unknown; incompatible units inside one
group fail. All groups of all requests are staged together. An invalid final
group, a failing later request or an expired deadline commits no calculations.
Distinct declared requirements bound the request count, while complete observed
rows bound the number of groups. This action does not introduce parallel backend
execution; independent tool calls in one provider round retain their supplied
execution order.

Only direct `sum` reductions are supported. Empty queries, unbound or derived
requirements, multiple sources, conversion and cross-query bindings are
rejected. Other reductions remain available through their existing actions.
`calculate_batch` retains its explicit operands and existing atomic behavior.

The executor still selects final evidence through `complete`. Every required
group must be covered, and selected calculations and source scope are
recomputed rather than trusted. Synthesis receives the selected results and
their verified sources. It renders fulfilled components that the user requested,
distinguishes actuals, existing plans and forecasts, and applies relevant supplied
definitions without asking an already resolved method again. Missing values and
unresolved business conventions remain unresolved.



## One group's share of a total

A change in planned volumes uses the same population in both periods. Derive
the signed difference as target minus baseline. With a positive baseline,
use that difference as the numerator and the baseline as the denominator of
the relative change. A request to establish coverage or direction alone can
be answered from the complete series. A year beyond its horizon supplies no
numeric operand. Missing values cannot establish a zero or continued decline.

For a percentage of a complete population, supply the selected group's sum
first and the full ungrouped sum second. Both must come from the same authorized
query with compatible paths, filters and units. The grouped receipt must
identify exactly one group whose numeric leaves form a proper subset of the
total's leaves. The same checks apply to deferred bindings. Matching numeric
values alone cannot establish membership. A zero denominator leaves the
percentage undefined.

A corrected query may have its own total. Each numerator must match exactly
one total from its source query. Subtracting two verified shares of the same
total yields percentage points. The resulting scope retains both numerator
receipts and their common denominator. Separate totals with the same numeric
value cannot establish that relationship. A further calculation keeps its
operand references but does not inherit proof of the original fraction or
of the original percentage-point comparison.

## Declaring units and conversion authority


Applications may declare `Interface.field_unit_contracts` using frozen
`general_manager.interface.unit_contract.FieldUnitContract` values. The default is
an empty mapping on the shared InterfaceBase. This works through the same read
abstraction for Database, ReadOnly and Calculation interfaces; undeclared fields
have no unit or conversion authority. Numeric field names and descriptions do
not declare dimensions.

`FieldUnitContract.quantity(unit_field="unit", units={"widgets": "count"})`
binds a numeric attribute to a real sibling string unit attribute. `widgets` is
an exact observed row label; `count` is the existing canonical discrete-count
dimension. `FieldUnitContract.factor(source_unit="count", target_unit="g")`
declares a numeric factor in grams per count. Invalid/offset units, missing
attributes, nonnumeric values and non-string unit attributes are rejected.
These are application declarations, not values a model or user may supply.

Schema generation binds Python attribute names to actual Graphene field names
and installs only these public declarations on executable GraphQL extensions.
The exposure-filtered chat contract captures them in `unit_contract`; arbitrary
private extensions remain outside inspection. Overview/detail/full retain their
existing defaults and scope. Related-manager details require that manager's own
allowed observation. Changes to applied units or exposure invalidate old
snapshots. A changed interface declaration takes effect when the executable
schema is rebuilt. The v24 schema codec remains a separate lossless roundtrip.

The Python numeric `calculate` API adds binary `multiply` and alternating
quantity/factor `sum_products`, using Decimal coefficients. Numeric multiplication
does not confer unit authority. Source-backed `calculate_evidence` permits
`sum_products` only with an explicit conversion binding. Existing `sum` and all
old `CalculationBinding.as_mapping()` shapes stay unchanged when conversion is
absent. Public planner/executor schemas explicitly expose the new operations and
optional closed `conversion` member. Deferred `binding=null` stays deferred until
real schema/query witnesses are read and one binding is assigned.

Products are formed with enough precision for both input coefficients. The sum
then covers the complete actual product exponent span and possible addition
carries, using the local arithmetic policy above. A small nonzero residual is
retained when larger positive and negative products cancel, in any row order.

Conversion requires one complete original query population and quantity/unit
fields at its root. The optional ConversionBinding names the observed factor
path, same-object constructor identity, and corresponding task-linked schema requirement
and evidence IDs. Every quantity, factor, unit, group and ID path must have been
selected in the canonical query. All rows of exactly one group are included once
in original order as quantity/factor pairs. Different origins may carry different
observed factors; the same origin may not carry conflicting values. Null/bool/
nonfinite values, absent or duplicate IDs, partial populations, unknown units,
foreign/unlinked schemas, stale snapshots and incompatible declared dimensions
are rejected. Source units must match exactly after canonical declaration;
automatic scale/FX lookup and offset conversion are unsupported.

The source query must retain its original stable before/after schema witness for
all quantity and factor managers. Those snapshots must still match the current
schema observations. Fetching fresh schema details cannot re-attest old values
after a unit contract changes; query the values again under the new contract.

Identity authority comes from the shared interface's actual single required `id`
constructor input, explicitly captured as `identity_contract`. Its declared input
type must be `int` or `str`; executable `Int`, `String` or `ID` fields must match
that contract. A GraphQL scalar type or a field named `id` alone does not prove
record identity. Composite, optional and unsupported constructor identities do
not acquire conversion authority. Every conversion proof is checked before
numeric arithmetic, including transitive recomputation of stored results.

Each manager along the relation path supplies its own current allowed schema
witness. The exact observed field declarations are checked against a fresh
capture of the executable exposed contract. Raw unit strings alone never prove
dimensions. The target unit comes from the trusted factor declaration, not a
model label. Evidence retains source hashes, snapshots, identities, original
paths and complete populations; derived results are recomputed. Numeric multiply
with unit-bearing predecessor bindings is rejected. Separate scalar-factor
broadcasting is unsupported until a separately verified common-origin contract
exists. Child evidence whose conversion witnesses cannot be safely mapped stays
reference-only under the existing adoption rules.

Open requested units use the existing analytical clarification/choice workflow
before arithmetic. The reply selects conversational scope and supplies no factor
or record authority.

## Bounded cross-query composition


Planned chat preserves the existing same-query population rule unless a
calculation explicitly selects `cross_query`. The first supported composition
is `difference` of exactly two ordered, direct, complete, ungrouped query `sum`
results. The operand IDs and source requirements are fixed at binding admission.

Each source must prove its own complete nonempty root population, unique typed
record IDs, original numeric leaves, and current task links. Both queries must
have exactly one generated entity equality filter and a `gte`/`lt` half-open
date interval. Exposed singular relations must reach the same manager's explicit
constructor identity. Constructor aliases bind through the shared interface's
declared scalar primary-key metadata to the actual public output field. A
business field named `id` cannot replace a differently named primary key;
hidden, ambiguous or unsupported primary keys receive no identity declaration.
The cross-query operation still requires its explicit selected `id` paths and
does not infer alternative paths from these declarations.
Captured filter and value contracts also bind native identity flags and the
common ID conversion helper. Changing that metadata, the helper's executable
code or its ID scalar binding invalidates the captured authority.
Identity attributes with their own constructor input also bind that input's
native type, cast and normalization. Replacing an input, its executable methods
or normalization configuration revokes old predicate and category proofs.
Only standard integer/string inputs without custom normalizers or domains
establish constructor equality; ordinary GraphQL queries retain their normal
casting behavior.
The selected input must exist and match the identity attribute's declared native
integer/string type. A missing input or an integer/string type disagreement
cannot establish equality from matching GraphQL `ID` wire text.
Backend field conversions without a standard declared identity input also
retain ordinary query execution, but cannot supply an equality predicate proof.
An internal `Input` wrapper alone does not replace that manager declaration.
This restriction applies to the actual selected converter, through the common
filter path, and does not infer authority from ORM field names or target types.
For an attested `ID` output, canonical decimal wire strings retain the declared
integer constructor identity without float conversion, including IDs above
2^53. String constructors retain exact ID text. This transport adaptation does
not normalize padded integer strings or ordinary `Int`/`String` fields; original
query evidence stays unchanged.
Field names, descriptions, matching record values and
foreign-key spelling do not prove filter semantics. Generated common-interface
filter contracts provide that authority. Use a nested relation identity filter
when a flat foreign-key filter has no explicit relation binding.
The root list must also use the common `create_root_list_resolver`; a custom
resolver that reuses generated filter inputs does not establish population meaning.

Source and entity managers require exact current schema evidence. Full schemas,
or selected detail views containing the output and filter input definitions,
provide the needed witnesses. An overview alone omits input field definitions.
New planned queries capture public schema digests before and after execution.
An unstable or absent witness is ineligible. Cache reuse retains the original
witness and cannot attest old query data against a new contract.

Numeric fields need an application-declared `FieldUnitContract.quantity` with
its actual sibling unit field, or `FieldUnitContract.fixed_quantity(unit="count",
label="pieces")`. The shared interface validates the declaration against an
existing numeric attribute, and GraphQL publishes its actual executable field.
Unknown units, undeclared strings, factors, mixed units and different scales are
rejected. A fixed declaration resolves the composition's unit without rewriting
the predecessor sum's stored unknown unit.

The resulting scope keeps the two query IDs, canonical calls, qualified leaves,
original scopes, selectors and schema provenance separately. Admission,
calculation, later derived-value reuse and completion reconstruct the proof.
`population_complete` verifies both independent scoped populations. Public
schema snapshots do not establish a transactional business-data snapshot.
Unexpected query payload metadata, including historical data snapshot claims,
is outside this bounded proof and is rejected.

This version does not support empty scalar sums, extra filters or excludes,
group alignment, ratio/multiplication, converted predecessors or chained
cross-query predecessors. Legacy bindings and their serialized mappings retain
their original behavior.


## Limits and interpretation

The schema contract proves executable definitions, not that two reads observed
one database transaction. Missing values remain unknown, and conversions require
actual dimension/factor authority. Numeric operations and exhaustive population
checks are separate. A user choice, schema label or model explanation cannot
supply a missing factor, rate, query row or source witness.

Scripted tests can prove these mechanics and reject invalid proofs. They do not
measure whether a live model will choose the right metric, gather the right
population or explain it faithfully. See [evaluation](chat_evaluation.md).
