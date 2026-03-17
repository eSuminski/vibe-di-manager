# Environment
- command to run python: python3
- default shell: bash
- git is installed, all git work should be kept local for now

# Project Details
- project name: DI-Manager
- project description: A dependency injection manager for Python projects.
- license: MIT

# Coding Guidelines
- Use type hints everywhere possible
- Use tabs for indentation
- Use docstrings for all modules, classes, and functions
- Use standard Python naming conventions
- Code should be modular and follow the single responsibility principle
- Avoid global state and prefer dependency injection
- Write a happy path test for each function (use the built in unit test and mock libraries)
  - If there is an anticipated exception, write a sad path test for it
  - the tests should be facilitated using the built in unittest module