# Outside timer for the scheduled jobs

GitHub often starts scheduled jobs hours late or skips them (Nov–Dec 2026: the
Groww feed ran 3–8 times a day instead of ~68; the nightly ran 8–17 hours late).
A free outside timer, cron-job.org, starts the jobs on time instead.
GitHub's own schedule stays in place as a backup:

- The morning brief sends only once a day. A second start that day stops at the duplicate check.
- A second nightly or feed run only re-checks the data. The jobs queue one at a time, so they never clash.

## 1. Make a GitHub token (5 min)

1. Open https://github.com/settings/personal-access-tokens/new
2. **Token name:** `IPO Lens timer`. **Expiration:** Custom, 1 year from today.
3. **Repository access:** Only select repositories → `rbx92/IPO-ChatGPT`.
4. **Permissions → Repository permissions → Actions:** Read and write. Leave everything else as it is.
5. **Generate token**, then copy it (it starts with `github_pat_`). It is shown only once.

The token can only start this repo's jobs. It cannot read or change any code.

## 2. Add three jobs on cron-job.org (10 min)

Sign up at https://console.cron-job.org/signup. Then go to **Settings → Time zone → Asia/Kolkata**.

For each row below: **Create cronjob**, then fill in:

- **URL:** `https://api.github.com/repos/rbx92/IPO-ChatGPT/actions/workflows/<file>/dispatches`
- **Schedule:** Custom, as in the table
- **Advanced → Request method:** POST
- **Advanced → Headers:**
  - `Authorization` = `Bearer <your token>`
  - `Accept` = `application/vnd.github+json`
  - `Content-Type` = `application/json`
- **Advanced → Request body:** `{"ref":"main"}`

| Job | `<file>` | Schedule (IST) |
|---|---|---|
| Morning brief | `telegram-daily-brief.yml` | Every day, 07:58 |
| Nightly prices | `nightly-data-update.yml` | Mon–Fri, 19:45 |
| Groww feed | `groww-subscriptions-hourly.yml` | Mon–Fri every 15 min, 09:00–17:00; every hour at :17 at other times |

For the Groww feed, make two cronjobs with the same URL: one for the 15-minute window on weekdays, one hourly.

## 3. Check it

- **Test run** on cron-job.org should show **HTTP 204**. A job starts under GitHub → Actions within a few seconds.
- **401:** the token was pasted wrong or has expired.
- **404:** the token is missing the Actions permission or this repository.
- Renew the token before it expires: generate a new one and paste it into the three jobs.
