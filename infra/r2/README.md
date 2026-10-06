# Cloudflare R2

`cors.json` is the bucket CORS policy. Replace the placeholder origins with the
real app domains before applying:

```bash
# Requires the AWS CLI; R2 is S3-compatible.
aws s3api put-bucket-cors \
  --endpoint-url "$R2_ENDPOINT" \
  --bucket ai-concierge-prod \
  --cors-configuration file://cors.json
```

## Why CORS matters here even though uploads go via the API

Uploads currently stream through the backend, so the *write* path needs no CORS.
Reads do: the dashboard and the chat widget load room images directly from the
bucket's public address, and a browser will refuse those if the bucket does not
allow the requesting origin.

`GET`/`HEAD` only. Add `PUT` to `AllowedMethods` **only** when presigned
direct-browser upload ships (`docs/go-live.md`, Stage 2.3) — until then a `PUT`
allowance grants nothing we use and widens the bucket's surface for no benefit.

## Two settings that are easy to confuse

| Setting | What it is |
|---|---|
| `R2_ENDPOINT` | The S3 API, e.g. `https://<account>.r2.cloudflarestorage.com`. **Not publicly readable.** |
| `R2_PUBLIC_BASE` | The bucket's public read address — a custom domain, or its `r2.dev` URL. |

The app refuses to activate the R2 backend unless **all four** `R2_*` values are
set, because a partial configuration would upload happily and then store URLs
nobody can fetch.

## Lifecycle

Nothing here expires objects. Document deletion is handled in the application
(`app/services/retention.py` and the GDPR DSR endpoints), which must remain the
only thing that deletes guest data — a bucket lifecycle rule deleting objects
out from under live `documents` rows would leave the database referencing files
that no longer exist.
