## Birding journal plan draft
- Agreed on a minimal setup: GitHub Pages static site + S3 storage with presigned uploads.
- Plan centers on API Gateway + Lambda for upload URL issuance, S3 event Lambda for EXIF extraction, and an S3-hosted index.json.
- Password gate accepted as light deterrent; not intended as strong access control.
- Next step: confirm plan details and proceed to implementation tasks.
## Spec drafted for simple S3 + Lambda flow
- Added `spec.md` with architecture, API contract, S3 layout, and index schema.
- Kept security intentionally light; upload endpoint unauthenticated per request.
- Documented EXIF extraction and CORS needs for GitHub Pages.
- Next step: implement Lambda handlers and the static UI.
## Lambda handlers added (upload + processing)
- Added Python upload Lambda to issue presigned S3 PUT URLs in `lambda/upload_url/handler.py`.
- Added Python process Lambda with EXIF extraction and `index.json` update in `lambda/process_image/handler.py`.
- Included `lambda/process_image/requirements.txt` with `exifread`.
- Processing Lambda skips `index/` keys; expects S3 event on uploads prefix.
