# CHANGELOG

<!-- version list -->

## v0.104.0 (2027-01-02)

### Bug Fixes

- **typing**: Preserve generic fields and django-stubs hooks in interface checks
  ([`3b4337e`](https://github.com/TimKleindick/general_manager/commit/3b4337ebaa4539d1023c917cdade60c426fce457))

- **typing**: Preserve Never and document both public interface imports
  ([`121c8cb`](https://github.com/TimKleindick/general_manager/commit/121c8cbe8c39c68d1507e7ac3d5b8c10c851a026))

### Features

- **typing**: Infer declarative Django interface field types
  ([`fe5ab3f`](https://github.com/TimKleindick/general_manager/commit/fe5ab3fc47148353b8f58592f9697b5ef1d399c2))


## v0.103.0 (2027-01-01)

### Bug Fixes

- **orm**: Reuse canonical actor resolution for untracked bulk writes
  ([`ea4b5f9`](https://github.com/TimKleindick/general_manager/commit/ea4b5f96cd3e61bfeb8d98c517ec9b51c2ea710e))

### Features

- **orm**: Support create_many bulk SQL without history
  ([`a146fe1`](https://github.com/TimKleindick/general_manager/commit/a146fe172dcf62d5acbe6f5a67efb19a99429459))


## v0.102.0 (2027-01-01)

### Bug Fixes

- **orm**: Publish prepared fields to post-change workflows
  ([`b65d060`](https://github.com/TimKleindick/general_manager/commit/b65d060a744fd5ed65e6ab612b58ff4345a93174))

### Features

- **orm**: Support transactional manager write preparation
  ([`8112ebd`](https://github.com/TimKleindick/general_manager/commit/8112ebd889b2784dded9bd7dc134cfed5b42674e))

### Testing

- **orm**: Verify write preparation rollback and lock lifetime across connections
  ([`edaa9b1`](https://github.com/TimKleindick/general_manager/commit/edaa9b18b0ecd6174bce0a421c9008ae4eea5e5c))


## v0.101.0 (2027-01-01)

### Bug Fixes

- Validate chat evidence and preserve authorized GraphQL reads
  ([`3f77f82`](https://github.com/TimKleindick/general_manager/commit/3f77f828dddaa97a4daa54d610da2ed86e1a7918))

- **chat**: Clarify direct sum execution guidance
  ([`e1af4f8`](https://github.com/TimKleindick/general_manager/commit/e1af4f8ccf32a99a8784495d1a96d030a0dbde4e))

- **chat**: Distinguish percentage levels from relative distances
  ([`e9adef3`](https://github.com/TimKleindick/general_manager/commit/e9adef3abcd9400ca96dc636a6ab7fdfb0fb3980))

- **chat**: Keep generated schema context compact
  ([`5167594`](https://github.com/TimKleindick/general_manager/commit/5167594255704319f7f0876d9ea687f6a0d02eef))

- **chat**: Keep legacy tool instructions out of planned requests
  ([`b6b3816`](https://github.com/TimKleindick/general_manager/commit/b6b3816f6eefc3cb9f6b4e5c29d8e581424c3d55))

- **chat**: Verify and reuse exact evidence for planned answers
  ([`7e3659e`](https://github.com/TimKleindick/general_manager/commit/7e3659e650cdc4028b22bd89170d3a6333645671))

- **graphql**: Align group descriptions and reference authorization
  ([`89db7bd`](https://github.com/TimKleindick/general_manager/commit/89db7bdf2380e88f05a680cad8349b196310e467))

- **lookup**: Match bare Excel fields by exact name
  ([`932b200`](https://github.com/TimKleindick/general_manager/commit/932b200dff10131ab274713df907e53156191aa3))

- **orm**: Resolve lazy manager relations for delegated reads
  ([`b9ce9aa`](https://github.com/TimKleindick/general_manager/commit/b9ce9aaaa1f4dcdb63f4c35db6c950f104749ea5))

### Documentation

- **agents**: Consolidate repository workflow guidance
  ([`7a50955`](https://github.com/TimKleindick/general_manager/commit/7a50955c0c8faa5708867028e052407f312c177b))

### Features

- **chat**: Preserve scoped evidence across lookups, calculations and synthesis
  ([`4f4b765`](https://github.com/TimKleindick/general_manager/commit/4f4b76598cbf695e8a28190ed9b7cf7152b88cee))

- **chat**: Stream live execution phases
  ([`07ec48b`](https://github.com/TimKleindick/general_manager/commit/07ec48bc04f1bec40c761c832f0c8a94ce16af97))

- **chat**: Surface local GraphQL descriptions
  ([`4d2b7c4`](https://github.com/TimKleindick/general_manager/commit/4d2b7c4ec68294abd7d1774a40c10c930220f2ad))

- **chat**: Verify scoped reads, group calculations and follow-up evidence
  ([`4889804`](https://github.com/TimKleindick/general_manager/commit/48898048c8c02e4bbd977dec443a1b3733d084d9))

- **graphql**: Document generated schema contracts
  ([`4c46b1f`](https://github.com/TimKleindick/general_manager/commit/4c46b1f7037f7038497eff03a3521072053cbcf7))

### Testing

- **chat**: Synchronize stage cancellation with observed usage
  ([`b6f6a09`](https://github.com/TimKleindick/general_manager/commit/b6f6a0965bf2443f6e10092431249b7924d7730b))

- **chat**: Verify safety invariants with progress events
  ([`9e7b60a`](https://github.com/TimKleindick/general_manager/commit/9e7b60a6f8a5fec73d9afcc01d3736fe8783857f))


## v0.100.1 (2026-12-08)

### Bug Fixes

- Authorize optional manager mutation outputs
  ([`b28fb66`](https://github.com/TimKleindick/general_manager/commit/b28fb667623cefc783c36d7c961109a6319f3acf))

- Authorize required-ID records before exposing them
  ([`2230131`](https://github.com/TimKleindick/general_manager/commit/22301315089d710f86fe0d6fad91a030a7ef86ac))

- Exclude virtual composite keys from non-null output
  ([`32f2f81`](https://github.com/TimKleindick/general_manager/commit/32f2f81fab46c88e952dfd87cef2e9cbf5511513))

- Expose opted-in stored primary keys as non-null
  ([`70c5ec1`](https://github.com/TimKleindick/general_manager/commit/70c5ec1053b25b524073a63c35e370e8b7fe7ead))

- Guard directly returned custom mutation records
  ([`a957b4d`](https://github.com/TimKleindick/general_manager/commit/a957b4d7dfa3a1ea43edc702d346f868b6020b34))

- Guard required IDs in GraphQL result values
  ([`49cee09`](https://github.com/TimKleindick/general_manager/commit/49cee096ec3eca1260b05d6bd12bc48c2a066696))


## v0.100.0 (2026-12-07)

### Bug Fixes

- **chat**: Use readable record labels instead of internal IDs
  ([`2d4d0e6`](https://github.com/TimKleindick/general_manager/commit/2d4d0e65f3ad621ee8ee2b356171afc60959d9be))

- **chat**: Verify historical record selectors without creating ID choices
  ([`f547709`](https://github.com/TimKleindick/general_manager/commit/f547709867f2946d33b74ac7fea2526cea98d5a8))

### Features

- **chat**: Expose calculation parameter contracts
  ([`97943e4`](https://github.com/TimKleindick/general_manager/commit/97943e40f6f65aff2ebec23cd0a4da801f2d1c15))

### Testing

- **chat**: Pin targeted parameter guidance with readable labels
  ([`0cb33de`](https://github.com/TimKleindick/general_manager/commit/0cb33de9b7578bc662e01dc92441fa52664768e2))


## v0.99.0 (2026-12-06)

### Features

- **chat**: Expose opt-in Sol and Terra Responses profiles
  ([`6ed3e8b`](https://github.com/TimKleindick/general_manager/commit/6ed3e8ba5a309e2e22fd9fe449fba9e909ae2802))

- **chat-eval**: Default to Sol planning and Terra execution
  ([`8a82e4b`](https://github.com/TimKleindick/general_manager/commit/8a82e4b7c77c3d299f849dd4481d717ba50d97e6))


## v0.98.0 (2026-12-05)

### Bug Fixes

- **chat**: Honor native read selectors and restored schema freshness
  ([`61e48e3`](https://github.com/TimKleindick/general_manager/commit/61e48e3e63bcdfd5183b7d60155189fdd137f322))

- **chat**: Stop repeated reads without new evidence
  ([`07fc6d3`](https://github.com/TimKleindick/general_manager/commit/07fc6d33bb93b6783eadd8642d15f67bb7ae1cd7))

- **chat**: Verify native ordering and child evidence compatibility
  ([`b073862`](https://github.com/TimKleindick/general_manager/commit/b073862e4193e3eb6907ff7a362c3e7fc1b00b3f))

### Features

- **chat**: Require declared query fields and ordering for evidence
  ([`f98be34`](https://github.com/TimKleindick/general_manager/commit/f98be34c16e1233ae3753394f3565a6d60d79cec))

### Testing

- **chat**: Decode compact references in SIWC replay
  ([`91ddb07`](https://github.com/TimKleindick/general_manager/commit/91ddb07a5caa4cfc86135176ce5e0e585ca23ea2))


## v0.97.1 (2026-12-05)

### Bug Fixes

- **chat**: Surface scalar filter types in schema overviews
  ([`5203b7f`](https://github.com/TimKleindick/general_manager/commit/5203b7f6ff7a929fa7787dae22f326571a3ca419))

### Documentation

- Document bulk measurement imports
  ([`4f72f31`](https://github.com/TimKleindick/general_manager/commit/4f72f31668d3b9cc09b270c1fbd36981250deed1))

- Document calculation series parameters
  ([`13100a6`](https://github.com/TimKleindick/general_manager/commit/13100a63c52a7628150f28365fec7dde28136bf8))

- Document durable workflow steps
  ([`2aa506f`](https://github.com/TimKleindick/general_manager/commit/2aa506fe0afd6e9796f3ac78630398f9efac1d76))

### Testing

- **chat**: Pin the evaluated scalar-schema role prompts
  ([`38a99c9`](https://github.com/TimKleindick/general_manager/commit/38a99c93218eaee8cbc6fb4a86c8019ed4809e51))


## v0.97.0 (2026-12-04)

### Features

- Add explicit denyAll permission rule
  ([`bdca26c`](https://github.com/TimKleindick/general_manager/commit/bdca26cbc1f4a308a4fb3348b30ee0d262dc9af0))


## v0.96.0 (2026-12-04)

### Features

- Support opt-in atomic custom GraphQL mutations
  ([`6ce3276`](https://github.com/TimKleindick/general_manager/commit/6ce327636518c76eedb26c4329c45ba27125b017))


## v0.95.0 (2026-12-03)

### Bug Fixes

- **calculation**: Isolate parameterized bucket results
  ([`07820b9`](https://github.com/TimKleindick/general_manager/commit/07820b9b79178cda41c6b076304630f8f41643ba))

### Features

- **calculation**: Bind series parameters independently of filters
  ([`7e8eed8`](https://github.com/TimKleindick/general_manager/commit/7e8eed8cf1e7de610601613a421d05287861ff2c))

### Testing

- Cover calculation parameter guardrails
  ([`15483ae`](https://github.com/TimKleindick/general_manager/commit/15483aefd1dbc771decc221b09f85ff5c3fdd226))


## v0.94.0 (2026-12-01)

### Continuous Integration

- Remove redundant work from pull request tests
  ([`cc51d20`](https://github.com/TimKleindick/general_manager/commit/cc51d204816fc55d1dc03050e9430f45b102dda5))

### Features

- **orm**: Support measurement fields in bulk SQL creation
  ([`44c2be6`](https://github.com/TimKleindick/general_manager/commit/44c2be6c999047edeef3cc6ebbfb07c0dda33959))

### Testing

- **chat**: Decouple quota accounting from the evidence deadline
  ([`4be3199`](https://github.com/TimKleindick/general_manager/commit/4be31990e4e5d29f250bb3a5fe1e97967b44e25b))


## v0.93.1 (2026-11-28)

### Bug Fixes

- **ci**: Verify PyPI publication in a separate job
  ([`a3dae4b`](https://github.com/TimKleindick/general_manager/commit/a3dae4b3b2bdd58d5230cdf43c72d5c495b5b078))


## v0.93.0 (2026-11-28)

### Bug Fixes

- **workflow**: Adapt task signal to durable payload type
  ([`ab1ebdf`](https://github.com/TimKleindick/general_manager/commit/ab1ebdf4852e1628fa4a43ca0db41c52cd797c25))

- **workflow**: Fence cancellations and stabilize signal replay
  ([`aebffe7`](https://github.com/TimKleindick/general_manager/commit/aebffe791afff1996946cfc2e9aee2f6e3c2faec))

- **workflow**: Resume durable steps through the Celery task
  ([`8c83df8`](https://github.com/TimKleindick/general_manager/commit/8c83df8a4554a06100386d59f8b7be9ade523e45))

- **workflow**: Validate durable JSON text before checkpointing
  ([`ab744c9`](https://github.com/TimKleindick/general_manager/commit/ab744c937a5194356322dad2e8b366bb72f45822))

### Documentation

- Clarify native GraphQL list filtering
  ([`410989e`](https://github.com/TimKleindick/general_manager/commit/410989ec8f1901f97f057000ef5544603ebfe047))

- Clarify null handling in custom identifier casts
  ([`dbbe788`](https://github.com/TimKleindick/general_manager/commit/dbbe788af8f9e11b4e444718bf17b3c107e479aa))

- Explain custom mutation payload names
  ([`63f8b3c`](https://github.com/TimKleindick/general_manager/commit/63f8b3c9a2d41848f7eeea91433f6ed7ba349b6f))

- Explain Excel GraphQL identifier filters
  ([`23be88d`](https://github.com/TimKleindick/general_manager/commit/23be88dbd33bc89dadee61d874d913f1fb5de482))

- **workflow**: Clarify initial durable execution states
  ([`c7cffdc`](https://github.com/TimKleindick/general_manager/commit/c7cffdcd73f8230d2f21e6fe70a51a6058cf6a22))

### Features

- **workflow**: Add durable step execution and recovery
  ([`e4e537e`](https://github.com/TimKleindick/general_manager/commit/e4e537e594f7d5cf39e2534e2dc7acc12e09d394))

### Testing

- **workflow**: Cover rejected plans and broker recovery
  ([`dbb1ff0`](https://github.com/TimKleindick/general_manager/commit/dbb1ff0d7009919c7ca81fe4b6fd896542e70f0c))


## v0.92.4 (2026-11-24)

### Bug Fixes

- Use PascalCase names for custom GraphQL mutation payloads
  ([`357c4eb`](https://github.com/TimKleindick/general_manager/commit/357c4ebf9df16d9df60d32526d9c21162524c829))


## v0.92.3 (2026-11-23)

### Bug Fixes

- Isolate stock Excel read values from workbook snapshots
  ([`a600ce5`](https://github.com/TimKleindick/general_manager/commit/a600ce5ea14ec54d74ae8f324e4422b61998148c))


## v0.92.2 (2026-11-23)

### Bug Fixes

- Keep shared calculations coherent with Excel read snapshots
  ([`578e84f`](https://github.com/TimKleindick/general_manager/commit/578e84f93ff0558d3b474eda9ba07bb6dfd78a08))

- Reuse verified Excel mirrors throughout read operations
  ([`2960d55`](https://github.com/TimKleindick/general_manager/commit/2960d559115ea7c1e7730912bcd72526f3ab370c))

- Validate retained calculations against pinned workbook reads
  ([`21fb8a1`](https://github.com/TimKleindick/general_manager/commit/21fb8a13f72918f19d4987f488a9f1dd5ac80d1a))


## v0.92.1 (2026-11-23)

### Bug Fixes

- Preserve Excel query plans and refresh fallback
  ([`983b955`](https://github.com/TimKleindick/general_manager/commit/983b95580f793eb3df8aeeb0f9b1326dd1962771))

- Restore warm Excel GraphQL list performance
  ([`cc45135`](https://github.com/TimKleindick/general_manager/commit/cc451350fca4d04fc1c5f252157dc24cc1c82edc))


## v0.92.0 (2026-11-23)

### Features

- Support upload tokens in custom GraphQL mutations
  ([`168ad72`](https://github.com/TimKleindick/general_manager/commit/168ad72a452ed0da85dae4b4e820c7d56090e825))


## v0.91.3 (2026-11-19)

### Bug Fixes

- **graphql**: Normalize typed Excel identifier filters
  ([`44c40b5`](https://github.com/TimKleindick/general_manager/commit/44c40b5ffb7367c5ba830298e5f4f4ad56b8b62d))


## v0.91.2 (2026-11-14)

### Bug Fixes

- Authorize empty grouping requests consistently
  ([`0d3ca94`](https://github.com/TimKleindick/general_manager/commit/0d3ca94abbe771d5ed3e23d260c68f3b37c270c8))

- Preserve contributor lookup and grouping contracts
  ([`870c0c9`](https://github.com/TimKleindick/general_manager/commit/870c0c976adac355d2305c3e1ff7b0394bd21d32))

- Validate request snapshots without reading operands
  ([`aa4687a`](https://github.com/TimKleindick/general_manager/commit/aa4687aa995ece4c55434ceef8fa3a88ac68cbed))

### Documentation

- Clarify calculation domains and superseded authorization order
  ([`b5d181d`](https://github.com/TimKleindick/general_manager/commit/b5d181dc5037f73b82b29e17d74fed58952770b9))

- Clarify configuration, reference navigation and operations
  ([`98e827c`](https://github.com/TimKleindick/general_manager/commit/98e827c538647dd29c347395854b47de0506450f))

- Complete concept and tutorial editorial review
  ([`5279510`](https://github.com/TimKleindick/general_manager/commit/5279510207d8540e6be32b842998c3777f687f35))

- Consolidate developer documentation improvements
  ([`9bc52a0`](https://github.com/TimKleindick/general_manager/commit/9bc52a00e89abfe63bee5f7ccac04e6208667a4b))

### Performance Improvements

- Authorize list contributors before pagination
  ([`bbebb44`](https://github.com/TimKleindick/general_manager/commit/bbebb44bd0309fce792b4841f3781397077db8d2))


## v0.91.1 (2026-11-13)

### Bug Fixes

- Push safe native filters before permission traversal
  ([`b6086a9`](https://github.com/TimKleindick/general_manager/commit/b6086a9f78bb2f217e1fdee3de2510661024467f))

### Testing

- **graphql**: Quote filter scan assertions for database backend
  ([`bb310b9`](https://github.com/TimKleindick/general_manager/commit/bb310b90a4e2287d568f9186f6f3557bdfa432b4))


## v0.91.0 (2026-11-11)

### Bug Fixes

- Resolve lazy ORM models in permission candidates
  ([`81039f4`](https://github.com/TimKleindick/general_manager/commit/81039f43ab3b4e069dc7e32e4bb76ec2837d8109))

### Features

- Make query workload budgets optional and configurable
  ([`8c12750`](https://github.com/TimKleindick/general_manager/commit/8c12750f32a6e9d5b39d7ba548efef631eeee978))


## v0.90.0 (2026-11-10)

### Features

- Configure global and per-manager GraphQL CRUD exposure
  ([`a1bee23`](https://github.com/TimKleindick/general_manager/commit/a1bee23e598bccf3c1a60feb18bcf44641bb02b0))


## v0.89.3 (2026-11-10)

### Bug Fixes

- Bind relation permission aliases to routed write targets
  ([`1b44cb3`](https://github.com/TimKleindick/general_manager/commit/1b44cb3589d66bb06447b77facfd1f5f90fd381a))

- Preserve query budgets for object-only delegated read policies
  ([`1871103`](https://github.com/TimKleindick/general_manager/commit/18711035c15a1aa9d4940643067a77ada48b6de7))


## v0.89.2 (2026-11-10)

### Bug Fixes

- Index numeric components of Meilisearch text
  ([`9535d50`](https://github.com/TimKleindick/general_manager/commit/9535d50f839e98ca64fad3c0479b376fe36cb03c))


## v0.89.1 (2026-11-10)

### Bug Fixes

- **search**: Enable fast path for relation ID aliases
  ([`6e5ef64`](https://github.com/TimKleindick/general_manager/commit/6e5ef6473ac1868230bb6ccb70fa3cdd6404178c))

### Testing

- **search**: Cover unproven relation ID alias targets
  ([`a3d8f3e`](https://github.com/TimKleindick/general_manager/commit/a3d8f3ec89174467cf49b7e916d70abed1d24af6))


## v0.89.0 (2026-11-10)

### Features

- Configure GraphQL search scan limit from environment
  ([`aa19a6c`](https://github.com/TimKleindick/general_manager/commit/aa19a6c6e3aa151e59bb830b83c22cd59ed2fa74))


## v0.88.0 (2026-11-10)

### Features

- Support GraphQLType mutation inputs
  ([`fab8645`](https://github.com/TimKleindick/general_manager/commit/fab864580b7fb834097900a7ed39c7d9e1689eef))


## v0.87.6 (2026-11-09)

### Bug Fixes

- Close remaining authorization review edge cases
  ([`084239a`](https://github.com/TimKleindick/general_manager/commit/084239a7c64f1b3f962f1e1cb12a5bac74fe6a94))

- Continue complete clamped search pages
  ([`28e8b7c`](https://github.com/TimKleindick/general_manager/commit/28e8b7ccd0c51a043abd4b2befcf37308e694f98))

- Preserve authorization and search conversion contracts
  ([`d870d7e`](https://github.com/TimKleindick/general_manager/commit/d870d7e27b07a978885026efd1e0139a40f70ab2))

- Preserve GraphQL ordering input errors
  ([`a9ab79c`](https://github.com/TimKleindick/general_manager/commit/a9ab79cd660a436745f1d1db208ec8dbdd9a5827))

- Restore authorized list and search compatibility
  ([`b24d65c`](https://github.com/TimKleindick/general_manager/commit/b24d65ccdd1d3ee0d111ef3039e4c0f0e7702d9e))

- Reuse native list authorization structure
  ([`f7fa353`](https://github.com/TimKleindick/general_manager/commit/f7fa35377b846681473ef89d71ac0eff8e795b4e))

- **search**: Route proven projections through authorized fast path
  ([`e972055`](https://github.com/TimKleindick/general_manager/commit/e9720550bbfc9e138079c887a81d843a85f70419))

### Documentation

- Keep temporary verification artifacts out of repository
  ([`30d208d`](https://github.com/TimKleindick/general_manager/commit/30d208d779427336886d93d214c504a09851d059))

- Record verified KH frontend compatibility
  ([`bf2c613`](https://github.com/TimKleindick/general_manager/commit/bf2c613b7f2550f887f2ba113f2c2ea3e01224f1))

- Remove internal workflow plans
  ([`3c0e638`](https://github.com/TimKleindick/general_manager/commit/3c0e63892d7d23d2a36b2e92f00c4ba99955155e))

### Performance Improvements

- Reduce native list authorization overhead
  ([`b959946`](https://github.com/TimKleindick/general_manager/commit/b95994623e68b1728e509c349aba81955815a2d1))

### Testing

- Preserve classmethod protocol in hydration observers
  ([`25caec8`](https://github.com/TimKleindick/general_manager/commit/25caec89ac1016ca580d8dddf4d7df2f7244b2f9))

- Respect native database collation in permission assertions
  ([`98cba5b`](https://github.com/TimKleindick/general_manager/commit/98cba5b12690406ad84213b4a11a06a4c97c182a))


## v0.87.5 (2026-11-05)

### Bug Fixes

- Isolate concurrent rule evaluation state
  ([`740d4ee`](https://github.com/TimKleindick/general_manager/commit/740d4eee1ae68152c2ffdf9985c132002661749a))

- Isolate concurrent rule evaluation state
  ([`85fb681`](https://github.com/TimKleindick/general_manager/commit/85fb681b7ee4ccbda37d3f57e7983ff60dd69dc6))

- Release rule state with dynamic classes
  ([`82676c9`](https://github.com/TimKleindick/general_manager/commit/82676c9cd1397dcb47ef1b6b7d4ee5640d795dba))

### Documentation

- Align calculation resolver docstring with authorization flow
  ([`f767ef2`](https://github.com/TimKleindick/general_manager/commit/f767ef2e25e247d8745d5d6cd630d917f999fe20))

- Clarify chained query annotation callback errors
  ([`df0cb9b`](https://github.com/TimKleindick/general_manager/commit/df0cb9bbc14ce7c287ce87cb0386b351c08a74c6))

- Clarify historical property subclass support
  ([`d02eeb4`](https://github.com/TimKleindick/general_manager/commit/d02eeb4d76516b52319074b684879635abe322ed))

- Correct calculation filter authorization order
  ([`4938a1d`](https://github.com/TimKleindick/general_manager/commit/4938a1de14d639d017ddac6405fbd50520c1948d))

- Distinguish property and grouping field arguments
  ([`99878da`](https://github.com/TimKleindick/general_manager/commit/99878da418849b8f5aa692bd11d199b3d91f8615))

- Distinguish request-backed filter authorization
  ([`817a2c6`](https://github.com/TimKleindick/general_manager/commit/817a2c656024d83fcee5951b9f16bee67caa7e74))

- Explain GraphQL property list shapes
  ([`0a68b2b`](https://github.com/TimKleindick/general_manager/commit/0a68b2bf545d516430981822cc5cf68c2d6872aa))

- Explain GraphQL query annotations and calculation limits
  ([`ec6a4d7`](https://github.com/TimKleindick/general_manager/commit/ec6a4d7b5715f41fa53923d324877a3bd1be5d75))

- Explain historical manager queries
  ([`02b56e2`](https://github.com/TimKleindick/general_manager/commit/02b56e2290d18452e189f5945e307bde3b7529b6))

### Refactoring

- Remove unused rule state setters
  ([`ae84267`](https://github.com/TimKleindick/general_manager/commit/ae84267c0ad7840236b31ccf95d0dbe8bd032102))


## v0.87.4 (2026-10-30)

### Bug Fixes

- Preserve GraphQL property shapes with list suffixes
  ([`9af0a6b`](https://github.com/TimKleindick/general_manager/commit/9af0a6b06e4621056f9332e8fb4fd2122fe5d1cb))


## v0.87.3 (2026-10-28)

### Bug Fixes

- Bind custom historical property descriptors
  ([`99e424e`](https://github.com/TimKleindick/general_manager/commit/99e424e8217bed2bc5437979fb160b3e6d4fe1a9))

- Keep historical managers on a consistent snapshot
  ([`a2ce576`](https://github.com/TimKleindick/general_manager/commit/a2ce576d945d4849c51a7822cc37e847def3f03d))

- Preserve custom constructors in historical reads
  ([`a8f2c40`](https://github.com/TimKleindick/general_manager/commit/a8f2c400e6afe41416a21b6683264bfcb9c0eaa5))


## v0.87.2 (2026-10-27)

### Bug Fixes

- Remediate open Dependabot security alerts
  ([`7318002`](https://github.com/TimKleindick/general_manager/commit/7318002c571436f3a7218db2e019fec62058852d))

### Documentation

- Clarify search identity and backend matching contracts
  ([`64fd0e5`](https://github.com/TimKleindick/general_manager/commit/64fd0e5e95671feefe5df42eace200a29a6b5c3e))

- Disambiguate bounded search total exactness
  ([`9db93ba`](https://github.com/TimKleindick/general_manager/commit/9db93baed563912fb6ef942ef6726388072040fe))

- Document recent public API changes
  ([`a1f4dbb`](https://github.com/TimKleindick/general_manager/commit/a1f4dbb5b1bfb10bb87732ffbd376208039b3d10))

- Qualify search source enumeration for static denial
  ([`9cf649c`](https://github.com/TimKleindick/general_manager/commit/9cf649cb5774ae2a20a187c7c4f24748b7da8601))


## v0.87.1 (2026-10-25)

### Bug Fixes

- Align query guards with native chat pagination
  ([`15ad8c0`](https://github.com/TimKleindick/general_manager/commit/15ad8c0bbbbe643e2d12710b976386cd564731c2))

- Authorize GraphQL query operands and bound query work
  ([`e4c4e18`](https://github.com/TimKleindick/general_manager/commit/e4c4e1857217e6e8ab102c8dfcdb99ffd73cc370))

- Bind search hits to authorized scope and refresh event permissions
  ([`1777d11`](https://github.com/TimKleindick/general_manager/commit/1777d1196c678c19dd7658ce71dd1e2a9e5f2b30))

- Preserve synthetic search type filters
  ([`9c20580`](https://github.com/TimKleindick/general_manager/commit/9c20580e7d5e5e47f70977589445530c554fee77))

### Documentation

- Clarify pagination validation and upload credentials
  ([`14d21d3`](https://github.com/TimKleindick/general_manager/commit/14d21d32d3109a91bcbdbd7fc317b8436010fb04))

- Document recent public API changes
  ([`e220663`](https://github.com/TimKleindick/general_manager/commit/e220663b570be748bf7ca157df7a827ed9a4ae80))

- Resolve proxy upload URLs against the application origin
  ([`4b8cda9`](https://github.com/TimKleindick/general_manager/commit/4b8cda92c5f52526da60d4ed6cb1c61bf58cbc33))

### Testing

- Align historical reads with detail authorization contract
  ([`5a8287d`](https://github.com/TimKleindick/general_manager/commit/5a8287dccb0b2f473db32de2370e79d66a1da882))

- Synchronize subscription replacement timeout cleanup
  ([`e9e6284`](https://github.com/TimKleindick/general_manager/commit/e9e62849c44d99e9d65fceacdf2e765dd4161757))


## v0.87.0 (2026-10-25)

### Bug Fixes

- Bind analysis choices to configured definitions
  ([`775f98a`](https://github.com/TimKleindick/general_manager/commit/775f98a81a1c3ac1b615cf0762122b0f09a188a3))

- Bound chat arithmetic and patch vulnerable dependencies
  ([`8919b1f`](https://github.com/TimKleindick/general_manager/commit/8919b1f6498c3bee66941f978b37aaef360f40cf))

- Clarify recommendation comparison extraction
  ([`2f35d6d`](https://github.com/TimKleindick/general_manager/commit/2f35d6debc202c214e9e1b6d829e9c055397339e))

- Clarify source indices and ranked prose extraction
  ([`21b0b5a`](https://github.com/TimKleindick/general_manager/commit/21b0b5af709e9ab3a9cbff34904a63885a606bd8))

- Compare equivalent named forecast scenario bounds
  ([`0ff5798`](https://github.com/TimKleindick/general_manager/commit/0ff57989013513ec116b1b075c1f5a1a1db5cec2))

- Preserve category lookup progress and interruption evidence
  ([`a0e551d`](https://github.com/TimKleindick/general_manager/commit/a0e551de579c25f7e2668e9d3c88ec36006acbf5))

- Preserve chat usage provenance and bind native prompts
  ([`665450c`](https://github.com/TimKleindick/general_manager/commit/665450c6dd6a763595309331c85a737972e7618f))

- Preserve planner provider failure provenance
  ([`34f8020`](https://github.com/TimKleindick/general_manager/commit/34f8020eda51fa55f44a902f9afd3c4e1133956b))

- Register collection filter codecs for category bindings
  ([`51ee9a4`](https://github.com/TimKleindick/general_manager/commit/51ee9a4587792e58ae3797b39605877eb50f12d4))

- Separate winner claims from comparison evidence
  ([`d976067`](https://github.com/TimKleindick/general_manager/commit/d9760675acda5de4f2dfd14961eb3fd5c4c31724))

- Supersede partial category query feedback with complete successors
  ([`e7e7ae5`](https://github.com/TimKleindick/general_manager/commit/e7e7ae58be1b96f3697b914d175015ff977660c6))

- Version extraction contracts and clarify category feedback
  ([`03558a1`](https://github.com/TimKleindick/general_manager/commit/03558a11db00826eeb60ee9fce45d4e0ba4c04b5))

- **chat**: Bind complete eval stream and feedback history
  ([`0f925e1`](https://github.com/TimKleindick/general_manager/commit/0f925e147517943e8ea187d57bce5ae30f3a566c))

- **chat**: Bind eval cohorts and terminal provider stops
  ([`b1835ad`](https://github.com/TimKleindick/general_manager/commit/b1835adf0d308693d9f4f9dfcd55e3a720cc369c))

- **chat**: Bind lossless synthesis references
  ([`c28dc5b`](https://github.com/TimKleindick/general_manager/commit/c28dc5b3b373ef81432b2b051924cae56600a97b))

- **chat**: Bind selective schema work and open-choice review
  ([`c4b4ed1`](https://github.com/TimKleindick/general_manager/commit/c4b4ed194bb9324041357dd50c0a2291d7708b66))

- **chat**: Certify exact native getter modes
  ([`634c2fe`](https://github.com/TimKleindick/general_manager/commit/634c2fee8f5aa38f25a6e200a5846ab629feb98f))

- **chat**: Enforce runtime admission and preserve evidence contracts
  ([`b92dd3e`](https://github.com/TimKleindick/general_manager/commit/b92dd3e94a7894bdba42591d1660e5e2376b3d07))

- **chat**: Exclude unmodeled recursive grouped outputs
  ([`c2e3b29`](https://github.com/TimKleindick/general_manager/commit/c2e3b29c63003065a0886093abf23a1d7c6e83c4))

- **chat**: Ground forecast provenance and executor progress feedback
  ([`98755ab`](https://github.com/TimKleindick/general_manager/commit/98755abe0300c9dba01c394a9bb3379f7e83384c))

- **chat**: Harden evidence bindings and compact eval transport
  ([`c1f1653`](https://github.com/TimKleindick/general_manager/commit/c1f1653bceb6d9305da1ee611a7c0691b7ae88ef))

- **chat**: Report incompatible schema requirement links
  ([`beb192c`](https://github.com/TimKleindick/general_manager/commit/beb192c379f77f3fc20379f81a5327b98cc240ee))

- **chat**: Restore evaluated long role instructions
  ([`b72de64`](https://github.com/TimKleindick/general_manager/commit/b72de64756be36f74fb9b4166777359566dc4e05))

- **chat**: Retain nested SQL budgets and fail closed on setup errors
  ([`237fdf7`](https://github.com/TimKleindick/general_manager/commit/237fdf7ad21f77dde3bc283bbb210b288af2dbd9))

- **chat**: Scope SQL budgets and targeted schema capture
  ([`eaacb09`](https://github.com/TimKleindick/general_manager/commit/eaacb09cdc3a5db615e59b975ec9470edb8be1ea))

- **chat**: Settle observed quota bookings during stage cleanup
  ([`3290d40`](https://github.com/TimKleindick/general_manager/commit/3290d40e466259658919d766186c516b6a377617))

- **chat**: Share repeated reference value strings
  ([`b16d39e`](https://github.com/TimKleindick/general_manager/commit/b16d39e2e1abb855adcf319b428c324c98f26df2))

- **chat**: Unify completion and evaluation contracts
  ([`e88bd1a`](https://github.com/TimKleindick/general_manager/commit/e88bd1ab72e718165e643cebb0391cc36fa8d35d))

- **eval**: Abstain on unverifiable additional quantities
  ([`eb0f498`](https://github.com/TimKleindick/general_manager/commit/eb0f498256b3c10aff5b84801fc061fcf8646fe2))

- **eval**: Accept verified equivalent metric source routes
  ([`fd90bed`](https://github.com/TimKleindick/general_manager/commit/fd90bed491279de0abefd3395d9feb5d253b8b58))

- **eval**: Align judge shapes and evidence-bound exclusions
  ([`571a0cd`](https://github.com/TimKleindick/general_manager/commit/571a0cd2ced54e8e09b5073e36582c990ae272f8))

- **eval**: Align recommendation scope and supplier identities
  ([`abdb75a`](https://github.com/TimKleindick/general_manager/commit/abdb75adc56cb19dbe7b57b6349145e615d19327))

- **eval**: Bind equivalent FX inputs to independent rates
  ([`3adb86a`](https://github.com/TimKleindick/general_manager/commit/3adb86a2f81281040faa3f396a47b935d7d941a9))

- **eval**: Bind positive targets and shared cycle state
  ([`fa512e3`](https://github.com/TimKleindick/general_manager/commit/fa512e338491c807b3ffff87793ccf123503acd5))

- **eval**: Scope equivalent sources to metric projections
  ([`7327f99`](https://github.com/TimKleindick/general_manager/commit/7327f99bc30894204ca71232b7eca19dcd9fa11e))

- **eval**: Version exclusion and cost-summary semantics
  ([`0106dbf`](https://github.com/TimKleindick/general_manager/commit/0106dbfcb91403524d034fcad7e55c090e4ac68e))

### Chores

- Remove obsolete chat evaluation work notes
  ([`222583c`](https://github.com/TimKleindick/general_manager/commit/222583cb5e91629b6a9bdff167aafbfbc373f876))

### Documentation

- Require checking existing responsibilities before implementation
  ([`0c36e0f`](https://github.com/TimKleindick/general_manager/commit/0c36e0f6e9086292c3dc1e907bcd7cfad28acefb))

- **chat**: Distinguish timeout enforcement by execution path
  ([`fbd6569`](https://github.com/TimKleindick/general_manager/commit/fbd6569bcc9d9dbe112fc69fe6cb866ccdee11b6))

- **chat**: Organize user and integrator documentation
  ([`fae4076`](https://github.com/TimKleindick/general_manager/commit/fae4076aa9634122763ef2e26b65b6d66661d16f))

### Features

- Strengthen planned chat schema discovery and execution
  ([`d58ded2`](https://github.com/TimKleindick/general_manager/commit/d58ded21dcab163220206529e2f3377a3dd2cd58))

- Support explicit eval requests and optional first messages
  ([`4ffe105`](https://github.com/TimKleindick/general_manager/commit/4ffe1058f973d63e4fed20d9a660e7eb7c8c0572))

### Performance Improvements

- **chat**: Avoid copying replaced schema subtrees
  ([`fc90849`](https://github.com/TimKleindick/general_manager/commit/fc908491cc2e3e365e00f251a8af9bdfb347064f))

- **chat**: Avoid copying schema projection trees replaced by rewrites
  ([`d0ba8e1`](https://github.com/TimKleindick/general_manager/commit/d0ba8e139ce318d8d3bf396921f3d58b193c4366))

- **chat**: Avoid repeated comparisons of identical code
  ([`e59b03a`](https://github.com/TimKleindick/general_manager/commit/e59b03a86bb503dd4317ed89cd57070784f44c1a))

- **chat**: Retain fresh proofs with cheaper scalar checks
  ([`66d8ca6`](https://github.com/TimKleindick/general_manager/commit/66d8ca61d00a3d3086eaa33f51890091ea7f4ae0))

- **chat**: Reuse captured GraphQL field definitions
  ([`4385736`](https://github.com/TimKleindick/general_manager/commit/4385736632b15f078facd0c3ae8676439782801f))

- **chat**: Reuse compiled contracts without repeated index exports
  ([`0573207`](https://github.com/TimKleindick/general_manager/commit/05732073c543433e57668fda6f6144323c31fae0))

- **chat**: Reuse per-pass pooling eligibility
  ([`32777da`](https://github.com/TimKleindick/general_manager/commit/32777da150d0e358c01e1e5105a27aa008a1d5a3))

- **chat**: Reuse projection validation and string pooling work
  ([`73fbc1a`](https://github.com/TimKleindick/general_manager/commit/73fbc1a60fa8371f2d983ad3aa559019e27a92bb))

- **eval**: Reuse repeated trace text redaction per export
  ([`2ac87a1`](https://github.com/TimKleindick/general_manager/commit/2ac87a1ee26da4f716dd4bf7a1b3fe1561997b78))

### Refactoring

- **chat**: Clarify and compact planned role prompts
  ([`ab14e95`](https://github.com/TimKleindick/general_manager/commit/ab14e95a008b9c37b06bf134fc0478a3adcba4a4))

- **chat**: Remove legacy eval execution
  ([`9b955ef`](https://github.com/TimKleindick/general_manager/commit/9b955effe4c777ef9a44e33272c662dc54075013))

- **eval**: Group internal helpers and archive calibration
  ([`7f3b721`](https://github.com/TimKleindick/general_manager/commit/7f3b7215a4e7847a1b334d95ab2fea44e7b8197a))

### Testing

- Consolidate clarification regressions and drop stale assertions
  ([`88611f6`](https://github.com/TimKleindick/general_manager/commit/88611f668c638b5110d977e99f57a1c886bb50fd))

- Expose early eval interruption setup failures
  ([`14df12f`](https://github.com/TimKleindick/general_manager/commit/14df12f02e4535daa91fbd0a30461dc63c63742b))

- Initialize real schema for interruption regression
  ([`5ce28f9`](https://github.com/TimKleindick/general_manager/commit/5ce28f94d629eaa51600933b4c7dcea507a97018))

- Remove local snapshot dependencies from schema regressions
  ([`26486aa`](https://github.com/TimKleindick/general_manager/commit/26486aa269174bf7064fd2e0d9867377e42034a0))

- Synchronize iterator cancellation before closing
  ([`390c765`](https://github.com/TimKleindick/general_manager/commit/390c76526d09ccae2a4d862365c6ef4355786cb4))

- **chat**: Bound CI schema probe separately from stage budgets
  ([`1573a03`](https://github.com/TimKleindick/general_manager/commit/1573a03289b1d406a9a41b3b23f918b167763cd2))

- **chat**: Decouple scheduler probes from startup latency
  ([`08feb74`](https://github.com/TimKleindick/general_manager/commit/08feb744341bf9e31f5ab14b540e5ec521f6af3c))

- **eval**: Bind scenario compatibility to real reference 1.17
  ([`af828da`](https://github.com/TimKleindick/general_manager/commit/af828da2f119b80495b20aad3c1612bdd9aa2643))

- **eval**: Expose E100 phases without relaxing parity guard
  ([`f67b029`](https://github.com/TimKleindick/general_manager/commit/f67b0296673a82a5fdf04ab17cb6d3e2c24fe9d0))

- **eval**: Update dynamic scripted helper import
  ([`a055281`](https://github.com/TimKleindick/general_manager/commit/a055281360e020c27fff0646c9bbf9429f36b1d8))

- **eval**: Validate full native parity before compact child receipt
  ([`3a1700c`](https://github.com/TimKleindick/general_manager/commit/3a1700c7fa840c333d9b2920d6853cabaa730489))


## v0.86.14 (2026-10-24)

### Bug Fixes

- Bound HTTP response body reads
  ([`d3ed317`](https://github.com/TimKleindick/general_manager/commit/d3ed3172c3cff0c13f77ad714717ea21911a3e3a))

- Preserve HTTP error metadata after connection resets
  ([`9b64b2c`](https://github.com/TimKleindick/general_manager/commit/9b64b2caa9893ecaf2e82f0ed1d47a83bfe52da3))

- Preserve HTTP error metadata on malformed body framing
  ([`b395b18`](https://github.com/TimKleindick/general_manager/commit/b395b188453178b2724bb19d3862e78906d6332c))


## v0.86.13 (2026-10-24)

### Bug Fixes

- Require authentication for example monitoring endpoints
  ([`423fc3d`](https://github.com/TimKleindick/general_manager/commit/423fc3dc977062514937be1de06ab4472ea5fe1c))

### Testing

- Distinguish monitoring upstreams in runtime regression
  ([`d944d2d`](https://github.com/TimKleindick/general_manager/commit/d944d2d2d7e30d5237be3832dc87e944d6a5363f))

- Exercise example monitoring authentication in CI
  ([`947abab`](https://github.com/TimKleindick/general_manager/commit/947abab1f8f49857949ec4369964cf5c54ae9a21))

- Include monitoring runtime job in workflow contract
  ([`3e602b8`](https://github.com/TimKleindick/general_manager/commit/3e602b8a1a08645e047da150f3274c09bde620af))


## v0.86.12 (2026-10-23)

### Bug Fixes

- Exclude runtime secrets from example Docker images
  ([`02a6d50`](https://github.com/TimKleindick/general_manager/commit/02a6d50a29d46451567495d175b6aef9fbde532e))

### Testing

- Cover example production environment in Docker contexts
  ([`9bbdfd8`](https://github.com/TimKleindick/general_manager/commit/9bbdfd8cba13a2dc013af4d9b211defb52302f4b))


## v0.86.11 (2026-10-23)

### Bug Fixes

- Enforce upload intent preflight and S3 proxy transfers
  ([`77c88d4`](https://github.com/TimKleindick/general_manager/commit/77c88d422d6f130db77f2ec90ed81d5d8cf8a29a))

- Validate S3 proxy registration and single PUT bounds
  ([`3edb971`](https://github.com/TimKleindick/general_manager/commit/3edb971e7122e687ed725ceca7dfc52769368f5a))


## v0.86.10 (2026-10-23)

### Bug Fixes

- Enforce RemoteAPI read permissions and finite pagination
  ([`2b860bd`](https://github.com/TimKleindick/general_manager/commit/2b860bdd63b4f9cf9d5c4762c40387843c928832))


## v0.86.9 (2026-10-23)

### Bug Fixes

- Preserve calculation parent filters for iterable domains
  ([`542f305`](https://github.com/TimKleindick/general_manager/commit/542f3057dd4252d5ee0f7faf66b688d074e0d5cb))


## v0.86.8 (2026-10-23)

### Bug Fixes

- Use exact historical snapshots for recent reads
  ([`6480678`](https://github.com/TimKleindick/general_manager/commit/6480678a64917a48f5beeb57c9d7471894472064))

### Testing

- Cover historical read backend failures
  ([`79ce220`](https://github.com/TimKleindick/general_manager/commit/79ce220dbdc3e1d9dec46f7d5e7bd21e9d59fcd5))


## v0.86.7 (2026-10-23)

### Bug Fixes

- Preserve ASGI middleware and authorize invalidation events
  ([`c434e18`](https://github.com/TimKleindick/general_manager/commit/c434e1884aa96232c9b68352ba8ab830666202bd))

### Testing

- Isolate deleted principal fixture from global cascades
  ([`e375e08`](https://github.com/TimKleindick/general_manager/commit/e375e082aa08cec8f3438a763c9f251718264c53))

- Verify deleted accounts stop receiving websocket events
  ([`a3f75d0`](https://github.com/TimKleindick/general_manager/commit/a3f75d0d283502b5250a10c81b170b2621e2246f))

- Verify remote event authorization edge cases
  ([`a63bd97`](https://github.com/TimKleindick/general_manager/commit/a63bd9756090bcf7fc49ce4000c2c6628f0b587b))


## v0.86.6 (2026-10-23)

### Bug Fixes

- Prevent GraphQL mutation control overrides
  ([`9d53f97`](https://github.com/TimKleindick/general_manager/commit/9d53f97531d756662ccddd6f596dc21ffc9bcb3a))

- Reject mutation controls before upload preflight
  ([`0d0c0c7`](https://github.com/TimKleindick/general_manager/commit/0d0c0c77e24a0f03257e8a354d3b48e341516dfa))


## v0.86.5 (2026-10-23)

### Bug Fixes

- Block automatic redirects in urllib transport
  ([`7aefd95`](https://github.com/TimKleindick/general_manager/commit/7aefd95e8d8e22fb5c74be6f189e885e5dc512e6))

- Preserve malformed redirect response metadata
  ([`4664161`](https://github.com/TimKleindick/general_manager/commit/4664161de49aa2edebabfdd3dae155311e7e033b))

### Documentation

- Clarify delegated permission failure and fallback semantics
  ([`548c842`](https://github.com/TimKleindick/general_manager/commit/548c842823c7886f8ecb6cd70727b7f1e5330fcf))

- Document recent public API changes
  ([`3b4c475`](https://github.com/TimKleindick/general_manager/commit/3b4c475649e218a29e02481747053df8a0b99d0b))


## v0.86.4 (2026-10-22)

### Bug Fixes

- Resolve normalized parent permission delegation
  ([`202fd38`](https://github.com/TimKleindick/general_manager/commit/202fd38d4cbe3d2cab9b5ccd64b444ee732f716a))

### Documentation

- Clarify Meilisearch task timeout exceptions
  ([`e7fbc29`](https://github.com/TimKleindick/general_manager/commit/e7fbc2993f4f52dcb17f17386a6f8a683499c5b2))

- Document recent public API changes
  ([`13d5d66`](https://github.com/TimKleindick/general_manager/commit/13d5d66f9620cf65c787764708e77648fbc9ab51))

- Qualify filterable identity shadow settings
  ([`c566fb9`](https://github.com/TimKleindick/general_manager/commit/c566fb92cdcc0129d0b796fb833a9f71af1f2a5b))


## v0.86.3 (2026-10-14)

### Bug Fixes

- Skip unchanged Meilisearch settings updates
  ([`29dd330`](https://github.com/TimKleindick/general_manager/commit/29dd330a029b7fce1aa521fc42ad2145a7376984))


## v0.86.2 (2026-10-14)

### Bug Fixes

- Isolate nested signal mutation outcomes
  ([`b33cba9`](https://github.com/TimKleindick/general_manager/commit/b33cba9cab68e74589c7655d8157e0ebae9ccda3))

- Suppress change events for unchanged ORM updates
  ([`ebe625d`](https://github.com/TimKleindick/general_manager/commit/ebe625df0f071f65d5214025128542af3146bee7))

### Documentation

- Distinguish subscription setup errors from stream completion
  ([`f6835b7`](https://github.com/TimKleindick/general_manager/commit/f6835b7c0b0971b322a4f33a8ce6985caf3c172b))

- Document recent public API changes
  ([`8ffc608`](https://github.com/TimKleindick/general_manager/commit/8ffc608877829fbccb32db63fbcd8b29b3626f4c))

- Remove unsupported typed collection bounds claim
  ([`8e9e8c1`](https://github.com/TimKleindick/general_manager/commit/8e9e8c1ac75238d7561ae973f58f7979efd9644e))


## v0.86.1 (2026-10-13)

### Bug Fixes

- Authorize detail subscriptions before evaluation and delivery
  ([`946da65`](https://github.com/TimKleindick/general_manager/commit/946da65de451c86797f291406415a8304f571235))


## v0.86.0 (2026-10-13)

### Bug Fixes

- Authorize collection members and handle generic input types
  ([`ef9a540`](https://github.com/TimKleindick/general_manager/commit/ef9a5402691be2dc9cbcbee67bfb54c5baafc6ad))

### Documentation

- Clarify measurement default unit preservation
  ([`dde0305`](https://github.com/TimKleindick/general_manager/commit/dde0305c61ecf5b93aab3f815c64666b193181ff))

- Document recent public API changes
  ([`6d46d03`](https://github.com/TimKleindick/general_manager/commit/6d46d034793271886b27a9d950b7a1d0b8a2c76a))

- Use canonical measurement unit spelling in SDL example
  ([`e346710`](https://github.com/TimKleindick/general_manager/commit/e34671088d985606d8eb7f442e4efb5c01d84347))

### Features

- Support native typed collection inputs
  ([`5ae4faf`](https://github.com/TimKleindick/general_manager/commit/5ae4fafc0529c55a98997024c36f9df44fb36d41))


## v0.85.0 (2026-10-12)

### Bug Fixes

- **graphql**: Derive relation pages from item type names
  ([`0b13b8b`](https://github.com/TimKleindick/general_manager/commit/0b13b8b35b041851d856550356a0e3efcad034aa))

### Breaking Changes

- **graphql**: Relation page type names now use <Manager>TypePage instead of <Manager>Page. Root
  page names, query fields, arguments and result shapes are retained. Regenerate schema-based
  clients and update page fragments.


## v0.84.0 (2026-10-12)

### Bug Fixes

- Handle grouped annotation and relation edge cases
  ([`ea6f655`](https://github.com/TimKleindick/general_manager/commit/ea6f65558f96f6b8384de273f332d929fa54ad67))

- **graphql**: Skip entity cache prefetch for grouped pages
  ([`5130ab7`](https://github.com/TimKleindick/general_manager/commit/5130ab772e1676687d88d7a47adcc163861087eb))

### Chores

- Remove repository workflow plans and specs
  ([`e7e3f6c`](https://github.com/TimKleindick/general_manager/commit/e7e3f6cd4f1f430fca7f5748c3ccec12684f213a))

### Documentation

- Align grouped GraphQL reference and query examples
  ([`d8d4b09`](https://github.com/TimKleindick/general_manager/commit/d8d4b09c27da577de8b15a4e68747d09221dcc90))

- Clarify nullable Boolean group aggregation
  ([`7cfaa4b`](https://github.com/TimKleindick/general_manager/commit/7cfaa4b16b1c5a2a1557cb45d7a204cf2838eb88))

### Features

- Add recursive GraphQL bucket grouping
  ([`2a2dbad`](https://github.com/TimKleindick/general_manager/commit/2a2dbad6de404e36922fadb106affb1d84758567))

### Testing

- **graphql**: Align grouped identity assertions with ID
  ([`55597be`](https://github.com/TimKleindick/general_manager/commit/55597be82707ab97a0fbc372d167e5d9a5dafc0b))


## v0.83.1 (2026-10-12)

### Bug Fixes

- Normalize Measurement defaults for ORM schema metadata
  ([`6394bc3`](https://github.com/TimKleindick/general_manager/commit/6394bc3f33d7a6abab991bffb251030ac22711d8))


## v0.83.0 (2026-10-11)

### Documentation

- Clarify async workflow transaction prerequisites
  ([`1197d65`](https://github.com/TimKleindick/general_manager/commit/1197d6577f437935b7d022c5376544d856b70ee0))

- Document recent public API changes
  ([`2e3bdd2`](https://github.com/TimKleindick/general_manager/commit/2e3bdd2dcc7aa045c2152d7e00d42879703434cb))

### Features

- Make startup read-only maintenance development-aware
  ([`5fa6597`](https://github.com/TimKleindick/general_manager/commit/5fa65971ca1f810179a874e72c6d0dfa8f1f22b2))

### Breaking Changes

- When READ_ONLY_SYNC_ON_STARTUP is unset, DEBUG=False now skips automatic read-only
  synchronization. Production deployments must run sync_read_only after migrations or explicitly
  enable the previous behavior.


## v0.82.5 (2026-10-11)

### Bug Fixes

- Preserve native search identity precision
  ([`3833d7e`](https://github.com/TimKleindick/general_manager/commit/3833d7eb33bfc0a6ef45481a2e3a0b9b1fca9ff6))


## v0.82.4 (2026-10-11)

### Bug Fixes

- Expose declared native output field identities as GraphQL IDs
  ([`faa4cef`](https://github.com/TimKleindick/general_manager/commit/faa4cef96b5cb72494d72af2ea8509a5a08ab728))


## v0.82.3 (2026-10-11)

### Bug Fixes

- Normalize global search native identity filters
  ([`94b98eb`](https://github.com/TimKleindick/general_manager/commit/94b98eb8cc705d71de14941b984c9e0b9dfe1425))


## v0.82.2 (2026-10-11)

### Bug Fixes

- Expose declared native property identities as GraphQL IDs
  ([`77d2c79`](https://github.com/TimKleindick/general_manager/commit/77d2c79adb2149113495811fdd62cf08af7340ae))


## v0.82.1 (2026-10-09)

### Bug Fixes

- **cache**: Retain native barriers until transaction completion
  ([`78226e6`](https://github.com/TimKleindick/general_manager/commit/78226e6464e3eea95db7b3c3cae757d5ed3032b1))

- **cache**: Settle released owners before run-cache cleanup
  ([`ba7feee`](https://github.com/TimKleindick/general_manager/commit/ba7feee61b4268f4c78c0877d8748d8123476c50))

### Documentation

- **cache**: Qualify cleanup state after transport failures
  ([`1b97fed`](https://github.com/TimKleindick/general_manager/commit/1b97fed92509cdc4e9f14a6b76ca1015ea360baa))

### Testing

- **cache**: Avoid insert contention between transaction writers
  ([`5b794a5`](https://github.com/TimKleindick/general_manager/commit/5b794a5bb6369029c310a80b96cade4a98aeb53f))

- **cache**: Keep concurrent writer pending through assertions
  ([`b391660`](https://github.com/TimKleindick/general_manager/commit/b3916607c1f7a22344607eb0f281437e26f41c75))


## v0.82.0 (2026-10-09)

### Bug Fixes

- **graphql**: Map ORM identities consistently to ID
  ([`5790045`](https://github.com/TimKleindick/general_manager/commit/579004579f44a8d181cc76af29dae6451349aa88))

- **graphql**: Preserve native business identifier filters
  ([`4b43294`](https://github.com/TimKleindick/general_manager/commit/4b43294546723346e6bef1064ac5d1254ae9bab9))


## v0.81.4 (2026-10-09)

### Bug Fixes

- Recover partial dependency cache barrier starts
  ([`0c7656c`](https://github.com/TimKleindick/general_manager/commit/0c7656cad0cede65ff21c3259c3897bbbb94fb87))


## v0.81.3 (2026-10-09)

### Bug Fixes

- Preserve workflow input before async dispatch
  ([`be5aa22`](https://github.com/TimKleindick/general_manager/commit/be5aa227c5c64d8a566e00359fa1865d21493219))

### Documentation

- Clarify refresh timing and upload publication errors
  ([`184ff97`](https://github.com/TimKleindick/general_manager/commit/184ff97e5c1b4c35c6956621e5d5619d663d9437))

- Correct eligibility signature and upload failure reporting
  ([`6eba9c9`](https://github.com/TimKleindick/general_manager/commit/6eba9c981346f1ff3c53b24be8f613d3d07c1c0d))

- Document bulk creation and upload guarantees
  ([`13f14f8`](https://github.com/TimKleindick/general_manager/commit/13f14f8d95503cd0f348a7ad5a99649afce163e9))

### Testing

- Describe workflow transaction regressions
  ([`73e952e`](https://github.com/TimKleindick/general_manager/commit/73e952e46db6f245e87a36dbe54112d9ca53a137))


## v0.81.2 (2026-10-04)

### Bug Fixes

- Distinguish PyPI upload acceptance from release visibility
  ([`1006f5b`](https://github.com/TimKleindick/general_manager/commit/1006f5b73b2f232f7b2f61f95ca099ac89152734))


## v0.81.1 (2026-10-04)

### Bug Fixes

- Publish complete filesystem uploads atomically
  ([`48d7202`](https://github.com/TimKleindick/general_manager/commit/48d7202336ba3bee44465dbbfb18c9d9348d2e06))

### Testing

- Restrict upload test file permissions and remove verification workflow
  ([`a7135e8`](https://github.com/TimKleindick/general_manager/commit/a7135e88e1114bfd965361e9080ce22632d22690))

- Verify MariaDB 3.13 upload race fix in three CI jobs
  ([`606d829`](https://github.com/TimKleindick/general_manager/commit/606d8293358cf1bf3fddc6e980aadbef02c21e57))


## v0.81.0 (2026-10-04)

### Bug Fixes

- Preserve batch contracts through interface capabilities
  ([`37c465b`](https://github.com/TimKleindick/general_manager/commit/37c465b2812d44d7a302be3917bcc8ff8cc3cdb7))

- Preserve bulk creation lifecycle and benchmark safety
  ([`cbc8184`](https://github.com/TimKleindick/general_manager/commit/cbc8184e910a62b8ef98759b9fb76bae89e6a6ca))

### Features

- Add bounded atomic bulk creation
  ([`ee81a37`](https://github.com/TimKleindick/general_manager/commit/ee81a37fa2ca98b115fc4ff383cbb38b05ef6b28))

- Add opt-in SQL bulk imports and batch refreshes
  ([`1792b14`](https://github.com/TimKleindick/general_manager/commit/1792b1443bd8047a542c3f63d943357f8ef75097))

### Testing

- Align concurrent batch conflict attribution contract
  ([`d4f6e86`](https://github.com/TimKleindick/general_manager/commit/d4f6e8699d0a0b1630265d23b628e359b8ba83cb))


## v0.80.8 (2026-10-01)

### Performance Improvements

- Accelerate integer-zero measurements and defer Decimal precision work
  ([`9e72a58`](https://github.com/TimKleindick/general_manager/commit/9e72a582c9a8b5f8853857bb9f904edfe92e5abf))


## v0.80.7 (2026-10-01)

### Performance Improvements

- Skip redundant Decimal normalization for canonical values
  ([`17e9428`](https://github.com/TimKleindick/general_manager/commit/17e94282d7d19564c7a370d48d6bac3c46688505))


## v0.80.6 (2026-10-01)

### Performance Improvements

- Reduce manager cache-key encoding overhead
  ([`b436384`](https://github.com/TimKleindick/general_manager/commit/b436384551868d91b623d6c03259c14443903d85))


## v0.80.5 (2026-10-01)

### Documentation

- Clarify grouped sum authorization timing
  ([`dcd5491`](https://github.com/TimKleindick/general_manager/commit/dcd5491aa752bf3412fc65818299f41cfc7190bc))

- Document async subscription field resolution
  ([`41a1c55`](https://github.com/TimKleindick/general_manager/commit/41a1c55061d3ead1fe1f9e8e1b53d592042034eb))

- Document GraphQL partial update semantics
  ([`08873d4`](https://github.com/TimKleindick/general_manager/commit/08873d4d3b75f933499878289bed297efd63331d))

- Document GraphQL text sums and measurement defaults
  ([`9975a39`](https://github.com/TimKleindick/general_manager/commit/9975a394feaf992ab19e39a70450b0eeb2125148))

### Performance Improvements

- Short-circuit validated descriptor readiness
  ([`38297fb`](https://github.com/TimKleindick/general_manager/commit/38297fbf5361bb3cd93dc4e7bf12e280d2ad8810))

### Refactoring

- Reduce Measurement construction overhead
  ([`35c27dc`](https://github.com/TimKleindick/general_manager/commit/35c27dce4c3469655f976082bdacba3ffc4ad10a))

### Testing

- Remove standalone Measurement benchmark
  ([`1760acc`](https://github.com/TimKleindick/general_manager/commit/1760acc3e3f944a038d4fcd2c1f01e185ae2d8a5))


## v0.80.4 (2026-09-11)

### Bug Fixes

- Make Meilisearch task wait timeout configurable
  ([`4fc8d16`](https://github.com/TimKleindick/general_manager/commit/4fc8d16f02a24b209144b005f3243ec8fc3e4f39))

- Preserve legacy Meilisearch task wait clients
  ([`1bf9bf7`](https://github.com/TimKleindick/general_manager/commit/1bf9bf77ec2f2b3c1015153b7b345573f31da8dc))

### Testing

- Cover Meilisearch task wait compatibility fallbacks
  ([`abe167e`](https://github.com/TimKleindick/general_manager/commit/abe167e9e121914983732cedf6a24f175d66daa6))


## v0.80.3 (2026-09-11)

### Bug Fixes

- Reset Excel workbook lock cache after fork
  ([`dbbdac5`](https://github.com/TimKleindick/general_manager/commit/dbbdac5708fa99ba82df085a7f69003cde659c95))

### Testing

- Cover Excel workbook lock reset callback
  ([`e7ec6c9`](https://github.com/TimKleindick/general_manager/commit/e7ec6c9f268acb9e0ead9102acac8ba21e32ac71))


## v0.80.2 (2026-09-11)

### Bug Fixes

- Address cache dependency review feedback
  ([`5e0f7a8`](https://github.com/TimKleindick/general_manager/commit/5e0f7a80a2ae2998be54dd5880c43eded425e605))

- Share run-cache dependency snapshots and accounting
  ([`ea5901d`](https://github.com/TimKleindick/general_manager/commit/ea5901d56f1eb79274bfd93ca49bf0890f6b5d49))


## v0.80.1 (2026-09-09)

### Bug Fixes

- Preserve omitted fields in GraphQL update mutations
  ([`4e9f73b`](https://github.com/TimKleindick/general_manager/commit/4e9f73bbe9b70ce8008c25141444c09214c5c5e2))


## v0.80.0 (2026-09-08)

### Features

- Make read-only startup synchronization optional
  ([`3975b3c`](https://github.com/TimKleindick/general_manager/commit/3975b3c85873616afab5c20f092b74217ce9509c))

### Testing

- Use pytest for read-only sync setting coverage
  ([`49850ec`](https://github.com/TimKleindick/general_manager/commit/49850eca6f2874f4df91af450f57a10766f84ad9))


## v0.79.6 (2026-09-08)

### Bug Fixes

- **orm**: Skip history for unchanged updates
  ([`6639e4c`](https://github.com/TimKleindick/general_manager/commit/6639e4c86210a89b8876b2ed1a0ea131451c71ca))


## v0.79.5 (2026-09-07)

### Bug Fixes

- Resolve subscription field values off the event loop
  ([`41eed93`](https://github.com/TimKleindick/general_manager/commit/41eed931a88247c5ec0f28650f2cfc502c18c3da))

### Testing

- Scope denied-field property mock to its assertion
  ([`c950aea`](https://github.com/TimKleindick/general_manager/commit/c950aea8e4a06205691ee40e7d990844bda41ced))


## v0.79.4 (2026-09-07)

### Bug Fixes

- Reuse unchanged Excel cache snapshots
  ([`2d27af5`](https://github.com/TimKleindick/general_manager/commit/2d27af53acbdf9e22d15f92eaf405bd9296d54bf))


## v0.79.3 (2026-09-06)

### Bug Fixes

- Release discarded measurement model signal receivers
  ([`f7ba333`](https://github.com/TimKleindick/general_manager/commit/f7ba333e18e75856e075fcc8408b319c5579a306))


## v0.79.2 (2026-09-06)

### Bug Fixes

- Aggregate unique text values in GraphQL group sums
  ([`26bc456`](https://github.com/TimKleindick/general_manager/commit/26bc4568b14c62c0f39748789b2d24d4b398620d))

### Documentation

- Clarify agent contribution guidance
  ([`1dec9b7`](https://github.com/TimKleindick/general_manager/commit/1dec9b73ac47d3b2aeb162592bf2538f40b869e1))

### Testing

- Exercise GraphQL calculation text sum serialization
  ([`57e4ee7`](https://github.com/TimKleindick/general_manager/commit/57e4ee76facdfd172bc6bd9d7e0ddb3e6bf59b2c))


## v0.79.1 (2026-09-06)

### Bug Fixes

- **chat**: Bound turns and account for complete provider usage
  ([`2a972bc`](https://github.com/TimKleindick/general_manager/commit/2a972bc3014729698f017e94d4924f44a8072248))

- **chat**: Preserve usage and terminal ordering during cleanup
  ([`deef356`](https://github.com/TimKleindick/general_manager/commit/deef356160ff60337a1cb36006cc27459f75a3b1))


## v0.79.0 (2026-09-05)

### Bug Fixes

- Address public API review regressions
  ([`dad0b45`](https://github.com/TimKleindick/general_manager/commit/dad0b45535080c593e88922f15b39b983cc1a5ed))

- Drop stale joins from materialized annotations
  ([`6ad316f`](https://github.com/TimKleindick/general_manager/commit/6ad316f7584f57a9e935d8a1ea2199bae617a2bb))

- Isolate compiler negations and recursive factory capture
  ([`566e690`](https://github.com/TimKleindick/general_manager/commit/566e6906a7e92478e996bb6218d74a27dec6f2f1))

- Preserve constraints across derived API operations
  ([`e59ca0b`](https://github.com/TimKleindick/general_manager/commit/e59ca0b500b1b49f0a151a06b6652750eeeb03a2))

- Preserve custom request predicate actions
  ([`fb63870`](https://github.com/TimKleindick/general_manager/commit/fb638700b5b939268fd534334143721350704f3f))

- Stabilize public API contracts
  ([`0e7e3c0`](https://github.com/TimKleindick/general_manager/commit/0e7e3c08f9fd269a460d7a842c722e3d63876813))

### Documentation

- Clarify Excel parser errors
  ([`663e6c3`](https://github.com/TimKleindick/general_manager/commit/663e6c3c804e6d289f3340f442987980e86b1ab9))

- Document Excel interface APIs
  ([`ec65077`](https://github.com/TimKleindick/general_manager/commit/ec650775d21ed8c46981b721965d52cc9da9110f))

### Testing

- Keep optional Ollama SDK checks out of core collection
  ([`14cbfc1`](https://github.com/TimKleindick/general_manager/commit/14cbfc10dbef74f02acbca1dab6d5d19ebd250a5))

- Stabilize scheduler ordering assertions
  ([`b6d7811`](https://github.com/TimKleindick/general_manager/commit/b6d78110c833dfddfa783a0b60f11df6a5a3ec41))


## v0.78.0 (2026-09-04)

### Bug Fixes

- Fence batched cache invalidation
  ([`8a8675d`](https://github.com/TimKleindick/general_manager/commit/8a8675db52aae57ad59636126293bf7d6dc60dd8))

- Harden Excel cache synchronization
  ([`0cdb3aa`](https://github.com/TimKleindick/general_manager/commit/0cdb3aa27f532f3d63ef8f5309f1b2b05eb09994))

### Documentation

- Document planned chat public API
  ([`0c4e73b`](https://github.com/TimKleindick/general_manager/commit/0c4e73bcbef035803f859e19ef9b882e104108cc))

### Features

- Add Excel interface with shared cache mirrors
  ([`f7aa340`](https://github.com/TimKleindick/general_manager/commit/f7aa34090470b5593631006f6abde2ff3130ccda))

### Testing

- Expand Excel interface coverage
  ([`7b5329a`](https://github.com/TimKleindick/general_manager/commit/7b5329af4b8f744c402e1606076ea9a9e02b906c))

- Tighten Excel cache assertions
  ([`5879591`](https://github.com/TimKleindick/general_manager/commit/587959110f537780a47bb027ee7a03fd54d1971c))


## v0.77.1 (2026-08-29)

### Bug Fixes

- Update semantic release compatibility
  ([`05129dd`](https://github.com/TimKleindick/general_manager/commit/05129dd76cc6634363bde9106ef9a1e9cd3c2b4a))


## v0.77.0 (2026-08-28)

### Bug Fixes

- Accept planned chat intent prefixes
  ([`3800a41`](https://github.com/TimKleindick/general_manager/commit/3800a41a71bacee75a868d91fb2031c0b5e375d7))

- Account planned synthesis failures
  ([`4380c1d`](https://github.com/TimKleindick/general_manager/commit/4380c1da1fcd46bf86ed8784be0637a488d313c2))

- Address planned chat review findings
  ([`19294ec`](https://github.com/TimKleindick/general_manager/commit/19294ec1187615b99ddbc2bb2c93c160b6fd35ad))

- Bound planned resolver passes
  ([`4d32176`](https://github.com/TimKleindick/general_manager/commit/4d32176a54e0337de6c62cb3503207c70c4e2b76))

- Cancel planned websocket turns on disconnect
  ([`64e1382`](https://github.com/TimKleindick/general_manager/commit/64e138239721164a013f903845521fda4942ac26))

- Harden planned chat audit diagnostics
  ([`61fb1a9`](https://github.com/TimKleindick/general_manager/commit/61fb1a99c65ce04a5f3216bf8c0fa04053aff44a))

- Harden planned chat evidence and routing
  ([`7824999`](https://github.com/TimKleindick/general_manager/commit/78249994872623c18cb0fce3c68601fa0b2b2f4a))

- Harden planned chat orchestration
  ([`ea072c8`](https://github.com/TimKleindick/general_manager/commit/ea072c8d8b2d665201c16bd40a615363f70313b3))

- Harden planned chat provider roles
  ([`1c14c4d`](https://github.com/TimKleindick/general_manager/commit/1c14c4d8050aa0760859e56a003f9a34dc12cb26))

- Harden planned chat scheduler boundaries
  ([`3267e38`](https://github.com/TimKleindick/general_manager/commit/3267e381e7db46b449521f9490af9e6c91b07534))

- Harden planned scheduler recovery
  ([`03af4e8`](https://github.com/TimKleindick/general_manager/commit/03af4e8802b0f462b89aafc56d4e3c36b76e3fd9))

- Isolate planned child evidence handoff
  ([`2e9f997`](https://github.com/TimKleindick/general_manager/commit/2e9f9970b76bddb6258cc05962f1810850a007bc))

- Isolate planned task evidence
  ([`61515c9`](https://github.com/TimKleindick/general_manager/commit/61515c97014c179812b65f3ad96d61de5c58691c))

- Narrow planned chat mutation guard
  ([`5564cb3`](https://github.com/TimKleindick/general_manager/commit/5564cb351418292aeed9e7a805caeae42c1bfc27))

- Preserve planned budget exhaustion
  ([`09eafa1`](https://github.com/TimKleindick/general_manager/commit/09eafa171df1ed16d616147086aecba9cb238bba))

- Preserve planned orchestration determinism
  ([`61ca65c`](https://github.com/TimKleindick/general_manager/commit/61ca65c344d45afb695266d246dfa202693dfc6d))

- Require callable dotted catalog sources
  ([`4091e39`](https://github.com/TimKleindick/general_manager/commit/4091e3918556c2abb98b4224a3b567638e671c0d))

- Retain incremental planned eval events
  ([`7673a18`](https://github.com/TimKleindick/general_manager/commit/7673a1870f50935e2b189daa6d2041b3b6901d12))

- Retain partial planned eval results
  ([`53fed00`](https://github.com/TimKleindick/general_manager/commit/53fed004b66e65397d11c07a4af2dc1f419a2451))

- Retain planned pass failure class
  ([`e7d15b9`](https://github.com/TimKleindick/general_manager/commit/e7d15b9c5c595dc2c4dcf2704255915a7f58b38e))

- Tighten planned chat task graph validation
  ([`1385a93`](https://github.com/TimKleindick/general_manager/commit/1385a939b3d69c5292079e0b502bebc755452cbb))

- Unify planned scheduler pass progress
  ([`ecf617b`](https://github.com/TimKleindick/general_manager/commit/ecf617be86163cdab93865385d10714e9805025e))

- Validate complete planned task graph
  ([`95b105f`](https://github.com/TimKleindick/general_manager/commit/95b105f46f4d499a9ca6aec4aa887d466c4984fe))

- Validate planned provider profiles
  ([`5868b89`](https://github.com/TimKleindick/general_manager/commit/5868b89e3f49500fc7b8d43a630dfe04edeb0ad5))

- Validate planned task record invariants
  ([`dc10079`](https://github.com/TimKleindick/general_manager/commit/dc10079061e4ea4b2eba06d0d78c2ffc3847a9e7))

### Documentation

- Add LLM chat setup guide
  ([`f14b27d`](https://github.com/TimKleindick/general_manager/commit/f14b27d00a1cc061a3c701fb368d555ad88c301c))

- Add SSE mutation confirmation example
  ([`308de6c`](https://github.com/TimKleindick/general_manager/commit/308de6cb46380676cc8f3f5f15206c7e81e84a40))

- Correct SSE confirmation example
  ([`cee3c0a`](https://github.com/TimKleindick/general_manager/commit/cee3c0a94d52d7150f9585f0505761bcfca12780))

- Document dev search lifecycle
  ([`e7f59e9`](https://github.com/TimKleindick/general_manager/commit/e7f59e923d0a22ce6680e31a794aefcc95dd25c6))

- Document planned chat orchestration
  ([`375d34d`](https://github.com/TimKleindick/general_manager/commit/375d34d018dc5416a03da4bb65e5dcf9536fbb16))

- Fix chat confirmation example
  ([`1141040`](https://github.com/TimKleindick/general_manager/commit/1141040c767713e562539369d122ec89ce48b1d5))

- Fix search API heading hierarchy
  ([`2ddf7d4`](https://github.com/TimKleindick/general_manager/commit/2ddf7d4b065a683ee3e8fc3310f42fb4ffb0e02a))

### Features

- Add bounded planned chat scheduler
  ([`6c08b57`](https://github.com/TimKleindick/general_manager/commit/6c08b5702489f84012678416344033220cee66e5))

- Add catalog-aware manager resolution
  ([`f64c40e`](https://github.com/TimKleindick/general_manager/commit/f64c40ef61e7b207bcd0c439c86ba64a3fefb6e4))

- Add planned chat evidence and budgets
  ([`2a5efea`](https://github.com/TimKleindick/general_manager/commit/2a5efea78cc4f0c17fda2c1604ab383cb9b7f379))

- Add planned chat provider profiles
  ([`195d778`](https://github.com/TimKleindick/general_manager/commit/195d778fd9d67ce1286dd10b2601f34fde469798))

- Add planned chat provider roles
  ([`1755ef4`](https://github.com/TimKleindick/general_manager/commit/1755ef43eeb81c8e4eba6f7fb5e7cb47129025d4))

- Integrate planned chat transports
  ([`579835b`](https://github.com/TimKleindick/general_manager/commit/579835b5018cc152d0c0a0c737613313c3687893))

- Validate planned chat task graphs
  ([`6f47e32`](https://github.com/TimKleindick/general_manager/commit/6f47e321c00f1f7da06e66b8886e9bb740c490a3))

### Testing

- Add planned chat orchestration evaluations
  ([`b659ae7`](https://github.com/TimKleindick/general_manager/commit/b659ae76c917ebbe392f877d1cc01c6ef6722381))

- Assert planned child public coverage
  ([`91d32db`](https://github.com/TimKleindick/general_manager/commit/91d32db94ba368cd7d203915c602cec16f91e57a))

- Bind planned coverage to done event
  ([`45c29ce`](https://github.com/TimKleindick/general_manager/commit/45c29ce574ab9d74b420664e8597edfc3f721eea))

- Bound planned deadline probe
  ([`f89afaf`](https://github.com/TimKleindick/general_manager/commit/f89afaf6873cae573f3d45982ebb2d4efa9a3a3a))

- Complete planned scheduler acceptance matrix
  ([`5f5de08`](https://github.com/TimKleindick/general_manager/commit/5f5de081956943b09c686841bfe3aa42c97988dd))

- Execute planned eval dataset cases
  ([`7c77ebf`](https://github.com/TimKleindick/general_manager/commit/7c77ebf8139913912aad9907b5b338d7751582fe))

- Harden planned scheduler acceptance matrix
  ([`8e2fdb3`](https://github.com/TimKleindick/general_manager/commit/8e2fdb3249b0c56565fc38077ed9d5dcf8fb68bf))

- Prove planned scheduler resource bounds
  ([`d8f1f4d`](https://github.com/TimKleindick/general_manager/commit/d8f1f4d6a0307f08f65f3a684d03d15912482c1f))

- Verify mutation planned eval contract
  ([`540a640`](https://github.com/TimKleindick/general_manager/commit/540a640f9119de088111ab404cd0fb920dd845fb))


## v0.76.0 (2026-08-23)

### Bug Fixes

- Enable dev search reindex outside debug
  ([`83574a6`](https://github.com/TimKleindick/general_manager/commit/83574a69d0614e53e660a4d9fba2f0318d590171))

- Require all dev search query terms
  ([`1ab017b`](https://github.com/TimKleindick/general_manager/commit/1ab017bd1f50e77a934cc7f861f341265973ae02))

### Documentation

- Align dev search reindex contract
  ([`9eba317`](https://github.com/TimKleindick/general_manager/commit/9eba31731768aff8ba34101152ade878afdb6680))

- Clarify dev search hydration condition
  ([`c168bf1`](https://github.com/TimKleindick/general_manager/commit/c168bf12d1987538801f3b537995ab9a41edf616))

- Correct dev search configuration example
  ([`fd0319b`](https://github.com/TimKleindick/general_manager/commit/fd0319b9399e7d8d7d8f999bad587cd5c967068a))

- Design dev search lazy hydration
  ([`9d70f1c`](https://github.com/TimKleindick/general_manager/commit/9d70f1c0a1f9fba89eaa834df2049833f334ab1f))

- Document GraphQL output types
  ([`ee56419`](https://github.com/TimKleindick/general_manager/commit/ee56419792e1e65c31a54ba38fc600072ddfd8ea))

- Plan dev search lifecycle implementation
  ([`7094037`](https://github.com/TimKleindick/general_manager/commit/7094037c294f6c41682199bda55e13445420d6fb))

### Features

- Lazily hydrate development search
  ([`b3c4e17`](https://github.com/TimKleindick/general_manager/commit/b3c4e17b1e1863573f95d27038fb86395e606c45))

### Testing

- Strengthen dev search hydration coverage
  ([`5f8d4c1`](https://github.com/TimKleindick/general_manager/commit/5f8d4c108e27fc4eb091a83474aa4fed261c6f5f))


## v0.75.1 (2026-08-21)

### Bug Fixes

- Update vulnerable dependencies
  ([`7e22518`](https://github.com/TimKleindick/general_manager/commit/7e225182a489e95cff40864ffaa8bc7bfbf7e574))


## v0.75.0 (2026-08-21)

### Bug Fixes

- Address GraphQL output type review findings
  ([`94aa767`](https://github.com/TimKleindick/general_manager/commit/94aa767a635812502913cb1e404d4705dd8c35e4))

- Harden GraphQL output annotation mapper
  ([`15ce934`](https://github.com/TimKleindick/general_manager/commit/15ce9343d004c3a39c4901b47fd359f7309fe7aa))

- Harden GraphQL output property integration
  ([`20c8c07`](https://github.com/TimKleindick/general_manager/commit/20c8c07e71715de2da5b5719aaa653123ae6b629))

- Harden GraphQL output test isolation
  ([`4cc65bf`](https://github.com/TimKleindick/general_manager/commit/4cc65bfa387efc0d2afa70056fc5f645f3b38a9c))

- Preserve legacy GraphQL property annotations
  ([`a84b202`](https://github.com/TimKleindick/general_manager/commit/a84b2026da8e63983c0682944c79be4e08d582c7))

- Refine GraphQL output type collision checks
  ([`23606e0`](https://github.com/TimKleindick/general_manager/commit/23606e0faf6672568fd39055c0bd3e4c32ab130c))

### Documentation

- Clarify bucket projection snapshots
  ([`b7dc09c`](https://github.com/TimKleindick/general_manager/commit/b7dc09c6651e1f726f8c9e182c8bafce57e5958c))

- Clarify GraphQL output annotation contract
  ([`eafdf70`](https://github.com/TimKleindick/general_manager/commit/eafdf70e4480349781376c0db46a2ae3a59c41a0))

- Document bucket projections and grouped relation unions
  ([`a2b2ddd`](https://github.com/TimKleindick/general_manager/commit/a2b2ddde18ec434f182e51dddfabba6036a92eff))

- Publish GraphQL output type API
  ([`e0e76f4`](https://github.com/TimKleindick/general_manager/commit/e0e76f430202cfded525da3914f596d1726478fa))

### Features

- Add GraphQL output value declarations
  ([`3b43f27`](https://github.com/TimKleindick/general_manager/commit/3b43f27f5fb940438095cfde6da68a6e6b83c7ab))

- Expose output types from GraphQL properties
  ([`e229618`](https://github.com/TimKleindick/general_manager/commit/e22961827818aa97f08185a899db8b838e48730a))

- Generate GraphQL output object types
  ([`101e166`](https://github.com/TimKleindick/general_manager/commit/101e1669180a89d043b5a8043c221c7628008daf))

- Map GraphQL output annotations
  ([`fc0ff73`](https://github.com/TimKleindick/general_manager/commit/fc0ff733b8aca1489327a40604a9cb551f098e89))

### Testing

- Cover GraphQL declaration inheritance
  ([`c01aeaf`](https://github.com/TimKleindick/general_manager/commit/c01aeaf089d95e2558625a63633d86e6b088daf9))

- Exercise GraphQL annotation routing
  ([`64ea29b`](https://github.com/TimKleindick/general_manager/commit/64ea29ba282cc3e0be79ad267c9acb9f7a800e54))

- Improve GraphQL output patch coverage
  ([`c29b048`](https://github.com/TimKleindick/general_manager/commit/c29b048d6d1bbf6b16eef8f8d8d1629a6db34335))

- Isolate GraphQL output coverage fixtures
  ([`36be371`](https://github.com/TimKleindick/general_manager/commit/36be371daa8c92d6962d2b848bdd9c3a8ed399a2))

- Isolate GraphQL output declaration snapshots
  ([`ee65da7`](https://github.com/TimKleindick/general_manager/commit/ee65da700101c9ec18d4d44ba3ff9f666c7529c9))

- Stabilize GraphQL hint fallback coverage
  ([`b8e48b9`](https://github.com/TimKleindick/general_manager/commit/b8e48b93f063899ace684fa29beeefcf1118970c))

- Verify GraphQL output registry isolation
  ([`4102e0b`](https://github.com/TimKleindick/general_manager/commit/4102e0b08f915754b8f2f1eb1a286532ba4c40ce))


## v0.74.0 (2026-08-18)

### Bug Fixes

- Address projected reads review feedback
  ([`c196787`](https://github.com/TimKleindick/general_manager/commit/c1967875c89fc21c454853e691fbcdc4fd462793))

- Harden database bucket native projections
  ([`a19fb56`](https://github.com/TimKleindick/general_manager/commit/a19fb561bc2d47d499609104d927999498e259bc))

- Preserve calculation projection semantics
  ([`130749d`](https://github.com/TimKleindick/general_manager/commit/130749d80d7d4b8b30f1bffb62ce3a348b78b601))

- Preserve request bucket source provenance
  ([`5b3afa3`](https://github.com/TimKleindick/general_manager/commit/5b3afa3edb60c733b0cda18a538c7a1252a925ed))

### Documentation

- Clarify projection tuple reuse
  ([`eadd987`](https://github.com/TimKleindick/general_manager/commit/eadd987740265c720ef54629e4c90f59c9b5c1ec))

- Plan bucket projected reads
  ([`830a29d`](https://github.com/TimKleindick/general_manager/commit/830a29d2ee4d3fb75cdac2f6ddb2d429cc758b17))

- Publish bucket projection API
  ([`b51e6e7`](https://github.com/TimKleindick/general_manager/commit/b51e6e7af2af57a83b3b32522f0988f2d54f19e0))

- Specify bucket projected reads
  ([`c524c44`](https://github.com/TimKleindick/general_manager/commit/c524c445ceb02c34233231213728be3ce37d1f51))

### Features

- Add portable bucket projections
  ([`570c63a`](https://github.com/TimKleindick/general_manager/commit/570c63aede342883fdd146a54b8f7f078824d7da))

- Cache bucket projections per run
  ([`7d7a327`](https://github.com/TimKleindick/general_manager/commit/7d7a327c07ac71b1415568a3b7ed9724110bdcf0))

- Optimize calculation bucket projections
  ([`fe303f0`](https://github.com/TimKleindick/general_manager/commit/fe303f0e6d05e0eca62615a5079c31a1b01b43f1))

- Optimize database bucket projections
  ([`32db932`](https://github.com/TimKleindick/general_manager/commit/32db932df608ea25cb809e1b51a0c0873f42381b))

- Optimize request bucket projections
  ([`9c3f9f0`](https://github.com/TimKleindick/general_manager/commit/9c3f9f042ae4dc559aa98c158daaf74bc9c63cca))

- Project grouped bucket values
  ([`a7b2483`](https://github.com/TimKleindick/general_manager/commit/a7b24837b524ef03d3ec07b9089e8e717c876bb5))

### Refactoring

- Split request payload materialization
  ([`487d390`](https://github.com/TimKleindick/general_manager/commit/487d3905f45b80829792d863cf5e77ae956f9b0f))

### Testing

- Cover calculation projection fallbacks
  ([`14d3881`](https://github.com/TimKleindick/general_manager/commit/14d38818b8b21cc0f3e99b85963c068fbf6be86b))

- Cover generic and secondary database projections
  ([`0e6c81b`](https://github.com/TimKleindick/general_manager/commit/0e6c81b5b618c95d03061513654f5ce44c643b8f))

- Cover request raw materialization stages
  ([`16294a5`](https://github.com/TimKleindick/general_manager/commit/16294a50cb0ca4c0984d2aa802d5b280e84816c1))

- Exercise historical native projection
  ([`eb44629`](https://github.com/TimKleindick/general_manager/commit/eb4462992565d9a1aa58bef6b0a1745203160069))

- Isolate projection fallback construction counts
  ([`5a91a6e`](https://github.com/TimKleindick/general_manager/commit/5a91a6e05f61fe092cb869ae9105a7fc2d0801a0))


## v0.73.2 (2026-08-18)

### Bug Fixes

- Normalize grouped relation unions
  ([`e8c51fa`](https://github.com/TimKleindick/general_manager/commit/e8c51fa8bda5a2fefb883b0a6f7aee9f79d055ff))

### Documentation

- Document async-safe subscription field permissions
  ([`6f931f2`](https://github.com/TimKleindick/general_manager/commit/6f931f2462f1020ff1bd8f43da5628813173a98a))


## v0.73.1 (2026-08-17)

### Bug Fixes

- Cover structured subscription field permissions
  ([`bd1667a`](https://github.com/TimKleindick/general_manager/commit/bd1667a83495e024d8546ab09742379bb17641c4))

- Make subscription field permissions async-safe
  ([`91a12fe`](https://github.com/TimKleindick/general_manager/commit/91a12fe6748be8fb910fa1733a659f8fa0a978d3))

### Documentation

- Address lifecycle review feedback
  ([`54e24cc`](https://github.com/TimKleindick/general_manager/commit/54e24ccb2501bc1ee18aa490dafc240fb03b2ab6))

- Document compound GraphQL sorting
  ([`0e41b6d`](https://github.com/TimKleindick/general_manager/commit/0e41b6d3614b6b6e2f832f9b710fafba8f9467cf))

- Document exact bucket subsets
  ([`0b495bc`](https://github.com/TimKleindick/general_manager/commit/0b495bc855dc27a919b0a6e98bbafdfa6a630157))

- Document recent public API changes
  ([`4ce678d`](https://github.com/TimKleindick/general_manager/commit/4ce678d5d12270cb3b1439a1ebe82b401d01c117))

- Document static permission decisions
  ([`7c9236d`](https://github.com/TimKleindick/general_manager/commit/7c9236d4b70875fc0b3fa271293f3f11e1891d1e))

- Explain async-safe subscription field permissions
  ([`b35576e`](https://github.com/TimKleindick/general_manager/commit/b35576e42a2c2ae3fb0b9d0978777b6a106440b5))


## v0.73.0 (2026-08-16)

### Bug Fixes

- Address GraphQL sorting review
  ([`072bafa`](https://github.com/TimKleindick/general_manager/commit/072bafa5e14e0cbbc61cd5efd89501967e077bca))

- Complete compound relation sorting
  ([`ba54366`](https://github.com/TimKleindick/general_manager/commit/ba54366c604d059c35d5626fa97e7b5d08f7a9d7))

- Type GraphQL compound sort inputs
  ([`ddb7b4d`](https://github.com/TimKleindick/general_manager/commit/ddb7b4d18e486e56811b2acb34af3ad7aa0d37c8))

### Documentation

- Add GraphQL preferred item ordering recipe
  ([`05a0fd8`](https://github.com/TimKleindick/general_manager/commit/05a0fd8092dd70295b4e73a62feae53a9af68e69))

- Design compound GraphQL sorting
  ([`98628d3`](https://github.com/TimKleindick/general_manager/commit/98628d36ee125431cb275149a944850b94dc09b1))

- Explain compound GraphQL sorting
  ([`d32b2ae`](https://github.com/TimKleindick/general_manager/commit/d32b2aecc607d14a6242f052e236fad78f4d1d73))

- Harden preferred item id example
  ([`50adade`](https://github.com/TimKleindick/general_manager/commit/50adade6f9b94f8c4cb6b89b70be4c76ddcc0b60))

- Include request-backed relation sorting
  ([`309e3be`](https://github.com/TimKleindick/general_manager/commit/309e3be49a3163b992d799bc96e83c94324a9096))

- Remove ignored sorting artifacts
  ([`514d3ee`](https://github.com/TimKleindick/general_manager/commit/514d3ee8e160545aa3c9bcc27bfd12f286ffdeae))

### Features

- Expose manager relation sort options
  ([`470bb57`](https://github.com/TimKleindick/general_manager/commit/470bb5797e1e39ceae209955de587a414816ae33))

- Normalize compound GraphQL sort keys
  ([`56b4f64`](https://github.com/TimKleindick/general_manager/commit/56b4f64be23db203f3c64cc47d45d64d605b9a5e))

- Sort in-memory buckets by relation paths
  ([`44c6304`](https://github.com/TimKleindick/general_manager/commit/44c6304d6a9706160bdddf93455f98ef35d8d01e))

### Testing

- Cover tuple GraphQL sort keys
  ([`bface82`](https://github.com/TimKleindick/general_manager/commit/bface822d916ba919e3378cb103c254e304e0e92))

- Distinguish GraphQL relation sort keys
  ([`da4e316`](https://github.com/TimKleindick/general_manager/commit/da4e316a8f91c88601b788df07d5997d9e0f7fb5))


## v0.72.0 (2026-08-16)

### Bug Fixes

- Filter calculation inputs before authorization
  ([`2991ed8`](https://github.com/TimKleindick/general_manager/commit/2991ed8563e35bf6cf4b9572d61d858c33c31cbc))

- Preserve calculation input authorization subset
  ([`3282342`](https://github.com/TimKleindick/general_manager/commit/328234287db35a68ff28e6fea2ae66ec1f93ec3a))

### Chores

- Remove SDD scratch report
  ([`727c879`](https://github.com/TimKleindick/general_manager/commit/727c879d8a2a2e8d808e8f4fa83270da713d0e55))

### Documentation

- Correct GraphQL filter ordering
  ([`9367210`](https://github.com/TimKleindick/general_manager/commit/936721010393f1ae294183986f2a88d8cbe71c0b))

- Design calculation filter authorization ordering
  ([`5cc5fa5`](https://github.com/TimKleindick/general_manager/commit/5cc5fa5ca30422932fb8ae99ebea20f4cfb80c31))

- Document calculation authorization filtering
  ([`c85b63f`](https://github.com/TimKleindick/general_manager/commit/c85b63f7f87db2984771dec53344ca7cfa51232f))

### Features

- Partition calculation list predicates
  ([`c6fe1a4`](https://github.com/TimKleindick/general_manager/commit/c6fe1a4758c408d88685d5728194c47d2a99507a))

### Refactoring

- Plan GraphQL list query parameters
  ([`778834c`](https://github.com/TimKleindick/general_manager/commit/778834c1e5ea7a960fb33cda28e1427b8d9235ac))

### Testing

- Address calculation filter review minors
  ([`cee59a7`](https://github.com/TimKleindick/general_manager/commit/cee59a7ba69ac6f94542d6ac6fe41159c800b381))

- Cover raw exclude validation ordering
  ([`1f9851a`](https://github.com/TimKleindick/general_manager/commit/1f9851ad6f06e5f7d568ad587ffbfc6303740968))

- Strengthen calculation filter pagination coverage
  ([`a24b2e6`](https://github.com/TimKleindick/general_manager/commit/a24b2e6e31b2b3367e1c0a63aeeab29f8117ced8))


## v0.71.0 (2026-08-16)

### Bug Fixes

- Combine calculation authorization subsets
  ([`1484a2d`](https://github.com/TimKleindick/general_manager/commit/1484a2d5ee1fb1933a20ec9e9cf69191feb172e5))

- Preserve calculation authorization subsets
  ([`6e4d136`](https://github.com/TimKleindick/general_manager/commit/6e4d1364c8f4192a258bf56177930c29b6722124))

- Restrict calculation bucket previews
  ([`43a12ee`](https://github.com/TimKleindick/general_manager/commit/43a12eedb697d133add8febfb54134519b8de5db))

### Features

- Add exact bucket instance subsets
  ([`26d3b5a`](https://github.com/TimKleindick/general_manager/commit/26d3b5a67e3dc6e592615cee31b2698c009d6a46))

### Testing

- Verify restricted calculation derivation
  ([`adb9b08`](https://github.com/TimKleindick/general_manager/commit/adb9b08b804e50ff07ef70efd6b2aae2c438b42c))


## v0.70.0 (2026-08-15)

### Bug Fixes

- Address static permission review feedback
  ([`3984332`](https://github.com/TimKleindick/general_manager/commit/398433232185c60adb8b541b6c2b2ceb20a53b05))

- Bridge static permission filter decisions
  ([`4a75e41`](https://github.com/TimKleindick/general_manager/commit/4a75e414566d1285e7b6daa4e13a1b67c4805d7e))

- Preserve compound exclude authorization
  ([`99dcbfb`](https://github.com/TimKleindick/general_manager/commit/99dcbfb0ef461e7229c6c99693c89bcc0273f300))

- Recognize empty permission constraints
  ([`3471b72`](https://github.com/TimKleindick/general_manager/commit/3471b724403c50482b6dde4091f772aec530d9db))

- Suppress static search authorization summaries
  ([`2beb765`](https://github.com/TimKleindick/general_manager/commit/2beb765a19409162f698c2ba25f1f39b6046832b))

### Documentation

- Clarify conditional permission gates
  ([`2a632e4`](https://github.com/TimKleindick/general_manager/commit/2a632e4314fd64e1611d82618e7a8541fcc4678f))

- Explain static read permission decisions
  ([`9eaab09`](https://github.com/TimKleindick/general_manager/commit/9eaab09552a6f34736a44c5039b6d8d451d1a75e))

### Features

- Add static permission filter decisions
  ([`6384665`](https://github.com/TimKleindick/general_manager/commit/63846654d462d973f3794954d358ca25899318b3))

- Compose static read permission plans
  ([`85816d9`](https://github.com/TimKleindick/general_manager/commit/85816d9a57cc1f8286082640328bf0cdb8a8e88d))

- Short-circuit static list permissions
  ([`e81931d`](https://github.com/TimKleindick/general_manager/commit/e81931d4ec8d6fe9b1127e9d0ee4cc9fa4eae762))

- Short-circuit static search permissions
  ([`6060223`](https://github.com/TimKleindick/general_manager/commit/60602232e4f4476e82593d5aa11c0ae8a4becadb))

### Testing

- Tighten permission guide coverage
  ([`422d0f1`](https://github.com/TimKleindick/general_manager/commit/422d0f14c9e865ba7e9edf05b40d4ae7b18afd37))


## v0.69.2 (2026-08-14)

### Bug Fixes

- Fence run-cache recency publications
  ([`21f5b40`](https://github.com/TimKleindick/general_manager/commit/21f5b406544762c7ccad12b1b5d3bf360f8efda1))

- Harden run-cache recency transitions
  ([`7f23988`](https://github.com/TimKleindick/general_manager/commit/7f2398883a52b6f5ff0a3d2c2b45dd7853dc4ede))

### Documentation

- Explain calibrated run-cache budgeting
  ([`1217ffa`](https://github.com/TimKleindick/general_manager/commit/1217ffa3684ce01b18581103b99182bc722119c4))

### Performance Improvements

- Bound run-cache calibration sizing
  ([`ee7413a`](https://github.com/TimKleindick/general_manager/commit/ee7413a839a6790e988995e9c8491c0297387058))

- Calibrate aggregate run-cache usage
  ([`40b036a`](https://github.com/TimKleindick/general_manager/commit/40b036a078383a5ed283389625cdf39d1e998e17))

- Defer run-cache recency until pressure
  ([`02401e1`](https://github.com/TimKleindick/general_manager/commit/02401e12d6197926dbabff391f85dfbd1283c237))

- Reduce calibrated run-cache overhead
  ([`91a7a1d`](https://github.com/TimKleindick/general_manager/commit/91a7a1ddce7db5fa3600c85ee39980e2fb57011a))

### Testing

- Harden aggregate cache budget coverage
  ([`9091f4c`](https://github.com/TimKleindick/general_manager/commit/9091f4c1cbec1c03b358cfa26db73f2fe2b70ae8))


## v0.69.1 (2026-08-13)

### Bug Fixes

- Clear run-cache attempt tokens when disabled
  ([`a82af2d`](https://github.com/TimKleindick/general_manager/commit/a82af2d64c8f09a39f403d53eef00c0261175e66))

- Harden run-cache size estimation
  ([`221244d`](https://github.com/TimKleindick/general_manager/commit/221244de57b29fabd594a792151fb7a7479fda38))

- Reject stale run-cache size estimates
  ([`5f89cdf`](https://github.com/TimKleindick/general_manager/commit/5f89cdfb7755261bc34cc47e742ffe9f50a524d3))

- Scope run-cache estimate invalidation by key
  ([`2af39a7`](https://github.com/TimKleindick/general_manager/commit/2af39a73f23e2bde6ae80ba42595b0427d9edb56))

- Stop projected cache-size cycles
  ([`0ddcacf`](https://github.com/TimKleindick/general_manager/commit/0ddcacf71ad6292035adc2193a49d501bb49b0fa))

- Synchronize batched run-cache recency
  ([`dcaa666`](https://github.com/TimKleindick/general_manager/commit/dcaa6665172526d607e2505eeeaff42f37f2646e))

- **cache**: Address run-context budget review
  ([`f4c050c`](https://github.com/TimKleindick/general_manager/commit/f4c050cf013327d0342eabf4f7c99b762ae75a9e))

### Documentation

- Explain batched run-cache recency
  ([`f819946`](https://github.com/TimKleindick/general_manager/commit/f819946e1e74f0b055edce31cab44edd9000cf09))

### Performance Improvements

- Accelerate scalar run-cache admission
  ([`7769d26`](https://github.com/TimKleindick/general_manager/commit/7769d262e0e151f1183a1af8d0d81aa82f9b0928))

- Batch capped run-cache recency updates
  ([`2f8cedd`](https://github.com/TimKleindick/general_manager/commit/2f8cedd90b91ee3c170e0a16897c8dc88c353f42))

- Benchmark capped run contexts
  ([`99a72b1`](https://github.com/TimKleindick/general_manager/commit/99a72b116296fb300e97945cdc253d243a021dcb))

- Reduce run-cache sizing overhead
  ([`f1a6b82`](https://github.com/TimKleindick/general_manager/commit/f1a6b82d288551ae847ad6643431fbb1adc2c898))

- Size run-cache entries outside coordinator lock
  ([`7e5393b`](https://github.com/TimKleindick/general_manager/commit/7e5393b426bc7862b37ed1813215817fc42a2a3d))

### Testing

- Distinguish stale cache estimator calls
  ([`41ad3a3`](https://github.com/TimKleindick/general_manager/commit/41ad3a3ce61d8a7d3f83a7024ebebaae01b40b9a))


## v0.69.0 (2026-08-12)

### Bug Fixes

- **cache**: Address lifecycle review feedback
  ([`6e34455`](https://github.com/TimKleindick/general_manager/commit/6e3445572d8f5c67d277146dcd3b402b199242f6))

- **cache**: Freeze data-change transaction identity
  ([`bbaae49`](https://github.com/TimKleindick/general_manager/commit/bbaae49dda73b656d56b29f5d31a0200168fe72a))

### Documentation

- **cache**: Correct cross-alias lifecycle registration
  ([`e35eca5`](https://github.com/TimKleindick/general_manager/commit/e35eca5b63ae15ecfaf67737a0d235c2dc0ce708))

- **cache**: Describe transaction lifecycle hooks
  ([`b0e1aa4`](https://github.com/TimKleindick/general_manager/commit/b0e1aa46fe0670b5587218de38dd8f54e43c6af7))

### Features

- **cache**: Emit data-change transaction lifecycle
  ([`4b92f97`](https://github.com/TimKleindick/general_manager/commit/4b92f97cd3712bf469bc1b0db28703e7243377b8))

- **cache**: Expose data-change transaction context
  ([`0c3512b`](https://github.com/TimKleindick/general_manager/commit/0c3512b949ed985c608efeb0f58669d598ccb32f))

- **observability**: Attribute mutation phase latency
  ([`9954649`](https://github.com/TimKleindick/general_manager/commit/9954649493161e69d473eed4dd2c5b92f0064816))

### Testing

- **cache**: Cover data-change lifecycle attribution
  ([`915e9e6`](https://github.com/TimKleindick/general_manager/commit/915e9e6b8f452b6a3c9fa45e648fb27c2449114b))


## v0.68.3 (2026-08-12)

### Bug Fixes

- Preserve empty grouped GraphQL pages
  ([`e436860`](https://github.com/TimKleindick/general_manager/commit/e436860ec001ac132183e5836ecc8e4a73d0fd1c))

### Documentation

- Design empty grouped pagination fix
  ([`74c69fc`](https://github.com/TimKleindick/general_manager/commit/74c69fc5bbb1797ce8d3e56170382beeaac405c8))

### Testing

- Cover empty grouped page size validation
  ([`79fef14`](https://github.com/TimKleindick/general_manager/commit/79fef14ca3c6f7ce37793512fd1e9c7f9903eca6))


## v0.68.2 (2026-08-12)

### Bug Fixes

- Propagate subscription permission failures
  ([`00b6ede`](https://github.com/TimKleindick/general_manager/commit/00b6edec7a421ba66842a227a2abb0a64ac84a25))

- Run subscription permissions off event loop
  ([`0054d45`](https://github.com/TimKleindick/general_manager/commit/0054d4541b5ec80bb8df05823745d140636abd98))

### Documentation

- Design async-safe subscription permissions
  ([`e0962e8`](https://github.com/TimKleindick/general_manager/commit/e0962e87da83ec7812ba539093a7806d773751a8))

### Testing

- Bound subscription permission wait
  ([`110f622`](https://github.com/TimKleindick/general_manager/commit/110f622cf7341cc3a0207bc7828e4c9556c5818d))

- Harden async subscription permission coverage
  ([`b23428a`](https://github.com/TimKleindick/general_manager/commit/b23428a56da4f627dd112b3808da74bca96dcd05))

- Reproduce async subscription permission failure
  ([`1c5cbee`](https://github.com/TimKleindick/general_manager/commit/1c5cbee3f570f0817041fa1b235679484f5f0404))


## v0.68.1 (2026-08-12)

### Bug Fixes

- Preserve grouped sort order when paginating
  ([`34c4716`](https://github.com/TimKleindick/general_manager/commit/34c471676a04321870b95665362487699c0de089))

- Sort graphql lists after grouping
  ([`9f8d286`](https://github.com/TimKleindick/general_manager/commit/9f8d286c510c12402f605c0f794f7332eaaaaae6))

### Documentation

- Fix graphql sort enum examples
  ([`2aadce0`](https://github.com/TimKleindick/general_manager/commit/2aadce09d3d3b8e2e42ca973cbb0921702af054f))

### Refactoring

- Extract graphql list sorting helper
  ([`90218d6`](https://github.com/TimKleindick/general_manager/commit/90218d678bb50a9197de72a05ab0e0e5683dffd9))


## v0.68.0 (2026-08-12)

### Bug Fixes

- Account prepopulated run-cache owners
  ([`93d94de`](https://github.com/TimKleindick/general_manager/commit/93d94de6788ecdbc1b590405e5b2efe63aaffc8a))

- Address run-context cache review
  ([`94213a7`](https://github.com/TimKleindick/general_manager/commit/94213a70b63b6f755a2dac8bd311084d788d25c9))

- Admit same-limit run-cache owners
  ([`f515196`](https://github.com/TimKleindick/general_manager/commit/f5151964d967df4501eac88833e833e1e33a3ac2))

- Enumerate native slot storage directly
  ([`ee956e8`](https://github.com/TimKleindick/general_manager/commit/ee956e868c9ba208a2161f86de67345cc0c3ffd6))

- Harden cache estimator metadata safety
  ([`d827dd3`](https://github.com/TimKleindick/general_manager/commit/d827dd3b574b8fe778fd19237dde3106c104c35f))

- Harden run-context cache budgeting
  ([`ef4057a`](https://github.com/TimKleindick/general_manager/commit/ef4057a173af23c50c1bd34bb216baf0c9baed59))

- Harden run-context size estimation
  ([`6da6fcc`](https://github.com/TimKleindick/general_manager/commit/6da6fcc0fc7a912a1dbf31831e6919eece1c90b5))

- Isolate hostile slot metadata
  ([`dcee0b6`](https://github.com/TimKleindick/general_manager/commit/dcee0b6f9d9e31c83dca8d98cfe8cd30ff10272f))

- Make private slot provenance unambiguous
  ([`0f9b9c5`](https://github.com/TimKleindick/general_manager/commit/0f9b9c522dc2b33eb86bdea1ebd38f25255fcd04))

- Preserve private slot descriptor provenance
  ([`12baf3e`](https://github.com/TimKleindick/general_manager/commit/12baf3ecbebb71b6188b2ec688e43c1410ec24bf))

- Preserve run-cache budget coordination
  ([`c01f1ae`](https://github.com/TimKleindick/general_manager/commit/c01f1ae4ed990c8cd2fcf62e563f8ff8bd3f857d))

### Documentation

- Clarify transaction callback scopes
  ([`1a55807`](https://github.com/TimKleindick/general_manager/commit/1a558077466ef9257f52bd5a47cb6763929ce71c))

- Correct run-cache mutation test plan
  ([`3bfbe80`](https://github.com/TimKleindick/general_manager/commit/3bfbe806819ec0f2f05c6eed55216be64453f98b))

- Design run-context cache memory budget
  ([`3c3a2c9`](https://github.com/TimKleindick/general_manager/commit/3c3a2c990aad733b79fa635c7cbbebcd9ed3ddaf))

- Document commit-safe websocket delivery
  ([`b77b866`](https://github.com/TimKleindick/general_manager/commit/b77b8664be3048f76c8e532f5f9ebde54d74d6d5))

- Explain run-context memory budget
  ([`b1eaf46`](https://github.com/TimKleindick/general_manager/commit/b1eaf46c17f7cbd1a860b0eb50902109cc29e022))

- Plan run-context cache memory budget
  ([`8d8de76`](https://github.com/TimKleindick/general_manager/commit/8d8de76dec1447e05707828ce0fe1ed47b7076cf))

### Features

- Account for run-cache hits and mutable indexes
  ([`c2d1de8`](https://github.com/TimKleindick/general_manager/commit/c2d1de80dafb1ab32d6efc16b154fdfae55a7131))

- Bound calculation run values
  ([`a366e68`](https://github.com/TimKleindick/general_manager/commit/a366e684a388c0486b35cf7b73d4dd4d2d97cb8f))

- Coordinate process-wide run-cache eviction
  ([`50f6687`](https://github.com/TimKleindick/general_manager/commit/50f66873344be0284dfbfb8b383144fdc10b67da))

- Estimate run-context cache memory
  ([`b3783b6`](https://github.com/TimKleindick/general_manager/commit/b3783b666715e8f6461e942e4b32ee3648464056))

### Testing

- Cover first lease release failures
  ([`d0236d0`](https://github.com/TimKleindick/general_manager/commit/d0236d000a3c623802ec8b5f5f835a9af764e602))

- Cover run-cache hit lifecycle failures
  ([`3a1b7f2`](https://github.com/TimKleindick/general_manager/commit/3a1b7f22ec6fe6b2e5f3f2f6307e0d6b62c3f734))


## v0.67.7 (2026-08-11)

### Bug Fixes

- Address websocket notification review feedback
  ([`bbd0911`](https://github.com/TimKleindick/general_manager/commit/bbd0911e25c8fcbb90c78d4bfbfaf7a4eeebf83d))

- Publish GraphQL changes after commit
  ([`2bc3325`](https://github.com/TimKleindick/general_manager/commit/2bc33254f3c0d8582811bc4435cacd54fbe55a9b))

- Publish remote invalidations after commit
  ([`ce7f825`](https://github.com/TimKleindick/general_manager/commit/ce7f825e3307e8072b1118f495e38f08374b3c2f))

### Documentation

- Address delete history review feedback
  ([`c5631da`](https://github.com/TimKleindick/general_manager/commit/c5631da615177bba55ad346a326a5b0b76982b59))

- Clarify class subscription refresh permissions
  ([`962d21d`](https://github.com/TimKleindick/general_manager/commit/962d21d20ad0185495064dcf29b8b8dd434788c1))

- Document hard-delete history reasons
  ([`dbcd473`](https://github.com/TimKleindick/general_manager/commit/dbcd473004cacaa3c88b76bb222cf9f9d8702dd7))

- Explain commit-safe websocket delivery
  ([`756bd01`](https://github.com/TimKleindick/general_manager/commit/756bd019f165e2591108b49b5ce55e66ab7557cc))

### Testing

- Cover commit-safe websocket notifications
  ([`7381655`](https://github.com/TimKleindick/general_manager/commit/738165574936aabbaeedbf4e739456577f24d98e))

- Cover remote invalidation instance capture
  ([`e7f810f`](https://github.com/TimKleindick/general_manager/commit/e7f810fa6bcf9b745ba1ab1475531b2fc1b3a599))

- Cover skipped GraphQL event scheduling
  ([`f3165ab`](https://github.com/TimKleindick/general_manager/commit/f3165ab72dc249bebdd7bcfe6f1fbf994d696042))


## v0.67.6 (2026-08-03)

### Bug Fixes

- Record hard-delete history reason
  ([`bcb62b0`](https://github.com/TimKleindick/general_manager/commit/bcb62b0c0f787d7e5f687b014833ca0b73a47882))


## v0.67.5 (2026-07-31)

### Bug Fixes

- Address dependency cache review feedback
  ([`e57b7c2`](https://github.com/TimKleindick/general_manager/commit/e57b7c26bab14aab389514cfe5268b70df35cd52))

- Align dependency capture mode
  ([`a5045b8`](https://github.com/TimKleindick/general_manager/commit/a5045b8de8db72ceef602d3c3e1960562b695a3b))

- Bound dependency invalidation registry reads
  ([`9bf3a6f`](https://github.com/TimKleindick/general_manager/commit/9bf3a6f4e5ef24969f0ac52a35cd4cf19e0d7945))

- Preserve dependency lock ownership
  ([`79a22c3`](https://github.com/TimKleindick/general_manager/commit/79a22c3e2ce585437d99d888b85a55cfad6024e8))

### Documentation

- Document safe GraphQL upload errors
  ([`de69c86`](https://github.com/TimKleindick/general_manager/commit/de69c86567d8db88119f17a88929a64fb7b1cec4))

- Explain bounded dependency invalidation
  ([`3c841dc`](https://github.com/TimKleindick/general_manager/commit/3c841dc844177222a93b5a674eebfd76f3f2e8f8))

- Use explicit GraphQL upload code allowlist
  ([`f25e245`](https://github.com/TimKleindick/general_manager/commit/f25e24594e2599aba460f2df0f074b44ba83e80f))

### Testing

- Cover stale shard legacy precedence
  ([`d874589`](https://github.com/TimKleindick/general_manager/commit/d874589830c872d9cfc8fd4da615b852db695e75))


## v0.67.4 (2026-07-30)

### Bug Fixes

- Expose safe GraphQL upload errors
  ([`bc6240d`](https://github.com/TimKleindick/general_manager/commit/bc6240d236380b30babb4aa0160ce58ea8036865))


## v0.67.3 (2026-07-30)

### Bug Fixes

- Repair readme build status badge
  ([`6286429`](https://github.com/TimKleindick/general_manager/commit/6286429b20ef872b988a6a53dd69917582d22e35))

### Testing

- Stabilize GraphQL listener synchronization
  ([`5a088c2`](https://github.com/TimKleindick/general_manager/commit/5a088c2944336e2e38cdc520562e2c4ee98fc528))


## v0.67.2 (2026-07-28)

### Bug Fixes

- Update vulnerable build dependencies
  ([`b7a3d58`](https://github.com/TimKleindick/general_manager/commit/b7a3d58a99511c1bd115138f9fb0c6c78dd38d97))


## v0.67.1 (2026-07-26)

### Bug Fixes

- Make devcontainer workspace path portable
  ([`1ac9ba2`](https://github.com/TimKleindick/general_manager/commit/1ac9ba255600ccb6fd4f8138d7933e14bea32ed8))

- Quote devcontainer requirements path
  ([`ebde95f`](https://github.com/TimKleindick/general_manager/commit/ebde95fb22770d8d3401544b0c0be24e2202718b))


## v0.67.0 (2026-07-26)

### Bug Fixes

- Address rule template review feedback
  ([`8926bbb`](https://github.com/TimKleindick/general_manager/commit/8926bbbecb07fa3615b3417bc22d687b96554ae7))

- Allow reentrant manager rule validation
  ([`146cd34`](https://github.com/TimKleindick/general_manager/commit/146cd343cfe64f047b7ca5677fceedfc9412b1f2))

- Roll back reentrant manager initialization
  ([`eb47e5f`](https://github.com/TimKleindick/general_manager/commit/eb47e5f60696eff14400e50a7e3fab4b9f2cc721))

- Validate cached late manager templates
  ([`e8a628b`](https://github.com/TimKleindick/general_manager/commit/e8a628b99cab602a2c23ba3379655dfc92d92943))

- Validate late manager rule templates
  ([`020e7d6`](https://github.com/TimKleindick/general_manager/commit/020e7d6ea307b7b1030a9bd266dca30196fbc7ff))

- Validate late managers before public use
  ([`0b36117`](https://github.com/TimKleindick/general_manager/commit/0b36117cd3cdbc4cac12e461dcf98ed9f92d54e8))

### Documentation

- Describe flexible rule message templates
  ([`f778556`](https://github.com/TimKleindick/general_manager/commit/f778556feec61b040acc9efbcc9f3ff298839b57))

- Document as-of historical context
  ([`a097c19`](https://github.com/TimKleindick/general_manager/commit/a097c191f40f6a2ac48c80623d634240039dc45c))

- Document GraphQL calculation input filters
  ([`b75406a`](https://github.com/TimKleindick/general_manager/commit/b75406a14121b4d20d333bc27a275ca2a237ab7b))

### Features

- Render dotted rule message placeholders
  ([`682bf32`](https://github.com/TimKleindick/general_manager/commit/682bf32ea234d48063c9c11ee62cd67f44ebd3eb))

- Soften custom rule message templates
  ([`7fdca8c`](https://github.com/TimKleindick/general_manager/commit/7fdca8cb5e08accae2ca5dcf56b52d89dfaf4082))

- Validate dotted rule message paths
  ([`c09c793`](https://github.com/TimKleindick/general_manager/commit/c09c7937dd4e5893e136cbe2dc4f8675ef5aaea2))

- Validate rule message templates at startup
  ([`b970fc8`](https://github.com/TimKleindick/general_manager/commit/b970fc8aa039cf7e4821cbe7b95e264141171e3b))

### Testing

- Cover rule message edge cases
  ([`b1544d2`](https://github.com/TimKleindick/general_manager/commit/b1544d262a0d0414e818d28ad0bba53ae5fe8a06))


## v0.66.0 (2026-07-21)

### Bug Fixes

- Align as-of interface behavior contract
  ([`7b1550a`](https://github.com/TimKleindick/general_manager/commit/7b1550a6757cf7531d520b5eac6d4d8af63ea6bb))

- Canonicalize historical cache identity
  ([`6edec26`](https://github.com/TimKleindick/general_manager/commit/6edec26c2c2173f25cc009fa21c23296441e409d))

- Close historical request read bypasses
  ([`db47d52`](https://github.com/TimKleindick/general_manager/commit/db47d527109187b9504fbcb2fa72403f23970118))

- Compare as-of dates by instant
  ([`2632e49`](https://github.com/TimKleindick/general_manager/commit/2632e49229a80b9d3e6ac6c2795ae9e0484cb299))

- Fail closed before ambient ORM cache reads
  ([`b3fde52`](https://github.com/TimKleindick/general_manager/commit/b3fde52072245352f508d62e7d0ea785b6870c68))

- Guard inherited interface mutations
  ([`e5d4611`](https://github.com/TimKleindick/general_manager/commit/e5d4611f508c24668c358ee26f051fc7f4539ee6))

- Guard overridden interface mutations
  ([`a55f9a5`](https://github.com/TimKleindick/general_manager/commit/a55f9a5ef229c984d70e8b5616476a6c1bd91207))

- Harden GraphQL as-of execution
  ([`5a9484b`](https://github.com/TimKleindick/general_manager/commit/5a9484ba29d76399581ad5b08eabcca1732c4953))

- Harden historical relation snapshots
  ([`3e59045`](https://github.com/TimKleindick/general_manager/commit/3e5904590de7947ebfdeeb297778557bf8ebb093))

- Honor GraphQL field inclusion in mutation preflight
  ([`e709c24`](https://github.com/TimKleindick/general_manager/commit/e709c24d14fad33af9f75632aac79792b33f179f))

- Isolate caches by as-of snapshot
  ([`04e61f3`](https://github.com/TimKleindick/general_manager/commit/04e61f330d4a039ac6f0981bd9c9ba8e48e87dde))

- Normalize historical capability errors
  ([`ea4af79`](https://github.com/TimKleindick/general_manager/commit/ea4af7987d8474b27ac9b8313ae5523a4d552de4))

- Preserve as-of manager lifecycle
  ([`729cbf7`](https://github.com/TimKleindick/general_manager/commit/729cbf70a059d169c21ff4a3121e441cdd90fd22))

- Preserve django database cursor guards
  ([`a1f2fd8`](https://github.com/TimKleindick/general_manager/commit/a1f2fd8e87b746e2451be399a8b1402b3da4e5bf))

- Preserve GraphQL mutation atomicity
  ([`d57213e`](https://github.com/TimKleindick/general_manager/commit/d57213e5ec1cd2466b3702f29ea7bfe3f7e979d2))

- Preserve GraphQL validation before mutation preflight
  ([`fb28278`](https://github.com/TimKleindick/general_manager/commit/fb28278ba4b2098806e21f2069a32fff8a519039))

- Preserve ORM read observability
  ([`ba8e9b1`](https://github.com/TimKleindick/general_manager/commit/ba8e9b166bfaef75029b5c5770385c643317484f))

- Require matching calculation snapshot context
  ([`c207415`](https://github.com/TimKleindick/general_manager/commit/c207415a946653d304927c6022b6a9e967f64869))

- Skip unresolved m2m history through models
  ([`770a7e9`](https://github.com/TimKleindick/general_manager/commit/770a7e9db1ad601be9b2c15fcd9587efc83b3620))

- Stabilize inherited mutation guards
  ([`ae17d03`](https://github.com/TimKleindick/general_manager/commit/ae17d03e54ede3e94cf0df8aaa14abaf4c5f44d5))

- Validate as-of pickle context
  ([`e5606ec`](https://github.com/TimKleindick/general_manager/commit/e5606ecde5ecbaf7903e12d89e51b164d3837598))

### Documentation

- Design as-of historical context
  ([`2e20299`](https://github.com/TimKleindick/general_manager/commit/2e2029964592d317b7a98f12156b753ba7f4c5a8))

- Document as-of context api
  ([`ce2e832`](https://github.com/TimKleindick/general_manager/commit/ce2e83298e8bab1bd91aec2d76c8ed937356ba32))

- Explain as-of historical queries
  ([`8c0cdb0`](https://github.com/TimKleindick/general_manager/commit/8c0cdb0d632b0baa28823462cd091337049e9f02))

- Plan as-of historical context
  ([`267c73b`](https://github.com/TimKleindick/general_manager/commit/267c73b539e970e7ed13b1eefb185e27639d8599))

- Remove internal as-of planning documents
  ([`cd0906b`](https://github.com/TimKleindick/general_manager/commit/cd0906b5b318b3a0720e16d748bceb9a42b57739))

### Features

- Add as-of execution context
  ([`c8bf236`](https://github.com/TimKleindick/general_manager/commit/c8bf236e921cb1cee6e69dd2805535c2081656c2))

- Add historical m2m tracking
  ([`8c72fa0`](https://github.com/TimKleindick/general_manager/commit/8c72fa05561dd1826465de8500ef6ca0a502c5d0))

- Bind managers to as-of snapshots
  ([`46c977c`](https://github.com/TimKleindick/general_manager/commit/46c977c4a94bf24253c18fe9c8a69141998b3502))

- Execute GraphQL queries as of a date
  ([`3871855`](https://github.com/TimKleindick/general_manager/commit/38718551cd5e1c79eb7fba0a06d4e7893642827b))

- Propagate as-of dates through orm reads
  ([`0bbc513`](https://github.com/TimKleindick/general_manager/commit/0bbc513cf5b883031781f9570cea9217027742f3))

- Propagate as-of through calculation queries
  ([`fe7d94b`](https://github.com/TimKleindick/general_manager/commit/fe7d94bcd7a84c7c82f29c2dd0c22f42c84fec4f))

- Register GraphQL as-of directive
  ([`8f95ff6`](https://github.com/TimKleindick/general_manager/commit/8f95ff605901411acaa701cf7097eb0b6430e88f))

- Reject mutations in as-of contexts
  ([`f7a7476`](https://github.com/TimKleindick/general_manager/commit/f7a74767d83b3ecc1e6cacdd09a7ac9caffbf1cd))

### Testing

- Expand as-of edge-case coverage
  ([`e4ecbf5`](https://github.com/TimKleindick/general_manager/commit/e4ecbf58f303fc2a4c15a34a21e6b88591ab04c5))

- Stabilize dependency warm-up re-execution
  ([`0892410`](https://github.com/TimKleindick/general_manager/commit/0892410b3e5e4659e6f3f903627d46feb10b02cf))


## v0.65.1 (2026-07-20)

### Bug Fixes

- Expose GraphQL manager input filters
  ([`bd5d2ff`](https://github.com/TimKleindick/general_manager/commit/bd5d2ff5d6542566aba81252a1a862b1d3a7b4a9))

### Documentation

- Add search invalidation cookbook
  ([`66e1058`](https://github.com/TimKleindick/general_manager/commit/66e105815bcdeef85cd315af774eab65a87fdcd3))

- Design GraphQL manager input filters
  ([`cd1b855`](https://github.com/TimKleindick/general_manager/commit/cd1b85526825fb424607fc34a16620fa26202e8e))

- Document GraphQL relation annotation compatibility
  ([`ac5795f`](https://github.com/TimKleindick/general_manager/commit/ac5795f28d6e23652f79a0e385e83a10f8fba908))

- Explain GraphQL calculation relation filters
  ([`8b726eb`](https://github.com/TimKleindick/general_manager/commit/8b726eb0729f596945cbc1d7d92e9138f50470f5))

- Explain related object factories
  ([`207ead3`](https://github.com/TimKleindick/general_manager/commit/207ead323aab2a0e9d17aec61a7812fde1f27341))

- Fix related factory import path
  ([`05d7da0`](https://github.com/TimKleindick/general_manager/commit/05d7da094fdb487ec84d817b1c4db8f9ae91a231))

- Link related factory guide
  ([`927ee14`](https://github.com/TimKleindick/general_manager/commit/927ee14ad828c4d449dac7ab4cb969f88f301a40))

- Make GraphQL relation example runnable
  ([`6358cba`](https://github.com/TimKleindick/general_manager/commit/6358cbaf8a4297a904217824d346a95a7c7d5415))

### Testing

- Cover GraphQL input relation precedence
  ([`a55b1c2`](https://github.com/TimKleindick/general_manager/commit/a55b1c2ed4cae4e8eddea217195fe069487b4de7))

- Remove README database support assertion
  ([`bafb331`](https://github.com/TimKleindick/general_manager/commit/bafb331cebb727ba03acd434509133db32efdabf))

- Reproduce GraphQL manager input filter
  ([`391876c`](https://github.com/TimKleindick/general_manager/commit/391876c151deb4cf90e2e9326f5a173e56b7876f))


## v0.65.0 (2026-07-18)

### Bug Fixes

- Defer search lifecycle dispatch until commit
  ([`7400688`](https://github.com/TimKleindick/general_manager/commit/7400688d0298fc89581118f38aa5c936e49f9414))

- Fence search reconciliation generations
  ([`8610800`](https://github.com/TimKleindick/general_manager/commit/86108005ca0255854259d38cee62fd493ed866ec))

- Keep transaction ownership context-local
  ([`dee3e2c`](https://github.com/TimKleindick/general_manager/commit/dee3e2c82e61a3926885bd305d0125fc97ca7aae))

- Linearize search migration ordering
  ([`ad67ea4`](https://github.com/TimKleindick/general_manager/commit/ad67ea4cab178271dd7d294f6b2f9903e8fbbe10))

- Preserve commit-safe ORM mutation behavior
  ([`b08483c`](https://github.com/TimKleindick/general_manager/commit/b08483c008a6ac73752ef91df2c26c12cf3bc966))

- Preserve search invalidation recovery
  ([`f8e0b84`](https://github.com/TimKleindick/general_manager/commit/f8e0b84c1131d19fbf5333402b8b1537fc2c819e))

- Preserve update invalidation fallback
  ([`b95c837`](https://github.com/TimKleindick/general_manager/commit/b95c83770a7570ded3487f2d3f09d4c3cf206bf0))

- Recover search invalidation failures
  ([`1cb0bfb`](https://github.com/TimKleindick/general_manager/commit/1cb0bfbd70271acc8e65c22b89fd30ec27a126f5))

- Wrap ORM data changes in commit-safe signals
  ([`964258d`](https://github.com/TimKleindick/general_manager/commit/964258d27613514ae1043b4af5426c7f677df484))

### Documentation

- Document related search invalidation
  ([`e16099f`](https://github.com/TimKleindick/general_manager/commit/e16099fe2ef3b57853fe353307c751dd3cf31e27))

### Features

- Add declarative search invalidation rules
  ([`f86dec2`](https://github.com/TimKleindick/general_manager/commit/f86dec224f2eeb6c0ab5b7b1c9d84de2c0169bc0))

- Add exact-index search batch tasks
  ([`9b78857`](https://github.com/TimKleindick/general_manager/commit/9b78857a632893a2574cacc7d97330c44deaa9de))

- Bridge many-to-many search invalidation
  ([`2430828`](https://github.com/TimKleindick/general_manager/commit/243082831cecec24182be9d2722e1972e7926f96))

- Dispatch bounded search invalidation batches
  ([`d92012d`](https://github.com/TimKleindick/general_manager/commit/d92012d4049b307b9c7af0b192e58e01090a7dd6))

- Resolve related search invalidation targets
  ([`13a75ff`](https://github.com/TimKleindick/general_manager/commit/13a75ff402244d10c5b34c3fb6b06d2035b64e89))

### Refactoring

- Reuse canonical manager import path
  ([`a2125a1`](https://github.com/TimKleindick/general_manager/commit/a2125a1aa9df41ba43fb12cdfcbce8b7c003eaf5))

### Testing

- Preserve configured secondary database aliases
  ([`54f452e`](https://github.com/TimKleindick/general_manager/commit/54f452e8009a85f48a30c8391ff5a56d3741b271))

- Scope sqlite upload transaction cases
  ([`ace6893`](https://github.com/TimKleindick/general_manager/commit/ace6893b589d8103dc3d336eaa053cf003ad27b0))


## v0.64.4 (2026-07-17)

### Bug Fixes

- Enforce pending confirmation uniqueness portably
  ([`1ffa84c`](https://github.com/TimKleindick/general_manager/commit/1ffa84cc00f53e36f54d8a031251ab3937d870e1))

- Harden test database cleanup
  ([`ad376d7`](https://github.com/TimKleindick/general_manager/commit/ad376d79f59a7b7e81a07ba99c19a0903ca6f94e))

- Synchronize pending confirmation resolution state
  ([`348032e`](https://github.com/TimKleindick/general_manager/commit/348032e2df808e2298610aa060581a453176c7fc))

### Continuous Integration

- Extract reusable database backend tests
  ([`b427a34`](https://github.com/TimKleindick/general_manager/commit/b427a34146f36e19e81a4106d194f01ce99630fd))

- Gate pull requests on database backends
  ([`87802a3`](https://github.com/TimKleindick/general_manager/commit/87802a30d3130c4540289ad988ec36c2ae4067a6))

- Test release database backend matrix
  ([`936d09a`](https://github.com/TimKleindick/general_manager/commit/936d09a1e8f78b1756e0cabfa29999a14eb61513))

### Documentation

- Declare tested database backend support
  ([`7b6e1db`](https://github.com/TimKleindick/general_manager/commit/7b6e1db81f9fcdcf56157ad4a9faa58ebe2db4e0))

- Design pull request database gates
  ([`d9af665`](https://github.com/TimKleindick/general_manager/commit/d9af665fdec865a67a2832f43a01df85fdfc1036))

- Design release database backend matrix
  ([`5e3d40f`](https://github.com/TimKleindick/general_manager/commit/5e3d40fe5e19e6cc1210c469f4a3af0ae71dafb2))

- Plan pull request database gates
  ([`e60f7ca`](https://github.com/TimKleindick/general_manager/commit/e60f7ca9e1d8be8a8c8cf75f99725e12de4584ac))

### Testing

- Cover pending confirmation migration upgrade
  ([`571f795`](https://github.com/TimKleindick/general_manager/commit/571f795b91d5a9cccf7cfca9ea45b075ae917659))

- Isolate configured secondary database
  ([`269a544`](https://github.com/TimKleindick/general_manager/commit/269a544922263aa6f5fc784b8f03af4fa2ae9aa9))

- Isolate sqlite-specific upload checks
  ([`cd86035`](https://github.com/TimKleindick/general_manager/commit/cd8603548f30b26e8ebdf49935579d0e24a1fa66))

- Make dynamic model teardown backend safe
  ([`d953bb0`](https://github.com/TimKleindick/general_manager/commit/d953bb03159ce5a2a9a2e1fc3d25862222942748))

- Order dynamic model teardown dependencies
  ([`533ad13`](https://github.com/TimKleindick/general_manager/commit/533ad13cf0a90a55c00b61809ec99b37a1cd12e5))

- Remove backend-specific test assumptions
  ([`4a9a81f`](https://github.com/TimKleindick/general_manager/commit/4a9a81f45a3a796a7eb9ddb10d758e5688c9d5a6))

- Restore dynamic history model registry
  ([`7a46a3c`](https://github.com/TimKleindick/general_manager/commit/7a46a3c5f09bf285392fc4ec1c21c8ce1164ab1d))

- Support selectable database backends
  ([`10e4414`](https://github.com/TimKleindick/general_manager/commit/10e44147669456e3e765f42801d5f89dc18a894f))

- Use backend-aware secondary database
  ([`5310e04`](https://github.com/TimKleindick/general_manager/commit/5310e04460e2434bee4381948934fa573dfedd8a))


## v0.64.3 (2026-07-17)

### Bug Fixes

- Preserve generated relation type hints
  ([`468588e`](https://github.com/TimKleindick/general_manager/commit/468588e116211652f49843510b71a30c9f39cc2b))

### Documentation

- Add pull request template
  ([`2545dc7`](https://github.com/TimKleindick/general_manager/commit/2545dc75dcc2a7e247e0704f05a74737aaa40a1f))

- Clarify release channel wording
  ([`4ba1d23`](https://github.com/TimKleindick/general_manager/commit/4ba1d2325b915e43bb34d3aa78067c252d79e02f))

- Document bulk notification API
  ([`22d430d`](https://github.com/TimKleindick/general_manager/commit/22d430dbcc96a7bf59bac555f7a515b38ed14b65))

- Refresh installation guidance
  ([`2a4c3b5`](https://github.com/TimKleindick/general_manager/commit/2a4c3b599627175c033455c58eafe9fbcfb8a7c2))

- Rewrite readme onboarding
  ([`69ea587`](https://github.com/TimKleindick/general_manager/commit/69ea5873fc7e2a4ca87d97987a0b24004cfb418d))

- Use non-mutating Ruff format check
  ([`fb6e949`](https://github.com/TimKleindick/general_manager/commit/fb6e949e08fdee408c7b605572c145983cb47297))


## v0.64.2 (2026-07-16)

### Bug Fixes

- Resolve generated GraphQL relation types
  ([`ea4bf10`](https://github.com/TimKleindick/general_manager/commit/ea4bf100bac9e675a8d5ab05ffd9b7141357c1bf))

- Resolve postponed GraphQL relation annotations
  ([`6e7f052`](https://github.com/TimKleindick/general_manager/commit/6e7f0521c16be8014bb6d145c9ea1edc7f4456d1))

- Support typing collection relation wrappers
  ([`3adf9a2`](https://github.com/TimKleindick/general_manager/commit/3adf9a20c08d6cae0e52ad39a53487efeb6b9298))

### Documentation

- Address API audit review feedback
  ([`24b9714`](https://github.com/TimKleindick/general_manager/commit/24b97141332256ae6c31baadc4c1eaf1fda1de2f))

- Cover seven-day public API changes
  ([`feffdba`](https://github.com/TimKleindick/general_manager/commit/feffdba65fdf6bdb232463aa7c2037c6a0399b9b))

- Fix existing model write example
  ([`5035d56`](https://github.com/TimKleindick/general_manager/commit/5035d56e3261d6c9bb4d026e659c739c15ee5796))

### Testing

- Cover postponed GraphQL relation parsing
  ([`cabe0bc`](https://github.com/TimKleindick/general_manager/commit/cabe0bceef8edcf099777a3ce4186ae177849107))


## v0.64.1 (2026-07-16)

### Bug Fixes

- Preserve GraphQL manager relation types
  ([`3f75888`](https://github.com/TimKleindick/general_manager/commit/3f7588867fc83c3f5ee47fe9cf061b06ebef56c2))

- Resolve named GraphQL relations consistently
  ([`76ba333`](https://github.com/TimKleindick/general_manager/commit/76ba33397a27a5f76c7cd434283950b974373d9e))


## v0.64.0 (2026-07-15)

### Bug Fixes

- Align search typing with runtime contracts
  ([`1afab72`](https://github.com/TimKleindick/general_manager/commit/1afab72d20f61901dc238f08c7f8c06159d7fc11))

- Align upload typing with Django contracts
  ([`4145652`](https://github.com/TimKleindick/general_manager/commit/4145652894d958ef396aac1375dff8f97ad683bf))

- Batch GraphQL subscription dispatch
  ([`db81131`](https://github.com/TimKleindick/general_manager/commit/db81131a901926fb9cbcda69274166c679f5300e))

- Clean up GraphQL subscription groups safely
  ([`f99ce8e`](https://github.com/TimKleindick/general_manager/commit/f99ce8ee749e5fc353ae39bd2182d61289f17e14))

- Harden notification batch cleanup
  ([`4c8f3df`](https://github.com/TimKleindick/general_manager/commit/4c8f3df201cdd4ae7a7fc55ebfdc565001c32249))

- Match Django command argument typing
  ([`926242d`](https://github.com/TimKleindick/general_manager/commit/926242d69d9c0416c5d183e5e0484a74092caf81))

- Preserve GraphQL bridge failure handling
  ([`c05efc3`](https://github.com/TimKleindick/general_manager/commit/c05efc3f123f93f79ec6e00ece5f5e765139d903))

- Secure GraphQL refresh lifecycle
  ([`98c5d8a`](https://github.com/TimKleindick/general_manager/commit/98c5d8a642bae672b9272079a38e8ef2065f9468))

### Continuous Integration

- Align typing dependencies with Django 5.2
  ([`78f9a17`](https://github.com/TimKleindick/general_manager/commit/78f9a1758baf8444c61991d551cd660bea13a355))

### Documentation

- Clarify notification transaction boundary
  ([`5fdcb5a`](https://github.com/TimKleindick/general_manager/commit/5fdcb5a0f5e964e9dfad430e5f543e2e2940256b))

- Design bulk notification batching
  ([`ee04086`](https://github.com/TimKleindick/general_manager/commit/ee04086b9402123acd5e66ee0bcbe66ff1342adc))

- Explain bulk notification refreshes
  ([`4715cc4`](https://github.com/TimKleindick/general_manager/commit/4715cc48125f77c4911d4ae36371c66d5e6a6866))

- Plan bulk notification batching
  ([`bb15010`](https://github.com/TimKleindick/general_manager/commit/bb15010c34dddcd250fe92f1835c9740f909e846))

### Features

- Add bulk notification batch context
  ([`00071a7`](https://github.com/TimKleindick/general_manager/commit/00071a794235ec32835ae27fe3117f9b44ef88de))

- Batch RemoteAPI refresh invalidation
  ([`41e9031`](https://github.com/TimKleindick/general_manager/commit/41e9031eb5e7a10958305481548654cda2ba9480))

- Deliver GraphQL batch refresh events
  ([`fbab341`](https://github.com/TimKleindick/general_manager/commit/fbab341c52412ad6bd0bd0f248d1cd1ebfe6187a))

### Testing

- Cover notification context propagation
  ([`028b1d3`](https://github.com/TimKleindick/general_manager/commit/028b1d36e024a4a7cdbc8192156373e4dae6a02c))

- Harden notification batch contract
  ([`990a927`](https://github.com/TimKleindick/general_manager/commit/990a927b6cb2d5d9eeb92512636be9b66df72416))


## v0.63.2 (2026-07-15)

### Bug Fixes

- Address release workflow review feedback
  ([`3618944`](https://github.com/TimKleindick/general_manager/commit/3618944a4a62f1e71d604345813c506cc9030418))

- Attach release preflight to branch
  ([`430bc5e`](https://github.com/TimKleindick/general_manager/commit/430bc5e58f1b778d17f4165a02752517bbbf5b17))

- Bind package smoke to required check
  ([`56d4267`](https://github.com/TimKleindick/general_manager/commit/56d42676d82e38c800ab5a8bdbd4db2ad514fa9a))

- Block conflicting releases before mutation
  ([`5982cb9`](https://github.com/TimKleindick/general_manager/commit/5982cb96d8f5e44bafbe0dbb2038b0f0dc4cd982))

- Enforce canonical distribution members
  ([`4ac5c2b`](https://github.com/TimKleindick/general_manager/commit/4ac5c2ba5a3ae983b8a085b60830e8446d8ac5d4))

- Gate publishing on validated artifacts
  ([`585110a`](https://github.com/TimKleindick/general_manager/commit/585110a479b74f78f406ea433bc95c0d66c33289))

- Harden distribution archive validation
  ([`1be3209`](https://github.com/TimKleindick/general_manager/commit/1be320947ec32ce3013caf6d61fee97dfc07d433))

- Harden release recovery
  ([`2dd3a3e`](https://github.com/TimKleindick/general_manager/commit/2dd3a3ec259715a88256f09a1bef0a4ba5f8b43b))

- Include chat eval datasets in distributions
  ([`4968ef5`](https://github.com/TimKleindick/general_manager/commit/4968ef5a5e706bdefa978003fa595930d64f3088))

- Isolate installed distribution smoke checks
  ([`f128cb9`](https://github.com/TimKleindick/general_manager/commit/f128cb99532940082690c9e090ec6542a7359525))

- Preserve required quality check name
  ([`3692f64`](https://github.com/TimKleindick/general_manager/commit/3692f64a5a44e4dc1112ec4af36e5cf0841d99a8))

- Recover partial release state
  ([`f2e8ecc`](https://github.com/TimKleindick/general_manager/commit/f2e8ecc6ee2324796057bbf4ed013c32bcfe5db3))

- Recover prestamped release tags
  ([`10d2038`](https://github.com/TimKleindick/general_manager/commit/10d2038303c20dae61b4e25a8512f36a643617b1))

- Trust recovered release provenance
  ([`953e0ce`](https://github.com/TimKleindick/general_manager/commit/953e0cedd7bce0fc8570e68fe5e3bbec04e32d61))

- Validate src-layout source distributions
  ([`365d82b`](https://github.com/TimKleindick/general_manager/commit/365d82b4f6573de56a11ac58a81616c1850d0e19))

### Continuous Integration

- Consolidate reusable quality gates
  ([`55d85de`](https://github.com/TimKleindick/general_manager/commit/55d85de92ef50634920c8b129e9c8457c5194208))

- Integrate distribution smoke gates
  ([`a27e9ac`](https://github.com/TimKleindick/general_manager/commit/a27e9acd5ac01129c2e9a784f2584c678ad5dfc0))

### Documentation

- Clarify pre-release PyPI checks
  ([`ade5e16`](https://github.com/TimKleindick/general_manager/commit/ade5e163c5907fec7ebacaf5cab9fa985073551e))

- Clarify release retry window
  ([`0884adc`](https://github.com/TimKleindick/general_manager/commit/0884adc72cf2b87fe6303d146581d30506090010))

- Describe valid release provenance
  ([`a7f93be`](https://github.com/TimKleindick/general_manager/commit/a7f93be41b12e37f01541ec82fce5c24cdf56bf8))

- Explain gated release recovery
  ([`54f843d`](https://github.com/TimKleindick/general_manager/commit/54f843d6f4110eab835527ea255f83c5771a0c0f))

### Testing

- Add distribution artifact validator
  ([`5e263d9`](https://github.com/TimKleindick/general_manager/commit/5e263d9a45549b577054d652e8a4c107d93ad725))

- Smoke test installed distributions
  ([`d275b45`](https://github.com/TimKleindick/general_manager/commit/d275b45950735f6397d3968389d688e431cb87df))

- Verify published artifact hashes
  ([`fa498c6`](https://github.com/TimKleindick/general_manager/commit/fa498c679841956f37248b147424bcd2fdfc3e0e))


## v0.63.1 (2026-07-15)

### Bug Fixes

- Make ORM mutations atomic
  ([`74969ba`](https://github.com/TimKleindick/general_manager/commit/74969ba4eb2935f12cebc637be1df30c4cf42b78))

- Preserve ORM mutation override compatibility
  ([`672f5ae`](https://github.com/TimKleindick/general_manager/commit/672f5ae70fdba2a4b70112a929333f554b41f772))

- Route ORM history to configured database
  ([`23f4ce1`](https://github.com/TimKleindick/general_manager/commit/23f4ce11d0c57d8db6e0348d4fae75de65431f11))

### Documentation

- Align ORM history docstrings
  ([`bb7fba6`](https://github.com/TimKleindick/general_manager/commit/bb7fba6ed9f9d425f2aa28d72b014c334208180b))

- Document atomic ORM mutations
  ([`80ab92a`](https://github.com/TimKleindick/general_manager/commit/80ab92ad7a2ff29972a82c0ee645b6f32e17c465))

- Explain database-aware ORM history
  ([`f98f97b`](https://github.com/TimKleindick/general_manager/commit/f98f97b73485c687937fc61db3508e38d69dfd2f))

### Testing

- Address ORM history review feedback
  ([`eaceb04`](https://github.com/TimKleindick/general_manager/commit/eaceb04fd193fb7d7c2b513f5d269f2f2d4e081f))

- Cover configured database m2m history
  ([`c08f594`](https://github.com/TimKleindick/general_manager/commit/c08f59468b63b31f7354c8628c202765ac5cbd58))

- Reproduce configured database history leak
  ([`5730335`](https://github.com/TimKleindick/general_manager/commit/573033581c5674e138368da69ce5991a9307484d))

- Reproduce non-atomic ORM mutations
  ([`0803942`](https://github.com/TimKleindick/general_manager/commit/080394246da596f3e98ed51bd84d8cfbcf1801bc))


## v0.63.0 (2026-07-14)

### Bug Fixes

- Harden GraphQL exception rendering
  ([`b1d1848`](https://github.com/TimKleindick/general_manager/commit/b1d18484a3959d79cc30fa170493c614dea04862))

- Sanitize internal GraphQL errors
  ([`29c31c2`](https://github.com/TimKleindick/general_manager/commit/29c31c26eba50959e7ef80b184222b206d826d73))

- Sanitize unexpected mutation exceptions
  ([`083a74e`](https://github.com/TimKleindick/general_manager/commit/083a74e087b6b430db2321c9585011ac1b92b24b))

### Documentation

- Align GraphQL mutation error contracts
  ([`09cf451`](https://github.com/TimKleindick/general_manager/commit/09cf4514a4e56481dbbf7c8435aec56a6c1bff2b))

- Clarify GraphQL permission error shape
  ([`69305c8`](https://github.com/TimKleindick/general_manager/commit/69305c8ef37c972637918aafcf968bf03633783e))

- Correct GraphQL mutation failure semantics
  ([`cfb04f9`](https://github.com/TimKleindick/general_manager/commit/cfb04f93ebf340726a6c4920dbc8d741a1af4f4a))

- Correct GraphQL overview error shape
  ([`6cc9ece`](https://github.com/TimKleindick/general_manager/commit/6cc9ece75cd7e9cb4156ab80975d2555655a1901))

- Document safe GraphQL error handling
  ([`b94ee98`](https://github.com/TimKleindick/general_manager/commit/b94ee984c64b616835264a37f964660a4e60b175))

- Refine GraphQL error migration example
  ([`80b0a3b`](https://github.com/TimKleindick/general_manager/commit/80b0a3bab08e8da18cefb4679abb2cf379231caa))

### Features

- Add explicit public GraphQL error contract
  ([`39680fd`](https://github.com/TimKleindick/general_manager/commit/39680fd366463e0d0607192b43cdf9fe1395ade3))

### Testing

- Cover GraphQL error type export list
  ([`8608d39`](https://github.com/TimKleindick/general_manager/commit/8608d39b74c57c1552e1d9e847e4d833823c69de))


## v0.62.3 (2026-07-14)

### Bug Fixes

- Make chat eval CLI settings-safe
  ([`5f29d85`](https://github.com/TimKleindick/general_manager/commit/5f29d85a21c3d7ef7305daab3e1203ac40352db1))

- Ship chat eval datasets
  ([`7c75f6f`](https://github.com/TimKleindick/general_manager/commit/7c75f6fe96178ea511ef8dad1ddf2f08e950b469))

### Continuous Integration

- Smoke-test built chat eval distribution
  ([`d7168a5`](https://github.com/TimKleindick/general_manager/commit/d7168a5e03863c6276b554221d009cc9971e48f0))

### Documentation

- Explain installed chat eval CLI settings
  ([`3bccaf4`](https://github.com/TimKleindick/general_manager/commit/3bccaf4e760b9d3b1ea30b43a927aaa41b3c6d9c))


## v0.62.2 (2026-07-13)

### Bug Fixes

- Preserve failed rule validation
  ([`7e95a1f`](https://github.com/TimKleindick/general_manager/commit/7e95a1facced49d93c53fb13298e455705e2a64a))

### Documentation

- Design rule validation fallback
  ([`51d68fe`](https://github.com/TimKleindick/general_manager/commit/51d68fee27c7f667e87c9741d93726acf87dde06))

### Testing

- Cover custom non-field rule errors
  ([`d7ade6c`](https://github.com/TimKleindick/general_manager/commit/d7ade6cc51b26a28885f1abd775ebc269a95ac09))

- Cover failed rule message fallback
  ([`0b641b6`](https://github.com/TimKleindick/general_manager/commit/0b641b6a62a3b1af791b8998e1cb47d05e83c01a))


## v0.62.1 (2026-07-11)

### Performance Improvements

- Add deterministic performance budget support
  ([`8f4950c`](https://github.com/TimKleindick/general_manager/commit/8f4950ce92986a7e0036f0e14e18a22f3fa26f1a))

- Clarify performance calibration guidance
  ([`06fa69e`](https://github.com/TimKleindick/general_manager/commit/06fa69e805559dda65f6f6163ad509061876b6b4))

- Cover calculation bucket hot paths
  ([`fc9dc4e`](https://github.com/TimKleindick/general_manager/commit/fc9dc4e11c24faf8a569ba7b945e7bdcc41a32b3))

- Cover database bucket terminal hot paths
  ([`9bf677e`](https://github.com/TimKleindick/general_manager/commit/9bf677ebd5a1caff7ccad609151e789a3d655cba))

- Cover group bucket hot paths
  ([`c784aeb`](https://github.com/TimKleindick/general_manager/commit/c784aeb253fabdc7d95cf9b2d9d22c85bc3f804b))

- Cover mixed run-cache invalidation
  ([`4b427ae`](https://github.com/TimKleindick/general_manager/commit/4b427ae678f3de6a4a5b21d0769440ba3a45fd74))

- Cover relation and history hot paths
  ([`d24e177`](https://github.com/TimKleindick/general_manager/commit/d24e177360b4bda0fafe411f2a63ded6f2be212b))

- Document performance regression workflow
  ([`1ebcd00`](https://github.com/TimKleindick/general_manager/commit/1ebcd00fc09ae76364d2eb8a3a5fa1911c8449b6))

- Gate group diagnostics by verbosity
  ([`f5135c4`](https://github.com/TimKleindick/general_manager/commit/f5135c47e88ab5324cccecb31b3f3a9b586927b9))

- Harden calculation performance fixtures
  ([`08381d4`](https://github.com/TimKleindick/general_manager/commit/08381d47ee0c98a7f14defbb95f1a3d3f8be5b75))

- Harden database performance fixture lifecycle
  ([`0b8c2ec`](https://github.com/TimKleindick/general_manager/commit/0b8c2ec4ac7e98e5de4e7038045b7f20684b2d1c))

- Harden manifest and fixture safeguards
  ([`dfd503b`](https://github.com/TimKleindick/general_manager/commit/dfd503b43bb5ed148d1989d473715b64f312e9e5))

- Harden performance measurement support
  ([`ff2ac96`](https://github.com/TimKleindick/general_manager/commit/ff2ac96615253c698428ef5ca5d89aa21fa41581))

- Harden performance workload isolation
  ([`450c3ca`](https://github.com/TimKleindick/general_manager/commit/450c3ca8a29cbb71b51aa7c3400c678bc22c6b87))

- Include historical plan construction in measurement
  ([`7c9ff1e`](https://github.com/TimKleindick/general_manager/commit/7c9ff1e4e87d30f8d9e5b8701bb128a9e380ba4f))

- Isolate database fixture primary keys
  ([`8105135`](https://github.com/TimKleindick/general_manager/commit/810513556cf089c1f5920692523c53fda5848f75))

- Isolate database performance fixtures
  ([`7a2ac64`](https://github.com/TimKleindick/general_manager/commit/7a2ac64995324df725f6fa3bbadf44e7a067ae57))

- Keep group workloads single-pass
  ([`704bbca`](https://github.com/TimKleindick/general_manager/commit/704bbca9d82012563582cd8c2fdca83adc3aee8a))

- Plan issue 337 benchmark coverage
  ([`8bf5f10`](https://github.com/TimKleindick/general_manager/commit/8bf5f104dce0694d99f980eeda6373abd70285c2))

- Remove ignored planning artifacts
  ([`5d970ee`](https://github.com/TimKleindick/general_manager/commit/5d970eed4f883e00fda76e5ef28abc67c0e0ebd0))

- Scope manifest node selection
  ([`8a07f99`](https://github.com/TimKleindick/general_manager/commit/8a07f99e1115eeba710988b0e1353e0b8995d7bd))

- Specify issue 337 benchmark coverage
  ([`ead5dec`](https://github.com/TimKleindick/general_manager/commit/ead5dec47ed668a9fcd4faa12c5d3f9da13da0a8))

- Validate complete performance budget manifest
  ([`9498914`](https://github.com/TimKleindick/general_manager/commit/949891471c2ef3d5bb78d3647218a9404315f2f7))

- Validate manifest after final teardown
  ([`1753145`](https://github.com/TimKleindick/general_manager/commit/1753145180e1fba3c360349d63668cfb780bc808))

- Verify mixed-cache value preservation
  ([`db9a804`](https://github.com/TimKleindick/general_manager/commit/db9a804f0a803a8077c8c3aba57faaab327e2d2d))


## v0.62.0 (2026-07-10)

### Bug Fixes

- Align file upload CI dependencies
  ([`f2b9a6e`](https://github.com/TimKleindick/general_manager/commit/f2b9a6ebef1374a8de2a7201a56d726d45fa1b32))

- Enforce adapter no-overwrite guarantees
  ([`8bfa850`](https://github.com/TimKleindick/general_manager/commit/8bfa850742f64c9415a6d847cf3d5d936b4c9c62))

- Enforce upload staging invariants
  ([`2e39e76`](https://github.com/TimKleindick/general_manager/commit/2e39e76569b15f22a2f98526809ad9cf0a7b1956))

- Fail closed for opaque upload storage
  ([`def8eb6`](https://github.com/TimKleindick/general_manager/commit/def8eb6313fad8c182306212fe12de6d87f5fb82))

- Harden file upload configuration contracts
  ([`9e41de7`](https://github.com/TimKleindick/general_manager/commit/9e41de7c3c8534afae50c922b32823fc56b44359))

- Harden GraphQL file upload lifecycle
  ([`bb20eae`](https://github.com/TimKleindick/general_manager/commit/bb20eae46e36e351e4ce7bd48efcb468f37efec8))

- Harden upload adapter contracts
  ([`8d416fe`](https://github.com/TimKleindick/general_manager/commit/8d416fe2a7310c9732300179082c777e64972429))

- Harden upload admission boundaries
  ([`a66431c`](https://github.com/TimKleindick/general_manager/commit/a66431c04782e92b77e8b18fd172996ecaaad50c))

- Harden upload checks and coverage
  ([`5904425`](https://github.com/TimKleindick/general_manager/commit/5904425543d54c5d1b95dd6a758afbbad8b283d8))

- Install image upload test dependencies
  ([`09e299a`](https://github.com/TimKleindick/general_manager/commit/09e299a5b70ffc4a14d22d8a05e080075579121f))

- Keep file filters input-compatible
  ([`f99f43c`](https://github.com/TimKleindick/general_manager/commit/f99f43cc7f0a51b3767cf173ead6d2085fef60b8))

- Make upload admission deterministic
  ([`c5d432c`](https://github.com/TimKleindick/general_manager/commit/c5d432cf70f92763e87265cb7ecee43d81b768be))

- Preserve upload intents after user deletion
  ([`8befda1`](https://github.com/TimKleindick/general_manager/commit/8befda1a011b83a3e180dc3fe10b5310977df7dd))

- Prevent upload route shadowing
  ([`be240d3`](https://github.com/TimKleindick/general_manager/commit/be240d30e15679d08e504d8c4913ec3d5e6c159f))

- Reject unsafe Unicode upload paths
  ([`89ba428`](https://github.com/TimKleindick/general_manager/commit/89ba4285c30e9da6b06937ec303d32f7c7093928))

- Support S3 bucket owner enforcement
  ([`3c953ec`](https://github.com/TimKleindick/general_manager/commit/3c953ece2a2aeff208031be9bd8254fa7504e7bb))

- Tolerate in-flight upload markers
  ([`79fc099`](https://github.com/TimKleindick/general_manager/commit/79fc099f73feeec7b35636573324ab0e02c2b4d0))

### Documentation

- Document GraphQL file uploads
  ([`85c42f1`](https://github.com/TimKleindick/general_manager/commit/85c42f1b4a22b33cb35686c1b78e33e1ee0b26d3))

### Features

- Add file upload configuration contracts
  ([`f360e86`](https://github.com/TimKleindick/general_manager/commit/f360e8627ac8addcd5c7d825bce1b002143b8e88))

- Add upload storage adapters
  ([`37222dd`](https://github.com/TimKleindick/general_manager/commit/37222dd1a0c112968437469b543ae3cfad84600f))

- Create GraphQL upload intents
  ([`7e1c4b0`](https://github.com/TimKleindick/general_manager/commit/7e1c4b0ab4e50b62d3300d268b3586de0dfaca96))

- Expose secure uploaded file downloads
  ([`84ffe9e`](https://github.com/TimKleindick/general_manager/commit/84ffe9e51839800b8c1057ca9a0ad3901fb32972))

- Finalize uploaded files after commit
  ([`9869050`](https://github.com/TimKleindick/general_manager/commit/986905046cb42b84aed181b20549e7d046887804))

- Generate typed GraphQL file fields
  ([`33780f3`](https://github.com/TimKleindick/general_manager/commit/33780f315c104b6dc59d4ac1c43d24f285ea7814))

- Persist file upload intents
  ([`507aa4a`](https://github.com/TimKleindick/general_manager/commit/507aa4ae15e96026f2ed2337cf89e85b866d6118))

- Preflight upload tokens before permissions
  ([`7b9f9fd`](https://github.com/TimKleindick/general_manager/commit/7b9f9fd0afd1bff6d706f5f2fe450eb267619e60))

- Reconcile and clean file uploads
  ([`d4fcf19`](https://github.com/TimKleindick/general_manager/commit/d4fcf194bd44398929c3918bd6e40f87cbfcc0f4))

- Stream proxy file uploads
  ([`633c785`](https://github.com/TimKleindick/general_manager/commit/633c78552171f0278a2e4ade78acaafd58b34e9e))


## Unreleased

### Features

- Add field-bound, single-use GraphQL uploads for Django `FileField` and
  `ImageField`, with proxy/local transfer, optional version-safe direct S3 PUT,
  durable post-commit finalization, private structured downloads, quotas,
  cleanup, checks, and metrics.

### Breaking Changes

- Replace the pre-release generated GraphQL `String` input/output for ORM file
  fields with `UploadToken` mutation inputs and nested `StoredFile`/
  `StoredImage` outputs when uploads are enabled. Existing database file names
  need no data migration, but clients must begin/transfer/consume uploads and
  update their selections.

### Documentation

- Document local and S3 upload setup, browser flows, security, reconciliation,
  troubleshooting, and the custom adapter API.

## v0.61.0 (2026-07-07)

### Features

- Expose structured graphql validation errors
  ([`d23ad37`](https://github.com/TimKleindick/general_manager/commit/d23ad37f1e456efa769e79960985b9a43beb473b))


## v0.60.6 (2026-07-06)

### Bug Fixes

- Avoid pc count unit alias
  ([`33ecccd`](https://github.com/TimKleindick/general_manager/commit/33ecccda4b24b502cdeae1bd996141df908b7866))

- Preserve count measurement units
  ([`af596c5`](https://github.com/TimKleindick/general_manager/commit/af596c54b9caeefc55f40251c23aed82e71feb3c))


## v0.60.5 (2026-07-03)

### Bug Fixes

- Bound path tracer class traversal
  ([`f616d33`](https://github.com/TimKleindick/general_manager/commit/f616d33d703b0e5c2720561b712f579c51d133d7))

- Filter connected path map destinations by class
  ([`97cf324`](https://github.com/TimKleindick/general_manager/commit/97cf324f6608ace2b95ed1f75834b0b37262cb66))

- Include inherited path map edges
  ([`643a071`](https://github.com/TimKleindick/general_manager/commit/643a071012ab589ac741f6bd2067d37e5cf524ac))

- Preserve lazy path map consumers
  ([`f7b04a4`](https://github.com/TimKleindick/general_manager/commit/f7b04a415cd5ce40f08812473b8caba5b9cd319b))

- Refresh lazy path map metadata
  ([`0bdecd5`](https://github.com/TimKleindick/general_manager/commit/0bdecd5f3bbbcd08b3ada4a5fb081d329d3f0062))

- Refresh path map metadata on reset
  ([`145d1ac`](https://github.com/TimKleindick/general_manager/commit/145d1acad9f01bc59994f75c056e5bf5240f5e23))

- Resolve path map pairs lazily
  ([`8197d6a`](https://github.com/TimKleindick/general_manager/commit/8197d6a4ed0a00889166efb6f65aabfd539f88b4))

### Documentation

- Clarify path map lookup results
  ([`5d8ae33`](https://github.com/TimKleindick/general_manager/commit/5d8ae33b0e24fb23bfda78bb07a94c0295edc26a))

- Describe lazy path map lookup
  ([`a759d8a`](https://github.com/TimKleindick/general_manager/commit/a759d8a28ecffd0896a5954738d82f55d84fb4df))

### Refactoring

- Extract path map graph edge discovery
  ([`913f21d`](https://github.com/TimKleindick/general_manager/commit/913f21da3f0eed81203b6e69625079a5ac4770f1))

### Testing

- Cover lazy path map lookup performance
  ([`8a6a9e9`](https://github.com/TimKleindick/general_manager/commit/8a6a9e9fac5e4ed9a49d03abcf7beb6261bddf57))

- Cover precomputed path tracers
  ([`8d995b3`](https://github.com/TimKleindick/general_manager/commit/8d995b3904fa1384288ada5584c0766c67807d2b))

- Cover repeated path tracer attributes
  ([`74a470f`](https://github.com/TimKleindick/general_manager/commit/74a470f2d8dbb0ab2b5070f56c5431958b0535e6))


## v0.60.4 (2026-07-02)

### Performance Improvements

- Cache measurement unit conversions
  ([`829e699`](https://github.com/TimKleindick/general_manager/commit/829e699bf6a9aea21cc22b640beef8031e6d7e11))


## v0.60.3 (2026-07-02)

### Bug Fixes

- Address measurement conversion review
  ([`60a1db0`](https://github.com/TimKleindick/general_manager/commit/60a1db02e73b76109d225be2b6753697e862ee20))

- Skip exact measurement unit conversions
  ([`8a4205e`](https://github.com/TimKleindick/general_manager/commit/8a4205e6a6465fa7a006c5743bf7923bdd4f91fc))

### Testing

- Cover measurement currency fallback
  ([`286904e`](https://github.com/TimKleindick/general_manager/commit/286904ef58ede82f507c7b2c36b6562064fc8ef7))


## v0.60.2 (2026-07-02)

### Bug Fixes

- Address dependency cache review feedback
  ([`398b7f0`](https://github.com/TimKleindick/general_manager/commit/398b7f0c23522549a9bc089e28b9cbf41e6b50b4))

- Handle dependency cache replay regressions
  ([`1c70bb8`](https://github.com/TimKleindick/general_manager/commit/1c70bb8a049c461a1cf0e1c2eed33555e0ac8c45))

### Performance Improvements

- Reduce dependency-cache framework overhead
  ([`d69be5f`](https://github.com/TimKleindick/general_manager/commit/d69be5fa0530bca8941ea407033862d0060a0ca2))

### Testing

- Cover dependency cache prefetch helpers
  ([`0c1c3d9`](https://github.com/TimKleindick/general_manager/commit/0c1c3d9c67f98c427dbd8661c0d7d2f44749700f))


## v0.60.1 (2026-07-01)

### Performance Improvements

- Improve cold-cache revenue calculation
  ([`d378bb4`](https://github.com/TimKleindick/general_manager/commit/d378bb43d6c072fcfe9239783447e166580e8125))

- Reduce cold-cache framework overhead
  ([`56b2e93`](https://github.com/TimKleindick/general_manager/commit/56b2e93fc28bd3cd15f308c298721864239064df))


## v0.60.0 (2026-06-30)

### Bug Fixes

- Accept arbitrary measurement field iterables
  ([`5d22f54`](https://github.com/TimKleindick/general_manager/commit/5d22f54cadf559743a5344406c8aeccd1e76c810))

- Expand measurements before pandas import
  ([`ccc4b05`](https://github.com/TimKleindick/general_manager/commit/ccc4b0598dbcd4cd7542bea7544b932892e65186))

- Handle dataframe null sentinels
  ([`200deda`](https://github.com/TimKleindick/general_manager/commit/200deda4ebae3a39cc043ccb64b64bcd9d72242d))

- Keep dataframe protocol internal
  ([`e3d7b7b`](https://github.com/TimKleindick/general_manager/commit/e3d7b7bacfa08368e58ca9f632f354037c684411))

- Validate dataframe measurement collapse inputs
  ([`89272ad`](https://github.com/TimKleindick/general_manager/commit/89272ad96e1e20238c9603ef72bffe985ba5ffa4))

### Documentation

- Document dataframe measurement helpers
  ([`9610e37`](https://github.com/TimKleindick/general_manager/commit/9610e376d36e922139cc49153cb40e4bd1782074))

### Features

- Add optional pandas dataframe wrappers
  ([`f5818f2`](https://github.com/TimKleindick/general_manager/commit/f5818f2558e60b24f7625070726835a54cf35427))

- Collapse dataframe measurement columns
  ([`23efc46`](https://github.com/TimKleindick/general_manager/commit/23efc46227ea18dbb2274fd70d3b8651741b3937))

- Expand measurements for dataframe rows
  ([`323d3dc`](https://github.com/TimKleindick/general_manager/commit/323d3dc5525341c46fba4e0ee289cdf852fa9dc1))

- Expose dataframe measurement helpers
  ([`085d39e`](https://github.com/TimKleindick/general_manager/commit/085d39ed1209ae285e09a1957baaeb641cc69051))

### Testing

- Cover dataframe measurement nan expansion
  ([`50bfe42`](https://github.com/TimKleindick/general_manager/commit/50bfe423c14dd023c1448cfaf9be0ca8a00840e6))

- Type dataframe measurement fixtures
  ([`eef57a5`](https://github.com/TimKleindick/general_manager/commit/eef57a523406625bc31c33d7d7520e6981e09b45))


## v0.59.3 (2026-06-30)

### Bug Fixes

- Address performance review feedback
  ([`9f70406`](https://github.com/TimKleindick/general_manager/commit/9f704064af8773f21e6fc446d5e528ce1c309fd6))

### Performance Improvements

- Cache interface input parsing metadata
  ([`56cfae5`](https://github.com/TimKleindick/general_manager/commit/56cfae599c7f4cdf0c49e766d27044e97de1c66f))

- Cache measurement offset unit checks
  ([`d49bd27`](https://github.com/TimKleindick/general_manager/commit/d49bd27b7eba95237bc2ff2233b9cd373e947836))

- Fast path initialized manager descriptors
  ([`33a13b8`](https://github.com/TimKleindick/general_manager/commit/33a13b822545e74b32874c7cdbaae0c8d88865ab))

- Fast path primitive dependency serialization
  ([`aaad867`](https://github.com/TimKleindick/general_manager/commit/aaad86719f7c3b406fb9722241d8cd78650ba7ff))

- Reuse trusted orm managers within calculation runs
  ([`8df5530`](https://github.com/TimKleindick/general_manager/commit/8df5530bc6cf9645718651ac859012c8e47b4117))

- Skip dependency serialization without active tracking
  ([`93f2386`](https://github.com/TimKleindick/general_manager/commit/93f2386f8b3464ffee3e2e568bd42beb71a6be5c))

- Skip disabled debug observability work
  ([`912414a`](https://github.com/TimKleindick/general_manager/commit/912414a69a19e1e3c2694491e11b6d372a0c877c))


## v0.59.2 (2026-06-29)

### Bug Fixes

- Reuse existing related factory rows
  ([`98561a8`](https://github.com/TimKleindick/general_manager/commit/98561a841fa77bf5e2850b8a84a8528db76652a1))


## v0.59.1 (2026-06-29)

### Bug Fixes

- Bump django for security advisories
  ([`a6fe6d8`](https://github.com/TimKleindick/general_manager/commit/a6fe6d8a9711215ba82487d927968d64c8faaf92))


## v0.59.0 (2026-06-28)

### Features

- Add non-mutating payload m2m split
  ([`7c56e6b`](https://github.com/TimKleindick/general_manager/commit/7c56e6bbb68c8a80a468db422645fc1a55aa916b))

### Testing

- Raise orm mutation coverage
  ([`aaaf6d0`](https://github.com/TimKleindick/general_manager/commit/aaaf6d0ed27ffc2017da460e743fd7774d506bf7))


## v0.58.0 (2026-06-28)

### Bug Fixes

- Keep search sort nulls last
  ([`9f7a715`](https://github.com/TimKleindick/general_manager/commit/9f7a7158569f5ea13b3899502d05cbc29e960a85))

### Features

- Add bounded GraphQL search totals
  ([`de82413`](https://github.com/TimKleindick/general_manager/commit/de82413f904f7889e9f19b3ede6de3fa418d00f1))

### Testing

- Raise graphql search coverage
  ([`9248f93`](https://github.com/TimKleindick/general_manager/commit/9248f9392a3aa207da29b765af7bfc81f447bf26))


## v0.57.4 (2026-06-28)

### Bug Fixes

- Bound calculation bucket string preview
  ([`328528d`](https://github.com/TimKleindick/general_manager/commit/328528d7be790c5681f5bcfcc924454b84ab5ac0))

- Preserve calculation preview dependencies
  ([`7dfd3ec`](https://github.com/TimKleindick/general_manager/commit/7dfd3ec046472ab23162ea125426ebee24a42879))

### Testing

- Cover readonly scalar row validation
  ([`aeee5e7`](https://github.com/TimKleindick/general_manager/commit/aeee5e7b1c0c1cf724cddd5f2c8deb4e3b565cbe))

- Raise calculation bucket coverage
  ([`1589fd5`](https://github.com/TimKleindick/general_manager/commit/1589fd5c1fb464cce6955bb7ecb36a550ac9902b))


## v0.57.3 (2026-06-28)

### Bug Fixes

- Skip m2m assignment for auto factory build
  ([`b6fc58b`](https://github.com/TimKleindick/general_manager/commit/b6fc58bcde9b4709db114d827991d75151b885e8))

### Testing

- Cover autofactory build list m2m skip
  ([`15c6b61`](https://github.com/TimKleindick/general_manager/commit/15c6b610b65031e3699306c905ad345ec529f0fc))

- Raise autofactory coverage
  ([`c6fc58e`](https://github.com/TimKleindick/general_manager/commit/c6fc58ece5f32c51d609a67f21deebc41eeb7b1b))


## v0.57.2 (2026-06-28)

### Bug Fixes

- Validate graphql search pagination
  ([`f358064`](https://github.com/TimKleindick/general_manager/commit/f358064d853881e36d718d720a743c634fb97762))


## v0.57.1 (2026-06-28)

### Bug Fixes

- Validate tuple mutation return length
  ([`c3aac7b`](https://github.com/TimKleindick/general_manager/commit/c3aac7b44d7d43a8a3632f27112e27a8e3435627))


## v0.57.0 (2026-06-27)

### Bug Fixes

- Add chat eval yaml dependency
  ([`c5652f4`](https://github.com/TimKleindick/general_manager/commit/c5652f48fe5649473fc3914e9e0804b4ace6c09c))

- Align chat grounding recovery across transports
  ([`ed0dabd`](https://github.com/TimKleindick/general_manager/commit/ed0dabd5a25631779fae85aae8038cdd1c6bd691))

- Align chat provider adapters
  ([`31e37a9`](https://github.com/TimKleindick/general_manager/commit/31e37a9b42c2c7a93d4d56fd1f1c38f6db29974d))

- Align eval query recovery with path results
  ([`36ca696`](https://github.com/TimKleindick/general_manager/commit/36ca6967981babad225dad349402d71387690e6e))

- Allow chat confirmation id reuse
  ([`09c0425`](https://github.com/TimKleindick/general_manager/commit/09c0425e04cc7f5ddb16f183bc996f5e68229720))

- Assemble streamed provider tool calls
  ([`b777b8a`](https://github.com/TimKleindick/general_manager/commit/b777b8ae9081a2b0ede86f9094a8e81c0495c1e2))

- Audit websocket persistence failures
  ([`06ecb36`](https://github.com/TimKleindick/general_manager/commit/06ecb364af55a7ebbd8600524172bb868d382e73))

- Avoid double counting chat requests
  ([`a29b5bf`](https://github.com/TimKleindick/general_manager/commit/a29b5bfb08d15010b9e8faaa0c14200d517fad43))

- Avoid false path contradiction failures
  ([`b28c231`](https://github.com/TimKleindick/general_manager/commit/b28c231a57f61658cafc29dc073d46f8b28b2273))

- Claim chat confirmations atomically
  ([`b68d341`](https://github.com/TimKleindick/general_manager/commit/b68d341411d6173999c36f94417dd66399b09a19))

- Enforce chat token limits at admission
  ([`ffa20b0`](https://github.com/TimKleindick/general_manager/commit/ffa20b0e99dfa183a266f3f191a37dbb9c9a7a03))

- Harden chat confirmation recovery
  ([`4ff5c37`](https://github.com/TimKleindick/general_manager/commit/4ff5c37095c7b20866fc70dcd346d1d21dc29270))

- Harden chat eval readiness loop
  ([`22151fe`](https://github.com/TimKleindick/general_manager/commit/22151feab71b20939eaa4260f7513a4b17b889be))

- Harden chat tool runtime
  ([`663260a`](https://github.com/TimKleindick/general_manager/commit/663260ad9dbb217183348945be360c0d465c0d9c))

- Keep catch-all chat errors generic
  ([`a56db90`](https://github.com/TimKleindick/general_manager/commit/a56db90db61562a0cb8ade16527580128bb62ff4))

- Keep chat transports async safe
  ([`3a73be4`](https://github.com/TimKleindick/general_manager/commit/3a73be481e9b6046bc18f0579c1e6b76e585575e))

- Keep ollama import optional for typing
  ([`7b750ca`](https://github.com/TimKleindick/general_manager/commit/7b750ca873b5ab1f09745ae00b6c33981bfcc6a5))

- Keep path contradiction checks sentence local
  ([`297d304`](https://github.com/TimKleindick/general_manager/commit/297d3046d160dfdf2c2dea1694c9d99ca963779a))

- Let empty path block query recovery
  ([`5c67657`](https://github.com/TimKleindick/general_manager/commit/5c676571cf95e7e1e348406b918580fa19f588f5))

- Make chat sse execution lazy
  ([`4bab0d7`](https://github.com/TimKleindick/general_manager/commit/4bab0d752be2a8a7faa9a8efb2027f123d70be9e))

- Preserve anthropic stream input usage
  ([`b391ea4`](https://github.com/TimKleindick/general_manager/commit/b391ea49956eed21d6b4b335c18b7c2858ade549))

- Preserve chat routing state
  ([`85840f9`](https://github.com/TimKleindick/general_manager/commit/85840f9ae2762997874a367863ca3c3e09b91486))

- Preserve graphql-shaped chat filters
  ([`8a023ee`](https://github.com/TimKleindick/general_manager/commit/8a023eed4d7857c6397722b9b2f5a3975ffcef82))

- Recover incomplete chat grounding turns
  ([`d48b952`](https://github.com/TimKleindick/general_manager/commit/d48b952bbe3a3e09cdacf605cfc802ae751822b4))

- Recover missing chat tool calls in eval harness
  ([`e326488`](https://github.com/TimKleindick/general_manager/commit/e326488b9d8748b72cbb6d75b3787e7f1b7b31d8))

- Reject non-object websocket chat payloads
  ([`7643946`](https://github.com/TimKleindick/general_manager/commit/7643946c45dfac9895800a7f155507aa8e25afb8))

- Reject object values in scalar chat filters
  ([`e7a8e3b`](https://github.com/TimKleindick/general_manager/commit/e7a8e3bc19f9a38c35aae117791e9e64fbc9f5da))

- Reject scalar chat filter mappings
  ([`c9e0905`](https://github.com/TimKleindick/general_manager/commit/c9e0905723ea8e7e43c6a88fed1e5bec2856cf3b))

- Require explicit chat manager exposure
  ([`2c15fe6`](https://github.com/TimKleindick/general_manager/commit/2c15fe6f531808f2189f03e4ca6a3fe3f2fac448))

- Require query after successful path discovery
  ([`0a2da25`](https://github.com/TimKleindick/general_manager/commit/0a2da250aa165af42c6b0c33e24c61bbace59810))

- Require successful path before query recovery
  ([`aa73112`](https://github.com/TimKleindick/general_manager/commit/aa73112e8fb6b00bc4eb417e2f1e0f8503945d04))

- Resolve chat rebase regressions
  ([`abd38ba`](https://github.com/TimKleindick/general_manager/commit/abd38ba73877db8d2797470b16170873599cec53))

- Return public chat error events
  ([`01703bb`](https://github.com/TimKleindick/general_manager/commit/01703bbc43d30bd6054e8dac8376b50e178f4b99))

- Return public errors from chat confirmation
  ([`6f05002`](https://github.com/TimKleindick/general_manager/commit/6f050024fa620d02bc0c43b21b917e0ba99403e5))

- Satisfy strict chat typing
  ([`5a5f3d1`](https://github.com/TimKleindick/general_manager/commit/5a5f3d1fee822bbe203aa9a21a5c183974c85a10))

- Strengthen chat prompt tool grounding
  ([`446da06`](https://github.com/TimKleindick/general_manager/commit/446da06e1a8e81fa134291c9d3ba3713e6b91b29))

- Tighten chat eval contracts
  ([`24417e1`](https://github.com/TimKleindick/general_manager/commit/24417e12c0ec896b27a4236325e7c1798b2d1f7c))

- Validate chat mutation tool input
  ([`4414848`](https://github.com/TimKleindick/general_manager/commit/44148480b82a1ea024e2de03751639dbbb22f4e3))

- Validate chat query tool input
  ([`0c0ea28`](https://github.com/TimKleindick/general_manager/commit/0c0ea2875c7f823f5fbe465af2ca7bf6ee55228b))

- Validate nested chat query filters
  ([`dee4cc5`](https://github.com/TimKleindick/general_manager/commit/dee4cc5d4a84f184e115faf41e8db8619b2512cc))

- Wrap chat http setup errors
  ([`1fc0db2`](https://github.com/TimKleindick/general_manager/commit/1fc0db2bf08c1b6d98dee1879c046a0466ba800c))

- Wrap chat transport setup errors
  ([`be45b1a`](https://github.com/TimKleindick/general_manager/commit/be45b1a47b28b30795ee877c3991976749fbdd3f))

- Wrap chat websocket connect errors
  ([`041d86b`](https://github.com/TimKleindick/general_manager/commit/041d86bc4813ef09960234a187b2eeed12ab6465))

### Documentation

- Add ADR for LLM chat endpoint
  ([`bc73946`](https://github.com/TimKleindick/general_manager/commit/bc73946cd5df9596f1578161b068371b1211fcf1))

- Align chat event contract
  ([`9dd8d69`](https://github.com/TimKleindick/general_manager/commit/9dd8d69a1c4be77fce8869d5885f59a2cb8b9ce4))

- Document chat production hardening gates
  ([`ef497bd`](https://github.com/TimKleindick/general_manager/commit/ef497bdbf1ddfd64b3c8a0c5e3417fc750a054c9))

- Document chat readiness loop
  ([`b647358`](https://github.com/TimKleindick/general_manager/commit/b647358411f12e89d08b9b3313ab9b8189c672ec))

- Raise chat docstring coverage
  ([`91f3cbc`](https://github.com/TimKleindick/general_manager/commit/91f3cbc51df25f77ea0d823f85fc835de83d29bd))

### Features

- Add chat eval runner and tool metadata
  ([`b156f4d`](https://github.com/TimKleindick/general_manager/commit/b156f4dbfe1be28ddb0dc40672097900bb582d80))

- Add chat subsystem with persistence support
  ([`ddfb991`](https://github.com/TimKleindick/general_manager/commit/ddfb991602dffbd2dd70d19c443a9edfb8546866))

- Improve chat NLI prompt reliability
  ([`16a4f84`](https://github.com/TimKleindick/general_manager/commit/16a4f842276c0cb7038fa457ad692a729c39fdb7))

- Wire chat into app startup and public exports
  ([`3f50f4c`](https://github.com/TimKleindick/general_manager/commit/3f50f4cb481d055229b1361d55150bfea0d27ca0))

### Refactoring

- Split chat providers into separate modules
  ([`5902fde`](https://github.com/TimKleindick/general_manager/commit/5902fde108955c62c4896912c2409a248d1c458b))

### Testing

- Add chat readiness loop command
  ([`01d6ccb`](https://github.com/TimKleindick/general_manager/commit/01d6ccbe1dae75c078d659abe5c76bb9851cea04))

- Add coverage for chat transports tools and persistence
  ([`f0e40c8`](https://github.com/TimKleindick/general_manager/commit/f0e40c88d160a554f8ef03b1824bb288c3aaf85c))

- Catch answers that contradict path results
  ([`6c4f85a`](https://github.com/TimKleindick/general_manager/commit/6c4f85a72e8fa7d2c8efbe154015d66be4b45176))

- Classify chat readiness failures
  ([`6170f33`](https://github.com/TimKleindick/general_manager/commit/6170f3330447ef86fa3afc5b5a6fa109bdcd85e6))

- Compare chat readiness baselines
  ([`b4d74ff`](https://github.com/TimKleindick/general_manager/commit/b4d74ff01fb433a96d4786204ea4df7ab8dfec29))

- Cover chat eval fixtures and cli
  ([`ec5d5c7`](https://github.com/TimKleindick/general_manager/commit/ec5d5c78c6792aad6468b002ba48ddd0b47f817a))

- Fingerprint chat readiness runs
  ([`d2b689a`](https://github.com/TimKleindick/general_manager/commit/d2b689a41676da2e6da0371c75b72e3f470526f1))

- Harden chat eval harness
  ([`93f6282`](https://github.com/TimKleindick/general_manager/commit/93f6282194cd31a705e13cbd9e0210b4a1d70b36))

- Harden chat eval readiness contracts
  ([`23b1d6e`](https://github.com/TimKleindick/general_manager/commit/23b1d6eee985a142f8534aa1b3bc1c2375200233))

- Improve chat eval product contracts
  ([`cf2e8c4`](https://github.com/TimKleindick/general_manager/commit/cf2e8c4a0daacfd1bf7cdc02b93497b24f0372fe))

- Isolate chat consumer connect provider
  ([`11f983e`](https://github.com/TimKleindick/general_manager/commit/11f983ec9fdb179895fab490c64234ca7d6ffb9e))

- Isolate chat registry state
  ([`be6a953`](https://github.com/TimKleindick/general_manager/commit/be6a95351fec55d3c5a1298b3f5def9977ba927f))

- Raise chat coverage
  ([`4b05515`](https://github.com/TimKleindick/general_manager/commit/4b05515cc883e4a520f4dbe671de74268509fd73))

- Tighten chat eval answer contract
  ([`82aba21`](https://github.com/TimKleindick/general_manager/commit/82aba21f60fa081d25aec25611eb078550f2fd93))

- Update root model exports for chat
  ([`1a8331a`](https://github.com/TimKleindick/general_manager/commit/1a8331accf69045d6458c200c67cac435e45c592))


## v0.56.1 (2026-06-25)

### Bug Fixes

- Address core cache review feedback
  ([`16da39e`](https://github.com/TimKleindick/general_manager/commit/16da39e4159c362edba0c40a5745b672e51b3690))

- Address rule comparison review feedback
  ([`8372995`](https://github.com/TimKleindick/general_manager/commit/8372995e5886d47ef652e1e34f929dcc04cf5b67))

- Address rule review feedback
  ([`99b43ca`](https://github.com/TimKleindick/general_manager/commit/99b43caf0d6946358ff46de3a51c271592fb78d3))

- Restore request public exports
  ([`181f4bc`](https://github.com/TimKleindick/general_manager/commit/181f4bc0450c4f853c2dcd148b52b9be19016ecb))

### Chores

- Enable strict mypy checks
  ([`8c76a04`](https://github.com/TimKleindick/general_manager/commit/8c76a042c3ad1f1ab6aa598f803c41dedde0c61b))

### Documentation

- Align graphql review contracts
  ([`615227f`](https://github.com/TimKleindick/general_manager/commit/615227fd128811bd8ac653096e2c281f2ec8702e))

- Document audited public surfaces
  ([`baa69d7`](https://github.com/TimKleindick/general_manager/commit/baa69d7266c4e8a193a38767e904bd92e9f6200b))

### Refactoring

- Harden cache and bucket internals
  ([`60a658a`](https://github.com/TimKleindick/general_manager/commit/60a658ae3bbd4238f967aaeeee005c9d2d82661e))

- Harden core utilities and measurements
  ([`5f922e3`](https://github.com/TimKleindick/general_manager/commit/5f922e3f34df52906ed35d4acc4a090e6d55a7f9))

- Harden general manager audit surfaces
  ([`614f22e`](https://github.com/TimKleindick/general_manager/commit/614f22e9fbfb50104d2e658e252ce91971389993))


## v0.56.0 (2026-06-19)

### Bug Fixes

- Address graphql warmup review feedback
  ([`056f09c`](https://github.com/TimKleindick/general_manager/commit/056f09c2040e61708ee13a762355c9853e3b80e2))

### Documentation

- Design graphql property warmup
  ([`07826b2`](https://github.com/TimKleindick/general_manager/commit/07826b2bf68dac2077ca76853e85562df015a352))

- Document graphql property warmup
  ([`5fa4a4b`](https://github.com/TimKleindick/general_manager/commit/5fa4a4ba1b4ca1ba65f4d6527683f650a15bbd12))

### Features

- Add graphql property warmup executor
  ([`1037501`](https://github.com/TimKleindick/general_manager/commit/10375012fee235aa25ce1b35eced85c93c6316b6))

- Add graphql property warmup metadata
  ([`7bff2ae`](https://github.com/TimKleindick/general_manager/commit/7bff2ae2fd821f373c9e9fab4b3873783d965908))

- Add graphql warmup recipe registry
  ([`07a15a3`](https://github.com/TimKleindick/general_manager/commit/07a15a33bd2c609a7545a1086fdc4904ed321af3))

- Enqueue graphql warmup after invalidation
  ([`c1f2f71`](https://github.com/TimKleindick/general_manager/commit/c1f2f71e66a2135dc86bdbba21814782416ff55c))

- Schedule graphql warmup tasks
  ([`8ba4f2d`](https://github.com/TimKleindick/general_manager/commit/8ba4f2d049bddc84074a0afb01380efad55ad0c0))

### Testing

- Cover graphql warmup edge cases
  ([`d16b49d`](https://github.com/TimKleindick/general_manager/commit/d16b49d9cdab0c03233f174f773025c0245535df))


## v0.55.0 (2026-06-19)

### Bug Fixes

- Address search reconciliation review feedback
  ([`494a5f1`](https://github.com/TimKleindick/general_manager/commit/494a5f15fedee2a31cddebf6482bc46056890d9b))

### Documentation

- Add docstrings to search reconciliation functions
  ([`e704911`](https://github.com/TimKleindick/general_manager/commit/e704911a8e5c68136156fc73b4491832c407ba05))

- Explain search reconciliation setup
  ([`1625ec3`](https://github.com/TimKleindick/general_manager/commit/1625ec39a74db2b870cc34b109307c464335865d))

### Features

- Add search index reconciliation state
  ([`95b6be2`](https://github.com/TimKleindick/general_manager/commit/95b6be275f967d30deb770dd7098e5ebec9a77d8))

- Add search reconciliation command
  ([`24f6eba`](https://github.com/TimKleindick/general_manager/commit/24f6eba425560cbdf5dee7451b12ed82ef565c3d))

- Mark search indexes dirty on data changes
  ([`70e25e0`](https://github.com/TimKleindick/general_manager/commit/70e25e07d9f77bd2cb1233f788e27466b33a5fd0))

- Reconcile dirty search indexes
  ([`f55c7c4`](https://github.com/TimKleindick/general_manager/commit/f55c7c4a64877c66ac43059ec78bb31c0c37db7a))

- Reindex individual search manager indexes
  ([`927b2ba`](https://github.com/TimKleindick/general_manager/commit/927b2baff2e545e054cbd46e7a604558597ae4eb))

- Schedule search reconciliation with celery beat
  ([`70d9a9a`](https://github.com/TimKleindick/general_manager/commit/70d9a9a02885c103eee36bf9807d6add4fcf349a))

- Track search index reconciliation targets
  ([`c889ce7`](https://github.com/TimKleindick/general_manager/commit/c889ce7099b77cf06491942586527d45d63c1a47))

### Refactoring

- Remove request-triggered search auto reindex
  ([`9313c4e`](https://github.com/TimKleindick/general_manager/commit/9313c4e5e3a072fcca61afcd65fd53b68f962f66))


## v0.54.1 (2026-06-18)

### Bug Fixes

- Skip unchanged read-only sync
  ([`08334eb`](https://github.com/TimKleindick/general_manager/commit/08334eb5b22764b9b485769b6418adaba2093e5a))


## v0.54.0 (2026-06-17)

### Documentation

- Explain possible values run caching
  ([`a8e821f`](https://github.com/TimKleindick/general_manager/commit/a8e821fa7d2ea58d20f10219ef5a442cb528029d))

### Features

- Cache calculation possible values by run
  ([`33e994a`](https://github.com/TimKleindick/general_manager/commit/33e994aa72c952f6350cbf608ea7499838210909))

- Cache callable possible values in run context
  ([`003cca0`](https://github.com/TimKleindick/general_manager/commit/003cca0d85dd38970ad6879618efc24f61c8ca39))

- Key possible values cache by dependencies
  ([`7b8950e`](https://github.com/TimKleindick/general_manager/commit/7b8950e1713795d50265b122e24371cbc27f14d8))

- Materialize cached possible value iterators
  ([`9f868a3`](https://github.com/TimKleindick/general_manager/commit/9f868a34fb9051a3c4ea71ecb70730d0d1c34c53))

- Reuse possible values cache in interfaces
  ([`acca949`](https://github.com/TimKleindick/general_manager/commit/acca9492ba87b46c447e6364ced926b0c389e14e))

### Testing

- Define possible values cache context api
  ([`b7370ae`](https://github.com/TimKleindick/general_manager/commit/b7370ae770c35c9b40b1ffb1d298705a4c35f0a0))


## v0.53.1 (2026-06-17)

### Bug Fixes

- Reuse trusted row snapshots after rebase
  ([`b0bea88`](https://github.com/TimKleindick/general_manager/commit/b0bea88812c47b1190a0d3fc80b944cfd1e74880))

- Share calculation run context during bulk enumeration
  ([`2d789bc`](https://github.com/TimKleindick/general_manager/commit/2d789bc2f3d67bb6b72f16cbe2320f230cd761ac))

### Testing

- Cover database bucket primary key snapshots
  ([`a495945`](https://github.com/TimKleindick/general_manager/commit/a49594514a454cf9c844df97e5e9c92b7a585d6a))


## v0.53.0 (2026-06-17)

### Bug Fixes

- Address trusted orm hydration edge cases
  ([`921f61e`](https://github.com/TimKleindick/general_manager/commit/921f61ee039e2a2d903d19de4199fea8761ed8e4))

- Harden trusted orm hydration fallbacks
  ([`42fe791`](https://github.com/TimKleindick/general_manager/commit/42fe7916da054a2a7ae3171d58661a8cf51ac319))

### Features

- Hydrate orm managers from trusted rows
  ([`3834a1e`](https://github.com/TimKleindick/general_manager/commit/3834a1e51b26db1b897b85a32d8f9c2fda6ce219))


## v0.52.2 (2026-06-17)

### Bug Fixes

- Batch dependency shard recording
  ([`54d11a4`](https://github.com/TimKleindick/general_manager/commit/54d11a4c571d97be87989f49d7f5a36229d024a8))

### Testing

- Cover dependency shard batching edge cases
  ([`acf54bd`](https://github.com/TimKleindick/general_manager/commit/acf54bd4e753e9a1f76891d633f6360926c0a6a9))


## v0.52.1 (2026-06-17)

### Bug Fixes

- Drop duplicate graphql relation id inputs
  ([`6279983`](https://github.com/TimKleindick/general_manager/commit/6279983e5954d91e54b572550eaf5046af91c7e2))

### Documentation

- Fix measurement string parsing example
  ([`1ea880d`](https://github.com/TimKleindick/general_manager/commit/1ea880d7be7da25cb78c098726f486067c438c3f))


## v0.52.0 (2026-06-16)

### Bug Fixes

- Harden sharded dependency invalidation
  ([`395676e`](https://github.com/TimKleindick/general_manager/commit/395676e16cb0b4db45c9f5baea5f9fa87a2b06c4))

### Features

- Shard dependency cache index
  ([`ccdeb58`](https://github.com/TimKleindick/general_manager/commit/ccdeb5859ddeb62c646d68e513ddcca3a687cd2b))

### Testing

- Cover dependency publish edge cases
  ([`be201a1`](https://github.com/TimKleindick/general_manager/commit/be201a192aca62d21b2e8a166bb84320b935936c))

- Cover dependency shard edge cases
  ([`78b2de1`](https://github.com/TimKleindick/general_manager/commit/78b2de1e7cead58ea8468c384fc304c830312152))

- Update publish dependency recorder patch
  ([`cadcde8`](https://github.com/TimKleindick/general_manager/commit/cadcde8b47673aa4f1f19b68b9a77df6fa088dfe))


## v0.51.0 (2026-06-16)

### Bug Fixes

- Harden bucket index run-cache keys
  ([`0d3cbbe`](https://github.com/TimKleindick/general_manager/commit/0d3cbbee4b2fd38c130a3db4e1abb8e09f5883e0))

- Stabilize bucket index key freezing
  ([`7045ba1`](https://github.com/TimKleindick/general_manager/commit/7045ba145de88b1ef187906226f39de788aa9794))

### Documentation

- Add bucket index docstrings
  ([`f74774a`](https://github.com/TimKleindick/general_manager/commit/f74774aa4aac45437368dcdf6640a6c532f7fb7e))

- Document run-scoped bucket indexes
  ([`48e875d`](https://github.com/TimKleindick/general_manager/commit/48e875dc7204b07ba761ad3ce088a22105acee09))

### Features

- Add bucket index API
  ([`cbad361`](https://github.com/TimKleindick/general_manager/commit/cbad361920bb5d47acd9ef259c25943f270b4fa0))

- Add bucket index key helpers
  ([`5237f3b`](https://github.com/TimKleindick/general_manager/commit/5237f3b85c7f48c9ca39f215ec030523ad9537a4))

- Cache bucket indexes in calculation runs
  ([`5293dea`](https://github.com/TimKleindick/general_manager/commit/5293deab07cfc9ff82ce9741cbaf70f39b9dc343))

### Testing

- Cover bucket index edge cases
  ([`ada1ae7`](https://github.com/TimKleindick/general_manager/commit/ada1ae74f56a075576a6c5e93229afb868c3b013))

- Verify bucket index dependency semantics
  ([`d883c5c`](https://github.com/TimKleindick/general_manager/commit/d883c5c230a8154aa7e3c715f642daf3337edeef))


## v0.50.0 (2026-06-15)

### Features

- Align cached decorator cache option
  ([`33bd1e6`](https://github.com/TimKleindick/general_manager/commit/33bd1e6f8aaff90cad69cc2b96c463bf69384ad3))


## v0.49.0 (2026-06-15)

### Bug Fixes

- Clear run dependency cache on data changes
  ([`f676aaf`](https://github.com/TimKleindick/general_manager/commit/f676aaf21d3265fc4d0f694fb965906c4eed2805))

- Harden dependency cache publication guards
  ([`6f2fd82`](https://github.com/TimKleindick/general_manager/commit/6f2fd825bf286167ce7a52331c25952d830e83b1))

### Features

- Add batch dependency cache publication primitive
  ([`fadee30`](https://github.com/TimKleindick/general_manager/commit/fadee30552851b785acab7683ee3b92b6b3ad47d))

- Buffer dependency cache publications per run
  ([`f0e642a`](https://github.com/TimKleindick/general_manager/commit/f0e642a89c8a0d105611d7726d945a53386b2603))

- Defer dependency cache publication inside calculation runs
  ([`aabb241`](https://github.com/TimKleindick/general_manager/commit/aabb241d9531bd9f51ec7d47911c4ee59b6517bd))

### Testing

- Cover batched dependency cache publication
  ([`56d6f5c`](https://github.com/TimKleindick/general_manager/commit/56d6f5c7829a33ec13a68f2693ad6cfa1538093e))


## v0.48.0 (2026-06-15)

### Bug Fixes

- Clear run-scoped bucket results on mutation
  ([`2fcbd9c`](https://github.com/TimKleindick/general_manager/commit/2fcbd9c41a54670d92f18fc1e6c5d4f903dc591c))

- Preserve cached bucket terminal semantics
  ([`226c4a4`](https://github.com/TimKleindick/general_manager/commit/226c4a46f8f728108bc27d92cd45d940b47d7ee0))

### Documentation

- Document run-scoped bucket helpers
  ([`0923e85`](https://github.com/TimKleindick/general_manager/commit/0923e859c0d88dd971dc1503fe658a4b039dfa95))

- Explain run-scoped bucket result reuse
  ([`a833ed6`](https://github.com/TimKleindick/general_manager/commit/a833ed6f3d44b3a051bcfe6e81e4bc3c7751cda2))

### Features

- Reuse equivalent bucket iteration results per run
  ([`5307c1c`](https://github.com/TimKleindick/general_manager/commit/5307c1c243843b94a35512be4696a89b8c7ddb47))

- Reuse materialized bucket snapshots for terminals
  ([`424ed76`](https://github.com/TimKleindick/general_manager/commit/424ed76497486c29624d43df80eab115d901403e))

### Testing

- Cover bucket result reuse guardrails
  ([`e984f71`](https://github.com/TimKleindick/general_manager/commit/e984f71dc6a317952fcfafb2b2cee71ed9ef3d7d))

- Cover run-scoped bucket reuse edge cases
  ([`6e40f70`](https://github.com/TimKleindick/general_manager/commit/6e40f70885bd2868b6e3fae5ce1af01f784d717d))

- Cover run-scoped orm bucket storage
  ([`b19eae9`](https://github.com/TimKleindick/general_manager/commit/b19eae944a5599f930b04eb7786a49048903e41a))

- Preserve bucket dependency replay on run-cache hits
  ([`c898b6b`](https://github.com/TimKleindick/general_manager/commit/c898b6b54545203b36bbb99c2b85506a4218e342))


## v0.47.0 (2026-06-14)

### Bug Fixes

- Address graphql prefetch review feedback
  ([`2d1f686`](https://github.com/TimKleindick/general_manager/commit/2d1f6865cf74f057cb9bad101b67e0124c057870))

### Features

- Prefetch dependency-cached GraphQL list fields
  ([`d3dff49`](https://github.com/TimKleindick/general_manager/commit/d3dff49b237222bdf1195705aa3af1357056418d))


## v0.46.1 (2026-06-14)

### Bug Fixes

- Combine dependency cache payloads
  ([`f750cc4`](https://github.com/TimKleindick/general_manager/commit/f750cc4d515f8d19e5a3b11f3f1788f84374d658))

- Consolidated dependency-scoped cache entry writing to improve cache invalidation accuracy and
  reliability.
  ([`f750cc4`](https://github.com/TimKleindick/general_manager/commit/f750cc4d515f8d19e5a3b11f3f1788f84374d658))

- Release dependency compute leases promptly
  ([`f750cc4`](https://github.com/TimKleindick/general_manager/commit/f750cc4d515f8d19e5a3b11f3f1788f84374d658))

### Documentation

- Update dependency cache internals
  ([`f750cc4`](https://github.com/TimKleindick/general_manager/commit/f750cc4d515f8d19e5a3b11f3f1788f84374d658))


## v0.46.0 (2026-06-14)

### Bug Fixes

- Centralize dependency cache barrier ownership
  ([`d2a93bd`](https://github.com/TimKleindick/general_manager/commit/d2a93bd95995005971d670baa463e5ea1dd2a444))

- Harden dependency cache barrier lifecycle
  ([`6fb5c94`](https://github.com/TimKleindick/general_manager/commit/6fb5c94a17fa856ca2fe7d5461098cb9054a97e8))

- Harden dependency cache publish coordinator
  ([`5eaae45`](https://github.com/TimKleindick/general_manager/commit/5eaae451d04ad628427dc94e78cd9878620f5fa9))

- Preserve data change primary exceptions
  ([`22d532b`](https://github.com/TimKleindick/general_manager/commit/22d532b54b452ed07862ddde83f3895aa46f93bf))

### Documentation

- Clarify dependency publish callback locking
  ([`e1787e9`](https://github.com/TimKleindick/general_manager/commit/e1787e99c94d651786bdecee193915fd5099edeb))

- Describe dependency cache coherency
  ([`b32db70`](https://github.com/TimKleindick/general_manager/commit/b32db7092595d818c8c7b8d9a1034167198626b5))

### Features

- Add dependency cache generation barrier
  ([`01b70c6`](https://github.com/TimKleindick/general_manager/commit/01b70c63971632f6c313a58bfb807024698eac65))

- Batch dependency index recording
  ([`9b66407`](https://github.com/TimKleindick/general_manager/commit/9b66407e1e15c33cc1ffee51bdd5bb2bdd249de7))

- Coordinate dependency cache computation
  ([`70f8edc`](https://github.com/TimKleindick/general_manager/commit/70f8edc677185ed6cce1ffdb37b84c8375dc6e57))

- Coordinate dependency cache publishing
  ([`f17e840`](https://github.com/TimKleindick/general_manager/commit/f17e840cc927d7b46022ad634a91a9547e95c301))

### Refactoring

- Serialize dependency invalidation updates
  ([`a2e1b85`](https://github.com/TimKleindick/general_manager/commit/a2e1b850ae4250724e6c4e7170c569fb0234438b))

### Testing

- Assert direct cache deletion during invalidation
  ([`7f29936`](https://github.com/TimKleindick/general_manager/commit/7f29936b859178413d97aaef8042fd615f19d26b))

- Clarify compute lease release expectation
  ([`1d5230a`](https://github.com/TimKleindick/general_manager/commit/1d5230ae046471f5d8ed2bbac74c5ace711af63c))

- Cover concurrent dependency cache miss
  ([`2949370`](https://github.com/TimKleindick/general_manager/commit/294937022f1b26b7e142fe1a3909a3d8bc66b991))

- Cover dependency barrier count timeout
  ([`01a9058`](https://github.com/TimKleindick/general_manager/commit/01a9058d3fc2270d06ac9e99d6f5c4b17c28d874))

- Cover dependency barrier rewrite timeout
  ([`8fad7f1`](https://github.com/TimKleindick/general_manager/commit/8fad7f16d050719ad34467a974b0c1f81df0ad91))

- Cover failed dependency data change signal flow
  ([`c87531a`](https://github.com/TimKleindick/general_manager/commit/c87531aafdc56dd579a6799d15ae786298800c12))

- Cover serialized dependency invalidation lock lifecycle
  ([`6724115`](https://github.com/TimKleindick/general_manager/commit/6724115544d5e0e0cfa513dff1f0a23f02efba4f))

- Ignore dependency coordination writes in cache hit assertions
  ([`aeb40c0`](https://github.com/TimKleindick/general_manager/commit/aeb40c0e850b4d94b835c93af4bcaa38ca7675bd))


## v0.45.0 (2026-06-13)

### Bug Fixes

- Move ORM cache invalidation before m2m apply in update
  ([`ddd4449`](https://github.com/TimKleindick/general_manager/commit/ddd44496244d2f1bb9a4870dfcbc72f721303abe))

### Features

- Add run-scoped ORM identity cache
  ([`21cc529`](https://github.com/TimKleindick/general_manager/commit/21cc529495fb01f8179c6f9f6310e9ff324e1471))


## v0.44.0 (2026-06-13)

### Features

- Add manager get shortcut
  ([`e10c152`](https://github.com/TimKleindick/general_manager/commit/e10c15211a038a6d6b0d6e7861bde087eb1c87ad))


## v0.43.0 (2026-06-12)

### Bug Fixes

- Address cache decorator review feedback
  ([`2496120`](https://github.com/TimKleindick/general_manager/commit/2496120ba310da6160e29b126c8eb264951c5e28))

- Restore orm field type behavior
  ([`e5c401f`](https://github.com/TimKleindick/general_manager/commit/e5c401f00cce4ea3b42a6d9d7921ebc4ce69da71))

### Features

- Improve calculation performance overhead
  ([`4f8a6db`](https://github.com/TimKleindick/general_manager/commit/4f8a6dbdcda0b36de98b53dc80bf5dd57cb30607))


## v0.42.3 (2026-06-12)

### Bug Fixes

- Preserve configured user instances
  ([`3b043c0`](https://github.com/TimKleindick/general_manager/commit/3b043c0e0bbc4c03b049d0104c33a82e9b4b73d1))


## v0.42.2 (2026-06-11)

### Bug Fixes

- Support calculation manager id filters
  ([`42536cb`](https://github.com/TimKleindick/general_manager/commit/42536cb9b6aaf1de40265c2cf97af4e8b4970233))


## v0.42.1 (2026-06-11)

### Bug Fixes

- Use camelCase GraphQL root names
  ([`ae05ed3`](https://github.com/TimKleindick/general_manager/commit/ae05ed33b33555123112cd3d4df8744271f6a54a))

### Documentation

- Document graphql property cache modes
  ([`49d3116`](https://github.com/TimKleindick/general_manager/commit/49d3116a8458f0314adc3629e5ea680e00673f09))


## v0.42.0 (2026-06-10)

### Bug Fixes

- Address cache review feedback
  ([`6cac26d`](https://github.com/TimKleindick/general_manager/commit/6cac26d9534ff946ea38c61f42692f35e9dd7326))

- Stabilize calculation cache scope behavior
  ([`112f34f`](https://github.com/TimKleindick/general_manager/commit/112f34f4e1eff56a00272e8b8bbedbd87051f97b))

- Use run cache default for all graphql properties
  ([`a5f8e27`](https://github.com/TimKleindick/general_manager/commit/a5f8e27cfed220a0ff50b4c63a55dafac1adda85))

### Documentation

- Explain calculation cache scopes
  ([`49acfd2`](https://github.com/TimKleindick/general_manager/commit/49acfd21c799244e62063473c6d9a16cf506eae4))

### Features

- Add calculation run context
  ([`8253ea8`](https://github.com/TimKleindick/general_manager/commit/8253ea8be208cf4b1faae769d61505352c119881))

- Add scoped cache decorator
  ([`1a15218`](https://github.com/TimKleindick/general_manager/commit/1a152180c8563514ad03d7c7004e63963f6f6897))

- Default calculation properties to run cache
  ([`03aeaf4`](https://github.com/TimKleindick/general_manager/commit/03aeaf4286e83eee6dad6cc8f39e7a9f01eb7af4))

- Share calculation run cache across execution
  ([`bc7bee0`](https://github.com/TimKleindick/general_manager/commit/bc7bee034b44ee6818c7f883670ed26288ad1eec))

### Refactoring

- Remove graphql property auto cache mode
  ([`92b552b`](https://github.com/TimKleindick/general_manager/commit/92b552b6215c371a16a34ead2d0243a06dbe9df1))


## v0.41.12 (2026-06-09)

### Bug Fixes

- Address documentation review feedback
  ([`ed8cc4e`](https://github.com/TimKleindick/general_manager/commit/ed8cc4e451d79106953ad11b5d554561022fa941))

### Documentation

- Add seeding concept coverage
  ([`16658a9`](https://github.com/TimKleindick/general_manager/commit/16658a9d099414c131a4c5a179b6ffb4361602d7))

- Add workflow concept coverage
  ([`d5e4787`](https://github.com/TimKleindick/general_manager/commit/d5e4787776689ca9e2830f5e187d7ae0ce8a88e5))

- Clarify cache and search public concepts
  ([`910d98a`](https://github.com/TimKleindick/general_manager/commit/910d98afb663e3878fcab0b7e77f7492d3455c70))

- Clarify factory helper lifecycle
  ([`499f0ac`](https://github.com/TimKleindick/general_manager/commit/499f0acd81fbb0e5d86882ed181fb37d56e408fe))

- Clarify search backend model wording
  ([`2fc667d`](https://github.com/TimKleindick/general_manager/commit/2fc667d6ce6243848b36d0c0fa0c948c428d2a04))

- Clarify utility filter helpers
  ([`028e2e1`](https://github.com/TimKleindick/general_manager/commit/028e2e168ab95f2000c19798a613c433b57fb2f0))

- Cover core interface and bucket variants
  ([`6972abd`](https://github.com/TimKleindick/general_manager/commit/6972abdf359b140ea9b0abbc2d1ec9215780fcdf))

- Cover factory helper families
  ([`95abfe7`](https://github.com/TimKleindick/general_manager/commit/95abfe7affb80ba8ad8344a9e5010ee138a16c17))

- Document public utility concepts
  ([`4357b2e`](https://github.com/TimKleindick/general_manager/commit/4357b2ee412f94b50a09c9ff1cf4e0309757f162))

- Expand public api reference
  ([`a293a2f`](https://github.com/TimKleindick/general_manager/commit/a293a2f50251cc1870d14618bb986a34c21ab5d2))

- Refine request interface api reference
  ([`27e8411`](https://github.com/TimKleindick/general_manager/commit/27e8411c9b1c0ccdd78384477e5820df8fcb714f))

- Refine workflow api reference
  ([`2042acc`](https://github.com/TimKleindick/general_manager/commit/2042acc25fcc2f13aa3b0f53071d791d6416c04f))

### Testing

- Cover additional public docs exports
  ([`085b66a`](https://github.com/TimKleindick/general_manager/commit/085b66a6ce0c1e84f05265a4bfc97edb6f7be2fb))

- Enforce public api documentation mentions
  ([`57d8165`](https://github.com/TimKleindick/general_manager/commit/57d8165801e9d1b290215e7be0e7146211f96b0d))

- Exclude unpublished docs from coverage audit
  ([`00255d6`](https://github.com/TimKleindick/general_manager/commit/00255d662474c3f97284a4c37cd25ffb433be2bd))


## v0.41.11 (2026-06-09)

### Bug Fixes

- Normalize custom mutation manager arguments
  ([`b7c393c`](https://github.com/TimKleindick/general_manager/commit/b7c393cb43080fe4ced1e77189d19bae48f3521b))

### Documentation

- Clarify custom mutation errors
  ([`66b6030`](https://github.com/TimKleindick/general_manager/commit/66b6030f190182b65a6ce7cf00d3658dd882cce3))

- Clarify graphql capability descriptions
  ([`35a62aa`](https://github.com/TimKleindick/general_manager/commit/35a62aa871a0326ce69729c64822dfc128616183))

- Document custom GraphQL mutations
  ([`3697c4e`](https://github.com/TimKleindick/general_manager/commit/3697c4e4b122d1cd970266205ec12b69cd679d2e))


## v0.41.10 (2026-06-08)

### Bug Fixes

- Use GraphQL ID for identifier filters
  ([`5f6c545`](https://github.com/TimKleindick/general_manager/commit/5f6c545d31a113e92273266897e2b34b79896b6f))

### Documentation

- Clarify GraphQL identifier filters
  ([`07996e0`](https://github.com/TimKleindick/general_manager/commit/07996e0b0cf804fe5af6471eb5913d6559c52930))

- Design consistent GraphQL ID filters
  ([`346ebfd`](https://github.com/TimKleindick/general_manager/commit/346ebfd4d044ce80b04ba048c49621d006508e91))

- Plan GraphQL ID filter fix
  ([`0a4685e`](https://github.com/TimKleindick/general_manager/commit/0a4685e19b22272d796bd9a914c6a35136ec2343))

### Testing

- Reproduce inconsistent GraphQL ID filters
  ([`80af81b`](https://github.com/TimKleindick/general_manager/commit/80af81b10917eed0c5c2294daf634494377b2682))


## v0.41.9 (2026-06-08)

### Bug Fixes

- Graphql schema issues
  ([`a90b08b`](https://github.com/TimKleindick/general_manager/commit/a90b08b6dcd09f4963c9fc16eeacad9664855f63))


## v0.41.8 (2026-06-08)

### Bug Fixes

- Support grouping by related managers
  ([`c76d186`](https://github.com/TimKleindick/general_manager/commit/c76d186a1a5b03b41e3fc0803bd0e6ca0f4958a7))


## v0.41.7 (2026-06-08)

### Bug Fixes

- Avoid reevaluating resolved lazy users
  ([`315a0a8`](https://github.com/TimKleindick/general_manager/commit/315a0a872e61448c5ade8872bb3e343546c3c72e))

- Resolve lazy users in graphql permissions
  ([`2117567`](https://github.com/TimKleindick/general_manager/commit/2117567232d1a2420207abfcdbc89f425fa43056))

### Continuous Integration

- Make Codecov upload non-blocking
  ([`f2d22e0`](https://github.com/TimKleindick/general_manager/commit/f2d22e0d2642ddff9163c603a22d92abcb25ffcc))

- Pin Codecov action commit
  ([`41fd3fb`](https://github.com/TimKleindick/general_manager/commit/41fd3fb924389a33560653c05bdc0d58e709b70b))

- Update Codecov action to v6
  ([`fe692c0`](https://github.com/TimKleindick/general_manager/commit/fe692c028379f7a1dbef2ed6d28a323355e52930))


## v0.41.6 (2026-06-02)

### Bug Fixes

- Scope direct many-to-many bucket filters
  ([`8a1d616`](https://github.com/TimKleindick/general_manager/commit/8a1d616609c409f16db5430cf5269e30c84d6d7b))


## v0.41.5 (2026-06-02)

### Bug Fixes

- Preserve database bucket snapshots during serialization
  ([`6d13814`](https://github.com/TimKleindick/general_manager/commit/6d13814cad3c0cfc93db69bc5239bfbb9380e335))

- Validate database bucket snapshot metadata
  ([`7c24095`](https://github.com/TimKleindick/general_manager/commit/7c240956547beac10fe2287ea453d450791e6f01))

### Testing

- Stabilize database bucket snapshot order
  ([`fc916c5`](https://github.com/TimKleindick/general_manager/commit/fc916c529c871c5092277794fce5285524384873))


## v0.41.4 (2026-06-01)

### Bug Fixes

- Link database manager reverse relations
  ([`e7b2c25`](https://github.com/TimKleindick/general_manager/commit/e7b2c259b321406fe1abc620c7c794887f632eca))


## v0.41.3 (2026-06-01)

### Bug Fixes

- Guard m2m related field resolution
  ([`54554cd`](https://github.com/TimKleindick/general_manager/commit/54554cdcb9e91a25ec40c713ac508dc47ba87ed1))


## v0.41.2 (2026-06-01)

### Bug Fixes

- Expose snake case reverse one-to-one accessors
  ([`b4387cd`](https://github.com/TimKleindick/general_manager/commit/b4387cd8c9a4311c1a2736846e093cab964dfd68))

- Return none for missing reverse one-to-one relations
  ([`2fe99eb`](https://github.com/TimKleindick/general_manager/commit/2fe99eb7abee3666bc8633422a0b71f0b8d2ab47))


## v0.41.1 (2026-05-28)

### Bug Fixes

- Convert compound currency measurements
  ([`73359f3`](https://github.com/TimKleindick/general_manager/commit/73359f3a04005cd35bbdea555669ea62083b8d46))


## v0.41.0 (2026-05-22)

### Bug Fixes

- Reject unsupported none relation excludes
  ([`8e2593c`](https://github.com/TimKleindick/general_manager/commit/8e2593c189d87207c5560dadab5e584d4a786d60))

### Documentation

- Document graphql relation filters
  ([`c365fd7`](https://github.com/TimKleindick/general_manager/commit/c365fd70d6fdd9265064ce73782af6d7b9a8a045))

### Features

- Expose relation filter input types
  ([`3373f08`](https://github.com/TimKleindick/general_manager/commit/3373f08bbf1e6ad326c3739bf90326228b74da8a))

- Translate nested graphql relation filters
  ([`b4e8e8d`](https://github.com/TimKleindick/general_manager/commit/b4e8e8d97fcdb90071dc0a7c6778f7c4313acb62))

### Testing

- Clarify graphql scalar filter coverage
  ([`794ad1e`](https://github.com/TimKleindick/general_manager/commit/794ad1e024276aad4a611b646eaf53e451f85a4c))


## v0.40.6 (2026-05-21)

### Bug Fixes

- Invalidate null filter caches
  ([`d95e49a`](https://github.com/TimKleindick/general_manager/commit/d95e49a549ae9447ab8850853d7f8b5205a7a1d7))

### Testing

- Cover graphql property cache refresh
  ([`e580003`](https://github.com/TimKleindick/general_manager/commit/e580003ad6b9c8d1ca9e39635765602af050dbb7))

- Cover null in dependency invalidation
  ([`073d458`](https://github.com/TimKleindick/general_manager/commit/073d458e5ec60bb7b84a13b11e0ad39a377d2bff))


## v0.40.5 (2026-05-21)

### Bug Fixes

- Resolve string relation descriptors
  ([`42abe39`](https://github.com/TimKleindick/general_manager/commit/42abe39ec4617292481af6416d3337fe72c2b922))


## v0.40.4 (2026-05-21)

### Bug Fixes

- Resolve string related models in factories
  ([`8f9d811`](https://github.com/TimKleindick/general_manager/commit/8f9d8115627496955b19c78797707cbf732ce3be))


## v0.40.3 (2026-05-20)

### Bug Fixes

- Handle missing optional sort inputs
  ([`66c6bb9`](https://github.com/TimKleindick/general_manager/commit/66c6bb9e2e252d10d461aa516445ceb9e75ac26d))

- Optimize calculation bucket input generation
  ([`3cad245`](https://github.com/TimKleindick/general_manager/commit/3cad245bfb25d3cb366fb0497598b46f00d6e4c8))


## v0.40.2 (2026-05-12)

### Bug Fixes

- Allow partial graphql update mutations
  ([`d21f148`](https://github.com/TimKleindick/general_manager/commit/d21f1481cb0ffb758a1bf1798c94313f1fc76543))

### Chores

- Bump pinned versions in requirements/base.txt
  ([`84259e1`](https://github.com/TimKleindick/general_manager/commit/84259e10f33650860809d47ed1a7fa233a635899))

### Documentation

- Add missing pages to mkdocs nav
  ([`1f91910`](https://github.com/TimKleindick/general_manager/commit/1f91910f3bb8db2a2e6df93db272d1eab01133a2))

- Document graphql permission capabilities
  ([`ec0e563`](https://github.com/TimKleindick/general_manager/commit/ec0e56357af8608e24588026917c258581c3c5bf))


## v0.40.1 (2026-05-11)

### Bug Fixes

- Resolve based_on create permission ids
  ([`96ce693`](https://github.com/TimKleindick/general_manager/commit/96ce69361833dd9ab0bc74c5292591e7739f957e))


## v0.40.0 (2026-05-11)

### Bug Fixes

- Isolate subscription dispatch failures
  ([`e44e858`](https://github.com/TimKleindick/general_manager/commit/e44e858de4448b2ac3c911c106dd64a97d7d2e6e))

- Preserve delete metadata outside signal instance
  ([`e5a5d77`](https://github.com/TimKleindick/general_manager/commit/e5a5d7701022d75fe5ca8457fbe40f97e4a8a759))

### Features

- Add class-wide graphql subscriptions
  ([`efb59a1`](https://github.com/TimKleindick/general_manager/commit/efb59a1e2eb816ab999b6455f788e3d87ab56f24))

### Testing

- Assert subscription dispatch groups
  ([`da2cdd5`](https://github.com/TimKleindick/general_manager/commit/da2cdd51a3abbfaa9d2f7182c2fe27085dcadc02))

- Run suite against local source
  ([`5f450ea`](https://github.com/TimKleindick/general_manager/commit/5f450ead96ccc2c118a48abf67bd14ea0cb5f54b))


## v0.39.1 (2026-04-27)

### Bug Fixes

- Avoid premature manager lazy initialization
  ([`7fc86c5`](https://github.com/TimKleindick/general_manager/commit/7fc86c526e2707687da70463acd88c4c16fc0663))


## v0.39.0 (2026-04-24)

### Bug Fixes

- Address manager landscape seeding review
  ([`1cb0bc5`](https://github.com/TimKleindick/general_manager/commit/1cb0bc5211b749f0a21364eb9245fbb043090d23))

- Harden manager landscape seeding
  ([`bcb0772`](https://github.com/TimKleindick/general_manager/commit/bcb0772e13264b725d011a0d882e585564c466c3))

- Refine seeding failure handling
  ([`260f680`](https://github.com/TimKleindick/general_manager/commit/260f68001535874b2f9bcb5bd50165066f354fcb))

### Features

- Add manager landscape seeding
  ([`42390ed`](https://github.com/TimKleindick/general_manager/commit/42390ed3ee28b7d18b3fae43e2834e5af34d7c6b))


## v0.38.2 (2026-04-24)

### Bug Fixes

- Bump Django, pytest, and black to resolve Dependabot vulnerabilities
  ([`50f0e83`](https://github.com/TimKleindick/general_manager/commit/50f0e8371b6479b0c44f0da63b3d1dd7a425a081))


## v0.38.1 (2026-04-23)

### Bug Fixes

- Harden lazy manager attribute initialization
  ([`8275e14`](https://github.com/TimKleindick/general_manager/commit/8275e14fb5635d4e3c1cfc83f0df22a0ba199854))

- Lazily initialize late manager attributes
  ([`75a5dd8`](https://github.com/TimKleindick/general_manager/commit/75a5dd88406bdb90a12f82fba376263315ac68f5))


## v0.38.0 (2026-04-23)

### Bug Fixes

- Address graphql capability review feedback
  ([`bbd946d`](https://github.com/TimKleindick/general_manager/commit/bbd946d21f8d0c4c4be7cb57792f9bea929faa9a))

- Deny missing capability batch results
  ([`6faddea`](https://github.com/TimKleindick/general_manager/commit/6faddeac2a638b3fbee5da02530c5d1754fbbdf0))

- Harden graphql capability registry tests
  ([`b263559`](https://github.com/TimKleindick/general_manager/commit/b263559a44085f3bdd17ac9dbddb70d3f2b16507))

- Refresh subscription capability cache
  ([`19d3ee6`](https://github.com/TimKleindick/general_manager/commit/19d3ee61cdd5421bb4cf4375412a34402660d63f))

### Continuous Integration

- Pin codecov cli version
  ([`d2e96ac`](https://github.com/TimKleindick/general_manager/commit/d2e96ac9def13648b85dce0e66139baa44ef7326))

### Documentation

- Add ADR 0007 for GraphQL capability exposure in frontend authorization
  ([`a8bc152`](https://github.com/TimKleindick/general_manager/commit/a8bc152703e4f01f1f97bacc1173c55248a16c69))

### Features

- Expose graphql permission capabilities
  ([`62cf4d9`](https://github.com/TimKleindick/general_manager/commit/62cf4d9aed4e566ab0d489c6537a523a077bcac0))

### Testing

- Cover graphql capability helpers
  ([`c72415f`](https://github.com/TimKleindick/general_manager/commit/c72415f6a40de67cc3a81bd27679f96d757962e3))

- Document graphql capability coverage
  ([`bbf5aca`](https://github.com/TimKleindick/general_manager/commit/bbf5acaa9aa309b4340dd2799ca092ebb6412cc4))

- Update capability batch failure expectation
  ([`a795798`](https://github.com/TimKleindick/general_manager/commit/a795798d68ea2a64d17de008508264972bf8d1a4))


## v0.37.5 (2026-04-21)

### Bug Fixes

- Enforce empty payload permission checks
  ([`9c33f2f`](https://github.com/TimKleindick/general_manager/commit/9c33f2ff454755747da2add351c585182e504dce))


## v0.37.4 (2026-04-20)

### Bug Fixes

- Align reverse relation bucket names
  ([`6b979cf`](https://github.com/TimKleindick/general_manager/commit/6b979cf0b7f152dfdc8e07707cd4a3a9acd9c502))


## v0.37.3 (2026-04-05)

### Bug Fixes

- Avoid rewriting plain list fields
  ([`032dcdf`](https://github.com/TimKleindick/general_manager/commit/032dcdf33e4daff9b73ea6457883ff49058d98e3))

- Harden graphql relation mutation handling
  ([`1d02b03`](https://github.com/TimKleindick/general_manager/commit/1d02b0306009a9a8e55348efc5a066714f40a8f0))

- Tighten graphql relation alias handling
  ([`bdd209a`](https://github.com/TimKleindick/general_manager/commit/bdd209a35ad1f6ffc04db09ae0b0ee9e3959b291))

### Refactoring

- Share safe subclass guard
  ([`009ed33`](https://github.com/TimKleindick/general_manager/commit/009ed33f6ea22e8ed8bceb43740965c31c644d3f))


## v0.37.2 (2026-04-02)

### Bug Fixes

- Narrow reverse filter alias conflicts
  ([`6c77f20`](https://github.com/TimKleindick/general_manager/commit/6c77f20000a7a86a839a310560b8d74779dd0c1e))

- Preserve list-suffixed filter fields
  ([`01eaa1a`](https://github.com/TimKleindick/general_manager/commit/01eaa1afb7281c8cb1cf2eb9b46bf9e38ed80ade))

### Testing

- Expand support alias coverage
  ([`7d77615`](https://github.com/TimKleindick/general_manager/commit/7d776150b45cabb758b2dac445aa952c673ad6e1))


## v0.37.1 (2026-04-02)

### Bug Fixes

- Defer bucket dependency tracking
  ([`7f872de`](https://github.com/TimKleindick/general_manager/commit/7f872dedc4126d3d736c5a0c056a7e2f51a57d0c))

- Invalidate exclude-only buckets
  ([`2984f13`](https://github.com/TimKleindick/general_manager/commit/2984f1383c854b742e1c897433c4815d2069b1a4))

- Track sorted bucket invalidation
  ([`f11c2ac`](https://github.com/TimKleindick/general_manager/commit/f11c2acdf55fcdb91a576342ad2528fe0a3a5075))

### Documentation

- Update caching behavior guide
  ([`a07a236`](https://github.com/TimKleindick/general_manager/commit/a07a2364259456581a7e3ee5812513ec857e2fe0))

### Testing

- Expand dependency index coverage
  ([`8306bdd`](https://github.com/TimKleindick/general_manager/commit/8306bdd92962d676961d7267eaa4798d7fa652b8))


## v0.37.0 (2026-04-02)

### Bug Fixes

- Exclude manager history from iteration
  ([`ad9e9fa`](https://github.com/TimKleindick/general_manager/commit/ad9e9fab02efdb5ef03829ab7c37db3e49347bf2))

### Features

- Add public manager history api
  ([`e632bcb`](https://github.com/TimKleindick/general_manager/commit/e632bcb4397012687a6137147661ad0e525f7e23))


## v0.36.3 (2026-04-01)

### Bug Fixes

- Add graphql bigint scalar support
  ([`33a77ed`](https://github.com/TimKleindick/general_manager/commit/33a77edf75d6599a8f0ac2ad67bfee10633c43fe))

- Harden bigint scalar handling
  ([`0ef433c`](https://github.com/TimKleindick/general_manager/commit/0ef433c69254b9c3e2f93043a8ab72cfeba7dacf))

### Documentation

- Record graphql bigint lessons
  ([`628cf95`](https://github.com/TimKleindick/general_manager/commit/628cf95e46c2f21d552d0928f84b1e1c795bcc2a))


## v0.36.2 (2026-03-30)

### Bug Fixes

- Address measurement review follow-ups
  ([`bb6c608`](https://github.com/TimKleindick/general_manager/commit/bb6c608ff2cf944cd76e9649df6d021ad76a63ab))

- Support offset measurement units
  ([`ff83ef8`](https://github.com/TimKleindick/general_manager/commit/ff83ef8ee9dddd7193c787fc87fd8077f050b6e8))


## v0.36.1 (2026-03-30)

### Bug Fixes

- Support compound measurement units
  ([`2aea8d4`](https://github.com/TimKleindick/general_manager/commit/2aea8d4d65f857e6feddc73a7fb2b630bccba6ab))

### Refactoring

- Avoid requantizing measurement display units
  ([`90daa3a`](https://github.com/TimKleindick/general_manager/commit/90daa3a3aa02e664c27b86975152edc04198c2ab))

- Rename measurement parser magnitude variable
  ([`5cec220`](https://github.com/TimKleindick/general_manager/commit/5cec22069562e9765a5dfdc88475e7a84beebe01))


## v0.36.0 (2026-03-30)

### Bug Fixes

- Harden mutation permission defaults
  ([`4087278`](https://github.com/TimKleindick/general_manager/commit/40872785420e17affeab7edb203116a460aba752))

- Tighten permission docs and validation
  ([`00c024b`](https://github.com/TimKleindick/general_manager/commit/00c024bfff9dc4ce5016bda5f92a5df20bd578c6))

### Documentation

- Add practical permission examples
  ([`bd19d59`](https://github.com/TimKleindick/general_manager/commit/bd19d59ba6a6734e7ab2651dbe38fc3e12301a9b))

### Features

- Add permission read observability
  ([`de5f177`](https://github.com/TimKleindick/general_manager/commit/de5f177fdcd1423ded6033f7dddf1f4c1a710d56))

- Split manager-based permission semantics
  ([`4a8dca5`](https://github.com/TimKleindick/general_manager/commit/4a8dca50ba3c3123ed83ae0fcad8301791122e16))


## v0.35.1 (2026-03-29)

### Bug Fixes

- Guard orm audit attribution
  ([`ed4efd4`](https://github.com/TimKleindick/general_manager/commit/ed4efd4fab83b3d3a39773088544d16e232b9f16))

- Keep GeneralManager change attribution in history only
  ([`7ec1ad0`](https://github.com/TimKleindick/general_manager/commit/7ec1ad0b1f3cf0bcf39c025b2e1c7cf2b94a4ac5))


## v0.35.0 (2026-03-29)

### Documentation

- Document _adjustmentMethod for complex factory data
  ([`3b614fc`](https://github.com/TimKleindick/general_manager/commit/3b614fc5c4ddbb840e4dbbdb002c5380ea448cda))

- Patch InterfaceBase in unit tests to resolve metaclass conflict with OrmInterfaceBase
  ([`297a58a`](https://github.com/TimKleindick/general_manager/commit/297a58a7fde8ad4432e5f0ba9d5d3fb6ed7d5ff5))

### Features

- **graphql**: Support custom schema directives
  ([`8e7bfd2`](https://github.com/TimKleindick/general_manager/commit/8e7bfd2fa0328b026f98cf4d6546f908a613c9ac))


## v0.34.0 (2026-03-19)

### Bug Fixes

- Harden remote request validation
  ([`256642e`](https://github.com/TimKleindick/general_manager/commit/256642ece01ce40601bbf230006e1d78cbac1a95))

- Preserve request bucket cache state
  ([`85b8c38`](https://github.com/TimKleindick/general_manager/commit/85b8c38eff3ec86bfbec433af210d5302e47ecd7))

- Tighten request invalidation flows
  ([`439ed20`](https://github.com/TimKleindick/general_manager/commit/439ed2050a699a36b8377b55b1f3d0951b11229f))

- **remote-manager**: Harden api and invalidation paths
  ([`4818947`](https://github.com/TimKleindick/general_manager/commit/481894792dda76ac60f2200984ec658cd2d012c2))

- **request**: Harden transport and invalidation edge cases
  ([`2e2d7ec`](https://github.com/TimKleindick/general_manager/commit/2e2d7ecbeb3eae37574eb2ca3081e8d2f0f0e319))

- **request-interface**: Enhance identifier handling and validation in API configurations
  ([`c140521`](https://github.com/TimKleindick/general_manager/commit/c1405211081d977ddcd704a7d55019d31b269623))

- **request-interface**: Implement request query cache invalidation and enhance dependency
  management
  ([`88a58c3`](https://github.com/TimKleindick/general_manager/commit/88a58c3596f47bb2a8f9b2b33d68ad5159a425ac))

- **request-interface**: Preserve mutation and request state
  ([`9041d11`](https://github.com/TimKleindick/general_manager/commit/9041d1191a14af97e575d371a8c5814e928a8447))

### Documentation

- Enhance request interface with cloning and websocket invalidation tests
  ([`2012bcb`](https://github.com/TimKleindick/general_manager/commit/2012bcb113c3b3ed10391d4a738a35ed217dbaec))

- **request-interface**: Refine guidance and lessons
  ([`38eb452`](https://github.com/TimKleindick/general_manager/commit/38eb45207d10ce53d7b8a83bafd9cc852f418571))

### Features

- Add remote manager interface
  ([`05998ed`](https://github.com/TimKleindick/general_manager/commit/05998ed3083039f69cdf9dd470db0af6cb5c6344))

- Add RequestInterface and related request handling capabilities
  ([`34b17a0`](https://github.com/TimKleindick/general_manager/commit/34b17a0818259c0661a0e8aed9d9cce879d81dd6))

- Harden request transport path
  ([`05ebe26`](https://github.com/TimKleindick/general_manager/commit/05ebe26cbfd87ba81e00c923d758eea61c95adde))

- Redesign request interface
  ([`9da30e6`](https://github.com/TimKleindick/general_manager/commit/9da30e6cdba69d3eb1f6d87bfb955c784c74437c))


## v0.33.0 (2026-03-12)

### Bug Fixes

- Address mypy and coverage regressions
  ([`21745aa`](https://github.com/TimKleindick/general_manager/commit/21745aa58b3ff1ae987ba932c1980703179ccdd5))

- Route reverse descriptors through shared resolver
  ([`3bd2c4d`](https://github.com/TimKleindick/general_manager/commit/3bd2c4d9bc290661436612bed87db2be98e91f64))

- Stabilize swappable auth existing-model relations
  ([`b3050e0`](https://github.com/TimKleindick/general_manager/commit/b3050e0cea12cfbe223a14726ed7aa19f4d853a9))

### Chores

- Capture manager import lessons
  ([`b52c59a`](https://github.com/TimKleindick/general_manager/commit/b52c59ad84e7045f715f0f7fa38614e823659e3f))

### Features

- Auto-import manager classes in django shell
  ([`b9e2f7b`](https://github.com/TimKleindick/general_manager/commit/b9e2f7bb178b9f130cc3b6a289919dbce193117e))


## v0.32.4 (2026-03-11)

### Bug Fixes

- Guard invalidated managers
  ([`e2a5837`](https://github.com/TimKleindick/general_manager/commit/e2a583733f76daccf1d7c8b07de4bcf9fb7fa088))

- Update GeneralManager lifecycle semantics and remove deprecated deactivate method
  ([`c245fc5`](https://github.com/TimKleindick/general_manager/commit/c245fc586013231d5868d9c1ab401d03dc4adb9c))


## Unreleased

### Documentation

- Document the current manager lifecycle contract for `ExistingModelInterface` and top-level upgrade notes: `update()` now refreshes and returns the same manager instance, while `delete()` invalidates that manager instance for later reads, including soft-delete flows backed by `is_active`.

## v0.32.3 (2026-03-11)

### Bug Fixes

- Align migration typing with ci
  ([`0183625`](https://github.com/TimKleindick/general_manager/commit/0183625153950b3d8ccecb4a6798ae16162b9e42))

- Remove obsolete migration noqa
  ([`24001ef`](https://github.com/TimKleindick/general_manager/commit/24001ef569f7d4e3a78a63017ce7fa8ea0b0a18b))

- Resolve ci mypy regressions
  ([`e3cd38d`](https://github.com/TimKleindick/general_manager/commit/e3cd38db56cf326ab420348f931181a38babbfb3))

- Restore mypy compliance
  ([`c4a5913`](https://github.com/TimKleindick/general_manager/commit/c4a59131b76a4e382818da744b42c85f483336b4))

### Continuous Integration

- Enforce mypy in lint workflow
  ([`a9a5157`](https://github.com/TimKleindick/general_manager/commit/a9a5157804dc38e50c61b824d3abd5c6b95f0753))

- Install mypy in development tooling
  ([`c9e25cf`](https://github.com/TimKleindick/general_manager/commit/c9e25cf8d7b09dfeb238f8c69daf9e55c5ad20b4))


## v0.32.2 (2026-03-09)

### Bug Fixes

- Bump Django and sqlparse to patched versions
  ([`eb32a88`](https://github.com/TimKleindick/general_manager/commit/eb32a88dffc7463ced3673825e30483c6e4c9511))


## v0.32.1 (2026-03-09)

### Bug Fixes

- Split graphql.py, fix cache key serialisation, add retry jitter
  ([`78076aa`](https://github.com/TimKleindick/general_manager/commit/78076aaa0732c2a5bd21f131cccd088260dadab6))


## v0.32.0 (2026-03-08)

### Bug Fixes

- Make swappable auth fixtures unique
  ([`7e31034`](https://github.com/TimKleindick/general_manager/commit/7e310348dcc6c6494b861bf8bdeb4f049fb58725))

- Tighten swappable auth manager coverage
  ([`10da2e0`](https://github.com/TimKleindick/general_manager/commit/10da2e0f012bf123cc5e97fbe927db33803edb33))

- Update password factory to generate a random string of fixed length
  ([`64b94fe`](https://github.com/TimKleindick/general_manager/commit/64b94fef971349e1568d856495496e749006f0d0))

### Features

- Support swappable auth user managers
  ([`c57ed13`](https://github.com/TimKleindick/general_manager/commit/c57ed13ce6ee9c150256c70d699369d11d3fbf9d))

### Testing

- Tighten startup ordering coverage
  ([`a482bdf`](https://github.com/TimKleindick/general_manager/commit/a482bdfe2cd299bb7c10503b5dc0457ffdbbc861))


## v0.31.0 (2026-03-06)

### Bug Fixes

- Address remaining workflow review comments
  ([`18eb430`](https://github.com/TimKleindick/general_manager/commit/18eb4300baef2c36cf4719bfa22bbd0514a8c2dc))

- Address workflow PR review comments
  ([`e1a992d`](https://github.com/TimKleindick/general_manager/commit/e1a992de10b24c6b521cea46d96ee3d8893953d6))

- Harden workflow execution semantics
  ([`4a78138`](https://github.com/TimKleindick/general_manager/commit/4a78138222cd8ecdfac5f576e2a852aabafa9553))

### Documentation

- Clarify workflow engine semantics
  ([`78cd232`](https://github.com/TimKleindick/general_manager/commit/78cd2320cc10aaf7ca8604098107179b393a493f))

- **workflow**: Add production setup and operations guides
  ([`adfc99d`](https://github.com/TimKleindick/general_manager/commit/adfc99dbb2840957e8ab8f35eaae81c0639a2495))

### Features

- **workflow**: Add durable outbox and Celery-backed production workflow engine
  ([`6252d7a`](https://github.com/TimKleindick/general_manager/commit/6252d7aa41ef585d235d4a9f814ebf97161c146a))

- **workflow**: Harden engine for mission-critical load
  ([`5e31b84`](https://github.com/TimKleindick/general_manager/commit/5e31b849589119364c04d9db3612b6117ab79521))


## v0.30.3 (2026-03-04)

### Bug Fixes

- Enhance type hints for buckets and GraphQL utilities
  ([`922af64`](https://github.com/TimKleindick/general_manager/commit/922af646b6c7b8b1a1a2d3bf293cea833ff4d081))

- Remove redundant import of GroupBucket in type checking block
  ([`b47e242`](https://github.com/TimKleindick/general_manager/commit/b47e242a52295f9247d759bf0a01545ca8bcb844))

- Update type hints for queryset and general_manager_class in GraphQL class
  ([`33090c5`](https://github.com/TimKleindick/general_manager/commit/33090c59655aba8b85caaabb1987838d3e971174))


## v0.30.2 (2026-03-01)

### Bug Fixes

- Ensure deterministic ordering of sets in dependency identifier serialization
  ([`7ea0bf5`](https://github.com/TimKleindick/general_manager/commit/7ea0bf5aac295a784649f8497ccc3c823677afbd))

- Handle malformed literals in parse_dependency_identifier and skip in cache invalidation
  ([`4e5a2b4`](https://github.com/TimKleindick/general_manager/commit/4e5a2b4a20317751c0f2fabc5f97ffcb0949b476))

- Improve dependency identifier serialization and parsing for caching
  ([`6d11a66`](https://github.com/TimKleindick/general_manager/commit/6d11a665b74042f56b7db7211879fb78c44d8291))


## v0.30.1 (2026-03-01)

### Bug Fixes

- Input value resolution for dependent fields in CalculationInterface
  ([`0ce6017`](https://github.com/TimKleindick/general_manager/commit/0ce6017ece2eacb506cc064593def9b191019304))


## v0.30.0 (2026-03-01)

### Bug Fixes

- Input handling and validation logic across various components
  ([`1c5cb3c`](https://github.com/TimKleindick/general_manager/commit/1c5cb3cca8437403e2501405f904c2a39d98d915))

### Documentation

- **permission**: Add global default permissions configuration for ManagerBasedPermission
  ([`cefbf08`](https://github.com/TimKleindick/general_manager/commit/cefbf08fb8efaa4edd220ef817f9f10f8dfaf589))

### Features

- Add week_end and quarter_end frequency options to DateRangeDomain
  ([`89908d7`](https://github.com/TimKleindick/general_manager/commit/89908d76ff1f9d754e6114d348192df169fc27b2))

- Enhance Input handling and add new calculation interfaces
  ([`71f6d96`](https://github.com/TimKleindick/general_manager/commit/71f6d96703f9e3b488a0037a2693969c3a6d637a))

- Enhance input handling by honoring explicit empty dependencies and prevent named parameter
  duplication in callable invocation
  ([`f125f86`](https://github.com/TimKleindick/general_manager/commit/f125f86370c477b99ee867114dbb2cfe8870cbe4))

- Enhance NumericRangeDomain iteration to include float endpoints and add tests for inclusive
  behavior
  ([`ef81f82`](https://github.com/TimKleindick/general_manager/commit/ef81f822d36504ba8a59ab310ed4bb20249d6b55))

- Enhance NumericRangeDomain to handle float rounding errors and improve _invoke_callable to avoid
  duplicating variadic arguments
  ([`127fc18`](https://github.com/TimKleindick/general_manager/commit/127fc1844341edeee8e19539d5ef57b287db19ef))

- Improve input handling by ignoring variadic callable dependencies and enhance validation logic
  ([`6c1e56d`](https://github.com/TimKleindick/general_manager/commit/6c1e56d351bf2173e8b6e3439c79f52a6e49b3c7))

### Testing

- Add daily, week_end, quarter_end, and year_end frequency options to DateRangeDomain tests
  ([`92c3f9f`](https://github.com/TimKleindick/general_manager/commit/92c3f9f5747271654d3ac526393113b11851f5c3))


## v0.29.2 (2026-02-28)

### Bug Fixes

- **permission**: Enhance ManagerBasedPermission to support configurable default permissions
  ([`cd4ee9a`](https://github.com/TimKleindick/general_manager/commit/cd4ee9a6b3d338f9bf139d5b451e2ff55687bdfd))

- **permission**: Implement __init_subclass__ for default CRUD permissions in ManagerBasedPermission
  ([`3c4e65b`](https://github.com/TimKleindick/general_manager/commit/3c4e65bcaa0e06c831a6458f60980bd2e2d91f32))

- **permission**: Update ManagerBasedPermission attributes to ClassVar
  ([`a83f078`](https://github.com/TimKleindick/general_manager/commit/a83f078df0db85c26d59ba34726afb74137e8ccc))


## v0.29.1 (2026-02-17)

### Bug Fixes

- **graphql**: Expose includeInactive only for soft-delete managers
  ([`82c3b99`](https://github.com/TimKleindick/general_manager/commit/82c3b990ceb4f9844131d8d0c6bbc512940b93eb))


## v0.29.0 (2026-02-05)

### Bug Fixes

- Raise when historical lookup misses
  ([`52f78be`](https://github.com/TimKleindick/general_manager/commit/52f78be5086aaa5cecb93edf3133f09c6bdc3efd))

- Scope history lookup by pk
  ([`ff52a41`](https://github.com/TimKleindick/general_manager/commit/ff52a41bf079f87a9f2662ef8cb098b824b7c103))

### Features

- Add search_date to filter
  ([`739f9c9`](https://github.com/TimKleindick/general_manager/commit/739f9c9590539a90b04fe501f3a6091f26eb70d9))


## v0.28.0 (2026-02-03)

### Bug Fixes

- Clear GeneralManager GraphQL view in test URL cleanup
  ([`88bf1d4`](https://github.com/TimKleindick/general_manager/commit/88bf1d43febe99cf3c08380c5f5b77225630766a))

- Harden orl startup and migrations
  ([`b6d42bd`](https://github.com/TimKleindick/general_manager/commit/b6d42bd23ce4436c3f0ca5a8ba7b3a1a161d1f56))

- Stabilize docker services and update grafana dashboard units
  ([`963b68e`](https://github.com/TimKleindick/general_manager/commit/963b68ef05b20d0536421e07ac5f8fb510157ecf))

- Stabilize orl docker and test setup
  ([`d602edd`](https://github.com/TimKleindick/general_manager/commit/d602edde085d840cad21fcad9c0f6eee1243d9d9))

- Update foreign key on crewmember role to use PROTECT on deletion; normalize ship status handling;
  ensure log directory exists; adjust setuptools package inclusion
  ([`a26f307`](https://github.com/TimKleindick/general_manager/commit/a26f307afdbf895c51daa85addb91aee868f78bb))

- **orl**: Adjust nginx exporter flag
  ([`555aaac`](https://github.com/TimKleindick/general_manager/commit/555aaacd1cda3ec0ec4997ccf9dd80a9d95cc4ce))

- **orl**: Declare packages for setuptools
  ([`a11114c`](https://github.com/TimKleindick/general_manager/commit/a11114cd5cfb7eb7085c71c141c12474e94d066e))

- **orl**: Scrape Prometheus via /prometheus prefix
  ([`6fc6699`](https://github.com/TimKleindick/general_manager/commit/6fc66994f3106189bc03f2ad1ed03fe574e64fb3))

- **orl**: Stabilize docker dev stack and migrations
  ([`42ea858`](https://github.com/TimKleindick/general_manager/commit/42ea8581ad1d3b9319820425835332aa17d83935))

### Chores

- Add GraphQL metrics configuration to environment example
  ([`2833bd6`](https://github.com/TimKleindick/general_manager/commit/2833bd612ea2181921cc2128343a624e866f2fce))

- Bump typing-extensions and dev deps
  ([`7e621a4`](https://github.com/TimKleindick/general_manager/commit/7e621a413806467fea7652d58817f4bb8d9dd152))

- Move example website into its own folder
  ([`c4222a0`](https://github.com/TimKleindick/general_manager/commit/c4222a0a65df641b27fda50c82de405c9b070b09))

- Update mkdocs configuration to enable external module loading and adjust navigation
  ([`077cf3f`](https://github.com/TimKleindick/general_manager/commit/077cf3fbd5b244b8753dc5f5797cc1059dd0b535))

- **orl**: Align with github branch content
  ([`4fbb5b8`](https://github.com/TimKleindick/general_manager/commit/4fbb5b884a1d89bb9776a0e821951eda7a9c6ac2))

- **orl**: Deployment notes + compose hardening + ignore task.md
  ([`b1b524b`](https://github.com/TimKleindick/general_manager/commit/b1b524b0abf52b081adc850d7a04d233989e5f49))

### Documentation

- Document GraphQL metrics and add to nav
  ([`7ef84ee`](https://github.com/TimKleindick/general_manager/commit/7ef84ee58a34a78e6f6b8b73dfef19d735fb13a8))

### Features

- Add GraphQL metrics backend and view instrumentation
  ([`c3d0f62`](https://github.com/TimKleindick/general_manager/commit/c3d0f624473ca81950d33f739ae76e4f83e9f274))

- Enhance Docker setup and entrypoint for Meilisearch, improve Celery task handling
  ([`b62236f`](https://github.com/TimKleindick/general_manager/commit/b62236f8adf6d22407d20a202f0b00764bb17419))

- **orl**: Add GraphQL Grafana dashboard
  ([`945b116`](https://github.com/TimKleindick/general_manager/commit/945b116824d03a3e2ac22d15340a03e5520f23ef))

- **orl**: Add observability stack + dashboards
  ([`b54718e`](https://github.com/TimKleindick/general_manager/commit/b54718eaceeb2fd4a8f5a39030ee5e73a7ae30e6))

- **orl**: Add Outer Rim Logistics example app
  ([`0b7a353`](https://github.com/TimKleindick/general_manager/commit/0b7a35313b12b5c34c030cb62cb72b6863cb25c0))

- **orl**: Enable GraphQL metrics and configure backend settings
  ([`7b60938`](https://github.com/TimKleindick/general_manager/commit/7b6093832e473637e5ea0914019ea008167f8623))

- **orl**: Enable ORL search + reindex behavior
  ([`2561520`](https://github.com/TimKleindick/general_manager/commit/25615201f0725ce49dce1db6e578645f82d7e8b8))

- **orl**: Enable pg_stat_statements metrics
  ([`5c27bc6`](https://github.com/TimKleindick/general_manager/commit/5c27bc67d82305731cc0bbd74f43efededd6e551))

- **orl**: Export celery task metrics
  ([`dfb4ce9`](https://github.com/TimKleindick/general_manager/commit/dfb4ce972d3fce0d604a3d769147b3a48490f648))

- **orl**: Implement bulk seeding command and enhance factory utilities for ORL
  ([`1a1ab2b`](https://github.com/TimKleindick/general_manager/commit/1a1ab2b08dea96c50a1c29c1926445e9c3c63ff7))

- **orl**: Update nginx proxy/logging + exporter status
  ([`4de60c7`](https://github.com/TimKleindick/general_manager/commit/4de60c766d006e94f63fe096f7a6b051caf13a61))

### Testing

- Add GraphQL metrics coverage
  ([`2708aa2`](https://github.com/TimKleindick/general_manager/commit/2708aa2c2cb81ad5d6cc8a65dee8e06366226eae))

- Add unit test for auto reindex search on GraphQL path
  ([`3581b35`](https://github.com/TimKleindick/general_manager/commit/3581b3531b47f7ec850ef213dd2bb6f062af217b))

- Add unit tests for GraphQL metrics and Meilisearch backend functionality
  ([`8422391`](https://github.com/TimKleindick/general_manager/commit/8422391cceb415549cf34a479e7cc85065a4d00f))

- Assert auto reindex skip
  ([`de7a65e`](https://github.com/TimKleindick/general_manager/commit/de7a65ea525e44b8546d0ec877406e2404e44138))


## v0.27.1 (2026-02-01)

### Bug Fixes

- Enhance test coverage
  ([`b3ec343`](https://github.com/TimKleindick/general_manager/commit/b3ec3432c1127cad0e4125adaa80e46481a9f23f))

- Handle None search_date in OrmHistoryCapability filter
  ([`ef1f4ac`](https://github.com/TimKleindick/general_manager/commit/ef1f4ac5a5de7de80d3e4d204f958bb8a87b1a8f))

- Historical record retrieval in OrmHistoryCapability and add comprehensive tests
  ([`0f81cd8`](https://github.com/TimKleindick/general_manager/commit/0f81cd891a09300fec3ce141c45c0d58bb7aa007))

### Documentation

- Improved search tutorial & documentation
  ([`be49ae9`](https://github.com/TimKleindick/general_manager/commit/be49ae92e36ce49b48f9222dd1765b0b3b852ffb))

- Update Meilisearch version in search tutorial to v1.34.0
  ([`d74ecb5`](https://github.com/TimKleindick/general_manager/commit/d74ecb5b25e131715d9f365c8b37f07ebeb762f6))


## v0.27.0 (2026-01-25)

### Bug Fixes

- Align meilisearch client usage in ci
  ([`f02228e`](https://github.com/TimKleindick/general_manager/commit/f02228e1616008869634b82042583d487a043512))

- Avoid async import for inline indexing
  ([`8102cc5`](https://github.com/TimKleindick/general_manager/commit/8102cc53aba3c501b2e859bfe579a7e5fcf7ea37))

- GraphQL search with total counts and permission filters
  ([`3a21ed8`](https://github.com/TimKleindick/general_manager/commit/3a21ed8389545adb1beeb1966f232fc7cd825942))

- Search backend behavior and graphql permission handling
  ([`251b2ab`](https://github.com/TimKleindick/general_manager/commit/251b2ab679a991e2f6814a34f3aebcbec1ceefc5))

- Support new meilisearch client search signature
  ([`923223b`](https://github.com/TimKleindick/general_manager/commit/923223b3683b32ec671731d78232a0d233283fec))

### Chores

- Pin meilisearch image and constrain celery
  ([`5256033`](https://github.com/TimKleindick/general_manager/commit/5256033854f6ac24f9f5e734ee636e3e73b32a78))

### Continuous Integration

- Run meilisearch in test workflow
  ([`c238ea0`](https://github.com/TimKleindick/general_manager/commit/c238ea08c00dbe27c9f913c7fc04e8fe6b5bfd8c))

### Documentation

- Add missing docstrings
  ([`7e48eac`](https://github.com/TimKleindick/general_manager/commit/7e48eac81a61452df317d4e375d3132fa9ed860a))

- Add search ADR
  ([`fa020e5`](https://github.com/TimKleindick/general_manager/commit/fa020e5a0e4cd33a8a6a896a9d7e8f47a7d610fb))

- Add search documentation
  ([`f638cae`](https://github.com/TimKleindick/general_manager/commit/f638cae642216df4f9af220165147b44895b7be2))

- Expand search concept notes
  ([`a47d142`](https://github.com/TimKleindick/general_manager/commit/a47d142a54ceea69ae6a73f78260a06bf0792193))

- Update search docs and ADR
  ([`97cd76e`](https://github.com/TimKleindick/general_manager/commit/97cd76ef0f69436ad7fea467c76da6bd8ccfc66b))

### Features

- Add dev search backend
  ([`ba0223f`](https://github.com/TimKleindick/general_manager/commit/ba0223f383633b12e0ebb27d9eb63dbdd935c3b6))

- Add graphql search query
  ([`eda52b3`](https://github.com/TimKleindick/general_manager/commit/eda52b302b0b3d7ee33bc0c079319dcccf85298b))

- Add masking for sensitive backend settings and improve error handling in Meilisearch task polling
  ([`f8a433c`](https://github.com/TimKleindick/general_manager/commit/f8a433cd082d116dc9f148457fd1e291154f0ea1))

- Add meilisearch adapter and backend stubs
  ([`676b099`](https://github.com/TimKleindick/general_manager/commit/676b099b3ce9cfc235b4994e77f252cb4f2ec94d))

- Add search core indexer and backends
  ([`c7b008f`](https://github.com/TimKleindick/general_manager/commit/c7b008fc58f6c0e2b2f651ce6ef5de6195b19f32))

- Add search core protocol and config
  ([`3a6f0d3`](https://github.com/TimKleindick/general_manager/commit/3a6f0d3b1b74160a23b47d35a9ce17ff1bd7b2b4))

- Add search indexer and signal hooks
  ([`fd7d021`](https://github.com/TimKleindick/general_manager/commit/fd7d02149ef6de2b9f1e881486cd2ede57f4193f))

- Enhance error handling and task polling in Meilisearch backend
  ([`ab41284`](https://github.com/TimKleindick/general_manager/commit/ab41284355b5f2f5ded56113910429931c13cab0))

- Enhance graphql search filters and sorting
  ([`b5393f5`](https://github.com/TimKleindick/general_manager/commit/b5393f516170b39733b04ba983dbb577741a1e1b))

- Expose search helpers in public API
  ([`6666676`](https://github.com/TimKleindick/general_manager/commit/6666676b112360d76db633753a12112c435b6679))

- Implement get_or_create_index method in Meilisearch backend and update masking for backend
  settings
  ([`f64dc04`](https://github.com/TimKleindick/general_manager/commit/f64dc04826cecf6f9bd33ed9586a2cf713d40bc9))

- Normalize document IDs in Meilisearch backend and update tests
  ([`a440b3a`](https://github.com/TimKleindick/general_manager/commit/a440b3a188ea428b5582457a0ea7f12930fb97b5))

- Wire search backend registry
  ([`3a131ff`](https://github.com/TimKleindick/general_manager/commit/3a131ff9715b902b90c4528bf1f2cc63aa3f9425))

### Refactoring

- Move search exports into search module
  ([`7a31213`](https://github.com/TimKleindick/general_manager/commit/7a3121352903b3110cf1ee1bdaafdce87add0886))

- Test documentation and formatting across multiple test files
  ([`7e48eac`](https://github.com/TimKleindick/general_manager/commit/7e48eac81a61452df317d4e375d3132fa9ed860a))

### Testing

- Add async search integration and cleanup
  ([`3f1a3da`](https://github.com/TimKleindick/general_manager/commit/3f1a3da59fd07629aa099e88cc59e338a2e9c6ab))

- Add graphql search coverage
  ([`4c3c2f7`](https://github.com/TimKleindick/general_manager/commit/4c3c2f78b996c11819a01cd298f6788fb0527cad))

- Add integration tests for async task dispatching and error handling in search backend
  ([`b71bc41`](https://github.com/TimKleindick/general_manager/commit/b71bc41402968053cd9b47a04861c3a0b61fff24))

- Add integration tests for GraphQL search functionality
  ([`b6d0703`](https://github.com/TimKleindick/general_manager/commit/b6d070389905e10550a9638df6105ce9012e6966))

- Add meilisearch integration coverage
  ([`b91712f`](https://github.com/TimKleindick/general_manager/commit/b91712f7e8cd20a042d4b3f0a67b079f7486f001))

- Add search unit coverage
  ([`ee69d45`](https://github.com/TimKleindick/general_manager/commit/ee69d455ac033cae63c5074c282008813c5e7785))

- Add tests for GraphQL error handling and Meilisearch backend timeout
  ([`4b77090`](https://github.com/TimKleindick/general_manager/commit/4b77090f322c1a8631fc6c9dc82150b117d1a8f7))

- Add tests for Meilisearch backend document payload and filter expression
  ([`d887bf6`](https://github.com/TimKleindick/general_manager/commit/d887bf6c590e9fe0ddd2df8a23cd4102187dfed2))

- Add unit tests for GraphQL helpers, Meilisearch backend, and search utilities
  ([`f8abd03`](https://github.com/TimKleindick/general_manager/commit/f8abd03e4bdf7a9e20bb01e3be9d6e79793da61d))

- Cover search async and command
  ([`d039e9f`](https://github.com/TimKleindick/general_manager/commit/d039e9f8bb0d82b5a9d9d29cc4fd202230a4d43e))

- Expand graphql search integration coverage
  ([`e48c472`](https://github.com/TimKleindick/general_manager/commit/e48c472570ba589009f5fbaf7c1bcdd09df9a285))

- Implement task waiting mechanism in Meilisearch backend
  ([`0cdc88d`](https://github.com/TimKleindick/general_manager/commit/0cdc88d9c0ff4479a454175e7c6d7e38972f94a9))

- Update public api snapshot
  ([`a6714ff`](https://github.com/TimKleindick/general_manager/commit/a6714ff4e1e2f6759b7da6f2853ec257eaa52ff0))


## v0.26.1 (2026-01-23)

### Bug Fixes

- Update Django version to 5.2.10 in dependencies
  ([`28c2b53`](https://github.com/TimKleindick/general_manager/commit/28c2b53f63bc1b89dca3079cdd78030e9545b89b))


## v0.26.0 (2026-01-21)

### Bug Fixes

- Update import path for atomic transaction in SyncDataRelationResolutionTests
  ([`440007c`](https://github.com/TimKleindick/general_manager/commit/440007c2d208de66c844c40efad465aa10e3f7ab))

### Documentation

- Add section on startup hooks in tests with usage examples
  ([`46dd881`](https://github.com/TimKleindick/general_manager/commit/46dd8819ebe5729771a0a659025c2815b5bf6362))

- Enhance read-only interface to support nested foreign-key lookups during data synchronization
  ([`dbb8d6a`](https://github.com/TimKleindick/general_manager/commit/dbb8d6a5691fe15f97d1f97d64fa1440c12ffccf))

### Features

- Add run_registered_startup_hooks function to execute startup hooks for managers and interfaces
  ([`33562d0`](https://github.com/TimKleindick/general_manager/commit/33562d06a336863d75f63fc1c46e0faca42e3e29))

- Implement nested foreign-key lookups in ReadOnlyManagementCapability and add corresponding
  integration tests
  ([`8a5c19e`](https://github.com/TimKleindick/general_manager/commit/8a5c19e5bf71415937faabed65e22a58b1286996))


## v0.25.0 (2025-12-18)

### Bug Fixes

- Add duplicate detection for MeasurementField value_attr mappings in ReadOnlyManagementCapability
  ([`a7042f3`](https://github.com/TimKleindick/general_manager/commit/a7042f39aa04eed76f185db0db9396021d99a790))

- Correct type hint for startup_hook_dependency_resolver in ReadOnlyManagementCapability
  ([`54a5990`](https://github.com/TimKleindick/general_manager/commit/54a59906673f034cdc080630552f276fd0e4f2c0))

- Enhance error handling during readonly instance save operations
  ([`ec61675`](https://github.com/TimKleindick/general_manager/commit/ec616759c3fb7aa0ea7f79a4d967b8ec7c1077bd))

- Improve dependency ordering in startup hooks
  ([`24bf809`](https://github.com/TimKleindick/general_manager/commit/24bf809be56389994308d13c8ec72ed50fb1269e))

- Normalize related values before setting many-to-many relationships in ReadOnlyManagementCapability
  ([`9dab070`](https://github.com/TimKleindick/general_manager/commit/9dab07032cf8c1c87f23931f50092c51c394e130))

- Prevent duplicate entries in resolver_map for GeneralManagerTransactionTestCase
  ([`bc4f73a`](https://github.com/TimKleindick/general_manager/commit/bc4f73a8f841170ff1fd13e11dc4f4b293a0cc1f))

- Remove unused startup_hook_dependency_resolver in ReadOnlyManagementCapability
  ([`2fcd96f`](https://github.com/TimKleindick/general_manager/commit/2fcd96f59126f7a1401037286223c9eb13f4a0a3))

- Update ReadOnlyManagementCapability to handle non-concrete fields and enhance measurement field
  synchronization tests
  ([`3e83835`](https://github.com/TimKleindick/general_manager/commit/3e838357c7df5cfba8fd0f4dd682c51a3faf9c78))

- Update type hint for interfaces parameter in order_interfaces_by_dependency to Sequence
  ([`ff71672`](https://github.com/TimKleindick/general_manager/commit/ff7167219fca16652a94473a56334e47d0ce9504))

### Documentation

- Add support for custom ordering of startup hooks with dependency resolvers
  ([`74e70c4`](https://github.com/TimKleindick/general_manager/commit/74e70c4f1096d41a8b8e956d818ac794bf77a577))

### Features

- Enhance ReadOnlyManagementCapability with dependency resolution for startup hooks and improve
  related interface handling
  ([`41293a5`](https://github.com/TimKleindick/general_manager/commit/41293a59ee67be3d6d1dae6cb344f0189ee0694c))

### Testing

- Add unit tests for startup hook dependency resolver and error handling
  ([`f3ebcd5`](https://github.com/TimKleindick/general_manager/commit/f3ebcd5e90b63bdeaeb96d60743b034a677d3e76))

- For logger resolution and related interface synchronization in ReadOnlyManagementCapability
  ([`f32f3c5`](https://github.com/TimKleindick/general_manager/commit/f32f3c5d874d3884723b7381e8df69f4911e8908))

- Update ReadOnly interface tests to include relation lookup scenarios and enhance sync
  functionality
  ([`f4e9b31`](https://github.com/TimKleindick/general_manager/commit/f4e9b31176a5fecb7328689e7764979c8f4ade8d))


## v0.24.3 (2025-12-17)

### Bug Fixes

- Refactor unique constraint handling in MeasurementField to support remapping of fields and
  includes
  ([`2aedb00`](https://github.com/TimKleindick/general_manager/commit/2aedb0086fd383f2c9d9f2a876df5a0db9758bf5))

- Unique constraint handling for MeasurementField and add related tests
  ([`2d29a1e`](https://github.com/TimKleindick/general_manager/commit/2d29a1ee6d0a4dc58d36482262f1e73664ec06aa))

### Documentation

- Remove unnecessary whitespace in MeasurementField and related tests
  ([`a29a2ac`](https://github.com/TimKleindick/general_manager/commit/a29a2ac83a1be6f7f3528d2a1fda8b844707e569))

### Testing

- Add unique constraint test for MeasurementField remapping
  ([`76d23c8`](https://github.com/TimKleindick/general_manager/commit/76d23c89902bed2433c0fbd5a0b6a2476376ec33))


## v0.24.2 (2025-12-15)

### Bug Fixes

- Correct dimensionless unit handling in Measurement class for multiplication and division
  operations
  ([`7757afa`](https://github.com/TimKleindick/general_manager/commit/7757afa0428b95ba1573420636cd3b36dd29315d))


## v0.24.1 (2025-12-15)

### Bug Fixes

- Handle nullable fields in get_field_value to prevent exceptions
  ([`27f1382`](https://github.com/TimKleindick/general_manager/commit/27f1382d81ac2256e06ca32ff1994217616bc2c3))

- Preserve base_unit in deconstruct method for migration compatibility
  ([`0392a68`](https://github.com/TimKleindick/general_manager/commit/0392a6839fbd2039a0b7f19cebe1e857e5010d6a))

### Testing

- Add test for nullable foreign key handling in get_field_value
  ([`7655a5e`](https://github.com/TimKleindick/general_manager/commit/7655a5e8ff2351f9d94a3da5bd015e3242a1bb8c))

- Add test to ensure deconstruct method preserves base unit and options in MeasurementField
  ([`f2292bf`](https://github.com/TimKleindick/general_manager/commit/f2292bfcacdb0972d68967e254506b003cd6a967))


## v0.24.0 (2025-11-23)

### Bug Fixes

- Bind capability instances to the interface and update setup method description
  ([`f512d35`](https://github.com/TimKleindick/general_manager/commit/f512d356ecb4a7a40b85b45e75bdeef7894a8eb7))

- Defer read-only startup hook registration based on metadata presence
  ([`82d6266`](https://github.com/TimKleindick/general_manager/commit/82d6266e9ee4a747243f217df348d38d84e315ed))

- Enhance error handling for ReadOnlyInterface binding and startup hook registration
  ([`389d3b6`](https://github.com/TimKleindick/general_manager/commit/389d3b64c953d65fd84e134bd1e1fa182f02d1e5))

- Enhance factory attribute handling by preserving Meta class attributes in
  ExistingModelResolutionCapability
  ([`b7cfd32`](https://github.com/TimKleindick/general_manager/commit/b7cfd3205f2f9a17eefe454bfe1495cd058a926a))

- Extend classPreCreationMethod type to include GeneralManagerBasisModel
  ([`e876cd4`](https://github.com/TimKleindick/general_manager/commit/e876cd40003a81949afb432f9b8afb851186f8da))

- Extend exception handling in model resolution to include ValueError
  ([`97f776a`](https://github.com/TimKleindick/general_manager/commit/97f776a72625551c9803576e4c0f1327ffc5003e))

- Improve read-only startup hook registration and error handling
  ([`2a34d75`](https://github.com/TimKleindick/general_manager/commit/2a34d75c07ea22c6d778fc6ddb343c619bfd06f8))

- Update parameter types in ReadOnlyManagementCapability for better type safety
  ([`8683daf`](https://github.com/TimKleindick/general_manager/commit/8683daf3c7330a3d8f655da6b5b6d5ad98e3be35))

### Chores

- Reorganize interfaces and tighten capability plumbing
  ([`f1071a9`](https://github.com/TimKleindick/general_manager/commit/f1071a9b46f83e2516a10c61cd01dcb507adcf49))

### Documentation

- Improve docstring clarity and add parameter descriptions for management command execution
  ([`d88fbf7`](https://github.com/TimKleindick/general_manager/commit/d88fbf794d9c6da8e128cfa5dadf0c0cb8c6e8ef))

- Introduce capability-driven interface skeletons and startup hooks
  ([`3ae0c28`](https://github.com/TimKleindick/general_manager/commit/3ae0c283d0f6e1a2001d564fa97491be34257127))

- Update documentation for capability-first approach
  ([`5514a45`](https://github.com/TimKleindick/general_manager/commit/5514a45d9b1e0e012b59ecd4463712c32a4591e8))

- Update exception type in InterfaceBase capability retrieval documentation
  ([`6d2e4ae`](https://github.com/TimKleindick/general_manager/commit/6d2e4ae22d1ea84a0a799260a146dffaa22d6d65))

### Features

- Add capability-driven startup/system check hooks
  ([`b7a2dc7`](https://github.com/TimKleindick/general_manager/commit/b7a2dc7bc267eeb88557f23e671d17d191a85edb))

- Refactor capability management and add soft delete support
  ([`378bb48`](https://github.com/TimKleindick/general_manager/commit/378bb48ac1f92130ec548d97ed8721f8b5a2357d))

### Refactoring

- Interface structure
  ([`2ace9fe`](https://github.com/TimKleindick/general_manager/commit/2ace9fe6d8e8de892ad4f542e22c1cbec3131b79))

- Remove unused imports across multiple files for cleaner code
  ([`db6695f`](https://github.com/TimKleindick/general_manager/commit/db6695f690b8d9ad0fc6dbe157190a05062610ea))

- Rename OrmPersistenceInterface and OrmWritableInterface to OrmInterfaceBase; update related
  references
  ([`06d9cd7`](https://github.com/TimKleindick/general_manager/commit/06d9cd71df94e511d535b44298f8e87461196787))

### Testing

- Add comprehensive capability infrastructure unit tests
  ([`10a2bee`](https://github.com/TimKleindick/general_manager/commit/10a2bee16e52f13ecb477d65920c21726506ff9d))

- Add tests for read-only startup hook registration based on metadata presence
  ([`627668e`](https://github.com/TimKleindick/general_manager/commit/627668ed4bd42a5a93c22c1f8c083a47550b7086))

- Add unit tests for built-in, existing-model, and calculation capabilities
  ([`10a2bee`](https://github.com/TimKleindick/general_manager/commit/10a2bee16e52f13ecb477d65920c21726506ff9d))

- Streamline test cases for enhanced interface capabilities
  ([`5cda968`](https://github.com/TimKleindick/general_manager/commit/5cda9683da0488de402e10be4c63f591ca210973))

- Update capability names and improve type assertions in tests
  ([`10a2bee`](https://github.com/TimKleindick/general_manager/commit/10a2bee16e52f13ecb477d65920c21726506ff9d))


## v0.23.0 (2025-11-07)

### Bug Fixes

- Clarify mutation return values in GraphQL class documentation
  ([`32ae206`](https://github.com/TimKleindick/general_manager/commit/32ae206fb1679aafb4fc711f2c62c661dd37a960))

- Correct type mapping for DateField and TimeField in TRANSLATION dictionary
  ([`57ae26b`](https://github.com/TimKleindick/general_manager/commit/57ae26bb2d896d1ae0df27c018c2c45d624c9fbf))

- History comment
  ([`df41788`](https://github.com/TimKleindick/general_manager/commit/df417880006690329a97cd8dcbee9f719c75ab54))

- Soft-delete functionality in all DBBasedInterface and update related tests
  ([`d29c47f`](https://github.com/TimKleindick/general_manager/commit/d29c47fa9f075fb8e26b219f1cc690f0b728f60b))

- Update deactivate method to return None instead of Self because of changed delete logic
  ([`6a026cb`](https://github.com/TimKleindick/general_manager/commit/6a026cbe3c53b141926a2adbe277df0454facf17))

- Update register call to include many-to-many fields for model history tracking
  ([`03a8b27`](https://github.com/TimKleindick/general_manager/commit/03a8b27c1df839bac0f1acf2725ccb82a3698bca))

### Documentation

- Refactor docstrings and comments for clarity and consistency across various modules
  ([`9752c87`](https://github.com/TimKleindick/general_manager/commit/9752c87157614f8ecfb8cd567efd176af2219446))

- Update documentation to reflect method renaming from deactivate to delete and clarify soft delete
  functionality
  ([`03a1afa`](https://github.com/TimKleindick/general_manager/commit/03a1afa2236a80d0ab9377e3c1168c7c6f44c3ad))

### Features

- Add historical lookup buffer to prevent racing with in-flight updates
  ([`00f4179`](https://github.com/TimKleindick/general_manager/commit/00f41792f1308be62002ed29d98f0e5b55fe65d8))

- Enhance DBBasedInterface with search date normalization and historical record retrieval
  ([`c3e1a90`](https://github.com/TimKleindick/general_manager/commit/c3e1a904b3a86fc79dafd8391976341303c1dd80))

- Rename deactivate method to delete, change default behavior from soft to hard delete and implement
  optional soft delete functionality
  ([`74c123b`](https://github.com/TimKleindick/general_manager/commit/74c123b2e14e7254f11cfe8d84fd5157efe660da))

### Refactoring

- Extract logic to get historical changes related models into a separate function
  ([`029f368`](https://github.com/TimKleindick/general_manager/commit/029f368d54bb2e8ec7f167d352081566b7e46582))

- Interface utilities and error handling
  ([`37a3687`](https://github.com/TimKleindick/general_manager/commit/37a3687286dff167a1045fc22ee3876f3be3d318))

- Remove class_flag from model field collection and set use_soft_delete in Meta class
  ([`4dd69c5`](https://github.com/TimKleindick/general_manager/commit/4dd69c5d748792cd990bfd92c8aba58386d204be))

- Remove unused search_date parameter from get_data method in interfaces
  ([`163bd9f`](https://github.com/TimKleindick/general_manager/commit/163bd9f50b6239f9ede01792f7d3d42606178945))

- Rename variables for clarity in GeneralManagerTransactionTestCase
  ([`3b4c02f`](https://github.com/TimKleindick/general_manager/commit/3b4c02f7e222de9f56f145c188df295d747a3c9e))

### Testing

- Extend unit tests
  ([`680d950`](https://github.com/TimKleindick/general_manager/commit/680d950209518da8d771795a143273b34ff9c5f7))

- Rename deactivate methods to delete and update related logic for soft delete functionality
  ([`1f099fa`](https://github.com/TimKleindick/general_manager/commit/1f099facd7fcc1763c7f7a8710fb76912272c77b))


## v0.22.0 (2025-11-02)

### Bug Fixes

- Add database alias handling for model saving in AutoFactory
  ([`8ed71b4`](https://github.com/TimKleindick/general_manager/commit/8ed71b44a15b446d7566bceb277c4e82f68d4504))

- Add MissingManagerClassError for better error handling in AutoFactory
  ([`bcaff0d`](https://github.com/TimKleindick/general_manager/commit/bcaff0d6743fe511232b7a0c249f71cf48481304))

- Add type check for instance in get_historical_instance method
  ([`052e732`](https://github.com/TimKleindick/general_manager/commit/052e7329a1e5b3ea1bd2581a6b41a1ddfeee78cf))

- Clear app cache in tearDownClass methods for better resource management
  ([`f567764`](https://github.com/TimKleindick/general_manager/commit/f56776419f6ac4fcdd941c2fc654cb27a2152f52))

- Enhance AutoFactory to handle many-to-many relationships and related values
  ([`ffaa33b`](https://github.com/TimKleindick/general_manager/commit/ffaa33be326f3526dc4a0ff614d1a51a48621133))

- Ensure model class is resolved before retrieving field type in ExistingModelInterface
  ([`27c1277`](https://github.com/TimKleindick/general_manager/commit/27c1277ffecd06ee8bf727456416c330e62fff36))

- Handle empty CharField values and improve manager instance resolution
  ([`c0f7b76`](https://github.com/TimKleindick/general_manager/commit/c0f7b7618ae77a2489577e0caf0867f6213a318c))

- Transaction handling in WritableDBBasedInterface to use context manager
  ([`826c045`](https://github.com/TimKleindick/general_manager/commit/826c045a12a76fabd2a09708313ee8842e320563))

### Documentation

- Add audit logging documentation and update navigation in MkDocs
  ([`3eda396`](https://github.com/TimKleindick/general_manager/commit/3eda3967284e6017a93a1b4a576fc6a984ab4c87))

- Add custom audit logger and permission cookbook examples, enhance audit logger analysis tutorial
  ([`156be12`](https://github.com/TimKleindick/general_manager/commit/156be125c123b9c13b8f5be8f9a6b321dde8e6e9))

- Add docstrings for existing model interface and auto factory
  ([`91b38f8`](https://github.com/TimKleindick/general_manager/commit/91b38f8b260bbb90c7677062907202178f7b217a))

- Add ExistingModelInterface documentation and examples
  ([`1e6a871`](https://github.com/TimKleindick/general_manager/commit/1e6a871cb1e30e52053448b9b9177dcc3aacf9cf))

- Add roadmap
  ([`2a45105`](https://github.com/TimKleindick/general_manager/commit/2a451053445be78db92b1b436f65fc1e88eac7df))

- Update RejectInvoicePermission to use classmethod and improve error handling
  ([`e9ccd23`](https://github.com/TimKleindick/general_manager/commit/e9ccd23ffe2644d76694af395231c85ddd9899f6))

### Features

- Add ExistingModelInterface
  ([`3d74984`](https://github.com/TimKleindick/general_manager/commit/3d7498464db1d137918d6a68995a296d15169bc1))

- Enable multiple databases to be used with database based mangers
  ([`890b78c`](https://github.com/TimKleindick/general_manager/commit/890b78cdf39316ae5d54235dce112a5c71e5741a))

- Enhance factory utilities to support GeneralManager instances and improve field value generation
  ([`4cf4b76`](https://github.com/TimKleindick/general_manager/commit/4cf4b76950ebb432e822d4f173d8d346c1e3ced5))

- Implement protocols for database interface capabilities
  ([`1be213b`](https://github.com/TimKleindick/general_manager/commit/1be213becc712bafe3ac6cec7cc64604ea3b5f98))

### Refactoring

- Simplify DatabaseInterface and splitting read and write
  ([`fd2dbc6`](https://github.com/TimKleindick/general_manager/commit/fd2dbc66feab61e691ff00d5f443ee72c2181226))

### Testing

- Add integration tests for AutoFactory with GeneralManager classes
  ([`19d6e2e`](https://github.com/TimKleindick/general_manager/commit/19d6e2e6b467fd051966c2a27bc2ee7942f7459d))

- Add integration tests for ExistingModelInterface and DatabaseInterface
  ([`83c37bc`](https://github.com/TimKleindick/general_manager/commit/83c37bc36bb6edcfb462d6a4eb809d6d57086516))

- Add unit test for MissingManagerClassError message in AutoFactoryTestCase
  ([`a8ddeda`](https://github.com/TimKleindick/general_manager/commit/a8ddeda47fa76324888865a82f82742f6e703198))

- Improve user deletion logic in tearDown method to handle None values
  ([`6bef499`](https://github.com/TimKleindick/general_manager/commit/6bef499c7a3b1027525c3bab02464e5862fa212d))

- Refactor and clean up unit tests for AutoFactory and ExistingModelInterface
  ([`28e6027`](https://github.com/TimKleindick/general_manager/commit/28e6027776d6aed993ba0e01a71e2ae730a6a68d))

- Remove user cleanup from tearDown method in AutoFactoryIntegrationTest
  ([`483b97d`](https://github.com/TimKleindick/general_manager/commit/483b97d6232a99b506f42232a6c8ea0ba8ccef0d))


## v0.21.0 (2025-10-29)

### Bug Fixes

- Implement superuser bypass for permission checks and filters
  ([`851f339`](https://github.com/TimKleindick/general_manager/commit/851f339b9085c6129451c0bd74354be8dd770f33))

- Update user identifier handling in audit logging and permission checks
  ([`809ec08`](https://github.com/TimKleindick/general_manager/commit/809ec08bdbe0e1b6be0722524279482754101aec))

### Chores

- Remove unused file_based_permission.py
  ([`6b7a497`](https://github.com/TimKleindick/general_manager/commit/6b7a4973cf042f5cbb3099a6e5055a880640933d))

### Documentation

- Add custom permission functions and superuser bypass details to permission documentation
  ([`44227df`](https://github.com/TimKleindick/general_manager/commit/44227dfdffa308751eebaf94f9fba74c5b6748ce))

### Features

- Add default file and database loggers
  ([`5c1e5d1`](https://github.com/TimKleindick/general_manager/commit/5c1e5d1b5b69d8f5d5838dff3d06cca093ec25fd))

- Add permission functions for related user fields and many-to-many relationships
  ([`8406a9f`](https://github.com/TimKleindick/general_manager/commit/8406a9f1d1c64dafc4833879ed9faf6ccc460947))

- Implement a global registry for permission functions with filters
  ([`e2c4ee2`](https://github.com/TimKleindick/general_manager/commit/e2c4ee2634094dc539d68f4d5f365ff2a8dd3337))

- Implement audit logging interface for permission evaluations and add related configurations
  ([`7d72fe7`](https://github.com/TimKleindick/general_manager/commit/7d72fe778c648213babc5da48fc73ee53e46f6cb))

### Refactoring

- Optimize test setup methods for ManagerBasedPermission and PermissionFunctions tests
  ([`6708991`](https://github.com/TimKleindick/general_manager/commit/6708991b496fe20f401e47df09ec193f4a6ceb34))

### Testing

- Add test for custom permission decorator and its registration
  ([`3b25f6e`](https://github.com/TimKleindick/general_manager/commit/3b25f6e859cce81bf7bc111a77079f0b1f963333))

- Call superclass methods in setUpClass and tearDown for PermissionAuditTests
  ([`558294d`](https://github.com/TimKleindick/general_manager/commit/558294db478f1049394164066be8477e07d30a9e))

- Extend test suit for permission and audit handling
  ([`efd90eb`](https://github.com/TimKleindick/general_manager/commit/efd90ebf5f86905a350492ccd99df2bfb2426417))


## v0.20.1 (2025-10-27)

### Bug Fixes

- Improve unique field handling and race condition safety in ReadOnlyInterface
  ([`06a9e42`](https://github.com/TimKleindick/general_manager/commit/06a9e428b794234fb1e7cfbfea77457c6c3027f7))

- Read only data sync error with not nullable fields
  ([`a28d706`](https://github.com/TimKleindick/general_manager/commit/a28d7062d38f4b801548d17e629e1bb436ed2f94))


## v0.20.0 (2025-10-27)

### Bug Fixes

- Create() returned cls(identification) instead of cls(**identification)
  ([`0243548`](https://github.com/TimKleindick/general_manager/commit/0243548e6c8d0cad63ce0faa39fcdec3b797e425))

- Ensure dependency tracker gets a dict identifier, not "None"
  ([`5523ffb`](https://github.com/TimKleindick/general_manager/commit/5523ffb5f0b6df566425532770822fcf6a176411))

- Update user retrieval to use primary key and handle additional exceptions
  ([`6b074d0`](https://github.com/TimKleindick/general_manager/commit/6b074d0a66f3988217446f32e3b4aa00b9f214b4))

### Features

- Add structured logging across GeneralManager components
  ([`ca44186`](https://github.com/TimKleindick/general_manager/commit/ca44186145742c9a36810d42adc36dd785c9badd))

### Testing

- Update logging tests
  ([`041f1ee`](https://github.com/TimKleindick/general_manager/commit/041f1ee4679fe9fea5fe11b6cde1e7b3c18f2a20))


## v0.19.2 (2025-10-26)

### Bug Fixes

- Add normalization for GraphQL field names work with pep8 style snake_case
  ([`800833d`](https://github.com/TimKleindick/general_manager/commit/800833d2caca757b84cdbb18d9ad86d94cd36483))

- Enhance extra arguments handling in InterfaceBase class
  ([`853e9ba`](https://github.com/TimKleindick/general_manager/commit/853e9ba1ca365ef00d0930444a35c6db31169d5d))

- Improve handling of extra arguments in InterfaceBase class
  ([`6843636`](https://github.com/TimKleindick/general_manager/commit/6843636f84017ec973b70a7335013f62e35e682b))

- Type casting for Faker time_delta
  ([`08b6f8f`](https://github.com/TimKleindick/general_manager/commit/08b6f8f278f7843d6afd29d85934f049729c6068))

### Documentation

- Add contributing and security policy documentation
  ([`98f881c`](https://github.com/TimKleindick/general_manager/commit/98f881cec1a15112af55193fb0979d0daef15777))

- Add Contributor Covenant Code of Conduct to promote a respectful community
  ([`e2a3cf6`](https://github.com/TimKleindick/general_manager/commit/e2a3cf65b68a5dcc544942805d36371ac5655e57))

- Fix markdown table error
  ([`a76f64d`](https://github.com/TimKleindick/general_manager/commit/a76f64d7226c3bbd9c88334d56cdf50be9591392))

- Update AGENTS.md to enhance contribution guidelines and coding standards
  ([`2282b35`](https://github.com/TimKleindick/general_manager/commit/2282b35ec52aa028ac60815fbf3618f39d875752))

- Update comments for clarity and consistency in test_rule_handler.py
  ([`6e772e0`](https://github.com/TimKleindick/general_manager/commit/6e772e0c1e2ebccaf1a978cdb4181add074f2225))

- Update German comments to English for consistency across the codebase
  ([`5ee358e`](https://github.com/TimKleindick/general_manager/commit/5ee358ed9c5eae228d1fc1b6e674a48187594d21))

### Refactoring

- Function names to match pep8 convention
  ([`29e9d45`](https://github.com/TimKleindick/general_manager/commit/29e9d4592a695dfe3256d0085a89965d36644522))

- Rename files to match pep8 convention
  ([`7ea26cd`](https://github.com/TimKleindick/general_manager/commit/7ea26cd256bc8eaca2a03d7b763d435778b18502))


## v0.19.1 (2025-10-25)

### Bug Fixes

- Update postCreateCommand to use pre-commit directly
  ([`416262f`](https://github.com/TimKleindick/general_manager/commit/416262f8012947c4f04946b70c8ff425a4b4ed1e))


## v0.19.0 (2025-10-24)

### Features

- Add support for Python version 3.14
  ([`de0fa05`](https://github.com/TimKleindick/general_manager/commit/de0fa05e4af95b2ec2cd113f54a751711f2758f5))


## v0.18.0 (2025-10-22)

### Bug Fixes

- Add DuplicateMutationOutputNameError to handle duplicate output field names in mutations and
  update tests accordingly
  ([`eb9dcc9`](https://github.com/TimKleindick/general_manager/commit/eb9dcc91998c40e8f31060bfe8411ae281c61f3c))

- Enhance boolean handling in generic_cache_invalidation function
  ([`ab70592`](https://github.com/TimKleindick/general_manager/commit/ab70592c969955ed5f02bdb224c4a2c23b4be5c2))

- Enhance get_field_value to handle field choices and update tests accordingly
  ([`99746d2`](https://github.com/TimKleindick/general_manager/commit/99746d233a83f0237be868c383e14b9a541d19ce))

- Enhance model creation logic to check for history model existence before creation
  ([`2380248`](https://github.com/TimKleindick/general_manager/commit/2380248801b3fba714377fe2d545ecc6154f856b))

- Ensure old values are cleared after data change signals
  ([`d6c801c`](https://github.com/TimKleindick/general_manager/commit/d6c801cc3f2dd4ec3e654bc5849907d2da1169d0))

- Handle None list sources by falling back to fallback_manager_class.all() before filtering.
  ([`d6ea118`](https://github.com/TimKleindick/general_manager/commit/d6ea1183ec2acb7ee053bacb3990a198393f2dc7))

- Handle typing generics safely
  ([`ebf330b`](https://github.com/TimKleindick/general_manager/commit/ebf330b177b14aff53ac935731183b8cc99b9741))

- Improve attribute resolution in Rule class and enhance error handling
  ([`edcc7be`](https://github.com/TimKleindick/general_manager/commit/edcc7beb6e8073e0941a3b9a54f8f083dfa66025))

- Improve error handling in ReadOnlyInterface for missing unique fields and enhance test setup with
  FakeField class
  ([`2d817e9`](https://github.com/TimKleindick/general_manager/commit/2d817e9a18cbf86327da32940d9f378a54536b5d))

- Improve error message for InvalidPermissionClassError and add function_name to
  InvalidFunctionNodeError
  ([`35ee382`](https://github.com/TimKleindick/general_manager/commit/35ee382d4aa45e77602640dd0e44752cdd9f1a9b))

- Improve error message formatting in PermissionCheckError
  ([`1e6e921`](https://github.com/TimKleindick/general_manager/commit/1e6e921d93dfe2bc426d153f73f1a2ce8afdddad))

- Improve permission class validation and error handling in GeneralManager and AutoFactory
  ([`f3f74ae`](https://github.com/TimKleindick/general_manager/commit/f3f74aecf4f08cb1cfa79f018d804edc27d45a0a))

- Marked warnings from new linter rules
  ([`e4c36f5`](https://github.com/TimKleindick/general_manager/commit/e4c36f50042a2ba1c54d8241cd625ba6b9471f37))

- Namespace collision
  ([`f0b40fe`](https://github.com/TimKleindick/general_manager/commit/f0b40fe7dc526e1ab49caa0e5925a426238fdaa0))

- Raise InvalidGeneratedObjectError for non-model instances in AutoFactory
  ([`2a25ac6`](https://github.com/TimKleindick/general_manager/commit/2a25ac69f1c3c165fe84ea0562ef1648ea3564de))

- Refactor error handling in GraphQL and mutation to raise exceptions instead of returning error
  states
  ([`8492bc3`](https://github.com/TimKleindick/general_manager/commit/8492bc30ffc110d3875efde4f5cc8b481d5ebbd4))

- Remove hardcoded password from user creation in tests
  ([`b18ae37`](https://github.com/TimKleindick/general_manager/commit/b18ae37834a1fb5a6b2a8b6c0b957d51d67f4dbb))

- Update __new__ method signature in PathMap class to accept additional arguments
  ([`c81f2b2`](https://github.com/TimKleindick/general_manager/commit/c81f2b2c64198b230813b5ef410ad9040d6b9bed))

- Update currency comparison to use string representation for accuracy
  ([`0524b95`](https://github.com/TimKleindick/general_manager/commit/0524b952312d5fe909370accc5955275744c4814))

- Update filter and exclude attributes in CalculationBucket for clarity
  ([`a118cf2`](https://github.com/TimKleindick/general_manager/commit/a118cf2eff2a4aa226307ed8a6df317aa096cb74))

### Continuous Integration

- Add ignore rule for ARG004 in Ruff linting configuration
  ([`f35d0ab`](https://github.com/TimKleindick/general_manager/commit/f35d0ab6e0af0df6ba400f49a61b191fd7be2d96))

- Add linting and type checking workflow using Ruff and pre-commit
  ([`bcc3d69`](https://github.com/TimKleindick/general_manager/commit/bcc3d695927016811d275f884f8cb7ec5241271f))

- Add pre-commit configuration and update dependencies for improved linting and formatting
  ([`29a182b`](https://github.com/TimKleindick/general_manager/commit/29a182bab7bd2efd4760c3069964811169c5b80d))

- Change docs workflow to check on pull requests in main and publish on push in main
  ([`5981b9e`](https://github.com/TimKleindick/general_manager/commit/5981b9e852c22e74b8712133ba4eae45bcd96103))

- Pin ruff version to 0.14.1 in lint workflows
  ([`3662660`](https://github.com/TimKleindick/general_manager/commit/3662660ef0421a82dda6763145337057a8fd513f))

- Specify configuration file for Ruff linting and formatting checks
  ([`8054d27`](https://github.com/TimKleindick/general_manager/commit/8054d279a89c0f1b30f7602222fb5ee500f41c24))

### Features

- Add support for right-side arithmetic operations in Measurement class
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

### Refactoring

- Update type hints to fix mypy errors
  ([`22f3d2d`](https://github.com/TimKleindick/general_manager/commit/22f3d2d1ba753d0b5bf39eb1565ebd7d8a38022b))

### Testing

- Add additional unit tests for edge cases
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

- Enhance DummyPermission class with permission handling and filtering logic
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

- Enhance get_field_value and get_many_to_many_field_value with improved type handling and validation
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

- Fix test errors
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

- Improve exception message formatting and handling in Measurement tests
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

- Remove duplicated tests
  ([`25cd40b`](https://github.com/TimKleindick/general_manager/commit/25cd40b58ed75cf1810908e8f873d182c8f1cd66))

- Replace SystemRandom with Random for consistent random number generation in tests
  ([`da2a20d`](https://github.com/TimKleindick/general_manager/commit/da2a20dad4f171a0abfef6bbdaf8fc990148a441))

- Update error message for age validation in RuleTests for clarity
  ([`4650a6b`](https://github.com/TimKleindick/general_manager/commit/4650a6b4143c36b8b654d5766fcf9526d700982c))

- Update exception handling and improve identification logic in CalculationBucket tests
  ([`8166c1e`](https://github.com/TimKleindick/general_manager/commit/8166c1ed486cfe0a1498ecd873f0872679ece290))

- Update test for non-existent attribute to raise AttributeError
  ([`794d378`](https://github.com/TimKleindick/general_manager/commit/794d378de8461b8dc2ee1a5df355d9d5e28785d1))


## v0.17.0 (2025-10-19)

### Bug Fixes

- Correct cache invalidation for multiple filter params at once.
  ([`1233bdf`](https://github.com/TimKleindick/general_manager/commit/1233bdfe635aa52871eeb332fe2a3adc828f4d85))

- Tighten literal eval handling in dependency index
  ([`d2b82d1`](https://github.com/TimKleindick/general_manager/commit/d2b82d1354f203b43dff5ee4067907540f066b55))

- Update import path for GraphQLProperty in group_manager and test files
  ([`f97cc4f`](https://github.com/TimKleindick/general_manager/commit/f97cc4f342c3e987e23c131700f63c1e926113e2))

- Update setuptools version and enhance project metadata
  ([`a6ab3e5`](https://github.com/TimKleindick/general_manager/commit/a6ab3e548da04033842215c4709ff29d1b7e8e73))

### Documentation

- Add explanation for composite filters and excludes in caching
  ([`0a97a09`](https://github.com/TimKleindick/general_manager/commit/0a97a09fb30045be0da2a13fc216bc0fc2f92684))

- Add subscriptions guide to GraphQL concepts and update navigation
  ([`6b8fbf7`](https://github.com/TimKleindick/general_manager/commit/6b8fbf7481fdcbcc95959005149a92d07cccc825))

- Update path to additional dependencies in README
  ([`4880c8f`](https://github.com/TimKleindick/general_manager/commit/4880c8fcb488af0afecd45dd217cf646965302a1))

### Features

- Automatic ASGI websocket routing for GraphQL subscriptions when setting AUTOCREATE_GRAPHQL
  ([`c973577`](https://github.com/TimKleindick/general_manager/commit/c973577ce25f5756bc2e49ffba93cddb7c4504d3))

- Enhance GraphQL subscription handling with property resolution and dependency tracking
  ([`bf5eaea`](https://github.com/TimKleindick/general_manager/commit/bf5eaea57d9ccfac638256133095c38aeca717fc))

- Implement GraphQL subscription handling with websocket support and add related tests
  ([`3e0526c`](https://github.com/TimKleindick/general_manager/commit/3e0526c3514297a90d31a7c301e8a80f1753dd6e))

- Implement GraphQL subscriptions for calculation and database updates
  ([`5259796`](https://github.com/TimKleindick/general_manager/commit/5259796a2d0c793c68adca373794661b741a83d7))

### Refactoring

- Update identification fields to use graphene.Argument for improved clarity
  ([`e41d132`](https://github.com/TimKleindick/general_manager/commit/e41d132a9e8e45bff05f1acb17cd6e6dd4110172))

### Testing

- Add caching tests for project name duplicates and exclusion dependencies
  ([`d55353d`](https://github.com/TimKleindick/general_manager/commit/d55353d7dfb9a78585e5ed01bc8c7243c897d507))

- Add GraphQL subscription property selection tests
  ([`bcbbc71`](https://github.com/TimKleindick/general_manager/commit/bcbbc71fc82668cb120d437026554e195842b776))

- Add tests for managers without GraphQL properties and interface
  ([`2a4104b`](https://github.com/TimKleindick/general_manager/commit/2a4104b3ff9d26572c98a168114568a6498907b6))

- Add unit tests for caching edge cases
  ([`85198b1`](https://github.com/TimKleindick/general_manager/commit/85198b1617460023d6ec5b56b2fe971cbf170618))

- Add unit tests for composite parameter tracking and cache key removal
  ([`0aeeadf`](https://github.com/TimKleindick/general_manager/commit/0aeeadf7cca92fd73189a108b40ed883305a0798))

- Add unit tests for GraphQL subscription consumer and helper methods
  ([`96d2b79`](https://github.com/TimKleindick/general_manager/commit/96d2b792aea3e2a8bb3aa70620e97fa63917845d))

- Extend caching test bench with more complex testcases
  ([`b141dc3`](https://github.com/TimKleindick/general_manager/commit/b141dc34ce55e9095ac36c18e2ef8a184967026a))

- Improve graphql subscription handling tests for better coverage and add edge cases
  ([`f4ae813`](https://github.com/TimKleindick/general_manager/commit/f4ae81326c83ab20c5dd8f5739df00a20ced8f91))

- Preserve and restore original signal receivers in tests
  ([`7c4f409`](https://github.com/TimKleindick/general_manager/commit/7c4f409001a9f272d836de45cee198ca7f71683f))

- Reset GraphQL._page_type_registry to prevent cross-test state leakage.
  ([`bf25488`](https://github.com/TimKleindick/general_manager/commit/bf25488c74f2e6e0fcb0b02e8e613a9e1d7c4c03))


## v0.16.1 (2025-10-14)

### Bug Fixes

- Update setuptools version and enhance project metadata
  ([`a6ab3e5`](https://github.com/TimKleindick/general_manager/commit/a6ab3e548da04033842215c4709ff29d1b7e8e73))

### Documentation

- Update path to additional dependencies in README
  ([`4880c8f`](https://github.com/TimKleindick/general_manager/commit/4880c8fcb488af0afecd45dd217cf646965302a1))


## v0.16.0 (2025-10-14)

### Bug Fixes

- Sort __all__ to satisfy Ruff (RUF022).
  ([`87d4b72`](https://github.com/TimKleindick/general_manager/commit/87d4b7249e3ea957614c17ab7695b253c1ee4091))

### Continuous Integration

- Add ignore rule for type files in code coverage configuration
  ([`87f68df`](https://github.com/TimKleindick/general_manager/commit/87f68df01234dca67531eee8c955a7dfaed44f69))

### Documentation

- Comment out unused links in documentation and remove roadmap file
  ([`ea954dc`](https://github.com/TimKleindick/general_manager/commit/ea954dc02d9ecfe100989d244d82bce68c35551c))

- Fix punctuation in documentation section
  ([`d56d18d`](https://github.com/TimKleindick/general_manager/commit/d56d18da09ad892f041a8d98edfc3a94e2049fe0))

- Update README to enhance overview and key features sections
  ([`1280238`](https://github.com/TimKleindick/general_manager/commit/1280238c28e370c8dd0f6b5ce795551bda5e8503))

### Features

- Add central registry for lazy public API exports
  ([`757213a`](https://github.com/TimKleindick/general_manager/commit/757213ab5ec6753f1cc0c3bdc509b25f618fe401))

- Expand public API exports with additional lazy factory methods and utility types
  ([`6b18a49`](https://github.com/TimKleindick/general_manager/commit/6b18a4927305a6e39809f79458bbe9035fcfea68))

- Implement script to generate type-only helper modules for lazy public APIs
  ([`7fe14ec`](https://github.com/TimKleindick/general_manager/commit/7fe14eccd8177b127ff59394759df6a4752f2503))

- Refactor public API exports to use centralized registry for improved maintainability
  ([`999248f`](https://github.com/TimKleindick/general_manager/commit/999248f0ea7f5e4b4fafa536687fe695354f7c2d))

### Testing

- Start public API snapshot generation and testing
  ([`584cf1c`](https://github.com/TimKleindick/general_manager/commit/584cf1c6c6747efc2cd0c1b607faacbbfdfe7f88))


## v0.15.1 (2025-10-12)

### Bug Fixes

- Update GitPython version to 3.1.44 in requirements
  ([`615b388`](https://github.com/TimKleindick/general_manager/commit/615b388f3067571430fa328a5741cf669bb5d07b))

### Continuous Integration

- Add missing installation of development requirements in workflow
  ([`32caf7a`](https://github.com/TimKleindick/general_manager/commit/32caf7a62d649810836b65c710917f9f991cf3a6))


## v0.15.0 (2025-10-12)

### Bug Fixes

- Avoid zero-arg super() inside the nested helper.
  ([`521e511`](https://github.com/TimKleindick/general_manager/commit/521e511916aa3ca47a8b76edbffe7e15a5d38db7))

- Enforce JSON data type validation in ReadOnlyInterface
  ([`3432f56`](https://github.com/TimKleindick/general_manager/commit/3432f567e4358313f6bd72938fea58eca2d51279))

- Improve random value generation in lazy_measurement and handle date range in lazy_date_between and
  lazy_date_time_between
  ([`4c20389`](https://github.com/TimKleindick/general_manager/commit/4c20389adb308c2b2eee227676dcf7c00c0598e9))

- Lazy-loading public API utilities and update module exports
  ([`bd169a1`](https://github.com/TimKleindick/general_manager/commit/bd169a1d276404e3d5c19b38f3c688cec9152a5c))

- Refactor and enhance type hints across the GeneralManager module
  ([`41149de`](https://github.com/TimKleindick/general_manager/commit/41149dee92253e505b65d115a0f85a29f6b0dc39))

- Remove redundant docstring and unused imports in measurement module
  ([`e9f2d81`](https://github.com/TimKleindick/general_manager/commit/e9f2d8121390b9ed829edff71e720b26ff4ffcd0))

- Rename 'admin' permission to 'isAdmin' and add 'isSelf' permission check
  ([`0a51970`](https://github.com/TimKleindick/general_manager/commit/0a51970f4aea7610b6cd7ac96cf8780d01b3d963))

- Simplify source extraction in Rule class constructor
  ([`a7cf2ac`](https://github.com/TimKleindick/general_manager/commit/a7cf2ac7d0cfc84cec63c62e256491cce0942809))

### Continuous Integration

- Add Codecov configuration for coverage reporting
  ([`f0942b5`](https://github.com/TimKleindick/general_manager/commit/f0942b55656f0289ca95ce2fb9fa2338132ffab9))

- Add GitHub Actions workflow for publishing and releasing the project
  ([`d4d6aa9`](https://github.com/TimKleindick/general_manager/commit/d4d6aa982abbf0099ecbaea73ad7c8d3e36c97f5))

- Add GitHub Actions workflow for testing with Python
  ([`97ae011`](https://github.com/TimKleindick/general_manager/commit/97ae011af78345d9c4a5a9dc0a76790d5b92c312))

- Remove unused target parameter from Codecov configuration
  ([`999ab53`](https://github.com/TimKleindick/general_manager/commit/999ab53555d3d7e18f8d936bde90909fb90e6723))

- Update Codecov action to version 5.5.1
  ([`cba447f`](https://github.com/TimKleindick/general_manager/commit/cba447fc5bc77372a59b79a5db0917900d87953b))

- Update Codecov action to version 5.5.1
  ([`ec2f747`](https://github.com/TimKleindick/general_manager/commit/ec2f7475fd066ef4f70ef6957d1f02c8f2e0fd90))

### Documentation

- Add logo.svg and mkdocs configuration for documentation
  ([`7c82605`](https://github.com/TimKleindick/general_manager/commit/7c82605d2e27aaf422461f9eba250c9f1a4a79c7))

- Init mkdocs documentation
  ([`570bb94`](https://github.com/TimKleindick/general_manager/commit/570bb949c185f85bb0ca730afe9ccd47a3478ddf))

- Update docstrings for every function
  ([`ceca046`](https://github.com/TimKleindick/general_manager/commit/ceca04652a648dd68dc94cb4620629f95571f861))

- Update license description in README.md to reflect MIT License
  ([`504469e`](https://github.com/TimKleindick/general_manager/commit/504469e9fb6ffc1dbded77136a1c3097cf3201ce))

- Update type hints for ClassVar in GeneralManagerMeta
  ([`f22fddf`](https://github.com/TimKleindick/general_manager/commit/f22fddffc5576fac03302e78b4b9b2b8d143f42d))

### Features

- Add easier core components and utilities imports for GeneralManager, including API, bucket, cache,
  factory, interface, measurement, permission, rule, and utility modules
  ([`5e76383`](https://github.com/TimKleindick/general_manager/commit/5e7638364834e73f954c91389ddae891b24fe97d))

### Testing

- Add UTC timezone to old date in DBBasedInterfaceTestCase and update docstrings for clarity
  ([`f7f0266`](https://github.com/TimKleindick/general_manager/commit/f7f0266b2487370a519c8abb55adc708242e37cc))

- Update permission checks from 'admin' to 'isAdmin' in CustomManagerBasedPermission classes
  ([`4a5dfd9`](https://github.com/TimKleindick/general_manager/commit/4a5dfd9bbce0a29d566fb5c3a552068ca7e77236))


## v0.14.1 (2025-10-04)

### Bug Fixes

- Update Django dependency version to 5.2.7 in pyproject.toml
  ([`a996ce0`](https://github.com/TimKleindick/general_manager/commit/a996ce06e47d0111e6ecbd5d594b6ba71d81f121))

- Update Django version to 5.2.7 in requirements
  ([`9b70d59`](https://github.com/TimKleindick/general_manager/commit/9b70d5970cdd93323cea0b65b2137868c6a53d80))


## v0.14.0 (2025-10-03)

### Bug Fixes

- Enhance GraphQLProperty to enforce return type hints and improve type resolution
  ([`d771f2d`](https://github.com/TimKleindick/general_manager/commit/d771f2d95690fd5f34cc70b0052d475526cea827))

- Improve type handling in GraphQL class for Union types
  ([`477599b`](https://github.com/TimKleindick/general_manager/commit/477599bde1492862752229aa385f5cdd23ec0e2e))

- Remove unnecessary type hint resolution in GraphQLProperty initialization
  ([`a0a1337`](https://github.com/TimKleindick/general_manager/commit/a0a13375e2237d2953471faf0f9cf121cc1d9fa6))

### Testing

- Implement type hints for graphQlProperties
  ([`67c364b`](https://github.com/TimKleindick/general_manager/commit/67c364b6cb0e6ffb9bbbadb3c2cede6370a1434d))

- Simplify type hint for unrelated_connection in PathMappingUnitTests
  ([`623b4b1`](https://github.com/TimKleindick/general_manager/commit/623b4b1fc181d43a5c42cd399671fe35eddae6f1))


## v0.13.1 (2025-08-05)

### Bug Fixes

- Correct import statement for Bucket class
  ([`cbd5f6d`](https://github.com/TimKleindick/general_manager/commit/cbd5f6d990dc59dc05d5229bb3714621ffb188d8))

- Ensure path existence check in PathMap methods
  ([`ad5700c`](https://github.com/TimKleindick/general_manager/commit/ad5700ceb03ff95951061eb77585476c718ce6fb))

- Handle None attribute types in PathTracer connections
  ([`bff43f2`](https://github.com/TimKleindick/general_manager/commit/bff43f267e44a16acd16c1a0d82c8b375fb50918))

- Simplify path tracer retrieval logic in PathMap
  ([`bd6e327`](https://github.com/TimKleindick/general_manager/commit/bd6e327fb0253697b38a9de353d81b8d9061a0fb))

### Refactoring

- Clean up whitespace and improve path mapping documentation
  ([`e0784cf`](https://github.com/TimKleindick/general_manager/commit/e0784cf43231381c11a7e7d184e2a75d6e9be814))

- Clean up whitespace and improve readability in PathMapping unit tests
  ([`e796941`](https://github.com/TimKleindick/general_manager/commit/e7969414007459eaa956e879df0ee369d2e58263))

- Reorganize imports and simplify test setup in path_mapping tests
  ([`c5656e6`](https://github.com/TimKleindick/general_manager/commit/c5656e685e7d990b74ec3d1d44004764ef38fa1b))

### Testing

- Add integration and unit tests for PathMap functionality
  ([`fb0e080`](https://github.com/TimKleindick/general_manager/commit/fb0e080036ff787e087c38b6448a99a5506dc810))


## v0.13.0 (2025-08-03)

### Bug Fixes

- Apply permission filters to queryset in GraphQL class
  ([`5125e33`](https://github.com/TimKleindick/general_manager/commit/5125e33f494fbee969d90f3af172e04b9d264d86))

- Improve type checking for based_on object in ManagerBasedPermission
  ([`95c483e`](https://github.com/TimKleindick/general_manager/commit/95c483e70a41e591b945505f5d1f02e30a57e014))

- Refactor permission attributes initialization and handle based_on condition
  ([`2e21b3b`](https://github.com/TimKleindick/general_manager/commit/2e21b3b64619942de5a011868f2600107f7245c3))

- Remove unnecessary blank lines in test_calculation_bucket.py
  ([`3117b2a`](https://github.com/TimKleindick/general_manager/commit/3117b2afcf7b789a7a8cdd1d3e24f691710bdddc))

- Remove unused import statement and clean up
  ([`784c174`](https://github.com/TimKleindick/general_manager/commit/784c1742dbe304bd60f7c881c911e2641ca33c0d))

- Remove unused import statement in GraphQL class
  ([`8bab0a3`](https://github.com/TimKleindick/general_manager/commit/8bab0a354fec0c94b6f21ebfd3d1a13b5ac386cf))

- Remove unused permission inheritance test method
  ([`b987be3`](https://github.com/TimKleindick/general_manager/commit/b987be3cedfd58381acb48ca8575cb77f548acef))

- Update condition to check for None or NOT_PROVIDED in many-to-many kwargs
  ([`ca779b6`](https://github.com/TimKleindick/general_manager/commit/ca779b616f208cf28ddf1a258483f151337fbdce))

### Features

- Add 'matches' permission function to permission_functions
  ([`542e820`](https://github.com/TimKleindick/general_manager/commit/542e82056a5b5085ae75359d63d6066c82647fd0))

- Add `none` method to Bucket class and import QuerySet
  ([`ca3c8b5`](https://github.com/TimKleindick/general_manager/commit/ca3c8b5b5b14099f8789fc6914216e81def42738))

- Refactor permission initialization and add difference between None and no result
  ([`94d4809`](https://github.com/TimKleindick/general_manager/commit/94d480934097bd51106ad9d04e702e7887466e3c))

### Refactoring

- Clean up code formatting and improve permission validation tests
  ([`2070a60`](https://github.com/TimKleindick/general_manager/commit/2070a608306cbddd92a53e0cceec3a09808f93bc))

### Testing

- Add integration tests for manager-based permissions and family updates
  ([`54eebde`](https://github.com/TimKleindick/general_manager/commit/54eebde4906d1386a731f9c336686803aeb535de))


## v0.12.2 (2025-07-28)

### Bug Fixes

- Add __parse_kwargs method for keyword argument parsing in DBBasedInterface
  ([`0fa60ce`](https://github.com/TimKleindick/general_manager/commit/0fa60ce283fe64e01929c30df9b5aa9bd158b24e))

- Correct conditional structure in related model handling
  ([`6a6269b`](https://github.com/TimKleindick/general_manager/commit/6a6269ba1a700a4ba885d8c60109d8c545da24bf))

- Debug related fields filtering in DBBasedInterface
  ([`8a39aff`](https://github.com/TimKleindick/general_manager/commit/8a39affa4fda403a0bafa71cefa62f7d5804c6cf))

- Enhance many-to-many relationship handling in DatabaseInterface
  ([`0b2de0d`](https://github.com/TimKleindick/general_manager/commit/0b2de0d56e140abeaae7004713ef5cb131ec8f8c))

- Enhance related field handling in DBBasedInterface
  ([`df92257`](https://github.com/TimKleindick/general_manager/commit/df92257365fe7190d0494d13b13d608f8e5ff6f2))

- Ensure rules attribute defaults to an empty list in get_full_clean_methode
  ([`afd46ec`](https://github.com/TimKleindick/general_manager/commit/afd46ecacdf06c3f68a5dea9f275be7c999a0a1f))

- Update is_required logic to consider default value in DBBasedInterface
  ([`9f9233d`](https://github.com/TimKleindick/general_manager/commit/9f9233dd31ea2781780588bad6fe68302d6754a2))

### Testing

- Add testcase for ManyToMany
  ([`03aeaf5`](https://github.com/TimKleindick/general_manager/commit/03aeaf5230749c58cc76a854b0558c965b9247ba))

- Enhance integration tests with tearDown method and additional validations
  ([`e895d8b`](https://github.com/TimKleindick/general_manager/commit/e895d8bac4e0cc7f6a2c1768cc9b7036d7ce4792))

- Update exception handling and improve attribute access in DBBasedInterface tests
  ([`d6f3864`](https://github.com/TimKleindick/general_manager/commit/d6f3864a4ea6fdfc8e42f77b8b862e9b89e5d169))

- Update human count checks to filter only active humans in delete operation tests
  ([`bc07aef`](https://github.com/TimKleindick/general_manager/commit/bc07aef25d9b122f0ae5897d44b95387a6ae4d70))


## v0.12.1 (2025-07-26)

### Bug Fixes

- Adjust measurement handling
  ([`6385845`](https://github.com/TimKleindick/general_manager/commit/6385845e33715502d5b202072496f18a7b731af3))

- Correct argument order in MeasurementField initialization
  ([`ac039b1`](https://github.com/TimKleindick/general_manager/commit/ac039b1337e19b04944cd84efbf2f54189740bf2))

- Enhance error handling in MeasurementField validation for string and dimensionality errors
  ([`1c7bb67`](https://github.com/TimKleindick/general_manager/commit/1c7bb67d4bd0904c869dde27273192b98a746310))

- Implement MeasurementScalar for GraphQL handling of Measurement types
  ([`c7df284`](https://github.com/TimKleindick/general_manager/commit/c7df2841a2ac5c9dca42bc8f8d73697312d8bfe7))

- Improve compare with None and empty value handling
  ([`f22849f`](https://github.com/TimKleindick/general_manager/commit/f22849f845e21d9fc32e13fc1fa622c707a4b9d9))

- Improve error handling in MeasurementField validation for incompatible units
  ([`a823b4e`](https://github.com/TimKleindick/general_manager/commit/a823b4e9638871594657432d32f727da1098f7b6))

- Improve error message for incompatible units in MeasurementField validation
  ([`89f74a3`](https://github.com/TimKleindick/general_manager/commit/89f74a380e0adceb26905cde8821e5919c4560c9))

- Update empty_values to allow more empty representations and clean up docstring formatting
  ([`fe26eae`](https://github.com/TimKleindick/general_manager/commit/fe26eaedf4850ae8179dd6c3008d1e749abd07a0))

- Use measurement field as unified api for two db fields
  ([`5a07369`](https://github.com/TimKleindick/general_manager/commit/5a07369397b4340f4c21a76f4a3e2e427fdd0562))

### Testing

- Add integration tests for measurement field functionality
  ([`8f422b7`](https://github.com/TimKleindick/general_manager/commit/8f422b7dadb46dcfe677819cf3600a14e290b534))

- Persist measurement operations in db
  ([`54d8c6a`](https://github.com/TimKleindick/general_manager/commit/54d8c6a04d2089d7abcc6746196e6b962c559a6b))

- Remove unnecessary special handling for graphql measurement handling
  ([`a0baf07`](https://github.com/TimKleindick/general_manager/commit/a0baf07b3a3506d8fb7f4fde4ab966d3694a4b0f))

- Update GraphQL mutations to use MeasurementScalar for budget parameter
  ([`b4068b4`](https://github.com/TimKleindick/general_manager/commit/b4068b425556fbfc510abc399229b55efcfab045))


## v0.12.0 (2025-07-20)

### Bug Fixes

- Change TypeError to ValueError for invalid measurement value and clean up multiplication docstring
  ([`13ba835`](https://github.com/TimKleindick/general_manager/commit/13ba8357076d661de6fa9498e24cc684563712eb))

- Send page information in response header
  ([`7b0f2a9`](https://github.com/TimKleindick/general_manager/commit/7b0f2a953dc1283f655d36121fbd4d0a8be5d3b8))

- Streamline error handling in GraphQL mutations and remove unused error fields
  ([`3649e63`](https://github.com/TimKleindick/general_manager/commit/3649e6309868c0c10e8f490140a45911bceab696))

### Documentation

- Update user documentation with runnable examples
  ([`c109a47`](https://github.com/TimKleindick/general_manager/commit/c109a47a64ab48914b8afd289d5268fca926c6ba))

### Features

- Implement pagination support in GraphQL queries with PageInfo type
  ([`768042d`](https://github.com/TimKleindick/general_manager/commit/768042d283b2e14a5bd85efd3227d024fa62348e))

### Testing

- Add integration tests for GraphQL query pagination and project list retrieval
  ([`f944ddb`](https://github.com/TimKleindick/general_manager/commit/f944ddb1a06fb10d9495a63b0c04d17bb7aa4e39))

- Remove assertions for mutation success in GraphQL mutation tests
  ([`86d3b81`](https://github.com/TimKleindick/general_manager/commit/86d3b811cf0e9ea91af01564fc32d88a1f29ec52))

- Remove unused error fields from mutation tests and update error handling
  ([`71b9f47`](https://github.com/TimKleindick/general_manager/commit/71b9f47ed52f88ec910e88cf17d48d5860746e08))

- Remove unused import of IntegerField in GraphQL query tests
  ([`08b89ba`](https://github.com/TimKleindick/general_manager/commit/08b89ba7a10285640c49a4c45ac6c3718ea1d9f5))

- Update assertion in GraphQL resolver test to check for 'items' key in result
  ([`622ab79`](https://github.com/TimKleindick/general_manager/commit/622ab79c0f85ad34205bbaff2d20d55cfb5db283))


## v0.11.2 (2025-07-19)

### Bug Fixes

- Differentiate between rule result None and False
  ([`26cda15`](https://github.com/TimKleindick/general_manager/commit/26cda157ceff549718f288c445bac85067ff17fa))

### Testing

- Add rule tests for handling None values
  ([`db6a104`](https://github.com/TimKleindick/general_manager/commit/db6a104d37bf222c32d18abdac035325e6c5c9b0))


## v0.11.1 (2025-07-18)

### Bug Fixes

- Handle none values in foreignkey relations to manager
  ([`90bd4bd`](https://github.com/TimKleindick/general_manager/commit/90bd4bdb4d181445d361f90137929be3fe7548c7))

- Implement equality check for GeneralManager based on identification
  ([`ffa41a0`](https://github.com/TimKleindick/general_manager/commit/ffa41a0e667b51dada9fd87a6f384a947be841b6))

### Testing

- Add integration tests for DatabaseManager functionality
  ([`a768d2c`](https://github.com/TimKleindick/general_manager/commit/a768d2c86ec56890a2be71965c80943b8f96e3f1))

- Refine type annotations and improve code formatting in ReadOnlyIntegrationTest
  ([`804faaf`](https://github.com/TimKleindick/general_manager/commit/804faaf2ec3f542b0be7ec1205443415e6a8fda0))


## v0.11.0 (2025-07-16)

### Bug Fixes

- Correct attribute access in __get_attribute_permissions and check_permission methods
  ([`36b5796`](https://github.com/TimKleindick/general_manager/commit/36b5796e65f677fbe0d2b1a36554bba81ec659e5))

- Remove unused type imports in mutation_permission.py
  ([`920d5f7`](https://github.com/TimKleindick/general_manager/commit/920d5f782353ec87fbc6664b53e4e73cae3b3ce9))

- Stop enforcing manager requirement for dict permission_data
  ([`6c1ca1f`](https://github.com/TimKleindick/general_manager/commit/6c1ca1fca5b30ce31055908ab6eacb77f756dbb9))

- User handling
  ([`4a48d04`](https://github.com/TimKleindick/general_manager/commit/4a48d04f13b3b4678a0da1f7a30dbfe23679dcc6))

### Features

- Implement MutationPermission class for mutation permission handling
  ([`c39ddf5`](https://github.com/TimKleindick/general_manager/commit/c39ddf51c5b41591b7fea2216e2f9dd0076191d5))

- Update graph_ql_mutation to use permission parameter and improve authentication handling
  ([`c7064c7`](https://github.com/TimKleindick/general_manager/commit/c7064c7789ba9691585900783bec504067656b35))

### Refactoring

- Move permission validation logic to utils and simplify permission handling
  ([`0cce6b1`](https://github.com/TimKleindick/general_manager/commit/0cce6b14d49d0d1d16816b36f28d7d66b75accc8))

- Simplify initialization and improve error messaging in ManagerBasedPermission
  ([`43a8307`](https://github.com/TimKleindick/general_manager/commit/43a8307259158177a981eb54111160ecea7a7331))

### Testing

- Reset authentication check
  ([`1c97c0c`](https://github.com/TimKleindick/general_manager/commit/1c97c0c0d20b5b22328c06bd82751eca8b8e82fa))

- Update test cases for mutation permission handling
  ([`23db748`](https://github.com/TimKleindick/general_manager/commit/23db748055b68740c1ae89f60852671da246f3af))


## v0.10.6 (2025-07-13)

### Bug Fixes

- Correct multiplication check for currency measurements in `Measurement` class
  ([`95c78ab`](https://github.com/TimKleindick/general_manager/commit/95c78abbbf839db434b68cb8edb0f658f99db639))

- Improve GraphQL interface methods to handle optional return types and clean up code
  ([`00baa23`](https://github.com/TimKleindick/general_manager/commit/00baa23776f67813447a5d5efe4a285f7080c724))

### Documentation

- Inline example and remove README reference
  ([`f76582b`](https://github.com/TimKleindick/general_manager/commit/f76582bdd2ff7e6f8ada03293e580a008442f8e7))

### Testing

- Add integration tests for calculation Interface with only one Input
  ([`2bee3a7`](https://github.com/TimKleindick/general_manager/commit/2bee3a7610df8f26b11fedf302d07688d5c716cd))

- Add tests for arithmetic operations between currency and dimensionless values
  ([`95c8a6f`](https://github.com/TimKleindick/general_manager/commit/95c8a6f036b768858c92ae1e30a3a3042c10dd17))


## v0.10.5 (2025-07-10)

### Bug Fixes

- Add "is_derived" attribute to input field types and improve docstrings for clarity
  ([`6252f37`](https://github.com/TimKleindick/general_manager/commit/6252f370432c9e90380e4c0fce5b90be9eff1652))

- Remove unnecessary blank lines and improve variable naming in `get_field_type`
  ([`3eeb841`](https://github.com/TimKleindick/general_manager/commit/3eeb8410d90c54bfe7f400c66d799b84808e9199))


## v0.10.4 (2025-07-10)

### Bug Fixes

- Update __contains__ method to check primary key instead of object instance
  ([`cfeb1ae`](https://github.com/TimKleindick/general_manager/commit/cfeb1aecd03da082e7290e514c1a2dff4f866807))

### Chores

- Add django-types to development requirements for enhanced type support
  ([`8bf1aaa`](https://github.com/TimKleindick/general_manager/commit/8bf1aaafb459bc55a0d39386420b7a95262d3b60))

### Refactoring

- Enhance type hints and improve related model retrieval in factories.py
  ([`739dbd0`](https://github.com/TimKleindick/general_manager/commit/739dbd047597a737ebdd0f31bb26e2b8b3ca06ef))

- Improve type hinting and simplify function call logic in data_change decorator
  ([`43efe90`](https://github.com/TimKleindick/general_manager/commit/43efe90ddfafe030d1c96c26765f26c82f747eb9))

- Improve type hinting for value_field and unit_field in MeasurementField for clarity
  ([`5cc850f`](https://github.com/TimKleindick/general_manager/commit/5cc850f7ea3b3cca7f761330fef7719b781f1bf3))

- Remove unnecessary blank lines and improve type hints in AutoFactory class
  ([`7649d4e`](https://github.com/TimKleindick/general_manager/commit/7649d4e3e73d5089b69557fef792a71f46bb85b4))

- Remove unnecessary blank lines in GraphQL class methods for improved readability
  ([`728a44c`](https://github.com/TimKleindick/general_manager/commit/728a44c59d83581624e566ea0f438a50e39a4ea6))

- Simplify type hints and improve data handling in DatabaseBucket class
  ([`600a1cd`](https://github.com/TimKleindick/general_manager/commit/600a1cd6b4fde80677929ea65495227bdb5780d7))

- Simplify type hints in various classes for improved clarity and consistency
  ([`a12cf10`](https://github.com/TimKleindick/general_manager/commit/a12cf10c34ee8384e57560a3055c88ab44e82211))

- Update type hints for args and kwargs in MeasurementField for improved clarity
  ([`5c482bf`](https://github.com/TimKleindick/general_manager/commit/5c482bf5ff9a1bd73a7e714249f2ef6521e59345))

- Update type hints for kwargs in AutoFactory methods for improved clarity
  ([`ba0a5eb`](https://github.com/TimKleindick/general_manager/commit/ba0a5eb54ff09ca642967cffcafc618c9bb3e456))

- Update type hints for kwargs in multiple functions for improved clarity
  ([`90f14f2`](https://github.com/TimKleindick/general_manager/commit/90f14f278f3b6d718e18999923c87c5def251644))


## v0.10.3 (2025-07-09)

### Bug Fixes

- Add missing import for InterfaceBase and update type hint for __or__ method
  ([`42b04de`](https://github.com/TimKleindick/general_manager/commit/42b04de746f6db1015b3f905c241c4336bfe8efc))

- Clean up code formatting and improve exception handling in testing utilities
  ([`beb9862`](https://github.com/TimKleindick/general_manager/commit/beb986274284ce38d974f2ca681742281370430d))

- Clean up dynamic managers in tests
  ([`84fdd82`](https://github.com/TimKleindick/general_manager/commit/84fdd824767f079896e9ea5aabac8728d18480cf))

- Update type hints for iterators in bucket classes and model dependency collector
  ([`5a553af`](https://github.com/TimKleindick/general_manager/commit/5a553af33874c1d2b92c2aaaafc198ea4998bb7e))

### Documentation

- Add guide for graph_ql_mutation
  ([`70d2da4`](https://github.com/TimKleindick/general_manager/commit/70d2da4ff96a9c4d02a09bbafd12bae491adf4d0))

### Testing

- Add integration tests for ReadOnlyInterface manager
  ([`69d4fc4`](https://github.com/TimKleindick/general_manager/commit/69d4fc4577afe2d5ee8ac9b1ff29a89828b8c1c6))


## v0.10.2 (2025-07-07)

### Bug Fixes

- Support named types
  ([`219fe62`](https://github.com/TimKleindick/general_manager/commit/219fe627a1dec42e871761a468b1fc83b8327a66))

### Refactoring

- Simplify basis type assignment in graph_ql_mutation
  ([`771f3db`](https://github.com/TimKleindick/general_manager/commit/771f3db2530963f72321f84bf83ba3f148704928))

### Testing

- Add mutation decorator tests and integration
  ([`da1b348`](https://github.com/TimKleindick/general_manager/commit/da1b348ffe29d5523cf75eb3eee8b0cb2319334b))

- Enhance mutation decorator tests with additional cases and error handling
  ([`fb4c156`](https://github.com/TimKleindick/general_manager/commit/fb4c156f3ed5c1dc6c0bb132bc6425e4e807561a))


## v0.10.1 (2025-07-07)

### Bug Fixes

- Allow measurement division with currency if equal currency
  ([`8f7c918`](https://github.com/TimKleindick/general_manager/commit/8f7c9187f6910591705d6a9218faae5267ee0f50))

- Update division logic in Measurement class to clarify currency handling
  ([`3276941`](https://github.com/TimKleindick/general_manager/commit/3276941af25a1496a9fcdd712159172942b498ce))

### Testing

- Add CachingTestCase
  ([`d5ccbfb`](https://github.com/TimKleindick/general_manager/commit/d5ccbfba47f1174c4e1b5191e4509a290a9f1d43))

- Correct budget calculations and update test cases for accuracy
  ([`d625f42`](https://github.com/TimKleindick/general_manager/commit/d625f426b66130e9b73ce9e8419570da01bbdfa6))

- Implement LoggingCache for enhanced cache operation tracking in tests
  ([`5f4ad85`](https://github.com/TimKleindick/general_manager/commit/5f4ad85f33962fb6ae28316276f4e21de8d42a8e))

- Rename budget used test and verify caching for budget left attribute
  ([`cbc7a13`](https://github.com/TimKleindick/general_manager/commit/cbc7a13927d36a6694786d6cb0de50e795e93bc3))

- Rename TestProject to TestProjectForCommercials to prevent model registration problems
  ([`a1631b7`](https://github.com/TimKleindick/general_manager/commit/a1631b78468f2e1bf40ee660e1c264a243bfba30))


## v0.10.0 (2025-07-06)

### Bug Fixes

- Access Permission attribute directly from general_manager_class
  ([`256f97f`](https://github.com/TimKleindick/general_manager/commit/256f97f8b8179719fde4e17779c585dd86cdff3c))

- Save instance first, then update change reson
  ([`608eac7`](https://github.com/TimKleindick/general_manager/commit/608eac7b4349dc8fd3972ac93bc8fab6655d155e))

- Test_create_project_without_login docstring
  ([`423caec`](https://github.com/TimKleindick/general_manager/commit/423caec9f0fdc73af6ffa94676309c80c953fd7a))

- Test_create_project_without_login_and_public_permissions docstring
  ([`a9c2801`](https://github.com/TimKleindick/general_manager/commit/a9c2801d6f895a7f65b43386cbf56f274bf09451))

- Update mutation with not every key filled
  ([`196af3e`](https://github.com/TimKleindick/general_manager/commit/196af3ec1a60247dfdd2f47c7bbe521d07de928c))

### Features

- Add default permissions to general manager
  ([`529ce87`](https://github.com/TimKleindick/general_manager/commit/529ce87764f72e27703ccda6df14e1b23251dfc3))

### Refactoring

- Auxiliary to utils folder
  ([`97d03a0`](https://github.com/TimKleindick/general_manager/commit/97d03a06f41637701cbb5d0bfc63d259981829f7))

- Move update mutation to setUp for consistency
  ([`f295d51`](https://github.com/TimKleindick/general_manager/commit/f295d51fe9f21f7d79747e4fbcfa5c2369ed2f2e))

### Testing

- Fix general_manager tests for default permissions
  ([`0179a89`](https://github.com/TimKleindick/general_manager/commit/0179a8922232052448e14c741174ab2c279f7dcc))

- Implement delete mutation for TestProject with validation checks
  ([`20f2135`](https://github.com/TimKleindick/general_manager/commit/20f2135c1bb132ce9ee789e34ff3422980bcec8a))


## v0.9.1 (2025-07-06)

### Bug Fixes

- From_string to support dimensionless string values
  ([`78f57a6`](https://github.com/TimKleindick/general_manager/commit/78f57a6eb5f8073f91bbeed4da8dd174f4ebd30e))

- Handle invalid dimensionless value in from_string method
  ([`060e374`](https://github.com/TimKleindick/general_manager/commit/060e3743fc75d8b2e0dfa4fee29cc98701060f44))

- Update Measurement class to handle percentage values correctly
  ([`5605ad2`](https://github.com/TimKleindick/general_manager/commit/5605ad29a5e73dbb44f2bc4f5c2e97c8f0667544))

- Use property unit directly
  ([`9c5f548`](https://github.com/TimKleindick/general_manager/commit/9c5f548c6d060a2efc2da12a7ec36c03e6526668))

- Use property unit directly
  ([`2aed194`](https://github.com/TimKleindick/general_manager/commit/2aed194b900b0f16f81a87bd1d31e7be2d3fdd8e))


## v0.9.0 (2025-07-06)

### Bug Fixes

- Conditionally append new class to pending_graphql_interfaces based on AUTOCREATE_GRAPHQL setting
  ([`abfdbba`](https://github.com/TimKleindick/general_manager/commit/abfdbba2fbe33d35f83c9384a97d53990d2dd3f7))

- Default graphql url from "/graphql/" to "/graphql"
  ([`e2c9268`](https://github.com/TimKleindick/general_manager/commit/e2c9268bef177e0d10f60622728a9a6e767520a4))

- Enhance error handling in attribute setting for DatabaseInterface
  ([`25fa88b`](https://github.com/TimKleindick/general_manager/commit/25fa88b2becc2e84102202e224c89f86c30fd94e))

### Features

- Implement DefaultCreateMutationTest with project creation and validation tests
  ([`c1b8ae8`](https://github.com/TimKleindick/general_manager/commit/c1b8ae8d3e55c7d7bf27c2b3b141d9c889417ed3))

- Implement GMTestCaseMeta and GeneralManagerTransactionTestCase for enhanced testing capabilities
  ([`426d509`](https://github.com/TimKleindick/general_manager/commit/426d509ed735b2a5dc8ef726ffda6b78ea31cd21))

### Refactoring

- Clean up whitespace and improve code readability in GeneralManagerMeta
  ([`60841ea`](https://github.com/TimKleindick/general_manager/commit/60841eac94e365ca6f9be0ba5208e9f409700a5a))

- Convert instance methods to static methods in GeneralmanagerConfig
  ([`56b2d20`](https://github.com/TimKleindick/general_manager/commit/56b2d20dd498eee6f0230d1064a358037dada626))

- Improve exception chaining
  ([`bc647f0`](https://github.com/TimKleindick/general_manager/commit/bc647f0b9017321e48e7fc9527f0d40658065daa))

- Pass parameters to handle_read_only_interface, initialize_general_manager_classes, and handle_graph_ql
  methods for improved clarity and functionality
  ([`9b4c8d4`](https://github.com/TimKleindick/general_manager/commit/9b4c8d46fef81e363e8f97cac0febd8af6f7d642))

- Remove unused Generic import from models.py
  ([`948ed5f`](https://github.com/TimKleindick/general_manager/commit/948ed5f73537cbe24e936a1faac4fff4a1e619dc))

- Split basis models and database interface in seperate files
  ([`5e80e3c`](https://github.com/TimKleindick/general_manager/commit/5e80e3c17a72973ad62269b8cfbf850d754e2325))

- Split tests to unit and integration tests
  ([`3bcca8b`](https://github.com/TimKleindick/general_manager/commit/3bcca8bd0fc9ce0efd4add5ec74f10aabd7a41da))

### Testing

- Add DefaultCreateMutationTest for creating TestProject with GraphQL mutation
  ([`e49e91f`](https://github.com/TimKleindick/general_manager/commit/e49e91f22289ee3f3e73b722478168da4c79fb33))

- Add override_settings for AUTOCREATE_GRAPHQL in GeneralManagerMetaTests
  ([`9a377f1`](https://github.com/TimKleindick/general_manager/commit/9a377f1503751ca1f911dc4b0ddcf2c9f37cde75))

- Add test configuration and URL patterns for session management
  ([`3d8a852`](https://github.com/TimKleindick/general_manager/commit/3d8a852331cc9d63619ce40ecb8a9d6f1caabf69))

- Add validation for project creation with invalid budget
  ([`8c2ac52`](https://github.com/TimKleindick/general_manager/commit/8c2ac5267f84a906283f573c8fa2ffca18edb4a2))

- Implement fallback app configuration retrieval in testing utilities
  ([`7b42a50`](https://github.com/TimKleindick/general_manager/commit/7b42a50c71dade2c4c86bb9572132134aba81b0e))

- Remove redundant assertion for pending_graphql_interfaces in GeneralManagerMetaTests
  ([`4190013`](https://github.com/TimKleindick/general_manager/commit/41900137769938924197d67591a8ef3fa66722b2))


## v0.8.0 (2025-07-03)

### Bug Fixes

- Add is_derived attribute to interface fields and update GraphQL filtering logic
  ([`999fcbe`](https://github.com/TimKleindick/general_manager/commit/999fcbe67950c726b295a1c3b8726d594b4c74c8))

- Input cast function for date type with date value
  ([`12cb5d4`](https://github.com/TimKleindick/general_manager/commit/12cb5d406ccdc947fe262d14403b3573572004df))

- Remove type ignore
  ([`13262eb`](https://github.com/TimKleindick/general_manager/commit/13262eb6cbbf77837f2fbb470112c4fc5b39d7ed))

- Return from automatic mutations
  ([`876c34e`](https://github.com/TimKleindick/general_manager/commit/876c34ef7bd6a204543f02e55e3e9bce55a5e12d))

- Simplify return statement in GraphQL mutation handling
  ([`8245980`](https://github.com/TimKleindick/general_manager/commit/8245980b229e00a9de8cfa70e04b15f53276d69b))

- Typos
  ([`efe6dea`](https://github.com/TimKleindick/general_manager/commit/efe6deafd415c0ba03e599ca5406744e5166bf01))

### Documentation

- Update calculation interface example
  ([`a19a794`](https://github.com/TimKleindick/general_manager/commit/a19a794eb59c9e6e47f57c81432f494b6a50c0c7))

### Features

- Add string format utility functions and corresponding tests
  ([`29b7447`](https://github.com/TimKleindick/general_manager/commit/29b7447d6cce8c8b46b9304a21c6243d995c42be))

- Allow creator to be undefined
  ([`2d6d698`](https://github.com/TimKleindick/general_manager/commit/2d6d698f7d5c4b6fc5a67fdb9db1d814a4958e4d))

### Refactoring

- Remove redundant comments from test cases in TestInput
  ([`909fc3e`](https://github.com/TimKleindick/general_manager/commit/909fc3ec7830ae00b173401df4ad126c554b4743))

### Testing

- Remove type ignores and add test for get_read_permission_filter
  ([`c8896a7`](https://github.com/TimKleindick/general_manager/commit/c8896a716b07fcc816484a848f6b8484ade25f85))

- Test GraphQL default mutations
  ([`1fe5646`](https://github.com/TimKleindick/general_manager/commit/1fe5646855e4a0f01e6858d0521ad5a67ad2e62d))


## v0.7.0 (2025-06-22)

### Bug Fixes

- Add type ignore comment to test_read_only_interface.py
  ([`089a3b8`](https://github.com/TimKleindick/general_manager/commit/089a3b860361f8d220defa8c81266bc5146e0212))

- Allow customizable base model class in _pre_create method of DBBasedInterface
  ([`5b58af9`](https://github.com/TimKleindick/general_manager/commit/5b58af95d136f62081cb88a36fa5e26138c97b9b))

- Correct type annotation for read_only_classes in GeneralManagerMeta
  ([`faa8228`](https://github.com/TimKleindick/general_manager/commit/faa822889d1cdf99f5bfc58313d0dbdfcf946888))

- Enhance ReadOnlyInterface data syncing and improve GraphQL initialization logging
  ([`c99c2c8`](https://github.com/TimKleindick/general_manager/commit/c99c2c838db60d1d489347c110452e6e8992591f))

- Improve json_data check in ReadOnlyInterface to use None comparison
  ([`34aecb3`](https://github.com/TimKleindick/general_manager/commit/34aecb397186538cf7283411c61c5dde700cef17))

- Register read-only interface warnings to ensure schema is up to date
  ([`9ab61e5`](https://github.com/TimKleindick/general_manager/commit/9ab61e5b66646f329c1b4994376918f9a17f9644))

- Replace print statements with logging for cache invalidation
  ([`b0179b4`](https://github.com/TimKleindick/general_manager/commit/b0179b4f36c6547d4426afb6482d6b19f974750a))

- Sync and warn ReadOnlyInterfaces &, refactor apps.py
  ([`8f0a2e5`](https://github.com/TimKleindick/general_manager/commit/8f0a2e5b5fb46244110a5d7a7252b9856cd596da))

- Update ReadOnlyInterface import and usage in handle_read_only_interface method
  ([`f76a935`](https://github.com/TimKleindick/general_manager/commit/f76a93563b24e750522d767898d40d268a988b63))

### Features

- Implement read_only_interface
  ([`be4fe48`](https://github.com/TimKleindick/general_manager/commit/be4fe48e9cd1811099e3ff9c1788ff5d759afe98))

### Refactoring

- Replace GeneralManagerModel with GeneralManagerBasisModel in read_only_interface and related files
  ([`85ac212`](https://github.com/TimKleindick/general_manager/commit/85ac2121a34422c4869e69eb64c78d64ae8dc289))

### Testing

- Add comprehensive tests for ReadOnlyInterface functionality
  ([`8dab67a`](https://github.com/TimKleindick/general_manager/commit/8dab67ae5146952e5dfbd320d4ffc43fa9aaa553))


## v0.6.2 (2025-06-16)

### Bug Fixes

- Enhance create and update methods to handle many-to-many attributes
  ([`08b07d2`](https://github.com/TimKleindick/general_manager/commit/08b07d2202cc705979135d4176b57afd6e7b0c22))

- Improve handling of many-to-many attributes in _sort_kwargs method
  ([`ef94175`](https://github.com/TimKleindick/general_manager/commit/ef94175d8017abfd7a72550716445d8d65403717))

- Update __checkForInvalidKwargs to handle '_id_list' suffix in keys
  ([`db81620`](https://github.com/TimKleindick/general_manager/commit/db81620cde0d6b1252de322c7fa10d09956254a1))

### Refactoring

- Streamline create and update methods by consolidating attribute setting logic
  ([`475ca57`](https://github.com/TimKleindick/general_manager/commit/475ca57694e5e9e8ed7d0f55d17829dd86b6878b))

### Testing

- Add DatabaseInterfaceTestCase with validation and history management
  ([`b41d432`](https://github.com/TimKleindick/general_manager/commit/b41d43200500682d0182246a87743f4cdef83715))

- Add update method call in test_create_update_and_deactivate to verify reader assignment
  ([`072d9e8`](https://github.com/TimKleindick/general_manager/commit/072d9e8eba2969e6d77ad8144438271004e8bd58))


## v0.6.1 (2025-06-15)

### Bug Fixes

- Improve __repr__ method in CalculationBucket for clearer output
  ([`ca9d604`](https://github.com/TimKleindick/general_manager/commit/ca9d604baa251ff52572d419da7a27521667633d))

- Refine filtering logic in CalculationBucket to enhance clarity and functionality
  ([`fa9f573`](https://github.com/TimKleindick/general_manager/commit/fa9f573e455cd9fbb9792fa8bdb5389aa804ed43))

- Update error handling in get_field_type and clean up comments in _pre_create
  ([`3083626`](https://github.com/TimKleindick/general_manager/commit/3083626e754d8da40164881e1e71b3b764fa51a0))

- Update exception type in get_field_type method to KeyError for non-existent fields
  ([`9bec05e`](https://github.com/TimKleindick/general_manager/commit/9bec05ef869d29e590462fff496595a9e9ddce93))

### Testing

- Add comprehensive tests for CalculationBucket functionality and behavior
  ([`f7ad84c`](https://github.com/TimKleindick/general_manager/commit/f7ad84c9348ae680ab20328d57d6dcced64787e8))

- Add unit tests for CalculationInterface methods and functionality
  ([`043e09c`](https://github.com/TimKleindick/general_manager/commit/043e09c60de2f43e11e5cda7f1f0e1d670143d0d))

- Correct equality check in DummyGeneralManager to ensure proper comparison
  ([`b1ec08b`](https://github.com/TimKleindick/general_manager/commit/b1ec08b99184e4b06fd54ac5c093e1585a6f5079))

- Correct formatting in __repr__ method of CalculationBucket for consistency
  ([`cb6bd94`](https://github.com/TimKleindick/general_manager/commit/cb6bd94dc29b19741c7a94149b91328892eb692c))

- Remove print statement from test_first_last_empty_and_nonempty for cleaner output
  ([`3f421ce`](https://github.com/TimKleindick/general_manager/commit/3f421ce8fbdc264c501f39b65368a90c7213261d))

- Rename test file to database_based_interface
  ([`3e61fb1`](https://github.com/TimKleindick/general_manager/commit/3e61fb1e835e75c7f586ecc4fc62e6fa823d524c))

- Update variable name in loops for consistency and clarity
  ([`1bcf82b`](https://github.com/TimKleindick/general_manager/commit/1bcf82bfddb25ecfee46ab5ccbad2b86fc4c45e8))


## v0.6.0 (2025-06-15)

### Bug Fixes

- __eq__ for group_bucket
  ([`0c33798`](https://github.com/TimKleindick/general_manager/commit/0c33798031815dccb3ae373501cf1d0bf7adcd37))

- Add __setstate__ method to restore current combinations in CalculationBucket
  ([`c2fa8a5`](https://github.com/TimKleindick/general_manager/commit/c2fa8a5064b4bbec4cf3643684f5e80f655e0928))

- Correct error message and type hint in groupBy and sort methods
  ([`bc19f79`](https://github.com/TimKleindick/general_manager/commit/bc19f79fa93d589368daba6d8d603ed2f39e94ee))

- Correct string formatting in CalculationBucket class
  ([`4c4b969`](https://github.com/TimKleindick/general_manager/commit/4c4b96986be0c21095f6c24296da36c6d27d3715))

- Enhance CalculationBucket initialization with filters, excludes, sort_key, and reverse parameters
  ([`98bf9d2`](https://github.com/TimKleindick/general_manager/commit/98bf9d22a83f90e6eefa39d92efeae5291c4d061))

- Optimize equality check in GroupManager by using hash comparison
  ([`41df94b`](https://github.com/TimKleindick/general_manager/commit/41df94bbe5cc2f0832c774ca6c70bcb351fe86e8))

- Optimize field value checks in DBBasedInterface by removing redundant calls to keys()
  ([`5447007`](https://github.com/TimKleindick/general_manager/commit/5447007d8512c35e4aa5174c545ccd182bc64720))

- Optimize group value handling in GroupBucket and remove unnecessary JSON serialization
  ([`e00acdc`](https://github.com/TimKleindick/general_manager/commit/e00acdc2339fac574f21d21edf5dd3c6bcf7db6d))

- Optimize length calculation in CalculationBucket by using generate_combinations directly
  ([`5976e0a`](https://github.com/TimKleindick/general_manager/commit/5976e0a00510dce77548c051d671611a8f236e2a))

- Optimize membership check in CalculationBucket.__contains__ method
  ([`a2afb2e`](https://github.com/TimKleindick/general_manager/commit/a2afb2e2a398ee45478972c424b6120603108255))

- Simplify and debug related model handling in DBBasedInterface
  ([`1f05cfd`](https://github.com/TimKleindick/general_manager/commit/1f05cfd41e6300f91676db658b0b4ebb930c02e7))

- Simplify equality check in GroupManager by removing redundant instance check
  ([`ed3219c`](https://github.com/TimKleindick/general_manager/commit/ed3219cc7188cd46fe09696bd35b7b418ecc24c3))

- Simplify state retrieval in __setstate__ and iterate over input_fields directly
  ([`8e56b29`](https://github.com/TimKleindick/general_manager/commit/8e56b2938640d10a828fbb7302490c3cfcb36ae1))

- Slicing in calculation_bucket
  ([`c68739a`](https://github.com/TimKleindick/general_manager/commit/c68739a14e3d45f60b97fce4f60740e1400b00dd))

- Sort group_by_values using string representation for consistent ordering
  ([`f13022e`](https://github.com/TimKleindick/general_manager/commit/f13022e0af733c755bf82791bed0801b91fd7508))

- Update identification access in DatabaseBucket methods
  ([`f3bc0cd`](https://github.com/TimKleindick/general_manager/commit/f3bc0cd64b2ad3428eb471565a435c72da0ae2d6))

- Update user type check to use AbstractUser in get_user_with_id method
  ([`3e259e5`](https://github.com/TimKleindick/general_manager/commit/3e259e5f9fe3aa25fb1c6aeb10c3f2f9a2666151))

### Chores

- Update requirements to use base.txt for consistency
  ([`3584581`](https://github.com/TimKleindick/general_manager/commit/35845817c264892b77beab57f6a1585a0a7f58d6))

### Documentation

- Shorten project description for clarity and conciseness
  ([`3b87ff7`](https://github.com/TimKleindick/general_manager/commit/3b87ff7e8b8a9c76eef76eaf2905a76426d31ac4))

- Split requirements files to development and production environments
  ([`7f3ef5f`](https://github.com/TimKleindick/general_manager/commit/7f3ef5f933f86d96dfcb4ff569293b910085a355))

### Features

- Implement __hash__ method in GroupManager for improved object hashing
  ([`99ffb6e`](https://github.com/TimKleindick/general_manager/commit/99ffb6edfe6448d9840cb1eb157144dbec887565))

### Refactoring

- Clean up imports and simplify PermissionDataManager usage in BasePermission
  ([`d6bb292`](https://github.com/TimKleindick/general_manager/commit/d6bb292ac386a0214751d15f2a0d66741a3d57b5))

- Lambda to named function for combination generation
  ([`73bb1a0`](https://github.com/TimKleindick/general_manager/commit/73bb1a01f7545ddb91a749f5e204d1f57e29e8b2))

- Move calculation_bucket to own file
  ([`6e4d441`](https://github.com/TimKleindick/general_manager/commit/6e4d441117b7d019e567849e4840195c76a087da))

- Remove TYPE_CHECKING import and streamline GeneralManager import
  ([`c3434f5`](https://github.com/TimKleindick/general_manager/commit/c3434f576bb970aaa1d808bea5ed3a7eb80ea859))

- Remove unnecessary blank lines and improve code readability in ReadOnlyInterface
  ([`618e674`](https://github.com/TimKleindick/general_manager/commit/618e674aa93fe7db15113c52f6ea2b78435b1be3))

- Remove unnecessary blank lines and improve code readability in test_general_manager
  ([`ae982da`](https://github.com/TimKleindick/general_manager/commit/ae982da52c4e3798d18c721f31ac46730315bd29))

- Remove unnecessary blank lines and improve docstring clarity in DummyInterface and
  DatabaseBucketTestCase
  ([`9c40426`](https://github.com/TimKleindick/general_manager/commit/9c40426168fdf3ffaaed644cde46ebbb5036e419))

- Remove unnecessary blank lines and improve docstring formatting in DummyInterface and
  InterfaceBaseTests
  ([`f7e856a`](https://github.com/TimKleindick/general_manager/commit/f7e856a05e79ac14ba236f955c9ad33b4e83fd15))

- Remove unnecessary blank lines in DBBasedInterface and related methods
  ([`2e00b5c`](https://github.com/TimKleindick/general_manager/commit/2e00b5c443c1cc1196d672e5e88924c2da3bf95d))

- Rename TestInterface to DummyInterface for clarity in test cases
  ([`0789a51`](https://github.com/TimKleindick/general_manager/commit/0789a51007fbf5e4f76baa5a3220b8ff8448df88))

- Simplify field existence checks in DBBasedInterface
  ([`53b4098`](https://github.com/TimKleindick/general_manager/commit/53b40984f9275c46912eb7111c63f5ce039e9484))

- Simplify generator implementation in GroupBucket.__iter__ method
  ([`908be9f`](https://github.com/TimKleindick/general_manager/commit/908be9fc26e6f327db543b86c632ac89ea627292))

- Split interface and bucket
  ([`fe779bf`](https://github.com/TimKleindick/general_manager/commit/fe779bfe8237851a644d652839de9dddc7e88f1b))

- Update filter and exclude definitions to use None as default and improve queryset handling
  ([`fa229d3`](https://github.com/TimKleindick/general_manager/commit/fa229d328412bf5078147ca83b1a1f50acef0be6))

### Testing

- Add comprehensive tests for DatabaseBasedInterface
  ([`64fb815`](https://github.com/TimKleindick/general_manager/commit/64fb8150d2f1618781730bc7d5fcfc16769a1031))

- Add DatabaseBucket test case with UserManager integration
  ([`9ea7c22`](https://github.com/TimKleindick/general_manager/commit/9ea7c2203544beccaf7760f372b0d1d65f016a4f))

- Remove unnecessary blank lines and improve exception message clarity in GeneralManagerMetaTests
  ([`5594d79`](https://github.com/TimKleindick/general_manager/commit/5594d794def777d203a404d52ab28ca8c0b40937))

- Rename test_possible_values_invalid_type to test_invalid_kwargs for clarity
  ([`e4b6f45`](https://github.com/TimKleindick/general_manager/commit/e4b6f453667ce656724e5fabb93420ac59d002f5))

- Sorting database bucket
  ([`80bb51e`](https://github.com/TimKleindick/general_manager/commit/80bb51eb45ee84513225e931569430bb0c249ed4))


## v0.5.2 (2025-06-09)

### Bug Fixes

- Change exception type from TypeError to ValueError in GroupBucket class
  ([`26df806`](https://github.com/TimKleindick/general_manager/commit/26df806a241a124ae094f3ab8aeaf77ba7ca3268))

- More efficiency through arg in dict instead of arg in dict.keys()
  ([`d16200e`](https://github.com/TimKleindick/general_manager/commit/d16200e7d3e7bef3d0454208bbe2805589f04b0d))

### Documentation

- Add AGENTS.md
  ([`c2760f7`](https://github.com/TimKleindick/general_manager/commit/c2760f7ff382b9fb1151c9d20ca220cd0a6d5ae0))

- Add Input class documentation
  ([`707aea3`](https://github.com/TimKleindick/general_manager/commit/707aea37554c0559c7ad13bc88b7fb20b7c45d1d))

- Clarify usage of Input class in context of GeneralManager initialization
  ([`e900175`](https://github.com/TimKleindick/general_manager/commit/e9001759a9c729d3158f3a14a383ac8b5107021b))

- Remove unnecessary blank lines in DatabaseBucket class docstrings
  ([`67742a2`](https://github.com/TimKleindick/general_manager/commit/67742a29cd6709233f096a870f57207d5fc9270b))

- Translate and update README
  ([`695dcf7`](https://github.com/TimKleindick/general_manager/commit/695dcf7afc4299ca7a0d1623817173e383161780))

- Update AGENTS.md to use English for clarity and consistency
  ([`1f038e6`](https://github.com/TimKleindick/general_manager/commit/1f038e68e690070de16bf763f2133e5cadaf63c9))

- Update comments for clarity and consistency in InterfaceBase
  ([`86dbe7e`](https://github.com/TimKleindick/general_manager/commit/86dbe7e4076a1dbcff71175ef28054df7838ee62))

### Testing

- Add tests for InterfaceBase and Bucket implementations
  ([`7b7f47d`](https://github.com/TimKleindick/general_manager/commit/7b7f47d51170c3c39b751a5504f82a1695f9b7f2))

- Correct attribute access for _group_by_keys in BucketTests
  ([`97b5bf3`](https://github.com/TimKleindick/general_manager/commit/97b5bf33bd35f3770acd5fe048cfa5d32754d143))

- Missing """ led to problems
  ([`2e917b3`](https://github.com/TimKleindick/general_manager/commit/2e917b3cb1f10f4b750668a136ddfbb193678c85))


## v0.5.1 (2025-06-08)

### Bug Fixes

- Implement equality check for GroupBucket and update group_by method
  ([`14b0a0c`](https://github.com/TimKleindick/general_manager/commit/14b0a0c2fa1f6b9c7c8128e5cf7ead62d9d1b372))

- Optimize data aggregation logic in GroupManager for boolean types
  ([`105e60e`](https://github.com/TimKleindick/general_manager/commit/105e60ed1d4c7784deabe0a65ffab84bf46b6937))

- Remove unused __hash__ method from GroupManager
  ([`0e9335e`](https://github.com/TimKleindick/general_manager/commit/0e9335e65c65b1c10f2a4e1cfe508ef123a5c471))

- Simplify sorting logic in GroupBucket by removing unnecessary list comprehension
  ([`0417435`](https://github.com/TimKleindick/general_manager/commit/0417435f68047cf7bbb0cc26bec5272cc5cb6166))

- Sort group_by_values and improve sorting logic in GroupBucket
  ([`f0fe417`](https://github.com/TimKleindick/general_manager/commit/f0fe417ed83a9f3765116903765151b3e66102d9))

- Update data aggregation in GroupManager to avoid duplicates
  ([`016d254`](https://github.com/TimKleindick/general_manager/commit/016d254a9a7677eec6ae63a5aa0126fa69bbd1ef))

### Refactoring

- Rename GroupedManager to GroupManager and update references
  ([`f5e6e50`](https://github.com/TimKleindick/general_manager/commit/f5e6e50d49e03dc2d28e274c01e605ba6e552a44))

### Testing

- Add comprehensive tests for GroupBucket and GroupManager functionality
  ([`088be38`](https://github.com/TimKleindick/general_manager/commit/088be38023e8c39d2272484bd8926b56f40eecde))

- Clean up imports and improve GroupBucket test assertions
  ([`cec9f8d`](https://github.com/TimKleindick/general_manager/commit/cec9f8d0d45c8a250f3965f1465c4c7aa71e0850))

- Correct type definition for date in DummyInterface and add setup/teardown for tests
  ([`81199ca`](https://github.com/TimKleindick/general_manager/commit/81199ca04938cd7255e52eb83f15d0d8b3201f5e))


## v0.5.0 (2025-06-05)

### Documentation

- Add arithmetic examples for Measurement
  ([`16874c4`](https://github.com/TimKleindick/general_manager/commit/16874c4a284f9c4533f5b2a35fdd7df7d5fb439f))

### Features

- Improve error handling in propertie methods
  ([`3b007ed`](https://github.com/TimKleindick/general_manager/commit/3b007edeb83c60b8fadb57ebe11ce38c56487eec))

### Refactoring

- Remove unused import from test_general_manager_meta.py
  ([`0a61bed`](https://github.com/TimKleindick/general_manager/commit/0a61bedd56a15f5fb1037cee08c641bebe8a5658))

### Testing

- Add comprehensive tests for GeneralManager properties
  ([`97d6677`](https://github.com/TimKleindick/general_manager/commit/97d66771be9159197a5277bc5e614c0345281a55))

- Add tests for GeneralManagerMeta __new__ method
  ([`3498186`](https://github.com/TimKleindick/general_manager/commit/34981869821611d9fba03d488fa5e3159f2c34f7))


## v0.4.6 (2025-06-04)

### Bug Fixes

- Pointer error in __parse_identification
  ([`d6b67c2`](https://github.com/TimKleindick/general_manager/commit/d6b67c2dc1b6f7b8df7542a587434fbea68e4b36))

### Refactoring

- Relocate AutoFacotory to seperate file
  ([`a970130`](https://github.com/TimKleindick/general_manager/commit/a970130a8674a4fe3ab28e35a9a139847aaa64ed))

- Replace getattr with direct access
  ([`054f1a9`](https://github.com/TimKleindick/general_manager/commit/054f1a9d50da5165a5ccc261dcc5789dcff69618))

### Testing

- Add AutoFactory test cases
  ([`a3fd909`](https://github.com/TimKleindick/general_manager/commit/a3fd909b35d39148277dfc4ff6ee20fb6db6df1e))

- Add unit test for GeneralManager deactivate class method
  ([`2e2a3b5`](https://github.com/TimKleindick/general_manager/commit/2e2a3b53dea752dd3248d85f2931fff855411870))

- Add unit tests for GeneralManager functionality
  ([`0b9235d`](https://github.com/TimKleindick/general_manager/commit/0b9235dfcd7de29aa0248c32f8c012835512aad3))

- Enhance AutoFactoryTestCase with teardown and type hints
  ([`958b2c3`](https://github.com/TimKleindick/general_manager/commit/958b2c338c8b2edc88d2991061e654a5f694a4cd))

- Update comments for clarity in GeneralManagerTestCase
  ([`8f6e0f0`](https://github.com/TimKleindick/general_manager/commit/8f6e0f0c18452f147cfec74662b8508da4e8ed99))


## v0.4.5 (2025-05-28)

### Bug Fixes

- Improve string parsing and comparison error handling in Measurement class
  ([`53f7543`](https://github.com/TimKleindick/general_manager/commit/53f7543f0bba0d9221f5df6d861dc34c473ba368))

### Testing

- Enhance Measurement class tests for addition, comparison, and pickling
  ([`c1acda2`](https://github.com/TimKleindick/general_manager/commit/c1acda27c1b36a4c1d98a7f2b55853e651990f52))


## v0.4.4 (2025-05-28)

### Bug Fixes

- Try to adjust changelog
  ([`3b60789`](https://github.com/TimKleindick/general_manager/commit/3b6078923e9ed3baf106bbf4062a1da772e551f0))

- Try to adjust changelog
  ([`2531dc1`](https://github.com/TimKleindick/general_manager/commit/2531dc1b774bffc14659591a44f3417da637f257))

- Try to adjust changelog
  ([`c990369`](https://github.com/TimKleindick/general_manager/commit/c990369579dea47d3812758bb77c56066dbc5381))

- Try to adjust changelog
  ([`cc92c5e`](https://github.com/TimKleindick/general_manager/commit/cc92c5e1f83b30c5d8959de6c61bdede980ae14a))

- Try to adjust changelog
  ([`7eab154`](https://github.com/TimKleindick/general_manager/commit/7eab154f0b9658ebe55311e59d287cab3770d595))

- Try to adjust changelog
  ([`6b0b601`](https://github.com/TimKleindick/general_manager/commit/6b0b6012ca164c1d73d71f73671ddb531bc25a4e))

### Continuous Integration

- Fixed pipeline
  ([`9831330`](https://github.com/TimKleindick/general_manager/commit/9831330bf090a04d9b8eb95aceda6e0fab29082e))


## v0.4.3 (2025-05-28)

### Bug Fixes

- Changelog
  ([`fdb1176`](https://github.com/TimKleindick/general_manager/commit/fdb117653a4269e1f6ba0d1e5072f82fe4dd3291))

- Semantic-releasec
  ([`eb80961`](https://github.com/TimKleindick/general_manager/commit/eb8096108ad35550dcacb427208d67fa5d97326f))

- Update the Command to also update the Changelog
  ([`d323a08`](https://github.com/TimKleindick/general_manager/commit/d323a081110c00eee99ab478348ad18407c67266))


## v0.4.2 (2025-05-28)

### Bug Fixes

- Improved Deploy Pipeline to work SSH based for commits
  ([`42a9dc9`](https://github.com/TimKleindick/general_manager/commit/42a9dc94e67207eaa3a6c6a009e7bc555b42a64b))

- Last chance for ssh commit
  ([`642f60c`](https://github.com/TimKleindick/general_manager/commit/642f60c49ce544bcefe7f60c554a93953b6cc4c1))

### Continuous Integration

- Add condition to trigger release job on push event
  ([`40afbe5`](https://github.com/TimKleindick/general_manager/commit/40afbe5e51866d9092ac02d496510c7bd5e7b5f2))

- Add ignore-token-for-push to use ssh
  ([`4773fb4`](https://github.com/TimKleindick/general_manager/commit/4773fb4cfc26b609d7d906b1b79fc818f5bd75f1))

- Add remote configuration for semantic release
  ([`73fe533`](https://github.com/TimKleindick/general_manager/commit/73fe533d5d4c616d7bbe7c7a6be7bca040a66917))

- Add step to configure SSH known_hosts for GitHub
  ([`31c5fe6`](https://github.com/TimKleindick/general_manager/commit/31c5fe6958c76c4ae8641db6c5b0d14dfdfabffa))

- Change pyproject.toml
  ([`7bd078e`](https://github.com/TimKleindick/general_manager/commit/7bd078ea960202a751071de98be9d4b28dd0c29a))

- Fix deploy key name
  ([`87479b5`](https://github.com/TimKleindick/general_manager/commit/87479b5e1f7c367e59f73b8f5338cf70285ecfe3))

- Ignore_token_for_push: true
  ([`eac1959`](https://github.com/TimKleindick/general_manager/commit/eac1959ccd9f8f506e4b8a9b8530ec433a77be47))

- Removed activation on tags for workflow
  ([`1e76c97`](https://github.com/TimKleindick/general_manager/commit/1e76c970e01e36304107d075a8b76a6a8f22e100))

- Removed url from settings
  ([`041aebd`](https://github.com/TimKleindick/general_manager/commit/041aebd1d2153db88bbfb87df4f2650e6a059146))

- Update Git remote URL to use SSH format
  ([`6d782a0`](https://github.com/TimKleindick/general_manager/commit/6d782a0355bce23402e6582a646f3d826f756214))

- Update SSH checkout configuration in workflow
  ([`4f887f6`](https://github.com/TimKleindick/general_manager/commit/4f887f6d968f3937ecf6d8bad18f6af688a2988e))

- Update SSH known_hosts setup and remove Git remote URL from pyproject.toml
  ([`3f8e74b`](https://github.com/TimKleindick/general_manager/commit/3f8e74ba45ba90695741bff2edd430f464fead12))

- Update SSH known_hosts setup for improved security
  ([`aedb7f9`](https://github.com/TimKleindick/general_manager/commit/aedb7f9b372072fc3dc0a3e88563600812f01b05))

- Workflow settings change
  ([`7305a97`](https://github.com/TimKleindick/general_manager/commit/7305a97351d673ddb99a4048b831f94eecfed1d2))

### Testing

- Fix m2m with factory can return empty list result
  ([`980f789`](https://github.com/TimKleindick/general_manager/commit/980f7895fe7b7b926b8521565615e92bb82b1894))


## v0.4.1 (2025-05-26)

### Bug Fixes

- Ci pipeline
  ([`07c258f`](https://github.com/TimKleindick/general_manager/commit/07c258fd817686ef145f2d21e93fed591404672f))

### Continuous Integration

- Add checkout
  ([`f7a5284`](https://github.com/TimKleindick/general_manager/commit/f7a5284aa99ec389274f94254196f0a5bb10636f))

- Add github to known hosts
  ([`cbe4d75`](https://github.com/TimKleindick/general_manager/commit/cbe4d755e84a04e778acd9b64f76787d89ed800e))

- Add remote to pyproject toml to enable ssh based releases
  ([`8dc2edb`](https://github.com/TimKleindick/general_manager/commit/8dc2edb92125770e7b96942eb7a5721bb7344ef8))

- Add ssh prefix for remote url
  ([`b9341b8`](https://github.com/TimKleindick/general_manager/commit/b9341b8ce2eb8b58387fff9999c2aeccfe55e238))

- Go back to basic
  ([`211827b`](https://github.com/TimKleindick/general_manager/commit/211827b88ebded3040562f8104217497ae895eef))

- Go back to https
  ([`db8365e`](https://github.com/TimKleindick/general_manager/commit/db8365e43835c7e9d611702e19fcca71caaba3df))

- Reorganize semantic release remote configuration in pyproject.toml
  ([`e51a097`](https://github.com/TimKleindick/general_manager/commit/e51a097ba7c0d4ca57fa1b8b6f1818d368184cad))

- Update remote configuration in pyproject.toml for semantic release
  ([`f9c2681`](https://github.com/TimKleindick/general_manager/commit/f9c26814d41ab4d2f753feab4dd4e0c219a423b9))


## v0.4.0 (2025-05-21)

- Initial Release
