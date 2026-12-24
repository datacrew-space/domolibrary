---
title: Using domolibrary with an AI agent
description: A ready-made instruction block for Claude Code, Cursor or ChatGPT, and what an agent cannot do for you.
---

# Using domolibrary with an AI agent

An AI agent can write domolibrary scripts for you if it reads the docs first.
Point it at the [repository](https://github.com/datacrew-space/domolibrary), or
paste the pages it needs. Paste only docs, never your `.env` file.

## An instruction block to paste

```text
You are helping me write Python scripts that automate Domo with the domolibrary
library (https://github.com/datacrew-space/domolibrary), version 5. Version 5 is
a rewrite: do not use 4.x examples you may remember.

Rules:
- Install: follow apidocs/getting-started/install.md in that repository. It needs
  Python 3.13 or newer and uv. The `cl` dependency comes from GitHub, never PyPI.
- Credentials: read them from a .env file or environment variables
  (DOMO_INSTANCE, DOMO_ACCESS_TOKEN), loaded with python-dotenv. Never write a
  token, password or client secret into code, into a command, or into this chat.
  If a value is missing, tell me which variable to set and stop.
- Auth: use DomoTokenAuth from domolibrary.auth for scripts. Before anything
  bigger, run auth.who_am_i() once to confirm the credential works.
- Routes first: prefer the route functions in domolibrary.routes, such as
  get_dataset_by_id(dataset_id, auth), over the classes in domolibrary.classes.
- Async: every call is async. Put calls inside "async def main()" and start it
  with asyncio.run(main()). In a notebook, use await directly.
- Errors: catch the specific error a route raises. All of them derive from
  DomoError. Do not catch a bare Exception around a Domo call.
- Safety: start with read-only calls. Before any call that creates, changes or
  deletes something in Domo, show me what it will do and wait for my yes.
- If a route, class or argument is not in the docs or source, say so. Do not
  guess a name.
- Bugs: if domolibrary itself is wrong, or is missing something I need, offer to
  report it. Follow these steps, and ask me before you post anything:
  https://raw.githubusercontent.com/datacrew-space/domolibrary/main/.agents/skills/report-a-bug/SKILL.md
```

## Let your agent report bugs

When a call fails and your script is not the cause, ask your agent:

```text
Report this domolibrary bug. Follow
https://raw.githubusercontent.com/datacrew-space/domolibrary/main/.agents/skills/report-a-bug/SKILL.md
```

It checks your version, cuts the problem down to a few lines, looks for an
existing issue and writes the report. Issues are public, so it takes out your
instance name, ids and credentials, and shows you the text before it posts from
your GitHub account.

To write one yourself, use the
[issue forms](https://github.com/datacrew-space/domolibrary/issues/new/choose).

## What an agent cannot do for you

- **It cannot see your Domo.** Give it DataSet ids and your instance name, and
  let it run read-only calls to look.
- **It should not hold your credentials.** Create the `.env` file yourself, as in
  [Authenticating to Domo](authenticating-to-domo.md).

See [How domolibrary is organised](../concepts/how-it-is-organised.md) for the
route and class layout, and [Errors](../concepts/errors.md) for what to catch.
