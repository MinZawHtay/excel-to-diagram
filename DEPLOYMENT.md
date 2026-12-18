# Production storage setup

The Vercel deployment uses serverless instances, so the local SQLite database and local media directory are not persistent production storage.

## 1. Create a Neon PostgreSQL database

1. Create a project at https://console.neon.tech/.
2. Select the Free plan.
3. Create a database (for example, `excel_to_diagram`).
4. Copy the **pooled** connection string from the Connect dialog. It should begin with `postgresql://` and include `sslmode=require`.
5. Add it to the Vercel project's Production environment as `DATABASE_URL`.

Neon's free plan has usage limits; see https://neon.com/docs/introduction/plans.

## 2. Create a Cloudflare R2 bucket

1. Open https://dash.cloudflare.com/ and select **R2 Object Storage**.
2. Create a bucket named `excel-to-diagram` using the Standard storage class.
3. Create an R2 API token with Object Read & Write permission scoped only to this bucket.
4. Copy the Account ID, Access Key ID, and Secret Access Key. The secret is shown only when created.
5. Add these Vercel Production environment variables:
   - `R2_ACCOUNT_ID`
   - `R2_ACCESS_KEY_ID`
   - `R2_SECRET_ACCESS_KEY`
   - `R2_BUCKET_NAME` (value: `excel-to-diagram`)

The bucket can remain private. Django generates time-limited signed URLs for stored files and charts. R2's Standard free allowance currently includes 10 GB-month storage, 1 million Class A requests, 10 million Class B requests, and free internet egress. Usage above the free allowance can be billed; check https://developers.cloudflare.com/r2/pricing/.

## 3. Add Django production environment variables in Vercel

Set the following for **Production** (and Preview if you want preview deployments to work):

- `DEBUG` = `False`
- `SECRET_KEY` = a unique random secret (do not commit it to GitHub)
- `ALLOWED_HOSTS` = `excel-to-diagram-minzawhtay.vercel.app`
- `CSRF_TRUSTED_ORIGINS` = `https://excel-to-diagram-minzawhtay.vercel.app`

Do not paste credentials into GitHub or commit them in a file.

## 4. Apply database migrations

After `DATABASE_URL` is configured, run this once from a trusted local terminal with the project dependencies installed and the same Neon connection string set:

```bash
python manage.py migrate
```

Then redeploy the Vercel project so the new environment variables are applied.

## 5. Verify

- Open https://excel-to-diagram-minzawhtay.vercel.app/
- Upload a small CSV or XLSX file.
- Generate a chart.
- Refresh the page and confirm the dataset is still listed.
- Confirm the chart and uploaded file load from R2.

Uploaded files and charts are stored privately in R2. Database records are stored in Neon PostgreSQL.
