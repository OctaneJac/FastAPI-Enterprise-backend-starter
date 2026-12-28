# Authentication and identity

This document explains how users log in, how requests are authenticated, and what we call on WorkOS to make that happen. Update it when a route changes.

## The short version

WorkOS owns users, passwords and sessions. We never store or check a password ourselves.

After a successful login the client holds two tokens. The access token is a signed JWT that the client sends with each request. We verify it ourselves, without calling WorkOS. The refresh token lives in a cookie and is only used to get a new access token when the old one expires.

All the auth routes are under /api/auth. The code is in app/modules/identity.

## Setting it up

You need a WorkOS environment with email and password login turned on, and two values from its dashboard in your .env file:

    WORKOS_CLIENT_ID=client_...
    WORKOS_API_KEY=sk_...

The app will not start without them. The API key is a secret and must only ever be on the server.

WORKOS_ISSUER is optional. It is the issuer we expect inside access tokens, and it defaults to https://api.workos.com/user_management/ followed by your client ID. Set it only if your tokens carry a different one, for example with a custom auth domain.

There is no signup route yet, so create your test users in the WorkOS dashboard.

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
- 403 "Verify your email to log in". The body also has a pending_authentication_token. We don't have a route to finish verification yet, so for now the user cannot get further.
- 403 "This account needs another way to log in". This covers MFA, SSO, choosing between several organizations and similar extra steps, none of which we support yet.
- 422 if the body is missing a field or the email is not a valid address. This one is FastAPI's own validation response, so its shape differs from our other errors.
- 503 "Identity provider is unavailable".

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

## Protecting a route

Add CurrentUserDep to any route that needs a logged in user:

    from app.modules.identity.api.dependencies import CurrentUserDep

    @router.get("/orders")
    async def list_orders(current_user: CurrentUserDep):
        ...

The client sends the access token as "Authorization: Bearer <token>". We check its signature against WorkOS's public keys, check that it has not expired, and check that it was issued by WorkOS for our client ID. Anything wrong gives a 401.

WorkOS API called: GET https://api.workos.com/sso/jwks/{client_id}, to download the public keys. They are cached for an hour, so this does not happen on every request. If the keys cannot be downloaded the answer is 503.

current_user is a UserPrincipal (app/core/principal.py), built only from what is inside the token: the WorkOS user ID, session ID, organization ID, roles, permissions and entitlements. The organization ID is empty for a user who is not in one. It has no name or email.

We pass roles and permissions through but nothing checks them yet.

## Errors

Services and routes do not catch WorkOS errors one by one. Every WorkOS call is wrapped like this:

    with WorkOS_Errors.handle():
        await client.user_management...

The wrapper (infrastructure/workos_errors.py) turns WorkOS and token errors into our own exceptions (domain/exceptions.py). Each exception knows its status code and message, and one handler in app/shared/exceptions.py turns it into a response:

    {"success": false, "message": "Invalid email or password"}

Anything unexpected from WorkOS, including a wrong API key, becomes a 503 and is logged. If every login suddenly returns 503, check the logs and your API key.

To add a new error, add an exception class with a status code and message, and raise it. If it comes from a WorkOS error code, map that code in workos_errors.py.

## Where things live

    api/routes.py                          the three routes and the cookie
    api/dependencies.py                    CurrentUserDep
    api/schemas.py                         the login request body
    application/authentication_service.py  login
    application/session_service.py         refresh and logout
    application/token_service.py           access token checks
    infrastructure/workos_client.py        the WorkOS client
    infrastructure/workos_errors.py        error translation
    domain/exceptions.py                   our auth errors

## Not built yet

Signup, email verification, password reset, MFA, SSO, choosing an organization and permission checks.

There is a users table in the database, meant to hold a local copy of each WorkOS user, but nothing writes to it yet. None of the routes above touch the database.
