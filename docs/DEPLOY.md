# Publish RepoMind from Windows

## 1. Publish the source

Extract to a fresh directory. Keep your working local project separate. Open PowerShell in the folder containing render.yaml. With Git and GitHub CLI installed, run

```powershell
gh auth login
gh auth status
git init -b main
git add .
git status --short
```

Confirm the account is codeXafzal. Check the staged files for secrets, personal data and local indexes before making them public. If repomind already exists, choose a different unused repository name. Then run

```powershell
git commit -m "Publish RepoMind with guided walkthrough and optional cloud backend"
gh repo create codeXafzal/repomind --public --source=. --remote=origin --push
```

## 2. Launch the guided demo first

At https://vercel.com/new import the GitHub repository. Set Root Directory to frontend and use Next.js defaults. Leave NEXT_PUBLIC_API_URL unset and deploy. The Vercel build redirects the homepage to /demo.html. Test all four questions and Copy code. These are prepared answers. No GPU, API key or running laptop is needed.

Under Project Settings → Domains add repomind.afzalkhan.online. At the DNS provider add the record Vercel displays for repomind. Leave the main portfolio records untouched. Wait for verification and test the HTTPS URL. Add a portfolio link labeled “Explore RepoMind · guided demo”.

## 3. Optional live chat

Check provider costs and set usage limits first. Public clients can consume your quota. The app has a shared 12 requests per minute per process limit and no sign-in. Use upstream access controls before opening a paid deployment. Only public code should be used. Cohere receives code and queries. Groq receives prompts including retrieved code and conversation context.

1. Create a fresh Supabase project at https://supabase.com/dashboard and execute backend/schema.sql in SQL Editor. In Connect copy the Session pooler URI (port 5432), replacing the password placeholder with the URL-encoded database password. Use a dedicated restricted database role with access to the repomind schema and vector extension for production.
2. Create backend keys at https://console.groq.com/keys and https://dashboard.cohere.com/ and confirm access to openai/gpt-oss-20b and embed-v4.0.
3. At https://dashboard.render.com create a Blueprint from the repository using render.yaml. Check plan availability before confirming. Set DATABASE_URL to the pooler URI, GROQ_API_KEY and COHERE_API_KEY to their respective keys, and FRONTEND_ORIGIN to the exact production origin such as https://repomind.afzalkhan.online without a path. Use only the Render secret settings for credentials.
4. Open the Render service URL followed by /health. A healthy result checks the web process only. In Vercel production settings add NEXT_PUBLIC_API_URL with the HTTPS Render origin alone, without /api. Redeploy the frontend.
5. Visit the production domain in a private window. Connect https://github.com/psf/requests and wait for indexing. Ask a question from the README, check streaming and open a citation. Reload and reconnect to check persistence. Repeat for https://github.com/expressjs/express. Only these repositories are enabled by default. Cloud indexing caps coverage at 128 chunks and reuses cached snapshots. Cold starts may delay the first request.
6. If live services fail, remove NEXT_PUBLIC_API_URL and redeploy to restore guided mode. Suspend the backend separately to stop API use.

## Record a 90-second live demo

Show the repository URL and connect (15 seconds), browse the indexed files (15), ask where CaseInsensitiveDict lives (20), open a cited line in GitHub (15), request a reuse guide and copy its example (20), then show the project link (5). Label any cuts that shorten inference time.
