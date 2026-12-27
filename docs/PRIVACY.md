# Privacy

## What stays on your computer
Everything Health OS saves is a plain file in `data/`. Git ignores that folder. The scripts send nothing anywhere, except phone reminders if you
turn those on. There is no account, server or analytics.

## What does not stay on your computer
- **Your AI agent**, unless its model runs on your own computer ([ANY-AI.md](ANY-AI.md)). What you type, photos you send and files it reads (including lab results) go to its provider. For Claude Code, retention and
  whether chats may train future models depend on your plan and settings: https://code.claude.com/docs/en/data-usage. Check that before sharing
  lab results. The app also keeps a local copy of your chats.
- **Food lookups.** The agent may search for a food or barcode. It is told never to include anything about you.
- **Phone reminders (off by default).** They pass through an [ntfy](https://docs.ntfy.sh/privacy/) server. On the public server anyone who knows your
  topic name can read it, so setup makes a long random one, and messages say only that a check-in is waiting. You can run your own server.

With reminders on, new LabCorp PDFs in `data/labs/` are imported on this computer at the morning check. No LabCorp PDF needs to be shown to the agent: `bin/labs.py import` parses it on your computer. The agent does see the results once it discusses them.

## Backup
`data/` exists only on this computer until you back it up. Options:
- Your normal disk backup.
- A **private** repo of its own. Your files are then on that host's servers, readable by anyone with access to the account:
  ```sh
  cd data && git init && printf 'labs/\nphotos/\n' > .gitignore && git add . && git commit -m "backup"
  gh repo create my-health-data --private --source . --push
  ```
  From then on the agent commits there after logging. Leave out the last command to keep the history on this computer only.
- Data somewhere else: replace `data` with a symlink, or set `HEALTH_OS_DATA=/path` for every session.

## Deleting
Turning a module off forgets the setup answers only it used, keeps its files, and lists them so you can delete them. Delete `data/` to erase everything Health OS stored.
Chats and backups are separate.

## Before you publish a fork
`bin/health.py doctor` fails if anything in `data/` is tracked by git. Edits you make to skills or docs are not covered: read your diff.
