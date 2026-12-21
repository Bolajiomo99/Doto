# Architecture

**Status: proposed.** Nothing here is built yet. Python, Supabase and Railway are decided. FastAPI, Jinja and HTMX are the recommendation, and can still change before coding starts.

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

## Data model

```mermaid
erDiagram
  USERS ||--o{ LISTS : owns
  LISTS ||--o{ ITEMS : contains
  USERS {
    uuid id PK "managed by Supabase Auth"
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
    date due_on "stretch"
    integer position "stretch"
    timestamptz created_at
  }
```

- Deleting a list deletes its items.
- `items (list_id, user_id)` references `lists (id, user_id)`, so an item can never sit in someone else's list.
- Names and item text cannot be blank.
- Open counts are calculated from the items, not stored, so they cannot drift.

## Keeping users apart

Row level security is on for both tables, with policies for select, insert, update and delete that require `user_id = auth.uid()`. Doto queries the database **with the signed-in user's own token**, so those policies apply to every request.

The Supabase secret key skips row level security, so the core app does not use it. If a later feature needs it, that use gets its own review.

Someone else's list and a list that does not exist give the same "not found" page.

## Pages the core app needs

| Page | Address | Signed out |
| --- | --- | --- |
| Sign up | `/signup` | Open |
| Log in | `/login` | Open |
| My Lists | `/lists` | Goes to `/login` |
| One list | `/lists/{id}` | Goes to `/login` |
| Not found and error | any | Open, shows no data |

The full set of screens, including empty, loading and error states, is in the [Figma file](https://www.figma.com/design/xiUx1RRuxIsBdIVAYqcwTs/To-Do-List?node-id=0-1).
