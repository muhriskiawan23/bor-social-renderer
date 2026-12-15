# BOR Social Renderer
Independent, authenticated video renderer for the official BOR AI TikTok account.
Adapted from the v3 offline-tested renderer for initial Render Free hosting.
Only the existing public BOR AI app icon is included; owner-provided reference images are not published here.
Produces 1080x1920, 30 FPS, H.264/AAC MP4 from an eligible Cloudflare campaign with three five-second scenes and local eSpeak narration. This is a technical template-based renderer, not generative AI video or premium voice.
GET /health provides health only. POST /run requires a dedicated trigger token, a separate renderer token, and an enabled Cloudflare bridge. No paid AI calls, publishing, or continuous polling. Missing credentials disable job execution.
Secrets must be provided as environment variables, never committed. Keep the bridge disabled until hosting and integration are verified. Free-tier performance and live integration have not yet been validated.
