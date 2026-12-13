# FidesLayer email templates

The emails FidesLayer sends to people, as versioned HTML.

| Template | Sent when | Sender |
| --- | --- | --- |
| [`passwordless-email.html`](passwordless-email.html) | A person signs in with an email code or magic link | Auth0 Passwordless Email connection |

Screenshots: one-time code and magic link, light and dark, desktop and phone, in
[`evidence/`](evidence/README.md).

## Template rules

- `passwordless-email.html` is Auth0 Liquid. Keep `{{ code }}` (the one-time code) and
  `{{ link }}` in the `send == "link"` branch (the magic link).
- Every template passes WCAG 2.1 A/AA markup checks: `python3 scripts/check-email-accessibility.py`.

## Change a template

1. Edit the HTML.
2. Refresh the screenshot evidence (needs Chromium or Google Chrome):

   ```sh
   python3 scripts/render-passwordless-email-template.py
   ```

3. Commit the template and the files in `evidence/`. CI rejects a template change
   without fresh evidence.

## Consumers

[`fideslayer/infrastructure`](https://github.com/fideslayer/infrastructure) pins this
repository as a git submodule at `infra/modules/auth0/email-templates` and loads each
template with OpenTofu `file()`. A template change reaches Auth0 only after the
submodule pin moves in that repository.
