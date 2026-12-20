# 0001 — Python + Flask instead of Spring Boot

**Status:** accepted (cycle 01) · **Date:** 2026-12-20

## Context
The roadmap planned Spring Boot, React, PostgreSQL and Docker. In the development environment of this cycle the Maven Central, npm and PyPI registries were not reachable, and no Docker daemon was available. Java 21 and Maven were installed, but no Spring dependency could be downloaded; Python 3.13 already had Flask, Pydantic, pandas, SciPy, openpyxl and ReportLab.

## Decision
Build the API with Flask 3 and Pydantic 2, keep a layered architecture that maps one-to-one to a Spring project (routes ≈ controllers, services ≈ `@Service`, repositories ≈ repositories, schemas ≈ DTOs), and keep the frontend in React + TypeScript as planned.

## Consequences
- Everything in the repository was actually run and tested; nothing depends on code that could not be executed.
- The statistical part (return attribution) benefits from pandas and SciPy.
- A Spring Boot port remains a meaningful future exercise; the domain rules and the SQL schema can be reused as they are.
