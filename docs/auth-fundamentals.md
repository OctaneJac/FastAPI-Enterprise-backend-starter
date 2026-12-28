# Auth fundamentals

A principal is whoever is making the request. We read it from the access token once, into a UserPrincipal (app/core/principal.py), so the rest of the app never handles raw token dictionaries.

## Dataclasses

1. @dataclass writes __init__, __repr__ and __eq__ for us from the typed fields
2. frozen=True means fields cannot be reassigned after creation. user.role = "admin" raises FrozenInstanceError
3. Frozen is shallow. A list field could still be appended to, so we use frozenset
4. slots=True stops new attributes being added and uses less memory

## Access and refresh tokens

1. The access token is a short-lived JWT signed by WorkOS. It is sent with every request, and we check it with WorkOS's public key without calling WorkOS
2. The refresh token is long-lived and only used to get a new access token. It is a secret, so it never goes in localStorage
3. Flow: log in, receive both, call the API with the access token, and when it expires exchange the refresh token for a new pair
4. Always save the refresh token that comes back. WorkOS does not rotate it by default for server-side apps like ours, but it can
5. Logout revokes the session, so refreshing stops working. Access tokens already issued stay valid until they expire

## Some notes

1. Signed is not encrypted. Anyone holding a JWT can read it, so it should not carry secrets
2. 401 means the token is bad. 503 means we could not reach WorkOS to check it
3. WorkOS access tokens have no aud claim by default, so we check client_id

-------------

## Annotated

1. Annotated[type, extra] attaches extra information to a type hint. Python ignores the extra part, FastAPI reads it
2. Annotated[UserPrincipal, Depends(get_current_user)] means: this is a UserPrincipal, and you get it by running get_current_user
3. Annotated[str | None, Cookie()] means: read this string from the cookie with the same name as the parameter, or None

## HTTPBearer and the unauthorized block

1. A client sends the access token in a header: Authorization: Bearer <token>
2. HTTPBearer reads that header into an HTTPAuthorizationCredentials object. .scheme is "Bearer" and .credentials is the token
3. auto_error=False gives us None when the header is missing, so we choose the error ourselves
4. unauthorized = HTTPException(...) only creates the error. Nothing happens until raise unauthorized
5. WWW-Authenticate tells the client which kind of credentials to send
6. raise unauthorized from error keeps the original error in the traceback. The client does not see it

## Cookies

```python
def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=60 * 60 * 24 * 30, **COOKIE_OPTIONS)
```

1. This adds a Set-Cookie header to the response, and the browser stores the cookie
2. -> None means the function returns nothing. It changes the response we pass in
3. max_age is the lifetime in seconds: 60 * 60 * 24 * 30 is 30 days
4. **COOKIE_OPTIONS unpacks the dict into named arguments: path="/api/auth", httponly=True and so on
5. path: the cookie is only sent to URLs under /api/auth. httponly: JavaScript cannot read it. secure: only sent over HTTPS. samesite="lax": not sent on POSTs from other sites

```python
response.delete_cookie(COOKIE_NAME, **COOKIE_OPTIONS)
```

1. A server cannot reach into the browser. It sends the same cookie again, already expired
2. The name and path must match the ones used to set it, or the old cookie stays. Sharing COOKIE_OPTIONS keeps them in step

```python
response.headers["Cache-Control"] = "no-store"
```

1. Tells browsers and proxies not to keep a copy of this response, because it contains a token

## Verifying the token

```python
key = await asyncio.to_thread(self._jwks_client.get_signing_key_from_jwt, token)
claims = jwt.decode(
    token,
    key.key,
    algorithms=["RS256"],
    issuer=self._issuer,
    options={"require": ["exp", "iss", "sub", "sid", "client_id"]},
)
```

1. WorkOS signs tokens with a private key and publishes the matching public keys (JWKS)
2. get_signing_key_from_jwt reads the key id (kid) in the token header and picks the matching public key
3. It may have to download the keys, which blocks. to_thread runs it in another thread so other requests carry on. We pass the function and its argument without calling it ourselves
4. jwt.decode checks the signature and expiry, then returns the claims as a dict. A failed check raises an error
5. algorithms is fixed to RS256, so a token cannot choose a weaker one
6. issuer must match the token's iss claim
7. require rejects a token that is missing any of these claims. It does not check their values

## The exception handler

```python
async def http_exception(request: Request, exc: HTTPException) -> JSONResponse:
    response = ResponseService.error(str(exc.detail), exc.status_code)
    response.headers.update(exc.headers or {})
    return response
```

1. exc is short for exception. It is the HTTPException that was raised, carrying status_code, detail and headers
2. request is the request that failed. We do not use it, but FastAPI passes it to every handler
3. We never call this function. Once registered, FastAPI calls it whenever an HTTPException is raised
4. str(exc.detail) turns the detail into the message
5. exc.headers or {} uses an empty dict when there are no headers, because update(None) would fail
6. headers.update copies headers such as WWW-Authenticate onto the new response