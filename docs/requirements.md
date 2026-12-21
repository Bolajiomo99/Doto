# Requirements

The list Doto is judged against. Tick a line only after checking it on the live HTTPS site.

## Required

Checked on <https://doto.up.railway.app> on 22 December 2026. D6 and D7 wait for a person: someone new to Doto trying it, and another developer following the README.

### Deployment and technical
- [x] D1. Live on a public HTTPS URL, hosted on Railway
- [x] D2. Passwords are never stored in plain text
- [x] D3. Secrets and API keys are kept out of the repository
- [x] D4. All traffic is over HTTPS
- [x] D5. Usable on a phone screen and in a desktop browser
- [ ] D6. A first-time user can sign up, create a list and tick off an item without instructions
- [ ] D7. Another developer can run the app locally by following the README

### Data
- [x] T1. All lists and items are stored on the server, not only in the browser
- [x] T2. Logging in from a different browser or device shows the same lists and items
- [x] T3. One user can never read or change another user's data, including by editing URLs or API requests

### Authentication
- [x] A1. Sign up with an email (or username) and password
- [x] A2. Log in and log out
- [x] A3. The session persists across refreshes until log out or expiry
- [x] A4. Signed-out visitors cannot see or reach any list data and are sent to the login page
- [x] A5. Clear errors for wrong credentials, duplicate accounts and empty fields

### Lists
- [x] L1. Create a list with a name
- [x] L2. Rename a list
- [x] L3. Delete a list, with a confirmation step
- [x] L4. See all of your own lists, and only your own

### Items
- [x] I1. Add an item to a list
- [x] I2. Edit an item's text
- [x] I3. Mark an item done, and not done again
- [x] I4. Done items look different from open ones
- [x] I5. Delete an item
- [x] I6. Each list shows how many items are open

## Stretch goals

Only after everything above works.

- [x] S1. Due dates, with overdue items highlighted
- [x] S2. Reorder items by drag and drop
- [x] S3. Filter by All, Open and Done, with "clear completed"
- [ ] S4. Password reset by email, or sign-in with Google or GitHub
- [x] S5. Share a list with another user
- [x] S6. Automated tests on every push
- [x] S7. Full keyboard use and screen-reader labels
- [x] S8. Dark and light mode

## How to check the ones that are easy to get wrong

| Requirement | Check |
| --- | --- |
| T2 | Add an item in one browser, log in from another, and see it there |
| T3 | With accounts A and B, copy a list URL and an item id from A. As B, try to open, rename, tick and delete them. Every attempt gives "not found", and A's data is unchanged |
| A3 | Refresh, then close and reopen the browser: still signed in. Log out, press Back: no list data shows |
| A4 | In a private window, open a list URL directly: it goes to the login page |
| A5 | Submit empty fields, a wrong password, and an email that already has an account |
| D6 | Hand it to someone who has never seen it, say nothing, and watch |
