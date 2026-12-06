# LedgerAI Workspace Rules

- **Never read, open, inspect, print, or display `.env` files** (including `.env`, `.env.local`, `.env.*.local`, or any credential/key JSON files) with `read_file`, shell commands, Python scripts, or any other tool.
- **Never stage, commit, or push `.env` files** or credential files to git or GitHub. Always verify `git status` excludes secrets before staging or pushing.
- Use [`.env.example`](.env.example) as the schema reference when documenting or guiding environment configuration.
