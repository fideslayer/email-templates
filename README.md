# FidesLayer email templates

The emails FidesLayer sends to people, as versioned HTML.

| Template | Sent when | Sender |
| --- | --- | --- |
| [`passwordless-email.html`](passwordless-email.html) | A person signs in with an email code or magic link | Auth0 Passwordless Email connection |

Screenshots: one-time code and magic link, light and dark, desktop and phone, in
[`evidence/`](evidence/README.md).

## Template rules

- `passwordless-email.html` is the one source of the email: edit it by hand, except the logo cells between `<!--logo ...-->` and `<!--/logo-->`, which the build step writes. It is Auth0 Liquid. Keep `{{ code }}` (the one-time code) and
  `{{ link }}` in the `send == "link"` branch (the magic link).
- Every template passes WCAG 2.1 A/AA markup checks: `python3 scripts/check-email-accessibility.py`.

## Change a template

1. Edit `passwordless-email.html`. A logo is a `<!--logo assets/...png CLASS--><!--/logo-->` pair that names a PNG in the [assets](https://github.com/fideslayer/assets) submodule; never use an image or a URL.
2. Fill the logo marks, which draws each PNG as a table of coloured cells (no image, no network): `pip install pillow && git submodule update --init && python3 scripts/build-passwordless-email.py`.
3. Refresh the screenshot evidence (needs Chromium or Google Chrome):

   ```sh
   python3 scripts/render-passwordless-email-template.py
   ```

4. Commit the template and the files in `evidence/`. CI rejects a template change
   without fresh evidence.

## Consumers

[`fideslayer/infrastructure`](https://github.com/fideslayer/infrastructure) pins this
repository as a git submodule at `infra/modules/auth0/email-templates` and loads each
template with OpenTofu `file()`. A template change reaches Auth0 only after the
submodule pin moves in that repository.
