# Cache API

Use this reference for cache scopes, dependency tracking and mutation signals.
For a first calculation, follow the [cache tutorial](../howto/cache_dependent_calculation.md);
the [caching concept](../concepts/caching.md) explains run and transaction boundaries.

| Task | Contract |
| --- | --- |
| Cache a callable | [Scopes and decorators](#cache-scopes-and-decorators) |
| Share work within a request or job | [Tracking and run contexts](#tracking-and-run-contexts) |
| Refresh application-owned caches after writes | [Batch refresh receivers](#batch-refresh-receivers) |
| Integrate mutation observers | [Data-change signals and transactions](#data-change-signals-and-transactions) |
| Read historical data safely | [Historical cache identity](#historical-cache-identity) |

Dependency-entry, lease and shard helpers below describe lower-level integration
contracts. Normal calculations use the decorator and supported manager writes.

## Historical cache identity

Historical context usage is introduced in the [Historical Context API
reference](historical_context.md); this section records the cache-identity
compatibility contract.

Cache identity includes the effective historical instant. Current reads keep
their existing cache identity, while an active `as_of(...)` context receives a
separate namespace from current data and from every other historical instant.
Managers explicitly bound to a historical `search_date` also carry that date in
their serialized identity, including when passed to a cached function outside
an active context.

Historical instants are canonicalized to UTC for cache keys. For example,
`2022-01-01T01:00:00+01:00` and `2022-01-01T00:00:00Z` share one identity.
GeneralManager does not round historical timestamps: two genuinely different
instants receive different keys, even when they are close together. This can
produce more entries for highly granular timestamps, but prevents an incorrect
snapshot from being reused.

The namespace applies consistently across cache scopes:

- `cache="run"` isolates memoized values, ORM bucket results, bucket indexes,
  prefetched hits, and pending publications inside a calculation run;
- `cache="timeout"` uses distinct backend keys per historical instant; and
- `cache="dependency"` uses distinct backend keys and dependency metadata per
  historical instant.

Call keys use the `gm:call:v2` namespace. Dependency-prefetch manifests and
bundles use a separate version-2 namespace. GraphQL warm-up recipes use recipe
format version 3 and retain the effective
`search_date`. Background warm-up re-enters that snapshot before reconstructing
the manager and refreshes the original historical cache key. Older or otherwise
version-incompatible recipes are ignored. Deploying this key and recipe format
can therefore cause a one-time cold cache, especially for historical entries;
allow normal traffic or re-register warm-up recipes through the configured
warm-up jobs to repopulate it.

## Batch refresh receivers

`connect_batch_refresh_receiver(callback: BatchRefreshCallback, *,
on_commit=False) -> BatchRefreshDisconnect` registers an application-owned
refresh callback for `create`, `update`, and `delete` notifications. The
callback has the signature
`(sender: type[GeneralManager], identifications: tuple[Mapping[str, object], ...],
action: str, database_alias: str) -> None`. Registration returns an immutable
`BatchRefreshDisconnect` handle; calling `disconnect()` (or calling the handle)
removes only that registration and returns `None`.

Each identification is a deep-copied, read-only mapping snapshot. Missing or
non-mapping identification data raises `TypeError` when the receiver is invoked.
Eligible SQL `create_many()` batches invoke a registered callback once with all
identifications in input order; ordinary mutations and canonical row-by-row
batches retain per-record timing. With `on_commit=True`, invocation is deferred
to the owning transaction's commit when a transaction is active and discarded on
rollback. If no transaction is active and autocommit is enabled, it runs
immediately and cannot be discarded by a rollback. Django raises an error if
autocommit is disabled outside an `atomic()` block. Callback failures
follow the timing contract: they propagate during immediate dispatch or through
the existing post-commit error path. This is a cache/refresh notification only;
it does not replace audit history or per-record workflow events.

## Cache scopes and decorators

::: general_manager.cache.cache_decorator.cached

::: general_manager.cache.cache_decorator.UnsupportedDependencyCacheBackendError

`cached(func=None, timeout=None, cache_backend=django_cache,
record_fn=record_dependencies, *, cache="run")` wraps a callable with one of
four cache strategies. It supports both `@cached` and `@cached(...)` forms and
uses `make_cache_key(function, args, kwargs)` for every cache key.

Use the default `cache="run"` for per-request or per-calculation memoization.
The decorator opens a temporary `CalculationRunContext` when none is active, so
separate calls outside a shared context do not reuse values:

```python
from general_manager.cache.cache_decorator import cached
from general_manager.cache.run_context import CalculationRunContext

@cached
def expensive_total(project_id: int) -> int:
    return Project(id=project_id).derivative_list.count()

with CalculationRunContext():
    first = expensive_total(10)
    second = expensive_total(10)  # Same run-local value.
```

Run-cached calls capture manager dependencies and model arguments on a miss.
Each retained run entry contains the result and an immutable dependency snapshot.
Nested calculations share child snapshots, so many small results can depend on
one broad source without each retaining a copy of its complete dependency set.
A later hit carries those dependencies into an enclosing cached calculation or
explicit `DependencyTracker`. This keeps an outer dependency-cached calculation
invalidatable after both cold and prewarmed inner calls, including dependencies
contributed only by manager arguments.

Use `cache="dependency"` when the result should persist across runs and be
invalidated by tracked manager dependencies. On a miss, the wrapped callable
captures dependency snapshots; model arguments are also collected after the call.
The complete dependency set is materialized once for publication and recorded
before the value is stored. Explicit `with DependencyTracker() as dependencies`
scopes still receive mutable sets updated during the call; replay into those
public scopes materializes dependencies immediately. If recording
fails, or a data-change generation moves during computation or publication is
blocked by an active data change, the fresh result is returned but no dependency
cache entry is published.
Concurrent workers for the same key coordinate with a compute lease; waiters
reuse a published hit when available.

```python
@cached(cache="dependency")
def project_forecast(project_id: int) -> dict[str, int]:
    project = Project(id=project_id)
    return {"rows": project.derivative_list.count()}
```

Use `cache="timeout"` for backend-managed expiry without dependency tracking.
`timeout` is required for this scope and rejected for every other scope. The
decorator validates only whether `timeout` is present; exact timeout ranges and
special values are delegated to the configured backend. Use `cache="none"` to
preserve the decorator shape while disabling cache reads and writes.

Invalid cache names raise `UnsupportedCacheScopeError`. Dependency caching
accepts Django's default cache proxy or its resolved default instance; another
backend raises `UnsupportedDependencyCacheBackendError` before the wrapped
callable runs. Timeout caching continues to accept a configured backend. Missing
or unexpected timeouts raise `CacheTimeoutConfigurationError`. Backend
`get`/`set` errors, wrapped-callable errors, dependency tracking errors,
compute-lease errors, and custom `record_fn` errors propagate.
`CachePublishAborted` is handled by returning the freshly computed result without
storing a dependency cache entry.
`cached` accepts synchronous callables only: coroutine functions, async
generators, and callable objects with an async `__call__` raise
`UnsupportedCachedCallableError` while decorating. A synchronous callable that
dynamically returns an awaitable raises `UncacheableCachedResultError` before
the awaitable is stored. Newly created native coroutines are closed on this
error; caller-owned futures are never cancelled.

::: general_manager.cache.cache_decorator.CacheBackend

`CacheBackend` is the minimal protocol accepted by `cached`: `get(key,
default)` must return a cached object or the exact `default` value when absent,
and `set(key, value, timeout=None)` stores any backend-serializable Python
object. Return values from `set()` are ignored. Timeout scope uses the
configured backend; dependency scope uses Django's default cache identity; run
and none scopes do not use the backend.

::: general_manager.cache.dependency_cache.DependencyCacheEntry

::: general_manager.cache.dependency_cache.DependencyCacheHit

::: general_manager.cache.dependency_cache.make_dependency_cache_entry

::: general_manager.cache.dependency_cache.read_dependency_cache_hit

::: general_manager.cache.dependency_cache.read_many_dependency_cache_hits

::: general_manager.cache.dependency_cache.replay_dependency_cache_hit

The dependency-cache helpers are low-level support for dependency-scoped
`cached` values and GraphQL dependency-cache prefetching. Most application code
should use `@cached(cache="dependency")` or `@graph_ql_property(cache="dependency")`
instead of calling these helpers directly.

`DependencyCacheEntry` is the versioned payload stored at the main cache key for
new dependency-cache entries. `DependencyCacheHit` is the in-memory hit shape
returned by readers; its `value` is the cached function result and
`dependencies` are replayed into active `DependencyTracker` scopes before the
caller returns that value. `make_dependency_cache_entry(value, dependencies)`
freezes the dependency iterable into the current persisted payload format.

`read_dependency_cache_hit(cache_backend, cache_key, sentinel=...)` first reads
the main key. A current-version `DependencyCacheEntry` returns a
`DependencyCacheHit`. A future-version entry is treated as a miss and returns
the supplied sentinel. Plain values are treated as legacy split entries: the
value remains the cached result and `{cache_key}:deps` is read for dependency
metadata, defaulting to an empty dependency set when missing. Falsey cached
values such as `None`, `False`, `0`, `[]`, and `{}` are valid hits as long as
the backend distinguishes absence by returning the exact sentinel/default object.
Legacy dependency payloads must be iterable dependency tuples. A missing
dependency key produces an empty dependency set; an explicitly stored empty
list, tuple, or set is also valid. A present falsey non-iterable or malformed
payload is treated as a miss.

`read_many_dependency_cache_hits(cache_backend, cache_keys)` collapses duplicate
keys while preserving first-seen order. Backends with `get_many()` use one bulk
read for main payloads and one additional bulk read for legacy dependency keys
when legacy entries are present. If a legacy main value is present but its
dependency key is absent from the second bulk read, the hit is returned with an
empty dependency set. Backends without `get_many()` fall back to single-key
reads. Missing main keys, future-version entries, and malformed legacy
dependency payloads are omitted from the returned mapping. Backend read errors
propagate.

`replay_dependency_cache_hit(hit)` propagates the hit's dependencies into active
tracking scopes. Framework-validated hits share immutable metadata with enclosing
cached calculations. Publicly constructed hits still validate dependency tuple
values and operations: malformed values raise `TypeError`, and unsupported
operations raise `ValueError`, matching the tracker contract.

::: general_manager.cache.dependency_publish.CachePublishAborted

::: general_manager.cache.dependency_publish.CacheComputeLease

::: general_manager.cache.dependency_publish.PendingDependencyCachePublication

::: general_manager.cache.dependency_publish.acquire_compute_lease

::: general_manager.cache.dependency_publish.release_compute_lease

::: general_manager.cache.dependency_publish.wait_for_cached_dependency_hit

::: general_manager.cache.dependency_publish.publish_dependency_cache_entries

::: general_manager.cache.dependency_publish.publish_dependency_cache_entry

The dependency-publish helpers coordinate dependency-cache misses between
workers and protect cache writes from overlapping data changes. They are
framework support functions; application code should normally use
`@cached(cache="dependency")`.

`acquire_compute_lease(cache_key, timeout=...)` writes a random token to the
coordination cache and returns `CacheComputeLease` when this worker owns the
computation. It returns `None` if another worker already owns the key.
`release_compute_lease(lease)` deletes the lease only when the coordination
cache still contains the same token, so an expired-and-reacquired lease is not
removed accidentally.

`wait_for_cached_dependency_hit(cache_backend, cache_key, timeout_seconds=...,
sentinel=...)` polls with exponential backoff until `read_dependency_cache_hit`
returns a compatible hit or the timeout expires. It returns `DependencyCacheHit`
for published values, including falsey cached results, and returns the exact
sentinel object on timeout. Backend read errors and sleep/clock errors
propagate.

`PendingDependencyCachePublication` is the buffered miss shape used by
`CalculationRunContext`: it carries the cache key, computed result, frozen
dependencies, backend, timeout, generation observed before computation, and
compute lease. The lease is carried for the caller that owns the computation;
the publish helpers do not validate lease ownership and do not release leases.
`publish_dependency_cache_entries(entries)` publishes a batch of current pending
entries. It checks for an active data-change barrier before filtering stale
entries; an active barrier aborts the whole batch. When no barrier is active,
entries from stale generations are skipped. Non-empty dependency sets are
recorded before any cache value becomes visible. If a generation change or
barrier begins after dependency metadata is recorded but before values are
written, `CachePublishAborted` is raised and values are not stored. Backends with
`set_many()` are grouped by backend instance and timeout; failed keys returned by
`set_many()` are retried with individual `set()` calls.

`publish_dependency_cache_entry(...)` performs the same guarded publish for one
value. It checks the generation/barrier before dependency recording and again
before the cache write. A custom `record_many_fn` runs while the dependency-index
lock is held and must not acquire that lock recursively. Empty dependency sets
skip dependency-index recording but still publish the value when the generation
is current. Unlike batch publishing, a stale generation for this one value raises
`CachePublishAborted`. Lock, dependency-index, custom recorder, and cache backend
errors propagate.

::: general_manager.cache.dependency_index.Dependency

`Dependency` is the public tuple shape captured by `DependencyTracker`:
`tuple[str, Literal["filter", "exclude", "identification", "request_query",
"all"], str]`. The tuple slots are the GeneralManager class name that owns the
tracked read, the dependency action, and the serialized identifier payload for
that action.

::: general_manager.cache.dependency_index.serialize_dependency_identifier

::: general_manager.cache.dependency_index.parse_dependency_identifier

Use `serialize_dependency_identifier()` when custom integrations need to create
the canonical string stored in a `Dependency` identifier slot. The paired parser
returns JSON-compatible decoded data or `None` for malformed JSON; a serialized
JSON `null` payload also decodes to `None`, so callers that need to distinguish
those cases should avoid using `null` as a dependency identifier payload. The
parser is intentionally lossy: dates, datetimes, `__getstate__()` payloads, and
unsupported-object representation markers come back as normalized JSON-compatible
structures rather than the original Python objects. The serialized string is the
current `json.dumps(..., sort_keys=True)` output of that normalized structure.
Normalization checks value categories in this order: mappings, lists/tuples,
sets, datetimes, dates, JSON scalar values, mapping-shaped `__getstate__()`, then
`repr(...)` fallback. Mapping keys are coerced with Python's exact `str(key)`
result. Dependency payloads should avoid mapping keys or set members that collide
after `str(...)`. If mapping keys normalize to the same string, normalization
keeps the last item after sorting by `str(key)`; equal sort keys keep the input
mapping's iteration order. Set members with identical string forms have
intentionally unspecified ordering, so their byte-for-byte serialized output is
not a public guarantee. Non-finite floats use Python's default JSON spellings
(`NaN`, `Infinity`, or `-Infinity`), which are accepted by Python's parser but
are not portable strict JSON; dependency identifiers containing these values are
Python-cache metadata rather than strict JSON interchange values. If
`__getstate__()` exists but returns a non-mapping, the value uses the same
`repr(...)` fallback as other unsupported objects.

Dependency lock acquisitions store a unique owner token. Release deletes the
lock only when the cached value still matches that token, so an expired holder
does not delete an already-visible successor token. Django's generic cache API
does not expose portable atomic compare-and-delete, so this ownership check is
not documented as a backend-independent atomic release primitive.

`record_dependencies()` deduplicates dependency tuples and is a no-op for an
empty dependency iterable; an empty call does not clear existing metadata for
that cache key. Re-recording non-empty dependencies for an existing cache key
removes the key's previous sharded and reverse metadata before writing the new
set. A non-empty iterable whose dependencies all normalize to no shards still
replaces prior metadata with an empty reverse entry. Malformed or non-mapping
`filter` / `exclude` identifiers are ignored rather than stored. For `"all"`
dependencies, invalidation is keyed by manager name and the identifier is
retained only as opaque reverse metadata; all `"all"` dependencies for the
changed manager invalidate together regardless of identifier. Multiple `"all"`
tuples with different identifiers for the same cache key are retained as
separate reverse metadata entries until a later non-empty
`record_dependencies()` call replaces that key's metadata. The retained
identifiers preserve the original dependency tuple and have no invalidation
meaning.

`"request_query"` dependencies invalidate on any change for the same manager
name. `"identification"` dependencies invalidate when the changed manager's
current `identification` serializes exactly to the stored identifier. `"all"`
dependencies invalidate on any change for the same manager name.
`invalidate_cache_key()` deletes only the cached value, while
`remove_cache_key_from_index()` removes only dependency-index metadata. Use
`invalidate_and_remove_cache_keys()` internally when both steps must happen
together.

Filter and exclude invalidation compare serialized expected values with the
changed manager's before/after attribute values. Equality and membership
dependencies coerce JSON scalars, ISO dates/datetimes, booleans,
`{"__state__": ...}` mappings, and `{"__repr__": ...}` markers back toward the
runtime value being compared. Range operators use the runtime value's ordering
after coercion. String lookup operators (`contains`, `startswith`, `endswith`,
and `regex`) compare against `str(runtime_value)`. Supported lookup suffixes are
`gt`, `gte`, `lt`, `lte`, `in`, `contains`, `icontains`, `startswith`, `endswith`, and
`regex`; any other suffix is treated as part of the nested attribute path and
uses equality matching. Missing attributes resolve to `None`.
The `icontains` lookup compares two strings using Unicode case folding. A bare
field name always means equality, even if its name matches an operator.

Filter dependencies invalidate when either the old or new value matches because
the changed object may enter or leave the cached result. Exclude dependencies
invalidate when match status changes because that changes whether the object is
excluded from the cached result. ISO strings are not self-describing: an
ISO-looking stored string compares as a date/datetime when the runtime value is a
date/datetime, and as a string when the runtime value is a string. Date runtime
values only accept strings parsed by `date.fromisoformat()`; datetime-shaped
strings do not match date runtime values. Date values do not match datetime
runtime values. Datetime strings are parsed with `datetime.fromisoformat()` after
replacing a trailing `Z` with `+00:00` and replacing the first space separator
with `T`; timezone-aware parsed values have timezone information removed when the
runtime value is naive, and naive parsed values receive the runtime value's
timezone when it is aware. Boolean runtime values accept booleans, any integer
via Python truthiness, and the strings `true`, `1`, `yes`, `y`, `t`, `false`,
`0`, `no`, `n`, and `f` case-insensitively after trimming whitespace. Other
runtime values attempt `type(runtime_value)(stored_value)` coercion, so numeric
strings and non-finite floats follow that runtime type's constructor behavior.
Range operators use runtime ordering after coercion; failed coercion is a
non-match, while ordering exceptions from the runtime value propagate.
`{"__state__": ...}` mappings are compared by constructing the runtime value's
type from keyword state, with a positional `(magnitude, unit)` fallback;
constructor failures do not match. `{"__repr__": ...}` markers compare only with
`repr(runtime_value)`.

Lookup paths are `__`-separated attribute names resolved with `getattr()`; there
is no escaping syntax, dict/list traversal, or callable invocation beyond normal
property access. A final path segment matching a supported suffix is always
parsed as that lookup operator; for example, `field__in` is membership lookup,
not equality on `field.in`. `contains` means
`stored_pattern in str(runtime_value)`, `startswith` means
`str(runtime_value).startswith(stored_pattern)`, `endswith` means
`str(runtime_value).endswith(stored_pattern)`, `in` means the runtime value
matches at least one item in the stored JSON list, and `regex` uses
`re.search(stored_pattern, str(runtime_value))` without flags. Invalid regex
patterns do not match. For string operators, non-string expected values are
coerced with `str(expected_value)` after JSON parsing. For `in`, a stored
expected value that is not a JSON list is a non-match. Only parse, constructor
`TypeError`/`ValueError`, and regex compilation failures are converted to
non-matches; exceptions raised by attribute properties, `str(runtime_value)`,
`repr(runtime_value)`, or comparison operators propagate to the invalidation
caller.

An empty filter or exclude mapping (`{}`) is not evaluated as a normal composite
predicate; it records an all-records dependency for that manager and invalidates
on any change for that manager. Multi-lookup identifiers are composite
dependencies within their single action: a `"filter"` identifier matches only
when every lookup in that identifier matches, and an `"exclude"` identifier also
computes match status by requiring every lookup in that identifier to match. The
action then controls invalidation: filters invalidate when old or new composite
status is true, while excludes invalidate when old and new composite status
differ. Malformed expected values inside an otherwise valid mapping are treated
as non-matches for that lookup, not as stored dependency errors. Constructor
coercion calls the runtime value's type; constructors with side effects should
not be used for dependency values.

### Sharded Dependency Helpers

`general_manager.cache.dependency_shards` exposes the low-level shard store used
by the dependency index. Most applications should call
`record_dependencies()`, `invalidate_cache_key()`, or
`remove_cache_key_from_index()` instead, but integrations that need to inspect
or migrate dependency metadata can use these helpers directly.

Dependency tuples have the shape `(manager_name, action, identifier)`, where
`action` is `"filter"`, `"exclude"`, `"identification"`, `"request_query"`, or
`"all"`. Composite dependencies are filter/exclude dependencies whose
identifier serializes multiple lookup paths. Simple dependencies are all other
dependency tuples retained in reverse metadata. `ReverseDependencyMembership`
instances are considered valid reverse payloads by type; dependency tuple
members inside an otherwise valid instance are returned unchanged rather than
sanitized.

::: general_manager.cache.dependency_shards.ReverseDependencyMembership

::: general_manager.cache.dependency_shards.reverse_membership_key

::: general_manager.cache.dependency_shards.exact_lookup_shard_key

::: general_manager.cache.dependency_shards.scan_lookup_shard_key

::: general_manager.cache.dependency_shards.composite_lookup_shard_key

::: general_manager.cache.dependency_shards.all_records_shard_key

::: general_manager.cache.dependency_shards.request_query_shard_key

::: general_manager.cache.dependency_shards.lookup_registry_key

::: general_manager.cache.dependency_shards.cache_set_members

::: general_manager.cache.dependency_shards.clear_legacy_dependency_index

::: general_manager.cache.dependency_shards.record_cache_dependencies

::: general_manager.cache.dependency_shards.record_many_cache_dependencies

::: general_manager.cache.dependency_shards.remove_cache_key_from_shards

::: general_manager.cache.dependency_shards.candidate_cache_keys_for_lookup

::: general_manager.cache.dependency_shards.request_query_cache_keys

::: general_manager.cache.dependency_shards.all_records_cache_keys

::: general_manager.cache.dependency_shards.tracked_lookup_names

::: general_manager.cache.dependency_shards.reverse_memberships

The shard helpers store cache keys in exact, scan, composite, request-query, and
all-records sets. `record_many_cache_dependencies()` deduplicates cache keys and
dependencies in memory, clears the legacy full-index cache key once per batch,
removes any previous reverse membership for each cache key, and then writes
batched shard and reverse metadata. Empty dependency iterables are no-ops.
Repeated entries for the same cache key are merged as a Python set, so duplicate
dependency tuples collapse without preserving input order; an empty repeated
entry does not cancel a non-empty repeated entry for the same cache key. The
public type contract requires dependency 3-tuples with a string manager name, one
of the typed actions, and a string identifier. Callers that violate that tuple
shape or type contract can receive normal Python unpacking or type errors.
Within the contract, unsupported actions, malformed `filter` / `exclude` JSON,
non-mapping filter/exclude identifiers, and otherwise unshardable dependencies
write empty reverse metadata when the cache key has at least one supplied
dependency, preserving the fact that newer metadata replaced older metadata.
`record_cache_dependencies()` is the one-cache-key wrapper around that same
behavior. The write order is legacy-index cleanup, previous-shard removal, new
shard and lookup-registry writes, then reverse metadata writes.

`candidate_cache_keys_for_lookup()` is intentionally conservative. It returns
cache keys from exact old/new value shards, scan-operator shards, composite
lookup shards, and all-records shards; callers still need to evaluate reverse
metadata before deleting cached values. Passing `VALUE_NOT_PROVIDED` for an old
or new value suppresses that exact-value lookup; passing `None` is a real
dependency value and is hashed. Runtime callers are expected to pass
`"filter"` or `"exclude"` for `action`; the helper relies on the type contract
and does not add runtime validation. Exact old/new candidate lookups use only
equality (`"eq"`) shards for the base lookup name. Scan candidates are read for
every operator in `SCAN_OPERATORS` using both `{lookup}__{operator}` and the base
lookup name returned by `lookup_spec_from_key()`, which strips supported
operator suffixes such as `status__gte` to the `status` attribute path.

`cache_set_members()` accepts only cached `set`, `frozenset`, `list`, or `tuple`
payloads. Missing values, `None`, and other payload types produce an empty set;
non-string members inside accepted collections are dropped member-by-member.
Helpers that read shard sets inherit this behavior, so malformed filter and
exclude lookup registries are ignored independently. `reverse_memberships()`
first reads the reverse registry through `cache_set_members()`, then returns
only cached values that are actual `ReverseDependencyMembership` instances.

Ordinary data-change and cleanup paths do not enumerate the reverse-membership
registry to choose a storage implementation. Mode selection uses one
constant-time probe read of the legacy `dependency_index` key. A present payload
selects legacy mode, which then loads the legacy index for the operation; an
absent payload selects manager- and lookup-specific shards. Consequently, hot
sharded invalidation work is independent of unrelated reverse-membership
cardinality.

`reverse_memberships()` remains an explicitly global operation for callers that
need to reconstruct the complete dependency index. It reads the registry once
and fetches referenced payloads with bounded `get_many()` calls of at most 1,000
keys each. Its transfer, validation, and result construction remain O(N).

Shard-key builders interpolate string inputs exactly as provided; they do not
escape empty strings, colons, or other unusual characters. `reverse_membership_key()`
hashes the application cache key before embedding it. `exact_lookup_shard_key()`
hashes only the dependency value through `stable_value_hash()`, whose
normalization rules are the same as `serialize_dependency_identifier()`:
mappings, sequences, sets, dates, datetimes, JSON scalar values,
mapping-shaped `__getstate__()`, and `repr(...)` fallback are normalized
deterministically before hashing. Lookup names stored in the filter/exclude
registries are normalized attribute paths with supported operator suffixes
stripped.

`clear_legacy_dependency_index()` understands the old top-level `"all"`,
`"request_query"`, `"filter"`, and `"exclude"` sections. `"all"` stores manager
sections of cache-key collections; `"request_query"` stores manager/query
sections of cache-key collections; filter/exclude sections store manager lookup
maps and may include `"__cache_dependencies__"` cache-key maps for composite
dependencies. Malformed branches, non-set-like member collections, and
non-string referenced cache keys are skipped member-by-member where possible.
The helper deletes the legacy index key and returns the legacy cache keys it
submitted to `cache.delete()`. The helpers are not atomic across multiple cache
keys or shards. They do not raise deliberate package-specific exceptions;
errors and partial-write behavior from the configured Django cache backend or
value serialization propagate to the caller.

## Tracking and run contexts

::: general_manager.cache.cache_tracker.DependencyTracker

::: general_manager.cache.run_context.CalculationRunContext

`CalculationRunContext(dependency_cache_publish_batch_size=1000)` is a
context-manager-scoped in-memory cache for one request, graph, bulk operation,
or background task. Values less than or equal to zero for
`dependency_cache_publish_batch_size` are accepted and make every buffered
dependency-cache publication flush immediately. `__enter__()` activates the
context in the current context-variable scope and returns the context. On clean
`__exit__()`, buffered dependency-cache publications are flushed; on exceptional
exit, they are discarded. Both paths reset the active context token and clear
run-local values, prefetched dependency hits, and pending publications, even
when flushing or lease release raises. Calling `__exit__()` on an instance that
was not entered is a no-op. Re-entering the same context instance is supported:
inner exits restore the current active context without flushing or clearing
state, and the outermost exit owns publication cleanup and storage clearing.
Flush, discard, lease-release, cache backend, and context-variable reset errors
propagate unchanged, except guarded `CachePublishAborted` batch-publish results
are debug-logged and swallowed before leases are released.
Active context lookup follows Python `contextvars` semantics: nested
`CalculationRunContext` instances replace the active context for their nested
block and restore the previous context on exit, async task propagation follows
normal context-variable behavior, and unrelated threads do not automatically
share the active context.

### Run-context cache memory budget

Run-context storage is unlimited by default. To opt into a process-local,
estimated-memory budget shared by every concurrently live
`CalculationRunContext`, configure:

```python
GENERAL_MANAGER = {
    "RUN_CONTEXT_CACHE_MAX_BYTES": 256 * 1024 * 1024,
}
```

`RUN_CONTEXT_CACHE_MAX_BYTES` is optional. `None` (or an omitted setting)
keeps unlimited retention; `0` retains no eviction-safe run-cache entries; and
a positive integer sets the shared byte budget. Negative integers, booleans,
and non-integer values raise a Django configuration error when a
`CalculationRunContext` is created.

The budget uses an insertion-time estimate and keeps a 5% modeled reserve while
evicting eviction-safe entries across live contexts. Ordinary admissions use
shallow signals and coarse aggregate calibration instead of traversing every
stored object graph. The first entry and sparse later entries for each storage
family are bounded deep samples; admissions between samples use the calibrated
aggregate estimate.

Dependency snapshots are accounted for separately from cached result payloads.
Shared nodes and immutable dependency blocks are charged once across retained
run entries and dependency-cache hits. Removing a child entry does not discard
dependencies still needed by a surviving parent; that parent keeps the snapshot
used for its original calculation even if the child is recomputed later.

Read recency is inactive below budget pressure, so earlier accesses retain
insertion order. Near the cap, recency becomes a batched approximate LRU: reads
from the thread that entered the context are published in small internal
batches, while reads from another thread publish immediately. A write flushes
recency already observed by that same context before admission, while another
context may observe up to one internal batch of stale recency. This approximation
changes only which safe entry is selected under pressure; misses, reloads, and
publication pinning retain their existing behavior. Values whose estimate
exceeds the complete configured budget are returned to the caller but bypass
retention.
Pending dependency-cache publications, and their same-run hits, remain pinned
until a flush attempt removes the pending entries or publication state is
discarded. Flush attempts unpin after success, guarded abort, unexpected publish
failure, or lease-release failure, so eviction never loses a pending publication
or its compute lease.

Deep calibration samples traverse built-in containers at or below an internal
threshold completely. Larger containers use a bounded set of representatives.
This keeps the occasional calibration cost bounded for large ORM results and
indexes. The resulting aggregate estimate targets approximately 5% accuracy for
representative payloads, not adversarial graphs or process RSS. Unusual
heterogeneous or heavily shared object graphs can differ by more.

This setting is not a hard cap on total process RSS. In particular, Python and
native allocation overhead, other application memory, and caller-owned mutable
values that grow after insertion are outside the insertion-time estimate. The
budgeting mechanism collects no telemetry.

`get_or_set(key, loader)` stores the first successful loader result under the
hashable key and returns that same object for later calls with the same key.
Loader exceptions propagate and do not store a value. `key`,
`source_signature`, `key_spec`, and direct storage keys are opaque hashable
values owned by the caller. `loader`, `index_by`, and `group_by` callables are
synchronous; coroutine objects returned by those callables are treated as normal
values. `get(key, default=None)` returns the stored object or the exact default
object when absent. `set(key, value)`, `discard_prefix(prefix)`,
`set_dependency_cache_hits(...)`, dependency-publication mutators, ORM bucket
mutators, and clear methods return `None`. `has(key)` and `key in context`
return booleans. `discard_prefix(prefix)` removes tuple keys whose leading items
match the supplied tuple.

`index(key=..., loader=..., index_by=...)` stores a dictionary under
`("index", key)` and keeps the last row when multiple rows produce the same
index key, determined by loader iteration order. `group_by(...)` stores lists
under `("group_by", key)` in loader iteration order, and `index_many(...)` is an
alias for `group_by(...)`. Loader and key-function exceptions propagate and do
not store a partial index/group.

`set_dependency_cache_hits(...)` merges prefetched dependency-cache hits into
the active run. Provided keys replace existing hits for the same cache key, and
omitted existing keys remain available.
`buffer_dependency_cache_publication(entry)` accepts a
`PendingDependencyCachePublication` with the public dataclass fields
`cache_key`, `result`, `dependencies`, `cache_backend`, `timeout`,
`started_generation`, and `lease`. The `lease` is a `CacheComputeLease` with
`key` and `token`; both values are created by dependency-publish helpers, not by
the run context. Buffering makes a computed miss visible as a run hit
immediately, replacing any prefetched hit for the same cache key. It also
replaces prior buffered entries for the same cache key, releases a replaced
lease when the lease token differs, and flushes when the configured batch size
is reached. `flush_dependency_cache_publications()`,
`discard_dependency_cache_publications()`, and `discard_dependency_cache_state()`
own the pending-publication lifecycle. Flush and discard copy pending entries,
clear the pending map before publication or release, and then release leases; a
failed publish or release therefore propagates but does not leave those pending
entries buffered for a later retry by the same run context.
`entry` is a `PendingDependencyCachePublication` produced by the dependency-cache
compute path; the context reads its `cache_key`, `result`, `dependencies`, and
`lease` fields but does not derive cache keys or lease tokens. Dependency tuples
use the public `Dependency` shape from `dependency_index`. Concrete exception
classes from cache backends, dependency-index publishing, lease release, or
custom backend implementations are not normalized by this module, so callers see
the source exception type. The only run-context-specific publication exception
handling is that `CachePublishAborted` from batch publishing is swallowed after a
debug log; callers that need to catch backend-specific failures must catch the
backend or dependency-publish exception types used by their configured backend.

ORM bucket helpers store result and row snapshots under internal tuple prefixes.
`get_orm_bucket_result(key)` reads the value stored under
`("orm_bucket_result", key)` and returns `None` when absent.
`set_orm_bucket_result(key, value)` stores or overwrites that value.
`get_orm_bucket_rows(key)` and `set_orm_bucket_rows(key, value)` do the same
under `("orm_bucket_row_result", key)`. `key` is an opaque hashable value chosen
by the ORM bucket layer. `clear_orm_bucket_results()` clears both namespaces.
Bucket-index helpers store `BucketIndexRunCacheEntry` values keyed by source
signature, key spec, `many`, and `max_rows`.
`set_bucket_index_result(source_signature, key_spec, many, value, dependencies,
max_rows)` stores a `BucketIndexRunCacheEntry` under
`("bucket_index", source_signature, key_spec, many, max_rows)` after freezing
the dependency iterable. `get_bucket_index_result(source_signature, key_spec,
many, max_rows)` reads the same key and returns `None` for missing or non-entry
values; cache hits replay stored source dependencies through
`DependencyTracker.track()` before returning the cached value.
`clear_bucket_indexes()` clears the bucket-index namespace.

### Bucket projection namespace

`Bucket.values()` and `Bucket.values_list()` use an internal projection
namespace in the active `CalculationRunContext`. Calls outside an active run
evaluate normally and do not create a temporary context or retain a projection
for a later call. Inside one active run, the canonical rows for an equivalent
source signature and ordered field tuple are shared by dictionary, tuple-row,
and flat-scalar output modes; output shaping is not part of the cache identity.
The canonical value is a tuple of tuple rows, and each public call creates its
own dictionaries or result tuples, so callers cannot mutate the stored row
containers through a returned `values()` result. Attribute values remain
shallow and are not recursively copied.

Projection cache hits replay the complete dependency set captured while the
canonical rows were evaluated into the surrounding `DependencyTracker` before
returning. A result with at most 10,000 rows is eligible for active-run
retention. Larger results still succeed, but are intentionally not retained;
this guardrail is separate from bucket-index and ORM snapshot limits. Database
mutation hooks clear the projection namespace along with ORM bucket snapshots
and bucket indexes before and after the mutation. This coarse invalidation is
intentional because projection dependencies can cross manager and backend
boundaries. Remote changes do not currently invalidate request data locally;
request projections therefore follow the existing request-bucket snapshot
semantics for the lifetime of that object and run.

Retained projection entries participate in the same optional
`RUN_CONTEXT_CACHE_MAX_BYTES` estimated-memory budget as other run-context
values. Insertion-time estimates, reserve-aware approximate LRU eviction,
pending-publication pinning, and the distinction between modeled cache memory
and process RSS apply without a separate projection budget. The row-retention
rule controls admission before byte-budget accounting; the byte budget may
still evict an admitted projection entry under pressure.

::: general_manager.cache.run_context.current_calculation_run_context

`current_calculation_run_context()` returns the context active in the current
context-variable scope, or `None` when no calculation run context is active.

::: general_manager.cache.run_context.ensure_calculation_run_context

`ensure_calculation_run_context()` is a context manager that returns the current
active context when one exists. When none exists, it creates, enters, and later
exits a temporary `CalculationRunContext`. Use it only in `with` statements:
`with ensure_calculation_run_context() as context:`. It is a class-based context
manager, not a decorator or generator context manager; `__enter__()` yields a
`CalculationRunContext` and `__exit__()` returns `None`.

## Data-change signals and transactions

::: general_manager.cache.data_change_context.DataChangeTransactionContext

`DataChangeTransactionContext(database_alias, caller_in_atomic_block)` is the
mutable transaction-local state shared by the outermost ORM data-change
lifecycle signals. Its identity fields are the database alias and whether the
caller already owned an atomic block. `changed_classes` is a deduplicated
`set[str]`; `metadata` is a caller-owned `dict[str, object]`; and
`phase_seconds` is an additive `dict[str, float]` of recorded lifecycle work.

::: general_manager.cache.data_change_context.DataChangeTransactionScope

`DataChangeTransactionScope(transaction, is_outermost)` is the context-manager
entry view used by the data-change signal envelope. It is not needed by ordinary
signal consumers; receivers receive the `transaction` value directly as
`transaction_context`.

::: general_manager.cache.data_change_context.current_data_change_transaction

`current_data_change_transaction(database_alias)` returns the live
`DataChangeTransactionContext` for that alias, or `None` when no framework-owned
envelope is active. It does not search other aliases.

::: general_manager.cache.data_change_context.register_data_change_class

`register_data_change_class(class_name, database_alias)` adds the class name to
the matching framework-owned context's `changed_classes` set and returns
`True`. It returns `False` for a missing alias, a caller-owned outer
transaction, or no active envelope. It only checks the requested alias and does
not raise a package-specific exception.

::: general_manager.cache.data_change_context.record_data_change_phase

`record_data_change_phase(phase, duration_seconds, database_alias)` records a
finite duration for one of the documented lifecycle phases and returns `None`.
Negative finite durations are clamped to zero; non-finite durations and calls
without a matching live context are ignored. The helper is intended for
framework receivers and observability integrations.

::: general_manager.cache.signals.pre_data_change

::: general_manager.cache.signals.post_data_change

::: general_manager.cache.signals.data_change_transaction_started

::: general_manager.cache.signals.data_change_transaction_finishing

::: general_manager.cache.signals.data_change_transaction_finished

::: general_manager.cache.signals.data_change

`data_change(func)` wraps GeneralManager create, update, and delete methods with
dependency-cache barrier management and Django signal dispatch. The wrapper
preserves the wrapped callable's metadata with `functools.wraps`, opens the
dependency publish barrier before the mutation, clears run-scoped ORM bucket and
bucket-index snapshots in the active `CalculationRunContext`, emits
`pre_data_change`, calls the wrapped function, emits `post_data_change` for a
confirmed change, and then closes the barrier. Built-in ORM no-op updates still
run permission, validation, pre-change, cache, and transaction-lifecycle work
but skip `post_data_change`; custom mutation overrides retain post-change
events. Methods named `create` are treated as class-level
creates and use the first positional argument as the Django signal `sender`;
every other method name is treated as an instance mutation and uses
`instance.__class__` as `sender`. Raw `classmethod` descriptor objects are
accepted for compatibility, but normal class methods should prefer
`@classmethod` outside `@data_change`.

`pre_data_change` receives `sender`, `instance`, `action`, and the wrapped
method keyword arguments. `post_data_change` receives `sender`, `instance`,
`previous_instance`, `identification`, `action`, `old_relevant_values`, and the
wrapped method keyword arguments. For deletes or other mutations returning
`None`, `post_data_change.instance` is `None` and `previous_instance` carries the
pre-mutation object. The `identification` value prefers the returned instance's
current `identification`; if that is missing or `None`, the wrapper uses a deep
copy of the pre-mutation identification. `old_relevant_values` comes from the
pre-mutation instance's `_old_values` attribute, defaulting to `{}`, and the
wrapper removes `_old_values` from that instance after a successful post-change
signal.

Signal receiver exceptions propagate and skip later steps in the normal Python
call path. The dependency barrier is still closed in `finally`. Cleanup errors
propagate when the wrapped mutation succeeded; if the wrapped mutation already
failed, cleanup errors are logged and the original mutation exception is
re-raised. Invalidated GraphQL warm-up cache keys collected during signal
handling are drained only after the outermost active data-change barrier has
closed, so nested `@data_change` calls enqueue one final rewarm batch. Failed
mutations still drain pending rewarm keys after the outermost barrier closes,
but enqueueing runs only for completed mutations. GraphQL warm-up enqueue errors
are logged and suppressed.

A failed barrier start restores the count and publication flag that existed
before that start, including any other active mutations. The dependency generation
is never rolled back after it advances: computations from an older generation
remain fenced.
Recovery is journaled in the coordination cache before its state writes. If rollback
also fails, publication stays blocked and the next fresh mutation's begin/end
finishes that recovery under the dependency mutex before changing the count.
Journaled ends recover forward, so a recoverable cleanup error does not retain
a finished mutation's count. Cleanup errors after a completed mutation do not undo that
mutation; subsequent recovery does not repeat it. Callers retry a failed start
through the normal framework API;
they must not issue unmatched ends or edit internal cache keys.

Errors from state writes and run-context cleanup propagate with the original
exception; secondary rollback and mutex-release errors are logged. A journal-delete
error after a verified applied delete is logged and treated as a successful start,
so the caller still owns a balanced lifecycle. A silently dropped write is rejected
by reading back the stored value; `set()` returning `None` is normal on Django
backends and is not itself an error. Django's `DummyCache` continues to disable
coordination without blocking mutations.

This recovery requires a shared, reliably readable coordination cache and all
mutation workers using the same protocol. Configure Redis coordination reads to
use the primary, rather than lagging read replicas. LocMem recovery is confined to
one process; file-cache tests do not imply atomic cross-process lock acquisition.
Ownership checks prevent writes after an observed mutex takeover, while Django's
generic API still provides no atomic check-and-write guarantee across lease expiry.
Cache eviction/flush, process termination, simultaneous journal-finalization,
readback and rollback outages, and persistent failure to record an end recovery
target are outside this exception-recovery guarantee. End recovery requires
acquiring the mutex and recording its target; an acquisition failure before that
point has no journal to recover.

For ORM-backed writes inside a caller-owned transaction, including both
`create_many()` paths, the decorator holds dependency-cache publication on the
writing connection until the actual outer commit, rollback, or connection
close. Savepoint release and rollback do not release that barrier. Committed
warm-up work is dispatched only after the final barrier closes; rollback and
connection close discard pending warm-up work and clear run-local ORM cache
state. With a shared coordination cache, the barrier spans participating
connections and workers, so callers should keep write transactions short. This
coordination is internal to `data_change`; callers must not invoke barrier
helpers or edit coordination keys directly. See the [cache concept](../concepts/caching.md)
and [create-many transaction guide](../howto/create_many.md) for usage guidance.

### ORM data-change transaction lifecycle

ORM-backed `@data_change` mutations expose one transaction lifecycle envelope
for the outermost active GeneralManager mutation on each database alias.
Non-ORM-backed mutations do not emit these lifecycle signals. Nested mutations
on the same alias share the envelope and do not emit additional lifecycle
signals. The lifecycle action is `"create"`, `"update"`, or `"delete"` for
those method names and `"other"` for every other decorated method.

`data_change_transaction_started` and
`data_change_transaction_finishing` receive exactly these keyword payload
values in addition to Django's `sender`:

- `transaction_context`: the live `DataChangeTransactionContext` for the
  envelope;
- `database_alias`: the ORM interface database alias;
- `caller_in_atomic_block`: whether the caller was already inside Django
  `atomic()` before GeneralManager opened its own block; and
- `action`: the normalized lifecycle action.

`data_change_transaction_finished` receives the same values plus `outcome`,
which is either `"committed"` or `"rolled_back"`. Its `"committed"` value
means that GeneralManager's own `atomic()` block or savepoint completed. It does
not establish that a surrounding caller-owned transaction has durably committed.

The signals run in this order for a successful outermost ORM mutation:

1. `data_change_transaction_started`, after GeneralManager enters its
   `atomic()` block or savepoint and before `pre_data_change`;
2. `pre_data_change`, the decorated mutation body, and `post_data_change`;
3. `data_change_transaction_finishing`, after the successful post-change
   receivers and while GeneralManager's `atomic()` block or savepoint is still
   active; and
4. `data_change_transaction_finished`, after that block or savepoint exits.

Failures skip the finishing signal, exit the GeneralManager block or savepoint,
and still emit `data_change_transaction_finished` with
`outcome="rolled_back"`. The finished signal runs before the dependency-cache
barrier cleanup. Exceptions from lifecycle receivers follow the normal signal
rules: started and finishing failures cause the GeneralManager block or
savepoint to roll back, while a finished-receiver failure after a successful
exit propagates to the mutation caller.

`transaction_context` has immutable identity fields `database_alias` and
`caller_in_atomic_block`, and three mutable transaction-local collections:
`changed_classes` (`set[str]`), `metadata` (`dict[str, object]`), and
`phase_seconds` (`dict[str, float]`). Receivers share the same context object
for the whole envelope. A receiver can use `metadata` for coordination and can
record every changed manager class through
`register_data_change_class(class_name, database_alias)`. That helper returns
`True` and adds the class name (deduplicated) when the requested alias has a
matching live framework-owned envelope. Registration checks only the requested
`database_alias`; it never searches for or registers against another alias. It
returns `False` when the requested alias is absent or its live envelope is
caller-owned.

Use the lifecycle signals with the ordinary post-change signal as follows:

```python
from django.db import transaction

from general_manager.cache.data_change_context import register_data_change_class
from general_manager.cache.signals import (
    data_change_transaction_started,
    post_data_change,
)


def transaction_started(sender, transaction_context, database_alias, **kwargs):
    transaction_context.metadata["consumer"] = begin_coordination()
    if transaction_context.caller_in_atomic_block:
        transaction.on_commit(
            lambda: finish_coordination(transaction_context.metadata["consumer"])
        )


def manager_changed(sender, database_alias, **kwargs):
    register_data_change_class(sender.__name__, database_alias)


data_change_transaction_started.connect(transaction_started, weak=False)
post_data_change.connect(manager_changed, weak=False)
```

The `on_commit()` branch is required when the caller owns the outer Django
transaction: lifecycle completion only proves completion of GeneralManager's
inner savepoint, not the caller's durable commit. Django does not invoke an
`on_commit()` callback when that caller-owned transaction rolls back. A
consumer that acquires an external coordination lease at lifecycle start must
therefore give the lease a bounded expiry and perform expiry-based cleanup; it
cannot rely on a Django rollback callback to release the lease.

For a non-default database alias, pass `using=database_alias` to
`transaction.on_commit()` so the callback is registered on that alias's outer
transaction.

`phase_seconds` is an additive, non-negative timing map for synchronous work
performed while the lifecycle context is live. It is not a wall-clock
transaction duration: nested mutations and multiple receivers can contribute
overlapping elapsed time. The only phase names recorded by GeneralManager are:

- `database`: decorated ORM mutation-body execution;
- `invalidation`: generic dependency-cache invalidation;
- `subscription`: GraphQL and remote-invalidation subscription dispatch;
- `search`: search invalidation receiver work; and
- `workflow`: workflow signal-bridge publication.

Absent keys mean that no configured receiver recorded that phase. Values for a
phase accumulate across the envelope, including nested same-alias mutations.

::: general_manager.cache.dependency_index.record_dependencies

::: general_manager.cache.dependency_index.invalidate_cache_key

::: general_manager.cache.dependency_index.remove_cache_key_from_index
