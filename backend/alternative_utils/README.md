# Alternative Backend Utilities

This folder contains alternative implementations from the MedGraph-AI-punar branch.

## Files

### auth_utils.py

A simpler, more straightforward JWT authentication implementation using `jose` library.

- Uses HTTPBearer for token extraction
- Simpler token creation and decoding
- Good for rapid prototyping or simpler auth requirements

### db.py

A lightweight MongoDB connection utility using Motor (async MongoDB driver).

- Direct database connection setup
- Simpler than the full infrastructure layer
- Useful for quick database access patterns

## When to Use

These alternative implementations can be useful when:

- You need a simpler auth setup for prototyping
- You want a more direct database access pattern
- You're building microservices that don't need the full infrastructure layer

## Main Implementation

The main codebase uses a more structured approach:

- `app/core/security.py` for authentication with bcrypt password hashing
- `app/infrastructure/db/database.py` for database management
- `app/api/dependencies.py` for dependency injection

Both approaches are valid - choose based on your project's complexity needs.
