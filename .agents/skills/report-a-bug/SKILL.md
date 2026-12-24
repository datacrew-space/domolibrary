---
name: report-a-bug
description: File a bug report or feature request for the domolibrary Python package on GitHub, for the person you are working with. Use when a domolibrary call fails or returns something wrong and the cause is in the library, when a Domo API is missing or its docs are wrong, or when the person says "report this", "log a bug", "file an issue" or "send feedback".
---

# Report a bug or send feedback

Issues go to <https://github.com/datacrew-space/domolibrary/issues>. They are **public**. Do the
digging yourself, then show the person the finished report and post it only after they say yes.

A security problem never goes in an issue. Send the person to
[SECURITY.md](https://github.com/datacrew-space/domolibrary/blob/main/SECURITY.md).

## 1. Check that it is the library

- Get the installed version:
  `python -c "import importlib.metadata as m; print(m.version('domolibrary'))"`.
  If a newer one exists, upgrade in a scratch environment and try again. 4.x is no longer fixed.
- Status 401 or 403 usually means the credential or its grants. See
  <https://domolibrary.datacrew.space/guides/authenticating-to-domo/>.
- Read the source of the function that failed. Say which line you think is wrong, or say that you
  don't know. Don't present a guess as the cause.

## 2. Reproduce it

Cut it down to the fewest lines that still fail. Use only calls that read from Domo. If the bug is in
a call that creates, changes or deletes something, ask the person before you run it again.

If you can't reproduce it, say so in the report.

## 3. Look for an existing issue

```bash
gh issue list --repo datacrew-space/domolibrary --state all --search "<function name or error text>"
```

Without `gh`, open `https://github.com/datacrew-space/domolibrary/issues?q=<words>`. If the issue
exists, offer to add a comment with what is new.

## 4. Write it

For a bug, use these headings. They match the form on GitHub.

```markdown
### What happened

### What you expected

### Code that reproduces it

### Error text

### Versions
domolibrary, Python, operating system

### Where the cause might be
File and line, or "not known"
```

For a feature request or other feedback: `### What you are trying to do`, `### What is missing or hard`,
`### Domo API, if you know it`.

Use the function name and the symptom as the title:
`get_dataset_by_id raises KeyError when the DataSet has no owner`.

## 5. Take out everything private

An error's text includes the **Domo instance name**, and often ids, names and part of Domo's reply. Go
through the code, the error, the traceback and the title:

- **Remove:** access tokens, passwords, client secrets, cookies, session ids, request headers.
- **Replace with placeholders:** the instance name (`mycompany`), ids, email addresses, names of
  people, DataSets, cards and pages, and any row of data.
- **Shorten:** file paths that contain a user or company name.

If a real token was ever printed, tell the person to revoke it in Domo.

## 6. Ask, then post

Show the person the exact title and body, and say that it will be public and posted from their GitHub
account. Wait for a yes.

Write the body to a file so the shell doesn't change it:

```bash
gh issue create --repo datacrew-space/domolibrary --title "<title>" --body-file report.md
```

Don't pass `--label`: only maintainers can set labels. If `gh` is missing or not signed in, give the
person the text and the form to paste it into:
<https://github.com/datacrew-space/domolibrary/issues/new/choose>.

Give them the link to the new issue. If you worked around the bug in their code, leave a comment there
with that link.
