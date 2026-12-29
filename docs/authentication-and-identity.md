# Authentication and identity

This document explains how users sign up and log in, how requests are authenticated, and what we call on WorkOS to make that happen. Update it when a route changes.

## The short version

WorkOS owns users, passwords and sessions. We never store or check a password ourselves.

After a successful login the client holds two tokens. The access token is a signed JWT that the client sends with each request. We verify it ourselves, without calling WorkOS. The refresh token lives in a cookie and is only used to get a new access token when the old one expires.

All the auth routes are under /api/auth. The code is in app/modules/identity.

    POST /api/auth/signup        create an account
    POST /api/auth/login         get tokens
    POST /api/auth/verify-email  submit the emailed code
    POST /api/auth/forgot-password  email a password reset link
    POST /api/auth/refresh       get a new access token
    POST /api/auth/logout        end the session

## What WorkOS does for us

- Stores passwords and checks them. We never keep a password or a hash of one.
- Applies password rules, including rejecting passwords known to be breached.
- Creates, emails and checks verification codes.
- Creates password reset tokens, emails the link and hosts the page where the new password is set.
- Manages sessions, issues both tokens, and ends all of a user's sessions when their password is reset.
- Rate limits sensitive actions such as sending emails.
- Offers MFA, SSO and organizations, which we can add later. We don't support them yet.

The trade-off is that login and signup depend on WorkOS being up.

## Setting it up

You need a WorkOS environment with email and password login turned on, and two values from its dashboard in your .env file:

    WORKOS_CLIENT_ID=client_...
    WORKOS_API_KEY=sk_...

The app will not start without them. The API key is a secret and must only ever be on the server.

CORS_ALLOW_ORIGINS must also be set. It is read as a JSON list, so use [] if you have no origins to list.

WORKOS_ISSUER is optional. It is the issuer we expect inside access tokens, and it defaults to https://api.workos.com/user_management/ followed by your client ID. Set it only if your tokens carry a different one, for example with a custom auth domain.

The app also needs Postgres, and checks the connection when it starts. To run the API and Postgres together in Docker:

    ./scripts/dev.sh

The script runs "alembic upgrade head" in the app container before starting, so the users table exists and you don't need Alembic installed on your machine.

## Signup

    POST /api/auth/signup
    {"email": "person@example.com", "password": "their password", "first_name": "Ada", "last_name": "Lovelace"}

The first and last name are optional and can be up to 100 characters each. The route is public, so anyone who can reach the API can create an account.

We create the user in WorkOS first and then save a copy in our users table. WorkOS checks the password rules; we never store the password.

WorkOS API called: POST https://api.workos.com/user_management/users.

On success the answer is 201 with the new user. It does not log them in, so the client calls login next. If the email still needs verifying, that login is what sends the code (see Email verification). By default, emails will need verification in WorkOS dashboard and will be sent from WorkOS shared domain on a first login attempt.

    {
      "success": true,
      "message": "operation completed successfully",
      "data": {"id": "user_01...", "email": "person@example.com", "first_name": "Ada", "last_name": "Lovelace"}
    }

The id here is the WorkOS user ID, not the ID of our database row.

What can go wrong:

- 409 "A user with this email already exists".
- 422 if WorkOS rejects the data, for example a weak password. The message is the error codes WorkOS sent back.
- 422 if our own checks fail, such as a bad email or a name that is too long. This one is FastAPI's validation response.
- 503 "Could not create the user, please try again" if the database save fails.
- 503 "Identity provider is unavailable".

### Keeping WorkOS and our database in step

The two writes cannot be done in one transaction, so we handle failure ourselves. If the database save fails, we delete the user from WorkOS so the same email can sign up again.

WorkOS API called: DELETE https://api.workos.com/user_management/users/{user_id}.

Saving is safe to repeat. The row is matched on email: if there is already one, it is updated instead of added. This also covers a leftover row for someone who was deleted in the dashboard and signed up again. The row keeps its old database ID in that case, so keep that in mind once other tables point at users.

Some cases are not covered. If the delete fails too, we log "Orphaned WorkOS user" with the ID, and someone has to delete it in the dashboard. If the server dies between the two writes, or the create call times out after WorkOS has already made the user, nothing is logged by that rule. The email then shows as taken and has no row here until the user is deleted in the dashboard.

Users created directly in the WorkOS dashboard get no row in our database.

## Login

    POST /api/auth/login
    {"email": "person@example.com", "password": "their password"}

The email is trimmed and lowercased, then sent to WorkOS along with the password, the caller's IP address and their user agent. WorkOS uses the last two to spot abuse.

WorkOS API called: POST https://api.workos.com/user_management/authenticate, with grant_type "password".

On success we return the access token in the body and set the refresh token as a cookie:

    {
      "success": true,
      "message": "operation completed successfully",
      "data": {"access_token": "eyJ..."}
    }

What can go wrong:

- 401 "Invalid email or password".
- 403 "Verify your email to log in". The body also has a pending_authentication_token. WorkOS emails the user a code, and the client finishes with verify-email. If your WorkOS environment requires verification, this includes everyone who has just signed up.
- 403 "This account needs another way to log in". This covers MFA, SSO, choosing between several organizations and similar extra steps, none of which we support yet.
- 422 if the body is missing a field or the email is not a valid address. This one is FastAPI's own validation response, so its shape differs from our other errors.
- 503 "Identity provider is unavailable".

## Email verification

A user with an unverified email cannot log in until they enter a code that WorkOS emails them. We don't generate, store or send the code.

1. The client calls signup, then login with the same email and password.
2. WorkOS emails the code. Login answers 403 with a pending_authentication_token.
3. The user types the code into the frontend.
4. The client sends both to verify-email.

    POST /api/auth/verify-email
    {"pending_authentication_token": "...", "code": "123456"}

WorkOS API called: POST https://api.workos.com/user_management/authenticate, with grant_type "urn:workos:oauth:grant-type:email-verification:code".

On success the answer is the same as login, access token in the body and refresh cookie set, so the user is now verified and logged in.

To send a new code, call login again and use the newest code and token. There is no separate resend route.

What can go wrong:

- 400 "Invalid or expired code, log in again to get a new one".
- 403 "This account needs another way to log in", if WorkOS wants a further step such as MFA.
- 422 if a field is missing or empty.
- 503 "Identity provider is unavailable".

The email only goes out if verification email is turned on in the WorkOS dashboard, under Emails, Configuration. That is set per environment. By default it comes from welcome@workos-mail.com. When testing, use a real inbox: WorkOS accepts example.com addresses but silently drops the mail.

## Password reset

    POST /api/auth/forgot-password
    {"email": "person@example.com"}

This only starts the reset. WorkOS emails a link, the user sets a new password on WorkOS's AuthKit page, and then logs in again through our app. The new password never passes through our API.

WorkOS API called: POST https://api.workos.com/user_management/password_reset.

The answer is always the same, so nobody can use this route to find out who has an account:

    {"success": true, "message": "If that account exists, we've sent a link"}

What can go wrong:

- 429 "Too many requests, try again in a minute". WorkOS allows 3 reset requests per email per minute. We don't retry, so the answer comes back at once.
- 422 if the email is missing or not valid.
- 503 "Identity provider is unavailable".

A successful reset ends all of the user's sessions, so their next refresh fails. An access token already issued keeps working until it expires. The reset also marks an unverified email as verified.

In the WorkOS dashboard, check that the password reset email is turned on under Emails, Configuration. The reset page is set under Applications, your application, Redirects. Leave the default to use the AuthKit page.

The email comes from access@workos-mail.com by default. WorkOS does not guarantee delivery from that shared domain, so set up your own email domain or provider before going to production.

A redirect URI is a required, allowlisted callback URL that indicates the location to return a user after the authentication process is complete. Set it in the WorkOS dashboard.

If we later want our own reset page, we point that setting at the frontend and add a route that calls POST /user_management/password_reset/confirm with the token and new password.

## Refresh

    POST /api/auth/refresh

There is no body and no Authorization header. The browser sends the refresh token cookie by itself.

WorkOS API called: POST https://api.workos.com/user_management/authenticate, with grant_type "refresh_token".

The response looks the same as login. WorkOS may hand back a new refresh token, so we always write whatever it returns into the cookie.

What can go wrong:

- 401 "Not authenticated" if there is no cookie.
- 401 "Session expired, log in again" if WorkOS no longer accepts the token. We delete the cookie, and the client should send the user to the login screen.
- 503 if WorkOS is down. The cookie is kept, so the client can simply try again.

## Logout

    POST /api/auth/logout
    Authorization: Bearer <access token>

We read the session ID out of the access token and ask WorkOS to end that session, then delete the cookie. The response is 204 with no body. Logging out of a session that has already ended also counts as success.

WorkOS API called: POST https://api.workos.com/user_management/sessions/revoke.

If the access token is missing or expired the answer is 401, so a client with an expired token should call refresh first and then log out. If WorkOS is down the answer is 503 and the cookie is kept, so the user can try again.

One thing to know: logout does not kill access tokens that were already issued. Because we check them locally, a token keeps working until it expires. How long that is gets set in the WorkOS dashboard, so keep it short.

## The refresh token cookie

It is called refresh_token and lasts 30 days. It is HttpOnly, so JavaScript cannot read it. It is Secure, so browsers send it over HTTPS (some make an exception for localhost, some don't). SameSite is Lax, so other sites cannot use it to make POST requests for the user. Its path is /api/auth, so it is not sent to the rest of the API.

The frontend should keep the access token in memory rather than in local storage. When the page reloads or a request comes back 401, call refresh to get a new one.

Cross-origin requests are not set up yet. The CORS_ALLOW_ORIGINS setting is required at startup, but no CORS middleware uses it, so a frontend on a different origin will not work for now.

## Timings and durations

Two lifetimes are decided by WorkOS, not by our code. Look for the session settings in the WorkOS dashboard to see or change them.

The access token lifetime is how long one access token works before the client has to refresh. Shorter is safer, because a token keeps working after logout until it expires, but it means more refresh calls.

The session lifetime is how long a user can stay logged in. Once WorkOS ends the session, refresh returns 401 and the user has to log in again.

Two durations are set in our code.

The refresh token cookie lasts 30 days (set_refresh_cookie in api/routes.py). The 30 days start again every time we set the cookie, which is on each login and refresh. This is only how long the browser keeps the token. It does not make the token work any longer than WorkOS allows.

The public keys used to check access tokens are cached for 1 hour (TokenService in application/token_service.py). This is not a token lifetime. It only controls how often we download the keys again.

We allow no leeway on expiry, so a token is rejected as soon as its expiry time passes. If the server clock is wrong, good tokens can be rejected or expired ones accepted, so keep it synced.

## Protecting a route

Add CurrentUserDep to any route that needs a logged in user:

    from app.modules.identity.api.dependencies import CurrentUserDep

    @router.get("/orders")
    async def list_orders(current_user: CurrentUserDep):
        ...

The client sends the access token as "Authorization: Bearer <token>". We check its signature against WorkOS's public keys, check that it has not expired, and check that it was issued by WorkOS for our client ID. Anything wrong gives a 401.

WorkOS API called: GET https://api.workos.com/sso/jwks/{client_id}, to download the public keys. They are cached for an hour, so this does not happen on every request. If the keys cannot be downloaded the answer is 503.

current_user is a UserPrincipal (app/core/principal.py), built only from what is inside the token: the WorkOS user ID, session ID, organization ID, roles, permissions and entitlements. The organization ID is empty for a user who is not in one. It has no name or email.

Routes can require a role or a permission with RequireAnyRole and RequirePermissions from app/modules/authorization. POST /api/orders requires the admin or member role.

## Errors

Services and routes do not catch WorkOS errors one by one. Every WorkOS call is wrapped like this:

    with WorkOS_Errors.handle():
        await client.user_management...

The wrapper (infrastructure/workos_errors.py) turns WorkOS and token errors into our own exceptions (domain/exceptions.py). Each exception knows its status code and message, and one handler in app/shared/exceptions.py turns it into a response:

    {"success": false, "message": "Invalid email or password"}

Anything unexpected from WorkOS, including a wrong API key, becomes a 503 and is logged. If every login suddenly returns 503, check the logs and your API key.

Signup uses WorkOS_Errors.signup() instead. It does the same, and also treats a rejected request as bad input from the caller.

A rate limit from WorkOS becomes a 429 on every route.

To add a new error, add an exception class with a status code and message, and raise it. If it comes from a WorkOS error code, map that code in workos_errors.py.

## Where things live

    api/routes.py                          the auth routes and the cookie
    api/dependencies.py                    CurrentUserDep
    api/schemas.py                         the request bodies
    application/authentication_service.py  signup, login, email verification, password reset
    application/session_service.py         refresh and logout
    application/token_service.py           access token checks
    infrastructure/workos_client.py        the WorkOS client
    infrastructure/workos_errors.py        error translation
    infrastructure/user.py                 the users table
    domain/exceptions.py                   our auth errors

## Not built yet

MFA, SSO, choosing an organization and permission checks.

Changes made to a user in WorkOS later, such as a new name or a deletion, are not copied to our users table. Only signup writes to it.
