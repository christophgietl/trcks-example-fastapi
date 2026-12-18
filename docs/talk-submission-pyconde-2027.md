# Talk submission for PyCon DE 2027

This file contains the draft submission for the PyCon DE 2027 call for
proposals. Submit it at
[pretalx.com/pyconde-2027/cfp](https://pretalx.com/pyconde-2027/cfp).
The call closes on 20 December 2026, 23:59 CET, and you can edit your
submission in Pretalx until then. The form treats the abstract as a short
description for the schedule and social media, and the organizers publish
the description on the conference webpage. The conference runs from 20 to
22 April 2027 in Heidelberg, and speakers deliver their talks in person.

## Quick form choices

- Submission type: Talk, 30 minutes
- Track: Core Python & Web
- Topic: Django, Web Frameworks & APIs
- Language: English
- Level: Intermediate

## Title

Two Tracks and a Type Checker: Railway-Oriented Programming for FastAPI

## Abstract

```text
Raising exceptions in the service or repository layer is a double-edged
sword. Either you raise `HTTPException` and thereby couple your application
layer to FastAPI and HTTP. Or you define your own domain exception classes
and risk FastAPI returning an HTTP 500 error whenever you forget to
handle them.

Railway-oriented programming (ROP) solves this dilemma: every domain error
travels as a typed value in the return type, on a failure track that
short-circuits the success track.
The type checker then knows the exact union of failures, and it flags every
caller that forgets one at type-check time.

I demonstrate the pattern with a FastAPI application for subscription
management. Its `create_subscription` method declares four domain errors
in its return type, and those errors travel from the repository and the
service to the router. At the HTTP edge, a `match` statement maps every
domain error to its HTTP response, and exhaustiveness becomes a static
guarantee. Live on stage, I will add a fifth domain error, and you
will watch Pyright flag the exact router line that lacks a `case` — before
a single test runs.

The talk also draws the boundaries: exceptions remain the right tool for
technical errors, such as a lost database connection, and third-party
libraries that raise get bridged at repository edges. You will leave with a
criterion for domain errors versus technical errors, a migration path for
FastAPI, Flask, or Django applications, and honest trade-offs.
```

## Description

```text
PROBLEM

A well-known problem, sharpened by a real project. FastAPI's own documentation
pattern is to raise `HTTPException` from anywhere in the call stack. That
hides failures from function signatures, couples business logic to HTTP, and
leaves unhandled error paths to surface at runtime. I hit each of these in
project work, which led me to build the case study this talk presents.

WHY NOW

Typed Python is mainstream, but failure handling is its remaining blind spot.
Three recent developments make a Result-based style practical for the first
time: structural pattern matching (`match`), exhaustiveness checking via
`assert_never`, and PEP 695 type aliases for readable error unions. FastAPI's
popularity makes the HTTP edge the perfect place to demonstrate the pattern.

SOLUTION

Railway-oriented programming (Scott Wlaschin's term): every domain error
travels in the return value; success and failure form two tracks; the first
failure short-circuits the remaining steps. Technical errors, such as a lost
database connection, still propagate as exceptions. A `match` statement with
`assert_never` at the router turns exhaustive error handling into a static
guarantee that Pyright enforces.

SHAPE OF THE TALK

The talk runs 25 minutes plus 5 minutes of Q&A. It moves from the
failure-hiding status quo to the two-track model, a live Pyright demo,
trade-offs and migration paths, and takeaways.

WHO SHOULD ATTEND

Developers who build or maintain typed web applications with FastAPI (or
Django, Flask, or Litestar) and want failures in their signatures. Attendees
need FastAPI basics and reading-level type hints. No functional programming
background is required.

MAIN TAKEAWAYS

1. A clear criterion: return domain errors, raise technical errors.
2. A pattern: error unions in return types, railway composition through the
   layers, and an exhaustive `match` with `assert_never` at the HTTP edge.
3. Proof: a live demonstration that a type checker catches unhandled domain
   errors before runtime, plus a starting point for adopting the pattern.

CASE STUDY AND REPRODUCIBILITY

Everything is open source under the MIT license: a complete FastAPI
application built with FastAPI, SQLAlchemy, and trcks, type-checked with
Pyright in strict mode on Python 3.15, with architecture rules enforced by
import-linter and coverage enforced at 100%. Attendees can reproduce the
demo with two commands: `uv run pyright` and `uv run pytest`. I will share
the repository and library links during the talk.
```

## Notes

```text
Case-study declaration: this talk is a case study of applying the
railway-oriented programming pattern. It uses the open-source libraries
FastAPI, SQLAlchemy, and trcks. It does not present the design of trcks in
depth.

Disclosure: I am the author of trcks. The talk presents the pattern, not the
library, and names alternatives such as dry-python/returns on stage. All
demonstration code is open source and reproducible:
https://github.com/christophgietl/trcks-example-fastapi (MIT license),
library documentation at https://christophgietl.github.io/trcks/.

Freshness: this talk presents new material. My talk 'Eliminate hidden
exceptions via railway-oriented programming' at the Swiss Python Summit 2026
introduced ROP in Python and compared three libraries: Expression, returns,
and trcks. This submission is a new talk that goes deeper in a different
direction: a complete FastAPI case study that follows a real request through
the repository, service, and router layers, a live Pyright demonstration of
exhaustive error handling, and a migration path for existing web
applications.

Outline: the talk is rehearsed to 25 minutes, leaving 5 minutes for questions.

0:00–2:00   Hook: a function signature that lies. What can go wrong in a
            method that returns `SubscriptionWithProduct`? None of it shows
            in the type.
2:00–5:00   The problem: invisible failure modes, HTTP coupling in service
            layers, and no exhaustiveness. Where exceptions remain the right
            tool: technical errors.
5:00–8:00   The idea: two tracks. Result as a tagged 2-tuple, the family of
            Result-like types (Rust, Go, dry-python/returns, trcks), and the
            before/after signature of `create_subscription` with four domain
            errors.
8:00–12:00  The railway end to end: the repository chain (including the
            bridge that converts SQLAlchemy's `IntegrityError` into a domain
            error), the service chain, and the router chain. How the error
            union grows station by station.
12:00–15:00 Live demo: I add a fifth domain error to the service's return
            type and run `uv run pyright`. Pyright flags the exact router
            line that lacks a `case`. I add the case, rerun, and the check
            passes.
15:00–18:00 The payoffs: failure paths become testable values (the case
            study enforces 100% test coverage), the domain layer stays
            framework-agnostic, and frozen error dataclasses carry the IDs
            and statuses that keep messages consistent.
18:00–21:00 Beyond FastAPI: the same service method behind Django, Flask,
            Litestar, a Celery task, a GraphQL resolver, or a CLI. Honest
            trade-offs, and when NOT to use the pattern.
21:00–23:00 Takeaways, call to action, and pointers to the repository.
23:00–30:00 Questions and buffer.

Demo: a live Pyright run against the open-source repository, with a recorded
fallback in case of technical problems. I need a projector with an HDMI or
USB-C connector.

Logistics: I will deliver the talk in person in Heidelberg and am available
on all three conference days (20–22 April 2027). I am happy to expand the
talk to a 45-minute slot if the committee prefers.

Previous speaking: I gave the talk 'Eliminate hidden exceptions via
railway-oriented programming' at the Swiss Python Summit 2026 (30 minutes,
22 October 2026). Abstract and schedule:
https://talks.python-summit.ch/swiss-python-summit-2026/talk/XNHXFL/
Slides:
https://www.python-summit.ch/recordings/sps26_1-02_christoph_gietl_-_eliminate_hidden_exceptions_via_railway-o/sps26_1-02_christoph_gietl_-_eliminate_hidden_exceptions_via_railway-o.pdf
A video recording is not available yet.

Travel: I do not intend to apply for the financial aid program.
```

## Before you submit

- Add your full name and affiliation to the speaker profile. The call requires
  both, and it accepts at most three talks per organization.
- Answer the recording-release and first-time-speaker questions in the form.
