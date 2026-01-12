# Birding Journal Specification (Draft)

## Goals
- A simple public static site for two users to upload and view bird photos.
- Photos are stored in S3 and indexed via a single `index.json`.
- A minimal upload API returns presigned S3 upload URLs.
- Post-processing extracts EXIF metadata (GPS, time).
- LLM classification is deferred but planned.

## Non-Goals
- Strong authentication or access control.
- Complex admin UI or multi-user management.
- Server-side rendering or a database.

## High-Level Architecture
- Static UI: GitHub Pages.
- Storage: S3 bucket.
- Upload API: API Gateway -> Lambda (Python) -> presigned PUT URL.
- Processing: S3 event -> Lambda (Python) -> EXIF extract -> update `index.json`.
- UI reads `index.json` directly from S3 and renders gallery.

## S3 Layout
- `uploads/` raw uploaded images (source of truth).
- `index/index.json` gallery index consumed by the UI.
- Optional future:
  - `derived/` resized or optimized images.
  - `labels/` LLM classification results per image.

## Data Flow
1. User opens site and uses upload form.
2. UI calls `POST /upload-url` to request presigned PUT URL.
3. UI uploads the image directly to S3 using presigned URL.
4. S3 triggers `process-image` Lambda.
5. Lambda extracts EXIF metadata and updates `index.json`.
6. UI fetches `index/index.json` and renders gallery.

## Upload API Contract
Endpoint: `POST /upload-url`

Request JSON:
```json
{
  "filename": "IMG_1234.jpg",
  "content_type": "image/jpeg",
  "content_length": 1234567
}
```

Response JSON:
```json
{
  "upload_url": "https://s3.amazonaws.com/...",
  "object_key": "uploads/2025-01-01/IMG_1234.jpg"
}
```

Notes:
- Validate `content_type` starts with `image/`.
- Enforce a max size limit (e.g., 15 MB).
- Key prefix can be date-based for organization.
- No auth required for now.

## Index Schema
`index/index.json` example:
```json
{
  "version": 1,
  "updated_at": "2025-01-01T12:00:00Z",
  "items": [
    {
      "object_key": "uploads/2025-01-01/IMG_1234.jpg",
      "url": "https://<bucket>.s3.amazonaws.com/uploads/2025-01-01/IMG_1234.jpg",
      "taken_at": "2025-01-01T09:31:22Z",
      "gps": {
        "lat": 47.6205,
        "lon": -122.3493
      },
      "camera": "Canon EOS R6",
      "labels": []
    }
  ]
}
```

Notes:
- `labels` reserved for LLM classifications.
- `taken_at` can be null if EXIF missing.
- `gps` can be null if EXIF missing.

## EXIF Extraction
- Extract from original image in `uploads/`.
- Primary fields:
  - GPS latitude/longitude.
  - DateTimeOriginal.
  - Camera make/model.
- Normalize time to ISO 8601 UTC when possible.

## UI Requirements
- Simple password gate (client-side) to show the journal UI.
- Upload form with image file picker.
- Gallery grid with thumbnails, date, and location (if present).
- Fetches `index/index.json` on load.

## CORS
S3 CORS rules must allow:
- `GET` from GitHub Pages origin for `index/index.json` and images.
- `PUT` from GitHub Pages origin for presigned uploads.

## Security Notes
- This setup is intentionally light security.
- Anyone with the S3 object URLs can view images if bucket is public.
- Upload endpoint is unauthenticated; accept the risk for simplicity.

## Future Enhancements
- LLM classification: invoke a step in `process-image` Lambda or async job.
- Image optimization: create resized variants in `derived/`.
- Proper auth: CloudFront with basic auth or token-based access.

## Open Configuration Placeholders
- `S3_BUCKET`
- `AWS_REGION`
- `UPLOAD_MAX_BYTES`
- `INDEX_OBJECT_KEY` = `index/index.json`
