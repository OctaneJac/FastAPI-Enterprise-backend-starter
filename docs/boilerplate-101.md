# First steps

To set the scaffolding for an enterprise grade FastAPI project, we set up some boilerplate. More specifically,

1. A settings.py file with the Field() function from pydantic to import values from .env. A SettingsConfigDict declares the env file to read and other utilities. get_settings() is cached, so the settings are only loaded once
2. The db engine and session factory are created in database.py from a database url, which is built from the POSTGRES_* settings. A single function, get_session(), gives each request its own session through SessionDep
3. A lifespan dependency is used in main.py. Code before yield runs once at startup (check the db is reachable) and code after yield runs once at shutdown (close the connection pool)
4. Deployment files are split by concern in deployment/. compose.db.yaml runs only Postgres, with the port and volume set from .env. compose.dev.yaml includes it and adds the app with live reload, built from dev.Dockerfile

To start the instances from the project root:

```sh
# database only
docker compose --env-file .env -f deployment/compose.db.yaml up -d --wait

# app and database
docker compose --env-file .env -f deployment/compose.dev.yaml up --build
```

## Some notes

1. A return would end the function for good, leaving nowhere to put the cleanup. yield lets one function hold both setup and teardown.
2. Ports and volumes in a compose file are both read around the colon. The left side is on your machine (host), the right side is inside the container
3. Ports are written host_ip:host_port:container_port. In "127.0.0.1:${POSTGRES_PORT:-5432}:5432", Postgres always listens on 5432 inside the container. POSTGRES_PORT only changes the port on your machine, and :-5432 is the default if it isn't set. 127.0.0.1 means only your machine can reach it
4. Apps on your machine connect to localhost and the host port. Containers in the same compose network connect to the service name and the container port (postgres:5432), which is why compose.dev.yaml overrides POSTGRES_SERVER and POSTGRES_PORT
5. Volumes are written source:container_path. In ${POSTGRES_DATA:-postgres_data}:/var/lib/postgresql, Postgres writes to /var/lib/postgresql inside the container and the files are actually stored in the source, so they survive the container being removed
6. The source can be a named volume (postgres_data, managed by Docker) or a folder on your machine (starts with ./ or /, known as a bind mount). The app uses a bind mount, ../app:/code/app, so code changes show up in the container straight away
7. docker compose down keeps named volumes, docker compose down -v deletes them along with the data
