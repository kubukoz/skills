---
name: scala-style
description: General-purpose Scala 3 writing style — pure FP, given-based DI, braces syntax, naming conventions. Use whenever writing or editing Scala code, regardless of project, unless the project's own CLAUDE.md/docs explicitly override a rule.
---

# Scala writing style

A general Scala 3 style distilled from real project guidelines and corrections. Apply by default when writing or editing Scala code. If the current project has its own conventions (a CLAUDE.md, `docs/backend.md`, etc.) that conflict, the project's own docs win — treat this skill as the fallback baseline, not an override.

## Core principles

- **Purely functional by default.** Unmanaged side effects (anything outside an effect system like `IO`) must be avoided at all cost. No local mutation, no imperative loops — use tail recursion, `for`-comprehensions over pure values, or a State-monad-like shape instead.
  - No `var`, no `mutable.*Builder` (e.g. `List.newBuilder`), no in-place mutation of arrays/maps.
  - To conditionally accumulate a list, prefer `Option.when(cond)(value)` per branch + `.flatten`, or build `(cond, value)` pairs and `.collect`, over a mutable builder.
  - Exception: library APIs that mutate internally (doobie `Update[T]`, JDBC statements, etc.) are fine — the rule is about code you write, not opaque library internals.
  - Exception: hot paths where you're deliberately optimizing (avoiding allocations, avoiding intermediate collections, etc.) may use `var`, mutable builders, or in-place mutation — but keep the mutation local/contained (don't leak a mutable reference out of the function), and prefer this only when there's an actual performance reason, not as a default style.
- **If a function must do raw side effects**, name it with an `Unsafe` suffix so callers can spot it immediately.
- **Type annotations on all public members.** Don't rely on inference at API boundaries.
- **Braces, not significant whitespace.** Always use `{ }` for blocks — don't opt into whitespace-sensitive syntax.

## Effects & concurrency

- Use Cats Effect `IO` for concurrency: `parTraverse`, `parTraverseN`, `Ref`/`Deferred`, `cats.effect.std`, etc.
- Use `fs2` for file/process/compression/streaming operations.
- Use Scodec (with its combinator syntax, not manual byte fiddling) for binary data.
- When sequencing more than ~2 effects, write a `for`-comprehension instead of chaining `*>` / `.*>`. A single `*>` between two short expressions is fine; a multiline chain of them is not — it hides the imperative shape of what's happening.
  ```scala
  // prefer
  for {
    _ <- a
    _ <- b
    _ <- c
  } yield ()

  // over
  a *> b *> c
  ```
- Prefer `liftN`/`parLiftN` over `mapN`/`parMapN` when constructing a case class from independent effects (doesn't apply to Ciris config, which has its own idiom).

## Abstraction & typeclasses

- Define business-logic traits as `Alg[F[_]]`. Whether implementations are concrete against `IO` or stay tagless (`F[_]` all the way through) is a project-level choice — follow whatever the current project already does; default to concrete `IO` implementations only when the project has no established convention either way.
- Name the default trait implementation `instance` — never `apply`. For repositories specifically, prefer `sql` over `instance`.
- If an implementation needs a named class (rather than an anonymous instance), make its constructor `private` and expose construction only through the `instance`/`sql` factory.

## Dependency wiring

- Pass service-like dependencies as `given`, not explicit constructor arguments, so downstream code picks them up via `using`/implicit search rather than manual threading.
  - Constructors/factories declare deps as `(using x: X, y: Y)`.
  - At the composition root, bind with `given X <- X.instance.toResource` (or `given X = new XImpl`) — never bind a plain `val` and pass it by hand.
  - This matters most once you have more than one or two services wiring into each other — it's what keeps composition roots from turning into manual argument-threading.

## Dependencies & tooling

- No milestone/snapshot/otherwise-unstable dependency versions unless explicitly asked for.
- When you need to check a library's API, latest version, or available functions/modules, use the **Cellar** skill (or equivalent dependency-introspection tool) rather than guessing.
- Prefer language-server/compiler tooling (e.g. Metals MCP `compile-*`/`import-build` tools) over shelling out to a build tool directly, when both are available.

## Workflow hygiene

- Ignore unused-import warnings while actively iterating; clean them up right before committing.
- Format/lint only the files you touched before commit (e.g. a scoped `scalafmt`/`scalafix` run), not the whole tree — unless the project's own convention says otherwise (some projects intentionally run whole-project formatting, e.g. in worktrees).
