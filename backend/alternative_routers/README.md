# Alternative Router Implementations

This folder contains alternative router implementations from the MedGraph-AI-punar branch.

## Overview

These routers follow a simpler, flatter architecture pattern compared to the main `app/api/v1/` implementation.

## Routers

### alerts.py

Guardian/caretaker alert system for medication adherence monitoring.

### auth.py

User authentication endpoints (register, login, profile).

### drugs.py

Drug search functionality with MongoDB regex queries.

### interactions.py

Drug interaction checking endpoints.

### prescriptions.py

Prescription management and OCR processing.

### scan.py

Simple OCR upload endpoint for prescription scanning.

### schedules.py

Medication scheduling endpoints.

## Architecture Differences

**Alternative Routers (this folder):**

- Flatter structure - routers directly in backend/routers/
- Uses simpler `auth_utils.py` and `db.py`
- More straightforward dependency injection
- Good for hackathons and rapid development

**Main Implementation (app/api/v1/):**

- Layered architecture with clear separation of concerns
- Domain-driven design principles
- Infrastructure layer abstraction
- Better for production and scalable systems

## Usage

To use these alternative routers, you would need to:

1. Update `main.py` to import from `alternative_routers` instead of `app/api/v1`
2. Ensure `auth_utils.py` and `db.py` from `alternative_utils` are in place
3. Adjust dependencies as needed

Both approaches are valid - the main implementation is better for production, while these alternatives are great for quick prototyping.
