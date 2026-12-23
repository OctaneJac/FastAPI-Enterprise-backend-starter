
Why One WorkOS Boilerplate Beats Maintaining Two

• Zero cost penalty for small projects. Unlike SaaS tools that charge a base monthly fee, WorkOS's 1M MAU free tier means a 10-user internal tool costs $0/month—the exact same hosting cost as rolling your own bcrypt login, without writing password-reset emails, session tables, or login UIs.
• Built-in RBAC without database bloat. You define roles and permissions inside the WorkOS dashboard, and WorkOS embeds them directly into the user's JWT claims. Your FastAPI boilerplate simply reads the permissions from the token rather than maintaining roles, permissions, and user_roles join tables in every client's database.
• Seamless upsell path for clients. If a small client later lands an enterprise customer demanding SAML SSO, Okta integration, or MFA, you flip a toggle in WorkOS instead of rewriting your auth system.
• Consistent developer velocity. Every engineer on your team learns one Depends(require_permission("...")) pattern in FastAPI and one AuthKit hook on the frontend, cutting project kickoff time down to minutes.


How to Keep Your Boilerplate Decoupled (Best Practice)

To ensure you are never locked into WorkOS if a rare client strictly demands an air-gapped or self-hosted database login later, structure your FastAPI boilerplate cleanly:
1. Isolate token verification in one dependency (get_current_user). Have your FastAPI routes depend on an internal CurrentUser Pydantic model (containing id, email, org_id, and permissions) rather than raw WorkOS SDK objects.
2. Keep business data in your own Postgres DB. Store a lightweight users table in Postgres keyed by workos_user_id so foreign keys (like created_by or assigned_to) stay cleanly inside your own database.
3. Standardize client onboarding. Create a 5-minute checklist for spinning up a new client repo: create a free WorkOS environment under the client's email, paste WORKOS_API_KEY and WORKOS_CLIENT_ID into .env, and import your default RBAC role JSON.