# Architecture

This describes the app as built.

## The pieces

| Piece | Choice | Why |
| --- | --- | --- |
| Web app | FastAPI, with pages rendered by Jinja | One Python service serves pages and actions, so there is one thing to run and deploy |
| Small updates | HTMX | Ticking an item updates that row without a separate JavaScript app |
| Accounts | Supabase Auth | Password hashing, sessions and reset emails are handled for us |
| Data | Supabase Postgres with row level security | The database itself refuses to return another user's rows |
| Hosting | Railway | Runs the Python service and gives it a public HTTPS address |

## Signing in

1. The login form posts to Doto, which passes the email and password to Supabase Auth.
2. Supabase returns an access token and a refresh token.
3. Doto keeps them in `Secure`, `HttpOnly`, `SameSite=Lax` cookies, so page scripts cannot read them.
4. Each request verifies the token before doing anything. With no valid session, the visitor goes to the login page.
5. Logging out ends the session in Supabase and clears the cookies.

Every form that changes something also carries a CSRF token.

### Google and GitHub

1. The button opens `/auth/google` or `/auth/github`. Doto makes a random secret, keeps it in a cookie, and sends the visitor to Supabase with only its fingerprint (PKCE).
2. Supabase deals with Google or GitHub and sends the visitor back to `/auth/callback` with a code.
3. Doto trades the code and the secret for a session. A code taken from someone else's browser is useless without their cookie.

Supabase joins a Google or GitHub login to the account with the same email address. That is only safe when addresses are confirmed. Otherwise a stranger could sign up with your address, wait for you to log in with Google, and still know the password. So Doto asks Supabase what is switched on, and shows these buttons **only when Confirm email is on**. There is no setting for it in Doto.

An account without a password cannot type one to confirm its own deletion. It has to have logged in within the last 10 minutes instead.

### Emails

| Email | Link | What it does |
| --- | --- | --- |
| Confirm your address | `/confirm` | Finishes signing up |
| Reset your password | `/reset` | Sets a new password and logs out every device |
| Password changed | none needed | Warns the owner |

- Opening a link does nothing by itself. The visitor still presses a button, because some mail services open every link to scan it, and each link works once.
- The page after "Forgot password" is the same whether or not the address has an account. The email is sent after the page, so the time it takes gives nothing away either.
- The texts are in [`supabase/templates/`](../supabase/templates).

## Data model

```mermaid
erDiagram
  USERS ||--|| PROFILES : has
  USERS ||--o{ LISTS : owns
  LISTS ||--o{ ITEMS : contains
  LISTS ||--o{ LIST_MEMBERS : "is shared with"
  USERS ||--o{ LIST_MEMBERS : joins
  LISTS ||--o{ LIST_INVITES : has
  USERS {
    uuid id PK "managed by Supabase Auth"
  }
  PROFILES {
    uuid id PK, FK
    text name
    timestamptz created_at
  }
  LISTS {
    uuid id PK
    uuid user_id FK
    text name
    text icon
    timestamptz created_at
  }
  ITEMS {
    uuid id PK
    uuid list_id FK
    uuid user_id FK
    text text
    boolean is_done
    timestamptz done_at
    date due_on
    bigint position
    timestamptz created_at
  }
  LIST_MEMBERS {
    uuid list_id PK, FK
    uuid user_id PK, FK
    boolean can_edit
  }
  LIST_INVITES {
    uuid id PK
    uuid list_id FK
    text email
    boolean can_edit
    text token_hash
    timestamptz expires_at
  }
```

- Deleting a list deletes its items. Deleting an account deletes its profile, lists and items.
- A person cannot have two lists with the same name, ignoring capitals.
- `support_messages` holds what people send from the contact page. The app can add to it but never read it, and a daily job deletes messages older than 12 months.
- `items (list_id, user_id)` references `lists (id, user_id)`, so an item can never sit in someone else's list.
- Names and item text cannot be blank.
- `due_on` is a plain date with no time. "Today" follows the time zone of the browser.
- `position` sets the order inside a list. `reorder_items` swaps the positions of the tasks it is given, and runs as the signed-in user, so it cannot touch anyone else's.
- Open counts are calculated from the items, not stored, so they cannot drift.

## Keeping users apart

Row level security is on for every table. Lists and items have policies for select, insert, update and delete. Each asks the same question: does this belong to the caller, or has its owner shared it with them? Doto queries the database **with the signed-in user's own token**, so those policies apply to every request.

The Supabase secret key skips row level security, so the core app does not use it. If a later feature needs it, that use gets its own review.

## Sharing

| | Owner | Can edit | Can view |
| --- | --- | --- | --- |
| See the list and its tasks | Yes | Yes | Yes |
| Add, change, tick, reorder and delete tasks | Yes | Yes | No |
| Rename or delete the list, change its icon | Yes | No | No |
| Invite, change or remove people | Yes | No | No |
| Leave the list | No | Yes | Yes |

1. The owner types an email address. Doto makes a random link and stores its SHA-256 fingerprint, never the link.
2. The owner sends the link. Doto does not email invitations.
3. The person logs in or signs up, then joins. The link works only for an account with that email address, once, for 7 days.

Joining needs both the address and the secret link, so neither is enough alone.

Nobody can write to `list_members` to add themselves. The only way in is the `answer_invite` function, which checks the link and the address and uses up the invitation. A task always belongs to the owner of its list, whoever typed it, so it stays when a person leaves.

Someone else's list and a list that does not exist give the same "not found" page.

## Pages

| Page | Address | Signed out |
| --- | --- | --- |
| Sign up | `/signup` | Open |
| Log in | `/login` | Open |
| Google or GitHub | `/auth/google`, `/auth/github`, `/auth/callback` | Open |
| Confirm an address | `/confirm` | Open, needs the emailed link |
| Forgotten password | `/forgot`, `/reset` | Open, `/reset` needs the emailed link |
| Starter lists | `/welcome` | Goes to `/login` |
| My Lists | `/lists` | Goes to `/login` |
| One list | `/lists/{id}` | Goes to `/login` |
| Today and Completed | `/today`, `/completed` | Goes to `/login` |
| Invitation | `/join/{link}` | Goes to `/login`, then back |
| Settings | `/settings` | Goes to `/login` |
| Features, about, help, contact, privacy, terms | `/features`, `/about`, `/help`, `/contact`, `/privacy`, `/terms` | Open |
| Not found and error | any | Open, shows no data |

The full set of screens, including empty, loading and error states, is in the [Figma file](https://www.figma.com/design/xiUx1RRuxIsBdIVAYqcwTs/To-Do-List?node-id=0-1).
