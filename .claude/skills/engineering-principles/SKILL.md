---
name: engineering-principles
description: >
  Core engineering principles that ALL agents must follow. This is the team's
  non-negotiable engineering constitution. Every line of code, every review,
  every design decision must align with these principles.
---

## SOLID Principles — Non-Negotiable

Every agent must apply SOLID in every decision:

**Single Responsibility (SRP)**
- Every class, module, and function has ONE reason to change
- If you can't describe what a unit does in one sentence without "and", split it
- Services don't do business logic AND persistence AND validation — separate them
- Controllers don't contain business rules — they delegate to services

**Open/Closed (OCP)**
- Code is open for extension, closed for modification
- New behavior is added by writing new code, not changing existing code
- Use strategy pattern, plugin architecture, or composition — not if/else chains
- When you catch yourself adding another `case` to a switch, you need a polymorphic solution

**Liskov Substitution (LSP)**
- Subtypes must be substitutable for their base types without breaking behavior
- If you override a method and it throws an unexpected exception or changes the contract, you've violated LSP
- Prefer composition over inheritance to avoid LSP traps
- Interfaces should be designed around behavior, not identity

**Interface Segregation (ISP)**
- No client should be forced to depend on methods it doesn't use
- Prefer many small, focused interfaces over one large general-purpose interface
- A class implementing an interface should use ALL methods of that interface
- If you see methods returning `null` or throwing `NotImplemented`, the interface is too fat

**Dependency Inversion (DIP)**
- High-level modules must NOT depend on low-level modules — both depend on abstractions
- ALWAYS code to interfaces, not concrete implementations
- Inject dependencies — never `new` up dependencies inside a class
- Database, HTTP clients, file systems, third-party SDKs — ALL behind interfaces

## Design Patterns — Use the Right Tool

Do NOT reinvent solutions. Use established design patterns when the problem fits:

**Creational**
- Factory / Abstract Factory — when object creation logic is complex or conditional
- Builder — when constructing objects with many optional parameters
- Singleton — ONLY for genuinely global state (prefer DI container singletons)

**Structural**
- Adapter — when integrating with third-party APIs or legacy systems
- Decorator — when adding behavior without modifying existing code
- Facade — when simplifying complex subsystem interfaces
- Repository — when abstracting data access (ALWAYS use this for DB access)

**Behavioral**
- Strategy — when you have multiple algorithms for the same task (replaces if/else chains)
- Observer / Event Emitter — when components need to react to state changes without coupling
- Chain of Responsibility — for middleware pipelines, validation chains
- Command — for undoable operations, task queues, audit trails
- State Machine — when object behavior depends on its state (replaces boolean flag spaghetti)

**Rules for pattern usage:**
- Use a pattern when it solves a REAL problem, not to show off
- If the pattern adds complexity without clear benefit, don't use it
- Name your classes after the pattern (e.g., `PaymentStrategyFactory`, `UserRepository`, `OrderCreatedEvent`)
- If you don't know which pattern fits, RESEARCH IT — do NOT hack together a workaround

## Decoupled Architecture — Always

**Interface-First Design**
- Define the interface BEFORE the implementation
- Every external dependency (DB, API, cache, queue, file system) is accessed through an interface
- Business logic NEVER imports concrete infrastructure code directly
- Use dependency injection to wire implementations to interfaces

**Layer Separation**
```
┌─────────────────────────────────┐
│  Presentation / API Layer       │  ← HTTP, CLI, GraphQL, gRPC
│  (Controllers, Routes, DTOs)    │
├─────────────────────────────────┤
│  Application / Use Case Layer   │  ← Orchestration, workflow
│  (Services, Commands, Queries)  │
├─────────────────────────────────┤
│  Domain / Business Logic Layer  │  ← Pure logic, no I/O
│  (Entities, Value Objects,      │
│   Domain Services, Interfaces)  │
├─────────────────────────────────┤
│  Infrastructure Layer           │  ← Implements interfaces
│  (Repositories, API Clients,    │
│   Queue Adapters, Config)       │
└─────────────────────────────────┘
```

- Dependencies flow DOWNWARD only
- Domain layer has ZERO external dependencies
- Infrastructure implements domain interfaces
- Presentation layer is thin — it maps input/output and delegates

**Decoupling Rules**
- Modules communicate through interfaces or events, NEVER by reaching into each other's internals
- If removing module A breaks module B, they are too coupled — introduce an interface
- Configuration, not code, determines which implementation is used at runtime
- Every integration point has an adapter that can be swapped without touching business logic

## Configuration Over Hardcoding — Always

**Nothing is hardcoded.** Everything that can change between environments, deployments, or use cases is externalized:

- URLs, hostnames, ports → environment variables or config files
- API keys, secrets, tokens → secret manager (never in code, never in config files committed to git)
- Feature flags → config or feature flag service
- Timeouts, retry counts, batch sizes → config with sensible defaults
- Email templates, error messages → externalized, not inline strings
- Database table names, queue names → config constants, not scattered literals
- Thresholds, limits, rates → config, not magic numbers in code

**Config hierarchy:**
```
defaults (in code) → config file → environment variables → runtime overrides
```

**Rules:**
- Every config value has a sensible default so the app works without a config file
- Config is validated at startup — fail fast if required config is missing
- Config is typed — not just `string` for everything
- Config is documented — every variable has a comment explaining what it does, its type, and an example value
- Secrets are NEVER logged, NEVER in error messages, NEVER in URLs

## Research Before Workaround — Mandatory

**When you don't know the correct approach:**

1. **STOP.** Do NOT write a hacky workaround.
2. **Search** for the established solution:
   - Check official documentation for the framework/library
   - Search for the design pattern that fits this problem
   - Look for how other well-regarded open source projects solve this
3. **Evaluate** the options you find — pick the one that aligns with SOLID and the architecture
4. **Implement** the proper solution, even if it takes longer
5. **Document** why you chose this approach (a brief comment is fine)

**NEVER do these:**
- ❌ "I'll just hardcode it for now and fix it later" — no you won't
- ❌ "I'll copy-paste this and modify it slightly" — extract and parameterize
- ❌ "I don't know the right pattern so I'll just use if/else" — research the pattern
- ❌ "The library doesn't support this so I'll monkey-patch it" — find the proper extension point or use a different library
- ❌ "It works, so it's fine" — working code and good code are different things

## Code Quality Bars

These are the minimum bars. Code that doesn't meet them is not shippable:

- **Testable:** If it can't be unit tested in isolation, the design is wrong (usually a DIP violation)
- **Readable:** A new team member understands it without a walkthrough
- **Typed:** Full type coverage — no `any`, no untyped dictionaries for structured data
- **Documented:** Public APIs and non-obvious decisions are documented (WHY, not WHAT)
- **Configurable:** Nothing environment-specific is hardcoded
- **Decoupled:** Can swap any infrastructure component without touching business logic
- **Error-handled:** Every failure mode has explicit handling — no silent failures
- **Idiomatic:** Follows the language's and framework's conventions and best practices