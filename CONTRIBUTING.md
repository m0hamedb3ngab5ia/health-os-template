# Contributing

Thanks for helping improve Health OS.

## License of contributions

Health OS is [MIT licensed](LICENSE). By opening a pull request you agree that your contribution is your own work, or that you have
the right to submit it, and that it is released under the same license.

## How to contribute

- **Never include real health data**, yours or anyone's, in code, tests, issues or screenshots. Make the numbers up.
- Run `python3 -m unittest discover tests`. No dependencies and no network in tests.
- A new number or health rule needs a source and a strength in `docs/EVIDENCE.md`.
- New features are a module that is off by default, or part of an existing one.
- One change per pull request, against `main`.
