# Contributing

Python 3.10+ is all you need. There are no runtime or test dependencies.

    git clone https://github.com/rrahimizadeh/trellisfolio-launch-kit
    cd trellisfolio-launch-kit
    python -m unittest -v

## Reporting a bug

Open an issue with your Python version, the command, the output, the exit code
and the smallest JSON file that shows the problem. Replace real product names
and dates with invented ones.

## Changing code

- Add a test that fails without your change.
- Keep the tool offline and free of runtime dependencies.
- Treat exit codes (0 ready, 1 blocked, 2 invalid input) and existing JSON
  fields as a public interface. Discuss changes to them in an issue first.
- For a new check, explain in an issue which release failure it prevents and
  who should have to record it. Every required check blocks existing users
  until they add evidence.

Contributions are accepted under the Apache-2.0 license.
