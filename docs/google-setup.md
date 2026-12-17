# Connecting Order Desk to a real Google Sheet

About 15 minutes, once. You need a Google account and the project already installed (README, "Setup", steps 1 to 3). Until this is done the app runs on the local Excel workbook, so nothing here blocks the demo.

The app logs in to Google as a **service account**: a robot Google account that belongs to your project. It can only see what you share with it, and you'll share exactly one Sheet. Google's screens move around now and then, so if a button has a slightly different name, look for the nearest match.

## 1. Create a Google Cloud project

1. Go to https://console.cloud.google.com and sign in.
2. Click the project picker in the top bar, then **New project**.
3. Name it `order-desk`, leave the rest as it is, and click **Create**.
4. When it's ready, make sure `order-desk` is the project shown in the top bar.

## 2. Turn on the Google Sheets API and the Google Drive API

1. Open the menu (☰), then **APIs & Services**, then **Library**.
2. Search for **Google Sheets API**, open it and click **Enable**.
3. Go back to the Library, search for **Google Drive API**, open it and click **Enable**.

The app itself reads and writes only through the Sheets API. The Drive API is there because the `gspread` library's own setup guide asks for both, and turning it on gives the robot no extra access: it still sees only what you share with it.

## 3. Create the service account

1. Open the menu (☰), then **IAM & Admin**, then **Service accounts**.
2. Click **Create service account**.
3. Name it `order-desk`. Google fills in the ID. Click **Create and continue**.
4. On the step about roles or permissions, **add no role** and click **Continue**, then **Done**. It needs no access to your Cloud project. Its only access will be the one Sheet you share with it.

## 4. Download its key

1. In the list of service accounts, click the one you just made.
2. Open the **Keys** tab, click **Add key**, then **Create new key**.
3. Choose **JSON** and click **Create**. A `.json` file downloads.
4. In a terminal, from the project folder, move it into place and make it readable only by you. Replace the file name with the one you downloaded:

```bash
mkdir -p credentials
mv ~/Downloads/order-desk-1234abcd5678.json credentials/service-account.json
chmod 600 credentials/service-account.json
```

This file is a password for the robot account. Git ignores it (`.gitignore` covers `credentials/` and `*service-account*.json`). Don't email it, upload it or paste it into a chat. If it ever leaks, delete the key on the same **Keys** tab and make a new one.

5. Find the robot's email address. It's shown on the service account's page, or run this, which prints only that one line of the file:

```bash
grep client_email credentials/service-account.json
```

It looks like `order-desk@order-desk-123456.iam.gserviceaccount.com`.

## 5. Create the Sheet and share it with the robot

1. Go to https://sheets.new to make a blank Google Sheet. Name it something like `Hollins & Marsh Order Desk (demo)`.
2. Click **Share**.
3. Paste the robot's email address, set its role to **Editor**, untick **Notify people**, and click **Share** (or **Send**). If Google warns that the address is outside your organisation, that's expected for a service account.
4. Share **only this Sheet**. Never share a folder, your whole Drive, or "Anyone with the link".

## 6. Tell the app which Sheet to use

1. Copy the Sheet's ID from its web address. In

   `https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdEFG/edit#gid=0`

   the ID is the long part between `/d/` and `/edit`.
2. In `.env`, set:

```
STORE=sheets
SHEET_ID=1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdEFG
GOOGLE_SERVICE_ACCOUNT_FILE=credentials/service-account.json
```

## 7. Fill the Sheet with the demo data

```bash
.venv/bin/python -m orderdesk.seed --store sheets --reset
```

It creates the 15 tabs (Orders, OrderItems, Inbox and the rest) and prints one line per tab with its row count, such as `Orders 80 rows`. Look at the Sheet: the tabs are there. The blank `Sheet1` tab that Google made is left alone, and you can delete it.

`--reset` wipes and refills every Order Desk tab. Without it, the command refuses to touch a Sheet that already has orders, so the team's real data can't be wiped by accident.

## 8. Run the app on the Sheet

```bash
.venv/bin/streamlit run app/Today.py
```

To check it really is the Sheet: change a customer's name in the `Customers` tab, click **Refresh from the Sheet** in the app's sidebar, and the new name shows. The app keeps what it read for 30 seconds, to stay inside Google's limits, but it always reads the cell again just before it changes anything.

## If something goes wrong

The app shows Google's problems as "Couldn't open the Sheet: …". The seed command in step 7 prints the full error, so run it when the app's message isn't enough.

| What you see | What it means | What to do |
|---|---|---|
| `SHEET_ID is not set: add the Sheet's ID to .env` | `.env` has no Sheet ID | Do step 6. |
| `No such file or directory: 'credentials/service-account.json'` | The key isn't where `.env` says | Do step 4, or fix `GOOGLE_SERVICE_ACCOUNT_FILE`. |
| **403**: `PermissionError`, or "Couldn't open the Sheet:" with nothing after it | Google refused. Either the Sheet isn't shared with the robot, or an API isn't turned on | Run the seed command and read the error printed above `PermissionError`. If it says an API "has not been used in project … or it is disabled", do step 2 and wait a few minutes. Otherwise do step 5 with the exact `client_email`, as **Editor**. |
| **404**: `SpreadsheetNotFound`, or `<Response [404]>` | No Sheet has that ID | Copy the ID again (step 6). Leave out `/edit` and anything after it. |
| **429**: `Quota exceeded` … `per minute per user` | Google allows about 60 writes a minute, and filling a brand-new Sheet uses about that many | Wait a minute and run the same seed command again. The second run is lighter because the tabs already exist. If it happens while reading the inbox, wait a minute and press **Retry** on the messages that failed. |
| Creating the key is refused because of an organisation policy (for example `iam.disableServiceAccountKeyCreation`) | Your Google Workspace blocks service-account keys | Use a project under a personal Google account, or ask your Workspace admin. |
| `Column '…' is missing from the header of tab '…'` | A column heading in the Sheet was renamed or deleted | Put the heading back exactly as it was. Moving columns around is fine. |
| A tab suddenly looks empty, or `Tab '…' is not in the Google Sheet` | An Order Desk tab was renamed or deleted. When the app starts, it adds an empty tab under any missing name | Delete the empty tab and rename the old one back. Or start again with the seed command and `--reset`. |

## Keep it safe

- The robot can edit only the Sheet you shared with it. To cut it off, remove it from that Sheet's **Share** list, or delete its key on the **Keys** tab.
- The Sheet's **File**, then **Version history** shows every change and who made it (the app's changes show as the robot's email), and can restore an earlier version.
- Set a monthly spend limit on the Claude side too (README, "Sign in to Claude").
