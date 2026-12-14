# Contributing Guide

Thank you for your interest in contributing! Feature ideas, bug reports, and pull requests are always welcome.

## Development Workflow

1. **Fork** this repository and clone it locally:
   ```bash
   git clone https://github.com/<your-username>/smart-folder-organizer.git
   cd smart-folder-organizer
   ```
2. Create a feature branch:
   ```bash
   git checkout -b feat/my-feature
   ```
3. Make your changes and add unit tests under `tests/`.
4. Verify all tests pass:
   ```bash
   python -m unittest discover -s tests -v
   ```
5. Commit your changes with a clear message and open a **Pull Request**.

## Guidelines

- Keep **zero external runtime dependencies** (Python 3.10+ standard library only).
- Preserve all filesystem safety protections (dry-run preview, collision-safe renaming, active-download skipping, `.git` guard, and undo history).
- Update `README.md` whenever CLI flags or configuration options change.
