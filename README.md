# FidesLayer email templates

The emails FidesLayer sends to people, as versioned HTML.

| Template | Sent when | Sender |
| --- | --- | --- |
| [`passwordless-email.html`](passwordless-email.html) | A person signs in with an email code or magic link | Auth0 Passwordless Email connection |
| [`workspace-invite.html`](workspace-invite.html), [`.txt`](workspace-invite.txt), [`.subject.txt`](workspace-invite.subject.txt) | A member invites an email address to a workspace | auth-service |

Screenshots: one-time code and magic link ([`evidence/`](evidence/README.md)) and the workspace invite ([`evidence/workspace-invite/`](evidence/workspace-invite/workspace-invite.md), with the Gmail web render in [`gmail-web.md`](evidence/workspace-invite/gmail/gmail-web.md)), light and dark, desktop and phone.

## Template rules

- `passwordless-email.html` is the one source of the email: edit it by hand, except the logo cells between `<!--logo ...-->` and `<!--/logo-->`, which the build step writes. It is Auth0 Liquid. Keep `{{ code }}` (the one-time code) and
  `{{ link }}` in the `send == "link"` branch (the magic link).
- Every template passes WCAG 2.1 A/AA markup checks: `python3 scripts/check-email-accessibility.py`.

- `workspace-invite.html` is a [minijinja](https://docs.rs/minijinja) template that auth-service renders (HTML-escaped). Placeholders: `inviter`, `workspace`, `role`, `sign_in_url`, `recipient`, and `show_inviter` (true when the inviter is known). `.txt` is the plain-text part (not escaped) and `.subject.txt` the subject. Every address is wrapped in `<a href="mailto:..." style="color:inherit;text-decoration:none">` so Gmail, Apple Mail and Outlook keep the design colours instead of adding their own blue underlined auto-link (copy and paste stay clean, unlike a zero-width character). Refresh its screenshots with `python3 scripts/render-workspace-invite-template.py`.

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
submodule pin moves in that repository. [`fideslayer/auth-service`](https://github.com/fideslayer/auth-service) pins it too and embeds the workspace invite at build time.
